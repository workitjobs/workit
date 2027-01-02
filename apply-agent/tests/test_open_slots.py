"""A rehearsal's places among the open forms (rehearsal.OPEN_FORMS) and its Workers' turns, with each fill faked:
every path a job ends on gives its place back once, and the next queued job starts. No browser."""

import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from fakes import FakeClaude, FakeClock, FakeMailbox, RecordingBoard, ScriptedUsage
from test_run_answers import profile_with

from apply import fill_engine, rehearsal
from apply.adapters import Adapters, UsageReading
from apply.clock import SystemClock
from apply.feed import SimplifyFeed
from apply.model import Posting, Status
from apply.plain.bridge import WorkerGone
from apply.profile import ApplicantProfile
from apply.tracker import InMemoryTracker

NOW = datetime(2026, 11, 26, 9, 30)
WAIT = 20.0  # seconds a test waits for the run to reach a state before it fails


class Page:
    """A form's page, open until the test or the run closes it."""

    def __init__(self):
        self.closed = False

    def is_closed(self) -> bool:
        return self.closed


class Site:
    """No browser: rehearsal._rehearse is faked, so nothing opens through it. Each Worker's Chrome runs, but those
    in `dead`, which don't start again either."""

    def __init__(self):
        self.dead: set[int] = set()
        self.relaunched: list[int] = []

    def running(self, worker: int) -> bool:
        return worker not in self.dead

    def relaunch(self, worker: int) -> bool:
        self.relaunched.append(worker)
        return worker not in self.dead

    def fetch(self, url, body=None):
        return b""

    @contextmanager
    def open(self, url, worker=0):
        yield Page()


class Run:
    """The faked fills of one rehearsal: each link's `plan` says how its fill ends, and `open` holds the tiles whose
    page waits on the student now."""

    def __init__(self, plans: dict[str, list[str]]):
        self.plans = plans  # link -> how each fill of it ends, in turn
        self.started: list[str] = []  # each fill's link, as it started
        self.workers: list[tuple[str, int]] = []  # each fill's link and the Worker it filled in
        self.gone_after = 0  # a "gone" fill raises once this many fills have started
        self.open: set[int] = set()  # tiles with a page open now
        self.most = 0  # the most pages open at once
        self.filling = 0  # fills under way now
        self.go = threading.Event()  # set: each fill under way ends
        self.lock = threading.Lock()

    def fill(self, url, site, adapters, profile, calibration, accounts, n, *args, **kw) -> rehearsal.Rehearsed:
        with self.lock:
            self.started.append(url)
            self.workers.append((url, site.worker))
            how = self.plans[url].pop(0)
        posting = Posting(f"id-{n}", "Company", "Role", url)
        if how == "raises":
            raise RuntimeError("the filler broke")
        if how == "gone":  # its Worker's Chrome went mid-fill: raised for the caller, or a failed fill
            ending = time.monotonic() + WAIT
            while len(self.started) < self.gone_after and time.monotonic() < ending:
                time.sleep(0.02)
            if kw.get("gone_raises"):
                raise WorkerGone(f"plain Worker {site.worker + 1} is gone")
            how = "failed"
        if how == "fills":  # it fills till the test lets it end, held: a Worker's turn taken meanwhile
            with self.lock:
                self.filling += 1
            self.go.wait(WAIT)
            with self.lock:
                self.filling -= 1
            how = "held"
        if how in ("held", "failed here", "not eligible here"):  # its page stays open for the student
            site._page = Page()
            with self.lock:
                self.open.add(n)
                self.most = max(self.most, len(self.open))
        adapters.board.update(n, status="filling" if how == "held" else how, again=False)
        outcome = {"held": rehearsal.READY, "already": rehearsal.ALREADY,
                   "not eligible": rehearsal.OUTCOMES[Status.NOT_ELIGIBLE],
                   "not eligible here": rehearsal.OUTCOMES[Status.NOT_ELIGIBLE]}.get(how, rehearsal.FAILED)
        return rehearsal.Rehearsed(posting, outcome, how)

    def closed(self, n: int) -> None:
        with self.lock:
            self.open.discard(n)


