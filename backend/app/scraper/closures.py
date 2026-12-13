"""Per-board source tracking and two-complete-read closure detection.

update_sources: upsert job_sources rows for one board's complete read.
detect_and_close: find jobs stale on every enabled board and close them,
with a surge guard against mass closures.
"""

from __future__ import annotations

import logging
import uuid

from sqlalchemy import case, func, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection

from app.models.scraper import Job_Source
from app.scraper.constants import MASS_CLOSE_FLOOR, MASS_CLOSE_SHARE

logger = logging.getLogger(__name__)

_sources = Job_Source.__table__

# One statement: identify stale jobs, count them against the surge guard, and
# close in a single snapshot.  The guard CTE gates the UPDATE: when it returns
# no rows (surge refused or nothing to close), the UPDATE touches nothing.
#
# NOT EXISTS instead of NOT IN: if `supported` ever returned a NULL apply_url,
# NOT IN would evaluate to UNKNOWN and close nothing silently.
_DETECT_AND_CLOSE_SQL = text("""\
WITH stale AS (
    SELECT js.apply_url
    FROM job_sources js
    JOIN scraper_schedules ss ON js.schedule_id = ss.id
    WHERE ss.enabled = TRUE
      AND ss.prior_read_at IS NOT NULL
      AND js.last_seen_at < ss.prior_read_at
),
supported AS (
    SELECT js.apply_url
    FROM job_sources js
    JOIN scraper_schedules ss ON js.schedule_id = ss.id
    WHERE ss.enabled = TRUE
      AND ss.prior_read_at IS NOT NULL
      AND js.last_seen_at >= ss.prior_read_at
),
to_close AS (
    SELECT DISTINCT s.apply_url FROM stale s
    WHERE NOT EXISTS (
        SELECT 1 FROM supported sup WHERE sup.apply_url = s.apply_url
    )
),
counts AS (
    SELECT
        (SELECT count(*) FROM job_postings
         WHERE apply_url IN (SELECT apply_url FROM to_close)
           AND company_id IS NULL
           AND status = 'published'
           AND added_by_student = FALSE) AS closing,
        (SELECT count(*) FROM job_postings
         WHERE company_id IS NULL
           AND status = 'published'
           AND added_by_student = FALSE) AS total
),
guard AS (
    SELECT closing, total FROM counts
    WHERE closing > 0
      AND (total <= :floor OR closing <= :share * total)
),
closed AS (
    UPDATE job_postings
    SET status = 'closed',
        closes_at = LEAST(COALESCE(closes_at, now()), now()),
        closed_reason = 'gone_from_board',
        updated_at = now()
    WHERE apply_url IN (SELECT apply_url FROM to_close)
      AND company_id IS NULL
      AND status = 'published'
      AND added_by_student = FALSE
      AND EXISTS (SELECT 1 FROM guard)
    RETURNING 1
)
SELECT
    (SELECT closing FROM counts) AS closing,
    (SELECT total FROM counts) AS total,
    (SELECT count(*) FROM closed) AS closed,
    EXISTS (SELECT 1 FROM guard) AS allowed
""")


async def update_sources(
    conn: AsyncConnection,
    schedule_id: uuid.UUID,
    postings: list[tuple[str, str]],
    *,
    inline_versions: dict[str, int] | None = None,
) -> None:
    """Upsert job_sources for one board's complete read.  Each tuple is
    ``(apply_url, external_id)``.  GREATEST prevents a stale retry from pushing
    last_seen_at backward; COALESCE keeps existing non-null external_id.

    An empty list is valid: the board returned nothing, so no source records
    update.  advance_reads still runs after this, moving prior_read_at forward,
    which makes every prior source for this board stale — the intended
    semantics of "the board listed nothing."
    """
    if not postings:
        return
    await bulk_update_sources(conn, [(schedule_id, postings, inline_versions)])


