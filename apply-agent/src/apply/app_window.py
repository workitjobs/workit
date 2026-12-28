"""WorkIt Auto Apply's window (KAN-723, W5 of docs/desktop_application_auto_apply.md; D11, D12): one native window
(pywebview: WKWebView on a Mac) and no port.

The app's window shows the student page (KAN-867: window/, built into STUDENT_PAGE); a window that can start no run
shows the Apply window's own page (apply.dashboard's). `apply app` gives its window a start in a Developer checkout too
(apply.student.app), so `apply app --max-plan` shows the student page. Either is served by no server:
Dashboard(serve=False) listens on nothing, and SHIM, put in the page before its scripts, sends the page's requests to `Bridge`, pywebview's
JavaScript bridge (js_api), which answers each one in this process through the same routes, checks and token as
the server (Dashboard.respond). The tiles' frames come from Bridge.frames as the server's /frames stream would; a
link to a file a tile lists opens in the system's own app.

Signed out, the window first shows the student page's connect screen (sign_in_page, KAN-934), which says that
connecting agrees to the terms and shows them in place (Terms and Privacy, from Bridge.legal: Settings has the same).
Connect in Browser opens WorkIt's /app-sign-in page in the default browser with this sign-in's PKCE challenge
(workit.pkce), and Create one opens /signup with that page as its `next` (workit.sign_up_page). The page's Connect
opens its workit-auto-apply:// link, which the window takes and trades by itself: the built app claims the link (W8),
and a checkout's window has a helper app claim it for it (apply.sign_in_link). Where there is no helper, the code is
pasted in the box the screen shows instead (Bridge.takes_link); only WorkIt's admins' page shows a code.
Then Bridge.trade signs in (WorkIt.trade). Next comes first run (first_run_page) while any first-run step is left (apply.first_run:
Chrome, Screen Recording, the seed), then the Apply window.

A run (W5 step 4): with no run going, the student page shows Find jobs, the website's Jobs page to pick jobs from
(Bridge.matches, KAN-882; during a run its picks join the run, as links sent in do), and a step away the student's Auto Apply queue on WorkIt (Bridge.queue), a box to paste
one posting's link and Start (Bridge.start), and says when today's model use nears the
Usage cap (Bridge.usage). Start hands the links to `start` (apply.student.Runs), which rehearses them in the Workers
and shows the run's own board, till every form it held is closed; then the window shows the idle board again. The
page reads its board's state through the routes (/state) either way. A run that can't start (no engine, W7; a Worker
profile in use) says why in one line (Bridge.status).

The app's pages load no web font: Google Fonts would be a request the privacy page doesn't name (FONTS). The
student page carries its own Inter.

Settings (W5 step 5) is a page of the student page, like its others (window/src/settings.tsx; until 2026-11-29 it was a
page of its own, which replaced the window's). It has Report a problem (D26, apply.report): the form's answers make a
report (review_report), the window shows what it holds, and Send Report sends that same report (send_report). An
Application's card sends its Application's id with the same call, for its record and log; its Send Report sends that
id too, so a report another form reviewed since is never the one that goes.

Links sent in (`uv run apply app <link>...`): an agent or a script hands the running window links with no
port and no clicks. `send_links` writes them as one file in INBOX; the window takes them each INBOX_EVERY
(Bridge._take_inbox) once it is signed in and set up. With no run going they start one, as Start does; while one
goes, each is filled beside its forms (Dashboard.into), else it waits for the next run. Either way, Apply submits a
form only once the student approves it (ADR 0006).

pywebview gives the page every public method of Bridge, and nothing whose name starts with "_". That hides a name and
never guards it: a page that posts to the jsBridge handler itself reaches `_private` names too, from any frame. So only
the app's own page loads in this web view; the website's pages load in apply.site_view's (D36).
"""

import atexit
import base64
import html
import itertools
import json
import os
import re
import signal
import sys
import threading
import time
import webbrowser
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import psutil

from apply import (
    build,
    company_site,
    first_run,
    queued_names,
    report,
    sign_in_link,
    tick_settings,
    title_bar,
    updates,
    workit,
)
from apply.accounts_tab import AccountsTab
from apply.adapters import SetupError
from apply.answers_tab import Refused
from apply.dashboard import FRAME_GAP, QUEUED_JOB, Dashboard
from apply.dashboard_page import STYLE
from apply.first_run import CHROME_DOWNLOAD, EULA, NOTICES, READY, FirstRun
from apply.home import HOME
from apply.model import Status, job_title
from apply.tracker import FileTracker, Row

TITLE = "WorkIt"  # WorkIt Auto Apply until 2026-12-21 (KAN-1126); its identifiers kept their old names
# The student page, built from window/ by Vite (`npm run build`) into one file: CI checks it matches its source.
STUDENT_PAGE = Path(__file__).with_name("student_page") / "index.html"
# WorkIt's logo, the built app's icon (scripts/build_mac.py's ICON): a checkout's window shows it in the Dock too.
ICON = Path(__file__).parents[2] / "assets" / "app-icon.png"
# How long Bridge.frames waits for a new frame before it answers none, so the page asks again.
FRAMES_WAIT = 1.0
# The Apply window's web font links, left out of the app's page: the system's fonts stand in.
FONTS = re.compile(r'<link[^>]+fonts\.googleapis\.com[^>]*>')
# Links sent to the window (send_links), one JSON file each, and how often the window looks; the window's PID note.
INBOX = HOME / "app-inbox"
INBOX_EVERY = 2.0
CLOSE_GUARD_EVERY = 1.0  # how often the quit question's count of held forms is read again (guard_close)
PID_NOTE = HOME / "app.pid"
LINK = re.compile(r"^https?://\S+$")
# The website's pages the window opens in the default browser (Bridge.open_workit), by their path.
# The website's pages the window opens in the student's browser: the account menu's Open WorkIt, Find jobs' empty bank,
# and the shared rail's rows the window has no page for, where it has no web view (SITE_VIEW, below).
WORKIT_PAGES = ("home", "resumes", "experiences", "profile")
# The window's web view shows the website's own pages beside the rail (D36, W14; apply.site_view), on a Mac only: the
# Student build's is the live website, always (workit.LIVE). A Developer checkout's is the website workit.site() names
# (APPLY_WORKIT_WEB, else the live one), or the local one SITE_VIEW names, such as http://localhost:3100; SITE_VIEW=off
# keeps the window's own copies of Jobs, Tracker and Application Info, which Windows and Linux show until their web
# view comes (F4, KAN-1103). The window signs it in as its own student (Bridge.show_site, WorkIt.web_view_link).
# **Its traffic is not pinned** (D28 pins the app's own WorkIt calls): a WKWebView trusts the Mac's certificate store,
# as Safari does. Accepted on 2026-12-22 (the user's call): its session is a website session (kind web_view), which
# the API refuses for the app's routes and the Fill engine's download, so a proxy that reads it gets what the website
# in the student's browser already gives.
SITE_VIEW = "APPLY_SITE_VIEW"
SITE_VIEW_OFF = "off"
LOCAL_HOSTS = ("localhost", "127.0.0.1")
HAND_OVER_AGAIN = 30.0  # seconds after WorkIt gave the web view no sign-in code before a rail press asks again
# The web view's place: under the bar (h-16) and right of the rail, whose width is shared-ui's RAIL_WIDTH: 5.5rem, and
# 14rem from xl (80rem), where it is a panel of rows (KAN-1133). The app's page is as wide as the window, so the
# window's width decides it as CSS does; tests/test_app_window.py reads the built page to keep the two in step.
SITE_TOP = 64
RAIL, PANEL, PANEL_FROM = 88, 224, 1280


def site_left(width: float) -> float:
    """The rail's width in a window `width` wide: where the website's page starts."""
    return PANEL if width >= PANEL_FROM else RAIL


def _light(style: str) -> str:
    """The Apply window's style without its dark scheme: the student page is light only, so the app's own pages
    (sign-in, first run) stay light too, and the window never turns dark between them."""
    start = style.find("@media (prefers-color-scheme: dark)")
    if start < 0:
        return style
    depth = 0
    for at in range(style.index("{", start), len(style)):
        depth += {"{": 1, "}": -1}.get(style[at], 0)
        if not depth:
            return style[:start] + _light(style[at + 1:])
    return style


APP_STYLE = _light(STYLE)

# The page's requests through the bridge (D11): fetch of a path, the /frames stream, the close beacon, a file link.
SHIM = r"""<script>
(() => {
  const ready = new Promise(done => (window.pywebview && window.pywebview.api) ? done()
                                     : addEventListener('pywebviewready', () => done(), {once: true}));
  const bytes = text => Uint8Array.from(atob(text), c => c.charCodeAt(0));
  const asked = (input, init) => ({url: typeof input === 'string' ? input : input.url,
    method: ((init && init.method) || 'GET').toUpperCase(),
    headers: Object.fromEntries(new Headers((init && init.headers) || {})),
    body: init && init.body != null ? String(init.body) : ''});
  // /frames as the server streams it: (tile, length) in two big-endian words, then the JPEG.
  const frames = () => { const seen = {}; return new Response(new ReadableStream({async pull(into) {
    await ready;
    for (const f of await window.pywebview.api.frames(seen, null, true)) {  // a developer's board: every tile live
      seen[f.tile] = f.number;
      const jpeg = bytes(f.jpeg), head = new Uint8Array(8), view = new DataView(head.buffer);
      view.setUint32(0, f.tile); view.setUint32(4, jpeg.length);
      into.enqueue(head); into.enqueue(jpeg);
    }
  }})); };
  const original = window.fetch.bind(window);
  window.fetch = async (input, init) => {
    const request = asked(input, init);
    if (!request.url.startsWith('/')) return original(input, init);
    if (request.url === '/frames') return frames();
    await ready;
    const got = await window.pywebview.api.request(request.method, request.url, request.headers, request.body);
    const none = [204, 205, 304].includes(got.status);
    return new Response(none ? null : (got.base64 ? bytes(got.body) : got.body),
                        {status: got.status, headers: {'Content-Type': got.type}});
  };
  navigator.sendBeacon = () => true;  // the window's own close ends the app (app_window.run)
  document.addEventListener('click', async event => {
    const link = event.target.closest && event.target.closest('a[href^="/"]');
    if (!link) return;
    event.preventDefault();
    await ready;
    window.pywebview.api.open(link.getAttribute('href'));
  }, true);
})();
</script>"""

