"""
WorkIt Auto Apply's web view gets a session of its own (D36), and only the
app's own session downloads the Fill engine (D28): app/services/app_sign_in.py
and routers/apply_app.py, on the real-Postgres test database with a fake
Supabase whose every session has a new session_id, as Supabase's do.

Three kinds of token appear: the app's (made by an app sign-in's trade), the
web view's (made by a web view code's trade), and a browser's (a website
session WorkIt never made, on no row of app_sessions).
"""

import datetime
import types
import uuid

import httpx
import jwt
import pytest
from sqlalchemy import text

from app.config import get_settings
from app.deps import get_current_account
from app.main import app
from app.routers import apply_app
from app.schemas.auth import AccountType, AuthenticatedAccount
from app.services import app_sign_in

pytestmark = pytest.mark.anyio

NOW = datetime.datetime(2026, 12, 2, 10, 0, tzinfo=datetime.UTC)
VERIFIER = "v" * 43
CHALLENGE = app_sign_in.challenge_of(VERIFIER)


def _token(session_id: str) -> str:
    """An access token naming its Supabase session. The routes read it through decode_access_token, which the
    fixture swaps for a decode with no signature: the signature check is get_current_account's, overridden here."""
    return jwt.encode({"sub": "someone", "session_id": session_id}, "a-test-key-of-thirty-two-bytes!!", algorithm="HS256")


BROWSER = _token(str(uuid.uuid4()))


class FakeSupabase:
    """The admin calls a sign-in makes, and Auth's /verify, which makes a new session each time."""

    def __init__(self, email: str):
        self.sessions: list[dict] = []
        self.auth = types.SimpleNamespace(admin=types.SimpleNamespace(
            get_user_by_id=lambda uid: types.SimpleNamespace(user=types.SimpleNamespace(id=uid, email=email)),
            generate_link=lambda params: types.SimpleNamespace(properties=types.SimpleNamespace(hashed_token="hashed")),
        ))

    async def verify(self, token_hash: str) -> dict | None:
        n = len(self.sessions) + 1
        session = {"access_token": _token(str(uuid.uuid4())), "refresh_token": f"refresh-{n}",
                   "expires_at": 1_800_000_000, "expires_in": 3600}
        self.sessions.append(session)
        return session


async def _seed(database, email: str) -> AuthenticatedAccount:
    account = AuthenticatedAccount(id=uuid.uuid4(), email=email, full_name="Sam Seeker",
                                   account_type=AccountType.APPLICANT, onboarding_completed=True)
    async with database() as session:
        await session.execute(text("INSERT INTO auth.users (id) VALUES (:id)"), {"id": account.id})
        await session.execute(text("INSERT INTO applicant_profiles (id, email, full_name) VALUES (:id, :email, :name)"),
                              {"id": account.id, "email": account.email, "name": account.full_name})
        await session.commit()
    return account


async def _decode(token: str) -> dict:
    return jwt.decode(token, options={"verify_signature": False})


@pytest.fixture
async def student(database, monkeypatch):
    account = await _seed(database, "sam@example.com")
    fake = FakeSupabase(account.email)
    monkeypatch.setattr(app_sign_in, "get_supabase", lambda: fake)
    monkeypatch.setattr(app_sign_in, "_verify", fake.verify)
    monkeypatch.setattr(apply_app, "decode_access_token", _decode)
    monkeypatch.setattr(apply_app, "_now", lambda: NOW)
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "service-key-for-tests")
    get_settings.cache_clear()
    app.dependency_overrides[get_current_account] = lambda: account
    yield account
    app.dependency_overrides.pop(get_current_account, None)
    get_settings.cache_clear()


def _api() -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000")


