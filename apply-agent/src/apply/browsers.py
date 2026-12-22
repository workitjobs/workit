"""The live JobSite: the job systems' servers, and the Workers' own browsers.

Each Worker fills forms in real Chrome, headless unless policies.yaml's
worker_headless says otherwise, on its own persistent Worker profile
(profiles/worker-N); Lisul watches every Worker live in the dashboard
instead of in windows of their own. Lisul signs each profile in to Google once
by hand. A persistent profile can be open in only one browser at a time, and
each Worker carries one Application at a time, so they never collide.
Playwright launches Chrome with --use-mock-keychain --password-store=basic,
so Lisul must sign in through a Chrome started with those flags too. It also
starts Chrome with --disable-blink-features=AutomationControlled: Chrome sets
navigator.webdriver whenever DevTools is on, and Google's sign-in then refuses
Sign in with Google ("This browser or app may not be secure").

Each Worker's Chrome also listens for the Chrome DevTools Protocol on a free
local port, so Claude fill's Playwright MCP can work the very
page the Worker opened, in its Worker profile (cdp_endpoint).
"""

import base64
import binascii
import json
import os
import re
import shutil
import sys
import threading
import time
import urllib.request
from collections.abc import Callable
from contextlib import contextmanager, nullcontext, suppress
from pathlib import Path
from urllib.parse import urlsplit

import psutil
from playwright.sync_api import BrowserContext, Page, sync_playwright

from apply import chrome_finder, submit_guard, trace
from apply.focus import KEEPER
from apply.home import HOME
from apply.plain import host
from apply.profile import load_policies

PROFILES = HOME / "profiles"
# A Worker's profile folder: worker-1 and on. APPLY_PROFILES/worker-extension is the plain Workers' extension, not a profile.
WORKER_PROFILES = "worker-[0-9]*"
# Each open page's CDP endpoint, by id(page), while it is open.
_ENDPOINTS: dict[int, str] = {}
# The open pages, by id(page), that show in a Chrome window of their own (worker_headless: false).
_HEADED: set[int] = set()
# How Playwright says Chrome cut a Worker's first load short as it started: it is tried again.
_CUT_SHORT = re.compile(r"ERR_ABORTED|interrupted by another navigation")

USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36"
# One request at a time per host, so a batch of Workers doesn't trigger 429s.
_host_locks: dict[str, threading.Semaphore] = {}
_host_locks_guard = threading.Lock()


def _host_lock(url: str) -> threading.Semaphore:
    host = urlsplit(url).hostname or url
    with _host_locks_guard:
        if host not in _host_locks:
            _host_locks[host] = threading.Semaphore(1)
        return _host_locks[host]


# Keeps navigator.webdriver false while Chrome listens for DevTools (Chrome 156 sets it for a port or a pipe).
NOT_WEBDRIVER = "--disable-blink-features=AutomationControlled"
VIEWPORT = {"width": 1280, "height": 800}  # a dashboard tile's shape on a laptop screen


# Beside the Worker profiles: the sites Lisul signed them in to by hand (apply sign-in).
SIGNED_IN = "signed-in.json"
# Left out when a Worker profile is copied: the running browser's locks and port, caches,
# and any password Chrome saved (Apply never keeps one).
NOT_COPIED = shutil.ignore_patterns("Singleton*", "DevToolsActivePort", "RunningChromeVersion", "*Cache*", "*cache*",
                                    "BrowserMetrics*", "Login Data*")


