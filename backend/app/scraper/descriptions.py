"""Phase 2: description enrichment.

Fetch description pages for postings whose description_version is NULL or
stale, update their page-derived fields, and stamp job_sources.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from workit_scraper import providers
from workit_scraper.polite import Robots
from workit_scraper.providers import PROVIDERS, Job

logger = logging.getLogger(__name__)

# Same work_style mapping as feed.py.  Used by both phase 1 (job_to_listing
# in worker.py) and phase 2 (_commit_description_batch here).
_WORK_STYLE = {"Remote": "remote", "Hybrid": "hybrid", "On site": "onsite"}


def _experience_level(facts) -> str | None:
    if facts is None:
        return None
    jt = facts.job_type
    if jt is None:
        return None
    if jt == "internship":
        return "student"
    return "new_grad"


def _job_type(facts) -> str | None:
    if facts is None:
        return None
    return facts.job_type


def _work_style(job, facts) -> str | None:
    # The job-level work_style (from the listing, e.g. Rippling) takes priority.
    ws = job.work_style
    if ws:
        return _WORK_STYLE.get(ws)
    if facts and facts.work_style:
        return _WORK_STYLE.get(facts.work_style)
    return None


MAX_DESCRIPTIONS_PER_CYCLE = 500
DESCRIPTION_BATCH_SIZE = 50
DESCRIPTION_WORKERS = 8
MAX_DESCRIPTION_ATTEMPTS = 3

_STALE_QUERY = text("""\
    WITH candidates AS (
        SELECT js.apply_url, js.external_id, js.schedule_id,
               ss.ats, ss.token, ss.company,
               jp.title, jp.work_style, js.first_seen_at,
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
          AND jp.status = 'published'
          AND jp.company_id IS NULL
          AND jp.added_by_student = FALSE
    )
    SELECT apply_url, external_id, schedule_id,
           ats, token, company, title, work_style
    FROM candidates
    WHERE rn = 1
    ORDER BY schedule_id, first_seen_at
    LIMIT :cap
""")

_BULK_UPDATE_POSTINGS = text("""\
    UPDATE job_postings jp SET
        description = v.description,
        embedding = CASE WHEN jp.description IS DISTINCT FROM v.description
                         THEN NULL ELSE jp.embedding END,
        keywords = CASE WHEN jp.description IS DISTINCT FROM v.description
                        THEN NULL ELSE jp.keywords END,
        keywords_hash = CASE WHEN jp.description IS DISTINCT FROM v.description
                              THEN NULL ELSE jp.keywords_hash END,
        job_type = v.job_type::job_type,
        experience_level = v.experience_level::experience_level,
        work_style = COALESCE(v.work_style::work_style, jp.work_style),
        salary_min = v.salary_min,
        salary_max = v.salary_max,
        salary_currency = COALESCE(v.salary_currency, jp.salary_currency),
        salary_period = COALESCE(v.salary_period::salary_period, jp.salary_period),
        min_years_experience = v.min_years,
        start_term = v.start_term,
        sponsorship = v.sponsorship::visa_sponsorship,
        updated_at = now()
    FROM unnest(
        CAST(:apply_urls AS varchar[]), CAST(:descriptions AS text[]),
        CAST(:job_types AS varchar[]), CAST(:experience_levels AS varchar[]),
        CAST(:work_styles AS varchar[]),
        CAST(:salary_mins AS float8[]), CAST(:salary_maxs AS float8[]),
        CAST(:salary_currencies AS char(3)[]),
        CAST(:salary_periods AS varchar[]),
        CAST(:min_years AS int[]),
        CAST(:start_terms AS text[]), CAST(:sponsorships AS varchar[])
    ) AS v(apply_url, description, job_type, experience_level, work_style,
           salary_min, salary_max, salary_currency, salary_period,
           min_years, start_term, sponsorship)
    WHERE jp.apply_url = v.apply_url
      AND jp.company_id IS NULL AND jp.status = 'published'
""")

_BULK_STAMP_OK = text("""\
    UPDATE job_sources js
    SET description_version = :version,
        description_fetched_at = now(),
        description_attempts = 0
    FROM unnest(CAST(:urls AS varchar[]), CAST(:sids AS uuid[])) AS v(url, sid)
    WHERE js.apply_url = v.url AND js.schedule_id = v.sid
""")

_BULK_STAMP_FAIL = text("""\
    UPDATE job_sources js
    SET description_attempts = js.description_attempts + 1
    FROM unnest(CAST(:urls AS varchar[]), CAST(:sids AS uuid[])) AS v(url, sid)
    WHERE js.apply_url = v.url AND js.schedule_id = v.sid
