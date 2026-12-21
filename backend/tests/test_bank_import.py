"""
Seam-1 tests for import (KAN-211, ADR 0003, ADR 0005) on real Postgres: an
upload, Import Updated Resume and Import Again read a resume and write it into
the experience bank as that upload's own entries and skills, replacing what
it owned and never merging into another resume's. Every reading asks the
model first while the student has an AI reading left, the parser behind it
(KAN-732, ADR 0007); conftest's `_model_down` makes the model unreachable in
every test that installs none, so those read with the parser.
backend/CLAUDE.md's Tests section has the setup.
"""

import json
import uuid

import httpx
import pytest
from openai import RateLimitError
from sqlalchemy import text
from workit_scout.testing import ScriptedLLM

from app.config import get_settings
from app.deps import get_current_account
from app.main import app
from app.routers import resumes as resumes_router
from app.routers.resumes import text_hash
from app.schemas.auth import AccountType, AuthenticatedAccount
from app.services.bank_import import read, skill_pairs
from app.services.text_extraction import Extracted
from app.utils.resume_parser import TextLink
from tests import fake_models

pytestmark = pytest.mark.anyio

# Starts at the first section header, like the parser fixtures: no contact details.
RESUME_TEXT = """\
Education
Riverside State University  Expected May 2099
B.S. in Mechanical Engineering
•GPA: 3.62
•Coursework: Thermodynamics, Fluid Mechanics, Statics
Experience
Harbor Robotics  Jun 2026 - Aug 2026
Mechanical Engineering Intern  Portland, OR
•Designed a sheet-metal bracket that cut assembly time by 20%
•Ran tolerance stack-up analyses in SolidWorks
Projects
Budget Buddy  Jan 2026 - Mar 2026
https://github.com/example/budget-buddy
•Built a shared expense tracker
Leadership & Activities
Society of Women Engineers  Sep 2025 - Present
Vice President  Riverside, CA
•Organized 12 technical workshops
Awards
Dean's List – Riverside State University  Dec 2025
Certifications
Certified SolidWorks Associate – Dassault Systemes
Skills
•Tools: SolidWorks, MATLAB
"""


async def _seed_applicant(session) -> uuid.UUID:
    applicant_id = uuid.uuid4()
    await session.execute(text("INSERT INTO auth.users (id) VALUES (:id)"), {"id": applicant_id})
    await session.execute(
        text("INSERT INTO applicant_profiles (id, email, full_name) VALUES (:id, :email, 'Sam Seeker')"),
        {"id": applicant_id, "email": f"{applicant_id.hex[:8]}@example.com"},
    )
    await session.commit()
    return applicant_id


async def _seed_resume(
    database, applicant_id: uuid.UUID, raw_text: str | None, *, minutes_ago: int = 0, digest: str | None = None
) -> uuid.UUID:
    resume_id = uuid.uuid4()
    async with database() as session:
        await session.execute(
            text(
                "INSERT INTO resumes (id, applicant_id, original_filename, storage_path, status, raw_text,"
                " text_hash, created_at)"
                " VALUES (:id, :applicant, 'resume.pdf', :path, 'parsed', :raw, :digest,"
                " now() - make_interval(mins => :ago))"
            ),
            {"id": resume_id, "applicant": applicant_id, "path": f"{applicant_id}/{resume_id}.pdf", "raw": raw_text,
             "digest": digest, "ago": minutes_ago},
        )
        await session.commit()
    return resume_id


async def _set_default(database, applicant_id: uuid.UUID, resume_id: uuid.UUID) -> None:
    async with database() as session:
        await session.execute(
            text("UPDATE applicant_profiles SET default_resume_id = :r WHERE id = :a"),
            {"r": resume_id, "a": applicant_id},
        )
        await session.commit()


def _sign_in(applicant_id: uuid.UUID) -> None:
    app.dependency_overrides[get_current_account] = lambda: AuthenticatedAccount(
        id=applicant_id,
        email="sam@example.com",
        full_name="Sam Seeker",
        account_type=AccountType.APPLICANT,
        onboarding_completed=True,
    )


@pytest.fixture
async def student(database):
    """A signed-in applicant and an API client. Yields (client, applicant id, bank URL)."""
    async with database() as session:
        applicant_id = await _seed_applicant(session)
    _sign_in(applicant_id)
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            yield client, applicant_id, f"/applicants/{applicant_id}/bank"
    finally:
        app.dependency_overrides.pop(get_current_account, None)



def _summary(entry: dict) -> tuple:
    return (entry["section"], entry["title"], entry["organization"])


def _counts(body: dict) -> tuple:
    return (body["entries_added"], body["skills_added"])