def google_account(profile: Path) -> str | None:
    """The Google account a Worker profile is signed in to, if any."""
    try:
        preferences = json.loads((profile / "Default" / "Preferences").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return next((a["email"] for a in preferences.get("account_info", []) if a.get("email")), None)


EMAIL = re.compile(rb"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def web_google_account(profile: Path) -> str | None:
    """The Google account a Worker profile's Google pages list, from Chrome's
    last ListAccounts answer (a base64 protobuf in Preferences), if any. Unlike
    `google_account`, this needs no sign-in to Chrome itself, only to Google on
    the web, which is what Google's account chooser offers. Read from disk, it
    may be stale: Google may have signed the session out since."""
    try:
        preferences = json.loads((profile / "Default" / "Preferences").read_text(encoding="utf-8"))
        listed = base64.b64decode(preferences.get("gaia_cookie", {}).get("last_list_accounts_binary_data", ""))
    except (OSError, ValueError, binascii.Error, AttributeError):
        return None
    found = EMAIL.search(listed)
    return found.group().decode() if found else None


BUSY = "open in another browser (an Apply run or rehearsal?): try again once it ends"


def in_use(profile: Path) -> bool:
    """Whether a browser has the profile open (chrome_pid)."""
    return chrome_pid(profile) is not None


def chrome_pid(profile: Path, system: str = sys.platform) -> int | None:
    """The PID of the Chrome that has `profile` open, if one does: a browser (not a helper) whose `--user-data-dir`
    is this very profile (docs/windows_desktop.md, P2 and P3).

    - macOS and Linux: the PID that the profile's SingletonLock names, while it is that browser. A Chrome that
      crashed leaves its lock behind, and the OS gives its PID to another process later: the student's own Chrome,
      or another user's process, whose arguments Apply may not read. Neither counts, or the profile would stay in
      use for good.
    - Windows: Chrome makes no SingletonLock there (its `lockfile` holds no PID), so the browser is found by every
      process's arguments. A process whose arguments Apply may not read is no browser of Apply's."""
    if system == "win32":
        target = profile.resolve()
        # A process Apply may not read, or a zombie, gets no arguments; one that ends meanwhile is skipped (psutil).
        found = (p.pid for p in psutil.process_iter(["cmdline"], ad_value=None) if _browser_on(p.info["cmdline"], target))
        return next(found, None)
    try:
        pid = int(os.readlink(profile / "SingletonLock").rsplit("-", 1)[1])
        arguments = host.whole(psutil.Process(pid).cmdline(), pid, system)
    except (OSError, ValueError, IndexError, psutil.Error):  # no lock, gone, a zombie, or another user's
        return None
    return pid if _browser_on(arguments, profile.resolve()) else None


def _browser_on(arguments: list[str] | None, profile: Path) -> bool:
    """Whether a process with these arguments is a browser (not a helper) on `profile`, resolved."""
    found = host.profile_of(arguments)
    return found is not None and found.resolve() == profile


def window_system(pid: int, system: str = sys.platform) -> str | None:
    """Which of Linux's window systems the Chrome with this PID draws on: "Wayland" or "X11" (XWayland, in a Wayland
    session). Chrome picks one as it starts and names it to its helpers (`--ozone-platform=`), so no helper up yet,
    or a headless Chrome, gives None. So does every other OS, which has one window system."""
    if system in (chrome_finder.MAC, chrome_finder.WINDOWS):
        return None
    try:
        helpers = psutil.Process(pid).children(recursive=True)
    except psutil.Error:
        return None
    for helper in helpers:
        with suppress(psutil.Error):  # gone meanwhile
            for name, said in (("wayland", "Wayland"), ("x11", "X11")):
                if f"--ozone-platform={name}" in helper.cmdline():
                    return said
    return None


class WorkerBrowsers:
    def __init__(self, profiles: Path | None = None, headless: bool | None = None, channel: str | None = "chrome"):
        """`profiles` defaults to $APPLY_PROFILES, else $APPLY_HOME/profiles, so any
        checkout can use the Worker profiles Lisul signed in to Google.
        `headless` defaults to policies.yaml's worker_headless (true if unset)."""
        self._profiles = profiles or Path(os.environ.get("APPLY_PROFILES") or PROFILES)
        self.profiles = self._profiles
        self._headless = headless if headless is not None else load_policies().get("worker_headless") is not False
        self._channel = channel

    def seed(self, count: int) -> list[Path]:
        """Sign the first `count` Worker profiles in to Google as Lisul signed one
        in by hand: each profile without his account (a rehearsal of more links
        than Workers needs more) becomes a copy of a signed-in one. Only profiles
        no browser has open are copied or replaced. Returns those seeded."""
        source = next((p for p in sorted(self._profiles.glob(WORKER_PROFILES)) if google_account(p) and not in_use(p)), None)
        if source is None:
            return []
        seeded = []
        for n in range(1, count + 1):
            profile = self._profiles / f"worker-{n}"
            if google_account(profile) or in_use(profile):
                continue
            _copy(source, profile)
            seeded.append(profile)
        return seeded

    def sign_in(self, url: str, until_done: Callable[[BrowserContext], None]) -> Path:
        """Open a Worker profile's Chrome at `url` for Lisul to sign in to the
        site by hand, and close it once `until_done(context)` returns. Apply
        never types into it. The profile is the one signed in to Google (so
        sharing it signs every Worker in to both), else worker-1. Returns it."""
        profile = next((p for p in self._workers() if google_account(p)), self._profiles / "worker-1")
        self.refuse_in_use()
        _no_saved_passwords(profile)
        with sync_playwright() as playwright:
            context = playwright.chromium.launch_persistent_context(profile, **self.launch_options(0))
            try:
                page = context.pages[0] if context.pages else context.new_page()
                page.goto(url)
                until_done(context)
            finally:
                context.close()
        return profile

    def share(self, source: Path) -> list[Path]:
        """Make every other Worker profile a copy of `source`, as `seed` does,
        so each is signed in to whatever `source` is. Returns those copied."""
        self.refuse_in_use()
        copied = [p for p in self._workers() if p != source]
        for profile in copied:
            _copy(source, profile)
        return copied

    def signed_in_to(self, site: str) -> None:
        """Note that Lisul signed the Worker profiles in to `site` (walls.site) by hand."""
        sites = sorted(self.signed_in() | {site})
        self._profiles.mkdir(parents=True, exist_ok=True)
        (self._profiles / SIGNED_IN).write_text(json.dumps(sites, indent=1) + "\n", encoding="utf-8")

    def signed_in(self) -> frozenset[str]:
        """The sites Lisul signed the Worker profiles in to by hand. Only their
        names are kept: never a password."""
        try:
            return frozenset(json.loads((self._profiles / SIGNED_IN).read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return frozenset()

    def _workers(self) -> list[Path]:
        return sorted(p for p in self._profiles.glob(WORKER_PROFILES) if p.is_dir())

    def profiles_made(self) -> list[Path]:
        """The Worker profiles on disk. Nothing opens them."""
        return self._workers()

    def refuse_in_use(self) -> None:
        """A persistent profile can be open in only one browser at a time."""
        busy = [p.name for p in self._workers() if in_use(p)]
        if busy:
            raise ProfileInUse(f"{', '.join(busy)} {BUSY}")

    def fetch(self, url: str, body: bytes | None = None) -> bytes:
        """A GET, or with `body` a JSON POST that only reads (Ashby's GraphQL query)."""
        headers = {"User-Agent": USER_AGENT} | ({"Content-Type": "application/json"} if body else {})
        request = urllib.request.Request(url, data=body, headers=headers)
        lock = _host_lock(url)
        lock.acquire()
        try:
            last: Exception | None = None
            for wait in (0, 2, 5):
                if wait:
                    time.sleep(wait)
                try:
                    with urllib.request.urlopen(request, timeout=30) as response:
                        return response.read()
                except urllib.error.HTTPError as e:
                    if e.code == 429 or e.code >= 500:
                        last = e
                        continue
                    raise
            raise last  # type: ignore[misc]
        finally:
            lock.release()

    @contextmanager
    def open(self, url: str, worker: int = 0):
        # Playwright's sync API is bound to one thread, so each Worker's thread
        # starts its own.
        with sync_playwright() as playwright:
            profile = self._profiles / f"worker-{worker + 1}"
            if in_use(profile):  # another run's or rehearsal's browser: leave it and its port alone
                raise ProfileInUse(f"{profile.name} {BUSY}")
            (profile / "DevToolsActivePort").unlink(missing_ok=True)
            # A window that comes forward as it starts goes back behind Lisul's app, as does each tab or pop-up later.
            with nullcontext() if self._headless else KEEPER.launching():
                context = playwright.chromium.launch_persistent_context(profile, **self.launch_options(worker))
                pid = None if self._headless else chrome_pid(profile)
                if pid:
                    KEEPER.watch(pid)
            endpoint = f"http://127.0.0.1:{_port(profile)}"
            trace.watch(context)
            page = context.pages[0] if context.pages else context.new_page()
            try:
                for tries_left in (2, 1, 0):
                    try:
                        submit_guard.on_open(page)  # a rehearsal's page: guarded before its first load
                        page.goto(url)
                        break
                    except Exception as error:
                        if not tries_left:
                            raise
                        if page.is_closed():
                            page = context.new_page()  # Chrome replaced its first tab as it started (seen live)
                        elif not _CUT_SHORT.search(str(error)):
                            raise
                        # else Chrome cut the first load short as it started: restoring its last tabs (Shield AI,
                        # live), or with a navigation of its own to about:blank (PDT Partners, 2026-11-04)
                _ENDPOINTS[id(page)] = endpoint
                if not self._headless:
                    _HEADED.add(id(page))
                yield page
            finally:
                _ENDPOINTS.pop(id(page), None)
                _HEADED.discard(id(page))
                if pid:
                    KEEPER.forget(pid)
                context.close()

    def launch_options(self, worker: int, system: str = sys.platform) -> dict:
        """How Worker `worker`'s Chrome is launched: real Chrome, headless by
        default (policies.yaml: worker_headless; a minimized or off-screen window stops painting on macOS, and
        the dashboard shows the page anyway), with Chrome's sandbox on
        (Playwright turns it off by default, and Chrome then shows an
        "unsupported command-line flag" bar).

        On Linux the Chrome finder names the binary: Playwright's channel "chrome" looks only at
        /opt/google/chrome/chrome, which NixOS doesn't have."""
        on_linux = self._channel == "chrome" and system not in (chrome_finder.MAC, chrome_finder.WINDOWS)
        return {
            "channel": self._channel,
            **({"executable_path": found} if on_linux and (found := chrome_finder.find(system)) else {}),
            "headless": self._headless,
            "chromium_sandbox": True,
            "viewport": VIEWPORT,
            "user_agent": chrome_finder.user_agent(),  # installed Chrome's, never "HeadlessChrome"
            "args": [
                "--remote-debugging-port=0",  # Chrome picks a free port and writes it to DevToolsActivePort
                "--hide-crash-restore-bubble",  # a Worker stopped mid-run must not offer to restore its tabs
                # Any DevTools port or pipe sets navigator.webdriver, and Google's sign-in then refuses
                # Sign in with Google ("This browser or app may not be secure", KLA, 2026-11-03).
                NOT_WEBDRIVER,
            ],
        }

    def show(self, worker: int) -> bool:
        """Bring Worker `worker`'s Chrome window to the front, as Lisul asked
        in the Apply window; False if it has none (headless, or not open).
        On the Mac FocusKeeper brings it, so it stays in front as his app. On
        Windows and Linux there is no FocusKeeper, and Chrome itself brings it
        (`activate`), as it does on the Mac when FocusKeeper can't. Only a
        Chrome that chrome_pid finds on the profile: Chrome leaves its
        DevToolsActivePort file behind when it quits, and another Chrome may
        listen on that port later."""
        if self._headless:
            return False
        pid = chrome_pid(self._profiles / f"worker-{worker + 1}")
        return bool(pid) and (KEEPER.bring(pid) or activate(self.endpoint(worker)))

    def in_front(self, worker: int) -> bool:
        """Whether Worker `worker`'s Chrome window is the front app: Lisul is in it (KAN-855)."""
        pid = None if self._headless else chrome_pid(self._profiles / f"worker-{worker + 1}")
        return bool(pid) and KEEPER.front() == pid

    def endpoint(self, worker: int) -> str | None:
        """Where another client (the dashboard) can reach Worker `worker`'s
        browser over CDP, while it is open."""
        try:
            return f"http://127.0.0.1:{int((self._profiles / f'worker-{worker + 1}' / 'DevToolsActivePort').read_text(encoding="utf-8").split()[0])}"
        except (OSError, ValueError, IndexError):
            return None


class ProfileInUse(Exception):
    """A Worker profile is open in another browser."""


def activate(endpoint: str | None) -> bool:
    """Bring the Chrome at CDP `endpoint` to the front through Chrome itself, with no OS call: its most recently
    used page's tab and window come forward. `/json/list` lists the pages, the most recently used first, and
    `/json/activate` is the DevTools HTTP form of Page.bringToFront. False when no page answered."""
    if not endpoint:
        return False
    try:
        with urllib.request.urlopen(f"{endpoint}/json/list", timeout=5) as listed:
            page = next(target["id"] for target in json.load(listed) if target.get("type") == "page")
        with urllib.request.urlopen(f"{endpoint}/json/activate/{page}", timeout=5) as done:
            return done.status == 200
    except (OSError, ValueError, KeyError, TypeError, StopIteration):  # no Chrome there now, or no page
        return False


def _no_saved_passwords(profile: Path) -> None:
    """Turn off Chrome's offer to save a password in `profile`, before Lisul signs in there."""
    preferences = profile / "Default" / "Preferences"
    try:
        settings = json.loads(preferences.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        settings = {}
    settings["credentials_enable_service"] = False
    settings.setdefault("profile", {})["password_manager_enabled"] = False
    preferences.parent.mkdir(parents=True, exist_ok=True)
    preferences.write_text(json.dumps(settings), encoding="utf-8")


def _copy(source: Path, profile: Path) -> None:
    shutil.rmtree(profile, ignore_errors=True)
    shutil.copytree(source, profile, symlinks=True, ignore=NOT_COPIED)


def cdp_endpoint(page: Page) -> str:
    """Where another client (Playwright MCP) can attach to the browser of a
    page a Worker opened."""
    return _ENDPOINTS[id(page)]


def headed(page: Page) -> bool:
    """Whether a page a Worker opened shows in a Chrome window of its own."""
    return id(page) in _HEADED


def reconnect_cdp(profile: Path, headed: bool = False) -> tuple[Page, Callable]:
    """Attach a fresh Playwright instance to a Chrome that is still running
    after a CDP WebSocket drop (KAN-1009, Windows).  Returns the first page
    and a cleanup callable that disconnects without quitting Chrome.

    Raises on any failure (Chrome gone, port file missing, no page) so the
    caller can fall back to the idle sleep loop."""
    port = _port_now(profile)
    endpoint = f"http://127.0.0.1:{port}"
    # Confirm Chrome is alive before starting a Playwright subprocess.
    with urllib.request.urlopen(f"{endpoint}/json/version", timeout=5):
        pass
    pw = sync_playwright().start()
    try:
        browser = pw.chromium.connect_over_cdp(endpoint)
        pages = browser.contexts[0].pages if browser.contexts else []
        if not pages:
            raise RuntimeError("Chrome has no open page")
        page = pages[0]
        _ENDPOINTS[id(page)] = endpoint
        if headed:
            _HEADED.add(id(page))
    except Exception:
        pw.stop()
        raise

    def cleanup():
        _ENDPOINTS.pop(id(page), None)
        _HEADED.discard(id(page))
        try:
            browser.close()
        except Exception:
            pass
        pw.stop()

    return page, cleanup


def _port_now(profile: Path) -> int:
    """Read the CDP port from DevToolsActivePort without waiting.  Raises
    when the file is missing or empty (Chrome is gone)."""
    active = profile / "DevToolsActivePort"
    try:
        text = active.read_text(encoding="utf-8").strip()
    except OSError:
        raise RuntimeError(f"DevToolsActivePort missing for {profile.name}")
    if not text:
        raise RuntimeError(f"DevToolsActivePort empty for {profile.name}")
    return int(text.split()[0])


def _port(profile: Path) -> int:
    active = profile / "DevToolsActivePort"
    for _ in range(100):
        if active.exists() and active.read_text(encoding="utf-8").strip():
            return int(active.read_text(encoding="utf-8").split()[0])
        time.sleep(0.05)
    raise RuntimeError(f"Chrome never opened its DevTools port for {profile.name}")
