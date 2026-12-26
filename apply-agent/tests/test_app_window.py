"""WorkIt Auto Apply's window with no port (KAN-858, W5 step 2; D11, D12): the Apply window's routes answered through
pywebview's bridge in this process, its tiles' frames and files, and the sign-in, against a fake WorkIt. No window
and no browser: in CI. tests/test_app_window_page.py runs the page's shim in Chromium."""

import base64
import sys
import types
from urllib.parse import parse_qs, urlsplit

import pytest
from fake_workit import FakeWorkIt

from apply import app_window, auto_submit, build, dashboard, first_run, workit
from apply.answer_bank import AnswerBank
from apply.app_window import SHIM, Bridge, first_run_page
from apply.dashboard import NO_PORT, Dashboard
from apply.first_run import READY, SCREEN
from apply.workit import WorkIt

JPEG = b"\xff\xd8\xff\xe0 a frame"


class OneFrame:
    """Worker 0 has shown frame number 3."""

    def frame(self, worker, tab=None):
        return JPEG

    def wait(self, worker, after, timeout, tab=None):
        return (JPEG, 3) if after < 3 else (None, after)

    def input(self, worker, event, tab=None):
        return None

    def chooser(self, worker, tab=None):
        return None

    def field_error(self, worker):
        return ""


class Window:
    """pywebview's window, as the bridge uses it."""

    def __init__(self):
        self.loaded: list[str] = []

    def load_html(self, html: str) -> None:
        self.loaded.append(html)


class Steps:
    """First run (apply.first_run.FirstRun), at the step a test sets."""

    def __init__(self, now: str):
        self.now = now

    def step(self) -> str:
        return self.now

    def state(self) -> dict:
        return {"step": self.now, "lines": [], "running": False, "waiting": False, "failed": ""}


def no_server(*_, **__):
    raise AssertionError("the window opened a port")


@pytest.fixture
def board(monkeypatch):
    # Fault: Dashboard(serve=False) still binds 127.0.0.1, so a program on the computer could reach the routes.
    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", no_server)
    with Dashboard(1, OneFrame(), serve=False) as made:
        yield made


def test_the_window_opens_no_port(board):
    assert board.url == NO_PORT


def test_a_request_through_the_bridge_meets_the_servers_own_checks(board):
    """Fault: the bridge drops the page's headers or body, or answers past the routes' token checks."""
    bridge = Bridge(board, WorkIt(workit.LIVE))
    state = bridge.request("GET", "/state?front=1")
    assert state["status"] == 200 and "tiles" in state["body"]
    assert bridge.request("POST", "/start", {}, "not the token")["status"] == 403
    assert bridge.request("POST", "/start", {}, board.token)["status"] == 204
    assert bridge.request("GET", "/ask/1")["status"] == 403  # no X-Apply-Token header
    assert bridge.request("GET", "/ask/1", {"x-apply-token": board.token})["status"] == 404  # past the check


def test_the_frame_streams_are_never_served_through_the_bridge(board):
    """Fault: /frames through the bridge, an answer that never ends, which held the page's request forever."""
    assert Bridge(board, WorkIt(workit.LIVE)).request("GET", "/frames")["status"] == 404


def test_the_tiles_get_only_frames_newer_than_they_have(board, monkeypatch):
    """Fault: a frame sent again, or none sent at all."""
    monkeypatch.setattr(app_window, "FRAMES_WAIT", 0.05)
    bridge = Bridge(board, WorkIt(workit.LIVE))
    [frame] = bridge.frames({})
    assert (frame["tile"], frame["number"], base64.b64decode(frame["jpeg"])) == (0, 3, JPEG)
    assert bridge.frames({"0": 3}) == []


def test_only_the_tile_the_window_asks_for_alone_is_watched(monkeypatch):
    """Fault: the live view's ask for its one tile never reaches the frame source (a dropped argument, a wrong name
    behind `_Shown`'s getattr), so a plain Worker sends its form's picture at the slow rate while the student watches;
    or the Queue's ask for every tile marks them all, and every form is sent at the full rate; or the developer's
    board, which shows every tile live, marks none in the window with no port."""
    class Watched(OneFrame):
        def __init__(self):
            self.asked = []

        def watching(self, worker):
            self.asked.append(worker)

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", no_server)
    monkeypatch.setattr(app_window, "FRAMES_WAIT", 0.05)
    source = Watched()
    with Dashboard(1, source, serve=False) as board:
        bridge = Bridge(board, WorkIt(workit.LIVE))
        bridge.frames({})
        every = list(source.asked)
        bridge.frames({}, 0)
        alone = list(source.asked)
        source.asked.clear()
        bridge.frames({}, None, True)

    assert every == [] and set(alone) == {0} and set(source.asked) == {0}


def test_only_a_file_a_tile_lists_opens(board, tmp_path):
    """Fault: any path the page names opens on the computer."""
    sent = tmp_path / "resume.pdf"
    sent.write_bytes(b"%PDF-1.4")
    opened = []
    bridge = Bridge(board, WorkIt(workit.LIVE), opened.append)
    assert not bridge.open("/file/0/0") and opened == []
    board.update(0, files=[{"label": "Resume", "path": str(sent)}])
    assert bridge.open("/file/0/0") and opened == [sent.as_uri()]
    assert not bridge.open("/file/0/1")


def test_only_a_posting_a_tile_lists_opens_in_the_browser(board):
    """Fault: the page names any link, or a non-web one, and it opens on the computer."""
    opened = []
    bridge = Bridge(board, WorkIt(workit.LIVE), opened.append)
    assert not bridge.open_posting("https://jobs.example/1") and opened == []
    board.update(0, posting_url="https://jobs.example/1")
    board.update(1, posting_url="file:///etc/hosts")
    assert bridge.open_posting("https://jobs.example/1") and opened == ["https://jobs.example/1"]
    assert not bridge.open_posting("file:///etc/hosts") and not bridge.open_posting("https://jobs.example/2")
    assert opened == ["https://jobs.example/1"]


def test_the_shim_comes_before_the_pages_scripts(board):
    """Fault: the page's first fetch goes out before the shim replaces fetch, to an address with no server."""
    page = app_window.page(board)
    assert page.index(SHIM) < page.index("const workers")


def test_the_apps_window_shows_the_student_page_with_the_shim_and_the_token_before_its_scripts(board):
    """Fault: the app's window still shows the developer page, or the student page's first fetch goes out before the
    shim replaces fetch, or without the window's token, so every edit is refused."""
    bridge = Bridge(board, WorkIt(workit.LIVE), start=lambda links, show, jobs: None)
    page = bridge._page()
    assert page == app_window.student_page(board)
    assert "Nothing Queued Yet" in page and "const workers" not in page  # the Queue tab's empty state
    script = page.index("<script type=\"module\"")
    assert page.index(SHIM) < script
    assert page.index(f'window.APPLY_TOKEN = "{board.token}"') < script


def test_a_student_page_built_without_its_charset_meta_still_gets_the_shim_and_token_first(board, tmp_path, monkeypatch):
    """Fault: a build that writes <meta charset> another way leaves the shim and token out, so the page runs the mock."""
    built = tmp_path / "index.html"
    built.write_text('<!doctype html><meta charset=UTF-8><script type="module">go()</script>', encoding="utf-8")
    monkeypatch.setattr(app_window, "STUDENT_PAGE", built)
    page = app_window.student_page(board)
    script = page.index('<script type="module"')
    assert page.index(SHIM) < script
    assert page.index(f'window.APPLY_TOKEN = "{board.token}"') < script


def test_a_window_that_runs_nothing_keeps_the_developer_page(board):
    """Fault: a Developer checkout's window, which has no queue or Start, loses the developer page."""
    assert Bridge(board, WorkIt(workit.LIVE))._page() == app_window.page(board)


def test_sign_in_opens_workits_page_and_its_code_signs_the_window_in(board, tmp_path):
    """Fault: the window keeps no verifier, shows the Apply window before first run is done, or never after it; or
    Find jobs opens on the last student's filters, picks and lists."""
    with FakeWorkIt() as fake:
        opened, window, steps = [], Window(), Steps(SCREEN)
        bridge = Bridge(board, WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain), opened.append, steps)
        bridge._window = window
        assert bridge._html() == app_window.sign_in_page()  # signed out: the student page's connect screen
        assert "error" in bridge.trade("a code")  # no sign-in started

        url = bridge.sign_in()
        assert opened == [url] and url.startswith(f"{fake.url}/app-sign-in?challenge=")
        assert "error" in bridge.trade("not the page's code")
        assert "error" in bridge.trade(fake.browser(url))  # a refused code spends the sign-in: press it again

        bridge.keep_find({"filters": {"q": ["robots"]}, "sort": "match", "picked": [], "hidden": []})
        bridge.keep_list("k", {"jobs": [{"id": "j0"}]})
        url = bridge.sign_in()
        assert bridge.trade(fake.browser(url)) == {"email": "test.person@example.com"}
        assert bridge.find_kept() == {}
        assert bridge.signed_in() and window.loaded == [first_run_page()]
        bridge.go_on()
        assert window.loaded == [first_run_page()]  # a step is left: still first run
        steps.now = READY
        bridge.go_on()
        assert window.loaded == [first_run_page(), app_window.page(board)]


class Link:
    """apply.sign_in_link, as the bridge uses it: the helper's link, handed once."""

    def __init__(self):
        self.calls: list[str] = []
        self.handed: str | None = None

    def ready(self) -> bool:
        self.calls.append("ready")
        return True

    def clear(self) -> None:
        self.calls.append("clear")
        self.handed = None

    def take(self) -> str | None:
        link, self.handed = self.handed, None
        return link


def test_the_sign_in_pages_link_signs_the_window_in_with_nothing_pasted(board, tmp_path):
    """Fault: the page's Open WorkIt Auto Apply led nowhere from a checkout (macOS hands workit-auto-apply:// only to
    a bundle), so a student who isn't an admin, shown no code, couldn't sign in."""
    with FakeWorkIt() as fake:
        window, link, fronts = Window(), Link(), []
        bridge = Bridge(board, WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain), lambda url: None,
                        Steps(SCREEN), link=link, forward=lambda: fronts.append(1))
        bridge._window = window
        link.handed = "workit-auto-apply://signed-in?code=stale"
        assert bridge.take_link() == {} and link.handed  # no sign-in started: nothing taken

        url = bridge.sign_in()
        assert link.calls == ["ready", "clear"] and link.handed is None  # registered, and the old link forgotten
        assert bridge.take_link() == {} and fronts == []  # the student hasn't pressed Open WorkIt Auto Apply yet
        link.handed = "workit-auto-apply://signed-in?code=" + fake.browser(url)
        assert bridge.take_link() == {"email": "test.person@example.com"}
        assert bridge.signed_in() and window.loaded == [first_run_page()]
        assert fronts == [1]  # Fault: the window stayed behind the browser, so the student didn't see it sign in


def test_create_a_workit_account_comes_back_to_the_apps_sign_in(board, tmp_path):
    """Fault (KAN-934): Create one opens a sign-up that never leads back to the app, or the window keeps no verifier
    for it, so an account that signs in there can't finish the app's sign-in."""
    with FakeWorkIt() as fake:
        opened, link = [], Link()
        bridge = Bridge(board, WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain), opened.append,
                        Steps(SCREEN), link=link, forward=lambda: None)
        url = bridge.sign_up()
        assert opened == [url] and link.calls == ["ready", "clear"]
        page = urlsplit(url)
        assert f"{page.scheme}://{page.netloc}" == fake.url and page.path == "/signup"
        back = parse_qs(page.query)["next"][0]  # where /signup sends an account once it signs in
        assert back.startswith("/app-sign-in?challenge=")
        link.handed = "workit-auto-apply://signed-in?code=" + fake.browser(fake.url + back)
        assert bridge.take_link() == {"email": "test.person@example.com"} and bridge.signed_in()


def test_the_connect_screen_asks_for_the_code_only_where_no_link_can_arrive(board, tmp_path):
    """Fault (KAN-934): where the browser's link can't reach the window (no helper: not a Mac, a data folder in a temp
    folder), the screen waits on a spinner for a link that never comes; or, where it can, it shows every student a code
    box that only WorkIt's admins can fill."""
    class NoHelper(Link):
        def ready(self) -> bool:
            super().ready()
            return False

    with FakeWorkIt() as fake:
        client = WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain)
        helped = Bridge(board, client, lambda url: None, Steps(SCREEN), link=Link(), forward=lambda: None)
        assert "code=1" not in helped.sign_in() and helped.takes_link()  # the website shows no code either
        unhelped = Bridge(board, client, lambda url: None, Steps(SCREEN), link=NoHelper(), forward=lambda: None)
        assert "code=1" in unhelped.sign_in() and not unhelped.takes_link()  # it asks the website for the code


