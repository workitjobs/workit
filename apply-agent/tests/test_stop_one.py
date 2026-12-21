"""Stop on one application while its form fills (KAN-957): each place a fill looks for it (stuck.check), and what is
kept of the stopped form. No browser: in CI. The rest is in test_rehearse.py, test_generic_filler.py and
test_dashboard.py."""

import threading
import time
from types import SimpleNamespace

import pytest
from fake_workit import FakeWorkIt, Reply
from fakes import RecordingBoard
from test_open_slots import (  # noqa: F401 (faked: a fixture)
    Board,
    end,
    faked,
    start,
    until,
)

from apply import ask_model, captcha, fill_engine, stuck, worker, workit
from apply.claude_fill import ClaudeFill
from apply.dashboard import Dashboard, NoFrames, Refused
from apply.generic_fill import GenericFiller
from apply.model import Posting


class Stopped(RecordingBoard):
    def letting_go(self, worker: int) -> bool:
        return True


def _waits():
    with stuck.waiting():
        pytest.fail("an AI call went out after Stop")


def _engine():
    fill_engine.call(SimpleNamespace(engine_call=lambda *a: pytest.fail("the engine filled after Stop")), "fill")


def _claude():
    filler = ClaudeFill(claude=None)
    filler._account_pages = SimpleNamespace(release=lambda: None, now=lambda: 0, told=lambda: "")
    filler._drive = lambda *a, **k: pytest.fail("Claude drove the page after Stop")
    filler._session(None, "", "", {}, [])


@pytest.mark.parametrize("step", [lambda: stuck.doing("Filling"), _waits, _engine, _claude],
                         ids=["saying what it does", "an AI call", "the Fill engine", "Claude's drive"])
def test_a_stopped_fill_goes_no_further_than_its_next_step(step):
    """Fault: one kind of step is deaf to Stop, and a fill made of those steps goes on to its end."""
    with stuck.watching(Stopped(), 0), pytest.raises(stuck.LetGo):
        step()
    with stuck.watching(RecordingBoard(), 0):  # not stopped: no step ends (a board of an older shape too)
        stuck.check()


def test_a_fields_own_recovery_never_takes_a_stop_for_a_failed_field():
    """Fault: LetGo as an Exception: a model asked inside a field's fill ends that field alone, and the fill goes on."""
    filler = GenericFiller()
    filler._put_value = lambda *a: stuck.check()
    with stuck.watching(Stopped(), 0), pytest.raises(stuck.LetGo):
        filler._fill_one(None, "g1", "School", None, "Stony Brook")


class StoppedWhen(RecordingBoard):
    """The student presses Stop once `stop` is set."""

    def __init__(self, stop: threading.Event):
        super().__init__()
        self._stop = stop

    def letting_go(self, worker: int) -> bool:
        return self._stop.is_set()


@pytest.mark.parametrize("https", [True, False], ids=["https", "http"])
def test_a_stop_while_workit_answers_ends_the_fill_and_hangs_up_the_call(monkeypatch, tmp_path, https):
    """Fault: the WorkIt call runs on the fill's own thread, so a stopped form holds its slot, and the next job
    waits, until WorkIt answers: up to 5 minutes a try; or the fill lets go but keeps the connection open, so WorkIt
    never hears of the Stop and asks its next models for an answer no one reads (KAN-988). Over HTTPS through the
    pin, as the live API is reached, and over HTTP, as a Developer checkout's local stack is."""
    monkeypatch.setattr(stuck, "STEP", 0.01)
    stop, hung_up = threading.Event(), threading.Event()

    def models_write(seen, fake):
        stop.set()  # the student presses Stop while WorkIt's models write
        seen.connection.settimeout(5)
        try:
            gone = seen.connection.recv(1) == b""  # the app hung up: WorkIt asks no more models
        except TimeoutError:
            gone = False  # the connection stayed open
        except OSError:
            # The app hangs up with no TLS goodbye, which a TLS read can report as an error and not as an end
            # (CI, Linux, 2026-12-11: BrokenPipeError, three runs in a row).
            gone = True
        if gone:
            hung_up.set()
        return Reply(200, {"answer": {}, "tokens": 0})

    with FakeWorkIt(https=https) as fake:
        if https:
            fake.pinned(monkeypatch)
        fake.route("POST", "/apply-app/ask", models_write)
        client = workit.WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain)
        workit.login(client, fake.browser)
        with stuck.watching(StoppedWhen(stop), 0), pytest.raises(stuck.LetGo):
            stuck.Waits(ask_model.WorkItAsk(None, client)).ask_kind("generic_fill.pick", {})
        assert hung_up.wait(5)


