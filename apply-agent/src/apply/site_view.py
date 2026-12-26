"""The website's own pages in WorkIt Auto Apply's window (D36, W14 of docs/desktop_application_auto_apply.md): a second
web view, cut off from the app's bridge. docs/apply-window.md, "The website's pages (Option B)", has the why.

The app's page talks to Python through pywebview's bridge (`jsBridge`, app_window.Bridge), which can start runs, drive
Chrome and press through the submit guards. pywebview registers that handler for every frame of its web view, from any
origin, and injects `window.pywebview` after every navigation, so a website page loaded into that web view, or framed by
it, could call any Bridge method, `_private` ones too (pywebview's js_bridge_call skips no underscore). So the website
never loads there. It loads here, in a WKWebView of its own:

- its own WKWebViewConfiguration and WKUserContentController, with one message handler, HANDLER, and no user script;
- its own data store, kept in memory only (`nonPersistentDataStore`): nothing of its session is written to disk, and
  its storage is never shared with the app's page;
- HANDLER takes only what `read` accepts: a JSON object of MESSAGES' shape, from the main frame, from the website's
  own origin (WKFrameInfo's securityOrigin, never the web view's URL). Today it only logs (`on_message`);
- `decide` is its navigation policy: the website's own pages stay, /login and /signup are caught (the app hands the
  web view a new session; Google refuses its sign-in inside an app's web view), any other site's link opens in the
  default browser, and anything else (data:, blob:, file:, the app's own scheme, about:) never loads as the page;
- it opens no window: window.open and target="_blank" give no new web view (a new one would take the same handler);
- a resume's file picker (NSOpenPanel), downloads (to the Downloads folder), Cmd+R, Cmd+[ and Cmd+] are its own.

Where it sits (option (a), docs/apply-window.md): the app draws the rail and the bar, and this web view fills only the
page area under the bar and right of the rail. The window's content view becomes a Frame holding the app's web view
and this one, so the app can raise its own page over this one while a menu or dialog of its own is open (`cover`).

Everything above `_classes` is plain Python, tested with no window (tests/test_site_view.py, in CI). The native part
is tested in WebKit on a Mac (tests/test_site_view_webkit.py), with hostile pages that try every way to the bridge.
"""

import json
import os
import queue
import re
import secrets
import shutil
import sys
import tempfile
import threading
import time
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple
from urllib.parse import parse_qs, unquote, urlencode, urlsplit, urlunsplit

HANDLER = "workitApp"  # the one message handler the website's pages see (window.webkit.messageHandlers.workitApp)
VERSION = 1  # every message carries {"v": VERSION}; a new shape is a new version, never a changed one
MAX_MESSAGE = 4096  # a message's JSON, in characters
MAX_PATH = 2048
# What the website may say, and each field's kind. Each one only tells the app something; none asks it to act on a job,
# a form or this Mac, and none ever will: the website's origin runs code the app doesn't vet.
MESSAGES: dict[str, dict[str, str]] = {
    "ready": {"path": "path"},  # the website's in-the-app mode has drawn a page
    "page": {"path": "path"},  # the website moved to another page on its own (the rail follows)
    "signed-out": {},  # the website lost its session: the app hands it a new one
    # The student's queue changed on WorkIt (queued, removed, Undo). The app reads the queue from WorkIt itself and its
    # own rule decides what to start: the message carries nothing to act on.
    "queue-changed": {},
}
# The website's own pages the web view never shows: the app signs in, in the default browser (D12).
SIGN_IN_PATHS = ("/login", "/signup")
# The website's hand-over (workit.WEB_VIEW_PAGE): it signs the web view in to the account a one-time code names, for a
# load no page started. Only the app's own load of it may go (SiteView.load_hand_over): a page's new window to it was
# loaded by the app, said "Sec-Fetch-Site: none", and signed the web view in to an attacker's account (2026-12-03,
# the adversarial review).
HAND_OVER_PATHS = ("/app-session",)
# The app loads the hand-over as a POST, the code and the page asked for in its body (hand_over_request), never in an
# address: with the code in the address's fragment, the page the hand-over replaced read it from the new history entry
# as it unloaded (pageswap), and an error answer to the load kept it in the back list for the next page to read in
# navigation.entries() (2026-12-24, the adversarial review's third round, tests/test_site_view_webkit.py).
HAND_OVER_FIELDS = ("code", "next")
# A query no page can know, new at each hand-over (fresh_hand_over). A website page that moved its own address to the
# hand-over's (`history.replaceState`) got the app's load as a move inside itself: no request went out, the page stayed,
# and the student's code was in its fragment, for it to send anywhere (2026-12-22, the adversarial review).
LOAD_KEY = "load"
MOVE_WAIT = 5.0  # how long a rail press's move through the website's hook may take before the address is loaded

# decide's answers.
ALLOW = "allow"  # load it here
BROWSER = "browser"  # open it in the default browser, and stay
SIGNED_OUT = "signed-out"  # the website's sign-in: stay, and tell the app (on_signed_out)
REFUSE = "refuse"  # load nothing
OUTSIDE = ("http", "https", "mailto")  # what the default browser may be handed
IN_FRAMES = ("http", "https", "about", "blob", "data")  # what a frame inside the page may load: it never reaches HANDLER
DEFAULT_PORTS = {"http": 80, "https": 443}
OUTSIDE_EVERY = 1.0  # at most one page opened in the default browser a second, so a page can't flood it
# Downloads: DOWNLOADS_AT_ONCE at once, then one each DOWNLOAD_EVERY, DOWNLOADS_MOST in all for a web view (a
# sign-out's new one, or the app's next launch, starts again), each DOWNLOAD_LARGEST at most (Allowance,
# _too_large). A website page's script, with no press, saved a file each time it clicked a link it made, under any
# name of a kept kind ("WorkIt - Reset Your Password.pdf", then " (1)", " (2)"...), with no end (2026-12-24, the
# review's fourth round); one each 3 s with no allowance dropped the website's own second download, the resume
# editor's Word file a second after its PDF, with no word to anyone (the fifth); and a rate with no total, and no
# size, still filled the disk, 1200 files an hour of any size (the sixth). A press can't tell them apart: the website
# saves its file after an await on its server, which WebKit no longer counts as the student's press. The website's
# resumes are well under a megabyte.
DOWNLOADS_AT_ONCE = 5
DOWNLOAD_EVERY = 1.0
DOWNLOADS_MOST = 100
DOWNLOAD_LARGEST = 10 * 1024 * 1024
# Each download writes into a hidden folder of its own in Downloads (PARTS), looked at each DOWNLOAD_WATCH seconds,
# and goes into Downloads under a free name only once it finishes within DOWNLOAD_LARGEST. Written straight into
# Downloads, a page filled the disk all the same (2026-12-25, the review's seventh round): a download that failed
# kept its part at any size, one with no length or a gzip one (whose length is the packed one) was checked only at
# its end, a stream with no end never, and one ran on after a sign-out; and a part could not be told from another
# file of its name, which a cancel must never delete.
DOWNLOAD_WATCH = 0.25
PARTS = ".WorkIt download "
NAME_BYTES = 200  # a file's name, in UTF-8 bytes: the disk takes 255, and 200 characters of emoji were 800


