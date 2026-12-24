"""
Import (KAN-211, ADR 0003): turn the heuristic parser's reading of an
uploaded resume into entries and skills for the bank. Model parsing (KAN-222)
does the same from the model's reading. No database, no HTTP: the caller
writes the result with `services/bank.py`'s `import_upload` (ADR 0005).
Every upload is read by the model first, the parser behind it
(`read_resume`, KAN-732, ADR 0007).

Drafts keep the resume's words. The only changes are the ones a draft must
pass to be a valid entry: text clipped to the field's length, at most 30
bullets and 40 courses, and dates dropped when the end comes before the start;
and a run of spaces, which PDF extraction leaves after a bold phrase, becomes
one.
"""

import asyncio
import calendar
import datetime
import functools
import logging
import re
import unicodedata
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from pydantic import ValidationError
from workit_scout.identity import PLACEHOLDERS, Identity, placeholders_in
from workit_scout.llm import LLM, Answered, InvalidReply

from app.models.dto import Experience, ParsedResume, bank_section, entry_end_kind
from app.schemas.bank import (
    MAX_MINORS,
    SECTION_FIELDS,
    YEAR_DATES,
    DraftEntry,
    ModelEntry,
    ModelReading,
)
from app.services import skill_catalog
from app.utils.resume_parser import (
    BULLET_RE,
    COUNTRIES,
    DEGREE_HONOR_RE,
    ROLE_KEYWORDS,
    US_STATES,
    TextLink,
    display_heading,
    fix_symbols,
    gpa_matches,
    header_links,
    is_tools_line,
    major_gpas,
    parse_resume,
    section_of,
    split_organization_note,
    split_study,
    split_tools,
    title_address,
    tool_items,
    url_key,
)

_SHORT, _LONG, _NAME = 200, 500, 60
_COURSEWORK_RE = re.compile(r"^(?:Relevant\s+)?(?:Coursework|Courses)\s*:?\s*", re.IGNORECASE)
# A line of GPAs ("GPA: 3.72", "Cumulative GPA: 3.72 | Major GPA: 3.95")
_GPA_LINE_RE = re.compile(r"^(?:(?:cumulative|overall|major|in-major|departmental)\s+)?GPA\b", re.IGNORECASE)
_YEAR_ALONE_RE = re.compile(r"\d{4}")
_LINK_TAIL_RE = re.compile(r"[\s,;:|–—-]*\[link\]\s*$")
# The words a concentration is written with (KAN-891)
_CONCENTRATION_WORD_RE = re.compile(r"\b(?:concentration|specialization|emphasis|track)\b", re.IGNORECASE)
# How a degree is compared with the resume's text: case, spacing and the
# apostrophe's form aside
_DEGREE_FORM_RE = re.compile(r"\s+")
# Not a skill: a name still holding a "|" (a title's tail glued on), a
# qualification ("Computer Science degree", "Bachelor's in ...", "GPA 3.8",
# "3+ years of Java", a citizenship or clearance), or a generic phrase that
# names no product ("AI tools", "communication skills"). A product or a role
# stays: "Scrum Master", "Master Data Management", "Chrome Developer Tools",
# "CI/CD tools", "User Experience".
_NOT_A_SKILL_RE = re.compile(
    r"\||\bdegree\b|\b(?:bachelor|master)(?:'?s)?\s+(?:degree|of|in)\b|\bbachelor(?:'?s)?\b|\bdiploma\b|\bgpa\b"
    r"|\b\d+\+?\s*(?:years?|yrs)\b|\byears?\s+of\b|\bcitizen(?:ship)?\b|\bclearance\b"
    r"|^(?:ai|genai|software|development|productivity|collaboration|communication|soft|interpersonal"
    r"|technical|analytical|leadership|problem[- ]solving)\s+(?:tools|skills)$",
    re.IGNORECASE,
)
logger = logging.getLogger(__name__)


def not_a_skill(name: str) -> bool:
    return bool(_NOT_A_SKILL_RE.search(name.strip()))


def _clip(value: str | None, limit: int = _SHORT) -> str | None:
    # a run of spaces is a PDF gap (after a bold phrase), not the resume's wording
    value = re.sub(r"[ \t]{2,}", " ", (value or "").strip())
    return value[:limit].strip() or None


def _bullets(description: str | None) -> list[str]:
    lines = [_clip(line, _LONG) for line in (description or "").splitlines()]
    return [line for line in lines if line][:30]


def _tools(items: list[str]) -> list[str]:
    """A project's tools as the resume spells them, clipped, each once
    (ignoring case), at most 30. Not checked against the skills catalog:
    the stack line prints what the student wrote (KAN-738)."""
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        tool = _clip(item, _NAME)
        if tool and tool.casefold() not in seen:
            seen.add(tool.casefold())
            out.append(tool)
    return out[:30]


def _minors(items: list[str]) -> list[str]:
    """Each minor clipped and kept once (ignoring case), at most MAX_MINORS.
    An item holding its word ("Minor in Economics", as the model may copy
    it) is read as the name alone."""
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        study = split_study(item)
        for name in (study.minors if study.major is None and study.minors else (item,)):
            name = _clip(name)
            if name and name.casefold() not in seen:
                seen.add(name.casefold())
                out.append(name)
    return out[:MAX_MINORS]


def _concentration(value: str | None, text: str | None) -> str | None:
    """The model's concentration with the resume's word (KAN-891): "HCI"
    from a resume that writes "Specialization in HCI" is "Specialization in
    HCI", and "Concentration: HCI" is "Concentration in HCI", as the parser
    writes it. A subject the resume gives no word for stays as it is; it
    prints as "Concentration in ..." (`resume_render.fields`)."""
    value = _clip(value)
    if not value:
        return None
    if _CONCENTRATION_WORD_RE.search(value):
        return split_study(f"x, {value}").concentration or value[0].upper() + value[1:]
    said = text and re.search(
        rf"\b(concentration|specialization|emphasis|track)\s*(?:in\b|:)\s*{re.escape(value)}", text, re.IGNORECASE)
    return f"{said[1].capitalize()} in {value}" if said else value


# The parser's names for a year-alone date (`dto` "start_date", "end_date",
# an award's "date") as the bank's (KAN-808)
_YEAR_FIELDS = {"start_date": "start_month", "end_date": "end_month", "date": "award_date"}


def _years(year_only: list[str]) -> list[str]:
    return [_YEAR_FIELDS[f] for f in year_only if f in _YEAR_FIELDS]


def _span(start: datetime.date | None, end: datetime.date | None, year_only: list[str] = ()) -> dict:
    """An ongoing role (a start, no end) runs to Present."""
    years = {"year_only": _years(list(year_only))}
    if end is not None:
        return {"start_month": start, "end_month": end, "end_kind": entry_end_kind.month, **years}
    return {"start_month": start, "end_month": None, "end_kind": entry_end_kind.present if start else None, **years}


def _organization(value: str | None) -> dict:
    """An organization as its name and the description in brackets after
    it (`split_organization_note`, KAN-893): "Lakeside Labs (Series A
    Fintech Startup)" went to every form as the company's name."""
    name, note = split_organization_note(_clip(value))
    return {"organization": name, "organization_note": note}


def _role(section: bank_section, role: Experience) -> dict:
    title = _clip(role.title) or _clip(role.company_name)
    organization = _organization(role.company_name) if _clip(role.company_name) != title else {}
    return {
        "section": section,
        "title": title,
        **organization,
        "location": _clip(role.location),
        **_span(role.start_date, role.end_date, role.year_only),
        "bullets": _bullets(role.description),
    }


def _gpa_kept(lines: list[str], kept: list[str] | None = None) -> list[str]:
    """An education entry's lines less its GPA, which prints from the GPA
    field: a line of GPAs keeps only a major's, as written ("Major GPA:
    3.95/4.00"). Until KAN-813 a GPA line went whole, so a major GPA on one
    was lost, and one written "Cumulative GPA: ..." printed twice."""
    out: list[str] = []
    for line in lines:
        if not _GPA_LINE_RE.match(line):
            out.append(line)
            continue
        out += [m for m in major_gpas(line) if m not in out and m not in (kept or [])]
    return out


# "Expected" is a graduation's word. The model also gave it to jobs and
# projects, and "Expected May 2025" printed on a finished internship
# (KAN-813): any other entry keeps it only where the resume writes it
# before that date.
def _says_expected(text: str, month: str) -> bool:
    if not re.fullmatch(r"\d{4}-\d{2}", month):
        return False
    year, number = month[:4], int(month[5:7])
    name = calendar.month_abbr[number]
    return re.search(rf"\b(?:expected|anticipated)\b\W{{0,3}}(?:{name}[a-z]*\.?\s+|0?{number}/)?{year}\b",
                     text, re.IGNORECASE) is not None


# Spaces aside: the PDF's spacing printed "2023-Pr esent"
_PRESENT_RE = re.compile(r"present|current|ongoing", re.IGNORECASE)
_NOW_RE = re.compile(r"\bnow\b", re.IGNORECASE)


def _says_present(text: str, title: str) -> bool:
    """Whether the resume writes "Present" (or "Current", "Now") near the
    entry's title, where its dates sit: the line before, the title's own
    and the two after it, blank lines aside (a Word table put "09/2024 -
    Current" two lines under the title). True when the title is not found,
    so a title the model wrote differently keeps it."""
    key = " ".join(_words(title)[:3])
    lines = [line for line in text.splitlines() if line.strip()]
    places = [i for i, line in enumerate(lines) if key and key in " ".join(_words(line))]
    return not places or any(
        _PRESENT_RE.search(line.replace(" ", "")) or _NOW_RE.search(line)
        for i in places for line in lines[max(0, i - 1) : i + 3]
    )


