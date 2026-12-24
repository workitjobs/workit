"""An organization's description, kept apart from its name (KAN-893).

"Lakeside Labs (Series A Fintech Startup)" was saved as the company's name
by both readings, so every form got the description as part of it. The rule
that splits it (`resume_parser.split_organization_note`), both readings,
the merge, the printed page and Word file, the sent resume's hash, the
line typed on the page, and what reaches a form. Made-up data only."""

import dataclasses
import io
import json
import uuid
from types import SimpleNamespace

import httpx
import pytest
from docx import Document
from sqlalchemy import text
from workit_scout.identity import Identity
from workit_scout.testing import ScriptedLLM

from app.auto_apply import written
from app.deps import get_current_account
from app.main import app
from app.schemas.auth import AccountType, AuthenticatedAccount
from app.services import resume_render, sent_resumes
from app.services.bank_import import read, read_resume
from app.services.keywords import _shown_text
from app.services.resume_lines import parse
from app.services.resume_render.fields import heading
from app.services.resume_render.sample import IDENTITY, VIEW
from app.services.resume_render.word import render_docx
from app.services.resume_view import ResumeView, ViewEntry, ViewSection, view_from_json
from app.services.sent_resumes import content_hash
from app.utils.resume_parser import split_organization_note

pytestmark = pytest.mark.anyio

# The layout that showed the problem: a description in brackets after the
# company's name, on a line of its own above the roles
RESUME = """\
JORDAN RIVERA
jordan@example.com •  (555) 010-0142  • jordanr.dev  •  linkedin.com/in/jordan-rivera
EDUCATION
Riverside State University | Riverside, CA  Expected May 2027
B.S. in Computer Science  |  Minor in Economics  |  Concentration in Human-Computer Interaction
Relevant Courses: Data Structures, Software Engineering, Technical Writing
SKILLS
Engineering: TypeScript, React, Python, PostgreSQL
Design: Prototyping, User Research
Tools: Figma, Storybook, Vercel
EXPERIENCE
Lakeside Labs (Series A Fintech Startup)
Software Engineer  June 2025 - August 2026
• Built a payments dashboard used by 40 support agents, cutting refund handling time by half.
• Shipped a design system of 30 components shared by two product teams.
Software Engineering Intern  January 2025 - May 2025
• Wrote integration tests for the billing service, raising coverage from 40% to 75%.
PROJECTS
Signal Lab Website | Research Group Site  2024
React, Tailwind CSS
• Rebuilt the lab's site, cutting page load time from 4 s to 1 s.
"""

NAME, NOTE = "Lakeside Labs", "Series A Fintech Startup"
PRINTED = "Lakeside Labs (Series A Fintech Startup)"


# --- the rule ------------------------------------------------------------------


@pytest.mark.parametrize(("written_as", "name", "note"), [
    (PRINTED, NAME, NOTE),
    ("Harbor Robotics Corporation (Seed-Stage AI Startup)", "Harbor Robotics Corporation", "Seed-Stage AI Startup"),
    # two words, with a word that names a kind of organization, a number or
    # a word in lower case
    ("Harbor Robotics (Series A)", "Harbor Robotics", "Series A"),
    ("Harbor Robotics (Stealth Startup)", "Harbor Robotics", "Stealth Startup"),
    ("Harbor Robotics (YC W24)", "Harbor Robotics", "YC W24"),
    ("Harbor Robotics (acquired by Initech)", "Harbor Robotics", "acquired by Initech"),
    ("Harbor Robotics  ( Series   A Startup )", "Harbor Robotics", "Series A Startup"),
])
def test_a_description_in_brackets_comes_off_the_name(written_as, name, note):
    assert split_organization_note(written_as) == (name, note)


@pytest.mark.parametrize("name", [
    # one word: a parent company, an acronym, an old name
    "brightwell (Lakeside)",
    "Association for Computing Machinery (ACM)",
    # two plain capitalized words read as a name
    "Signal Lab (Riverside State)",
    # a list: tools (split_tools) or a place
    "Harbor Robotics (React, Firebase)",
    "Lakeside Labs (Riverside, CA)",
    # not at the end, nothing before it, or a second bracket
    "Lakeside (Series A Startup) Labs",
    "(Series A Fintech Startup)",
    "Lakeside Labs (LL) (Series A Startup)",
    "Lakeside Labs",
])
def test_a_bracket_that_is_part_of_the_name_stays(name):
    assert split_organization_note(name) == (name, None)


