'''
The Word file (KAN-207): one plain python-docx layout from the same view and
the same field text as the PDF (fields.py), on a Letter page. It is for job
applications that require Word, not a copy of Jake's look: one font, bold
headings, a tab stop for dates, built-in bullet paragraphs. Not stdlib, so
the Tectonic build script never imports it.
'''

import io

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

from app.services.resume_render import (
    DEFAULT_PAGE,
    HeaderIdentity,
    PageSettings,
    printed_order,
    shown_header,
)
from app.services.resume_render.fields import (
    SECTION_LABELS,
    SKILLS_LABEL,
    TWO_ROW,
    US_CITIZEN,
    degree_leads,
    details,
    heading,
    heading_fields,
    link_text,
    one_row,
    phone_text,
    skill_lines,
    title_link,
)
from app.services.resume_view import ResumeView, ViewEntry

PAGE_WIDTH = Inches(8.5)
PAGE_HEIGHT = Inches(11)
MARGIN = Inches(0.6)
TEXT_WIDTH = PAGE_WIDTH - 2 * MARGIN


def _paragraph(doc, *, space_after: float = 0, align=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.space_before = Pt(0)
    if align is not None:
        p.alignment = align
    return p


def _linked(run, url: str) -> None:
    '''`run` made a link to `url`, in its own look: python-docx has no call
    for it, so the run moves into a w:hyperlink naming an external
    relationship.'''
    paragraph = run._parent
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), paragraph.part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True))
    run._r.addprevious(link)
    link.append(run._r)


def _row(
    doc, left: str, right: str, *, bold: bool = False, italic: bool = False, tag: str = "", link: str | None = None,
) -> None:
    '''One heading row: text on the left, a right-aligned tab for the right.
    `link` makes the left text a link, as the PDF's title is (KAN-892).'''
    p = _paragraph(doc)
    p.paragraph_format.tab_stops.add_tab_stop(TEXT_WIDTH, WD_TAB_ALIGNMENT.RIGHT)
    run = p.add_run(left)
    run.bold, run.italic = bold, italic
    if link:
        _linked(run, link)
    if tag:
        p.add_run(" | ")
        p.add_run(tag).italic = True
    if right:
        p.add_run("\t" + right).italic = italic


def _rule_below(paragraph) -> None:
    # A bottom border, the plain stand-in for Jake's \titlerule
    border = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    for key, value in (("w:val", "single"), ("w:sz", "6"), ("w:space", "1"), ("w:color", "000000")):
        bottom.set(qn(key), value)
    border.append(bottom)
    paragraph._p.get_or_add_pPr().append(border)


def _section_heading(doc, label: str) -> None:
    p = _paragraph(doc, space_after=2)
    p.paragraph_format.space_before = Pt(8)
    run = p.add_run(label.upper())
    run.bold = True
    run.font.size = Pt(12)
    _rule_below(p)


def _entry(doc, entry: ViewEntry, page: PageSettings) -> None:
    h = heading(entry, page.date_format, page.education_first)
    kinds = heading_fields(entry.section, degree_leads(entry, page.education_first))
    if entry.section in TWO_ROW and (rights := one_row(h, kinds)) is not None:
        # One row, as the PDF prints it (KAN-503): the place, then the dates
        _row(doc, h.title, " | ".join(getattr(h, name) for name in rights), bold=True)
    elif entry.section in TWO_ROW:
        _row(doc, h.title, h.right, bold=True)
        _row(doc, h.subtitle, h.subright, italic=True)
    else:
        _row(doc, h.title, h.right, bold=True, tag=h.tag, link=title_link(entry))
        if h.subtitle:
            # A project's tools, on their own line as the PDF prints them
            _row(doc, h.subtitle, "", italic=True)
    for text in [line for _, line in details(entry)] + [b.text for b in entry.bullets]:
        p = doc.add_paragraph(text, style="List Bullet")
        p.paragraph_format.space_after = Pt(0)
    doc.paragraphs[-1].paragraph_format.space_after = Pt(4)


def render_docx(view: ResumeView, identity: HeaderIdentity, page: PageSettings = DEFAULT_PAGE) -> bytes:
    identity = shown_header(identity, page)
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = PAGE_WIDTH, PAGE_HEIGHT
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(section, side, MARGIN)
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)

    name = _paragraph(doc, align=WD_ALIGN_PARAGRAPH.CENTER).add_run(identity.name)
    name.bold = True
    name.font.size = Pt(20)
    contact = (
        ([US_CITIZEN] if identity.us_citizen else [])
        + [x for x in (identity.phone and phone_text(identity.phone), identity.email, identity.location) if x]
        + [link_text(u) for _, u in identity.links]
    )
    if contact:
        _paragraph(doc, space_after=4, align=WD_ALIGN_PARAGRAPH.CENTER).add_run(" | ".join(contact))
    if identity.extra:
        _paragraph(doc, space_after=4, align=WD_ALIGN_PARAGRAPH.CENTER).add_run(identity.extra)

    by_name = {section.section: section for section in view.sections}
    for name in printed_order(page.section_order, view.sections):
        if name == "skills" and view.skills:
            _section_heading(doc, SKILLS_LABEL)
            for label, skills in skill_lines(view.skills):
                p = _paragraph(doc)
                if label:
                    p.add_run(f"{label}: ").bold = True
                p.add_run(", ".join(s.name for s in skills))
        elif name in by_name:
            section = by_name[name]
            if section.layout == "lines":
                # A Lines section (KAN-498): plain lines, no heading, no dot
                lines = [b.text for entry in section.entries for b in entry.bullets]
                if lines:
                    _section_heading(doc, section.label or name)
                for text in lines:
                    _paragraph(doc).add_run(text)
                continue
            _section_heading(doc, section.label or SECTION_LABELS[name])
            for entry in section.entries:
                _entry(doc, entry, page)

    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()
