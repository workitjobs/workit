"""
AI use for admins (KAN-439): GET /admin/ai-usage reads the feature counters'
pool rows and WorkIt Auto Apply's Model route use for a period: each feature
against its limits today, uses per day, tokens per day with the developers'
apart, the students at the Usage cap today and the heaviest accounts.
Admins only, and kept for 10 minutes per period.
"""

import datetime
import uuid

import httpx
import pytest
from sqlalchemy import text

from app.config import get_settings
from app.deps import get_current_account
from app.main import app
from app.queries import ai_usage
from app.schemas.auth import AccountType, AuthenticatedAccount
from app.services.usage import Feature, limits

pytestmark = pytest.mark.anyio

ADMIN = "dev@example.com"
TODAY = datetime.datetime.now(datetime.UTC).date()
YESTERDAY = TODAY - datetime.timedelta(days=1)


def _ago(days: int) -> datetime.date:
    return TODAY - datetime.timedelta(days=days)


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


async def _uses(session, feature: str, day: datetime.date, count: int, account: uuid.UUID | None = None) -> None:
    await session.execute(
        text("INSERT INTO ai_usage_counters (account_id, feature, day, count) VALUES (:a, :f, :d, :c)"),
        {"a": account, "f": feature, "d": day, "c": count},
    )


async def _tokens(session, applicant: uuid.UUID, day: datetime.date, read: int, written: int, calls: int) -> None:
    await session.execute(
        text(
            "INSERT INTO model_usage (applicant_id, day, input_tokens, output_tokens, calls, minute, minute_calls)"
            " VALUES (:a, :d, :r, :w, :c, now(), 0)"
        ),
        {"a": applicant, "d": day, "r": read, "w": written, "c": calls},
    )


async def test_ai_usage_is_for_admins_only(database, monkeypatch):
    monkeypatch.setattr(get_settings(), "workit_admins", ADMIN)
    assert (await _get("/admin/ai-usage", "sam@example.com")).status_code == 403
    assert (await _get("/admin/ai-usage?days=91")).status_code == 422
    assert (await _get("/admin/ai-usage?days=0")).status_code == 422


