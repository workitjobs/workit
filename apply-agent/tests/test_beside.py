"""A helper thread that works for a form while its thread fills (stuck.beside, KAN-1055): it shares the form's
watch, trace and counts, keeps its own stoppable depth and model call, and ends when the form stops, drops it or
Resume stops its wait. No browser: in CI."""

import contextvars
import json
import threading
from datetime import date

import pytest
from fakes import RecordingBoard

from apply import stuck, trace, usage
from apply.model import Question


class Board(RecordingBoard):
    """A board whose student can Stop (`stopped`), press Resume (`presses`) and take questions (`taken`)."""

    def __init__(self):
        super().__init__()
        self.stopped, self.presses, self.taken = False, 0, set()

    def letting_go(self, worker: int) -> bool:
        return self.stopped

    def resumed(self, worker: int) -> bool:
        pressed, self.presses = self.presses > 0, max(self.presses - 1, 0)
        return pressed

    def yours(self, worker: int) -> frozenset[str]:
        return frozenset(self.taken)


class Adapter:
    """A model adapter, as the counts know one: by itself (usage.spend)."""


def test_a_helper_counts_traces_and_stops_as_its_form_does(tmp_path):
    """Fault: the helper starts in a context of its own, or before the form's counts exist, so its tokens, its usage
    rows and its trace lines are lost, and a Stop never reaches its call, which WorkIt then answers in full."""
    board, adapter, hung_up, release = Board(), Adapter(), threading.Event(), threading.Event()

    def form() -> tuple:
        with trace.tracing("a-1", "https://f/1", tmp_path, date(2026, 12, 15)) as path, stuck.watching(board, 0):
            def work():
                usage.add("essays.write", "workit", None, tokens=40)
                usage.spend(adapter, 40)
                trace.event("claude", block="ask", ask_kind="essays.write")
                return stuck.call(lambda: release.wait(5), hung_up.set)  # then waits on WorkIt's answer

            pending = stuck.beside(work)
            board.stopped = True
            with pytest.raises(stuck.LetGo):
                pending.take()
            assert hung_up.wait(5)  # the helper saw the Stop too
        return path, usage.spent(adapter), usage.snapshot()

    try:
        # A Worker's thread before its first count: beside makes the counts it shares with the helper.
        path, spent, rows = contextvars.Context().run(form)
    finally:
        release.set()
    assert spent == 40 and rows["write"]["calls"] == 1
    assert "essays.write" in [json.loads(line).get("ask_kind") for line in path.read_text().splitlines()]


def test_the_student_takes_the_helpers_questions_and_the_form_waits_on_unharmed():
    """Fault: the helper shares the form's stoppable depth, so Resume would stop the helper's waits; or its model
    call, so Write It Myself on the essays hangs up the form's own wait, which then fails."""
    board, hung_up, release = Board(), threading.Event(), threading.Event()
    try:
        with stuck.watching(board, 0), stuck.stoppable():
            def work():
                assert stuck.presses() is None  # Resume stops the form's take, never the helper's waits
                try:
                    with stuck.asking(["why"]):
                        return stuck.call(lambda: release.wait(5), hung_up.set)
                except stuck.Yours:
                    return "theirs"

            pending = stuck.beside(work)
            board.taken.add("why")
            assert pending.take() == "theirs"
        assert hung_up.is_set()
    finally:
        release.set()


@pytest.mark.parametrize("ends", ["dropped", "resume"])
def test_a_helper_the_form_drops_or_resume_stops_hangs_up_its_call(ends):
    """Fault: a helper the form dropped (its fill failed, or ended) goes on asking, and WorkIt answers in full; or
    Resume on the form's wait for the helper is never heard."""
    board, hung_up, release = Board(), threading.Event(), threading.Event()
    try:
        with stuck.watching(board, 0), stuck.stoppable():
            pending = stuck.beside(lambda: stuck.call(lambda: release.wait(5), hung_up.set))
            if ends == "dropped":
                pending.drop()
            else:
                board.presses = 1
                with pytest.raises(stuck.Stopped):
                    pending.take()
            assert hung_up.wait(5)
    finally:
        release.set()


def test_a_dropped_helper_shows_nothing_on_its_tile():
    """Fault: a helper its form dropped still shows its rows, or clears them, on the tile until its next look, when
    that tile may show the Worker's next form."""
    board, inside, release = Board(), threading.Event(), threading.Event()
    with stuck.watching(board, 0):
        def work():
            with stuck.writing([Question("q1", "Why us?", "textarea")]):
                inside.set()
                release.wait(5)
                stuck.stage(["q1"], "planning")

        pending = stuck.beside(work)
        assert inside.wait(5)
        pending.drop()
        board.update(0, writing=["the next form's"])
        release.set()
        for helper in [t for t in threading.enumerate() if t.name == "beside"]:
            helper.join(5)
    assert board.captions[0]["writing"] == ["the next form's"]