# The Privacy Notice sums up /privacy's WorkIt Auto Apply section (section 3.4): change the two together. Shown before
# sign-in (the connect screen's Terms and Privacy) and in the student page's Settings, both from Bridge.legal.
PRIVACY_NOTICE = """<dl>
<div><dt>Stays on your Mac</dt><dd>The app's Chrome profiles and their job-site sign-ins. Your WorkIt sign-in and your
job-site passwords, in one encrypted file whose key is in the Keychain. An open form's record and log, until WorkIt
has what you sent or you let the form go.</dd></div>
<div><dt>WorkIt</dt><dd>What each AI call needs, your applications' stages, your Auto Apply queue, the searches and
filters you use in Find jobs, the answers you approve or edit, and each application you submit.
<details><summary>More about what WorkIt gets</summary><ul>
<li>A submitted application's questions and the answers the form sent, self-identification answers included, but never
a password or an SSN. WorkIt shows them on that application's page.</li>
<li>Your answers to the questions the app asks you, kept with your WorkIt profile. An answer for one application's
essay goes only into the AI calls that write its essays, and is not kept.</li>
<li>The short answers its AI drafts for your Answer bank, marked for your review.</li>
<li>Whether to write optional cover letters, when you change it in Settings. WorkIt's own Settings shows the same
choice.</li>
<li>One application's record and log, only when you press Send Report.</li>
<li>What WorkIt's own pages send in a browser: on a Mac, the app shows them in its window, signed in as you, and keeps
their sign-in in memory only, while it runs.</li>
</ul></details></dd></div>
<div><dt>AI: Groq and Google (Gemini)</dt><dd>The AI prompts, sent by WorkIt with WorkIt's own key. They hold the job
posting, the form's questions, your experiences, your writing samples and your answers, self-identification answers
included. Private details, such as your name, contact details and street address, are replaced with placeholders.
<p class="careful">Google's free tier may use the prompts and answers it gets to improve its products, and people at
Google may read them. Groq may log them for up to 30 days.</p></dd></div>
<div><dt>Job sites</dt><dd>Your answers, typed into each form as you would type them.</dd></div>
<div><dt>Company logos</dt><dd>Brandfetch gets the website of each company whose logo the app shows. Without a logo
there, it comes from the company's job board or Google's website icons.</dd></div>
</dl>"""

# The student page's own screens before the Apply window (KAN-934): the page draws the connect screen
# (window/src/sign-in.tsx) signed out, and first run (window/src/first-run.tsx) while a step is left, in place of the
# Apply window, when APPLY_SCREEN is set before its scripts. Neither needs a token, since neither makes a route call.
SIGN_IN_SCREEN = '<script>window.APPLY_SCREEN = "sign-in";</script>'
FIRST_RUN_SCREEN = '<script>window.APPLY_SCREEN = "first-run";</script>'
# The start of the Apply window's own token script (student_page): only the Apply window, whose rail presses ask for
# the website (Bridge.show_site), has it. Sign-in, first run and Removed have no rail, and the website never shows
# over them (Bridge._site_off).
APPLY_WINDOW = "<script>window.APPLY_TOKEN = "


# What Remove All My Data leaves when it names submits WorkIt never got: nothing but that, since nothing else remembers
# them. In Settings a click on another tab lost them.
REMOVED = """<!doctype html><meta charset="utf-8"><title>WorkIt</title>
<meta name="color-scheme" content="light"><style>{style}
  main.removed { max-width: 34rem; margin: 18vh auto; display: flex; flex-direction: column; gap: 0.9rem; }
</style>
<main class="removed"><h1>Your Data Is Removed</h1><p role="status">{said}</p></main>""".replace("{style}", APP_STYLE)

# The page's charset meta, as the developer page (`<meta charset="utf-8">`) and Vite (`<meta charset="utf-8" />`)
# write it: what goes before the page's scripts is put right after it.
CHARSET = re.compile(r'<meta charset="?utf-8"?\s*/?>', re.IGNORECASE)


def _before_scripts(html: str, inserted: str) -> str:
    """`html` with `inserted` right after its charset meta, before any script; at the very start with none."""
    head = CHARSET.search(html)
    return html[:head.end()] + inserted + html[head.end():] if head else inserted + html


def page(dashboard: Dashboard) -> str:
    """The Apply window's page with SHIM before its scripts and no web font: a Developer checkout's window."""
    return _before_scripts(FONTS.sub("", dashboard.page()), SHIM)


def student_page(dashboard: Dashboard) -> str:
    """The student page (KAN-867: window/, built into STUDENT_PAGE) for `dashboard`'s board, with SHIM and the
    window's token before its scripts: the page reads the token as window.APPLY_TOKEN and sends it with each edit,
    and an Application's Report a problem lists window.REPORT_CATEGORIES (apply.report's, as Settings does)."""
    token = (f"{APPLY_WINDOW}{json.dumps(dashboard.token)};"
             f" window.REPORT_CATEGORIES = {json.dumps(report.CATEGORIES)};</script>")
    return _before_scripts(STUDENT_PAGE.read_text(encoding="utf-8"), SHIM + token)


def first_run_page() -> str:
    """The student page drawing first run (KAN-934): Chrome, Screen Recording and the Chrome extension, one at a
    time, from Bridge.first_run's state and its buttons' methods. The window shows it signed in while a step is left."""
    return _before_scripts(STUDENT_PAGE.read_text(encoding="utf-8"), SHIM + FIRST_RUN_SCREEN)


def sign_in_page() -> str:
    """The student page drawing its connect screen (KAN-934): Connect in Browser and Create one (Bridge.sign_in,
    Bridge.sign_up), the wait for the browser's link (Bridge.take_link), the pasted code (Bridge.trade), and Terms and
    Privacy (Bridge.legal, Bridge.open_legal). The window shows it signed out."""
    return _before_scripts(STUDENT_PAGE.read_text(encoding="utf-8"), SHIM + SIGN_IN_SCREEN)


