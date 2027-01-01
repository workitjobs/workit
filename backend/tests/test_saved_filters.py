"""Saved filters (KAN-1104): the schema's rules, /applicants/{id}/saved-filters,
the older /applicants/{id}/preferences that reads and writes the default, and
the migration that copied Job Preferences in."""

import importlib.util
import uuid
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_engine, get_session
from app.deps import get_current_account
from app.main import app
from app.schemas.auth import AccountType, AuthenticatedAccount
from app.schemas.saved_filters import FilterValues, NewSavedFilter, SavedFilterChange

APPLICANT = uuid.uuid4()
# Fixed, not uuid4(): a parametrized test's id holds it, and pytest-xdist
# refuses workers that collect different ids.
SOME_FILTER = uuid.UUID("00000000-0000-4000-8000-000000000001")
PREFERENCES = f"/applicants/{APPLICANT}/preferences"
SAVED = f"/applicants/{APPLICANT}/saved-filters"


BODY = {
    "location": ["US-CA", "US"],
    "work_style": ["remote", "hybrid"],
    "role": ["software_engineer", "data_scientist"],
    "experience": ["new_grad"],
    "job_type": ["full_time", "internship"],
    "min_pay": 100000,
    "pay_per": "year",
    "visa": "sponsors",
}


def _account(applicant_id=APPLICANT) -> AuthenticatedAccount:
    return AuthenticatedAccount(
        id=applicant_id,
        email="a@example.com",
        full_name="A",
        account_type=AccountType.APPLICANT,
        onboarding_completed=False,
    )


# The schema ------------------------------------------------------------------


def test_filter_values_tidy_duplicates_and_a_backwards_range():
    values = FilterValues(role=["software_engineer", "software_engineer"], min_pay=120, max_pay=80)
    assert values.role == ["software_engineer"]
    assert (values.min_pay, values.max_pay) == (Decimal(80), Decimal(120))


def test_custom_roles_are_trimmed_and_kept_once_ignoring_case():
    # "UX Researcher" and "ux researcher" find the same titles, so one is
    # kept, as first typed.
    values = FilterValues(custom_role=["  UX Researcher ", "ux researcher", "Game Designer"])
    assert values.custom_role == ["UX Researcher", "Game Designer"]


@pytest.mark.parametrize(
    "bad",
    [
        {"custom_role": ["x"]},  # too short to name a role
        {"custom_role": ["---"]},  # no word to find in a title
        {"custom_role": ["a" * 61]},
        {"custom_role": [f"Role {n}" for n in range(6)]},  # over MAX_CUSTOM_ROLES
        {"location": ["California"]},  # not a place code
        {"role": ["Software Engineer"]},  # not a slug
        {"location": ["US"] * 61},  # over GET /jobs' cap
        {"job_type": ["temp"]},
        {"experience": ["internship"]},  # a job type since KAN-233, not a level
        {"min_pay": 0},
        {"posted_within": 7},  # Date Posted is never saved
        {"auto_apply": True},  # nor Auto Apply Supported (2026-12-19)
    ],
)
def test_filter_values_refuse_what_get_jobs_would_refuse(bad):
    with pytest.raises(ValidationError):
        FilterValues(**bad)


@pytest.mark.parametrize("name", ["", "   ", "a" * 61])
def test_a_name_is_one_to_sixty_characters_once_trimmed(name):
    with pytest.raises(ValidationError):
        NewSavedFilter(name=name, filters=FilterValues())


def test_a_name_is_trimmed():
    assert NewSavedFilter(name="  Remote  ", filters=FilterValues()).name == "Remote"


def test_a_nul_character_is_refused_in_a_name_and_a_typed_role():
    # Postgres text can't hold one, so a save answered 500.
    for made in (
        lambda: NewSavedFilter(name="a\x00b", filters=FilterValues()),
        lambda: FilterValues(custom_role=["UX\x00 Researcher"]),
    ):
        with pytest.raises(ValidationError):
            made()


def test_no_change_can_unset_a_default():
    # Another becomes the default instead, so a student always has one.
    with pytest.raises(ValidationError):
        SavedFilterChange(is_default=False)


# The routes, without a database ----------------------------------------------


class FakeSession:
    def __init__(self):
        self.known = []  # what a scalars() select finds: slugs and place codes
        self.statements = []

    async def scalars(self, _stmt):
        return SimpleNamespace(all=lambda: self.known)

    async def execute(self, stmt, params=None):
        self.statements.append(stmt)

    async def rollback(self):
        pass


