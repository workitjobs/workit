"""
The admins' AI Usage page (KAN-439), behind `GET /admin/ai-usage`: how much
AI WorkIt used in a period, from the two tables that count it. No table of
its own and no migration.

- `ai_usage_counters` (services/usage.py): each feature's uses per UTC day.
  The day's totals come from the pool row (a NULL account), never a sum of
  the accounts' rows: it counts every student's uses and stays when an
  account is deleted. The table is kept FEATURES_KEPT days
  (services/retention.py), so a longer period shows those days only.
- `model_usage` (queries/model_usage.py): WorkIt Auto Apply's Model route,
  tokens and calls per student per UTC day, kept 90 days. A developer
  (DESKTOP_APP_DEVELOPERS) has no Usage cap (KAN-1048), so their tokens are
  shown apart from the students' and never count as a student at the cap.
  They are matched as the purge matches them: by sign-in email or account id.

Neither table holds which model answered, nor the features' tokens: nothing
records those yet. Counts and account ids only, never an email or a name.
"""

import datetime
import time
import uuid

from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.ai_usage import AI_Usage_Counter
from app.models.model_usage import Model_Usage
from app.models.profiles import Applicant_Profile
from app.queries.scrape_health import KEEP_SECONDS
from app.services.retention import RETENTION
from app.services.usage import Feature, limits

# The days the feature counts are kept: the purge's own rule, so the page never promises more.
FEATURES_KEPT = next(rule.days for rule in RETENTION if rule.table == "ai_usage_counters")
# The heaviest accounts the page lists.
ACCOUNTS = 100

C, M, P = AI_Usage_Counter, Model_Usage, Applicant_Profile


def _developer(developers: list[str]):
    """Whether an applicant profile is a developer's: services/retention.py's rule, in SQL."""
    return or_(func.lower(P.email).in_(developers), cast(P.id, String).in_(developers))


def _first(today: datetime.date, days: int) -> datetime.date:
    """The first day of a period of `days` whole UTC days that ends today."""
    return today - datetime.timedelta(days=days - 1)


async def _features(db: AsyncSession, first: datetime.date, today: datetime.date) -> tuple[list, list]:
    """Each feature's limits and today's uses, and the period's uses per day and feature, from the pool rows."""
    rows = (await db.execute(
        select(C.day, C.feature, C.count)
        .where(C.account_id.is_(None), C.day >= first, C.day <= today)
        .order_by(C.day, C.feature)
    )).all()
    used_today = {r.feature: r.count for r in rows if r.day == today}
    features = []
    for feature in Feature:
        cap, pool = limits(feature)
        features.append({"feature": feature.value, "cap": cap, "pool": pool, "today": used_today.get(feature, 0)})
    days = [{"day": r.day.isoformat(), "feature": r.feature, "uses": r.count} for r in rows if r.count]
    return features, days


async def _model_route(db: AsyncSession, first: datetime.date, today: datetime.date, developers: list[str],
                       cap: int) -> dict:
    """The Model route's tokens per day, the students' apart from the developers', and the students at the cap."""
    developer = _developer(developers).label("developer")
    tokens = M.input_tokens + M.output_tokens
    per_day: dict[datetime.date, dict] = {}
    for day, is_developer, used, calls in await db.execute(
        select(M.day, developer, func.sum(tokens), func.sum(M.calls))
        .join(P, P.id == M.applicant_id)
        .where(M.day >= first, M.day <= today)
        .group_by(M.day, developer)
    ):
        row = per_day.setdefault(day, {"student_tokens": 0, "developer_tokens": 0, "calls": 0})
        row["developer_tokens" if is_developer else "student_tokens"] += used
        row["calls"] += calls
    at_cap = await db.scalar(
        select(func.count()).select_from(M).join(P, P.id == M.applicant_id)
        .where(M.day == today, tokens >= cap, ~_developer(developers))
    )
    return {
        "cap": cap,
        "at_cap_today": at_cap or 0,
        "days": [{"day": d.isoformat(), **n} for d, n in sorted(per_day.items())],
    }


async def _accounts(db: AsyncSession, first: datetime.date, features_first: datetime.date,
                    today: datetime.date, developers: list[str]) -> list[dict]:
    """The ACCOUNTS heaviest accounts of the period: Model route tokens first, then feature uses."""
    by: dict[uuid.UUID, dict] = {}

    def row(account: uuid.UUID) -> dict:
        return by.setdefault(account, {
            "account": str(account), "developer": False,
            "input_tokens": 0, "output_tokens": 0, "calls": 0, "feature_uses": 0,
        })

    for account, read, written, calls in await db.execute(
        select(M.applicant_id, func.sum(M.input_tokens), func.sum(M.output_tokens), func.sum(M.calls))
        .where(M.day >= first, M.day <= today)
        .group_by(M.applicant_id)
    ):
        row(account).update(input_tokens=read, output_tokens=written, calls=calls)
    for account, uses in await db.execute(
        select(C.account_id, func.sum(C.count))
        .where(C.account_id.is_not(None), C.day >= features_first, C.day <= today)
        .group_by(C.account_id)
    ):
        row(account)["feature_uses"] = uses

    ranked = sorted(
        by.values(),
        key=lambda a: (-(a["input_tokens"] + a["output_tokens"]), -a["feature_uses"], a["account"]),
    )[:ACCOUNTS]
    shown = [uuid.UUID(a["account"]) for a in ranked]
    if shown and developers:
        found = set(await db.scalars(select(P.id).where(P.id.in_(shown), _developer(developers))))
        for a in ranked:
            a["developer"] = uuid.UUID(a["account"]) in found
    return ranked


async def _read(db: AsyncSession, days: int) -> dict:
    settings = get_settings()
    now = datetime.datetime.now(datetime.UTC)
    today = now.date()
    first = _first(today, days)
    features_first = max(first, _first(today, FEATURES_KEPT))
    features, feature_days = await _features(db, features_first, today)
    return {
        "read_at": now,
        "daily_pool": settings.ai_daily_pool,
        "features_kept": FEATURES_KEPT,
        "features": features,
        "feature_days": feature_days,
        "model_route": await _model_route(db, first, today, settings.developers, settings.apply_app_daily_tokens),
        "accounts": await _accounts(db, first, features_first, today, settings.developers),
    }


# Kept per process, as scrape_health's answer, so each API instance reads once per KEEP_SECONDS.
_kept: dict[int, tuple[float, dict]] = {}


def forget() -> None:
    """Drops the kept answers (tests)."""
    _kept.clear()


async def ai_usage(db: AsyncSession, *, days: int) -> dict:
    """The AI Usage page's numbers for the last `days` whole UTC days, today
    included, kept for KEEP_SECONDS so many opens cost one read (backend
    CLAUDE.md: every admin read added after Scrape Health is kept so):

    - `features`: each feature's cap a student, its share of the daily pool,
      and its uses today;
    - `feature_days`: the uses per day and feature, cut to FEATURES_KEPT days;
    - `model_route`: the Usage cap, the students at it today, and the tokens
      per day, the students' and the developers' apart, with the calls;
    - `accounts`: the ACCOUNTS heaviest accounts, by id, with their tokens,
      calls and feature uses, and whether each is a developer's.
    """
    kept = _kept.get(days)
    if kept and time.monotonic() - kept[0] < KEEP_SECONDS:
        return kept[1]
    answer = await _read(db, days)
    _kept[days] = (time.monotonic(), answer)
    return answer
