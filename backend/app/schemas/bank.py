"""Request/response shapes for the experience bank (KAN-206).

Months travel as "YYYY-MM" and are stored as the first day of the month.
`EntryFields` is the one place that decides which fields an entry of each
section may hold and how its dates fit together; the PATCH route re-checks
the merged entry through it, so a partial edit cannot leave a bad row.
"""

import datetime
import re
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainSerializer,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.models.dto import bank_section, entry_end_kind
from app.schemas.profile import HeaderFill

_MONTH_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")


def _parse_month(value: object) -> object:
    if isinstance(value, str):
        match = _MONTH_RE.match(value)
        if not match:
            raise ValueError("Use a month as YYYY-MM")
        return datetime.date(int(match[1]), int(match[2]), 1)
    if isinstance(value, datetime.date):
        return value.replace(day=1)
    return value


Month = Annotated[
    datetime.date,
    BeforeValidator(_parse_month),
    PlainSerializer(lambda d: d.strftime("%Y-%m"), return_type=str, when_used="json"),
]

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Grade = Annotated[Decimal, Field(gt=0, le=100, max_digits=5, decimal_places=2)]

# The fields only one section holds. Any other section must leave them empty.
SECTION_FIELDS: dict[bank_section, tuple[str, ...]] = {
    bank_section.education: (
        "degree", "field_of_study", "minors", "concentration", "gpa", "gpa_scale", "coursework", "honors"),
    bank_section.projects: ("link", "link_on_title", "tools"),
    bank_section.certifications: ("issuer",),
    bank_section.awards: ("award_date",),
}
_ALL_SECTION_FIELDS = {f for fields in SECTION_FIELDS.values() for f in fields}


# Most minors one school holds (KAN-891): a triple minor is rare, and
# every one prints on the degree line
MAX_MINORS = 5


def _filled(value: object) -> bool:
    # `is`, not `in`: a GPA of 0 equals False, and must still count
    return not (value is None or value is False or value == [])


# A date given as a year alone (KAN-808): stored as January of it, which no
# resume prints
YearOnly = Literal["start_month", "end_month", "award_date"]
YEAR_DATES: tuple[YearOnly, ...] = ("start_month", "end_month", "award_date")


class EntryFields(BaseModel):
    """Every field of an entry, checked as a whole."""

    section: bank_section
    title: Text
    organization: Text | None = None
    # A description of the organization (KAN-893), printed after its name in
    # brackets; forms get the name alone. Any section that has an
    # organization may hold one, and it prints only beside one.
    organization_note: Text | None = None
    location: Text | None = None
    start_month: Month | None = None
    end_month: Month | None = None
    end_kind: entry_end_kind | None = None
    degree: Text | None = None
    # The major alone (KAN-891): a form's Discipline gets it as it is
    field_of_study: Text | None = None
    # Each minor's name ("Economics"), and the concentration with the
    # resume's word ("Concentration in Human-Computer Interaction")
    minors: list[Text] = Field(default_factory=list, max_length=MAX_MINORS)
    concentration: Text | None = None
    gpa: Grade | None = None
    gpa_scale: Grade | None = None
    coursework: list[Text] = Field(default_factory=list, max_length=40)
    honors: LongText | None = None
    link: LongText | None = None
    # The link on the title in place of its address after the bar (KAN-892).
    # With no link it prints nothing, so clearing the link keeps the choice
    # for the next one.
    link_on_title: bool = False
    tools: list[Name] = Field(default_factory=list, max_length=30)
    issuer: Text | None = None
    award_date: Month | None = None
    # Which of the dates above name a year alone (KAN-808)
    year_only: list[YearOnly] = Field(default_factory=list, max_length=3)
    # The section the student named (KAN-498), on a `custom` entry only. It
    # is fixed once the entry exists, as `section` is.
    custom_section_id: UUID | None = None

    @field_validator("coursework", "minors", "tools", "year_only", mode="before")
    @classmethod
    def _null_is_empty(cls, value: object) -> object:
        # PATCH clears a field with null; a list's empty value is []
        return [] if value is None else value

    @field_validator("link_on_title", mode="before")
    @classmethod
    def _null_is_off(cls, value: object) -> object:
        # PATCH clears a field with null; this one's empty value is False
        return False if value is None else value

    @model_validator(mode="after")
    def _fits_together(self) -> "EntryFields":
        own = set(SECTION_FIELDS.get(self.section, ()))
        # A field's empty value is None, [] or False (`link_on_title`)
        stray = [f for f in sorted(_ALL_SECTION_FIELDS - own) if _filled(getattr(self, f))]
        if stray:
            raise ValueError(f"A {self.section.value} entry has no {', '.join(stray)}")
        if self.custom_section_id is not None and self.section is not bank_section.custom:
            raise ValueError(f"A {self.section.value} entry is in no section of yours")

        if self.end_kind is entry_end_kind.present and self.end_month is not None:
            raise ValueError("An entry that runs to Present has no end month")
        if self.end_kind in (entry_end_kind.month, entry_end_kind.expected) and self.end_month is None:
            raise ValueError("This end needs an end month")
        if self.end_kind is None and self.end_month is not None:
            self.end_kind = entry_end_kind.month
        if self.start_month and self.end_month and self.end_month < self.start_month:
            raise ValueError("The end month comes before the start month")

        if self.gpa is not None and self.gpa_scale is not None and self.gpa > self.gpa_scale:
            raise ValueError("The GPA is higher than its scale")
        # A mark only on a date the entry has, once each, in one order
        self.year_only = [f for f in YEAR_DATES if f in self.year_only and getattr(self, f) is not None]
        return self


