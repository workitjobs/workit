"""Read the links behind a PDF's words (KAN-896).

A resume often shows a link as a word: "GitHub", "LinkedIn", a project's
name. The address is then only in the page's link annotation (a /Link with a
/URI action and a /Rect, its rectangle on the page), never in the text pypdf
extracts, so the reading lost it.

`page_links` reads each such annotation and finds the words under its
rectangle by position, from the same walk of the page's text runs
`pdf_spaces` makes (pypdf's layout-mode text state, a private API that
`tests/test_pdf_links.py` checks with real PDFs). Each link comes back with
the words under it and the whole line it sits on: the readers match those to
the extracted text by words, since the text keeps no positions. The text
itself never changes.

A page with no link annotations is never walked, so it reads as before.
"""
from dataclasses import dataclass

from app.services.pdf_spaces import BASELINE_EM, GAP_EM, _runs
from app.utils.resume_parser import TextLink

# The most links read from one file: a resume holds a handful
MAX_LINKS = 100
# Words whose baselines are this share of an em apart or less are one line
# (a bold title and its dates share a baseline at two sizes)
LINE_EM = 0.3
# A word's middle sits about this share of an em above its baseline
MIDDLE_EM = 0.3


@dataclass
class _Word:
    text: str
    x0: float
    x1: float
    y: float  # baseline
    em: float


def page_links(page) -> list[TextLink]:
    """The page's web and email links in reading order, each with the words
    its rectangle covers and the line they sit on. Empty when the page has
    none, or its annotations or text can't be read: links are best-effort."""
    try:
        boxes = _link_boxes(page)
        if not boxes:
            return []
        lines = _lines(_words(_runs(page)))
    except Exception:  # an odd annotation or content stream never fails the upload
        return []
    found: list[TextLink] = []
    for url, box in boxes:
        covered = [(line, [w for w in line if _inside(w, box)]) for line in lines]
        covered = [(line, words) for line, words in covered if words]
        if not covered:
            continue  # a rectangle over an image or nothing: no words to place it by
        words = " ".join(w.text for _, ws in covered for w in ws)
        link = TextLink.of(url, words, " ".join(w.text for w in covered[0][0]))
        if link is not None and link not in found:
            found.append(link)
    return found


def _link_boxes(page) -> list[tuple[object, tuple[float, float, float, float]]]:
    """Each /Link annotation with a /URI action: its address and rectangle,
    top to bottom, then left to right."""
    annots = page.get("/Annots")
    boxes = []
    for ref in (annots.get_object() if annots is not None else None) or []:
        annot = ref.get_object()
        if annot.get("/Subtype") != "/Link" or "/A" not in annot or "/Rect" not in annot:
            continue
        action = annot["/A"].get_object()
        if action.get("/S") != "/URI" or "/URI" not in action:
            continue
        x0, y0, x1, y1 = (float(v) for v in annot["/Rect"])
        boxes.append((action["/URI"], (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))))
    return sorted(boxes, key=lambda b: (-b[1][3], b[1][0]))


def _shown(font, char: str) -> str:
    """The text one raw character code of a run stands for, decoded as
    pypdf decodes the run. pypdf measures the raw codes and reads the
    decoded ones (6.21.4; before, one string served both)."""
    if not isinstance(font.encoding, str):
        char = font.encoding.get(ord(char), char)
    return font.character_map.get(char, char)


def _glyphs(run):
    """Each character of a run with where it starts and ends across the
    page, measured by the font's own widths as pypdf measures the run."""
    coded = isinstance(run.value, bytes)
    chars = run._raw_chars if coded else run.text
    x, scale = run.tx, run.transform[0]
    for char in chars:
        width = run.word_tx(char) * scale
        yield (_shown(run.font, char) if coded else char), x, x + width
        x += width


def _words(runs) -> list[_Word]:
    """The page's words with their places. A space character, a gap of
    GAP_EM or more, a jump back or a new baseline ends a word; pdfTeX's runs
    split at kerns ("Git" + "lytics") join into one."""
    words: list[_Word] = []
    word: _Word | None = None
    last = None  # (where the last character ended, its baseline)
    for run in runs:
        if not run.text or run.rotated or run.transform[0] <= 0:
            continue
        em = run.font_height
        for piece, x0, x1 in _glyphs(run):
            if not piece.strip():
                word = None
            elif (word is None or last is None or abs(run.ty - last[1]) > BASELINE_EM * em
                  or abs(x0 - last[0]) >= GAP_EM * em):
                word = _Word(piece, x0, x1, run.ty, em)
                words.append(word)
            else:
                word.text += piece
                word.x1 = max(word.x1, x1)
            last = (x1, run.ty)
    return words


def _lines(words: list[_Word]) -> list[list[_Word]]:
    """Words grouped by baseline, top to bottom, each line left to right."""
    lines: list[list[_Word]] = []
    for word in sorted(words, key=lambda w: -w.y):
        if lines and abs(lines[-1][0].y - word.y) <= LINE_EM * max(word.em, lines[-1][0].em):
            lines[-1].append(word)
        else:
            lines.append([word])
    return [sorted(line, key=lambda w: w.x0) for line in lines]


def _inside(word: _Word, box: tuple[float, float, float, float]) -> bool:
    """The word's middle is inside the rectangle."""
    x0, y0, x1, y1 = box
    return x0 <= (word.x0 + word.x1) / 2 <= x1 and y0 <= word.y + MIDDLE_EM * word.em <= y1


def pdf_links(pages) -> tuple[TextLink, ...]:
    """Every page's links, in page order, each once, at most MAX_LINKS."""
    found: list[TextLink] = []
    for page in pages:
        found += [link for link in page_links(page) if link not in found]
    return tuple(found[:MAX_LINKS])
