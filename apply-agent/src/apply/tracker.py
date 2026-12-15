"""The Tracker: one row per Application.

Apply keeps it in the data folder (`FileTracker`, KAN-544). It is Apply's own
working state: Holds to approve, Missing facts to answer, Requests, Employer
accounts and the Answers list. The record of where each application stands
is WorkIt's Applications Tracker (../docs/adr/0007)."""

import dataclasses
import json
import os
import re
import sys
import threading
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from apply import locks
from apply.home import HOME
from apply.model import Outcome, Posting, Status, job_title
from apply.workit import Stage, Write


@dataclass
class Row:
    """One Application's Tracker row, found by Application ID, never by position.

    The Orchestrator writes every field but Lisul's: approve, outcome, answer,
    and the essay once the row is held. It only reads those. `apply mail`
    writes the Suggested outcome beside Lisul's Outcome, never the Outcome."""

    application_id: str
    company: str
    role: str
    posting_url: str
    job_system: str
    status: Status
    date_applied: date | None = None
    reason: str = ""
    record: str = ""  # link to the Application's Record
    missing_fact: str = ""  # the question no Applicant profile entry answers
    missing_fact_options: str = ""  # what its form offers to pick from, one a line (options_cell)
    bot_signals: str = ""  # how a filled form's Chrome ran, and its Bot signals: "headless: captcha"
    essay: str = ""  # a held Application's High-stakes essay, which Lisul may edit
    answer: str = ""  # Lisul's answer to the Missing fact
    approve: bool = False  # Lisul releases a Hold
    outcome: Outcome | None = None
    suggested_outcome: Outcome | None = None  # what the employer's latest mail says, for Lisul to confirm
    confirmation_received: date | None = None  # the day an employer's mail showed the Application arrived

    def posting(self) -> Posting:
        """The Posting this row's Application is for, rebuilt from the row."""
        return Posting(id=self.application_id, company=self.company, title=self.role, url=self.posting_url)


@dataclass(frozen=True)
class EmployerAccount:
    """A login on one employer's careers site: one Apply made, or one Lisul added in Job-Site Accounts (an account he
    had already, KAN-1005). Its password lives only in the secrets file, never in the Tracker."""

    company: str
    site: str
    login: str
    created: date


# A Workday tenant at its shared host, as the Fill engine names it (`wd5.myworkdaysite.com/kla`, from
# `wd5.myworkdaysite.com/recruiting/kla/...`): its data center, then the tenant.
_SHARED_WORKDAY = re.compile(r"(wd\d[\w-]*)\.myworkdaysite\.com/([\w-]+)", re.IGNORECASE)


def account_site(tenant: str) -> str:
    """The one name a Workday tenant's Employer account is kept under (2026-12-09, the user's call). Workday serves a
    tenant at its own host, `kla.wd5.myworkdayjobs.com`, and at the shared `wd5.myworkdaysite.com/recruiting/kla`,
    which the Fill engine names `wd5.myworkdaysite.com/kla`; both name the first here. Named apart, a run through one
    host made a second account at a tenant that had one through the other. Every place that names an account's site
    from a link goes through here: a run (workday.site_of), Add (accounts_tab), the native host and preflight. Any
    other name (a tenant's own host, a sign-in page's host) is its own. The engine keeps its names for its own state."""
    shared = _SHARED_WORKDAY.fullmatch(tenant)
    return f"{shared[2]}.{shared[1]}.myworkdayjobs.com".lower() if shared else tenant


def account_at(accounts: list[EmployerAccount], site: object) -> EmployerAccount | None:
    """The Employer account at `site`: the newest row, whose password the secrets file keeps (one a site). A
    Developer checkout's list may also hold an older row there, made with an email changed since. Every reader of
    "the account at a site" goes through here (round 7 of KAN-1005's review: the native host took the oldest)."""
    return next((account for account in reversed(accounts) if account.site == site), None)


def put_in(accounts: list[EmployerAccount], account: EmployerAccount) -> list[EmployerAccount]:
    """`accounts` with `account` in place of the row at its site (account_at's, the newest), else at the end."""
    at = [i for i, listed in enumerate(accounts) if listed.site == account.site]
    return [*accounts[:at[-1]], account, *accounts[at[-1] + 1:]] if at else [*accounts, account]


# Heads a Missing fact options cell whose question takes any number of the options.
ANY_OF = "Any of:"


