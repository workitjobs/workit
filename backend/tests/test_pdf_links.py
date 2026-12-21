"""KAN-896: the links behind a PDF's words.

A resume shows a link as a word ("GitHub", a project's name), and the address
is only in the page's link annotation, which text extraction never read. Two
kinds of PDF here: hand-built ones, each one way of placing a link (they run
everywhere), and made-up resumes in Jake's template compiled by Tectonic, as
WorkIt's own PDFs are (they skip without Tectonic and fail in CI). The
Tectonic ones also check pypdf's private text state that `pdf_links` reads,
as `tests/test_pdf_spaces.py` does. Every name and address is made up."""
import os
import re
import uuid
from io import BytesIO

import pytest
from pypdf import PdfReader

from app.services import pdf_links
from app.services.bank_import import read_resume
from app.services.header_fill import plan
from app.services.resume_render import (
    HeaderIdentity,
    TectonicUnavailable,
    compile_pdf,
    jakes_document,
    render,
)
from app.services.resume_view import ResumeView, ViewBullet, ViewEntry, ViewSection
from app.services.text_extraction import extract_pdf
from app.utils.resume_parser import TextLink, read_header

pytestmark = pytest.mark.anyio

SIZE = 10
SPACE, GLYPH = 278, 556  # Helvetica-like widths, 1/1000 em
CHAR, GAP = GLYPH * SIZE / 1000, SPACE * SIZE / 1000  # in points
GITHUB = "https://github.com/jordanrivera-demo"
LINKEDIN = "https://www.linkedin.com/in/jordan-rivera-demo/"


def _font() -> str:
    widths = " ".join(str(SPACE if c == 32 else GLYPH) for c in range(32, 127))
    return (f"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /FirstChar 32 "
            f"/LastChar 126 /Widths [{widths}] /Encoding /WinAnsiEncoding >>")


