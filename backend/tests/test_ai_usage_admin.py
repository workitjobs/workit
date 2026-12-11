"""
AI use for admins (KAN-439): GET /admin/ai-usage reads the AI call log for a
period (calls per day, each feature's and each model's calls, tokens and
cost, and the heaviest accounts), each model's limits from its provider's
headers or MODEL_LIMITS, and Resume Upload's AI readings today against
their pool. Admins only, and kept for 10 minutes per period.
"""

import datetime
import json
import uuid

import httpx
import pytest
from sqlalchemy import text

from app.config import get_settings
from app.deps import get_current_account
from app.main import app
from app.queries import admin_days, ai_usage
from app.queries.ai_usage import day_bounds, from_headers
from app.schemas.auth import AccountType, AuthenticatedAccount
from app.services.usage import Feature, limits

pytestmark = pytest.mark.anyio

ADMIN = "dev@example.com"
# Rows are seeded from the start of an Eastern day, the page's day, never
# back from now by hours, so each stays on its day whatever hour the test
# runs (backend CLAUDE.md).
NOW = datetime.datetime.now(datetime.UTC)
GROQ, GEMINI = "api.groq.com", "generativelanguage.googleapis.com"
BIG, SMALL, FLASH = "openai/gpt-oss-120b", "openai/gpt-oss-20b", "gemini-3.5-flash-lite"


def _ago(days: int, hour: int = 0) -> datetime.datetime:
    """`hour` hours into the Eastern day `days` days before today."""
    return admin_days.period_start(days + 1, NOW) + datetime.timedelta(hours=hour)


@pytest.fixture(autouse=True)
def _nothing_kept():
    ai_usage.forget()
    yield
    ai_usage.forget()


def _as(email: str) -> None:
    app.dependency_overrides[get_current_account] = lambda: AuthenticatedAccount(
        id=uuid.uuid4(), email=email, full_name="Test", account_type=AccountType.APPLICANT, onboarding_completed=True,
    )


async def _get(path: str, email: str = ADMIN) -> httpx.Response:
    _as(email)
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as api:
            return await api.get(path)
    finally:
        app.dependency_overrides.pop(get_current_account, None)


async def _student(session, email: str | None = None) -> uuid.UUID:
    applicant_id = uuid.uuid4()
    await session.execute(text("INSERT INTO auth.users (id) VALUES (:id)"), {"id": applicant_id})
    await session.execute(
        text("INSERT INTO applicant_profiles (id, email, full_name) VALUES (:id, :email, 'Jordan Rivera')"),
        {"id": applicant_id, "email": email or f"{applicant_id}@example.com"},
    )
    return applicant_id


async def _calls(session, hour: datetime.datetime, feature: str | None, provider: str, model: str, *,
                 account: uuid.UUID | None = None, answered: int = 0, refused: int = 0, failed: int = 0,
                 read: int = 0, written: int = 0) -> None:
    await session.execute(
        text("INSERT INTO ai_calls (hour, feature, provider, model, account_id, answered, refused, failed,"
             " input_tokens, output_tokens) VALUES (:h, :f, :p, :m, :a, :an, :r, :fa, :i, :o)"),
        {"h": hour, "f": feature, "p": provider, "m": model, "a": account, "an": answered, "r": refused,
         "fa": failed, "i": read, "o": written},
    )


async def _limits(session, provider: str, model: str, headers: dict, read_at, refused_at=None) -> None:
    await session.execute(
        text("INSERT INTO ai_model_limits (provider, model, headers, read_at, refused_at)"
             " VALUES (:p, :m, CAST(:h AS jsonb), :r, :x)"),
        {"p": provider, "m": model, "h": json.dumps(headers), "r": read_at, "x": refused_at},
    )


async def test_ai_usage_is_for_admins_only(database, monkeypatch):
    monkeypatch.setattr(get_settings(), "workit_admins", ADMIN)
    assert (await _get("/admin/ai-usage", "sam@example.com")).status_code == 403
    assert (await _get("/admin/ai-usage?days=91")).status_code == 422
    assert (await _get("/admin/ai-usage?days=0")).status_code == 422