def options_cell(choices: dict | None) -> str:
    """A Missing fact's choices (worker.choices) as its Tracker cell: one option a
    line, under ANY_OF when it takes several; "" for one answered in words."""
    if not choices:
        return ""
    return "\n".join(([ANY_OF] if choices["kind"] == "multi_select" else []) + choices["options"])


def cell_options(cell: str) -> dict | None:
    """A Missing fact options cell back as its choices, None if it is empty."""
    lines = [line.strip() for line in cell.splitlines() if line.strip()]
    many = bool(lines) and lines[0] == ANY_OF
    options = lines[1:] if many else lines
    return {"kind": "multi_select" if many else "select", "options": options} if options else None


# Row fields only Lisul writes.
LISULS = {"approve", "outcome", "answer"}


def check_writable(row: Row, fields: dict) -> None:
    """Raise ValueError if `fields` would overwrite anything Lisul owns in `row`."""
    for field in fields:
        if field in LISULS or (field == "essay" and row.status == Status.HELD):
            raise ValueError(f"{field} on {row.application_id} is the applicant's; the Orchestrator only reads it")


def check_new(row: Row) -> None:
    """Raise ValueError if a new row sets anything only Lisul writes."""
    check_writable(row, {field: value for field in LISULS if (value := getattr(row, field))})


class InMemoryTracker:
    """The Tracker fake for whole-run tests, with Lisul's edits made by hand."""

    def __init__(self):
        self._rows: dict[str, Row] = {}
        self._requests: list[str] = []
        self._accounts: list[EmployerAccount] = []

    def add(self, row: Row) -> None:
        check_new(row)
        if row.application_id in self._rows:
            raise ValueError(f"{row.application_id} already has a row")
        self._rows[row.application_id] = row

    def update(self, application_id: str, **fields) -> None:
        row = self._rows[application_id]
        check_writable(row, fields)
        self._rows[application_id] = dataclasses.replace(row, **fields)

    def answer(self, application_id: str, text: str) -> None:
        self._rows[application_id] = dataclasses.replace(self._rows[application_id], answer=text)

    def approve(self, application_id: str, essay: str | None = None) -> None:
        """Lisul approves a Hold in the Apply window: the next check sends it,
        with `essay` (his edit of its essays) in place of the row's when given."""
        edits = {"approve": True} | ({"essay": essay} if essay is not None else {})
        self._rows[application_id] = dataclasses.replace(self._rows[application_id], **edits)

    def get(self, application_id: str) -> Row | None:
        return self._rows.get(application_id)

    def rows(self) -> list[Row]:
        return list(self._rows.values())

    def edit_as_lisul(self, application_id: str, **fields) -> None:
        """Lisul ticks Approve, picks an Outcome, edits an essay or answers a Missing fact."""
        self._rows[application_id] = dataclasses.replace(self._rows[application_id], **fields)

    def requests(self) -> list[str]:
        return list(self._requests)

    def remove_request(self, url: str) -> None:
        if url in self._requests:
            self._requests.remove(url)

    def add_request(self, url: str) -> None:
        self._requests.append(url.strip())

    def add_employer_account(self, account: EmployerAccount) -> None:
        self._accounts.append(account)

    def put_employer_account(self, account: EmployerAccount) -> None:
        """List `account` in place of the one at its site (Settings' Add, or a changed email), else add it."""
        self._accounts = put_in(self._accounts, account)

    def employer_accounts(self) -> list[EmployerAccount]:
        return list(self._accounts)

    def paste_request(self, url: str) -> None:
        """Lisul pastes a Posting link into the Requests tab."""
        self._requests.append(url.strip())


# The Tracker file in the data folder: a Developer checkout's. WorkIt Auto Apply keeps none (KeychainTracker).
TRACKER = HOME / "tracker.json"
# WorkIt Auto Apply's applications on the student's Applications Tracker on WorkIt, as the Tracker file's rows (W11):
# with no Tracker file, what Lisul applied to before (the screener facts, other roles at the company) is WorkIt's,
# read once a run by the already-applied check (apply.already_applied.Check). Empty in a Developer checkout.
ON_WORKIT: list[dict] = []
# The company a Write names when the row has none: WorkIt's add by link needs one.
UNKNOWN_COMPANY = "Unknown company"