def _raw_drafts(parsed: ParsedResume, today: datetime.date) -> list[dict]:
    drafts: list[dict] = []
    for school in parsed.education:
        coursework: list[str] = []
        bullets: list[str] = []
        for line in _bullets(school.description):
            if _COURSEWORK_RE.match(line):
                coursework += [c for c in (_clip(x) for x in _COURSEWORK_RE.sub("", line).split(",")) if c]
            else:
                bullets += _gpa_kept([line], bullets)
        end = school.end_date
        drafts.append({
            "section": bank_section.education,
            "title": _clip(school.institution),
            "location": _clip(school.location),
            "degree": _clip(school.degree),
            "field_of_study": _clip(school.field_of_study),
            "minors": _minors(school.minors),
            "concentration": _clip(school.concentration),
            "gpa": school.gpa,
            "gpa_scale": school.gpa_scale,
            "coursework": coursework[:40],
            "start_month": school.start_date,
            "end_month": end,
            # A graduation still to come is an expected one.
            "end_kind": None if end is None else entry_end_kind.expected if end > today else entry_end_kind.month,
            "year_only": _years(school.year_only),
            "bullets": bullets,
        })
    drafts += [_role(bank_section.experience, job) for job in parsed.experience]
    for project in parsed.projects:
        drafts.append({
            "section": bank_section.projects,
            "title": _clip(project.project_name),
            "link": _clip(project.url, _LONG),
            "tools": _tools(project.technologies),
            **_span(project.start_date, project.end_date, project.year_only),
            "bullets": _bullets(project.description),
        })
    drafts += [_role(bank_section.leadership, role) for role in parsed.leadership]
    for award in parsed.awards:
        drafts.append({
            "section": bank_section.awards,
            "title": _clip(award.title),
            **_organization(award.issuer),
            "award_date": award.date,
            "year_only": _years(award.year_only),
        })
    for cert in parsed.certifications:
        drafts.append({
            "section": bank_section.certifications,
            "title": _clip(cert.cert_name),
            "issuer": _clip(cert.issuer),
        })
    drafts += _other_drafts(parsed)
    return drafts


def _other_drafts(parsed: ParsedResume) -> list[dict]:
    """Each heading the bank has no section for ("Summary", "Interests") as
    one draft of its lines, for a Lines section of that name (KAN-498): the
    title is the section's name too, since an entry needs one, and a Lines
    section never prints it."""
    drafts = []
    for other in parsed.others:
        name = _clip(other.heading, _NAME)
        lines = [line for line in (_clip(x, _LONG) for x in other.lines) if line][:30]
        if name and lines:
            drafts.append({"section": bank_section.custom, "title": name, "section_name": name, "bullets": lines})
    return drafts



def _valid(raw: dict) -> DraftEntry | None:
    if not raw.get("title"):
        return None
    try:
        return DraftEntry.model_validate(raw)
    except ValidationError:
        # Dates that do not fit together (an end before the start) are the
        # likely cause; the student can add them back in the editor. An
        # award's date goes too: kept, a bad one dropped the whole award.
        # "Present" stays: the model writes "May 20XX – Present" as
        # "20xx-05", no date, and the role lost its "still going" too.
        going = str(raw.get("end_kind") or "").endswith("present") and not raw.get("end_month")
        undated = {**raw, "start_month": None, "end_month": None, "end_kind": "present" if going else None,
                   "award_date": None}
        try:
            return DraftEntry.model_validate(undated)
        except ValidationError:
            return None


def draft_entries(parsed: ParsedResume, today: datetime.date | None = None) -> list[DraftEntry]:
    """Draft entries in section order, each section in the resume's order."""
    today = today or datetime.datetime.now(datetime.UTC).date()
    return [d for d in (_valid(raw) for raw in _raw_drafts(parsed, today)) if d is not None]


def parsed_skills(parsed: ParsedResume) -> list[tuple[str, str | None]]:
    """The parser's skills as (name, group) pairs, for `draft_skills`, then
    the tools named beside each role and project ("Intern| C++, Python",
    "Robot | C++, Python") that the skills section left out, with no group."""
    pairs: list[tuple[str, str | None]] = [(s.skill_name, s.category) for s in parsed.skills]
    beside = [*parsed.experience, *parsed.projects, *parsed.leadership]
    return pairs + [(tool, None) for item in beside for tool in item.technologies]


def skill_pairs(skills: list[tuple[str, str | None]]) -> list[tuple[str, str | None]]:
    """(name, group) pairs clipped to the field limits, keeping only the
    skills the catalog knows (`skill_catalog`, KAN-369), in the resume's
    spelling, one per catalog skill ("ReactJS" and "React" are one)."""
    seen: set[str] = set()
    out: list[tuple[str, str | None]] = []
    for raw_name, group in skills:
        name = _clip(raw_name, _NAME)
        if not name or not_a_skill(name) or (known := skill_catalog.canonical(name)) is None or known in seen:
            continue
        seen.add(known)
        out.append((name, _clip(group, _NAME)))
    return out


# --- Spoken languages are a Languages section, never skills (2026-12-01) ----
#
# The user's rule for the reading. Both readings filed "Languages: English
# (fluent), Bengali (fluent)" as skills, and a Languages heading as the
# Skills section; the catalog knows spoken languages, so they were saved as
# skills, and on 24 of the 75 real resumes the Languages section their
# answer keys hold was lost (88 fields).

_LANGUAGE_WORDS = r"(?:foreign\s+|spoken\s+)?languages?(?:\s+(?:skills|spoken|proficienc(?:y|ies)))?"
_LANGUAGE_HEADING_RE = re.compile(rf"{_LANGUAGE_WORDS}\s*:?", re.IGNORECASE)
# "Languages: English", "Languages- English (Native)"
_LANGUAGE_LABEL_RE = re.compile(rf"{_LANGUAGE_WORDS}\s*[:\-–]\s*(\S.*)", re.IGNORECASE)
_LEVEL = r"(?:conversational|basic|fluent|native|proficient|intermediate|advanced|elementary|beginner|working)"
# What starts a line about languages with no label: "Bilingual in Spanish",
# "Fluent in Mandarin", "French: Advanced", "Basic Spanish language"
_LEAD = rf"(?:{_LEVEL}|bilingual|trilingual|multilingual)\b"
# A list's items; wide PDF gaps part them only on a line with no comma
_ITEM_SPLIT_RE = re.compile(r"\s*[,;|•]\s*")
_GAP_SPLIT_RE = re.compile(r"\s{2,}")
# A Word bullet drawn as "x" or "o" ("x  Bilingual in Spanish")
_GLYPH_BULLET_RE = re.compile(r"^[xo]\s{2,}")
# Sections whose lines are a role's, a school's or the like: a language
# named there is part of that line ("Fluent in Spanish when helping patients")
_ENTRY_SECTIONS = {"experience", "education", "projects", "leadership", "awards", "certifications", "publications"}


@functools.cache
def _spoken_re() -> re.Pattern:
    names = "|".join(re.escape(s) for s in skill_catalog.spoken_spellings())
    return re.compile(rf"\b(?:{names})\b", re.IGNORECASE)


def _starts_with_language(piece: str) -> bool:
    """"English (fluent)", "Conversational Spanish", "French: Advanced"."""
    spoken = _spoken_re().pattern
    return bool(re.match(rf"(?:{_LEVEL}\s+)?{spoken}(?:\s*[:(\-–]|\s*$|\s+\(|\s+language)", piece, re.IGNORECASE))


def _pieces(line: str) -> list[str]:
    split = _ITEM_SPLIT_RE if _ITEM_SPLIT_RE.search(line) else _GAP_SPLIT_RE
    return [" ".join(p.split()) for p in split.split(line) if p.strip()]


def _language_items(line: str) -> list[str]:
    """A labelled line's languages as the Languages section's lines: a list
    split one a line, a sentence kept whole, nothing when it names no
    spoken language."""
    if not _spoken_re().search(line):
        return []
    whole = [" ".join(line.split())]
    parts = _pieces(line)
    if len(parts) < 2:
        return whole
    named = [bool(_spoken_re().search(p)) for p in parts]
    if all(named):
        # A list of languages, one a line; a sentence about them stays whole
        # ("Bilingual in Spanish, conversational in French and Italian")
        return parts if all(_starts_with_language(p) for p in parts) else whole
    if named[0] and not any(named[1:]):
        # The rest goes on about the first ("French: Advanced - reading, writing")
        return whole
    spoken = [p for p, n in zip(parts, named, strict=True) if n]
    if any(p[0].islower() for p in spoken):
        # A sentence that lists ("Fluently speak, read, and write Tagalog")
        return whole
    # A mixed list ("Python, Java, Spanish") keeps its spoken ones
    return spoken


def _unlabelled_items(line: str) -> list[str]:
    """The pieces of a line with no label that are about spoken languages:
    "Bilingual in Spanish, conversational in French and Italian" whole,
    "Bilingual (Spanish/English)" out of a grid of skills."""
    if not _spoken_re().search(line):
        return []
    # Wide gaps part a grid's cells, on a line with no comma to part them
    split = r"\s*;\s*" if "," in line else r"\s*;\s*|\s{2,}"
    pieces = [" ".join(p.split()) for p in re.split(split, line) if p.strip()]
    found = []
    for piece in pieces:
        if _spoken_re().search(piece) and (re.match(_LEAD, piece, re.IGNORECASE) or _starts_with_language(piece)):
            found += _language_items(piece)
    return found