class Allowance:
    """At most `at_once` takes at once, then one each `every` seconds, and `most` in all: a token bucket, on the
    caller's clock."""

    def __init__(self, at_once: int, every: float, most: int):
        self.at_once, self.every, self.most = at_once, every, most
        self.left, self.at, self.taken = float(at_once), None, 0

    def take(self, now: float) -> bool:
        if self.at is not None:
            self.left = min(float(self.at_once), self.left + (now - self.at) / self.every)
        self.at = now
        if self.left < 1 or self.taken >= self.most:
            return False
        self.left -= 1
        self.taken += 1
        return True


def _downloads() -> Allowance:
    return Allowance(DOWNLOADS_AT_ONCE, DOWNLOAD_EVERY, DOWNLOADS_MOST)


def _too_large(size: int | None) -> bool:
    """A download past DOWNLOAD_LARGEST; an unknown size (None, or WebKit's -1) is checked once it is written."""
    return size is not None and size > DOWNLOAD_LARGEST


# The header the app's own hand-over post carries (_post), which the website's /app-session asks for
# (frontend/src/app/app-session/hand-over.ts, APP_HEADER). No form or move of a page can send a header, and a script's
# fetch() of another site that adds one is asked first (CORS), which /app-session never answers. A WebKit that sends no
# fetch metadata (Safari before 16.4, macOS 13.0 to 13.2) left the website only "Origin: null" to go by, which any
# page makes at will: a form under no-referrer, or in a sandboxed frame (2026-12-24, the review's fourth round).
APP_HEADER = ("X-WorkIt-App", "web-view")


class NotTaken(ValueError):
    """A message HANDLER refused, with the reason (logged, never shown to the page)."""


class NotBuilt(RuntimeError):
    """The web view can't be built here (attach): the window's rail then opens the website in the browser."""



# The web view runs no service worker (2026-12-24): one on the website's origin answered the app's hand-over load on the
# Mac itself, before any request left, so its page read the student's code from the address, committed as the app's own
# load, and its post of another code went through (the adversarial review's second round, 2026-12-22;
# tests/test_site_view_webkit.py's worker run, where the worker answers when this is off). Dropping the registrations
# before the load did not help: WebKit keeps a worker that controls the open page. The website registers none, so its
# pages lose nothing. WebKit's switch is private (WKPreferences' features). A WebKit without it gets no web view
# (NotBuilt): with a warning only, every hand-over there was open to a worker again (2026-12-24, the review's third
# round).
SERVICE_WORKERS = "ServiceWorkersEnabled"
SERVICE_WORKERS_OFF = True  # tests/site_view_host.py's --keep-workers sets False: the control run


def _no_service_workers(prefs) -> bool:
    """Turn WebKit's service workers off in `prefs`; whether it could."""
    for listed, setter in (("_features", "_setEnabled:forFeature:"),
                           ("_experimentalFeatures", "_setEnabled:forExperimentalFeature:")):
        try:
            found = [f for f in getattr(type(prefs), listed)() if str(f.key()) == SERVICE_WORKERS]
            if found and prefs.respondsToSelector_(setter):
                getattr(prefs, setter.replace(":", "_"))(False, found[0])
                return True
        except Exception:  # a WebKit without the list: the next, else none
            continue
    return False


def hand_over_request(url: str) -> tuple[str, bytes]:
    """WorkIt.web_view_link's address (`/app-session#code=…&next=…`) as the app's POST of it: the address to load, at a
    fresh LOAD_KEY and with no fragment, and the form body that carries the code and the page (HAND_OVER_FIELDS)."""
    parts = urlsplit(url)
    given = parse_qs(parts.fragment)
    body = urlencode([(name, given[name][0]) for name in HAND_OVER_FIELDS if name in given]).encode()
    return fresh_hand_over(urlunsplit(parts._replace(fragment=""))), body


def fresh_hand_over(url: str) -> str:
    """The hand-over's address with a new random `LOAD_KEY` in its query, so that the app's load of it is always a load
    of a new page: never a move inside a page that set its own address to the hand-over's, which kept the page and gave
    it the code (LOAD_KEY). The website's hand-over page reads only the fragment, and takes the query off its address
    with the fragment."""
    parts = urlsplit(url)
    query = "&".join(q for q in (parts.query, f"{LOAD_KEY}={secrets.token_urlsafe(16)}") if q)
    return urlunsplit(parts._replace(query=query))

@dataclass(frozen=True)
class Site:
    """The website's origin: scheme, host and port, the default port spelled out."""

    scheme: str
    host: str
    port: int

    @classmethod
    def of(cls, url: str) -> "Site":
        parts = urlsplit(url)
        scheme = parts.scheme.lower()
        if scheme not in DEFAULT_PORTS or not parts.hostname:
            raise ValueError(f"not a website's address: {url!r}")
        return cls(scheme, parts.hostname.lower(), parts.port or DEFAULT_PORTS[scheme])

    def url(self, path: str = "/") -> str:
        port = "" if self.port == DEFAULT_PORTS[self.scheme] else f":{self.port}"
        return f"{self.scheme}://{self.host}{port}{path}"

    def owns(self, url: str) -> bool:
        """`url` is on this origin exactly (scheme, host and port)."""
        try:
            parts = urlsplit(url)
            port = parts.port
        except ValueError:
            return False
        scheme = parts.scheme.lower()
        return (scheme == self.scheme and (parts.hostname or "").lower() == self.host
                and (port or DEFAULT_PORTS.get(scheme)) == self.port)

    def is_origin(self, scheme: str, host: str, port: int) -> bool:
        """An origin as WebKit reports it (WKSecurityOrigin: port 0 for the scheme's default) is this one."""
        scheme = (scheme or "").lower()
        return (scheme == self.scheme and (host or "").lower() == self.host
                and (port or DEFAULT_PORTS.get(scheme)) == self.port)


def decide(url: str, site: Site, main_frame: bool, catch: tuple[str, ...] = SIGN_IN_PATHS,
           hand_over: bool = False) -> str:
    """What the web view does with a navigation to `url`: ALLOW, BROWSER, SIGNED_OUT or REFUSE. A frame inside the page
    may load the web's own schemes (IN_FRAMES): it can't reach HANDLER, which takes the main frame only. The page itself
    is only ever the website's own origin. The website's hand-over goes only as the app's own load, in no frame: a
    frame's post there, a sandboxed one's with "Origin: null", reached the website, where only its fetch metadata
    refused it, and a Mac whose WebKit sends none (macOS 13.0 to 13.2) would have signed the web view in to the
    account its code named (2026-12-24, the adversarial review's fourth round)."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return REFUSE
    scheme = parts.scheme.lower()
    path = "/" + unquote(parts.path).lstrip("/")
    if site.owns(url) and not (hand_over and main_frame) and any(path == p or path.startswith(p + "/")
                                                                 for p in HAND_OVER_PATHS):
        return REFUSE
    if not main_frame:
        return ALLOW if scheme in IN_FRAMES else REFUSE
    if site.owns(url):
        return SIGNED_OUT if any(path == p or path.startswith(p + "/") for p in catch) else ALLOW
    if scheme in OUTSIDE and (scheme == "mailto" or parts.hostname):
        return BROWSER
    return REFUSE


def _path(value) -> bool:
    return (isinstance(value, str) and 0 < len(value) <= MAX_PATH and value.startswith("/")
            and not value.startswith("//") and "\\" not in value and not re.search(r"[\x00-\x1f\x7f]", value))


is_path = _path  # what `show` and `attach` load: a path on the website's own origin, never another address

# The website's way in for the app (frontend's lib/workit-app.ts, APP_HOOK and AppNavigation; 2026-12-03): in the app's
# mode its page holds window.__workitApp, whose go(path) moves the page with Next's router, as a link does, and whose
# prefetch(path) fetches a page ahead of a click. `show` loaded the page's address for every rail press, so the whole
# page drew again each time, its scripts and shell too, with a skeleton on every press (0.8 to 3.2 s, measured that
# day); through the router a page seen in the last minutes draws at once. The app asks; the page only answers whether
# it took the path. Nothing here reads more than that one yes or no from the page.
HOOK = "__workitApp"
HOOK_CALLS = ("go", "prefetch")


# WebKit runs its public evaluate as the student's gesture, so the page's hook, called on a hover over a rail row, could
# open a window or send the browser anywhere inside the app's own call (2026-12-03, the adversarial review). The hook
# runs through WebKit's no-gesture evaluate; a WebKit without it gets no hook call: a press then loads the address.
NO_PRESS = "_evaluateJavaScriptWithoutUserGesture:completionHandler:"


def _in_page(web, script: str, done) -> None:
    """`script` in the website's page, never as a press; `done(value, error)` on the main thread."""
    import objc

    if not web.respondsToSelector_(NO_PRESS):
        done(None, "no no-gesture evaluate")
        return
    objc.registerMetaDataForSelector(b"WKWebView", NO_PRESS.encode(), {
        "arguments": {3: {"callable": {"retval": {"type": b"v"},
                                       "arguments": {0: {"type": b"^v"}, 1: {"type": b"@"}, 2: {"type": b"@"}}}}}})
    web._evaluateJavaScriptWithoutUserGesture_completionHandler_(script, done)


