"""Phase 2: description enrichment.

Read the pages of kept postings whose list sends no description and whose
stored page is missing or older than PAGE_VERSION, store each page with its
posting (`job_sources.posting`), stamp job_sources, and write the rows of
their boards again from the stored postings (`rows.republish`), so a page
reaches a job's row through the same code as the scheduled scrape (KAN-1066).
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import logging
import uuid

from sqlalchemy import bindparam, func, text, update
from sqlalchemy.dialects.postgresql import JSONB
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


MAX_DESCRIPTIONS_PER_CYCLE = 500
DESCRIPTION_BATCH_SIZE = 50
DESCRIPTION_WORKERS = 8
MAX_DESCRIPTION_ATTEMPTS = 3

_STALE_QUERY = text("""\
    WITH candidates AS (
        SELECT js.apply_url, js.external_id, js.schedule_id,
               ss.ats, ss.token, ss.company, js.posting, js.first_seen_at,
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
          AND js.posting IS NOT NULL
          AND jp.status = 'published'
          AND jp.company_id IS NULL
          AND jp.added_by_student = FALSE
    )
    SELECT apply_url, external_id, schedule_id,
           ats, token, company, posting
    FROM candidates
    WHERE rn = 1
    ORDER BY schedule_id, first_seen_at
    LIMIT :cap
""")

# A page read: the posting stored with its page, stamped with its version.
_STAMP_OK = (
    update(_sources)
    .where(
        _sources.c.apply_url == bindparam("b_url"),
        _sources.c.schedule_id == bindparam("b_sid"),
    )
    .values(
        posting=bindparam("b_posting", type_=JSONB),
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
    ``(row, None, None)``."""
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
) -> None:
    """Phase 2: fetch descriptions for kept postings that lack a current one.

    Queries job_sources for rows whose description_version is NULL or stale,
    ordered by schedule_id and first_seen_at.
    Fetches pages in threads, batch-commits every DESCRIPTION_BATCH_SIZE.
    The jobs whose rows change join *touched*, for their vectors."""
    rows = (
        await conn.execute(
            _STALE_QUERY,
            {
                "version": providers.PAGE_VERSION,
                "cap": MAX_DESCRIPTIONS_PER_CYCLE,
                "max_attempts": MAX_DESCRIPTION_ATTEMPTS,
            },
        )
    ).all()

    if not rows:
        return

    logger.info("Phase 2: %d descriptions to fetch", len(rows))
    if robots is None:
        robots = Robots()
    loop = asyncio.get_running_loop()
    with concurrent.futures.ThreadPoolExecutor(max_workers=DESCRIPTION_WORKERS) as pool:
        results = await asyncio.gather(
            *(loop.run_in_executor(pool, _describe_one, row, robots) for row in rows)
        )
    for offset in range(0, len(results), DESCRIPTION_BATCH_SIZE):
        fetched, failed = await commit_description_batch(
            conn,
            results[offset : offset + DESCRIPTION_BATCH_SIZE],
            resolver=resolver,
            role_resolver=role_resolver,
            touched=touched,
        )
        summary["descriptions_fetched"] += fetched
        summary["descriptions_failed"] += failed
    logger.info(
        "Phase 2 done: %d fetched, %d failed",
        summary["descriptions_fetched"],
        summary["descriptions_failed"],
    )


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
    attempt.  Then every row of the boards whose pages were read is written
    again from the stored postings (`rows.republish`): a page can change more
    than its own job's description, such as the company's work style for its
    other jobs, or which of a Workday job's careers sites leads."""
    read: list[dict] = []
    fail_urls: list[str] = []
    fail_sids: list = []
    for row, described, error in batch:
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

    if read:
        await conn.execute(_STAMP_OK, read)
        written = await rows.republish(
            conn,
            [item["b_sid"] for item in read],
            resolver=resolver,
            role_resolver=role_resolver,
        )
        if touched is not None:
            touched.extend(written)
    if fail_urls:
        await conn.execute(_BULK_STAMP_FAIL, {
            "urls": fail_urls, "sids": fail_sids,
        })
    await conn.commit()
    return len(read), len(fail_urls)
