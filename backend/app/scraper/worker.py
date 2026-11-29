"""Orchestrate one scrape cycle: sync catalog, read boards and batch-write
results, enrich descriptions and close stale jobs.

Architecture (plan rev 2):
- 4 async reader tasks pull boards from an asyncio.Queue, read them over the
  network via to_thread, compare fingerprints in memory and put results on a
  results queue.  No database access.
- 1 writer task collects results, batches them (BATCH_BOARDS or BATCH_SECONDS)
  and writes each batch in one transaction: import_feed for changed boards,
  update_sources, bulk schedule updates and a task-log INSERT.
- A cycle lease (D5) prevents two workers from running at the same time.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import datetime
import logging
import time
import uuid
from dataclasses import dataclass, field

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from workit_scraper import providers
from workit_scraper.board_read import BoardRead, ReadStatus, read_board
from workit_scraper.polite import Robots
from workit_scraper.providers import PROVIDERS, Board, Job
from workit_scraper.scheduling import fingerprint as compute_fingerprint
from workit_scraper.shortlist import classify

from app.models.job_roles import Job_Role
from app.models.locations import Country, State
from app.schemas.jobs import JobListing
from app.scraper.closures import (
    bulk_update_sources,
    detect_and_close,
    touch_unchanged_sources,
)
from app.scraper.schedules import (
    advance_fingerprint,
    advance_reads,
    bulk_record_failure,
    bulk_record_missing,
    release_lease,
    renew_lease,
    select_due_from_rows,
    sync_catalog_diff,
    take_lease,
)
from app.scraper.tasks import bulk_log_tasks
from app.services.location_resolver import LocationResolver
from app.services.role_resolver import RoleResolver

logger = logging.getLogger(__name__)

# Same work_style mapping as feed.py.
_WORK_STYLE = {"Remote": "remote", "Hybrid": "hybrid", "On site": "onsite"}

# A board returning more listings than this is treated as failed.
MAX_BOARD_LISTINGS = 5000

# Phase 2: description enrichment.
MAX_DESCRIPTIONS_PER_CYCLE = 500
DESCRIPTION_BATCH_SIZE = 50
DESCRIPTION_WORKERS = 8
BOARD_WORKERS = 4
MAX_DESCRIPTION_ATTEMPTS = 3

# Batch writer (D7).
BATCH_BOARDS = 50
BATCH_SECONDS = 60

# Transient errors worth one retry in _reader.
TRANSIENT_RETRY_DELAY = 2.0
_TRANSIENT_REASONS = frozenset({"timeout", "connection", "incomplete"})

# Sentinel value placed on the results queue after all readers finish.
_SENTINEL = object()


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _Read:
    """One board's read result, produced by a reader and consumed by the writer."""

    schedule: object  # the schedule row from the initial SELECT
    status: str  # "done", "failed", or "missing"
    listings: list[JobListing] = field(default_factory=list)
    all_postings: list[tuple[str, str]] = field(default_factory=list)
    inline_urls: list[str] = field(default_factory=list)
    boards_s: float = 0.0
    fingerprint: str | None = None
    unchanged: bool = False
    error: str | None = None
    started_at: datetime.datetime | None = None
    finished_at: datetime.datetime | None = None


# ---------------------------------------------------------------------------
# Pure helpers (preserved from the old worker)
# ---------------------------------------------------------------------------


def read_board_listing(board: Board, robots: Robots | None = None) -> tuple[BoardRead, list[Job], float]:
    """Read one board's listing and filter by title only (phase 1).

    Descriptions are fetched separately in phase 2.  Blocking: run in a
    thread.  Returns ``(result, kept_jobs, boards_s)``."""
    if robots is None:
        robots = Robots()
    t0 = time.monotonic()
    result = read_board(board, robots)
    boards_s = time.monotonic() - t0
    if result.status is not ReadStatus.OK:
        return result, [], boards_s
    kept = [job for job in result.jobs if classify(job.title)]
    return result, kept, boards_s