def _joined(lines: list[str]) -> list[str]:
    """Lines with each wrapped one joined to the line it continues: it starts
    in lower case, or the line before ends in a comma or a dash ("German:
    Proficient -" then "reading, writing, speaking, and listening")."""
    out: list[str] = []
    for line in lines:
        if out and out[-1] and line and (line[0].islower() or out[-1][-1] in ",-–"):
            out[-1] = f"{out[-1]} {line}"
        else:
            out.append(line)
    return out


def languages_entry(text: str) -> DraftEntry | None:
    """The resume's spoken languages as one Languages section: the lines
    under a Languages heading or after a "Languages:" label that name one,
    and, outside a role's or school's section (an unknown heading counts as
    outside: "SKILLS  Microsoft Excel" glued to its first line is none), a
    line about them with no label ("Bilingual in Spanish")."""
    lines = _joined([_GLYPH_BULLET_RE.sub("", BULLET_RE.sub("", line)).strip() for line in text.splitlines()])
    heading, items, section, under = None, [], None, 0
    for line in lines:
        if under:
            under -= 1
            if not line:
                continue
            if section_of(line) is None and not _LANGUAGE_HEADING_RE.fullmatch(line):
                items += _language_items(line)
                continue
            under = 0
        if _LANGUAGE_HEADING_RE.fullmatch(line):
            heading, under = heading or display_heading(line.rstrip(": ")), 8
            continue
        if found := section_of(line):
            section = found
            continue
        if (label := _LANGUAGE_LABEL_RE.fullmatch(line)) and (found := _language_items(label.group(1))):
            heading, items = heading or "Languages", items + found
        elif section not in _ENTRY_SECTIONS and (found := _unlabelled_items(line)):
            items += found
    if not items:
        return None
    heading = heading or "Languages"
    return _valid({
        "section": bank_section.custom, "title": heading, "section_name": heading,
        "bullets": list(dict.fromkeys(_clip(x, _LONG) for x in items))[:30],
    })


def with_languages(
    entries: list[DraftEntry], skills: list[tuple[str, str | None]], text: str | None
) -> tuple[list[DraftEntry], list[tuple[str, str | None]]]:
    """A reading with its spoken languages as a Languages section, which no
    other entry holds, and none among its skills."""
    skills = [(name, group) for name, group in skills if not skill_catalog.is_spoken_language(name)]
    entry = languages_entry(text) if text else None
    if entry is None:
        return entries, skills
    lines = [_fold(b) for b in entry.bullets]
    kept = [e for e in entries if not (e.section is bank_section.custom and _fold(e.title).startswith("language"))]
    for e in kept:
        # A line another section also kept: "Languages: English" in Skills'
        # place, or a job's bullet the heading was glued to
        e.bullets = [b for b in e.bullets if not any(
            line in _fold(b) and len(_fold(b)) - len(line) <= 30 for line in lines
        )]
    return [*kept, entry], skills


def _fold(text: str) -> str:
    return " ".join(text.lower().split())


def read(raw_text: str | None) -> tuple[list[DraftEntry], list[tuple[str, str | None]]]:
    """The parser's entries and skills from an upload's stored text. A text
    the parser cannot read, or a parser crash, reads as nothing: an upload
    never fails because of its reading."""
    try:
        parsed = parse_resume(raw_text) if raw_text else None
    except Exception:
        logger.exception("Resume parsing failed")
        parsed = None
    if parsed is None:
        return [], []
    return with_languages(tidy_drafts(draft_entries(parsed)), skill_pairs(parsed_skills(parsed)), raw_text)


_BAR_RE = re.compile(r"\s*\|\s*")


# --- What a title or organization holds that is another field's (2026-12-01) --
#
# Found scoring the 75 real resumes (KAN-954): both readings copied a line
# whole where the resume put two fields on it.

# A role's words: the parser's, and the roles clubs and part-time jobs give
# that it leaves out, since there they would split a company's name.
_ROLE_RE = re.compile(
    r"\b" + ROLE_KEYWORDS.pattern[2:-3]
    + r"|Member|Participant|Leader|Attendant|Student|Teacher|Counselor|Professor|"
    r"Clerk|Nurse|Pastor|Worker|Aide|Laborer|Cashier)$",
    re.IGNORECASE,
)
# A note in brackets after a role ("Student Teacher (Third Grade)")
_BRACKET_TAIL_RE = re.compile(r"\s*\([^()]*\)\s*$")
# ", College Park, MD", ", Spain" or ", Valencia, Spain" ending a name
_CITY = r"(?:[A-Z][\w.'-]*\s?){1,3}"
_PLACE_TAIL_RE = re.compile(
    rf",\s*({_CITY},\s*(?P<st>[A-Z]{{2}})|(?:{_CITY},\s*)?(?P<country>[A-Z][A-Za-z ]+))\s*$"
)
# "Acme, Inc, CA": a company's ending is no city
_COMPANY_END_RE = re.compile(r"(?:Inc|LLC|Ltd|Corp|Co|LLP|PC)\b\.?", re.IGNORECASE)
# A space before a closing mark or after an opening one
_MARK_SPACE_RE = re.compile(r"\s+(?=[,;:)\]])|(?<=[(\[])\s+")
# A sentence's full stop, not an abbreviation's: "Local part-time youth pastor."
_TITLE_STOP_RE = re.compile(r"(?<=[a-z]{4})\.$")


def _place_off(name: str) -> tuple[str, str | None]:
    """A name and the place written at its end ("Department of Psychology,
    College Park, MD"), when that end is a US place or a country."""
    m = _PLACE_TAIL_RE.search(name)
    if (
        not m
        or (m["st"] and m["st"] not in US_STATES)
        or (m["country"] and m["country"] not in COUNTRIES)
        or _COMPANY_END_RE.match(m.group(1))
    ):
        return name, None
    return name[: m.start()].strip(), m.group(1).strip()


def _repeats(group: str, organization: str) -> bool:
    """Whether a title's group holds every word of the organization."""
    words = set(_words(organization)) - _COMMON
    return bool(words) and words <= set(_words(group))


def _split_fields(draft: DraftEntry) -> None:
    """Each field back where it belongs, in place:

    - a place at the end of a role's organization, or of a school's or a
      role's title when no organization follows, goes to the location
      ("Academy for Ideation & Entrepreneurship, College Park, MD"); with a
      location already there it only comes off;
    - a role and its group on one title, with no organization ("Member,
      SIUE Accounting Club", "Beta Alpha Psi, Member"), split as the
      resume's comma does: the side naming a role is the title;
    - a project's "Name | phrase", with no organization, is its name and its
      Context ("workitjobs.ai | AI Job Search Platform"): the PDF prints a
      project's organization after its name the same way;
    - a title's closing full stop comes off ("Local part-time youth pastor.").
    """
    section = draft.section.value
    role = section in ("experience", "leadership")
    # "Member , SIUE Accounting Club", "(OMBUS )": a PDF's gap before a mark,
    # which the model copied as a space (2026-12-01)
    for field in ("title", "organization"):
        if value := getattr(draft, field):
            setattr(draft, field, _MARK_SPACE_RE.sub("", value))
    if role and draft.organization:
        draft.organization, place = _place_off(draft.organization)
        draft.location = draft.location or place
    if section == "education" or (role and not draft.organization):
        draft.title, place = _place_off(draft.title)
        draft.location = draft.location or place
    if role and ", " in draft.title:
        parts = [p.strip() for p in draft.title.split(", ")]
        # A role's word ends it: "SIUE Student Chapter" is a group
        roles = [bool(_ROLE_RE.search(_BRACKET_TAIL_RE.sub("", p))) for p in parts]
        split = None
        if roles[0] and not any(roles[1:]):
            split = parts[0], ", ".join(parts[1:])
        elif len(parts) == 2 and roles == [False, True]:
            split = parts[1], parts[0]
        # With an organization already there, only where the title's group
        # repeats it ("Member, SIUE Accounting Club" at "SIUE"): "Software
        # Engineer, Backend" at Google stays
        if split and (not draft.organization or _repeats(split[1], draft.organization)):
            draft.title, draft.organization = split
    # "Bachelor of Science in Accountancy" with the major "Accountancy"
    if section == "education" and draft.degree and draft.field_of_study:
        tail = f" in {draft.field_of_study}"
        if draft.degree.casefold().endswith(tail.casefold()) and len(draft.degree) > len(tail):
            draft.degree = draft.degree[: -len(tail)].strip()
    if section == "projects" and not draft.organization and draft.title.count(" | ") == 1:
        name, phrase = (p.strip() for p in draft.title.split(" | "))
        # "Gitlytics | github.com/jd/gitlytics" with that address as its
        # link: the phrase is the link's own words, which the PDF prints
        # from the link, so it is no Context (WorkIt's own PDFs print a
        # project this way, KAN-896)
        if draft.link and _address_key(phrase) == _address_key(draft.link):
            draft.title = name
        else:
            draft.title, draft.organization = name, phrase
    if role:
        draft.title = _TITLE_STOP_RE.sub("", draft.title)
        draft.organization = draft.organization and _TITLE_STOP_RE.sub("", draft.organization)


