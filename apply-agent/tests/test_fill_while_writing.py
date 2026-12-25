"""A rehearsal fills its form's other fields while WorkIt writes its essays and short questions on a helper thread,
then fills those once they come (KAN-1055: worker._Planned.add(later=True), written_now, a Filler's fill_more).
No browser: in CI."""

import threading
from datetime import date
from pathlib import Path

import pytest
from fakes import FakeClaude, RecordingBoard
from test_claude_answers import MICROMOUSE, PROFILE, PROJECT, Browser, ResearchForm

from apply import essays, stuck, worker
from apply.answer_bank import AnswerBank
from apply.model import Handoff, MoreQuestions, Posting, Question
from apply.profile import ApplicantProfile

POSTING = Posting("p", "Northwood Space", "Intern", "https://jobs.example.com/example/1")


class FillsMore(ResearchForm):
    """A one-page form that can take more answers once filled (fill_more): each such call's answers, by label."""

    def __init__(self, company: str):
        super().__init__(company)
        self.first_fill = threading.Event()
        self.more: list[dict] = []
        self.read: list[set[str]] = []  # each fill_more's fields read again (`before`), by name

    def fill(self, page, questions, answers):
        readback = super().fill(page, questions, answers)
        self.page = page
        self.first_fill.set()
        return readback

    def fill_more(self, page, questions, answers, before):
        labels = {q.name: q.label for q in questions}
        self.more.append({labels[name]: value for name, value in answers.items()})
        self.read.append(set(before))
        page.filled |= answers
        shown = {name: page.filled.get(name, "") for name in before} | answers  # as the page shows them now
        return {name: value.name if isinstance(value, Path) else value for name, value in shown.items()}


class WritesWhen(FakeClaude):
    """FakeClaude whose essays.write answers once `ready` is set (or 5 s passed): `waited` says whether it was."""

    def __init__(self, ready: threading.Event):
        super().__init__(essays={PROJECT: MICROMOUSE})
        self.ready, self.waited = ready, None

    def ask_kind(self, kind: str, data: dict) -> dict:
        if kind == "essays.write":
            self.waited = self.ready.wait(5)
        return super().ask_kind(kind, data)


def essay_in(answers: dict) -> bool:
    return any(label.startswith(PROJECT) for label in answers)


def test_the_rest_of_the_form_fills_while_workit_writes_its_essay_then_the_essay_alone():
    """Fault: the essays are written before the fill, as a run's are, so the form waits on them; or once written they
    are never filled, or the whole form is filled again for them."""
    form = FillsMore("Northwood Space")
    claude = WritesWhen(form.first_fill)  # the essay comes only once the rest of the form is filled

    result = worker.apply_to(POSTING, form, Browser(), ApplicantProfile.load(PROFILE), claude, rehearse=True)

    assert claude.waited is True
    assert len(form.filled) == 1 and not essay_in(form.filled[0])
    assert [list(more.values()) for more in form.more] == [[MICROMOUSE]]
    assert result.status == "held" and "Pre-submit check failed" not in result.reason, result.reason


class TypesWhileWriting(WritesWhen):
    """WritesWhen whose student, as WorkIt writes, types over a field the first fill filled (`typed`)."""

    def __init__(self, form: FillsMore):
        super().__init__(form.first_fill)
        self.form, self.typed = form, None

    def ask_kind(self, kind: str, data: dict) -> dict:
        if kind == "essays.write" and self.ready.wait(5):
            page = self.form.page
            self.typed = next(name for name, value in page.filled.items() if isinstance(value, str))
            page.filled[self.typed] += " (typed over)"
        return super().ask_kind(kind, data)


def test_a_field_that_changed_while_workit_wrote_is_read_back_as_it_is_now():
    """Fault: the first fill's Readback stands for its fields, so what changed on the page while WorkIt wrote (the
    student's typing, the site's own script) never reaches the Pre-submit check, the review or the Record."""
    form = FillsMore("Northwood Space")
    claude = TypesWhileWriting(form)

    worker.apply_to(POSTING, form, Browser(), ApplicantProfile.load(PROFILE), claude, rehearse=True)

    assert claude.typed and "presubmit.replan" in [k["kind"] for k in claude.kinds]  # seen, so planned again