def job_to_listing(job, company: str) -> JobListing:
    """Convert a provider's Job object into a JobListing for import_feed."""
    facts = job.page.facts if job.page else None
    pay = facts.pay if facts else None

    return JobListing(
        id=job.apply_url,
        title=job.title,
        company=company,
        apply_url=job.apply_url,
        experience_level=_experience_level(facts),
        work_style=_work_style(job, facts),
        location=job.location,
        location_label=None,
        posted_at=job.posted_at,
        logo_url=None,
        company_domain=None,
        description=job.page.description if job.page else None,
        job_type=_job_type(facts),
        salary=None,
        salary_min=pay.low if pay else None,
        salary_max=pay.high if pay else None,
        salary_currency=pay.currency if pay else None,
        salary_period=pay.period if pay else None,
        min_years_experience=facts.min_years if facts else None,
        start_term=facts.start_term if facts else None,
        sponsorship=facts.sponsorship if facts else None,
    )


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


# ---------------------------------------------------------------------------
# Reader (network only, no database)
# ---------------------------------------------------------------------------


async def _reader(
    queue: asyncio.Queue,
    results: asyncio.Queue,
    robots: Robots,
) -> None:
    """Take boards from *queue*, read them over the network, put _Read results
    on *results*.  Runs until it gets None from the queue (sentinel)."""
    while True:
        schedule = await queue.get()
        if schedule is None:
            break

        started_at = datetime.datetime.now(tz=datetime.UTC)
        provider = PROVIDERS.get(schedule.ats)
        if provider is None:
            await results.put(_Read(
                schedule=schedule,
                status="failed",
                error=f"unknown provider: {schedule.ats}",
                started_at=started_at,
                finished_at=datetime.datetime.now(tz=datetime.UTC),
            ))
            continue

        board = Board(schedule.ats, schedule.token, schedule.company)

        # Read the board, retrying once on transient errors (timeout,
        # connection reset, incomplete page).
        result = jobs = boards_s = error = None
        for attempt in range(2):
            try:
                result, jobs, boards_s = await asyncio.to_thread(
                    read_board_listing, board, robots
                )
                error = None
            except Exception as exc:
                result, jobs, boards_s, error = None, None, 0.0, str(exc)[:200]

            # Decide whether to retry.
            if attempt == 0:
                is_transient = False
                if error is not None:
                    # Python-level exception: check the message.
                    is_transient = any(t in error.lower() for t in _TRANSIENT_REASONS)
                elif result is not None and result.status is ReadStatus.FAILED:
                    is_transient = result.reason in _TRANSIENT_REASONS

                if is_transient:
                    logger.info(
                        "Board %s/%s: transient failure, retrying in %.0fs",
                        schedule.ats, schedule.token, TRANSIENT_RETRY_DELAY,
                    )
                    await asyncio.sleep(TRANSIENT_RETRY_DELAY)
                    continue
            break

        finished_at = datetime.datetime.now(tz=datetime.UTC)

        # Exception on both attempts.
        if error is not None:
            await results.put(_Read(
                schedule=schedule,
                status="failed",
                error=error,
                boards_s=boards_s or 0.0,
                started_at=started_at,
                finished_at=finished_at,
            ))
            continue

        if result.status is ReadStatus.MISSING:
            logger.info("Board %s/%s: not found", schedule.ats, schedule.token)
            await results.put(_Read(
                schedule=schedule,
                status="missing",
                boards_s=boards_s,
                started_at=started_at,
                finished_at=finished_at,
            ))
            continue

        if result.status is not ReadStatus.OK:
            reason = f"{result.reason}: {result.error}" if result.error else result.reason
            logger.warning(
                "Board %s/%s unread: %s", schedule.ats, schedule.token, reason
            )
            await results.put(_Read(
                schedule=schedule,
                status="failed",
                error=reason,
                boards_s=boards_s,
                started_at=started_at,
                finished_at=finished_at,
            ))
            continue

        # Oversized board guard.
        listings = [job_to_listing(job, schedule.company) for job in jobs]
        if len(listings) > MAX_BOARD_LISTINGS:
            error = f"oversized: {len(listings)} listings (max {MAX_BOARD_LISTINGS})"
            logger.warning("Board %s/%s: %s", schedule.ats, schedule.token, error)
            await results.put(_Read(
                schedule=schedule,
                status="failed",
                error=error,
                boards_s=boards_s,
                started_at=started_at,
                finished_at=finished_at,
            ))
            continue

        # Compute fingerprint for hot boards (D1).
        has_kept = bool(jobs)
        if has_kept or schedule.has_kept:
            fp = compute_fingerprint(job.external_id for job in jobs)
        else:
            fp = None

        # Compare fingerprint to decide unchanged (D2, D8).
        unchanged = (
            fp is not None
            and schedule.fingerprint is not None
            and fp == schedule.fingerprint
        )

        inline_urls = [
            job.apply_url
            for job in jobs
            if job.page and job.page.version == providers.PAGE_VERSION
        ]

        all_postings = [(job.apply_url, job.external_id) for job in result.jobs]

        logger.info(
            "Board %s/%s: %d of %d postings kept (%d inline), %.1fs%s",
            schedule.ats,
            schedule.token,
            len(jobs),
            len(result.jobs),
            len(inline_urls),
            boards_s,
            " [unchanged]" if unchanged else "",
        )

        await results.put(_Read(
            schedule=schedule,
            status="done",
            listings=[] if unchanged else listings,
            all_postings=[] if unchanged else all_postings,
            inline_urls=[] if unchanged else inline_urls,
            boards_s=boards_s,
            fingerprint=fp,
            unchanged=unchanged,
            started_at=started_at,
            finished_at=finished_at,
        ))


