"""
How long WorkIt keeps each kind of data, and the purge that enforces it
(KAN-482). RETENTION is the one place a period lives: the daily job
(app/scripts/purge_old_data.py, run by .github/workflows/retention-purge.yml)
reads it, and the privacy policy's retention section quotes the same
numbers (KAN-474). Change a period here and in the policy together.

A rule can keep the rows of WorkIt's own developers (keep_developers,
KAN-1048): the accounts on DESKTOP_APP_DEVELOPERS, matched as deps.listed
matches them, by sign-in email or account id. The purge reads the list from
its own environment, so the workflow passes it; with no list it keeps no
one's rows.

The purge logs and returns how many rows it deleted per table, never their
contents. A table that does not exist yet is skipped, so a rule can be set
before its table ships (fill_events, KAN-476).

Closed job postings have a purge of their own (purge_closed_postings,
KAN-1117), after the rules: only a scraped posting closed for longer than
JOB_POSTING_RETENTION_DAYS (default 60) goes, and only when no student's work
names it. It deletes in batches, each its own commit with a pause after it,
so one run never spends Supabase's disk I/O budget at once. A posting names
no one, so the privacy policy does not quote its period.
"""

import asyncio
import datetime
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings


@dataclass(frozen=True)
class Rule:
    table: str
    # The row's age: a timestamptz column, or a date column (date=True).
    column: str
    days: int
    # Extra SQL condition a row must also meet to be deleted.
    where: str | None = None
    date: bool = False
    # The column naming the row's account: rows of an account on
    # DESKTOP_APP_DEVELOPERS are never deleted (KAN-1048).
    keep_developers: str | None = None


RETENTION: tuple[Rule, ...] = (
    # Fix reports, with or without an account (those sent before KAN-369
    # named no one): 1 year.
    Rule("fill_reports", "created_at", 365),
    # AI usage counters only enforce daily limits: 30 days.
    Rule("ai_usage_counters", "day", 30, date=True),
    # Notifications the student has read: 90 days. Unread ones stay.
    Rule("notifications", "created_at", 90, where="read_at IS NOT NULL"),
    # Fill events (KAN-476's fill numbers): 90 days. Skipped until the
    # table exists; KAN-476 makes sure it has a created_at timestamptz.
    Rule("fill_events", "created_at", 90),
    # The extension's per-account daily write counts (KAN-478) only enforce
    # daily caps, as the AI counters do: 30 days.
    Rule("daily_counts", "day", 30, date=True),
    # The Model route's daily counts (KAN-723) only enforce the Usage cap;
    # 90 days of them show how use grows (W13). A developer's are kept: they
    # have no cap, and their counts show what the team's testing spends of
    # the providers' free tiers (KAN-1048; the policy says so).
    Rule("model_usage", "day", 90, date=True, keep_developers="applicant_id"),
    # The desktop app's one-time sign-in codes (KAN-723) live 5 minutes, and
    # each new sign-in deletes those over an hour old; this catches the rest.
    Rule("app_sign_ins", "created_at", 1),
    # Its web view's hand-over codes (D36) live 60 seconds, and each new one
    # deletes those over an hour old; this catches the rest.
    Rule("web_view_codes", "created_at", 1),
    # app_sessions has no rule on purpose: a row names a Supabase session
    # WorkIt made (an id, its account and who holds it, no content) and
    # lives as long as that session, which has no end date; deleting it
    # would make the app sign in again. It goes with the account.
    # Uninstall survey answers (KAN-471), which name no account: 1 year.
    Rule("uninstall_answers", "created_at", 365),
    # The notice send log (KAN-483), an address per campaign with no account
    # link: 1 year, past any campaign's re-run. email_suppressions has no
    # rule on purpose: SES compliance means a bounced or complaining address
    # is never mailed again, so it is kept (docs/email-sending.md).
    Rule("email_sends", "sent_at", 365),
    # Site tokens for the Rules table (KAN-756) live minutes; a day keeps a
    # morning's for a look at a burst.
    Rule("rules_tokens", "created_at", 1),
    # The Rules table's fetch log (KAN-756), for anomaly review and tracing a
    # leaked table: 90 days, as fill events.
    Rule("rules_fetches", "created_at", 90),
    # The log of each upload's reading (KAN-898): which reader, why the
    # parser's, the time and counts, no resume text. 90 days shows how often
    # the model fails (KAN-806); the account's delete cascades it sooner.
    Rule("resume_readings", "created_at", 90),
    # The AI call log (KAN-439): each hour's model calls by feature, model
    # and account, with their tokens, no prompt or reply. 90 days, as the
    # reading log; the account's delete cascades its rows sooner.
    # ai_model_limits has no rule on purpose: one row per model, the latest
    # limits its provider sent, naming no account.
    Rule("ai_calls", "hour", 90),
    # apply_reports (KAN-837, WorkIt Auto Apply's Send report) has no rule on
    # purpose: the privacy policy says a report is kept until its problem is
    # fixed, and the team then deletes it (DELETE /admin/apply-reports/{id}).
)


def _condition(rule: Rule) -> str:
    condition = f"{rule.column} < :cutoff"
    if rule.where:
        condition += f" AND ({rule.where})"
    if rule.keep_developers:
        condition += (
            " AND NOT EXISTS (SELECT 1 FROM applicant_profiles p"
            f" WHERE p.id = {rule.table}.{rule.keep_developers}"
            " AND (lower(p.email) = ANY(:developers) OR p.id::text = ANY(:developers)))"
        )
    return condition