@pytest.fixture
def client():
    session = FakeSession()
    app.dependency_overrides[get_current_account] = lambda: _account()
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app), session
    app.dependency_overrides.clear()


@pytest.mark.parametrize(("method", "path"), [
    ("get", "/saved-filters"),
    ("post", "/saved-filters"),
    ("patch", f"/saved-filters/{SOME_FILTER}"),
    ("delete", f"/saved-filters/{SOME_FILTER}"),
    ("get", "/preferences"),
    ("put", "/preferences"),
])
def test_another_students_saved_filters_are_forbidden(client, method, path):
    http, session = client
    body = {
        "post": {"name": "Mine", "filters": BODY},
        "patch": {"name": "Mine"},
        "put": BODY,
    }.get(method)
    res = http.request(method.upper(), f"/applicants/{uuid.uuid4()}{path}", json=body)
    assert res.status_code == 403
    assert session.statements == []


@pytest.mark.parametrize(("known", "named"), [
    (["software_engineer", "US", "US-CA"], "data_scientist"),
    (BODY["role"] + ["US"], "US-CA"),  # a state the states table lacks
])
def test_a_save_names_an_unknown_role_or_place_and_writes_nothing(client, known, named):
    http, session = client
    session.known = known
    for res in (
        http.put(PREFERENCES, json=BODY),
        http.post(SAVED, json={"name": "Mine", "filters": BODY}),
    ):
        assert res.status_code == 422
        assert named in res.json()["detail"]
    assert session.statements == []


def test_half_a_unicode_character_is_refused_with_a_422(client):
    # The refusal repeats the input, and UTF-8 can't encode this half (main.py validation_error).
    http, session = client
    res = http.post(
        SAVED, content=r'{"name": "\ud800", "filters": {}}', headers={"content-type": "application/json"}
    )
    assert res.status_code == 422
    assert res.json()["detail"][0]["loc"] == ["body", "name"]
    assert session.statements == []


# Against real Postgres ---------------------------------------------------------


@pytest.fixture
async def student(database):
    """A seeded applicant signed in, and an API client on the test database."""
    async with database() as session:
        await session.execute(text("INSERT INTO auth.users (id) VALUES (:id)"), {"id": APPLICANT})
        await session.execute(
            text("INSERT INTO applicant_profiles (id, email, full_name)"
                 " VALUES (:id, 'a@example.com', 'A')"),
            {"id": APPLICANT},
        )
        await session.commit()
    app.dependency_overrides[get_current_account] = lambda: _account()
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
            yield http
    finally:
        app.dependency_overrides.pop(get_current_account, None)


pg = pytest.mark.anyio


@pg
async def test_onboarding_saves_the_default_named_after_its_first_role(student, database):
    empty = await student.get(PREFERENCES)
    assert empty.json() == FilterValues().model_dump(mode="json")

    first = await student.put(PREFERENCES, json={**BODY, "role": ["data_scientist", "software_engineer"]})
    again = await student.put(
        PREFERENCES,
        json={**BODY, "location": ["US-NY"], "role": [], "custom_role": ["UX Researcher"]},
    )
    assert first.status_code == again.status_code == 200

    # One saved filter, the default, named after the first role picked; the
    # second save replaced its picks and kept its name.
    saved = (await student.get(SAVED)).json()
    assert [(f["name"], f["is_default"]) for f in saved] == [("Data Scientist", True)]
    body = (await student.get(PREFERENCES)).json()
    assert (body["location"], body["role"]) == (["US-NY"], [])
    assert body["custom_role"] == ["UX Researcher"]
    assert body["experience"] == ["new_grad"] and body["min_pay"] == 100000
    assert saved[0]["filters"] == body

    async with database() as session:
        stamped = await session.scalar(text(
            "SELECT onboarding_completed_at IS NOT NULL FROM applicant_profiles WHERE id = :id"
        ), {"id": APPLICANT})
    assert stamped


@pg
async def test_onboarding_with_no_role_saves_my_filters(student):
    await student.put(PREFERENCES, json={"work_style": ["remote"]})
    assert [f["name"] for f in (await student.get(SAVED)).json()] == ["My Filters"]


