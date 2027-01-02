"""Why a held form waits for the student (KAN-1082). Each reason is a `Reason` (a Hold reason): its kind, and the
words the window shows. Apply decides on the kind, never on the words. Before, a held form's reasons were one line of words, "; "
between, and `auto_submit.why_not` took each part that began "Attested from sources" for a note: a reworded note
would have held every form, and a hold that began with those words would have let one go.

A held Result's `reason` is still those words, joined from its reasons (`joined`): the Tracker row, the Record and the
window show it as before. What reads the kinds: Auto-submit (`auto_submit.why_not`), the Record's Pre-submit check line
(`rehearsal._record_reason`), and the tile's Check card (`dashboard.to_check`), from the reasons its caption keeps
(`as_json`) while its words are them joined. Words kept without their kinds (a Tracker row, a handoff) are read by how
they begin, as before."""

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from apply.model import one_line


class Kind(StrEnum):
    """Where a reason comes from. Each one holds the form, and Auto-submit too, but ATTESTED."""

    NOT_FILLED = "not filled"  # a field the fill couldn't fill, or an answer left behind on a saved step
    PLAN = "plan"  # a Hold rule of the plan: a Target company, an essay's check, an answer waiting for review
    TO_TICK = "to tick"  # a box or signature that is the student's ("Yours to tick")
    CHECK = "check"  # the Pre-submit check: the page shows an answer otherwise
    REVIEW = "review"  # the Pre-submit review: an answer it found wrong
    VERIFY = "verify"  # verifying: a flag that holds the form
    CALIBRATION = "calibration"  # one of the Calibration run's first forms
    RECORD = "record"  # the form's Record couldn't be saved
    ATTESTED = "attested"  # a box the plan ticked from the facts: listed for the student's check (KAN-1037, D3)


@dataclass(frozen=True)
class Reason:
    """One reason a held form waits, or a note listed beside them (ATTESTED)."""

    kind: Kind
    text: str  # what the window, the Tracker row and the Record show

    @property
    def holds(self) -> bool:
        """Whether it holds the form: every kind but ATTESTED."""
        return self.kind is not Kind.ATTESTED


def joined(reasons: Iterable[Reason]) -> str:
    """The reasons' words as one line, "; " between: the held Result's `reason`."""
    return "; ".join(r.text for r in reasons)


def as_json(reasons: Iterable[Reason]) -> list[dict[str, str]]:
    """The reasons as a tile's caption keeps them, each on one line as its `why` is (dashboard.to_check reads them)."""
    return [{"kind": r.kind.value, "text": one_line(r.text)} for r in reasons]