def test_a_link_for_another_sign_in_signs_nothing_in(board, tmp_path):
    """Fault: a link another program wrote for the helper to hand on signs the window in to its account."""
    with FakeWorkIt() as fake:
        link = Link()
        bridge = Bridge(board, WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain), lambda url: None,
                        Steps(SCREEN), link=link, forward=lambda: None)
        other = fake.browser(workit.sign_in_page(fake.site, workit.pkce()[1]))  # a code for someone else's challenge
        bridge.sign_in()
        link.handed = f"workit-auto-apply://signed-in?code={other}"
        assert "error" in bridge.take_link() and not bridge.signed_in()


def test_the_apps_page_loads_no_web_font(board):
    """Fault: the window asks Google Fonts for its font, a request the privacy page doesn't name."""
    assert "fonts.googleapis.com" in board.page() and "fonts.googleapis.com" not in app_window.page(board)



def test_start_runs_nothing_until_the_general_job_site_password_is_set(board, tmp_path):
    """Fault (2026-12-09, the user's call): the general job-site password is mandatory. A run started with none, and
    each Posting that needed a new account was handed off (or, before, got a random password only Apply knew). Links
    sent in (apply app <link>) waited behind it with no word why (round 13 of KAN-1005's review)."""
    from apply.accounts_tab import NO_GENERAL_YET, AccountsTab
    from apply.keychain import CHOSEN, InMemoryKeychain

    keychain, runs, inbox = InMemoryKeychain(), [], tmp_path / "inbox"
    bridge = Bridge(board, WorkIt(workit.LIVE), first_run=Steps(READY), start=lambda links, show, jobs: runs.append(links),
                    accounts=AccountsTab(list, keychain))
    bridge._window = Window()
    bridge.signed_in = lambda: True

    assert bridge.start(["https://jobs.lever.co/acme/1"]) == {"error": NO_GENERAL_YET} and not bridge._running.is_set()
    app_window.send_links(["https://jobs.lever.co/acme/2"], inbox)
    bridge._take_inbox(inbox)
    assert bridge._waiting == ["https://jobs.lever.co/acme/2"] and bridge.status()["said"].startswith(NO_GENERAL_YET)
    keychain.save(CHOSEN, "Fake!Chosen7xQ")
    assert bridge.start(["https://jobs.lever.co/acme/1"]) == {"started": 1}


def test_start_shows_the_runs_window_then_the_queue_again_and_says_why_one_stopped(board):
    """Fault: a second run started over the first, a pick from Find jobs during a run refused or dropped instead of
    joining it, the window left on a finished run, or a run that couldn't start (no engine, W7) said nothing."""
    import threading

    from apply.adapters import SetupError

    shown, go, runs = [], threading.Event(), []

    def start(links, show, jobs):
        runs.append(links)
        with Dashboard(len(links), OneFrame(), serve=False) as run_board:
            show(run_board)
            shown.append(run_board)
            go.wait(5)
        if len(runs) == 2:
            raise SetupError("WorkIt refused this Fill engine.")

    window = Window()
    bridge = Bridge(board, WorkIt(workit.LIVE), start=start)
    bridge._window = window
    assert "error" in bridge.start([])
    bridge._queued["https://jobs.lever.co/acme/1"] = {"company": "Acme", "title": "Intern"}
    assert bridge.start(["https://jobs.lever.co/acme/1"]) == {"started": 1}
    # On its way, in the window that has no run's board yet (the Queue tab).
    assert board.state()["run"]["starting"] == [{"link": "https://jobs.lever.co/acme/1", "company": "Acme", "title": "Intern"}]
    # One run at a time: a start during it joins it as a link sent in does; this run takes none, so it waits.
    for _ in range(2):  # pressed twice: it waits once
        assert bridge.start(["https://jobs.lever.co/acme/2"]) == {"added": 0, "later": 1}
    assert bridge._waiting == ["https://jobs.lever.co/acme/2"]
    for _ in range(100):
        if shown:
            break
        threading.Event().wait(0.02)
    assert runs == [["https://jobs.lever.co/acme/1"]]
    assert window.loaded[-1] == app_window.student_page(shown[0])  # the run's own board
    go.set()
    for _ in range(100):
        if not bridge.status()["running"]:
            break
        threading.Event().wait(0.02)
    assert window.loaded[-1] == app_window.student_page(board)  # the idle board: the queue again
    assert board.state()["run"]["starting"] == []
    bridge.start(["https://jobs.lever.co/acme/3"])
    for _ in range(100):
        if bridge.status()["said"]:
            break
        threading.Event().wait(0.02)
    assert bridge.status() == {"running": False, "said": "WorkIt refused this Fill engine."}


def test_stop_applying_through_the_bridge_returns_the_window_to_the_queue(board):
    """KAN-874. Fault: the shim can't reach /stop, or the window stays on a stopped run's board."""
    import threading

    shown, stopped = [], threading.Event()

    def start(links, show, jobs):
        with Dashboard(len(links), OneFrame(), serve=False) as run_board:
            run_board.stopping(stopped.set)  # as rehearsal.rehearse hands it its stop
            show(run_board)
            shown.append(run_board)
            stopped.wait(5)

    window = Window()
    bridge = Bridge(board, WorkIt(workit.LIVE), start=start)
    bridge._window = window
    bridge.start(["https://jobs.lever.co/acme/1"])
    for _ in range(100):
        if shown:
            break
        threading.Event().wait(0.02)
    assert bridge.request("POST", "/stop", {"X-Apply-Token": "guessed"}, "")["status"] == 403
    assert not stopped.is_set()
    assert bridge.request("POST", "/stop", {"X-Apply-Token": shown[0].token}, "")["status"] == 204
    for _ in range(100):
        if not bridge.status()["running"]:
            break
        threading.Event().wait(0.02)
    assert window.loaded[-1] == app_window.student_page(board)  # the idle board: the queue again


def test_the_queue_is_the_students_open_queued_jobs_oldest_first(board, tmp_path):
    """Fault: a closed job in the queue, a job board's page where its employer's form was named, a job without the
    logo sources the website draws it with, or a Start of a queued job that doesn't name its WorkIt job (the Answer
    bank's drafts name their form by it, W11), while a pasted link names one."""
    import threading

    from fake_workit import Reply

    rows = [
        {"job": {"id": "j3", "apply_url": "https://www.linkedin.com/jobs/3", "form_url": "https://jobs.lever.co/acme/3",
                 "company": "Acme", "title": "Intern", "logo_url": "https://www.google.com/s2/favicons?domain=acme.com",
                 "company_domain": "acme.com"}, "open": True},
        {"job": {"id": "j2", "apply_url": "https://boards.greenhouse.io/x/2", "company": "X", "title": "Gone"},
         "open": False},
        {"job": {"id": "j1", "apply_url": "https://boards.greenhouse.io/y/1", "company": "Y", "title": "Analyst"},
         "open": True},
    ]
    started, ran = [], threading.Event()

    def start(links, show, jobs):
        started.append(jobs)
        ran.set()

    with FakeWorkIt() as fake:
        fake.route("GET", f"/applicants/{fake.account['id']}/applications",
                   lambda seen, fake: Reply(200, rows) if seen.path.endswith("stage=queued") else Reply(400))
        client = WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain)
        workit.login(client, fake.browser)
        bridge = Bridge(board, client, start=start)
        assert bridge.queue() == [
            {"url": "https://boards.greenhouse.io/y/1", "company": "Y", "title": "Analyst", "logo_url": None,
             "company_domain": None},
            {"url": "https://jobs.lever.co/acme/3", "company": "Acme", "title": "Intern",
             "logo_url": "https://www.google.com/s2/favicons?domain=acme.com", "company_domain": "acme.com"},
        ]
        bridge.start(["https://jobs.lever.co/acme/3", "https://jobs.lever.co/pasted/9"])
        assert ran.wait(5)
    assert started == [{"https://jobs.lever.co/acme/3": "j3"}]


def test_find_jobs_pages_the_websites_jobs_with_their_filters_and_logos(board, tmp_path, monkeypatch):
    """Find jobs. Fault: the filters or the place the student reached never reach WorkIt, a filter WorkIt doesn't take
    is passed on, a page doesn't say there is another, a card lacks its match or facts, or a run started from a match
    loses its logo."""
    from fake_workit import Reply

    row = {"id": "j1", "apply_url": "https://www.linkedin.com/jobs/3", "form_url": "https://jobs.lever.co/acme/3",
           "company": "Acme", "title": "Intern", "company_domain": "acme.com", "logo_url": None, "match": 91,
           "highlights": [{"text": "Uses 4 of your skills", "met": True}], "job_type": "internship",
           "work_style": "hybrid", "location": "New York, NY", "salary_min": 40, "salary_max": 50,
           "salary_period": "hour", "start_term": "Summer 2027", "posted_at": "2026-11-14T00:00:00+00:00",
           "auto_apply": True, "description": "not for the card"}
    asked = []
    with FakeWorkIt() as fake:
        best, newest = f"/jobs/recommended/{fake.account['id']}", "/jobs"
        fake.route("GET", best, lambda seen, fake: (asked.append(seen.path), Reply(200, [row] * 51))[1])
        fake.route("GET", newest, lambda seen, fake: (asked.append(seen.path), Reply(200, [row]))[1])
        client = WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain)
        workit.login(client, fake.browser)
        bridge = Bridge(board, client, start=lambda links, show, jobs: None)
        filters = {"job_type": ["internship"], "work_style": ["hybrid", "remote"], "q": "", "applicant": "x"}
        got = bridge.matches(filters, "match", 100)
        assert asked == [f"{best}?job_type=internship&work_style=hybrid&work_style=remote&limit=51&offset=100"]
        assert len(got["jobs"]) == 50 and got["more"] and not got["empty_bank"]
        assert got["jobs"][0] == (
            {"url": "https://jobs.lever.co/acme/3", "company": "Acme", "title": "Intern", "logo_url": None,
             "company_domain": "acme.com"} | {key: row.get(key) for key in app_window.MATCH_FACTS}
            | {"page": f"{fake.site.web}/jobs/j1", "applied": False})
        assert bridge._queued["https://jobs.lever.co/acme/3"]["company_domain"] == "acme.com"
        # Newest reads the plain feed; so does Best Match with nothing to score against, as on the website.
        assert bridge.matches(filters, "newest")["more"] is False
        assert asked[1] == f"{newest}?job_type=internship&work_style=hybrid&work_style=remote&limit=51&offset=0"
        fake.route("GET", best, lambda seen, fake: Reply(404, {"detail": "Your experience bank is empty"}))
        got = bridge.matches()
        assert got["empty_bank"] and [job["id"] for job in got["jobs"]] == ["j1"]
        # Any other refusal is said, never passed off as an empty bank, and in no words of a route or a status.
        for status in (422, 500):
            fake.route("GET", best, lambda seen, fake, status=status: Reply(status, {"detail": "no such filter"}))
            said = bridge.matches()["error"]
            assert "couldn't find jobs" in said and "jobs/" not in said and str(status) not in said
        fake.route("GET", best, lambda seen, fake: Reply(200, []))
        monkeypatch.setattr(client, "call", lambda *a, **k: (_ for _ in ()).throw(workit.LoginExpired("WorkIt refused")))
        assert "sign in again" in bridge.matches()["error"]


def test_find_jobs_offers_auto_apply_none_of_a_job_system_workit_turned_off(board, tmp_path):
    """Fault: a student picks a job whose job system WorkIt turned off because its fills break (KAN-467), or a config
    that can't be read takes Find jobs down or turns the system on again."""
    from fake_workit import Reply

    rows = [{"id": str(n), "apply_url": url, "company": "Acme", "title": "Intern", "auto_apply": True}
            for n, url in enumerate(("https://acme.wd1.myworkdayjobs.com/x/1", "https://jobs.lever.co/acme/1"))]
    off = {"disabled_job_systems": [{"job_system": "workday", "name": "Workday",
                                     "link_pattern": r"^https?://(?:[a-z0-9-]+\.)*(?:myworkdayjobs\.com)(?:[/:?#]|$)"}]}
    with FakeWorkIt() as fake:
        fake.route("GET", "/jobs", lambda seen, fake: Reply(200, rows))
        client = WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain)
        workit.login(client, fake.browser)
        bridge = Bridge(board, client)

        def fills() -> list[bool]:
            return [job["auto_apply"] for job in bridge.matches({}, "newest")["jobs"]]

        fake.route("GET", "/extension/config", lambda seen, fake: Reply(200, {"disabled_job_systems": [
            {"job_system": "workday", "name": "Workday"}]}))  # an API from before link_pattern
        assert fills() == [True, True]
        fake.route("GET", "/extension/config", lambda seen, fake: Reply(200, off))
        assert fills() == [False, True]
        fake.route("GET", "/extension/config", lambda seen, fake: Reply(500, {}))
        assert fills() == [False, True]
        fake.route("GET", "/extension/config", lambda seen, fake: Reply(200, {"disabled_job_systems": []}))
        assert fills() == [True, True]


