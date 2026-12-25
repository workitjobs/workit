"""The one-off fix of project tools in older readings (scripts/fix_project_tools.py,
KAN-1131). The rule needs no database; the run is on the test database.
Made-up rows only."""

import uuid

import pytest
from sqlalchemy import select

from app.models.bank import Bank_Bullet, Bank_Entry, Bank_Skill, Experience_Bank
from app.models.dto import bank_section
from app.models.resume import Resume
from app.scripts.fix_project_tools import fix, fix_project
from app.services.bank import remember_removed

STACK = "Next.js, TypeScript, Tailwind CSS, FastAPI, Supabase (PostgreSQL)"


def test_a_stack_bullet_becomes_the_projects_tools_and_its_title_splits():
    change = fix_project("Shelfwise | Book Swap App", None, [], [STACK, "Built a swap feed for 300 students."])
    assert change is not None
    assert (change.title, change.organization) == ("Shelfwise", "Book Swap App")
    assert change.tools == ["Next.js", "TypeScript", "Tailwind CSS", "FastAPI", "Supabase (PostgreSQL)"]
    assert change.stack_bullets == 1
    again = fix_project(change.title, change.organization, change.tools, ["Built a swap feed for 300 students."])
    assert again is None


def test_title_tools_and_every_leading_stack_line_are_kept():
    change = fix_project("Line Robot | C++, Python, Go", None, [], [
        "Tech Stack: ROS, OpenCV, Linux", "React, Node.js, MongoDB", "Won first place, beating 12 teams."])
    assert change is not None
    assert change.title == "Line Robot" and change.organization is None
    assert change.tools == ["C++", "Python", "Go", "ROS", "OpenCV", "Linux", "React", "Node.js", "MongoDB"]
    assert change.stack_bullets == 2


def test_a_subtitle_before_the_stack_lines_semicolon_is_the_context():
    line = "Full-Stack Hiring Platform; Next.js, Python, FastAPI, Supabase"
    change = fix_project("Hirely", None, [], [line, "Built a job feed."])
    assert change is not None
    assert (change.title, change.organization) == ("Hirely", "Full-Stack Hiring Platform")
    assert change.tools == ["Next.js", "Python", "FastAPI", "Supabase"]
    assert change.stack_bullets == 1
    # With a Context already, the phrase has no place: the bullet stays whole
    assert fix_project("Hirely", "Side Project", [], [line, "Built a job feed."]) is None


@pytest.mark.parametrize("bullet", [
    "Mentored 3 interns, ran standups, wrote docs",  # the tools-line shape, but no tools
    "Figma, user interviews, usability testing",  # under half are skills: kept to be safe
    "Built it with React, Node.js and MongoDB.",
])
def test_a_bullet_that_is_not_a_stack_line_stays(bullet):
    assert fix_project("Planner", "Course Project", [], [bullet, "Shipped it."]) is None


def test_the_projects_own_link_after_the_bar_is_no_context():
    title, link = "Gitlytics | github.com/jd/gitlytics", "https://www.github.com/jd/gitlytics/"
    change = fix_project(title, None, ["React"], ["Built it."], link)
    assert change is not None
    assert (change.title, change.organization, change.tools) == ("Gitlytics", None, ["React"])
    assert fix_project(change.title, change.organization, change.tools, ["Built it."], link) is None
    # Another address is the project's words, and so is a phrase beside a link
    other = fix_project(title, None, ["React"], ["Built it."], "https://gitlytics.dev")
    assert other is not None and other.organization == "github.com/jd/gitlytics"
    phrase = fix_project("Gitlytics | Repo Stats", None, ["React"], ["Built it."], link)
    assert phrase is not None and phrase.organization == "Repo Stats"


def test_tools_already_set_keep_the_bullets_and_a_context_keeps_the_title():
    assert fix_project("Planner", "Course Project", ["React"], [STACK]) is None
    assert fix_project("Line Robot | Line Club", "Robotics Club", [], ["Won first place."]) is None
    assert fix_project("A | B | C", None, [], ["Won first place."]) is None


