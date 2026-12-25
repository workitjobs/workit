'''
How a view's fields read as resume text, shared by the PDF templates and the
Word file so the two always say the same thing. Plain text out: each layout
escapes or styles it itself. Stdlib only, like the rest of this package.
'''

import datetime
import re
from dataclasses import dataclass
from decimal import Decimal

from app.services.resume_view import ViewEntry, grouped_skills

SECTION_LABELS = {
    "education": "Education",
    "experience": "Experience",
    "projects": "Projects",
    "leadership": "Leadership & Activities",
    "awards": "Awards",
    "certifications": "Certifications",
}
SKILLS_LABEL = "Technical Skills"
# What the header prints when My Profile's U.S. Citizen box is checked
US_CITIZEN = "U.S. Citizen"
# Jake's own spelling of months: "Aug. 2018", "June 2020", "Sep. 2018"
_MONTHS = ("Jan.", "Feb.", "Mar.", "Apr.", "May", "June", "July", "Aug.", "Sep.", "Oct.", "Nov.", "Dec.")
_FULL_MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)
# Sections whose heading is two rows (title and place, then subtitle and
# dates); the rest are one row, title and a tag, with the dates at the right.
TWO_ROW = {"education", "experience", "leadership"}


def month(day: datetime.date, date_format: str = "short") -> str:
    '''A month in `DATE_FORMATS`' terms: "Aug. 2018", "August 2018", "2018" or
    "08/2018".'''
    if date_format == "long":
        return f"{_FULL_MONTHS[day.month - 1]} {day.year}"
    if date_format == "year":
        return str(day.year)
    if date_format == "numeric":
        return f"{day.month:02}/{day.year}"
    return f"{_MONTHS[day.month - 1]} {day.year}"


def dates(entry: ViewEntry, date_format: str = "short") -> str:
    '''"Aug. 2018 – May 2021", "June 2020 – Present", "Expected May 2027",
    or "" when the entry has no dates.'''
    def when(field: str) -> str:
        # A date given as a year alone prints as the year (KAN-808): it is
        # January of it, which printed "Jan. 2019 – Jan. 2023" for "2019 – 2023"
        day = getattr(entry, field)
        return "" if day is None else str(day.year) if field in entry.year_only else month(day, date_format)

    if entry.section == "awards":
        return when("award_date")
    if entry.end_kind == "present":
        end = "Present"
    elif entry.end_month:
        end = ("Expected " if entry.end_kind == "expected" else "") + when("end_month")
    else:
        end = ""
    start = when("start_month")
    # One month, or one year in the year format, names it once: "June 2024
    # – June 2024" and "2020 – 2020" read as a slip
    if start and end in (start, f"Expected {start}"):
        return end
    return f"{start} – {end}" if start and end else start or end


def _number(value: Decimal) -> str:
    # 3.80 -> "3.8", 4.00 -> "4.0", 3.85 -> "3.85"; a whole number of ten or
    # more as written: 90 -> "90" and 100 -> "100". Zeros came off the end
    # of a number with no decimal point too, so "GPA: 90/100" printed
    # "GPA: 9/100", and 85.0 from the database printed "85.0/100.0"
    # a float from the editor's copy reads as the decimal it was typed as
    value = value if isinstance(value, Decimal) else Decimal(str(value))
    if value == value.to_integral_value() and value >= 10:
        return f"{value:.0f}"
    text = f"{value:f}"
    if "." not in text:
        return text + ".0"
    text = text.rstrip("0")
    return text + "0" if text.endswith(".") else text


def _grade(value: Decimal) -> str:
    # Under ten, two decimals: "3.80", "4.00", "8.50"; ten or more as
    # `_number` reads it: "90", "92.5"
    value = value if isinstance(value, Decimal) else Decimal(str(value))
    return f"{value:.2f}" if value < 10 else _number(value)


def gpa(entry: ViewEntry) -> str | None:
    '''"GPA: 3.80/4.00": a GPA under ten with two decimals, as career
    centers ask ("to two decimal points") and a transcript prints it, and a
    scale under ten the same; "90/100" and "8.50/10" stay whole. The
    database keeps two decimals and nothing of how many were typed, so
    "3.80/4.00" printed "3.8/4.0" until KAN-813.'''
    if entry.gpa is None:
        return None
    scale = f"/{_grade(entry.gpa_scale)}" if entry.gpa_scale is not None else ""
    return f"GPA: {_grade(entry.gpa)}{scale}"


@dataclass(frozen=True)
class Heading:
    '''An entry's heading. Two-row sections use all four slots; one-row
    sections show `title` and `tag` on the left and `right` at the right,
    and a project with tools shows them as `subtitle`, a line of their own
    under it (KAN-738).'''

    title: str
    right: str = ""
    subtitle: str = ""
    subright: str = ""
    tag: str = ""


# The words a concentration is written with (KAN-891)
_CONCENTRATION_WORD = re.compile(r"\b(?:concentration|specialization|emphasis|track)\b", re.IGNORECASE)