def tidy_drafts(drafts: list[DraftEntry]) -> list[DraftEntry]:
    """Both readings' last step: a "|" in a title or organization spaced on
    both sides ("thinkwell (Pulp) |AI Communications Platform"), as the
    resume beside it writes it, a project named by its address given that
    link on its title (`with_title_link`), each field's text where it
    belongs (`_split_fields`), and an entry the reading holds twice word for
    word kept once (a PDF editor left a resume's whole text in it twice, and
    every entry was saved twice). The link first: it reads the address at
    the start of the title as the student wrote it, before the split moves
    a project's "Name | phrase" apart."""
    kept: list[DraftEntry] = []
    seen: set[str] = set()
    for draft in drafts:
        for field in ("title", "organization"):
            value = getattr(draft, field)
            if value and "|" in value:
                setattr(draft, field, _BAR_RE.sub(" | ", value).strip())
        with_title_link(draft)
        _split_fields(draft)
        key = draft.model_dump_json()
        if key not in seen:
            seen.add(key)
            kept.append(draft)
    return kept


def _address_key(url: str) -> str:
    # A link as the resume prints it, to compare two: no scheme, "www." or
    # trailing slash, in any case
    return re.sub(r"^(?:https?://)?(?:www\.)?", "", url.strip(), flags=re.IGNORECASE).rstrip("/").lower()


def with_title_link(draft: DraftEntry) -> DraftEntry:
    """A project whose title starts with its web address ("budgetbuddy.app |
    Personal Finance Tracker") takes the address as its link when it has
    none, and puts the link on its title (KAN-892); `_split_fields` then
    makes the phrase after the bar its Context, so the resume prints the
    line as the student wrote it, the address clickable, with no second
    address after the bar. Both readers kept the address in the
    title and saved no link: the parser reads only a scheme or github.com as
    a link, and the model sees a bare host as text. A project whose link is
    another address keeps it after the bar, its title as written. A tool's
    name is no address ("Socket.io | Chat", the skills catalog)."""
    if draft.section is not bank_section.projects or draft.link_on_title:
        return draft
    link = title_address(draft.title)
    if link is None or skill_catalog.is_skill(link.split("://", 1)[1]) or len(link) > _LONG:
        return draft
    if draft.link is None:
        draft.link = link
    if _address_key(draft.link) == _address_key(link):
        draft.link_on_title = True
    return draft


# --- Model parsing (KAN-222) ---------------------------------------------------

# One frozen string, so providers can cache it as a prefix; the resume text
# goes in a message after it. Wording still open: tune it against a fixed
# set of resumes before a provider switch.
MODEL_PROMPT = """\
You read a student's resume and copy it into resume entries. Answer with JSON \
only: {"entries": [...], "skills": [{"name": ..., "group": ...}]}.

The truth rule: copy only what the resume says, in its own words. Never \
invent, reword or improve a title, organization, date, number, tool or \
result. Leave a field null (or "" for the title) when the resume does not \
say it. Copy names, places, degrees and skills exactly as written: "B.S." \
stays "B.S.", "NYC" stays "NYC".

Entries, in the resume's order:
- section is one of "education", "experience", "projects", "leadership" \
(clubs, activities, volunteering), "awards", "certifications". \
A publication or paper is "projects", with its whole citation as the title. \
Any other section the resume has (an Objective, a Summary, Interests, \
Additional Information) is "custom": title is its heading as written, \
bullets are its lines, one per line or item, and its other fields are \
empty. Jobs, clubs, projects, awards and certifications under any other \
heading ("Clinical Experience", "Additional Work Experience") are still \
entries of their section, courses still go in the school's coursework, \
skills in skills, and References is never a section.
- title: the role, school, project, award or certification name. \
organization: the company or group, and for an award the group that gives \
it. Education: the school is the title.
- organization_note: what the resume says about the organization in \
brackets after its name, as written: "Acme Robotics (Seed-Stage Hardware \
Startup)" is organization "Acme Robotics" and organization_note "Seed-Stage \
Hardware Startup". A bracket that is part of the name, such as an acronym \
("(ACM)"), stays in the organization.
- Months are "YYYY-MM". end_kind is "month" (ended), "present" (still going, \
no end_month) or "expected" (an expected end, such as graduation). Only a \
school's end is "expected", unless the resume writes Expected before the date.
- bullets: the resume's bullet lines for that entry, one per item, unchanged.
- Education only: degree, field_of_study, minors, concentration, gpa, \
gpa_scale, coursework, honors. field_of_study is the major alone, as written \
("Computer Science"; a second major stays in it: "Computer Science and \
Economics"), and honors written after the major stay in it as written \
("Computer Science, Honors"). minors: each minor's name, never in \
field_of_study ("Minor in Economics" is ["Economics"]). concentration: a \
concentration, specialization, track or emphasis, with the resume's word \
("Concentration in Human-Computer Interaction"), never in field_of_study. gpa and \
gpa_scale are the overall GPA; a major's GPA stays a bullet as written. \
Projects only: tools, the list of tools the resume names for the project, \
after its name, in parentheses or on a line of their own under it \
("Next.js, TypeScript, FastAPI"), each as written. A line that only lists \
tools is never a bullet, and the tools are never part of the title. \
Certifications only: issuer. Awards only: award_date, in place of start and \
end. Leave other sections' fields empty.
- skills: each skill the resume lists, with its group ("Languages", "Tools") \
when the resume gives one.

Text like [name], [email], [phone] or [link] stands for something removed for \
privacy. Never copy it into an entry.
"""

# The model sees at most this much of the resume: two full pages and more.
MAX_RESUME_CHARS = 20_000
# A reading copies, so one resume should read the same each time (KAN-889):
# at 0, Groq's gpt-oss saved the same reading 5 times in 5. Gemini 3.5
# Flash-Lite varied as much at 0 as at its default (app/utils/CLAUDE.md).
READING_TEMPERATURE = 0

def _withheld(value: object) -> bool:
    return isinstance(value, str) and bool(placeholders_in(value))


async def read_with_model(
    raw_text: str, llm: LLM, *, identity: Identity, answered: Answered | None = None
) -> ModelReading:
    """The model's reading of the resume text. The seam removes identity data
    from every message first. Raises `ScoutUnavailable` (or its
    `InvalidReply`) when no model answers or the answer fails the schema.
    `answered` takes the model that replied and its tokens (KAN-955)."""
    prompt = [
        {"role": "system", "content": MODEL_PROMPT},
        {"role": "user", "content": raw_text[:MAX_RESUME_CHARS]},
    ]
    return await llm.complete_json(
        prompt, ModelReading, identity=identity, temperature=READING_TEMPERATURE,
        wait=MODEL_TRY_SECONDS + extra_seconds(raw_text), answered=answered, feature="parsing",
    )


def model_drafts(reading: ModelReading, text: str | None = None) -> list[DraftEntry]:
    """The model's entries as drafts, each checked against the entry schema:
    a field holding a placeholder is emptied, text is clipped, an entry with
    no title is dropped, and dates that do not fit together are dropped.
    Given the resume's `text`, a field the text does not back goes too
    (`_backed_fields`), and an entry whose title goes with it."""
    return checked_drafts(reading, text)[0]