# ---------------------------------------------------------------------------
# Writer (single connection, batch transactions)
# ---------------------------------------------------------------------------


async def _write_batch(
    conn: AsyncConnection,
    batch: list[_Read],
    summary: dict,
    *,
    resolver: LocationResolver,
    role_resolver: RoleResolver,
    lease_id: uuid.UUID,
    holder: str,
) -> bool:
    """Write one batch of board results in a single transaction (D7).

    Returns True on success, False if the lease was lost (H2) or the
    transaction failed."""
    # Snapshot counts before any writes so the exception handler can restore
    # them exactly, even when the exception fires before any increment ran.
    _ok_before = summary["boards_ok"]
    _unchanged_before = summary["boards_unchanged"]
    _missing_before = summary["boards_missing"]
    _failed_before = summary["boards_failed"]
    _scraped_before = summary["jobs_scraped"]

    try:
        # 1. import_feed for changed boards only (D2).
        changed = [r for r in batch if r.status == "done" and not r.unchanged]
        if changed:
            all_listings: list[JobListing] = []
            for r in changed:
                all_listings.extend(r.listings)

            if all_listings:
                # Deduplicate by apply_url (H6): keep the listing with more data
                # (description_version set > unset, i.e. has description).
                seen: dict[str, JobListing] = {}
                for listing in all_listings:
                    existing = seen.get(listing.apply_url)
                    if existing is None or (listing.description and not existing.description):
                        seen[listing.apply_url] = listing
                all_listings = list(seen.values())

                from app.scripts.import_jobs import import_feed

                await import_feed(
                    conn,
                    all_listings,
                    close_missing=False,
                    resolver=resolver,
                    role_resolver=role_resolver,
                )

        # 2. update_sources for changed boards only (D2), one INSERT for all.
        source_boards = [
            (
                r.schedule.id,
                r.all_postings,
                {url: providers.PAGE_VERSION for url in r.inline_urls},
            )
            for r in changed
            if r.all_postings
        ]
        await bulk_update_sources(conn, source_boards)

        # 2b. Touch last_seen_at for unchanged boards.
        unchanged = [r for r in batch if r.status == "done" and r.unchanged]
        if unchanged:
            await touch_unchanged_sources(
                conn, [r.schedule.id for r in unchanged]
            )

        # 3. Bulk schedule updates.
        done_ids: list = []
        fp_pairs: list[tuple] = []
        missing_boards: list[tuple] = []
        failed_boards: list[tuple] = []
        for r in batch:
            if r.status == "done":
                done_ids.append(r.schedule.id)
                if r.fingerprint is not None:
                    fp_pairs.append((r.schedule.id, r.fingerprint))
                summary["boards_ok"] += 1
                if r.unchanged:
                    summary["boards_unchanged"] += 1
                summary["jobs_scraped"] += len(r.listings)
            elif r.status == "missing":
                missing_boards.append((r.schedule.id, r.schedule.missing_at))
                summary["boards_missing"] += 1
            elif r.status == "failed":
                failed_boards.append((r.schedule.id, r.schedule.consecutive_failures))
                summary["boards_failed"] += 1

        # One UPDATE for all done boards, one for all fingerprints,
        # one or two for missing, one for failed.
        await advance_reads(conn, done_ids)
        await advance_fingerprint(conn, fp_pairs)
        await bulk_record_missing(conn, missing_boards)
        await bulk_record_failure(conn, failed_boards)

        # 4. Bulk task log INSERT (D4, H3).
        task_rows = []
        for r in batch:
            task_rows.append({
                "schedule_id": r.schedule.id,
                "status": "done" if r.status in ("done", "missing") else "failed",
                "started_at": r.started_at,
                "finished_at": r.finished_at,
                "boards_s": r.boards_s if r.boards_s is not None else None,
                "error": r.error,
            })
        await bulk_log_tasks(conn, task_rows)

        # 5. Renew cycle lease (H2).
        if not await renew_lease(conn, lease_id, holder):
            logger.error("Lease lost: another process took it; aborting batch")
            await conn.rollback()
            # Restore pre-batch counts (same as the except handler).
            summary["boards_ok"] = _ok_before
            summary["boards_unchanged"] = _unchanged_before
            summary["boards_missing"] = _missing_before
            summary["boards_failed"] = _failed_before + len(batch)
            summary["jobs_scraped"] = _scraped_before
            summary["lease_lost"] = True
            return False

        # 6. Commit.
        await conn.commit()
        return True

    except Exception:
        board_keys = [f"{r.schedule.ats}/{r.schedule.token}" for r in batch]
        logger.exception(
            "Batch write failed for %d boards: %s",
            len(batch),
            ", ".join(board_keys),
        )
        try:
            await conn.rollback()
        except Exception:
            logger.exception("Rollback also failed")
        # Restore pre-batch counts and charge the whole batch to boards_failed.
        summary["boards_ok"] = _ok_before
        summary["boards_unchanged"] = _unchanged_before
        summary["boards_missing"] = _missing_before
        summary["boards_failed"] = _failed_before + len(batch)
        summary["jobs_scraped"] = _scraped_before
        return False