class Board(RecordingBoard):
    """A board whose student presses Resume once the form waits on WorkIt's essays (`waits`)."""

    def __init__(self):
        super().__init__()
        self.waits, self.taken = threading.Event(), threading.Event()

    def letting_go(self, worker: int) -> bool:
        return False

    def resumed(self, worker: int) -> bool:
        if self.waits.is_set() and not self.taken.is_set():
            self.taken.set()
            return True
        return False

    def update(self, worker: int, **caption: object) -> None:
        if caption.get("waiting"):
            self.waits.set()
        super().update(worker, **caption)


class FixesThenResumes(Board):
    """Board whose student, while the form waits on WorkIt's essays, types over a text field the first fill filled
    (`fixed`) and writes the essay `mine` themselves, then presses Resume."""

    def __init__(self, form: FillsMore, mine: str):
        super().__init__()
        self.form, self.fixed, self.mine = form, None, mine

    def resumed(self, worker: int) -> bool:
        if self.waits.is_set() and not self.taken.is_set():
            page, kinds = self.form.page, {q.name: q.kind for q in self.form.questions}
            self.fixed = next(name for name, value in page.filled.items()
                              if kinds[name] == "text" and isinstance(value, str) and value)
            page.filled[self.fixed] += " (fixed)"
            page.filled[self.mine] = MINE
        return super().resumed(worker)


ROBOT = "Which robot did you build first?"
FAILED = "Tell us about a time a build failed."
REMEMBERED = "Our first rover tipped over on the ramp, so I moved its battery lower."
WHY = "Why do you want to work at Northwood Space?"
MINE = "Your rovers are what got me into robotics."


def test_resume_while_the_form_waits_on_its_essays_leaves_them_to_the_student():
    """Fault: Resume is not heard while the form waits on WorkIt's essays, or the essays it stopped are neither
    filled nor listed: the student is never asked them; or the form is filled again from the top, over what the
    student fixed or typed while WorkIt wrote (Workable and Eightfold load the form afresh); or a field they fixed
    reads as a mismatch, which plans it again and fills the form again in a new page, over their fix; or what this
    form's earlier fill wrote (FormMemory, Fill again), which needs no model, is dropped with what WorkIt was
    still writing: its field stays blank, and no Missing fact names it; or an essay the student wrote during the
    wait stays in Needs you, where an answer given in the window goes over theirs; or pass 2 reads a Missing fact
    that is no text field, which Lever's read throws on, and the form is filled again over their typing."""
    form = FillsMore("Northwood Space")
    robot = Question("qn", ROBOT, "text", True)
    failed = Question("qf", FAILED, "textarea", True)
    shift = Question("qs", "Which shift can you work?", "select", True, ("Day", "Night"))
    form.questions = form.questions + [robot, failed, Question("qw", WHY, "textarea", True), shift]
    memory = worker.FormMemory()
    # An earlier fill's essay and draft: Fill again types them as they were.
    memory.wrote([essays.Essay(failed, REMEMBERED)], [essays.Draft(robot, "Zephyr")])
    board = FixesThenResumes(form, "qw")
    claude = WritesWhen(board.taken)  # WorkIt is still writing when Resume is pressed

    with stuck.watching(board, 0):
        result = worker.apply_to(POSTING, form, Browser(), ApplicantProfile.load(PROFILE), stuck.Waits(claude),
                                 rehearse=True, memory=memory)

    # One fill, then the first fill's fields read again with only the earlier answers typed: the page stays as the
    # student left it.
    assert board.taken.is_set() and len(form.filled) == 1 and form.more == [{ROBOT: "Zephyr", FAILED: REMEMBERED}]
    assert (result.filled.answers["qn"], result.filled.answers["qf"]) == ("Zephyr", REMEMBERED)
    assert not any(essay_in(filled) for filled in form.filled)
    assert any(missing.startswith(PROJECT) for missing in result.missing)
    # Their fix and their essay are their answers, as on a Workday step (`resumed`): nothing planned again.
    assert result.filled.answers[board.fixed].endswith(" (fixed)")
    assert result.filled.answers["qw"] == MINE and WHY not in result.missing
    # A pick still theirs is never read (Lever's read throws on a field it can't see), and the essay still blank
    # is read, but never counted as a filled field (Verification.filled).
    assert "Which shift can you work?" in result.missing and "qs" not in form.read[-1]
    assert not any(q.label.startswith(PROJECT) and q.name in result.filled.readback for q in form.questions)
    assert "presubmit.replan" not in [k["kind"] for k in claude.kinds]


