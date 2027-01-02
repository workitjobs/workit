"""Orchestrate one scrape cycle: sync catalog, read boards and batch-write
results, enrich descriptions and close stale jobs.

Architecture (plan rev 2):
- Each hiring system is its own lane (KAN-1066): its own queue of due boards,
  least recently read first, and up to BOARD_WORKERS reader tasks that read
  them over the network in threads, compare fingerprints in memory and put
  results on a results queue.  No database access.  A lane with a budget
  (`Provider.budget_s`: Workday's 12 minutes) starts no board once it has run
  out, and no board's read goes on past READS_SECONDS; the rest stay due,
  first in line next cycle.
- 1 writer task collects results, batches them (BATCH_BOARDS or BATCH_SECONDS)
  and writes each batch in one transaction: each changed board's kept postings
  with their stored pages carried, built into rows by the scraper's own code
  (rows.py, KAN-1066) and written by import_feed; update_sources, bulk
  schedule updates and a task-log INSERT.  A batch that fails is rolled back
  and the next one is written; only a lost lease stops the writer.
- A cycle lease (D5) prevents two workers from running at the same time.
- After the lease is released, the cycle's new and changed jobs get their
  vectors and Tailor's keywords, as the scheduled import gives its own.
"""

from __future__ import annotations

import asyncio
import datetime
import logging
import time
import uuid
from concurrent.futures import Executor, ThreadPoolExecutor
from dataclasses import dataclass, field

from sqlalchemy import bindparam, select, update
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from workit_scraper.board_read import BoardRead, ReadStatus, read_board
from workit_scraper.polite import Robots
from workit_scraper.providers import PROVIDERS, Board, Incomplete, Job, fetch
from workit_scraper.scheduling import fingerprint as compute_fingerprint