async def bulk_update_sources(
    conn: AsyncConnection,
    boards: list[tuple],
) -> None:
    """Upsert job_sources for many boards in one statement.

    *boards* is a list of ``(schedule_id, postings, inline_versions)`` tuples,
    one per board, or ``(schedule_id, postings, inline_versions, kept)``.
    Each board's postings are ``(apply_url, external_id)`` pairs.  ``kept``
    maps the apply URL of each posting the shortlist may keep to its stored
    form (``job_sources.posting``, KAN-1066): given, every listed posting's
    ``posting`` is set, NULL for one not kept; left out, ``posting`` is not
    touched.  Flattens all boards into one INSERT ... ON CONFLICT.
    """
    rows: list[dict] = []
    with_postings = any(len(board) > 3 for board in boards)
    for schedule_id, postings, inline_versions, *rest in boards:
        iv = inline_versions or {}
        kept = (rest[0] if rest else None) or {}
        for url, eid in postings:
            row = {
                "schedule_id": schedule_id,
                "apply_url": url,
                "external_id": eid,
                "description_version": iv.get(url),
                "description_fetched_at": func.now() if url in iv else None,
            }
            if with_postings:
                row["posting"] = kept.get(url)
            rows.append(row)
    if not rows:
        return
    # 8 bind parameters per row; asyncpg caps at 32,767.
    _SOURCES_BATCH = 3500
    for start in range(0, len(rows), _SOURCES_BATCH):
        chunk = rows[start : start + _SOURCES_BATCH]
        stmt = insert(_sources).values(chunk)
        newer = stmt.excluded.description_version > func.coalesce(
            _sources.c.description_version, -1
        )
        set_ = {
            "description_version": case(
                (newer, stmt.excluded.description_version),
                else_=_sources.c.description_version,
            ),
            "description_fetched_at": case(
                (newer, stmt.excluded.description_fetched_at),
                else_=_sources.c.description_fetched_at,
            ),
            "last_seen_at": func.greatest(
                _sources.c.last_seen_at, stmt.excluded.last_seen_at
            ),
            "external_id": func.coalesce(
                stmt.excluded.external_id, _sources.c.external_id
            ),
        }
        if with_postings:
            set_["posting"] = stmt.excluded.posting
        stmt = stmt.on_conflict_do_update(
            index_elements=[_sources.c.schedule_id, _sources.c.apply_url],
            set_=set_,
        )
        await conn.execute(stmt)


async def touch_unchanged_sources(
    conn: AsyncConnection, schedule_ids: list[uuid.UUID]
) -> None:
    """Bump last_seen_at for the sources an unchanged board still lists.

    Unchanged boards skip update_sources, but their jobs are still listed.
    Without this touch, last_seen_at freezes while advance_reads advances
    prior_read_at, and after two unchanged reads the closure detection
    falsely closes every job on those boards.

    Only the postings its last read listed (``last_seen_at`` at or after its
    ``last_read_at``; advance_reads moves that later in the same batch): the
    board is unchanged since that read. Touching every row the board ever
    listed kept a job it dropped open for as long as the board then stayed
    unchanged, since each touch made it look listed again (KAN-1066)."""
    if not schedule_ids:
        return
    await conn.execute(
        text(
            "UPDATE job_sources js SET last_seen_at = GREATEST(js.last_seen_at, now())"
            " FROM scraper_schedules ss"
            " WHERE js.schedule_id = ss.id AND js.schedule_id = ANY(:sids)"
            " AND (ss.last_read_at IS NULL OR js.last_seen_at >= ss.last_read_at)"
        ),
        {"sids": schedule_ids},
    )


async def detect_and_close(conn: AsyncConnection) -> int:
    """Find jobs stale on every enabled board and close them.  Returns count
    closed, or 0 when the surge guard refuses.

    One statement, one snapshot: the count, the guard check and the UPDATE
    share a single CTE chain, so no concurrent transaction can change the
    row set between the check and the close."""
    row = (
        await conn.execute(
            _DETECT_AND_CLOSE_SQL,
            {"floor": MASS_CLOSE_FLOOR, "share": MASS_CLOSE_SHARE},
        )
    ).one()

    closing, total, closed, allowed = row.closing, row.total, row.closed, row.allowed

    if closing and not allowed:
        logger.error(
            "Surge guard: refusing to close %d of %d published scraped jobs",
            closing,
            total,
        )
        return 0

    if closed:
        logger.info("Closed %d jobs gone from all boards", closed)
    return closed