async def _drain_results(
    results: asyncio.Queue, summary: dict
) -> None:
    """Consume remaining results so readers unblock on the bounded queue.

    Called when the writer stops early (lease lost, transaction failure).
    Without this, readers block on ``results.put()`` and
    ``asyncio.gather`` on the reader tasks never returns."""
    keys: list[str] = []
    while True:
        item = await results.get()
        if item is _SENTINEL:
            break
        keys.append(f"{item.schedule.ats}/{item.schedule.token}")
    if keys:
        summary["boards_failed"] += len(keys)
        logger.warning(
            "Writer stopped early; discarded %d unwritten board results: %s",
            len(keys),
            ", ".join(keys),
        )


async def _writer(
    conn: AsyncConnection,
    results: asyncio.Queue,
    summary: dict,
    *,
    resolver: LocationResolver,
    role_resolver: RoleResolver,
    lease_id: uuid.UUID,
    holder: str,
) -> None:
    """Collect reader results, batch them and write each batch (D7).

    Batches when BATCH_BOARDS results are collected or BATCH_SECONDS have
    elapsed since the batch started, whichever comes first."""
    batch: list[_Read] = []
    batch_start = time.monotonic()

    async def flush() -> bool:
        nonlocal batch, batch_start
        if not batch:
            return True
        ok = await _write_batch(
            conn,
            batch,
            summary,
            resolver=resolver,
            role_resolver=role_resolver,
            lease_id=lease_id,
            holder=holder,
        )
        batch = []
        batch_start = time.monotonic()
        return ok

    while True:
        # Wait for the next result, with a timeout so we flush partial batches.
        remaining = max(0.1, BATCH_SECONDS - (time.monotonic() - batch_start))
        try:
            item = await asyncio.wait_for(results.get(), timeout=remaining)
        except TimeoutError:
            # Timeout: flush the partial batch.
            if not await flush():
                await _drain_results(results, summary)
                return
            continue

        if item is _SENTINEL:
            break

        batch.append(item)

        if len(batch) >= BATCH_BOARDS and not await flush():
            await _drain_results(results, summary)
            return

    # Final flush (the last partial batch).
    await flush()