def hook_call(name: str, path: str) -> str:
    """The script that asks the website's page to `name` (go, prefetch) `path`: `true` only when the page has the hook
    and took the path. The path goes in as JSON, never as pasted text, and is checked first."""
    if name not in HOOK_CALLS:
        raise ValueError(f"not a hook call: {name!r}")
    if not _path(path):
        raise ValueError(f"not a path: {path!r}")
    return (f"(() => {{ const hook = window.{HOOK}; return !!hook && typeof hook.{name} === 'function'"
            f" && hook.{name}({json.dumps(path)}) === true; }})()")

KINDS: dict[str, Callable[[object], bool]] = {"path": _path}


def read(text: str, site: Site, origin: tuple[str, str, int], main_frame: bool) -> dict:
    """The message a page posted to HANDLER (`text`: its body as JSON), or NotTaken. `origin` is the posting frame's
    (WKFrameInfo.securityOrigin: scheme, host, port), never the web view's address: a frame of another site inside the
    website's page has the website's address and its own origin."""
    if not main_frame:
        raise NotTaken("not the main frame")
    if not site.is_origin(*origin):
        raise NotTaken("not the website's origin")
    if not isinstance(text, str) or len(text) > MAX_MESSAGE:
        raise NotTaken("too long")
    try:
        body = json.loads(text, parse_constant=_no_constant)
    except (ValueError, RecursionError) as error:
        raise NotTaken("not JSON") from error
    if not isinstance(body, dict):
        raise NotTaken("not an object")
    if type(body.get("v")) is not int or body["v"] != VERSION:
        raise NotTaken("not version 1")
    kind = body.get("type")
    if not isinstance(kind, str) or kind not in MESSAGES:
        raise NotTaken("no such type")
    fields = MESSAGES[kind]
    if set(body) != {"v", "type", *fields}:
        raise NotTaken("not that type's fields")
    for name, of in fields.items():
        if not KINDS[of](body[name]):
            raise NotTaken(f"{name} is not a {of}")
    return body


def _no_constant(name: str):
    raise ValueError(name)


# The kinds of file the web view keeps: the website's resumes (PDF, Word's .docx, LaTeX) and text; never .doc, which
# can hold macros and which the website never makes (the review's fifth round). A website page's script saved
# a blob named "Open Me.command" with no press, which a double-click in Downloads ran (2026-12-24, the review's third
# round). Each file it keeps is marked as downloaded (_mark_downloaded), so macOS asks before it opens anything odd.
KEEPS = (".pdf", ".docx", ".tex", ".txt", ".md")


def may_keep(name: str | Path) -> bool:
    """A download named `name` (file_name's) is a kind of file the web view keeps (KEEPS)."""
    return Path(name).suffix.lower() in KEEPS


def may_save(url: str, site: Site) -> bool:
    """A file the web view may save into Downloads: one from the website's own origin, or a blob the website made.
    Never a data: file, nor another site's: a frame of another site inside the page could fill Downloads."""
    return site.owns(url) or (url.lower().startswith("blob:") and site.owns(url[5:]))


def file_name(suggested: str | None, folder: Path) -> Path:
    """Where a download goes: its suggested name, made safe (no folder, no hidden file, at most NAME_BYTES bytes),
    never over a file there. A name cut at 200 characters was past the disk's 255 bytes in emoji, and the look for a
    file there raised inside WebKit's call (the review's seventh round)."""
    # ":" goes first: Windows reads "a:" as a drive, and Path.name dropped it there, so each OS named it apart
    name = Path(str(suggested or "").replace(":", "_")).name.strip().lstrip(".")
    name = re.sub(r"[\x00-\x1f\x7f/:]", "_", name) or "download"
    stem, dot, ext = name.rpartition(".")
    stem, ext = (stem, dot + ext) if stem else (name, "")
    ext = _cut(ext, 16)
    stem = _cut(stem, NAME_BYTES - len(ext.encode("utf-8"))) or "download"
    target, n = folder / f"{stem}{ext}", 1
    while target.exists():
        target, n = folder / f"{stem} ({n}){ext}", n + 1
    return target


def _cut(text: str, most: int) -> str:
    """`text` cut to at most `most` bytes of UTF-8, never inside a letter."""
    return text.encode("utf-8")[:most].decode("utf-8", "ignore")


class _Saving(NamedTuple):
    """A download under way."""

    part: Path  # the file WebKit writes, alone in a folder of its own (PARTS)
    name: str  # the name the website gave it, for its place in Downloads
    source: str  # the file's address, and the page's, for its mark (_mark_downloaded)
    page: str


def _size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def _clear(folder: Path) -> None:
    """Delete a download's own folder (PARTS) and what it holds; never another folder."""
    if folder.name.startswith(PARTS):
        shutil.rmtree(folder, ignore_errors=True)


def _clear_parts(downloads: Path) -> None:
    """The folders downloads left when the app stopped before they finished."""
    try:
        for folder in downloads.glob(PARTS + "*"):
            if folder.is_dir() and not folder.is_symlink():
                _clear(folder)
    except OSError:
        pass


def _place(part: Path, name: str, folder: Path) -> Path:
    """Put a finished download's file into `folder` under file_name's free name, by a link, which fails on a name that
    is there where a move would replace it. Named one at a time, at the finish, no two get one name, whatever their
    case: named as they began, two of one name at once got the same file and WebKit failed the second (CI and the
    review's seventh round, 2026-12-25)."""
    for _ in range(1000):
        target = file_name(name, folder)
        try:
            os.link(part, target)
            return target
        except FileExistsError:
            continue  # a file of that name came in between
    raise OSError(f"no free name in {folder} for {name}")


def _after(delay: float, call: Callable[[], object]) -> None:
    from PyObjCTools import AppHelper

    AppHelper.callLater(delay, call)


