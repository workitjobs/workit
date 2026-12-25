"""
Fix the project entries an older resume reading left (KAN-1131), as a fresh
import reads them now (utils/CLAUDE.md, "A project's tools" and "A project
keeps its tools"):

    uv run python -m app.scripts.fix_project_tools                        # dry run: prints, writes nothing
    uv run python -m app.scripts.fix_project_tools --apply                # writes
    uv run python -m app.scripts.fix_project_tools --applicant <id> [--apply]

It writes the database DATABASE_URL names, which on a developer's computer
is the shared one: a person runs it, the dry run first, and Claude never
does (root CLAUDE.md, The database).

Readings before KAN-732 (2026-11-09) saved a project's stack line ("Next.js,
TypeScript, FastAPI") as its first bullet, readings before KAN-738 left the
project's own tools empty, and readings before 2026-12-01 left "Name |
phrase" whole in the title. Import Again would read them right, but it
replaces every entry the upload owns: it deletes the student's edits and
drops those entries from every built resume that shows them
(docs/bank_by_resume.md, Writes). So this fixes the rows in place. For every
project entry read from an upload (`resume_id` set; a project the student
added by hand is left as typed):

- a tool list in the title ("Robot | C++, Python", "Robot (C++, Python)")
  comes off it, and is the project's tools when it has none;
- when its tools are empty, its leading bullets that only list tools
  become its tools, in their order, and the bullets after them are
  numbered from 0 again; a built resume's choice of a removed bullet goes
  with it (the foreign key cascades), so the stack stops printing as a
  bullet there. A stack line passes `is_tools_line` and has at least half
  its items in the skills catalog (`_stack_line`): the shape alone takes
  "Mentored 3 interns, ran standups, wrote docs", and a one-off that
  deletes saved bullets must not;
- a title "Name | phrase" with no organization is the name and its Context,
  or the name alone when the phrase is the project's own link ("Gitlytics |
  github.com/jd/gitlytics", KAN-896), which a resume prints from the link;
- each of those tools the upload's own skills lack becomes an ungrouped
  skill of that upload, if the skills catalog knows it and the student never
  removed it (KAN-369), as an import adds a project's tools;
- every student it changes has the bank embedding marked stale.

Running it again changes nothing. It prints each change, then counts.
"""

import argparse
import asyncio
import sys
import uuid
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_sessionmaker
from app.models.bank import Bank_Bullet, Bank_Entry, Bank_Skill
from app.models.dto import bank_section
from app.services import skill_catalog
from app.services.bank import clear_embedding, removed_skills

# The import's own steps, so a fixed row matches a fresh reading
from app.services.bank_import import (
    _BAR_RE,
    _address_key,
    _clip,
    _tools,
    skill_pairs,
    title_and_tools,
)
from app.utils.resume_parser import is_tools_line, tool_items


@dataclass(frozen=True)
class ProjectFix:
    """What one project entry becomes: its title, organization and tools,
    how many of its first bullets were the stack line, and every tool found
    (in the title or those bullets), which are offered as skills."""

    title: str
    organization: str | None
    tools: list[str]
    stack_bullets: int
    found: list[str]


def _stack_line(text: str) -> bool:
    """A bullet that is the project's stack line: the tools-line shape, and
    at least half its items skills the catalog knows. Real stack lines pass
    ("React, Node.js, MongoDB, Express" 4 of 4, "Unity, C#, Blender, Photon
    PUN 2" 3 of 4); a short-clause sentence does not (0 of 3)."""
    if not is_tools_line(text):
        return False
    items = tool_items(text)
    return 2 * sum(skill_catalog.is_skill(item) for item in items) >= len(items)


def _subtitle_and_stack(text: str) -> tuple[str, str] | None:
    """"Full-Stack Recruiting Platform; Next.js, Python, FastAPI": a phrase,
    a semicolon, then the stack line. The phrase is the project's subtitle,
    which a fresh import makes its Context; read as a tools line whole, it
    became the first tool ("Full-Stack Recruiting Platform; Next.js", the
    first dry run on the shared database, 2026-12-21)."""
    head, sep, rest = text.partition(";")
    head, rest = head.strip(), rest.strip()
    if not sep or not head or "," in head or skill_catalog.is_skill(head) or not _stack_line(rest):
        return None
    return head, rest


def fix_project(
    title: str, organization: str | None, tools: list[str], bullets: list[str], link: str | None = None,
) -> ProjectFix | None:
    """The fix for one project, given its bullets in order, or None when a
    fresh reading would leave it as it is. `bank_import.with_tools_split`
    and `_split_fields` are the import's own versions of these steps.
    Unlike the import, a stack line must also pass the catalog check
    (`_stack_line`), the tools of the title and of every stack line are
    kept, not only the first list's, and a subtitle before the first stack
    line's semicolon is the Context (`_subtitle_and_stack`)."""
    new_title, new_org, new_tools = title, organization, list(tools)
    found: list[str] = []
    name, listed = title_and_tools(title)
    if listed and name:
        new_title, found = name, list(listed)
    # "workitjobs.ai | AI Job Search Platform": the PDF prints a project's
    # organization after its name this way
    spaced = _BAR_RE.sub(" | ", new_title).strip()
    if not new_org and spaced.count(" | ") == 1:
        head, tail = (part.strip() for part in spaced.split(" | "))
        if head and tail:
            # The project's own link after the bar is no Context, as in `_split_fields`
            own_link = bool(link) and _address_key(tail) == _address_key(link)
            new_title, new_org = head, None if own_link else _clip(tail)
    stack = 0
    if not tools:
        while stack < len(bullets):
            line = bullets[stack]
            split = _subtitle_and_stack(line)
            if split:
                # Only the first line, and only into an empty Context: else
                # the phrase has no place, and the bullet stays whole
                if stack or new_org:
                    break
                new_org, line = _clip(split[0]), split[1]
            elif not _stack_line(line):
                break
            found += tool_items(line)
            stack += 1
        new_tools = _tools(found)
    if new_title == title and new_org == organization and new_tools == list(tools) and not stack:
        return None
    return ProjectFix(new_title, new_org, new_tools, stack, found)