def test_a_wait_on_workit_ended_any_other_way_hangs_up_too(monkeypatch):
    """Fault: only a Stop hangs up the call, so a wait that ends another way (Ctrl-C in a terminal's rehearsal, an
    error from the board) leaves WorkIt asking its models for an answer no one reads (KAN-988)."""
    monkeypatch.setattr(stuck, "STEP", 0.01)
    release, hung_up = threading.Event(), threading.Event()

    class Interrupted(RecordingBoard):
        def letting_go(self, worker: int) -> bool:
            raise KeyboardInterrupt

    try:
        with stuck.watching(Interrupted(), 0), pytest.raises(KeyboardInterrupt):
            stuck.call(lambda: release.wait(5), hung_up.set)
        assert hung_up.is_set()
    finally:
        release.set()  # the call the helper waits on answers now, to no one


def test_a_stop_while_workit_is_busy_asks_it_no_more(monkeypatch):
    """Fault: the wait before a retry is deaf to Stop, so a stopped form waits out 5, 20 and 60 s and asks WorkIt
    again each time (KAN-988)."""
    monkeypatch.setattr(stuck, "STEP", 0.01)
    monkeypatch.setattr(ask_model, "BUSY_WAITS", (2,))  # one wait, so the fault fails in 2 s, not 85
    stop, calls = threading.Event(), []

    class BusyWorkIt:
        def call(self, *args, **kwargs):
            calls.append(kwargs)
            stop.set()  # pressed while WorkIt answers that every model is busy
            raise workit.Unreachable("api.workitjobs.ai: 503", 503)

    started = time.monotonic()
    with stuck.watching(StoppedWhen(stop), 0), pytest.raises(stuck.LetGo):
        stuck.Waits(ask_model.WorkItAsk(None, BusyWorkIt())).ask_kind("generic_fill.pick", {})
    assert len(calls) == 1 and time.monotonic() - started < 2


class CaptchaPage:
    def is_closed(self) -> bool:
        return False

    def wait_for_timeout(self, ms: int) -> None:
        time.sleep(0.02)

    def wait_for_load_state(self, timeout: int = 0) -> None:
        pass


@pytest.mark.parametrize("solved", [False, True], ids=["unsolved", "solved as it was stopped"])
def test_stop_at_a_captcha_ends_the_wait_and_never_goes_back_to_filling(monkeypatch, solved):
    """Fault: Stop at a captcha waits out its minutes, or the tile says filling again, which took the Stop back."""
    stopped = threading.Event()
    monkeypatch.setattr(captcha, "pending", lambda page: not (solved and stopped.is_set()))
    profile = SimpleNamespace(policy=lambda key: {"captcha_wait_minutes": 1}.get(key))
    with Dashboard(1, NoFrames(), serve=False) as board:
        board.run(mode="rehearsal")
        board.update(0, company="Acme", status="filling", posting_url="https://j/1")

        def stop():
            board.let_go("tile-0")
            stopped.set()
        threading.Timer(0.2, stop).start()
        began = time.monotonic()
        with stuck.watching(board, 0), pytest.raises(stuck.LetGo):
            captcha.Waiter(board, 0, None, profile, lambda: {"company": "Acme"})("why", CaptchaPage(), "Acme")
        assert time.monotonic() - began < 10
        tile = board.state()["tiles"][0]
        assert tile["status"] == "handoff" and tile["let_go"] is True and board.letting_go(0)


@pytest.mark.parametrize(("ends", "kept"), [(stuck.LetGo(), False), (RuntimeError("a Worker gone"), True)],
                         ids=["stopped", "failed"])
def test_a_stopped_forms_unsent_essays_are_not_kept_for_a_next_try(monkeypatch, ends, kept):
    """Fault: the essays of a form the student stopped stay on the Mac for 14 days (W11)."""
    said = []
    monkeypatch.setattr(worker.unsent, "keep", lambda *a: said.append("kept"))
    monkeypatch.setattr(worker.unsent, "forget", lambda posting: said.append("forgotten"))

    def fill(*a, **k):
        raise ends
    monkeypatch.setattr(worker, "_apply", fill)
    monkeypatch.setattr(worker, "_Planned", lambda *a, **k: SimpleNamespace(posting=Posting("1", "", "", "u"), written=[], _today=None,
                                                                    drop=lambda: None, unsettled=[]))
    with pytest.raises(type(ends)):
        worker.apply_to(Posting("1", "", "", "u"), None, None, None, None, None)
    assert said == ["kept" if kept else "forgotten"]


def test_a_job_the_student_stopped_is_refused_by_the_run_so_start_says_it_waits(faked, tmp_path):
    """Fault: Start says "Added" of a job this run takes no more, and nothing ever starts."""
    links = ["https://jobs.example/stopped", "https://jobs.example/held"]
    run, board = faked({link: ["held"] for link in links}), Board()
    thread = start(links, board, tmp_path, workers=2)
    until(lambda: len(run.open) == 2, "both forms to be held")
    board.let_go.add(0)
    until(lambda: len(run.open) == 1, "the stopped form to close")

    with pytest.raises(Refused, match="You stopped this one"):
        board.into(links[0], 0)
    assert board.into(links[1], 1, running=False)["already"] is True  # the other is still in the run
    end(board, thread)