# --- the readings --------------------------------------------------------------


def _jobs(entries) -> list[tuple]:
    return [(e.title, e.organization, e.organization_note) for e in entries if e.section.value == "experience"]


def test_the_parser_saves_the_name_and_the_description_apart():
    entries, _ = read(RESUME)
    assert _jobs(entries) == [
        ("Software Engineer", NAME, NOTE),
        ("Software Engineering Intern", NAME, NOTE),
    ]


def _job(organization: str, note: str | None = None, title: str = "Software Engineer") -> dict:
    return {"section": "experience", "title": title, "organization": organization, "organization_note": note,
            "start_month": "2025-06", "end_month": "2026-08", "end_kind": "month",
            "bullets": ["Built a payments dashboard used by 40 support agents, cutting refund handling time by half."]}


async def _model_reads(*jobs: dict):
    reply = {"entries": list(jobs), "skills": []}
    return await read_resume(RESUME, ScriptedLLM([json.dumps(reply)]), Identity())


async def test_a_name_the_model_copies_whole_is_split_by_the_parsers_rule():
    # Five live readings of five kept the description in the name
    reading = await _model_reads(_job(PRINTED))
    assert reading.read_by == "model"
    assert _jobs(reading.entries)[0] == ("Software Engineer", NAME, NOTE)


async def test_the_models_own_field_is_kept_and_a_copy_in_the_name_comes_off():
    assert _jobs((await _model_reads(_job(NAME, NOTE))).entries)[0] == ("Software Engineer", NAME, NOTE)
    assert _jobs((await _model_reads(_job(PRINTED, NOTE))).entries)[0] == ("Software Engineer", NAME, NOTE)


async def test_a_description_the_resume_does_not_hold_is_dropped():
    reading = await _model_reads(_job(NAME, "Fortune 500 Healthcare Company"))
    assert _jobs(reading.entries)[0] == ("Software Engineer", NAME, NOTE)  # the parser's, for the same name


async def test_the_parser_fills_a_description_the_model_left_out_only_for_the_same_name():
    reading = await _model_reads(_job(NAME))
    assert _jobs(reading.entries)[0] == ("Software Engineer", NAME, NOTE)


async def test_a_bracket_in_a_name_stays_in_the_models_reading_too():
    text_ = RESUME.replace(PRINTED, "brightwell (Lakeside)")
    reply = {"entries": [_job("brightwell (Lakeside)")], "skills": []}
    reading = await read_resume(text_, ScriptedLLM([json.dumps(reply)]), Identity())
    assert _jobs(reading.entries)[0] == ("Software Engineer", "brightwell (Lakeside)", None)


# --- the printed page ------------------------------------------------------------


def _with_job(view: ResumeView, note: str | None) -> ResumeView:
    """The view with one job as its Experience: in place of the sample's,
    since the page prints one section of each kind."""
    job = ViewEntry(uuid.UUID(int=93), "experience", "Software Engineer", organization=NAME, organization_note=note,
                    location="Riverside, CA")
    jobs = ViewSection("experience", (job,))
    others = tuple(s for s in view.sections if s.section != "experience")
    return dataclasses.replace(view, sections=(jobs, *others))


def test_the_page_and_the_word_file_print_the_name_with_its_description():
    view = _with_job(VIEW, NOTE)
    job = view.sections[0].entries[0]
    assert heading(job).subtitle == PRINTED
    assert "Lakeside Labs (Series A Fintech Startup)" in resume_render.latex(view, IDENTITY, "jakes")
    doc = Document(io.BytesIO(render_docx(view, IDENTITY)))
    assert any(PRINTED in p.text for p in doc.paragraphs)


def test_a_description_with_no_name_prints_nothing():
    lone = ViewEntry(uuid.UUID(int=94), "experience", "Software Engineer", organization_note=NOTE)
    assert heading(lone).subtitle == ""


def test_a_resume_with_no_description_hashes_as_before(monkeypatch):
    plain = _with_job(VIEW, None)
    assert content_hash(plain, IDENTITY, "jakes") != content_hash(_with_job(VIEW, NOTE), IDENTITY, "jakes")
    # A resume sent before the field still repeats: an empty note is left
    # out of what is hashed
    hashed: list[str] = []
    dumps = sent_resumes.json.dumps
    monkeypatch.setattr(sent_resumes.json, "dumps", lambda *a, **k: hashed.append(dumps(*a, **k)) or hashed[-1])
    content_hash(plain, IDENTITY, "jakes")
    assert '"organization_note"' not in hashed[0]