KNOWS = Question("knows", "Do you know anyone who works at Northwood Space?", "select", True, ("Yes", "No"))
IF_YES = Question("if_yes", "If yes, please provide the employee's name and your relationship", "textarea", True)


class ResumedAsItWrites(FakeClaude):
    """A model call Resume stopped as it went out: what it was to write is the student's."""

    def ask_kind(self, kind: str, data: dict) -> dict:
        if kind == "essays.write":
            raise stuck.Stopped("you pressed Resume")
        return super().ask_kind(kind, data)


def test_a_required_follow_up_to_a_question_resume_made_the_students_is_checked_when_left_blank():
    """Fault: once Resume makes the question it follows the student's, a required "If yes" follow-up counts as
    blank on purpose: they answer Yes on the page, leave it blank, and the Pre-submit check never says so."""
    planned = worker._Planned(POSTING, None, ApplicantProfile.load(PROFILE), ResumedAsItWrites(), {}, None, True,
                              AnswerBank(), date(2026, 12, 21))

    with pytest.raises(stuck.Stopped):
        planned.add([KNOWS, IF_YES])

    assert "if_yes" not in planned.left
    flags = planned.verify({"knows": "Yes", "if_yes": ""}, [], ()).flags
    assert any(flag.field == IF_YES.label for flag in flags)


class HandsOffAtFill(ResearchForm):
    """A form that hands off during its fill (a page Apply can't go on from), once WorkIt's plan call is out
    (`planning`)."""

    def __init__(self, company: str, planning: threading.Event):
        super().__init__(company)
        self.planning = planning

    def fill(self, page, questions, answers):
        self.planning.wait(5)
        raise Handoff("a page Apply can't go on from")

    def fill_more(self, page, questions, answers):
        raise AssertionError("never reached")


class PlansWhen(FakeClaude):
    """FakeClaude whose essays.plan, once out (`planning`), answers once `ready` is set."""

    def __init__(self, ready: threading.Event):
        super().__init__(essays={PROJECT: MICROMOUSE})
        self.ready, self.planning = ready, threading.Event()

    def ask_kind(self, kind: str, data: dict) -> dict:
        if kind == "essays.plan":
            self.planning.set()
            self.ready.wait(5)
        return super().ask_kind(kind, data)


def test_a_fill_that_hands_off_while_workit_writes_beside_it_asks_no_more():
    """Fault: the helper is dropped only when the fill raises, so after a fill that ends with a Result (a Handoff) it
    goes on asking for essays no one fills, and the student's usage is spent on them."""
    ended = threading.Event()
    claude = PlansWhen(ended)

    result = worker.apply_to(POSTING, HandsOffAtFill("Northwood Space", claude.planning), Browser(),
                             ApplicantProfile.load(PROFILE), stuck.Waits(claude), rehearse=True)
    assert result.status == "handoff", result.reason
    ended.set()  # the plan comes back only now, after the fill ended
    for helper in [t for t in threading.enumerate() if t.name == "beside"]:
        helper.join(5)

    assert "essays.plan" in [k["kind"] for k in claude.kinds]
    assert "essays.write" not in [k["kind"] for k in claude.kinds]


class StopsAsTheWaitBegins(RecordingBoard):
    """A board whose student presses Stop just as the form begins to wait on WorkIt's essays: the form's thread sees
    it once, at the wait's first look, as a tile that took the Worker's next form shows it no more."""

    def __init__(self):
        super().__init__()
        self.seen = False

    def letting_go(self, worker: int) -> bool:
        if self.seen or threading.current_thread().name == "beside" or not str(
                self.captions.get(worker, {}).get("doing", "")).startswith("Writing answers"):
            return False
        self.seen = True
        return True


class FillsWhilePlanning(FillsMore):
    """FillsMore whose fill ends once WorkIt's plan call is out (`planning`)."""

    def __init__(self, company: str, planning: threading.Event):
        super().__init__(company)
        self.planning = planning

    def fill(self, page, questions, answers):
        self.planning.wait(5)
        return super().fill(page, questions, answers)