class EntryCreate(EntryFields):
    """POST body: an entry, optionally with its bullets in order."""

    bullets: list[LongText] = Field(default_factory=list, max_length=30)

    @model_validator(mode="after")
    def _custom_has_section(self) -> "EntryCreate":
        if self.section is bank_section.custom and self.custom_section_id is None:
            raise ValueError("Pick the section this entry goes in")
        return self


# A custom section's layout (KAN-498): entries print as a project does
# (title | organization, dates); lines print as plain lines, no heading.
SectionLayout = Literal["entries", "lines"]
# Most custom sections one owner holds: an upload, or the student's own
MAX_CUSTOM_SECTIONS = 5
# The fixed sections' printed names: a custom section never takes one, or
# the page would print two headings of that name
FIXED_SECTION_NAMES = frozenset({
    "education", "experience", "projects", "leadership & activities", "leadership", "awards",
    "certifications", "skills", "technical skills",
})


def _not_fixed(name: str) -> str:
    if " ".join(name.casefold().split()) in FIXED_SECTION_NAMES:
        raise ValueError(f"You already have a {name} section")
    return name


SectionName = Annotated[Name, AfterValidator(_not_fixed)]


class CustomSectionCreate(BaseModel):
    """POST body: a section the student names (KAN-498)."""

    name: SectionName
    layout: SectionLayout = "entries"


class CustomSectionUpdate(BaseModel):
    """PATCH body: a new name. The layout is fixed once made."""

    model_config = ConfigDict(extra="forbid")

    name: SectionName


class CustomSectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    layout: SectionLayout
    resume_ids: list[UUID] = []
    """The upload that owns it (an import's section, ADR 0005), then the
    built resumes that show one of its entries, as an entry's."""


class EntryUpdate(BaseModel):
    """PATCH body. Only fields present in the JSON change; send null to clear
    one. The section is fixed once the entry exists."""

    model_config = ConfigDict(extra="forbid")

    title: Text | None = None
    organization: Text | None = None
    organization_note: Text | None = None
    location: Text | None = None
    start_month: Month | None = None
    end_month: Month | None = None
    end_kind: entry_end_kind | None = None
    degree: Text | None = None
    field_of_study: Text | None = None
    minors: list[Text] | None = Field(None, max_length=MAX_MINORS)
    concentration: Text | None = None
    gpa: Grade | None = None
    gpa_scale: Grade | None = None
    coursework: list[Text] | None = Field(None, max_length=40)
    honors: LongText | None = None
    link: LongText | None = None
    link_on_title: bool | None = None
    tools: list[Name] | None = Field(None, max_length=30)
    issuer: Text | None = None
    award_date: Month | None = None
    # Left out, a date the edit changes loses its mark (`bank.with_years`)
    year_only: list[YearOnly] | None = Field(None, max_length=3)


