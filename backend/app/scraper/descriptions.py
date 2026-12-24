"""Phase 2: description enrichment.

Read the pages of kept postings whose list sends no description and whose
stored page is missing or older than PAGE_VERSION, store each page with its
posting (`job_sources.posting`), stamp job_sources, and write the rows of
their boards again from the stored postings (`rows.republish`), so a page
reaches a job's row through the same code as the scheduled scrape (KAN-1066).

Which pages first (KAN-1066): jobs in the US, then jobs with no known place,
then the rest, newest first in each, since students here search for US jobs
and a new posting is the one they have not seen. Workday has its own share
(WORKDAY_PAGES_PER_CYCLE) beside every other system's (MAX_DESCRIPTIONS_PER_
CYCLE), so its backlog never takes the others' turn. Each hiring system reads
in its own lane of threads, so a slowed host waits alone, and no page read
starts after PAGES_SECONDS. A page not read in time, or answered with a 429,
uses no try (MAX_DESCRIPTION_ATTEMPTS): a 429 says the host is busy, not that
the page is broken, and three of them gave a page up for good. Pages are
written as they come in, DESCRIPTION_BATCH_SIZE a transaction, and a batch
that fails is rolled back alone (`page_batches_failed`).
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import logging
import time
import urllib.error
import uuid

from sqlalchemy import bindparam, func, text, update
from sqlalchemy.ext.asyncio import AsyncConnection
from workit_scraper import providers
from workit_scraper.polite import Robots
from workit_scraper.providers import PROVIDERS, Job

from app.models.scraper import Job_Source
from app.scraper import rows
from app.services.location_resolver import LocationResolver
from app.services.role_resolver import RoleResolver

logger = logging.getLogger(__name__)

_sources = Job_Source.__table__


# Page reads a cycle for every hiring system but Workday, together.
MAX_DESCRIPTIONS_PER_CYCLE = 500
# Workday's own: ten minutes at one record a second, its pace once a 429 has
# slowed it (`fetch.SLOW_GAP_FIRST`).
WORKDAY_PAGES_PER_CYCLE = 600
DESCRIPTION_BATCH_SIZE = 50
# Threads per hiring system's lane.
DESCRIPTION_WORKERS = 8
MAX_DESCRIPTION_ATTEMPTS = 3
# No page read starts this long after phase 2 starts; the rest wait for the
# next cycle, first in line. Phase 2 runs on a lease renewed as it starts
# (30 minutes), which must cover it and the closures after it.
PAGES_SECONDS = 10 * 60

# Why a page was not read that uses no try: its host answered 429, or the
# cycle ran out of time before it started.
HELD = "held: 429"
NOT_READ = "not read: out of time"

_STALE_QUERY = text(f"""\
    WITH candidates AS (
        SELECT js.apply_url, js.external_id, js.schedule_id,
               ss.ats, ss.token, ss.company, js.posting,
               COALESCE(jp.posted_at, js.first_seen_at) AS newest,
               CASE
                   WHEN EXISTS (SELECT 1 FROM job_locations jl
                                WHERE jl.job_id = jp.id AND jl.country = 'US') THEN 0
                   WHEN NOT EXISTS (SELECT 1 FROM job_locations jl
                                    WHERE jl.job_id = jp.id) THEN 1
                   ELSE 2
               END AS place,
               ROW_NUMBER() OVER (
                   PARTITION BY js.apply_url
                   ORDER BY js.schedule_id, js.first_seen_at
               ) AS rn
        FROM job_sources js
        JOIN scraper_schedules ss ON js.schedule_id = ss.id
        JOIN job_postings jp ON jp.apply_url = js.apply_url
        WHERE ((js.description_version IS NULL
                   AND js.description_attempts < :max_attempts)
               OR (js.description_version IS NOT NULL
                   AND js.description_version < :version))
          AND {rows.KEPT}
          AND jp.status = 'published'
          AND jp.company_id IS NULL
          AND jp.added_by_student = FALSE
    )
    , ranked AS (
        SELECT *, ROW_NUMBER() OVER (
                   PARTITION BY ats = 'workday'
                   ORDER BY place, newest DESC NULLS LAST, apply_url
               ) AS turn
        FROM candidates
        WHERE rn = 1
    )
    SELECT apply_url, external_id, schedule_id,
           ats, token, company, posting
    FROM ranked
    WHERE turn <= CASE WHEN ats = 'workday' THEN CAST(:workday_cap AS integer)
                       ELSE CAST(:cap AS integer) END
    ORDER BY place, newest DESC NULLS LAST, apply_url