async def test_ai_usage_reads_the_call_log_by_day_feature_model_and_account(database, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "workit_admins", ADMIN)
    monkeypatch.setattr(settings, "model_prices", json.dumps({BIG: [0.15, 0.60]}))
    # Eastern, so the day this limit counts from is the same day the rows are seeded on
    monkeypatch.setattr(settings, "model_limits", json.dumps(
        {FLASH: {"requests_per_day": 1000, "day_starts_in": admin_days.ZONE}}))
    now = datetime.datetime.now(datetime.UTC)
    async with database() as s:
        student, developer = await _student(s), await _student(s, "builder@example.com")
        monkeypatch.setattr(settings, "desktop_app_developers", "Builder@example.com")
        # Gemini refused a reading and Groq's 120b answered it; a failed try costs no tokens
        await _calls(s, _ago(0), "parsing", GEMINI, FLASH, account=student, answered=2, refused=1, read=8000,
                     written=1000)
        await _calls(s, _ago(0, 1), "parsing", GROQ, BIG, account=student, answered=1, read=4000, written=500)
        await _calls(s, _ago(1), "tailor", GROQ, BIG, account=student, answered=3, failed=1, read=9000,
                     written=3000)
        # The feed import's keyword pass names no account
        await _calls(s, _ago(1), "keywords", GROQ, SMALL, answered=5, read=2000, written=200)
        await _calls(s, _ago(0), "mac", GROQ, BIG, account=developer, answered=10, read=50_000, written=10_000)
        # Yesterday's Gemini calls are not today's in its day
        await _calls(s, _ago(1), "parsing", GEMINI, FLASH, answered=7)
        # Before a week's period
        await _calls(s, _ago(10), "tailor", GROQ, BIG, account=student, answered=40, read=1, written=1)
        # Groq's last headers for its 120b: read now, its requests full again in a minute
        await _limits(s, GROQ, BIG, {
            "x-ratelimit-limit-requests": "1000", "x-ratelimit-remaining-requests": "986",
            "x-ratelimit-reset-requests": "1m0s", "x-ratelimit-limit-tokens": "8000",
            "x-ratelimit-remaining-tokens": "7000", "x-ratelimit-reset-tokens": "50s"}, now, now)
        # Resume Upload's pool today: the limits' own day, a UTC one
        await s.execute(text("INSERT INTO ai_usage_counters (account_id, feature, day, count)"
                             " VALUES (NULL, 'parsing', :d, 9)"), {"d": admin_days.limit_day(now)})
        await s.commit()

    res = await _get("/admin/ai-usage?days=7")
    assert res.status_code == 200, res.text
    answer = res.json()

    cap, pool = limits(Feature.PARSING)
    assert answer["upload"] == {"today": 9, "pool": pool, "cap": cap}
    assert answer["mac_cap"] == settings.apply_app_daily_tokens
    # The page's days are Eastern ones
    today = admin_days.today(NOW)
    yesterday, today = (today - datetime.timedelta(days=1)).isoformat(), today.isoformat()
    assert answer["days"] == [
        {"day": yesterday, "feature": "keywords", "calls": 5},
        {"day": yesterday, "feature": "parsing", "calls": 7},
        {"day": yesterday, "feature": "tailor", "calls": 4},
        {"day": today, "feature": "mac", "calls": 10},
        {"day": today, "feature": "parsing", "calls": 4},
    ]

    # Most calls first; a cost only from the model with a price
    assert answer["features"] == [
        {"feature": "parsing", "calls": 11, "input_tokens": 12_000, "output_tokens": 1500,
         "cost": pytest.approx((4000 * 0.15 + 500 * 0.60) / 1e6), "models": [FLASH, BIG]},
        {"feature": "mac", "calls": 10, "input_tokens": 50_000, "output_tokens": 10_000,
         "cost": pytest.approx((50_000 * 0.15 + 10_000 * 0.60) / 1e6), "models": [BIG]},
        {"feature": "keywords", "calls": 5, "input_tokens": 2000, "output_tokens": 200, "cost": None,
         "models": [SMALL]},
        {"feature": "tailor", "calls": 4, "input_tokens": 9000, "output_tokens": 3000,
         "cost": pytest.approx((9000 * 0.15 + 3000 * 0.60) / 1e6), "models": [BIG]},
    ]

    models = {m["model"]: m for m in answer["models"]}
    assert [m["model"] for m in answer["models"]] == [BIG, FLASH, SMALL]
    big = models[BIG]
    assert (big["provider"], big["features"], big["calls"], big["failed"], big["calls_today"]) == (
        GROQ, ["mac", "parsing", "tailor"], 15, 1, 11)
    assert big["refused_at"] is not None
    assert [(x["unit"], x["per"], x["limit"], x["left"], x["source"]) for x in big["limits"]] == [
        ("requests", "day", 1000, 986, "provider"), ("tokens", "minute", 8000, 7000, "provider")]
    assert all(x["full_at"] for x in big["limits"])

    # Gemini sends no headers: today's answered and failed calls against MODEL_LIMITS, full again at its midnight
    flash = models[FLASH]
    assert (flash["calls"], flash["refused"], flash["refused_today"], flash["cost"]) == (10, 1, 1, None)
    [day] = flash["limits"]
    assert (day["unit"], day["per"], day["limit"], day["left"], day["source"], day["read_at"]) == (
        "requests", "day", 1000, 998, "settings", None)
    assert datetime.datetime.fromisoformat(day["full_at"]) == day_bounds(admin_days.ZONE, now)[1]
    # A model with no headers and no MODEL_LIMITS entry shows no limit
    assert models[SMALL]["limits"] == []

    # Most tokens first; a developer by sign-in email in any case; the import's calls name no account
    assert answer["accounts"] == [
        {"account": str(developer), "developer": True, "calls": 10, "input_tokens": 50_000,
         "output_tokens": 10_000, "top_feature": "mac"},
        {"account": str(student), "developer": False, "calls": 8, "input_tokens": 21_000,
         "output_tokens": 4500, "top_feature": "parsing"},
    ]
    # Counts and account ids only: nothing of a student but the id
    assert "Jordan" not in res.text and "example.com" not in res.text

    # A longer period reaches the calls ten days back
    long = (await _get("/admin/ai-usage?days=30")).json()
    assert next(f for f in long["features"] if f["feature"] == "tailor")["calls"] == 44