def test_a_snapshot_from_before_the_field_reads_back_with_none():
    view = _with_job(VIEW, NOTE)
    data = json.loads(json.dumps(dataclasses.asdict(view), default=str))
    assert view_from_json(data) == view
    for section in data["sections"]:
        for entry in section["entries"]:
            del entry["organization_note"]
    assert all(e.organization_note is None for s in view_from_json(data).sections for e in s.entries)


def test_the_keyword_match_reads_the_description_the_page_prints():
    assert "Fintech" in _shown_text(_with_job(ResumeView(), NOTE))


# --- the line typed on the page --------------------------------------------------


def test_a_typed_organization_line_is_the_name_and_its_description():
    assert parse("organization", f" {PRINTED} ").changes == {"organization": NAME, "organization_note": NOTE}
    assert parse("organization", "brightwell (Lakeside)").changes == {
        "organization": "brightwell (Lakeside)", "organization_note": None}
    # Taking the bracket off the page takes the description off
    assert parse("organization", NAME).changes == {"organization": NAME, "organization_note": None}
    assert parse("organization", "  ").changes == {"organization": None, "organization_note": None}


# --- what reaches a form -------------------------------------------------------------


def _bank(note: str | None) -> SimpleNamespace:
    row = SimpleNamespace(
        section="experience", title="Software Engineer", organization=NAME, organization_note=note,
        location=None, degree=None, field_of_study=None, gpa=None, gpa_scale=None, honors=None, issuer=None,
        coursework=[], tools=[], start_month=None, end_month=None, award_date=None)
    return SimpleNamespace(entries=[SimpleNamespace(row=row, bullets=[])], skills=[])


def test_the_connector_names_the_company_alone_and_keeps_its_description_as_a_fact():
    bank = _bank(NOTE)
    assert written.places(bank) == [NAME]
    assert written._heading(bank.entries[0]) == f"Software Engineer, {NAME}"
    facts = written.bank_facts(bank)[0]
    assert facts.splitlines()[0] == f"## Software Engineer, {NAME}"
    assert NOTE in facts


@pytest.fixture
async def student(database):
    applicant_id = uuid.uuid4()
    async with database() as session:
        await session.execute(text("INSERT INTO auth.users (id) VALUES (:id)"), {"id": applicant_id})
        await session.execute(
            text("INSERT INTO applicant_profiles (id, email, full_name) VALUES (:id, :email, 'Jordan Rivera')"),
            {"id": applicant_id, "email": f"{applicant_id.hex[:8]}@example.com"},
        )
        await session.commit()
    app.dependency_overrides[get_current_account] = lambda: AuthenticatedAccount(
        id=applicant_id, email="jordan@example.com", full_name="Jordan Rivera",
        account_type=AccountType.APPLICANT, onboarding_completed=True,
    )
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            yield client, applicant_id
    finally:
        app.dependency_overrides.pop(get_current_account, None)


async def test_an_upload_saves_the_name_alone_where_forms_read_it(student, database):
    # The extension's Fill engine reads each job's `organization` from GET
    # /bank as the employer (engine.js `workitProfile`), so the name is all
    # it gets; the description travels in its own field
    client, applicant_id = student
    resume_id = uuid.uuid4()
    async with database() as session:
        await session.execute(
            text("INSERT INTO resumes (id, applicant_id, original_filename, storage_path, status, raw_text)"
                 " VALUES (:id, :a, 'resume.pdf', :path, 'parsed', :raw)"),
            {"id": resume_id, "a": applicant_id, "path": f"{applicant_id}/{resume_id}.pdf", "raw": RESUME},
        )
        await session.commit()
    bank = f"/applicants/{applicant_id}/bank"
    assert (await client.post(f"{bank}/import", json={"resume_id": str(resume_id)})).status_code == 200

    jobs = [e for e in (await client.get(bank)).json()["entries"] if e["section"] == "experience"]
    assert {(e["organization"], e["organization_note"]) for e in jobs} == {(NAME, NOTE)}

    # The editor's PATCH clears it, and a second write keeps the name
    job = jobs[0]["id"]
    res = await client.patch(f"{bank}/entries/{job}", json={"organization_note": None})
    assert (res.status_code, res.json()["organization"], res.json()["organization_note"]) == (200, NAME, None)
