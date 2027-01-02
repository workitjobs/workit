"""An answer that can end an application says what it is about and where it came from, in the first thing the student
reads on the held form (worker._Planned.listed, fill_engine.asks_for, KAN-860). Runs the Fill engine's plan; no browser."""

from datetime import date

import pytest
from fakes import FakeClaude

from apply import worker
from apply.answer_bank import AnswerBank
from apply.fill_engine import asks_for
from apply.model import Posting, Question
from apply.profile import ApplicantProfile

POSTING = Posting("p", "Acme", "Intern", "https://jobs.lever.co/acme/1")
YES_NO = ("Yes", "No")
OFFICE = Question("office", "Are you able to work from Acme's Acton, Ohio office at least two days per week for the full "
                  "internship period, while arranging and covering your own housing and relocation costs?", "select", False, YES_NO)
AUTHORIZED = Question("auth", "Are you legally authorized to work in the United States?", "select", True, YES_NO)
NAME = Question("first", "First Name", "text", True)


def listed(tmp_path, questions, logistics=None, answered=None) -> dict[str, dict]:
    facts = {"identity": {"legal_first_name": "Sam"}, "work_authorization": {"authorized_to_work_us": True},
             "logistics": logistics or {}}
    planned = worker._Planned(POSTING, None, ApplicantProfile(facts, tmp_path, {}), FakeClaude(), answered or {}, None, True,
                              AnswerBank(), date(2026, 11, 4))
    assert planned.add(questions) is None
    return {row["question"]: row for row in planned.listed()}


def test_a_no_the_profile_never_gave_is_a_work_answer_that_says_so(tmp_path):
    """Fault: the engine's default No to an office question was listed as the profile's own, and as nothing to check."""
    rows = listed(tmp_path, [NAME, OFFICE, AUTHORIZED])
    office = rows[OFFICE.label]
    assert (office["answer"], office["from"], office["topic"]) == ("No", worker.GUESSED, "work")
    assert (rows[AUTHORIZED.label]["from"], rows[AUTHORIZED.label]["topic"]) == (worker.PROFILE, "legal")
    assert (rows["First Name"]["from"], rows["First Name"]["topic"]) == (worker.PROFILE, "")


@pytest.mark.parametrize("willing, said", [(False, "No"), (True, "Yes")])
def test_the_profiles_own_answer_is_the_profiles(tmp_path, willing, said):
    """Fault: every work answer reads as WorkIt's pick, the student's own fact too."""
    row = listed(tmp_path, [OFFICE], {"willing_to_relocate_for_summer": willing})[OFFICE.label]
    assert (row["answer"], row["from"], row["topic"]) == (said, worker.PROFILE, "work")


def test_an_answer_the_student_gives_keeps_its_topic():
    """Fault: the student's own answer to a work question falls back behind "Show the other" once it is on the form."""
    [row] = worker.with_answer((), [OFFICE], OFFICE.label, "Yes", POSTING)
    assert (row["from"], row["topic"]) == (worker.SAVED, "work")


@pytest.mark.parametrize("label, fact", [
    ("Are you willing to relocate?", "logistics.willing_to_relocate_for_summer"),
    ("Will you now or in the future require sponsorship?", "work_authorization.requires_sponsorship_now_or_future"),
    ("Work Experience 1 / Start date", ""), ("Start date", ""), ("Favorite color?", "")])
def test_the_engine_says_what_a_question_asks(label, fact):
    """Fault: a past job's start date is taken for when the student can start, or a question's kind is lost."""
    assert asks_for(Question("q", label, "select", False, YES_NO), POSTING) == fact
