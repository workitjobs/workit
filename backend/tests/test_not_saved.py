"""The parse preview's Not Saved lines (KAN-897, `services/not_saved.py`):
the resume's lines whose words no saved field holds. Pure: AI replies are
replayed through `read_resume` with ScriptedLLM, never a live model. The
preview route's own test is in `test_bank_import.py`, "the parse preview"."""

import copy
import json

import pytest
from workit_scout.identity import Identity
from workit_scout.testing import ScriptedLLM

from app.schemas.bank import DraftEntry
from app.services.bank_import import read, read_resume
from app.services.not_saved import not_saved_lines

# Made up, in the layout whose live readings lost lines (2026-11-16)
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
Certificates: AWS Certified Cloud Practitioner, Google UX Design Certificate
EXPERIENCE
Lakeside Labs (Series A Fintech Startup)
Software Engineer  June 2025 - August 2026
• Built a payments dashboard used by 40 support agents, cutting refund handling time by half.
• Shipped a design system of 30 components shared by two product teams.
Software Engineering Intern  January 2025 - May 2025
• Wrote integration tests for the billing service, raising coverage from 40% to 75%.
PROJECTS
budgetbuddy.app | Personal Finance Tracker  September 2025 - Present
Next.js, TypeScript, Supabase (PostgreSQL)
• Lead a 3-person team building a budgeting app with 200 weekly users.
Signal Lab Website | Research Group Site  2024
React, Tailwind CSS
• Rebuilt the lab's site, cutting page load time from 4 s to 1 s.
"""

HEADER = ["JORDAN RIVERA", "jordan@example.com", "(555) 010-0142", "jordanr.dev", "linkedin.com/in/jordan-rivera"]
# A line no reader saves: the skills catalog holds no soft skill, for either
# reading (`bank_import.skill_pairs`)
STRENGTHS = "Strengths: Teamwork, Mentoring, Public Speaking"
WITH_STRENGTHS = RESUME.replace("Tools: Figma, Storybook, Vercel\n", f"Tools: Figma, Storybook, Vercel\n{STRENGTHS}\n")

# An AI reply that saves every line of RESUME
FULL_REPLY = {
    "entries": [
        {"section": "education", "title": "Riverside State University", "location": "Riverside, CA",
         "end_month": "2027-05", "end_kind": "expected", "degree": "B.S.",
         "field_of_study": "Computer Science, minor in Economics, concentration in Human-Computer Interaction",
         "coursework": ["Data Structures", "Software Engineering", "Technical Writing"]},
        {"section": "experience", "title": "Software Engineer", "organization": "Lakeside Labs (Series A Fintech Startup)",
         "start_month": "2025-06", "end_month": "2026-08",
         "bullets": ["Built a payments dashboard used by 40 support agents, cutting refund handling time by half.",
                     "Shipped a design system of 30 components shared by two product teams."]},
        {"section": "experience", "title": "Software Engineering Intern",
         "organization": "Lakeside Labs (Series A Fintech Startup)", "start_month": "2025-01", "end_month": "2025-05",
         "bullets": ["Wrote integration tests for the billing service, raising coverage from 40% to 75%."]},
        {"section": "projects", "title": "budgetbuddy.app | Personal Finance Tracker", "start_month": "2025-09",
         "end_kind": "present", "tools": ["Next.js", "TypeScript", "Supabase (PostgreSQL)"],
         "bullets": ["Lead a 3-person team building a budgeting app with 200 weekly users."]},
        {"section": "projects", "title": "Signal Lab Website | Research Group Site", "end_month": "2024",
         "tools": ["React", "Tailwind CSS"],
         "bullets": ["Rebuilt the lab's site, cutting page load time from 4 s to 1 s."]},
        {"section": "certifications", "title": "AWS Certified Cloud Practitioner"},
        {"section": "certifications", "title": "Google UX Design Certificate"},
    ],
    "skills": [
        {"name": name, "group": group}
        for group, names in (("Engineering", ("TypeScript", "React", "Python", "PostgreSQL")),
                             ("Design", ("Prototyping", "User Research")),
                             ("Tools", ("Figma", "Storybook", "Vercel")))
        for name in names
    ],
}


def _without_certificates(reply: dict) -> dict:
    """The reply as the model gave it in 1 of 5 live readings: no Certificates."""
    reply = copy.deepcopy(reply)
    reply["entries"] = [e for e in reply["entries"] if e["section"] != "certifications"]
    return reply


async def _lines(reply: dict, text: str = RESUME) -> list[str]:
    reading = await read_resume(text, ScriptedLLM([json.dumps(reply)]), Identity())
    assert reading.read_by == "model"
    return not_saved_lines(text, reading.entries, reading.skills)


# --- the readings ---------------------------------------------------------------


@pytest.mark.anyio
async def test_a_line_no_reader_saves_is_listed():
    assert await _lines(FULL_REPLY, WITH_STRENGTHS) == [STRENGTHS]


@pytest.mark.anyio
async def test_certificates_the_reading_misses_are_saved_from_the_parsers():
    # The AI missed them in 1 of 5 live readings; the parser reads them as
    # certifications since KAN-890, so the merge adds them and none is listed
    assert await _lines(_without_certificates(FULL_REPLY)) == []


@pytest.mark.anyio
async def test_a_full_reading_lists_no_line():
    assert await _lines(FULL_REPLY) == []


@pytest.mark.anyio
async def test_a_minor_the_reading_dropped_is_saved_from_the_parsers():
    # Every live reading kept only the major; the parser reads the minor and
    # the concentration into their own fields since KAN-891 and fills the
    # twin's empty ones, so the line is saved
    reply = copy.deepcopy(FULL_REPLY)
    reply["entries"][0]["field_of_study"] = "Computer Science"
    assert await _lines(reply) == []


@pytest.mark.anyio
async def test_a_project_year_the_reading_lost_is_filled_from_the_parsers():
    # 2 of 5 live readings lost "2024"; the parser reads it since KAN-890 and
    # fills its twin's empty dates, so the line is saved
    reply = copy.deepcopy(FULL_REPLY)
    del reply["entries"][4]["end_month"]
    assert await _lines(reply) == []


@pytest.mark.anyio
async def test_a_company_description_the_reading_dropped_is_saved_from_the_parsers():
    # The parser reads the description into its own field since KAN-893 and
    # fills the twin's empty one, so the line is saved
    reply = copy.deepcopy(FULL_REPLY)
    for entry in reply["entries"][1:3]:
        entry["organization"] = "Lakeside Labs"
    assert await _lines(reply) == []


def test_the_parsers_reading_lists_the_line_it_cannot_save():
    entries, skills = read(WITH_STRENGTHS)
    assert not_saved_lines(WITH_STRENGTHS, entries, skills) == [STRENGTHS]


# --- what is never listed --------------------------------------------------------


@pytest.mark.anyio
async def test_the_header_lines_are_never_listed():
    # Not with a full reading, and not with a reading that saved nothing
    for lines in (await _lines(FULL_REPLY), not_saved_lines(RESUME, [], [])):
        assert not any(part in line for line in lines for part in HEADER)
    nothing = not_saved_lines(RESUME, [], [])
    # Below the header block every line with a word to lose is listed,
    # headings aside, as the resume writes it with its bullet mark off
    assert nothing[0] == "Riverside State University | Riverside, CA Expected May 2027"
    assert "Built a payments dashboard used by 40 support agents, cutting refund handling time by half." in nothing
    assert not {"EDUCATION", "SKILLS", "EXPERIENCE", "PROJECTS"} & set(nothing)


def test_an_objective_above_the_first_heading_is_header_too():
    text = "Jordan Rivera\nSeeking a summer 2027 internship in fintech.\nEXPERIENCE\nIntern at Signal Lab  2024\n"
    assert not_saved_lines(text, [], []) == ["Intern at Signal Lab 2024"]


def test_a_text_with_no_heading_lists_nothing():
    # Its header block cannot be told from its body
    assert not_saved_lines("Jordan Rivera\njordan@example.com\nBuilt a robot with Signal Lab\n", [], []) == []
    assert not_saved_lines(None, [], []) == []
    assert not_saved_lines("", [], []) == []


def test_a_line_of_dates_or_bullet_marks_alone_is_never_listed():
    text = "EXPERIENCE\nJune 2025 - Present\n•\n2024\nSummer 2023 – Fall 2024\nExpected Graduation: May 2027\n"
    assert not_saved_lines(text, [], []) == []


# --- the word check ------------------------------------------------------------


def _entry(**fields) -> DraftEntry:
    return DraftEntry(**{"section": "experience", "title": "Engineer", **fields})


def test_a_long_line_is_held_by_three_in_four_of_its_words_and_a_short_one_by_all():
    long = "EXPERIENCE\n• Built dashboards for support agents using React\n"
    # 5 of 6 words: a word the reader left out
    assert not_saved_lines(long, [_entry(bullets=["Built dashboards for support agents with React"])], []) == []
    # 4 of 6: under three in four
    assert not_saved_lines(long, [_entry(bullets=["Built dashboards for support"])], []) == [
        "Built dashboards for support agents using React"]
    short = "SKILLS\nTools: Figma, Storybook, Vercel\n"
    assert not_saved_lines(short, [], [("Figma", "Tools"), ("Storybook", "Tools"), ("Vercel", "Tools")]) == []
    assert not_saved_lines(short, [], [("Figma", "Tools"), ("Storybook", "Tools")]) == [
        "Tools: Figma, Storybook, Vercel"]


def test_every_number_must_be_saved():
    text = "EXPERIENCE\n• Cut refund handling time for 40 support agents by half using new tools\n"
    # 9 of 10 words, but the 40 is lost
    saved = [_entry(bullets=["Cut refund handling time for support agents by half using new tools"])]
    assert not_saved_lines(text, saved, []) == [
        "Cut refund handling time for 40 support agents by half using new tools"]


def test_a_label_before_a_colon_is_not_counted():
    text = "EDUCATION\nRelevant Coursework: Data Structures, Algorithms\n"
    school = DraftEntry(section="education", title="Riverside State University",
                        coursework=["Data Structures", "Algorithms"])
    assert not_saved_lines(text, [school], []) == []


def test_a_grade_is_matched_as_the_resume_writes_it():
    text = "EDUCATION\nRiverside State University\nGPA: 3.80/4.00\n"
    school = DraftEntry(section="education", title="Riverside State University", gpa=3.8, gpa_scale=4)
    assert not_saved_lines(text, [school], []) == []
    assert not_saved_lines(text, [school.model_copy(update={"gpa": None, "gpa_scale": None})], []) == [
        "GPA: 3.80/4.00"]


def test_a_line_is_listed_once():
    text = "PROJECTS\nSignal Lab Website\nSignal Lab Website\n"
    assert not_saved_lines(text, [], []) == ["Signal Lab Website"]