class BulletCreate(BaseModel):
    text: LongText


class BulletUpdate(BaseModel):
    """PATCH body: new wording and/or a new place in the entry (0 is first)."""

    text: LongText | None = None
    position: int | None = Field(None, ge=0)


class BulletResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    position: int
    text: str


class EntryResponse(EntryFields):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    gpa: float | None = None
    gpa_scale: float | None = None
    bullets: list[BulletResponse] = []
    resume_ids: list[UUID] = []
    """The resumes that hold this entry (KAN-343): uploads whose import
    found it, and built resumes that show it."""
    copy_group: str = ""
    """Shared by entries that are copies of one (`bank.copy_key`, KAN-440):
    two uploads that list one job hold two entries (ADR 0005), and All
    Experiences shows them as one row."""


class SkillCreate(BaseModel):
    name: Name
    group: Name | None = None


class SkillUpdate(BaseModel):
    """PATCH body. Only fields present in the JSON change."""

    name: Name | None = None
    group: Name | None = None


class SkillPlace(BaseModel):
    """One skill in `SkillOrder`: its id and the group it goes in (null: no
    group). The group is required, so a body that leaves it out never
    clears one."""

    id: UUID
    group: Name | None


class SkillOrder(BaseModel):
    """PUT body (KAN-816): the skills the Skills dialog lists, in their new
    order, each with its group. Each skill once."""

    skills: list[SkillPlace] = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def _each_once(self) -> "SkillOrder":
        if len({s.id for s in self.skills}) != len(self.skills):
            raise ValueError("Each skill can be listed once")
        return self


class DeleteMany(BaseModel):
    """Clear All's body (KAN-352): the entries or skills a section shows."""

    ids: list[UUID] = Field(min_length=1, max_length=500)


class SkillResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    group: str | None
    resume_ids: list[UUID] = []
    """The resumes that hold this skill, as an entry's `resume_ids`."""


class BankResume(BaseModel):
    """One resume in the Experiences view's resume table (KAN-343, KAN-361)."""

    id: UUID
    kind: Literal["uploaded", "base", "tailored"]
    name: str
    # A tailored resume's posting, "Backend Intern at Initech".
    posting: str | None = None
    # The resume the student starred, of either kind.
    primary: bool = False
    # When it was uploaded or made: the page opens on the newest when none
    # is starred.
    created_at: datetime.datetime
    # The table's date (KAN-361): a built resume's last edit, an upload's
    # upload time (Import Updated Resume resets it).
    edited_at: datetime.datetime


class BankResponse(BaseModel):
    """The whole bank: entries in section order, ongoing first and then
    newest, each with its bullets in order; skills by group, then name.
    `resumes` lists every uploaded, base and tailored resume (uploads, then
    base, then tailored, each newest first); only GET /bank fills it and the
    `resume_ids` (KAN-343)."""

    entries: list[EntryResponse]
    skills: list[SkillResponse]
    resumes: list[BankResume] = []
    # The sections the student named (KAN-498), oldest first. A custom
    # entry's `custom_section_id` is one of these.
    sections: list[CustomSectionResponse] = []


class DuplicateEntry(BaseModel):
    """The 409 body when a new entry matches one already in the bank."""

    detail: str
    duplicate: EntryResponse


class ImportRequest(BaseModel):
    """POST body for Import Again. Without a resume id, import reads the
    default resume, else the newest upload, as every upload is read: the
    model first, the parser behind it (KAN-732, ADR 0007)."""

    resume_id: UUID | None = None


class DraftEntry(EntryCreate):
    """One entry as an import read it, before the import writes it: the body
    POST /entries takes, with the GPA as a plain number."""

    gpa: float | None = None
    gpa_scale: float | None = None
    # A custom entry read from a heading the bank has no section for
    # (KAN-498): the section's name, which the import makes as the upload's
    # own, in place of an id no section has yet.
    section_name: Name | None = None

    @model_validator(mode="after")
    def _custom_has_section(self) -> "DraftEntry":
        if self.section is bank_section.custom and self.custom_section_id is None and self.section_name is None:
            raise ValueError("Pick the section this entry goes in")
        return self