def checked_drafts(reading: ModelReading, text: str | None = None) -> tuple[list[DraftEntry], int]:
    """`model_drafts`, and how many fields the check against `text` dropped
    (KAN-898's reading log counts them; 0 with no text)."""
    words = set(_words(text)) if text else None
    dropped = 0
    drafts: list[DraftEntry] = []
    for entry in reading.entries:
        raw = entry.model_dump()
        if raw["section"] is bank_section.custom:
            # A section the bank has no place for, by its heading (KAN-498);
            # References is the one the parser drops too
            heading = (raw["title"] or "").strip().rstrip(":").strip()
            if not heading or _fixed_heading(heading):
                continue
            heading = display_heading(heading)
            raw = {**{k: v for k, v in raw.items() if k in ("section", "bullets")}, "title": heading,
                   "section_name": _clip(heading, _NAME)}
            raw.update({k: None for k in ModelEntry.model_fields if k not in raw})
            raw["coursework"], raw["tools"] = [], []
            # The model copies each printed line: a sentence the column
            # wrapped is one line ("and s upervisor, managing..." went on
            # "...technician" above it)
            raw["bullets"] = [b for b in _joined([b.strip() for b in raw["bullets"] if b and b.strip()]) if b]
        # A citation that ends in its URL ("... arXiv preprint, [link]") lost
        # its whole title to the placeholder, so the paper was dropped. The
        # link is the parser's (`with_links`); the title keeps the rest.
        raw["title"] = _LINK_TAIL_RE.sub("", raw["title"] or "")
        raw = {k: None if _withheld(v) else v for k, v in raw.items()}
        for field in ("title", "organization", "organization_note", "location", "degree", "field_of_study", "issuer"):
            raw[field] = _clip(raw[field])
        # The school as its own organization ("Stony Brook University" twice):
        # the parser leaves out an organization that repeats the title.
        if raw["organization"] and raw["title"] and _title_key(raw["organization"]) == _title_key(raw["title"]):
            raw["organization"] = None
        # A minor or a concentration the model left in the major ("Computer
        # Science | Minor in Economics") goes to its own field, as the
        # parser reads it (KAN-891): a form's Discipline gets the major alone
        if raw["section"] is bank_section.education:
            study = split_study(raw["field_of_study"])
            raw["field_of_study"] = _clip(study.major)
            raw["minors"] = _minors([m for m in raw["minors"] if not _withheld(m)] + list(study.minors))
            raw["concentration"] = _concentration(raw["concentration"] or study.concentration, text)
        else:
            # Only a school holds them: a role's would fail the entry schema
            # and drop the whole role, as its tools would
            raw.update(minors=[], concentration=None)
        raw["honors"] = _clip(raw["honors"], _LONG)
        raw["coursework"] = [c for c in (_clip(x) for x in raw["coursework"] if not _withheld(x)) if c][:40]
        # Only a project holds tools (KAN-738): a role's would fail the
        # entry schema and drop the whole role. They reach the skills
        # through `role_tools`.
        raw["tools"] = _tools([t for t in raw["tools"] if not _withheld(t)]) \
            if raw["section"] is bank_section.projects else []
        # A bullet still holding a placeholder (`with_own_wording` found the
        # parser no match for it) would save "[name]" for good.
        raw["bullets"] = [b for b in (_clip(x, _LONG) for x in raw["bullets"]) if b and not _withheld(b)][:30]
        # "2022 - current": the model sends the year alone, which is no
        # "YYYY-MM", so the entry lost its dates (an award lost itself).
        # A year alone is January of it, as the parser reads it.
        raw["year_only"] = []
        for field in ("start_month", "end_month", "award_date"):
            if isinstance(raw[field], str) and _YEAR_ALONE_RE.fullmatch(raw[field].strip()):
                raw[field] = f"{raw[field].strip()}-01"
                # and it prints as the year, not as January of it (KAN-808)
                raw["year_only"].append(field)
        # One date sent as a start with an end that needs a month and none
        # given ("2024", no end, "month"): the entry check dropped every
        # date, and a project dated "2024" lost its year in 2 of 5 readings
        # (KAN-890). It is the end, as the parser reads a date alone.
        if raw["start_month"] and raw["end_month"] is None and raw["end_kind"] in (
                entry_end_kind.month, entry_end_kind.expected):
            raw.update(start_month=None, end_month=raw["start_month"])
            raw["year_only"] = ["end_month" if f == "start_month" else f for f in raw["year_only"]]
        if raw["section"] is bank_section.education:
            raw["bullets"] = _gpa_kept(raw["bullets"])
            # "Honors" alone, or "magna cum laude", is the degree's: it goes
            # after the major as the resume writes it, not under "Honors:"
            honor = (raw["honors"] or "").strip()
            if raw["field_of_study"] and DEGREE_HONOR_RE.fullmatch(honor):
                if honor.casefold() not in raw["field_of_study"].casefold():
                    raw["field_of_study"] = f"{raw['field_of_study']}, {honor}"
                raw["honors"] = None
            # A major's GPA is no GPA: the parser's cumulative one fills it
            if text and raw["gpa"] is not None:
                found = gpa_matches(text)
                majors = {float(m.group(1)) for m, line in found if line}
                overall = {float(m.group(1)) for m, line in found if not line}
                if raw["gpa"] in majors and raw["gpa"] not in overall:
                    raw.update(gpa=None, gpa_scale=None)
        elif raw["end_kind"] == entry_end_kind.expected and not (
                text and raw["end_month"] and _says_expected(text, raw["end_month"])):
            raw["end_kind"] = entry_end_kind.month
        # "Present" only where the resume says it: the model wrote it for
        # internships dated "Spring 20xx" (2026-12-01)
        if raw["end_kind"] == entry_end_kind.present and text and not _says_present(text, raw["title"] or ""):
            raw["end_kind"] = None
        if words is not None:
            raw, unbacked = _backed_fields(raw, words)
            dropped += unbacked
        # A degree only as the resume writes it: "Bachelor's" for "Bachelor
        # of Science" passed the word check ("bachelor" and "s" are both on
        # most resumes), and "B.S." became "BS". Dropped, the parser's
        # reading of it fills the field, word for word.
        if text is not None and raw["degree"] and _degree_key(raw["degree"]) not in _degree_key(text):
            raw["degree"] = None
        raw["organization"], raw["organization_note"] = _with_note(raw["organization"], raw["organization_note"])
        if draft := _valid(raw):
            drafts.append(draft)
    return drafts, dropped


def _with_note(organization: str | None, note: str | None) -> tuple[str | None, str | None]:
    """The model's organization and its description, as the parser splits
    them (KAN-893). Before the field, five live readings of five kept the
    description in the name, since the prompt copies names as written; with
    it, Gemini 3.5 Flash-Lite gave it apart in five of five (2026-11-16). A
    reply that still copies the name whole is split by the parser's rule.
    One copied into both fields comes off the name. A description with no
    organization left (the text did not back it) goes too: it describes
    nothing."""
    if not organization:
        return organization, None
    if not note:
        return split_organization_note(organization)
    tail = re.search(r"\s*\(([^()]*)\)\s*$", organization)
    if tail and organization[:tail.start()].strip() and _title_key(tail[1]) == _title_key(note):
        return organization[:tail.start()].strip(), note
    return organization, note


def role_tools(reading: ModelReading, text: str | None = None) -> list[str]:
    """The tools the model gave an entry that is not a project, which only a
    project holds (KAN-738); given the resume's `text`, only those it backs.
    They become skills, as a role's tools from the parser do."""
    words = set(_words(text)) if text else None
    return [
        tool for entry in reading.entries if entry.section is not bank_section.projects
        for tool in entry.tools if not _withheld(tool) and (words is None or _backed(tool, words))
    ]


def model_skills(reading: ModelReading, text: str | None = None) -> list[tuple[str, str | None]]:
    """The model's skills; given the resume's `text`, only those it backs."""
    words = set(_words(text)) if text else None
    return [
        (s.name, s.group) for s in reading.skills
        if not _withheld(s.name) and (words is None or _backed(s.name, words))
    ]


def unbacked_skills(reading: ModelReading, text: str) -> int:
    """How many of the model's skills, and the tools it gave an entry that
    is not a project, `model_skills` and `role_tools` drop because the text
    does not back them (a placeholder is not counted: the seam made it)."""
    words = set(_words(text))
    names = [s.name for s in reading.skills] + [
        tool for entry in reading.entries if entry.section is not bank_section.projects for tool in entry.tools
    ]
    return sum(1 for name in names if not _withheld(name) and not _backed(name, words))


# --- Every upload read by the model, the parser behind it (KAN-732, ADR 0007) ---

# Each model in the chain gets MODEL_TRY_SECONDS, then the next is asked; a
# reading not finished in MODEL_WAIT_SECONDS is not waited for, and the
# parser's is saved, so an upload never hangs on a provider (the client's own
# timeout is ten minutes). Measured on KAN-900's scoring set (2026-11-18): a
# reading took 3.9 s on Gemini (8.3 s at the slowest) and 1.3 s on
# gpt-oss-20b (4.2 s), and Gemini's 503 came back within 4 s. A reading's
# time grows with its reply, so a two-page resume on Gemini is near 10 s.
MODEL_TRY_SECONDS = 10
MODEL_WAIT_SECONDS = 20
# A long resume gets more time, both for each model and for the whole reading
# (KAN-1014): the reply grows with the text. On the 75 real resumes
# (2026-12-01) Gemini wrote about 1.8 s a thousand tokens of reply and at most
# 1.3 tokens a character of resume, so about 2.3 s a thousand characters at
# worst. A 9,000-character CV took it 13.0 s and a 4,600-character one
# 10.0 s, so the flat 10 s cut the CV off every time and the parser's reading
# was saved (9.6% right, 64-76% once Gemini finished). Each model now gets
# MODEL_SECONDS_PER_CHAR for each character it is sent, half again over that
# worst rate, at least MODEL_TRY_SECONDS and at most MODEL_TRY_MOST, and the
# whole reading gets the same time more. A resume under about 2,900
# characters keeps 10 s and 20 s, so a stalled Gemini on it still gives way
# to the next model as fast as before.
MODEL_SECONDS_PER_CHAR = 0.0035
MODEL_TRY_MOST = 30


def extra_seconds(sent: str) -> float:
    """The time past MODEL_TRY_SECONDS and MODEL_WAIT_SECONDS that reading
    `sent`, the text the model is sent, gets for its length."""
    extra = min(len(sent), MAX_RESUME_CHARS) * MODEL_SECONDS_PER_CHAR - MODEL_TRY_SECONDS
    # 0, never 0.0, for a short resume: the scoring tool keys its saved
    # replies by the wait, so 10.0 for 10 would ask the model again for all.
    if extra <= 0:
        return 0
    return min(MODEL_TRY_MOST - MODEL_TRY_SECONDS, extra)


# The contact block sits above the first section heading. When that heading
# is this near the top, the model gets the text from it on, so a name the
# resume spells unlike the profile never reaches it: the seam removes only
# the profile's own name, and any email, phone or link.
_TOP_LINES = 12
# Too common to show that a field is the resume's own words.
_COMMON = frozenset({"a", "an", "and", "the", "of", "in", "on", "at", "for", "to", "with", "by", "as", "or", "from"})
_TEXT_FIELDS = ("title", "organization", "organization_note", "location", "degree", "field_of_study",
                "concentration", "issuer", "honors")


@dataclass
class Reading:
    """One reading of an upload: what goes into the bank, who read it, and
    for the reading log (KAN-898, models/resume_readings.py) why the
    parser's was saved and how many of the model's fields the check
    against the text dropped (None when no reply came back to check), and
    the model that replied with the tokens its reply cost (KAN-955; None
    when no model replied, so for a reply that failed the schema or backed
    nothing they are set)."""

    entries: list[DraftEntry]
    skills: list[tuple[str, str | None]]
    read_by: Literal["parser", "model"] = "parser"
    # One of models/resume_readings.py's PARSER_REASONS; None for the model's.
    reason: str | None = None
    fields_dropped: int | None = None
    model: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None