def fake_hold(run: Run):
    """_Kept.hold, with no page of its own: it waits while its page is open, until the run ends or the student lets
    it go (the Board's let_go_asked)."""

    def hold(self, release, *args, resume=None, let_go=lambda: False, **kw):
        while not release.is_set():
            if self._page is None or self._page.is_closed() or let_go():
                return ""
            if resume and resume(self._page):
                return rehearsal.RESUME
            time.sleep(0.02)
        return ""
    return hold


@pytest.fixture
def faked(monkeypatch):
    monkeypatch.setattr(fill_engine, "ready", lambda: None)

    def made(plans: dict[str, list[str]]) -> Run:
        run = Run(plans)
        monkeypatch.setattr(rehearsal, "_rehearse", run.fill)
        monkeypatch.setattr(rehearsal._Kept, "hold", fake_hold(run))
        close = rehearsal._Kept.close

        def closing(self):
            if self._page is not None:
                run.closed(self.n)
            close(self)
        monkeypatch.setattr(rehearsal._Kept, "close", closing)
        made_kept = rehearsal._Kept.__init__

        def kept(self, site, worker, shown=lambda tab: None):
            made_kept(self, site, worker, shown)
            self.n = worker
        monkeypatch.setattr(rehearsal._Kept, "__init__", kept)
        return run
    return made


class Board(RecordingBoard):
    """The window: Stop applying, and Not applying to this one on each tile named in `let_go`."""

    def __init__(self):
        super().__init__()
        self.let_go: set[int] = set()

    def stopping(self, stop):
        self.stop = stop

    def removing(self, remove):
        self.remove = remove

    def taking(self, into):
        self.into = into

    def let_go_asked(self, worker: int) -> bool:
        return worker in self.let_go


def start(links: list[str], board: Board, tmp_path, workers: int = 1, site: Site | None = None, **more) -> threading.Thread:
    adapters = Adapters(feed=SimplifyFeed(lambda: b"[]"), site=site or Site(), claude=FakeClaude(), tracker=InMemoryTracker(),
                        mailbox=FakeMailbox(), **{"usage": ScriptedUsage(), "clock": FakeClock(NOW)} | more, board=board)
    profile = ApplicantProfile.load(profile_with(tmp_path))
    thread = threading.Thread(target=rehearsal.rehearse, args=(links, adapters, profile, workers),
                              kwargs={"keep_open": True, "out": lambda line: None}, daemon=True)
    thread.start()
    return thread


def until(check, what: str) -> None:
    ending = time.monotonic() + WAIT
    while not check():
        if time.monotonic() > ending:
            pytest.fail(f"waited {WAIT:.0f} s for {what}")
        time.sleep(0.02)


def end(board: Board, thread: threading.Thread) -> None:
    board.stop()
    thread.join(WAIT)
    assert not thread.is_alive()


@pytest.mark.filterwarnings("ignore::pytest.PytestUnhandledThreadExceptionWarning")  # the job that raises
def test_each_way_a_job_fails_gives_its_place_back_and_the_next_queued_job_starts(monkeypatch, faked, tmp_path):
    """Fault: a job that failed, raised, was already applied to, or was ruled out with no page left kept its place
    among the open forms, so jobs stayed queued with Workers free (run10, 2026-11-26: five failed jobs, one form
    filling, three queued)."""
    monkeypatch.setattr(rehearsal, "OPEN_FORMS", 0)  # with one Worker: one form open at once
    ends = ["raises", "failed", "already", "not eligible", "failed"]  # none leaves a page open
    links = [f"https://jobs.example/{k}" for k in range(len(ends))]
    run = faked({link: [how] for link, how in zip(links, ends)})
    board = Board()
    thread = start(links, board, tmp_path)

    # Queued jobs take a freed place in no set order, so none here keeps a page: one that did would hold the only
    # place, and the jobs queued behind it would wait on the student, as they should.
    until(lambda: len(run.started) == len(links), "every queued job to start")
    end(board, thread)
    assert sorted(run.started) == links  # each started once, a place freed by the one before


def test_a_failed_form_still_open_holds_its_place_until_let_go_and_never_twice(monkeypatch, faked, tmp_path):
    """Fault: a place given back twice (once as the student lets the form go, once as its thread ends) lets two
    forms open under a cap of one."""
    monkeypatch.setattr(rehearsal, "OPEN_FORMS", 0)  # with one Worker: one form open at once
    links = [f"https://jobs.example/{k}" for k in range(3)]
    run = faked({links[0]: ["failed here"], links[1]: ["held"], links[2]: ["held"]})
    board = Board()
    thread = start(links, board, tmp_path)

    until(lambda: run.started == links[:1], "the first job to start")
    time.sleep(0.5)
    assert run.started == links[:1]  # its page is open for the student: it waits on them, so nothing else opens
    board.let_go.add(0)
    until(lambda: len(run.started) == 2, "the second job to start once the first was let go")
    time.sleep(0.5)
    assert len(run.started) == 2 and run.most == 1  # the first's place came back once: only one job took it
    end(board, thread)


