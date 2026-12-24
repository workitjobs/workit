"""
The AI call log (KAN-439, app/services/ai_calls.py): every model try the API
makes is added to its hour's row by feature, provider, model and account, and
what the provider said of its limits is kept. Against real Postgres, with
ScriptedLLM as the model.
"""

import asyncio
import uuid

import httpx
import pytest
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import text
from workit_scout.identity import Identity
from workit_scout.llm import Spent, Try
from workit_scout.settings import Endpoint
from workit_scout.testing import ScriptedLLM, endpoint

from app import deps
from app.config import get_settings
from app.main import app
from app.schemas.auth import AccountType, AuthenticatedAccount
from app.services import ai_calls, bank_import, keywords, models
from app.services.ai_calls import record, signed_in
from tests import fake_models

pytestmark = pytest.mark.anyio

GROQ = Endpoint("https://api.groq.com/openai/v1", "openai/gpt-oss-20b")
LIMITS = {"x-ratelimit-remaining-requests": "998", "x-ratelimit-reset-requests": "1m26.4s"}


@pytest.fixture(autouse=True)
def _recording(monkeypatch):
    """The log on, as in the deployed API (RECORD_AI_CALLS); off is tested below."""
    monkeypatch.setattr(get_settings(), "record_ai_calls", True)


async def _student(database) -> AuthenticatedAccount:
    account = AuthenticatedAccount(id=uuid.uuid4(), email="sam@example.com", full_name="Sam Seeker",
                                   account_type=AccountType.APPLICANT, onboarding_completed=True)
    async with database() as session:
        await session.execute(text("INSERT INTO auth.users (id) VALUES (:id)"), {"id": account.id})
        await session.execute(
            text("INSERT INTO applicant_profiles (id, email, full_name) VALUES (:id, :email, :name)"),
            {"id": account.id, "email": account.email, "name": account.full_name},
        )
        await session.commit()
    return account


async def _as(account_id: uuid.UUID | None, *tries: Try) -> None:
    """Record the tries in a task of their own, as a request runs, so the
    account never stays set for the next test."""
    async def run() -> None:
        signed_in.set(account_id)
        for tried in tries:
            await record(tried)
    await asyncio.create_task(run())


async def _calls(database) -> list[dict]:
    async with database() as session:
        rows = await session.execute(text(
            "SELECT feature, provider, model, account_id, answered, refused, failed, input_tokens,"
            " output_tokens, hour = date_trunc('hour', hour) AS on_the_hour FROM ai_calls ORDER BY id"))
        return [dict(row) for row in rows.mappings()]


async def _limits(database) -> list[dict]:
    async with database() as session:
        rows = await session.execute(text(
            "SELECT provider, model, headers, read_at IS NOT NULL AS read, refused_at IS NOT NULL AS refused"
            " FROM ai_model_limits"))
        return [dict(row) for row in rows.mappings()]


async def test_each_try_adds_to_its_hours_row_by_feature_model_and_account(database):
    student = await _student(database)
    answered = Try(GROQ, "parsing", "answered", Spent(1200, 300), LIMITS)
    await _as(student.id, answered, answered, Try(GROQ, "parsing", "refused"))
    await _as(None, Try(GROQ, "keywords", "failed"))

    assert await _calls(database) == [
        {"feature": "parsing", "provider": "api.groq.com", "model": "openai/gpt-oss-20b",
         "account_id": student.id, "answered": 2, "refused": 1, "failed": 0,
         "input_tokens": 2400, "output_tokens": 600, "on_the_hour": True},
        {"feature": "keywords", "provider": "api.groq.com", "model": "openai/gpt-oss-20b",
         "account_id": None, "answered": 0, "refused": 0, "failed": 1,
         "input_tokens": 0, "output_tokens": 0, "on_the_hour": True},
    ]


async def test_a_laptops_api_records_nothing(database, monkeypatch):
    # Off by default: only the deployed API sets RECORD_AI_CALLS, since a laptop uses the same database.
    monkeypatch.setattr(get_settings(), "record_ai_calls", False)
    await _as(None, Try(GROQ, "tailor", "refused", limits=LIMITS))
    assert await _calls(database) == []
    assert await _limits(database) == []


async def test_the_latest_limits_replace_the_last_and_a_refusal_is_dated(database):
    await _as(None, Try(GROQ, "tailor", "answered", Spent(1, 1), LIMITS))
    assert await _limits(database) == [
        {"provider": "api.groq.com", "model": "openai/gpt-oss-20b", "headers": LIMITS, "read": True,
         "refused": False}]

    await _as(None, Try(GROQ, "tailor", "refused", limits={"retry-after": "7"}))
    assert await _limits(database) == [
        {"provider": "api.groq.com", "model": "openai/gpt-oss-20b", "headers": {"retry-after": "7"},
         "read": True, "refused": True}]


async def test_a_try_with_no_limits_and_no_refusal_keeps_no_limits_row(database):
    await _as(None, Try(endpoint(0), "mac", "answered", Spent(5, 5)))
    assert await _limits(database) == []
    assert (await _calls(database))[0]["provider"] == "endpoint0.test"