def test_find_jobs_drops_a_job_whose_application_workit_hasnt_taken_yet(board, tmp_path, monkeypatch):
    """Fault: a job applied to while WorkIt was down comes back to Find jobs as new, to be added again."""
    from fake_workit import Reply

    rows = [{"id": str(n), "apply_url": f"https://boards.greenhouse.io/acme/jobs/{n}", "company": "Acme", "title": "Intern",
             "auto_apply": True} for n in (1, 2, 3)]
    waiting = [workit.Write("a", "https://job-boards.greenhouse.io/embed/job_app?for=acme&token=1", "Acme", "Intern",
                            workit.Stage.APPLIED),
               workit.Write("b", "https://boards.greenhouse.io/acme/jobs/2", "Acme", "Intern", workit.Stage.NEEDS_YOU)]
    monkeypatch.setattr(workit, "waiting_writes", lambda: waiting)
    with FakeWorkIt() as fake:
        fake.route("GET", "/jobs", lambda seen, fake: Reply(200, rows))
        client = WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain)
        workit.login(client, fake.browser)
        assert [job["applied"] for job in Bridge(board, client).matches({}, "newest")["jobs"]] == [True, False, False]


def test_find_jobs_keeps_its_filters_and_picks_over_a_run_but_not_what_the_run_took(board, monkeypatch):
    """Fault: a run that starts or ends loads the page again and loses the student's filters and picks; a job the run
    took is picked still; or one that couldn't start loses the picks it should be tried again with. Or the lists kept
    over it grow with each one tried, the one just read goes first, one taken out stays, or a job the run applied to,
    whose record still waits for WorkIt, comes back in them as new."""
    import threading

    def kept(*names: str) -> dict:
        return {"filters": {"location": ["US-NY"]}, "sort": "newest", "picked": [{"url": f"https://j/{n}"} for n in names],
                "hidden": ["x"]}

    over = threading.Event()

    def runs(links, show, jobs):
        show(Dashboard(0, OneFrame(), serve=False))
        over.set()

    def picked(bridge: Bridge) -> list[str]:
        return [job["url"] for job in bridge.find_kept()["picked"]]

    bridge = Bridge(board, WorkIt(workit.LIVE), start=runs)
    assert bridge.find_kept() == {}
    bridge.keep_find(kept("1", "2"))
    bridge.start(["https://j/1"])
    assert over.wait(5)
    assert picked(bridge) == ["https://j/2"]
    assert bridge.find_kept() | {"picked": []} == kept()
    # During a run, what joins it goes at once.
    bridge._running.set()
    board.taking(lambda url, worker: {"tile": 0, "worker": worker})
    bridge._dashboard = board
    bridge.keep_find(kept("3", "4"))
    assert bridge.start(["https://j/3"]) == {"added": 1, "later": 0}
    assert picked(bridge) == ["https://j/4"]

    failed = threading.Event()

    def cannot(links, show, jobs):
        failed.set()
        raise app_window.SetupError("Google Chrome isn't installed.")

    bridge = Bridge(board, WorkIt(workit.LIVE), start=cannot)
    bridge.keep_find(kept("1"))
    bridge.start(["https://j/1"])
    assert failed.wait(5)
    assert picked(bridge) == ["https://j/1"]

    # The lists: the FIND_LISTS last kept, oldest first, one kept again going to the end, and a job applied to since,
    # its record waiting for WorkIt, marked applied in them as matches() marks it.
    def job(n: int, applied: bool = False) -> dict:
        return {"url": f"https://jobs.lever.co/acme/{n}", "applied": applied}

    monkeypatch.setattr(workit, "waiting_writes", lambda: [
        workit.Write("a", "https://jobs.lever.co/acme/3", "Acme", "Intern", workit.Stage.APPLIED),
        workit.Write("b", "https://jobs.lever.co/acme/4", "Acme", "Intern", workit.Stage.NEEDS_YOU)])
    for n in range(app_window.FIND_LISTS + 1):
        bridge.keep_list(f"k{n}", {"jobs": [job(n)]})
    bridge.keep_list("k1", {"jobs": [job(1), job(9)]})
    bridge.keep_list("k2", None)
    assert bridge.find_kept()["lists"] == [[f"k{n}", {"jobs": [job(n, n == 3)]}] for n in range(3, app_window.FIND_LISTS + 1)] + [
        ["k1", {"jobs": [job(1), job(9)]}]]


def test_find_jobs_marks_come_from_every_application_and_name_a_queued_jobs_workit_job(board, tmp_path):
    """Fault: a job the student saved, applied to or must see to on WorkIt looks new in Find jobs, or a queued one
    started from there no longer names its WorkIt job (the Answer bank's drafts read its company by it)."""
    from fake_workit import Reply

    rows = [{"job": {"id": stage, "apply_url": f"https://jobs.lever.co/acme/{stage}", "company": "Acme", "title": "Intern"},
             "stage": stage, "open": True} for stage in ("saved", "queued", "needs_you", "applied")]
    with FakeWorkIt() as fake:
        fake.route("GET", f"/applicants/{fake.account['id']}/applications",
                   lambda seen, fake: Reply(200, rows) if "stage=" not in seen.path else Reply(400))
        client = WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain)
        workit.login(client, fake.browser)
        bridge = Bridge(board, client)
        assert bridge.stages() == {row["stage"]: row["stage"] for row in rows}
        assert bridge._jobs == {"https://jobs.lever.co/acme/queued": "queued"}


def test_find_jobs_filters_are_workits_own(board, tmp_path):
    """Fault: Find jobs opens without the student's saved preferences, offers places or roles WorkIt lists no job for,
    or counts another list than the one it shows."""
    from fake_workit import Reply

    asked = []
    with FakeWorkIt() as fake:
        saved = {"location": ["US-NY"], "job_type": ["internship"], "min_pay": None, "pay_per": "year"}
        fake.route("GET", f"/applicants/{fake.account['id']}/preferences", lambda seen, fake: Reply(200, saved))
        fake.route("GET", "/jobs/locations", lambda seen, fake: Reply(200, [{"code": "US", "label": "United States"}]))
        fake.route("GET", "/jobs/facets", lambda seen, fake: Reply(200, {
            "role": [{"value": "data_engineer", "label": "Data Engineer", "jobs": 3}],
            "start_term": [{"value": "summer-2027", "jobs": 9}]}))
        fake.route("GET", "/jobs/count", lambda seen, fake: (asked.append(seen.path), Reply(200, {"jobs": 4321}))[1])
        client = WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain)
        workit.login(client, fake.browser)
        bridge = Bridge(board, client)
        assert bridge.saved_filters() == saved
        options = bridge.filter_options()
        assert options["locations"][0]["code"] == "US" and options["roles"][0]["value"] == "data_engineer"
        assert options["start_terms"][0]["value"] == "summer-2027"
        assert bridge.count_matches({"auto_apply": ["true"]}) == {"jobs": 4321}
        assert asked == ["/jobs/count?auto_apply=true"]
        # WorkIt offers more seasons than its route takes (13 to 12 on 2026-11-29): ticking each refused the whole list.
        bridge.count_matches({"start_term": [f"summer-{2000 + n}" for n in range(13)]})
        assert asked[-1].count("start_term=") == 12


def test_applied_is_what_the_student_applied_to_on_workit_newest_first(board, tmp_path):
    """Fault (story 36): the Applied page lists only this run's jobs, not what the student applied to before."""
    from fake_workit import Reply

    rows = [
        {"job": {"apply_url": "https://jobs.lever.co/acme/3", "company": "Acme", "title": "Intern",
                 "company_domain": "acme.com"}, "stage": "applied", "applied_at": "2026-11-14T10:00:00Z", "open": False},
        {"job": {"apply_url": "https://www.linkedin.com/jobs/2", "form_url": "https://boards.greenhouse.io/y/1",
                 "company": "Y", "title": "Analyst"}, "stage": "applied", "applied_at": None, "open": True},
    ]
    with FakeWorkIt() as fake:
        fake.route("GET", f"/applicants/{fake.account['id']}/applications",
                   lambda seen, fake: Reply(200, rows) if seen.path.endswith("stage=applied") else Reply(400))
        client = WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain)
        workit.login(client, fake.browser)
        assert Bridge(board, client).applied() == [
            {"url": "https://jobs.lever.co/acme/3", "company": "Acme", "title": "Intern", "logo_url": None,
             "company_domain": "acme.com", "applied_at": "2026-11-14T10:00:00Z"},
            {"url": "https://boards.greenhouse.io/y/1", "company": "Y", "title": "Analyst", "logo_url": None,
             "company_domain": None, "applied_at": None},
        ]
        fake.route("GET", f"/applicants/{fake.account['id']}/applications", lambda seen, fake: Reply(500))
        assert "error" in Bridge(board, client).applied()


def test_an_applied_job_workit_keeps_no_logo_for_takes_its_boards(board, tmp_path, monkeypatch):
    """Fault (KAN-871): an applied job WorkIt no longer lists (no `company_domain`, no `logo_url`) shows a letter tile
    on Applied, in the queue and on Find jobs, though its job board names the company's website."""
    from fake_workit import Reply

    from apply import company_site

    strava = {"apply_url": "https://jobs.ashbyhq.com/Strava/9", "company": "Strava", "title": "Intern", "id": "j9"}
    monkeypatch.setattr(company_site, "read", lambda url: '{"publicWebsite":"https://www.strava.com/"}'
                        if url == "https://jobs.ashbyhq.com/Strava" else pytest.fail(f"read {url}"))
    with FakeWorkIt() as fake:
        fake.route("GET", f"/applicants/{fake.account['id']}/applications",
                   lambda seen, fake: Reply(200, [{"job": strava, "applied_at": None, "open": True}]))
        client = WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain)
        workit.login(client, fake.browser)
        bridge = Bridge(board, client)
        assert bridge.applied()[0]["company_domain"] == "strava.com"
        assert bridge.queue()[0]["company_domain"] == "strava.com"


def test_an_applied_jobs_chrome_title_takes_the_title_it_was_queued_with(board, tmp_path):
    """Fault: a title Apply wrote to WorkIt from a sign-in wall's page (model.job_title) shows on the Applied page,
    or a job no queue names keeps it where its listing names the role."""
    from fake_workit import Reply

    amazon = {"apply_url": "https://www.amazon.jobs/en/jobs/10593521/", "company": "Amazon"}
    rows = {"queued": [{"job": amazon | {"id": "j1", "title": "Software Dev Engineer Intern"}, "open": True}],
            "applied": [{"job": amazon | {"title": "Log in or create account | Amazon.jobs"}, "applied_at": None},
                        {"job": {"apply_url": "https://jobs.lever.co/a/1", "company": "A", "title": "Sign in"},
                         "applied_at": None},
                        {"job": {"apply_url": "https://jobs.lever.co/b/2", "company": "B", "title": "Log in"},
                         "applied_at": None}]}
    named = {"https://jobs.lever.co/a/1": {"title": "Data Intern"}}
    with FakeWorkIt() as fake:
        fake.route("GET", f"/applicants/{fake.account['id']}/applications",
                   lambda seen, fake: Reply(200, rows[seen.path.rsplit("=", 1)[-1]]))
        client = WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain)
        workit.login(client, fake.browser)
        asked = []
        bridge = Bridge(board, client, name=lambda link: asked.append(link) or named.get(link, {}))
        bridge.queue()
        assert [job["title"] for job in bridge.applied()] == ["Software Dev Engineer Intern", "Data Intern", ""]
        bridge.applied()
        assert asked == ["https://jobs.lever.co/a/1", "https://jobs.lever.co/b/2"]  # each link read once


def test_a_runs_window_draws_each_queued_job_with_the_logo_the_queue_gave(board, tmp_path):
    """Fault: a job ticked in the queue lost its logo once its run started (KAN-871)."""
    from fake_workit import Reply

    rows = [{"job": {"id": "j3", "apply_url": "https://jobs.lever.co/acme/3", "company": "Acme", "title": "Intern",
                     "logo_url": "https://www.google.com/s2/favicons?domain=acme.com", "company_domain": "acme.com"},
             "open": True}]
    with FakeWorkIt() as fake:
        fake.route("GET", f"/applicants/{fake.account['id']}/applications", lambda seen, fake: Reply(200, rows))
        client = WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain)
        workit.login(client, fake.browser)
        bridge = Bridge(board, client, start=lambda links, show, jobs: None)
        bridge.queue()
    with Dashboard(1, OneFrame(), serve=False) as run_board:
        bridge.show_board(run_board)
        run_board.update(0, company="Acme", link="https://jobs.lever.co/acme/3", status="filling")
        tile = run_board.state()["tiles"][0]
    assert (tile["company_domain"], tile["logo_url"]) == ("acme.com", "https://www.google.com/s2/favicons?domain=acme.com")


