"""Lisul's Employer accounts and verification mail, as one Application uses
them while it signs in. Plain code, zero tokens.

- A new account's password is Lisul's general job-site password
  (keychain.CHOSEN), which keeps RULE: he sets it in Auto Apply, under
  Application Info. Apply never makes one up (2026-12-09, the user's call):
  with none set, a new account is a Handoff (NO_GENERAL), and the app's
  Start runs nothing until it is set (AccountsTab.unready). It is saved
  for the site before the sign-up form is sent, so a crash never leaves an
  account whose password is lost. The site keeps its own copy, which
  Settings changes (AccountsTab.change).
- A verification code or link is read from Gmail: looked for every few
  seconds for about 10 minutes. Apply never asks the site to send it again
  (no Resend or Send New Code click, anywhere): still nothing goes to Needs
  you ("Type the emailed code"), and Lisul retries himself. Gmail not set
  up goes there too.
- A sign-in page that comes back after the password was sent is read by
  its words (Accounts.sign_in_refused, round 3 of KAN-1005's review: one
  slow page kept a right password out for good). Words that the account is
  locked are a Handoff with the password kept, and no more tries in that
  Application. Words that the password is wrong are a failed sign-in
  (below). Anything else, or no words at all (a slow page, a bot check,
  "Something went wrong", a language Apply doesn't read), is tried again,
  SIGN_IN_TRIES in all for the run (SignIns: one count a site, shared by
  every Posting, round 4 of the review), then a Handoff with the password
  kept. The rest of that run tries the site no more; the next run does.
- A listed account is signed in to with the email it was made with
  (Accounts.login_at), never the profile's if it has changed since: the
  site would say "Wrong email address or password" to a right password,
  and mark it failed for good (round 4 of the review). A new account is
  made with the email Lisul chose for new accounts (keychain.NEW_EMAIL, in
  Application Info), else the profile's (Accounts.login). The Job-Site
  Accounts tab also lists an account he has already, with its own email (AccountsTab.add),
  and changes a listed one's email (AccountsTab.change_email).
- One Worker of a run at a time reads a site's password and, finding
  none, makes its account (Accounts.making): another Worker there waits,
  then signs in with it (round 11 of the review).
- A failed password sign-in is a Handoff at once, and no Application tries
  that password again (Workday locks an account after a few failures), in
  this run or a later one. The site joins the secrets file's failed list
  (Keychain.mark_failed), beside its password, and the one write of a
  site's password clears it (keychain._put): Settings' Change, a reset or
  one saved by hand is tried. Tracker rows decided until round 2 of
  KAN-1005's review: the Student build's last one run, so each Start tried
  a failed password once more, and a Developer checkout's kept a fixed one
  failed for good.
"""

import re
import string
import threading
from collections import Counter
from collections.abc import Callable
from datetime import datetime, timedelta

from apply import build
from apply.adapters import Clock, Keychain, Mailbox
from apply.keychain import CHOSEN, NEW_EMAIL
from apply.model import Handoff
from apply.tracker import EmployerAccount, account_at

# How long to look for a mail. It is asked for once per sign-in, never again, and
# some job systems take minutes to send it.
MAIL_WAIT = timedelta(minutes=10)
MAIL_POLL = timedelta(seconds=5)
# The rule Lisul's general job-site password keeps, so every new account's does: a rule meant to suit almost every job
# site. Some sites take no more than 16 characters, and some refuse a symbol outside a short list, so the rule keeps
# to those. A site that refuses it still is a Handoff, which waits in Needs you.
LENGTHS = range(12, 17)
SYMBOLS = "!@#$%*"
RULE = "12 to 16 characters: an upper-case letter, a lower-case letter, a digit and one of ! @ # $ % *, and nothing else"
_KINDS = (string.ascii_uppercase, string.ascii_lowercase, string.digits, SYMBOLS)