def test_a_stop_as_the_form_begins_to_wait_on_its_essays_ends_what_workit_writes_too():
    """Fault: a Stop that lands as the wait begins ends the form but not its helper, which goes on writing on the
    student's usage, and can show its rows on the Worker's next form."""
    released = threading.Event()
    claude = PlansWhen(released)  # WorkIt still plans the essays when Stop is pressed

    try:
        with stuck.watching(StopsAsTheWaitBegins(), 0), pytest.raises(stuck.LetGo):
            worker.apply_to(POSTING, FillsWhilePlanning("Northwood Space", claude.planning), Browser(),
                            ApplicantProfile.load(PROFILE), stuck.Waits(claude), rehearse=True)
    finally:
        released.set()  # the plan comes back only now, after the form ended
    for helper in [t for t in threading.enumerate() if t.name == "beside"]:
        helper.join(5)

    assert "essays.plan" in [k["kind"] for k in claude.kinds]
    assert "essays.write" not in [k["kind"] for k in claude.kinds]


class StepsOnce(FillsMore):
    """A form whose first fill brings on a step of no new questions (MoreQuestions), as WorkIt still writes."""

    def fill(self, page, questions, answers):
        if not self.filled and not getattr(self, "stepped", False):
            self.stepped = True
            raise MoreQuestions([])
        return super().fill(page, questions, answers)


def test_a_step_planned_while_workit_writes_waits_for_its_essays_and_writes_none_again():
    """Fault: the next step is planned while WorkIt still writes the last one's essays, so it writes them again,
    and the student's usage pays twice."""
    form, claude = StepsOnce("Northwood Space"), FakeClaude(essays={PROJECT: MICROMOUSE})

    worker.apply_to(POSTING, form, Browser(), ApplicantProfile.load(PROFILE), claude, rehearse=True)

    assert [k["kind"] for k in claude.kinds].count("essays.write") == 1
    assert essay_in(form.filled[-1])


class FailsOnceWritten(FillsMore):
    """A form whose Worker goes away during its fill, once WorkIt has written its essays beside it."""

    def fill(self, page, questions, answers):
        for helper in [t for t in threading.enumerate() if t.name == "beside"]:
            helper.join(5)
        raise RuntimeError("the Worker went away")


def test_essays_written_beside_a_fill_that_fails_are_kept_for_the_next_attempt(monkeypatch):
    """Fault: what WorkIt wrote beside a fill that failed is lost with it, so the next attempt writes it again."""
    kept = []
    monkeypatch.setattr(worker.unsent, "keep", lambda posting, written, today: kept.extend(e.text for e in written))

    with pytest.raises(RuntimeError):
        worker.apply_to(POSTING, FailsOnceWritten("Northwood Space"), Browser(), ApplicantProfile.load(PROFILE),
                        FakeClaude(essays={PROJECT: MICROMOUSE}), rehearse=True)

    assert kept == [MICROMOUSE]


class FailsWhileWriting(FillsMore):
    """A form with one more essay, whose Worker goes away during its fill, while WorkIt still writes that essay."""

    def __init__(self, company: str):
        super().__init__(company)
        self.questions = self.questions + [Question("qwhy", "Why do you want to work at Northwood Space?", "textarea",
                                                    True)]

    def fill(self, page, questions, answers):
        raise RuntimeError("the Worker went away")


def test_essays_an_earlier_attempt_kept_stay_kept_when_the_fill_fails_before_workit_wrote_the_rest(monkeypatch):
    """Fault: the essays an earlier attempt kept wait beside the fill for what WorkIt writes, so a fill that fails
    before WorkIt has written it loses them, and the next attempt writes them again on the student's usage. Its
    writing thread (stuck.beside) ends before the test does: left running, it read the data folder as the next test
    deleted it, which Windows refuses for an open file (WinError 32, CI's apply-fast on Windows, 2026-12-24)."""
    kept, never = [], threading.Event()
    monkeypatch.setattr(worker.unsent, "take", lambda posting, questions, today: [
        essays.Essay(q, MICROMOUSE) for q in questions if q.label.startswith(PROJECT)])
    monkeypatch.setattr(worker.unsent, "keep", lambda posting, written, today: kept.append([e.text for e in written]))

    try:
        with pytest.raises(RuntimeError):
            worker.apply_to(POSTING, FailsWhileWriting("Northwood Space"), Browser(), ApplicantProfile.load(PROFILE),
                            WritesWhen(never), rehearse=True)
    finally:
        never.set()  # the essay WorkIt writes comes only now, to no one
        for thread in threading.enumerate():
            if thread.name == "beside":
                thread.join(10)

    assert kept == [[MICROMOUSE]]
    assert not [t for t in threading.enumerate() if t.name == "beside" and t.is_alive()]