def test_fill_it_anyway_takes_a_place_again_before_it_fills(monkeypatch, faked, tmp_path):
    """Fault: a ruled-out job whose page is gone waits for Fill it anyway holding no place, then fills past the cap."""
    monkeypatch.setattr(rehearsal, "OPEN_FORMS", 0)  # with one Worker: one form open at once
    links = ["https://jobs.example/ruled-out", "https://jobs.example/next"]
    run = faked({links[0]: ["not eligible", "held"], links[1]: ["held"]})
    pressed = []

    class Pressing(Board):
        def resumed(self, worker: int) -> bool:  # Fill it anyway, pressed once the next job holds the place
            if worker == 0 and links[1] in run.started and not pressed:
                pressed.append(True)
                return True
            return False

    board = Pressing()
    thread = start(links, board, tmp_path)

    until(lambda: pressed, "Fill it anyway to be pressed")
    time.sleep(0.5)
    assert run.started == links  # the ruled-out job waits for the next one's place
    board.let_go.add(1)
    until(lambda: run.started == links + links[:1], "the ruled-out job to fill again")
    assert run.most == 1
    end(board, thread)


def test_forms_waiting_on_the_student_never_leave_a_worker_idle_while_jobs_are_queued(monkeypatch, faked, tmp_path):
    """Fault: the forms waiting on the student and the ones filling shared one cap, so with OPEN_FORMS held only
    one Worker of four filled while jobs were queued (run10, 2026-11-26)."""
    monkeypatch.setattr(rehearsal, "OPEN_FORMS", 2)
    links = [f"https://jobs.example/{k}" for k in range(5)]
    run = faked({link: ["held"] if k < 2 else ["fills"] for k, link in enumerate(links)})
    board = Board()
    thread = start(links, board, tmp_path, workers=2)

    until(lambda: run.filling == 2, "both Workers to fill beside the two forms waiting on the student")
    time.sleep(0.5)
    assert len(run.started) == 4  # two waiting and two filling: the fifth waits for a place
    assert {"open_forms": 4} in board.runs  # the window's cap: every place, when all hold a form waiting on the student
    board.let_go.add(0)
    until(lambda: len(run.started) == 5, "the fifth job to start once a form was let go")
    run.go.set()
    end(board, thread)


def test_a_worker_whose_chrome_went_is_started_again_and_the_job_fills_anew_once(faked, tmp_path):
    """Fault: a Worker's Chrome gone mid-fill (WorkerGone) failed the job, or filled it again and again."""
    links = ["https://jobs.example/gone", "https://jobs.example/gone-twice"]
    run = faked({links[0]: ["gone", "held"], links[1]: ["gone", "gone"]})
    site, board = Site(), Board()
    thread = start(links, board, tmp_path, workers=2, site=site)

    until(lambda: len(run.started) == 4, "each job to fill once more")
    time.sleep(0.5)
    end(board, thread)
    assert sorted(run.workers) == sorted([(links[0], 0), (links[0], 0), (links[1], 1), (links[1], 1)])
    assert sorted(site.relaunched) == [0, 1]  # each Chrome started again on its own Worker, once
    assert board.captions[0]["status"] == "filling" and board.captions[1]["status"] == "failed"


def test_a_worker_that_wont_start_again_is_retired_and_its_jobs_go_to_the_others(faked, tmp_path):
    """Fault: a link sent in after a Worker's Chrome died went to it all the same, and failed minutes and many
    tokens later (run10, 2026-11-26: plain Worker 1)."""
    links = ["https://jobs.example/on-dead", "https://jobs.example/beside"]
    late = "https://jobs.example/sent-in-later"
    run = faked({links[0]: ["gone", "held"], links[1]: ["held"], late: ["held"]})
    run.gone_after = 2  # both Workers filled in once, so the other one is this run's
    site, board = Site(), Board()
    site.dead.add(0)
    thread = start(links, board, tmp_path, workers=2, site=site)

    until(lambda: len(run.started) == 3, "the job on the dead Worker to fill again")
    assert run.workers[-1] == (links[0], 1)  # in the other Worker
    assert board.into(late, 0)["worker"] == 1  # sent to the dead one, it goes to the other too
    until(lambda: late in run.started, "the link sent in to start")
    end(board, thread)
    assert run.workers[-1] == (late, 1) and site.relaunched == [0]


