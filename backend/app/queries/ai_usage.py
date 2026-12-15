"""
The admins' AI Usage page (KAN-439), behind `GET /admin/ai-usage`: how much
AI WorkIt used in a period, on which models, and how much each model has
left.

- `ai_calls` (services/ai_calls.py): every try at a model the deployed API
  made, and the scheduled import's keyword pass (`RECORD_AI_CALLS`; never a
  laptop's), by hour, feature, provider, model and account, with its
  tokens. The calls per day (Eastern days,
  `admin_days.py`; an hour falls wholly in one, since the zone's offset is
  whole hours), each feature's and each model's calls and tokens, and the
  heaviest accounts come from it. It is
  kept 90 days, the longest period the page asks for.
- `ai_model_limits`: the rate-limit headers each model's provider sent
  last, and when it last refused a call. Groq sends its limits on every
  answer: requests a day and tokens a minute, with the time each is full
  again. Gemini sends none, so MODEL_LIMITS (`Settings.daily_limits`) gives
  its requests a day and the zone its day starts in, and its calls since
  then are counted from `ai_calls`. Laptops and Apply checkouts that use
  the same key are not in that count; Groq's own numbers include them.
- `ai_usage_counters`' pool row for `parsing`: today's AI readings against
  their share of the daily pool, the one feature limit a student meets
  today (services/usage.py). Its day is the limits' UTC day, which ends at
  7 PM ET (8 PM in summer), not the page's Eastern one.

A call is a try: one model asked once. A model that refuses and the next
one in the chain that answers are two calls, so the page sees each model's
share. Counts and account ids only, never an email or a name.
"""

import datetime
import re
import time
import uuid
from collections import defaultdict
from collections.abc import Mapping
from zoneinfo import ZoneInfo

from sqlalchemy import BigInteger, String, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.ai_calls import AI_Call, AI_Model_Limit
from app.models.ai_usage import AI_Usage_Counter
from app.models.profiles import Applicant_Profile
from app.queries import admin_days
from app.queries.scrape_health import KEEP_SECONDS
from app.services.usage import Feature, limits

# The heaviest accounts the page lists.
ACCOUNTS = 100

# What each provider's `x-ratelimit-*` headers count, by window: Groq's
# requests are a day's and its tokens a minute's (its rate-limit docs). A
# provider not listed still shows its numbers, with no window named.
HEADER_WINDOWS: dict[str, dict[str, str]] = {
    "api.groq.com": {"requests": "day", "tokens": "minute"},
}

C, L, U, P = AI_Call, AI_Model_Limit, AI_Usage_Counter, Applicant_Profile
TRIES = C.answered + C.refused + C.failed


def _sum(expr, where=None):
    """A sum as a whole number: Postgres sums bigints into numeric, which
    asyncpg reads as a Decimal."""
    total = func.sum(expr)
    return cast(total if where is None else total.filter(where), BigInteger)

# A reset as Groq writes it: "2m59.56s", "7.66s", "1h2m", "120ms".
_PART = re.compile(r"(\d+(?:\.\d+)?)(ms|h|m|s)")
_UNIT = {"h": 3600, "m": 60, "s": 1, "ms": 0.001}


def _seconds(text: str | None) -> float | None:
    """A reset's wait in seconds, or None when it is not that shape."""
    if not text:
        return None
    parts = _PART.findall(text)
    if not parts or "".join(n + u for n, u in parts) != text.strip():
        return None
    return sum(float(n) * _UNIT[u] for n, u in parts)


def _whole(text: str | None) -> int | None:
    try:
        return int(text) if text is not None else None
    except ValueError:
        return None


def from_headers(provider: str, headers: Mapping[str, str], read_at: datetime.datetime,
                 now: datetime.datetime) -> list[dict]:
    """What a provider's last headers said each limit had left, requests and
    tokens. A limit fills again by its reset time, so once that time has
    passed it shows full, and `full_at` is None."""
    windows = HEADER_WINDOWS.get(provider, {})
    found = []
    for unit in ("requests", "tokens"):
        limit = _whole(headers.get(f"x-ratelimit-limit-{unit}"))
        left = _whole(headers.get(f"x-ratelimit-remaining-{unit}"))
        if limit is None or left is None:
            continue
        wait = _seconds(headers.get(f"x-ratelimit-reset-{unit}"))
        full_at = read_at + datetime.timedelta(seconds=wait) if wait is not None else None
        if full_at is not None and full_at <= now:
            left, full_at = limit, None
        found.append({"unit": unit, "per": windows.get(unit), "limit": limit, "left": left,
                      "full_at": full_at, "read_at": read_at, "source": "provider"})
    return found


