"""
WorkIt Auto Apply's versions on Linux (GET /apply-app/versions, KAN-1102): the
installed app compares its own version with these, so their names and their
settings' names are fixed. Needs no database.
"""

import uuid

import httpx
import pytest

from app.config import get_settings
from app.deps import get_current_account
from app.main import app
from app.schemas.auth import AccountType, AuthenticatedAccount

pytestmark = pytest.mark.anyio


@pytest.fixture
def signed_in():
    def use(account_type: AccountType) -> None:
        account = AuthenticatedAccount(id=uuid.uuid4(), email="sam@example.com", full_name="Sam Seeker",
                                       account_type=account_type, onboarding_completed=True)
        app.dependency_overrides[get_current_account] = lambda: account

    get_settings.cache_clear()
    yield use
    app.dependency_overrides.pop(get_current_account, None)
    get_settings.cache_clear()


async def _versions() -> httpx.Response:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000") as api:
        return await api.get("/apply-app/versions")


async def test_the_settings_are_the_newest_and_the_minimum(signed_in, monkeypatch):
    signed_in(AccountType.APPLICANT)
    monkeypatch.setenv("LINUX_APP_NEWEST_VERSION", "0.3.0")
    monkeypatch.setenv("LINUX_APP_MIN_VERSION", "0.2.0")
    assert (await _versions()).json() == {"linux": {"newest": "0.3.0", "minimum": "0.2.0"}}


async def test_with_no_settings_no_app_is_old(signed_in, monkeypatch):
    signed_in(AccountType.APPLICANT)
    monkeypatch.delenv("LINUX_APP_NEWEST_VERSION", raising=False)
    monkeypatch.delenv("LINUX_APP_MIN_VERSION", raising=False)
    assert (await _versions()).json() == {"linux": {"newest": "0.0.0", "minimum": "0.0.0"}}


async def test_only_a_students_account_reads_them(signed_in):
    assert (await _versions()).status_code == 401
    signed_in(AccountType.COMPANY)
    assert (await _versions()).status_code == 403