@dataclass
class Report:
    titles: list[tuple[str, str, str | None]] = field(default_factory=list)  # (before, after, context)
    tools: list[tuple[str, list[str], int]] = field(default_factory=list)  # (title, tools, stack bullets removed)
    added: list[str] = field(default_factory=list)
    applicants: set[uuid.UUID] = field(default_factory=set)


def _skill_keys(name: str) -> set[str]:
    """What a skill name collides with: the catalog's skill, and its
    lowercase name, which the owner's unique index compares."""
    return {name.casefold()} | ({known.casefold()} if (known := skill_catalog.canonical(name)) else set())


async def fix(session: AsyncSession, applicant_id: uuid.UUID | None = None) -> Report:
    """Fix every project read from an upload (or one student's), in the
    session; the caller commits or rolls back."""
    report = Report()
    entries = select(Bank_Entry).where(
        Bank_Entry.section == bank_section.projects, Bank_Entry.resume_id.is_not(None))
    if applicant_id is not None:
        entries = entries.where(Bank_Entry.applicant_id == applicant_id)
    rows = list(await session.scalars(entries.order_by(Bank_Entry.created_at, Bank_Entry.id)))
    if not rows:
        return report

    bullets: dict[uuid.UUID, list[Bank_Bullet]] = {}
    for bullet in await session.scalars(
        select(Bank_Bullet).where(Bank_Bullet.entry_id.in_([row.id for row in rows]))
        .order_by(Bank_Bullet.entry_id, Bank_Bullet.position, Bank_Bullet.id)
    ):
        bullets.setdefault(bullet.entry_id, []).append(bullet)

    held: dict[tuple[uuid.UUID, uuid.UUID], set[str]] = {}
    removed: dict[uuid.UUID, set[str]] = {}
    for row in rows:
        lines = bullets.get(row.id, [])
        change = fix_project(
            row.title, row.organization, list(row.tools or []), [b.text for b in lines], row.link)
        if change is None:
            continue
        if (change.title, change.organization) != (row.title, row.organization):
            report.titles.append((row.title, change.title, change.organization))
        if change.tools != list(row.tools or []) or change.stack_bullets:
            report.tools.append((change.title, change.tools, change.stack_bullets))
        row.title, row.organization, row.tools = change.title, change.organization, change.tools
        for bullet in lines[: change.stack_bullets]:
            await session.delete(bullet)
        for position, bullet in enumerate(lines[change.stack_bullets :]):
            if bullet.position != position:
                bullet.position = position

        owner = (row.applicant_id, row.resume_id)
        if owner not in held:
            held[owner] = set()
            for name in await session.scalars(select(Bank_Skill.name).where(
                Bank_Skill.applicant_id == row.applicant_id, Bank_Skill.resume_id == row.resume_id,
                Bank_Skill.built_resume_id.is_(None),
            )):
                held[owner] |= _skill_keys(name)
        if row.applicant_id not in removed:
            removed[row.applicant_id] = await removed_skills(session, row.applicant_id)
        for name, _ in skill_pairs([(tool, None) for tool in change.found]):
            keys = _skill_keys(name)
            if keys & held[owner] or skill_catalog.key(name) in removed[row.applicant_id]:
                continue
            held[owner] |= keys
            session.add(Bank_Skill(
                id=uuid.uuid4(), applicant_id=row.applicant_id, resume_id=row.resume_id, name=name, group=None,
            ))
            report.added.append(name)
        report.applicants.add(row.applicant_id)

    for applicant in sorted(report.applicants):
        await clear_embedding(session, applicant)
    await session.flush()
    return report


async def _run(applicant_id: uuid.UUID | None, *, apply: bool) -> Report:
    async with get_sessionmaker()() as session:
        report = await fix(session, applicant_id)
        await (session.commit() if apply else session.rollback())
        return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--applicant", type=uuid.UUID, help="only this applicant (default: every one)")
    parser.add_argument("--apply", action="store_true", help="write the changes (default: dry run, rolled back)")
    args = parser.parse_args(argv)
    host = urlsplit(get_settings().app_url).hostname or "?"
    print(f"Database: {host}")
    report = asyncio.run(_run(args.applicant, apply=args.apply))
    print(f"{'' if args.apply else 'DRY RUN, rolled back: '}{len(report.applicants)} applicant(s), "
          f"{len(report.tools)} project(s) given tools, {len(report.titles)} title(s) split, "
          f"{len(report.added)} skill(s) added")
    for before, after, context in report.titles:
        print(f"  title: {before!r} -> {after!r}, context {context!r}")
    for title, tools, stack in report.tools:
        print(f"  tools: {title!r} -> {tools!r} ({stack} stack bullet(s) removed)")
    for name in report.added:
        print(f"  skill added: {name!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
