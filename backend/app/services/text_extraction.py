"""Resume text extraction: PDF and DOCX to plain text, and the links the
file holds behind its words beside it (KAN-896).

Pure business logic with no HTTP or database. Moved from routers/resumes.py
so the router stays the HTTP layer.
"""

import asyncio
import logging
import re
import statistics
import zipfile
from dataclasses import dataclass
from io import BytesIO

from app.services.pdf_links import MAX_LINKS, pdf_links
from app.services.pdf_spaces import gapped_words, join_split_words, restore_spaces
from app.utils.resume_parser import TextLink, count_sections

logger = logging.getLogger(__name__)

# Fragmented extraction sits at ~1 word per line; real resume text at 5+
MIN_MEDIAN_WORDS_PER_LINE = 3

PDF_MAGIC = b"%PDF"
DOCX_MAGIC = b"PK\x03\x04"
MAX_SIZE = 5 * 1024 * 1024


@dataclass(frozen=True)
class Extracted:
    """A file's text, and the links behind its words (KAN-896). The links
    travel beside the text, never in it: `raw_text` and its `text_hash`
    stay what they were, so no stored hash goes stale. Nothing stores the
    links; every read extracts the file again (upload, the preview, Import
    Updated Resume, Import Again), and a reading of the stored text alone
    has none."""

    text: str | None
    links: tuple[TextLink, ...] = ()


def extract_pdf_text(data: bytes) -> str | None:
    return extract_pdf(data).text


def extract_pdf(data: bytes) -> Extracted:
    """Extract text from PDF, picking between pypdf's two extraction modes.

    Layout mode rebuilds lines from glyph positions, so PDFs that place each
    word as its own text object (e.g. Google Docs exports) don't come out one
    word per line. But it reads straight across the page, so a two-column
    resume gets both columns merged into each line and its section headers
    buried mid-line. Plain mode follows content-stream order, which for those
    is column by column. Take plain when it exposes more section headers and
    isn't fragmented — one word per line puts body words like "experience"
    on lines of their own, where they count as headers.
    """
    from pypdf import PdfReader, PdfWriter
    try:
        pages = PdfReader(BytesIO(data)).pages
        if any(_hidden_text(p) for p in pages):
            # pypdf changes a page's content only on a writer's copy
            pages = PdfWriter(clone_from=BytesIO(data)).pages
            for page in pages:
                _drop_hidden_text(page)
        # the same gaps fix both modes' text (KAN-303, pdf_spaces.py)
        gaps = [gapped_words(p) for p in pages]
        layout = _join_pages(pages, "layout", gaps)
        plain = _join_pages(pages, "plain", gaps)
        # layout mode puts spaces inside kerned words, which plain reads whole
        layout = join_split_words(layout, plain)
    except Exception:
        logger.warning("PDF text extraction failed", exc_info=True)
        return Extracted(None)
    use_plain = (_median_words_per_line(plain) >= MIN_MEDIAN_WORDS_PER_LINE
                 and count_sections(plain) > count_sections(layout))
    text = repair_codes(plain if use_plain else layout) or None
    return Extracted(text, pdf_links(pages) if text else ())


# --- Characters a Word PDF stores under the wrong code (2026-12-01) ----------
#
# Some Word PDFs map a font's glyph numbers to the wrong characters, so the
# text reads "SƵƌgeƌǇ ;Ϯ ŵŽŶƚhƐͿ" for "Surgery (2 months)" and "761-ϵϯϱϱ"
# for "761-9355" (Calibri, through Word's own PDF export). Each code here
# stood for one character on the real resumes (KAN-954's set: 56, 64, 66),
# and none belongs in a US resume's text, but a real Greek letter might:
# the table is used only on a page with three of its codes or more.
_GLYPH_CODES = {
    **{chr(0x03EC + n): str(n) for n in range(10)},  # Ϭ to ϵ: the digits
    "Ǉ": "y", "Ƶ": "u", "ǁ": "w", "ǀ": "v", "ǆ": "x", "ǌ": "z", "ƌ": "r",
    "Ž": "o", "Ŷ": "n", "Ɛ": "s", "ƚ": "t", "ŵ": "m", "Ɖ": "p",
    "\u0355": ",", "\u0358": ".", "\u035b": "’", "\u035e": "“", "\u035f": "”",
    "\u037e": "(", "Ϳ": ")", "\u0374": "–", "\u02b9": "–", "Λ": "@", "ͻ": "•",
}
_GLYPH_CODE_RE = re.compile("[" + "".join(_GLYPH_CODES) + "]")
# Another Word export (Seton Hall's samples: 51, 52, 55, 58-62, 67-69) shifts
# its punctuation: "Children¶s", "³Top 100´", "20xx ± Present",
# "Association²Division". A letter, a pilcrow and a letter is no English
# text, so it marks the fault; only then do the others change.
_SHIFTED_MARK = re.compile(r"(?<=[A-Za-z])¶(?=[A-Za-z])")
# C1 control characters, which some PDFs leave where a bullet was drawn
_C1_RE = re.compile("[\x80-\x9f]")
# Word's Wingdings bullet read as a letter: "x  Taught full-day..." (16 Seton
# Hall samples), a line at a time; three or more on a page mark the fault
_GLYPH_BULLET_RE = re.compile(r"(?m)^[xo](?=\s{2,}\S)")