@pg
async def test_save_as_new_keeps_five_and_the_first_is_the_default(student):
    made = []
    for n in range(5):
        res = await student.post(SAVED, json={"name": f"Search {n}", "filters": {"work_style": ["remote"]}})
        assert res.status_code == 201, res.text
        made.append(res.json())
    assert [f["is_default"] for f in made] == [True, False, False, False, False]

    sixth = await student.post(SAVED, json={"name": "Sixth", "filters": {}})
    assert sixth.status_code == 409
    assert "5 saved filters" in sixth.json()["detail"]
    assert len((await student.get(SAVED)).json()) == 5


@pg
async def test_a_name_is_taken_once_ignoring_case(student):
    assert (await student.post(SAVED, json={"name": "Remote", "filters": {}})).status_code == 201
    second = await student.post(SAVED, json={"name": "Data", "filters": {}})
    taken = await student.post(SAVED, json={"name": "remote", "filters": {}})
    assert taken.status_code == 409
    assert "remote" in taken.json()["detail"]
    renamed = await student.patch(f"{SAVED}/{second.json()['id']}", json={"name": "REMOTE"})
    assert renamed.status_code == 409


@pg
async def test_save_as_new_can_make_the_new_one_the_default(student):
    first = (await student.post(SAVED, json={"name": "One", "filters": {}})).json()
    second = (await student.post(
        SAVED, json={"name": "Two", "filters": {"role": ["software_engineer"]}, "make_default": True}
    )).json()
    assert second["is_default"] and second["filters"]["role"] == ["software_engineer"]
    listed = {f["id"]: f["is_default"] for f in (await student.get(SAVED)).json()}
    assert listed == {first["id"]: False, second["id"]: True}


@pg
async def test_rename_update_and_make_default(student):
    one = (await student.post(SAVED, json={"name": "One", "filters": BODY})).json()
    two = (await student.post(SAVED, json={"name": "Two", "filters": {}})).json()

    renamed = await student.patch(f"{SAVED}/{two['id']}", json={"name": "  Remote Only "})
    assert renamed.status_code == 200 and renamed.json()["name"] == "Remote Only"

    # Update replaces every pick, roles and places included.
    updated = await student.patch(
        f"{SAVED}/{one['id']}", json={"filters": {"location": ["US-NY"], "work_style": ["onsite"]}}
    )
    assert updated.status_code == 200
    got = updated.json()
    assert got["name"] == "One"
    assert (got["filters"]["location"], got["filters"]["role"]) == (["US-NY"], [])
    assert got["filters"]["work_style"] == ["onsite"] and got["filters"]["visa"] is None
    assert got["updated_at"] > one["updated_at"]

    made = await student.patch(f"{SAVED}/{two['id']}", json={"is_default": True})
    assert made.json()["is_default"]
    listed = {f["name"]: f["is_default"] for f in (await student.get(SAVED)).json()}
    assert listed == {"One": False, "Remote Only": True}
    # The older route reads the default.
    assert (await student.get(PREFERENCES)).json()["location"] == []


@pg
async def test_a_save_answers_even_when_another_tab_deletes_it_right_after(student, database, monkeypatch):
    one = (await student.post(SAVED, json={"name": "One", "filters": BODY})).json()
    commit = AsyncSession.commit

    async def commit_then_delete(self):
        await commit(self)
        async with get_engine().begin() as other_tab:
            await other_tab.execute(text("DELETE FROM saved_filters"))

    monkeypatch.setattr(AsyncSession, "commit", commit_then_delete)
    changed = await student.patch(f"{SAVED}/{one['id']}", json={"name": "Renamed"})
    assert (changed.status_code, changed.json()["name"]) == (200, "Renamed")
    made = await student.post(SAVED, json={"name": "Two", "filters": BODY})
    assert (made.status_code, made.json()["filters"]) == (201, one["filters"])


@pg
async def test_deleting_the_default_makes_the_oldest_left_the_default(student):
    one, two, three = [
        (await student.post(SAVED, json={"name": name, "filters": {}})).json()
        for name in ("One", "Two", "Three")
    ]
    await student.patch(f"{SAVED}/{three['id']}", json={"is_default": True})
    assert (await student.delete(f"{SAVED}/{three['id']}")).status_code == 204
    listed = [(f["name"], f["is_default"]) for f in (await student.get(SAVED)).json()]
    assert listed == [("One", True), ("Two", False)]
    # A plain delete leaves the default where it is.
    assert (await student.delete(f"{SAVED}/{two['id']}")).status_code == 204
    assert [(f["name"], f["is_default"]) for f in (await student.get(SAVED)).json()] == [("One", True)]
    assert (await student.delete(f"{SAVED}/{one['id']}")).status_code == 204
    assert (await student.get(SAVED)).json() == []


