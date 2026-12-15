"""Captchas and bot blocks: how Apply tells them, in one place.

A captcha is a challenge a person solves: an "I'm not a robot" box, a picture
puzzle, a slider. Apply never solves or touches one: Lisul does it in the
Worker's Chrome while Apply waits (Waiter), and the drive guard refuses any
click or key of Claude's in a captcha's frame (apply.submit_guard). A bot block is a page that refuses the browser outright
(Tesla's "Access Denied"): there is nothing to solve, so it is a Handoff."""

import re
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import Page

from apply import chrome_finder, stuck
from apply.model import Blocked, Handoff

# A captcha's challenge, once shown on the page. Each one goes away when it is solved.
CHALLENGES = (
    "iframe[src*='recaptcha/api2/bframe']",  # reCAPTCHA's picture challenge
    "iframe[src*='recaptcha/enterprise/bframe']",
    "iframe[src*='hcaptcha.com'][src*='frame=challenge']",  # hCaptcha's picture challenge
    "iframe[src*='captcha-delivery.com']",  # DataDome's slider (SmartRecruiters: "Verification Required")
    "iframe[src*='arkoselabs.com']",  # Arkose Labs' puzzle
    '[data-testid="TurnstileContainer"]',  # Rippling's Cloudflare Turnstile, shown only when it wants a challenge solved
)
CHALLENGE = ", ".join(CHALLENGES)
# The hosts that serve those challenges' frames. Apply's guards leave a page of these alone, so Lisul can do
# the captcha there: DataDome's frame posts its own form.
HOSTS = ("captcha-delivery.com", "hcaptcha.com", "arkoselabs.com", "funcaptcha.com", "challenges.cloudflare.com",
         "recaptcha.net")
# reCAPTCHA's frames are on www.google.com, by path.
PATHS = ("/recaptcha/",)
# The hosts whose PATHS are a captcha's to the guards (KAN-791): a page can serve that path from any host of its own.
PATH_HOSTS = ("google.com",)
# A captcha on the page itself: its frame, or the box a widget draws its frame in. Nothing in one is Apply's to touch.
ELEMENTS = ("iframe[src*='recaptcha'], iframe[src*='hcaptcha.com'], iframe[src*='challenges.cloudflare.com'], "
            "iframe[src*='captcha-delivery.com'], iframe[src*='arkoselabs.com'], iframe[src*='funcaptcha.com'], "
            ".g-recaptcha, .h-captcha, .cf-turnstile, [data-testid='TurnstileContainer']")


# A captcha a page carries, its invisible kind too: its script, its frame, its widget's box or sitekey, or the
# field its token goes in. An account step's button on such a page runs it (AMD's iCIMS email step: an invisible
# hCaptcha on Next opened a picture challenge, KAN-703), so that button is Lisul's to press, never Apply's.
CARRIED = ("script[src*='hcaptcha.com'], script[src*='recaptcha'], script[src*='challenges.cloudflare.com'], "
           "script[src*='arkoselabs.com'], script[src*='funcaptcha.com'], "
           "iframe[src*='hcaptcha.com'], iframe[src*='recaptcha'], iframe[src*='challenges.cloudflare.com'], "
           "iframe[src*='arkoselabs.com'], iframe[src*='funcaptcha.com'], "
           "[data-sitekey], [data-hcaptcha-widget-id], .h-captcha, .g-recaptcha, .cf-turnstile, "
           "[name='h-captcha-response'], [name='g-recaptcha-response'], [name='cf-turnstile-response']")
# The Handoff for one, named by its site; and how the drive guard notes a click it refused there.
SIGN_IN = "{}'s sign-in page has a captcha, and Apply never presses a button that runs one: sign in yourself, then press Resume"
SIGN_IN_CLICK = "on a sign-in page with a captcha"


def carried(page: Page) -> bool:
    """Whether any frame of the page carries a captcha (CARRIED), shown or not. A page that is gone carries none."""
    for frame in getattr(page, "frames", ()):
        try:
            if frame.locator(CARRIED).count():
                return True
        except Exception:
            continue  # a frame loading, or gone
    return False


def in_frame(url: str) -> bool:
    """Whether `url` is a captcha's own frame (its host or, for reCAPTCHA, its path)."""
    parts = urlsplit(url or "")
    host = parts.hostname or ""
    return any(host == h or host.endswith("." + h) for h in HOSTS) or any(parts.path.startswith(p) for p in PATHS)