class SiteView:
    """The website's web view in a pywebview window (Mac only), made by `attach`. Its methods may be called from any
    thread: each runs on the main thread. Its callbacks (on_message, on_signed_out, on_page, on_event) run in order on
    a thread of their own, never the main thread: a callback that waited on the window (pywebview's evaluate_js)
    held the main thread waiting for itself, and the window never drew (found in the try-out, 2026-12-02)."""

    def __init__(self, site: Site, *, on_message: Callable[[dict], None] | None = None,
                 on_signed_out: Callable[[str], None] | None = None, on_page: Callable[[str], None] | None = None,
                 on_event: Callable[[str, str], None] | None = None, open_outside: Callable[[str], object] | None = None,
                 downloads: Path | None = None, catch: tuple[str, ...] = SIGN_IN_PATHS):
        self.site = site
        self.on_message = on_message or (lambda message: self._say("message", json.dumps(message)))
        self.on_signed_out = on_signed_out or (lambda url: self._say("signed-out", url))
        self.on_page = on_page or (lambda path: None)
        self.on_event = on_event
        self.open_outside = open_outside or webbrowser.open
        self.downloads = downloads or Path.home() / "Downloads"
        self.catch = catch
        self.web = self.frame = self.app = self._delegate = self.panel = None
        self._outside_at = 0.0
        self._downloads = _downloads()
        # The hand-over address the app itself is posting (load_hand_over), let through once. No page's move there
        # goes, a post included: the website's hand-over page once posted the code itself, and the gate that let its
        # post through opened for an error answer too (2026-12-24, the adversarial review's third round).
        self._hand_over: str | None = None
        self._shown: str | None = None  # the address the newest show asked for
        self._saving: dict = {}  # each download under way (WKDownload): its _Saving
        self._watching = False  # _watch is due
        self._cleared = False  # the folders a stopped app's downloads left are gone (_clear_parts)
        self._calls: queue.Queue = queue.Queue()
        threading.Thread(target=self._call_back, daemon=True, name="site-view").start()

    def _call_back(self) -> None:
        while True:
            call, args = self._calls.get()
            try:
                call(*args)
            except Exception:  # one callback's failure never stops the next
                _broke("a callback")

    def _later(self, call: Callable, *args) -> None:
        self._calls.put((call, args))

    def _say(self, kind: str, detail: str) -> None:
        if self.on_event:
            self._later(self.on_event, kind, detail)
        else:
            print(f"site view: {kind}: {detail[:300]}", flush=True)

    # Called by the delegate, on the main thread.
    def _outside(self, url: str) -> None:
        now = time.monotonic()
        if now - self._outside_at < OUTSIDE_EVERY:
            self._say("refused", f"too soon for the browser: {url}")
            return
        self._outside_at = now
        self._say("browser", url)
        self._later(self.open_outside, url)

    def _message(self, text: str, origin: tuple[str, str, int], main_frame: bool) -> None:
        try:
            message = read(text, self.site, origin, main_frame)
        except NotTaken as refused:
            self._say("refused message", f"{refused} from {origin[0]}://{origin[1]}:{origin[2]}")
            return
        self._later(self.on_message, message)

    # The app's calls.
    def show(self, path: str = "/") -> None:
        """Show the website's `path` in the web view: moved by the page's own router when the website's page is in
        (HOOK), as a link moves it, else loaded."""
        if not _path(path):
            raise ValueError(f"not a path: {path!r}")
        url = self.site.url(path)

        def go() -> None:
            self._shown = url
            self.web.setHidden_(False)
            if not self._on_site():
                _load(self.web, url)
                return
            before = urlsplit(self.url()).path
            asked = self.web  # a sign-out since (forget) closed it: its late answer loads nothing into the new one

            def moved() -> None:  # on the main thread, MOVE_WAIT after a yes
                if self.web is asked and self._shown == url and before != urlsplit(url).path \
                        and urlsplit(self.url()).path == before:
                    self._say("refused", f"the hook said yes and moved nothing: loading {url}")
                    _load(self.web, url)

            def answered(value, error) -> None:  # the page's yes or no, on the main thread
                if self.web is not asked or self._shown != url:
                    return
                if error is not None or value is not True:
                    _load(self.web, url)
                    return
                # A yes that moves nothing kept the page and any code put in it (2026-12-03, the adversarial review).
                threading.Timer(MOVE_WAIT, lambda: _main(moved)).start()

            _in_page(self.web, hook_call("go", path), answered)

        _main(go)

    def load_hand_over(self, url: str) -> None:
        """Post the website's hand-over (`HAND_OVER_PATHS`, WorkIt.web_view_link's address): the one load of it that
        decide lets through, used once, at an address no page knows (fresh_hand_over), with the code in its body
        (hand_over_request). A page's own move, post or new window to it is refused."""
        if not self.site.owns(url) or not any(urlsplit(url).path == p for p in HAND_OVER_PATHS):
            raise ValueError(f"not the website's hand-over: {url!r}")
        url, body = hand_over_request(url)
        self._hand_over = url

        def go() -> None:
            # Shown, as show() shows its page: the window's sign-in, first run and Removed screens hide the web view,
            # and the next rail press hands over, so the page loaded under a lit row and the page area stayed blank
            # (2026-12-24, the user's report).
            self.web.setHidden_(False)
            _post(self.web, url, body)

        _main(go)

    def forget(self) -> None:
        """Drop the website's page and every other thing the web view keeps (cookies, storage, caches, its history):
        the window's student signed out, or another one signed in. The web view is closed and a new one, with a data
        store of its own, takes its place, hidden till the next show. Emptying the old one's data store left its page
        running: it planted a cookie and storage after the removal, which the next student's page loaded with, and Back
        brought the last student's page back from WebKit's cache (2026-12-24, the review's third round). Before that,
        a page still in the web view drew the last student's data through its router (2026-12-03)."""

        def go() -> None:
            self._hand_over = None
            self._shown = None
            for item in list(self._saving):  # they ran on after the web view closed (the review's seventh round)
                self._drop(item, "signed out")
            self._downloads = _downloads()  # the next student's own
            if self.web is not None:
                _replace_web(self)

        _main(go)

    # Downloads, on the main thread: WebKit's download delegate and the watch.
    def _start_download(self, item, response, name: str | None) -> Path | None:
        """The file WebKit writes `item` into, or None to refuse it: a kind the web view keeps (KEEPS), not past
        DOWNLOAD_LARGEST by the size it gives, within the allowance; alone in a folder of its own (PARTS)."""
        named = file_name(name, self.downloads)
        if not may_keep(named):  # KEEPS: nil cancels the download, and nothing is written
            self._say("refused download", named.name)
            return None
        size = response.expectedContentLength() if response is not None else None
        if _too_large(size):
            self._say("refused download", f"too large ({size} bytes): {named.name}")
            return None
        if not self._downloads.take(time.monotonic()):
            self._say("refused download", f"too many: {named.name}")
            return None
        if not self._cleared:
            self._cleared = True
            _clear_parts(self.downloads)
        folder = Path(tempfile.mkdtemp(prefix=PARTS, dir=self.downloads))
        try:
            source = response.URL().absoluteString() if response is not None and response.URL() else None
            saving = _Saving(folder / named.name, str(name or ""), str(source or ""), self.url())
            if not self._watching:
                _after(DOWNLOAD_WATCH, self._watch)
                self._watching = True
        except Exception:
            _clear(folder)
            raise
        self._saving[item] = saving
        self._say("download", named.name)
        return saving.part

    def _watch(self) -> None:
        """Cancel each download past DOWNLOAD_LARGEST as it writes, and look again in DOWNLOAD_WATCH seconds while one
        is under way."""
        for item, saving in list(self._saving.items()):
            if _too_large(_size(saving.part)):
                self._drop(item, "too large while written")
        if self._saving:
            _after(DOWNLOAD_WATCH, self._watch)
        else:
            self._watching = False

    def _drop(self, item, why: str) -> None:
        """Cancel `item` and delete what it wrote: the app resumes no download."""
        saving = self._saving.pop(item, None)
        if saving is None:
            return
        self._say("refused download", f"{why}: {saving.part.name}")
        try:
            item.cancel_(lambda _data: _clear(saving.part.parent))
        except Exception:
            _broke("a download's cancel")
        _clear(saving.part.parent)  # at once as well: the cancel's answer can come late, or never

    def _finish(self, item) -> None:
        """A download is written: into Downloads under a free name, marked as downloaded, if it is within
        DOWNLOAD_LARGEST (a size unknown as it began, its last part past the watch's last look)."""
        saving = self._saving.pop(item, None)
        if saving is None:
            return
        try:
            if not saving.part.exists():
                self._say("download failed", f"nothing written: {saving.part.name}")
            elif _too_large(_size(saving.part)):
                self._say("refused download", f"too large once written: {saving.part.name}")
            else:
                _mark_downloaded(saving.part, saving.source, saving.page)  # marked before Downloads shows it
                self._say("downloaded", _place(saving.part, saving.name, self.downloads).name)
        finally:
            _clear(saving.part.parent)

    def _failed(self, item, why: str) -> None:
        saving = self._saving.pop(item, None)
        if saving is not None:
            _clear(saving.part.parent)  # a part never stays: the app resumes no download
        self._say("download failed", why)

    def prefetch(self, path: str) -> None:
        """Have the website's page fetch `path` ahead of a press (the pointer rests on its rail row). Nothing loads or
        shows; with no page of the website in, nothing happens."""
        if not _path(path):
            raise ValueError(f"not a path: {path!r}")
        _main(lambda: self._on_site() and _in_page(self.web, hook_call("prefetch", path), lambda _v, _e: None))

    def _on_site(self) -> bool:
        """The web view holds a page of the website (on the main thread): the hook can only be the website's own."""
        return self.web is not None and self.web.URL() is not None and self.site.owns(self.url())

    def hide(self) -> None:
        """The app shows a screen of its own in the page area, and the keyboard goes back to the app's page: a hidden
        page that held it took every key typed into the app's own screens (2026-12-03, the adversarial review)."""
        def go() -> None:
            window = self.web.window()  # who holds the keyboard is read first: hiding hands it to the window
            held = window.firstResponder() if window is not None else None
            mine = held is not None and hasattr(held, "isDescendantOf_") and held.isDescendantOf_(self.web)
            self.web.setHidden_(True)
            if mine and self.app is not None:
                window.makeFirstResponder_(self.app)

        _main(go)

    def cover(self, on: bool) -> None:
        """The app's page over the website (a menu or dialog of the app's is open), or under it again."""
        _main(lambda: _raise(self.frame, self.app if on else self.web))

    def back(self) -> None:
        _main(lambda: _history(self.web, -1))

    def forward(self) -> None:
        _main(lambda: _history(self.web, 1))

    def reload(self) -> None:
        _main(lambda: self.web.reload_(None))

    def url(self) -> str:
        return str(self.web.URL().absoluteString()) if self.web is not None and self.web.URL() else ""