# Starts the Handoff of an Application whose sign-in needs mail Gmail can't read.
NEEDS_SIGN_IN = "Needs sign-in: "
SIGN_IN_FAILED = "Sign-in failed at {site}: {why}"
# What a sign-in page's words say of a refusal (Accounts.sign_in_refused), in this order. A sentence that says the
# account is locked comes first: "locked after too many wrong passwords" may follow the student's own tries with the
# right one. A sentence that warns of a lock ("2 tries left before your account is locked") is none (round 4 of
# KAN-1005's review: read as a lock, a wrong password was tried again at every Posting). Then words that the password
# is wrong, then a wait the site asks for ("too many attempts, try again later") with no such words.
LOCKED = re.compile(r"\b(?:account|is|been|was|now|temporarily) locked\b|\blocked out\b", re.IGNORECASE)
# A warning's own phrase, never one word of it: "locked until 10:45" and "locked and will unlock in 30 minutes" are
# locks (round 5 of KAN-1005's review: read as warnings, each run tried a locked account 3 times). It warns only
# before the lock's words ("2 tries left before your account is locked"), never after them ("locked; 0 attempts
# remaining", round 6), and "0" or "no" tries left is a lock.
WARNING = re.compile(r"\b(?:will|would|may|could) (?:be |get )?locked?\b|\bbefore (?:your |the )?account\b|"
                     r"(?<!\b0 )(?<!\bno )\b(?:attempts?|tries) (?:left|remaining)\b", re.IGNORECASE)
WAIT = re.compile(r"\btoo many\b|\btry again (?:later|in \d)", re.IGNORECASE)
WRONG = re.compile(r"\b(?:wrong|incorrect|invalid|not valid|not correct|(?:did|does|do)(?: not|n['’]t) match|"
                   r"not recognized|unrecognized)\b", re.IGNORECASE)
PASSWORD_WORDS = re.compile(r"password|credential", re.IGNORECASE)
SIGN_IN_TRIES = 3  # sign-ins one run sends to a site whose words don't say the password is wrong
SIGN_IN_RETRY_MS = 2_000  # the wait before the next of them
SIGN_IN_KEPT = (SIGN_IN_FAILED + " The site didn't say the password is wrong, so Apply keeps it and tries it again "
                "in the next run. Sign in yourself once the site lets you.")
# A sign-in Handoff's words (said()): `{not_retried}`, `{kept}` and `{save}` take the build's own. A Developer
# checkout saves a password by hand with `uv run keyring set`, which moves it into the secrets file (keychain.Secrets).
# The Student build has no terminal and no keychain item per site (KAN-1005): a listed account's new password goes in
# Auto Apply's Job-Site Accounts tab (AccountsTab.change), and an account the student made is theirs to sign in to.
NOT_RETRIED = (
    " Apply won't try that password again, here or for any other Posting there (a few failures lock the account): "
    "sign in yourself, and fix the password in Keychain (service apply-ats)."
)
NOT_RETRIED_IN_APP = (
    " Apply won't try that password again (a few failures lock the account): sign in yourself. If the account's "
    "email or password isn't the one Apply has, fix it in Auto Apply, under Job-Site Accounts: Apply signs in with it "
    "from then on."
)
SAVE_PASSWORD = ("Sign in there yourself and save the password in Keychain "
                 "(uv run keyring set apply-ats {site}, in apply-agent/), or add the account with its email in "
                 "Auto Apply, under Job-Site Accounts (uv run apply app).")
SAVE_IN_APP = ("Sign in there yourself, then finish the application. To have Apply sign in there next time, add the "
               "account in Auto Apply, under Job-Site Accounts.")
NO_PASSWORD = "{site} already has an account for {login}, and {kept} no password for it. {save}"
NO_RESET = (
    "{site} already has an account for {login}, and {kept} no password for it. Apply resets its password "
    "through Gmail, but {why}. {save}"
)
# No general job-site password (keychain.CHOSEN) to make a new account with: Apply never makes one up (2026-12-09).
# Met in a Developer checkout, or when the student clears it during a run (KAN-1172): the app's Start runs nothing
# until one is set (AccountsTab.unready).
NO_GENERAL = ("{site} needs a new account, and Apply has no general job-site password to make it with. Set one in "
              "Auto Apply, under Job-Site Accounts{where}, then apply to this job again.")
# A rehearsal (a reopened form's too) never resets a password (KAN-878's review): a reset changes the account
# Lisul uses, and a rehearsal only fills a form.
NO_RESET_IN_REHEARSAL = (NEEDS_SIGN_IN + "{site} already has an account for {login}, and {kept} no password for it. "
                         "A rehearsal resets no password. {save}")