async def test_ai_usage_lists_only_the_heaviest_accounts(database, monkeypatch):
    monkeypatch.setattr(get_settings(), "workit_admins", ADMIN)
    monkeypatch.setattr(ai_usage, "ACCOUNTS", 2)
    async with database() as s:
        light, heavy, middle = [await _student(s) for _ in range(3)]
        for account, tokens in ((light, 10), (heavy, 900), (middle, 500)):
            await _calls(s, _ago(0), "tailor", GROQ, BIG, account=account, answered=1, read=tokens)
        await s.commit()
    accounts = (await _get("/admin/ai-usage")).json()["accounts"]
    assert [a["account"] for a in accounts] == [str(heavy), str(middle)]


async def test_ai_usage_is_kept_for_ten_minutes_per_period(database, monkeypatch):
    monkeypatch.setattr(get_settings(), "workit_admins", ADMIN)
    first = (await _get("/admin/ai-usage")).json()
    async with database() as s:
        await _calls(s, _ago(0), "tailor", GROQ, BIG, answered=12)
        await s.commit()
    # The kept answer, until it is dropped
    assert (await _get("/admin/ai-usage")).json() == first
    ai_usage.forget()
    again = (await _get("/admin/ai-usage")).json()
    assert again["features"][0]["calls"] == 12


async def test_ai_usage_with_no_use_is_empty_not_an_error(database, monkeypatch):
    monkeypatch.setattr(get_settings(), "workit_admins", ADMIN)
    answer = (await _get("/admin/ai-usage")).json()
    assert answer["upload"]["today"] == 0
    assert (answer["days"], answer["features"], answer["models"], answer["accounts"]) == ([], [], [], [])


READ = datetime.datetime(2026, 12, 9, 15, 0, tzinfo=datetime.UTC)
GROQ_HEADERS = {
    "x-ratelimit-limit-requests": "1000", "x-ratelimit-remaining-requests": "940",
    "x-ratelimit-reset-requests": "1h26m24s", "x-ratelimit-limit-tokens": "8000",
    "x-ratelimit-remaining-tokens": "2500", "x-ratelimit-reset-tokens": "41.25s",
}


def test_groqs_headers_say_what_is_left_and_when_it_is_full_again():
    soon = READ + datetime.timedelta(seconds=30)
    requests, tokens = from_headers(GROQ, GROQ_HEADERS, READ, soon)
    assert requests == {"unit": "requests", "per": "day", "limit": 1000, "left": 940,
                        "full_at": READ + datetime.timedelta(hours=1, minutes=26, seconds=24), "read_at": READ,
                        "source": "provider"}
    assert (tokens["per"], tokens["left"], tokens["full_at"]) == (
        "minute", 2500, READ + datetime.timedelta(seconds=41.25))


def test_a_limit_past_its_reset_shows_full():
    later = READ + datetime.timedelta(minutes=5)
    requests, tokens = from_headers(GROQ, GROQ_HEADERS, READ, later)
    assert requests["left"] == 940 and requests["full_at"] is not None
    assert (tokens["left"], tokens["full_at"]) == (8000, None)


def test_headers_of_another_shape_name_no_window_and_skip_what_they_lack():
    headers = {"x-ratelimit-limit-requests": "60", "x-ratelimit-remaining-requests": "59",
               "x-ratelimit-reset-requests": "soon", "x-ratelimit-limit-tokens": "lots"}
    [requests] = from_headers("api.example.com", headers, READ, READ)
    assert (requests["per"], requests["left"], requests["full_at"]) == (None, 59, None)
    assert from_headers(GROQ, {"retry-after": "7"}, READ, READ) == []


def test_a_day_in_another_zone_starts_at_its_own_midnight():
    # Midnight Pacific is 08:00 UTC in December and 07:00 UTC in July
    assert day_bounds("America/Los_Angeles", READ) == (
        datetime.datetime(2026, 12, 9, 8, tzinfo=datetime.UTC),
        datetime.datetime(2026, 12, 10, 8, tzinfo=datetime.UTC))
    early = datetime.datetime(2026, 7, 1, 3, tzinfo=datetime.UTC)
    assert day_bounds("America/Los_Angeles", early)[0] == datetime.datetime(2026, 6, 30, 7, tzinfo=datetime.UTC)
    # The day the clocks go back is 25 hours long
    fall = datetime.datetime(2026, 11, 1, 12, tzinfo=datetime.UTC)
    start, end = day_bounds("America/Los_Angeles", fall)
    assert end - start == datetime.timedelta(hours=25)