def _cutoff(rule: Rule, now: datetime.datetime) -> datetime.datetime | datetime.date:
    cutoff = now - datetime.timedelta(days=rule.days)
    return cutoff.date() if rule.date else cutoff


async def purge(
    db: AsyncSession, *, now: datetime.datetime | None = None, dry_run: bool = False
) -> dict[str, int | None]:
    """Delete every row past its period and flush; the caller commits, except
    that purge_closed_postings commits each of its batches. Returns the count
    per table (None for a table that does not exist). A dry run counts the
    rows it would delete and deletes nothing."""
    now = now or datetime.datetime.now(datetime.UTC)
    counts: dict[str, int | None] = {}
    for rule in RETENTION:
        exists = await db.scalar(text("SELECT to_regclass(:t) IS NOT NULL"), {"t": rule.table})
        if not exists:
            counts[rule.table] = None
            continue
        params: dict = {"cutoff": _cutoff(rule, now)}
        if rule.keep_developers:
            params["developers"] = get_settings().developers
        if dry_run:
            sql = f"SELECT count(*) FROM {rule.table} WHERE {_condition(rule)}"
            counts[rule.table] = await db.scalar(text(sql), params)
        else:
            sql = f"DELETE FROM {rule.table} WHERE {_condition(rule)}"
            counts[rule.table] = (await db.execute(text(sql), params)).rowcount
    await db.flush()
    counts["job_postings"] = await purge_closed_postings(db, now=now, dry_run=dry_run)
    return counts


# Every foreign key to job_postings, by what a delete does to its rows. A
# posting a KEEPS row names is never deleted: those rows are a student's
# work (an application, saved or sent, with its answers and events; a
# tailored resume, which RESTRICT would refuse anyway; a sent resume; a
# tailored bullet). The GOES rows describe the posting itself and cascade
# with it. tests/test_retention.py fails when a new foreign key is in neither.
KEEPS: tuple[tuple[str, str], ...] = (
    ("job_applications", "job_id"),
    ("built_resumes", "job_posting_id"),
    ("sent_resumes", "job_posting_id"),
    ("bank_bullet_variants", "job_posting_id"),
)
GOES: tuple[str, ...] = ("job_locations", "job_role_tags", "posting_teams")

# Postings a batch deletes, each with its cascades and index entries (the
# embedding's HNSW, the search's GIN): one statement, one commit.
POSTING_BATCH = 500
# The pause after each batch, so the deletes spread out instead of spending
# Supabase's disk I/O budget in one burst (the project ran out of it once).
POSTING_PAUSE_S = 2.0
# The most one run deletes; the next day's run takes the rest.
POSTING_MAX_PER_RUN = 20_000


def _stale_posting() -> str:
    """The SQL condition for a deletable posting, on alias jp: scraped (no
    company, no recruiter, not added by a student), closed before :cutoff and
    untouched since, and named by no KEEPS row."""
    unreferenced = "".join(
        f" AND NOT EXISTS (SELECT 1 FROM {table} r WHERE r.{column} = jp.id)" for table, column in KEEPS
    )
    return (
        "jp.status = 'closed' AND jp.closes_at < :cutoff AND jp.updated_at < :cutoff"
        " AND jp.company_id IS NULL AND jp.posted_by_recruiter_id IS NULL"
        " AND jp.added_by_student = FALSE" + unreferenced
    )


async def purge_closed_postings(
    db: AsyncSession,
    *,
    now: datetime.datetime,
    dry_run: bool = False,
    days: int | None = None,
    batch: int = POSTING_BATCH,
    pause_s: float = POSTING_PAUSE_S,
    max_rows: int = POSTING_MAX_PER_RUN,
) -> int:
    """Delete scraped postings closed for more than *days* (default
    JOB_POSTING_RETENTION_DAYS) that no student's work names, in batches of
    *batch*, committing each and pausing *pause_s* after it, at most
    *max_rows* a run. Returns how many it deleted; a dry run counts how many
    it would delete (all of them, past *max_rows* too) and deletes nothing.

    It commits, unlike the rules: the rows the rules deleted go with the
    first batch. A posting still listed or reopened is never closed long
    enough to qualify, so the purge never deletes an open posting."""
    days = get_settings().job_posting_retention_days if days is None else days
    params = {"cutoff": now - datetime.timedelta(days=days)}
    if dry_run:
        return await db.scalar(text(f"SELECT count(*) FROM job_postings jp WHERE {_stale_posting()}"), params)
    # SKIP LOCKED: a posting the import or a student holds right now waits for
    # the next run instead of stalling this one.
    delete = text(
        "DELETE FROM job_postings WHERE id IN ("
        f" SELECT jp.id FROM job_postings jp WHERE {_stale_posting()}"
        " ORDER BY jp.closes_at LIMIT :batch FOR UPDATE SKIP LOCKED)"
    )
    deleted = 0
    while deleted < max_rows:
        size = min(batch, max_rows - deleted)
        count = (await db.execute(delete, {**params, "batch": size})).rowcount
        await db.commit()
        deleted += count
        if count < size or deleted >= max_rows:
            break
        await asyncio.sleep(pause_s)
    return deleted