def _locked(sentence: str) -> bool:
    """Whether `sentence` says the account is locked (LOCKED), not that it will be (WARNING, before the lock's words)."""
    lock, warning = LOCKED.search(sentence), WARNING.search(sentence)
    return bool(lock) and not (warning and warning.start() < lock.start())


def _ended(why: str) -> str:
    why = why.strip()
    return why if why.endswith((".", "!", "?")) else why + "."


def said(template: str, **values: str) -> str:
    """A sign-in Handoff's words for the build that runs (read now, never at import): `template` with `values` and
    the build's `{not_retried}`, `{kept}` and `{save}`."""
    app = build.STUDENT
    return template.format(**values, not_retried=NOT_RETRIED_IN_APP if app else NOT_RETRIED,
                           kept="Apply has" if app else "Keychain has",
                           save=SAVE_IN_APP if app else SAVE_PASSWORD.format(site=values.get("site", "")))
# A site refused a new account (KAN-838): its password is forgotten, and the form waits for Lisul in Needs you.
REFUSED = ("{site} refused the new account ({why}). If it refused the password, make the account on the page "
           "yourself with a password it takes, then finish the form.")
NO_MAIL = (
    NEEDS_SIGN_IN + "Type the emailed code: no {what} from {search} came within about {minutes} minutes, and Apply "
    "never asks for another. Check Gmail (spam too), then sign in and finish the application yourself."
)


class SignIns:
    """What one run or Rehearsal knows of its sign-ins, shared by every Application on every Worker: what the secrets
    file would not keep, and the passwords it tries no more. Each Application counted its own tries until round 4 of
    KAN-1005's review, so a run with 4 Postings at a site whose words Apply can't read sent 12 sign-ins there. Tries
    and kept passwords are each site's password's, never the site's (round 7): a new password saved in Settings
    during the run is tried at once, with tries of its own."""

    def __init__(self, listed: Callable[[], list[EmployerAccount]] = list):
        self.listed = listed  # the Employer accounts, each with the email it was made with (Accounts.login_at)
        self.failed: set[str] = set()  # failed sign-ins the secrets file would not keep (Keychain.mark_failed)
        # Sign-ins refused at each (site, password), by what the words said (sign_in_refused), and a (site, password)
        # this run tries no more, with the Handoff that said why.
        self._refused: Counter[tuple[str, str | None]] = Counter()
        self._kept: dict[tuple[str, str | None], str] = {}
        self._making: dict[str, threading.RLock] = {}
        self._lock = threading.Lock()

    def making(self, site: str) -> threading.RLock:
        """Held while a Worker reads `site`'s password and, finding none, makes its account (Accounts.making)."""
        with self._lock:
            return self._making.setdefault(site, threading.RLock())

    def refused(self, site: str, tried: str | None) -> int:
        with self._lock:
            self._refused[site, tried] += 1
            return self._refused[site, tried]

    def keep(self, site: str, tried: str | None, said: str) -> None:
        with self._lock:
            self._kept[site, tried] = said

    def kept(self, site: str, password: str | None) -> str | None:
        with self._lock:
            return self._kept.get((site, password))