class _Workers:
    """PlainWorkers without Chrome: launch starts a fresh connection, or raises `fails`."""

    def __init__(self, fails: Exception | None = None):
        self.running, self.calls, self.fails, self.hello = {}, [], fails, None
        self.bridge = SimpleNamespace(connection=lambda k: self.hello)
        self.profiles = None

    def stop(self, worker: int) -> None:
        self.calls.append(("stop", worker))
        self.running.pop(worker, None)

    def launch(self, worker: int = 0):
        self.calls.append(("launch", worker))
        if self.fails:
            raise self.fails
        self.running[worker] = SimpleNamespace(connection=_connection(closed=False))
        return self.running[worker]


def _connection(closed: bool):
    event = threading.Event()
    if closed:
        event.set()
    return SimpleNamespace(closed=event)


def test_relaunch_starts_a_gone_chrome_again_on_its_profile_or_says_it_wont():
    """Fault: a Worker whose Chrome went was retired though it would start again, or counted as running when not."""
    from apply.plain.site import PlainSite

    workers = _Workers()
    site = PlainSite(workers, fetcher=object())
    workers.running[1] = SimpleNamespace(connection=_connection(closed=False))
    assert site.relaunch(1) and workers.calls == []  # still up (another form started it): left as it is

    workers.running[1].connection = _connection(closed=True)
    workers.hello = _connection(closed=False)
    assert site.relaunch(1) and workers.calls == [] and workers.running[1].connection is workers.hello

    workers.hello = None
    workers.running[1].connection = _connection(closed=True)
    assert site.relaunch(1) and workers.calls == [("stop", 1), ("launch", 1)] and site.running(1)

    dead = _Workers(fails=RuntimeError("Chrome won't start"))
    dead.running[0] = SimpleNamespace(connection=_connection(closed=True))
    assert not PlainSite(dead, fetcher=object()).relaunch(0)
    assert dead.calls == [("stop", 0), ("launch", 0)]


ORACLE = "https://abcd.fa.ocs.oraclecloud.com/hcmUI/CandidateExperience/en/sites/Careers/job/{}"


def test_forms_of_one_oracle_site_open_one_at_a_time(monkeypatch, faked, tmp_path):
    """Fault: two tiles of one Oracle site signed in one after the other, and the second's sign-in signed out the
    first, whose Submit Oracle then refused ("another browser tab", Honeywell, live 2026-11-27)."""
    links = [ORACLE.format(1), ORACLE.format(2), "https://jobs.example/other",
             ORACLE.format(3).replace("/sites/Careers/", "/sites/Other/")]
    run = faked({link: ["held"] for link in links})
    board = Board()
    thread = start(links, board, tmp_path, workers=4)

    until(lambda: len(run.started) == 3, "the forms of other sites to open beside the first")
    time.sleep(0.5)
    assert ORACLE.format(2) not in run.started  # the same site's second waits while the first's page waits on him
    board.let_go.add(0)  # tile 0: the first link
    until(lambda: ORACLE.format(2) in run.started, "the same site's second form once the first was let go")
    end(board, thread)


def test_only_an_oracle_sites_forms_wait_their_turn():
    assert rehearsal.sign_in_alone(ORACLE.format(1)) == "abcd.fa.ocs.oraclecloud.com/Careers"
    assert rehearsal.sign_in_alone("https://jobs.lever.co/acme/1") == ""