def repair_codes(text: str) -> str:
    """`text` with the characters a Word PDF stored under the wrong codes put
    back, where the text shows the fault."""
    text = _C1_RE.sub("•", text)
    if len(_GLYPH_BULLET_RE.findall(text)) >= 3:
        text = _GLYPH_BULLET_RE.sub("•", text)
    if len(set(_GLYPH_CODE_RE.findall(text))) >= 3:
        text = _GLYPH_CODE_RE.sub(lambda m: _GLYPH_CODES[m.group()], text)
    if _SHIFTED_MARK.search(text):
        text = _SHIFTED_MARK.sub("’", text)
        text = re.sub(r"³([^´\n]{1,80})´", r"“\1”", text)
        text = text.replace(" ± ", " – ")
        text = re.sub(r"(?<=[A-Za-z])²(?=[A-Z])", "—", text)
    return text


# --- Text drawn invisible beside the visible text (2026-12-01) ---------------
#
# An accessibility tool ("Recite Me PDF Remediator", three of Xavier's
# samples) wrote the page's text a second time in render mode 3, invisible,
# in another order. Both modes read it, so a one-page resume came out at
# 15,000 to 19,000 characters with every line twice and garbled, near the
# model's 20,000-character cap. A scanned page's OCR text is invisible too,
# over the picture, and is all the text it has: invisible text goes only
# from a page that also shows this much text.
_HIDDEN_RE = re.compile(rb"\b3\s+Tr\b")
_VISIBLE_ENOUGH = 200
_SHOWS = {b"Tj", b"TJ", b"'", b'"'}


def _shown_chars(operands) -> int:
    """About how many characters one text-showing operator draws."""
    total = 0
    for operand in operands:
        items = operand if isinstance(operand, list) else [operand]
        total += sum(len(i) for i in items if isinstance(i, (bytes, str)))
    return total


def _hidden_text(page) -> bool:
    """Whether a page sets text to be drawn invisible anywhere."""
    contents = page.get_contents()
    return contents is not None and bool(_HIDDEN_RE.search(contents.get_data()))


def _drop_hidden_text(page) -> None:
    """Take the text a writer's page draws invisible out of its content, in
    memory, when the page also draws enough visible text. Text in a Form
    XObject is left as it is."""
    from pypdf.generic import ContentStream

    if not _hidden_text(page):
        return
    contents = page.get_contents()
    stream = ContentStream(contents, page.pdf)
    mode, saved, kept, visible = 0, [], [], 0
    for operands, op in stream.operations:
        if op == b"q":
            saved.append(mode)
        elif op == b"Q":
            mode = saved.pop() if saved else 0
        elif op == b"Tr" and operands:
            mode = int(operands[0])
        elif op in _SHOWS:
            if mode == 3:
                # ' and " also move to the next line: keep the move
                if op in (b"'", b'"'):
                    kept.append(([], b"T*"))
                continue
            visible += _shown_chars(operands)
        kept.append((operands, op))
    if visible >= _VISIBLE_ENOUGH:
        stream.operations = kept
        page.replace_contents(stream)


def _median_words_per_line(text: str) -> float:
    counts = [len(line.split()) for line in text.splitlines() if line.strip()]
    return statistics.median(counts) if counts else 0


def _join_pages(pages, mode: str, gaps: list) -> str:
    return _tidy_lines("\n".join(restore_spaces(p.extract_text(extraction_mode=mode) or "", glued)
                                 for p, glued in zip(pages, gaps)))