class _Bucket:
    """The Resume bucket, in memory."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.removed: list[str] = []
        self.storage = self

    def from_(self, bucket):
        return self

    def upload(self, path, contents, options):
        self.files[path] = contents

    def remove(self, paths):
        self.removed.extend(paths)

    def download(self, path):
        return self.files[path]


@pytest.fixture
def upload(monkeypatch):
    """Uploads a file whose extracted text is the given string. Returns the
    in-memory bucket beside the call."""
    bucket = _Bucket()
    monkeypatch.setattr("app.routers.resumes.get_supabase", lambda: bucket)

    async def send(client, applicant_id, raw_text, *, replacing=None, filename="resume.pdf", preview=False,
                   replace_matching=False, removed_skills=(), reading=None, links=()):
        """With `replacing`, Import Updated Resume on that resume's row; with
        `preview`, the parse preview, which saves nothing (with `replacing`
        too, Import Updated Resume's preview, KAN-895); with
        `replace_matching`, the upload that confirms a preview (KAN-372),
        and with `reading` the preview's reading it saves (KAN-732), on the
        upload or the replace; `links` are the file's links behind its
        words (KAN-896)."""
        async def extract(contents, ext):
            return Extracted(raw_text, tuple(links))

        monkeypatch.setattr("app.routers.resumes._extract", extract)
        files = {"file": (filename, b"%PDF-1.4 not really a pdf", "application/pdf")}
        data = {"removed_skills": list(removed_skills)} if removed_skills else {}
        if reading is not None:
            data["reading"] = reading
        if preview:
            params = {"replacing": str(replacing)} if replacing else None
            return await client.post(f"/applicants/{applicant_id}/resumes/preview", files=files, params=params)
        if replacing:
            return await client.put(f"/applicants/{applicant_id}/resumes/{replacing}", files=files, data=data or None)
        params = {"replace": "matching"} if replace_matching else None
        return await client.post(f"/applicants/{applicant_id}/resumes", files=files, params=params, data=data or None)

    send.bucket = bucket
    return send


# --- upload fills the bank ------------------------------------------------------


async def test_an_upload_writes_its_reading_into_the_bank(student, upload):
    client, applicant_id, bank = student

    res = await upload(client, applicant_id, RESUME_TEXT)
    assert res.status_code == 200
    body = res.json()
    assert "parsed_json" not in body
    assert body["status"] == "parsed"
    assert body["bank"] == {
        "found": 8, "entries_added": 6, "skills_added": 2, "entries_replaced": 0, "skills_replaced": 0,
        "read_by": "parser", "uses_left": 1,
        # No header above the first heading: nothing for the profile
        "header": {"added": {}, "offers": [], "overflow": False},
    }

    saved = (await client.get(bank)).json()
    # The bank's own order: section order, ongoing first, then newest.
    assert [_summary(e) for e in saved["entries"]] == [
        ("education", "Riverside State University", None),
        ("experience", "Mechanical Engineering Intern", "Harbor Robotics"),
        ("projects", "Budget Buddy", None),
        ("leadership", "Vice President", "Society of Women Engineers"),
        ("awards", "Dean's List", "Riverside State University"),
        ("certifications", "Certified SolidWorks Associate", None),
    ]
    education, job, project, club, award, cert = saved["entries"]

    assert (education["degree"], education["field_of_study"], education["gpa"]) == ("B.S.", "Mechanical Engineering", 3.62)
    assert education["coursework"] == ["Thermodynamics", "Fluid Mechanics", "Statics"]
    assert (education["end_month"], education["end_kind"]) == ("2099-05", "expected")
    assert education["bullets"] == []

    # The resume's own words, unchanged.
    assert [b["text"] for b in job["bullets"]] == [
        "Designed a sheet-metal bracket that cut assembly time by 20%",
        "Ran tolerance stack-up analyses in SolidWorks",
    ]
    assert (job["location"], job["start_month"], job["end_month"], job["end_kind"]) == (
        "Portland, OR", "2026-06", "2026-08", "month",
    )
    assert project["link"] == "https://github.com/example/budget-buddy"
    assert [b["text"] for b in project["bullets"]] == ["Built a shared expense tracker"]
    assert (club["start_month"], club["end_month"], club["end_kind"]) == ("2025-09", None, "present")
    assert (award["award_date"], award["start_month"], award["end_kind"]) == ("2025-12", None, None)
    assert cert["issuer"] == "Dassault Systemes"
    assert [(s["name"], s["group"]) for s in saved["skills"]] == [("MATLAB", "Tools"), ("SolidWorks", "Tools")]


async def test_an_upload_never_merges_into_an_entry_the_bank_has(student, upload):
    client, applicant_id, bank = student
    # What the student typed before uploading: the same job and skill.
    mine = (
        await client.post(
            f"{bank}/entries",
            json={"section": "experience", "title": "mechanical engineering intern", "organization": "HARBOR ROBOTICS"},
        )
    ).json()
    await client.post(f"{bank}/skills", json={"name": "matlab"})

    body = (await upload(client, applicant_id, RESUME_TEXT)).json()["bank"]
    assert _counts(body) == (6, 2)

    saved = (await client.get(bank)).json()
    jobs = [e for e in saved["entries"] if e["section"] == "experience"]
    # Two rows: the student's, untouched, and the upload's own.
    assert len(jobs) == 2
    kept = next(j for j in jobs if j["id"] == mine["id"])
    assert (kept["title"], kept["start_month"], kept["bullets"]) == ("mechanical engineering intern", None, [])
    assert sorted(s["name"] for s in saved["skills"]) == ["MATLAB", "SolidWorks", "matlab"]


# --- duplicates (KAN-267) ---------------------------------------------------------


def test_the_text_hash_ignores_layout_and_ligatures_but_not_words_or_case():
    assert text_hash("Built a  ﬁle tracker\n\n•Python ") == text_hash("Built a file tracker •Python")
    assert text_hash("Built a file tracker") != text_hash("Built a file tracker.")
    assert text_hash("Built a file tracker") != text_hash("built a file tracker")
    assert text_hash("") is None and text_hash(" \n ") is None and text_hash(None) is None


async def test_the_same_resume_twice_is_refused_and_keeps_nothing(student, upload):
    client, applicant_id, bank = student
    first = (await upload(client, applicant_id, RESUME_TEXT, filename="Sam 2026.pdf")).json()

    res = await upload(client, applicant_id, RESUME_TEXT, filename="Sam 2026 (1).pdf")
    assert res.status_code == 409
    assert res.json()["detail"] == {
        "message": "Duplicate Resume found: Sam 2026.pdf", "resume_id": first["id"], "name": "Sam 2026.pdf"}
    assert list(upload.bucket.files) == [first["storage_path"]]
    assert [r["id"] for r in (await client.get(f"/applicants/{applicant_id}/resumes")).json()] == [first["id"]]
    assert len((await client.get(bank)).json()["entries"]) == 6


async def test_the_same_words_exported_again_are_a_duplicate_and_one_new_word_is_not(student, upload):
    client, applicant_id, _ = student
    await upload(client, applicant_id, RESUME_TEXT)

    reflowed = RESUME_TEXT.replace("\n", "\n\n").replace("  ", "    ")
    assert (await upload(client, applicant_id, reflowed)).status_code == 409
    assert (await upload(client, applicant_id, UPDATED_TEXT)).status_code == 200


async def test_uploads_with_no_text_are_never_duplicates(student, upload):
    client, applicant_id, _ = student
    assert (await upload(client, applicant_id, "")).status_code == 200
    assert (await upload(client, applicant_id, "")).status_code == 200


async def test_another_students_copy_of_the_resume_uploads(student, upload, database):
    client, applicant_id, _ = student
    async with database() as session:
        other = await _seed_applicant(session)
    await _seed_resume(database, other, RESUME_TEXT, digest=text_hash(RESUME_TEXT))
    assert (await upload(client, applicant_id, RESUME_TEXT)).status_code == 200


async def test_two_uploads_at_once_keep_one(student, upload, monkeypatch):
    client, applicant_id, _ = student
    first = (await upload(client, applicant_id, RESUME_TEXT)).json()

    # The second request checked before the first was saved: the unique
    # index refuses it at the commit, and it removes its file.
    real = resumes_router._duplicate_of
    checks = []

    async def checked_too_early(*args, **kwargs):
        checks.append(args)
        return None if len(checks) == 1 else await real(*args, **kwargs)

    monkeypatch.setattr("app.routers.resumes._duplicate_of", checked_too_early)
    res = await upload(client, applicant_id, RESUME_TEXT)
    assert res.status_code == 409
    assert res.json()["detail"]["resume_id"] == first["id"]
    assert upload.bucket.removed == [p for p in upload.bucket.files if p != first["storage_path"]]
    assert len((await client.get(f"/applicants/{applicant_id}/resumes")).json()) == 1


async def test_an_upload_the_parser_cannot_read_adds_nothing(student, upload):
    client, applicant_id, bank = student

    res = await upload(client, applicant_id, UNREADABLE_TEXT)
    assert res.status_code == 200
    assert res.json()["status"] == "parse_failed"
    assert (res.json()["bank"]["found"], _counts(res.json()["bank"])) == (0, (0, 0))
    saved = (await client.get(bank)).json()
    assert (saved["entries"], saved["skills"]) == ([], [])


async def test_a_failed_bank_write_keeps_no_resume_and_no_file(student, upload, monkeypatch):
    client, applicant_id, _ = student

    async def broken(*args, **kwargs):
        raise RuntimeError("the database went away")

    monkeypatch.setattr("app.services.bank.import_upload", broken)
    res = await upload(client, applicant_id, RESUME_TEXT)
    assert res.status_code == 500
    assert upload.bucket.removed == list(upload.bucket.files)
    assert (await client.get(f"/applicants/{applicant_id}/resumes")).json() == []


# --- Import Updated Resume --------------------------------------------------------

UPDATED_TEXT = RESUME_TEXT.replace(
    "•Ran tolerance stack-up analyses in SolidWorks\n",
    "•Ran tolerance stack-up analyses in SolidWorks\n•Wrote the test plan for the bracket\n",
)


async def test_an_updated_resume_replaces_the_rows_file_and_its_entries(student, upload, database):
    client, applicant_id, bank = student
    first = (await upload(client, applicant_id, RESUME_TEXT)).json()
    await _set_default(database, applicant_id, uuid.UUID(first["id"]))

    res = await upload(client, applicant_id, UPDATED_TEXT, replacing=first["id"], filename="resume-v2.pdf")
    assert res.status_code == 200
    body = res.json()
    assert (body["id"], body["original_filename"], body["is_default"]) == (first["id"], "resume-v2.pdf", True)
    assert body["storage_path"] != first["storage_path"]
    assert (body["bank"]["found"], _counts(body["bank"])) == (8, (6, 2))
    assert upload.bucket.removed == [first["storage_path"]]

    listed = (await client.get(f"/applicants/{applicant_id}/resumes")).json()
    assert [(r["id"], r["storage_path"]) for r in listed] == [(first["id"], body["storage_path"])]
    saved = (await client.get(bank)).json()
    # Replaced, not copied: one set of the upload's entries and skills.
    assert (len(saved["entries"]), len(saved["skills"])) == (6, 2)
    internship = next(e for e in saved["entries"] if e["section"] == "experience")
    assert "Wrote the test plan for the bracket" in [b["text"] for b in internship["bullets"]]


async def _sent_from(database, applicant_id, upload: dict) -> uuid.UUID:
    """A sent resume pointing at the upload's file, as Apply leaves one."""
    async with database() as session:
        sent = await session.scalar(
            text(
                "INSERT INTO sent_resumes (applicant_id, storage_path, name, uploaded_resume_id)"
                " VALUES (:a, :path, 'resume.pdf', :r) RETURNING id"
            ),
            {"a": applicant_id, "path": upload["storage_path"], "r": uuid.UUID(upload["id"])},
        )
        await session.commit()
    return sent


async def test_an_updated_resume_freezes_the_old_files_sent_resumes_and_removes_it(student, upload, database):
    """KAN-267: the old file stayed while a sent resume used it. The sent
    resume becomes a snapshot of the old text, and the file goes."""
    client, applicant_id, _ = student
    first = (await upload(client, applicant_id, RESUME_TEXT)).json()
    sent = await _sent_from(database, applicant_id, first)

    res = await upload(client, applicant_id, UPDATED_TEXT, replacing=first["id"])
    assert res.status_code == 200
    assert upload.bucket.removed == [first["storage_path"]]
    async with database() as session:
        row = (await session.execute(text(
            "SELECT s.storage_path, r.source FROM sent_resumes s JOIN resume_snapshots r ON r.id = s.snapshot_id"
            " WHERE s.id = :id"), {"id": sent})).one()
    assert tuple(row) == (None, "upload")


async def test_an_updated_resume_with_no_text_keeps_the_old_file_a_sent_resume_uses(student, upload, database):
    # Nothing to rebuild the old file from, so it stays while the sent resume uses it.
    client, applicant_id, _ = student
    first = (await upload(client, applicant_id, "")).json()
    await _sent_from(database, applicant_id, first)

    res = await upload(client, applicant_id, UPDATED_TEXT, replacing=first["id"])
    assert res.status_code == 200
    assert upload.bucket.removed == []


async def test_a_failed_update_keeps_the_old_file_and_removes_the_new_one(student, upload, monkeypatch):
    client, applicant_id, _ = student
    first = (await upload(client, applicant_id, RESUME_TEXT)).json()

    async def broken(*args, **kwargs):
        raise RuntimeError("the database went away")

    monkeypatch.setattr("app.services.bank.import_upload", broken)
    res = await upload(client, applicant_id, UPDATED_TEXT, replacing=first["id"])
    assert res.status_code == 500
    new_path = next(p for p in upload.bucket.files if p != first["storage_path"])
    assert upload.bucket.removed == [new_path]
    listed = (await client.get(f"/applicants/{applicant_id}/resumes")).json()
    assert [r["storage_path"] for r in listed] == [first["storage_path"]]


async def test_an_update_may_keep_its_own_text_but_not_take_another_resumes(student, upload):
    client, applicant_id, _ = student
    first = (await upload(client, applicant_id, RESUME_TEXT, filename="one.pdf")).json()
    second = (await upload(client, applicant_id, UPDATED_TEXT, filename="two.pdf")).json()

    # The same words in a new file: how a student swaps the layout.
    assert (await upload(client, applicant_id, RESUME_TEXT, replacing=first["id"])).status_code == 200
    res = await upload(client, applicant_id, RESUME_TEXT, replacing=second["id"])
    assert res.status_code == 409
    assert res.json()["detail"] == {
        "message": "Duplicate Resume found: resume.pdf", "resume_id": first["id"], "name": "resume.pdf"}


async def test_another_students_resume_cannot_be_updated(student, upload, database):
    client, applicant_id, _ = student
    async with database() as session:
        other = await _seed_applicant(session)
    theirs = await _seed_resume(database, other, RESUME_TEXT)

    res = await upload(client, applicant_id, UPDATED_TEXT, replacing=theirs)
    assert res.status_code == 404
    assert upload.bucket.files == {}


# --- the header fills the profile (KAN-436) ------------------------------------

HEADER = """\
Sam Seeker
Stony Brook, NY | (631) 555-0100 | linkedin.com/in/samseeker | samseeker.dev
Open to relocation
"""


async def test_an_upload_fills_the_profiles_empty_fields_from_its_header(student, upload):
    client, applicant_id, _ = student
    me = f"/applicants/{applicant_id}"
    assert (await client.patch(f"{me}/profile", json={"location": "Albany, NY"})).status_code == 200

    res = await upload(client, applicant_id, HEADER + RESUME_TEXT)
    assert res.status_code == 200, res.text
    header = res.json()["bank"]["header"]
    assert header["added"] == {
        "phone_number": "(631) 555-0100", "linkedin_url": "https://linkedin.com/in/samseeker",
        "portfolio_url": "https://samseeker.dev", "resume_header_extra": "Open to relocation",
    }
    # The location the profile had stays; the resume's is offered
    assert header["offers"] == [{"field": "location", "value": "Stony Brook, NY"}]
    profile = (await client.get(f"{me}/profile")).json()
    assert (profile["location"], profile["phone_number"], profile["resume_header_extra"]) == (
        "Albany, NY", "(631) 555-0100", "Open to relocation")


async def test_import_again_reads_the_header_and_overwrites_nothing(student, database):
    client, applicant_id, bank = student
    me = f"/applicants/{applicant_id}"
    resume_id = await _seed_resume(database, applicant_id, HEADER + RESUME_TEXT)
    assert (await client.patch(f"{me}/profile", json={"phone_number": "212-555-0199"})).status_code == 200

    body = (await client.post(f"{bank}/import", json={"resume_id": str(resume_id)})).json()
    assert "phone_number" not in body["header"]["added"]
    assert body["header"]["added"]["location"] == "Stony Brook, NY"
    assert {"field": "phone_number", "value": "(631) 555-0100"} in body["header"]["offers"]
    assert (await client.get(f"{me}/profile")).json()["phone_number"] == "212-555-0199"


# --- the links behind a file's words (KAN-896) -----------------------------------

GITHUB = "https://github.com/jordanrivera-demo"
LINKEDIN = "https://www.linkedin.com/in/jordanrivera-demo"
LINKED_TEXT = """\
Jordan Rivera
jordan@example.com | GitHub | LinkedIn
Projects
Gitlytics | Python, Flask  June 2025 - Present
• Built a dashboard that charts commit activity
Budget Buddy | Demo  Jan 2025 - Mar 2025
• Tracked spending for 40 student testers
Line Robot  Sep 2024 - Dec 2024
• Wrote a PID loop for a maze robot
"""
CONTACT = "jordan@example.com | GitHub | LinkedIn"
FILE_LINKS = (
    TextLink(GITHUB, "GitHub", CONTACT),
    TextLink(LINKEDIN, "LinkedIn", CONTACT),
    TextLink(f"{GITHUB}/gitlytics", "Gitlytics", "Gitlytics | Python, Flask June 2025 - Present"),
    TextLink("https://budgetbuddy.example.app", "Demo", "Budget Buddy | Demo Jan 2025 - Mar 2025"),
)
LINKED_PROJECTS = {"Gitlytics": f"{GITHUB}/gitlytics", "Budget Buddy": "https://budgetbuddy.example.app",
                   "Line Robot": None}


def _project_links(entries) -> dict:
    """Each project's title and link, from drafts or the bank's API rows."""
    rows = [e if isinstance(e, dict) else e.model_dump(mode="json") for e in entries]
    return {e["title"]: e["link"] for e in rows if e["section"] == "projects"}


async def test_a_project_takes_the_link_on_its_line_and_never_the_headers():
    from app.services.bank_import import read_resume

    # Without the file's links it reads as before: no project has one, and
    # "Demo" is Budget Buddy's Context (`_split_fields`)
    before = await read_resume(LINKED_TEXT)
    assert _project_links(before.entries) == {"Gitlytics": None, "Budget Buddy": None, "Line Robot": None}
    assert _project(before, "Budget Buddy").organization == "Demo"

    reading = await read_resume(LINKED_TEXT, links=FILE_LINKS)
    # Gitlytics takes the link on its name, not the header's GitHub; the
    # "Demo" link's words are no Context once they are its link's label
    assert _project_links(reading.entries) == LINKED_PROJECTS
    assert _project(reading, "Budget Buddy").organization is None


def test_a_link_goes_to_one_project_and_a_projects_own_link_stays():
    from app.schemas.bank import DraftEntry
    from app.services.bank_import import with_page_links

    drafts = [
        DraftEntry(section="projects", title="Robot"),
        DraftEntry(section="projects", title="Robot Arm"),
        DraftEntry(section="projects", title="Gitlytics", link="https://gitlytics.example.dev"),
        DraftEntry(section="experience", title="Robot Tester"),
    ]
    links = [
        # On the title's own words, on a line that starts with it: Robot's
        TextLink("https://example.dev/robot", "Robot", "Robot | C++ Sep 2024"),
        # Robot's title is on this line too, but Robot Arm's whole title is
        TextLink("https://example.dev/arm", "Demo", "Robot Arm | Demo Oct 2024"),
        # Gitlytics keeps the address its text gave it
        TextLink("https://github.com/jordanrivera-demo/gitlytics", "Gitlytics", "Gitlytics | Python"),
        # Only a project holds a link; never a "mailto:"
        TextLink("https://example.dev/tester", "Robot Tester", "Robot Tester Lakeside Labs"),
        TextLink("mailto:robot@example.com", "Robot", "Robot | C++ Sep 2024"),
    ]
    assert with_page_links(drafts, links, "Projects\n") == []
    assert [(d.title, d.link) for d in drafts] == [
        ("Robot", "https://example.dev/robot"), ("Robot Arm", "https://example.dev/arm"),
        ("Gitlytics", "https://gitlytics.example.dev"), ("Robot Tester", None),
    ]


def test_a_links_words_after_a_bar_dash_or_bracket_come_off_the_title():
    from app.schemas.bank import DraftEntry
    from app.services.bank_import import with_page_links

    titles = ["Gitlytics | GitHub", "Gitlytics – Live Demo", "Gitlytics (Code)", "Gitlytics | Flask, React | Demo"]
    words = ["GitHub", "Live Demo", "Code", "Demo"]
    for title, label in zip(titles, words):
        draft = DraftEntry(section="projects", title=title)
        tools = with_page_links([draft], [TextLink("https://example.dev/g", label, f"{title} 2025")], None)
        assert (draft.title, draft.link) == ("Gitlytics", "https://example.dev/g"), title
        assert draft.tools == tools
    assert tools == ["Flask", "React"]
    # Words that are the title's own stay: "Gitlytics" alone is the name
    draft = DraftEntry(section="projects", title="Line Robot")
    with_page_links([draft], [TextLink("https://example.dev/r", "Robot", "Line Robot 2024")], None)
    assert (draft.title, draft.link) == ("Line Robot", "https://example.dev/r")


async def test_a_model_reading_takes_the_files_links_and_never_sees_them():
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    reply = {"entries": [
        {"section": "projects", "title": "Gitlytics | Python, Flask", "start_month": "2025-06", "end_kind": "present",
         "bullets": ["Built a dashboard that charts commit activity"]},
        {"section": "projects", "title": "Budget Buddy | Demo", "bullets": ["Tracked spending for 40 student testers"]},
    ], "skills": []}
    fake = ScriptedLLM(_reading(reply))
    reading = await read_resume(LINKED_TEXT, fake, Identity(name="Jordan Rivera"), FILE_LINKS)
    assert reading.read_by == "model"
    assert _project_links(reading.entries) == LINKED_PROJECTS
    sent = json.dumps(fake.prompts)
    assert "example.app" not in sent and "jordanrivera-demo" not in sent


async def test_an_upload_saves_each_project_link_and_fills_empty_profile_links(student, upload):
    client, applicant_id, bank = student
    me = f"/applicants/{applicant_id}"
    assert (await client.patch(f"{me}/profile", json={"github_url": "https://github.com/samseeker"})).status_code == 200

    res = await upload(client, applicant_id, LINKED_TEXT, links=FILE_LINKS)
    assert res.status_code == 200, res.text
    header = res.json()["bank"]["header"]
    # An empty field takes the link; a different one is offered, never written
    assert header["added"] == {"contact_email": "jordan@example.com", "linkedin_url": LINKEDIN}
    assert header["offers"] == [{"field": "github_url", "value": GITHUB}]
    assert _project_links((await client.get(bank)).json()["entries"]) == LINKED_PROJECTS
    profile = (await client.get(f"{me}/profile")).json()
    assert (profile["linkedin_url"], profile["github_url"], profile["resume_header_extra"]) == (
        LINKEDIN, "https://github.com/samseeker", None)


# --- Import Again ---------------------------------------------------------------


async def test_import_again_writes_into_the_bank_and_replaces_on_a_second_run(student, database):
    client, applicant_id, bank = student
    resume_id = await _seed_resume(database, applicant_id, RESUME_TEXT)

    res = await client.post(f"{bank}/import", json={"resume_id": str(resume_id)})
    assert res.status_code == 200
    body = res.json()
    assert (body["resume_id"], body["filename"], body["read_by"]) == (str(resume_id), "resume.pdf", "parser")
    assert _counts(body) == (6, 2)
    first = {e["id"] for e in (await client.get(bank)).json()["entries"]}

    again = (await client.post(f"{bank}/import", json={"resume_id": str(resume_id)})).json()
    assert _counts(again) == (6, 2)
    saved = (await client.get(bank)).json()
    assert (len(saved["entries"]), len(saved["skills"])) == (6, 2)
    # New rows: the second reading replaced the first.
    assert first.isdisjoint(e["id"] for e in saved["entries"])


GLUED = "Projects\nWorkIt  Jan 2026 - Present\n• Builtthe editor\n"
SPACED = "Projects\nWorkIt  Jan 2026 - Present\n• Built the editor\n"


def _file_says(monkeypatch, applicant_id, resume_id, said: str, links=()) -> None:
    bucket = _Bucket()
    bucket.files[f"{applicant_id}/{resume_id}.pdf"] = b"%PDF-1.4"
    monkeypatch.setattr("app.routers.bank.get_supabase", lambda: bucket)

    async def extract(contents, ext):
        assert (contents, ext) == (b"%PDF-1.4", ".pdf")
        return Extracted(said, tuple(links))

    monkeypatch.setattr("app.routers.bank.extract", extract)


async def _stored(database, resume_id):
    async with database() as session:
        return (await session.execute(
            text("SELECT raw_text, text_hash FROM resumes WHERE id = :id"), {"id": resume_id})).one()


async def test_import_again_reads_the_file_again_not_its_old_text(student, database, monkeypatch):
    # KAN-809: an upload from before a fix to text extraction kept its old
    # text, words glued together, and Import Again read that again
    from app.routers.resumes import text_hash

    client, applicant_id, bank = student
    resume_id = await _seed_resume(database, applicant_id, GLUED, digest=text_hash(GLUED))
    _file_says(monkeypatch, applicant_id, resume_id, SPACED)

    assert (await client.post(f"{bank}/import", json={"resume_id": str(resume_id)})).status_code == 200
    [project] = (await client.get(bank)).json()["entries"]
    assert [b["text"] for b in project["bullets"]] == ["Built the editor"]
    assert tuple(await _stored(database, resume_id)) == (SPACED, text_hash(SPACED))


async def test_import_again_reads_the_files_links_again(student, database, monkeypatch):
    # Nothing stores a file's links (KAN-896): Import Again finds them again
    client, applicant_id, bank = student
    resume_id = await _seed_resume(database, applicant_id, LINKED_TEXT)
    _file_says(monkeypatch, applicant_id, resume_id, LINKED_TEXT, FILE_LINKS)

    body = (await client.post(f"{bank}/import", json={"resume_id": str(resume_id)})).json()
    assert body["header"]["added"]["github_url"] == GITHUB
    assert _project_links((await client.get(bank)).json()["entries"]) == LINKED_PROJECTS


async def test_import_again_reads_the_stored_text_when_storage_fails(student, database):
    # conftest's `_storage_down`: the stored text stands, and nothing fails
    client, applicant_id, bank = student
    resume_id = await _seed_resume(database, applicant_id, GLUED)

    assert (await client.post(f"{bank}/import", json={"resume_id": str(resume_id)})).status_code == 200
    [project] = (await client.get(bank)).json()["entries"]
    assert [b["text"] for b in project["bullets"]] == ["Builtthe editor"]
    assert tuple(await _stored(database, resume_id)) == (GLUED, None)


async def test_a_text_read_again_that_another_upload_has_keeps_no_hash(student, database, monkeypatch):
    # The hash is unique per student: the two uploads are one resume
    from app.routers.resumes import text_hash

    client, applicant_id, bank = student
    await _seed_resume(database, applicant_id, SPACED, digest=text_hash(SPACED), minutes_ago=5)
    resume_id = await _seed_resume(database, applicant_id, GLUED, digest=text_hash(GLUED))
    _file_says(monkeypatch, applicant_id, resume_id, SPACED)

    assert (await client.post(f"{bank}/import", json={"resume_id": str(resume_id)})).status_code == 200
    assert tuple(await _stored(database, resume_id)) == (SPACED, None)


async def test_without_a_resume_id_import_reads_the_default_resume_else_the_newest(student, database):
    client, applicant_id, bank = student
    older = await _seed_resume(database, applicant_id, RESUME_TEXT, minutes_ago=10)
    newest = await _seed_resume(database, applicant_id, "Projects\nWorkIt  Jan 2026 - Present\n• Built it")

    res = await client.post(f"{bank}/import", json={})
    assert res.json()["resume_id"] == str(newest)
    assert [e["title"] for e in (await client.get(bank)).json()["entries"]] == ["WorkIt"]

    await _set_default(database, applicant_id, older)
    assert (await client.post(f"{bank}/import", json={})).json()["resume_id"] == str(older)


async def test_a_resume_with_no_readable_sections_writes_nothing(student, database):
    client, applicant_id, bank = student
    unreadable = await _seed_resume(database, applicant_id, None)
    res = await client.post(f"{bank}/import", json={"resume_id": str(unreadable)})
    assert res.status_code == 200
    assert _counts(res.json()) == (0, 0)


async def test_import_with_no_uploaded_resume_is_not_found(student):
    client, _, bank = student
    assert (await client.post(f"{bank}/import", json={})).status_code == 404


async def test_another_students_resume_cannot_be_imported(student, database):
    client, _, bank = student
    async with database() as session:
        other = await _seed_applicant(session)
    theirs = await _seed_resume(database, other, RESUME_TEXT)

    assert (await client.post(f"{bank}/import", json={"resume_id": str(theirs)})).status_code == 404
    assert (await client.post(f"/applicants/{other}/bank/import", json={})).status_code == 403


# --- owners: which resumes hold an entry (KAN-343, ADR 0005) ----------------------
#
# docs/bank_by_resume.md. An upload holds what it owns; a built resume holds
# what it shows.

OTHER_TEXT = """\
Experience
Harbor Robotics  Jun 2026 - Aug 2026
Mechanical Engineering Intern  Portland, OR
•Designed a sheet-metal bracket that cut assembly time by 20%
Projects
Solar Kart  Jan 2025 - May 2025
•Built a solar go-kart
Skills
•Tools: MATLAB, Python
"""


def _held(saved: dict) -> list[tuple[str, list[str]]]:
    """Each entry's title and skill's name with its resume ids, sorted."""
    return sorted(
        [(e["title"], e["resume_ids"]) for e in saved["entries"]]
        + [(s["name"], s["resume_ids"]) for s in saved["skills"]]
    )


async def test_each_upload_owns_what_it_read_and_shares_nothing(student, upload):
    client, applicant_id, bank = student
    mine = (await client.post(f"{bank}/entries", json={"section": "projects", "title": "Typed by hand"})).json()
    a = (await upload(client, applicant_id, RESUME_TEXT)).json()["id"]
    b = (await upload(client, applicant_id, OTHER_TEXT, filename="resume-b.pdf")).json()["id"]

    saved = (await client.get(bank)).json()
    assert [(r["id"], r["kind"], r["name"], r["primary"]) for r in saved["resumes"]] == [
        (b, "uploaded", "resume-b.pdf", False), (a, "uploaded", "resume.pdf", True),
    ]
    # An upload's table date is its upload time (KAN-361).
    assert all(r["edited_at"] == r["created_at"] for r in saved["resumes"])
    held = _held(saved)
    # The internship and MATLAB are on both uploads: one row each, per upload.
    assert [ids for name, ids in held if name == "Mechanical Engineering Intern"] in ([[a], [b]], [[b], [a]])
    assert sorted(ids[0] for name, ids in held if name == "MATLAB") == sorted([a, b])
    assert ("Budget Buddy", [a]) in held and ("Solar Kart", [b]) in held and ("Python", [b]) in held
    assert (mine["title"], []) in held


async def test_import_again_keeps_one_set_owned_by_the_upload(student, database):
    client, applicant_id, bank = student
    resume_id = str(await _seed_resume(database, applicant_id, RESUME_TEXT))

    for _ in range(2):
        assert (await client.post(f"{bank}/import", json={"resume_id": resume_id})).status_code == 200
    held = _held((await client.get(bank)).json())
    assert len(held) == 8 and all(ids == [resume_id] for _, ids in held)


async def test_an_updated_resume_deletes_what_the_new_file_lacks(student, upload):
    client, applicant_id, bank = student
    a = (await upload(client, applicant_id, RESUME_TEXT)).json()["id"]
    mine = (await client.post(f"{bank}/entries", json={"section": "projects", "title": "Typed by hand"})).json()
    await upload(client, applicant_id, OTHER_TEXT, replacing=a, filename="resume-v2.pdf")

    held = _held((await client.get(bank)).json())
    assert [name for name, _ in held] == [
        "MATLAB", "Mechanical Engineering Intern", "Python", "Solar Kart", mine["title"]]
    assert all(ids == [a] for name, ids in held if name != mine["title"])


async def test_deleting_an_upload_deletes_its_entries_and_skills(student, upload):
    client, applicant_id, bank = student
    mine = (await client.post(f"{bank}/entries", json={"section": "projects", "title": "Typed by hand"})).json()
    a = (await upload(client, applicant_id, RESUME_TEXT)).json()["id"]
    assert (await client.delete(f"/applicants/{applicant_id}/resumes/{a}")).status_code == 200

    saved = (await client.get(bank)).json()
    assert saved["resumes"] == []
    assert ([e["id"] for e in saved["entries"]], saved["skills"]) == ([mine["id"]], [])


async def test_a_built_resume_holds_what_it_shows_and_loses_what_a_replace_deletes(student, upload, database):
    client, applicant_id, bank = student
    a = (await upload(client, applicant_id, RESUME_TEXT)).json()["id"]
    built = (await client.post(f"/applicants/{applicant_id}/built-resumes", json={})).json()["id"]
    saved = (await client.get(bank)).json()
    budget = next(e["id"] for e in saved["entries"] if e["title"] == "Budget Buddy")
    async with database() as session:
        await session.execute(
            text("UPDATE built_resume_entries SET shown = false WHERE built_resume_id = :b AND entry_id = :e"),
            {"b": built, "e": budget},
        )
        await session.commit()

    saved = (await client.get(bank)).json()
    assert [(r["id"], r["kind"]) for r in saved["resumes"]] == [(a, "uploaded"), (built, "base")]
    held = dict(_held(saved))
    assert held["Budget Buddy"] == [a]
    assert held["Mechanical Engineering Intern"] == [a, built]
    assert held["SolidWorks"] == [a, built]

    # A replace deletes the upload's rows, so the built resume shows them no more.
    await client.post(f"{bank}/import", json={"resume_id": a})
    held = dict(_held((await client.get(bank)).json()))
    assert held["Mechanical Engineering Intern"] == [a]


# --- Add under a resume pick (ADR 0005) ----------------------------------------------


async def test_add_under_an_upload_belongs_to_it_and_checks_only_its_entries(student, upload):
    client, applicant_id, bank = student
    a = (await upload(client, applicant_id, RESUME_TEXT)).json()["id"]
    job = {"section": "experience", "title": "Mechanical Engineering Intern", "organization": "Harbor Robotics"}

    # The upload has this job: the duplicate warning, under its pick only.
    res = await client.post(f"{bank}/entries", params={"resume_id": a}, json=job)
    assert res.status_code == 409
    assert (await client.post(f"{bank}/entries", json=job)).status_code == 201

    res = await client.post(f"{bank}/entries", params={"resume_id": a}, json={"section": "projects", "title": "New"})
    assert (res.status_code, res.json()["resume_ids"]) == (201, [a])
    skill = await client.post(f"{bank}/skills", params={"resume_id": a}, json={"name": "Excel"})
    assert (skill.status_code, skill.json()["resume_ids"]) == (201, [a])
    # One name per owner: the upload has SolidWorks, the student's own list does not.
    assert (await client.post(f"{bank}/skills", params={"resume_id": a}, json={"name": "solidworks"})).status_code == 409
    assert (await client.post(f"{bank}/skills", json={"name": "solidworks"})).status_code == 201

    held = dict(_held((await client.get(bank)).json()))
    assert (held["New"], held["Excel"]) == ([a], [a])


async def test_add_under_a_built_resume_shows_it_there(student, upload):
    client, applicant_id, bank = student
    await upload(client, applicant_id, RESUME_TEXT)
    built = (await client.post(f"/applicants/{applicant_id}/built-resumes", json={})).json()["id"]

    res = await client.post(
        f"{bank}/entries", params={"resume_id": built},
        json={"section": "projects", "title": "New", "bullets": ["Did a thing"]},
    )
    assert (res.status_code, res.json()["resume_ids"]) == (201, [built])
    skill = await client.post(f"{bank}/skills", params={"resume_id": built}, json={"name": "Excel"})
    assert (skill.status_code, skill.json()["resume_ids"]) == (201, [built])

    held = dict(_held((await client.get(bank)).json()))
    assert (held["New"], held["Excel"]) == ([built], [built])
    shown = (await client.get(f"/applicants/{applicant_id}/built-resumes/{built}/choices")).json()
    assert res.json()["id"] in {e["entry_id"] for e in shown["entries"] if e["shown"]}


async def test_add_under_another_students_resume_is_not_found(student, database):
    client, _, bank = student
    async with database() as session:
        other = await _seed_applicant(session)
    theirs = await _seed_resume(database, other, RESUME_TEXT)

    res = await client.post(f"{bank}/entries", params={"resume_id": str(theirs)}, json={"section": "projects", "title": "X"})
    assert res.status_code == 404
    assert (await client.get(bank)).json()["entries"] == []


# --- the parse preview and its confirm (KAN-372, ADR 0006) ---------------------------


async def test_a_preview_shows_the_reading_and_saves_nothing(student, upload):
    client, applicant_id, bank = student

    res = await upload(client, applicant_id, RESUME_TEXT, preview=True)
    assert res.status_code == 200
    body = res.json()
    assert [_summary(e) for e in body["entries"]] == [
        ("education", "Riverside State University", None),
        ("experience", "Mechanical Engineering Intern", "Harbor Robotics"),
        ("projects", "Budget Buddy", None),
        ("leadership", "Vice President", "Society of Women Engineers"),
        ("awards", "Dean's List", "Riverside State University"),
        ("certifications", "Certified SolidWorks Associate", None),
    ]
    assert body["entries"][1]["bullets"] == [
        "Designed a sheet-metal bracket that cut assembly time by 20%",
        "Ran tolerance stack-up analyses in SolidWorks",
    ]
    assert [(s["name"], s["group"]) for s in body["skills"]] == [("SolidWorks", "Tools"), ("MATLAB", "Tools")]
    assert body["duplicate_of"] is None

    # Nothing kept: no file, no resume row, no bank rows.
    assert upload.bucket.files == {}
    assert (await client.get(f"/applicants/{applicant_id}/resumes")).json() == []
    saved = (await client.get(bank)).json()
    assert (saved["entries"], saved["skills"]) == ([], [])


async def test_a_preview_of_an_uploaded_resume_names_the_upload(student, upload):
    client, applicant_id, _ = student
    first = (await upload(client, applicant_id, RESUME_TEXT, filename="Sam 2026.pdf")).json()

    body = (await upload(client, applicant_id, RESUME_TEXT, preview=True)).json()
    assert body["duplicate_of"] == {"resume_id": first["id"], "name": "Sam 2026.pdf"}


async def test_a_preview_lists_the_lines_its_reading_does_not_save(student, upload, use_model):
    # KAN-897; the check itself is tests/test_not_saved.py
    from tests.test_not_saved import FULL_REPLY, STRENGTHS, WITH_STRENGTHS

    client, applicant_id, bank = student
    # The parser's reading: no reader saves a line of soft skills
    assert (await upload(client, applicant_id, WITH_STRENGTHS, preview=True)).json()["not_saved"] == [STRENGTHS]

    use_model(_reading(FULL_REPLY))
    preview = (await upload(client, applicant_id, WITH_STRENGTHS, preview=True)).json()
    assert (preview["read_by"], preview["not_saved"]) == ("model", [STRENGTHS])

    # The lines are shown only: a confirm that sends the whole preview back
    # saves what one without them saves, and nothing for the lines
    res = await upload(client, applicant_id, WITH_STRENGTHS, replace_matching=True, reading=json.dumps(preview))
    assert res.status_code == 200
    saved = (await client.get(bank)).json()
    assert sorted(_summary(e) for e in saved["entries"]) == sorted(_summary(e) for e in preview["entries"])
    assert not any(s["name"] in ("Teamwork", "Mentoring", "Public Speaking") for s in saved["skills"])


async def test_a_preview_marks_what_a_confirm_replaces_from_earlier_uploads_only(student, upload):
    client, applicant_id, bank = student
    old = (await upload(client, applicant_id, RESUME_TEXT)).json()["id"]
    saved = (await client.get(bank)).json()
    old_job = next(e["id"] for e in saved["entries"] if e["section"] == "experience")
    old_matlab = next(s["id"] for s in saved["skills"] if s["name"] == "MATLAB")
    # Typed by hand, the same job: never replaced.
    await client.post(
        f"{bank}/entries",
        json={"section": "experience", "title": "mechanical engineering intern", "organization": "harbor robotics"},
    )

    body = (await upload(client, applicant_id, OTHER_TEXT, preview=True)).json()
    assert [(e["title"], e["replaces"]) for e in body["entries"]] == [
        ("Mechanical Engineering Intern", [old_job]), ("Solar Kart", []),
    ]
    assert [(s["name"], s["replaces"]) for s in body["skills"]] == [("MATLAB", [old_matlab]), ("Python", [])]
    assert old in {r["id"] for r in saved["resumes"]}


async def test_a_confirmed_preview_replaces_matching_entries_instead_of_adding_copies(student, upload):
    client, applicant_id, bank = student
    old = (await upload(client, applicant_id, RESUME_TEXT)).json()["id"]
    await client.post(
        f"{bank}/entries",
        json={"section": "experience", "title": "mechanical engineering intern", "organization": "harbor robotics"},
    )

    res = await upload(client, applicant_id, OTHER_TEXT, filename="resume-b.pdf", replace_matching=True)
    assert res.status_code == 200
    new = res.json()["id"]
    assert res.json()["bank"] == {
        "found": 4, "entries_added": 2, "skills_added": 2, "entries_replaced": 1, "skills_replaced": 1,
        "read_by": "parser", "uses_left": 1, "header": {"added": {}, "offers": [], "overflow": False},
    }

    held = _held((await client.get(bank)).json())
    # One internship and one MATLAB from the uploads, now the newer one's;
    # the older upload keeps what the newer one does not list; the
    # student's own entry stays.
    assert [ids for name, ids in held if name == "Mechanical Engineering Intern"] == [[new]]
    assert [ids for name, ids in held if name == "MATLAB"] == [[new]]
    assert ("Budget Buddy", [old]) in held and ("SolidWorks", [old]) in held
    assert ("mechanical engineering intern", []) in held

    # A third version, confirmed the same way, still leaves one of each.
    newer = OTHER_TEXT.replace("Built a solar go-kart", "Built and raced a solar go-kart")
    assert (await upload(client, applicant_id, newer, filename="resume-c.pdf", replace_matching=True)).status_code == 200
    held = _held((await client.get(bank)).json())
    assert [name for name, _ in held].count("Solar Kart") == 1
    assert [name for name, _ in held].count("MATLAB") == 1


async def test_another_students_preview_is_refused(student, upload, database):
    client, _, _ = student
    async with database() as session:
        other = await _seed_applicant(session)
    assert (await upload(client, other, RESUME_TEXT, preview=True)).status_code == 403


# --- reading with the model (KAN-222, KAN-732, ADR 0007) ------------------------------
#
# ScriptedLLM stands in for the model (seam 2); its script is the model's JSON.
# Every reading asks it first while a use is left; the parser reads behind it.

# Starts with a contact block, which the model is never sent.
MODEL_TEXT = """\
Samantha J. Seeker
12 Elm Street, Riverside, CA | sam.seeker@example.com | (631) 555-0142
Experience
Riverside Materials Lab  Jan 2025 - Present
Lab Assistant  Riverside, CA
•Prepared tensile test samples
•Logged results in Excel
Projects
Wind Tunnel  May 2025 - Aug 2025
https://github.com/example/wind-tunnel
•Built a small wind tunnel
Education
Riverside State University  Expected May 2099
B.S. in Mechanical Engineering
•GPA: 3.50
Skills
•Tools: Excel, MATLAB
"""

MODEL_READING = {
    "entries": [
        {
            "section": "experience",
            "title": "Lab Assistant",
            "organization": "Riverside Materials Lab",
            "location": "Riverside, CA",
            "start_month": "2025-01",
            "end_month": None,
            "end_kind": "present",
            # Not the resume's: its number is nowhere in the text.
            "bullets": ["Prepared tensile test samples", "Logged results in Excel", "Cut testing costs by 35%"],
        },
        # Not on the resume at all: its title goes, and the entry with it.
        {"section": "experience", "title": "Research Intern", "organization": "NASA Ames",
         "bullets": ["Simulated airflow over wings"]},
        # An end before the start: kept, with the parser's dates in place of
        # its own. No link: the model sees every URL as [link], so the
        # parser's is taken.
        {"section": "projects", "title": "Wind Tunnel", "start_month": "2025-08", "end_month": "2025-05",
         "end_kind": "month", "bullets": ["Built a small wind tunnel"]},
        # No title: not an entry, dropped.
        {"section": "awards", "title": ""},
        # A field the model saw only as a placeholder is never filled with it.
        {"section": "education", "title": "Riverside State University", "degree": "B.S.", "field_of_study": "[link]",
         "gpa": 3.5},
    ],
    # "excel" is Excel again; Python is not on the resume.
    "skills": [{"name": "Excel", "group": "Tools"}, {"name": "excel", "group": None}, {"name": "Python", "group": None}],
}

# Text the heuristic parser finds no section in.
UNREADABLE_TEXT = "Sam Seeker\nsam.seeker@example.com\n(631) 555-0142\nlinkedin.com/in/samseeker\nLab Assistant at Riverside Materials Lab since January 2025."


@pytest.fixture
def parsing_caps(monkeypatch):
    """Set the parsing cap and the daily pool for one test."""

    def set_caps(*, cap: int | None = None, pool: int | None = None):
        if cap is not None:
            monkeypatch.setattr(get_settings(), "ai_parsing_cap", cap)
        if pool is not None:
            monkeypatch.setattr(get_settings(), "ai_daily_pool", pool)

    return set_caps


@pytest.fixture
def use_model():
    def install(*scripts) -> ScriptedLLM:
        fake = ScriptedLLM(*scripts)
        fake_models.use(fake)
        return fake

    yield install
    fake_models.clear()


def rate_limited() -> RateLimitError:
    request = httpx.Request("POST", "http://endpoint.test/v1/chat/completions")
    return RateLimitError("quota", response=httpx.Response(429, request=request), body=None)


def _reading(data: dict = MODEL_READING) -> list[str]:
    return [json.dumps(data)]


def _confirming(preview: dict) -> str:
    """The `reading` a confirm sends: the preview's entries, skills and reader."""
    return json.dumps({"entries": preview["entries"], "skills": preview["skills"], "read_by": preview["read_by"]})


async def test_an_upload_is_read_by_the_model_and_checked_against_its_text(student, upload, use_model):
    client, applicant_id, bank = student
    use_model(_reading())

    res = await upload(client, applicant_id, MODEL_TEXT)
    assert res.status_code == 200
    assert res.json()["bank"] == {
        "found": 5, "entries_added": 3, "skills_added": 2, "entries_replaced": 0, "skills_replaced": 0,
        "read_by": "model", "uses_left": 0,
        # The header is the parser's alone (KAN-436): the street is never
        # kept, only its city
        "header": {
            "added": {"contact_email": "sam.seeker@example.com", "phone_number": "(631) 555-0142",
                      "location": "Riverside, CA"},
            "offers": [], "overflow": False,
        },
    }

    saved = (await client.get(bank)).json()
    school, lab, tunnel = saved["entries"]
    assert _summary(lab) == ("experience", "Lab Assistant", "Riverside Materials Lab")
    assert (lab["start_month"], lab["end_kind"], [b["text"] for b in lab["bullets"]]) == (
        "2025-01", "present", ["Prepared tensile test samples", "Logged results in Excel"],
    )
    # The model's dates did not fit together and were dropped; the parser's fill them.
    assert (tunnel["title"], tunnel["start_month"], tunnel["end_month"]) == ("Wind Tunnel", "2025-05", "2025-08")
    assert tunnel["link"] == "https://github.com/example/wind-tunnel"
    # The model's field was a placeholder and was emptied; the parser's fills it.
    assert (school["degree"], school["field_of_study"], school["gpa"]) == ("B.S.", "Mechanical Engineering", 3.5)
    # MATLAB is on the resume; the model left it out, and the parser's reading keeps it.
    assert [(s["name"], s["group"]) for s in saved["skills"]] == [("Excel", "Tools"), ("MATLAB", "Tools")]


async def test_the_model_gets_no_identity_data_and_no_contact_block(student, upload, use_model, database):
    client, applicant_id, _ = student
    async with database() as session:
        await session.execute(
            text("UPDATE applicant_profiles SET phone_number = '631-555-0142', linkedin_url = 'https://linkedin.com/in/samseeker' WHERE id = :id"),
            {"id": applicant_id},
        )
        await session.commit()
    fake = use_model(_reading())

    await upload(client, applicant_id, MODEL_TEXT)
    sent = json.dumps(fake.prompts)
    # The header goes whole, with a name the profile spells otherwise.
    for secret in ("Samantha", "Seeker", "Elm Street", "sam.seeker@example.com", "555-0142", "github.com/example"):
        assert secret not in sent
    assert "Riverside Materials Lab" in sent


@pytest.mark.parametrize("script", [lambda: ["not json"], rate_limited], ids=["wrong shape", "out of quota"])
async def test_a_model_that_fails_leaves_the_parsers_reading_and_counts_nothing(student, upload, use_model, script):
    client, applicant_id, bank = student
    use_model(script())

    res = await upload(client, applicant_id, MODEL_TEXT)
    assert res.status_code == 200
    body = res.json()["bank"]
    assert (body["read_by"], body["uses_left"], body["found"]) == ("parser", 1, 5)
    titles = [e["title"] for e in (await client.get(bank)).json()["entries"]]
    assert titles == ["Riverside State University", "Lab Assistant", "Wind Tunnel"]


async def test_at_the_parsing_cap_the_parser_reads_without_asking_the_model(student, upload, use_model, parsing_caps):
    client, applicant_id, _ = student
    parsing_caps(cap=1)
    fake = use_model(_reading())

    assert (await upload(client, applicant_id, MODEL_TEXT)).json()["bank"]["read_by"] == "model"
    body = (await upload(client, applicant_id, OTHER_TEXT, filename="resume-b.pdf")).json()["bank"]
    assert (body["read_by"], body["uses_left"]) == ("parser", 0)
    assert len(fake.prompts) == 1


async def test_parsing_stops_when_its_share_of_the_pool_is_spent(student, upload, use_model, parsing_caps, database):
    client, applicant_id, _ = student
    parsing_caps(pool=10)  # parsing's 10% share: one use across all students
    use_model(_reading())
    assert (await upload(client, applicant_id, MODEL_TEXT)).json()["bank"]["read_by"] == "model"

    async with database() as session:
        other = await _seed_applicant(session)
    _sign_in(other)
    body = (await upload(client, other, MODEL_TEXT)).json()["bank"]
    assert (body["read_by"], body["uses_left"]) == ("parser", 0)


async def test_a_confirm_saves_the_previews_reading_without_reading_again(student, upload, use_model):
    client, applicant_id, bank = student
    fake = use_model(_reading())

    preview = (await upload(client, applicant_id, MODEL_TEXT, preview=True)).json()
    assert preview["read_by"] == "model"
    assert [e["title"] for e in preview["entries"]] == ["Lab Assistant", "Wind Tunnel", "Riverside State University"]

    res = await upload(client, applicant_id, MODEL_TEXT, replace_matching=True, reading=_confirming(preview))
    assert res.status_code == 200
    # The preview spent the day's one reading; the confirm asked no model.
    assert (res.json()["bank"]["read_by"], res.json()["bank"]["uses_left"]) == ("model", 0)
    assert len(fake.prompts) == 1
    saved = (await client.get(bank)).json()
    assert [e["title"] for e in saved["entries"]] == ["Riverside State University", "Lab Assistant", "Wind Tunnel"]
    assert [s["name"] for s in saved["skills"]] == ["Excel", "MATLAB"]


async def test_a_confirmed_reading_that_is_not_one_is_refused_before_anything_is_kept(student, upload):
    client, applicant_id, _ = student
    res = await upload(client, applicant_id, MODEL_TEXT, replace_matching=True, reading='{"entries": [{"title": ""}]}')
    assert res.status_code == 422
    assert upload.bucket.files == {}
    assert (await client.get(f"/applicants/{applicant_id}/resumes")).json() == []


# --- every upload screen previews first (KAN-895) ------------------------------


async def test_a_preview_of_a_file_already_uploaded_spends_no_ai_reading(student, upload, use_model):
    client, applicant_id, _ = student
    first = (await upload(client, applicant_id, MODEL_TEXT, filename="Jordan 2026.pdf")).json()
    assert first["bank"]["read_by"] == "parser"  # every test's model is down until it installs one
    fake = use_model(_reading())

    body = (await upload(client, applicant_id, MODEL_TEXT, preview=True)).json()
    assert body["duplicate_of"] == {"resume_id": first["id"], "name": "Jordan 2026.pdf"}
    assert (body["entries"], body["skills"]) == ([], [])
    # Never saved, so never read: the day's AI reading is still there, and
    # the next new file asks the model.
    assert fake.prompts == []
    await upload(client, applicant_id, OTHER_TEXT, filename="resume-b.pdf")
    assert len(fake.prompts) == 1


async def test_an_updated_resumes_preview_is_no_duplicate_of_its_own_row(student, upload):
    client, applicant_id, _ = student
    first = (await upload(client, applicant_id, RESUME_TEXT)).json()
    second = (await upload(client, applicant_id, OTHER_TEXT, filename="resume-b.pdf")).json()

    # The same text in a new file is how a student swaps the file.
    own = (await upload(client, applicant_id, RESUME_TEXT, preview=True, replacing=first["id"])).json()
    assert own["duplicate_of"] is None
    assert [e["title"] for e in own["entries"]][:2] == ["Riverside State University", "Mechanical Engineering Intern"]
    # Another upload's text still is one, as the PUT refuses it.
    other = (await upload(client, applicant_id, OTHER_TEXT, preview=True, replacing=first["id"])).json()
    assert other["duplicate_of"] == {"resume_id": second["id"], "name": "resume-b.pdf"}


async def test_a_preview_cannot_name_an_upload_that_is_not_the_students(student, upload, database):
    client, applicant_id, _ = student
    async with database() as session:
        other = await _seed_applicant(session)
    theirs = await _seed_resume(database, other, RESUME_TEXT)

    res = await upload(client, applicant_id, OTHER_TEXT, preview=True, replacing=theirs)
    assert res.status_code == 404


async def test_an_updated_resume_saves_its_previews_reading_without_reading_again(student, upload, use_model):
    client, applicant_id, bank = student
    first = (await upload(client, applicant_id, RESUME_TEXT)).json()
    fake = use_model(_reading())

    preview = (await upload(client, applicant_id, MODEL_TEXT, preview=True, replacing=first["id"])).json()
    assert preview["read_by"] == "model"
    # The student leaves Wind Tunnel out and takes Excel off.
    preview["entries"] = [e for e in preview["entries"] if e["title"] != "Wind Tunnel"]
    res = await upload(
        client, applicant_id, MODEL_TEXT, replacing=first["id"], filename="resume-v2.pdf",
        reading=_confirming(preview), removed_skills=["Excel"],
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert (body["id"], body["original_filename"]) == (first["id"], "resume-v2.pdf")
    # The preview spent the day's one reading; the replace asked no model.
    assert (body["bank"]["read_by"], body["bank"]["uses_left"]) == ("model", 0)
    assert len(fake.prompts) == 1

    saved = (await client.get(bank)).json()
    # What the student checked, in place of what the old file held.
    assert [e["title"] for e in saved["entries"]] == ["Riverside State University", "Lab Assistant"]
    assert [s["name"] for s in saved["skills"]] == ["MATLAB"]
    # And Excel stays removed for later readings (KAN-369).
    again = (await upload(client, applicant_id, MODEL_TEXT, preview=True, replacing=first["id"])).json()
    assert "Excel" not in [s["name"] for s in again["skills"]]


async def test_a_replace_whose_reading_is_not_one_keeps_the_old_file(student, upload):
    client, applicant_id, bank = student
    first = (await upload(client, applicant_id, RESUME_TEXT)).json()

    res = await upload(client, applicant_id, OTHER_TEXT, replacing=first["id"], reading='{"entries": [{"title": ""}]}')
    assert res.status_code == 422
    listed = (await client.get(f"/applicants/{applicant_id}/resumes")).json()
    assert [(r["id"], r["storage_path"]) for r in listed] == [(first["id"], first["storage_path"])]
    assert len((await client.get(bank)).json()["entries"]) == 6


async def test_an_updated_resume_is_read_by_the_model_too(student, upload, use_model):
    client, applicant_id, _ = student
    first = (await upload(client, applicant_id, RESUME_TEXT)).json()
    assert first["bank"]["read_by"] == "parser"

    use_model(_reading())
    res = await upload(client, applicant_id, MODEL_TEXT, replacing=first["id"])
    assert (res.json()["bank"]["read_by"], res.json()["bank"]["entries_added"]) == ("model", 3)


async def test_import_again_reads_with_the_model_first(student, database, use_model):
    client, applicant_id, bank = student
    resume_id = await _seed_resume(database, applicant_id, MODEL_TEXT)
    use_model(_reading())

    res = await client.post(f"{bank}/import", json={"resume_id": str(resume_id)})
    assert res.status_code == 200
    body = res.json()
    # Both skills: the model's Excel, and the parser's MATLAB, which the model left out.
    assert (body["read_by"], body["uses_left"], _counts(body)) == ("model", 0, (3, 2))
    # The next reading today is the parser's, and still succeeds.
    body = (await client.post(f"{bank}/import", json={"resume_id": str(resume_id)})).json()
    assert (body["read_by"], body["uses_left"], _counts(body)) == ("parser", 0, (3, 2))


def test_a_model_field_the_resume_lacks_is_removed():
    # Pure, no database: what `_backed` lets through and what it takes out.
    from app.schemas.bank import ModelReading
    from app.services.bank_import import model_drafts

    text = (
        "Experience\nHarbor Robotics  Jun 2026 - Aug 2026\nMechanical Engineering Intern\n"
        "•Designed a sheet-metal bracket that cut assem bly time by 20%\n"
        "Education\nRiverside State University  B.S.  GPA: 3.80\n"
    )
    reading = ModelReading.model_validate({"entries": [
        {"section": "experience", "title": "Mechanical Engineering Intern", "organization": "Harbor Robotics",
         "start_month": "2026-06", "end_month": "2026-08", "end_kind": "month",
         "bullets": [
             # The PDF broke "assembly" in two: three words in four still pass.
             "Designed a sheet-metal bracket that cut assembly time by 20%",
             # A number the resume lacks fails, however many words match.
             "Designed a sheet-metal bracket that cut assembly time by 40%",
         ]},
        # A short field needs every word: the resume says "B.S.", not this.
        {"section": "education", "title": "Riverside State University", "degree": "Bachelor of Science",
         "gpa": 3.8, "gpa_scale": 4.0, "start_month": "2019-09", "end_month": "2099-05", "end_kind": "expected"},
    ]})
    job, school = model_drafts(reading, text)
    assert job.bullets == ["Designed a sheet-metal bracket that cut assembly time by 20%"]
    assert (job.start_month.isoformat(), job.end_month.isoformat()) == ("2026-06-01", "2026-08-01")
    # 3.8 is the resume's "3.80"; a year it lacks (2019) takes every date.
    assert (school.degree, school.gpa, school.gpa_scale) == (None, 3.8, 4.0)
    assert (school.start_month, school.end_month, school.end_kind) == (None, None, None)


def test_the_model_is_sent_the_text_from_the_first_heading_near_the_top():
    from app.services.bank_import import _from_first_heading

    assert _from_first_heading("Sam\n12 Elm St\nEducation\nRiverside") == "Education\nRiverside"
    # A first heading far down could follow entries the parser cannot name: all goes.
    deep = "\n".join(["line"] * 12 + ["Education", "Riverside"])
    assert _from_first_heading(deep) == deep


def test_a_model_project_takes_the_parsers_link_by_its_title():
    from app.schemas.bank import DraftEntry
    from app.services.bank_import import with_links

    parsed = [
        DraftEntry(section="projects", title="Line Robot | Robotics Club", link="https://example.com/robot"),
        DraftEntry(section="projects", title="Budget Buddy", link="https://example.com/budget"),
    ]
    drafts = [
        DraftEntry(section="projects", title="Line Robot"),
        DraftEntry(section="projects", title="budget buddy"),
        DraftEntry(section="projects", title="Line"),  # "Line" is not the first word of a title alone
        DraftEntry(section="experience", title="Budget Buddy"),
    ]
    assert [d.link for d in with_links(drafts, parsed)] == [
        "https://example.com/robot", "https://example.com/budget", None, None,
    ]


async def test_a_model_slower_than_the_wait_leaves_the_parsers_reading(monkeypatch):
    import asyncio

    from workit_scout.identity import Identity

    from app.services import bank_import

    async def slow(raw_text, llm, *, identity, answered=None):
        await asyncio.sleep(5)

    monkeypatch.setattr(bank_import, "read_with_model", slow)
    monkeypatch.setattr(bank_import, "MODEL_WAIT_SECONDS", 0.01)
    reading = await bank_import.read_resume(RESUME_TEXT, ScriptedLLM(["{}"]), Identity(name="Sam Seeker"))
    assert reading.read_by == "parser"
    assert len(reading.entries) == 6


async def test_a_reading_asks_the_model_for_temperature_0():
    # The same resume reads the same each time: at the provider's default, 1
    # of 5 readings of one resume missed its certificates (KAN-889).
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    fake = ScriptedLLM(_reading())
    reading = await read_resume(RESUME_TEXT, fake, Identity(name="Sam Seeker"))
    assert (reading.read_by, fake.temperatures) == ("model", [0])


async def test_a_stalled_first_model_gives_way_to_the_next(monkeypatch):
    # Gemini at "high demand" can hold a request open; the next model in the
    # chain still reads the resume within the upload's wait.
    import asyncio

    from workit_scout.identity import Identity

    from app.services import bank_import

    class StalledFirst(ScriptedLLM):
        async def _complete_schema(self, client, endpoint, messages, *args, **kwargs):
            if endpoint == self._endpoints[0][0]:
                await asyncio.sleep(60)
            return await super()._complete_schema(client, endpoint, messages, *args, **kwargs)

    monkeypatch.setattr(bank_import, "MODEL_TRY_SECONDS", 0.05)
    reading = await bank_import.read_resume(
        MODEL_TEXT, StalledFirst(["never"], _reading()), Identity(name="Sam Seeker")
    )
    assert reading.read_by == "model"


def test_only_a_long_resume_gets_more_time():
    from app.services.bank_import import (
        MAX_RESUME_CHARS,
        MODEL_TRY_MOST,
        MODEL_TRY_SECONDS,
        extra_seconds,
    )

    assert extra_seconds("x" * 2_800) == 0
    # An 8,000-character CV: 28 s for each model (one of 9,000 took Gemini 13 s)
    assert 18 < MODEL_TRY_SECONDS + extra_seconds("x" * 8_000) < 30
    assert extra_seconds("x" * MAX_RESUME_CHARS * 2) == MODEL_TRY_MOST - MODEL_TRY_SECONDS


async def test_a_long_resume_gives_a_slow_first_model_time_to_answer(monkeypatch):
    # A four-page CV took Gemini 13 s, past the 10 s each model got, so the
    # parser's reading was saved (2026-12-01). The same slow model on a short
    # resume still gives way to the next, as before.
    import asyncio

    from workit_scout.identity import Identity

    from app.services import bank_import

    class SlowFirst(ScriptedLLM):
        async def _complete_schema(self, client, endpoint, messages, *args, **kwargs):
            if endpoint == self._endpoints[0][0]:
                await asyncio.sleep(0.15)
            return await super()._complete_schema(client, endpoint, messages, *args, **kwargs)

    monkeypatch.setattr(bank_import, "MODEL_TRY_SECONDS", 0.05)
    monkeypatch.setattr(bank_import, "MODEL_WAIT_SECONDS", 0.1)
    # The short resume gets the 0.05 s, the long one about 0.4 s
    monkeypatch.setattr(bank_import, "MODEL_SECONDS_PER_CHAR", 0.05 / len(MODEL_TEXT))
    identity = Identity(name="Sam Seeker")

    short = await bank_import.read_resume(MODEL_TEXT, SlowFirst(_reading(), ["never"]), identity)
    assert (short.read_by, short.reason) == ("parser", "wrong_shape")

    long_text = MODEL_TEXT + "Interests\n" + "Hiking in the hills near the coast.\n" * 60
    long = await bank_import.read_resume(long_text, SlowFirst(_reading(), ["never"]), identity)
    assert (long.read_by, long.model) == ("model", "model-0")


async def test_a_model_reading_the_text_backs_none_of_leaves_the_parsers():
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    invented = {"entries": [{"section": "experience", "title": "Astronaut", "organization": "NASA"}]}
    reading = await read_resume(RESUME_TEXT, ScriptedLLM(_reading(invented)), Identity(name="Sam Seeker"))
    assert (reading.read_by, len(reading.entries)) == ("parser", 6)


async def test_a_bullet_the_seam_put_a_placeholder_in_takes_the_parsers_words():
    # Found reading the shared test account, named Test User: the seam took
    # "user" out of "user stories" as a part of the name, and the model gave
    # "[name] stories" back.
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    text = (
        "Experience\nPulp  Jan 2025 - Aug 2025\nProduct Intern  Remote\n"
        "•Translated research findings into PRDs and user stories for 20 contributors\n"
    )
    reply = {"entries": [{"section": "experience", "title": "Product Intern", "organization": "Pulp", "bullets": [
        "Translated research findings into PRDs and [name] stories for 20 contributors",
        # No line of the resume says this: it goes, never saved with "[name]".
        "Presented to [name] weekly",
    ]}]}
    fake = ScriptedLLM(_reading(reply))
    reading = await read_resume(text, fake, Identity(name="Test User"))
    assert "[name] stories" in json.dumps(fake.prompts)
    assert reading.read_by == "model"
    assert reading.entries[0].bullets == ["Translated research findings into PRDs and user stories for 20 contributors"]


def test_the_reading_keeps_the_gpa_scale_and_project_tools():
    # Pure, no database: "GPA: 3.62/4.00" fills the scale, and a project's
    # "| C++, CMake" tools become ungrouped skills after the skills section's own.
    entries, skills = read(
        "Education\nLakeview University  Expected Graduation: May 2099\n"
        "Bachelor of Science, Computer Science  GPA: 3.62/4.00\n"
        "Projects\nLine Robot| C++, CMake\n• Built a robot.\n"
        "Skills\nLanguages: C++, Python\n"
    )
    school = entries[0]
    assert (school.title, school.degree, school.field_of_study, school.gpa, school.gpa_scale) == (
        "Lakeview University", "Bachelor of Science", "Computer Science", 3.62, 4.0,
    )
    assert skills == [("C++", "Languages"), ("Python", "Languages"), ("CMake", None)]


def test_a_titles_tool_list_after_a_bar_is_split_off_and_never_glued_onto_a_skill():
    # Pure, no database: "Role| C++, Go  City, ST" under a "Company  Dates" line
    # keeps only the role; the tools join the skills, ungrouped, after the
    # skills section's own. A project's "Name | Group| C++, Go" takes the
    # last bar's list, so the group never becomes part of a skill.
    entries, skills = read(
        "Experience\n"
        "Northwind Signals  Jun 2098 – Aug 2098\n"
        "Software Engineer Intern, Telemetry| C++, Go, gRPC  Springfield, IL\n"
        "• Built a thing.\n"
        "Bluebird Labs  Jan 2099 – Present\n"
        "Software Engineer (Part-Time)| Ruby, Rails  Remote\n"
        "• Built another thing.\n"
        "Projects\n"
        "Line Robot  | Robotics Club| C/C++, Arduino  Aug 2097 – Present\n"
        "• Built a robot.\n"
        "Skills\nLanguages: C++, Go\n"
    )
    jobs = [(e.title, e.organization, e.location) for e in entries if e.section.value == "experience"]
    assert jobs == [
        ("Software Engineer Intern, Telemetry", "Northwind Signals", "Springfield, IL"),
        ("Software Engineer (Part-Time)", "Bluebird Labs", "Remote"),
    ]
    # The subtitle is the project's Context (2026-12-01)
    assert [(e.title, e.organization) for e in entries if e.section.value == "projects"] == [
        ("Line Robot", "Robotics Club")
    ]
    assert skills == [
        ("C++", "Languages"), ("Go", "Languages"),
        ("gRPC", None), ("Ruby", None), ("Rails", None), ("C/C++", None), ("Arduino", None),
    ]


def test_a_reading_never_keeps_a_qualification_or_a_glued_name_as_a_skill():
    pairs = [("Rust", "Languages"), ("Robotics Club| C++", None), ("Computer Science degree", None),
             ("AI tools", None), ("3+ years of Java", None), ("Docker", "Tools")]
    assert skill_pairs(pairs) == [("Rust", "Languages"), ("Docker", "Tools")]


def test_a_reading_keeps_only_catalog_skills_in_the_resumes_spelling_once_each():
    pairs = [("ReactJS", "Frameworks"), ("Teamwork", None), ("Communication", None), ("Python", None),
             ("Leadership", None), ("REST APIs", None), ("React", None), ("Pi Pico", None),
             ("Microsoft Office Tools", None), ("Problem Solving", None)]
    assert skill_pairs(pairs) == [("ReactJS", "Frameworks"), ("Python", None), ("REST APIs", None),
                                  ("Pi Pico", None), ("Microsoft Office Tools", None)]


def test_a_model_reading_with_null_lists_still_counts():
    # Groq's gpt-oss sends coursework: null on a job. That is an empty list,
    # not a failed reading.
    from app.schemas.bank import ModelReading
    from app.services.bank_import import model_drafts

    reading = ModelReading.model_validate({
        "entries": [{"section": "experience", "title": "Intern", "organization": "Acme",
                     "coursework": None, "bullets": ["Built  a tool."]}],
        "skills": None,
    })
    assert [(d.title, d.coursework, d.bullets) for d in model_drafts(reading)] == [
        ("Intern", [], ["Built a tool."]),
    ]


# --- Rename (KAN-268) -----------------------------------------------------------


async def test_a_rename_keeps_the_files_extension(student, database):
    client, applicant_id, _ = student
    resume_id = await _seed_resume(database, applicant_id, RESUME_TEXT)
    url = f"/applicants/{applicant_id}/resumes/{resume_id}"

    res = await client.patch(url, json={"name": "  Mechanical  "})
    assert (res.status_code, res.json()["original_filename"]) == (200, "Mechanical.pdf")
    # A name that already ends in it is left as typed, in any case.
    res = await client.patch(url, json={"name": "Final.PDF"})
    assert res.json()["original_filename"] == "Final.PDF"
    assert (await client.get(url)).json()["original_filename"] == "Final.PDF"


async def test_a_rename_refuses_a_blank_name_and_another_students_resume(student, database):
    client, applicant_id, _ = student
    resume_id = await _seed_resume(database, applicant_id, RESUME_TEXT)
    async with database() as session:
        other = await _seed_applicant(session)
    theirs = await _seed_resume(database, other, RESUME_TEXT)

    blank = await client.patch(f"/applicants/{applicant_id}/resumes/{resume_id}", json={"name": "  "})
    assert blank.status_code == 422
    stolen = await client.patch(f"/applicants/{applicant_id}/resumes/{theirs}", json={"name": "Mine"})
    assert stolen.status_code == 404
    assert (await client.get(f"/applicants/{applicant_id}/resumes/{resume_id}")).json()["original_filename"] == "resume.pdf"


# --- A removed skill stays removed (KAN-369) ----------------------------------


def _skill_names(saved: dict) -> list[str]:
    return sorted(s["name"] for s in saved["skills"])


async def test_a_skill_the_student_deletes_is_never_read_in_again_until_they_add_it(student, upload, database):
    client, applicant_id, bank = student
    resume_id = await _seed_resume(database, applicant_id, RESUME_TEXT)
    await client.post(f"{bank}/import", json={"resume_id": str(resume_id)})
    matlab = next(s for s in (await client.get(bank)).json()["skills"] if s["name"] == "MATLAB")

    assert (await client.delete(f"{bank}/skills/{matlab['id']}")).status_code == 204
    await client.post(f"{bank}/import", json={"resume_id": str(resume_id)})
    assert _skill_names((await client.get(bank)).json()) == ["SolidWorks"]
    preview = (await upload(client, applicant_id, OTHER_TEXT, preview=True)).json()
    assert [s["name"] for s in preview["skills"]] == ["Python"]

    # Added by hand, it is the student's again, and readings may add it.
    assert (await client.post(f"{bank}/skills", json={"name": "Matlab"})).status_code == 201
    await client.post(f"{bank}/import", json={"resume_id": str(resume_id)})
    assert _skill_names((await client.get(bank)).json()) == ["MATLAB", "Matlab", "SolidWorks"]


async def test_a_skill_removed_in_the_preview_is_not_saved_or_read_in_later(student, upload):
    client, applicant_id, bank = student
    res = await upload(client, applicant_id, RESUME_TEXT, replace_matching=True, removed_skills=["SolidWorks"])
    assert res.status_code == 200, res.text
    resume_id = res.json()["id"]
    assert _skill_names((await client.get(bank)).json()) == ["MATLAB"]

    await client.post(f"{bank}/import", json={"resume_id": resume_id})
    assert _skill_names((await client.get(bank)).json()) == ["MATLAB"]


# --- What Gemini 3.5 Flash-Lite answered for the parser's fixtures (2026-11-08),
# each a way the model's reading lost what the parser keeps. ---

def _fixture_text(name: str) -> str:
    from pathlib import Path

    return (Path(__file__).parent / "fixtures" / name).read_text(encoding="utf-8")


async def test_a_year_alone_from_the_model_is_january_and_keeps_the_award():
    # "2022 - current" came back as "2022", which is no "YYYY-MM": the job
    # lost its dates, and "Merit Scholarship  2024" lost itself.
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    reply = {"entries": [
        {"section": "experience", "title": "Cashier", "organization": "Panda Express",
         "start_month": "2022", "end_kind": "present"},
        {"section": "awards", "title": "Merit Scholarship", "award_date": "2024"},
    ]}
    text = _fixture_text("two_column_no_bullet_glyphs.txt") + "\nAwards\nMerit Scholarship  2024\n"
    reading = await read_resume(text, ScriptedLLM(_reading(reply)), Identity())
    job, award = [e for e in reading.entries if e.title in ("Cashier", "Merit Scholarship")]
    assert (job.start_month.isoformat(), job.end_kind.value) == ("2022-01-01", "present")
    assert award.award_date.isoformat() == "2024-01-01"


async def test_entries_the_model_left_out_come_from_the_parser():
    # Gemini left out both papers under "Publications"; here it also leaves
    # out two of the three jobs and every bullet of the one it keeps.
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    reply = {"entries": [
        {"section": "education", "title": "Hillcrest State University", "degree": "B.S.",
         "end_month": "2027-05", "end_kind": "expected"},
        {"section": "experience", "title": "Undergraduate Researcher", "organization": "Computational Systems Lab",
         "start_month": "2025-01", "end_kind": "present"},
    ]}
    reading = await read_resume(_fixture_text("research_and_publications.txt"), ScriptedLLM(_reading(reply)), Identity())
    assert reading.read_by == "model"
    jobs = [e for e in reading.entries if e.section.value == "experience"]
    # The model's job first, once; the two it left out after it.
    assert [e.title for e in jobs] == ["Undergraduate Researcher", "Data Science Intern", "Research Assistant"]
    assert jobs[0].bullets == [
        "Wrote a cache simulator in C++ that runs 4x faster than the lab's old one",
        "Ran 300 experiments on the university cluster",
    ]
    papers = [e.title for e in reading.entries if e.section.value == "projects"]
    assert [p[:30] for p in papers] == ["Lee, R., Ortiz, M. (2025). Fas", "Ortiz, M., Lee, R. (2024). A B"]
    # The parser's skills too: the model's reply named none.
    assert {"Python", "C++", "SQL"} <= {name for name, _ in reading.skills}


async def test_the_parser_fills_only_the_fields_the_model_left_empty():
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    reply = {"entries": [
        # A paper with no year: the parser's reading gives it one.
        {"section": "projects", "title": "Lee, R., Ortiz, M. (2025). Faster Cache Simulation with Sampled Traces. "
                                         "Proceedings of the Workshop on Systems Research."},
        # A start the parser reads otherwise (Jan 2025) stays the model's.
        {"section": "experience", "title": "Undergraduate Researcher", "organization": "Computational Systems Lab",
         "start_month": "2025-02", "end_kind": "present"},
    ]}
    reading = await read_resume(_fixture_text("research_and_publications.txt"), ScriptedLLM(_reading(reply)), Identity())
    paper = next(e for e in reading.entries if e.title.startswith("Lee, R."))
    job = next(e for e in reading.entries if e.title == "Undergraduate Researcher")
    assert paper.end_month.isoformat() == "2025-01-01"
    assert (job.start_month.isoformat(), job.location) == ("2025-02-01", "Hillcrest, NY")


async def test_a_parser_entry_the_model_filed_elsewhere_is_not_added_twice():
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    # The parser files the role under Experience; the model, under Leadership.
    text = "Experience\nCampus Residences  Aug 2024 - Present\nResident Assistant\n- Led floor meetings for 40 residents\n"
    reply = {"entries": [
        {"section": "leadership", "title": "Resident Assistant", "organization": "Campus Residences",
         "start_month": "2024-08", "end_kind": "present", "bullets": ["Led floor meetings for 40 residents"]},
    ]}
    reading = await read_resume(text, ScriptedLLM(_reading(reply)), Identity())
    assert [(e.section.value, e.title, len(e.bullets)) for e in reading.entries] == [
        ("leadership", "Resident Assistant", 1),
    ]


async def test_two_jobs_with_one_title_at_two_companies_are_two_entries():
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    text = (
        "Experience\nTarget  Jun 2023 - Aug 2023\nSales Associate\n- Ran a register\n"
        "Walmart  Jun 2022 - Aug 2022\nSales Associate\n- Stocked shelves\n"
    )
    reply = {"entries": [
        {"section": "experience", "title": "Sales Associate", "organization": "Target",
         "start_month": "2023-06", "end_month": "2023-08", "end_kind": "month"},
    ]}
    reading = await read_resume(text, ScriptedLLM(_reading(reply)), Identity())
    assert [(e.title, e.organization) for e in reading.entries] == [("Sales Associate", "Target"), ("Sales Associate", "Walmart")]


async def test_a_projects_line_of_tools_is_skills_and_never_a_bullet():
    # A real resume (2026-11-09) put each project's stack on its own line:
    # the model left it out, and the combining step added it back as a bullet,
    # since a name with a dot ("Next.js") slipped past the old tools check.
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    text = (
        "Projects\nBudget Buddy | Expense Tracker  Jan 2026 - Mar 2026\nNext.js, FastAPI, Supabase (PostgreSQL), RSS\n"
        "- Built a shared expense tracker used by 40 students\n"
        "Skills\nLanguages: Python\n"
    )
    reply = {"entries": [
        {"section": "projects", "title": "Budget Buddy | Expense Tracker", "start_month": "2026-01",
         "end_month": "2026-03", "end_kind": "month", "bullets": ["Built a shared expense tracker used by 40 students"]},
    ], "skills": [{"name": "Python", "group": "Languages"}]}
    reading = await read_resume(text, ScriptedLLM(_reading(reply)), Identity())
    assert reading.entries[0].bullets == ["Built a shared expense tracker used by 40 students"]
    # The stack reaches the skills from the parser's reading, ungrouped, in
    # the resume's spelling.
    assert [name for name, _ in reading.skills] == ["Python", "Next.js", "FastAPI", "Supabase (PostgreSQL)", "RSS"]


async def test_an_organization_that_repeats_the_title_is_left_out():
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    text = "Education\nRiverside State University  Expected May 2027\nB.S. in Computer Science\n"
    reply = {"entries": [
        {"section": "education", "title": "Riverside State University", "organization": "Riverside State University",
         "degree": "B.S.", "end_month": "2027-05", "end_kind": "expected"},
    ]}
    reading = await read_resume(text, ScriptedLLM(_reading(reply)), Identity())
    assert (reading.entries[0].title, reading.entries[0].organization) == ("Riverside State University", None)


async def test_tools_the_model_copied_into_a_title_become_skills():
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    reply = {"entries": [
        {"section": "projects", "title": "Budget Buddy (React, Firebase)", "start_month": "2026-01",
         "end_month": "2026-03", "end_kind": "month"},
    ]}
    reading = await read_resume(_fixture_text("pipe_layout_leadership_honors.txt"), ScriptedLLM(_reading(reply)), Identity())
    assert [e.title for e in reading.entries if e.section.value == "projects"] == ["Budget Buddy"]
    assert {"React", "Firebase"} <= {name for name, _ in reading.skills}


def test_a_title_keeps_parentheses_that_hold_no_list():
    from app.services.bank_import import title_and_tools

    assert title_and_tools("thinkwell (Pulp)") == ("thinkwell (Pulp)", [])
    assert title_and_tools("Robot | C++, Python") == ("Robot", ["C++", "Python"])


async def test_an_awards_giver_glued_to_its_title_is_its_organization():
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    reply = {"entries": [
        {"section": "awards", "title": "Dean's List – Riverside State University", "award_date": "2025-12"},
        {"section": "awards", "title": "First Place, Regional Design Competition – ASME", "award_date": "2025-04"},
    ]}
    reading = await read_resume(
        _fixture_text("leadership_and_awards_single_column.txt"), ScriptedLLM(_reading(reply)), Identity()
    )
    awards = [(e.title, e.organization) for e in reading.entries if e.section.value == "awards"]
    assert awards[:2] == [
        ("Dean's List", "Riverside State University"),
        ("First Place, Regional Design Competition", "ASME"),
    ]


async def test_the_model_reads_the_text_without_pdf_ligatures():
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    llm = ScriptedLLM(_reading({"entries": []}))
    await read_resume(_fixture_text("two_column_no_bullet_glyphs.txt"), llm, Identity())
    sent = llm.prompts[0][-1]["content"]
    assert "Chick-fil-A" in sent and "ﬁ" not in sent


async def test_a_citation_ending_in_its_link_keeps_its_title_and_takes_the_parsers_link():
    # The model sees the arXiv URL as [link] and copies it into the title;
    # the placeholder used to empty the title, and the paper was dropped.
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    reply = {"entries": [
        {"section": "education", "title": "Hillcrest State University", "degree": "B.S.",
         "end_month": "2027-05", "end_kind": "expected"},
        {"section": "projects", "title": "Ortiz, M., Lee, R. (2024). A Benchmark for Small-Object Detection. "
                                         "arXiv preprint, [link]"},
    ]}
    reading = await read_resume(_fixture_text("research_and_publications.txt"), ScriptedLLM(_reading(reply)), Identity())
    paper = next(e for e in reading.entries if e.section.value == "projects")
    assert paper.title == "Ortiz, M., Lee, R. (2024). A Benchmark for Small-Object Detection. arXiv preprint"
    assert paper.link == "https://arxiv.org/abs/2409.01234"


def test_a_job_at_a_school_is_never_the_school_s_own_entry():
    # KAN-805: the TA job shared the school's three name words, matched the
    # model's education entry, and was lost
    from app.schemas.bank import DraftEntry
    from app.services.bank_import import with_parsers_reading

    model = [DraftEntry(section="education", title="Hillcrest State University", degree="B.S.")]
    parsed = [DraftEntry(section="experience", title="Teaching Assistant", organization="Hillcrest State University",
                         bullets=["Graded 120 lab reports a week"])]
    merged = with_parsers_reading(model, parsed)
    assert [(d.section.value, d.title) for d in merged] == [
        ("education", "Hillcrest State University"), ("experience", "Teaching Assistant")]
    assert merged[0].bullets == []


def test_two_roles_at_one_organization_stay_two():
    # KAN-805: with the model's Teaching Assistant left out, the parser's
    # matched the model's Research Assistant and was lost into it
    from app.schemas.bank import DraftEntry
    from app.services.bank_import import with_parsers_reading

    model = [DraftEntry(section="experience", title="Research Assistant", organization="Hillcrest State University",
                        bullets=["Ran 300 experiments"])]
    parsed = [DraftEntry(section="experience", title="Teaching Assistant", organization="Hillcrest State University",
                         bullets=["Graded 120 lab reports a week"])]
    merged = with_parsers_reading(model, parsed)
    assert [(d.title, d.bullets) for d in merged] == [
        ("Research Assistant", ["Ran 300 experiments"]), ("Teaching Assistant", ["Graded 120 lab reports a week"])]


def test_one_role_filed_in_two_sections_is_still_one():
    from app.schemas.bank import DraftEntry
    from app.services.bank_import import with_parsers_reading

    model = [DraftEntry(section="leadership", title="Resident Assistant", organization="Campus Residences",
                        bullets=["Ran 12 floor events"])]
    parsed = [DraftEntry(section="experience", title="Resident Assistant",
                         organization="Hillcrest State University Campus Residences",
                         bullets=["Ran 12 floor events", "Mediated roommate conflicts"])]
    merged = with_parsers_reading(model, parsed)
    assert [(d.title, d.bullets) for d in merged] == [
        ("Resident Assistant", ["Ran 12 floor events", "Mediated roommate conflicts"])]


def test_an_entry_s_line_the_parser_read_as_a_bullet_is_not_added():
    # KAN-805: the next job's line, with its place and dates, joined the
    # job above as a bullet
    from app.schemas.bank import DraftEntry
    from app.services.bank_import import with_parsers_reading

    model = [
        DraftEntry(section="experience", title="Research Intern", organization="Signal Processing Lab",
                   bullets=["Cut the spin error"]),
        DraftEntry(section="experience", title="Software Engineer Intern", organization="Acme Robotics",
                   location="Boston, MA", bullets=["Built a deploy script"]),
    ]
    parsed = [DraftEntry(section="experience", title="Research Intern", organization="Signal Processing Lab",
                         bullets=["Cut the spin error", "Acme Robotics  Boston, Massachusetts  June 2024 – Aug 2024"])]
    assert with_parsers_reading(model, parsed)[0].bullets == ["Cut the spin error"]


def test_a_word_the_pdf_broke_in_two_is_the_same_bullet():
    # KAN-805: "De- signed" read as two words, and the bullet printed twice
    from app.schemas.bank import DraftEntry
    from app.services.bank_import import with_parsers_reading

    model = [DraftEntry(section="projects", title="Maze Robot", bullets=["Designed the robot's logo"])]
    parsed = [DraftEntry(section="projects", title="Maze Robot", bullets=["De- signed the robot's logo"])]
    assert with_parsers_reading(model, parsed)[0].bullets == ["Designed the robot's logo"]


def test_a_job_the_parser_gave_the_wrong_company_is_not_added_again():
    # KAN-888: on a WorkIt PDF the parser took the job above's title as the
    # company; four of six name words shared fell short of three in four,
    # so the job was added a second time beside the model's
    from app.schemas.bank import DraftEntry
    from app.services.bank_import import with_parsers_reading

    model = [
        DraftEntry(section="experience", title="Lab Research Assistant", organization="Hillcrest State University",
                   bullets=["Built a REST API for 3 labs"]),
        DraftEntry(section="experience", title="Information Technology Support Specialist",
                   organization="Riverside State University", bullets=["Kept 200 printers running"]),
    ]
    parsed = [
        DraftEntry(section="experience", title="Lab Research Assistant", bullets=["Built a REST API for 3 labs"]),
        DraftEntry(section="experience", title="Information Technology Support Specialist",
                   organization="Lab Research Assistant", bullets=["Kept 200 printers running"]),
    ]
    merged = with_parsers_reading(model, parsed)
    assert [(d.title, d.organization) for d in merged] == [
        ("Lab Research Assistant", "Hillcrest State University"),
        ("Information Technology Support Specialist", "Riverside State University")]


def test_a_project_with_a_one_word_title_is_one_project():
    # KAN-888: "Gitlytics" shares one word with the model's "Gitlytics",
    # and the words rule needs two, so the parser's copy was added too
    from app.schemas.bank import DraftEntry
    from app.services.bank_import import with_parsers_reading

    model = [DraftEntry(section="projects", title="Gitlytics", bullets=["Charted 40 repositories' commits"])]
    parsed = [DraftEntry(section="projects", title="Gitlytics", link="https://github.com/jr/gitlytics",
                         bullets=["Charted 40 repositories' commits"])]
    merged = with_parsers_reading(model, parsed)
    assert [(d.title, d.link, d.bullets) for d in merged] == [
        ("Gitlytics", "https://github.com/jr/gitlytics", ["Charted 40 repositories' commits"])]


def test_two_jobs_with_one_title_stay_two_when_the_model_read_one():
    # KAN-888: the title rule is off for a title the parser read twice, so a
    # job the model left out is still added
    from app.schemas.bank import DraftEntry
    from app.services.bank_import import with_parsers_reading

    model = [DraftEntry(section="experience", title="Teaching Assistant", organization="Hillcrest State University",
                        bullets=["Graded 120 lab reports a week"])]
    parsed = [
        DraftEntry(section="experience", title="Teaching Assistant", organization="Hillcrest State University",
                   bullets=["Graded 120 lab reports a week"]),
        DraftEntry(section="experience", title="Teaching Assistant", organization="Riverside Community College",
                   bullets=["Led 2 review sessions a week"]),
    ]
    merged = with_parsers_reading(model, parsed)
    assert [(d.organization, d.bullets) for d in merged] == [
        ("Hillcrest State University", ["Graded 120 lab reports a week"]),
        ("Riverside Community College", ["Led 2 review sessions a week"])]


async def test_a_line_the_parser_misread_as_a_bullet_is_not_added():
    # The model reads "Stony Brook University" as the project's organization;
    # the parser saved it as the project's bullet.
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    text = (
        "Projects\nAcademic Advising Bot  Mar 2026 - Present\nStony Brook University\n"
        "- Answered 500 advising questions a week\n"
    )
    reply = {"entries": [
        {"section": "projects", "title": "Academic Advising Bot", "organization": "Stony Brook University",
         "start_month": "2026-03", "end_kind": "present", "bullets": ["Answered 500 advising questions a week"]},
    ]}
    reading = await read_resume(text, ScriptedLLM(_reading(reply)), Identity())
    assert reading.entries[0].bullets == ["Answered 500 advising questions a week"]


async def test_an_awards_giver_in_both_title_and_organization_leaves_the_title():
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    reply = {"entries": [
        {"section": "awards", "title": "First Place, Regional Design Competition – ASME", "organization": "ASME",
         "award_date": "2025-04"},
    ]}
    reading = await read_resume(
        _fixture_text("leadership_and_awards_single_column.txt"), ScriptedLLM(_reading(reply)), Identity()
    )
    award = next(e for e in reading.entries if e.section.value == "awards")
    assert (award.title, award.organization) == ("First Place, Regional Design Competition", "ASME")


async def test_an_upload_saves_the_minor_and_concentration_and_the_bank_sends_the_major_alone(student, upload):
    # KAN-891. GET /bank is what the extension fills a form's Discipline
    # from (autofiller_extension engine.js: majors = [field_of_study])
    from tests.test_minors import HCI, RESUME

    client, applicant_id, bank = student
    assert (await upload(client, applicant_id, RESUME)).status_code == 200
    [school] = [e for e in (await client.get(bank)).json()["entries"] if e["section"] == "education"]
    assert (school["field_of_study"], school["minors"], school["concentration"]) == (
        "Computer Science", ["Economics"], HCI)


def test_a_minor_the_model_left_in_the_major_goes_to_its_own_field():
    # KAN-891: a form's Discipline got "Biology, minor in Writing & Rhetoric"
    from app.schemas.bank import ModelReading
    from app.services.bank_import import model_drafts

    text = "Education\nRiverside State University\nB.S. in Biology  |  Minor in Writing & Rhetoric\n"
    for field in ("Biology | Minor in Writing & Rhetoric", "Biology, minor in Writing & Rhetoric",
                  "Biology; Minor: Writing & Rhetoric"):
        reading = ModelReading.model_validate({"entries": [
            {"section": "education", "title": "Riverside State University", "field_of_study": field},
        ]})
        draft = model_drafts(reading, text)[0]
        assert (draft.field_of_study, draft.minors) == ("Biology", ["Writing & Rhetoric"])


def test_a_minor_in_a_phrase_of_its_own_goes_to_its_own_field_too():
    # "with a Minor in" became "with a, minor in" (2026-11-12 audit), and was
    # kept as written until KAN-891 gave the minors a field
    from app.schemas.bank import ModelReading
    from app.services.bank_import import model_drafts

    for field, minors in (("Biology with a Minor in Chemistry", ["Chemistry"]),
                          ("Biology (Minor in Chemistry)", ["Chemistry"]),
                          ("Biology, Double Minor in Art and Music", ["Art", "Music"])):
        text = f"Education\nRiverside State University\nB.S. in {field}\n"
        reading = ModelReading.model_validate({"entries": [
            {"section": "education", "title": "Riverside State University", "degree": "B.S.", "field_of_study": field},
        ]})
        draft = model_drafts(reading, text)[0]
        assert (draft.field_of_study, draft.minors) == ("Biology", minors)


def test_the_models_degree_stays_only_as_the_resume_writes_it():
    # "Bachelor's" for "Bachelor of Science" passed the word check ("bachelor"
    # and "s" are on most resumes), and the resume printed "Bachelor's"
    from app.schemas.bank import ModelReading
    from app.services.bank_import import model_drafts

    text = "Education\nRiverside State University\nBachelor of Science in Biology  May 2027\n• Led the company's lab\n"
    for degree, kept in [("Bachelor's", None), ("BS", None), ("Bachelor of Science", "Bachelor of Science"),
                         ("bachelor of  science", "bachelor of science")]:
        reading = ModelReading.model_validate({"entries": [
            {"section": "education", "title": "Riverside State University", "degree": degree, "field_of_study": "Biology"},
        ]})
        assert model_drafts(reading, text)[0].degree == kept


def test_both_readings_space_a_bar_and_keep_a_repeated_entry_once():
    # A PDF editor left a resume's whole text in it twice, and every entry
    # was saved twice; "thinkwell (Pulp) |AI Platform" kept its glued bar.
    # A project's subtitle is its Context since 2026-12-01; a role's
    # organization still gets the spaced bar.
    text = (
        "PROJECTS\nThinkpad (Lab) |AI Notes Platform  Apr 2026 – Jul 2026\n• Built the editor\n"
    )
    entries, _ = read(text + text.removeprefix("PROJECTS\n"))
    assert [(e.title, e.organization) for e in entries] == [("Thinkpad (Lab)", "AI Notes Platform")]
    from app.services.bank_import import tidy_drafts

    assert tidy_drafts([_draft("experience", "Engineer", "thinkwell (Pulp) |AI Platform")])[0].organization == (
        "thinkwell (Pulp) | AI Platform"
    )


def test_the_import_keeps_a_major_gpa_line_and_drops_the_gpa_it_prints():
    # KAN-813: a line of GPAs went whole, so a major's on it was lost
    entries, _ = read("Education\nRiverside State University  May 2027\nB.S. in Biology\n"
                      "• GPA: 3.72/4.00 | Major GPA: 3.95/4.00\n")
    [school] = entries
    assert (float(school.gpa), school.bullets) == (3.72, ["Major GPA: 3.95/4.00"])


def test_the_models_expected_stays_only_on_a_school_or_where_the_resume_writes_it():
    # KAN-813: "Expected Aug 2025" printed on a finished internship
    from app.models.dto import entry_end_kind
    from app.schemas.bank import ModelReading
    from app.services.bank_import import model_drafts

    text = ("Experience\nAcme Analytics  May 2025 – Aug 2025\nData Analyst Intern\n• Cleaned survey rows\n"
            "Projects\nMaze Robot  Sep 2026 – Expected Dec 2026\n• Built a planner\n")
    reading = ModelReading.model_validate({"entries": [
        {"section": "experience", "title": "Data Analyst Intern", "organization": "Acme Analytics",
         "start_month": "2025-05", "end_month": "2025-08", "end_kind": "expected"},
        {"section": "projects", "title": "Maze Robot", "start_month": "2026-09", "end_month": "2026-12",
         "end_kind": "expected"},
    ]})
    job, project = model_drafts(reading, text)
    assert (job.end_kind, project.end_kind) == (entry_end_kind.month, entry_end_kind.expected)


def test_the_models_degree_honors_go_after_the_major():
    from app.schemas.bank import ModelReading
    from app.services.bank_import import model_drafts

    text = "Education\nRiverside State University  May 2027\nB.S. in Biology, magna cum laude\n"
    reading = ModelReading.model_validate({"entries": [
        {"section": "education", "title": "Riverside State University", "degree": "B.S.",
         "field_of_study": "Biology", "honors": "magna cum laude"},
    ]})
    [school] = model_drafts(reading, text)
    assert (school.field_of_study, school.honors) == ("Biology, magna cum laude", None)


def test_the_models_major_gpa_is_no_gpa_and_stays_a_line():
    from app.schemas.bank import ModelReading
    from app.services.bank_import import model_drafts

    text = ("Education\nRiverside State University  May 2027\nB.S. in Biology\n"
            "• Major GPA: 3.95/4.00\n• Cumulative GPA: 3.72/4.00\n")
    reading = ModelReading.model_validate({"entries": [
        {"section": "education", "title": "Riverside State University", "degree": "B.S.", "field_of_study": "Biology",
         "gpa": 3.95, "gpa_scale": 4.0, "bullets": ["Major GPA: 3.95/4.00", "Cumulative GPA: 3.72/4.00"]},
    ]})
    [school] = model_drafts(reading, text)
    assert school.gpa is None and school.bullets == ["Major GPA: 3.95/4.00"]


def test_a_year_alone_is_marked_in_both_readings():
    # KAN-808: the year alone was January of it, and every resume printed "Jan."
    from app.schemas.bank import ModelReading
    from app.services.bank_import import model_drafts

    entries, _ = read("EDUCATION\nHillcrest State University  2019 – 2023\nB.S. in Biology\n")
    assert entries[0].year_only == ["start_month", "end_month"]
    reading = ModelReading.model_validate({"entries": [
        {"section": "awards", "title": "Dean's List", "award_date": "2024"},
    ]})
    assert model_drafts(reading)[0].year_only == ["award_date"]


# --- a project's tools (KAN-738) -------------------------------------------------
#
# A project keeps the stack the resume names for it, in the resume's spelling
# and order, and the tools still become skills.

TOOLS_TEXT = """\
Projects
workitjobs.ai | AI Job Search Platform  Sep 2026 - Present
Next.js, TypeScript, Tailwind CSS, Framer Motion, FastAPI, PostgreSQL
•Lead design and front-end on a 5-person team
Maze Robot (C++, Python, ROS)  Jan 2025 - May 2025
•Built a maze robot that solves a 16x16 maze
Experience
Acme Corp  Jun 2025 - Aug 2025
Software Engineer Intern
•Built Go services for billing
"""
STACK = ["Next.js", "TypeScript", "Tailwind CSS", "Framer Motion", "FastAPI", "PostgreSQL"]


def _project(reading_or_entries, title: str):
    entries = reading_or_entries["entries"] if isinstance(reading_or_entries, dict) \
        else getattr(reading_or_entries, "entries", reading_or_entries)
    return next(e for e in entries if (e["title"] if isinstance(e, dict) else e.title) == title)


def test_the_parser_reads_a_projects_tools_onto_the_project():
    entries, skills = read(TOOLS_TEXT)
    site, robot = (_project(entries, t) for t in ("workitjobs.ai", "Maze Robot"))
    assert site.tools == STACK
    assert site.bullets == ["Lead design and front-end on a 5-person team"]
    assert robot.tools == ["C++", "Python", "ROS"]
    # Still skills too, each once
    assert {name for name, _ in skills} >= {*STACK, "C++", "Python", "ROS"}


async def test_an_upload_saves_each_projects_tools_and_their_skills(student, upload):
    client, applicant_id, bank = student
    assert (await upload(client, applicant_id, TOOLS_TEXT)).status_code == 200

    saved = (await client.get(bank)).json()
    assert _project(saved, "workitjobs.ai")["tools"] == STACK
    assert _project(saved, "Maze Robot")["tools"] == ["C++", "Python", "ROS"]
    assert all(e["tools"] == [] for e in saved["entries"] if e["section"] != "projects")
    assert {s["name"] for s in saved["skills"]} >= {*STACK, "C++", "Python", "ROS"}


async def test_a_previews_tools_are_what_its_confirm_saves(student, upload):
    client, applicant_id, bank = student
    preview = (await upload(client, applicant_id, TOOLS_TEXT, preview=True)).json()
    assert _project(preview, "Maze Robot")["tools"] == ["C++", "Python", "ROS"]

    # The student took ROS out in the preview
    _project(preview, "Maze Robot")["tools"] = ["C++", "Python"]
    res = await upload(client, applicant_id, TOOLS_TEXT, replace_matching=True, reading=_confirming(preview))
    assert res.status_code == 200
    assert _project((await client.get(bank)).json(), "Maze Robot")["tools"] == ["C++", "Python"]


async def test_a_confirmed_reading_with_tools_on_a_job_is_refused(student, upload):
    client, applicant_id, _ = student
    preview = (await upload(client, applicant_id, TOOLS_TEXT, preview=True)).json()
    job = next(e for e in preview["entries"] if e["section"] == "experience")
    job["tools"] = ["Go"]
    res = await upload(client, applicant_id, TOOLS_TEXT, replace_matching=True, reading=_confirming(preview))
    assert res.status_code == 422


async def _read_tools(reply: dict):
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    return await read_resume(TOOLS_TEXT, ScriptedLLM(_reading(reply)), Identity())


def _tools_reply(site_tools: list[str], robot_bullets: list[str], job_tools: list[str]) -> dict:
    return {
        "entries": [
            {"section": "projects", "title": "workitjobs.ai", "start_month": "2026-09",
             "end_kind": "present", "tools": site_tools,
             "bullets": ["Lead design and front-end on a 5-person team"]},
            {"section": "projects", "title": "Maze Robot", "start_month": "2025-01", "end_month": "2025-05",
             "end_kind": "month", "bullets": robot_bullets},
            {"section": "experience", "title": "Software Engineer Intern", "organization": "Acme Corp",
             "start_month": "2025-06", "end_month": "2025-08", "end_kind": "month", "tools": job_tools,
             "bullets": ["Built Go services for billing"]},
        ],
        "skills": [],
    }


async def test_the_models_tools_are_checked_against_the_text():
    # Kubernetes is nowhere on the resume, so it goes like any field the
    # text does not back; the rest stay, in the resume's order
    reply = _tools_reply(["Next.js", "TypeScript", "Kubernetes"], ["Built a maze robot that solves a 16x16 maze"], [])
    reading = await _read_tools(reply)
    assert reading.read_by == "model"
    assert _project(reading, "workitjobs.ai").tools == ["Next.js", "TypeScript"]
    assert "Kubernetes" not in {name for name, _ in reading.skills}


async def test_a_stack_line_the_model_copied_as_a_bullet_becomes_the_projects_tools():
    reply = _tools_reply(STACK, ["C++, Python, ROS", "Built a maze robot that solves a 16x16 maze"], [])
    reading = await _read_tools(reply)
    robot = _project(reading, "Maze Robot")
    assert robot.tools == ["C++", "Python", "ROS"]
    assert robot.bullets == ["Built a maze robot that solves a 16x16 maze"]
    assert {name for name, _ in reading.skills} >= {*STACK, "C++", "Python", "ROS"}


async def test_the_parser_gives_a_project_the_tools_the_model_left_out():
    reply = _tools_reply([], ["Built a maze robot that solves a 16x16 maze"], [])
    reading = await _read_tools(reply)
    assert _project(reading, "workitjobs.ai").tools == STACK
    assert _project(reading, "Maze Robot").tools == ["C++", "Python", "ROS"]


async def test_tools_the_model_gave_a_job_become_skills_and_keep_the_job():
    # Only a project holds tools; a job's would fail the entry schema, and
    # the job with them
    reply = _tools_reply(STACK, ["Built a maze robot that solves a 16x16 maze"], ["Go", "Rust"])
    reading = await _read_tools(reply)
    job = next(e for e in reading.entries if e.section == "experience")
    assert (job.title, job.tools) == ("Software Engineer Intern", [])
    names = {name for name, _ in reading.skills}
    assert "Go" in names and "Rust" not in names  # Rust is not on the resume


# --- a project named by its address (KAN-892) ----------------------------------

# The layout the 2026-11-16 review read: a project titled by its site, which
# both readers kept in the title, saving no link
SITE_TEXT = """\
Projects
budgetbuddy.app | Personal Finance Tracker  September 2025 - Present
Next.js, TypeScript, Supabase (PostgreSQL)
• Lead a 3-person team building a budgeting app with 200 weekly users.
Signal Lab Website | Research Group Site  2024
React, Tailwind CSS
• Rebuilt the lab's site, cutting page load time from 4 s to 1 s.
Experience
Lakeside Labs  June 2025 - August 2026
Software Engineer
• Built a payments dashboard used by 40 support agents.
"""
SITE_TITLE = "budgetbuddy.app | Personal Finance Tracker"
# Both readings end in `_split_fields`: the address alone is the title, which
# carries the link, and the phrase after the bar is its Context, so the PDF
# prints the line as written
SITE_NAME = "budgetbuddy.app"
SITE_LINKED = (SITE_NAME, "Personal Finance Tracker", "https://budgetbuddy.app", True)
SITE_REPLY = {
    "entries": [
        {"section": "projects", "title": SITE_TITLE, "start_month": "2025-09", "end_kind": "present",
         "tools": ["Next.js", "TypeScript", "Supabase (PostgreSQL)"],
         "bullets": ["Lead a 3-person team building a budgeting app with 200 weekly users."]},
        {"section": "projects", "title": "Signal Lab Website | Research Group Site",
         "tools": ["React", "Tailwind CSS"],
         "bullets": ["Rebuilt the lab's site, cutting page load time from 4 s to 1 s."]},
        {"section": "experience", "title": "Software Engineer", "organization": "Lakeside Labs",
         "start_month": "2025-06", "end_month": "2026-08", "end_kind": "month",
         "bullets": ["Built a payments dashboard used by 40 support agents."]},
    ],
    "skills": [],
}


def _site_link(entry) -> tuple:
    get = (lambda k: entry[k]) if isinstance(entry, dict) else (lambda k: getattr(entry, k))
    return get("title"), get("organization"), get("link"), get("link_on_title")


def test_the_parser_puts_a_projects_own_address_on_its_title():
    entries, _ = read(SITE_TEXT)
    assert _site_link(_project(entries, SITE_NAME)) == SITE_LINKED
    lab = next(e for e in entries if e.title.startswith("Signal Lab Website"))
    assert (lab.link, lab.link_on_title) == (None, False)


async def test_the_model_reading_puts_a_projects_own_address_on_its_title():
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    reading = await read_resume(SITE_TEXT, ScriptedLLM(_reading(SITE_REPLY)), Identity())
    assert reading.read_by == "model"
    assert _site_link(_project(reading, SITE_NAME)) == SITE_LINKED
    lab = _project(reading, "Signal Lab Website")
    assert (lab.link, lab.link_on_title) == (None, False)


def test_only_a_project_whose_title_starts_with_a_site_takes_it_as_its_link():
    from app.schemas.bank import DraftEntry
    from app.services.bank_import import with_title_link

    def drafted(title: str, section: str = "projects", link: str | None = None) -> tuple:
        draft = with_title_link(DraftEntry(section=section, title=title, link=link))
        return draft.link, draft.link_on_title

    assert drafted("budgetbuddy.app") == ("https://budgetbuddy.app", True)
    assert drafted("github.com/jrivera/budget | Budget Buddy") == ("https://github.com/jrivera/budget", True)
    assert drafted("https://budgetbuddy.app: Tracker") == ("https://budgetbuddy.app", True)
    assert drafted("signallab.dev (Signal Lab) | Research Site") == ("https://signallab.dev", True)
    # The project's own link names the same site: kept, and on the title
    assert drafted(SITE_TITLE, link="https://www.budgetbuddy.app/") == ("https://www.budgetbuddy.app/", True)
    # Another link stays after the bar, the title as written
    assert drafted(SITE_TITLE, link="https://github.com/jrivera/budget") == ("https://github.com/jrivera/budget", False)
    # A tool's name, words after the address, a site later on, another section
    for title in ("Socket.io | Chat App", "Socket.io Chat App", "ASP.NET Dashboard", "Node.js | REST API",
                  "Budget Buddy | budgetbuddy.app", "main.py | Script"):
        assert drafted(title) == (None, False), title
    assert drafted(SITE_TITLE, section="experience") == (None, False)


@pytest.mark.parametrize("reader", ["parser", "model"])
async def test_an_upload_saves_a_projects_own_address_as_its_link_on_its_title(student, upload, use_model, reader):
    client, applicant_id, bank = student
    if reader == "model":
        use_model(_reading(SITE_REPLY))  # else the model is down, as in every test
    assert (await upload(client, applicant_id, SITE_TEXT)).json()["bank"]["read_by"] == reader
    saved = (await client.get(bank)).json()
    assert _site_link(_project(saved, SITE_NAME)) == SITE_LINKED
    assert all(not e["link_on_title"] for e in saved["entries"] if e["title"] != SITE_NAME)


async def test_a_previews_link_on_title_is_what_its_confirm_saves(student, upload):
    client, applicant_id, bank = student
    preview = (await upload(client, applicant_id, SITE_TEXT, preview=True)).json()
    assert _site_link(_project(preview, SITE_NAME)) == SITE_LINKED

    # The student took the link off the title in the preview
    _project(preview, SITE_NAME)["link_on_title"] = False
    res = await upload(client, applicant_id, SITE_TEXT, replace_matching=True, reading=_confirming(preview))
    assert res.status_code == 200
    assert _site_link(_project((await client.get(bank)).json(), SITE_NAME)) == (*SITE_LINKED[:3], False)


def test_real_resumes_keep_each_projects_stack_on_the_project():
    # The stack after a "|" and the stack on its own line under the name
    # (2026-11-09), both in the resume's spelling and order
    entries, _ = read(_fixture_text("word_pipe_layout.txt"))
    assert _project(entries, "WorkIt").tools == [
        "Next.js", "Python", "FastAPI", "Supabase", "SQLAlchemy", "Alembic"]
    entries, _ = read(_fixture_text("google_docs_single_column.txt"))
    assert _project(entries, "pulp101.com (Pulp)").tools == [
        "Next.js", "TypeScript", "Tailwind CSS", "Framer Motion"]


# --- a year alone and certificates under Skills (KAN-890) -------------------------
#
# The layout five live AI readings got wrong (2026-11-16), with made-up data.
# The replies below replay what the model sent: the "2024" project's dates
# as ("2024", None, "month") in 2 of 5 readings, which the entry check
# dropped, and the certificates as certifications in 4 of 5.

LISTED_TEXT = """\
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
CERTIFICATES = [("AWS Certified Cloud Practitioner", None), ("Google UX Design Certificate", None)]


def _listed_reply(signal: tuple, *, certificates: bool = True, budget: tuple = ("2025-09", None, "present")) -> dict:
    """The model's reading of LISTED_TEXT, with the "2024" project's
    (start, end, end_kind) as given, and the certificates as entries or,
    as in the one reading that missed them, as skills."""
    def dated(start, end, kind):
        return {"start_month": start, "end_month": end, "end_kind": kind}

    entries = [
        {"section": "education", "title": "Riverside State University", "location": "Riverside, CA",
         "degree": "B.S.", "field_of_study": "Computer Science", **dated(None, "2027-05", "expected")},
        {"section": "experience", "title": "Software Engineer", "organization": "Lakeside Labs",
         **dated("2025-06", "2026-08", "month"),
         "bullets": ["Built a payments dashboard used by 40 support agents, cutting refund handling time by half."]},
        {"section": "projects", "title": "budgetbuddy.app | Personal Finance Tracker", **dated(*budget),
         "tools": ["Next.js", "TypeScript"],
         "bullets": ["Lead a 3-person team building a budgeting app with 200 weekly users."]},
        {"section": "projects", "title": "Signal Lab Website | Research Group Site", **dated(*signal),
         "tools": ["React", "Tailwind CSS"],
         "bullets": ["Rebuilt the lab's site, cutting page load time from 4 s to 1 s."]},
    ]
    skills = [{"name": "TypeScript", "group": "Engineering"}, {"name": "Figma", "group": "Tools"}]
    if certificates:
        entries += [{"section": "certifications", "title": name} for name, _ in CERTIFICATES]
    else:
        skills += [{"name": name, "group": "Certificates"} for name, _ in CERTIFICATES]
    return {"entries": entries, "skills": skills}


async def _read_listed(reply: dict):
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    reading = await read_resume(LISTED_TEXT, ScriptedLLM(_reading(reply)), Identity())
    assert reading.read_by == "model"
    return reading


def _printed_dates(entry) -> str:
    from app.services.resume_render.fields import dates
    from app.services.resume_view import ViewEntry

    return dates(ViewEntry(uuid.uuid4(), entry.section.value, entry.title, start_month=entry.start_month,
                           end_month=entry.end_month, end_kind=entry.end_kind and entry.end_kind.value,
                           year_only=tuple(entry.year_only)))


def test_the_models_one_date_sent_as_a_start_is_the_end():
    # The model alone, the parser's reading not yet merged: before KAN-890
    # the entry check dropped every date of ("2024", None, "month")
    from app.schemas.bank import ModelReading
    from app.services.bank_import import model_drafts, with_own_wording

    entries, _ = read(LISTED_TEXT)
    reading = ModelReading.model_validate({"entries": [
        {"section": "projects", "title": "Signal Lab Website | Research Group Site", "start_month": "2024",
         "end_month": None, "end_kind": "month",
         "bullets": ["Rebuilt the lab's site, cutting page load time from 4 s to 1 s."]},
        # a school's graduation sent the same way
        {"section": "education", "title": "Riverside State University", "start_month": "2027-05",
         "end_kind": "expected"},
    ]})
    signal, school = model_drafts(with_own_wording(reading, entries), LISTED_TEXT)
    assert (signal.start_month, signal.end_month.isoformat(), signal.end_kind.value, signal.year_only) == (
        None, "2024-01-01", "month", ["end_month"])
    assert (school.start_month, school.end_month.isoformat(), school.end_kind.value) == (
        None, "2027-05-01", "expected")


@pytest.mark.parametrize("signal", [("2024", None, "month"), ("2024", "2024", "month"), ("2024", None, None)])
async def test_a_project_dated_by_a_year_alone_keeps_it_in_every_shape_the_model_sent(signal):
    reading = await _read_listed(_listed_reply(signal))
    [project] = [e for e in reading.entries if e.title.startswith("Signal Lab")]
    assert (project.title, project.organization) == ("Signal Lab Website", "Research Group Site")
    dated = [f for f in ("start_month", "end_month") if getattr(project, f)]
    assert dated and {getattr(project, f).year for f in dated} == {2024}
    # marked as a year alone, so it prints "2024" once, never "Jan. 2024"
    assert project.year_only == dated
    assert _printed_dates(project) == "2024"


async def test_the_parsers_span_wins_when_the_models_one_date_is_where_it_starts():
    # The start of "September 2025 - Present" sent as one date: read as the
    # end, the project would print "Sept. 2025", as if it had ended there
    reading = await _read_listed(_listed_reply(("2024", None, "month"), budget=("2025-09", None, "month")))
    budget = next(e for e in reading.entries if e.title.startswith("budgetbuddy"))
    assert (budget.start_month.isoformat(), budget.end_month, budget.end_kind.value) == ("2025-09-01", None, "present")


@pytest.mark.parametrize("certificates", [True, False])
async def test_certificates_listed_under_skills_are_saved_once_whether_the_model_read_them_or_not(certificates):
    reading = await _read_listed(_listed_reply(("2024", None, "month"), certificates=certificates))
    assert [(e.title, e.issuer) for e in reading.entries if e.section.value == "certifications"] == CERTIFICATES
    # never as skills
    assert not {name for name, _ in CERTIFICATES} & {name for name, _ in reading.skills}


async def test_an_upload_saves_the_years_project_and_the_listed_certificates(student, upload, use_model):
    # The two misses together, as an upload saves them: the model's
    # ("2024", None, "month") and no certificates
    client, applicant_id, bank = student
    use_model(_reading(_listed_reply(("2024", None, "month"), certificates=False)))

    res = await upload(client, applicant_id, LISTED_TEXT)
    assert res.status_code == 200 and res.json()["bank"]["read_by"] == "model"
    saved = (await client.get(bank)).json()["entries"]
    signal = next(e for e in saved if e["title"] == "Signal Lab Website")
    assert (signal["start_month"], signal["end_month"], signal["end_kind"], signal["year_only"]) == (
        None, "2024-01", "month", ["end_month"])
    # undated entries tie in the bank's order, and the tie goes by random id
    assert sorted((e["title"], e["issuer"]) for e in saved if e["section"] == "certifications") == CERTIFICATES


async def test_a_one_word_certificate_the_model_read_is_kept_once():
    # "CPR" shares one word with the model's "CPR", too few for a twin, but
    # the two are one entry word for word, and the reading keeps it once
    from workit_scout.identity import Identity

    from app.services.bank_import import read_resume

    text = "SKILLS\nCertifications: CPR, PMP\nPROJECTS\nRobot Arm  Jan 2025 - May 2025\n• Built a pick-and-place arm\n"
    reply = {"entries": [
        {"section": "projects", "title": "Robot Arm", "start_month": "2025-01", "end_month": "2025-05",
         "end_kind": "month", "bullets": ["Built a pick-and-place arm"]},
        {"section": "certifications", "title": "CPR"}, {"section": "certifications", "title": "PMP"},
    ]}
    reading = await read_resume(text, ScriptedLLM(_reading(reply)), Identity())
    assert [e.title for e in reading.entries if e.section.value == "certifications"] == ["CPR", "PMP"]
# --- what a title or organization holds that is another field's (2026-12-01) --


def _draft(section: str, title: str, organization: str | None = None, location: str | None = None):
    from app.schemas.bank import DraftEntry

    return DraftEntry(section=section, title=title, organization=organization, location=location)


def test_a_place_at_the_end_of_a_name_is_the_location():
    from app.services.bank_import import tidy_drafts

    job, school, abroad, campus = tidy_drafts([
        _draft("experience", "Peer Mentor", "Academy for Ideation & Entrepreneurship, College Park, MD"),
        _draft("education", "University of Barcelona, Spain"),
        _draft("education", "Study Abroad, Valencia, Spain"),
        _draft("education", "University of Maryland, College Park"),
    ])
    assert (job.organization, job.location) == ("Academy for Ideation & Entrepreneurship", "College Park, MD")
    assert (school.title, school.location) == ("University of Barcelona", "Spain")
    assert (abroad.title, abroad.location) == ("Study Abroad", "Valencia, Spain")
    # No state: the school's own name
    assert (campus.title, campus.location) == ("University of Maryland, College Park", None)


def test_a_role_and_its_group_on_one_title_split_at_the_comma():
    from app.services.bank_import import tidy_drafts

    first, last, many, group, named = tidy_drafts([
        _draft("leadership", "Member, SIUE Accounting Club"),
        _draft("leadership", "Beta Alpha Psi, Member"),
        _draft("experience", "Counselor (Pre-doctoral Practicum), Disability Support Services, Seton Hall University"),
        _draft("leadership", "American Society of Civil Engineers, SIUE Student Chapter"),
        _draft("experience", "Software Engineer, Backend", "Google"),
    ])
    assert (first.title, first.organization) == ("Member", "SIUE Accounting Club")
    assert (last.title, last.organization) == ("Member", "Beta Alpha Psi")
    assert (many.title, many.organization) == (
        "Counselor (Pre-doctoral Practicum)", "Disability Support Services, Seton Hall University"
    )
    # No side ends in a role's word, and an organization already there wins
    assert (group.title, group.organization) == ("American Society of Civil Engineers, SIUE Student Chapter", None)
    assert (named.title, named.organization) == ("Software Engineer, Backend", "Google")


def test_a_projects_subtitle_is_its_context_and_a_titles_full_stop_goes():
    from app.services.bank_import import tidy_drafts

    project, pastor = tidy_drafts([
        _draft("projects", "workitjobs.ai |AI Job Search Platform"),
        _draft("leadership", "Construction laborer volunteer, Habitat for Humanity."),
    ])
    assert (project.title, project.organization) == ("workitjobs.ai", "AI Job Search Platform")
    assert (pastor.title, pastor.organization) == ("Construction laborer volunteer", "Habitat for Humanity")


# --- spoken languages are a Languages section, never skills (2026-12-01) ------


def test_a_languages_line_is_a_languages_section_one_language_a_line():
    from app.services.bank_import import languages_entry

    text = "SKILLS\nTechnical: Python, R\nLanguages- English (Native), Spanish (Basic), American Sign Language  (Basic)\n"
    entry = languages_entry(text)
    assert (entry.section.value, entry.section_name) == ("custom", "Languages")
    assert entry.bullets == ["English (Native)", "Spanish (Basic)", "American Sign Language (Basic)"]


def test_a_sentence_about_languages_stays_whole():
    from app.services.bank_import import languages_entry

    for line in (
        "x  Bilingual in Spanish, conversational in French and Italian",
        "Language: Fluently speak, read, and write Tagalog and Ilocano",
        "French: Advanced - reading, writing, speaking, and listening",
    ):
        expected = line.removeprefix("x  ").removeprefix("Language: ")
        assert languages_entry(f"SKILLS\n{line}\n").bullets == [expected]


def test_a_languages_heading_keeps_its_name_and_reads_through_a_blank_line():
    from app.services.bank_import import languages_entry

    entry = languages_entry("LANGUAGE PROFICIENCIES\n\nNorwegian (native)  Chinese (basic)\nEXPERIENCE\nAcme\n")
    assert (entry.section_name, entry.bullets) == ("Language Proficiencies", ["Norwegian (native)", "Chinese (basic)"])


def test_programming_languages_and_a_jobs_bullet_are_no_languages_section():
    from app.services.bank_import import languages_entry

    assert languages_entry("SKILLS\nLanguages: Python, SQL\n") is None
    assert languages_entry("EXPERIENCE\nNurse  Jan 2020 - May 2021\n• Fluent in Spanish when helping patients\n") is None
    # A mixed list keeps its spoken ones
    assert languages_entry("SKILLS\nLanguages: Python, Java, Spanish\n").bullets == ["Spanish"]


def test_a_reading_saves_no_spoken_language_as_a_skill():
    from app.services.bank_import import read

    entries, skills = read(
        "EXPERIENCE\nAcme  Jan 2024 - May 2024\nIntern\n• Built a tool\n"
        "SKILLS\nTechnical: Python, Excel\nLanguages: English (fluent), Bengali (fluent)\n"
    )
    assert {name for name, _ in skills} >= {"Python", "Excel"}
    assert not {"English", "Bengali", "English (fluent)"} & {name for name, _ in skills}
    languages = [e for e in entries if e.section_name == "Languages"]
    assert [e.bullets for e in languages] == [["English (fluent)", "Bengali (fluent)"]]


def test_a_parser_entry_the_models_reading_already_holds_is_not_added_again():
    from app.schemas.bank import DraftEntry
    from app.services.bank_import import with_parsers_reading

    school = DraftEntry(section="education", title="Riverside State University", degree="Bachelor of Arts",
                        field_of_study="Economics")
    club = DraftEntry(section="leadership", title="President", organization="Drexel Animation Club")
    merged = with_parsers_reading([school, club], [
        # The degree line the parser read as a second school, and the club
        # role it read as an award: both already in the model's entries
        DraftEntry(section="education", title="Bachelor of Arts in Economics May 2026"),
        DraftEntry(section="awards", title="President of Drexel Animation Club"),
        # An entry the model left out has words of its own
        DraftEntry(section="awards", title="Dean's List", organization="Riverside State University"),
    ])
    assert [d.title for d in merged] == ["Riverside State University", "President", "Dean's List"]


def test_a_role_still_going_keeps_present_when_its_start_year_is_hidden():
    # Career-center samples print "May 20XX – Present": the model writes the
    # start as "20xx-05", no date, or guesses a year the resume lacks
    from app.schemas.bank import ModelReading
    from app.services.bank_import import model_drafts

    text = (
        "EXPERIENCE\nStudent Lab Research Assistant  June 20xx – Present\n• Ran assays\n"
        "Accounting Clerk  December  2023-Pr esent\n• Filed invoices\n"
        "Intern-Fifth Grade, Country Day School  Spring 20xx\n• Taught math\n"
    )
    reading = ModelReading.model_validate({"entries": [
        {"section": "experience", "title": "Student Lab Research Assistant", "start_month": "20xx-06",
         "end_kind": "present"},
        {"section": "experience", "title": "Accounting Clerk", "start_month": "2019-12", "end_kind": "present"},
        # The model wrote "Present" where the resume does not
        {"section": "experience", "title": "Intern-Fifth Grade", "start_month": "20xx-01", "end_kind": "present"},
    ]})
    lab, clerk, intern = model_drafts(reading, text)
    assert (lab.start_month, lab.end_kind.value) == (None, "present")
    assert (clerk.start_month, clerk.end_kind.value) == (None, "present")
    assert intern.end_kind is None


def test_a_field_the_seam_put_the_name_in_takes_the_resumes_own_words():
    # The seam removes every part of the name, even a common word: a
    # student named "Ima Student" got "[name] Teacher" back, and a title
    # holding a placeholder dropped the whole job
    from app.schemas.bank import ModelReading
    from app.services.bank_import import with_text_names

    text = (
        "Student Teacher (Third Grade), Jefferson Elementary School  Fall 2025\n"
        "Seton Hall University  South Orange, NJ\n• Wrote user stories for the user flow\n"
    )
    reading = with_text_names(ModelReading.model_validate({"entries": [
        {"section": "experience", "title": "[name] Teacher (Third Grade)", "organization": "Jefferson Elementary School",
         "bullets": ["Wrote [name] stories for the [name] flow"]},
        {"section": "education", "title": "Seton [name] University"},
        # Only the name: never put back
        {"section": "awards", "title": "[name]"},
    ]}), text)
    job, school, award = reading.entries
    assert (job.title, job.bullets) == ("Student Teacher (Third Grade)", ["Wrote user stories for the user flow"])
    assert school.title == "Seton Hall University"
    assert award.title == "[name]"


def test_a_role_splits_from_a_group_that_repeats_its_organization():
    from app.services.bank_import import tidy_drafts

    club, job = tidy_drafts([
        _draft("leadership", "Member , SIUE Accounting Club", "SIUE"),
        _draft("experience", "Software Engineer, Backend", "Google"),
    ])
    assert (club.title, club.organization) == ("Member", "SIUE Accounting Club")
    assert (job.title, job.organization) == ("Software Engineer, Backend", "Google")


def test_a_degree_that_repeats_the_major_loses_the_repeat():
    from app.schemas.bank import DraftEntry
    from app.services.bank_import import tidy_drafts

    school = DraftEntry(section="education", title="SIUE", degree="Bachelor of Science in Accountancy",
                        field_of_study="Accountancy")
    assert tidy_drafts([school])[0].degree == "Bachelor of Science"


# --- the model reads the extra sections too (2026-12-01) -----------------------


def test_a_section_the_bank_has_no_place_for_is_read_by_the_model_once():
    from app.schemas.bank import ModelReading
    from app.services.bank_import import model_drafts, read, with_parsers_reading

    text = (
        "OBJECTIVE\nSeeking a summer internship in accounting.\n"
        "EXPERIENCE\nAcme  Jan 2024 - May 2024\nIntern\n• Filed invoices\n"
        "INTERESTS\nHiking, chess\nREFERENCES\nAvailable upon request\n"
    )
    reading = ModelReading.model_validate({"entries": [
        {"section": "custom", "title": "OBJECTIVE:", "organization": "stray",
         "bullets": ["Seeking a summer internship in accounting."]},
        {"section": "experience", "title": "Intern", "organization": "Acme", "bullets": ["Filed invoices"]},
        # References is never kept, as the parser never keeps it
        {"section": "custom", "title": "References", "bullets": ["Available upon request"]},
    ]})
    drafts = model_drafts(reading, text)
    objective = drafts[0]
    assert (objective.section.value, objective.section_name, objective.organization) == ("custom", "Objective", None)
    assert "References" not in [d.title for d in drafts]
    parsed, _ = read(text)
    merged = with_parsers_reading(drafts, parsed)
    # The parser's Objective is the model's; its Interests, which the model
    # left out, is added
    assert [d.section_name for d in merged if d.section.value == "custom"] == ["Objective", "Interests"]


def test_an_extra_section_that_names_a_fixed_one_is_dropped_and_its_wrapped_lines_join():
    from app.schemas.bank import ModelReading
    from app.services.bank_import import model_drafts

    text = (
        "SUMMARY\nVeteran offering over 8 years of experience as a technician\nand supervisor, managing teams\n"
        "RELATED COURSEWORK\nManagerial Accounting\nTECHNICAL SKILLS\nExcel\n"
    )
    reading = ModelReading.model_validate({"entries": [
        {"section": "custom", "title": "SUMMARY",
         "bullets": ["Veteran offering over 8 years of experience as a technician", "and supervisor, managing teams"]},
        {"section": "custom", "title": "RELATED COURSEWORK", "bullets": ["Managerial Accounting"]},
        {"section": "custom", "title": "TECHNICAL SKILLS", "bullets": ["Excel"]},
    ]})
    (summary,) = model_drafts(reading, text)
    assert summary.bullets == ["Veteran offering over 8 years of experience as a technician and supervisor, managing teams"]