from app.models.job_roles import Job_Role
from app.models.locations import Country, State
from app.models.scraper import Scraper_Schedule
from app.scraper import rows
from app.scraper.closures import (
    bulk_update_sources,
    detect_and_close,
    touch_unchanged_sources,
)
from app.scraper.descriptions import fetch_descriptions
from app.scraper.schedules import (
    advance_fingerprint,
    advance_reads,
    bulk_record_failure,
    bulk_record_missing,
    lease_held,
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

_schedules = Scraper_Schedule.__table__


# A board returning more listings than this is treated as failed.
MAX_BOARD_LISTINGS = 5000

# Readers per hiring system's lane (`_lanes`), as the scrape's MAX_IN_FLIGHT is
# per lane. One shared queue of four let a Workday hold, or Lever's one-second
# Crawl-delay, keep every reader from Greenhouse.
BOARD_WORKERS = 4
# Threads the lanes' readers share, at most.
MAX_READ_THREADS = 64

# No board's read goes on past this, counted from phase 1's start, and no lane
# starts a board after it: a read that pages stops at its next page and the
# board is left for the next cycle (`_ReadsUntil`), as the scrape's
# READS_UNTIL_S stops one. A lane's budget only stopped it starting boards, so
# on the first worker dry run (2026-12-14) three Workday boards of some 2,100
# postings, started near the budget's end and slowed by Workday's 429s to a
# request every 4 seconds, read for 46 minutes past it. Above every
# `Provider.budget_s` (12 minutes); every lane without one ended within 9.
READS_SECONDS = 15 * 60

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
    # The postings the shortlist may keep, as listed now (`rows.may_keep`).
    kept: list[Job] = field(default_factory=list)
    all_postings: list[tuple[str, str]] = field(default_factory=list)
    # The board's site with what it lacked read now; None when nothing was.
    site: dict | None = None
    boards_s: float = 0.0
    fingerprint: str | None = None
    unchanged: bool = False
    error: str | None = None
    started_at: datetime.datetime | None = None
    finished_at: datetime.datetime | None = None


class _OutOfTime(Incomplete):
    """A board read that READS_SECONDS stopped: evidence of nothing, and no
    failure of the board's."""


class _ReadsUntil:
    """The cycle's `Robots` for board reads, whose `pace` ends a read once
    *until* (`time.monotonic`) has passed, as the scrape's `__main__._Until`
    does. `read_board` paces a board's first request, and a reader that pages
    (`Provider.paged`) paces each page after it, so a read stops at its next
    request; `read_board` turns the error into a failed read, which the reader
    leaves for the next cycle. Pacing is the cycle's `Robots` itself: this
    only ever stops a read, never speeds one up."""

    def __init__(self, robots: Robots, until: float) -> None:
        self.robots, self.until = robots, until

    def allows(self, url: str) -> bool:
        return self.robots.allows(url)

    def pace(self, url: str) -> None:
        if time.monotonic() > self.until:
            raise _OutOfTime("out of time: the cycle's board reads ended")
        self.robots.pace(url)


# ---------------------------------------------------------------------------
# Pure helpers (preserved from the old worker)
# ---------------------------------------------------------------------------


def read_board_listing(board: Board, robots: Robots | None = None) -> tuple[BoardRead, list[Job], float]:
    """Read one board's listing and keep what the shortlist may keep (phase 1):
    by its title, or by a description its list sent (`rows.may_keep`).

    Pages a list does not send are read in phase 2.  Blocking: run in a
    thread.  Returns ``(result, kept_jobs, boards_s)``."""
    if robots is None:
        robots = Robots()
    t0 = time.monotonic()
    result = read_board(board, robots)
    boards_s = time.monotonic() - t0
    if result.status is not ReadStatus.OK:
        return result, [], boards_s
    kept = [job for job in result.jobs if rows.may_keep(job)]
    return result, kept, boards_s


# ---------------------------------------------------------------------------
# Reader (network only, no database)
# ---------------------------------------------------------------------------


async def _reader(
    queue: asyncio.Queue,
    results: asyncio.Queue,
    robots: Robots,
    *,
    executor: Executor | None = None,
    deadline: float | None = None,
    deferred: list | None = None,
    read_sites: bool = True,
    reads_until: float | None = None,
) -> None:
    """Take boards from *queue*, read them over the network, put _Read results
    on *results*.  Runs until it gets None from the queue (sentinel).

    Past *deadline* (`time.monotonic`) it starts no board: each one left joins
    *deferred* with no result, so its schedule stays as it was and the board is
    due, and first in its lane, next cycle. A retry is a new start, so a board
    that failed past it is not read again. Past *reads_until* (READS_SECONDS) a
    read in progress stops at its next request and the board joins *deferred*
    too: the cycle's clock stopped it, not the board. With *read_sites* False
    (a dry run) no board's site is read."""
    loop = asyncio.get_running_loop()
    reading = _ReadsUntil(robots, reads_until) if reads_until is not None else robots

    def leave(schedule) -> None:
        if deferred is not None:
            deferred.append(schedule)

    while True:
        schedule = await queue.get()
        if schedule is None:
            break
        if deadline is not None and time.monotonic() > deadline:
            leave(schedule)
            continue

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
        out_of_time = False
        for attempt in range(2):
            try:
                result, jobs, boards_s = await loop.run_in_executor(
                    executor, read_board_listing, board, reading
                )
                error = None
            except Exception as exc:
                result, jobs, boards_s, error = None, None, 0.0, str(exc)[:200]
                out_of_time = isinstance(exc, _OutOfTime)
            else:
                out_of_time = isinstance(result.error, _OutOfTime)
            if out_of_time:
                break

            # Decide whether to retry: a retry is a new start, so none once
            # the lane may start no board. Three Workday boards cut short
            # by a slowed host were read again from the start, and each ran
            # twice as long (2026-12-14).
            if attempt == 0 and (deadline is None or time.monotonic() <= deadline):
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

        if out_of_time:
            logger.info(
                "Board %s/%s: out of time after %.0fs, left for the next cycle",
                schedule.ats, schedule.token, (finished_at - started_at).total_seconds(),
            )
            leave(schedule)
            continue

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
        if len(jobs) > MAX_BOARD_LISTINGS:
            error = f"oversized: {len(jobs)} listings (max {MAX_BOARD_LISTINGS})"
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

        all_postings = [(job.apply_url, job.external_id) for job in result.jobs]

        # A board with a job on the page needs its logo and website, read
        # once (rows.read_site). A failure there never fails the board.
        site = None
        if jobs and read_sites:
            try:
                site = await loop.run_in_executor(
                    executor,
                    rows.read_site,
                    schedule.ats,
                    schedule.token,
                    schedule.company,
                    schedule.site,
                    robots,
                )
            except Exception:
                logger.warning(
                    "Board %s/%s: its site could not be read",
                    schedule.ats, schedule.token, exc_info=True,
                )

        logger.info(
            "Board %s/%s: %d of %d postings kept (%d with a page), %.1fs%s",
            schedule.ats,
            schedule.token,
            len(jobs),
            len(result.jobs),
            sum(1 for job in jobs if job.page),
            boards_s,
            " [unchanged]" if unchanged else "",
        )

        await results.put(_Read(
            schedule=schedule,
            status="done",
            kept=[] if unchanged else jobs,
            all_postings=[] if unchanged else all_postings,
            site=site,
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
    lease_id: uuid.UUID | None,
    holder: str,
    touched: list[uuid.UUID],
    dry_run: bool = False,
) -> bool:
    """Write one batch of board results in a single transaction (D7).
    The jobs it inserts or changes join *touched*, for their vectors. A dry
    run writes the batch and rolls it back, with no lease to renew, so its
    summary counts what a cycle would write.

    Returns True when the batch was written, False when it was rolled back:
    the lease was lost (H2, `lease_lost`, and the writer stops) or the
    transaction failed (`batches_failed`, and the writer goes on). Either way
    its boards count as failed and keep their schedules, so they are due next
    cycle."""
    # Snapshot counts before any writes so the exception handler can restore
    # them exactly, even when the exception fires before any increment ran.
    _ok_before = summary["boards_ok"]
    _unchanged_before = summary["boards_unchanged"]
    _missing_before = summary["boards_missing"]
    _failed_before = summary["boards_failed"]
    _scraped_before = summary["jobs_scraped"]

    _touched_before = len(touched)

    try:
        # 1. Changed boards only (D2): each kept posting gets back the page
        #    stored for it (rows.carry), and their rows are built and written
        #    as the scheduled scrape builds them (rows.publish, KAN-1066).
        changed = [r for r in batch if r.status == "done" and not r.unchanged]
        before = await rows.stored_postings(conn, [r.schedule.id for r in changed])
        now = datetime.datetime.now(tz=datetime.UTC).isoformat()
        kept = {
            r.schedule.id: [rows.carry(job, before, now) for job in r.kept]
            for r in changed
        }
        sites = {
            f"{r.schedule.ats}/{r.schedule.token}": r.site or r.schedule.site or {}
            for r in changed
        }
        # Listed now and stored before, but no longer kept: its new title
        # left the shortlist, and the scrape closes it as filtered out.
        stored = {job.apply_url for job in before.values()}
        still = {job.apply_url for jobs in kept.values() for job in jobs}
        unkept = {
            url for r in changed for url, _ in r.all_postings
            if url in stored and url not in still
        }
        touched.extend(
            await rows.publish(
                conn,
                [job for jobs in kept.values() for job in jobs],
                sites,
                resolver=resolver,
                role_resolver=role_resolver,
                unkept=unkept,
            )
        )

        # 2. update_sources for changed boards only (D2), one INSERT for all:
        #    every listed posting, and each kept one stored with its page.
        source_boards = [
            (
                r.schedule.id,
                r.all_postings,
                {job.apply_url: job.page.version for job in kept[r.schedule.id] if job.page},
                {job.apply_url: rows.posting_json(job) for job in kept[r.schedule.id]},
            )
            for r in changed
            if r.all_postings
        ]
        await bulk_update_sources(conn, source_boards)

        # 2c. Each board's site read now (rows.read_site), changed or not.
        sites_read = [
            {"b_id": r.schedule.id, "b_site": r.site} for r in batch if r.site is not None
        ]
        if sites_read:
            await conn.execute(
                update(_schedules)
                .where(_schedules.c.id == bindparam("b_id"))
                .values(site=bindparam("b_site", type_=_schedules.c.site.type)),
                sites_read,
            )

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
                summary["jobs_scraped"] += len(r.kept)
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

        # 5. Renew cycle lease (H2). A dry run holds none.
        if not dry_run and not await renew_lease(conn, lease_id, holder):
            logger.error("Lease lost: another process took it; aborting batch")
            await conn.rollback()
            # Restore pre-batch counts (same as the except handler).
            summary["boards_ok"] = _ok_before
            summary["boards_unchanged"] = _unchanged_before
            summary["boards_missing"] = _missing_before
            summary["boards_failed"] = _failed_before + len(batch)
            summary["jobs_scraped"] = _scraped_before
            summary["lease_lost"] = True
            del touched[_touched_before:]
            return False

        # 6. Commit, or roll back a dry run's batch.
        if dry_run:
            await conn.rollback()
        else:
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
        summary["batches_failed"] += 1
        del touched[_touched_before:]
        return False


async def _drain_results(
    results: asyncio.Queue, summary: dict
) -> None:
    """Consume remaining results so readers unblock on the bounded queue.

    Called when the writer stops early (the lease was lost).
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
    lease_id: uuid.UUID | None,
    holder: str,
    touched: list[uuid.UUID],
    dry_run: bool = False,
) -> None:
    """Collect reader results, batch them and write each batch (D7).

    Batches when BATCH_BOARDS results are collected or BATCH_SECONDS have
    elapsed since the batch started, whichever comes first.

    **A batch that fails is rolled back and the next one is written**: its
    boards keep their schedules and are read again next cycle, and the run
    fails (`batches_failed`) so a person reads the error. The writer once
    stopped at any failed batch and counted every later board failed: on the
    first worker dry run (2026-12-14) one bad row in the task log did that
    seven seconds in, and a real cycle would have written nothing more for
    the hour. **Only a lost lease stops it** (H2): another cycle has the
    boards, and anything written after would race it."""
    batch: list[_Read] = []
    batch_start = time.monotonic()

    async def flush() -> bool:
        """Write the batch. False once the lease is lost: the writer stops."""
        nonlocal batch, batch_start
        if not batch:
            return True
        await _write_batch(
            conn,
            batch,
            summary,
            resolver=resolver,
            role_resolver=role_resolver,
            lease_id=lease_id,
            holder=holder,
            touched=touched,
            dry_run=dry_run,
        )
        batch = []
        batch_start = time.monotonic()
        return not summary.get("lease_lost")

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


def _lanes(due: list) -> dict[str, list]:
    """The due boards by hiring system, each lane least recently read first (a
    board never read before all others), as the scrape orders `Store.to_read`:
    a lane that runs out of time leaves its most recently read boards, which
    are first in line next cycle."""
    lanes: dict[str, list] = {}
    for schedule in due:
        lanes.setdefault(schedule.ats, []).append(schedule)
    never = datetime.datetime.min.replace(tzinfo=datetime.UTC)
    for boards in lanes.values():
        boards.sort(key=lambda row: (row.last_read_at or never, row.token))
    return lanes


async def run_cycle(
    engine: AsyncEngine,
    *,
    dry_run: bool = False,
    full: bool = False,
    workers: int = BOARD_WORKERS,
    per_system: int | None = None,
) -> dict:
    """One full worker cycle.  Returns a summary dict.

    Takes an *engine* (not a connection) because readers use no database and
    the writer opens its own connection.

    A *dry_run* reads every due board as a cycle does, writes each batch and
    rolls it back, and writes nothing else: no new board from boards.csv, no
    lease (it stops if a cycle holds one), no site or page read, no closure
    (those follow the batches it undid) and no vector. Its summary counts what the
    cycle would write, and how many pages are due.

    *per_system* reads at most that many due boards of each hiring system,
    for a PR's dry run; the rest stay due."""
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
        "batches_failed": 0,
        "page_batches_failed": 0,
        "boards_changed": 0,
        "jobs_scraped": 0,
        "descriptions_due": 0,
        "descriptions_fetched": 0,
        "descriptions_failed": 0,
        "descriptions_held": 0,
        "descriptions_left": 0,
        "jobs_closed": 0,
        "jobs_embedded": 0,
        "jobs_given_keywords": 0,
        "boards_deferred": {},
        "jobs_changed": 0,
        "errors": [],
        "seconds": {},
        "dry_run": dry_run,
    }
    began = time.monotonic()
    # The jobs this cycle inserted or changed: each needs a vector and keywords.
    touched: list[uuid.UUID] = []

    async with engine.connect() as conn:
        # 1. Catalog diff + schedule read + db_now (D6, H4). A dry run adds
        #    no board: `synced` counts the ones it would add.
        all_rows, new_count, db_now = await sync_catalog_diff(
            conn, write=not dry_run
        )
        summary["synced"] = new_count

        # 2. Take cycle lease (D5). A dry run takes none, but stops when a
        #    cycle holds it: its batches would wait on that cycle's rows.
        lease_id = None
        if dry_run:
            held = await lease_held(conn)
            await conn.rollback()
        else:
            lease_id = await take_lease(conn, holder)
            held = lease_id is None
        if held:
            logger.warning("Another cycle is running; exiting")
            await conn.rollback()
            summary["lease_held"] = True
            return summary
        await conn.commit()

        # 3. Select due schedules (D6).
        due = select_due_from_rows(all_rows, db_now, full=full)
        if per_system is not None:
            due = [row for lane in _lanes(due).values() for row in lane[:per_system]]
        summary["due_count"] = len(due)
        if dry_run:
            logger.info(
                "Dry run: reading %d boards; every write is rolled back", len(due)
            )

    # From here the lease is held. Everything runs inside try/finally so
    # the lease is released even when _build_resolvers or the read/write
    # phase crashes (finding #5: 30-min lockout prevention).
    try:
        # 4. Build resolvers once (D9).
        async with engine.connect() as conn:
            resolver, role_resolver = await _build_resolvers(conn)
            await conn.commit()

        # 5. Read boards in parallel, one lane per hiring system (D4, D8,
        #    KAN-1066), write batches (D7).
        results_queue: asyncio.Queue = asyncio.Queue(maxsize=BATCH_BOARDS * 2)
        robots = Robots()
        lanes = _lanes(due)
        queues: list[asyncio.Queue] = []
        reader_tasks = []
        deferred: list = []
        started = time.monotonic()
        reads_until = started + READS_SECONDS
        executor = ThreadPoolExecutor(
            max(1, min(MAX_READ_THREADS, workers * len(lanes))),
            thread_name_prefix="board-reader",
        )
        for ats, boards in lanes.items():
            lane: asyncio.Queue = asyncio.Queue()
            for schedule in boards:
                lane.put_nowait(schedule)
            readers = min(workers, len(boards))
            # Sentinel per reader so each one stops.
            for _ in range(readers):
                lane.put_nowait(None)
            queues.append(lane)
            provider = PROVIDERS.get(ats)
            budget = provider.budget_s if provider else None
            # No lane starts a board after READS_SECONDS, budget or not.
            deadline = min(started + budget, reads_until) if budget is not None else reads_until
            reader_tasks += [
                asyncio.create_task(
                    _reader(
                        lane,
                        results_queue,
                        robots,
                        executor=executor,
                        deadline=deadline,
                        deferred=deferred,
                        read_sites=not dry_run,
                        reads_until=reads_until,
                    )
                )
                for _ in range(readers)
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
                    touched=touched,
                    dry_run=dry_run,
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

            executor.shutdown(wait=False)
            for schedule in deferred:
                by_lane = summary["boards_deferred"]
                by_lane[schedule.ats] = by_lane.get(schedule.ats, 0) + 1
            if deferred:
                logger.info(
                    "Out of time, left for the next cycle: %s", summary["boards_deferred"]
                )
            drained = 0
            unread = []
            for lane in queues:
                while not lane.empty():
                    if (item := lane.get_nowait()) is not None:  # not a sentinel
                        unread.append(item)
            for item in unread:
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
        summary["seconds"]["boards"] = round(time.monotonic() - began, 1)

        # 6. Description enrichment (phase 2).
        #    Renew the lease first: phase 1 may have taken long enough for
        #    it to expire, and another worker could have taken it.
        pages_began = time.monotonic()
        async with engine.connect() as conn:
            if dry_run:
                await fetch_descriptions(conn, summary, dry_run=True)
                await conn.rollback()
            elif not summary.get("lease_lost"):
                if not await renew_lease(conn, lease_id, holder):
                    await conn.rollback()
                    summary["lease_lost"] = True
                    logger.warning("Lease lost before phase 2; skipping")
                else:
                    await conn.commit()
                    try:
                        await fetch_descriptions(
                            conn,
                            summary,
                            robots=robots,
                            resolver=resolver,
                            role_resolver=role_resolver,
                            touched=touched,
                        )
                    except Exception:
                        await conn.rollback()
                        summary["errors"].append("pages")
                        logger.exception(
                            "Description enrichment failed; continuing to closures"
                        )
            summary["seconds"]["pages"] = round(time.monotonic() - pages_began, 1)

            # 7. Closure detection.  Always run when the lease is ours:
            #    a job removed in cycle N needs closures in cycle N+1 even
            #    when every board fingerprint-matches (advance_reads still
            #    moved the timestamps that make the job stale).
            if dry_run:
                logger.info("Dry run: closures follow the writes it undid; skipped")
            elif summary.get("lease_lost"):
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
        if lease_id is not None:
            async with engine.connect() as conn:
                try:
                    await release_lease(conn, lease_id, holder)
                    await conn.commit()
                except Exception:
                    logger.exception("Failed to release lease; it will expire")

    # What 429s did to this cycle's pace (fetch.slowed): each host that
    # answered one, and the gap its requests kept by the end.
    summary["slowed_hosts"] = fetch.slowed()
    summary["jobs_changed"] = len(set(touched))

    # 9. Vectors and Tailor's keywords for this cycle's new and changed jobs,
    #    after the lease is released, as the scheduled import does after its
    #    commit (app/scripts/import_jobs.py): never retried, each pass commits
    #    its own batches, and a failure here undoes nothing written above.
    if touched and not dry_run:
        vectors_began = time.monotonic()
        await _embed_and_read_keywords(engine, touched, summary)
        summary["seconds"]["vectors"] = round(time.monotonic() - vectors_began, 1)

    summary["seconds"]["total"] = round(time.monotonic() - began, 1)
    return summary


async def _embed_and_read_keywords(
    engine: AsyncEngine, touched: list[uuid.UUID], summary: dict
) -> None:
    """The scheduled import's two passes after its commit, on this cycle's
    jobs only: the backlog is the backfills' (import_jobs.py's docstring)."""
    from app.scripts.import_jobs import (
        KEYWORDS_PER_RUN,
        _embed_jobs,
        _extract_keywords,
    )
    from app.services.models import get_small_llm

    ids = list(dict.fromkeys(touched))
    async with engine.connect() as conn:
        try:
            summary["jobs_embedded"] = await _embed_jobs(conn, ids=ids)
        except Exception:
            logger.warning("Embedding failed after the cycle committed", exc_info=True)
        try:
            summary["jobs_given_keywords"] = await _extract_keywords(
                conn, get_small_llm(), limit=KEYWORDS_PER_RUN, ids=ids
            )
        except Exception:
            logger.warning("Keyword extraction failed after the cycle committed", exc_info=True)