def _tidy_lines(text: str) -> str:
    text = text.replace("\x00", "")  # Postgres text/jsonb rejects NUL bytes
    # PDF layout mode pads columns with runs of spaces, and Word separates
    # them with tabs. Turn each gap into two spaces rather than one, because
    # the parser uses that gap to tell a right-aligned location apart from
    # the title before it.
    lines = (re.sub(r"[ \t]{2,}|\t", "  ", line).strip() for line in text.splitlines())
    return "\n".join(lines).strip()


def extract_docx_text(data: bytes) -> str | None:
    return extract_docx(data).text


def extract_docx(data: bytes) -> Extracted:
    from docx import Document
    links: list[TextLink] = []
    try:
        lines = list(_docx_lines(Document(BytesIO(data)), links))
    except Exception:
        logger.warning("DOCX text extraction failed", exc_info=True)
        return Extracted(None)
    text = _tidy_lines("\n".join(lines)) or None
    return Extracted(text, tuple(links[:MAX_LINKS]) if text else ())


def _docx_lines(container, links: list[TextLink]):
    """Paragraph and table text in document order. Resume templates often lay
    out headers with tables, which `Document.paragraphs` skips entirely.
    Each paragraph's hyperlinks go into `links`, with the line it reads as."""
    from docx.table import Table
    for block in container.iter_inner_content():
        if not isinstance(block, Table):
            line = _docx_paragraph_text(block)
            _docx_links(block, line, links)
            yield line
            continue
        for row in block.rows:
            # Merged cells appear once per grid column they span
            cells = list({id(c._tc): c for c in row.cells}.values())
            texts = [c.text.strip() for c in cells]
            if all("\n" not in t for t in texts):
                # Single-line cells read as one row: "Company | Dates"
                line = "  ".join(t for t in texts if t)
                for cell in cells:
                    for paragraph in cell.paragraphs:
                        _docx_links(paragraph, line, links)
                yield line
            else:
                for cell in cells:
                    yield from _docx_lines(cell, links)


def _docx_links(paragraph, line: str, links: list[TextLink]) -> None:
    """A Word hyperlink's address and words (KAN-896). One to a place in
    the document (no address) is left out."""
    for hyperlink in paragraph.hyperlinks:
        if not hyperlink.address:
            continue
        link = TextLink.of(hyperlink.url, hyperlink.text, line)
        if link is not None and link not in links:
            links.append(link)


def _docx_paragraph_text(paragraph) -> str:
    # Word stores list bullets as numbering properties, not characters, so
    # `text` has none — restore one so the parser can tell bullets apart from
    # entry headers. Numbering comes from the paragraph or its style.
    ppr = paragraph._p.pPr
    is_list = (ppr is not None and ppr.numPr is not None) or (
        paragraph.style is not None and paragraph.style.name.startswith("List"))
    return f"• {paragraph.text}" if is_list and paragraph.text.strip() else paragraph.text


def is_docx(data: bytes) -> bool:
    """DOCX is a ZIP containing [Content_Types].xml with a Word content type.
    Tightens the check around file type"""
    try:
        with zipfile.ZipFile(BytesIO(data)) as z:
            if "[Content_Types].xml" not in z.namelist():
                return False
            ct = z.read("[Content_Types].xml").decode("utf-8", errors="ignore")
            return "wordprocessingml" in ct
    except zipfile.BadZipFile:
        return False


class UploadRejected(Exception):
    """The upload failed size or type validation."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


async def read_upload(file) -> tuple[bytes, str, str]:
    """Size and type checks for an upload. Returns the bytes,
    extension and MIME type. Raises UploadRejected on failure."""
    # check size metadata
    if file.size is not None and file.size > MAX_SIZE:
        raise UploadRejected("File must be under 5 MB", 413)

    contents = await file.read(MAX_SIZE + 1)

    if len(contents) > MAX_SIZE:
        raise UploadRejected("File must be under 5 MB", 413)

    # validate magic bytes — content_type is client-supplied and untrustworthy
    if contents.startswith(PDF_MAGIC):
        return contents, ".pdf", "application/pdf"
    if contents.startswith(DOCX_MAGIC) and is_docx(contents):
        return contents, ".docx", (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    raise UploadRejected("Only PDF and DOCX files are accepted")


async def extract(contents: bytes, ext: str) -> Extracted:
    """Dispatch to the right extractor in a thread."""
    fn = extract_pdf if ext == ".pdf" else extract_docx
    return await asyncio.to_thread(fn, contents)