def test_a_runs_window_names_each_job_waiting_to_start_as_the_queue_did(board, tmp_path):
    """KAN-874. Fault: the jobs waiting to start show as bare links, so the student can't tell which to remove."""
    from fake_workit import Reply

    rows = [{"job": {"id": "j3", "apply_url": "https://jobs.lever.co/acme/3", "company": "Acme", "title": "Intern",
                     "logo_url": "https://www.google.com/s2/favicons?domain=acme.com", "company_domain": "acme.com"},
             "open": True}]
    with FakeWorkIt() as fake:
        fake.route("GET", f"/applicants/{fake.account['id']}/applications", lambda seen, fake: Reply(200, rows))
        client = WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain)
        workit.login(client, fake.browser)
        # A namer that finds nothing, as the default finds nothing for the pasted link: since #785 the default's
        # request.resolve reads the live Feed, and its thread then failed on the tests' network block during a later test.
        bridge = Bridge(board, client, start=lambda links, show, jobs: None, name=lambda link: {})
        bridge.queue()
    with Dashboard(2, OneFrame(), serve=False) as run_board:
        bridge.show_board(run_board)
        run_board.run(waiting=["https://jobs.lever.co/acme/3", "https://jobs.example/pasted"])
        run_board.update(0, company="Acme Corp", link="https://jobs.lever.co/acme/3", status="filling")
        state = run_board.state()
    assert state["run"]["waiting"] == [
        {"link": "https://jobs.lever.co/acme/3", "company": "Acme", "title": "Intern", "company_domain": "acme.com",
         "logo_url": "https://www.google.com/s2/favicons?domain=acme.com"},
        {"link": "https://jobs.example/pasted"},  # a pasted link: no WorkIt job to name it
    ]
    assert state["tiles"][0]["company"] == "Acme Corp"  # the queue's name never covers the form's own


def test_a_run_rehearses_its_links_with_the_students_worker_count_and_closes_its_workers(monkeypatch, tmp_path):
    """Fault: a run that ignores the Worker count (D24: one to four), shows no window of its own, or leaves its plain
    Workers' Chromes running after it, or lets the Mac sleep mid-run."""
    from contextlib import contextmanager, nullcontext
    from types import SimpleNamespace

    from apply import first_run, student, worker_tiles
    from apply.keychain import InMemoryKeychain
    from apply.tracker import InMemoryTracker

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", no_server)
    monkeypatch.setattr(worker_tiles, "frames_for", lambda site, tiles: nullcontext(OneFrame()))
    closed, shown, rehearsed = [], [], []
    monkeypatch.setattr(worker_tiles, "close_workers", closed.append)
    monkeypatch.setattr(student, "AnswersTab", lambda *a, **k: None)
    state = tmp_path / "app.json"
    state.write_text('{"workers": 9}')
    monkeypatch.setattr(first_run, "STATE", state)
    site = SimpleNamespace(show=lambda worker: True, plain=lambda worker: False)
    made = SimpleNamespace(site=site, answer_bank=None, tracker=InMemoryTracker(), keychain=InMemoryKeychain(),
                           everyday=lambda url: None, board=None)
    profile = SimpleNamespace(get=lambda key: None)

    awake = []

    @contextmanager
    def keep_awake():
        awake.append(True)
        yield
        awake.append(False)

    def rehearse(links, adapters, profile, workers, submitted_to=None):  # the run's Tracker (#786)
        rehearsed.append((links, workers, adapters.board is shown[0], awake == [True]))

    runs = student.Runs(profile, AnswerBank(), make=lambda profile, bank: made, rehearse=rehearse, keep_awake=keep_awake)
    runs.run(["https://jobs.lever.co/acme/1", "https://jobs.lever.co/acme/2"], shown.append)
    assert rehearsed == [(["https://jobs.lever.co/acme/1", "https://jobs.lever.co/acme/2"], first_run.MOST_WORKERS, True,
                          True)]
    assert awake == [True, False]  # the Mac stays awake for the run, and no longer (KAN-885)
    assert shown[0].url == NO_PORT and closed == [site]
    # History's link goes to the student's Applications Tracker on WorkIt, opened in the default browser.
    assert shown[0].state()["context"]["tracker_url"] == f"{workit.site().web}/applications"


def test_a_runs_board_takes_the_students_answer_through_the_route(monkeypatch, tmp_path):
    """Fault: a Student run's board has no answer, so /answer is 404 and the page's question card can't save."""
    from contextlib import nullcontext
    from types import SimpleNamespace

    from apply import first_run, student, worker_tiles
    from apply.keychain import InMemoryKeychain
    from apply.tracker import InMemoryTracker

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", no_server)
    monkeypatch.setattr(worker_tiles, "frames_for", lambda site, tiles: nullcontext(OneFrame()))
    monkeypatch.setattr(worker_tiles, "close_workers", lambda site: None)
    monkeypatch.setattr(first_run, "STATE", tmp_path / "app.json")
    saved = []
    tab = SimpleNamespace(save_answered=lambda question, answer: saved.append((question, answer)))
    monkeypatch.setattr(student, "AnswersTab", lambda *a, **k: tab)
    site = SimpleNamespace(show=lambda worker: True, plain=lambda worker: False)
    made = SimpleNamespace(site=site, answer_bank=None, tracker=InMemoryTracker(), keychain=InMemoryKeychain(),
                           everyday=lambda url: None, board=None)
    replies = []

    def rehearse(links, adapters, profile, workers, submitted_to=None):  # the run's Tracker (#786)
        board = adapters.board
        board.update(0, company="Acme", posting_url=links[0], status="filling", missing=["When can you start?"])
        body = '{"id": "live-0", "question": "When can you start?", "answer": "June 2027"}'
        replies.append(Bridge(board, WorkIt(workit.LIVE)).request("POST", "/answer", {"X-Apply-Token": board.token}, body))

    student.Runs(SimpleNamespace(get=lambda key: None), AnswerBank(), make=lambda profile, bank: made, rehearse=rehearse) \
        .run(["https://jobs.lever.co/acme/1"], lambda board: None)
    assert replies[0]["status"] == 200, replies[0]
    assert saved == [("When can you start?", "June 2027")]


def test_closing_asks_first_only_while_forms_wait_for_the_student_naming_how_many(monkeypatch):
    """Fault: quitting closes held forms with no question, or asks with nothing held, or a submitted form counts."""
    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", no_server)
    window = type("Closing", (), {"confirm_close": False, "localization": {"global.quitConfirmation": "Quit?"}})()
    with Dashboard(3, OneFrame(), serve=False) as run_board:
        bridge = Bridge(run_board, WorkIt(workit.LIVE))
        app_window.guard_close(window, bridge)
        assert window.confirm_close is False
        run_board.update(0, status="ready", again=True)
        app_window.guard_close(window, bridge)
        assert window.confirm_close is True
        assert window.localization["global.quitConfirmation"] == app_window.close_words(1) == (
            "Quit WorkIt? Your filled form waiting for you will close. Nothing gets submitted.")
        run_board.update(1, status="missing fact", again=True)
        run_board.update(2, status="submitted", again=True)  # sent: it waits for no one
        app_window.guard_close(window, bridge)
        assert "Your 2 filled forms waiting" in window.localization["global.quitConfirmation"]
        run_board.update(0, again=False)
        run_board.update(1, again=False)  # let go: nothing held, nothing asked
        app_window.guard_close(window, bridge)
        assert window.confirm_close is False


def test_remove_all_my_data_only_in_the_student_build_and_never_during_a_run(board, tmp_path, monkeypatch):
    """Fault: a Developer checkout's own data folder deleted, data removed under a running run, or the login left in
    the keychain after the folder went."""
    from types import SimpleNamespace

    from apply import build, first_run

    home = tmp_path / "WorkIt Auto Apply"
    (home / "profiles" / "plain-seed").mkdir(parents=True)
    forgot = []
    client = SimpleNamespace(sign_out=lambda: forgot.append(True), logged_in=lambda: True)
    window = Window()
    window.destroy = lambda: None
    bridge = Bridge(board, client, remove=lambda forget: first_run.remove_all_data(forget, home))
    bridge._window = window

    assert bridge.remove_data()["said"].startswith("Only the built app removes its data")
    assert home.exists() and forgot == []
    monkeypatch.setattr(build, "STUDENT", True)
    bridge._running.set()
    assert "error" in bridge.remove_data() and home.exists()
    bridge._running.clear()
    assert bridge.remove_data()["said"].startswith("Removed")
    assert not home.exists() and forgot == [True]


def test_uninstall_is_the_installed_windows_apps_only_deletes_the_passwords_only_when_ticked_and_stops_on_unsent(
        board, monkeypatch):
    """Fault: a Mac, a checkout or a Windows build its Setup never installed (no Update.exe: the data went, then the
    uninstall failed) offers Uninstall, or one starts during a run; the tick box left off deletes the passwords, or
    ticked keeps them; or the uninstall goes on past the submits WorkIt never got, which the student then never
    reads: they get the window to themselves, as after Remove All My Data."""
    from apply import windows_setup

    asked, removed, said, installed = [], [], ["Removed."], [False]
    monkeypatch.setattr(windows_setup, "request_uninstall", lambda: asked.append(True))
    monkeypatch.setattr(windows_setup, "can_uninstall", lambda: installed[0])
    window = Window()
    window.destroy = lambda: None
    bridge = Bridge(board, WorkIt(workit.LIVE), remove=lambda forget: removed.append(True) or said[0])
    bridge._window = window
    assert "error" in bridge.uninstall(True) and asked == removed == [] and not bridge.settings_state()["uninstall"]
    monkeypatch.setattr(build, "WINDOWS_APP", True)
    assert "error" in bridge.uninstall(True) and asked == removed == [] and not bridge.settings_state()["uninstall"]
    installed[0] = True
    assert bridge.settings_state()["uninstall"]
    bridge._running.set()
    assert "error" in bridge.uninstall(False) and asked == []
    bridge._running.clear()
    assert bridge.uninstall(False)["said"].startswith("Uninstalling") and (asked, removed) == ([True], [])
    said[0] = f"Removed. {first_run.UNSENT}: <Acme>, Intern."
    assert bridge.uninstall(True) == {"said": said[0]} and (asked, removed) == ([True], [True])
    assert "&lt;Acme&gt;, Intern." in window.loaded[-1]
    said[0] = "Removed."
    assert bridge.uninstall(True)["said"].startswith("Uninstalling") and (asked, removed) == ([True] * 2, [True] * 2)


def test_the_submits_workit_never_got_are_all_the_window_shows_once_the_data_is_gone(board):
    """Fault: the only record of them is a line in Settings, which a click on another tab takes away, or the window
    closes on it."""
    window = Window()
    said = f"Removed. {first_run.UNSENT}: <Acme>, Intern."
    bridge = Bridge(board, WorkIt(workit.LIVE), remove=lambda forget: said)
    bridge._window = window
    assert bridge.remove_data() == {"said": said}
    assert "&lt;Acme&gt;, Intern." in window.loaded[-1] and "<button" not in window.loaded[-1]


def test_report_a_problem_sends_only_the_report_the_window_showed(board, tmp_path):
    """Fault: a report sent with no Review Report, with words other than those shown, or twice from one press."""
    from fake_workit import Reply

    with FakeWorkIt() as fake:
        fake.route("POST", "/apply-app/reports", lambda seen, fake: Reply(200, {"id": "report-1"}))
        client = WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain)
        workit.login(client, fake.browser)
        bridge = Bridge(board, client)
        assert "error" in bridge.send_report()
        assert "error" in bridge.review_report("app", "  ")
        assert bridge.review_report("app", "The window froze.", contact_ok=True) == {
            "parts": ["Your words, and WorkIt may email you about them"]}
        assert bridge.send_report()["said"].startswith("Sent.")
        assert "error" in bridge.send_report()  # one press, one report
    [sent] = [seen.body for seen in fake.requests if seen.path == "/apply-app/reports"]
    assert sent == {"category": "app", "note": "The window froze.", "contact_ok": True}


def test_report_this_application_finds_the_record_of_a_form_the_run_held(board, monkeypatch, tmp_path):
    """Fault: a form held in this run, which a rehearsal keeps no Tracker row for, reported without its record, an
    Application the computer has nothing of reported as if it had, or another form's Send Report sending it."""
    from apply import student

    monkeypatch.setattr(student, "RECORDS", tmp_path / "rehearsals")
    for day in ("2026-11-14", "2026-11-15"):
        record = tmp_path / "rehearsals" / day / "acme-gh-1"
        record.mkdir(parents=True)
        (record / "answers.json").write_text(f'{{"day": "{day}"}}')
    board.update(0, company="Acme", role="Intern", job_system="greenhouse", application_id="gh-1", status="ready",
                 posting_url="https://boards.greenhouse.io/acme/jobs/1")
    bridge = Bridge(board, WorkIt(workit.LIVE))
    shown = bridge.review_report("form", "It picked the wrong school.", application_id="gh-1")
    assert shown["parts"][1:] == ["Which application: Acme, Intern", "answers.json (1 KB)"]
    assert bridge._report["outcome"] == "held" and bridge._report["files"] == {"answers.json": '{"day": "2026-11-15"}'}
    # Send Report from Settings' form or another Application's card: not the report this card reviewed.
    assert "error" in bridge.send_report() and "error" in bridge.send_report("gh-2")
    assert "error" in bridge.review_report("form", "It picked the wrong school.", application_id="gh-2")


