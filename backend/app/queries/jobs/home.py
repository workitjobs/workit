"""
Home's matches (KAN-425): Top Matches, the ones auto apply can fill, and the
Excellent Matches posting dates, from one scoring pass, kept per applicant
until something they depend on changes.

ONE PASS, NOT THREE. Home asked GET /jobs/recommended three times at once
(the top 12, the top 12 auto apply fills, and every recent Excellent Match a
page of 500 at a time), and the tracker scored a fourth. score_job_sets
picks every set's candidates in one statement and reads and scores each job
once, so each list is the one its own GET /jobs/recommended call returns.

THE DEFAULT SAVED FILTER NARROWS THEM (KAN-1104), with a fallback. When
the student's default saved filter picks anything, the same pass also scores
each list under it, and Home shows those lists when Top Matches under it
fill the list (`limit` jobs). Otherwise all three lists are every job's, so
a new student whose filter keeps few jobs still sees their best ones
(KAN-342). The three lists always come from one set of jobs, so the
Excellent Matches count describes what Top Matches drew from.

KEPT UNTIL IT GOES STALE (queries/jobs/kept.py has the key): the route
serves KEPT while the bank, the job postings, the applicant's Tracker and
their default saved filter are as they were, for at most
HOME_CACHE_SECONDS.
"""

import datetime

from sqlalchemy import and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.jobs import Job_Post
from app.queries.jobs.filters import AUTO_APPLY_SUPPORTED, JobFilters, matching
from app.queries.jobs.kept import Kept
from app.queries.jobs.recommendations import score_job_sets
from app.schemas.auth import AuthenticatedAccount
from app.schemas.jobs import HomeMatches
from app.services.bank import Bank

# How long a kept result may be served when nothing in its key changed.
HOME_CACHE_SECONDS = 600
# The most applicants kept at once; the least recently read goes first.
HOME_CACHE_SIZE = 256

KEPT: Kept[HomeMatches] = Kept(HOME_CACHE_SECONDS, HOME_CACHE_SIZE)


async def home_matches(
    db: AsyncSession,
    account: AuthenticatedAccount,
    bank: Bank,
    *,
    posted_within: int,
    min_match: int,
    limit: int,
    saved: JobFilters | None = None,
) -> HomeMatches:
    """Home's three lists from one scoring pass, under `saved` (the default
    saved filter's) when it fills Top Matches, else under every job. Checks
    no ownership: the route has."""
    since = datetime.datetime.now(datetime.UTC) - datetime.timedelta(days=posted_within)
    recent = Job_Post.posted_at >= since
    sets = {"top": None, "auto_apply": AUTO_APPLY_SUPPORTED, "recent": recent}
    narrowed = matching(saved) if saved is not None else []
    if narrowed:
        within = and_(*narrowed)
        sets |= {
            "saved_top": within,
            "saved_auto_apply": and_(within, AUTO_APPLY_SUPPORTED),
            "saved_recent": and_(within, recent),
        }
    scored = await score_job_sets(
        db,
        account,
        bank,
        # The tracked jobs (saved, applied and after) stay out, as GET
        # /jobs/recommended leaves them out for a signed-in applicant
        # (read_filters).
        JobFilters(tracked_by=account.id),
        sets,
    )
    # The saved filter's lists only when its Top Matches fill the list.
    use = "saved_" if narrowed and len(scored["saved_top"]) >= limit else ""
    return HomeMatches(
        top=scored[f"{use}top"][:limit],
        auto_apply=scored[f"{use}auto_apply"][:limit],
        strong_posted=[
            job.posted_at
            for job in scored[f"{use}recent"]
            if job.match >= min_match and job.posted_at
        ],
    )