# ---------------------------------------------------------------------------
# Resolver construction (D9)
# ---------------------------------------------------------------------------


async def _build_resolvers(
    conn: AsyncConnection,
) -> tuple[LocationResolver, RoleResolver]:
    """Build LocationResolver and RoleResolver once per cycle (D9)."""
    countries = set((await conn.scalars(select(Country.code))).all())
    states = {
        row.code: row.name
        for row in await conn.execute(select(State.code, State.name))
    }
    resolver = await asyncio.to_thread(LocationResolver, countries, states)

    job_roles = {
        row.slug: row.name
        for row in await conn.execute(select(Job_Role.slug, Job_Role.name))
    }
    role_resolver = RoleResolver(job_roles)

    return resolver, role_resolver


# ---------------------------------------------------------------------------
# Main cycle
# ---------------------------------------------------------------------------


async def run_cycle(
    engine: AsyncEngine,
    *,
    dry_run: bool = False,
    full: bool = False,
    workers: int = BOARD_WORKERS,
) -> dict:
    """One full worker cycle.  Returns a summary dict.

    Takes an *engine* (not a connection) because readers use no database and
    the writer opens its own connection."""
    if workers < 1:
        raise ValueError(f"workers must be >= 1, got {workers}")

    holder = f"worker-{uuid.uuid4().hex[:8]}"
    summary: dict = {
        "worker": holder,
        "synced": 0,
        "boards_ok": 0,
        "boards_unchanged": 0,
        "boards_missing": 0,
        "boards_failed": 0,
        "boards_changed": 0,
        "jobs_scraped": 0,
        "descriptions_fetched": 0,
        "descriptions_failed": 0,
        "jobs_closed": 0,
        "dry_run": dry_run,
    }

    async with engine.connect() as conn:
        # 1. Catalog diff + schedule read + db_now (D6, H4).
        all_rows, new_count, db_now = await sync_catalog_diff(conn)
        summary["synced"] = new_count

        # 2. Take cycle lease (D5).
        lease_id = await take_lease(conn, holder)
        if lease_id is None:
            logger.warning("Another cycle is running; exiting")
            await conn.rollback()
            summary["lease_held"] = True
            return summary
        await conn.commit()

        # 3. Select due schedules (D6).
        due = select_due_from_rows(all_rows, db_now, full=full)

        if dry_run:
            await release_lease(conn, lease_id, holder)
            await conn.commit()
            logger.info(
                "Dry run: would process %d boards; nothing was written", len(due)
            )
            summary["due_count"] = len(due)
            return summary

    # From here the lease is held. Everything runs inside try/finally so
    # the lease is released even when _build_resolvers or the read/write
    # phase crashes (finding #5: 30-min lockout prevention).
    try:
        # 4. Build resolvers once (D9).
        async with engine.connect() as conn:
            resolver, role_resolver = await _build_resolvers(conn)
            await conn.commit()

        # 5. Read boards in parallel (D4, D8), write batches (D7).
        input_queue: asyncio.Queue = asyncio.Queue()
        results_queue: asyncio.Queue = asyncio.Queue(maxsize=BATCH_BOARDS * 2)

        for schedule in due:
            input_queue.put_nowait(schedule)
        # Sentinel per reader so each one stops.
        for _ in range(workers):
            input_queue.put_nowait(None)

        robots = Robots()

        reader_tasks = [
            asyncio.create_task(_reader(input_queue, results_queue, robots))
            for _ in range(workers)
        ]

        async with engine.connect() as write_conn:
            writer_task = asyncio.create_task(
                _writer(
                    write_conn,
                    results_queue,
                    summary,
                    resolver=resolver,
                    role_resolver=role_resolver,
                    lease_id=lease_id,
                    holder=holder,
                )
            )

            # Wait for all readers to finish.
            reader_results = await asyncio.gather(
                *reader_tasks, return_exceptions=True
            )

            # H1: drain the input queue for boards no reader picked up (crash).
            for exc in reader_results:
                if isinstance(exc, BaseException):
                    logger.error("Reader crashed: %s", exc)

            drained = 0
            while not input_queue.empty():
                item = input_queue.get_nowait()
                if item is None:
                    continue  # skip sentinels
                await results_queue.put(_Read(
                    schedule=item,
                    status="failed",
                    error="reader crashed",
                    started_at=datetime.datetime.now(tz=datetime.UTC),
                    finished_at=datetime.datetime.now(tz=datetime.UTC),
                ))
                drained += 1
            if drained:
                logger.warning("Drained %d unread boards as failed", drained)

            # Signal the writer that all results are in.
            await results_queue.put(_SENTINEL)
            await writer_task

            # Count changed vs unchanged from the results the writer processed.
            summary["boards_changed"] = (
                summary["boards_ok"] - summary["boards_unchanged"]
            )

        # 6. Description enrichment (phase 2).
        #    Skip when the lease was lost: another worker owns the cycle.
        async with engine.connect() as conn:
            if not summary.get("lease_lost"):
                try:
                    await _fetch_descriptions(conn, summary, robots=robots)
                except Exception:
                    await conn.rollback()
                    logger.exception(
                        "Description enrichment failed; continuing to closures"
                    )

            # 7. Closure detection.  Always run when the lease is ours:
            #    a job removed in cycle N needs closures in cycle N+1 even
            #    when every board fingerprint-matches (advance_reads still
            #    moved the timestamps that make the job stale).
            if summary.get("lease_lost"):
                logger.warning(
                    "Skipping closures: lease was lost mid-cycle"
                )
            elif summary["boards_ok"] > 0:
                summary["jobs_closed"] = await detect_and_close(conn)
                await conn.commit()
            else:
                logger.info("No boards read; skipping closure detection")

    finally:
        # 8. Release cycle lease (always, even on crash).
        async with engine.connect() as conn:
            try:
                await release_lease(conn, lease_id, holder)
                await conn.commit()
            except Exception:
                logger.exception("Failed to release lease; it will expire")

    return summary


# ---------------------------------------------------------------------------
# Phase 2: description enrichment (unchanged from the old worker)
# ---------------------------------------------------------------------------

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


async def _fetch_descriptions(conn: AsyncConnection, summary: dict, *, robots: Robots | None = None) -> None:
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
        fetched, failed = await _commit_description_batch(
            conn, results[offset : offset + DESCRIPTION_BATCH_SIZE]
        )
        summary["descriptions_fetched"] += fetched
        summary["descriptions_failed"] += failed
    logger.info(
        "Phase 2 done: %d fetched, %d failed",
        summary["descriptions_fetched"],
        summary["descriptions_failed"],
    )


async def _commit_description_batch(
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