""")


def _describe_one(row, robots: Robots) -> tuple[object, Job | None, str | None]:
    """Fetch one posting's description page.  Blocking, runs in a thread.

    Returns ``(row, described_job | None, error | None)``.  A provider with
    no ``job_url`` (inline descriptions) returns ``(row, None, None)``."""
    provider = PROVIDERS.get(row.ats)
    if not provider or not provider.job_url:
        return row, None, None
    try:
        url = providers.job_url(row.ats, row.token, row.external_id)
        if not robots.allows(url):
            return row, None, "robots"
        robots.pace(url)
        job = Job(
            ats=row.ats,
            token=row.token,
            company=row.company,
            external_id=row.external_id,
            title=row.title,
            apply_url=row.apply_url,
            work_style=next(
                (key for key, value in _WORK_STYLE.items() if value == row.work_style),
                None,
            ),
        )
        described = providers.describe(job)
        return row, described, None
    except Exception as exc:
        return row, None, str(exc)[:200]


async def fetch_descriptions(
    conn: AsyncConnection, summary: dict, *, robots: Robots | None = None
) -> None:
    """Phase 2: fetch descriptions for postings that lack a current one.

    Queries job_sources for rows whose description_version is NULL or stale,
    ordered by schedule_id and first_seen_at.
    Fetches pages in threads, batch-commits every DESCRIPTION_BATCH_SIZE."""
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
            conn, results[offset : offset + DESCRIPTION_BATCH_SIZE]
        )
        summary["descriptions_fetched"] += fetched
        summary["descriptions_failed"] += failed
    logger.info(
        "Phase 2 done: %d fetched, %d failed",
        summary["descriptions_fetched"],
        summary["descriptions_failed"],
    )


async def commit_description_batch(
    conn: AsyncConnection, batch: list[tuple]
) -> tuple[int, int]:
    """Write one batch of description results to the database and commit.
    Returns ``(fetched_count, failed_count)``.

    Collects all params in the loop, then executes at most 3 bulk statements
    (postings, ok stamps, fail stamps) instead of 2*N per-row awaits."""
    # Posting update arrays
    urls: list[str] = []
    descs: list[str] = []
    jts: list[str | None] = []
    els: list[str | None] = []
    wss: list[str | None] = []
    smins: list[float | None] = []
    smaxs: list[float | None] = []
    scurs: list[str | None] = []
    spers: list[str | None] = []
    myrs: list[int | None] = []
    sterms: list[str | None] = []
    spons: list[str | None] = []
    # Source stamp arrays
    ok_urls: list[str] = []
    ok_sids: list = []
    fail_urls: list[str] = []
    fail_sids: list = []

    fetched = 0
    failed = 0
    for row, described, error in batch:
        if described and described.page:
            facts = described.page.facts
            pay = facts.pay if facts else None
            urls.append(row.apply_url)
            descs.append(described.page.description)
            jts.append(_job_type(facts))
            els.append(_experience_level(facts))
            wss.append(_work_style(described, facts))
            smins.append(pay.low if pay else None)
            smaxs.append(pay.high if pay else None)
            scurs.append(pay.currency if pay else None)
            spers.append(pay.period if pay else None)
            myrs.append(facts.min_years if facts else None)
            sterms.append(facts.start_term if facts else None)
            spons.append(facts.sponsorship if facts else None)
            ok_urls.append(row.apply_url)
            ok_sids.append(row.schedule_id)
            fetched += 1
        else:
            fail_urls.append(row.apply_url)
            fail_sids.append(row.schedule_id)
            failed += 1
            logger.warning(
                "Description fetch failed for %s: %s",
                row.apply_url,
                error or "provider returned no description page",
            )

    if urls:
        await conn.execute(_BULK_UPDATE_POSTINGS, {
            "apply_urls": urls, "descriptions": descs,
            "job_types": jts, "experience_levels": els,
            "work_styles": wss,
            "salary_mins": smins, "salary_maxs": smaxs,
            "salary_currencies": scurs, "salary_periods": spers,
            "min_years": myrs, "start_terms": sterms,
            "sponsorships": spons,
        })
    if ok_urls:
        await conn.execute(_BULK_STAMP_OK, {
            "urls": ok_urls, "sids": ok_sids,
            "version": providers.PAGE_VERSION,
        })
    if fail_urls:
        await conn.execute(_BULK_STAMP_FAIL, {
            "urls": fail_urls, "sids": fail_sids,
        })
    await conn.commit()
    return fetched, failed