@pytest.mark.skipif(sys.platform == "win32", reason="os.kill on Windows ends the process at once (TerminateProcess): no handler runs, and pytest itself ends. Windows closes the app through its window, not tested here")
@pytest.mark.parametrize("quit_by", ["SIGTERM", "SIGINT", "SIGHUP"])
def test_kill_closes_the_window_instead_of_raising_inside_cocoa(quit_by):
    """Fault: `kill <pid>` raised KeyboardInterrupt inside a Cocoa callback, and macOS showed "python quit
    unexpectedly"; Ctrl-C did the same, and a closed terminal ended the app at once: no `finally` ran, and its
    Workers' Chromes stayed open."""
    import os
    import signal

    number = getattr(signal, quit_by)

    class Closable:
        closed = False

        def destroy(self):
            self.closed = True

    import time

    window, before = Closable(), {n: signal.getsignal(n) for n in app_window.QUITS}
    try:
        app_window.closing(window)
        os.kill(os.getpid(), number)
        deadline = time.monotonic() + 2
        while not window.closed and time.monotonic() < deadline:
            time.sleep(0.01)
    finally:
        signal.set_wakeup_fd(-1)
        for n, handler in before.items():
            signal.signal(n, handler)

    assert window.closed


def test_terms_and_privacy_holds_the_license_and_opens_only_its_own_pages(board, tmp_path, monkeypatch):
    """Fault: a signed-out student agreeing to a license the app can't show, or the page opening any address it is
    given."""
    opened = []
    bridge = Bridge(board, WorkIt(workit.LIVE), opened.append)
    monkeypatch.setattr(app_window, "NOTICES", tmp_path / "NOTICES.txt")
    assert bridge.legal() == {"privacy": app_window.PRIVACY_NOTICE, "notices": False,
                              "license": first_run.EULA.read_text(encoding="utf-8")}
    assert not bridge.open_legal("notices") and not bridge.open_legal("https://example.com") and opened == []
    assert bridge.open_legal("terms") and bridge.open_legal("privacy")
    app_window.NOTICES.write_text("MIT")
    assert bridge.legal()["notices"] and bridge.open_legal("notices")
    assert opened == [f"{workit.LIVE.web}/terms", f"{workit.LIVE.web}/privacy", app_window.NOTICES.as_uri()]


def test_open_workit_opens_only_the_websites_own_pages(board):
    """Fault: Open WorkIt or the empty bank's buttons opening nothing, or the page opening any address it is given."""
    opened = []
    bridge = Bridge(board, WorkIt(workit.LIVE), opened.append)
    assert not bridge.open_workit("https://example.com") and not bridge.open_workit("/home") and opened == []
    assert bridge.open_workit("home") and bridge.open_workit("resumes") and bridge.open_workit("experiences")
    assert bridge.open_workit("profile")  # the shared rail's rows the window has no page for yet (D36)
    assert opened == [f"{workit.LIVE.web}/home", f"{workit.LIVE.web}/resumes", f"{workit.LIVE.web}/experiences",
                      f"{workit.LIVE.web}/profile"]


def test_the_website_shows_in_the_window_only_on_its_own_paths(board, monkeypatch):
    """Fault: the page area loads another site's address (a path like "@host/" after the origin names that host), the
    web view goes into the window twice, the bridge says shown with no web view (so the rail's row opens nothing), a
    sign-in or Removed screen keeps the website over it, or the website's own sign-in shows inside the window."""
    from types import SimpleNamespace

    from apply import site_view

    did, attached, real_attach = [], [], site_view.attach
    view = SimpleNamespace(show=lambda path: did.append(("show", path)), hide=lambda: did.append(("hide",)),
                           cover=lambda on: did.append(("cover", on)))
    monkeypatch.setattr(site_view, "attach",
                        lambda window, v, path, left, top, hand_over=None: attached.append((path, left, top)))
    bridge = Bridge(board, WorkIt(workit.LIVE), lambda url: None)
    monkeypatch.setattr(bridge, "_site_link", lambda path: None)  # no hand-over here: its own test, below
    bridge._window = SimpleNamespace(load_html=lambda page: did.append(("load",)))
    assert not bridge.show_site("/home")  # no web view: the page opens the row in the browser
    bridge._site = view
    bridge.hide_site()
    bridge.cover_site(True)
    assert did == []  # not in the window yet
    for refused in ("@example.com/", "https://example.com", "//example.com", "home", "", None):
        assert not bridge.show_site(refused)
    assert bridge.show_site("/resumes") and attached == [("/resumes", app_window.site_left, app_window.SITE_TOP)]
    assert bridge.show_site("/profile") and attached == [("/resumes", app_window.site_left, 64)]
    assert did == [("show", "/profile")]
    bridge.cover_site(1)
    bridge._load("<p>signed out</p>")
    assert did[1:] == [("cover", True), ("hide",), ("load",)]
    monkeypatch.setenv(app_window.SITE_VIEW, "http://localhost:3100")
    made = app_window.site_view_for(None, "darwin")
    with pytest.raises(ValueError):  # attach checks a path itself too, as show does
        real_attach(SimpleNamespace(), made, "@example.com/", system="darwin")


def test_the_web_view_shows_the_live_website_in_the_student_build(monkeypatch):
    """Fault: a student's window shows the window's own copies of Jobs, Tracker and Application Info (no web view in
    the Student build, the drift of 2026-12-22), or its web view shows a site the environment names (the Student build
    is on the live WorkIt only, D28), or one off a Mac (WKWebView only, F4), or a Developer checkout's shows a site that
    is neither its own WorkIt's nor local, or can't keep the copies with SITE_VIEW=off."""
    from apply import site_view, workit

    live = site_view.Site.of(workit.LIVE.web)
    for name in ("APPLY_WORKIT_WEB", app_window.SITE_VIEW):
        monkeypatch.delenv(name, raising=False)
    assert app_window.site_view_for(None, "darwin").site == live  # a Developer checkout: its own WorkIt's
    assert app_window.site_view_for(None, "linux") is None and app_window.site_view_for(None, "win32") is None
    for named, site in (("http://localhost:3100", "http://localhost:3100"), ("https://workitjobs.ai", workit.LIVE.web),
                        ("https://example.com", None), ("off", None), ("OFF", None)):
        monkeypatch.setenv(app_window.SITE_VIEW, named)
        made = app_window.site_view_for(None, "darwin")
        assert (made and made.site) == (site and site_view.Site.of(site)), named
    monkeypatch.setenv(app_window.SITE_VIEW, "http://localhost:3100")
    monkeypatch.setattr(app_window.build, "STUDENT", True)
    made = app_window.site_view_for(None, "darwin")
    assert made.site == live and made.catch == site_view.SIGN_IN_PATHS
    for named in ("off", "https://example.com"):
        monkeypatch.setenv(app_window.SITE_VIEW, named)
        assert app_window.site_view_for(None, "darwin").site == live
    assert app_window.site_view_for(None, "linux") is None


def test_the_web_view_signs_in_as_the_window_s_student(board, monkeypatch):
    """Fault: the web view never signs in (the website's pages stay signed out, or show another account's), asks for a
    code on every rail press, keeps the last student's session after a sign-out or a new sign-in of the window (with no
    code, the next student saw it: the adversarial review), sends the code to WorkIt's own website when the web view
    shows another (a Developer checkout's local one), or stops the rail when WorkIt gives no code or a broken answer."""
    from types import SimpleNamespace

    from apply import site_view

    did, codes = [], []
    view = SimpleNamespace(site=site_view.Site.of("http://localhost:3100"), show=lambda path: did.append(("show", path)),
                           load_hand_over=lambda url: did.append(("hand-over", url)), hide=lambda: None,
                           forget=lambda: did.append(("forget",)))
    monkeypatch.setattr(site_view, "attach", lambda window, v, path, left, top, hand_over=None:
                        did.append(("attach", path, hand_over)))

    def link(page, web=None):
        if codes and codes[-1] == "fail":
            raise workit.WorkItError("POST /apply-app/web-view-code: 404 Not Found", 404)
        if codes and codes[-1] == "broken":
            raise KeyError("code")  # an answer of another shape
        codes.append(page)
        return f"{web}/app-session#code=c{len(codes)}&next={page}"

    client = WorkIt(workit.LIVE)
    monkeypatch.setattr(client, "web_view_link", link)
    bridge = Bridge(board, client, lambda url: None)
    bridge._window, bridge._site = SimpleNamespace(load_html=lambda page: None), view
    clock = [100.0]  # (the broken answer, below, waits HAND_OVER_AGAIN after the failure before it)
    monkeypatch.setattr(app_window.time, "monotonic", lambda: clock[0])

    assert bridge.show_site("/home")
    assert did == [("attach", "/home", "http://localhost:3100/app-session#code=c1&next=/home")]
    assert bridge.show_site("/applications") and did[-1] == ("show", "/applications") and codes == ["/home"]
    bridge._site_signed_out()  # the website went to its sign-in
    assert bridge.show_site("/jobs") and did[-1] == ("hand-over", "http://localhost:3100/app-session#code=c2&next=/jobs")
    monkeypatch.setattr(bridge._client, "sign_out", lambda: None)
    assert bridge.sign_out() == {} and ("forget",) in did  # the next student never gets this one's pages
    shown = len(did)
    assert bridge.show_site("/jobs") and len(did) == shown  # on the sign-in screen: no website, and no browser
    bridge._load(f"{app_window.APPLY_WINDOW}\"t\";</script><p>the next student's window</p>")  # their sign-in
    codes.append("fail")
    assert bridge.show_site("/resumes") and did[-1] == ("show", "/resumes")  # no code: the page, loaded fresh
    codes[-1] = "broken"
    clock[0] += app_window.HAND_OVER_AGAIN
    assert bridge.show_site("/resumes") and did[-1] == ("show", "/resumes")  # not raised to the rail
    codes.pop()
    assert bridge.show_site("/profile") and did[-1] == ("show", "/profile")  # not asked again so soon
    clock[0] += app_window.HAND_OVER_AGAIN
    assert bridge.show_site("/profile") and did[-1][0] == "hand-over" and codes == ["/home", "/jobs", "/profile"]


def test_a_mac_that_cant_build_the_web_view_opens_the_browser(board, monkeypatch):
    """Fault: a WebKit with no switch for service workers (site_view.NotBuilt) raised to the rail, or left the page
    area blank under a lit row: each press opens the website in the browser instead (False), from then on."""
    from types import SimpleNamespace

    from apply import site_view

    tries = []

    def attach(window, v, path, left, top, hand_over=None):
        tries.append(path)
        raise site_view.NotBuilt("no switch")

    monkeypatch.setattr(site_view, "attach", attach)
    client = WorkIt(workit.LIVE)
    monkeypatch.setattr(client, "web_view_link", lambda page, web=None: None)
    bridge = Bridge(board, client, lambda url: None)
    bridge._window = SimpleNamespace(load_html=lambda page: None)
    bridge._site = SimpleNamespace(site=site_view.Site.of("http://localhost:3100"))
    assert bridge.show_site("/home") is False and bridge.show_site("/jobs") is False and tries == ["/home"]


def _signed_in_web_view(did: list):
    """The bridge's web view (site_view.SiteView) as the bridge uses it, attached and signed in: each call recorded."""
    from types import SimpleNamespace

    from apply import site_view

    return SimpleNamespace(site=site_view.Site.of(workit.LIVE.web), show=lambda path: did.append(("show", path)),
                           load_hand_over=lambda url: did.append(("hand-over", url)), hide=lambda: did.append(("hide",)),
                           cover=lambda on: did.append(("cover", on)), forget=lambda: did.append(("forget",)))


def test_no_rail_press_draws_the_website_over_a_screen_with_no_rail(board, monkeypatch):
    """Fault: a rail press that went out just before a screen with no rail loaded drew the website over it: the first
    page's sign-in screen, unmarked (the review's fourth round), and Remove All My Data's Removed screen, only the
    sign-in screen being marked (Bridge._site_off; the fifth round). The REMOVED page has no script to hide it again,
    and Remove All My Data kept the web view's website session too (no _forget_site), so the website showed signed in
    as the student over the only list of submits WorkIt never got. The Apply window's own page lets presses through."""
    from types import SimpleNamespace

    did: list = []
    client = WorkIt(workit.LIVE)
    monkeypatch.setattr(client, "sign_out", lambda: None)

    def signed_out(page, web=None):  # signed out: WorkIt gives no code, and the press shows the page as it is
        raise workit.NotLoggedIn("not logged in")

    monkeypatch.setattr(client, "web_view_link", signed_out)
    said = f"Removed. {first_run.UNSENT}: Acme, Intern. Mark each one applied on WorkIt, then quit the app."
    bridge = Bridge(board, client, lambda url: None, remove=lambda forget: (forget(), said)[1])
    bridge._window = SimpleNamespace(load_html=lambda page: did.append(("load", "Your Data Is Removed" in page)),
                                     destroy=lambda: did.append(("destroyed",)))
    bridge._site, bridge._site_in, bridge._site_signed = _signed_in_web_view(did), True, True

    assert bridge._html() == app_window.sign_in_page()  # the window opens on the sign-in screen
    assert bridge.show_site("/jobs") and did == []
    bridge._load(app_window.student_page(board))  # signed in: the Apply window
    assert bridge.show_site("/jobs") and did[-1] == ("show", "/jobs")
    forget = bridge._forget_site

    def forget_then_press(off=False):  # a press that takes the lock as the forget lets it go (the sixth round)
        forget(off=off)
        bridge.show_site("/applications")

    monkeypatch.setattr(bridge, "_forget_site", forget_then_press)
    assert bridge.remove_data()["said"].startswith("Removed")
    forgot, removed = did.index(("forget",)), did.index(("load", True))
    assert forgot < removed, did  # the website's session goes before the Removed screen shows
    assert bridge.show_site("/jobs")  # the press that went out before the Removed screen loaded
    assert not [d for d in did[forgot + 1:] if d[0] in ("show", "hand-over")], did