def attach(window, view: SiteView, path: str = "/", left: float | Callable[[float], float] = 88, top: float = 52,
           system: str = sys.platform, hand_over: str | None = None) -> SiteView:
    """Put `view`'s web view in pywebview `window`'s page area (`left` past the rail, `top` under the bar) and load the
    website's `path`, or `hand_over` in its place: the address that signs the web view in and then opens the page
    (WorkIt.web_view_link, load_hand_over). `left` may be a rule, the rail's width for the window's: it is read again
    on every resize, as the rail turns to a 224px panel from 1280px (KAN-1133). Call it once the window's own page has
    loaded (pywebview sets its content view on that first load), on any thread. The Mac's only today: Windows' would be
    a second WebView2 with its own handler (F4)."""
    if system != "darwin":
        raise NotImplementedError("the website's web view is built for the Mac only (WKWebView); Windows is F4")
    if not _path(path):  # as `show`: "@host/" after the origin would name another site
        raise ValueError(f"not a path: {path!r}")
    done = threading.Event()
    failed: list[Exception] = []
    # A build the main thread runs after attach stopped waiting builds nothing. It built the web view, showed it and
    # posted the student's code once the main thread was free, and the bridge, told NotBuilt, had let go of it: no
    # hide, cover or sign-out reached it again, and the next student found the last one's website on top
    # (2026-12-24, the adversarial review's fourth round).
    turn = threading.Lock()
    started, gave_up = [], []

    def build():
        with turn:
            if gave_up:
                return
            started.append(True)
        try:
            _build(window, view, left, top)
            if hand_over:
                view.load_hand_over(hand_over)
            else:
                _load(view.web, view.site.url(path))
        except Exception as error:  # raised on the calling thread below: on the main thread it would end the app
            failed.append(error)
            # A web view built before the error is closed here: the bridge lets go of a view whose attach failed, so
            # nothing would ever hide it or forget its session (2026-12-24, the review's sixth round).
            if view.web is not None:
                try:
                    _close_web(view.web, view._delegate)
                finally:
                    view.web = None
        finally:
            done.set()

    _main(build)
    if not done.wait(10):
        with turn:
            if not started:
                gave_up.append(True)
                raise NotBuilt("the web view wasn't built in time")
        done.wait()  # under way on the main thread: it ends there, and the bridge keeps what it built
    if failed or view.web is None:
        raise failed[0] if failed else NotBuilt("the web view wasn't built in time")
    return view


def _main(call: Callable[[], object]) -> None:
    import Foundation
    from PyObjCTools import AppHelper

    if Foundation.NSThread.isMainThread():
        call()
    else:
        AppHelper.callAfter(call)


def _load(web, url: str):
    """Load `url` as the app's own load; its WKNavigation (None when WebKit starts none)."""
    import Foundation

    return web.loadRequest_(Foundation.NSURLRequest.requestWithURL_(Foundation.NSURL.URLWithString_(url)))


def _post(web, url: str, body: bytes):
    """Post the form `body` to `url` as the app's own load: a load no page started (`Sec-Fetch-Site: none`), with
    APP_HEADER, which no page's form or move can send."""
    import Foundation

    request = Foundation.NSMutableURLRequest.requestWithURL_(Foundation.NSURL.URLWithString_(url))
    request.setHTTPMethod_("POST")
    request.setValue_forHTTPHeaderField_("application/x-www-form-urlencoded", "Content-Type")
    request.setValue_forHTTPHeaderField_(APP_HEADER[1], APP_HEADER[0])
    request.setHTTPBody_(Foundation.NSData.dataWithBytes_length_(body, len(body)))
    return web.loadRequest_(request)


def _distant_past():
    import Foundation

    return Foundation.NSDate.distantPast()


# The app's Back and Forward run the page's own history.go in WebKit's client world, through its private evaluate with
# no gesture: the public one ran it as the student's press, which WebKit carried into the page's popstate handler, and
# the page opened the browser from it (2026-12-03, the adversarial review).
NO_PRESS_IN_WORLD = ("_evaluateJavaScript:asAsyncFunction:withSourceURL:withArguments:forceUserGesture:inFrame:inWorld:"
                     "completionHandler:")