def day_bounds(zone: str, now: datetime.datetime) -> tuple[datetime.datetime, datetime.datetime]:
    """When the day in `zone` that holds `now` started and when the next one
    starts, in UTC (midnight Pacific is 07:00 or 08:00 UTC)."""
    local = now.astimezone(ZoneInfo(zone))
    start = local.replace(hour=0, minute=0, second=0, microsecond=0)
    # Wall-clock arithmetic on an aware time: the next midnight, whatever
    # the clocks did in between.
    return start.astimezone(datetime.UTC), (start + datetime.timedelta(days=1)).astimezone(datetime.UTC)


def _developer(developers: list[str]):
    """Whether an applicant profile is a developer's: services/retention.py's rule, in SQL."""
    return or_(func.lower(P.email).in_(developers), cast(P.id, String).in_(developers))


def _cost(prices: Mapping[str, tuple[float, float]], model: str, read: int, written: int) -> float | None:
    """What the tokens cost at MODEL_PRICES, or None for a model with no price."""
    price = prices.get(model)
    return None if price is None else (read * price[0] + written * price[1]) / 1_000_000


def _plus(total: float | None, cost: float | None) -> float | None:
    """A sum of costs that stays None only while no model in it has a price."""
    return total if cost is None else (total or 0) + cost


def _most_calls_first(entry: dict) -> tuple:
    return -entry["calls"], entry.get("model") or entry.get("feature") or ""


async def _upload(db: AsyncSession, today: datetime.date) -> dict:
    """Today's AI readings against their pool, and what one student may make a day."""
    cap, pool = limits(Feature.PARSING)
    used = await db.scalar(select(U.count).where(
        U.account_id.is_(None), U.feature == Feature.PARSING.value, U.day == today))
    return {"today": used or 0, "pool": pool, "cap": cap}


async def _days(db: AsyncSession, since: datetime.datetime) -> list[dict]:
    """The calls per Eastern day and feature."""
    day = admin_days.day_of(C.hour).label("day")
    rows = await db.execute(
        select(day, C.feature, _sum(TRIES))
        .where(C.hour >= since).group_by(day, C.feature).order_by(day, C.feature)
    )
    return [{"day": d.isoformat(), "feature": f, "calls": n} for d, f, n in rows if n]


async def _features_and_models(db: AsyncSession, since: datetime.datetime, today: datetime.datetime,
                               now: datetime.datetime) -> tuple[list[dict], list[dict]]:
    """Each feature's and each model's calls and tokens in the period, and
    each model's limits and refusals today, most calls first."""
    settings = get_settings()
    prices, daily = settings.prices, settings.daily_limits
    features: dict[str | None, dict] = {}
    models: dict[tuple[str, str], dict] = {}
    for row in await db.execute(
        select(C.feature, C.provider, C.model, _sum(C.answered), _sum(C.refused), _sum(C.failed),
               _sum(C.input_tokens), _sum(C.output_tokens),
               _sum(TRIES, C.hour >= today), _sum(C.refused, C.hour >= today))
        .where(C.hour >= since).group_by(C.feature, C.provider, C.model)
    ):
        feature, provider, model, answered, refused, failed, read, written, calls_today, refused_today = row
        calls, cost = answered + refused + failed, _cost(prices, model, read, written)
        f = features.setdefault(feature, {"feature": feature, "calls": 0, "input_tokens": 0, "output_tokens": 0,
                                          "cost": None, "models": set()})
        f["calls"] += calls
        f["input_tokens"] += read
        f["output_tokens"] += written
        f["cost"] = _plus(f["cost"], cost)
        f["models"].add(model)
        m = models.setdefault((provider, model), {
            "provider": provider, "model": model, "features": set(), "calls": 0, "refused": 0, "failed": 0,
            "input_tokens": 0, "output_tokens": 0, "cost": None, "calls_today": 0, "refused_today": 0,
            "refused_at": None, "limits": [],
        })
        m["features"].add(feature)
        m["calls"] += calls
        m["refused"] += refused
        m["failed"] += failed
        m["input_tokens"] += read
        m["output_tokens"] += written
        m["cost"] = _plus(m["cost"], cost)
        m["calls_today"] += calls_today or 0
        m["refused_today"] += refused_today or 0

    if models:
        for provider, model, read_at, headers, refused_at in await db.execute(
            select(L.provider, L.model, L.read_at, L.headers, L.refused_at)
            .where(L.model.in_(sorted({model for _, model in models})))
        ):
            if (m := models.get((provider, model))) is None:
                continue
            m["refused_at"] = refused_at
            if read_at is not None:
                m["limits"] = from_headers(provider, headers, read_at, now)
    for m in models.values():
        if m["limits"] or m["model"] not in daily:
            continue
        per_day, zone = daily[m["model"]]
        start, next_start = day_bounds(zone, now)
        # A refused call is not served, so it uses none of the day; every other try does.
        used = await db.scalar(select(_sum(C.answered + C.failed)).where(
            C.provider == m["provider"], C.model == m["model"], C.hour >= start))
        m["limits"] = [{"unit": "requests", "per": "day", "limit": per_day, "left": max(per_day - (used or 0), 0),
                        "full_at": next_start, "read_at": None, "source": "settings"}]

    for f in features.values():
        f["models"] = sorted(f["models"])
    for m in models.values():
        m["features"] = sorted(m["features"], key=lambda name: (name is None, name or ""))
    return sorted(features.values(), key=_most_calls_first), sorted(models.values(), key=_most_calls_first)


