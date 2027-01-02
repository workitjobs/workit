"""What reads a held form's Hold reasons by their kind (KAN-1082, apply.reasons), with no browser: the tile's Check
card (dashboard.to_check) and a flag dismissed in the window (verify.without_dismissed). Auto-submit's gate is
test_auto_submit.py's, and the Record's Pre-submit check line test_presubmit_check.py's."""

from apply import verify
from apply.dashboard import ATTESTED_CHECK, verdict
from apply.reasons import Kind, Reason, as_json, joined
from apply.rehearsal import READY

FAILED = "Pre-submit check failed. Email: meant 'a', page shows 'b'; Phone: meant '1', page shows '2'"


def test_a_check_card_reads_its_reasons_kinds_while_the_tiles_words_are_them_joined():
    """Fault (KAN-1082): the card reads the words: a failed Pre-submit check's second problem, after its own "; ", is
    left off, since only its first part begins "Pre-submit"; and a box ticked from the facts, listed in other words,
    is no check. Fault: reasons kept from a form's held caption under its handoff's words put a Check card on it."""
    held = {"status": READY, "why": FAILED, "reasons": as_json([Reason(Kind.CHECK, FAILED)])}
    assert verdict(held)["why"] == "Email: meant 'a', page shows 'b'; Phone: meant '1', page shows '2'"
    attested = "Checked from your profile: you are 18 or older"
    listed = {"status": READY, "why": attested, "reasons": as_json([Reason(Kind.ATTESTED, attested)])}
    assert verdict(listed)["label"] == ATTESTED_CHECK
    handoff = held | {"status": "handoff", "why": "Claude fill can't finish this form: a captcha"}
    assert verdict(handoff)["label"] == "Finish this one yourself"


def test_a_dismissed_flag_leaves_the_tiles_words_and_reasons_alike():
    """Fault (KAN-1082): a dismissed flag stays in the tile's reasons, its words and reasons differ, and the Check
    card reads the words again, which leave off the failed check's second problem. Fault: the words are cut on "; ",
    so a flag with "; " in its own words (a graduation date's) never leaves them, and stays on the card dismissed."""
    date = verify.Flag("Graduation date", "shows 'May 2026'; your graduation is 2027-05", verify.DATE)
    reasons = [Reason(Kind.CHECK, FAILED), Reason(Kind.VERIFY, verify.PREFIX + date.line())]
    verify.dismiss("arc-2", date.field, date.why)
    item = verify.without_dismissed({"application_id": "arc-2", "status": READY, "why": joined(reasons),
                                     "reasons": as_json(reasons)})
    assert verdict(item)["why"] == "Email: meant 'a', page shows 'b'; Phone: meant '1', page shows '2'"