def _history(web, step: int) -> None:
    """Back (-1) or Forward (1) as the website's own Back link goes: history.go in the page, run in WebKit's client
    world with no press, so the page's code can't change or block it, nor take a press from it. WebKit's own goBack:
    skips each page the website added by its own links (a client-side move, pushState after the click's fetch): three
    such moves, then Cmd+[ went back past all three to the last full load (2026-12-02, signed in). It is the fallback
    when there is no page to run in, or no such evaluate."""
    import objc
    import WebKit

    def fallback(_value, error):
        if error is not None:
            (web.goBack_ if step < 0 else web.goForward_)(None)

    if web.URL() is None or not web.respondsToSelector_(NO_PRESS_IN_WORLD):
        fallback(None, True)
        return
    objc.registerMetaDataForSelector(b"WKWebView", NO_PRESS_IN_WORLD.encode(), {
        "arguments": {9: {"callable": {"retval": {"type": b"v"},
                                       "arguments": {0: {"type": b"^v"}, 1: {"type": b"@"}, 2: {"type": b"@"}}}}}})
    web._evaluateJavaScript_asAsyncFunction_withSourceURL_withArguments_forceUserGesture_inFrame_inWorld_completionHandler_(
        f"history.go({int(step)}); return true;", True, None, {}, False, None, WebKit.WKContentWorld.defaultClientWorld(),
        fallback)


def _raise(frame, top) -> None:
    import AppKit

    others = [v for v in frame.subviews() if v is not top]
    if others and frame.subviews()[-1] is not top:
        frame.addSubview_positioned_relativeTo_(top, AppKit.NSWindowAbove, others[-1])


def page_area(width: float, height: float, left: float | Callable[[float], float], top: float) -> tuple:
    """The web view's place in a content view `width` by `height`: (x, y, width, height), right of the rail and under
    the bar, never less than nothing."""
    x = left(width) if callable(left) else left
    return x, top, max(width - x, 0), max(height - top, 0)


def _build(window, view: SiteView, left: float | Callable[[float], float], top: float) -> None:
    import AppKit
    from webview.platforms.cocoa import BrowserView

    config = _configuration(view)  # first: a WebKit that can't run the web view safely leaves the window as it was
    native = window.native
    app = BrowserView.instances[window.uid].webview
    Frame, _Web, Delegate = _classes()

    frame = Frame.alloc().initWithFrame_(native.contentView().frame())
    frame.setAutoresizingMask_(AppKit.NSViewWidthSizable | AppKit.NSViewHeightSizable)
    native.setContentView_(frame)
    app.setFrame_(frame.bounds())
    app.setAutoresizingMask_(AppKit.NSViewWidthSizable | AppKit.NSViewHeightSizable)
    frame.addSubview_(app)
    app.setValue_forKey_(False, "drawsBackground")  # where the app's page is clear, the website shows under a cover

    delegate = Delegate.alloc().init()
    delegate.view = view
    view.frame, view.app, view._delegate = frame, app, delegate
    frame.site_left, frame.site_top = left, top  # kept right of the rail on each resize
    bounds = frame.bounds()
    rect = AppKit.NSMakeRect(*page_area(bounds.size.width, bounds.size.height, left, top))
    view.web = _make_web(view, config, rect)
    native.makeFirstResponder_(app)


def _configuration(view: SiteView):
    """A new web view's configuration, with a data store of its own that keeps nothing on disk. NotBuilt when this
    WebKit has no switch for service workers (SERVICE_WORKERS_OFF)."""
    import WebKit

    config = WebKit.WKWebViewConfiguration.alloc().init()
    config.setWebsiteDataStore_(WebKit.WKWebsiteDataStore.nonPersistentDataStore())
    config.setApplicationNameForUserAgent_("WorkItAutoApply/1")
    prefs = config.preferences()
    prefs.setJavaScriptCanOpenWindowsAutomatically_(False)
    try:
        prefs.setValue_forKey_(False, "backspaceKeyNavigationEnabled")
    except KeyError:
        pass
    if SERVICE_WORKERS_OFF and not _no_service_workers(prefs):
        raise NotBuilt("this WebKit has no switch for service workers: no web view, so the website opens in the browser")
    return config


def _make_web(view: SiteView, config, rect):
    """A web view in `view`'s frame at `rect`, over the app's page, wired to `view`'s delegate (HANDLER, the policies,
    the address it follows). The frame sets its place on each resize (WorkItSiteFrame.site)."""
    import AppKit

    _Frame, Web, _Delegate = _classes()
    delegate = view._delegate
    config.userContentController().addScriptMessageHandler_name_(delegate, HANDLER)
    web = Web.alloc().initWithFrame_configuration_(rect, config)
    # Not sizable: the frame's resizeSubviewsWithOldSize_ sets its place on each resize. Sizable, AppKit first gave it
    # a frame between the two (the old left edge, the new width), so the website laid out twice as the rail changed.
    web.setAutoresizingMask_(AppKit.NSViewNotSizable)
    web.setNavigationDelegate_(delegate)
    web.setUIDelegate_(delegate)
    web.setAllowsBackForwardNavigationGestures_(True)
    web.addObserver_forKeyPath_options_context_(delegate, "URL", AppKit.NSKeyValueObservingOptionNew, None)
    view.frame.addSubview_positioned_relativeTo_(web, AppKit.NSWindowAbove, view.app)
    view.frame.site = web  # the new one after a sign-out's _replace_web, so a resize never moves a closed one
    web.app_view = view.app
    return web


def _replace_web(view: SiteView) -> None:
    """Close `view`'s web view, its page and its data store with it, and put a new one, hidden, in its place."""
    old = view.web
    window = old.window()
    held = window.firstResponder() if window is not None else None
    if held is not None and hasattr(held, "isDescendantOf_") and held.isDescendantOf_(old) and view.app is not None:
        window.makeFirstResponder_(view.app)
    _close_web(old, view._delegate)  # first, whatever comes next: the last student's page never runs on
    # The switch was there for the first web view, in this same process, so _configuration refuses nothing here.
    view.web = _make_web(view, _configuration(view), old.frame())
    view.web.setHidden_(True)


def _close_web(web, delegate) -> None:
    """Stop `web` for good: no page runs in it, nothing it does reaches the app, and its data store goes with it."""
    from WebKit import WKWebsiteDataStore

    try:
        web.removeObserver_forKeyPath_(delegate, "URL")
    except Exception:  # never added: nothing to remove
        pass
    web.configuration().userContentController().removeScriptMessageHandlerForName_(HANDLER)
    web.setNavigationDelegate_(None)
    web.setUIDelegate_(None)
    web.stopLoading()
    web.setHidden_(True)
    web.configuration().websiteDataStore().removeDataOfTypes_modifiedSince_completionHandler_(
        WKWebsiteDataStore.allWebsiteDataTypes(), _distant_past(), lambda: None)
    if web.respondsToSelector_("_close"):  # WebKit's own close: the page's process lets go of it at once
        web._close()
    else:
        web.loadHTMLString_baseURL_("", None)
    web.removeFromSuperview()


_CLASSES: tuple | None = None