def _pdf(stream: str, annots: list[str] = ()) -> bytes:
    """One page with font /F1 and these annotation dictionaries."""
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        ("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> "
         f"/Contents 5 0 R /Annots [{' '.join(f'{6 + i} 0 R' for i in range(len(annots)))}] >>"),
        _font(),
        f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
        *annots,
    ]
    out = BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objs, 1):
        offsets.append(out.tell())
        out.write(f"{i} 0 obj\n{body}\nendobj\n".encode())
    xref = out.tell()
    out.write(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets:
        out.write(f"{off:010d} 00000 n \n".encode())
    out.write(f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return out.getvalue()


def _link(url: str, x0: float, x1: float, y: float = 700) -> str:
    """A link annotation over x0..x1 on the line whose baseline is y, as
    LaTeX and Word draw one: from below the baseline to above the letters."""
    return (f"<< /Type /Annot /Subtype /Link /Rect [{x0:.2f} {y - 3} {x1:.2f} {y + 9}] /Border [0 0 0] "
            f"/A << /S /URI /URI ({url}) >> >>")


def _at(prefix: str) -> float:
    """Where a word starts after `prefix`, on a line set at x = 72."""
    return 72 + sum(GAP if c == " " else CHAR for c in prefix)


def _links(data: bytes) -> list[TextLink]:
    return pdf_links.page_links(PdfReader(BytesIO(data)).pages[0])


CONTACT = "555-0142 | GitHub | LinkedIn"


def test_a_link_inside_one_run_reads_the_words_under_it():
    # Word and Google Docs set a whole line as one run: each word's place
    # comes from the font's widths
    github, linkedin = _at("555-0142 | "), _at("555-0142 | GitHub | ")
    data = _pdf(f"BT /F1 {SIZE} Tf 72 700 Td ({CONTACT}) Tj ET", [
        _link(GITHUB, github, github + 6 * CHAR),
        _link(LINKEDIN, linkedin, linkedin + 8 * CHAR),
    ])
    assert _links(data) == [TextLink(GITHUB, "GitHub", CONTACT), TextLink(LINKEDIN, "LinkedIn", CONTACT)]


def test_a_word_split_at_its_kerns_is_one_word():
    # pdfTeX breaks a word into runs at its kerns ("Git" + "lytics")
    end = 72 + 9 * CHAR - 0.2
    data = _pdf(f"BT /F1 {SIZE} Tf 72 700 Td [(Git) 20 (lytics)] TJ ( | Python, Flask) Tj ET",
                [_link(f"{GITHUB}/gitlytics", 72, end)])
    assert _links(data) == [TextLink(f"{GITHUB}/gitlytics", "Gitlytics", "Gitlytics | Python, Flask")]


def test_a_link_reads_only_its_own_line():
    data = _pdf(f"BT /F1 {SIZE} Tf 72 700 Td (Projects) Tj 0 -14 Td (Gitlytics | Demo) Tj ET",
                [_link("https://gitlytics.example.dev", _at("Gitlytics | "), _at("Gitlytics | Demo"), y=686)])
    assert _links(data) == [TextLink("https://gitlytics.example.dev", "Demo", "Gitlytics | Demo")]


def test_links_no_reader_keeps_are_left_out():
    words = f"BT /F1 {SIZE} Tf 72 700 Td ({CONTACT}) Tj ET"
    to_page = ("<< /Type /Annot /Subtype /Link /Rect [72 697 116 709] /Dest [3 0 R /XYZ 0 792 0] >>")
    data = _pdf(words, [
        to_page,  # a jump inside the document
        _link("tel:5550142", 72, 116),
        _link("javascript:void(0)", 72, 116),
        _link(GITHUB, 400, 450),  # over nothing
    ])
    assert _links(data) == []
    # A bare "www." address is a web page
    assert _links(_pdf(words, [_link("www.jordanrivera.dev", 72, 116)]))[0].url == "https://www.jordanrivera.dev"


def test_a_pdf_with_no_links_reads_as_before_and_is_never_walked(monkeypatch):
    walked = []
    real = pdf_links._runs
    monkeypatch.setattr(pdf_links, "_runs", lambda page: walked.append(page) or real(page))
    stream = f"BT /F1 {SIZE} Tf 72 700 Td (Projects) Tj 0 -14 Td ({CONTACT}) Tj ET"
    plain = extract_pdf(_pdf(stream))
    assert (plain.links, walked) == ((), [])

    # The same page with links has the same text, so its hash is the same
    linked = extract_pdf(_pdf(stream, [_link(GITHUB, _at("555-0142 | "), _at("555-0142 | GitHub"), y=686)]))
    assert linked.text == plain.text
    assert [link.words for link in linked.links] == ["GitHub"]


# --- made-up resumes in Jake's template, compiled by Tectonic -------------------------

HEADER = r"""
\begin{center}
    \textbf{\Huge \scshape Jordan Rivera} \\ \vspace{1pt}
    \small 555-0142 $|$ \href{mailto:jordan@example.com}{\underline{jordan@example.com}} $|$
    \href{https://www.linkedin.com/in/jordan-rivera-demo/}{\underline{LinkedIn}} $|$
    \href{https://github.com/jordanrivera-demo}{\underline{GitHub}} $|$
    \href{https://jordanrivera.dev}{\underline{Portfolio}}
\end{center}
"""

BODY = r"""
\section{Education}
  \resumeSubHeadingListStart
    \resumeSubheading{Riverside State University}{Riverside, CA}{Bachelor of Science in Computer Science}{Aug. 2022 -- May 2026}
  \resumeSubHeadingListEnd
\section{Projects}
    \resumeSubHeadingListStart
      \resumeProjectHeading
          {\textbf{GITLYTICS} $|$ \emph{Python, Flask, React}}{June 2025 -- Present}
          \resumeItemListStart
            \resumeItem{Built a dashboard that charts commit activity for Lakeside Labs teams}
          \resumeItemListEnd
      \resumeProjectHeading
          {\textbf{Budget Buddy} $|$ \emph{TypeScript, Firebase} DEMO}{Jan. 2025}
          \resumeItemListStart
            \resumeItem{Tracked spending for 40 student testers at Signal Lab}
          \resumeItemListEnd
      \resumeProjectHeading
          {\textbf{Line Robot} $|$ \emph{C++, Arduino}}{Sep. 2024}
          \resumeItemListStart
            \resumeItem{Wrote a PID loop for a maze robot}
          \resumeItemListEnd
    \resumeSubHeadingListEnd
"""
LINKED = BODY.replace("GITLYTICS", r"\href{https://github.com/jordanrivera-demo/gitlytics}{Gitlytics}").replace(
    "DEMO", r"$|$ \href{https://budgetbuddy.example.app}{\underline{Demo}}")
UNLINKED = BODY.replace("GITLYTICS", "Gitlytics").replace("DEMO", r"$|$ \underline{Demo}")
# The same header with each \href's words left as they print
UNLINKED_HEADER = re.sub(r"\\href\{[^}]*\}\{(\\underline\{[^}]*\})\}", r"\1", HEADER)


def _compiled(body: str) -> bytes:
    try:
        return compile_pdf(jakes_document(body))
    except TectonicUnavailable as exc:
        if os.environ.get("CI"):
            raise
        pytest.skip(f"tectonic not set up ({exc}); run python3 scripts/fetch_tectonic.py")


async def test_a_resume_with_linked_words_saves_each_project_link_and_fills_the_header():
    read = extract_pdf(_compiled(HEADER + LINKED))
    contact = "555-0142 | jordan@example.com | LinkedIn | GitHub | Portfolio"
    assert read.links == (
        TextLink("mailto:jordan@example.com", "jordan@example.com", contact),
        TextLink(LINKEDIN, "LinkedIn", contact),
        TextLink(GITHUB, "GitHub", contact),
        TextLink("https://jordanrivera.dev", "Portfolio", contact),
        TextLink(f"{GITHUB}/gitlytics", "Gitlytics", "Gitlytics | Python, Flask, React June 2025 – Present"),
        TextLink("https://budgetbuddy.example.app", "Demo", "Budget Buddy | TypeScript, Firebase | Demo Jan. 2025"),
    )

    # Each project shown as a linked word takes its link; one with none stays without
    reading = await read_resume(read.text, links=read.links)
    projects = {e.title: e.link for e in reading.entries if e.section == "projects"}
    assert projects == {
        "Gitlytics": f"{GITHUB}/gitlytics", "Budget Buddy": "https://budgetbuddy.example.app", "Line Robot": None}
    # "| Demo" was the link's words, not the name's: off it comes, and the
    # tools it hid ("| TypeScript, Firebase |" read as a subtitle) are tools
    budget = next(e for e in reading.entries if e.title == "Budget Buddy")
    assert budget.tools == ["TypeScript", "Firebase"]
    assert ("TypeScript", None) in reading.skills

    # The header's linked words fill the profile's links, and are no longer
    # free text on the Additional line
    header = read_header(read.text, read.links)
    assert (header.linkedin, header.github, header.links, header.text) == (
        LINKEDIN, GITHUB, ("https://jordanrivera.dev",), ())
    assert plan({}, header).added == {
        "contact_email": "jordan@example.com", "linkedin_url": LINKEDIN, "github_url": GITHUB,
        "portfolio_url": "https://jordanrivera.dev",
    }


async def test_the_same_resume_with_no_links_reads_as_before():
    assert "href" not in UNLINKED_HEADER + UNLINKED
    linked, unlinked = extract_pdf(_compiled(HEADER + LINKED)), extract_pdf(_compiled(UNLINKED_HEADER + UNLINKED))
    # The text and so its hash are the same, links or none
    assert (unlinked.text, unlinked.links) == (linked.text, ())
    reading = await read_resume(unlinked.text)
    assert [e.link for e in reading.entries if e.section == "projects"] == [None, None, None]
    assert read_header(unlinked.text).text == ("LinkedIn", "GitHub", "Portfolio")


async def test_workits_own_pdf_reads_each_link_once_and_its_address_is_no_title():
    # WorkIt prints the header's links and a project's address as text and
    # links each, so the text already holds every address. The address after
    # the project's "|" is its link's words, so it comes off the title, which
    # the parser read as "Gitlytics | github.com/...", and is no Context, with
    # the file's links or without them (`_split_fields`)
    entry = ViewEntry(uuid.uuid4(), "projects", "Gitlytics", link=f"{GITHUB}/gitlytics", tools=("Python", "Flask"),
                      bullets=(ViewBullet(uuid.uuid4(), "Built a dashboard for Lakeside Labs teams"),))
    identity = HeaderIdentity(name="Jordan Rivera", email="jordan@example.com", phone="555-555-0142",
                              links=(("linkedin_url", LINKEDIN), ("github_url", GITHUB)))
    try:
        pdf = render(ResumeView(sections=(ViewSection("projects", (entry,)),)), identity, "jakes").pdf
    except TectonicUnavailable as exc:
        if os.environ.get("CI"):
            raise
        pytest.skip(f"tectonic not set up ({exc}); run python3 scripts/fetch_tectonic.py")
    read = extract_pdf(pdf)
    assert {link.url for link in read.links} >= {LINKEDIN, GITHUB, f"{GITHUB}/gitlytics"}
    assert read_header(read.text, read.links) == read_header(read.text)
    [with_links], [without] = (await read_resume(read.text, links=read.links)).entries, (await read_resume(read.text)).entries
    for read_as in (without, with_links):
        assert (read_as.title, read_as.organization, read_as.link) == (
            "Gitlytics", None, "github.com/jordanrivera-demo/gitlytics")
