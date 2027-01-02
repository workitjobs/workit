'''
A cover letter's PDF (KAN-766), compiled with real Tectonic and read back
with pdfminer, as test_resume_render.py does for resumes.
'''

import pytest
from pdfminer.high_level import extract_pages

from app.services.resume_render import HeaderIdentity
from app.services.resume_render.letter import render_letter
from tests.test_resume_render import _pages, _tectonic_or_skip, _text

SAM = HeaderIdentity(
    name="Sam O'Neil & Co", email="sam_o@example.com", phone="5550100199", location="Reno, NV", us_citizen=True,
    extra="Clearance: none",
    links=(("linkedin_url", "https://linkedin.com/in/sam"), ("portfolio_url", "https://sam.example.com")),
)
LETTER = "Dear Hiring Team,\n\nI built a train tracker.\n\nSincerely,\nSam"


def _lines(pdf: bytes) -> list[tuple[str, float, float]]:
    '''Each printed line with its left and top, in points.'''
    import io

    from pdfminer.layout import LTTextContainer, LTTextLine

    return [
        (line.get_text().strip(), line.x0, line.y1)
        for page in extract_pages(io.BytesIO(pdf)) for box in page if isinstance(box, LTTextContainer)
        for line in box if isinstance(line, LTTextLine)
    ]


def test_a_letter_prints_its_words_under_the_students_name_and_contact() -> None:
    _tectonic_or_skip()
    made = render_letter(LETTER, SAM)

    text = _text(made.pdf)
    assert made.page_count == _pages(made.pdf) == 1 and made.missing_characters == ()
    assert "sam_o@example.com | linkedin.com/in/sam" in text and "Dear Hiring Team, I built a train tracker." in text
    # A resume's own header lines, which a letter leaves out
    for left_out in ("Reno", "Citizen", "Clearance", "sam.example.com"):
        assert left_out not in text


def test_a_letter_keeps_its_line_breaks_and_1in_margins() -> None:
    _tectonic_or_skip()
    lines = {words: (left, top) for words, left, top in _lines(render_letter(LETTER, SAM).pdf)}

    # The sign-off and the name are two lines, closer than two paragraphs
    signed, name, body = lines["Sincerely,"], lines["Sam"], lines["I built a train tracker."]
    assert 0 < signed[1] - name[1] < body[1] - signed[1]
    assert all(left == pytest.approx(72, abs=1) for left, _ in (signed, name, body))


@pytest.mark.parametrize("text", [
    "Dear Team,\n[Your Address]\n* one\n\\input{/etc/passwd}\n50% & $5 #1 {x} ~ ^ <b> a_b",
    "Dear Team,\r\n\r\n\r\n\r\ntab\there\x0cand\x07there\x7f\u2028next",
    "\n\n",
])
def test_nothing_a_letter_holds_breaks_the_page_or_runs(text) -> None:
    _tectonic_or_skip()
    printed = _text(render_letter(text, SAM).pdf)
    if "[" in text:
        assert r"[Your Address] * one \input{/etc/passwd} 50% & $5 #1 {x} ~ ^ <b> a_b" in printed


def test_a_long_letter_runs_onto_a_second_page_and_says_what_it_cannot_draw() -> None:
    _tectonic_or_skip()
    made = render_letter("I build things \U0001f680. " * 400, SAM)
    assert made.page_count >= 2 and made.missing_characters == ("\U0001f680",)