# The name, in the secrets file's Employer accounts section (keychain.EMPLOYER_ACCOUNTS), of the list of the accounts
# WorkIt Auto Apply made (W11): no site is named this (a site is a host), so it never reads as an account. Their
# passwords are the section's other names. The file has no size limit an item, so the list has none (KAN-1005).
ACCOUNT_LIST = "account list"


# Held over each read-and-write of the list: two Workers' new accounts at once, or Settings' Add or Change email beside
# a run's new account, each sees the other's. One for the process, never one a tracker: Settings and each run have
# their own KeychainTracker, and Settings wrote back a list without the run's new row (round 10 of KAN-1005's review).
_LIST = threading.Lock()


def accounts_in(keychain) -> list[EmployerAccount]:
    """The Employer accounts the keychain's list names (ACCOUNT_LIST); none when it names none."""
    kept = keychain.password(ACCOUNT_LIST)
    return [EmployerAccount(**{**a, "created": date.fromisoformat(a["created"])}) for a in json.loads(kept or "[]")]


def keep_accounts(keychain, accounts: list[EmployerAccount]) -> None:
    keychain.save(ACCOUNT_LIST, json.dumps([dataclasses.asdict(a) for a in accounts], default=_plain))


class KeychainTracker(InMemoryTracker):
    """WorkIt Auto Apply's Tracker (W11): no Tracker file. Its rows live in memory for the run (WorkIt's Applications
    Tracker is the record of where each application stands), and its Employer accounts, which must outlive a launch
    so a job site's account is signed in to and never made again, live in the secrets file beside their passwords
    (`keychain`, a keychain.Secrets)."""

    def __init__(self, keychain):
        super().__init__()
        self._keychain = keychain

    def employer_accounts(self) -> list[EmployerAccount]:
        return accounts_in(self._keychain)

    def add_employer_account(self, account: EmployerAccount) -> None:
        with _LIST:
            keep_accounts(self._keychain, [*accounts_in(self._keychain), account])

    def put_employer_account(self, account: EmployerAccount) -> None:
        with _LIST:
            keep_accounts(self._keychain, put_in(accounts_in(self._keychain), account))

# FileTracker's methods that change the file; every other one only reads it.
_WRITES = ("add", "update", "answer", "approve", "edit_as_lisul", "remove_request", "add_request", "paste_request",
           "add_employer_account", "put_employer_account")
_READS = ("get", "rows", "requests", "employer_accounts")


class FileTracker(InMemoryTracker):
    """The Tracker as one JSON file in the data folder (KAN-544). Each call
    reads the file, and each write saves it again (atomically), under a lock
    file: several processes (a run, the window, `apply mail`) share it."""

    def __init__(self, path: Path = TRACKER):
        super().__init__()
        self.path = path

    @contextmanager
    def _held(self, write: bool):
        with locks.held(self.path.with_suffix(".lock")):
            self._load()
            yield
            if write:
                self._save()

    def fill(self, rows: list[Row], requests: list[str]) -> None:
        """Put rows and Requests in as they are, Lisul's cells too: the one-time copy of the Sheet."""
        with self._held(write=True):
            for row in rows:
                self._rows.setdefault(row.application_id, row)
            self._requests += [url for url in requests if url not in self._requests]

    def _load(self) -> None:
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            saved = {}
        self._rows = {row["application_id"]: _row(row) for row in saved.get("applications", [])}
        self._requests = list(saved.get("requests", []))
        self._accounts = [EmployerAccount(**{**a, "created": date.fromisoformat(a["created"])})
                          for a in saved.get("employer_accounts", [])]
        # A file from before W11 also holds an "answers" list (the Tracker's Answers tab, removed): its next save drops it.

    def _save(self) -> None:
        saved = {"applications": [dataclasses.asdict(row) for row in self._rows.values()],
                 "requests": self._requests,
                 "employer_accounts": [dataclasses.asdict(a) for a in self._accounts]}
        part = self.path.with_suffix(".part")
        part.write_text(json.dumps(saved, indent=1, default=_plain), encoding="utf-8")
        os.replace(part, self.path)


def past_applications(posting_url: str = "", path: Path | None = None) -> tuple[list[str], list[str]]:
    """The companies the Tracker shows an Application submitted to, and those of them where Lisul's Outcome
    is an interview or an offer, but for `posting_url`'s own row (the Application being filled). Read
    without the lock: the file is saved whole (os.replace), and a plan may run while a write holds it."""
    rows = [row for row in saved(path)["applications"] if row.get("company") and row.get("posting_url") != posting_url
            and row.get("status") == Status.SUBMITTED]
    interviewed = (Outcome.INTERVIEW, Outcome.OFFER)
    return (sorted({row["company"] for row in rows}),
            sorted({row["company"] for row in rows if row.get("outcome") in interviewed}))


