"""GET /skills/catalog (KAN-894): the names the entry editor's Tools field
offers. No database: the account dependency is stood in."""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.deps import get_current_account
from app.main import app
from app.schemas.auth import AccountType, AuthenticatedAccount
from app.services import skill_catalog


@pytest.fixture
def client():
    app.dependency_overrides[get_current_account] = lambda: AuthenticatedAccount(
        id=uuid.uuid4(),
        email="jordan.rivera@example.com",
        full_name="Jordan Rivera",
        account_type=AccountType.APPLICANT,
        onboarding_completed=True,
    )
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_the_catalog_lists_each_skill_once_by_its_first_name_in_file_order(client):
    res = client.get("/skills/catalog")
    assert res.status_code == 200
    skills = res.json()["skills"]
    assert skills == list(skill_catalog.names())
    # The first name of a line, never its other spellings
    assert "JavaScript" in skills and "JS" not in skills and "Golang" not in skills
    assert len(skills) == len(set(skills))
    # The languages lead, as the file lists them
    assert skills[:2] == ["Python", "Java"]


def test_the_catalog_is_kept_a_day_in_the_browser_and_never_shared(client):
    res = client.get("/skills/catalog")
    assert res.headers["cache-control"] == "private, max-age=86400"


def test_the_catalog_needs_a_sign_in():
    res = TestClient(app).get("/skills/catalog")
    assert res.status_code == 401