class Bridge:
    """What the window's page may call (pywebview's js_api): the Apply window's routes, its frames and files, and
    the sign-in. `open_link` opens a URL in the default browser, or a file in the system's own app."""

    def __init__(self, dashboard: Dashboard, client: workit.WorkIt | None = None,
                 open_link: Callable[[str], object] = webbrowser.open, first_run: FirstRun | None = None,
                 start: Callable[[list[str], Callable[[Dashboard], None], dict[str, str]], None] | None = None,
                 remove: Callable[[Callable[[], None]], str] = first_run.remove_all_data, link=sign_in_link,
                 forward: Callable[[], object] = lambda: bring_forward(), name: Callable[[str], dict] | None = None,
                 accounts: AccountsTab | None = None):
        """`start(links, show, jobs)`, when given, runs `links` and calls `show(board)` with the run's own Apply window
        (apply.student.Runs.run), `jobs` naming the WorkIt job of each link from the queue (`Posting.job_id`, which
        the Answer bank's drafts send); the window then shows the student page. `name(link)` names a link that waits to
        start and no queue named (default apply.queued_names's, with plain reads). `accounts` is Auto Apply's Job-Site
        Accounts tab (KAN-1005): None shows none."""
        self._dashboard = self._idle = dashboard
        self._client = client or workit.WorkIt()
        self._open_link = open_link
        self._first = first_run or FirstRun()
        self._start = start
        self._remove = remove
        self._link = link  # the sign-in page's link, handed to this window (apply.sign_in_link: ready, clear, take)
        self._forward = forward  # the window brought in front of the browser
        self._name = name or queued_names.namer(self._client)
        self._running = threading.Event()  # a run is going
        self._said = ""  # why the last run couldn't start or stopped
        self._queued: dict[str, dict] = {}  # each queued job (QUEUED_JOB) by its link, for a run's window (KAN-871)
        self._jobs: dict[str, str] = {}  # each queued job's WorkIt id by its link (Posting.job_id), for the run
        self._find_kept: dict = {}  # Find jobs' filters, picks and hidden jobs, over a load of the window's page
        self._find_lists: dict[str, dict] = {}  # Find jobs' lists by their key, oldest first, over the same (keep_list)
        self._turned_off: list[re.Pattern] = []  # the links of the job systems WorkIt turned off (Find jobs)
        self._renamed: dict[str, dict] = {}  # what `name` gave each applied job whose title is a page's chrome
        self._verifier: str | None = None  # this sign-in's PKCE verifier, till its code is traded
        self._takes_link = True  # the last sign-in's link can reach this window (takes_link)
        self._report: dict | None = None  # the report the window showed, till Send Report sends it
        self._window = None  # the pywebview window, once run() made it
        self._on_sign_in = False  # the window's own page is the sign-in screen (_load)
        # The window's own page is no Apply window (sign-in, first run, Removed), so no rail press shows the website:
        # only the sign-in screen was marked, and a press that went out just before the Removed screen loaded drew
        # the website over it, signed in (2026-12-24, the review's fifth round).
        self._site_off = False
        self._ended_lock = threading.Lock()  # one move to the sign-in screen for a sign-in that ended (account)
        self._site = None  # the website's web view (site_view.SiteView), when run() made one (SITE_VIEW)
        self._site_in = False  # it is in the window: attached at the first show_site
        # The web view holds a website session of the student's: its hand-over loaded (WorkIt.web_view_link), and no
        # sign-out since, the website's or the window's own. False: the next show_site signs it in first.
        self._site_signed = False
        self._site_lock = threading.Lock()  # one rail press at a time: two at once attached two web views
        self._site_failed = 0.0  # when WorkIt last gave the web view no code (time.monotonic): asked again HAND_OVER_AGAIN later
        self._waiting: list[str] = []  # links that wait for the next run: one list, which the board holds too (later)
        self._todo_scanning = threading.Lock()  # held while a to-do scan reads mail: one at a time
        self._todo_scan: dict | None = None  # what the last to-do scan did (todo_scan.Scan.shown), and when
        self._accounts = accounts  # the Job-Site Accounts tab: each Employer account Apply made, and its password

    def request(self, method: str, path: str, headers: dict | None = None, body: str = "") -> dict:
        """One of the page's requests, answered as the Apply window's server answers it."""
        status, kind, data = self._dashboard.respond(method, path, {str(k): str(v) for k, v in (headers or {}).items()},
                                                     (body or "").encode())
        text = kind.startswith(("application/json", "text/"))
        return {"status": status, "type": kind, "base64": not text,
                "body": data.decode() if text else base64.b64encode(data).decode()}

    def frames(self, seen: dict | None = None, tile: int | None = None, live: bool = False) -> list[dict]:
        """Each tile's frame newer than the number `seen` has for it, or only `tile`'s, waiting up to FRAMES_WAIT for
        one. A tile asked for alone is watched, so a plain Worker sends it at the full rate; `live` (the developer's
        board, whose tiles are all live views) watches every tile, as its /frames does over the port."""
        watched = range(self._dashboard._workers) if live else () if tile is None else [tile]
        numbers = {int(tile): int(number) for tile, number in (seen or {}).items()}
        deadline = time.monotonic() + FRAMES_WAIT
        while not (found := [f for f in self._dashboard.new_frames(numbers, watched) if tile is None or f[0] == tile]) \
                and time.monotonic() < deadline:
            time.sleep(FRAME_GAP)
        return [{"tile": k, "number": number, "jpeg": base64.b64encode(frame).decode()}
                for k, number, frame in found]

    def open(self, path: str) -> bool:
        """A link of the page's to a file a tile or History lists: opened in the system's own app. Any other path
        opens nothing."""
        listed = self._dashboard.listed(str(path))
        if listed:
            self._open_link(listed.as_uri())
        return listed is not None

    def open_posting(self, url: str) -> bool:
        """A job's posting, in the student's own browser, for "Apply on the company's site": only a web link a tile or
        item of this run lists as its posting. Any other link opens nothing."""
        state = self._dashboard.state()
        listed = {str(s.get("posting_url") or "") for s in [*state.get("tiles", []), *state.get("items", [])]}
        if str(url) not in listed or urlsplit(str(url)).scheme not in ("http", "https"):
            return False
        self._open_link(str(url))
        return True

    def signed_in(self) -> bool:
        return self._client.logged_in()

    def sign_in(self) -> str:
        """WorkIt's sign-in page in the default browser, for a new sign-in: its URL."""
        return self._begin(workit.sign_in_page)

    def sign_up(self) -> str:
        """WorkIt's Create Account page in the default browser, for a new sign-in (KAN-934): its URL. It goes back
        to the sign-in page with this sign-in's challenge once the account signs in, so an account that already
        exists comes back as Sign In's does. A new one goes to onboarding first; the student then presses Connect in
        Browser again, which starts a new sign-in."""
        return self._begin(workit.sign_up_page)

    def takes_link(self) -> bool:
        """Whether the browser's workit-auto-apply:// link can reach this window (KAN-934): the helper registered,
        or the built app's own claim. Where it can't (not a Mac, a data folder in a temp folder), the connect screen
        asks for the pasted code at once; where it can, it never shows the code box, since only WorkIt's admins are
        ever shown a code."""
        return self._takes_link

    def _begin(self, page: Callable[..., str]) -> str:
        self._takes_link = self._link.ready()  # before the page opens: its link must find the helper registered
        self._link.clear()
        self._verifier, challenge = workit.pkce()
        # Where no link can reach this window, the sign-in page shows the code to paste (KAN-934).
        url = page(self._client.site, challenge, True) if page is workit.sign_in_page and not self._takes_link \
            else page(self._client.site, challenge)
        self._open_link(url)
        return url

    def trade(self, code: str) -> dict:
        """The code WorkIt's page gave, for a session; then the window shows the Apply window. {email}, or {error}
        with what to do."""
        if self._verifier is None:
            return {"error": "Press Connect in Browser first."}
        try:
            account = self._client.trade(str(code), self._verifier)
        except workit.SignInOver:
            self._verifier = None  # spent: a new sign-in makes a new one
            return {"error": "That code didn't work. Press Connect in Browser again."}
        except workit.WorkItError as error:
            # The code is spent at its first trade, right or not, so a new try needs a new sign-in. The student
            # reads plain words; the host and status ("api.workitjobs.ai: 500") go to the log (KAN-934).
            print(f"WorkIt: the sign-in's trade failed: {error}", file=sys.stderr)
            self._verifier = None
            return {"error": "WorkIt couldn't finish connecting. Press Connect in Browser to try again."}
        self._verifier = None
        self._find_kept, self._find_lists = {}, {}  # another student's, maybe
        self._forget_site()  # and the web view's session too
        if self._window is not None:
            self._load(self._html())
        return {"email": account.email}

    def take_link(self) -> dict:
        """The sign-in page's link, if the helper was handed it, traded as a pasted code is: {email} or {error};
        {} while there is none (the page asks again each second). The window then comes in front of the browser the
        student pressed Open the WorkIt App in, signed in or saying why not."""
        if self._verifier is None:
            return {}
        link = self._link.take()
        if not link:
            return {}
        got = self.trade(link)
        self._forward()
        return got

    # First run (apply.first_run): each answers the steps' state, which first_run_page shows.

    def first_run(self) -> dict:
        return self._first.state()

    def get_chrome(self) -> dict:
        self._open_link(CHROME_DOWNLOAD)
        return self._first.state()

    def allow_screen(self) -> dict:
        self._first.allow_screen()
        return self._first.state()

    def skip_screen(self) -> dict:
        self._first.skip_screen()
        return self._first.state()

    def start_seed(self) -> dict:
        self._first.start_seed()
        return self._first.state()

    def seed_again(self) -> dict:
        self._first.seed_again()
        return self._first.state()

    def go_on(self) -> dict:
        """First run done: the Apply window."""
        state = self._first.state()
        if state["step"] == READY and self._window is not None:
            self._load(self._page())
        return state

    # A run (W5 step 4).

    def queue(self) -> list[dict] | dict:
        """The student's queued, open jobs on WorkIt, oldest first, as {url, company, title, logo_url, company_domain}
        (the logo sources the website draws each job with); or {error}."""
        try:
            rows = self._applications("queued")
        except workit.WorkItError as error:
            return {"error": f"The app couldn't read your queue ({error}). Paste a link instead."}
        rows = [row for row in reversed(rows) if row.get("open")]
        queued = company_site.fill([_job(row["job"]) for row in rows])
        self._queued |= {job["url"]: {key: job[key] for key in QUEUED_JOB} for job in queued}
        # Only a queued job has the application on WorkIt that an Answer bank draft may name (W11); a match has none.
        self._jobs |= {job["url"]: str(row["job"]["id"]) for job, row in zip(queued, rows, strict=True)}
        return queued

    def up_next(self) -> list[dict] | dict:
        """Auto Apply's Queue tab, as the website's Up Next reads it (`getRunApplications`): every job in the
        student's queue on WorkIt, oldest first, as queue() names one, with its WorkIt `id`, its `match` (the Jobs
        page's score; None when it can't be scored), when it was queued (`added_at`), whether its posting is still
        `open`, and the name of the sent resume the student picked for it (`resume`, else None: the run picks). A
        closed posting's job stays in, for the website's Posting Closed group. Or {error}."""
        try:
            rows = self._client.call(
                "GET", f"/applicants/{self._client.applicant_id()}/applications?stage=queued&scored=true",
                timeout=MATCHES_WAIT)  # scoring takes WorkIt a while, as for Find jobs
        except workit.WorkItError as error:
            return {"error": f"The app couldn't read your queue ({error}). Paste a link instead."}
        rows = list(reversed(rows))
        jobs = company_site.fill([_job(row["job"]) for row in rows])
        for job, row in zip(jobs, rows, strict=True):  # as queue() keeps them, for Start and Answer bank drafts
            if row.get("open"):
                self._queued[job["url"]] = {key: job[key] for key in QUEUED_JOB}
                self._jobs[job["url"]] = str(row["job"]["id"])
        # Each job with what the Jobs page's card shows of it (MATCH_FACTS, its page), so the Queue's card draws the same
        # details (the user's call, 2026-12-03): the list's job is the Jobs page's listing.
        return [job | {key: row["job"].get(key) for key in MATCH_FACTS}
                | {"id": str(row["job"]["id"]), "match": row.get("match"), "added_at": row.get("added_at"),
                   "open": bool(row.get("open")), "resume": (row.get("sent_resume") or {}).get("name"),
                   "page": f"{self._client.site.web}/jobs/{row['job']['id']}"}
                for job, row in zip(jobs, rows, strict=True)]

    def dequeue(self, job_id: str, queued: bool = False) -> dict:
        """The Queue tab's Remove From Queue: the job leaves the student's queue on WorkIt (DELETE
        .../applications/{id}, as the website's `dequeueJob`). With `queued`, its Undo: the job joins the queue's end
        again (POST .../applications, `queueJob`). {} once done, a job already gone counting as done, or {error} in
        plain words."""
        if not re.fullmatch(r"[\w-]{1,64}", str(job_id)):
            return {"error": "That job can't be changed."}
        base = f"/applicants/{self._client.applicant_id()}/applications"
        try:
            if queued:
                self._client.call("POST", base, {"job_id": str(job_id)})
            else:
                self._client.call("DELETE", f"{base}/{job_id}")
        except workit.WorkItError as error:
            if not queued and error.status == 404:
                return {}
            return {"error": "WorkIt couldn't put that job back in your queue. Try again in a moment." if queued else
                    "WorkIt couldn't take that job out of your queue. Try again in a moment."}
        return {}

    def notifications(self) -> dict:
        """The top bar's bell, as the website's reads it (GET .../notifications?limit=20): WorkIt's answer as it
        comes, {notifications, unread_count}, which the page turns into rows with the shared `notificationItems`; or
        {error}, which the bell shows as its empty state, as the website's does."""
        try:
            return self._client.call("GET", f"/applicants/{self._client.applicant_id()}/notifications?limit=20")
        except workit.WorkItError as error:
            return {"error": str(error)}

    def read_notifications(self, ids: list | None = None) -> dict:
        """The bell's rows read: those `ids` (a row opened, its repeats with it), or every one (Mark All Read), as
        the website's `markNotificationsRead`. {} or {error}."""
        if ids is not None and (not isinstance(ids, list) or not ids or len(ids) > 100
                                or not all(re.fullmatch(r"[\w-]{1,64}", str(i)) for i in ids)):
            return {"error": "Those notifications can't be marked read."}
        try:
            self._client.call("POST", f"/applicants/{self._client.applicant_id()}/notifications/read",
                              {"ids": [str(i) for i in ids]} if ids else None)
        except workit.WorkItError as error:
            return {"error": str(error)}
        return {}

    def applied(self) -> list[dict] | dict:
        """What the student applied to, on WorkIt (their Tracker's Applied, from any run or by hand), newest first,
        each as queue() names a job, with its `applied_at`; or {error}. The student page's Applied lists these
        after this run's."""
        try:
            rows = self._applications("applied")
        except workit.WorkItError as error:
            return {"error": f"The app couldn't read what you applied to ({error})."}
        # A job WorkIt no longer lists keeps no logo source there: its board names the company's (KAN-871).
        return company_site.fill([self._named_again(_job(row["job"])) | {"applied_at": row.get("applied_at")}
                                  for row in rows])

    def _named_again(self, job: dict) -> dict:
        """A job whose WorkIt title is a page's chrome (model.job_title), as Apply wrote it before it checked:
        "Log in or create account | Amazon.jobs" for an Amazon posting behind a sign-in wall. It takes the title it
        was queued with, else the one its listing or job system names (`name`, read once a link), else none."""
        if job["title"] and not job_title(job["title"]):
            url = job["url"]
            if url not in self._queued and url not in self._renamed:
                self._renamed[url] = self._name(url)
            job["title"] = job_title((self._queued.get(url) or self._renamed.get(url) or {}).get("title") or "")
        return job

    def matches(self, filters: dict | None = None, sort: str = "match", offset: int = 0, size: int = 0) -> dict:
        """Find jobs: one page of the website's Jobs page, the `size` jobs (MATCHES) past the first `offset`, under its own
        filters (MATCH_FILTERS) and in its order: the student's best first ("match"), else the newest first. As {jobs,
        more, empty_bank}, each job as queue() names one, with what its card shows (MATCH_FACTS) and its page on
        WorkIt; or {error}. With nothing to score against (an empty experience bank, a company account), `empty_bank`
        is true and the jobs are the newest first, as the website's are. Scoring takes WorkIt a while, so this waits up
        to MATCHES_WAIT."""
        offset, size = max(0, int(offset)), min(int(size) or MATCHES, 2 * MATCHES)
        # One past the page, so `more` needs no count.
        query = urlencode([*_feed_query(filters), ("limit", size + 1), ("offset", offset)])
        rows = None
        try:
            if sort == "match":
                try:
                    rows = self._client.call("GET", f"/jobs/recommended/{self._client.applicant_id()}?{query}",
                                             timeout=MATCHES_WAIT)
                except workit.WorkItError as error:
                    if error.status not in (403, 404):  # jobs.EmptyBank's 404, a company account's 403
                        raise
            empty_bank = sort == "match" and rows is None
            if rows is None:
                rows = self._client.call("GET", f"/jobs?{query}", timeout=MATCHES_WAIT)
        except (workit.NotLoggedIn, workit.LoginExpired):
            return {"error": "Your WorkIt sign-in ended, so we couldn't find jobs for you. Sign out, then sign in again."}
        except workit.WorkItError as error:
            print(f"Find jobs: {error}", file=sys.stderr)  # its route and status are for the log, not the student
            return {"error": "WorkIt didn't answer, so we couldn't find jobs for you. Try again in a minute."}
        if offset == 0:
            self._read_turned_off()
        jobs = [_job(row) | {key: row.get(key) for key in MATCH_FACTS}
                | {"page": f"{self._client.site.web}/jobs/{row['id']}"} for row in rows[:size]]
        sent = _sent_waiting()
        for job in jobs:
            job["auto_apply"] = bool(job["auto_apply"]) and not any(off.match(job["url"]) for off in self._turned_off)
            job["applied"] = workit.job_key(job["url"]) in sent
        company_site.fill(jobs)
        # A run started from these shows each job's logo, as one from the queue does.
        self._queued |= {job["url"]: {key: job[key] for key in QUEUED_JOB} for job in jobs}
        return {"jobs": jobs, "more": len(rows) > size, "empty_bank": empty_bank}

    def find_kept(self) -> dict:
        """What Find jobs last kept (keep_find), and its lists as [key, list] pairs, oldest first (`lists`, keep_list),
        for the page the window loads as a run starts or ends; {} when nothing. A list was read before, maybe before the
        run that just ended applied to some of its jobs: one whose applied write still waits for WorkIt is `applied`, as
        matches() marks it (WorkIt's stages, which the page reads, tell the rest)."""
        if not self._find_lists:
            return self._find_kept
        sent = _sent_waiting()
        return self._find_kept | {"lists": [
            [key, kept | {"jobs": [job | {"applied": bool(job.get("applied")) or workit.job_key(job["url"]) in sent}
                                   for job in kept["jobs"]]}]
            for key, kept in self._find_lists.items()]}

    def keep_find(self, kept: dict) -> dict:
        """Find jobs' filters, order, picks and hidden jobs, held in memory while the app is open."""
        self._find_kept = dict(kept)
        return {}

    def keep_list(self, key: str, shown: dict | None) -> dict:
        """One of Find jobs' lists, its first page (find-view.ts's keptLists), by its key (listKey), held in memory while
        the app is open, so the page the window loads as a run starts or ends shows it with no read. The FIND_LISTS
        newest are kept, the oldest going first; None takes the list out. The page ages each one itself (FRESH_FOR)."""
        self._find_lists.pop(key, None)
        if shown is not None:
            self._find_lists[key] = shown
        while len(self._find_lists) > FIND_LISTS:
            del self._find_lists[next(iter(self._find_lists))]
        return {}

    def _read_turned_off(self) -> None:
        """The links of the job systems WorkIt turned off (KAN-467): Find jobs offers none of their jobs to Auto Apply,
        as the queue takes none. Read with each list's first page; one that can't be read keeps the last."""
        try:
            off = self._client.call("GET", "/extension/config")["disabled_job_systems"]
            self._turned_off = [re.compile(system["link_pattern"], re.IGNORECASE) for system in off]
        except (workit.WorkItError, KeyError, re.error):
            pass

    def stages(self) -> dict:
        """Each of the student's applications on WorkIt, as its stage by its job's id, for Find jobs' cards: which are
        in the queue, need them or were skipped, and which left the Jobs page. Or {error}."""
        try:
            rows = self._client.call("GET", f"/applicants/{self._client.applicant_id()}/applications")
        except workit.WorkItError as error:
            return {"error": str(error)}
        # As queue() keeps them, so a queued job started from Find jobs names its WorkIt job too.
        self._jobs |= {_job(row["job"])["url"]: str(row["job"]["id"]) for row in rows
                       if row["stage"] == workit.Stage.QUEUED and row.get("open")}
        return {str(row["job"]["id"]): row["stage"] for row in rows}

    def save_job(self, job_id: str, saved: bool = True) -> dict:
        """Save one job on WorkIt, or take it out of saved, as the website's Jobs page's bookmark does
        (POST or DELETE /jobs/{id}/saved): {stage} or {} once done, or {error} in plain words."""
        if not re.fullmatch(r"[\w-]{1,64}", str(job_id)):
            return {"error": "That job can't be saved."}
        try:
            got = self._client.call("POST" if saved else "DELETE", f"/jobs/{job_id}/saved")
        except workit.WorkItError:
            return {"error": "WorkIt couldn't save that job. Try again in a moment." if saved else
                    "WorkIt couldn't take that job out of saved. Try again in a moment."}
        return {"stage": got.get("stage")} if saved and isinstance(got, dict) else {}

    def job(self, job_id: str) -> dict:
        """One job's page, for Find jobs' Split View, as the website's job page reads it: its description and minimum
        years (GET /jobs/{id}, JOB_DETAIL), what it asks for (/requirements) and WorkIt's notes on its company
        (/company). Requirements and notes are empty when WorkIt has none, and the page draws without them, as the
        website's does. {error} in plain words when the job itself can't be read: its route and status go to the log."""
        if not re.fullmatch(r"[\w-]{1,64}", str(job_id)):
            return {"error": "That job can't be opened here."}
        at = f"/jobs/{job_id}"
        try:
            job = self._client.call("GET", at)
        except (workit.NotLoggedIn, workit.LoginExpired):
            return {"error": "Your WorkIt sign-in ended, so this job couldn't open. Sign out, then sign in again."}
        except workit.WorkItError as error:
            print(f"Find jobs' job page: {error}", file=sys.stderr)
            return {"error": "This job isn't open any more." if error.status == 404 else
                    "WorkIt didn't answer, so this job couldn't open. Try again in a moment."}
        detail = {key: job.get(key) for key in JOB_DETAIL} if isinstance(job, dict) else dict.fromkeys(JOB_DETAIL)
        for part, kind, empty in (("requirements", list, []), ("company", dict, None)):
            try:
                got = self._client.call("GET", f"{at}/{part}")
            except workit.WorkItError:
                got = empty
            detail[part] = got if isinstance(got, kind) else empty
        return detail

    def saved_filters(self) -> dict:
        """The student's default saved filter on WorkIt (KAN-1104), which Find jobs opens with as the website's Jobs
        page does; or {error}."""
        try:
            return self._client.call("GET", f"/applicants/{self._client.applicant_id()}/preferences")
        except workit.WorkItError as error:
            return {"error": str(error)}

    def filter_options(self) -> dict:
        """What Find jobs' Location, Role and Start Date filters offer, as the website's do: {locations, roles,
        start_terms}; or {error}."""
        try:
            facets = self._client.call("GET", "/jobs/facets")
            return {"locations": self._client.call("GET", "/jobs/locations"), "roles": facets["role"],
                    "start_terms": facets["start_term"]}
        except workit.WorkItError as error:
            return {"error": str(error)}

    def count_matches(self, filters: dict | None = None) -> dict:
        """How many jobs these filters keep, for All Filters' button: {jobs}, or {error}."""
        try:
            return self._client.call("GET", f"/jobs/count?{urlencode(_feed_query(filters))}")
        except workit.WorkItError as error:
            return {"error": str(error)}

    def _applications(self, stage: str) -> list[dict]:
        return self._client.call("GET", f"/applicants/{self._client.applicant_id()}/applications?stage={stage}")

    def usage(self) -> dict:
        """Today's model use: {used, cap, resets_at}, or {error}."""
        try:
            return self._client.call("GET", "/apply-app/usage")
        except workit.WorkItError as error:
            return {"error": str(error)}

    def status(self) -> dict:
        return {"running": self._running.is_set(), "said": self._said}

    def start(self, links: list | None = None) -> dict:
        """Start a run of `links` (Start), one at a time: {started} or {error}. While a run goes (Find jobs beside it,
        as a run of `apply app <link>` keeps going for hours), they join it as links sent in do (_join): {added, later},
        how many joined it and how many wait for it to end."""
        links = [str(link).strip() for link in links or [] if str(link).strip()]
        if self._start is None:
            return {"error": "This window can't start a run."}
        if not links:
            return {"error": "Tick a job in your queue, or paste a job posting's link."}
        if self._accounts is not None and (why := self._accounts.unready()):  # no general job-site password yet
            return {"error": why}
        if self._running.is_set():
            self._unpick(links)
            later = self._join(links)
            return {"added": len(links) - later, "later": later}
        self._running.set()
        self._said = ""
        # Until the run has a board of its own, the window without one says which jobs are on their way (the Apply tab).
        self._idle.logos(self._queued)
        self._idle.run(starting=links)
        threading.Thread(target=self._run, args=(links,), daemon=True).start()
        return {"started": len(links)}

    def _take_inbox(self, inbox: Path = INBOX) -> None:
        """Links sent in (send_links): a run of them when none goes, once signed in and set up; while one goes,
        each into its Workers beside its forms (Dashboard.into), else it waits for the next run."""
        if self._start is None or not (self._waiting or any(inbox.glob("*.json"))):
            return
        if not self.signed_in() or self._first.step() != READY:
            return  # they stay in the inbox till the student is signed in and set up
        waiting = {workit.job_key(link) for link in self._waiting}
        links = [link for link in take_links(inbox) if workit.job_key(link) not in waiting]
        if self._running.is_set():
            self._join(links)
            return
        links = self._waiting + links
        self._waiting.clear()
        if links and "error" in (got := self.start(links)):  # no general job-site password yet: the window says so
            self._waiting.extend(links)  # (round 13 of KAN-1005's review), and they start on the tick after it is set
            self._said = f"{got['error']} The jobs sent in start once it is set."

    def _join(self, links: list[str]) -> int:
        """`links` into the run going, each into its Workers beside its forms (Dashboard.into); one the run won't
        take waits for the next run, once, shown in the window with its Remove (Dashboard.later). How many wait."""
        later = 0
        for link in links:
            try:
                self._dashboard.into(link)
            except Refused:  # this run takes no new links (a CDP Worker), or it is ending
                later += 1
                if workit.job_key(link) not in map(workit.job_key, self._waiting):
                    self._waiting.append(link)
        if later:
            self._dashboard.later(self._waiting)
        return later

    def show_board(self, board: Dashboard) -> None:
        """The window shows `board`: a run's own Apply window, or the queue again. It draws each queued job's logo,
        and names each other link as it waits to start (a link sent in or pasted)."""
        board.logos(self._queued)
        board.names_by(self._name)
        board.later(self._waiting)
        self._dashboard = board
        if self._window is not None:
            self._load(self._page())

    def _unpick(self, links: list[str]) -> None:
        """These are a run's now: no page shows them picked in Find jobs still."""
        self._find_kept = self._find_kept | {"picked": [job for job in self._find_kept.get("picked") or [] if job.get("url") not in links]}

    def _run(self, links: list[str]) -> None:
        def show(board: Dashboard) -> None:
            self._unpick(links)  # only once the run has a board: a run that can't start leaves them picked
            self.show_board(board)

        try:
            self._start(links, show, {link: self._jobs[link] for link in links if link in self._jobs})
        except SetupError as error:  # no engine (W7), a Worker profile in use, no Chrome: one sentence
            self._said = str(error)
        except Exception as error:
            self._said = f"The run stopped: {type(error).__name__}: {error}"
        finally:
            self._idle.run(starting=[])
            self._running.clear()
            self.show_board(self._idle)

    def drag_window(self, double: bool = False) -> None:
        """A press on an empty part of the window's bar (apply.title_bar)."""
        title_bar.drag(self._window, bool(double))

    def account(self) -> dict:
        """Who is signed in, for the top bar's profile menu: {name, email}; or {error}. A sign-in that WorkIt refuses
        for good (its refresh token gone, or no login at all) shows the sign-in screen, as the website's lost session
        shows its sign-in: the menu said "Signed In" over pages that never signed in (2026-12-22, the user's report).
        Not while a run is going: its forms stay, and its own calls say that the sign-in ended."""
        try:
            who = self._client.account()
        except (workit.NotLoggedIn, workit.LoginExpired):
            with self._ended_lock:  # the bar and the menu each ask as the page opens: one load
                if self._window is not None and not self._running.is_set() and not self._on_sign_in:
                    self._forget_site()
                    self._load(sign_in_page())
            return {"error": "Your WorkIt sign-in ended. Sign in again."}
        except workit.WorkItError as error:
            return {"error": f"The app couldn't read your account ({error})."}
        return {"name": who.full_name, "email": who.email}

    def photo(self) -> str | None:
        """Their photo as a data: URI, or None: the window loads none itself, since only WorkIt's own calls are pinned
        (D28). A call of its own, so a slow one never holds back the name."""
        photo = self._client.photo()
        return f"data:image/webp;base64,{base64.b64encode(photo).decode()}" if photo else None

    # Settings (W5 step 5).

    def settings_state(self) -> dict:
        """What the student page's Settings shows: the Worker count, each tick setting (`tick`, a category on or off,
        and `categories`, its words), what no switch changes (`facts`, `never`), Auto-submit's switch, and its wait in
        minutes (`auto_submit_wait`, one of `waits`). With
        `apply app --max-plan` in a Developer checkout, `claude` too: the Best model's switch, which login `claude -p`
        uses, and why the Best model last paused."""
        chosen = first_run.tick_choices()
        state = {"workers": first_run.chosen_workers() or 0, "automatic": first_run.automatic_workers(),
                 "tick": chosen["tick"], "auto_submit": chosen["auto_submit"],
                 # A developer's own wait (policies.yaml) is listed too, so the list shows it.
                 "auto_submit_wait": chosen["auto_submit_wait"],
                 "waits": sorted({*tick_settings.WAITS, chosen["auto_submit_wait"]}),
                 "categories": [{"name": name, "label": label, "example": example}
                                for name, label, example in tick_settings.CATEGORIES],
                 "facts": tick_settings.FACTS, "never": tick_settings.NEVER, "off": tick_settings.OFF,
                 "uninstall": _can_uninstall()}
        from apply import student

        if not build.STUDENT and os.environ.get(student.MAX_PLAN):
            from apply import claude_cli

            state["claude"] = {"best": first_run.best_model(), "login": claude_cli.login(), "dropped": claude_cli.dropped}
        return state

    def set_best_model(self, on: bool) -> dict:
        return {"best": first_run.set_best_model(on)}

    def set_workers(self, count: int) -> dict:
        """0 is Settings' Automatic: the count from the computer's memory."""
        return {"workers": first_run.set_workers(int(count) or None)}

    def set_tick(self, name: str, on: bool) -> dict:
        try:
            return {"tick": first_run.set_tick(name, on)}
        except ValueError as error:
            return {"error": str(error)}

    def set_auto_submit(self, on: bool) -> dict:
        """Auto-submit on or off. Off ends every countdown at once (Dashboard.cancel_every_auto); a run going reads the
        switch again before each press too (rehearsal._Auto)."""
        try:
            kept = first_run.set_auto_submit(on)
        except ValueError as error:
            return {"error": str(error)}
        if not kept:
            self._dashboard.cancel_every_auto()
        return {"auto_submit": kept}

    def set_auto_submit_wait(self, minutes: int) -> dict:
        try:
            return {"auto_submit_wait": first_run.set_auto_submit_wait(int(minutes))}
        except (TypeError, ValueError) as error:
            return {"error": str(error)}

    def cover_letters(self) -> dict:
        """Settings' Write optional cover letters (KAN-1075): the student's choice, kept on WorkIt, not in app.json, so
        the website's Settings shows the same one (GET .../profile's `optional_cover_letters`). A Start reads it as
        the Fill engine's cover_letter policy (GET /apply-app/profile). A call of its own, so a slow WorkIt never holds
        back the rest of Settings. {on} or {error}."""
        try:
            profile = self._client.call("GET", f"/applicants/{self._client.applicant_id()}/profile")
        except workit.WorkItError:
            return {"error": "WorkIt didn't answer, so this setting can't show. Open Settings again in a moment."}
        return {"on": profile.get("optional_cover_letters") is True}

    def set_cover_letters(self, on: bool) -> dict:
        """Write optional cover letters on or off, on WorkIt, as the website's Settings saves it (PATCH .../profile).
        {on}, as WorkIt kept it, or {error}."""
        if not isinstance(on, bool):
            return {"error": "That setting can't be changed."}
        try:
            profile = self._client.call("PATCH", f"/applicants/{self._client.applicant_id()}/profile",
                                        {"optional_cover_letters": on})
        except workit.WorkItError:
            return {"error": "WorkIt couldn't save that setting. Try again in a moment."}
        return {"on": profile.get("optional_cover_letters") is True}

    # Terms and Privacy (the connect screen's and the student page's Settings), signed in or not.

    def legal(self) -> dict:
        """The Privacy Notice's HTML, the app's license as its file has it, and whether this copy holds the
        third-party notices."""
        return {"privacy": PRIVACY_NOTICE, "license": EULA.read_text(encoding="utf-8"), "notices": NOTICES.is_file()}

    def open_legal(self, page: str) -> bool:
        """WorkIt's Terms of Service or Privacy Policy in the default browser, or the notices' file. Any other page
        opens nothing."""
        if page in ("terms", "privacy"):
            self._open_link(f"{self._client.site.web}/{page}")
        elif page == "notices" and NOTICES.is_file():
            self._open_link(NOTICES.as_uri())
        else:
            return False
        return True

    def _load(self, page: str) -> None:
        """Load the window's own `page`, the website's web view hidden first: a sign-in, first run or Removed screen
        fills the window, and the Apply window shows the website again only on the student's next rail press."""
        # Under the rail press's lock, the mark first: a press either ends before the web view is hidden, or sees the
        # sign-in screen and shows nothing (show_site). Set after the press's check, a press that waited on WorkIt for
        # a code showed the website over the sign-in screen (2026-12-24, the review's third round).
        # The load goes under the lock too (pywebview's load_html only queues it on the main thread, which never
        # takes the lock): two loads at once left the mark from one page and the window on the other, so a press drew
        # the website over the sign-in screen, or the Apply window's rail lit rows over a blank page (2026-12-24, the
        # review's sixth round).
        with self._site_lock:
            self._on_sign_in = SIGN_IN_SCREEN in page
            self._site_off = APPLY_WINDOW not in page
            self._site_signed = False  # a sign-in, first run or Removed: the next account may be another one
            self.hide_site()
            self._window.load_html(page)

    def show_site(self, path: str) -> bool:
        """The website's page `path` (a path on its own origin) in the page area, beside the rail and under the bar
        (D36). False: the window has no web view (SITE_VIEW, or this Mac can't build one: site_view.NotBuilt), or
        `path` is no path; the page then opens it in the browser. The web view goes in at the first call, when the
        window's own page has long loaded. On a screen with no rail (sign-in, first run, Removed: _site_off) it shows
        nothing: a press that went out just before the screen loaded drew the website over it, signed in as the
        student who had just signed out (2026-12-24, the review's third and fifth rounds)."""
        from apply import site_view

        if self._site is None or self._window is None or not isinstance(path, str) or not site_view.is_path(path):
            return False
        with self._site_lock:  # the window's first page and the student's first press both attached (the review)
            if self._site is None:  # read again under the lock: a press before it gave up (NotBuilt) let go of it
                return False
            if self._site_off:
                return True  # handled: the sign-in, first run or Removed screen stays, and no browser opens either
            link = None if self._site_signed else self._site_link(path)
            if not self._site_in:
                try:
                    site_view.attach(self._window, self._site, path, left=site_left, top=SITE_TOP, hand_over=link)
                except Exception as error:  # NotBuilt, or a window closing under it: never a raw error on the rail
                    print(f"site view: not built ({type(error).__name__}): {error}", flush=True)
                    self._site = None  # each press from now on opens the browser
                    return False
                self._site_in = True
            elif link:
                self._site.load_hand_over(link)
            else:
                self._site.show(path)
            self._site_signed = self._site_signed or link is not None
        return True

    def _site_link(self, path: str) -> str | None:
        """The address that signs the web view in as the window's own student and opens `path` (WorkIt.web_view_link,
        D36), or None when WorkIt gives no code: the web view then loads `path` as it is, and a website with no
        session shows the window's signed-out page (workitSiteSignedOut). Asked at each sign-in, since a code works
        once, for a minute."""
        if self._site_failed and time.monotonic() - self._site_failed < HAND_OVER_AGAIN:
            return None  # an API with no hand-over route (or down) would slow every rail press by a round trip
        try:
            link = self._client.web_view_link(path, web=self._site.site.url(""))
        except Exception as error:  # a 200 with no code, a broken read: never a raw error on the rail (the review)
            self._site_failed = time.monotonic()
            print(f"site view: no hand-over ({type(error).__name__}): {error}", flush=True)
            return None
        self._site_failed = 0.0
        return link

    def _site_signed_out(self) -> None:
        """The website's page went to its sign-in (site_view's on_signed_out): the next rail press signs it in again."""
        with self._site_lock:  # after a press's own mark: a hand-over that failed fast ends signed out
            self._site_signed = False

    def _forget_site(self, off: bool = False) -> None:
        """The window's student signed out, or a student signed in: the web view drops the website session it held,
        or with no code from WorkIt the next student saw the last one's pages (2026-12-03, the adversarial review).
        `off`: no rail press shows the website from now on (Remove All My Data), set with the forget: a press between
        them signed the new web view in again when the app's sign-out had failed at the keychain (the review's sixth
        round)."""
        with self._site_lock:
            if off:
                self._site_off = True
            self._site_signed = False
            self._site_failed = 0.0  # the next student's first press asks WorkIt for a code at once
            if self._site is not None and self._site_in:
                self._site.forget()

    def prefetch_site(self, path: str) -> bool:
        """Have the website's page fetch `path` ahead of a press of its rail row, once the pointer rests on the row
        (2026-12-03): the press then often draws at once. False when the web view isn't in yet or `path` is no path;
        nothing loads or shows either way."""
        from apply import site_view

        if self._site is None or not self._site_in or not isinstance(path, str) or not site_view.is_path(path):
            return False
        self._site.prefetch(path)
        return True

    def hide_site(self) -> None:
        """The page area shows the window's own page again (Jobs, Auto Apply, Tracker, Settings)."""
        if self._site is not None and self._site_in:
            self._site.hide()

    def cover_site(self, on: bool) -> None:
        """The window's own page over the website's while one of its menus, popovers or dialogs is open, which open
        into the page area (the bell, the account menu, Mode and Usage), or under it again."""
        if self._site is not None and self._site_in:
            self._site.cover(bool(on))

    def open_workit(self, page: str) -> bool:
        """A page of WorkIt's website in the default browser: its home (the account menu's Open WorkIt), or where an
        empty experience bank fills (Find jobs' Upload a Resume and Add What You Did). Any other page opens nothing."""
        if page not in WORKIT_PAGES:
            return False
        self._open_link(f"{self._client.site.web}/{page}")
        return True

    # Auto Apply's Job-Site Accounts tab (KAN-1005), as accounts_tab.AccountsTab gives it,
    # with no Open sign-in page (its docstring says why). WorkIt Auto Apply keeps each password in the secrets file,
    # so this is the student's one way to see or fix one.
    # A password goes only to this page: the website's pages load in a web view of their own, with no bridge (D36).

    def accounts(self) -> dict:
        """Each account, newest first, with no password; whether the student chose a password for new accounts, and
        its rule; the email they chose for new accounts (None: the profile's)."""
        return self._on_accounts(lambda tab: tab.view())

    def account_password(self, site: str) -> dict:
        """{password} of the listed account at `site`, for Show password and Copy."""
        return self._on_accounts(lambda tab: {"password": tab.show(site)})

    def change_password(self, site: str, password: str) -> dict:
        """Save the password the student uses now on the listed account at `site`."""
        return self._on_accounts(lambda tab: {"said": tab.change(site, password)})

    def general_password(self) -> dict:
        """{password}: the student's general job-site password, for Job-Site Sign-Up's Show password."""
        return self._on_accounts(lambda tab: {"password": tab.general()})

    def choose_password(self, password: str) -> dict:
        """Save the student's general job-site password, which every new account is made with (Application Info)."""
        return self._on_accounts(lambda tab: {"said": tab.choose(password)})

    def clear_password(self) -> dict:
        """Unset the student's general job-site password (Job-Site Sign-Up's Clear): Start runs nothing until it is set."""
        return self._on_accounts(lambda tab: {"said": tab.clear()})

    def choose_email(self, email: str) -> dict:
        """Save the student's email for every new account ("": the profile's)."""
        return self._on_accounts(lambda tab: {"said": tab.choose_email(email)})

    def add_account(self, link: str, email: str, password: str) -> dict:
        """List an account the student has already on the site of `link`: Apply signs in there with it."""
        return self._on_accounts(lambda tab: {"said": tab.add(link, email, password)})

    def change_email(self, site: str, email: str) -> dict:
        """Save the email the student signs in with now on the listed account at `site`."""
        return self._on_accounts(lambda tab: {"said": tab.change_email(site, email)})

    def _on_accounts(self, call: Callable[[AccountsTab], dict]) -> dict:
        if self._accounts is None:
            return {"error": "This window keeps no job-site accounts."}
        try:
            return call(self._accounts)
        except Refused as refused:
            return {"error": str(refused)}

    def sign_out(self) -> dict:
        if self._running.is_set():
            return {"error": "A run is going: close its forms first."}
        try:
            self._client.sign_out()
        except workit.WorkItError as error:
            return {"error": f"The app couldn't sign out ({error})."}
        self._forget_site()
        if self._window is not None:
            self._load(sign_in_page())
        return {}

    # Application to-dos (developer only, apply.todos): off, each refuses and the page shows no To-dos.

    def todos(self) -> dict:
        """Every to-do, open first, with the last scan and whether one is going; {enabled: false} when off."""
        if not todos_on():
            return {"enabled": False, "error": todos_off()}
        from apply.todos import TodoStore

        return {"enabled": True, "todos": [t.shown() for t in TodoStore().all()], "scan": self._todo_scan,
                "scanning": self._todo_scanning.locked()}

    def scan_todos(self, wait: bool = False) -> dict:
        """Scan mail for to-dos now, in a thread of its own unless `wait`. A scan already going is not started again:
        `wait` waits for it and gives its result."""
        if not todos_on():
            return {"enabled": False, "error": todos_off()}
        if not self._todo_scanning.acquire(blocking=False):
            if not wait:
                return {"scanning": True}
            with self._todo_scanning:  # a scan already going: wait for it, then show its result
                pass
            return self.todos()
        if wait:
            self._scan_todos(held=True)
            return self.todos()
        threading.Thread(target=self._scan_todos, kwargs={"held": True}, daemon=True, name="todo-scan").start()
        return {"scanning": True}

    def mark_todo(self, todo_id: str, status: str) -> dict:
        """A to-do marked done, dismissed, or open again."""
        if not todos_on():
            return {"enabled": False, "error": todos_off()}
        from apply.todos import TodoStore

        try:
            return {"todo": TodoStore().mark(str(todo_id), str(status)).shown()}
        except KeyError:
            return {"error": f"No such to-do: {todo_id}."}
        except ValueError as error:
            return {"error": str(error)}

    def _scan_todos(self, held: bool = False) -> None:
        """One scan, its result kept for the page; a failure is kept as its error, never raised."""
        if not held and not self._todo_scanning.acquire(blocking=False):
            return
        try:
            from apply import todo_scan

            try:
                done = todo_scan.live().shown()
            except Exception as error:
                done = {"errors": [f"{type(error).__name__}: {error}"]}
            self._todo_scan = {**done, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
            print(f"To-do scan: read {done.get('read', 0)} mails, {done.get('added', 0)} new to-dos"
                  + (f"; {'; '.join(done['errors'])}" if done.get("errors") else ""), file=sys.stderr)
        finally:
            self._todo_scanning.release()

    def remove_data(self) -> dict:
        """Remove All My Data (D25), then close the app: what it showed is gone."""
        if self._running.is_set():
            return {"error": "A run is going: close its forms first."}
        said = self._remove(self._forget)
        if not said.startswith("Removed") or self._window is None:
            return {"said": said}
        # The website's session goes too, as at a sign-out: it stayed in the web view, its page running, under the
        # Removed screen (2026-12-24, the review's fifth round). The rail closes in the same hold (the sixth).
        self._forget_site(off=True)
        if not self._show_unsent(said):  # a submit that never reached WorkIt stays named till the student quits
            threading.Timer(2.0, self._window.destroy).start()
        return {"said": said}

    def _show_unsent(self, said: str) -> bool:
        """After a removal that names submits WorkIt never got: only that, till the student has read it and quits
        (REMOVED). In Settings, one click on another tab lost them, with the data folder that held them gone."""
        if first_run.UNSENT not in said or self._window is None:
            return False
        self._load(REMOVED.replace("{said}", html.escape(said)))
        return True

    def _forget(self) -> None:
        try:
            self._client.sign_out()
        except workit.WorkItError:
            pass  # its refresh token couldn't be removed: the secrets file goes with the data folder all the same

    def uninstall(self, passwords: bool = False) -> dict:
        """Settings' Uninstall, in the Windows app Velopack installed (P10 step 4): with the tick box (`passwords`),
        Remove All My Data first, which also deletes the secrets file and its key; then Velopack's uninstall, whose
        hook deletes the rest of the data folder but for those two and the waiting writes, and the window closes.
        A removal that names submits WorkIt never got stops before the uninstall, and shows only them (REMOVED), so
        the student can read them. The uninstall itself starts once the window and its Workers have closed
        (windows_setup.on_quit). Without the tick box the waiting writes stay in the data folder for a reinstall."""
        if not _can_uninstall():
            return {"error": "Only the Windows app installed by its Setup uninstalls from Settings."}
        if self._running.is_set():
            return {"error": "A run is going: close its forms first."}
        if passwords:
            said = self._remove(self._forget)
            if not said.startswith("Removed") or first_run.UNSENT in said:
                self._show_unsent(said)
                return {"said": said}
        from apply import windows_setup

        windows_setup.request_uninstall()
        if self._window is not None:
            threading.Timer(1.0, self._window.destroy).start()
        return {"said": "Uninstalling. The app closes now; your WorkIt account stays."}

    # Report a problem (D26): Settings' form, and an Application's card with its id.

    def review_report(self, category: str, note: str, contact_ok: bool = False, application_id: str = "",
                      include: bool = True) -> dict:
        """The report the form's answers make, kept for send_report: what it holds, a line each ({parts}); or
        {error}. With `application_id` it is about that Application, with its record and log when `include`."""
        self._report = None
        if not str(note).strip():
            return {"error": "Write what happened first."}
        row = self._application(str(application_id)) if application_id else None
        if application_id and row is None:
            return {"error": "The app has nothing of that application on this computer."}
        # A log goes masked with the student's profile, which is WorkIt's (W11): read only when one goes.
        profile = lambda: self._client.applicant_profile()["profile"]
        try:
            self._report = report.build(str(category), str(note), profile, row, bool(include), bool(contact_ok))
        except workit.WorkItError as error:
            return {"error": f"The app couldn't read your profile to hide your details in the log ({error}). "
                             "Try again in a minute."}
        except ValueError as error:  # a category the server doesn't take, or no profile file to mask the log with
            return {"error": f"The report can't go as it is: {error}."}
        return {"parts": report.parts(self._report)}

    def send_report(self, application_id: str = "") -> dict:
        """Send Report: the report review_report showed, as it was shown. {said}, or {error}. `application_id` is the
        Application the pressing form is about ("" for Settings'), so a report another form reviewed since doesn't go."""
        if self._report is None:
            return {"error": "Press Review Report first."}
        if str(self._report.get("application_id") or "") != str(application_id):
            return {"error": "Press Review Report again: another report was reviewed since."}
        try:
            report.send(self._report, self._client)
        except workit.CapReached:
            return {"error": "You've sent a lot of reports today. Send this one tomorrow."}
        except workit.WorkItError as error:
            return {"error": f"WorkIt didn't take the report ({error}). Try again."}
        self._report = None
        return {"said": "Sent. WorkIt keeps your report until its problem is fixed, then deletes it."}

    def _application(self, application_id: str) -> Row | None:
        """The Application a report is about: its Tracker row; else, for a form this run held (a rehearsal keeps no
        row for it), its tile with its newest Record."""
        from apply.student import RECORDS  # here: apply.student imports this module

        try:  # WorkIt Auto Apply keeps no Tracker file (W11): reading one would leave its lock file behind
            if not build.STUDENT and (row := FileTracker().get(application_id)):
                return row
        except Exception:  # a Tracker that won't read: the run's tile may still name it
            pass
        state = self._dashboard.state()
        seen = next((c for c in state["tiles"] + state["items"] if c.get("application_id") == application_id), None)
        if seen is None:
            return None
        records = sorted((path for path in RECORDS.glob("*/*") if path.name.endswith(f"-{application_id}")),
                         key=lambda path: path.parent.name)
        try:
            status = Status(str(seen.get("status")))
        except ValueError:  # a rehearsal's "ready": held for the student to send
            status = Status.HELD
        return Row(application_id, str(seen.get("company") or ""), str(seen.get("role") or ""),
                   str(seen.get("posting_url") or ""), str(seen.get("job_system") or ""), status,
                   record=str(records[-1]) if records else "")

    def _page(self) -> str:
        """The app's window, which can start a run, shows the student page; one that can't keeps the developer
        page."""
        return student_page(self._dashboard) if self._start is not None else page(self._dashboard)

    def _html(self) -> str:
        """What the window shows now: the connect screen signed out, first run while a step is left, else the Apply
        window."""
        if not self.signed_in():
            page = sign_in_page()
        else:
            page = self._page() if self._first.step() == READY else first_run_page()
        # The window's first page comes from here, not _load: a window that opened on the sign-in screen let a rail
        # press put the web view over it (2026-12-24, the review's fourth round).
        with self._site_lock:
            self._on_sign_in = SIGN_IN_SCREEN in page
            self._site_off = APPLY_WINDOW not in page
        return page


# Find jobs (Bridge.matches): a page of it, as many as the website's (PAGE_SIZE, the Jobs page's filter-query.ts), the
# Jobs page's filters it passes on, and what each card shows.
MATCHES = 50
MATCHES_WAIT = 90
FIND_LISTS = 6  # the lists Bridge.keep_list keeps: find-view.ts's LISTS, the page's own
MATCH_FILTERS = frozenset({"q", "location", "work_style", "role", "custom_role", "experience", "job_type",
                           "posted_within", "min_pay", "max_pay", "pay_per", "start_term", "visa", "auto_apply"})
MATCH_FACTS = ("id", "location", "location_label", "work_style", "job_type", "experience_level", "salary", "salary_min",
               "salary_max", "salary_currency", "salary_period", "min_years_experience", "start_term", "posted_at",
               "auto_apply", "match", "highlights")
# What Find jobs' Split View reads of one job (Bridge.job) past its card's facts: the website's job page's text.
JOB_DETAIL = ("description", "min_years_experience")


# The most values those routes take of one filter (backend routers/jobs.py read_filters): one more is a 422, for the whole
# list. WorkIt offers more than 12 start seasons.
MATCH_MOST = {"location": 60, "role": 60, "custom_role": 5, "start_term": 12}


def _sent_waiting() -> set[str]:
    """The jobs (by workit.job_key) applied to whose record WorkIt hasn't taken yet (it was down, say): it still lists
    them, so Find jobs marks them applied."""
    return {workit.job_key(write.link) for write in workit.waiting_writes() if write.stage == workit.Stage.APPLIED}


def _feed_query(filters: dict | None) -> list[tuple[str, str]]:
    """Find jobs' filters as the Jobs page's routes take them: the ones those routes know, each value a pair."""
    return [(key, value) for key, values in (filters or {}).items() if key in MATCH_FILTERS
            for value in (values if isinstance(values, list) else [values])[:MATCH_MOST.get(key)] if value not in (None, "")]


def _job(job: dict) -> dict:
    """A WorkIt job as the window names it (QUEUED_JOB), by the link Apply opens: its employer's form when the
    posting named one, else its job board's page."""
    return {"url": job.get("form_url") or job["apply_url"]} \
        | {key: job.get(key) or ("" if key in ("company", "title") else None) for key in QUEUED_JOB}


def notify(title: str, message: str) -> None:
    """macOS's own notice (Dashboard's `notify`). Only an app bundle may post one, so a Developer checkout's Python
    posts none; W8's bundle does."""
    if sys.platform != "darwin":
        return
    import Foundation

    center = Foundation.NSUserNotificationCenter.defaultUserNotificationCenter()
    if center is None:
        return
    notice = Foundation.NSUserNotification.alloc().init()
    notice.setTitle_(title)
    notice.setInformativeText_(message)
    center.deliverNotification_(notice)


def badge(count: int) -> None:
    """The Dock icon's badge: how many forms wait on the student, none for 0 (Dashboard's `badge`). On a Mac only, and
    never an error where there is no Dock (a test, a Developer checkout without an app bundle)."""
    if sys.platform != "darwin":
        return
    try:
        import AppKit  # pyobjc, which pywebview brings on a Mac
        from PyObjCTools import AppHelper
    except ImportError:
        return
    label = str(count) if count > 0 else ""
    AppHelper.callAfter(lambda: AppKit.NSApplication.sharedApplication().dockTile().setBadgeLabel_(label))


def look_like_the_app(icon: Path = ICON) -> bool:
    """A Developer checkout's window as WorkIt Auto Apply in the Dock and the menu bar: its process is Python, so
    macOS showed Python's name and a blank page for its icon. The built app's bundle names it and gives its icon
    (scripts/build_mac.py), and has no `icon` file beside its code, so this changes nothing there. On a Mac only, and
    before webview.start, so the menu bar reads the name as it starts. True when the icon was set."""
    if sys.platform != "darwin" or build.STUDENT or not icon.is_file():
        return False
    try:
        import AppKit  # pyobjc, which pywebview brings on a Mac
        import Foundation
    except ImportError:
        return False
    info = Foundation.NSBundle.mainBundle().infoDictionary()
    if info is not None:  # Python's own Info.plist, read once: the menu bar names the app from it
        info["CFBundleName"] = TITLE
    image = AppKit.NSImage.alloc().initWithContentsOfFile_(str(icon))
    if image is None:
        return False
    AppKit.NSApplication.sharedApplication().setApplicationIconImage_(image)
    return True


def bring_forward() -> bool:
    """The app's window in front of every other app's, for Dashboard's `back` after a captcha done in a Worker's own
    window (KAN-855). On a Mac only, for now."""
    if sys.platform != "darwin":
        return False
    import AppKit  # pyobjc, which pywebview brings on a Mac
    from PyObjCTools import AppHelper

    AppHelper.callAfter(AppKit.NSApplication.sharedApplication().activateIgnoringOtherApps_, True)
    return True


def links_given(arguments: list[str]) -> tuple[list[str], list[str]]:
    """The links in `apply app`'s arguments, and the words that aren't links. An argument may hold several links on
    lines of their own: zsh passes a variable's lines as one argument (`apply app $links`), which once sent the window
    a single unusable link, so a 28-job run never started."""
    words = [word for argument in arguments for word in argument.split()]
    return [w for w in words if LINK.match(w)], [w for w in words if not LINK.match(w)]


_SENT = itertools.count()


def send_links(links: list[str], inbox: Path = INBOX) -> Path:
    """Hand `links` to the running window (Bridge._take_inbox): one file in `inbox`, only the user's to read, written
    whole before it is named .json so the window never reads half of it."""
    inbox.mkdir(mode=0o700, parents=True, exist_ok=True)
    # The count: Windows' clock moves in 15.6 ms steps, so two sends from one process named one file (KAN-956)
    path = inbox / f"{time.time_ns()}-{os.getpid()}-{next(_SENT):06d}.json"
    part = path.with_suffix(".part")
    part.write_text(json.dumps({"links": list(links)}), encoding="utf-8")
    part.chmod(0o600)
    part.rename(path)
    return path


def take_links(inbox: Path = INBOX) -> list[str]:
    """The links sent in since the last take, oldest first, one per posting (workit.job_key: a Greenhouse board's
    link and its embed's are one job); every file read is removed. A file that isn't a list of links is dropped."""
    links: list[str] = []
    for path in sorted(inbox.glob("*.json")):
        try:
            links += [str(link).strip() for link in json.loads(path.read_text(encoding="utf-8"))["links"]]
        except (OSError, ValueError, KeyError, TypeError):
            pass
        path.unlink(missing_ok=True)
    kept: dict[str, str] = {}
    for link in links:
        if LINK.match(link):
            kept.setdefault(workit.job_key(link), link)
    return list(kept.values())


def running(note: Path = PID_NOTE) -> int | None:
    """The PID of the WorkIt Auto Apply window running now (run() notes it), or None."""
    try:
        pid = int(note.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return pid if psutil.pid_exists(pid) else None


def _watch_inbox(bridge: Bridge) -> None:
    while True:
        try:
            bridge._take_inbox()
        except Exception as error:  # a bad take never ends the watch
            print(f"Couldn't take the links sent in: {type(error).__name__}: {error}", file=sys.stderr)
        time.sleep(INBOX_EVERY)


def todos_on() -> bool:
    """Whether the application to-do tracker is on (apply.todos.enabled), never importing it in the Student build."""
    if build.STUDENT:
        return False
    from apply import todos

    return todos.enabled()


def todos_off() -> str:
    """Why the to-do tracker refuses: the flag's off, or this is the Student build, which has none."""
    if build.STUDENT:
        return "The application to-do tracker isn't in this build."
    from apply import todos

    return todos.OFF


def _scan_todos_often(bridge: Bridge, sleep: Callable[[float], None] = time.sleep) -> None:
    """The to-do scan's schedule: now, then every todo_scan.EVERY seconds, till the window closes."""
    from apply import todo_scan

    while True:
        bridge._scan_todos()
        sleep(todo_scan.EVERY)


def run(dashboard: Dashboard, client: workit.WorkIt | None = None,
        start: Callable[[list[str], Callable[[Dashboard], None], dict[str, str]], None] | None = None,
        accounts: AccountsTab | None = None) -> None:
    """The window, till the student closes it: the connect screen, then first run, then the Apply window (Bridge._html)."""
    import webview  # here, not at the top: the bridge and its tests need no window

    from apply import own_page

    own_page.lock()  # the window's own page loads nothing else, in no frame: pywebview's bridge answers any (D36)
    steady_windows()
    bridge = Bridge(dashboard, client, start=start, accounts=accounts)
    window = webview.create_window(TITLE, html=bridge._html(), js_api=bridge, width=1280, height=820,
                                   min_size=(900, 600))
    bridge._window = window
    bridge._site = site_view_for(window)
    if bridge._site is not None:  # a move to the website's sign-in also marks the web view for a new hand-over
        told = bridge._site.on_signed_out

        def signed_out(url: str, told=told) -> None:
            bridge._site_signed_out()
            told(url)

        bridge._site.on_signed_out = signed_out
    title_bar.join(window)
    late_replies(window)
    closing(window)
    window.events.closing += lambda: guard_close(window, bridge)
    threading.Thread(target=_guard_closes, args=(window, bridge), daemon=True, name="close-guard").start()
    sign_in_link.listen()  # the built app takes WorkIt's sign-in link from macOS itself (W8)
    PID_NOTE.parent.mkdir(parents=True, exist_ok=True)
    PID_NOTE.write_text(str(os.getpid()), encoding="utf-8")
    threading.Thread(target=_watch_inbox, args=(bridge,), daemon=True, name="inbox").start()
    if todos_on():  # the application to-do tracker scans mail on open and every todo_scan.EVERY seconds
        threading.Thread(target=_scan_todos_often, args=(bridge,), daemon=True, name="todo-schedule").start()
    if not build.STUDENT:  # a terminal's agent reads and drives a Developer checkout's window (`apply window`)
        from apply import app_control

        threading.Thread(target=app_control.watch, args=(bridge,), daemon=True, name="control").start()
    updates.start()  # the built app's Sparkle updater (W8 step 3)
    updates.eject_installer()  # the disk image the student installed from, once the app runs from Applications
    look_like_the_app()
    try:
        webview.start()  # no http_server: the page is a string, so pywebview opens no port either
    finally:
        PID_NOTE.unlink(missing_ok=True)


def _can_uninstall() -> bool:
    """Settings' Uninstall: only in the Windows app its Setup installed, which has Velopack's Update.exe."""
    if not build.WINDOWS_APP:
        return False
    from apply import windows_setup

    return windows_setup.can_uninstall()


def site_view_for(window, system: str = sys.platform):
    """The website's web view for `window` (site_view.SiteView), or None: off a Mac (F4), and in a Developer checkout
    whose SITE_VIEW is `off` or names a site that is neither local nor workit.site()'s. The Student build's shows the
    live website (workit.LIVE), whatever the environment says. It moves the rail with the website's own moves
    (`workitSitePage` in the page). The website's /login and /signup never show in it (D12): a page that goes there
    stays put, and the page says the website's pages aren't signed in (`workitSiteSignedOut`). The window signs it in
    with a one-time code at a rail press (Bridge.show_site); with an API that gives none, a Developer checkout's
    `apply window site-sign-in` signs it in with the test account, the one time /login shows."""
    if system != "darwin":
        return None
    from apply import site_view

    if build.STUDENT:
        site = site_view.Site.of(workit.LIVE.web)
    else:
        named = os.environ.get(SITE_VIEW, "").strip()
        if named.lower() == SITE_VIEW_OFF:
            return None
        own = site_view.Site.of(workit.site().web)
        site = site_view.Site.of(named) if named else own
        if site != own and site.host not in LOCAL_HOSTS:
            print(f"{SITE_VIEW}: the window's web view shows {own.host} or a local website, not {site.host}.",
                  flush=True)
            return None
    return site_view.SiteView(
        site,
        on_page=lambda path: window.evaluate_js(f"window.workitSitePage && window.workitSitePage({json.dumps(path)})"),
        on_signed_out=lambda url: window.evaluate_js("window.workitSiteSignedOut && window.workitSiteSignedOut()"))


class SteadyWindows(dict):
    """pywebview's windows by uid, whose views are snapshots: a window that closes while one is read leaves it whole.
    On a Mac, a quit (Cmd-Q, the Dock's Quit) reads every window's close question in turn, and with held forms that
    question is a dialog whose run loop runs our `closing` thread's `window.destroy`: the window's close took it out
    of the dict mid-read, and the app died with `<class 'RuntimeError'>: dictionary changed size during iteration`
    (run7, 2026-11-26)."""

    def __iter__(self):
        return iter(list(super().keys()))

    def keys(self):
        return list(super().keys())

    def values(self):
        return list(super().values())

    def items(self):
        return list(super().items())


def steady_windows(system: str = sys.platform, view=None) -> None:
    """On a Mac, make pywebview's Cocoa window list (BrowserView.instances) a SteadyWindows. Its other backends
    read no window list while a window closes. `view` is the class that holds the list (tests)."""
    if view is None:
        if system != "darwin":
            return
        from webview.platforms.cocoa import BrowserView as view
    if not isinstance(view.instances, SteadyWindows):
        view.instances = SteadyWindows(view.instances)


def line_by_line(*streams) -> None:
    """Each line goes out as it is written: under nohup, stdout and stderr are files, so Python held the run's lines
    in a block buffer, and its log could not be followed live (nor read whole after a crash). A stream that can't
    change (a test's capture) stays as it is."""
    for stream in streams or (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(line_buffering=True)
        except (AttributeError, ValueError, OSError):
            pass


REPLY = 'window.pywebview._returnValuesCallbacks["'  # how pywebview hands a js_api method's return to the page


def late_replies(window) -> None:
    """A js_api method's return that comes back after its page was replaced (load_html: Go on, Back, the board) finds
    no callback there: pywebview's reply thread raised JavascriptException ("... is not a function") and logged a
    traceback with the whole reply, a long `matches` wait's 30 jobs in it. No page waits on it, so it is dropped. Any
    other script's error still raises."""
    evaluate = window.evaluate_js

    def replying(script, *args, **kwargs):
        try:
            return evaluate(script, *args, **kwargs)
        except Exception as error:
            gone = type(error).__name__ == "JavascriptException" and "TypeError" in str(error)
            if isinstance(script, str) and script.startswith(REPLY) and gone:
                return None
            raise
    window.evaluate_js = replying


def close_words(held: int) -> str:
    """The question before the app quits with `held` forms open and waiting for the student: quitting closes them."""
    forms = "Your filled form" if held == 1 else f"Your {held} filled forms"
    return f"Quit WorkIt? {forms} waiting for you will close. Nothing gets submitted."


def guard_close(window, bridge: Bridge) -> None:
    """Ask before the window closes (or the app quits) only while a form is held for the student, naming how many
    (close_words): pywebview's `confirm_close` and its question's words, read when the window is asked to close. The
    `closing` event runs this just before `confirm_close` is read; the words are read before it on a Mac, so
    _guard_closes keeps them fresh too."""
    held = bridge._dashboard.held()
    words = getattr(window, "localization", None)  # pywebview makes it once the window starts
    if held and words is not None:
        words["global.quitConfirmation"] = close_words(held)
    window.confirm_close = held > 0


def _guard_closes(window, bridge: Bridge) -> None:
    said = ""
    while True:
        try:
            guard_close(window, bridge)
            said = ""
        except Exception as error:  # a bad read never ends the guard, and says so once, not every second
            if (line := f"Couldn't count the held forms: {type(error).__name__}: {error}") != said:
                print(line, file=sys.stderr)
            said = line
        time.sleep(CLOSE_GUARD_EVERY)


# The signals that quit the app as its window's close does. Ctrl-C in its terminal (SIGINT) aborted it inside Cocoa as
# SIGTERM did, and a closed terminal (SIGHUP) ended it at once: neither ran a `finally`, so its Workers' Chromes stayed.
QUITS = tuple(getattr(signal, name) for name in ("SIGTERM", "SIGINT", "SIGHUP") if hasattr(signal, name))


def closing(window) -> None:
    """`kill <pid>`, Ctrl-C or a closed terminal (QUITS) closes the window, so webview.start returns and each `finally` stops what it started. The CLI's own
    SIGTERM raises KeyboardInterrupt, which lands inside a Cocoa callback here: PyObjC turns it into an Objective-C
    exception and macOS aborts the app ("python quit unexpectedly"). A Python handler only runs once the main thread
    runs Python, and Cocoa's run loop may not for a long while, so the signal wakes a thread of its own instead. A
    second QUITS while it closes ends the app at once."""
    if threading.current_thread() is not threading.main_thread():
        return
    read, write = os.pipe()
    os.set_blocking(write, False)
    for number in QUITS:  # no KeyboardInterrupt: the thread below closes
        signal.signal(number, lambda signum, frame: None)
    signal.set_wakeup_fd(write)

    def close() -> None:
        while os.read(read, 1)[0] not in QUITS:
            pass
        window.destroy()
        # A second one while it closes (a stuck window, a slow stop): end now, the Chromes stopped first (atexit).
        while (number := os.read(read, 1)[0]) not in QUITS:
            pass
        atexit._run_exitfuncs()
        os._exit(128 + number)

    threading.Thread(target=close, daemon=True, name="close-on-kill").start()
