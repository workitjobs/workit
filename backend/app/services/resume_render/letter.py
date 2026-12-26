'''
A cover letter as a PDF (KAN-766): the student's name and contact line, as
their resume prints them, over the letter's own words, in Jake's type on 1in
margins. The heading is the one WorkIt for Mac's and the extension's letters
have (apply-agent/src/apply/cover_letter.py, the extension's letter-pdf.js).
It is not a copy of the file an employer got: the Mac app also prints the
date, the company and the role, and the extension's is in Helvetica.

Like jakes.py, every piece of the student's text goes through escape().
'''

import re
from dataclasses import replace

from app.services.resume_render import (
    HeaderIdentity,
    PageSettings,
    Rendered,
    _compiled,
    escape,
    jakes_document,
    pdf_title,
)
from app.services.resume_render.jakes import _header

PAGE = PageSettings(side_margin=1.0, top_margin=1.0)
# What those two letters' contact lines hold: phone, email and these links.
LINKS = ("linkedin_url", "github_url")
# TeX refuses the page over one ("Text line contains an invalid character")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def _paragraphs(text: str) -> list[list[str]]:
    '''The letter's lines, grouped at its blank lines.'''
    found: list[list[str]] = [[]]
    for line in text.splitlines():
        if line := _CONTROL.sub(" ", line).strip():
            found[-1].append(line)
        elif found[-1]:
            found.append([])
    return [lines for lines in found if lines]


def _document(text: str, identity: HeaderIdentity) -> str:
    header = replace(
        identity, us_citizen=False, location=None, extra=None,
        links=tuple(link for link in identity.links if link[0] in LINKS),
    )
    name = identity.name.strip()
    # \newline, never "\\": that one reads a line that opens with "[" or "*"
    # ("[Your Address]") as its own argument, and the compile fails
    body = [" \\newline\n".join(escape(line) for line in lines) for lines in _paragraphs(text)]
    return jakes_document("\n\n".join([
        pdf_title(f"{name} Cover Letter" if name else "Cover Letter"),
        "\n".join(_header(header, False, None, PAGE)),
        r"\setlength{\parskip}{10pt}\linespread{1.15}\selectfont",
        *body,
    ]), PAGE)


def render_letter(text: str, identity: HeaderIdentity) -> Rendered:
    '''The letter's PDF. Raises TectonicUnavailable as `render` does. One TeX
    pass: a second only adds an outline of sections, and a letter has none.'''
    return _compiled(_document(text, identity), bookmarks=False)