def _replied(answered: Answered) -> dict:
    """The reading's model and tokens, once a model has replied."""
    if answered.model is None:
        return {}
    return {
        "model": answered.model,
        "input_tokens": answered.spent.input_tokens,
        "output_tokens": answered.spent.output_tokens,
    }


def _failure(exc: Exception) -> str:
    """Why the model gave no reading, as the reading log names it."""
    if isinstance(exc, TimeoutError):
        return "timeout"
    if isinstance(exc, InvalidReply):
        return "wrong_shape"
    # ScoutUnavailable (down, out of quota, the request too large) or
    # anything else the call raised
    return "model_unavailable"


async def read_resume(
    raw_text: str | None, llm: LLM | None = None, identity: Identity | None = None,
    links: Sequence[TextLink] = (),
) -> Reading:
    """An upload's reading: the model's, checked against the text, with the
    tools taken out of its titles, an award's giver in its organization and
    the parser's project links, combined with what the parser read that the
    model left out (`with_parsers_reading`) and the parser's skills; else the
    parser's. The parser's when no
    model is given (no AI reading left today) or there is no text, and when
    the model fails, answers in the wrong shape, runs past
    its wait (MODEL_WAIT_SECONDS, more for a long resume) or keeps no entry
    the text backs. Never raises: an upload never fails because of its
    reading. Either way a project with no link takes the file's link on its
    line (`links`, `with_page_links`). The reading says why the parser's
    was saved (`reason`), which changes nothing it saves."""
    entries, skills = read(raw_text)
    if beside := with_page_links(entries, links, raw_text):
        skills = skill_pairs(skills + [(tool, None) for tool in beside])
    if not raw_text:
        return Reading(entries, skills, reason="no_text")
    if llm is None or identity is None:
        # The caller gives no model when the student has no AI reading left
        # today (services/resume_reading.py)
        return Reading(entries, skills, reason="no_uses_left")
    # "Chick-ﬁl-A": the PDF's ligatures and other compatibility characters,
    # which the parser's clean-up fixes, would be copied by the model as is.
    text = unicodedata.normalize("NFKC", fix_symbols(raw_text))
    answered = Answered()
    sent = _from_first_heading(text)
    try:
        async with asyncio.timeout(MODEL_WAIT_SECONDS + extra_seconds(sent)):
            reading = await read_with_model(sent, llm, identity=identity, answered=answered)
    except Exception as exc:
        # ScoutUnavailable (down, out of quota, the wrong shape), the wait
        # running out, or anything else: the parser's reading still stands.
        logger.warning("The model could not read a resume, so the parser's reading is saved: %r", exc)
        return Reading(entries, skills, reason=_failure(exc), **_replied(answered))
    drafts, dropped = checked_drafts(with_own_wording(with_text_names(reading, text), entries), text)
    dropped += unbacked_skills(reading, text)
    if not drafts:
        return Reading(entries, skills, reason="nothing_backed", fields_dropped=dropped, **_replied(answered))
    drafts, tools = with_tools_split(drafts)
    drafts = with_parsers_reading(with_links(with_award_givers(drafts), entries), entries)
    with_page_links(drafts, links, raw_text)  # its tools reach the skills as every project's do
    # The model's skills first, so its groups win; then each project's
    # tools, and the parser's skills, which the catalog already passed, so
    # a skill the model left out is kept.
    beside = tools + [tool for draft in drafts for tool in draft.tools] + role_tools(reading, text)
    found = model_skills(reading, text) + [(tool, None) for tool in beside] + skills
    # The model files spoken languages as skills too
    drafts, kept_skills = with_languages(tidy_drafts(drafts), skill_pairs(found), text)
    return Reading(drafts, kept_skills, "model", fields_dropped=dropped, **_replied(answered))


def with_tools_split(drafts: list[DraftEntry]) -> tuple[list[DraftEntry], list[str]]:
    """Each role and project title less the tools the model copied into it,
    which become skills, as the parser splits them: "Budget Buddy (React,
    Firebase)" and "Robot | C++, Python" keep only the name. The truth rule
    has the model copy a title whole, so without this the tools stayed in it
    (KAN-369's glued titles, back). A project also keeps them as its own
    tools when the model gave it none (KAN-738), and so does a project
    whose first bullets only list tools: the model copied the stack line as
    a bullet, which the parser reads as tools (`is_tools_line`)."""
    tools: list[str] = []
    for draft in drafts:
        if draft.section not in (bank_section.experience, bank_section.leadership, bank_section.projects):
            continue
        name, found = title_and_tools(draft.title)
        if found and name:
            draft.title, tools = name, tools + found
            if draft.section is bank_section.projects and not draft.tools:
                draft.tools = _tools(found)
        while draft.section is bank_section.projects and draft.bullets and is_tools_line(draft.bullets[0]):
            line = draft.bullets.pop(0)
            draft.tools = draft.tools or _tools(tool_items(line))
    return drafts, tools


def title_and_tools(title: str) -> tuple[str, list[str]]:
    """A title's tools: a list after its last "|" (`split_tools`), or a
    comma list in parentheses at its end. "(Pulp)" holds no list and stays."""
    name, tools = split_tools(title)
    paren = re.search(r"\s*\((.*?)\)\s*$", name)
    if paren and "," in paren.group(1):
        tools = tools or [t.strip() for t in paren.group(1).split(",") if t.strip()]
        name = name[:paren.start()].strip()
    return name, tools


_GIVER_RE = re.compile(r"^(?P<award>.+?)\s+[–—|-]\s+(?P<giver>[^–—|]+)$")


def with_award_givers(drafts: list[DraftEntry]) -> list[DraftEntry]:
    """An award with no organization whose title ends in " – Giver": the
    giver goes to the organization, as the parser reads "Award – Issuer".
    The model copied "Dean's List – Riverside State University" whole."""
    for draft in drafts:
        if draft.section is not bank_section.awards or not (m := _GIVER_RE.match(draft.title)):
            continue
        giver = m["giver"].strip()
        # The model may fill the organization and keep it in the title too.
        if not draft.organization or _title_key(draft.organization) == _title_key(giver):
            draft.title, draft.organization = m["award"].strip(), draft.organization or giver
    return drafts


def with_parsers_reading(drafts: list[DraftEntry], parsed: list[DraftEntry]) -> list[DraftEntry]:
    """Both readings as one: the model's entries, and what the parser read
    that they lack. Each parser entry is matched to the model's entry for the
    same thing (`_twin`, in any section: the two file a Resident Assistant
    differently). With no twin it is added whole: the model left out both
    papers under "Publications" (2026-11-08). With one, it fills the twin's
    empty fields (`_fill_blanks`) and adds the bullets no model entry holds.
    The model's value always wins where both have one: it read the layout,
    and the parser fails on the layouts the model is for."""
    out = list(drafts)
    # What the model's reading already says: its bullets, and each entry's
    # name, since the parser saves a line it misreads ("Stony Brook
    # University" under a project) as a bullet.
    held = [_bullet_words(b) for d in drafts for b in d.bullets] + [_name_words(d) for d in drafts]
    headers = [_header_words(d) for d in drafts]
    said = set().union(*(_said_words(d) for d in drafts))
    # A title the parser read once can name its twin by itself (KAN-888)
    titles = Counter(_title_key(entry.title) for entry in parsed)
    for entry in parsed:
        # A section of the same heading is the same section: the model reads
        # extra sections too since 2026-12-01
        if entry.section is bank_section.custom and _same_heading(entry, drafts):
            # The model's lines win: the parser's are the same text wrapped
            # differently ("and s upervisor") more often than lines it lacks
            continue
        twin = _twin(entry, drafts, by_title=titles[_title_key(entry.title)] == 1)
        if twin is None:
            if _already_said(entry, said):
                continue
            out.append(entry)
            held += [_bullet_words(b) for b in entry.bullets]
            continue
        _fill_blanks(twin, entry)
        for bullet in entry.bullets:
            words = _bullet_words(bullet)
            # A line of tools ("Next.js, TypeScript, FastAPI") is no bullet: the
            # model rightly leaves it out, and it reaches the skills instead.
            if not words or is_tools_line(bullet) or len(twin.bullets) >= 30:
                continue
            if any(len(words & theirs) * 4 >= len(words) * 3 for theirs in held) or _is_header(bullet, headers):
                continue
            twin.bullets.append(bullet)
            held.append(words)
    return out


_FIXED_SECTIONS = {"education", "experience", "projects", "leadership", "awards", "certifications", "skills",
                   "publications", "references"}
_COURSE_OR_SKILL_RE = re.compile(r"\b(?:course|courses|coursework|skills?)\b", re.IGNORECASE)


def _fixed_heading(heading: str) -> bool:
    """Whether a heading the model filed as an extra section names one the
    bank has a place for, or References: the rules read it so
    (`section_of`: "Relevant Coursework" is education, "Technical Skills"
    skills), or it names courses or skills ("Related Coursework", "Skills,
    Service, & Interests"). The model moved a school's courses and the
    skills into such sections when first asked for extra ones (2026-12-01),
    and they read better where they belong."""
    return section_of(heading) in _FIXED_SECTIONS or bool(_COURSE_OR_SKILL_RE.search(heading))


def _same_heading(entry: DraftEntry, drafts: list[DraftEntry]) -> DraftEntry | None:
    """The model's custom section of the same heading as a parser's one,
    case and marks aside ("OBJECTIVE:" and "Objective")."""
    key = " ".join(_words(entry.section_name or entry.title))
    return next((d for d in drafts if d.section is bank_section.custom
                 and " ".join(_words(d.section_name or d.title)) == key), None)