class ImportResult(BaseModel):
    """What one import wrote into the bank: the upload's own reading, or an
    Import Again, each replacing what the upload owned (ADR 0005)."""

    # Entries and skills the reading found, written or not: 0 means it read
    # nothing, which "already in your bank" (nothing written) is not.
    found: int
    entries_added: int
    skills_added: int
    # Other uploads' rows the reading replaced: only an upload that confirms
    # a parse preview replaces any (KAN-372, ADR 0006).
    entries_replaced: int = 0
    skills_replaced: int = 0
    # Who read the resume: the model, or the heuristic parser behind it
    # (KAN-732, ADR 0007).
    read_by: Literal["parser", "model"] = "parser"
    # AI readings the student has left today; at 0 the parser reads.
    uses_left: int
    # What the resume's header filled on the profile, and offers (KAN-436)
    header: HeaderFill = HeaderFill()


class PreviewEntry(DraftEntry):
    # The other uploads' entries a confirm replaces (bank.upload_matches).
    replaces: list[UUID] = []


class PreviewSkill(BaseModel):
    name: str
    group: str | None = None
    replaces: list[UUID] = []


class PreviewDuplicate(BaseModel):
    """The student's upload with the same text (`routers/resumes.py`'s
    `text_hash`): confirming would answer 409."""

    resume_id: UUID
    name: str


class ResumePreview(BaseModel):
    """POST .../resumes/preview (KAN-372, ADR 0006): what a reading finds in
    a file, before anything is saved."""

    entries: list[PreviewEntry]
    skills: list[PreviewSkill]
    duplicate_of: PreviewDuplicate | None = None
    read_by: Literal["parser", "model"] = "parser"
    # The resume's lines no saved field holds, header block and headings
    # aside (KAN-897, `services/not_saved.py`), for the student to add by
    # hand. Shown only: a confirm never sends them back.
    not_saved: list[str] = []


class ImportResponse(ImportResult):
    resume_id: UUID
    filename: str | None


class ModelEntry(BaseModel):
    """One entry as the model reads it (KAN-222). Loose on purpose: one odd
    field must not throw away the whole reading. Each entry is then checked
    against the entry schema (`DraftEntry`) on its own, and dropped or
    trimmed there. No link: the model sees every URL as [link]."""

    section: bank_section
    title: str = ""
    organization: str | None = None
    organization_note: str | None = None
    location: str | None = None
    start_month: str | None = Field(None, description="YYYY-MM")
    end_month: str | None = Field(None, description="YYYY-MM")
    end_kind: entry_end_kind | None = None
    degree: str | None = None
    field_of_study: str | None = Field(None, description="the major alone")
    minors: list[str] = Field(default_factory=list, description="each minor's name")
    concentration: str | None = Field(None, description="with its word: Concentration in X")
    gpa: float | None = None
    gpa_scale: float | None = None
    coursework: list[str] = Field(default_factory=list)
    honors: str | None = None
    tools: list[str] = Field(default_factory=list)
    issuer: str | None = None
    award_date: str | None = Field(None, description="YYYY-MM")
    bullets: list[str] = Field(default_factory=list)

    @field_validator("coursework", "minors", "tools", "bullets", mode="before")
    @classmethod
    def _null_is_empty(cls, value: object) -> object:
        # Groq's gpt-oss sends coursework: null on a job; that is no courses,
        # not a reason to throw the reading away.
        return [] if value is None else value


class ModelSkill(BaseModel):
    name: str
    group: str | None = None


class ModelReading(BaseModel):
    """What the model must answer for model parsing, checked whole."""

    entries: list[ModelEntry]
    skills: list[ModelSkill] = Field(default_factory=list)

    @field_validator("skills", mode="before")
    @classmethod
    def _null_is_empty(cls, value: object) -> object:
        return [] if value is None else value


class ConfirmedReading(BaseModel):
    """A parse preview's reading, sent back as the `reading` form field of
    the upload that confirms it (KAN-732), so the confirm saves what the
    student saw without reading the file again: one AI reading per resume.
    Each entry passes the entry schema and each skill the catalog, as an
    Add does; a preview entry's `replaces` is ignored."""

    entries: list[DraftEntry] = Field(default_factory=list, max_length=200)
    skills: list[ModelSkill] = Field(default_factory=list, max_length=500)
    read_by: Literal["parser", "model"] = "parser"