async def test_ai_usage_counts_the_pool_rows_and_the_model_route(database, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "workit_admins", ADMIN)
    monkeypatch.setattr(settings, "apply_app_daily_tokens", 1000)
    async with database() as s:
        at_cap = await _student(s)
        under = await _student(s)
        developer = await _student(s, "builder@example.com")
        by_id = await _student(s)
        monkeypatch.setattr(settings, "desktop_app_developers", f"Builder@example.com, {by_id}")

        # The pool rows: today, yesterday, inside 30 days, and past the 30 the table keeps
        await _uses(s, "tailor", TODAY, 40)
        await _uses(s, "intake", TODAY, 5)
        await _uses(s, "tailor", YESTERDAY, 3)
        await _uses(s, "tailor", _ago(20), 6)
        await _uses(s, "tailor", _ago(40), 9)
        # Accounts' own rows: never added to the day's totals, which are the pool's
        await _uses(s, "tailor", TODAY, 2, at_cap)
        await _uses(s, "intake", YESTERDAY, 1, under)

        # The Model route: a student at the cap, one under it, and two developers over it
        await _tokens(s, at_cap, TODAY, 600, 500, 3)
        await _tokens(s, under, YESTERDAY, 100, 50, 1)
        await _tokens(s, developer, TODAY, 5000, 1000, 10)
        await _tokens(s, by_id, TODAY, 900, 300, 2)
        # Before the period
        await _tokens(s, under, _ago(10), 70, 30, 1)
        await s.commit()

    res = await _get("/admin/ai-usage?days=7")
    assert res.status_code == 200, res.text
    answer = res.json()

    assert (answer["daily_pool"], answer["features_kept"]) == (settings.ai_daily_pool, 30)
    # Every feature in services/usage.py's order, with the limits uses_left holds students to
    assert answer["features"] == [
        {"feature": f.value, "cap": limits(f)[0], "pool": limits(f)[1], "today": {"tailor": 40, "intake": 5}.get(f, 0)}
        for f in Feature
    ]
    assert answer["feature_days"] == [
        {"day": YESTERDAY.isoformat(), "feature": "tailor", "uses": 3},
        {"day": TODAY.isoformat(), "feature": "intake", "uses": 5},
        {"day": TODAY.isoformat(), "feature": "tailor", "uses": 40},
    ]

    route = answer["model_route"]
    # 1,100 tokens reach a 1,000 cap; the developers' 6,000 and 1,200 never count
    assert (route["cap"], route["at_cap_today"]) == (1000, 1)
    assert route["days"] == [
        {"day": YESTERDAY.isoformat(), "student_tokens": 150, "developer_tokens": 0, "calls": 1},
        {"day": TODAY.isoformat(), "student_tokens": 1100, "developer_tokens": 7200, "calls": 15},
    ]

    # Most tokens first; a developer is found by sign-in email (any case) or by account id
    assert answer["accounts"] == [
        {"account": str(developer), "developer": True, "input_tokens": 5000, "output_tokens": 1000, "calls": 10,
         "feature_uses": 0},
        {"account": str(by_id), "developer": True, "input_tokens": 900, "output_tokens": 300, "calls": 2,
         "feature_uses": 0},
        {"account": str(at_cap), "developer": False, "input_tokens": 600, "output_tokens": 500, "calls": 3,
         "feature_uses": 2},
        {"account": str(under), "developer": False, "input_tokens": 100, "output_tokens": 50, "calls": 1,
         "feature_uses": 1},
    ]
    # Counts and account ids only: nothing of a student but the id
    assert "Jordan" not in res.text and "example.com" not in res.text

    # A period past the 30 kept days shows those 30: the row 20 days back, never the one 40 back
    long = (await _get("/admin/ai-usage?days=90")).json()
    assert [(d["day"], d["uses"]) for d in long["feature_days"] if d["feature"] == "tailor"] == [
        (_ago(20).isoformat(), 6), (YESTERDAY.isoformat(), 3), (TODAY.isoformat(), 40),
    ]
    assert long["model_route"]["days"][0] == {
        "day": _ago(10).isoformat(), "student_tokens": 100, "developer_tokens": 0, "calls": 1,
    }


async def test_ai_usage_lists_only_the_heaviest_accounts(database, monkeypatch):
    monkeypatch.setattr(get_settings(), "workit_admins", ADMIN)
    monkeypatch.setattr(ai_usage, "ACCOUNTS", 2)
    async with database() as s:
        light, heavy, middle = [await _student(s) for _ in range(3)]
        await _tokens(s, light, TODAY, 10, 0, 1)
        await _tokens(s, heavy, TODAY, 900, 0, 1)
        await _tokens(s, middle, TODAY, 500, 0, 1)
        # Feature uses alone rank after any tokens
        uses_only = await _student(s)
        await _uses(s, "intake", TODAY, 9, uses_only)
        await s.commit()
    accounts = (await _get("/admin/ai-usage")).json()["accounts"]
    assert [a["account"] for a in accounts] == [str(heavy), str(middle)]


async def test_ai_usage_is_kept_for_ten_minutes_per_period(database, monkeypatch):
    monkeypatch.setattr(get_settings(), "workit_admins", ADMIN)
    first = (await _get("/admin/ai-usage")).json()
    async with database() as s:
        await _uses(s, "tailor", TODAY, 12)
        await s.commit()
    # The kept answer, until it is dropped
    assert (await _get("/admin/ai-usage")).json() == first
    ai_usage.forget()
    again = (await _get("/admin/ai-usage")).json()
    assert next(f for f in again["features"] if f["feature"] == "tailor")["today"] == 12


async def test_ai_usage_with_no_use_is_empty_not_an_error(database, monkeypatch):
    monkeypatch.setattr(get_settings(), "workit_admins", ADMIN)
    answer = (await _get("/admin/ai-usage")).json()
    assert [f["today"] for f in answer["features"]] == [0] * len(Feature)
    assert (answer["feature_days"], answer["model_route"]["days"], answer["accounts"]) == ([], [], [])
    assert answer["model_route"]["at_cap_today"] == 0