@pg
async def test_another_students_saved_filter_is_not_found(student, database):
    other = uuid.uuid4()
    async with database() as session:
        await session.execute(text("INSERT INTO auth.users (id) VALUES (:id)"), {"id": other})
        await session.execute(
            text("INSERT INTO applicant_profiles (id, email, full_name) VALUES (:id, 'b@example.com', 'B')"),
            {"id": other},
        )
        theirs = await session.scalar(
            text("INSERT INTO saved_filters (applicant_id, name, is_default) VALUES (:id, 'Theirs', true)"
                 " RETURNING id"),
            {"id": other},
        )
        await session.commit()
    assert (await student.patch(f"{SAVED}/{theirs}", json={"name": "Mine"})).status_code == 404
    assert (await student.delete(f"{SAVED}/{theirs}")).status_code == 404
    assert (await student.patch(f"{SAVED}/{uuid.uuid4()}", json={"name": "Mine"})).status_code == 404


# The migration that copied Job Preferences in (0e7b3c9d5a21) -------------------


def _migration():
    path = next((Path(__file__).parents[1] / "alembic" / "versions").glob("0e7b3c9d5a21_*.py"))
    spec = importlib.util.spec_from_file_location("saved_filters_migration", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pg
async def test_the_migration_copies_each_students_preferences_into_a_default(database):
    migration = _migration()
    students = {name: uuid.uuid4() for name in ("roles", "typed", "none")}
    async with database() as session:
        for name, sid in students.items():
            await session.execute(text("INSERT INTO auth.users (id) VALUES (:id)"), {"id": sid})
            await session.execute(
                text("INSERT INTO applicant_profiles (id, email, full_name) VALUES (:id, :email, 'S')"),
                {"id": sid, "email": f"{name}@example.com"},
            )
        await session.execute(text(
            "INSERT INTO applicant_preferences (applicant_id, work_styles, levels, job_types,"
            " start_terms, min_pay, pay_per, visa) VALUES (:id, '{remote}', '{new_grad}',"
            " '{internship}', '{summer-2027}', 45, 'hour', 'sponsors')"
        ), {"id": students["roles"]})
        await session.execute(text(
            "INSERT INTO applicant_job_roles (applicant_id, role_slug) VALUES"
            " (:id, 'software_engineer'), (:id, 'data_scientist')"
        ), {"id": students["roles"]})
        await session.execute(text(
            "INSERT INTO applicant_locations (applicant_id, country, state) VALUES"
            " (:id, 'US', 'US-CA'), (:id, 'US', NULL)"
        ), {"id": students["roles"]})
        await session.execute(text(
            "INSERT INTO applicant_preferences (applicant_id, custom_roles) VALUES (:id, '{UX Researcher}')"
        ), {"id": students["typed"]})
        await session.execute(text(
            "INSERT INTO applicant_preferences (applicant_id) VALUES (:id)"
        ), {"id": students["none"]})
        for statement in (migration.COPY_FILTERS, migration.COPY_ROLES, migration.COPY_PLACES):
            await session.execute(text(statement))
        await session.commit()

    for name, sid in students.items():
        app.dependency_overrides[get_current_account] = lambda sid=sid: _account(sid)
        try:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
                saved = (await http.get(f"/applicants/{sid}/saved-filters")).json()
        finally:
            app.dependency_overrides.pop(get_current_account, None)
        assert len(saved) == 1 and saved[0]["is_default"], name
        got = saved[0]
        if name == "roles":
            # Named after the roles' first name alphabetically.
            assert got["name"] == "Data Scientist"
            f = got["filters"]
            assert f["role"] == ["data_scientist", "software_engineer"]
            assert sorted(f["location"]) == ["US", "US-CA"]
            assert (f["work_style"], f["experience"], f["job_type"]) == (["remote"], ["new_grad"], ["internship"])
            assert (f["start_term"], f["min_pay"], f["pay_per"], f["visa"]) == (
                ["summer-2027"], 45, "hour", "sponsors",
            )
        elif name == "typed":
            assert got["name"] == "UX Researcher"
            assert got["filters"]["custom_role"] == ["UX Researcher"]
        else:
            assert got["name"] == "My Filters"