async def test_a_write_that_fails_or_stalls_never_fails_the_call(database, monkeypatch, caplog):
    async def broken(*_, **__):
        raise RuntimeError("no such table")
    monkeypatch.setattr(ai_calls, "add_try", broken)
    llm = ScriptedLLM(['{"keywords": []}'], report=record)
    assert await keywords.read("Firmware Intern", "C and Rust.", llm) == []
    assert "Couldn't record a call to model-0: RuntimeError" in caplog.text

    async def stuck(*_, **__):
        await asyncio.sleep(5)
    monkeypatch.setattr(ai_calls, "add_try", stuck)
    monkeypatch.setattr(ai_calls, "WRITE_SECONDS", 0.05)
    assert await keywords.read("Firmware Intern", "C and Rust.", llm) == []
    assert "TimeoutError" in caplog.text


async def test_every_model_the_api_builds_records_its_tries():
    for size in (models.get_llm, models.get_large_llm, models.get_small_llm):
        assert size()._report is record


async def test_signing_in_names_the_account_for_the_call_log(database, monkeypatch):
    student = await _student(database)

    async def claims(_token):
        return {"sub": str(student.id), "email": student.email,
                "app_metadata": {"account_type": "applicant"}}
    monkeypatch.setattr(deps, "decode_access_token", claims)

    async def sign_in() -> uuid.UUID | None:
        async with database() as db:
            await deps.get_current_account(HTTPAuthorizationCredentials(scheme="Bearer", credentials="t"), db)
        return signed_in.get()

    assert await asyncio.create_task(sign_in()) == student.id


async def test_each_feature_names_itself(database):
    tries: list[Try] = []

    async def keep(tried: Try) -> None:
        tries.append(tried)

    await keywords.read("Firmware Intern", "C and Rust.", ScriptedLLM(['{"keywords": []}'], report=keep))
    await bank_import.read_resume("EXPERIENCE\nIntern, Acme\n- Built a tool", ScriptedLLM(["{}"], report=keep), Identity())
    assert [t.feature for t in tries] == ["keywords", "parsing"]


async def test_the_mac_apps_call_is_logged_with_its_student(database):
    student = await _student(database)

    async def as_student() -> AuthenticatedAccount:
        # As get_current_account does: async, so the value reaches the route.
        signed_in.set(student.id)
        return student
    app.dependency_overrides[deps.get_current_account] = as_student
    fake_models.use(ScriptedLLM(['{"sent": true, "why": "It says so."}'], report=record))
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
            res = await api.post("/apply-app/ask", json={
                "kind": "claude_fill.sent",
                "data": {"url": "https://acme.com/apply", "page_text": "Application received."}})
        assert res.status_code == 200, res.text
    finally:
        app.dependency_overrides.pop(deps.get_current_account, None)
        fake_models.clear()

    [row] = await _calls(database)
    assert (row["feature"], row["account_id"], row["answered"]) == ("mac", student.id, 1)
    assert row["input_tokens"] > 0 and row["output_tokens"] == len('{"sent": true, "why": "It says so."}')


async def test_a_deleted_accounts_calls_stay_in_the_totals_with_no_account(database):
    student = await _student(database)
    await _as(student.id, Try(GROQ, "tailor", "answered", Spent(100, 10)), Try(GROQ, "parsing", "refused"))
    # The import's row in the same hour: the student's tailor call joins it, never a second row.
    await _as(None, Try(GROQ, "tailor", "answered", Spent(1, 1)))

    await ai_calls.forget_account(student.id)
    # What Supabase then does with the auth user: the cascade finds none of its rows left.
    async with database() as session:
        await session.execute(text("DELETE FROM auth.users WHERE id = :id"), {"id": student.id})
        await session.commit()

    rows = {row["feature"]: row for row in await _calls(database)}
    assert {row["account_id"] for row in rows.values()} == {None}
    assert (rows["tailor"]["answered"], rows["tailor"]["input_tokens"], rows["tailor"]["output_tokens"]) == (2, 101, 11)
    assert rows["parsing"]["refused"] == 1


async def test_keeping_a_deleted_accounts_calls_never_stops_the_deletion(monkeypatch, caplog):
    async def broken(*_, **__):
        raise RuntimeError("no such table")
    monkeypatch.setattr(ai_calls, "fold_account", broken)
    await ai_calls.forget_account(uuid.uuid4())
    assert "Couldn't keep a deleted account's calls: RuntimeError" in caplog.text


async def test_a_company_jobs_keyword_pass_names_no_account(database):
    from app.routers import company_jobs

    async def run() -> uuid.UUID | None:
        # The member who saved, as the request leaves it for its background task.
        signed_in.set(uuid.uuid4())
        await company_jobs._fill_keywords(uuid.uuid4(), ScriptedLLM([]))
        return signed_in.get()
    assert await asyncio.create_task(run()) is None