def _said_words(entry: DraftEntry) -> set[str]:
    """Every word an entry holds, in any field."""
    text = " ".join(
        str(x) for x in (entry.title, entry.organization, entry.location, entry.degree, entry.field_of_study,
                         entry.issuer, *entry.bullets, *entry.coursework) if x
    )
    return set(_words(_BROKEN_RE.sub("", text))) - _COMMON


def _already_said(entry: DraftEntry, said: set[str]) -> bool:
    """Whether a parser entry with no twin only repeats what the model's
    reading already holds elsewhere (2026-12-01): three in four of its
    words, dates and numbers aside, are in the model's entries. On the 75
    real resumes the merge added such entries whole: a school's degree line
    as a second school, a club role the model filed under its club, course
    lists as certifications. An entry the model left out has words of its
    own and is still added."""
    words = {w for w in _said_words(entry) if w not in _DATE_WORDS and not w.isdigit()}
    if entry.section is bank_section.custom or len(words) < 2:
        return False
    return len(words & said) * 4 >= len(words) * 3


# "De- signed": a word the PDF broke at a line's end, read as two, so the
# parser's bullet missed the model's "Designed" and printed twice (KAN-805)
_BROKEN_RE = re.compile(r"(?<=\w)-\s+(?=[a-z])")


def _bullet_words(text: str) -> set[str]:
    return set(_words(_BROKEN_RE.sub("", text))) - _COMMON


_DATE_WORDS = frozenset(
    {m.lower() for m in (*calendar.month_name[1:], *calendar.month_abbr[1:])}
    | {"sept", "present", "current", "now", "expected", "anticipated"})


def _org_text(entry: DraftEntry) -> str:
    # The organization with its description (KAN-893): one reading may split
    # them and the other not, so both are compared as the resume wrote them
    return f"{entry.organization or ''} {entry.organization_note or ''}"


def _header_words(entry: DraftEntry) -> set[str]:
    return set(_words(f"{entry.title} {_org_text(entry)} {entry.location or ''}")) - _COMMON


def _is_header(bullet: str, headers: list[set[str]]) -> bool:
    """Whether a parser bullet is an entry's own line it misread: its
    words, dates aside, are three in four a model entry's name and place
    ("Acme Robotics  Boston, MA  May 2024 – Aug 2024"). Checked against
    the names alone, the place and dates kept it a bullet (KAN-805)."""
    words = {w for w in _bullet_words(bullet) if w not in _DATE_WORDS and not (w.isdigit() and len(w) == 4)}
    return not words or any(len(words & h) * 4 >= len(words) * 3 for h in headers)


def _name_words(entry: DraftEntry) -> set[str]:
    return set(_words(f"{entry.title} {_org_text(entry)}")) - _COMMON


# What an entry is, whatever its section: one role may be filed in two
# sections (a Resident Assistant), but a role is never a school or an award
_KINDS = {bank_section.experience: "role", bank_section.leadership: "role", bank_section.projects: "role",
          bank_section.education: "school", bank_section.awards: "honor", bank_section.certifications: "honor"}


def _role_words(entry: DraftEntry) -> set[str]:
    return set(_words(entry.title)) - set(_words(_org_text(entry))) - _COMMON


def _same_word(a: str, b: str) -> bool:
    short, long = sorted((a, b), key=len)
    return short == long or (len(short) >= 4 and long.startswith(short))


def _one_role(entry: DraftEntry, own: set[str], draft: DraftEntry, theirs: set[str]) -> bool:
    """Whether the two name one role, not two at one organization: one
    side's title words, its organization's aside, are three in four in the
    other's name ("Engineer" counts for "Engineering")."""
    pairs = [(role, other) for role, other in ((_role_words(entry), theirs), (_role_words(draft), own)) if role]
    return not pairs or any(
        sum(any(_same_word(w, t) for t in other) for w in role) * 4 >= len(role) * 3 for role, other in pairs)


def _twin(entry: DraftEntry, drafts: list[DraftEntry], by_title: bool = True) -> DraftEntry | None:
    """The model's entry for the same thing as the parser's `entry`: at least
    two words of its title and organization shared, and three in four of the
    shorter one's. The shorter, since the parser's title can hold the whole
    line on a layout it misreads ("Robotics Club - Software Lead" is the
    model's "Robotics Club"). "Cashier, Target" and "Cashier, Walmart" share
    one word, and are two jobs. The most words shared wins, then the same
    section. Never an entry of another kind (`_KINDS`), and never another
    role at the same organization (`_one_role`): a TA job matched the school
    it shared three name words with, and "Teaching Assistant" the model's
    "Research Assistant" at one university, and the job was lost (KAN-805).

    Before that, the same title word for word is the twin, whatever the
    organization, when only one model entry of the kind has it and
    `by_title` (the parser read that title once): on a WorkIt PDF the
    parser gave a job the job above's title as its company, and a project
    titled "Gitlytics" shares one word, so each was added a second time
    beside the model's (KAN-888). Two jobs titled alike stay apart."""
    kinds = [d for d in drafts if _KINDS.get(d.section, d.section) == _KINDS.get(entry.section, entry.section)]
    if by_title:
        same = [d for d in kinds if _title_key(d.title) == _title_key(entry.title)]
        if len(same) == 1:
            return same[0]
    own = _name_words(entry)
    best: tuple[int, bool] = (0, False)
    twin = None
    for draft in kinds:
        theirs = _name_words(draft)
        shared = len(own & theirs)
        if shared < 2 or shared * 4 < min(len(own), len(theirs)) * 3 or not _one_role(entry, own, draft, theirs):
            continue
        score = (shared, draft.section is entry.section)
        if score > best:
            best, twin = score, draft
    return twin


_BLANKS = ("location", "link", "degree", "field_of_study", "concentration", "issuer", "honors")
_SECTION_ONLY = {f for fields in SECTION_FIELDS.values() for f in fields}


def _fill_blanks(twin: DraftEntry, entry: DraftEntry) -> None:
    """The twin's empty fields from the parser's entry, never one the model
    filled: the dates when the model gave none (a paper's year), a start the
    model left out of the same span, the whole span when the model's one
    date is where it starts, the award date, the location, link,
    degree, field, minors, concentration, GPA and courses, and the
    organization's description when both name the same organization. A
    fill that breaks the entry's rules (an
    end before the start) is skipped. Never the title or organization: on a
    layout the parser misreads, those are where its mistakes are."""
    fill: dict = {f: getattr(entry, f) for f in _BLANKS if not getattr(twin, f) and getattr(entry, f)}
    if twin.gpa is None and entry.gpa is not None:
        fill.update(gpa=entry.gpa, gpa_scale=entry.gpa_scale)
    if not twin.coursework and entry.coursework:
        fill["coursework"] = entry.coursework
    if not twin.minors and entry.minors:
        fill["minors"] = entry.minors
    if not twin.tools and entry.tools:
        fill["tools"] = entry.tools
    # The description of the same organization (KAN-893), never of another:
    # the organization itself is never filled
    if (not twin.organization_note and entry.organization_note and twin.organization
            and _title_key(twin.organization) == _title_key(entry.organization or "")):
        fill["organization_note"] = entry.organization_note
    if twin.award_date is None and entry.award_date is not None:
        fill["award_date"] = entry.award_date
    if twin.start_month is None and twin.end_month is None and twin.end_kind is None:
        if entry.start_month or entry.end_month or entry.end_kind:
            fill.update(start_month=entry.start_month, end_month=entry.end_month, end_kind=entry.end_kind)
    elif twin.start_month is None and entry.start_month and twin.end_month == entry.end_month:
        fill["start_month"] = entry.start_month
    # The model's one date is where the parser's span starts: it sent the
    # start of "Sept. 2025 – Present" with no end, which `model_drafts`
    # reads as one date (KAN-890). The parser's span is the entry's.
    elif twin.start_month is None and twin.end_month and twin.end_month == entry.start_month and (
            entry.end_kind is entry_end_kind.present or (entry.end_month and entry.end_month > twin.end_month)):
        fill.update(start_month=entry.start_month, end_month=entry.end_month, end_kind=entry.end_kind)
    # A date filled from the parser keeps its year-alone mark (KAN-808)
    if dated := {f for f in YEAR_DATES if f in fill}:
        fill["year_only"] = [f for f in YEAR_DATES
                             if f in (entry.year_only if f in dated else twin.year_only)]
    # A twin in another section takes only the fields its section holds.
    foreign = _SECTION_ONLY - set(SECTION_FIELDS.get(twin.section, ()))
    fill = {f: v for f, v in fill.items() if f not in foreign}
    if not fill:
        return
    try:
        filled = DraftEntry.model_validate({**twin.model_dump(), **fill})
    except ValidationError:
        return
    for field in fill:
        setattr(twin, field, getattr(filled, field))


_NAME_MARK = "[name]"


def _from_text(value: str, text: str) -> str | None:
    """The resume's own words for a field the seam put "[name]" in: the one
    line part of `text` that `value` matches with each "[name]" as a word
    ("[name] Teacher (Third Grade)" finds "Student Teacher (Third Grade)").
    None when no part or more than one reading matches, or the field is
    only the name: the student's name is never put back where the resume
    has none."""
    tokens = value.split()
    if not any(_NAME_MARK not in t for t in tokens):
        return None
    word = r"[^\s\[\]]+"
    pattern = r"\s+".join(re.escape(t).replace(re.escape(_NAME_MARK), word) for t in tokens)
    found = {" ".join(m.group().split()) for m in re.finditer(rf"(?<![\w\[]){pattern}(?![\w\]])", text, re.IGNORECASE)}
    return found.pop() if len(found) == 1 else None