""")

# A page read: the posting stored with its page, stamped with its version.
_STAMP_OK = (
    update(_sources)
    .where(
        _sources.c.apply_url == bindparam("b_url"),
        _sources.c.schedule_id == bindparam("b_sid"),
    )
    .values(
        posting=bindparam("b_posting", type_=_sources.c.posting.type),
        description_version=bindparam("b_version"),
        description_fetched_at=func.now(),
        description_attempts=0,
    )
)

_BULK_STAMP_FAIL = text("""\
    UPDATE job_sources js
    SET description_attempts = js.description_attempts + 1
    FROM unnest(CAST(:urls AS varchar[]), CAST(:sids AS uuid[])) AS v(url, sid)
    WHERE js.apply_url = v.url AND js.schedule_id = v.sid
""")


def _describe_one(row, robots: Robots) -> tuple[object, Job | None, str | None]:
    """Read one stored posting's page.  Blocking, runs in a thread.

    The posting is the one stored (``job_sources.posting``), so the page is
    read with what its list said: Rippling's work model, a Workday posting's
    places.  Returns ``(row, described_job | None, error | None)``.  A
    provider with no ``job_url`` (inline descriptions) returns
    ``(row, None, None)``; a 429 returns HELD, which uses no try."""
    provider = PROVIDERS.get(row.ats)
    if not provider or not provider.job_url:
        return row, None, None
    try:
        job = rows.stored_job(row.posting, None)
        url = providers.job_url(job.ats, job.token, job.external_id)
        if not robots.allows(url):
            return row, None, "robots"
        robots.pace(url)
        return row, providers.describe(job), None
    except urllib.error.HTTPError as exc:
        return row, None, HELD if exc.code == 429 else str(exc)[:200]
    except Exception as exc:
        return row, None, str(exc)[:200]


async def fetch_descriptions(
    conn: AsyncConnection,
    summary: dict,
    *,
    robots: Robots | None = None,
    resolver: LocationResolver | None = None,
    role_resolver: RoleResolver | None = None,
    touched: list[uuid.UUID] | None = None,
    dry_run: bool = False,
) -> None:
    """Phase 2: fetch descriptions for kept postings that lack a current one.

    Queries job_sources for rows whose description_version is NULL or stale,
    in the order and shares the module's docstring gives. Fetches pages in
    threads, one lane per hiring system, and writes them as they come in,
    DESCRIPTION_BATCH_SIZE at a time, each batch in its own transaction
    (`_write`). A batch that fails is rolled back alone and the phase goes on:
    its pages stay due, and the run fails (`page_batches_failed`). The jobs
    whose rows change join *touched*, for their vectors. `descriptions_due`
    counts the pages picked; a *dry_run* stops there.

    It once read every page before writing any, then wrote the batches in
    turn, so the first real cycle (2026-12-15) read some 600 pages for ten
    minutes and lost them all when its first batch failed."""
    due = (
        await conn.execute(
            _STALE_QUERY,
            {
                "version": providers.PAGE_VERSION,
                "cap": MAX_DESCRIPTIONS_PER_CYCLE,
                "workday_cap": WORKDAY_PAGES_PER_CYCLE,
                "max_attempts": MAX_DESCRIPTION_ATTEMPTS,
            },
        )
    ).all()
    summary["descriptions_due"] = len(due)

    if not due or dry_run:
        return

    logger.info("Phase 2: %d descriptions to fetch", len(due))
    if robots is None:
        robots = Robots()
    until = time.monotonic() + PAGES_SECONDS

    def read(row):
        if time.monotonic() > until:
            return row, None, NOT_READ
        return _describe_one(row, robots)

    lanes: dict[str, list] = {}
    for row in due:
        lanes.setdefault(row.ats, []).append(row)
    pools = [
        concurrent.futures.ThreadPoolExecutor(
            max_workers=min(DESCRIPTION_WORKERS, len(lane)),
            thread_name_prefix=f"pages-{ats}",
        )
        for ats, lane in lanes.items()
    ]
    loop = asyncio.get_running_loop()
    held = left = 0
    batch: list[tuple] = []
    written = {"resolver": resolver, "role_resolver": role_resolver, "touched": touched}
    try:
        reads = [
            loop.run_in_executor(pool, read, row)
            for pool, lane in zip(pools, lanes.values(), strict=True)
            for row in lane
        ]
        for next_read in asyncio.as_completed(reads):
            result = await next_read
            held += result[2] == HELD
            left += result[2] == NOT_READ
            batch.append(result)
            if len(batch) == DESCRIPTION_BATCH_SIZE:
                await _write(conn, batch, summary, **written)
                batch = []
        if batch:
            await _write(conn, batch, summary, **written)
    finally:
        for pool in pools:
            pool.shutdown(wait=False, cancel_futures=True)
    summary["descriptions_held"] = summary.get("descriptions_held", 0) + held
    summary["descriptions_left"] = summary.get("descriptions_left", 0) + left
    logger.info(
        "Phase 2 done: %d fetched, %d failed, %d held by a 429, %d left for the next cycle",
        summary["descriptions_fetched"],
        summary["descriptions_failed"],
        held,
        left,
    )


async def _write(conn: AsyncConnection, batch: list[tuple], summary: dict, **written) -> None:
    """Write one batch of page reads (`commit_description_batch`), or roll it
    back alone when it fails, as phase 1's writer does with a failed batch of
    boards: its pages keep their stamps and attempts, so they are read again
    next cycle, and the run fails (`page_batches_failed`) so a person reads
    the error. The phase goes on with the next batch."""
    try:
        fetched, failed = await commit_description_batch(conn, batch, **written)
    except Exception:
        await conn.rollback()
        summary["page_batches_failed"] = summary.get("page_batches_failed", 0) + 1
        logger.exception(
            "A batch of %d pages could not be written; rolled back, they stay due", len(batch)
        )
        return
    summary["descriptions_fetched"] += fetched
    summary["descriptions_failed"] += failed


async def commit_description_batch(
    conn: AsyncConnection,
    batch: list[tuple],
    *,
    resolver: LocationResolver | None = None,
    role_resolver: RoleResolver | None = None,
    touched: list[uuid.UUID] | None = None,
) -> tuple[int, int]:
    """Write one batch of page reads and commit.  Returns
    ``(fetched_count, failed_count)``.

    Each page is stored with its posting and stamped; each failure adds an
    attempt, but a 429 or a read the cycle had no time for (HELD, NOT_READ)
    adds none and leaves the posting as it was.  Then every row of the boards whose pages were read is written
    again from the stored postings (`rows.republish`): a page can change more
    than its own job's description, such as the company's work style for its
    other jobs, or which of a Workday job's careers sites leads."""
    read: list[dict] = []
    fail_urls: list[str] = []
    fail_sids: list = []
    for row, described, error in batch:
        if error in (HELD, NOT_READ):
            continue
        if described and described.page:
            read.append({
                "b_url": row.apply_url,
                "b_sid": row.schedule_id,
                "b_posting": rows.posting_json(described),
                "b_version": described.page.version,
            })
        else:
            fail_urls.append(row.apply_url)
            fail_sids.append(row.schedule_id)
            logger.warning(
                "Description fetch failed for %s: %s",
                row.apply_url,
                error or "provider returned no description page",
            )

    written: list[uuid.UUID] = []
    if read:
        await conn.execute(_STAMP_OK, read)
        written = await rows.republish(
            conn,
            [item["b_sid"] for item in read],
            resolver=resolver,
            role_resolver=role_resolver,
        )
    if fail_urls:
        await conn.execute(_BULK_STAMP_FAIL, {
            "urls": fail_urls, "sids": fail_sids,
        })
    await conn.commit()
    # After the commit: a batch rolled back changed no job's row.
    if touched is not None:
        touched.extend(written)
    return len(read), len(fail_urls)