def minors_text(minors: tuple[str, ...] | list[str]) -> str:
    '''"Minor in Economics", "Minors in Economics and Mathematics", "Minors
    in Art, Music and Film"; empty for none.'''
    names = [m for m in minors if m]
    if not names:
        return ""
    listed = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    return f"{'Minor' if len(names) == 1 else 'Minors'} in {listed}"


def concentration_text(concentration: str | None) -> str:
    '''A concentration as it prints: with the resume's own word as stored
    ("Specialization in AI/ML"), its first letter capitalized, or "Concentration
    in X" when the student typed the subject alone.'''
    value = (concentration or "").strip()
    if not value:
        return ""
    if _CONCENTRATION_WORD.search(value):
        return value[0].upper() + value[1:]
    return f"Concentration in {value}"


def organization(entry: ViewEntry) -> str:
    '''The organization as the resume wrote it: its name, then its
    description in brackets ("Lakeside Labs (Series A Fintech Startup)",
    KAN-893). The bank keeps the two apart so forms get the name alone; the
    page prints them as the upload did. A description with no name prints
    nothing.'''
    name = entry.organization or ""
    return f"{name} ({entry.organization_note})" if name and entry.organization_note else name


def _degree_line(entry: ViewEntry) -> str:
    # A field the degree already names prints once: "B.S. in Computer
    # Science" with "Computer Science" read "in Computer Science in Computer
    # Science"
    field = entry.field_of_study
    if field and entry.degree and field.lower() in entry.degree.lower():
        field = None
    degree = " in ".join(x for x in (entry.degree, field) if x)
    # The minors and the concentration follow the major (KAN-891): "B.S. in
    # Computer Science, Minor in Economics, Concentration in HCI". Empty, the
    # line is what it printed before them.
    study = (minors_text(entry.minors), concentration_text(entry.concentration))
    return ", ".join(x for x in (degree, *study, organization(entry)) if x)


def degree_leads(entry: ViewEntry, education_first: str) -> bool:
    '''Whether this entry prints its degree line over its school: an entry
    with no degree line keeps the school on top, or that row would print empty.'''
    return education_first == "degree" and entry.section == "education" and bool(_degree_line(entry))


def company_leads(entry: ViewEntry, experience_first: str) -> bool:
    '''Whether a job or a club role prints its company over its role
    (`experience_first`, 2026-11-17): the company and its place on the top
    row, the role and its dates under it. An entry with no company keeps
    the role on top, or that row would print empty.'''
    return (
        experience_first == "company"
        and entry.section in TWO_ROW
        and entry.section != "education"
        and bool(entry.organization)
    )


def tools_lead(entry: ViewEntry, project_tools: str) -> bool:
    '''Whether an entry prints its tools after its name ("Gitlytics |
    Python, Flask", `project_tools`, 2026-11-17), its context then on the
    line under it. Only an entry with tools: one without keeps its context
    after the name.'''
    return (
        project_tools == "after_name"
        and entry.section not in TWO_ROW
        and entry.section != "certifications"
        and bool(entry.tools)
    )


def heading(
    entry: ViewEntry,
    date_format: str = "short",
    education_first: str = "school",
    experience_first: str = "role",
    project_tools: str = "below",
) -> Heading:
    when = dates(entry, date_format)
    if entry.section == "education":
        if degree_leads(entry, education_first):
            return Heading(_degree_line(entry), entry.location or "", entry.title, when)
        return Heading(entry.title, entry.location or "", _degree_line(entry), when)
    if entry.section in TWO_ROW:
        if company_leads(entry, experience_first):
            return Heading(organization(entry), entry.location or "", entry.title, when)
        return Heading(entry.title, when, organization(entry), entry.location or "")
    # the link as the header prints one ("github.com/jd/robot"), not its
    # whole address; the PDF makes it clickable (`jakes._entry`). A link
    # on the title (KAN-892) prints no address here.
    link = tag_link(entry)
    link = link and link_text(link)
    if entry.section == "certifications":
        tag = entry.issuer or organization(entry)
    elif tools_lead(entry, project_tools):
        return Heading(
            entry.title, when, tag=" | ".join(x for x in (tools(entry), link) if x),
            subtitle=organization(entry),
        )
    else:  # projects, awards, and a custom section's entries (KAN-498)
        tag = " | ".join(x for x in (organization(entry), link) if x)
    return Heading(entry.title, when, tag=tag, subtitle=tools(entry))


def _one_row_link(entry: ViewEntry) -> str | None:
    # Only a one-row heading prints a link: a project's (SECTION_FIELDS)
    if entry.section in TWO_ROW or entry.section == "certifications":
        return None
    return entry.link or None


def tag_link(entry: ViewEntry) -> str | None:
    '''The link a heading prints after the bar, as its address: the
    project's, unless the student put it on the title.'''
    return None if entry.link_on_title else _one_row_link(entry)