@pytest.mark.anyio
async def test_the_fix_moves_stack_bullets_adds_skills_and_runs_once(database):
    from tests.test_built_resumes import _seed_applicant

    async with database() as session:
        student = await _seed_applicant(session)
        upload = uuid.uuid4()
        session.add(Resume(id=upload, applicant_id=student, original_filename="r.pdf", storage_path="local:r.pdf"))
        await session.flush()
        read, typed, tooled, linked = uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        session.add_all([
            Bank_Entry(id=read, applicant_id=student, resume_id=upload, section=bank_section.projects,
                       title="Shelfwise | Book Swap App"),
            # The student's own: left as typed
            Bank_Entry(id=typed, applicant_id=student, section=bank_section.projects, title="Planner | Side App"),
            Bank_Entry(id=tooled, applicant_id=student, resume_id=upload, section=bank_section.projects,
                       title="Quizly", tools=["Vue"]),
            Bank_Entry(id=linked, applicant_id=student, resume_id=upload, section=bank_section.projects,
                       title="Gitlytics | github.com/jd/gitlytics", tools=["Vue"],
                       link="https://github.com/jd/gitlytics"),
        ])
        await session.flush()
        bullets = [(read, STACK), (read, "Built a swap feed for 300 students."), (read, "Cut load time by 40%."),
                   (typed, STACK), (tooled, STACK)]
        for position, (entry, text) in enumerate(bullets):
            session.add(Bank_Bullet(id=uuid.uuid4(), entry_id=entry, position=position, text=text))
        # The upload already has Next.js; the student removed FastAPI once
        session.add(Bank_Skill(id=uuid.uuid4(), applicant_id=student, resume_id=upload, name="next.js"))
        await remember_removed(session, student, ["FastAPI"])
        await session.commit()
        stale_at = await session.scalar(select(Experience_Bank.updated_at).where(
            Experience_Bank.applicant_id == student))

        report = await fix(session, student)
        await session.commit()
        again = await fix(session, student)
        await session.commit()

        entries = {e.id: e for e in await session.scalars(
            select(Bank_Entry).where(Bank_Entry.applicant_id == student))}
        lines = [(b.entry_id, b.position, b.text) for b in await session.scalars(
            select(Bank_Bullet).where(Bank_Bullet.entry_id.in_([read, typed, tooled]))
            .order_by(Bank_Bullet.entry_id, Bank_Bullet.position))]
        skills = {(s.name, s.group, s.resume_id) for s in await session.scalars(
            select(Bank_Skill).where(Bank_Skill.applicant_id == student))}
        updated_at = await session.scalar(select(Experience_Bank.updated_at).where(
            Experience_Bank.applicant_id == student))

    fixed = entries[read]
    assert (fixed.title, fixed.organization) == ("Shelfwise", "Book Swap App")
    assert fixed.tools == ["Next.js", "TypeScript", "Tailwind CSS", "FastAPI", "Supabase (PostgreSQL)"]
    assert [(p, t) for e, p, t in lines if e == read] == [
        (0, "Built a swap feed for 300 students."), (1, "Cut load time by 40%.")]
    assert (entries[typed].title, entries[typed].tools) == ("Planner | Side App", [])
    assert (entries[linked].title, entries[linked].organization) == ("Gitlytics", None)
    assert entries[linked].link == "https://github.com/jd/gitlytics"
    assert (entries[tooled].tools, [t for e, _, t in lines if e == tooled]) == (["Vue"], [STACK])
    assert [t for e, _, t in lines if e == typed] == [STACK]
    assert skills == {("next.js", None, upload), ("TypeScript", None, upload), ("Tailwind CSS", None, upload),
                      ("Supabase (PostgreSQL)", None, upload)}
    assert sorted(report.added) == ["Supabase (PostgreSQL)", "Tailwind CSS", "TypeScript"]
    assert report.applicants == {student}
    assert updated_at > stale_at
    assert not (again.titles or again.tools or again.added or again.applicants)