def saved(path: Path | None = None) -> dict:
    """The Tracker file at `path` as saved (its applications and Requests; none when it is missing or won't read),
    with WorkIt Auto Apply's rows from WorkIt (ON_WORKIT) among its applications."""
    try:
        kept = json.loads((path or TRACKER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        kept = {}
    return {**kept, "applications": [*kept.get("applications", []), *ON_WORKIT]}


def _plain(value):
    if isinstance(value, date):
        return value.isoformat()
    raise TypeError(type(value).__name__)


def _row(saved: dict) -> Row:
    """A saved row. A role that is a page's chrome (model.job_title: "Log in or create account | Amazon.jobs",
    saved before Apply checked it) is read as none, and leaves the file at its next save."""
    day = lambda value: date.fromisoformat(value) if value else None
    return Row(**{**saved, "role": job_title(saved.get("role") or ""), "status": Status(saved["status"]),
                  "date_applied": day(saved["date_applied"]),
                  "outcome": Outcome(saved["outcome"]) if saved["outcome"] else None,
                  "suggested_outcome": Outcome(saved["suggested_outcome"]) if saved["suggested_outcome"] else None,
                  "confirmation_received": day(saved["confirmation_received"])})


def _locked_call(name: str, write: bool):
    method = getattr(InMemoryTracker, name)

    def call(self, *args, **kwargs):
        with self._held(write):
            return method(self, *args, **kwargs)

    call.__name__, call.__doc__ = name, method.__doc__
    return call


for _name in _WRITES + _READS:
    setattr(FileTracker, _name, _locked_call(_name, _name in _WRITES))


# The Applications Tracker stage each Apply status writes (KAN-544). Other
# statuses (filling, queued, failed, closed...) write nothing. A Hold is
# needs_you, never queued: WorkIt's extension fills queued applications.
STAGES = {Status.SUBMITTED: Stage.APPLIED, Status.HANDOFF: Stage.NEEDS_YOU, Status.MISSING_FACT: Stage.NEEDS_YOU,
          Status.HELD: Stage.NEEDS_YOU}


class WorkItTracker:
    """A Tracker that also writes each Application's new status to the
    student's Applications Tracker (KAN-544), through workit.WaitingWrites:
    the row is kept in `inner` first, then the write goes, or waits in the
    queue. `resume_of(application_id)` is the file a
    submitted form was given as the resume ("" for none), kept as its Sent
    resume. A write that fails is said and never stops the run."""

    def __init__(self, inner, writes, resume_of: Callable[[str], str],
                 ref_of: Callable[[str, list], dict] = lambda application_id, answers: {},
                 sent_of: Callable[[str], list] = lambda application_id: []):
        """WorkIt Auto Apply's applied write (W11) carries what the form sent (`sent_of`) and names its Sent resume
        by its id on WorkIt (`ref_of`, from those answers: with no file)."""
        self.inner = inner
        self._writes = writes
        self._resume_of = resume_of
        self._ref_of = ref_of
        self._sent_of = sent_of

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def add(self, row: Row) -> None:
        self.inner.add(row)
        self._record(row, None)

    def update(self, application_id: str, **fields) -> None:
        before = self.inner.get(application_id)
        self.inner.update(application_id, **fields)
        if "status" in fields:
            self._record(self.inner.get(application_id), before.status if before else None)

    def _record(self, row: Row, before: Status | None) -> None:
        stage = STAGES.get(row.status)
        if stage is None or row.status == before:
            return
        applied = stage == Stage.APPLIED
        try:
            answers = self._sent_of(row.application_id) if applied else []
            said = self._writes.send(Write(
                row.application_id, row.posting_url, row.company or UNKNOWN_COMPANY, row.role or "Job", stage,
                self._resume_of(row.application_id) if applied else "",
                resume_ref=self._ref_of(row.application_id, answers) if applied else {}, answers=answers))
        except Exception as error:  # the run goes on: the row is in Apply's own Tracker
            said = f"not in your Applications Tracker ({type(error).__name__}: {error})"
        print(f"{row.company}, {row.role}: {said}", file=sys.stderr)
