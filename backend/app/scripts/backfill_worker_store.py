"""Copy the scheduled scrape's store into the worker's empty columns, once,
when scrape.yml switches to the worker (KAN-1066).

    uv run python -m app.scripts.backfill_worker_store ../scraper/jobs.json [--dry-run]

The worker keeps what the scrape kept in `jobs.json` in two columns
(`44bba7e46be1`), and both start empty. Without this, the first cycles read
every company's site again and hold every job the scrape wrote until its page
is read again (`rows._with_pages_kept`): some 39,000 pages at about 1,100 a
cycle, four days. It copies:

- each posting the shortlist may keep (`rows.may_keep`) of a board in the
  catalog, page and all, into `job_sources`: `posting`, the page's
  `description_version`, and the earlier first-seen and later last-seen
  date. A posting the worker never listed gets its row, as a cycle would
  give it one.
- each board's logo, website and address into `scraper_schedules.site`, in
  the form `rows.read_site` writes.

It fills only what is empty, in one transaction, and refuses (exit 2,
nothing written) once the worker has kept a posting of its own, which is
newer than the store, or while a cycle holds the lease. scrape.yml runs it
before the worker's cycle when a manual run sets `backfill`, with the
store the last scheduled scrape saved.
"""

from __future__ import annotations

import argparse
import asyncio
import datetime
import json
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from workit_scraper import store as scrape_store

from app.db import get_engine
from app.scraper import rows
from app.scraper.schedules import lease_held

BATCH = 5000

# A row with no posting (SQL NULL, or the JSON null the first worker cycles
# wrote, `rows.KEPT`) is filled; one the worker keeps is left as it is.
_POSTINGS = text(f"""\
    INSERT INTO job_sources AS js
        (schedule_id, apply_url, external_id, posting, description_version,
         description_fetched_at, first_seen_at, last_seen_at)
    SELECT ss.id, v.url, v.external_id, CAST(v.posting AS jsonb), v.version,
           CASE WHEN v.version IS NOT NULL THEN now() END,
           COALESCE(v.first_seen_at, now()), COALESCE(v.last_seen_at, now())
    FROM unnest(
        CAST(:ats AS text[]), CAST(:tokens AS text[]), CAST(:urls AS text[]),
        CAST(:external_ids AS text[]), CAST(:postings AS text[]),
        CAST(:versions AS smallint[]), CAST(:firsts AS timestamptz[]),
        CAST(:lasts AS timestamptz[])
    ) AS v(ats, token, url, external_id, posting, version, first_seen_at, last_seen_at)
    JOIN scraper_schedules ss ON ss.ats = v.ats AND ss.token = v.token
    ON CONFLICT (schedule_id, apply_url) DO UPDATE SET
        posting = EXCLUDED.posting,
        description_version = COALESCE(js.description_version, EXCLUDED.description_version),
        description_fetched_at = COALESCE(js.description_fetched_at, EXCLUDED.description_fetched_at),
        first_seen_at = LEAST(js.first_seen_at, EXCLUDED.first_seen_at),
        last_seen_at = GREATEST(js.last_seen_at, EXCLUDED.last_seen_at)
    WHERE ({rows.KEPT}) IS NOT TRUE
    RETURNING (xmax = 0) AS inserted, js.description_version IS NOT NULL AS paged
""")

_SITES = text("""\
    UPDATE scraper_schedules ss SET site = CAST(v.site AS jsonb)
    FROM unnest(CAST(:ats AS text[]), CAST(:tokens AS text[]), CAST(:sites AS text[]))
        AS v(ats, token, site)
    WHERE ss.ats = v.ats AND ss.token = v.token AND ss.site IS NULL
""")


class Refused(Exception):
    """The backfill would mix the store into newer data; nothing written."""


def _when(value: str | None) -> datetime.datetime | None:
    return datetime.datetime.fromisoformat(value) if value else None