@pytest.mark.parametrize("new_only", [None, True, False], ids=["removed one by one", "Stop new ones only", "Stop"])
def test_jobs_paused_at_the_usage_limit_hear_remove_and_stop_at_once(faked, tmp_path, new_only):
    """Fault: a job waiting for the Usage cap to reset is deaf to Remove and Stop, so a run emptied or stopped at the
    cap goes on to the reset, hours later, and the jobs behind it each ask WorkIt again (live, 2026-11-29)."""
    links = [f"https://jobs.example/{k}" for k in range(3)]
    run, board, readings = faked({link: ["held"] for link in links}), Board(), []
    reset = datetime.now() + timedelta(hours=2)
    usage = ScriptedUsage(lambda: readings.append(1) or UsageReading(limited=True, resets_at=reset))
    thread = start(links, board, tmp_path, usage=usage, clock=SystemClock())
    until(lambda: readings, "the first job to pause at the limit")
    asked = len(readings)

    if new_only is None:
        first, *rest = [r["waiting"] for r in board.runs if "waiting" in r][-1]
        for link in (*rest, first):
            assert board.remove(link)
    else:
        board.stop(new_only=new_only)
    thread.join(5)

    assert not thread.is_alive()
    assert run.started == [] and len(readings) == asked
    assert [r for r in board.runs if "paused_until" in r][-1] == {"paused_until": None}  # the window says paused no more


def test_removing_one_paused_job_leaves_the_others_paused(faked, tmp_path):
    """Fault: the window stops saying the run is paused as one of its paused jobs is removed."""
    links = [f"https://jobs.example/{k}" for k in range(2)]
    run, board, readings = faked({link: ["held"] for link in links}), Board(), []
    reset = datetime.now() + timedelta(hours=2)
    usage = ScriptedUsage(lambda: readings.append(1) or UsageReading(limited=True, resets_at=reset))
    thread = start(links, board, tmp_path, workers=2, usage=usage, clock=SystemClock())
    until(lambda: len(readings) == 2, "both jobs to pause at the limit")

    assert board.remove(links[0])
    time.sleep(1.5)  # past the removed job's next look: it has ended

    assert [r for r in board.runs if "paused_until" in r][-1]["paused_until"]
    assert thread.is_alive() and run.started == []
    end(board, thread)


def test_a_job_is_starting_from_its_turn_till_its_tile_shows_it(monkeypatch, faked, tmp_path):
    """Fault: a job left "waiting" as its Worker took it, and its tile said nothing for a second or more (its posting is
    read first), so the window showed it nowhere and could say that every application is done (NixOS, 2026-12-26)."""
    link, board = "https://jobs.example/0", Board()
    run, tile = faked({link: ["fills"]}), threading.Event()

    def fill(*args, on_tile=lambda: None, **kw):
        tile.wait(WAIT)
        on_tile()
        return run.fill(*args, **kw)
    monkeypatch.setattr(rehearsal, "_rehearse", fill)
    told = lambda: [(r["waiting"], r["starting"]) for r in board.runs if "starting" in r]
    thread = start([link], board, tmp_path)
    until(lambda: told() and told()[-1] == ([], [link]), "the job to be starting")
    tile.set()
    until(lambda: told()[-1] == ([], []), "its tile to take it over")
    run.go.set()
    end(board, thread)


def test_a_job_that_ends_with_no_tile_is_not_starting_for_ever(faked, tmp_path):
    """Fault: a job whose fill broke before its tile said anything stays "Starting…" for the rest of the run."""
    links, board = [f"https://jobs.example/{k}" for k in range(2)], Board()
    run = faked({links[0]: ["failed"], links[1]: ["held"]})
    thread = start(links, board, tmp_path)
    until(lambda: len(run.started) == 2, "both jobs to start")
    until(lambda: links[0] not in [r["starting"] for r in board.runs if "starting" in r][-1], "the first to end")
    end(board, thread)


def test_a_fill_says_when_its_tile_shows_the_job(tmp_path):
    """Fault: rehearsal._rehearse never says so, and the window shows the job as starting beside its own tile."""
    board, seen = RecordingBoard(), []
    adapters = Adapters(feed=SimplifyFeed(lambda: b"[]"), site=Site(), claude=FakeClaude(), tracker=InMemoryTracker(),
                        mailbox=FakeMailbox(), usage=ScriptedUsage(), clock=FakeClock(NOW), board=board)
    adapters.applied_before = SimpleNamespace(of=lambda posting, url: SimpleNamespace(said=lambda: "Already applied"))
    done = rehearsal._rehearse("https://jobs.lever.co/acme/1", Site(), adapters, ApplicantProfile.load(profile_with(tmp_path)),
                               lambda: "", None, 0, on_tile=lambda: seen.append(True))
    assert done.outcome == rehearsal.ALREADY and seen == [True]