def title_link(entry: ViewEntry) -> str | None:
    '''The link a heading's title carries (KAN-892): the project's, when
    the student chose Put Link on Title, so "budgetbuddy.app | Personal
    Finance Tracker" prints as they wrote it and clicks through. The title's
    words and its box stay as they are.'''
    return _one_row_link(entry) if entry.link_on_title else None


def one_row(h: Heading, kinds: dict[str, str]) -> list[str] | None:
    '''A two-row heading with nothing at the left of its second row (a school
    with no degree line, a job with no organization) prints as one row
    (KAN-503): drawn as two, the second row's place or dates sat alone on a
    line of their own. Answers the right slots that row shows, the place
    first and then the dates, so the dates keep the right edge every other
    entry's dates sit on; each slot only when it has text. None while the
    second row has words at its left, so the heading stays two rows.'''
    if h.subtitle:
        return None
    names = sorted(("right", "subright"), key=lambda name: kinds[name] != "location")
    return [name for name in names if getattr(h, name)]


def tools(entry: ViewEntry) -> str:
    '''A project's tools line, "Next.js, TypeScript", or "".'''
    return ", ".join(entry.tools)


def heading_fields(
    section: str, degree_first: bool = False, company_first: bool = False, tools_first: bool = False
) -> dict[str, str]:
    '''Which entry field each of heading()'s slots shows, by slot name: the
    `kind` of the slot's click target in the editor (KAN-209). Education's
    subtitle is the degree line, which also names the school; `degree_first`
    swaps the two rows (`degree_leads`), `company_first` a job's
    (`company_leads`), and `tools_first` a project's tools and context
    (`tools_lead`).'''
    if section == "education":
        top, under = ("degree", "title") if degree_first else ("title", "degree")
        return {"title": top, "right": "location", "subtitle": under, "subright": "dates"}
    if section in TWO_ROW:
        if company_first:
            return {"title": "organization", "right": "location", "subtitle": "title", "subright": "dates"}
        return {"title": "title", "right": "dates", "subtitle": "organization", "subright": "location"}
    if tools_first:
        return {"title": "title", "tag": "tools", "right": "dates", "subtitle": "organization"}
    return {"title": "title", "tag": "organization", "right": "dates", "subtitle": "tools"}


def page_heading(entry: ViewEntry, page) -> tuple[Heading, dict[str, str]]:
    '''An entry's heading and its slots' kinds on this page: every layout
    choice of the page's (`resume_render.PageSettings`) read in one place,
    for the PDF and the Word file alike.'''
    h = heading(entry, page.date_format, page.education_first, page.experience_first, page.project_tools)
    kinds = heading_fields(
        entry.section,
        degree_leads(entry, page.education_first),
        company_leads(entry, page.experience_first),
        tools_lead(entry, page.project_tools),
    )
    return h, kinds


def details(entry: ViewEntry) -> list[tuple[str, str]]:
    '''(kind, line) for each line shown above an entry's bullets:
    Education's GPA, coursework and honors.'''
    lines = []
    if score := gpa(entry):
        lines.append(("gpa", score))
    if entry.coursework:
        lines.append(("coursework", "Relevant Coursework: " + ", ".join(entry.coursework)))
    if entry.honors:
        lines.append(("honors", "Honors: " + entry.honors))
    return lines


def skill_lines(skills) -> list[tuple[str, tuple]]:
    '''(label, skills) per group, in the order groups first appear; a layout
    joins the names with ", ". Ungrouped skills are "Other" beside groups,
    or unlabeled ("") alone. Names that differ only in case or "&" are one
    group (`resume_view.grouped_skills`, KAN-810).'''
    groups = grouped_skills(skills)
    if [label for label, _ in groups] == [None]:
        return [("", tuple(groups[0][1]))]
    return [(label or "Other", tuple(members)) for label, members in groups]


def phone_text(phone: str) -> str:
    '''How a phone number prints, as the Profile shows it (the web app's
    `phoneText`, frontend/src/lib/profile-links.ts): a U.S. number of 10
    digits, or 11 starting with 1, as "+1 646-555-0142" however it was
    typed; any other as typed. The profile keeps what was typed, and the
    resume printed it bare ("16465550142"), unlike the profile beside it.'''
    digits = re.sub(r"\D", "", phone)
    us = digits[1:] if len(digits) == 11 and digits.startswith("1") else digits
    if len(us) != 10 or re.search(r"[^\d\s()+.-]", phone):
        return phone
    return f"+1 {us[:3]}-{us[3:6]}-{us[6:]}"


def link_text(url: str) -> str:
    '''How a link prints: no scheme, no "www.", no trailing slash.'''
    for prefix in ("https://", "http://", "mailto:"):
        if url.lower().startswith(prefix):
            url = url[len(prefix):]
    if url.lower().startswith("www."):
        url = url[4:]
    return url.rstrip("/")