def postings(store: scrape_store.Store) -> list[dict]:
    """The store's postings the shortlist may keep, one per board and URL."""
    found: dict[tuple[str, str, str], dict] = {}
    for job in store.jobs:
        key = (job.ats, job.token, job.apply_url)
        if key in found or not rows.may_keep(job):
            continue
        found[key] = {
            "ats": job.ats,
            "token": job.token,
            "url": job.apply_url,
            "external_id": job.external_id,
            "posting": json.dumps(rows.posting_json(job)),
            "version": job.page.version if job.page else None,
            "first": _when(job.first_seen_at),
            "last": _when(job.last_seen_at),
        }
    return list(found.values())


def sites(store: scrape_store.Store) -> dict[str, dict]:
    """Each board's site from the store's maps: a key is present once read,
    its value None when nothing was found, as `rows.site_maps` reads them."""
    found: dict[str, dict] = {}
    maps = (("logo", store.logos), ("website", store.websites), ("address", store.addresses))
    for name, values in maps:
        for key, value in values.items():
            found.setdefault(key, {"logo_version": store.logos_version})[name] = value
    return found


async def backfill(conn: AsyncConnection, store: scrape_store.Store) -> dict:
    """Write the store into the empty columns, in the caller's transaction."""
    if await lease_held(conn):
        raise Refused("a cycle holds the lease")
    if await conn.scalar(text(f"SELECT EXISTS (SELECT 1 FROM job_sources js WHERE {rows.KEPT})")):
        raise Refused("the worker already keeps postings of its own, newer than the store")
    counts = {"postings_in_store": 0, "sources_filled": 0, "sources_added": 0, "with_page": 0, "sites": 0}
    found = postings(store)
    counts["postings_in_store"] = len(found)
    for start in range(0, len(found), BATCH):
        chunk = found[start : start + BATCH]
        written = await conn.execute(
            _POSTINGS,
            {
                "ats": [p["ats"] for p in chunk],
                "tokens": [p["token"] for p in chunk],
                "urls": [p["url"] for p in chunk],
                "external_ids": [p["external_id"] for p in chunk],
                "postings": [p["posting"] for p in chunk],
                "versions": [p["version"] for p in chunk],
                "firsts": [p["first"] for p in chunk],
                "lasts": [p["last"] for p in chunk],
            },
        )
        for row in written:
            counts["sources_added" if row.inserted else "sources_filled"] += 1
            counts["with_page"] += row.paged
    by_board = sites(store)
    keys = list(by_board)
    for start in range(0, len(keys), BATCH):
        chunk = [key.split("/", 1) for key in keys[start : start + BATCH]]
        written = await conn.execute(
            _SITES,
            {
                "ats": [ats for ats, _ in chunk],
                "tokens": [token for _, token in chunk],
                "sites": [json.dumps(by_board[f"{ats}/{token}"]) for ats, token in chunk],
            },
        )
        counts["sites"] += written.rowcount
    return counts


async def main(path: Path, *, dry_run: bool = False) -> int:
    loaded = scrape_store.load(path)
    if loaded is None:
        print(f"No store at {path}: nothing to copy.", file=sys.stderr)
        return 2
    engine = get_engine()
    try:
        async with engine.connect() as conn:
            try:
                counts = await backfill(conn, loaded)
            except Refused as why:
                await conn.rollback()
                print(f"Refused, nothing written: {why}.", file=sys.stderr)
                return 2
            if dry_run:
                await conn.rollback()
            else:
                await conn.commit()
    finally:
        await engine.dispose()
    print(json.dumps({"store_scraped_at": loaded.scraped_at, "dry_run": dry_run, **counts}, indent=2))
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("store", type=Path, help="the scraper's jobs.json")
    parser.add_argument("--dry-run", action="store_true", help="write it all, then roll back")
    args = parser.parse_args()
    sys.exit(asyncio.run(main(args.store, dry_run=args.dry_run)))
