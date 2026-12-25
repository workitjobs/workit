"""A school's minors and concentration in fields of their own (KAN-891).

Until then the parser and the AI reading joined them into the field of study
("Computer Science, minor in Economics"), and the AI dropped them on the
layout below in 5 of 5 live readings. A form's Discipline got the whole
line. These check both readers, the merge, the PDF and Word line, the sent
resume's hash, intake, the Apply import and the migration that moves the
old rows. The resume is made up.
"""

import dataclasses
import importlib.util
import io
import json
import uuid
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy import text
from workit_scout.identity import Identity
from workit_scout.testing import ScriptedLLM

from app.models.dto import bank_section
from app.schemas.bank import EntryFields, ModelReading
from app.schemas.intake import IntakeDraft
from app.scripts.import_apply_profile import _study
from app.services import sent_resumes
from app.services.bank_import import model_drafts, read, read_resume
from app.services.intake import _study_apart
from app.services.keywords import _shown_text
from app.services.resume_render.fields import concentration_text, heading, minors_text
from app.services.resume_render.sample import IDENTITY, VIEW
from app.services.resume_view import ResumeView, ViewEntry, ViewSection, view_from_json
from app.services.sent_resumes import content_hash
from app.utils.resume_parser import Study, parse_resume, split_study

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
"""

HCI = "Concentration in Human-Computer Interaction"
DEGREE_LINE = "B.S. in Computer Science, Minor in Economics, Concentration in Human-Computer Interaction"


def _school(entries):
    [school] = [e for e in entries if e.section is bank_section.education]
    return school


# --- the rule: a major, its minors and its concentration ---------------------

@pytest.mark.parametrize(("field", "study"), [
    # the forms the parser and the AI reading wrote before KAN-891
    ("Computer Science, minor in Economics", Study("Computer Science", ("Economics",))),
    ("Computer Science, minor in Economics, specialization in AI/ML",
     Study("Computer Science", ("Economics",), "Specialization in AI/ML")),
    ("Computer Science, Honors, minor in Mathematics", Study("Computer Science, Honors", ("Mathematics",))),
    # honors written after a minor stay with the major (KAN-813)
    ("Computer Science, minor in Economics, magna cum laude",
     Study("Computer Science, magna cum laude", ("Economics",))),
    # the AI's as-written forms
    ("Biology with a Minor in Chemistry", Study("Biology", ("Chemistry",))),
    ("Biology (Minor in Chemistry)", Study("Biology", ("Chemistry",))),
    ("Biology, Double Minor in Art and Music", Study("Biology", ("Art", "Music"))),
    ("Biology | Minor in Writing & Rhetoric", Study("Biology", ("Writing & Rhetoric",))),
    ("Biology; Minor: Writing & Rhetoric", Study("Biology", ("Writing & Rhetoric",))),
    ("Minors in Economics, Math and Physics", Study(None, ("Economics", "Math", "Physics"))),
    ("Computer Science (Concentration in HCI)", Study("Computer Science", (), "Concentration in HCI")),
    ("Computer Science, Track: Systems", Study("Computer Science", (), "Track in Systems")),
    # a second major stays in the field of study, as the team decided
    ("Computer Science and Economics", Study("Computer Science and Economics")),
    # no part: a word that only starts like one, a hyphen in a name
    ("Minority Studies", Study("Minority Studies")),
    ("Human-Computer Interaction", Study("Human-Computer Interaction")),
    ("", Study(None)),
])
def test_a_field_of_study_reads_apart_into_its_major_minors_and_concentration(field, study):
    assert split_study(field) == study


# --- both readers --------------------------------------------------------------

def test_the_parser_fills_the_major_the_minor_and_the_concentration():
    [school] = parse_resume(RESUME).education
    assert (school.field_of_study, school.minors, school.concentration) == ("Computer Science", ["Economics"], HCI)

    # and the import's draft carries them into the bank
    entries, _ = read(RESUME)
    school = _school(entries)
    assert (school.field_of_study, school.minors, school.concentration) == ("Computer Science", ["Economics"], HCI)


def test_a_minor_on_a_bullet_of_its_own_is_the_minor_and_no_bullet():
    entries, _ = read("EDUCATION\nHillcrest State University  May 2027\nB.S. in Biology\n"
                      "• Minor in Chemistry\n• Dean's List\n")
    school = _school(entries)
    assert (school.field_of_study, school.minors, school.bullets) == ("Biology", ["Chemistry"], ["Dean's List"])


def _model(school: dict) -> list[str]:
    return [json.dumps({"entries": [{"section": "education", "title": "Riverside State University",
                                     "degree": "B.S.", **school}],
                        "skills": []})]


@pytest.mark.anyio
async def test_a_model_that_drops_the_minor_and_concentration_gets_the_parsers():
    # The live AI's reading of this layout (5 of 5 times, 2026-11-16): the
    # major alone, the minor and the concentration gone
    reading = await read_resume(RESUME, ScriptedLLM(_model({"field_of_study": "Computer Science"})), Identity())
    assert reading.read_by == "model"
    school = _school(reading.entries)
    assert (school.field_of_study, school.minors, school.concentration) == ("Computer Science", ["Economics"], HCI)


@pytest.mark.anyio
async def test_a_model_that_reads_them_fills_all_three_fields():
    reply = _model({"field_of_study": "Computer Science", "minors": ["Economics"], "concentration": HCI})
    school = _school((await read_resume(RESUME, ScriptedLLM(reply), Identity())).entries)
    assert (school.field_of_study, school.minors, school.concentration) == ("Computer Science", ["Economics"], HCI)


def test_the_models_concentration_keeps_the_resumes_word():
    # The subject alone takes the word the resume writes before it
    text_ = "Education\nRiverside State University\nB.S. in Biology  |  Specialization in Genetics\n"
    reading = ModelReading.model_validate({"entries": [
        {"section": "education", "title": "Riverside State University", "field_of_study": "Biology",
         "minors": ["Minor in Biology"], "concentration": "Genetics"},
    ]})
    [school] = model_drafts(reading, text_)
    assert (school.concentration, school.minors) == ("Specialization in Genetics", ["Biology"])


def test_a_minor_the_resume_does_not_back_is_dropped_and_a_role_holds_none():
    text_ = "Education\nRiverside State University\nB.S. in Biology  |  Minor in Chemistry\n"
    reading = ModelReading.model_validate({"entries": [
        {"section": "education", "title": "Riverside State University", "minors": ["Chemistry", "Astronomy"]},
        # a role with minors would fail the entry schema and be dropped whole
        {"section": "experience", "title": "Riverside State University", "minors": ["Chemistry"],
         "concentration": "Concentration in X"},
    ]})
    school, role = model_drafts(reading, text_)
    assert school.minors == ["Chemistry"]
    assert (role.minors, role.concentration) == ([], None)


def test_only_a_school_holds_minors_or_a_concentration():
    with pytest.raises(ValidationError, match="minors"):
        EntryFields.model_validate({"section": "projects", "title": "Robot", "minors": ["Art"]})
    with pytest.raises(ValidationError, match="concentration"):
        EntryFields.model_validate({"section": "experience", "title": "Intern", "concentration": "Track in X"})
    # PATCH clears the list with null
    assert EntryFields.model_validate({"section": "education", "title": "X", "minors": None}).minors == []


# --- the PDF and the Word file -------------------------------------------------

def _view(**school) -> ResumeView:
    entry = ViewEntry(uuid.UUID(int=91), "education", "Riverside State University", degree="B.S.",
                      field_of_study="Computer Science", **school)
    return ResumeView(sections=(ViewSection("education", (entry,)),))


def test_the_degree_line_prints_the_minor_and_concentration_after_the_major():
    [entry] = _view(minors=("Economics",), concentration=HCI).sections[0].entries
    assert heading(entry).subtitle == DEGREE_LINE
    # empty, the line is what it printed before them
    [plain] = _view().sections[0].entries
    assert heading(plain).subtitle == "B.S. in Computer Science"


def test_two_minors_are_listed_and_a_subject_alone_is_a_concentration():
    assert minors_text(("Art", "Music")) == "Minors in Art and Music"
    assert minors_text(("Art", "Music", "Film")) == "Minors in Art, Music and Film"
    assert concentration_text("Finance") == "Concentration in Finance"
    assert concentration_text("specialization in AI/ML") == "Specialization in AI/ML"


def test_the_word_file_prints_the_same_degree_line():
    from docx import Document

    from app.services.resume_render.word import render_docx

    view = _view(minors=("Economics",), concentration=HCI)
    texts = [p.text for p in Document(io.BytesIO(render_docx(view, IDENTITY))).paragraphs]
    assert any(t.startswith(DEGREE_LINE) for t in texts)


def test_the_pdf_prints_the_degree_line():
    from app.services.resume_render import TectonicUnavailable, render

    try:
        rendered = render(_view(minors=("Economics",), concentration=HCI), IDENTITY, "jakes")
    except TectonicUnavailable as exc:
        pytest.skip(f"tectonic not set up ({exc}); run python3 scripts/fetch_tectonic.py")
    from pdfminer.high_level import extract_text

    assert DEGREE_LINE in " ".join(extract_text(io.BytesIO(rendered.pdf)).split())


# --- a sent resume's hash and snapshot -----------------------------------------

def test_empty_minors_and_concentration_keep_a_sent_resumes_old_hash(monkeypatch):
    # A sent resume made before KAN-891 must still repeat: its view had
    # neither key, so an empty one stays out of the hash
    assert content_hash(VIEW, IDENTITY, "jakes") != content_hash(
        dataclasses.replace(VIEW, sections=(*VIEW.sections, *_view(minors=("Art",)).sections)), IDENTITY, "jakes")
    hashed: list[str] = []
    dumps = sent_resumes.json.dumps
    monkeypatch.setattr(sent_resumes.json, "dumps", lambda *a, **k: hashed.append(dumps(*a, **k)) or hashed[-1])
    content_hash(_view(), IDENTITY, "jakes")
    assert '"minors"' not in hashed[0] and '"concentration"' not in hashed[0]


def test_a_snapshot_from_before_reads_back_with_none():
    view = _view(minors=("Economics",), concentration=HCI)
    data = json.loads(json.dumps(dataclasses.asdict(view), default=str))
    assert view_from_json(data) == view
    for entry in data["sections"][0]["entries"]:
        del entry["minors"], entry["concentration"]
    [entry] = view_from_json(data).sections[0].entries
    assert (entry.minors, entry.concentration) == ((), None)


def test_the_keyword_match_reads_the_minor_and_concentration():
    shown = _shown_text(_view(minors=("Economics",), concentration=HCI))
    assert "Economics" in shown and HCI in shown


# --- what goes to a form, Apply and intake: the major alone -----------------

def test_intake_moves_a_minor_out_of_the_major():
    draft = IntakeDraft(section=bank_section.education, title="Riverside State University",
                        field_of_study="Computer Science, minor in Economics", minors=["Statistics"])
    moved = _study_apart(draft)
    assert (moved.field_of_study, moved.minors) == ("Computer Science", ["Statistics", "Economics"])
    # a major alone, or another section, is left as it is
    assert _study_apart(moved) == moved


@pytest.mark.parametrize(("school", "study"), [
    ({"majors": ["Computer Science"]}, {"field_of_study": "Computer Science"}),
    # a second major stays in the field of study; the import kept the first alone
    ({"majors": ["Computer Science", "Economics"], "minors": ["Spanish", "spanish"]},
     {"field_of_study": "Computer Science and Economics", "minors": ["Spanish"]}),
    ({"majors": ["Computer Science, minor in Math"], "minors": []},
     {"field_of_study": "Computer Science", "minors": ["Math"]}),
])
def test_the_apply_import_keeps_the_majors_apart_from_the_minors(school, study):
    assert _study(school) == study


# --- the database: the migration that moves old rows ---------------------------
# (an upload's three fields: test_bank_import.py, "KAN-891")

def _migration():
    path = next(Path(__file__).parents[1].glob("alembic/versions/*_bank_entries_minors_concentration.py"))
    spec = importlib.util.spec_from_file_location("minors_migration", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Fields of study as the bank holds them before the migration: the parser's
# and the AI's joined forms, as-written ones, and fields with no part
OLD_FIELDS = [
    "Computer Science, minor in Economics",
    "Computer Science, minor in Economics, specialization in AI/ML",
    "Computer Science, Honors, minor in Mathematics",
    "Computer Science, minor in Economics, magna cum laude",
    "Biology with a Minor in Chemistry",
    "Biology (Minor in Chemistry)",
    "Biology, Double Minor in Art and Music",
    "Biology, minors in Art, Music and Film",
    "Biology; Minor: Writing & Rhetoric",
    "Computer Science (Concentration in HCI)",
    "Computer Science, emphasis in Data, Minor in Economics",
    "Computer Science, Minor in Economics, Minor in economics",
    "Computer Science and Economics",
    "Minority Studies",
    "Human-Computer Interaction",
]


@pytest.mark.anyio
async def test_the_migration_moves_old_minors_and_concentrations_by_the_parsers_rule(database):
    migration = _migration()
    async with database() as s:
        applicant_id = uuid.uuid4()
        await s.execute(text("INSERT INTO auth.users (id) VALUES (:id)"), {"id": applicant_id})
        await s.execute(text("INSERT INTO applicant_profiles (id, email, full_name) VALUES (:id, :e, 'Jordan Rivera')"),
                        {"id": applicant_id, "e": f"{applicant_id}@example.com"})
        ids = []
        for field in OLD_FIELDS:
            ids.append(await s.scalar(text(
                "INSERT INTO bank_entries (applicant_id, section, title, field_of_study)"
                " VALUES (:a, 'education', 'Riverside State University', :f) RETURNING id"),
                {"a": applicant_id, "f": field}))
        await s.execute(migration.move())
        await s.commit()

        for entry_id, field in zip(ids, OLD_FIELDS, strict=True):
            row = (await s.execute(text(
                "SELECT field_of_study, minors, concentration FROM bank_entries WHERE id = :id"), {"id": entry_id})).one()
            study = split_study(field)
            assert (row.field_of_study, tuple(row.minors), row.concentration) == (
                study.major, study.minors, study.concentration), field

        # The downgrade's way back is the parser's old form
        await s.execute(text(migration.JOIN))
        assert await s.scalar(text("SELECT field_of_study FROM bank_entries WHERE id = :id"), {"id": ids[1]}) == (
            "Computer Science, minor in Economics, specialization in AI/ML")
        await s.rollback()


@pytest.mark.anyio
async def test_the_database_refuses_minors_outside_a_school(database):
    async with database() as s:
        applicant_id = uuid.uuid4()
        await s.execute(text("INSERT INTO auth.users (id) VALUES (:id)"), {"id": applicant_id})
        await s.execute(text("INSERT INTO applicant_profiles (id, email, full_name) VALUES (:id, :e, 'Jordan Rivera')"),
                        {"id": applicant_id, "e": f"{applicant_id}@example.com"})
        with pytest.raises(Exception, match="bank_entries_study_check"):
            await s.execute(text("INSERT INTO bank_entries (applicant_id, section, title, minors)"
                                 " VALUES (:a, 'projects', 'Robot', '{Art}')"), {"a": applicant_id})
        await s.rollback()