def with_text_names(reading: ModelReading, text: str) -> ModelReading:
    """The model's fields that hold "[name]", each in the resume's words where
    the text shows them (`_from_text`), 2026-12-01. The seam removes every
    part of the student's name, even a common word, so "Student Teacher"
    came back as "[name] Teacher" for a student whose name holds
    "Student", and a title with a placeholder is dropped, entry and all: on
    the 75 real resumes, whose stand-in names are such words ("Ima
    Student", "First Last"), 183 titles came back so. A Hall at Seton Hall
    University or a Park at College Park meets it too. A field the text
    does not show keeps its placeholder, and is dropped as before."""
    for entry in reading.entries:
        for field in _TEXT_FIELDS:
            value = getattr(entry, field)
            if isinstance(value, str) and _NAME_MARK in value and (own := _from_text(value, text)):
                setattr(entry, field, own)
        for field in ("bullets", "coursework"):
            items = getattr(entry, field) or []
            setattr(entry, field, [
                (_from_text(item, text) or item) if isinstance(item, str) and _NAME_MARK in item else item
                for item in items
            ])
    return reading


def with_own_wording(reading: ModelReading, parsed: list[DraftEntry]) -> ModelReading:
    """The model's bullets that hold a placeholder, each in the words of the
    parser's bullet it matches (three in four of its other words). The seam
    removes every part of the student's name, in any case, even where it is
    a common word ("user flow" for a Test User, "landing page" for a Page),
    so the model echoes "[name]" where the resume has a word. The parser read
    the resume itself, so its bullet holds the resume's words; this swaps in
    a line of the resume, never a value for the placeholder. A bullet with
    no match keeps its placeholder, and `model_drafts` drops it."""
    own = [(set(_words(b)) - _COMMON, b) for entry in parsed for b in entry.bullets]
    for entry in reading.entries:
        entry.bullets = [_own_bullet(b, own) if placeholders_in(b) else b for b in entry.bullets]
    return reading


def _own_bullet(bullet: str, own: list[tuple[set[str], str]]) -> str:
    stripped = bullet
    for placeholder in PLACEHOLDERS:
        stripped = stripped.replace(placeholder, " ")
    words = set(_words(stripped)) - _COMMON
    if not words or not own:
        return bullet
    found, line = max(((len(words & theirs), line) for theirs, line in own), key=lambda pair: pair[0])
    return line if found * 4 >= len(words) * 3 else bullet


def _from_first_heading(text: str) -> str:
    lines = text.splitlines()
    for i, line in enumerate(lines[:_TOP_LINES]):
        if section_of(line):
            return "\n".join(lines[i:])
    return text


def _words(text: str) -> list[str]:
    """Lower-case words and numbers: "3.62" is "3" and "62", "C++" is "c"."""
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold())


def _backed(value: str, words: set[str]) -> bool:
    """Whether the resume's words back a field the model wrote: every number
    in it is on the resume, and so is every word of a short one (three words
    or fewer, common words aside) and three in four of a longer one, so a
    word the PDF broke in two still passes."""
    own = [w for w in _words(value) if w not in _COMMON]
    if any(w.isdigit() and w not in words for w in own):
        return False
    found = sum(w in words for w in own)
    return found == len(own) if len(own) <= 3 else found * 4 >= len(own) * 3


def _number_backed(value: float, words: set[str]) -> bool:
    # 3.8 may be "3.8" or "3.80" on the resume
    return any(_backed(form, words) for form in (f"{value:g}", f"{value:.1f}", f"{value:.2f}"))


def _backed_fields(raw: dict, words: set[str]) -> tuple[dict, int]:
    """The model's entry less what the resume's words do not back: a title,
    organization, location, bullet, course or minor, all of the entry's
    dates when one names a year the resume lacks, and a GPA it lacks with
    its scale. Also how many it dropped: each field, bullet, course, minor
    and tool, each date the entry had, and a GPA."""
    raw = {**raw}
    dropped = 0
    for field in _TEXT_FIELDS:
        if raw[field] and not _backed(raw[field], words):
            raw[field] = None
            dropped += 1
    for field in ("bullets", "coursework", "minors", "tools"):
        kept = [item for item in raw[field] if _backed(item, words)]
        dropped += len(raw[field]) - len(kept)
        raw[field] = kept
    dates = [raw[f] for f in ("start_month", "end_month", "award_date") if raw[f]]
    if any(date[:4] not in words for date in dates):
        # "Present" names no year, so it stays: for "May 20XX – Present" the
        # model guessed a start year and the role lost its "still going"
        # (76 fields on the real resumes, 2026-12-01)
        going = str(raw.get("end_kind") or "").endswith("present") and not raw["end_month"]
        raw.update(start_month=None, end_month=None, end_kind="present" if going else None, award_date=None)
        dropped += len(dates)
    if raw["gpa"] is not None and not _number_backed(raw["gpa"], words):
        raw.update(gpa=None, gpa_scale=None)
        dropped += 1
    return raw, dropped


def _degree_key(value: str) -> str:
    return _DEGREE_FORM_RE.sub(" ", value.replace("’", "'")).strip().lower()


def _title_key(title: str) -> str:
    return " ".join(_words(title))


def with_links(drafts: list[DraftEntry], parsed: list[DraftEntry]) -> list[DraftEntry]:
    """The model's projects with the links the parser read, since the model
    sees every URL as [link]: a project takes the link of the parser's
    project with its title, word for word or, two words or more, as the
    first words of the other's ("Line Robot" and "Line Robot | Robotics
    Club"; one word alone, "Line", is too little to tell)."""
    def starts(longer: str, shorter: str) -> bool:
        return " " in shorter and longer.startswith(f"{shorter} ")

    links = {_title_key(p.title): p.link for p in parsed if p.section is bank_section.projects and p.link}
    for draft in drafts:
        if draft.section is not bank_section.projects or draft.link:
            continue
        key = _title_key(draft.title)
        draft.link = links.get(key) or next(
            (link for k, link in links.items() if starts(k, key) or starts(key, k)), None
        )
    return drafts


def with_page_links(drafts: list[DraftEntry], links: Sequence[TextLink], raw_text: str | None) -> list[str]:
    """Each project with no link takes the file's link on its line (KAN-896):
    a link whose line holds every word of the project's title (common words
    aside), not one on a header line (`header_links`), and not an address a
    draft already holds. Where several do, the line that starts with the
    title wins, then a link whose words are the title's own ("Gitlytics"
    over "Demo"), then the first. The model sees every URL as [link] and
    `with_links` matches by title, so a project the resume shows only as a
    linked name ("Gitlytics", no address printed) had no link.

    A link's words at the title's end, after a "|", a dash or in brackets,
    are its label, not the name: "Budget Buddy | TypeScript, Firebase |
    Demo" keeps "Budget Buddy", and the tools the label hid come out as a
    title's tools do (`title_and_tools`). A Context that is only the
    label (the parser's reading, split before the links came) goes too.
    Changes the drafts in place and returns those tools, for the skills."""
    header = set(header_links(raw_text or "", links))
    web = [link for link in links if link not in header and not link.url.lower().startswith("mailto:")]
    if not web:
        return []
    held = {url_key(d.link) for d in drafts if d.link}
    tools: list[str] = []
    for draft in drafts:
        if draft.section is not bank_section.projects:
            continue
        title = _own_words(draft.title)
        on_line = [link for link in web if title and set(title) <= set(_own_words(link.line))]
        if not draft.link and (free := [link for link in on_line if url_key(link.url) not in held]):
            draft.link = max(free, key=lambda link: _link_score(link, title)).url
            held.add(url_key(draft.link))
        for link in on_line:
            if url_key(link.url) != url_key(draft.link):
                continue
            if cut := _without_label(draft.title, link.words):
                name, found = title_and_tools(cut)
                draft.title = name or cut  # "| C++, Go" alone is no name
                if name and found:
                    draft.tools = draft.tools or _tools(found)
                    tools += found
                break
            # The parser's reading is tidied before the links come, so its
            # "Budget Buddy | Demo" is already "Budget Buddy" with the
            # Context "Demo" (`_split_fields`): the label is that Context
            if draft.organization and (label := _words(link.words)) and _words(draft.organization) == label:
                draft.organization = None
                break
    return tools


def _own_words(text: str) -> list[str]:
    return [w for w in _words(text) if w not in _COMMON]


def _link_score(link: TextLink, title: list[str]) -> tuple[bool, bool]:
    """A line that starts with the title first, then a link on the title's
    own words."""
    return _own_words(link.line)[:len(title)] == title, set(_words(link.words)) <= set(title)


_LABEL_SEPARATORS = ("|", "•", "·", " – ", " — ", " - ")
_BRACKETED_RE = re.compile(r"(.*?\S)\s*[(\[]\s*([^()\[\]]+?)\s*[)\]]\s*")


def _without_label(title: str, words: str) -> str | None:
    """The title less a link's words at its end ("Gitlytics | GitHub",
    "Gitlytics (Demo)"); None when they are not there."""
    label = _words(words)
    if not label:
        return None
    for separator in _LABEL_SEPARATORS:
        head, found, tail = title.rpartition(separator)
        if found and head.strip() and _words(tail) == label:
            return head.strip()
    bracketed = _BRACKETED_RE.fullmatch(title)
    return bracketed.group(1) if bracketed and _words(bracketed.group(2)) == label else None
