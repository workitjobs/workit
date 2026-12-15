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
"""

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
    """Delete every row past its period and flush; the caller commits. Returns the count per
    table (None for a table that does not exist). A dry run counts the rows
    it would delete and deletes nothing."""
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
    return counts