# A captcha's box on the form, before anyone ticks it: its frame, and the field its token goes in once it is
# done. reCAPTCHA's invisible kind shows only a badge, which no one ticks.
WIDGETS = (
    ("iframe[src*='recaptcha/api2/anchor']:not([src*='size=invisible'])", "g-recaptcha-response"),
    ("iframe[src*='recaptcha/enterprise/anchor']:not([src*='size=invisible'])", "g-recaptcha-response"),
    ("iframe[src*='hcaptcha.com'][src*='frame=checkbox']:not([src*='checkbox-invisible'])", "h-captcha-response"),
    ("iframe[src*='challenges.cloudflare.com']", "cf-turnstile-response"),
)
# Whether an element shows to a person: displayed, 10px or more each way, neither it nor a parent hidden or
# see-through (opacity 0) or aria-hidden, and not parked off the page. An invisible captcha keeps its challenge's frame
# in the page while it is closed, hidden that way (hCaptcha and reCAPTCHA park it at top:-10000px), and its words
# ("Please try again", "Verify") still read in a snapshot: JPMorgan's Oracle form, 2026-11-10 (KAN-760).
SHOWN_JS = """const shown = (el) => {
    if (!el.checkVisibility({opacityProperty: true, visibilityProperty: true})) return false;
    if (el.closest('[aria-hidden="true"]')) return false;
    for (let up = el; up; up = up.parentElement) if (parseFloat(getComputedStyle(up).opacity) === 0) return false;
    const box = el.getBoundingClientRect(), doc = document.documentElement;
    if (box.width < 10 || box.height < 10) return false;
    return box.right + scrollX > 0 && box.bottom + scrollY > 0
      && box.left + scrollX < Math.max(doc.scrollWidth, innerWidth) && box.top + scrollY < Math.max(doc.scrollHeight, innerHeight);
  };"""
# Whether a frame shows a captcha's challenge (CHALLENGE) to a person.
VISIBLE = """(selector) => {
  """ + SHOWN_JS + """
  return [...document.querySelectorAll(selector)].some(shown);
}"""
# Whether a frame shows one not done yet: its box on view, and no token in its field.
UNSOLVED = """(widgets) => {
  """ + SHOWN_JS + """
  for (const [selector, field] of widgets) {
    for (const frame of document.querySelectorAll(selector)) {
      if (!shown(frame)) continue;
      const scope = frame.closest('form') || document;
      if (![...scope.querySelectorAll(`[name="${field}"]`)].some((el) => el.value)) return true;
    }
  }
  return false;
}"""

# How Claude fill's Claude says it stopped at one (claude_fill.py's prompt tells it to).
SAYS_CAPTCHA = re.compile(r"captcha|not a robot|turnstile|cloudflare|verify (that )?you are (a )?human"
                          r"|verification required|slide (right|to)", re.IGNORECASE)

# Bot blocks: how each page that refuses Apply's Chrome words it. Nothing on it is Lisul's to solve, so it is
# a Handoff at once, to his own Chrome, and never a wait or a retry (KAN-590).
BLOCKS = (
    # DataDome's block, in its captcha-delivery frame (LinkedIn's SmartRecruiters form, 2026-11-03).
    r"we detected unusual activity from your device or network",
    # Lever, when its invisible hCaptcha turns the sent form down (Simbe Robotics, 2026-11-03).
    r"there was an error verifying your application",
    # Akamai's "Access Denied" (Tesla, 2026-11-03).
    r"you don'?t have permission to access",
)
BLOCK = re.compile("|".join(BLOCKS), re.IGNORECASE)
# How Claude fill's Claude words a bot block: the pages' own words, or Tesla's title.
SAYS_BLOCKED = re.compile("|".join((*BLOCKS, r"access denied", r"unusual activity")), re.IGNORECASE)


def shows(page: Page) -> bool:
    """Whether the page shows a captcha's challenge to a person now, as Apply's own code reads it (VISIBLE), in any
    of its frames: never Claude's word for it. A challenge's frame kept hidden, as an invisible captcha keeps one
    while it is closed, is none. A page that is gone shows none, and a bot block (DataDome's, in the same frame) is none."""
    for frame in getattr(page, "frames", ()):
        if in_frame(frame.url):
            continue  # a captcha's own frame: its insides are no challenge on the page
        try:
            if frame.evaluate(VISIBLE, CHALLENGE):
                return not blocks(page)
        except Exception:
            continue  # a frame loading, or gone
    return False