class TwoSteps(ResearchForm):
    """A form in two steps, as Workday's (`by_step`): its Question set is the first step's, and the second (the essay
    and the questions after it) asks its own once reached (MoreQuestions). Each step asks stuck.written with its
    fields once it filled the rest, before its Next. `nexts`: each Next, with the labels its step held then;
    `rest_filled` is set once the second step's other fields are."""

    by_step = True

    def __init__(self, company: str):
        super().__init__(company)
        at = next(i for i, q in enumerate(self.questions) if q.label.startswith(PROJECT))
        self.steps = [self.questions[:at], self.questions[at:]]
        self.nexts: list[list[str]] = []
        self.rest_filled = threading.Event()

    def question_set(self, url, site):
        return self.steps[0]

    def fill(self, page, questions, answers):
        known, labels = {q.name for q in questions}, {q.name: q.label for q in self.questions}
        page.filled = {}
        for n, step in enumerate(self.steps):
            if new := [q for q in step if q.name not in known]:
                raise MoreQuestions(new)
            names = [q.name for q in step]
            page.filled |= {name: answers[name] for name in names if name in answers}
            if n == 1:
                self.rest_filled.set()
            if (written := stuck.written(names)) is not None:
                answers = written
                page.filled |= {name: answers[name] for name in names if name in answers}
            self.nexts.append([labels[name] for name in names if name in page.filled])
        return {name: value.name if isinstance(value, Path) else value for name, value in page.filled.items()}


def test_a_form_in_steps_fills_the_rest_of_a_step_while_workit_writes_its_essay_then_leaves_it_with_it():
    """Fault: a step's essays are written before the step fills, as a run's are (the step's plan not beside the
    fill), so the form waits on them; or the step is left before they come, so it is saved without them and the form
    filled again for them."""
    form = TwoSteps("Northwood Space")
    claude = WritesWhen(form.rest_filled)  # the essay comes only once the rest of its step is filled

    result = worker.apply_to(POSTING, form, Browser(), ApplicantProfile.load(PROFILE), claude, rehearse=True)

    assert claude.waited is True
    # Step 1 left as the fill reached step 2, then after step 2's plan; step 2 left once, with its essay.
    assert [essay_in(labels) for labels in form.nexts] == [False, False, True]
    assert result.status == "held" and "Pre-submit check failed" not in result.reason, result.reason


class ThreeSteps(TwoSteps):
    """TwoSteps whose essay has a step of its own, and a third step after it that asks a short question WorkIt
    writes too. `given`: each fill's answers, by label."""

    def __init__(self, company: str):
        super().__init__(company)
        self.questions.append(Question("q99", "Which of our products would you most like to work on?", "text", True))
        self.steps = [self.steps[0], self.steps[1][:1], self.steps[1][1:] + self.questions[-1:]]
        self.given: list[dict] = []

    def fill(self, page, questions, answers):
        labels = {q.name: q.label for q in self.questions}
        self.given.append({labels[name]: value for name, value in answers.items()})
        return super().fill(page, questions, answers)


def test_a_step_planned_beside_the_fill_keeps_what_workit_wrote_for_the_steps_before():
    """Fault: a step whose questions WorkIt writes beside the fill is planned with the plan's answers alone, so the
    fill loses what WorkIt wrote for the steps before it: a fill that puts those steps again leaves them blank, and
    its Readback costs a replan and a fill again."""
    form = ThreeSteps("Northwood Space")

    worker.apply_to(POSTING, form, Browser(), ApplicantProfile.load(PROFILE), FakeClaude(essays={PROJECT: MICROMOUSE}),
                    rehearse=True)

    # The fills that reach step 2, then step 3, and the step 2 essay in the one that reaches step 3: no fill after it.
    assert [essay_in(answers) for answers in form.given] == [False, False, True]
