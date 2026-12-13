"""Build each job's row the way the scheduled scrape does (KAN-1066).

The scheduled scrape keeps a store (scraper/jobs.json): every posting with the
page read for it, and every board's logo, website and address. Each run it
carries a posting's stored page onto the fresh listing (`store.carry`), picks
the roles (`shortlist.pick`) and writes each as a feed row (`feed.row`). The
worker keeps the same things in its own tables (`job_sources.posting`,
`scraper_schedules.site`) and calls the same three functions, so a job's row
is the same whichever path wrote it: its level and job type from its title,
its work style from the company's other postings, its places from a page's
offices, its exact Workday date, one row for a Workday job on two careers
sites. Rebuilding those from job_postings' columns lost each of them.
"""

from __future__ import annotations

import datetime
import uuid
from collections.abc import Iterable
from dataclasses import replace
from pathlib import Path

from sqlalchemy import any_, literal, or_, select, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.ext.asyncio import AsyncConnection
from sqlalchemy.types import Text
from workit_scraper import feed, logos, store
from workit_scraper.polite import Robots
from workit_scraper.providers import PROVIDERS, Job
from workit_scraper.shortlist import classify_with_description, pick

from app.models.jobs import Job_Post
from app.schemas.jobs import JobListing
from app.services.location_resolver import LocationResolver
from app.services.role_resolver import RoleResolver

_jobs = Job_Post.__table__

# The checked websites (`logos.CHECKED_WEBSITES`) live beside the scraper
# package, not in it, so its installed copy has none: read them from the repo,
# as schedules.py reads boards.csv. A missing file fails here, at import,
# rather than giving every row without one a blank website.
CHECKED_CSV = Path(__file__).resolve().parents[3] / "scraper" / "checked_websites.csv"
logos.CHECKED_WEBSITES = logos.load_checked(CHECKED_CSV)


def may_keep(job: Job) -> bool:
    """Whether the shortlist can keep a listed posting: by its title, or, for a
    list that sends descriptions, by what its description says about experience
    (`classify_with_description`). Only these are stored and published; a
    posting's page is read only for one kept by its title, as in the scrape."""
    return bool(classify_with_description(job.title, job.description))


def posting_json(job: Job) -> dict:
    """`job_sources.posting`: the posting as the store writes it, without the
    dates job_sources holds in its own columns."""
    row = job.to_row()
    for derived in ("key", "first_seen_at", "last_seen_at"):
        row.pop(derived, None)
    return row


def stored_job(posting: dict, first_seen_at: datetime.datetime | None) -> Job:
    """A `job_sources` row's posting, dated as the store dates it."""
    job = Job.from_row(posting)
    return replace(job, first_seen_at=first_seen_at.isoformat() if first_seen_at else None)


def carry(fresh: Job, before: dict[str, Job], now: str) -> Job:
    """A freshly listed posting with what its stored self had: its page, and the
    title or date only that page gave (`store.carry`); first seen when it was."""
    old = before.get(fresh.key)
    return replace(
        store.carry(fresh, before),
        first_seen_at=old.first_seen_at if old and old.first_seen_at else now,
    )


Sites = dict[str, dict]


def site_maps(sites: Sites) -> tuple[dict, dict, dict]:
    """The store's `logos`, `websites` and `addresses` from each board's site,
    keyed by board key; a board's key is in a map only once that was read."""
    maps: tuple[dict, dict, dict] = ({}, {}, {})
    for key, site in sites.items():
        for found, name in zip(maps, ("logo", "website", "address"), strict=True):
            if name in site:
                found[key] = site[name]
    return maps


def listings(jobs: Iterable[Job], sites: Sites) -> list[JobListing]:
    """The feed rows for these postings, newest first, as `feed.write` writes
    them. `jobs` are every kept posting of the boards being written, so the
    roles are picked across them as one run picks them."""
    logo_of, website_of, address_of = site_maps(sites)
    roles = pick(list(jobs), is_new=lambda job: False)
    return [
        JobListing.model_validate(feed.row(role, logo_of, website_of, address_of))
        for role in roles
    ]