def unsolved(page: Page) -> bool:
    """Whether the form shows a captcha's box ("I'm not a robot") that no one
    has done yet, in any of its frames. A page that is gone shows none."""
    for frame in getattr(page, "frames", ()):
        try:
            if frame.evaluate(UNSOLVED, [list(w) for w in WIDGETS]):
                return True
        except Exception:
            continue  # a frame loading, gone, or a captcha's own
    return False


def pending(page: Page) -> bool:
    """Whether the page has a captcha for Lisul to do: its challenge, or its box not ticked yet."""
    return shows(page) or unsolved(page)


def blocks(page: Page) -> str:
    """The words of a bot block that the page or one of its frames shows, else ""."""
    for frame in getattr(page, "frames", ()):  # a test's stand-in page has none
        try:
            if found := BLOCK.search(frame.locator("body").inner_text(timeout=1000)):
                return found[0]
        except Exception:
            continue  # a frame loading, or gone
    return ""


# A bot block's Handoff: plain words, as Lisul asked for Tesla's. The page's own words go in the brackets.
BLOCKED = "{} blocked Apply's Chrome as a bot{}. "
# What the Apply window and the push tell him to do: the extension fills the form in his own Chrome.
FINISH = "Finish {} in your Chrome: the extension fills it"
FINISH_TITLE = "Apply: finish it in your Chrome"
# Parts of a host that name no company.
_NO_NAME = {"www", "careers", "jobs", "apply", "boards", "job-boards"}


def company_of(company: str, url: str) -> str:
    """The company, else the name in the link's host (www.tesla.com: Tesla)."""
    labels = [part for part in (urlsplit(url).hostname or "").split(".") if part not in _NO_NAME] if url else []
    return company or (labels[0].capitalize() if labels else "the job site")


def blocked(company: str, url: str, said: str = "") -> Blocked:
    """The Handoff of a page that blocks the browser, for `company`'s posting at `url`. Its host is
    remembered: worker_mode `protected` fills its next forms in a plain Worker (KAN-614)."""
    # Imported here: apply.plain imports the Worker modules, which import this one.
    from apply.plain import site

    try:
        site.learn(url)
    except OSError:
        pass  # a read-only data folder: the block is still handed off
    who = company_of(company, url)
    return Blocked(BLOCKED.format(who[:1].upper() + who[1:], f' ("{said}")' if said else "") + FINISH.format(who),
                   who, url, said)


def as_block(handoff: Handoff, page: Page | None, company: str, url: str) -> Handoff:
    """`handoff` as a Blocked, named for `company`'s posting, when it is one or its page shows a bot block."""
    if isinstance(handoff, Blocked):
        return handoff if handoff.company else blocked(company, url, handoff.said)
    said = blocks(page) if page is not None else ""
    return blocked(company, url, said) if said else handoff


def to_everyday_chrome(url: str, chrome: Path | None = None, system: str = sys.platform,
                       popen: Callable[..., subprocess.Popen] = subprocess.Popen) -> None:
    """Open `url` in the student's everyday Chrome, as a click on a link would: never over DevTools, and never
    in a Worker profile, so the job system sees their own browser. The extension fills the form there.

    The Chrome finder's Chrome gets the link with no profile flag (W4): a Chrome that runs takes it as a new tab in
    the student's own profile, and one that doesn't starts on it. FileNotFoundError when there is no Chrome.

    - macOS: through `open -a` and that Chrome's app, so Launch Services starts it as its own app. Started from its
      binary, a Chrome that wasn't running would be Apply's child process: with Apply's privacy permissions (a
      site's camera or microphone request would name Apply's app) and Apply's environment.
    - Windows and Linux: the binary itself, in a session of its own."""
    binary = chrome or chrome_finder.find(system)
    if binary is None:
        raise FileNotFoundError(chrome_finder.NO_CHROME)
    quiet = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if system == "darwin":
        subprocess.run(["open", "-a", str(binary.parents[2]), url], check=False, **quiet)  # …/X.app/Contents/MacOS/X
        return
    popen([str(binary), url], start_new_session=True, **quiet)


# The submit's wait for a captcha that shows once the form is sent (at_submit); none outside it.
_AT_SUBMIT: ContextVar[Callable[[Page], bool]] = ContextVar("at_submit", default=lambda page: False)
# The reason the window shows for one.
AT_SUBMIT = "A captcha came up after the submit click, so the form waits to be sent"
# A rehearsal's, after Lisul's own Submit: his to do, as the Submit was.
AFTER_HIS_SUBMIT = "A captcha came up after your Submit: do the captcha, and the form goes in"


