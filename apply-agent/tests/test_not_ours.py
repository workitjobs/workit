"""What a held form holds that Apply never put there, and the student's own answers, in what they read before Submit
(sent_capture.not_ours, verify, worker._Planned.listed, KAN-860). No browser."""

from datetime import date
from types import SimpleNamespace

from fakes import FakeClaude
from test_claude_answers import MICROMOUSE, PROFILE, PROJECT, Browser, ResearchForm

from apply import rehearsal, sent_capture, verify, worker
from apply.model import Posting, Question
from apply.profile import ApplicantProfile

POSTING = Posting("p", "Acme", "Intern", "https://jobs.lever.co/acme/1")
NAME = Question("name", "Full name", "text", True)
OTHER = Question("urls[Other]", "Other website", "text")
CITY = Question("location", "Current location", "text", True)
PASSWORD = Question("pw", "Password", "text")
SHOWN = "https://github.example/sam"


class Page:
    """A page whose fields show `shown`, by name, as the page's own read would say (sent_capture.READ_NAMED)."""

    def __init__(self, shown: dict[str, str]):
        self.shown, self.frames, self.asked = shown, [self], []

    def evaluate(self, script, questions):
        self.asked += [name for name, _ in questions]
        return [[name, self.shown[name]] for name, _ in questions if name in self.shown]


def test_a_value_the_form_put_in_itself_is_read_but_never_a_secret_a_blank_or_a_placeholder():
    """Fault: only the fields Apply answered are read back, so Lever's own "Other website" was seen by nothing."""
    school = Question("school", "School", "select")
    page = Page({"name": "Sam", OTHER.name: f" {SHOWN} ", "pw": "hunter2", "school": "Select...", "location": " "})
    assert sent_capture.not_ours(page, [NAME, OTHER, PASSWORD, school, CITY], {"name": "Sam"}) == {OTHER.name: SHOWN}
    assert "pw" not in page.asked and "name" not in page.asked


def test_a_page_that_cant_be_read_is_no_error():
    """Fault: a page closing, or one whose script answers nonsense, ended a filled form as Failed."""
    assert sent_capture.not_ours(SimpleNamespace(), [OTHER], {}) == {}
    odd = SimpleNamespace(evaluate=lambda *a: [["name"], ["elsewhere", "x"], [OTHER.name, 3], None])
    assert sent_capture.not_ours(SimpleNamespace(frames=[odd]), [OTHER], {}) == {}


def checked(not_ours, **more):
    profile = ApplicantProfile.load(PROFILE)
    return verify.check([NAME, OTHER], {"name": "Sam"}, {"name": "Sam"}, profile, POSTING, today=date(2026, 11, 2),
                        blanks={OTHER.name: "The form asks for the website in another field"}, not_ours=not_ours, **more)


def test_a_value_apply_never_filled_holds_the_form_and_is_not_noted_as_left_blank():
    """Fault: the form was Verified with the note "left blank on purpose" for a field that held an address."""
    [flag] = checked({OTHER.name: SHOWN}).needs
    assert flag.field == "Other website" and SHOWN in flag.why and "didn't fill" in flag.why
    assert not [f for f in checked({OTHER.name: SHOWN}).flags if "left blank" in f.why]
    assert not checked({}).needs  # blank indeed: still only the note
    assert ["left blank" in f.why for f in checked({}).flags] == [True]


def test_a_question_already_asked_or_the_students_to_sign_gets_no_second_flag():
    """Fault: a Missing fact, or a box only the student may tick, is flagged as a value to clear."""
    assert not checked({OTHER.name: SHOWN}, asked=["Other website"]).needs
    assert not checked({OTHER.name: SHOWN}, attested=[OTHER.name]).needs


class Parses(ResearchForm):
    """A form that fills a field of its own from the resume it reads, as Lever's does."""

    def __init__(self, company: str):
        super().__init__(company)
        self.questions = [*self.questions, OTHER]


def test_the_filled_form_lists_the_value_marked_as_not_apply_s(monkeypatch):
    """Fault: What we filled leaves out a value the form sends, and the Record shows the field blank."""
    monkeypatch.setattr(sent_capture, "not_ours", lambda page, questions, answers: {OTHER.name: SHOWN})
    result = worker.apply_to(POSTING, Parses("Northwood Space"), Browser(), ApplicantProfile.load(PROFILE),
                             FakeClaude(essays={PROJECT: MICROMOUSE}), rehearse=True)
    [row] = [r for r in result.listed if r["question"] == OTHER.label]
    assert row["answer"] == SHOWN and row["from"] == worker.NOT_OURS
    assert result.filled.readback[OTHER.name] == SHOWN and OTHER.name not in result.filled.answers
    assert SHOWN in result.reason


def test_the_students_own_answer_joins_the_list_in_the_forms_order():
    """Fault: the answer a student gives in the window goes on the form, and What we filled never shows it."""
    told = []
    board = SimpleNamespace(update=lambda n, **state: told.append(state))
    rows = ({"question": "Full name", "answer": "Sam", "from": "profile", "kind": "text", "topic": ""},
            {"question": "Other website", "answer": SHOWN, "from": "form", "kind": "text", "topic": ""})
    done = rehearsal.Rehearsed(POSTING, rehearsal.READY, questions=(NAME, CITY, OTHER), missing=(CITY.label,), listed=rows)
    page = SimpleNamespace()
    rehearsal._filled_in(page, CITY.label, [CITY.label], "Acton, MA", SimpleNamespace(board=board), 0, done)
    assert [(r["question"], r["answer"], r["from"]) for r in told[0]["answers"]] == [
        ("Full name", "Sam", "profile"), (CITY.label, "Acton, MA", "saved"), ("Other website", SHOWN, "form")]
    rehearsal._filled_in(page, OTHER.label, [OTHER.label], "https://sam.example", SimpleNamespace(board=board), 0, done)
    assert [r["from"] for r in told[1]["answers"]] == ["profile", "saved", "saved"]  # its row once, and theirs now
