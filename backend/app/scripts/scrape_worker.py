"""CLI entry for the backend-owned scraper worker.

Usage:
    uv run python -m app.scripts.scrape_worker              # one cycle
    uv run python -m app.scripts.scrape_worker --dry-run    # read every board, write nothing
    uv run python -m app.scripts.scrape_worker --full       # bypass stagger + fingerprint rest
    uv run python -m app.scripts.scrape_worker --workers 8  # readers per hiring system
    uv run python -m app.scripts.scrape_worker --metrics metrics.json --report summary.md

Prints the cycle's summary as JSON. Exits 1 only when the cycle as a whole
failed or a batch could not be written (`failure`): a few boards failing is
every cycle's lot, and a run that went red for them said nothing. scrape.yml runs it (KAN-1066) with
`--metrics`, the file the company-websites job reads, and `--report`, the
run's page in GitHub's Actions tab.
"""

from __future__ import annotations

import argparse
import asyncio
import datetime
import json
import logging
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.db import get_engine
from app.scraper.worker import BOARD_WORKERS, run_cycle

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)

# The boards whose published jobs have no `company_domain`, most jobs first:
# the scrape's `feed.without_domain`, read from the database. `tried` says the
# board's own address was checked and did not prove a website.
_WITHOUT_DOMAIN = text("""\
    SELECT ss.ats || '/' || ss.token AS board, ss.company,
           count(DISTINCT jp.id) AS roles,
           COALESCE(ss.site ? 'address', FALSE) AS tried
    FROM job_postings jp
    JOIN job_sources js ON js.apply_url = jp.apply_url
    JOIN scraper_schedules ss ON ss.id = js.schedule_id
    WHERE jp.status = 'published'
      AND jp.company_id IS NULL
      AND jp.added_by_student = FALSE
      AND jp.company_domain IS NULL
    GROUP BY ss.ats, ss.token, ss.company, ss.site
    ORDER BY roles DESC, board
""")


def failure(summary: dict) -> str | None:
    """Why the cycle failed, or None. A held lease is no failure: another
    cycle is doing the work. A batch that could not be written is one, of
    boards (phase 1) or of pages (phase 2): each phase goes on past it, but a
    board or a page read fails every cycle and a batch never should, so its
    error needs a person."""
    if summary.get("lease_lost"):
        return "the cycle lease was lost; the batches after it were not written"
    if summary.get("errors"):
        return f"{', '.join(summary['errors'])} failed; the log has the error"
    if batches := summary.get("batches_failed"):
        return f"{batches} batch{'es' if batches > 1 else ''} of boards could not be written; the log has the error"
    if batches := summary.get("page_batches_failed"):
        return f"{batches} batch{'es' if batches > 1 else ''} of pages could not be written; the log has the error"
    read = summary["boards_ok"] + summary["boards_missing"] + summary["boards_failed"]
    if read and summary["boards_failed"] * 2 > read:
        return f"{summary['boards_failed']} of {read} boards failed"
    return None


async def boards_without_domain(engine: AsyncEngine) -> list[dict]:
    async with engine.connect() as conn:
        rows = (await conn.execute(_WITHOUT_DOMAIN)).mappings().all()
        await conn.rollback()
    return [dict(row) for row in rows]


def report(summary: dict) -> str:
    """The cycle in a short Markdown table, for the run's page."""
    title = "Scraper worker cycle" + (" (dry run: nothing written)" if summary["dry_run"] else "")
    if summary.get("lease_held"):
        return f"### {title}\n\nAnother cycle held the lease, so this one read nothing.\n"
    seconds = summary.get("seconds", {})
    deferred = ", ".join(f"{ats} {n}" for ats, n in summary["boards_deferred"].items())
    slowed = ", ".join(f"{host} ({gap:g} s apart)" for host, gap in summary.get("slowed_hosts", {}).items())
    rows = [
        ("Boards due", summary.get("due_count", 0)),
        ("Boards read", f"{summary['boards_ok']} ({summary['boards_changed']} changed)"),
        ("Boards failed, missing", f"{summary['boards_failed']}, {summary['boards_missing']}"),
        ("Boards left for the next cycle", deferred or "none"),
        ("New boards from boards.csv", summary["synced"]),
        ("Jobs listed and kept", summary["jobs_scraped"]),
        ("Jobs added or changed", summary["jobs_changed"]),
        ("Pages due, read, failed", ", ".join(str(summary[f"descriptions_{part}"]) for part in ("due", "fetched", "failed"))),
        (
            "Pages held by a 429, left for lack of time",
            f"{summary['descriptions_held']}, {summary['descriptions_left']}",
        ),
        ("Jobs closed", summary["jobs_closed"]),
        ("Vectors, keywords", f"{summary['jobs_embedded']}, {summary['jobs_given_keywords']}"),
        ("Hosts slowed by a 429", slowed or "none"),
        (
            "Minutes: boards, pages, vectors, total",
            ", ".join(
                f"{seconds[part] / 60:.1f}" if part in seconds else "-"
                for part in ("boards", "pages", "vectors", "total")
            ),
        ),
    ]
    lines = [f"### {title}", "", "| | |", "|---|---|"]
    lines += [f"| {name} | {value} |" for name, value in rows]
    if why := failure(summary):
        lines += ["", f"**Failed:** {why}."]
    return "\n".join(lines) + "\n"


async def main(
    *,
    dry_run: bool = False,
    full: bool = False,
    workers: int = BOARD_WORKERS,
    per_system: int | None = None,
    metrics: Path | None = None,
    report_to: Path | None = None,
) -> int:
    engine = get_engine()
    try:
        summary = await run_cycle(
            engine, dry_run=dry_run, full=full, workers=workers, per_system=per_system
        )
        print(json.dumps(summary, indent=2, default=str))
        if metrics is not None:
            payload = {
                "scraped_at": datetime.datetime.now(tz=datetime.UTC).isoformat(),
                "worker": summary,
                "boards_without_domain": await boards_without_domain(engine),
            }
            metrics.parent.mkdir(parents=True, exist_ok=True)
            metrics.write_text(json.dumps(payload, indent=1, default=str) + "\n", encoding="utf-8")
    finally:
        await engine.dispose()
    if report_to is not None:
        with report_to.open("a", encoding="utf-8") as out:
            out.write(report(summary))
    if why := failure(summary):
        print(f"The cycle failed: {why}.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run one scraper worker cycle")
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Read every due board and roll back every write",
    )
    parser.add_argument(
        "--full", action="store_true", help="Bypass quiet board stagger and fingerprint rest"
    )
    parser.add_argument(
        "--workers", type=int, default=BOARD_WORKERS, choices=range(1, 65),
        metavar="N",
        help=f"Readers per hiring system (default: {BOARD_WORKERS})",
    )
    parser.add_argument(
        "--per-system", type=int, choices=range(1, 101), metavar="N",
        help="Read at most N due boards of each hiring system (default: all)",
    )
    parser.add_argument(
        "--metrics", type=Path,
        help="Write the summary and the boards without a website to this JSON file",
    )
    parser.add_argument(
        "--report", type=Path,
        help="Append the summary as a Markdown table to this file",
    )
    args = parser.parse_args()
    sys.exit(asyncio.run(main(
        dry_run=args.dry_run, full=args.full, workers=args.workers, per_system=args.per_system,
        metrics=args.metrics, report_to=args.report,
    )))