def _classes() -> tuple:
    """The Objective-C classes, made once a process (a class name is the process's)."""
    global _CLASSES
    if _CLASSES is not None:
        return _CLASSES

    import AppKit
    import Foundation
    import objc
    import WebKit
    from objc import super as objc_super
    from PyObjCTools import AppHelper

    allow, cancel, download = 1, 0, 2  # WKNavigationActionPolicy, WKNavigationResponsePolicy: Allow, Cancel, Download

    class WorkItSiteFrame(AppKit.NSView):
        site = objc.ivar()  # the website's web view
        site_left = objc.ivar()  # attach's `left`: the rail's width, or a rule of the window's
        site_top = objc.ivar()

        def isFlipped(self):
            return True

        def resizeSubviewsWithOldSize_(self, old):
            """The app's page resizes by its mask; then the website's web view, which has none, is set to the rail's
            edge, which is 88px, and 224px from a 1280px window (KAN-1133): at a fixed 88px the website covered the
            panel's names. tests/test_site_view_webkit.py resizes a frame through both widths."""
            objc.super(WorkItSiteFrame, self).resizeSubviewsWithOldSize_(old)
            if self.site is not None:
                size = self.bounds().size
                self.site.setFrame_(AppKit.NSMakeRect(*page_area(size.width, size.height, self.site_left,
                                                                 self.site_top)))

    class WorkItSiteWebView(WebKit.WKWebView):
        app_view = objc.ivar()  # the app's own page, which gets the keyboard back from a refused focus()

        def becomeFirstResponder(self):
            # The keyboard only on the student's own way in (a click in the page, or Tab into it) while it shows: a
            # page's focus(), hidden or shown, took the keys typed into the app's own screens (2026-12-03, the
            # adversarial review).
            if self.isHiddenOrHasHiddenAncestor() or not _pressed_into(self):
                # AppKit let go of the app's view before it asked here, so the window holds the keyboard: it goes back
                # to the app's page, or a refused focus() made Fix here and the code box drop keys (the review).
                window, back = self.window(), getattr(self, "app_view", None)
                if window is not None and back is not None:
                    AppHelper.callAfter(lambda: window.firstResponder() == window and window.makeFirstResponder_(back))
                return False
            return objc_super(WorkItSiteWebView, self).becomeFirstResponder()

        def performKeyEquivalent_(self, event):
            mine = self.window() is not None and isinstance(self.window().firstResponder(), AppKit.NSView) \
                and self.window().firstResponder().isDescendantOf_(self)
            if mine and event.modifierFlags() & AppKit.NSEventModifierFlagCommand:
                key = event.charactersIgnoringModifiers()
                does = {"r": self.reload_, "[": lambda _: _history(self, -1), "]": lambda _: _history(self, 1)}.get(key)
                if does and not event.modifierFlags() & (AppKit.NSEventModifierFlagShift | AppKit.NSEventModifierFlagOption):
                    does(None)
                    return True
            return objc_super(WorkItSiteWebView, self).performKeyEquivalent_(event)

    class WorkItSiteDelegate(AppKit.NSObject):
        # WKScriptMessageHandler: HANDLER's messages. The origin and frame come from WebKit, never from the message.
        def userContentController_didReceiveScriptMessage_(self, controller, message):
            try:
                info = message.frameInfo()
                text = _json(message.body())
                if text is None:
                    self.view._say("refused message", "not a JSON object")
                    return
                self.view._message(text, _origin(info), bool(info.isMainFrame()))
            except Exception:  # a message that broke the reader is a refused one
                _broke("message")

        # WKNavigationDelegate.
        def webView_decidePolicyForNavigationAction_decisionHandler_(self, web, action, handler):
            try:
                verdict, url = self._verdict(action)
            except Exception:  # fail closed: a navigation the policy couldn't read loads nothing
                _broke("navigation policy")
                handler(cancel)
                return
            handler({ALLOW: allow, "download": download}.get(verdict, cancel))
            if verdict == BROWSER:
                self.view._outside(url)
            elif verdict == SIGNED_OUT:
                self.view._later(self.view.on_signed_out, url)

        @objc.python_method
        def _verdict(self, action):
            url = str(action.request().URL().absoluteString() or "")
            target = action.targetFrame()
            main = target is None or bool(target.isMainFrame())
            if action.shouldPerformDownload() and self._may_download(url, action):
                self.view._say("download asked", url)
                return "download", url
            pressed = _pressed(action)
            source = action.sourceFrame()
            if main and source is not None and not bool(source.isMainFrame()) \
                    and not self.view.site.is_origin(*_origin(source)) and not pressed:
                # Another site's frame moved the page with no press: to the sign-in it hid the website, to /auto-apply
                # it switched the window to the Queue (2026-12-03, the adversarial review).
                self.view._say("refused", f"a move by a frame of another site, with no press: {url}")
                return REFUSE, url
            hand_over = (main and self.view._hand_over is not None and url == self.view._hand_over
                         and str(action.request().HTTPMethod() or "").upper() == "POST")
            if hand_over:
                self.view._hand_over = None  # once
            verdict = decide(url, self.view.site, main, self.view.catch, hand_over)
            if verdict == BROWSER and not pressed:
                # A page sent the student's browser anywhere, on a timer, with no press (the adversarial review).
                self.view._say("refused", f"the browser, with no press: {url}")
                return REFUSE, url
            if verdict != ALLOW or not main:
                self.view._say(verdict if verdict != ALLOW else "frame", url)
            return verdict, url

        @objc.python_method
        def _may_download(self, url, action):
            """A download the website's own page asked for (a link with `download`, a blob it made): never a data:
            file, which saved "Open Me.command" (the adversarial review), nor another site's."""
            source = action.sourceFrame()
            return source is not None and self.view.site.is_origin(*_origin(source)) and may_save(url, self.view.site)

        def webView_decidePolicyForNavigationResponse_decisionHandler_(self, web, response, handler):
            """A page from another origin never shows as the page: a backstop, since WebKit asks the action policy
            again on each redirect and tests/test_site_view_webkit.py's redirect is caught there first. Nor does the
            hand-over's own answer, which that file's error answers reach."""
            try:
                url = str(response.response().URL().absoluteString() or "")
                if response.isForMainFrame() and not self.view.site.owns(url):
                    self.view._say("refused", f"a page from {url}")
                    policy = cancel
                elif _hand_over_path(url) and self.view.site.owns(url):
                    # The hand-over answers with a redirect, to its page or to /login; a page of its own is a failure
                    # (an error, a cookie bomb's "too large"). Never shown, so it is never an entry in the back list,
                    # where the next page read the address (2026-12-24, the adversarial review's third round). In a
                    # frame it is no hand-over of the app's at all (decide refuses its move): shown nowhere either.
                    if response.isForMainFrame():
                        self.view._say("refused", f"the hand-over answered {_status(response.response())}: signed out")
                        self.view._later(self.view.on_signed_out, url)
                    else:
                        self.view._say("refused", "a frame's answer from the hand-over")
                    policy = cancel
                elif not response.canShowMIMEType() or _attachment(response.response()):
                    policy = download if may_save(url, self.view.site) else cancel
                else:
                    policy = allow
            except Exception:  # fail closed
                _broke("response policy")
                policy = cancel
            handler(policy)

        def webView_navigationAction_didBecomeDownload_(self, web, action, item):
            item.setDelegate_(self)

        def webView_navigationResponse_didBecomeDownload_(self, web, response, item):
            item.setDelegate_(self)

        def webViewWebContentProcessDidTerminate_(self, web):
            self.view._say("crashed", "the page's process ended: loading it again")
            web.reload_(None)

        def observeValueForKeyPath_ofObject_change_context_(self, path, web, change, context):
            url = str(web.URL().absoluteString()) if web.URL() else ""
            if not self.view.site.owns(url):
                return
            if decide(url, self.view.site, True, self.view.catch) == SIGNED_OUT:
                # A move by the website's router (a rail press, a redirect) never reaches the load check above: the
                # sign-in drew inside the window (2026-12-03, the adversarial review). It is signed out, as a load is.
                self.view._later(self.view.on_signed_out, url)
                return
            parts = urlsplit(url)
            self.view._later(self.view.on_page, parts.path + (f"?{parts.query}" if parts.query else ""))

        # WKDownloadDelegate: each download in a folder of its own, then into Downloads under a free name (SiteView's
        # downloads). Nothing raises into WebKit: a name the disk refused raised there (the review's seventh round).
        def download_decideDestinationUsingResponse_suggestedFilename_completionHandler_(self, item, response,
                                                                                         name, handler):
            try:
                part = self.view._start_download(item, response, name)
            except Exception:
                _broke("a download")
                part = None
            handler(Foundation.NSURL.fileURLWithPath_(str(part)) if part is not None else None)

        def downloadDidFinish_(self, item):
            try:
                self.view._finish(item)
            except Exception:
                _broke("a finished download")

        def download_didFailWithError_resumeData_(self, item, error, data):
            try:
                self.view._failed(item, str(error.localizedDescription()))
            except Exception:
                _broke("a failed download")

        # WKUIDelegate: no new windows; a page of the website's own stays here, another site's goes to the browser.
        def webView_createWebViewWithConfiguration_forNavigationAction_windowFeatures_(self, web, config, action,
                                                                                         features):
            url = str(action.request().URL().absoluteString() or "")
            verdict = decide(url, self.view.site, True, self.view.catch)
            self.view._say(f"new window: {verdict}", url)
            if verdict == ALLOW:
                # Moved by the page itself, in WebKit's client world, never loaded by the app: the app's load says
                # "Sec-Fetch-Site: none", which the hand-over takes for the app's own (the adversarial review).
                web.evaluateJavaScript_inFrame_inContentWorld_completionHandler_(
                    f"location.assign({json.dumps(url)}), true", None, WebKit.WKContentWorld.defaultClientWorld(), None)
            elif verdict == BROWSER:
                self.view._outside(url)
            elif verdict == SIGNED_OUT:
                self.view._later(self.view.on_signed_out, url)
            # No return: WebKit gets nil, so no new web view (it would take this one's configuration and HANDLER).

        def webView_runOpenPanelWithParameters_initiatedByFrame_completionHandler_(self, web, params, frame, handler):
            if not self._own(frame):  # only the website's own page may ask for the student's files
                self.view._say("refused", "a file picker from a frame of another site")
                handler(None)
                return
            self.view._say("file picker", "open")
            panel = AppKit.NSOpenPanel.openPanel()
            self.view.panel = panel
            panel.setAllowsMultipleSelection_(bool(params.allowsMultipleSelection()))
            panel.setCanChooseDirectories_(bool(params.allowsDirectories()))
            panel.setCanChooseFiles_(True)
            panel.beginSheetModalForWindow_completionHandler_(
                web.window(), lambda answer: handler(panel.URLs() if answer == AppKit.NSModalResponseOK else None))

        # No alert or confirm: each put a sheet over the whole window, in the app's voice, with the page's words, and
        # one followed another with no press (the adversarial review). No page the window shows uses them.
        def webView_runJavaScriptAlertPanelWithMessage_initiatedByFrame_completionHandler_(self, web, text, frame,
                                                                                            handler):
            self.view._say("refused", "an alert")
            handler()

        def webView_runJavaScriptConfirmPanelWithMessage_initiatedByFrame_completionHandler_(self, web, text, frame,
                                                                                              handler):
            self.view._say("refused", "a confirm")
            handler(False)

        @objc.python_method
        def _own(self, frame):
            """A dialog only from the website's own page: never a frame of another site's, which could fill the
            window with dialogs."""
            return bool(frame.isMainFrame()) and self.view.site.is_origin(*_origin(frame))

    _CLASSES = (WorkItSiteFrame, WorkItSiteWebView, WorkItSiteDelegate)
    return _CLASSES


