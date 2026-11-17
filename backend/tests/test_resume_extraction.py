"""DOCX text extraction: what python-docx's `paragraphs` alone loses."""
from io import BytesIO

from docx import Document

from app.services.text_extraction import extract_docx_text as _extract_docx_text


def _docx_bytes(doc) -> bytes:
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_word_bullets_become_bullet_characters():
    # Word stores bullets as numbering properties, so `text` has no glyph
    doc = Document()
    doc.add_paragraph("Built things that scaled.", style="List Bullet")
    assert _extract_docx_text(_docx_bytes(doc)) == "• Built things that scaled."


def test_table_rows_are_read_in_document_order():
    doc = Document()
    doc.add_paragraph("EXPERIENCE")
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Acme Corp"
    table.cell(0, 1).text = "Jan 2023 - Present"
    doc.add_paragraph("Backend Engineer")
    assert _extract_docx_text(_docx_bytes(doc)).splitlines() == [
        "EXPERIENCE",
        "Acme Corp  Jan 2023 - Present",
        "Backend Engineer",
    ]


def test_tabs_become_two_space_column_gaps():
    # The parser reads a 2+ space gap as a column break (e.g. before a location)
    doc = Document()
    doc.add_paragraph("Software Engineer\t\tBrooklyn, NY")
    assert _extract_docx_text(_docx_bytes(doc)) == "Software Engineer  Brooklyn, NY"


def _hyperlink(paragraph, text: str, url: str | None = None, anchor: str | None = None) -> None:
    """A Word hyperlink on `text`: to `url`, or to a bookmark (`anchor`)."""
    from docx.opc.constants import RELATIONSHIP_TYPE
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    link = OxmlElement("w:hyperlink")
    if url:
        link.set(qn("r:id"), paragraph.part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True))
    if anchor:
        link.set(qn("w:anchor"), anchor)
    run, words = OxmlElement("w:r"), OxmlElement("w:t")
    words.text = text
    run.append(words)
    link.append(run)
    paragraph._p.append(link)


def test_word_hyperlinks_come_beside_the_text_with_their_line():
    # KAN-896: a Word resume links words too ("GitHub", a project's name)
    from app.services.text_extraction import extract_docx
    from app.utils.resume_parser import TextLink

    doc = Document()
    doc.add_paragraph("Jordan Rivera")
    contact = doc.add_paragraph("jordan@example.com | ")
    _hyperlink(contact, "GitHub", "https://github.com/jordanrivera-demo")
    contact.add_run(" | ")
    _hyperlink(contact, "Top", anchor="_top")  # a place in the document: no address
    doc.add_paragraph("PROJECTS")
    row = doc.add_table(rows=1, cols=2).rows[0]
    _hyperlink(row.cells[0].paragraphs[0], "Gitlytics", "https://github.com/jordanrivera-demo/gitlytics")
    row.cells[1].text = "June 2025"

    read = extract_docx(_docx_bytes(doc))
    assert read.text == "Jordan Rivera\njordan@example.com | GitHub | Top\nPROJECTS\nGitlytics  June 2025"
    assert read.links == (
        TextLink("https://github.com/jordanrivera-demo", "GitHub", "jordan@example.com | GitHub | Top"),
        TextLink("https://github.com/jordanrivera-demo/gitlytics", "Gitlytics", "Gitlytics June 2025"),
    )
    # A file with no hyperlinks has none
    assert extract_docx(_docx_bytes(Document())).links == ()