def test_two_loads_at_once_leave_the_window_and_its_mark_on_the_same_page(board):
    """Fault: _load set the window's mark (_site_off, _on_sign_in) under the lock but loaded the page after letting it
    go, so two loads at once (a run's end showing the Apply window, while account() found the sign-in ended) left the
    mark of one page and the window on the other: a press drew the website over the sign-in screen, or the Apply
    window's rail lit rows over a blank page and account() never showed the sign-in (the review's sixth round)."""
    import threading
    from types import SimpleNamespace

    sign_in, apply_window = app_window.sign_in_page(), app_window.student_page(board)
    shown, first_loading, second_loading = [], threading.Event(), threading.Event()

    def load_html(page):
        if page is sign_in:
            first_loading.set()
            second_loading.wait(0.5)  # the other load, if it can get in now
        else:
            second_loading.set()
        shown.append(page)

    bridge = Bridge(board, WorkIt(workit.LIVE), lambda url: None)
    bridge._window = SimpleNamespace(load_html=load_html)
    other = threading.Thread(target=lambda: (first_loading.wait(5), bridge._load(apply_window)))
    other.start()
    bridge._load(sign_in)
    other.join(5)
    assert len(shown) == 2 and bridge._site_off == (app_window.APPLY_WINDOW not in shown[-1]), (bridge._site_off,
                                                                                                 shown[-1][:80])


def test_a_press_behind_one_whose_web_view_was_not_built_attaches_nothing(board, monkeypatch):
    """Fault: show_site read self._site only before it took _site_lock. A first press held the lock in attach, which
    gave up (NotBuilt: the main thread busy past 10 s) and let go of the web view; a second press that passed the check
    before that then attached None, which swapped the window's content view and raised an AttributeError onto the rail
    as a raw toast (the review's fifth round). Any error from attach is the browser's, never the rail's."""
    import threading
    import time
    from types import SimpleNamespace

    from apply import site_view

    passed, attached = threading.Event(), []
    real_is_path = site_view.is_path

    def is_path(path):  # runs after show_site's first `self._site is None` check, before its lock
        if path == "/applications":
            passed.set()
        return real_is_path(path)

    def attach(window, view, path, left, top, hand_over=None):
        attached.append(view)
        if path == "/jobs":
            assert passed.wait(5)
            time.sleep(0.3)  # the second press waits on _site_lock
            raise site_view.NotBuilt("the web view wasn't built in time")
        raise AttributeError("'NoneType' object has no attribute 'site'")  # the real attach, given None

    monkeypatch.setattr(site_view, "is_path", is_path)
    monkeypatch.setattr(site_view, "attach", attach)
    bridge = Bridge(board, WorkIt(workit.LIVE), lambda url: None)
    monkeypatch.setattr(bridge, "_site_link", lambda path: None)
    bridge._window = SimpleNamespace(load_html=lambda page: None)
    bridge._load(app_window.student_page(board))
    bridge._site = _signed_in_web_view([])
    first = threading.Thread(target=bridge.show_site, args=("/jobs",))
    first.start()
    time.sleep(0.1)  # the first press holds the lock, in attach
    second = bridge.show_site("/applications")
    first.join(5)
    assert second is False and None not in attached and bridge._site is None and not bridge._site_in, attached

    def closing(window, view, path, left, top, hand_over=None):  # the window closed under the build
        raise KeyError("BrowserView.instances")

    monkeypatch.setattr(site_view, "attach", closing)
    bridge._site = _signed_in_web_view([])
    assert bridge.show_site("/jobs") is False and bridge._site is None  # the browser's, never a raw error


def test_a_web_view_built_after_attach_gave_up_builds_nothing(board, monkeypatch):
    """Fault: attach's 10 s wait for the main thread ran out and raised NotBuilt, so the bridge let go of the web view
    (each press opens the browser), but the build it had queued still ran once the main thread was free: it put the
    web view over the page area, shown, and posted the student's code into it. No hide, cover or sign-out reached it
    again, and the next student signed in under the last one's website (2026-12-24, the adversarial review's fourth
    round). A build that runs after the wait ends builds nothing; and one that fails once its web view is in closes
    it, since the bridge lets go of it all the same (the sixth round)."""
    import functools
    import threading
    from types import SimpleNamespace

    from apply import site_view

    class QuickEvent(threading.Event):  # attach's wait cut to 50 ms: the main thread is busy past it
        def wait(self, timeout=None):
            return super().wait(0.05)

    queued: list = []
    monkeypatch.setattr(site_view, "_main", queued.append)  # the main thread is busy: each call waits in its queue
    monkeypatch.setattr(site_view, "threading", SimpleNamespace(Event=QuickEvent, Lock=threading.Lock,
                                                                Thread=threading.Thread, Timer=threading.Timer))
    monkeypatch.setattr(site_view, "attach", functools.partial(site_view.attach, system="darwin"))
    built: list = []

    def build(window, view, left, top):  # what _build leaves: the web view in the window's frame
        built.append(True)
        view.web = SimpleNamespace(setHidden_=lambda hidden: None)

    posted: list = []
    monkeypatch.setattr(site_view, "_build", build)
    monkeypatch.setattr(site_view, "_post", lambda web, url, body: posted.append(body))
    client = WorkIt(workit.LIVE)
    monkeypatch.setattr(client, "web_view_link", lambda page, web=None: f"{web}/app-session#code={'B' * 43}&next={page}")
    bridge = Bridge(board, client, lambda url: None)
    bridge._window = SimpleNamespace(load_html=lambda page: None)
    bridge._site = site_view.SiteView(site_view.Site.of(workit.LIVE.web))

    assert bridge.show_site("/jobs") is False and bridge._site is None  # gave up: the rail opens the browser
    while queued:  # the main thread is free again
        queued.pop(0)()
    assert not built and not posted, "the web view was built and signed in after the bridge let go of it"

    def fails(web, url, body):
        raise RuntimeError("the post failed")  # any error once the web view is built

    closed: list = []
    monkeypatch.setattr(site_view, "_main", lambda call: call())  # the main thread free
    monkeypatch.setattr(site_view, "_post", fails)
    monkeypatch.setattr(site_view, "_close_web", lambda web, delegate: closed.append(web))
    bridge._site = view = site_view.SiteView(site_view.Site.of(workit.LIVE.web))
    assert bridge.show_site("/jobs") is False and bridge._site is None
    assert closed and view.web is None, "a web view attach built, then failed, stayed up with no one to hide it"


def test_the_web_view_link_takes_only_a_code_of_the_websites_shape(monkeypatch):
    """Fault: an answer with no code, or a code of another shape, put into the hand-over's address unchecked: the
    website refuses it and the press fails, or a stray character changes what the address says."""
    client = WorkIt(workit.LIVE)
    for answer in ({}, None, {"code": "short"}, {"code": "A" * 42 + "&"}):
        monkeypatch.setattr(client, "call", lambda method, path, answer=answer: answer)
        with pytest.raises(workit.WorkItError):
            client.web_view_link("/home")
    monkeypatch.setattr(client, "call", lambda method, path: {"code": "A" * 43})
    assert client.web_view_link("/jobs", web="http://localhost:3100") == \
        f"http://localhost:3100/app-session#code={'A' * 43}&next=%2Fjobs"


def test_app_pages_stay_light():
    """The student page is light only, so the connect screen and first run never turn dark beside it."""
    for page in (app_window.sign_in_page(), app_window.first_run_page()):  # the student page's own screens
        assert "prefers-color-scheme: dark" not in page
    assert "prefers-color-scheme: dark" in app_window.STYLE  # the Developer dashboard keeps its dark scheme


def test_links_sent_in_start_a_run_once_signed_in_then_join_it_or_wait(board, tmp_path):
    """`apply app <link>...`. Fault: links sent while signed out are lost, a link is taken twice, a non-link starts a
    run, or a link sent during a run that takes none is dropped instead of starting the next run."""
    import threading

    inbox, runs, go, took = tmp_path / "inbox", [], threading.Event(), []

    def start(links, show, jobs):
        runs.append(links)
        with Dashboard(len(links), OneFrame(), serve=False) as run_board:
            if len(runs) == 1:
                run_board.taking(lambda url, worker: took.append(url) or {"tile": 1, "worker": worker})
            show(run_board)
            go.wait(5)

    def wait(done):
        for _ in range(100):
            if done():
                return
            threading.Event().wait(0.02)

    steps = Steps(SCREEN)
    bridge = Bridge(board, WorkIt(workit.LIVE), first_run=steps, start=start)
    bridge.signed_in = lambda: True
    app_window.send_links(["https://jobs.lever.co/acme/1", "not a link", "https://jobs.lever.co/acme/1"], inbox)
    bridge._take_inbox(inbox)
    assert not runs and list(inbox.glob("*.json"))  # first run isn't done: they wait in the inbox
    steps.now = READY
    bridge._take_inbox(inbox)
    wait(lambda: runs)
    assert runs == [["https://jobs.lever.co/acme/1"]] and not list(inbox.glob("*"))
    app_window.send_links(["https://jobs.lever.co/acme/2"], inbox)
    bridge._take_inbox(inbox)
    assert took == ["https://jobs.lever.co/acme/2"]  # into the run going, beside its forms
    go.set()
    wait(lambda: not bridge.status()["running"])
    go.clear()
    bridge._start = lambda links, show, jobs: (runs.append(links), go.wait(5))
    bridge._running.set()  # a run whose board takes no links
    app_window.send_links(["https://jobs.lever.co/acme/3"], inbox)
    bridge._take_inbox(inbox)
    assert len(runs) == 1 and bridge._waiting == ["https://jobs.lever.co/acme/3"]
    bridge._running.clear()
    bridge._take_inbox(inbox)  # the next run takes it
    wait(lambda: len(runs) == 2)
    assert runs[-1] == ["https://jobs.lever.co/acme/3"]
    go.set()


def test_a_job_the_run_refuses_is_shown_can_be_removed_and_goes_with_the_runs_stop(board, tmp_path):
    """Fault: a job that waits for the run to end is nowhere in the window, its Remove is refused, or it starts a run
    by itself after the student removed it or the run was stopped (live, 2026-11-29)."""
    import json
    import threading

    bridge = Bridge(board, WorkIt(workit.LIVE), start=lambda links, show, jobs: None, name=lambda link: {"company": "Read"})
    bridge._running.set()  # a run whose board takes no links
    link = "https://jobs.lever.co/acme/{}".format
    bridge._queued[link(1)] = {"company": "Acme", "title": "Intern", "logo_url": None, "company_domain": None}
    bridge.show_board(board)
    assert bridge.start([link(1), link(2)]) == {"added": 0, "later": 2}
    for _ in range(100):
        if board.state()["run"]["later"][1].get("company"):
            break
        threading.Event().wait(0.02)
    assert board.state()["run"]["later"] == [{"link": link(1), "company": "Acme", "title": "Intern"},
                                             {"link": link(2), "company": "Read"}]
    post = lambda path, body: bridge.request("POST", path, {"X-Apply-Token": board.token}, json.dumps(body))["status"]
    assert post("/remove", {"link": link(1)}) == 204
    assert [job["link"] for job in board.state()["run"]["later"]] == [link(2)]
    assert post("/remove", {"link": link(1)}) == 409  # gone: no job of the run's either

    board.stopping(lambda new_only=False: bridge.start([link(3)]))  # a Start pressed as the run still ends
    assert post("/stop", {}) == 204
    assert bridge._waiting == [link(3)]
    bridge.signed_in = lambda: True
    bridge._first.step = lambda: READY
    started = []
    bridge._start = lambda links, show, jobs: started.append(links)
    bridge._running.clear()
    bridge._take_inbox(tmp_path)
    for _ in range(100):
        if started:
            break
        threading.Event().wait(0.02)
    assert started == [[link(3)]]  # what was asked for after the stop, and nothing from before it


def test_links_given_on_lines_of_one_argument_are_each_a_link():
    # zsh passes `apply app $links` as one argument, its links on lines of their own (live, 2026-11-25).
    one = "https://jobs.lever.co/acme/1\nhttps://jobs.lever.co/acme/2\n"
    assert app_window.links_given([one, "https://jobs.lever.co/acme/3"]) == (
        ["https://jobs.lever.co/acme/1", "https://jobs.lever.co/acme/2", "https://jobs.lever.co/acme/3"], [])
    assert app_window.links_given(["acme.com/jobs/1"]) == ([], ["acme.com/jobs/1"])