class Accounts:
    def __init__(
        self,
        keychain: Keychain,
        mailbox: Mailbox,
        clock: Clock,
        login: str,
        company: str = "",
        on_created: Callable[[EmployerAccount], None] = lambda account: None,
        run: SignIns | None = None,
        rehearsal: bool = False,
    ):
        """`login` is the profile's email: new accounts are made with it, unless Lisul chose another (`login`).
        `on_created` lists a new account in the Tracker. `run` is what the run or Rehearsal knows of its sign-ins (SignIns), shared by every
        Application in it. `rehearsal`: a Rehearsal's, which never resets a password that only may exist
        (workday.MAY_EXIST)."""
        self._keychain = keychain
        self._mailbox = mailbox
        self.clock = clock
        self._profile_email = login
        self._login: str | None = None
        self.company = company
        self._on_created = on_created
        self._run = run if run is not None else SignIns()
        self._gave: dict[str, str | None] = {}  # the password password() gave each site: what a verdict is on
        self._as: dict[str, str] = {}  # the account's email when password() gave it (login_at): its verdict's too
        self.rehearsal = rehearsal

    @property
    def login(self) -> str:
        """The email new accounts are made with: the one Lisul chose in Application Info (keychain.NEW_EMAIL), else the
        profile's. Read once an Application, so the account it makes and the row that lists it name one email."""
        if self._login is None:
            self._login = self._keychain.password(NEW_EMAIL) or self._profile_email
        return self._login

    def making(self, site: str) -> threading.RLock:
        """Hold it to read `site`'s password and, finding none, make its account: another Worker of the run at the
        site waits, then signs in with the account made (round 11 of KAN-1005's review). Two Workers both made one:
        the site took the second's and told the first "already exists", whose reset then forgot the only password the
        site took; or one read the other's password before the site had made its account, and its refusal marked the
        site failed. Re-entered by the same Worker as the new account signs in."""
        return self._run.making(site)

    def password(self, site: str) -> str | None:
        """The site's password, if Apply made an account there. A Handoff if a
        sign-in with it has failed before, until a new password is saved."""
        # The failed list first: in a Developer checkout, failed() looks for a password saved by hand since, which
        # clears the failure. Read after it, so that one is typed, never the refused one (round 8 of the review).
        if site in self._run.failed or self._keychain.failed(site):
            raise Handoff(said(SIGN_IN_FAILED + "{not_retried}", site=site, why="an earlier sign-in with its saved password failed."))
        found = self._keychain.password(site)
        if kept := self._run.kept(site, found):  # refused this run with no word that it is wrong: the next run, or a
            raise Handoff(kept)  # new password, tries again
        self._gave[site] = found
        self._as[site] = self.login_at(site)
        return found

    def new_password(self, site: str) -> str:
        """The password for an account about to be made at `site`, already
        saved for it: Lisul's general job-site password. The site keeps its
        own copy, so a general password he changes later is only for later
        accounts. None set is a Handoff (NO_GENERAL): Apply makes up no
        password, which only Apply would know."""
        password = self._keychain.password(CHOSEN)
        if not password:
            raise Handoff(NO_GENERAL.format(site=site, where="" if build.STUDENT else " (uv run apply app)"))
        self._keychain.save(site, password)
        return password

    def reset_password(self, site: str) -> str:
        """A new password for the account at `site` that Lisul made himself
        and Keychain has none for, already in Keychain before the site is
        asked to reset it. Its reset link comes by mail, so this is a
        Handoff if Gmail can't be read, and in a rehearsal, which resets nothing: the new password it would have
        used is forgotten."""
        if self.rehearsal:
            self.not_made(site)
            raise Handoff(said(NO_RESET_IN_REHEARSAL, site=site, login=self.login))
        if why := self._mailbox.unavailable():
            self.not_made(site)  # Create Account's, which the site never took (round 10 of KAN-1005's review)
            raise Handoff(said(NO_RESET, site=site, login=self.login, why=why.rstrip(".")))
        return self.new_password(site)

    def not_made(self, site: str) -> None:
        """The site never made the account its new password was saved for:
        Keychain forgets it, so no later run signs in with it."""
        self._keychain.forget(site)

    def refused(self, site: str, why: str) -> Handoff:
        """The Handoff for a site that refused the new account: no account
        has its password, so Keychain forgets it."""
        self.not_made(site)
        return Handoff(REFUSED.format(site=site, why=why.strip().rstrip(".")))

    def created(self, site: str) -> None:
        """The site accepted the new account: list it in the Employer accounts tab."""
        self._on_created(EmployerAccount(self.company, site, self.login, self.clock.now().date()))

    def sign_in_failed(self, site: str, why: str) -> Handoff:
        """The Handoff for a refused password, which no Application tries again until a new one is saved. Nothing is
        marked when Settings changed the account's email since the password was read: the refusal was the old
        email's (round 10 of KAN-1005's review: it marked the new one, and Settings then refused both fixes)."""
        if site not in self._as or self.login_at(site) == self._as[site]:
            try:
                self._keychain.mark_failed(site, self._gave.get(site))  # never a password saved since this one was read
            except RuntimeError:
                self._run.failed.add(site)  # the file won't keep it: this run's own list holds the site
        return Handoff(said(SIGN_IN_FAILED + "{not_retried}", site=site, why=_ended(why)))

    def sign_in_refused(self, site: str, error: str, by: str = "the site") -> Handoff | None:
        """What a sign-in page that came back after the password was sent means (LOCKED, WRONG, WAIT): `error` is its
        words, if any, said `by` the site or its job system. The Handoff to raise, or None to try again after
        SIGN_IN_RETRY_MS: SIGN_IN_TRIES in all at the site, counted for the whole run (SignIns)."""
        tries = self._run.refused(site, self._gave.get(site))
        why = f"{by} said: {error}" if error else "its sign-in page came back"
        sentences = re.split(r"(?<=[.!?])\s+", error)
        if any(_locked(sentence) for sentence in sentences):
            return self._kept(site, why)
        if WRONG.search(error) and PASSWORD_WORDS.search(error):
            return self.sign_in_failed(site, why)
        if WAIT.search(error):
            return self._kept(site, why)
        if tries < SIGN_IN_TRIES:
            return None
        return self._kept(site, f"Apply tried {tries} times, and {why}")

    def _kept(self, site: str, why: str) -> Handoff:
        """The Handoff for a password the site didn't say is wrong: kept, and tried no more at the site this run."""
        handoff = SIGN_IN_KEPT.format(site=site, why=_ended(why))
        self._run.keep(site, self._gave.get(site), handoff)
        return Handoff(handoff)

    def login_at(self, site: str) -> str:
        """The email the account at `site` was made with, if it is listed, else the one for a new account (`login`). The
        newest row wins: the secrets file keeps one password a site, the newest account's (round 5 of KAN-1005's
        review: a Developer checkout's list may hold a row for an old email and one for the new)."""
        account = account_at(self._run.listed(), site)
        return account.login if account else self.login

    def mail_unavailable(self) -> str | None:
        """Why Gmail can't be read (no app password), or None."""
        return self._mailbox.unavailable()

    def code(self, search: str, since: datetime) -> str:
        """The one-time code mailed since `since`, found by Gmail `search`."""
        return self._wait("verification code", search, since, self._mailbox.find_code)

    def link(self, search: str, since: datetime, hosts: tuple[str, ...]) -> str:
        """The verification link mailed since `since`, found by Gmail `search`,
        to one of `hosts` (the site's own, or its job system's). A rehearsal
        takes none from a mail that resets a password (KAN-878)."""
        return self._wait("verification email", search, since,
                          lambda **look: self._mailbox.find_link(**look, hosts=hosts, resets=not self.rehearsal))

    def mailed_link(self, search: str, since: datetime, hosts: tuple[str, ...]) -> str | None:
        """A verification link already mailed since `since`, in one look, or
        None: for an account made in an earlier run. Never waits, never asks."""
        if self._mailbox.unavailable():
            return None
        return self._mailbox.find_link(search=search, since=since, hosts=hosts, resets=not self.rehearsal)

    def _wait(self, what, search, since, find) -> str:
        """Gmail looked at until the mail comes or MAIL_WAIT passes. Never a
        second ask: a site may lock or rate-limit an account that asks again."""
        if why := self._mailbox.unavailable():
            raise Handoff(f"{NEEDS_SIGN_IN}{why.rstrip('.')}, so the {what} can't be read.")
        until = self.clock.now() + MAIL_WAIT
        while True:
            if found := find(search=search, since=since):
                return found
            if self.clock.now() >= until:
                raise Handoff(NO_MAIL.format(what=what, search=_senders(search), minutes=MAIL_WAIT // timedelta(minutes=1)))
            self.clock.sleep_until(self.clock.now() + MAIL_POLL)


def _senders(search: str) -> str:
    """A Gmail search's senders as words: "from:(a OR b)" is "a or b"."""
    return search.removeprefix("from:").removeprefix("(").removesuffix(")").replace(" OR ", " or ")


def broken_rule(password: str) -> str | None:
    """What a password Lisul chose lacks for RULE, or None when it keeps it."""
    if len(password) not in LENGTHS or not set(password) <= set("".join(_KINDS)) \
            or not all(set(password) & set(kind) for kind in _KINDS):
        return f"Use {RULE}."
    return None