def _broke(where: str) -> None:
    import traceback

    print(f"site view: {where} failed, refused:\n{traceback.format_exc()}", flush=True)


def _origin(frame_info) -> tuple[str, str, int]:
    """A frame's origin as WebKit has it (WKFrameInfo.securityOrigin): scheme, host, port (0 for the default)."""
    origin = frame_info.securityOrigin()
    return str(origin.protocol() or ""), str(origin.host() or ""), int(origin.port())


def _json(body) -> str | None:
    """A message's body as JSON, or None when it is no object or array WebKit can write as JSON (a string, a number,
    a Date, NaN)."""
    import Foundation

    if not Foundation.NSJSONSerialization.isValidJSONObject_(body):
        return None
    data, _ = Foundation.NSJSONSerialization.dataWithJSONObject_options_error_(body, 0, None)
    return bytes(data).decode("utf-8") if data is not None else None


def _mark_downloaded(path: Path, source: str = "", page: str = "") -> None:
    """Mark `path` as a file from the web (macOS's quarantine), as a browser marks its downloads: Gatekeeper checks it
    before it opens, with `source` (the file's address) and `page` (the page that asked for it) in the mark when each is
    a web address. A file the app can't mark is still kept."""
    import Foundation

    url = Foundation.NSURL.fileURLWithPath_(str(path))
    marks = {"LSQuarantineAgentName": "WorkIt", "LSQuarantineType": "LSQuarantineTypeWebDownload"}
    for key, address in (("LSQuarantineDataURL", source), ("LSQuarantineOriginURL", page)):
        if address.lower().startswith(("http://", "https://")):
            marks[key] = Foundation.NSURL.URLWithString_(address)
    ok, _error = url.setResourceValue_forKey_error_(marks, Foundation.NSURLQuarantinePropertiesKey, None)
    if not ok:
        print(f"site view: {path.name} isn't marked as downloaded", flush=True)


def _hand_over_path(url: str) -> bool:
    path = "/" + unquote(urlsplit(url).path).lstrip("/")
    return any(path == p or path.startswith(p + "/") for p in HAND_OVER_PATHS)


def _status(response) -> str:
    code = response.statusCode() if hasattr(response, "statusCode") else None
    return str(code) if code is not None else "a page"


def _attachment(response) -> bool:
    headers = response.allHeaderFields() if hasattr(response, "allHeaderFields") else {}
    value = next((str(v) for k, v in dict(headers or {}).items() if str(k).lower() == "content-disposition"), "")
    return value.lower().startswith("attachment")


def _pressed(action) -> bool:
    """A navigation the student started, as WebKit marks it (`_isUserInitiated`). Never the link type alone: a page's
    own `a.click()` is a link activation too, and opened another site in the browser with no press (2026-12-03, the
    adversarial review). A WebKit without the mark has no press: nothing leaves for the browser, which fails safe."""
    user = getattr(action, "_isUserInitiated", None)
    try:
        return bool(user()) if user is not None else False
    except Exception:  # an answer this WebKit can't give is no press
        return False


def _pressed_into(view) -> bool:
    """The event now being handled is the student's way into `view`: a mouse press inside it, or Tab."""
    import AppKit

    event = AppKit.NSApp.currentEvent()
    if event is None or event.window() != view.window():
        return False
    kind = event.type()
    if kind in (AppKit.NSEventTypeLeftMouseDown, AppKit.NSEventTypeRightMouseDown, AppKit.NSEventTypeOtherMouseDown):
        return AppKit.NSPointInRect(view.convertPoint_fromView_(event.locationInWindow(), None), view.bounds())
    return kind == AppKit.NSEventTypeKeyDown and event.keyCode() == 48  # Tab