def test_running_names_only_a_live_windows_pid(tmp_path):
    import os

    note = tmp_path / "app.pid"
    assert app_window.running(note) is None
    note.write_text(str(os.getpid()))
    assert app_window.running(note) == os.getpid()
    note.write_text("2147483646")
    assert app_window.running(note) is None


def test_the_dock_badge_never_breaks_a_run_off_a_mac_or_without_pyobjc(monkeypatch):
    monkeypatch.setattr(app_window.sys, "platform", "linux")
    app_window.badge(3)  # no Dock: nothing happens
    monkeypatch.setattr(app_window.sys, "platform", "darwin")
    monkeypatch.setitem(sys.modules, "AppKit", None)  # pyobjc missing: importing it raises ImportError
    app_window.badge(3)


def test_the_dock_badge_shows_the_count_and_nothing_for_zero(monkeypatch):
    labels = []

    class DockTile:
        def setBadgeLabel_(self, label):
            labels.append(label)

    appkit = types.SimpleNamespace(NSApplication=types.SimpleNamespace(sharedApplication=lambda: types.SimpleNamespace(dockTile=DockTile)))
    helper = types.SimpleNamespace(callAfter=lambda call: call())
    monkeypatch.setattr(app_window.sys, "platform", "darwin")
    monkeypatch.setitem(sys.modules, "AppKit", appkit)
    monkeypatch.setitem(sys.modules, "PyObjCTools", types.SimpleNamespace(AppHelper=helper))
    monkeypatch.setitem(sys.modules, "PyObjCTools.AppHelper", helper)
    app_window.badge(3)
    app_window.badge(0)
    assert labels == ["3", ""]


def test_a_checkouts_window_shows_workits_name_and_logo_and_the_built_app_keeps_its_bundles(monkeypatch, tmp_path):
    # Fault: `apply app` from a checkout shows Python's name and a blank page in the Dock, or the Student build's
    # bundle icon is replaced.
    icons, info = [], {"CFBundleName": "Python"}
    image = object()
    app = types.SimpleNamespace(setApplicationIconImage_=icons.append)
    appkit = types.SimpleNamespace(
        NSApplication=types.SimpleNamespace(sharedApplication=lambda: app),
        NSImage=types.SimpleNamespace(alloc=lambda: types.SimpleNamespace(
            initWithContentsOfFile_=lambda path: image if path == str(app_window.ICON) else None)))
    foundation = types.SimpleNamespace(NSBundle=types.SimpleNamespace(
        mainBundle=lambda: types.SimpleNamespace(infoDictionary=lambda: info)))
    monkeypatch.setattr(app_window.sys, "platform", "darwin")
    monkeypatch.setitem(sys.modules, "AppKit", appkit)
    monkeypatch.setitem(sys.modules, "Foundation", foundation)
    assert app_window.ICON.is_file()
    assert app_window.look_like_the_app() is True
    assert icons == [image] and info["CFBundleName"] == app_window.TITLE
    assert app_window.look_like_the_app(tmp_path / "app-icon.png") is False  # the built app: no logo beside its code
    monkeypatch.setattr(build, "STUDENT", True)
    assert app_window.look_like_the_app() is False
    assert icons == [image]


def test_the_profile_menus_account_is_workits_with_its_photo_fetched_with_no_session(board, tmp_path):
    """Fault: the photo's signed link gets the session, the window loads it itself, or the name and email wait for it."""
    from fake_workit import Reply

    with FakeWorkIt() as fake:
        client = WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain)
        workit.login(client, fake.browser)
        bridge = Bridge(board, client)
        avatar = f"/applicants/{fake.account['id']}/avatar"
        assert bridge.account() == {"name": "Test Person", "email": "test.person@example.com"}
        assert not any(seen.path == avatar for seen in fake.requests)
        assert bridge.photo() is None  # the route not answering
        fake.route("GET", avatar, lambda seen, fake: Reply(200, {"url": None}))
        assert bridge.photo() is None  # no photo
        fake.route("GET", avatar, lambda seen, fake: Reply(200, {"url": f"{fake.url}/storage/photo.webp?token=signed"}))
        fake.route("GET", "/storage/photo.webp", lambda seen, fake: Reply(200, html="webp"))
        assert bridge.photo() == "data:image/webp;base64,d2VicA=="
        [photo] = [seen for seen in fake.requests if seen.path.startswith("/storage/")]
        assert "authorization" not in photo.headers and "apikey" not in photo.headers
        fake.route("GET", "/storage/photo.webp", lambda seen, fake: Reply(400, {"error": "expired"}))
        assert bridge.photo() is None
        client.sign_out()
        assert "error" in bridge.account() and bridge.photo() is None  # never the last account's


def test_a_sign_in_workit_refuses_for_good_shows_the_sign_in_screen(board, monkeypatch):
    """Fault: the account menu said "Signed In" over a sign-in WorkIt refused for good (its refresh token gone), and
    the website's pages never signed in (2026-12-22, the user's report); or the move loaded twice, as the bar and the
    menu both ask, or cut a run's forms; or `apply window state` called it the Apply window."""
    client = WorkIt(workit.LIVE)
    bridge = Bridge(board, client)
    loads: list[str] = []
    bridge._window = types.SimpleNamespace(load_html=loads.append)

    def ended():
        raise workit.LoginExpired("Supabase refused the refresh token")

    monkeypatch.setattr(client, "account", ended)
    bridge._running.set()
    assert "error" in bridge.account() and loads == []  # a run's forms stay
    bridge._running.clear()
    assert bridge.account() == {"error": "Your WorkIt sign-in ended. Sign in again."}
    bridge.account()
    assert len(loads) == 1 and app_window.SIGN_IN_SCREEN in loads[0]
    from apply import app_control

    monkeypatch.setattr(bridge, "signed_in", lambda: True)  # the refused login is still saved
    assert app_control.screen(bridge)["shows"] == "sign-in"  # `apply window state` says what the window draws


def test_settings_shows_the_claude_switch_only_to_a_max_plan_developer_window(monkeypatch):
    from apply import claude_cli, student

    monkeypatch.delenv(student.MAX_PLAN, raising=False)
    monkeypatch.delenv("CLAUDE_CODE_OAUTH_TOKEN", raising=False)
    with Dashboard(1, OneFrame(), serve=False) as board:
        bridge = Bridge(board, WorkIt(workit.LIVE))
        assert "claude" not in bridge.settings_state()  # WorkIt's Model route answers: no Claude to choose
        monkeypatch.setenv(student.MAX_PLAN, "1")
        monkeypatch.setattr(claude_cli, "dropped", None)
        assert bridge.settings_state()["claude"] == {"best": True, "login": "your claude login", "dropped": None}
        assert bridge.set_best_model(False) == {"best": False}
        assert bridge.settings_state()["claude"]["best"] is False


def test_settings_shows_and_changes_each_tick_setting_and_auto_submit(monkeypatch):
    """Fault: Settings showing another switch than the one read, a category no policy knows kept, a switch with no
    words, or Auto-submit's switch or its wait missing from the Student build (D2); turned off, a countdown on screen
    going on to a press (KAN-1082); or a developer's own wait (policies.yaml) not in the list, or one that isn't a
    number of minutes shown as another than the countdown uses."""
    from apply import profile

    with Dashboard(1, OneFrame(), serve=False) as board:
        bridge = Bridge(board, WorkIt(workit.LIVE))
        state = bridge.settings_state()
        assert state["tick"] == profile.load_policies()["tick"] and state["auto_submit"] is False
        assert [c["name"] for c in state["categories"]] == list(state["tick"])
        assert all(c["label"] and c["example"] for c in state["categories"]) and state["facts"] and state["never"]
        assert bridge.set_tick("marketing", True)["tick"]["marketing"] is True
        assert bridge.settings_state()["tick"]["marketing"] is True and profile.load_policies()["tick"]["marketing"]
        assert "error" in bridge.set_tick("everything", True)
        assert bridge.set_auto_submit(True) == {"auto_submit": True} and profile.load_policies()["auto_submit"] is True
        board.update(0, auto_at=9e9)  # a form counting down
        assert bridge.set_auto_submit(False) == {"auto_submit": False}
        assert board.state()["tiles"][0]["auto_at"] is None and board.auto_cancel_asked(0)
        mine = profile.OVERRIDE.read_text(encoding="utf-8")
        profile.OVERRIDE.write_text(mine + "auto_submit_wait: 20\n", encoding="utf-8")
        assert (bridge.settings_state()["auto_submit_wait"], bridge.settings_state()["waits"]) == (20, [5, 10, 15, 20, 30, 60])
        profile.OVERRIDE.write_text(mine + "auto_submit_wait: 0\n", encoding="utf-8")
        assert bridge.settings_state()["auto_submit_wait"] == 10
        assert auto_submit.wait_s(profile.ApplicantProfile({}, profile.HOME)) == 600  # WorkIt's profile: no file
        profile.OVERRIDE.write_text(mine, encoding="utf-8")
        monkeypatch.setattr(build, "STUDENT", True)
        assert bridge.settings_state()["auto_submit"] is False  # app.json's, which keeps none yet
        assert bridge.set_auto_submit(True) == {"auto_submit": True} and bridge.settings_state()["auto_submit"] is True
        # Auto-submit's wait: one Settings offers is kept, and another refused with words the page can show.
        assert bridge.settings_state()["waits"] == [5, 10, 15, 30, 60] and bridge.settings_state()["auto_submit_wait"] == 10
        assert bridge.set_auto_submit_wait(30) == {"auto_submit_wait": 30} and bridge.settings_state()["auto_submit_wait"] == 30
        assert "not 7" in bridge.set_auto_submit_wait(7)["error"]


def test_settings_offers_automatic_workers_until_the_student_picks_a_count(tmp_path, monkeypatch):
    """Fault: Settings showing a count the student never picked as their choice, or its Automatic not going back
    to the count from the computer's memory."""
    monkeypatch.setattr(first_run, "STATE", tmp_path / "app.json")
    monkeypatch.setattr(first_run, "memory", lambda: 8 * first_run.GB)
    with Dashboard(1, OneFrame(), serve=False) as board:
        bridge = Bridge(board, WorkIt(workit.LIVE))
        state = bridge.settings_state()
        assert (state["workers"], state["automatic"]) == (0, 2)
        assert bridge.set_workers(3) == {"workers": 3} and bridge.settings_state()["workers"] == 3
        assert bridge.set_workers(0) == {"workers": 2} and bridge.settings_state()["workers"] == 0


def test_a_reply_to_a_page_that_was_replaced_is_dropped_and_any_other_error_still_raises():
    """Fault: a js_api method's return that comes back after load_html replaced its page (a long `matches` wait,
    then Go on) raises JavascriptException in pywebview's reply thread, and its traceback floods the log."""
    class JavascriptException(Exception):
        pass

    class Window:
        def evaluate_js(self, script):
            if "missing" in script or "broken" in script:
                raise JavascriptException({"name": "TypeError" if "missing" in script else "ReferenceError"})
            return "ran"

    window = Window()
    app_window.late_replies(window)
    assert window.evaluate_js(app_window.REPLY + 'matches"]["missing"]({value: "[]"})') is None
    assert window.evaluate_js(app_window.REPLY + 'matches"]["7"]({value: "[]"})') == "ran"
    with pytest.raises(JavascriptException):
        window.evaluate_js("broken()")
    with pytest.raises(JavascriptException):
        window.evaluate_js("missing()")  # not a reply: its error is the page's own


def test_the_apps_output_goes_out_a_line_at_a_time_even_to_a_file(tmp_path):
    """Fault: under nohup stdout is a file, so the run's lines sat in a block buffer and its log couldn't be followed."""
    import io

    from apply import masked

    with open(tmp_path / "app.log", "w") as log:
        app_window.line_by_line(masked._Scrubbing(log))
        assert log.line_buffering
        log.write("Took a link\n")
        assert (tmp_path / "app.log").read_text() == "Took a link\n"
    app_window.line_by_line(io.StringIO())  # a stream that can't change stays as it is


def test_links_sent_in_are_taken_once_per_posting(tmp_path):
    """Fault: a Greenhouse job sent in by its board link, then by its embed link (one token), was queued twice."""
    inbox = tmp_path / "inbox"
    app_window.send_links(["https://job-boards.greenhouse.io/acme/jobs/6270727004"], inbox)
    app_window.send_links(["https://job-boards.greenhouse.io/embed/job_app?for=acme&token=6270727004",
                           "https://jobs.lever.co/acme/2"], inbox)
    assert app_window.take_links(inbox) == ["https://job-boards.greenhouse.io/acme/jobs/6270727004",
                                            "https://jobs.lever.co/acme/2"]