def read_site(
    ats: str, token: str, company: str, site: dict | None, robots: Robots
) -> dict | None:
    """The board's site with what it lacks read now, or None when nothing was
    read. A board with a job on the page needs its page read once for a logo
    and website (`logos.fetch`), and, with still no domain, its own address
    checked once (`logos.check_addresses`), as the scrape reads them after its
    boards. Blocking: run it in a thread, with the cycle's `Robots`, so these
    reads wait their turn behind the board reads of the same host."""
    key = f"{ats}/{token}"
    before = dict(site or {})
    found = dict(before)
    # A newer logo reader reads once more the boards an older one found no logo
    # on (`store.reread_missing_logos`).
    if found.get("logo_version", logos.VERSION) < logos.VERSION and found.get("logo") is None:
        found.pop("logo", None)
    found["logo_version"] = logos.VERSION
    logo_of, website_of, _ = site_maps({key: found})
    if logos.reads_logo(ats) and logos.needs_read(key, logo_of, website_of):
        read_logos, read_websites = logos.fetch([(ats, token, company)], robots)
        if key in read_logos:
            found["logo"] = read_logos[key]
        if key in read_websites:
            found["website"] = read_websites[key]
        logo_of, website_of, _ = site_maps({key: found})
    if (
        "address" not in found
        and logos.board_address(ats, token)
        and not feed.domain(key, logo_of, website_of)
    ):
        checked = logos.check_addresses([(ats, token, company)], robots)
        if key in checked:
            found["address"] = checked[key]
    return None if found == before else found


# ---------------------------------------------------------------------------
# Database: what is stored, and publishing
# ---------------------------------------------------------------------------

_STORED = text("""\
    SELECT js.posting, js.first_seen_at
    FROM job_sources js
    WHERE js.schedule_id = ANY(:sids) AND js.posting IS NOT NULL
""")

# The kept postings each board listed on its last read: a phase 2 page read
# rebuilds every row of its board, as a run picks the whole board at once.
_LISTED = text("""\
    SELECT js.posting, js.first_seen_at, ss.ats, ss.token, ss.site
    FROM job_sources js
    JOIN scraper_schedules ss ON ss.id = js.schedule_id
    WHERE js.schedule_id = ANY(:sids)
      AND js.posting IS NOT NULL
      AND ss.enabled
      AND (ss.last_read_at IS NULL OR js.last_seen_at >= ss.last_read_at)
""")


async def stored_postings(conn: AsyncConnection, schedule_ids: list[uuid.UUID]) -> dict[str, Job]:
    """Each stored posting of these boards, by its key, to carry pages from."""
    if not schedule_ids:
        return {}
    found = await conn.execute(_STORED, {"sids": schedule_ids})
    return {
        job.key: job
        for job in (stored_job(row.posting, row.first_seen_at) for row in found)
    }


async def _with_pages_kept(conn: AsyncConnection, jobs: list[Job]) -> list[Job]:
    """`jobs` without a posting whose page is not read yet while its job
    already has what a page gave (a description or pay).

    Such a job was written by the scheduled scrape, from the page its store
    kept, before the worker kept postings (or its posting was lost). Its list
    has no description (Greenhouse, Workday), so written now it would lose its
    description, pay, work style, place and date. It stays as it is until
    phase 2 reads its page, then its board is written whole (`republish`). A
    new posting has no such job and is written at once, as the scrape writes
    one whose page waits for the next run."""
    unread = [
        job.apply_url
        for job in jobs
        if job.page is None and (provider := PROVIDERS.get(job.ats)) and provider.job_url
    ]
    if not unread:
        return jobs
    held = set(
        await conn.scalars(
            select(_jobs.c.apply_url).where(
                _jobs.c.apply_url == any_(literal(unread, type_=ARRAY(Text))),
                _jobs.c.company_id.is_(None),
                or_(_jobs.c.description.is_not(None), _jobs.c.salary_min.is_not(None)),
            )
        )
    )
    return [job for job in jobs if job.apply_url not in held]


async def publish(
    conn: AsyncConnection,
    jobs: list[Job],
    sites: Sites,
    *,
    resolver: LocationResolver | None = None,
    role_resolver: RoleResolver | None = None,
) -> list[uuid.UUID]:
    """Write these kept postings' rows through `import_feed`, closing nothing:
    a job missing from them is evidence of nothing (closures.py closes).
    Returns the jobs it inserted or changed, which need a vector and keywords."""
    # Imported here: import_jobs imports this package's constants.
    from app.scripts.import_jobs import import_feed

    found = listings(await _with_pages_kept(conn, jobs), sites)
    if not found:
        return []
    report = await import_feed(
        conn, found, close_missing=False, resolver=resolver, role_resolver=role_resolver
    )
    return list(report.touched)


async def republish(
    conn: AsyncConnection,
    schedule_ids: list[uuid.UUID],
    *,
    resolver: LocationResolver | None = None,
    role_resolver: RoleResolver | None = None,
) -> list[uuid.UUID]:
    """Write every row of these boards again from their stored postings, after
    phase 2 stored a page for some of them."""
    if not schedule_ids:
        return []
    jobs: list[Job] = []
    sites: Sites = {}
    for row in await conn.execute(_LISTED, {"sids": list(set(schedule_ids))}):
        jobs.append(stored_job(row.posting, row.first_seen_at))
        sites[f"{row.ats}/{row.token}"] = row.site or {}
    return await publish(conn, jobs, sites, resolver=resolver, role_resolver=role_resolver)