async def _accounts(db: AsyncSession, since: datetime.datetime, developers: list[str]) -> list[dict]:
    """The ACCOUNTS accounts that used the most tokens in the period, with
    their calls and the feature they called most."""
    by: dict[uuid.UUID, dict] = {}
    calls_by: dict[uuid.UUID, dict[str | None, int]] = defaultdict(dict)
    for account, feature, calls, read, written in await db.execute(
        select(C.account_id, C.feature, _sum(TRIES), _sum(C.input_tokens), _sum(C.output_tokens))
        .where(C.account_id.is_not(None), C.hour >= since).group_by(C.account_id, C.feature)
    ):
        row = by.setdefault(account, {"account": str(account), "developer": False, "calls": 0,
                                      "input_tokens": 0, "output_tokens": 0, "top_feature": None})
        row["calls"] += calls
        row["input_tokens"] += read
        row["output_tokens"] += written
        calls_by[account][feature] = calls
    for account, row in by.items():
        row["top_feature"] = min(calls_by[account].items(), key=lambda fc: (-fc[1], fc[0] or ""))[0]

    ranked = sorted(by.values(), key=lambda a: (-(a["input_tokens"] + a["output_tokens"]), -a["calls"],
                                                a["account"]))[:ACCOUNTS]
    shown = [uuid.UUID(a["account"]) for a in ranked]
    if shown and developers:
        found = set(await db.scalars(select(P.id).where(P.id.in_(shown), _developer(developers))))
        for a in ranked:
            a["developer"] = uuid.UUID(a["account"]) in found
    return ranked


async def _read(db: AsyncSession, days: int) -> dict:
    settings = get_settings()
    now = datetime.datetime.now(datetime.UTC)
    today = admin_days.period_start(1, now)
    since = admin_days.period_start(days, now)
    features, models = await _features_and_models(db, since, today, now)
    return {
        "read_at": now,
        "upload": await _upload(db, admin_days.limit_day(now)),
        "mac_cap": settings.apply_app_daily_tokens,
        "days": await _days(db, since),
        "features": features,
        "models": models,
        "accounts": await _accounts(db, since, settings.developers),
    }


# Kept per process, as scrape_health's answer, so each API instance reads once per KEEP_SECONDS.
_kept: dict[int, tuple[float, dict]] = {}


def forget() -> None:
    """Drops the kept answers (tests)."""
    _kept.clear()


async def ai_usage(db: AsyncSession, *, days: int) -> dict:
    """The AI Usage page's numbers for the last `days` Eastern days, today
    included, kept for KEEP_SECONDS so many opens cost one read (backend
    CLAUDE.md: every admin read added after Scrape Health is kept so):

    - `upload`: today's AI readings, their share of the pool, a student's cap;
    - `mac_cap`: the tokens a student may use a day in the Mac app;
    - `days`: the calls per Eastern day and feature;
    - `features`: each feature's calls, tokens, cost on a paid plan and models;
    - `models`: each model's provider, features, calls, refusals and failures,
      tokens, cost, today's calls and refusals, its last refusal, and its
      limits: each with what is left, when it is full again, and whether
      the provider said so or MODEL_LIMITS did;
    - `accounts`: the ACCOUNTS heaviest accounts, by id, with their calls,
      tokens and most-used feature, and whether each is a developer's.
    """
    kept = _kept.get(days)
    if kept and time.monotonic() - kept[0] < KEEP_SECONDS:
        return kept[1]
    answer = await _read(db, days)
    _kept[days] = (time.monotonic(), answer)
    return answer