@pytest.mark.skipif(sys.platform == "win32", reason="os.kill on Windows ends the process at once (TerminateProcess): no handler runs, and pytest itself ends. Windows closes the app through its window, not tested here")
def test_a_second_kill_while_it_closes_ends_the_app_after_its_chromes_stopped(monkeypatch):
    """Fault: every quit signal stayed a no-op once the first closed the window: a stuck close left only `kill -9`,
    which skips the exit sweep, and the Workers' Chromes stayed open."""
    import os
    import signal
    import threading
    import time

    ended, swept = threading.Event(), []
    monkeypatch.setattr(app_window.atexit, "_run_exitfuncs", lambda: swept.append(True))
    monkeypatch.setattr(app_window.os, "_exit", lambda code: (swept.append(code), ended.set()))

    class Stuck:
        def destroy(self):
            pass  # the window never goes

    before = {n: signal.getsignal(n) for n in app_window.QUITS}
    try:
        app_window.closing(Stuck())
        os.kill(os.getpid(), signal.SIGTERM)
        time.sleep(0.2)
        assert not ended.is_set()  # one: the window closes, the app goes on with its `finally`s
        os.kill(os.getpid(), signal.SIGINT)
        ended.wait(2)
    finally:
        signal.set_wakeup_fd(-1)
        for n, handler in before.items():
            signal.signal(n, handler)

    assert swept == [True, 128 + signal.SIGINT]


def test_a_window_that_closes_while_a_quit_reads_the_window_list_leaves_the_read_whole():
    """Fault: pywebview's Cocoa quit reads each window's close question from its live dict of windows, and a window
    our close thread destroys mid-question leaves it, so the app died with `dictionary changed size during
    iteration` (run7, 2026-11-26)."""
    view = types.SimpleNamespace(instances={"main": "window", "other": "window"})
    app_window.steady_windows("darwin", view)
    app_window.steady_windows("darwin", view)  # once only: run() may be called again
    asked = []
    for uid in view.instances:  # applicationShouldTerminate_ reads each, a close dialog up
        asked.append(uid)
        view.instances.pop("other", None)  # windowWillClose_ of the window our close thread destroyed
    for window in view.instances.values():
        view.instances.pop("main")
    assert asked == ["main", "other"] and view.instances == {}  # pywebview stops the app on `instances == {}`
    assert type(view.instances) is app_window.SteadyWindows


def test_up_next_reads_the_queue_as_the_websites_up_next_and_remove_takes_a_job_out_and_back(board, monkeypatch):
    """The Queue tab. Fault: it reads the queue without its scores (the website's ?scored=true), drops a closed
    posting the website shows as Posting Closed, loses a job's id, score, date or picked resume, or the job a Start of
    it names; or Remove From Queue calls another route than the website's (DELETE, and POST for its Undo), sends a job
    id that isn't one into the path, takes a job already gone for a failure, or hands the page WorkIt's raw error."""
    client = WorkIt(workit.LIVE)
    monkeypatch.setattr(client, "applicant_id", lambda: "a-1")
    rows = [
        {"job": {"id": "j2", "apply_url": "https://boards.greenhouse.io/x/2", "company": "X", "title": "Gone"},
         "open": False, "match": None, "added_at": "2026-11-18T10:00:00Z", "sent_resume": None},
        {"job": {"id": "j1", "apply_url": "https://boards.greenhouse.io/y/1", "company": "Y", "title": "Analyst"},
         "open": True, "match": 81, "added_at": "2026-11-17T10:00:00Z", "sent_resume": {"name": "Resume A"}},
    ]
    calls = []

    def call(method, path, body=None, timeout=None):
        calls.append((method, path, body))
        if method == "GET":
            return rows
        if path.endswith("/gone"):
            raise workit.WorkItError("404", 404)
        if path.endswith("/refused"):
            raise workit.WorkItError("api.workitjobs.ai: 500", 500)
        return {}

    monkeypatch.setattr(client, "call", call)
    bridge = Bridge(board, client)
    # Each with the Jobs page card's details (MATCH_FACTS) and its page, for the Queue's card to show them.
    facts = dict.fromkeys(app_window.MATCH_FACTS)
    assert bridge.up_next() == [
        facts | {"url": "https://boards.greenhouse.io/y/1", "company": "Y", "title": "Analyst", "logo_url": None,
                 "company_domain": None, "id": "j1", "match": 81, "added_at": "2026-11-17T10:00:00Z", "open": True,
                 "resume": "Resume A", "page": f"{workit.LIVE.web}/jobs/j1"},
        facts | {"url": "https://boards.greenhouse.io/x/2", "company": "X", "title": "Gone", "logo_url": None,
                 "company_domain": None, "id": "j2", "match": None, "added_at": "2026-11-18T10:00:00Z", "open": False,
                 "resume": None, "page": f"{workit.LIVE.web}/jobs/j2"},
    ]
    assert calls[0][:2] == ("GET", "/applicants/a-1/applications?stage=queued&scored=true")
    assert bridge._jobs == {"https://boards.greenhouse.io/y/1": "j1"}  # an open one only, as queue() keeps them
    calls.clear()
    assert bridge.dequeue("j1") == {} and bridge.dequeue("j1", True) == {} and bridge.dequeue("gone") == {}
    assert calls == [("DELETE", "/applicants/a-1/applications/j1", None),
                     ("POST", "/applicants/a-1/applications", {"job_id": "j1"}),
                     ("DELETE", "/applicants/a-1/applications/gone", None)]
    assert "error" in bridge.dequeue("../jobs") and len(calls) == 3  # never sent
    refused = bridge.dequeue("refused")
    assert "500" not in refused["error"] and "Try again" in refused["error"]


def test_the_bell_reads_and_marks_notifications_as_the_websites_bell(board, monkeypatch):
    """The top bar's bell (shared-ui/notifications-bell.tsx, KAN-944). Fault: it reads another route than the
    website's (GET .../notifications?limit=20), marks rows read anywhere but its POST .../notifications/read, sends
    ids that aren't ids, or a Mark All Read with ids; or a failed read breaks the bar instead of leaving the bell
    empty."""
    client = WorkIt(workit.LIVE)
    monkeypatch.setattr(client, "applicant_id", lambda: "a-1")
    listed = {"notifications": [], "unread_count": 0}
    calls = []

    def call(method, path, body=None, timeout=None):
        calls.append((method, path, body))
        return listed

    monkeypatch.setattr(client, "call", call)
    bridge = Bridge(board, client)
    assert bridge.notifications() is listed
    assert bridge.read_notifications(["n-1", "n-2"]) == {} and bridge.read_notifications() == {}
    assert calls == [("GET", "/applicants/a-1/notifications?limit=20", None),
                     ("POST", "/applicants/a-1/notifications/read", {"ids": ["n-1", "n-2"]}),
                     ("POST", "/applicants/a-1/notifications/read", None)]
    for bad in (["../x"], [], "n-1", ["n"] * 101):
        assert "error" in bridge.read_notifications(bad)
    assert len(calls) == 3  # never sent
    monkeypatch.setattr(client, "applicant_id", lambda: "refused")
    monkeypatch.setattr(client, "call", lambda *a, **k: (_ for _ in ()).throw(workit.WorkItError("down", 500)))
    assert "error" in bridge.notifications()


def test_settings_reads_and_saves_optional_cover_letters_on_workit(board, monkeypatch):
    """KAN-1075: Settings' Write optional cover letters is the website's Optional Cover Letters, kept on WorkIt. Fault:
    it reads or saves anywhere but the profile's GET and PATCH, sends what isn't a yes or no, or a WorkIt that doesn't
    answer breaks Settings instead of saying so on the row."""
    client = WorkIt(workit.LIVE)
    monkeypatch.setattr(client, "applicant_id", lambda: "a-1")
    kept = {"full_name": "Sam", "optional_cover_letters": False}
    calls = []

    def call(method, path, body=None, timeout=None):
        calls.append((method, path, body))
        kept.update(body or {})
        return dict(kept)

    monkeypatch.setattr(client, "call", call)
    bridge = Bridge(board, client)
    assert bridge.cover_letters() == {"on": False}
    assert bridge.set_cover_letters(True) == {"on": True} and bridge.cover_letters() == {"on": True}
    assert "error" in bridge.set_cover_letters("yes")
    assert calls == [("GET", "/applicants/a-1/profile", None),
                     ("PATCH", "/applicants/a-1/profile", {"optional_cover_letters": True}),
                     ("GET", "/applicants/a-1/profile", None)]
    monkeypatch.setattr(client, "call", lambda *a, **k: (_ for _ in ()).throw(workit.WorkItError("down", 500)))
    assert "error" in bridge.cover_letters() and "error" in bridge.set_cover_letters(False)


def test_save_job_saves_and_unsaves_on_workit_and_says_a_refusal_in_plain_words(board, monkeypatch):
    """Fault: Find jobs' bookmark calls another route than the website's (POST and DELETE /jobs/{id}/saved), sends a
    job id that isn't one into the path, or hands the page WorkIt's raw error."""
    client = WorkIt(workit.LIVE)
    calls = []

    def call(method, path, body=None, timeout=None):
        calls.append((method, path))
        if path.startswith("/jobs/refused"):
            raise workit.WorkItError("api.workitjobs.ai: 500")
        return {"stage": "saved"} if method == "POST" else None

    monkeypatch.setattr(client, "call", call)
    bridge = Bridge(board, client)
    assert bridge.save_job("j-1", True) == {"stage": "saved"}
    assert bridge.save_job("j-1", False) == {}
    assert calls == [("POST", "/jobs/j-1/saved"), ("DELETE", "/jobs/j-1/saved")]
    assert "error" in bridge.save_job("../applicants", True) and len(calls) == 2  # never sent
    refused = bridge.save_job("refused", True)
    assert "500" not in refused["error"] and "Try again" in refused["error"]


def test_job_reads_the_job_page_s_three_routes_and_says_a_refusal_in_plain_words(board, monkeypatch, capsys):
    """Fault: Find jobs' Split View reads another route than the website's job page (GET /jobs/{id}, its requirements
    and its company), sends a job id that isn't one into the path, loses the page when only the notes fail, or hands
    the page WorkIt's raw route and status."""
    client = WorkIt(workit.LIVE)
    calls = []
    answers = {"/jobs/j-1": {"id": "j-1", "description": "Overview\nBuild things.", "min_years_experience": 2,
                             "title": "Intern"},
               "/jobs/j-1/requirements": [{"kind": "gpa", "summary": "3.0 GPA", "evidence": "", "importance": "required"}],
               "/jobs/j-1/company": {"company": "Acme", "website": "https://acme.com", "facts": []}}

    def call(method, path, body=None, timeout=None):
        calls.append((method, path))
        if path.startswith("/jobs/gone"):
            raise workit.WorkItError("api.workitjobs.ai /jobs/gone: 404", status=404)
        if path.startswith("/jobs/down") or path == "/jobs/notes/company":
            raise workit.WorkItError("api.workitjobs.ai: 500", status=500)
        return answers.get(path, {"description": None, "min_years_experience": None} if path == "/jobs/notes" else [])

    monkeypatch.setattr(client, "call", call)
    bridge = Bridge(board, client)
    assert bridge.job("j-1") == {"description": "Overview\nBuild things.", "min_years_experience": 2,
                                 "requirements": answers["/jobs/j-1/requirements"],
                                 "company": answers["/jobs/j-1/company"]}
    assert calls == [("GET", "/jobs/j-1"), ("GET", "/jobs/j-1/requirements"), ("GET", "/jobs/j-1/company")]
    assert "error" in bridge.job("../applicants") and len(calls) == 3  # never sent
    # Notes WorkIt can't give leave the page without them.
    assert bridge.job("notes")["company"] is None
    gone, down = bridge.job("gone")["error"], bridge.job("down")["error"]
    assert "open any more" in gone and "Try again" in down
    assert not any(word in gone + down for word in ("404", "500", "/jobs", "api."))


def test_the_website_starts_where_the_rail_ends_at_each_window_width():
    """Fault: the web view sat at a fixed 88px, so from a 1280px window, where the rail is a 224px panel (KAN-1133),
    the website covered the panel's names ("Hom", "Appli"; 2026-12-24)."""
    from apply import site_view

    assert [app_window.site_left(w) for w in (900, 1279, 1280, 1512, 1728)] == [88, 88, 224, 224, 224]
    assert site_view.page_area(1512, 949, app_window.site_left, 64) == (224, 64, 1288, 885)
    assert site_view.page_area(1100, 700, app_window.site_left, 64) == (88, 64, 1012, 636)
    assert site_view.page_area(60, 40, app_window.site_left, 64) == (88, 64, 0, 0)  # never less than nothing
    assert site_view.page_area(1512, 949, 88, 52) == (88, 52, 1424, 897)  # a fixed edge, as before


def test_the_rail_widths_the_page_draws_are_the_ones_the_web_view_follows():
    """Fault: shared-ui's RAIL_WIDTH changed (a width, or the breakpoint it turns at) and the web view kept the old
    place, leaving a strip of the website under the rail or a gap beside it. The built page says 5.5rem, and 14rem
    from 80rem, which site_left must match."""
    from pathlib import Path

    page = (Path(app_window.__file__).parent / "student_page" / "index.html").read_text(encoding="utf-8")
    assert "[--rail-width:5.5rem] xl:[--rail-width:14rem]" in page
    rule = page.index(".xl\\:\\[--rail-width\\:14rem\\]")
    assert page[page.rindex("@media", 0, rule):].startswith("@media (width>=80rem)")
    assert (app_window.RAIL, app_window.PANEL, app_window.PANEL_FROM) == (5.5 * 16, 14 * 16, 80 * 16)