@contextmanager
def at_submit(wait: Callable[[Page], bool]):
    """While a Filler's submit runs in this block, a captcha after its click
    goes to `wait(page)` (apply.confirmation): True, Lisul did it, and the
    submit waits for the job system's confirmation again."""
    token = _AT_SUBMIT.set(wait)
    try:
        yield
    finally:
        _AT_SUBMIT.reset(token)


def done_at_submit(page: Page) -> bool:
    """Whether Lisul did the captcha that came up after the submit click."""
    return _AT_SUBMIT.get()(page)


# How long Apply waits for Lisul to do a captcha before the Application is the
# usual Handoff (policies.yaml: captcha_wait_minutes).
WAIT_MINUTES = 15
# How often the waiting page is read for the challenge, in milliseconds.
POLL_MS = 1000
# The push to his phone: the same ntfy path as `apply push-test`.
PUSH_TITLE = "Apply: do the captcha"
PUSH = "Do the captcha on {}. Apply goes on by itself once it's done."


def wait(page: Page, pressed: Callable[[], bool], minutes: float, poll_ms: int = POLL_MS) -> bool:
    """Wait on `page` for Lisul to do its captcha. True once Apply's own check sees no challenge showing and no
    box left to do (`pending`), or he pressed Resume (`pressed()`); False after `minutes`, or once the page is
    closed. A wait with nothing showing to a person ends at once (KAN-760): Claude's word alone never holds a
    fill. It never touches the page."""
    deadline = time.monotonic() + minutes * 60
    while time.monotonic() < deadline:
        try:
            if page.is_closed():
                return False
            if pressed() or not pending(page):
                try:
                    page.wait_for_load_state(timeout=15_000)  # a solved DataDome slider loads the page again
                except Exception:
                    pass
                return True
            page.wait_for_timeout(poll_ms)
        except Exception:
            return False  # its browser was quit
    return False


# After a captcha Lisul did in a Worker's own window, the Apply window comes back to the front this long after Apply
# sees it done: a breath to see the page go on, not a jump (KAN-855). Only while that window is still in front.
BACK_AFTER_S = 2.0


def _pending(page) -> bool:
    try:
        return pending(page)
    except Exception:
        return False  # the page going: nothing for him there


class Waiter:
    """Waits on one Worker's page while Lisul does a captcha. Its tile shows it
    as a Handoff with the captcha reason and Resume; his phone gets one push.
    `caption()` gives the tile's company, role and posting again for the fill
    that goes on. `phone` is None while no ntfy topic is set up."""

    def __init__(self, board, worker: int, phone, profile, caption: Callable[[], dict]):
        self._board, self._worker, self._phone, self._caption = board, worker, phone, caption
        self._push = profile.policy("phone_push") is True
        minutes = profile.policy("captcha_wait_minutes")
        self.minutes = WAIT_MINUTES if minutes is None else float(minutes)
        self._pushed = False
        self._came_back = False  # the Apply window came back once for this Application (BACK_AFTER_S)

    def __call__(self, why: str, page: Page, company: str = "") -> bool:
        """True once Lisul did the captcha on `page` of `company`'s form: the fill goes on there."""
        if self.minutes <= 0:
            return False
        board, n = self._board, self._worker
        board.update(n, status="handoff", why=why, captcha=True, resume={"ok": True})
        self.tell(company or self._caption().get("company") or "")
        showed = _pending(page)  # one for him to do: a wait for nothing on view ends at once, and calls no one back
        let_go = getattr(board, "letting_go", lambda worker: False)
        done = wait(page, lambda: board.resumed(n) or let_go(n), self.minutes)
        stuck.check()  # stopped meanwhile: before the tile says filling again, which takes the stop back
        if done:  # filling again, which clears the tile: its caption anew, as a fill's start gives it
            board.update(n, **self._caption(), status="filling")
            if showed and not self._came_back and (back := getattr(board, "come_back", None)):
                self._came_back = True  # once an Application: a challenge that comes back again never pulls him again
                later = threading.Timer(BACK_AFTER_S, back, args=(n,))
                later.daemon = True
                later.start()
        else:
            board.update(n, captcha=False)
        return done

    def tell(self, company: str) -> None:
        """One push per Application: a second challenge on the same form pushes nothing more."""
        if self._pushed or not self._push or self._phone is None:
            return
        self._pushed = True
        company = company or "a form"
        try:
            self._phone.notify(PUSH_TITLE, PUSH.format(company))
        except Exception as failed:
            print(f"Couldn't push the captcha on {company} to your phone ({failed}); "
                  "the Apply window shows it.", file=sys.stderr)
