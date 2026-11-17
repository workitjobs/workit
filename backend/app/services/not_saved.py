"""
The resume's lines no saved field holds (KAN-897): what the parse preview
lists under Not Saved, so a line neither reader kept is not lost without a
sign. Pure: the text and the reading in, the lines out, in resume order.

A reading is the model's and the parser's combined (`bank_import.read_resume`),
so a line is listed only when the reading that would be saved has no field
that holds its words: in a 2026-11-16 test the model left out a
"Certificates:" line in 1 of 5 readings, which the parser saves nowhere, and
kept only the major of a "Minor in ... | Concentration in ..." line every
time.

What is never listed:
- **The header block**: every line above the first section heading, as the
  parser drops it (the name and the contact lines, which upload reads into
  the profile, `services/header_fill.py`). A text with no heading the parser
  knows lists nothing, since its header block cannot be told apart.
- **Section headings** (`section_of`), and a line with no word to check: only
  dates ("June 2025 - Present"), only bullet marks, or only common words.

The word check is `bank_import._backed` the other way round. `_backed` asks
whether the resume's words hold a field a reader wrote; this asks whether
the saved fields' words hold a line of the resume. A line is held when every
number on it is in a saved field (a year that no date or field keeps is a
lost date), and so is every word of a line of three words or fewer, or three
in four of a longer one. Common words, one letter alone ("B.S." is "b" and
"s"), date words and a label before a colon ("Relevant Courses:",
"Certificates:") are not counted: a reader rightly leaves them out. Three in
four lets through a word the PDF broke in two, a dash it joined ("De-
signed"), or a connector a reader dropped, as it does for `_backed`; below
it, one word in four is gone, which on these lines is a minor, a
company's description or a whole item of a list. Every saved field counts,
of every entry and every skill: a line is matched against all of them at
once, since one line can fill several entries ("Certificates: A, B" is two
certifications) and one entry spans several lines.

Cost: the parser's text clean-up and one pass over the lines with set
lookups, about a millisecond for a one-page resume (0.6 ms, 2026-11-16),
beside the model's seconds. The preview's reading and what the confirm
saves do not change: the confirm never sends the lines back.
"""

import datetime
import re
from decimal import Decimal

from app.schemas.bank import DraftEntry
from app.services.bank_import import _COMMON, _DATE_WORDS, _words
from app.utils.resume_parser import BULLET_RE, _clean_text, section_of

# Fields that say what an entry is, not what the resume wrote
_NOT_TEXT = frozenset({"section", "end_kind", "year_only", "custom_section_id"})
# Words that only date a line: the months and "present" (`_DATE_WORDS`),
# the seasons the parser turns into months, and "Expected Graduation:"
_DATED = _DATE_WORDS | {"spring", "summer", "fall", "autumn", "winter", "graduation", "grad", "date"}
# "Relevant Courses:", "Certificates:": up to three words, then a colon
_LABEL_RE = re.compile(r"^\s*[^\W\d_][\w'’&/.-]*(?:\s+[\w'’&/.-]+){0,2}\s*:\s*(?=\S)")
_YEAR_RE = re.compile(r"(19|20)\d\d")


def not_saved_lines(
    raw_text: str | None,
    entries: list[DraftEntry],
    skills: list[tuple[str, str | None]],
) -> list[str]:
    """The lines of the resume, below its header block, whose words no saved
    field holds, each once, as the resume writes them (bullet mark off)."""
    if not raw_text:
        return []
    lines = _clean_text(raw_text).splitlines()
    first = next((i for i, line in enumerate(lines) if section_of(line)), None)
    if first is None:
        return []
    saved = _saved_words(entries, skills)
    found: list[str] = []
    for line in lines[first + 1:]:
        if section_of(line):
            continue
        shown = " ".join(BULLET_RE.sub("", line).split())
        if shown and not _held(shown, saved) and shown not in found:
            found.append(shown)
    return found


def _counted(line: str) -> list[str]:
    """The words a line is checked by: a label before a colon off, and no
    common word, date word or one letter alone. Years stay: they are
    numbers."""
    line = _LABEL_RE.sub("", line, count=1)
    return [w for w in _words(line)
            if w not in _COMMON and w not in _DATED and (len(w) > 1 or w.isdigit())]


def _held(line: str, saved: set[str]) -> bool:
    own = _counted(line)
    # Only dates, bullet marks or common words: nothing a field could lose
    if not own or all(_YEAR_RE.fullmatch(w) for w in own):
        return True
    if any(w.isdigit() and w not in saved for w in own):
        return False
    held = sum(w in saved for w in own)
    return held == len(own) if len(own) <= 3 else held * 4 >= len(own) * 3


def _saved_words(entries: list[DraftEntry], skills: list[tuple[str, str | None]]) -> set[str]:
    """Every word and number a saved field holds: each entry's text, lists,
    dates (their years) and grades (as the resume may write them), and each
    skill's name and group. Every field the entry schema has counts, so a
    field added later is read with no change here."""
    words: set[str] = set()
    for entry in entries:
        for name, value in entry:
            if name not in _NOT_TEXT:
                _add(words, value)
    for name, group in skills:
        _add(words, [name, group])
    return words


def _add(words: set[str], value: object) -> None:
    if isinstance(value, str):
        words.update(_words(value))
    elif isinstance(value, list | tuple):
        for item in value:
            _add(words, item)
    elif isinstance(value, datetime.date):
        words.add(str(value.year))
    elif isinstance(value, Decimal | float | int) and not isinstance(value, bool):
        # 3.8 may be "3.8" or "3.80" on the resume, and 4 "4.0"
        for form in (f"{float(value):g}", f"{float(value):.1f}", f"{float(value):.2f}"):
            words.update(_words(form))
