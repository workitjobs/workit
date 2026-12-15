"""Write It Myself (KAN-1055): the student takes one question WorkIt writes for a filling form, and WorkIt asks the
model nothing more for it. Each place the press reaches: the board (Dashboard.write_myself), a model call out
(stuck.call), the essay chain's calls (essays._answer) and the worker, which leaves it to the student in Needs you.
No browser: in CI."""

import json
import threading
from datetime import date

import pytest
from conftest import FIXTURES, POLICIES
from fakes import FakeClaude, RecordingBoard

from apply import stuck, worker
from apply.answer_bank import AnswerBank
from apply.dashboard import Dashboard, NoFrames, Refused
from apply.model import Posting, Question
from apply.profile import ApplicantProfile

FIGMA = Posting("p", "Figma", "Software Engineer Intern", "https://jobs.example.com/1")
WHY = Question("why", "Why Figma?", "textarea", True)
PROUD = Question("proud", "Tell us about a project you're most proud of.", "textarea", True)
PLUGIN = Question("plugin", "Which Figma plugin do you use most, and why?", "text", True)  # a short question


class Taking(RecordingBoard):
    """A board whose student has taken the questions in `taken` to write themselves."""

    def __init__(self):
        super().__init__()
        self.taken: set[str] = set()
        self.texts: dict[str, str] = {}  # each row's text, as the window showed it last

    def update(self, worker: int, **caption: object) -> None:
        self.texts |= {row["name"]: row["text"] for row in caption.get("writing") or [] if row.get("text")}
        super().update(worker, **caption)

    def letting_go(self, worker: int) -> bool:
        return False

    def yours(self, worker: int) -> frozenset[str]:
        return frozenset(self.taken)


def test_a_call_out_is_hung_up_once_the_student_takes_every_question_it_asks_and_only_then(monkeypatch):
    """Fault: a wait on WorkIt looks only for Stop, so a call for questions the student took is waited out, and its
    answer is thrown away."""
    monkeypatch.setattr(stuck, "STEP", 0.01)
    board = Taking()
    release, hung_up = threading.Event(), threading.Event()

    def answers_later():
        board.taken.add("why")  # pressed while the model writes
        return "answer" if release.wait(0.3) or True else ""

    with stuck.watching(board, 0), stuck.asking(["why", "proud"]):
        assert stuck.call(answers_later, hung_up.set) == "answer"  # one is still WorkIt's: its answer is read
    assert not hung_up.is_set()
    board.taken.clear()

    def taken_then_waits():
        board.taken.update({"why", "proud"})
        return release.wait(5)
    try:
        with stuck.watching(board, 0), stuck.asking(["why", "proud"]), pytest.raises(stuck.Yours):
            stuck.call(taken_then_waits, hung_up.set)
        assert hung_up.is_set()
    finally:
        release.set()  # the call the helper waits on answers now, to no one


class TakesAtPlan(FakeClaude):
    """FakeClaude whose student takes `names` while the essays are planned, and who keeps the rows each call saw."""

    def __init__(self, board: Taking, names: set[str]):
        super().__init__()
        self.board, self.names = board, names
        self.rows: dict[str, list[dict]] = {}

    def ask_kind(self, kind: str, data: dict) -> dict:
        self.rows[kind] = [dict(row) for row in self.board.captions[0].get("writing") or []]
        if kind == "essays.plan":
            self.board.taken |= self.names
        return super().ask_kind(kind, data)


@pytest.mark.parametrize("taken", [{"why"}, {"why", "proud"}, {"plugin"}],
                         ids=["one essay", "every essay", "a short question"])
def test_an_essay_the_student_takes_is_in_no_later_call_and_waits_for_them_in_needs_you(taken):
    """Fault: the chain sends the student's essay or short question in its later calls, so the usage they meant to
    save is spent; or the worker fills what WorkIt wrote of it, though the student writes it; or a short answer
    WorkIt wrote never reaches its row, so a student who takes it after starts from nothing."""
    board = Taking()
    claude = TakesAtPlan(board, taken)
    form = worker._Planned(FIGMA, None, ApplicantProfile.load(FIXTURES / "planner-profile.yaml", POLICIES),
                           stuck.Waits(claude), {}, None, True, AnswerBank(), date(2026, 12, 15))

    with stuck.watching(board, 0):
        assert form.add([WHY, PROUD, PLUGIN]) is None  # a rehearsal goes on

    # The plan call carried the essays: each one's usage is spent from there, and the window warns before it is
    # taken. The short question waits for the write, so its press during the plan is free.
    assert {(r["name"], r["stage"], r["used"]) for r in claude.rows["essays.plan"]} == {
        ("why", "planning", True), ("proud", "planning", True), ("plugin", "waiting", False)}
    later = json.dumps([k["data"] for k in claude.kinds if k["kind"] in ("essays.write", "writing.edit", "writing.check")])
    mine, theirs = [q for q in (WHY, PROUD, PLUGIN) if q.name not in taken], [q for q in (WHY, PROUD, PLUGIN) if q.name in taken]
    assert [q.label for q in theirs if q.label in later] == []
    assert all(q.name not in form.answers and q.label in form.missing for q in theirs)  # theirs to write, in Needs you
    assert all(q.name in form.answers for q in mine)
    assert ("plugin" in board.texts) is ("plugin" not in taken)  # WorkIt's short answer shows in its row
    assert board.captions[0]["writing"] == []  # the rows go as the chain ends


def test_write_it_myself_takes_only_a_question_written_now_and_their_box_starts_with_its_text():
    """Fault: the press is taken after the fill last read the student's set, so the question is filled all the same;
    or what WorkIt wrote is lost, and the student starts from nothing though its usage is spent; or one form's
    questions stay the student's on the next form at that tile, whose questions can share their names."""
    rows = [{"name": "why", "label": "Why Figma?", "stage": "checking", "used": True, "text": "Because of Dev Mode."},
            {"name": "proud", "label": "Proud?", "stage": "writing", "used": True, "text": ""}]
    with Dashboard(1, NoFrames(), serve=False) as board:
        board.run(mode="rehearsal")
        board.update(0, status="filling", posting_url="https://f/1", writing=rows)
        with pytest.raises(Refused):
            board.write_myself("tile-0", "salary")  # no such row

        board.write_myself("tile-0", "why")

        assert board.yours(0) == {"why"}
        board.update(0, writing=[r | {"stage": "ready"} for r in rows])  # the fill's next stage
        tile = board.state()["tiles"][0]
        assert [r["stage"] for r in tile["writing"]] == ["yours", "ready"]
        board.update(0, writing=[])  # the chain ended: its last read of the student's set is done
        with pytest.raises(Refused):
            board.write_myself("tile-0", "proud")
        board.update(0, status="held", missing=["Why Figma?"], planned={})
        assert board.state()["tiles"][0]["planned"] == {"Why Figma?": "Because of Dev Mode."}

        board.update(0, status="filling", posting_url="https://f/2")  # the next form at this tile
        assert board.yours(0) == frozenset()