def _as(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def _app_token(api: httpx.AsyncClient) -> str:
    """The app's own session: the website's /app-sign-in asks for a code with a browser's session, and the app
    trades it with its verifier."""
    code = (await api.post("/apply-app/sign-in", json={"challenge": CHALLENGE}, headers=_as(BROWSER))).json()["code"]
    traded = await api.post("/apply-app/session", json={"code": code, "verifier": VERIFIER})
    assert traded.status_code == 200, traded.text
    return traded.json()["access_token"]


async def _web_view_code(api: httpx.AsyncClient, token: str) -> httpx.Response:
    return await api.post("/apply-app/web-view-code", headers=_as(token))


async def _web_view_token(api: httpx.AsyncClient, app_token: str) -> str:
    code = (await _web_view_code(api, app_token)).json()["code"]
    traded = await api.post("/apply-app/web-view-session", json={"code": code})
    assert traded.status_code == 200, traded.text
    return traded.json()["access_token"]


async def _kinds(database) -> dict[str, str]:
    async with database() as session:
        rows = (await session.execute(text("SELECT session_id::text, kind FROM app_sessions"))).all()
    return {row.session_id: row.kind for row in rows}


def _session_of(token: str) -> str:
    return jwt.decode(token, options={"verify_signature": False})["session_id"]


async def test_the_app_hands_its_web_view_a_session_of_its_own_once(student, database):
    async with _api() as api:
        app_token = await _app_token(api)
        asked = await _web_view_code(api, app_token)
        assert asked.status_code == 201, asked.text
        assert asked.json()["expires_in"] == 60
        code = asked.json()["code"]
        traded = await api.post("/apply-app/web-view-session", json={"code": code})
        assert traded.status_code == 200, traded.text
        web_view = traded.json()
        # A new Supabase session, never the app's: each refreshes its own refresh token.
        assert _session_of(web_view["access_token"]) != _session_of(app_token)
        assert web_view["refresh_token"] == "refresh-2"
        again = await api.post("/apply-app/web-view-session", json={"code": code})
        assert again.status_code == 400
    assert await _kinds(database) == {_session_of(app_token): "app", _session_of(web_view["access_token"]): "web_view"}


async def test_a_web_view_code_lasts_sixty_seconds(student, monkeypatch):
    async with _api() as api:
        code = (await _web_view_code(api, await _app_token(api))).json()["code"]
        monkeypatch.setattr(apply_app, "_now", lambda: NOW + datetime.timedelta(seconds=60))
        assert (await api.post("/apply-app/web-view-session", json={"code": code})).status_code == 400


async def test_only_the_apps_own_session_gets_a_web_view_code(student):
    async with _api() as api:
        web_view = await _web_view_token(api, await _app_token(api))
        # A browser's session and the web view's are no app's: the app is told to sign in again.
        for token in (BROWSER, web_view):
            refused = await _web_view_code(api, token)
            assert refused.status_code == 401
            assert refused.headers["WWW-Authenticate"] == "Bearer"


async def test_only_the_apps_own_session_downloads_the_fill_engine(student):
    async with _api() as api:
        app_token = await _app_token(api)
        web_view = await _web_view_token(api, app_token)
        expires_at = int(NOW.timestamp()) + 60
        ask = {"key_id": "k" * 22, "expires_at": expires_at}
        for token in (web_view, BROWSER):
            # Refused before Storage is read: no build is needed to see the 401.
            assert (await api.get("/apply-app/engine", params={"app_version": "0.1.0"},
                                  headers=_as(token))).status_code == 401
            assert (await api.post("/apply-app/engine-key", json=ask, headers=_as(token))).status_code == 401
        assert (await api.post("/apply-app/engine-key", json=ask, headers=_as(app_token))).status_code == 200


async def test_an_app_session_of_another_account_downloads_nothing(student, database):
    async with _api() as api:
        app_token = await _app_token(api)
        other = await _seed(database, "alex@example.com")
        app.dependency_overrides[get_current_account] = lambda: other
        ask = {"key_id": "k" * 22, "expires_at": int(NOW.timestamp()) + 60}
        assert (await api.post("/apply-app/engine-key", json=ask, headers=_as(app_token))).status_code == 401


async def test_a_web_view_session_cannot_start_an_app_sign_in(student):
    async with _api() as api:
        web_view = await _web_view_token(api, await _app_token(api))
        refused = await api.post("/apply-app/sign-in", json={"challenge": CHALLENGE}, headers=_as(web_view))
        assert refused.status_code == 403
        # The website in any browser still connects the app (D12).
        assert (await api.post("/apply-app/sign-in", json={"challenge": CHALLENGE},
                               headers=_as(BROWSER))).status_code == 201


async def test_a_company_account_gets_no_web_view_code(student):
    async with _api() as api:
        app_token = await _app_token(api)
        app.dependency_overrides[get_current_account] = lambda: AuthenticatedAccount(
            id=uuid.uuid4(), email="hr@example.com", full_name="HR", account_type=AccountType.COMPANY,
            onboarding_completed=True)
        assert (await _web_view_code(api, app_token)).status_code == 403


async def test_thirty_web_view_codes_an_hour(student, monkeypatch):
    async with _api() as api:
        app_token = await _app_token(api)
        for _ in range(app_sign_in.WEB_VIEW_PER_HOUR):
            assert (await _web_view_code(api, app_token)).status_code == 201
        refused = await _web_view_code(api, app_token)
        assert refused.status_code == 429
        assert int(refused.headers["Retry-After"]) == 60 * 60
        monkeypatch.setattr(apply_app, "_now", lambda: NOW + datetime.timedelta(hours=1, seconds=1))
        assert (await _web_view_code(api, app_token)).status_code == 201


async def test_supabase_refusing_the_web_view_session_is_a_503_and_keeps_nothing(student, database, monkeypatch):
    async with _api() as api:
        app_token = await _app_token(api)
        code = (await _web_view_code(api, app_token)).json()["code"]

        async def refused(token_hash):
            return None

        monkeypatch.setattr(app_sign_in, "_verify", refused)
        assert (await api.post("/apply-app/web-view-session", json={"code": code})).status_code == 503
    assert list((await _kinds(database)).values()) == ["app"]


async def test_a_code_that_is_not_one_is_refused_before_the_database(student):
    async with _api() as api:
        for code in ("", "short", "x" * 43 + "/", "x" * 44):
            assert (await api.post("/apply-app/web-view-session", json={"code": code})).status_code == 422
