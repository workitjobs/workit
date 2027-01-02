"""Rehearsals: `apply rehearse <link>...` takes each link through the real
Application path, as `apply run` takes a Request (the job system, Question
set, planner, Claude's essays, the Filler or Claude fill, the Pre-submit
check and its Sonnet re-plan), and stops on the form's last page. Apply
never submits it.

Two lines of defence keep it so. The Worker, rehearsing, returns before any
Filler's submit; and every page it opens carries the submit guard
(submit_guard.py), which blocks a submit click, a POST form's native
submission and each job system's final application request in the page.
Claude fill hears what it blocked while Claude drove, so a Submit click of
Claude's ends the rehearsal in the Handoff a run would make, unsent.
Once a link has ended, Apply no longer drives its page, so the guard comes
off the page held open for Lisul: he checks it and may press Submit himself,
or approve it in the window, and Apply presses that Submit for him (ADR 0006).
If the job system then asks for a code it emails, Apply types it in from
Gmail (email_code.py) and presses nothing: the Submit after it is his too.

It signs in as a run does: with Google where a job system offers it, else
with the Keychain password, or by making an Employer account (its password
saved to Keychain first) and reading its code or link from Gmail. A sign-in
whose mail can't be read, Gmail not being set up, stops it: "needs sign-in".

Each link runs on its own thread, in its own Worker profile's browser (link
n in profiles/worker-n), so each page can stay open where it stopped.

A link sent in later (`apply rehearse --into`, the window's POST /rehearse, KAN-645) runs in a
Worker already running, in a tab of its own beside the forms open there, with a tile of its own:
so a job site's sign-in, kept only for the browser's session, serves the next posting too.
"""

import queue
import re
import sys
import threading
import time
import traceback
import weakref
from collections.abc import Callable, Iterable
from contextlib import ExitStack, contextmanager, nullcontext
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING, get_args
from urllib.parse import urlsplit

from apply import (
    already_applied,
    ashby,
    asking,
    auto_submit,
    batch,
    bot_signals,
    build,
    captcha,
    code_box,
    description,
    eightfold,
    embedded,
    fill_engine,
    greenhouse,
    keepalive,
    lever,
    masked,
    on_page,
    oracle,
    refused_submit,
    regenerate,
    send_button,
    sent_capture,
    stuck,
    submit_guard,
    tailored,
    trace,
    upload_origin,
    usage,
    vault_sign_in,
    verify,
    workday,
    workit,
)
from apply.accounts import NEEDS_SIGN_IN, Accounts, SignIns
from apply.adapters import Adapters, AIModelError, JobSite, SetupError, Tracker
from apply.answers_tab import Refused
from apply.asking import for_essay
from apply.captcha import Waiter
from apply.essays import ASK, TOLD, from_cell, headings
from apply.model import Posting, Question, Site, Status, job_title, one_line
from apply.orchestrator import (
    CALIBRATION,
    FIX_HERE,
    UNKNOWN_RESET_WAIT,
    WORKERS,
    by_filler,
    keep_repair_requests,
)
from apply.plain.bridge import WorkerGone
from apply.profile import ApplicantProfile
from apply.records import SECRET, Filled, Record
from apply.request import resolve
from apply.submit_guard import (
    DriveGuard,
    applied_dismissed,
    guard,
    lift,
    rearm,
    renote,
    warn_applied,
)
from apply.tracker import Row
from apply.verify import verifying
from apply.worker import (
    FormMemory,
    Result,
    apply_to,
    keep_sent,
    named,
    page_html,
    sent_files,
    sent_folder,
    with_answer,
)

if TYPE_CHECKING:  # developer modules (apply.build): for their types only
    from apply import ask
    from apply.email_code import EmailCode

# Claude fill's cost, which ends its reason; a rehearsal shows it as tokens.
CLAUDE_FILL_COST = re.compile(r"(^|; )Claude fill: \d+ sessions, [^;]*tokens$")
WHY_LENGTH = 300  # of the why on a summary line
READY = "ready to submit"
SIGN_IN = "needs sign-in"
FAILED = "failed"
ALREADY = "already applied"  # the student applied to it before: its form was never opened (KAN-621)
STOPPED_ONE, YOU_STOPPED = "skipped", "you stopped it"  # the student stopped this one application while it filled
# How each job system shows that an application went in; any other, by its words.
CONFIRMED = {"greenhouse": greenhouse.confirmed, "lever": lever.confirmed, "ashby": ashby.confirmed,
             "workday": workday.confirmed, "eightfold": eightfold.confirmed}
# What the tile says when a job system turned Lisul's own Submit down as a bot's (Lever's "error verifying"):
# sending it again from the Worker's Chrome gets the same answer.
TURNED_DOWN = "Nothing went in. {}; the Record has every answer"
THANKS = re.compile(r"thank you for (applying|your (job )?application|submitting)|application (has been |was )?(submitted|received)"
                    r"|we['’]ve received your application|successfully submitted", re.IGNORECASE)
# The reason of a Tracker row for an Application Lisul submitted himself from a rehearsal.
SUBMITTED_BY_LISUL = "You submitted it yourself from a rehearsal; Apply filled it"
SENT_ANYWAY = "; sent past the Pre-submit review's hold: {}"  # after SUBMITTED_BY_LISUL, with the student's reason
# What a held page's hold() ends on, besides "" (closed): Lisul pressed Fill again, or Resume.
AGAIN, RESUME = "again", "resume"
# A rehearsal that ruled Lisul out (Not eligible, Closed) offers this button on its tile: the form is filled all the
# same, as in any rehearsal, and its note says why it was ruled out.
# The Student build's Needs you for a code the job system emailed after the student's Submit (D9, KAN-855).
TYPE_THE_CODE = "The job site emailed you a code: " + FIX_HERE.format("type it") + ", then press its own button"
ANYWAY = "Fill it anyway"
ANYWAY_WHY = f"{ANYWAY}: Apply opens the form and fills it as in any rehearsal. It never presses Submit"
FILLED_ANYWAY = "Filled anyway: {}"
# How a pause at a sign-in ended when Apply went on by itself: Lisul signed in on the page (KAN-670).
SIGNED_IN = "signed in"
VAULT = "signed in from the vault"  # a sign-in pause the vault's login got past (apply.vault_sign_in)
# On the Resume button of a sign-in pause where a captcha showed: Apply no longer goes on by itself.
CAPTCHA_SHOWED = "A captcha showed: do it, then press Resume. Apply won't go on by itself now"
# Why a paused rehearsal can't go on, on its Resume button.
TAB_CLOSED = "The form's tab was closed: start it again"
# A press of his that sends the application itself, not one that goes on to it (Apply now, Complete a profile).
FINAL = re.compile(r"\b(submit|send)\b", re.IGNORECASE)
# Approve and submit (ADR 0006): why Apply didn't press Submit, and a press the job system never confirmed.
APPLIED_FIRST = "You applied here before: dismiss that note on the form first, if you mean to apply again."
# Approve and submit reads no field again (Rehearsed.holding): a fix on the page lifts the hold only with Dismiss,
# Send anyway or a Fill again (_Planned.reviewed_before drops a problem whose answer the student typed over), so a
# fix alone left Submit held under words that said it would do. The window knows it by its first words (view.ts isHeld).
HELD_FIRST = "Submit is held on the form: check the answer its red note names, then dismiss the note."
# A stay press (apply.keepalive) holds it, which Send anyway never lifts: unlike HELD_FIRST, the window offers none.
SESSION_HELD = "Submit is held while Apply kept the job site's session open: dismiss the note on the form first."
PRESSED_ALREADY = "Submit was pressed already: Apply never presses it twice."
CONFIRM_S = 120
CODE_STALE_S = 6.0  # a wrong-code message that showed before a code's press counts again only after this long
# A job system whose Submit posts the whole page: the same page, its form still there, sent nothing (apply.lever).
NEVER_SENT = {"lever": (lever.document_of, lever.never_sent)}
NOT_SENT = ("Apply pressed Submit, but the job site never sent the form: the page is the one Apply pressed it on, with "
            "the form still there, so nothing went in. Its bot check (Lever's invisible hCaptcha) most likely held the "
            "press back. Press Submit on the form yourself, or finish it in your own Chrome.")
UNCONFIRMED = ("Apply pressed Submit, but the job site didn't show that it went in. It may have: look for a "
               "confirmation email before you apply again. Apply won't press Submit on it again.")
# How long Apply's press waits for its confirmation before the form is read for why not (apply.refused_submit): the
# job system's own check answers in the page at once, its confirmation within seconds.
HEAL_AFTER_S = 15
REFUSED = "Apply pressed Submit, but the job site refused it: {said} Fix that on the form, then press Submit yourself."
SITE_REFUSED = ("Apply pressed Submit, but the job site refused it: '{said}' Nothing went in. Press Submit on the form "
                "yourself, or apply on the job's site later.")
OTHER_TAB_REFUSED = ("Apply pressed Submit, but the job site refused it: '{said}' Nothing went in: another window signed "
                     "in to the same job site after this form did, which signed this one out. Confirm who you are on the "
                     "page, then press Submit yourself.")
STILL_REFUSED = ("Apply pressed Submit, fixed what the job site named and pressed it once more, but it still says: {said} "
                 "Fix that on the form, then press Submit yourself.")
SENT = "You pressed Submit on the form: it is yours to send, and Apply fills it no more"
ENDED = "The rehearsal ended: start it again"
# How long a confirmed page stays open before its window closes, in case a pop-up follows.
CLOSE_AFTER_S = 10
# How long a sent form's window may stay open for a pop-up it opened, from its confirmation: then it closes anyway.
SENT_KEEP_S = 120
OUTCOMES = {
    Status.HELD: READY,
    Status.HANDOFF: "handoff",
    Status.NOT_ELIGIBLE: "not eligible",
    Status.CLOSED: "closed",
}
# Outcomes that stop before the form's last page: the page held then is never one to submit from (KAN-636).
STOPPED = (FAILED, SIGN_IN, OUTCOMES[Status.HANDOFF])
# The held page's note when Apply stopped before the form's last page, in the student's words: why it stopped
# (the outcome and its detail) stays in the summary line and the Record, never on the page.
NOT_LAST = "WorkIt filled what it could, but this form isn't finished yet. Please finish it yourself, or press Fill again."
NOT_SIGNED_IN = "WorkIt filled what it could. Please finish signing in, then press Fill again."
SIGNS_IN = re.compile(r"sign(?:ed|ing)?[ -]?in|log(?:ged|ging)?[ -]?in", re.IGNORECASE)
REVIEWED = "Pre-submit review: "  # how a problem the review found begins (worker.Worker): Apply's words, not the note's


@dataclass
class Reopening:
    """`apply reopen` (KAN-720): the forms of the open-forms list, back in the Workers that held them. Link n of
    the rehearsal goes to Worker `workers[n]`, whose profile holds its sign-in; each of `later[k]` is sent into
    Worker k, as `apply rehearse --into` sends one, once the form before it there has stopped. `drafts` is what
    each link's form held (its Record's answers); `since`, when it was opened. Every sign-in is Lisul's."""

    workers: list[int]
    later: dict[int, list[str]] = field(default_factory=dict)
    drafts: dict[str, dict] = field(default_factory=dict)
    since: dict[str, str] = field(default_factory=dict)


# Stop applying (KAN-874): the run's last line, and how long it waits for a form mid-fill to stop before it ends anyway.
STOPPED_APPLYING = "Stopped applying: nothing was submitted, and each filled form was left as it was."
STOP_WAIT = 10.0
# Stop new ones only (KAN-874): no job waiting starts, and each form already filled stays held for the student.
STOPPED_NEW = "Stopped starting new jobs: each filled form stays open for you."
# At most this many forms wait on the student at once, beside one filling in each Worker: each is a browser window,
# and a long run's held forms slowed the student's computer to a halt (live, 2026-11-26). The forms waiting never take
# a Worker's turn: with jobs queued, every Worker fills one while up to this many wait (run10 filled one at a time
# with four Workers, its five places full). The next job opens once the student sends, lets go of, or closes one.
OPEN_FORMS = 5
# A Worker's Chrome gone mid-fill (WorkerGone): the link fills once more, in it started again or in another Worker.
GONE_AGAIN = "Browser {} closed mid-fill: Apply started it again and fills the form anew"
GONE_RETIRED = "Browser {} closed and didn't start again: Apply sends no more jobs to it"
GONE_MOVED = "Browser {} closed mid-fill and didn't start again: Apply fills the form anew in Browser {}"
NO_WORKER_LEFT = "its browser closed, and no other browser of this run can take it"
# The history line of a reopened form, first on its tile.
REOPENED = "Reopened after Apply stopped (open since {}): Apply types nothing into a sign-in"


@dataclass
class Rehearsed:
    """How one rehearsed link ended, for its summary line."""

    posting: Posting
    outcome: str
    why: str = ""
    title: str = ""  # the page's title where it stopped, when the link named no role; "" for page chrome
    filled: int = 0  # questions with an answer on the page
    asked: int = 0  # questions the form asked
    missing: tuple[str, ...] = ()
    tokens: int = 0
    seconds: float = 0.0
    usage: dict = field(default_factory=dict)  # those tokens by stage (apply.usage)
    record: str = ""  # where its Record is, once filled
    problems: tuple[str, ...] = ()  # what the Pre-submit check and review found wrong on the form
    files: list[dict] = field(default_factory=list)  # each file the form was given, as its tile lists them
    saved: Record | None = None  # its Record as saved, to save again with what Lisul filled in later
    history: tuple[str, ...] = ()  # each pause and Resume, "HH:MM Paused: why" / "HH:MM Resumed: ...", in order
    form: "regenerate.Form | None" = None  # each answer Claude wrote, for Lisul to have one written again
    asks: tuple[dict, ...] = ()  # each Ask Claude message on the held page, and how it went (apply.ask)
    questions: tuple[Question, ...] = ()  # the form's questions, as its Filler read them: where each Missing fact's field is
    where: dict[str, str] = field(default_factory=dict)  # each Missing fact's context line (apply.asking), by question
    # The Pre-submit review's problems with a legal or eligibility answer (verify.LEGAL), as (field, why): each
    # holds Submit on the held page until Lisul dismisses it (on the page or in the window).
    legal: tuple[tuple[str, str], ...] = ()
    # (label, answer) of each answer that came after its step was saved without it (KAN-687): the hold fills each
    # on its own step once, through the window's in-place fill, and lists it as left blank till then.
    left_behind: tuple[tuple[str, object], ...] = ()
    no_ai: bool = False  # AI was refused at the usage limit: it wrote or checked none of this form, or only some
    listed: tuple[dict, ...] = ()  # each answer on the form, as the window's What we filled lists it (_Planned.listed)
    overridden: str = ""  # the student's reason to send it past the Pre-submit review's holds (Send anyway)

    def holding(self) -> str:
        """What holds Submit on the held page now: each legal problem Lisul hasn't dismissed; "" for none."""
        gone = verify.dismissed(self.posting.id) if self.legal else set()
        return "; ".join(verify.Flag(f, why, verify.REVIEW).line() for f, why in self.legal if (f, why) not in gone)

    def dismiss_holds(self) -> None:
        """Lisul pressed the held note's Dismiss: no legal problem holds Submit any more, in this run or the next."""
        for f, why in self.legal:
            verify.dismiss(self.posting.id, f, why)

    def warning(self) -> str:
        """What to fix on the held page before submitting it, if anything, a line each, in the student's words."""
        found = [p.removeprefix(REVIEWED) for p in self.problems]
        if self.missing:
            found.append("Please fill in: " + ", ".join(self.missing))
        if self.outcome in STOPPED:  # a failure or a pause mid-form: never "done, Submit is yours"
            signing_in = self.outcome == SIGN_IN or SIGNS_IN.search(self.why or "")
            found.insert(0, NOT_SIGNED_IN if signing_in else NOT_LAST)
        return "\n".join(one_line(f) for f in found)

    def wrong(self) -> bool:
        """Whether the held page's note is red: an answer is wrong, or Apply stopped before the last page."""
        return bool(self.problems) or self.outcome in STOPPED

    def line(self) -> str:
        p = self.posting
        outcome, why = self.outcome, one_line(self.why)
        if outcome == ALREADY:  # no form was opened: nothing filled, no tokens
            return " | ".join([p.company or urlsplit(p.url).hostname or p.url, p.title or "(role not named)",
                               p.job_system, why])
        if len(why) > WHY_LENGTH:
            why = why[:WHY_LENGTH - 1] + "…"  # the Record has it all
        if why:
            outcome += f" (a run would hold it: {why})" if self.outcome == READY else f": {why}"
        return " | ".join([
            p.company or urlsplit(p.url).hostname or p.url,
            p.title or self.title or "(role not named)",
            p.job_system,
            outcome,
            f"{self.filled}/{self.asked} fields filled",
            "Missing facts: " + ("; ".join(self.missing) or "none"),
            f"{self.tokens:,} tokens" + (f" ({usage.short(self.usage)})" if self.usage else ""),
            f"{self.seconds:.0f} s",
        ])


def rehearse(
    urls: list[str], adapters: Adapters, profile: ApplicantProfile, workers: int = WORKERS,
    keep_open: bool = True, out: Callable[[str], None] = print, on_done: Callable[[], object] = lambda: None,
    submitted_to: Tracker | None = None, together: bool = False, force: bool = False,
    reopening: Reopening | None = None,
) -> list[Rehearsed]:
    """Rehearse every link, `workers` at a time, printing a summary line as
    each ends. With `keep_open`, each page then stays open where it stopped,
    Lisul's now, until its window is closed or Ctrl-C is pressed: an
    Application he submits from it is kept in `submitted_to` (the Tracker),
    and its note's Fill again fills the form once more, with a new summary
    line. `on_done` runs once every link has ended, before the pages are
    held, or once Stop applying ends the run. With `together`, every link's form waits, open and planned, until
    each link's form is (or its rehearsal ended) and Lisul presses the
    window's Start button; then all start filling at once, a Worker each:
    for filming. A link Lisul already applied to (adapters.applied_before)
    ends at once, its form never opened, unless `force`: then its held page
    keeps Submit blocked under a red note until he dismisses it. With
    `reopening` (`apply reopen`), the links are forms Apply held before it
    stopped: each opens in its own Worker, keeps what it held, and signs in
    as any rehearsal does (KAN-878). Returns the
    links' first summaries in the order they ended."""
    fill_engine.ready()  # WorkIt's engine downloaded and checked before any Worker opens: a refusal stops the run (W7)
    adapters.board.run(mode="rehearsal", queued=len(urls), waiting=list(urls))
    if unchecked := adapters.applied_before.problem():  # no silent pass: the window and the terminal say so
        adapters.board.run(unchecked=already_applied.UNCHECKED.format(unchecked))
        out(already_applied.UNCHECKED.format(unchecked))
    gate = threading.Semaphore(len(urls) if together else workers)
    # Forms open at once: OPEN_FORMS waiting on the student, plus one filling in each Worker (`gate`), so the forms
    # waiting never leave a Worker idle while jobs are queued. A place is taken before a form opens and given back
    # once it is submitted or its page closes. Start together opens every form before any fills, so it isn't capped.
    room = threading.Semaphore(len(urls) if together else OPEN_FORMS + workers)
    if not together:  # the window says why jobs wait once every place holds a form waiting on the student
        adapters.board.run(open_forms=OPEN_FORMS + workers)
    start = _Together(len(urls) if together else 0, adapters.board.wait_for_start)
    if together:
        adapters.board.run(start="waiting")
    release = threading.Event()  # set: close every page
    if not keep_open:
        release.set()
    finished: queue.Queue[Rehearsed] = queue.Queue()
    calibration = _Calibration(adapters, profile)
    accounts = _Accounts(adapters, profile, submitted_to or adapters.tracker)
    if reopening and (aim := getattr(adapters.board, "aim", None)):
        aim(reopening.workers)  # tile n shows the Worker that holds link n's sign-in
    # Each tile's first fill has stopped for something other than a sign-in: a reopened Worker's next link goes in.
    settled: dict[int, threading.Event] = {}

    turns: dict[str, threading.Semaphore] = {}

    def site_turn(n: int, url: str) -> threading.Semaphore:
        """The turn link `url` (tile `n`) waits for before its form opens: one per site sign_in_alone names, so its
        forms open one at a time, else its own."""
        with writing:
            return turns.setdefault(sign_in_alone(url) or f"tile {n}", threading.Semaphore(1))

    def settles(n: int) -> threading.Event:
        with writing:
            return settled.setdefault(n, threading.Event())

    writing = threading.Lock()
    used: set[int] = set()  # each Worker a link of this run has filled in (into takes a link there)
    # Links' threads that hold no page and only wait on a button (an already-applied tile, Fill it anyway): they never
    # keep the run up once every other link has ended. Else a run whose forms were all sent or closed ran on, the
    # window's run still going, till Ctrl-C (run7, 2026-11-26).
    idle: set[threading.Thread] = set()
    waiting: dict[int, str] = dict(enumerate(urls))  # links not started yet, by tile: the window's "queued"
    opening: dict[int, str] = {}  # links started whose tile says nothing of them yet: the window's "starting"
    dropped: set[int] = set()  # links taken out of the run before they started (remove)
    let_go_of: set[int] = set()  # links whose form the student stopped, or isn't applying to
    # Each posting's tile in this run, by its key (workit.job_key): a link sent in again, as the same or another link
    # to that posting (a Greenhouse board's link, then its embed's), joins it no more (KAN-839).
    posted = {workit.job_key(url): n for n, url in reversed(list(enumerate(urls)))}

    def told() -> None:  # under `writing`
        adapters.board.run(queued=len(waiting), waiting=list(waiting.values()), starting=list(opening.values()))

    def on_its_tile(n: int) -> None:  # link `n`'s tile shows its job now, or its thread is over
        with writing:
            if opening.pop(n, None) is not None:
                told()

    def started(n: int) -> bool:  # a link got its Worker: one fewer queued. False: it was removed, and never runs
        with writing:
            if n in dropped:
                return False
            if link := waiting.pop(n, None):
                opening[n] = link
            told()
            return True

    def remove(link: str) -> bool:
        """Take the link out of the run before it starts (Remove in the student's window). False: it started, or
        isn't in the run."""
        with writing:
            n = next((n for n, url in waiting.items() if url == link), None)
            if n is None:
                return False
            del waiting[n]
            dropped.add(n)
            told()
        out(f"{link} | removed: it won't run")
        return True
    if removing := getattr(adapters.board, "removing", None):
        removing(remove)
    stopped = threading.Event()
    closed_to_new = threading.Event()  # Stop new ones only: no link waits to start, and none is taken in

    def stop(new_only: bool = False) -> None:
        """End the run (`apply window stop`): no link waiting starts, and each held page is let
        go, unsubmitted. A fill under way goes on to its own end, which never submits, unless the run's Workers
        close first. With `new_only` (Stop new ones only), only the links waiting go: a fill under way ends held
        as any does, and each held page stays the student's until they close it or stop the run."""
        with writing:
            dropped.update(waiting)
            waiting.clear()
            told()
        closed_to_new.set()
        if new_only:
            out(STOPPED_NEW)
            return
        stopped.set()
        release.set()
    if stopping := getattr(adapters.board, "stopping", None):
        stopping(stop)
    # Workers whose Chrome went and wouldn't start again: no link goes to one any more. Plain Worker 1's Chrome died
    # in run10 (2026-11-26), and each link sent in after went to it and failed minutes and many tokens later.
    retired: set[int] = set()
    up = lambda k: bool(getattr(adapters.site, "running", lambda k: False)(k))

    def instead_of(worker: int) -> int | None:
        """Another Worker of this run for a link meant for `worker`, never a retired one: one whose Chrome runs
        first, else any (its next form starts it). None when there is none."""
        with writing:
            others = sorted(used - retired - {worker})
        return next((k for k in others if up(k)), others[0] if others else None)

    def revive(worker: int) -> int | None:
        """Worker `worker`'s Chrome went mid-fill (WorkerGone): start it again on its own profile, else retire it.
        The Worker the link fills anew in, or None when no Worker is left."""
        if getattr(adapters.site, "relaunch", lambda k: False)(worker):
            with writing:
                retired.discard(worker)  # another form's relaunch failed, this one's worked: it takes links again
            out(GONE_AGAIN.format(worker + 1))
            return worker
        with writing:
            retired.add(worker)
        out(GONE_RETIRED.format(worker + 1))
        return instead_of(worker)

    @contextmanager
    def waiting_only():
        """This link's thread holds no page now and only waits on a button: it is in `idle` till it goes on."""
        me = threading.current_thread()
        with writing:
            idle.add(me)
        try:
            yield
        finally:
            with writing:
                idle.discard(me)

    def one(n: int, url: str, worker: int | None = None) -> None:
        """Link `url` on tile `n`, in Worker `worker` (default: Worker n, its own). Whatever path its thread ends on
        (a failure, an exception, a page gone), its place among the open forms is given back: five failed jobs
        kept theirs, and the run filled one form at a time with jobs queued (live, 2026-11-26)."""
        slot = _Slot(room)
        try:
            _one(n, url, worker, slot)
        finally:
            on_its_tile(n)
            slot.give()

    def _one(n: int, url: str, worker: int | None, slot: "_Slot") -> None:
        site = _Kept(adapters.site, n if worker is None else worker,
                     shown=lambda tab: getattr(adapters.board, "showing", lambda tile, tab: None)(n, tab))
        with writing:
            used.add(site.worker)
        done = None
        # What the AI wrote for this form, for each fill of it: Fill again, or the fill after its Chrome closed, in
        # whichever Worker fills it then (worker.FormMemory, KAN-774). Gone with the form's thread.
        memory = FormMemory()
        first = []  # the link's first summary went to `finished` (at its first pause, else at its end)
        after = []  # how the hold of a pause ended, when user didn't press Resume: AGAIN, or "" (closed)
        may_be_in = False  # a Submit was pressed on its page, and nothing showed that it didn't go in (sending)

        def submitted(page) -> None:  # Lisul sent the form from the held page
            if done.saved is not None:  # what it sent, as the form showed it at the press, for the applied write
                SENT_ANSWERS[done.posting.id] = sent_answers(done.saved, captured.values)
            with writing:
                note = _keep_submission(submitted_to, done, adapters.clock.now().date())
            note += _keep_confirmation(page, done, adapters)
            # Sent: nothing on it waits on him now, and an answer given later neither fills it nor shows it unsent.
            done.outcome, done.missing = str(Status.SUBMITTED), ()
            TOLD.pop(done.posting.url, None)  # his answers to its Essay facts: never kept past its submit
            batch.done(url)  # it went in: a restart has nothing of it to bring back (KAN-719)
            adapters.board.update(n, status="submitted", why=note, missing=[], session="")
            out(" | ".join([done.posting.company or done.title or url, done.posting.title or done.title, note]))
            leave_room()  # sent: its thank-you tab may stay open, but it waits on no one, so the next job may open

        def held() -> None:  # its form is open and planned: Ready, then Filling once Start is pressed
            if together:
                adapters.board.update(n, stage="ready")
            start.arrive(n)
            if together:
                adapters.board.update(n, stage="")

        tells = Waiter(adapters.board, n, adapters.phone, profile, dict)

        def challenged() -> None:  # a captcha after Lisul's own Submit: his to do; Apply only tells him
            tells.tell(done.posting.company)
            adapters.board.update(n, status="handoff", why=captcha.AFTER_HIS_SUBMIT, captcha=True)
            out(" | ".join([done.posting.company or done.title or url, done.posting.title or done.title,
                            "a captcha came up after your Submit: do the captcha yourself"]))

        def turned_down(said: str) -> None:  # the job system refused Lisul's own Submit: only his own Chrome can send it
            why = TURNED_DOWN.format(captcha.blocked(done.posting.company, done.posting.url, said))
            adapters.board.update(n, status="handoff", why=why, blocked=True, resume=None)
            out(" | ".join([done.posting.company or done.title or url, done.posting.title or done.title, why]))

        def sending(now: bool, maybe: bool) -> None:
            """A Submit was pressed on the held form, and the job site may still confirm it (`now`): Stop waits for
            that. Once it won't, `maybe` says it may have gone in all the same; else nothing did."""
            nonlocal may_be_in
            may_be_in = now or maybe
            adapters.board.update(n, sending=now, maybe_sent=may_be_in)

        def sent() -> None:  # Lisul pressed the held form's Submit: its Resume goes on no more, so the window says so
            adapters.board.resumed(n)  # a Resume pressed before it waits no more
            adapters.board.update(n, resume={"ok": False, "why": SENT})
            batch.note(url, status=batch.SENT)  # his until the job system confirms it

        def ruled_out() -> bool:  # it may be filled anyway: its tile offers the button
            if done.outcome not in (OUTCOMES[Status.NOT_ELIGIBLE], OUTCOMES[Status.CLOSED]):
                return False
            adapters.board.update(n, resume={"ok": True, "label": ANYWAY, "why": ANYWAY_WHY})
            return True

        def pressed_anyway() -> bool:
            """Lisul pressed Fill it anyway, with no page held: wait for it while the run is open. No page waits on
            him meanwhile, so its place among the open forms goes to the next job; the fill takes one again."""
            leave_room()
            with waiting_only():
                while not release.is_set():
                    if adapters.board.resumed(n):
                        return True
                    time.sleep(0.5)
            return False

        def answers() -> list[tuple[str, object]]:
            """Lisul's answers from the window, after each answer the fill left behind (KAN-687), once."""
            behind, done.left_behind = list(done.left_behind), ()
            return behind + [(q, a) for q, a in adapters.board.answered(n) if q in done.missing]
        fill = lambda page, q, a: _fill_answer(page, q, a, adapters, profile, n, done, out, site.form_origin)
        # Each answer Claude wrote has its "Add context and regenerate", on the page and in the window (KAN-599).
        redo = _Redo(lambda: done, adapters, profile, n, site, out)
        # Ask Claude: Lisul's own words, from the tile or `apply ask`, and Claude fixes the held form (KAN-638).
        watching = {}  # the held page's Watch (apply.on_page), anew for each page held
        # What the held form shows on each press of a button on it, for what it sent (apply.sent_capture, W11).
        captured = sent_capture.Capture()
        handed = {}  # what the held form showed as Apply handed it over, by field name: a change since is the student's
        handed_document = [None]  # which document of the page that was: a blank in another one is no clear of theirs

        def document_of(page) -> float | None:
            """The page's document, by the time it began: a reload, or any new document, begins anew. None when it
            can't be read."""
            try:
                return page.evaluate("() => performance.timeOrigin")
            except Exception:
                return None

        def as_handed() -> None:
            """Read the form as Apply hands it to the student, before they can touch it."""
            handed.clear()
            handed_document[0] = None
            if (page := site.page) is not None:
                captured.watch(page, list(done.questions))
                handed.update(captured.read(page))
                handed_document[0] = document_of(page)

        def remember_typed() -> None:
            """At Fill again and at Resume: what the student typed on the held form goes in its memory, for each
            later fill to type as theirs (worker.FormMemory, KAN-774). The form as each press of theirs showed it,
            and as it is."""
            if done is None or (page := site.page) is None:
                return
            readback = done.saved.filled.readback if done.saved else {}
            document = document_of(page)
            memory.typed(list(done.questions), captured.values | captured.read(page), handed, readback,
                         same_document=document is not None and document == handed_document[0])
        # What Claude changed on the page is never Lisul's answer (KAN-693): the Watch starts again from it.
        asker = _Ask(lambda: done, adapters, profile, n, out, acted=watching.clear)

        def tend(page) -> None:
            """Needs you on the held page: each Go to question pressed, and each answer Lisul typed there. The listener
            that keeps what the form shows on each press goes into each new document of it too."""
            captured.watch(page, list(done.questions))
            watch = watching.get(id(page))
            if watch is None:
                watching.clear()
                watch = watching[id(page)] = on_page.Watch(done.posting.job_system, done.posting.url)
            for asked, reply in adapters.board.wanted(n):
                q = _field_of(done, asked)
                with site.acting():  # its focus() and scroll: both guards on (KAN-855's second review)
                    said = on_page.go_to(page, q) if q else f"'{one_line(asked)}' waits on you no more"
                reply(said)
            fields = {}  # each field waiting on Lisul, with the questions it answers (an essay's, each of its asks)
            for asked in done.missing:
                if q := _field_of(done, asked):
                    fields.setdefault(q.name, (q, []))[1].append(asked)
            for q, value in watch.tick(page, [q for q, _ in fields.values()]):
                _answered_on_page(page, q, fields[q.name][1], value, adapters, n, done, out)

        def session_lost(why: str) -> None:
            """The job site ended the held form's session (apply.keepalive, KAN-776): Lisul hears it at once, on the
            tile and by phone push, and the form is held no more (Ask Claude stops). Fill again stays his."""
            asker.close()
            adapters.board.update(n, status="handoff", why=why, askable=False, refill=True,
                                  session=f"Session ended at {adapters.clock.now():%H:%M}")
            if profile.policy("phone_push") is True and adapters.phone is not None:
                try:
                    adapters.phone.notify(keepalive.PUSH_TITLE, why)
                except Exception as failed:
                    print(f"Couldn't push the ended session to your phone ({failed}); the Apply window shows it.",
                          file=sys.stderr)
            try:
                batch.note(url, status=keepalive.ENDED_STATUS)
            except OSError:
                pass  # the data folder unwritable: the tile and the push said it
            out(" | ".join([done.posting.company or done.title or url, done.posting.title or done.title, why]))

        def overridden() -> bool:
            """Whether the student sent this form anyway with its Approve and submit (Send anyway, `--override`): its
            legal holds are dismissed, and the reason is kept for its Record."""
            reason = getattr(adapters.board, "override_given", lambda k: "")(n)
            if reason:
                done.dismiss_holds()
                done.overridden = reason
                out(f"{done.posting.company or done.title or url}: sent anyway past the Pre-submit review: {reason}")
            return bool(reason)

        def holds() -> dict:
            """What holds Submit on the held page (Rehearsed.holding), with its note, and the keeper of its
            session (apply.keepalive), for hold()."""
            # A Board of an older shape (a test's, a run's) has no Fill again from outside the page: never asked.
            keep = keepalive.Keeper(done.posting.company or done.title, session_lost,
                                    lambda line: adapters.board.update(n, session=line), now=adapters.clock.now)
            # Its page is held: Fill again from the window (`POST /fill-again`) fills it anew, in a Student run too,
            # which has no Ask Claude (KAN-873). Held no more once hold() returns (unheld).
            adapters.board.update(n, again=True)
            auto = _Auto(done, adapters, profile, n, submitted_to or adapters.tracker)
            return {"fill_again": lambda: getattr(adapters.board, "fill_again_asked", lambda k: False)(n),
                    "let_go": let_go, "sending": sending,
                    "held": lambda: done.holding(), "dismiss": lambda: done.dismiss_holds(),
                    "note": lambda: (done.warning(), done.wrong()), "keep": keep,
                    "approve": lambda: auto.due(getattr(adapters.board, "submit_asked", lambda k: False)(n)),
                    "approved": approved, "changed": auto.stop, "unsent": unsent,
                    "heal": lambda page, found: _heal(page, found, done, profile, adapters.answer_bank),
                    "override": overridden,
                    "code_given": lambda: getattr(adapters.board, "code_given", lambda k: "")(n),
                    "code_said": lambda why: adapters.board.update(n, coding=False, code_said=why)}

        def let_go() -> bool:
            """Not applying to this one: its slot is given back at once, before its hold unwinds and its tab closes,
            so the next job opens even while this page is slow to let go (KAN-839)."""
            if not getattr(adapters.board, "let_go_asked", lambda k: False)(n):
                return False
            let_go_of.add(n)
            if may_be_in:  # never forgotten as unsent: filled again, it could go in twice (already_applied)
                batch.note(url, status=batch.SENT, let_go=True)
            else:
                batch.done(url)  # not applying: no restart brings it back
            if build.STUDENT:  # and nothing of it stays on the Mac (W11)
                from apply import (
                    local_data,  # here: local_data imports the worker, which imports this module's peers
                )
                local_data.forget(done.posting.company, done.posting.id)
            # Last, so nothing runs between it and the hold's unwinding: work after it let the next job open its form
            # while this one's was still open, two forms under a cap of one (test_open_slots).
            leave_room()
            return True

        def approved(why: str, handoff: bool) -> None:
            """Approve and submit didn't send it: refused (the card says why), or pressed and never confirmed."""
            if not handoff:
                adapters.board.update(n, submitting=False, submit_said=why)
                return
            adapters.board.update(n, status="handoff", why=why, submitting=False, submit_said="", resume=None)
            batch.note(url, status=batch.SENT)  # it may have gone in: never brought back to be sent again
            # Pressed, and Apply presses it no more: like a sent form, it waits on no Worker, so the next job may open.
            # Five such held their slots, and the run stalled with jobs queued (live, 2026-11-26).
            leave_room()
            out(" | ".join([done.posting.company or done.title or url, done.posting.title or done.title, why]))

        def unsent(why: str) -> None:
            """The job site refused Approve and submit's press in the page, and Apply couldn't fix what it named:
            nothing went in, so it is the student's to fix and send, never marked sent. It waits on no Worker."""
            adapters.board.update(n, status="handoff", why=why, submitting=False, submit_said="", resume=None)
            leave_room()
            out(" | ".join([done.posting.company or done.title or url, done.posting.title or done.title, why]))

        def unheld() -> None:
            adapters.board.update(n, again=False)

        def paused(stopped: Rehearsed, blocked: Callable[[object], str]) -> bool | str:
            """The fill stopped mid-form for Lisul: hold its page, his to fix, until he presses Resume
            (True: Apply goes on with it), Fill again, or the page closes. Paused at a sign-in, it goes on
            by itself once he has signed in on the page (SIGNED_IN), unless a captcha showed."""
            nonlocal done
            done = stopped
            start.leave(n)
            if done.outcome != SIGN_IN:  # stopped for him, past any sign-in: a reopened Worker's next link may go in
                settles(n).set()
            if first:
                out(done.line())
            else:
                first.append(True)
                finished.put(done)

            # Paused at a sign-in: once the page shows the form past it, by the Filler's own signed-in check (the one
            # Fill again's sign-in uses), Apply goes on by itself (KAN-670). Never while a captcha shows, nor after.
            signed_in, at_sign_in, captcha_seen = getattr(blocked, "signed_in", None), [False], [False]

            def signed_in_now(page) -> bool:
                if signed_in is None or captcha_seen[0]:
                    return False
                if captcha.pending(page):
                    captcha_seen[0] = True
                    adapters.board.update(n, status=done.outcome, resume={"ok": True, "why": CAPTCHA_SHOWED})
                    out(f"{_name(done)} | {CAPTCHA_SHOWED}")
                    return False
                try:
                    now = bool(signed_in(page))
                except Exception:
                    return False  # the page navigating: look again on the next turn
                if not now:
                    at_sign_in[0] = True
                return now and at_sign_in[0] and not blocked(page)

            def wants(page) -> bool:  # Lisul pressed Resume, and the page lets it go on; or he signed in
                if signed_in_now(page):
                    went[0] = SIGNED_IN
                    return True
                if not adapters.board.resumed(n):
                    return False
                if why := blocked(page):
                    adapters.board.update(n, status=done.outcome, resume={"ok": True, "why": why})
                    out(f"{_name(done)} | can't resume yet: {why}")
                    return False
                return True
            went = [True]
            gate.release()  # a paused form holds no Worker's turn while it waits on him
            as_handed()
            try:
                how = site.hold(release, done.posting.job_system, submitted, done.warning(), done.wrong(),
                                answers, fill, resume=wants, sent=sent, challenged=challenged, refused=turned_down, redo=redo, tend=tend,
                                before_press=captured.read_now,
                                ask=asker, signing_in=done.outcome == SIGN_IN, idle=waiting_only, **holds())
            finally:
                asker.close()
                unheld()
                gate.acquire()
            if how == RESUME:
                remember_typed()  # what they typed on the paused page: theirs on a later Fill again too
                site.rearm()
                return went[0]
            if not how:
                adapters.board.update(n, status=done.outcome, resume={"ok": False, "why": ENDED if release.is_set()
                                                                     else TAB_CLOSED})
                settles(n).set()  # its tab closed: a reopened Worker's next link waits on it no more
            after.append(how)
            return False

        draft = reopening.drafts.get(url, {}) if reopening else None  # what a reopened form held (KAN-720)
        reopened = REOPENED.format(reopening.since.get(url) or "before") if reopening else ""
        # One form at a time per site whose sign-in signs out its other tabs (Oracle's, sign_in_alone): its turn is
        # taken before its place among the open forms, and given back with it.
        turn = _Slot(site_turn(n, url))
        turn.take(lambda: not stopped.is_set() and n not in dropped)
        slot.take(lambda: turn.held and not stopped.is_set() and n not in dropped)  # a turn at a slot, given up on Stop

        def leave_room() -> None:  # sent, its page closed, or it never opened: the next job may open its form (once)
            slot.give()
            turn.give()

        def let_chrome_go() -> None:
            """Its form is done with: its page closed (site.close), its Worker's Chrome stops too once no other form
            holds it (PlainSite.release). Else each ended form left a Chrome on a blank tab till the run ended."""
            if free := getattr(adapters.site, "release", None):
                try:
                    free(site.worker)
                except Exception as error:  # never in the way of the link's end: the run's close stops it after
                    print(f"Couldn't close Browser {site.worker + 1}: {type(error).__name__}: {error}", file=sys.stderr)

        gate.acquire()
        # Holding its Worker's turn: no form opens while the usage is limited. It ends once this job won't run.
        _after_the_limit(adapters, lambda: stopped.is_set() or n in dropped)
        if not slot.held or not started(n):  # removed while it waited for its turn, or the run ended
            with writing:
                if not waiting:  # the last job the limit held up: nothing is paused now
                    adapters.board.run(paused_until=None)
            gate.release()
            leave_room()
            start.leave(n)
            settles(n).set()
            return

        def to(worker: int) -> None:  # the link fills in Worker `worker` from now on, its tile showing it
            site.move(worker)
            with writing:
                used.add(worker)
            if aim_tile := getattr(adapters.board, "aim_tile", None):
                aim_tile(n, worker)
        if site.worker in retired and (other := instead_of(site.worker)) is not None:
            to(other)  # sent to a Worker retired while it waited: another takes it
        with writing:
            used.add(site.worker)  # its turn taken: this run fills in this Worker
        fill_form = lambda gone_raises, history: _rehearse(
            url, site, adapters, profile, calibration.hold, accounts, n, held, "getting ready" if together else "",
            pause=paused, force=force, draft=draft, reopened=history, gone_raises=gone_raises, memory=memory,
            on_tile=lambda: on_its_tile(n))
        try:
            try:
                try:
                    done = fill_form(True, reopened)
                except WorkerGone as gone:  # its Chrome went mid-fill: once more, in it started again or another
                    site.close()
                    if (again := revive(gone_from := site.worker)) is None:
                        done = Rehearsed(Posting("", "", "", url), FAILED, f"WorkerGone: {gone}; {NO_WORKER_LEFT}")
                    else:
                        if again != gone_from:
                            to(again)
                        done = fill_form(False, GONE_AGAIN.format(gone_from + 1) if again == gone_from
                                         else GONE_MOVED.format(gone_from + 1, again + 1))
            finally:
                gate.release()  # its Worker's turn, taken above
        except SetupError as error:  # before the form opened (no Fill engine, say): one line, no traceback
            done = Rehearsed(Posting("", "", "", url), FAILED, f"setup: {error}")
        finally:
            start.leave(n)
            if done is None or done.outcome != SIGN_IN or site.empty():  # never while it still waits at a sign-in
                settles(n).set()
            done = done or Rehearsed(Posting("", "", "", url), FAILED, "the rehearsal stopped")
            if not first:
                first.append(True)
                finished.put(done)
            elif not after:  # resumed, and now ended
                out(done.line())

            def told(status: str, why: str) -> None:  # the emailed code after Lisul's Submit: in, or his to type
                adapters.board.update(n, status=status, why=why)
                out(" | ".join([done.posting.company or done.title or url, done.posting.title or done.title, why]))

            try:
                anyway = ""  # why it was ruled out, once Lisul pressed Fill it anyway: each Fill again after keeps it

                def hold() -> str:
                    offered = not anyway and ruled_out()
                    as_handed()
                    how = site.hold(release, done.posting.job_system, submitted, done.warning(),
                                    done.wrong(), answers, fill,
                                    _email_code(adapters, done.posting.job_system, told),
                                    resume=(lambda page: adapters.board.resumed(n)) if offered else None,
                                    challenged=challenged, refused=turned_down, redo=redo, tend=tend,
                                    before_press=captured.read_now,
                                    ask=asker, signing_in=done.outcome == SIGN_IN, idle=waiting_only, **holds())
                    asker.close()
                    unheld()
                    if offered and (how == RESUME or not how and site.empty() and pressed_anyway()):
                        return RESUME
                    return how

                # Already applied: no page to hold, but its tile stays in the window until the rehearsal ends. A page
                # opened to find its form (embedded.form_behind) closes now, and its Chrome with it.
                if done.outcome == ALREADY:
                    leave_room()
                    site.close()
                    let_chrome_go()
                if after:
                    how = after.pop()
                elif done.outcome == ALREADY:
                    with waiting_only():
                        how = _until(release)
                else:
                    how = hold()
                while True:
                    if how == RESUME:  # Fill it anyway, on a rehearsal that ruled him out
                        anyway, how = done.why or done.outcome, AGAIN
                        adapters.board.update(n, resume=None)
                    if how != AGAIN:  # Fill again, or Fill it anyway
                        break
                    adapters.board.resumed(n)  # a Resume pressed for the fill before: the new fill never takes it
                    getattr(adapters.board, "ask_again", lambda k: None)(n)
                    remember_typed()
                    captured.clear()  # the new fill's form: what the last one showed is not what this one sends
                    adapters.board.update(n, resume=None)  # nor its offer: each pause offers its own
                    # Its place went while nothing of it waited on him (Fill it anyway with no page, an unconfirmed
                    # Submit): the new fill opens a form, so it waits for one again, and never past the cap.
                    if not (turn.take(lambda: not release.is_set()) and slot.take(lambda: not release.is_set())):
                        break
                    with gate:
                        done = _rehearse(url, site, adapters, profile, calibration.hold, accounts, n, pause=paused,
                                         anyway=anyway, force=force, draft=draft, memory=memory)
                    if not after:
                        out(done.line())
                    how = after.pop() if after else hold()
            finally:
                site.close()
                leave_room()
                let_chrome_go()

    on = reopening.workers if reopening else [None] * len(urls)  # each link's Worker: its own, unless reopened
    threads = [threading.Thread(target=one, args=(n, url, on[n]), daemon=True) for n, url in enumerate(urls)]

    def into(url: str, worker: int, running: bool = True) -> dict:
        """A link sent in while the rehearsal runs: Worker `worker`'s running browser fills it in a tab of its
        own, so its sign-in holds, with a tile of its own. Refused when that Worker's browser isn't running,
        unless not `running`: a reopened Worker's next link, whose profile holds its sign-in all the same."""
        if release.is_set() or closed_to_new.is_set():
            raise Refused("This rehearsal is ending.", 409)
        # A plain Worker of this run whose Chrome stopped once its forms were done (PlainSite.release) takes it all
        # the same: its Chrome starts again on its profile, its sign-ins kept.
        stopped_plain = worker in used and getattr(adapters.site, "plain", lambda k: False)(worker)
        # Never to a Worker known dead: one retired, or one of this run's whose Chrome went (not one stopped once its
        # forms were done). Another running one takes it.
        with writing:
            dead = worker in retired or running and worker in used and not up(worker) and not stopped_plain
        if dead and (other := instead_of(worker)) is not None and (up(other) or not running):
            out(f"Browser {worker + 1} isn't running: {url} goes to Browser {other + 1}")
            worker = other
        if running and not up(worker) and not stopped_plain:
            raise Refused(f"Browser {worker + 1} isn't a running plain Worker: start one with `apply rehearse` "
                          "(worker_mode: plain), then send links into it.", 409)
        with writing:
            if (same := posted.get(workit.job_key(url))) is not None and same in let_go_of:
                raise Refused("You stopped this one: this run takes it no more.", 409)
            if same is not None and same not in dropped:
                out(f"{url} | already in this run: it is the same posting, so it isn't taken twice")
                return {"tile": same, "worker": worker, "already": True}
            n = adapters.board.add_tile(worker)
            posted[workit.job_key(url)] = n
            waiting[n] = url
            told()
            thread = threading.Thread(target=one, args=(n, url, worker), daemon=True)
            threads.append(thread)
        thread.start()
        out(f"Took {url} into Browser {worker + 1}, beside its open forms: it signs in no more than they did.")
        return {"tile": n, "worker": worker}
    if taking := getattr(adapters.board, "taking", None):
        taking(into)

    def feed(worker: int, links: list[str], first: int) -> None:
        """A reopened Worker's later links, in turn (KAN-720): each goes in once the form before it there has
        stopped past any sign-in, so it finds the sign-in done. Turns, never a timed wait."""
        before = first
        for url in links:
            while not settles(before).wait(0.5):
                if release.is_set():
                    return
            try:
                before = into(url, worker, running=False)["tile"]
            except Refused as refused:
                out(f"{url} | not reopened: {refused}")
                return
    feeders = [threading.Thread(target=feed, args=(worker, links, on.index(worker)), daemon=True)
               for worker, links in (reopening.later.items() if reopening else ()) if links and worker in on]
    for thread in list(threads) + feeders:
        thread.start()
    ended: list[Rehearsed] = []
    # The waits sleep rather than block on a lock: Ctrl-C landing inside
    # Thread.join() leaves that thread looking finished to a later join.
    try:
        while not stopped.is_set() and len(ended) + len(dropped & set(range(len(urls)))) < len(urls):
            try:
                ended.append(finished.get_nowait())
            except queue.Empty:
                time.sleep(0.2)
                continue
            out(ended[-1].line())
        ran_on_done = not stopped.is_set()
        if ran_on_done:
            on_done()
            if keep_open and all(done.outcome == ALREADY for done in ended):
                out("Apply opened no form: you already applied to each link. The Apply window shows it; "
                    "press Ctrl-C to end.")
            elif keep_open and any(thread.is_alive() for thread in threads):
                out("Apply submitted nothing. Each browser stays open on the page it reached, yours now: check it and "
                    "press Submit yourself to send it (it goes in the Tracker), or Fill again to redo it; "
                    "close the windows, or press Ctrl-C, to end.")
        only_already = all(done.outcome == ALREADY for done in ended)  # nothing to see but the window: it stays

        def going() -> bool:
            alive = [thread for thread in list(threads) + feeders if thread.is_alive()]
            with writing:
                return bool(alive) and (only_already or any(thread not in idle for thread in alive))
        while not stopped.is_set() and going():
            while not finished.empty():  # a link sent in since (--into): its summary line as it ends
                out(finished.get_nowait().line())
            time.sleep(0.5)
        if not stopped.is_set():  # every form was sent or closed: the idle tiles' waits end with the run
            release.set()
            ending = time.monotonic() + STOP_WAIT
            for thread in list(threads):
                thread.join(max(0.0, ending - time.monotonic()))
        if stopped.is_set():
            ending = time.monotonic() + STOP_WAIT
            for thread in list(threads) + feeders:
                thread.join(max(0.0, ending - time.monotonic()))
            if not ran_on_done:  # Stopped before every link ended: what the ended ones left (a Repair) still runs
                on_done()
            out(STOPPED_APPLYING)
    except KeyboardInterrupt:
        release.set()
        for thread in list(threads):
            thread.join(30)
        out("Closed the browsers.")
    return ended


def _after_the_limit(adapters: Adapters, ended: Callable[[], bool] = lambda: False) -> None:
    """Wait while a developer's own usage limit holds (Claude's, on their plan), the window saying until when.
    WorkIt's Usage cap is no wait (`capped`, 2026-11-30): the Fill engine fills a form with no AI, so it goes on
    without it (worker, `no_ai`).

    It never raises. A reading that fails (a Developer checkout's `claude -p` logged out, or its probe refused) is
    no limit: the form's own calls say what is wrong, inside the link's try. Raised here, before that try, the
    link's thread ended holding its Worker's turn, and the run waited on its summary until Ctrl-C. Then the Answer
    bank follows WorkIt's version, from the same reading (AnswerBank.follow, W11).

    `ended()`, the job won't run (the student removed it, or stopped the run), ends the wait at once, with no reading
    for the jobs behind it. It slept to the reset, deaf to both: a run stopped or emptied at the cap went on for
    hours, holding its Worker's turn, and took in no other job (live, 2026-11-29)."""
    paused, version = False, None
    while not ended():
        try:
            reading = adapters.usage.reading()
        except (SetupError, AIModelError):
            break
        version = reading.bank_version
        if not reading.limited or reading.capped:
            break
        until = reading.resets_at or adapters.clock.now() + UNKNOWN_RESET_WAIT
        adapters.board.run(paused_until=until.isoformat(timespec="minutes"))
        adapters.clock.sleep_until(until, ended)
        paused = True
    if ended():
        return  # another job may still wait for the reset, so the window goes on saying it is paused
    if paused:
        adapters.board.run(paused_until=None)
    adapters.answer_bank.follow(version)  # the link's form plans with WorkIt's bank as it is now (W11)


def _until(release: threading.Event) -> str:
    """Wait, as a held page does, until `release` is set (Ctrl-C): "", as hold() ends."""
    while not release.is_set():
        time.sleep(0.5)
    return ""


# An Oracle Recruiting site: a sign-in there signs out the site's other tabs, so a form filled meanwhile is refused at
# Submit ("You already created your profile in another browser tab", Honeywell's two tiles, live 2026-11-27).
ORACLE_SITE = re.compile(r"https?://([^/]+\.oraclecloud\.com)/hcmUI/CandidateExperience/[^/]+/sites/([^/?#]+)", re.IGNORECASE)


def sign_in_alone(url: str) -> str:
    """The site of `url` whose forms must open one at a time ("<host>/<site>"), or "" for one whose don't."""
    found = ORACLE_SITE.match(url)
    return f"{found[1].lower()}/{found[2]}" if found else ""


class _Slot:
    """One link's place among a rehearsal's open forms (its `room`): taken before its form opens, given back once
    nothing of it waits on the student. Each take is given back once, never twice, however many paths give it."""

    def __init__(self, room: threading.Semaphore):
        self._room, self._held, self._lock = room, False, threading.Lock()

    @property
    def held(self) -> bool:
        return self._held

    def take(self, wanted: Callable[[], bool]) -> bool:
        """Wait for a place while `wanted()` says so. Whether it holds one now."""
        while not self._held and wanted():
            if self._room.acquire(timeout=0.5):
                with self._lock:
                    self._held = True
        return self._held

    def give(self) -> None:
        with self._lock:
            held, self._held = self._held, False
        if held:
            self._room.release()


class _Together:
    """Holds each of `count` links at its first fill until every one has
    arrived there or ended and then `start` (the Start button) returns, so
    their forms fill at once. With no links it holds none. A link waits at
    most `timeout` seconds for the others, and for Start as long as it takes."""

    def __init__(self, count: int, start: Callable[[float], None], timeout: float = 900):
        self._holds = count > 0
        self._left = set(range(count))
        self._changed = threading.Condition()
        self._start, self._asked, self._go = start, False, threading.Event()
        self._timeout = timeout

    def arrive(self, n: int) -> None:
        if not self._holds:
            return
        with self._changed:
            self._left.discard(n)
            self._changed.notify_all()
            self._changed.wait_for(lambda: not self._left, timeout=self._timeout)
            first, self._asked = not self._asked, True
        if first:  # one link asks for Start, for all, and waits for it however long Lisul takes
            try:
                self._start(None)
            finally:
                self._go.set()
        self._go.wait()

    def leave(self, n: int) -> None:
        with self._changed:
            self._left.discard(n)
            self._changed.notify_all()


def _name(rehearsed: Rehearsed) -> str:
    return rehearsed.posting.company or rehearsed.title or rehearsed.posting.url


def _rehearse(url: str, site: "_Kept", adapters: Adapters, profile: ApplicantProfile,
              calibration: Callable[[], str], accounts: "_Accounts", n: int,
              before_fill: Callable[[], None] = lambda: None, stage: str = "",
              pause: Callable[[Rehearsed, Callable[[object], str]], bool | str] = lambda stopped, blocked: False,
              anyway: str = "", force: bool = False, draft: dict | None = None, reopened: str = "",
              gone_raises: bool = False, memory: FormMemory | None = None,
              on_tile: Callable[[], None] = lambda: None) -> Rehearsed:
    """One fill of the link. A stop mid-form for Lisul goes to `pause` with its
    summary and why Resume can't go on (apply_to's `on_pause`): True, he
    pressed Resume, and the fill goes on on the same page. Each pause and
    Resume is kept in the summary's history, its tile and its Record.
    `anyway` is why an earlier fill ruled him out, when he pressed Fill it anyway:
    the form is filled all the same, and its note says why. `draft` is what a reopened form held (apply_to's),
    and `reopened` its first history line. With `gone_raises`, a Worker's Chrome gone mid-fill (WorkerGone) raises,
    for the caller to start it again and fill anew, instead of ending the fill failed. `memory` is what the AI wrote
    for the form on its earlier fills (worker.FormMemory): typed again, not written again. `on_tile` is told once the
    window's tile shows this job."""
    claude, board = adapters.claude, adapters.board
    if fill_engine.fresh():  # a merged engine fix since the last posting: planned with it, no restart (KAN-645)
        trace.event("engine reloaded")
    started, spent, used = time.monotonic(), claude.spent(), usage.snapshot()
    history: list[str] = [f"{adapters.clock.now().strftime('%H:%M')} {reopened}"] if reopened else []
    refusals = getattr(claude, "refused", list)
    noted = len(refusals())  # Opus refusals Sonnet answered before this fill (an earlier one's, in this thread)

    def note_refusals() -> None:
        """Each call of this fill Opus's safeguards refused, and Sonnet answered, goes in its history (and Record)."""
        nonlocal noted
        refused = refusals()
        if refused[noted:]:  # only the developer's Claude CLI refuses: the Student build never loads it
            from apply.claude_cli import REFUSED

            at = adapters.clock.now().strftime("%H:%M")
            history.extend(f"{at} {REFUSED.format(kind)}" for kind in refused[noted:])
        noted = len(refused)
    shown: list[Rehearsed] = []  # each pause's summary, already handed out: the fill's Record goes on them too
    vaulted: set[str] = set()  # the hosts this fill signed in to from the vault: each once (apply.vault_sign_in)
    posting, result = resolve(url, site, adapters.feed)
    posting = replace(posting, job_id=adapters.jobs.get(url, ""))
    # Before any page opens (form_behind opens one for an unknown job system): never fill a form sent already.
    applied = adapters.applied_before.of(posting, url)
    behind = greenhouse.board_behind(posting, site)
    fetched = None  # the page as a plain fetch reads it, before form_behind opens it: never fetched twice
    if behind == posting and result is None and (force or not applied):
        if posting.job_system == "other":
            fetched = description.from_link(posting, site)
        behind = embedded.form_behind(posting, site, fetched)  # a job system's form in the page
    if behind != posting:
        fetched = None  # the form's own job system's text is read instead
        form = resolve(behind.url, site, adapters.feed)[0]  # named by its job system now, where it names the job
        posting = replace(form, id=posting.id, company=form.company or posting.company, title=form.title or posting.title,
                          job_id=posting.job_id)
        applied = applied or adapters.applied_before.of(posting, url)
    if applied:
        trace.event("already applied", said=applied.said())
        if not force:
            batch.done(url)  # sent before: no form of it is open (KAN-719)
            board.update(n, company=posting.company, role=posting.title, job_system=posting.job_system,
                         posting_url=posting.url, link=url, application_id=posting.id, status=ALREADY, why=applied.said())
            on_tile()
            return Rehearsed(posting, ALREADY, applied.said() + "; Apply didn't open the form. "
                             "`apply rehearse --force` rehearses it anyway, with Submit blocked")
        site.applied = applied.day()
        history.append(f"{adapters.clock.now().strftime('%H:%M')} {applied.said()}: rehearsed anyway (--force); "
                       "Submit stays blocked until you dismiss the red note on the page")
    # `link`: the link the run was given, by which the window finds the queued job's logo (KAN-871).
    board.update(n, company=posting.company, role=posting.title, job_system=posting.job_system, posting_url=posting.url,
                 link=url, application_id=posting.id, status="filling", files=[], stage=stage)
    on_tile()
    _noted(url, site, adapters, posting, "filling")
    files: list[dict] = []

    def on_files(given: list[dict]) -> None:
        files[:] = given
        board.update(n, files=given)

    def here_only(missing: Iterable[str]) -> list[str]:
        """The questions whose answers no other form gets (answers_tab.saving_answers): their card never says one does."""
        return [q for q in missing if asking.only_here(posting.url, q) or on_page.bare(q)]

    def on_pause(stopped: Result, blocked: Callable[[object], str]) -> bool:
        at = adapters.clock.now().strftime("%H:%M")
        summary = _summary(named(posting, stopped), stopped, site, claude.spent() - spent, time.monotonic() - started)
        summary.usage = usage.since(used)
        summary.files = list(files)
        note_refusals()
        # At a sign-in, Apply first signs in from the vault, where it holds the page's exact host's login
        # (apply.vault_sign_in), before the tile shows a pause: past it, the fill goes on at once.
        went = _from_vault(summary, site, vaulted) if summary.outcome == SIGN_IN else False
        if not went:
            history.append(f"{at} Paused: {one_line(summary.why) or summary.outcome}")
            summary.history = tuple(history)
            shown.append(summary)
            # Its Record now, while the page is open to screenshot: a shutdown while the page is held never gets
            # to the save at the fill's end (HPE and Cohesity, 2026-11-03).
            _save_record(summary, stopped, stopped.filled or Filled((), {}, {}, site.screenshot(), html=site.html()),
                         adapters, shown)
            trace.event("pause", reason=stopped.reason)
            board.update(n, status=summary.outcome, line=summary.line(), why=one_line(summary.why),
                         filled=summary.filled, asked=summary.asked, missing=list(summary.missing), resume={"ok": True},
                         only_here=here_only(summary.missing),
                         history=list(history))
            _noted(url, site, adapters, summary.posting, summary.outcome, summary)
            if not (went := pause(summary, blocked)):
                return False
        history.append(f"{adapters.clock.now().strftime('%H:%M')} " + (
            "Went on by itself: Apply signed in from the vault" if went == VAULT
            else "Went on by itself: you signed in on the page" if went == SIGNED_IN
            else "Resumed: you pressed Resume; Apply went on from the page as you left it"))
        trace.event("resume", signed_in=went in (SIGNED_IN, VAULT))
        # Filling again: its caption anew, as a fill's start gives it (filling clears the tile).
        board.update(n, company=posting.company, role=posting.title, job_system=posting.job_system,
                     posting_url=posting.url, link=url, application_id=posting.id, status="filling", files=list(files),
                     stage="", history=list(history))
        _noted(url, site, adapters, posting, "filling")
        return True
    caption = lambda: {"company": posting.company, "role": posting.title, "job_system": posting.job_system,
                       "posting_url": posting.url, "link": url, "application_id": posting.id, "files": list(files),
                       "stage": "", "history": list(history)}
    waits = Waiter(board, n, adapters.phone, profile, caption)

    def on_resumed(doing: str) -> None:
        """Lisul pressed Resume while the form filled (apply.stuck): Apply went on from the page."""
        doing = doing[:1].lower() + doing[1:] if doing else "filling the form"
        history.append(f"{adapters.clock.now().strftime('%H:%M')} {stuck.RESUMED.format(doing)}")
        trace.event("resume", doing=doing)
        board.update(n, history=list(history), waiting=False)

    def on_captcha(why: str, page, company: str) -> bool:
        """A captcha stopped the fill: Lisul does it on the page, and the fill goes on by itself."""
        history.append(f"{adapters.clock.now().strftime('%H:%M')} Paused: do the captcha")
        trace.event("captcha", reason=why)
        board.update(n, history=list(history))
        if not waits(why, page, company):
            history.pop()  # its pause (KAN-551) says it again, with the why
            return False
        history.append(f"{adapters.clock.now().strftime('%H:%M')} Resumed: the captcha is done; "
                       "Apply went on from the page")
        trace.event("resume")
        board.update(n, history=list(history))
        return True
    if result is None:
        with trace.tracing(posting.id, posting.url), stuck.watching(board, n, on_resumed):
            try:
                profile = tailored.resume_for(posting, profile, adapters.tailored)
                waited = stuck.Waits(claude)  # a wait on Claude that Lisul's Resume can stop
                result = by_filler(
                    posting, site, profile, waited, lambda: accounts(posting),
                    lambda filler, page_site: apply_to(posting, filler, page_site, profile, waited, calibration,
                                                       rehearse=True, bank=adapters.answer_bank,
                                                       today=adapters.clock.now().date(),
                                                       on_files=on_files,
                                                       on_missing=lambda missing, choices, required, where: board.update(
                                                           n, missing=list(missing), choices=choices, required=required,
                                                           where=where),
                                                       before_fill=before_fill,
                                                       on_verify=lambda verification: board.update(
                                                           n, **verifying(verification)),
                                                       on_pause=on_pause, on_captcha=on_captcha,
                                                       anyway=bool(anyway), fetched=fetched, draft=draft,
                                                       memory=memory),
                    signed_in=adapters.signed_in,
                )
                stuck.check()  # stopped as it ended: never shown, or told, as a form to submit
            except stuck.LetGo:  # no Record and no Repair: hold() lets its page go before it lifts any guard
                board.update(n, status=STOPPED_ONE, why=YOU_STOPPED)
                # As a pause named it, when one did: its Record is kept under that company, and goes by it (local_data).
                return Rehearsed(shown[-1].posting if shown else posting, STOPPED_ONE, YOU_STOPPED)
            except SetupError as error:  # the Mac's setup, not Apply's code: its one line says how to fix it
                result = Result(Status.FAILED, f"setup: {error}")
            except BaseException as error:
                if gone_raises and isinstance(error, WorkerGone):
                    raise
                where = "".join(traceback.format_exception(error))
                result = Result(Status.FAILED, f"{type(error).__name__}: {error}", traceback=where)
                # The line says what failed; the log keeps where, for the fix.
                print(f"{posting.company or url}: {where}", file=sys.stderr, flush=True)
            finally:
                tailored.forget(profile)  # uploaded: Fill again reads it from WorkIt again (W11)
            trace.result(result)
    note_refusals()
    posting = named(posting, result)
    keep_repair_requests(adapters, posting, result)
    rehearsed = _summary(posting, result, site, claude.spent() - spent, time.monotonic() - started)
    rehearsed.usage = usage.since(used)
    if anyway:  # the page's note and the tile say why it was ruled out before
        rehearsed.problems = (FILLED_ANYWAY.format(one_line(anyway)), *rehearsed.problems)
    rehearsed.files = list(files)
    rehearsed.history = tuple(history)
    rehearsed.form = result.regenerable
    rehearsed.listed = tuple(result.listed)
    # Every outcome has its Record, one that stopped before any form was filled too: what the page showed.
    # A page gone by now (a shutdown closed it) shows nothing: what a pause saw stands instead.
    filled = result.filled
    if filled is None:
        paused = next((s.saved.filled for s in reversed(shown) if s.saved), None)
        shot = site.screenshot()
        filled = Filled((), {}, {}, shot, html=site.html()) if shot or paused is None else paused
    _save_record(rehearsed, result, filled, adapters, shown)
    board.update(n, status=rehearsed.outcome, line=rehearsed.line(), why=one_line(rehearsed.why), no_ai=rehearsed.no_ai,
                 only_here=here_only(rehearsed.missing),
                 filled=rehearsed.filled, asked=rehearsed.asked, missing=list(rehearsed.missing),
                 drafted=[f"{q} → {a}" for q, a in result.drafted], choices=result.choices, required=result.required,
                 where=result.where, history=list(history), blocked=bot_signals.BLOCKED in result.bot_signals,  # Open in my Chrome, on his press
                 planned=_planned(rehearsed.left_behind),
                 written=rehearsed.form.shown() if rehearsed.form else [],
                 # What the student page's held card lists: each answer filled.
                 answers=list(result.listed))
    _noted(url, site, adapters, posting, rehearsed.outcome, rehearsed)
    return rehearsed


def _noted(link: str, site: "_Kept", adapters: Adapters, posting: Posting, status: str,
           done: "Rehearsed | None" = None) -> None:
    """Keep the form of `link` on the open-forms list as it is now (apply.batch, KAN-719): where it is open (the
    profiles folder and Worker that hold its sign-in), its status and what is left. Never an answer."""
    worker = site.worker
    fields = {"application_id": posting.id, "posting_url": posting.url, "job_system": posting.job_system,
              "company": posting.company, "role": posting.title, "status": status, "worker": worker,
              "plain": bool(callable(plain := getattr(adapters.site, "plain", None)) and plain(worker))}
    if profiles := getattr(adapters.site, "profiles", None):
        fields["profiles"] = str(Path(profiles).expanduser().resolve())
    if done is not None:
        fields |= {"left": list(done.missing) + ([f"{len(done.problems)} problems to check"] if done.problems else []),
                   "record": done.record or None}
    try:
        batch.note(link, **fields)
    except OSError as error:  # the data folder unwritable: the form still fills, and the terminal says so once
        print(f"Couldn't keep {posting.company or link} on the open-forms list ({error}).", file=sys.stderr)


def _save_record(rehearsed: Rehearsed, result: Result, filled: Filled, adapters: Adapters,
                 shown: list[Rehearsed]) -> None:
    """Save the rehearsal's Record as `rehearsed` says it went, linked from it and from each pause's summary."""
    try:
        saved = Record(rehearsed.posting, result.status, _record_reason(rehearsed), filled, adapters.clock.now().date(),
                       result.essay, result.drafted, result.named_facts,
                       result.verification.as_json() if result.verification else None, rehearsed.history,
                       usage=rehearsed.usage or None, briefs=result.briefs)
        rehearsed.record, rehearsed.saved = adapters.records.save(saved), saved
        for summary in shown:
            summary.record, summary.saved = rehearsed.record, saved
    except Exception as error:
        rehearsed.why = "; ".join(filter(None, [rehearsed.why, f"Record not saved: {error}"]))


def _step_named(page) -> str:
    """The step a page shows, as its title names it ("Declaration - Bank of America"), else its link."""
    try:
        return page.title() or page.url
    except Exception:
        return ""  # a page that went away


def _email_code(adapters: Adapters, job_system: str,
                told: Callable[[str, str], None]) -> "EmailCode | code_box.TypeTheCode":
    """What types a code the job system emails after his Submit, from Gmail (apply.email_code). The Student build
    reads no mail (apply.build, D9): once the code field comes, it tells the student to type the code (KAN-855)."""
    if build.STUDENT:
        return code_box.TypeTheCode(told, TYPE_THE_CODE)
    from apply.email_code import EmailCode

    return EmailCode(adapters.mailbox, adapters.clock, job_system, told)


def _fill_answer(page, question: str, answer: "str | Path | None", adapters: Adapters, profile: ApplicantProfile, n: int,
                 done: Rehearsed, out: Callable[[str], None], own: str = "") -> None:
    """Lisul's answer in the window to a Missing fact the rehearsed form left
    blank, filled into that one field of its open page by Claude, as a Rescue
    fills one (under the drive guard: it can't send the form), and says how it went."""
    name = done.posting.company or done.title or done.posting.url
    if answer is None:  # an optional question he skipped: left blank, and no longer waiting on him
        done.missing = tuple(q for q in done.missing if q != question)
        out(f"{name} | left '{one_line(question)}' blank: you skipped it")
        adapters.board.update(n, status=done.outcome, filled=done.filled, missing=list(done.missing),
                              line=done.line(), why=one_line(done.why))
        getattr(adapters.board, "filled", lambda n, asked: None)(n, [question])
        try:
            renote(page, done.warning(), done.wrong(), done.holding())
        except Exception:
            pass  # the page closing: nothing to say on it
        return
    if isinstance(answer, Path):  # attached as Lisul named it, from its copy kept with the Application's other files
        day = done.saved.day if done.saved else adapters.clock.now().date()
        answer = keep_sent(sent_folder(done.posting.company, done.posting.id, day), answer)
    held = _step_named(page)
    try:
        if build.STUDENT:  # no Rescue (apply.build): the Fill engine puts it in, as it filled the form (KAN-855)
            filled = _engine_fill(page, done, question, answer, own)
            why = "the form doesn't show that field on this step, or it wouldn't take the answer"
        else:
            try:
                from apply.rescue import Rescue

                rescue = Rescue(adapters.claude, sms_opt_in=profile.policy("sms_opt_in") is True,
                                marketing_opt_in=profile.policy("marketing_opt_in") is True)
                blank = RuntimeError("left blank: the applicant answered it in the Apply window after the form was filled")
                # Not on the step showing: it may be on an earlier one, which a form in steps saved without it (KAN-686).
                filled = rescue.field(page, question, answer, blank) or rescue.field(page, question, answer, blank, elsewhere=held)
                why = "Claude couldn't find the field on this step or an earlier one, or it wouldn't take the answer"
            except AIModelError as e:
                if "The app doesn't" not in str(e):  # student.NO_MODEL
                    raise  # a real Claude error (quota, connection): surface it
                # A Developer checkout running the Student path (NoClaude): the Fill engine as a fallback (KAN-1009).
                filled = _engine_fill(page, done, question, answer, own)
                why = "the form doesn't show that field on this step, or it wouldn't take the answer"
    except Exception as error:
        filled, why = False, f"{type(error).__name__}: {error}"
    if held and (now := _step_named(page)) != held:  # Claude went back for it and didn't come all the way again
        out(f"{name} | the form now shows '{one_line(now)}', not the step it was held on ('{one_line(held)}'): go back to it")
    if filled:
        if isinstance(answer, Path):
            adapters.board.file_given(n)  # Claude's click on the form's Attach asked the window for a file too
            done.files = done.files + [{"label": one_line(question), "name": answer.name, "path": str(answer)}]
        _filled_in(page, question, [question], answer, adapters, n, done)
        out(f"{name} | filled '{one_line(question)}' with your answer")
    else:
        fix = FIX_HERE.format("type it") if build.STUDENT else "type it on the page"
        out(f"{name} | couldn't fill '{one_line(question)}' in place ({one_line(why)}): {fix}, or press Fill again")
        getattr(adapters.board, "untaken", lambda n, asked: None)(n, question)  # it waits on the student again
        # Its status again, so the window's item for it (kept when the form ended) stays as it is.
        adapters.board.update(n, status=done.outcome, filled=done.filled, missing=list(done.missing), files=done.files,
                              line=done.line(), why=one_line(done.why))


def _engine_fill(page, done: Rehearsed, question: str, answer: "str | Path", own: str = "") -> bool:
    """The Student build's fill of one answer the student gave in the Apply window (KAN-855): the Fill engine puts
    it in as it filled the form, with no model, in the frame that shows the field. Only a frame of the form's own
    site (apply.upload_origin, KAN-795), for text as for a file: another site's frame, which a hostile page can
    hold, gets none of it, and a captcha's never gets Apply's code. Whether the field shows it now. False where the
    form has no such field on its step, or the engine doesn't know its job system (the student fills that one on
    the form, FIX_HERE). The hold runs it with both guards on (driving)."""
    q, site = _field_of(done, question), done.posting.job_system
    if q is None or site not in get_args(Site):
        return False
    if own and upload_origin.origin(page.url) != own:  # the tab left the form's site: its top frame is another's now
        return False
    for frame in page.frames:
        if frame is not page.main_frame and captcha.in_frame(frame.url) or not upload_origin.frame_may_upload(frame):
            continue
        try:
            shown = fill_engine.fill(frame, site, [q], {q.name: answer}).get(q.name)
        except Exception:
            continue  # not this frame's field
        # A place or school the fill picked from the form's own search shows worded its way ("Acton, MA, USA" for
        # "Acton, MA"): that is the answer too, judged as Greenhouse's Filler does (GreenhouseFiller.picked). Without
        # it, Apply said the form wouldn't take an answer that was on it.
        if fill_engine.shows(shown, answer) or (q.name in greenhouse.SEARCHED and isinstance(shown, str)
                                                and isinstance(answer, str) and greenhouse.names(shown, answer)):
            return True
    return False


def _heal(page, found: "list[refused_submit.FieldError]", done: Rehearsed, profile: ApplicantProfile,
          bank=None) -> bool:
    """Fill again each field the job site's refusal named (apply.refused_submit), with the Plan's answer as the
    engine plans it now, and the Fill engine's fill, with no model. Whether every one shows its answer: never when a
    message is about no question the form asked, the Plan leaves one to the student (a Missing fact, an attestation:
    "Yours to tick"), or one is a file."""
    questions = refused_submit.fixable(found, done.questions)
    if not questions or any(q.kind == "file" for q in questions):
        return False
    try:
        planned = fill_engine.plan(tuple(questions), done.posting, profile, bank)
    except Exception:
        return False
    if any(q.name not in planned.answers or q.name in planned.attestations for q in questions):
        return False
    return all(_engine_fill(page, done, q.label, planned.answers[q.name]) for q in questions)


def _planned(left_behind: tuple[tuple[str, object], ...]) -> dict[str, str]:
    """Each answer the form didn't take, by its question, as the window's Needs-you box starts with it (KAN-855):
    several picks joined by "; ", as the window joins them; a file is the window's file box, which starts empty."""
    return {label: "; ".join(map(str, a)) if isinstance(a, list) else str(a)
            for label, a in left_behind if not isinstance(a, Path)}


def _filled_in(page, field: str, asked: list[str], answer: "str | Path", adapters: Adapters, n: int,
               done: Rehearsed) -> None:
    """The field labelled `field` now holds Lisul's answer to `asked`: they wait on him no more. The Record
    keeps the answer, the window's item for the form (kept when it ended) shows the field filled, and the
    note on the form no longer names it left blank."""
    done.missing = tuple(q for q in done.missing if q not in asked)
    done.filled += 1
    _record_again(done, field, answer, adapters)
    done.listed = with_answer(done.listed, done.questions, field, answer, done.posting)
    adapters.board.update(n, status=done.outcome, filled=done.filled, missing=list(done.missing), files=done.files,
                          answers=list(done.listed), line=done.line(), why=one_line(done.why))
    # After the tile says so: told first, the window had a moment with the answer neither on its way nor on the form.
    getattr(adapters.board, "filled", lambda n, asked: None)(n, asked)
    try:
        renote(page, done.warning(), done.wrong(), done.holding())
    except Exception:
        pass  # the page closing: nothing to say on it


def _field_of(done: Rehearsed, asked: str) -> Question | None:
    """The field on the form where Lisul answers `asked`: a Missing fact's own, or for an Essay fact, its essay's."""
    if asked.startswith(ASK):
        where = done.where.get(asked)
        return next((q for q in done.questions if where and for_essay(q) == where), None)
    return next((q for q in done.questions if q.label.strip() == asked.strip()), None)


def _answered_on_page(page, q: Question, asked: list[str], value: str, adapters: Adapters, n: int,
                      done: Rehearsed, out: Callable[[str], None]) -> None:
    """Lisul typed his answer to `asked` into `q`'s field on the held page himself (apply.on_page.Watch):
    it is saved as his answer in Needs you is (the window's `typed`), and waits on him no more."""
    name = done.posting.company or done.title or done.posting.url
    try:
        said = adapters.board.typed(n, asked, value)
    except Exception as error:  # not saved: still his answer on this form
        said = f"not saved ({type(error).__name__}: {error})"
    _filled_in(page, q.label, asked, value, adapters, n, done)
    out(f"{name} | took your answer to '{one_line(asked[0])}' from the page" + (f": {one_line(said)}" if said else ""))


def _record_again(done: Rehearsed, question: str, answer: "str | Path", adapters: Adapters, **more) -> None:
    """Save the rehearsal's Record again with Lisul's answer to `question`, filled in on the form after it was
    saved, and any `more` of its fields."""
    if done.saved is None:
        return
    filled = done.saved.filled
    names = [q.name for q in filled.questions if q.label.strip() == question.strip()]
    shown = answer.name if isinstance(answer, Path) else answer
    filled = replace(filled, answers=filled.answers | dict.fromkeys(names, answer),
                     readback=filled.readback | dict.fromkeys(names, shown))
    saved = replace(done.saved, filled=filled, reason=_record_reason(done), **more)
    try:
        done.record, done.saved = adapters.records.save(saved), saved
    except Exception as error:
        done.why = "; ".join(filter(None, [done.why, f"Record not saved again: {error}"]))


class _Redo:
    """The "Add context and regenerate" of one rehearsed link's held page
    (apply.regenerate): which answers Claude wrote, the presses in the window,
    and writing one again into its field."""

    def __init__(self, done: Callable[[], "Rehearsed | None"], adapters: Adapters, profile: ApplicantProfile, n: int,
                 site: "_Kept", out: Callable[[str], None]):
        self._done, self._adapters, self._profile, self._n, self._site, self._out = done, adapters, profile, n, site, out

    def written(self) -> list[dict]:
        done = self._done()
        return done.form.shown() if done and done.form else []

    def asked(self) -> list[tuple[str, str]]:
        """The regenerates Lisul asked for in the window since the last look, (question name, context) each."""
        return getattr(self._adapters.board, "regenerations", lambda n: [])(self._n)

    def __call__(self, page, name: str, context: str) -> None:
        """Write the answer to `name` again with `context`, put it in its field and keep it in the Record."""
        done, adapters, n = self._done(), self._adapters, self._n
        written = done.form.get(name) if done and done.form else None
        if written is None:
            return
        label = one_line(written.question.label)
        company = _name(done)
        regenerate.working(page, name)
        written.state, written.why = "working", ""
        adapters.board.update(n, status=done.outcome, written=done.form.shown())
        try:
            redone = regenerate.regenerate(adapters.claude, done.form, name, context, self._profile, adapters.answer_bank,
                                           adapters.clock.now().date(), self._site)
        except Exception as error:  # Claude or the research failing: the old answer stays, and he is told
            redone = regenerate.Redone(written.question, why=f"{type(error).__name__}: {error}")
        at = adapters.clock.now().strftime("%H:%M")
        if redone.text:
            note = "New answer from your context" + (f". Check: {'; '.join(redone.checks)}" if redone.checks else "") \
                + ". Edit it if you like; nothing is sent."
            shows = regenerate.done(page, name, redone.text, note, True, written.question, done.posting.job_system,
                                    own=self._site.form_origin)
            written.state = ""
            if shows is None:
                written.why = "; ".join(filter(None, [written.why, "not on the page shown: paste it into its field"]))
            elif shows.strip() != redone.text.strip():
                written.why = "; ".join(filter(None, [written.why, "the field shows it otherwise: check it"]))
            regenerate.offer(page, done.form.shown(), None)  # a page loaded from it later knows the new text
            done.history = done.history + (f"{at} Regenerated '{label}' with your context",)
            kind = written.kind
            _record_again(done, written.question.label, redone.text, adapters, history=done.history,
                          essays=done.form.essay_cell() if kind == regenerate.ESSAY else done.saved.essays if done.saved else "",
                          drafted=tuple((q, redone.text if q == label else a) for q, a in done.saved.drafted)
                          if done.saved else ())
            self._out(f"{company} | regenerated '{label}' with your context")
        else:
            written.state, written.why = "failed", redone.why
            regenerate.done(page, name, "", f"Not regenerated: {redone.why}", False)
            self._out(f"{company} | couldn't regenerate '{label}': {one_line(redone.why)}")
        adapters.board.update(n, status=done.outcome, written=done.form.shown(), history=list(done.history),
                              line=done.line(), why=one_line(done.why))


class _Ask:
    """Ask Claude (apply.ask, KAN-638) on one rehearsed link's held page: the messages Lisul sends it, from the
    tile or `apply ask`, each acted on by Claude under the drive guard, read back, answered in its thread, and
    kept in the Record. A fact he stated is offered for his Answer bank; a fault of Apply's own is a Repair request."""

    def __init__(self, done: Callable[[], "Rehearsed | None"], adapters: Adapters, profile: ApplicantProfile, n: int,
                 out: Callable[[str], None], acted: Callable[[], None] = lambda: None):
        self._done, self._adapters, self._profile, self._n, self._out = done, adapters, profile, n, out
        self._acted = acted  # told once Claude has acted on the page: what it shows now is Claude's, not his
        self._guard: tuple[int, object] | None = None  # (the page's id, its drive guard): one guard a page
        self._open = False

    def open(self, page) -> None:
        """The page is held for Lisul: its tile takes messages. Not in the Student build, which has no Ask Claude
        (apply.build): its tile never takes one."""
        if build.STUDENT:
            return
        self._open = True
        try:
            shown = f"{page.title().strip() or 'the form'} ({urlsplit(page.url).path or '/'})"
        except Exception:
            shown = ""
        self._adapters.board.update(self._n, askable=True, page=shown)

    def close(self) -> None:
        if self._open:
            self._open = False
            self._adapters.board.update(self._n, askable=False)

    def asked(self) -> list[dict]:
        if build.STUDENT:  # no message ever reaches Claude there, even one the window kept
            return []
        return getattr(self._adapters.board, "asks", lambda n: [])(self._n)

    def _files(self, done: "Rehearsed") -> list[Path]:
        """Every file Apply prepared for this form, for Claude to attach to the slot his message names (KAN-683,
        KAN-789): the files the form was given, then each kept for its own Application under SENT (an earlier
        fill's cover letter too), then the profile's resume. A transcript only when this form was given one: never
        offered to a form that didn't ask, where a page's words or a misread message could attach his grades. One
        file a name, the first found: Claude's upload folder holds each by its name. Before, Ask had the resume
        alone, and couldn't put the form's cover letter back."""
        given = [Path(str(f["path"])) for f in done.files if f.get("path")]
        resume = self._profile.get("files.resume_pdf")
        profile = [Path(str(resume)).expanduser()] if resume else []
        by_name: dict[str, Path] = {}
        for path in [*given, *sent_files(done.posting.company, done.posting.id), *profile]:
            if path.is_file() and path.name not in by_name:
                by_name[path.name] = path
        return list(by_name.values())

    def __call__(self, page, item: dict) -> None:
        done, adapters, n = self._done(), self._adapters, self._n
        board = adapters.board
        replied = getattr(board, "replied", lambda *a, **k: None)
        if done is None:
            replied(n, item["id"], state="failed", reply="The form is gone.")
            return
        replied(n, item["id"], state="working")
        policy = self._profile.policy
        if self._guard is None or self._guard[0] != id(page):
            self._guard = (id(page), DriveGuard(page, sms_opt_in=policy("sms_opt_in") is True,
                                                marketing_opt_in=policy("marketing_opt_in") is True))
        message = str(item["message"])
        # Ask Claude is a Developer checkout's (apply.build): never on the Student path.
        from apply import ask

        try:
            reply = ask.ask(adapters.claude, page, message, item.get("thread") or [], self._form(done),
                            ask.sources(self._profile, adapters.answer_bank, self._profile.get("files.resume_pdf")),
                            ask.system_for(self._profile), guard=self._guard[1], files=self._files(done))
        except Exception as error:  # Claude or the page failing: nothing more was done, and he is told
            reply = ask.Reply(f"Claude couldn't work on the form: {type(error).__name__}: {one_line(str(error))[:300]}",
                              failed=True)
        finally:  # even a failed turn may have changed fields
            self._acted()
        replied(n, item["id"], **reply.as_json())
        for request in ask.repair_requests(done.posting, message, reply):
            adapters.repairs.add(request)
        done.history = done.history + ask.history_lines(message, reply, adapters.clock.now())
        done.asks = done.asks + ({"message": message, "via": item.get("via", ""), **reply.as_json()},)
        _record_asked(done, reply.changed, adapters)
        board.update(n, status=done.outcome, history=list(done.history))
        # Its reply quotes what it typed, so the line says it answered; the window shows the words.
        self._out(f"{_name(done)} | Ask Claude replied: {masked.sized(reply.reply, 'reply')}"
                  + (f", and couldn't do {len(reply.couldnt)} things" if reply.couldnt else ""))

    @staticmethod
    def _form(done: "Rehearsed") -> "ask.Form":
        from apply import ask

        filled = done.saved.filled if done.saved else None
        plan = [{"label": one_line(q.label), "kind": q.kind, "required": q.required, "options": list(q.options)[:40],
                 "planned": _plain(q, filled.answers.get(q.name)), "on_page": _plain(q, filled.readback.get(q.name))}
                for q in (filled.questions if filled else done.questions)] if (filled or done.questions) else []
        return ask.Form(done.posting, plan, done.missing, done.problems, done.history, done.record,
                        [f.get("name", "") for f in done.files])


def _plain(q: Question, answer) -> object:
    """An answer as Claude may see it: a file by its name, never a secret."""
    if answer is None:
        return None
    if SECRET.search(q.label) or SECRET.search(q.name):
        return "(secret)"
    return answer.name if isinstance(answer, Path) else answer


def _record_asked(done: Rehearsed, changed: list[dict], adapters: Adapters) -> None:
    """Save the Record again with the Ask Claude messages so far, and each field Claude changed that the form's
    questions name, as the page now shows it."""
    if done.saved is None:
        return
    filled = done.saved.filled
    shows = {q.name: c["shown"] for c in changed for q in filled.questions if q.label.strip() == str(c["field"]).strip()}
    saved = replace(done.saved, filled=replace(filled, readback=filled.readback | shows), history=done.history,
                    asks=done.asks)
    try:
        done.record, done.saved = adapters.records.save(saved), saved
    except Exception as error:
        done.why = "; ".join(filter(None, [done.why, f"Record not saved again: {error}"]))


def _submitted_reason(done: Rehearsed) -> str:
    """The Tracker's and the Record's reason for a form the student sent: with their Send anyway reason, if any."""
    return SUBMITTED_BY_LISUL + (SENT_ANYWAY.format(done.overridden) if done.overridden else "")


# What each form sent, by Application, from the student's Submit until its applied write takes it (W11): WorkIt keeps
# it (PUT .../sent), so no Record of it stays on the Mac. In memory only, as TOLD.
SENT_ANSWERS: dict[str, list[dict]] = {}
# A file box's value as the press reads it: Chrome gives every chosen file this path, with its name.
FAKEPATH = re.compile(r"C:\\fakepath\\(.+)")


def sent_answers(record: Record, shown: dict[str, str] | None = None) -> list[dict]:
    """What the form sent, for WorkIt: each question it asked and the answer its field showed at the press
    (`shown`, apply.sent_capture: the student's edits on the held form are in it), else what the fill read back or
    planned; an essay's whole text where the press read none, and a cover letter's when the form took it as a file;
    a file by its name alone, the one the box held at the press when the student swapped in their own; in the form's
    order. A secret's answer (a password, a PIN, an SSN) and an empty one never
    go. `ai` marks an essay or an answer AI drafted, as long as the form sent it as AI wrote it."""
    shown = shown or {}
    written = {one_line(e.question.label): e.text for e in from_cell(record.essays, headings(record.essays))
               if e.text} if record.essays else {}
    drafted = {one_line(question) for question, _ in record.drafted}
    sent = []
    for q in record.filled.questions:
        label = one_line(q.label)
        if not label or SECRET.search(q.label) or SECRET.search(q.name):
            continue
        planned = record.filled.answers.get(q.name)
        ai_text = written.get(label) or (planned if label in drafted else None)
        picked = FAKEPATH.match(shown.get(q.name) or "") if q.kind == "file" else None
        if picked and picked[1] != _file_name(planned):  # the student put a file of their own in its place
            answer, ai_text = picked[1], None
        elif q.kind == "file":  # a letter's words, else the file's name
            answer = written.get(label) or record.filled.readback.get(q.name) or planned
        elif q.kind in ("text", "textarea") and q.name in shown:  # a box read at the press: empty is what it sent
            answer = shown[q.name]
        else:
            answer = shown.get(q.name) or written.get(label) or record.filled.readback.get(q.name) or planned
        if isinstance(answer, (list, tuple)):
            answer = [str(a.name if isinstance(a, Path) else a).strip() for a in answer]
            answer = [a for a in answer if a]
        elif answer is not None:
            answer = str(answer.name if isinstance(answer, Path) else answer).strip()
        if answer:
            sent.append({"question": label[:2000], "answer": answer if isinstance(answer, list) else answer[:20000],
                         "ai": ai_text is not None and _same_text(answer, ai_text)})
    return sent[:300]


def _file_name(given) -> str:
    return Path(str(given)).name if given and not isinstance(given, (list, tuple)) else ""


def _same_text(sent, written) -> bool:
    """Whether the form sent what AI wrote: the same words, whatever the spaces (a text box may fold its lines)."""
    def fold(value) -> str:
        value = value.name if isinstance(value, Path) else value
        return " ".join(("; ".join(map(str, value)) if isinstance(value, (list, tuple)) else str(value)).split()).casefold()
    return fold(sent) == fold(written)


def _keep_submission(tracker: Tracker | None, rehearsed: Rehearsed, today) -> str:
    """Keep an Application Lisul submitted from a rehearsal in the Tracker as
    submitted, so no run applies to it again. Returns what to tell him."""
    if tracker is None:
        return "you submitted it; no Tracker to keep it in"
    posting = rehearsed.posting
    fields = {"status": Status.SUBMITTED, "date_applied": today, "reason": _submitted_reason(rehearsed),
              "record": rehearsed.record}
    try:
        if tracker.get(posting.id):
            tracker.update(posting.id, **fields)
        else:
            tracker.add(Row(application_id=posting.id, company=posting.company, role=posting.title or rehearsed.title,
                            posting_url=posting.url, job_system=posting.job_system, **fields))
    except Exception as error:  # the Sheet unreachable: say so, so Lisul adds the row himself
        return f"you submitted it, but it is not in the Tracker ({type(error).__name__}: {error}); add its row yourself"
    return "you submitted it; it is in the Tracker"


def _keep_confirmation(page, done: Rehearsed, adapters: Adapters) -> str:
    """Save the rehearsal's Record again as submitted by Lisul, with a
    screenshot of the confirmation (`after-submit.png`), before its window
    closes. Returns what to add to the note."""
    shown = ""
    if done.saved is not None and not build.STUDENT:  # WorkIt Auto Apply keeps no Record once a form is sent (W11)
        try:
            shot = page.screenshot(full_page=True)
        except Exception:
            shot = b""  # the window went first: the Record still says submitted
        saved = replace(done.saved, status=Status.SUBMITTED, reason=_submitted_reason(done),
                        filled=replace(done.saved.filled, after_submit=shot or done.saved.filled.after_submit))
        try:
            done.record, done.saved = adapters.records.save(saved), saved
            shown = "; its Record says submitted" + (f", with the confirmation, in {done.record}" if shot else "")
        except Exception as error:
            shown = f"; its Record was not saved again ({type(error).__name__}: {error})"
    return f"{shown}; its window closes in {CLOSE_AFTER_S:.0f} s"


def _record_reason(rehearsed: Rehearsed) -> str:
    """What the Record says of a rehearsal: not submitted, and how its Pre-submit check went."""
    if rehearsed.outcome != READY:
        return f"Rehearsal, not submitted: {rehearsed.outcome}: {rehearsed.why}"
    reason = "Rehearsal, not submitted. Pre-submit check: " + ("failed." if "Pre-submit" in rehearsed.why else "passed.")
    if rehearsed.missing:
        reason += f" Missing facts left blank: {'; '.join(rehearsed.missing)}."
    if rehearsed.why:
        reason += f" A run would hold it: {rehearsed.why}"
    return reason


def _summary(posting: Posting, result: Result, site: "_Kept", tokens: int, seconds: float) -> Rehearsed:
    outcome, why = OUTCOMES.get(result.status, FAILED), CLAUDE_FILL_COST.sub("", result.reason)
    if result.status == Status.HANDOFF and why.startswith(NEEDS_SIGN_IN):
        outcome, why = SIGN_IN, why.removeprefix(NEEDS_SIGN_IN)
    filled = result.filled
    answered = [q for q in filled.questions if filled.readback.get(q.name) not in (None, "", [])] if filled else []
    return Rehearsed(
        posting, outcome, why, job_title(site.title()),  # a sign-in wall's title names no role
        len(answered), len(filled.questions) if filled else 0,
        result.missing + tuple(label for label, _ in result.left_behind if label not in result.missing), tokens, seconds,
        problems=tuple(map(str, result.problems)), questions=tuple(filled.questions) if filled else (),
        where=dict(result.where),
        legal=tuple((f.field, f.why) for f in result.verification.holds_submit) if result.verification else (),
        left_behind=tuple(result.left_behind), no_ai=result.no_ai,
    )


class _Accounts:
    """Each rehearsed link's Accounts, as a run's: Lisul's Keychain and Gmail,
    a new Employer account listed in `listed_to` (the Tracker that keeps what
    Lisul submits: a live rehearsal's own is a throwaway, but the account is
    real), and a failed password sign-in never tried again by another link."""

    def __init__(self, adapters: Adapters, profile: ApplicantProfile, listed_to: Tracker):
        self._adapters = adapters
        self._listed_to = listed_to
        self._login = profile.get("identity.email")
        # What this Rehearsal knows of its sign-ins (accounts.SignIns), shared by every link: a failed sign-in the
        # secrets file would not keep (the file holds every other, so a reopened form never tries a failed password
        # again, which could lock the account, KAN-878's review), and the tries at each site.
        self._sign_ins = SignIns(lambda: listed_to.employer_accounts())  # read at a sign-in, never before
        self._writing = threading.Lock()

    def __call__(self, posting: Posting) -> Accounts:
        a = self._adapters
        return Accounts(a.keychain, a.mailbox, a.clock, self._login, posting.company, self._add, self._sign_ins,
                        rehearsal=True)

    def _add(self, account) -> None:
        with self._writing:
            self._listed_to.add_employer_account(account)


class _Calibration:
    """Whether a run would hold each rehearsed Application for the Calibration
    run, counting the Tracker's held and submitted rows and this rehearsal's."""

    def __init__(self, adapters: Adapters, profile: ApplicantProfile):
        self._size = profile.policy("calibration_run") or 0
        self._count = sum(row.status in (Status.HELD, Status.SUBMITTED) for row in adapters.tracker.rows())
        self._lock = threading.Lock()

    def hold(self) -> str:
        with self._lock:
            if self._count >= self._size:
                return ""
            self._count += 1
            return CALIBRATION.format(self._count, self._size)


def _eightfold(page) -> bool:
    """Whether the page is an Eightfold careers site's, by the engine's own reading of its link: Microsoft's, which
    Claude fill fills, too (KAN-771)."""
    try:
        return (fill_engine.job_of(page.url) or {}).get("site") == "eightfold"
    except Exception:
        return False


def _confirmed(page, job_system: str) -> bool:
    """Whether the page shows that the application went in. A page still
    loading, or gone, shows nothing yet. An Eightfold page is read by Eightfold's
    own check, whichever Filler filled it."""
    try:
        check = CONFIRMED.get(job_system) or (CONFIRMED["eightfold"] if _eightfold(page) else None)
        return check(page) if check else page.get_by_text(THANKS).first.is_visible()
    except Exception:
        return False


def _close_pop_ups(page) -> None:
    """The Student build closes the held page's pop-ups before Apply acts on it (KAN-855's second review). A pop-up
    the student opened from the lifted page takes no guard (KAN-796), Fix here doesn't show it, and a page script there
    sent the application while Apply typed on the held page. A CDP page knows its opener; a plain Worker's extension
    keeps its own rules on every tab it opens."""
    try:
        pages = list(page.context.pages)
    except Exception:
        return
    for other in pages:
        opener, hops = other, 0
        while opener is not None and opener is not page and hops < 20:
            try:
                opener = opener.opener() if callable(getattr(opener, "opener", None)) else None
            except Exception:
                opener = None
            hops += 1
        if other is not page and opener is page:
            try:
                other.close()
            except Exception:
                pass  # closing already


class _Auto:
    """Auto-submit's countdown for one held form (apply.auto_submit): set when the form is held, if it can go by
    itself; Cancel in the window (`POST /auto-cancel`) ends it, and so does the student's own approval. `due(asked)`
    is true when the student approved it (`asked`), or once, when the wait is over."""

    def __init__(self, done: Rehearsed, adapters: Adapters, profile: ApplicantProfile, n: int, tracker: Tracker):
        self._board, self._n, self._at = adapters.board, n, 0.0
        if build.STUDENT or not auto_submit.on(profile) or done.outcome != READY:
            return
        why = auto_submit.why_not(done, READY, profile, tracker, adapters.clock.now().date())
        if why:
            self._board.update(n, auto_said=f"Waiting for you: {why}.")
            return
        self._at = time.monotonic() + auto_submit.WAIT_S
        self._board.update(n, auto_at=time.time() + auto_submit.WAIT_S, auto_said="")
        notice = auto_submit.NOTICE.format(done.posting.company, auto_submit.WAIT_S // 60)
        for notifier in filter(None, [adapters.notifier, adapters.phone if profile.policy("phone_push") is True else None,
                                      auto_submit.desktop(adapters.notifier)]):
            try:
                notifier.notify(auto_submit.TITLE, notice)
            except Exception as failed:
                print(f"Couldn't send the Auto-submit notice ({failed}); the Apply window shows it.", file=sys.stderr)

    def stop(self) -> None:
        """Apply changed an answer on the held page: what it shows now wasn't checked, so it waits for the student."""
        if self._at:
            self._at = 0.0
            self._board.update(self._n, auto_at=None, auto_said=auto_submit.CHANGED_SAID)

    def due(self, asked: bool = False) -> bool:
        if asked:  # approved by hand: the countdown ends, and the press is theirs
            self._at = 0.0
            return True
        if not self._at:
            return False
        if getattr(self._board, "auto_cancel_asked", lambda k: False)(self._n):
            self._at = 0.0
            self._board.update(self._n, auto_at=None, auto_said=auto_submit.CANCELLED)
            return False
        if time.monotonic() < self._at:
            return False
        self._at = 0.0
        # The dashboard claims it under its lock, so a Cancel that lands now either stops it or is refused.
        if not getattr(self._board, "auto_go", lambda k: True)(self._n):
            self._board.update(self._n, auto_said=auto_submit.CANCELLED)
            return False
        self._board.update(self._n, auto_at=None)
        return True


def _from_vault(summary: "Rehearsed", site, tried: set[str]) -> str | bool:
    """A fill paused at a sign-in: the vault's login for the page's exact https host, read from the page's own URL,
    typed and pressed by plain code (apply.vault_sign_in). VAULT when the page went past its password; else False,
    and the pause is the student's as before. A refused password, or a Keychain that wouldn't give the login, is
    said in the pause's `why`: "Sign-in failed" once, never typed again."""
    page = site.held_page() if hasattr(site, "held_page") else None
    if page is None:
        return False
    try:
        done = vault_sign_in.sign_in(page, tried)
    except Exception as error:  # never in the way of the pause: the student signs in instead
        print(f"The vault's sign-in stopped: {type(error).__name__}", file=sys.stderr)
        return False
    if done.how == vault_sign_in.SIGNED_IN:
        return VAULT
    if done.how == vault_sign_in.FAILED:
        summary.why = done.why
    elif done.said:
        print(done.why, file=sys.stderr)
        summary.why = f"{summary.why.rstrip()} {done.why}".strip()
    return False


class _Kept:
    """The job site as one rehearsed link sees it: every page opens in that
    link's own Worker profile, under the submit guard, and the last one
    stays open after the Application ends, until close()."""

    def __init__(self, site: JobSite, worker: int, shown: Callable[[int | None], None] = lambda tab: None):
        """`shown(tab)` hears the tab of its plain Worker each page opens on (None: a CDP page): the tile shows it."""
        self._site = site
        self._worker = worker
        self._shown = shown
        self._stack: ExitStack | None = None
        self._page = None
        self._lifted = False  # the page was handed to Lisul: its guard is off
        self._bound = False  # the page has lift()'s bindings, which call this hold's hooks below
        self._offered = False  # the page has the regenerate binding (apply.regenerate)
        # The day Lisul already applied (`--force`, KAN-621): the held page keeps its guard, under a red note,
        # until he dismisses the note (`_dismissed`). "" when he had not applied.
        self.applied = ""
        self._dismissed = False
        self._warned = False  # the page has the note's binding
        # A dict, not methods: a binding that held this object would keep its browser from closing when it goes.
        self._hooks: dict[str, Callable] = {}
        self.form_origin = ""  # the held form's own site, from its hand-over (KAN-855's second review)
        self._acting: weakref.ref | None = None  # the hold's driving(), while it holds the page
        self._cdp_cleanup: Callable | None = None  # a reconnect's cleanup (KAN-1009)

    def fetch(self, url: str, body: bytes | None = None) -> bytes:
        return self._site.fetch(url, body)

    @property
    def worker(self) -> int:
        """The Worker whose profile this link's pages open in."""
        return self._worker

    @property
    def page(self):
        """The form's page now, or None before one opens or once it closed."""
        try:
            return None if self._page is None or self._page.is_closed() else self._page
        except Exception:
            return None

    def move(self, worker: int) -> None:
        """This link's pages open in Worker `worker` from now on (its own Worker's Chrome went): its page closes."""
        self.close()
        self._worker = worker

    def acting(self):
        """Both guards back on while Apply acts on the held page from a hook of the hold's (Go to question,
        KAN-855's second review): the hold's own driving(), else nothing to do."""
        driving = self._acting() if self._acting else None  # gone once the hold returned
        return driving() if driving else nullcontext()

    @contextmanager
    def open(self, url: str):
        if self._page is not None and not self._lifted and not self._page.is_closed():
            # A second fill after a misread: the form again in the window already open, not a new one.
            self._page.goto(url)
            yield self._page
            return
        self.close()  # a fresh, guarded page for Fill again: the browser of one Worker profile at a time
        stack = ExitStack()
        self._stack = stack
        from apply.plain.site import telling

        # Guarded before its first load, where the site can (KAN-682); its tab told to the tile before that load too.
        with submit_guard.guarding_on_open(), telling(self._shown):
            self._page = stack.enter_context(self._site.open(url, worker=self._worker))
        tab = getattr(self._page, "tab", None)
        self._shown(tab if isinstance(tab, int) else None)
        guard(self._page)
        yield self._page

    def hold(self, release: threading.Event, job_system: str = "", submitted: Callable[[object], None] = lambda page: None,
             warning: str = "", wrong: bool = True, answers: Callable[[], list[tuple[str, str]]] = list,
             fill: Callable[[object, str, str], None] = lambda page, question, answer: None,
             code: "EmailCode | None" = None, resume: Callable[[object], bool] | None = None,
             challenged: Callable[[], None] = lambda: None, refused: Callable[[str], None] = lambda why: None,
             redo: "_Redo | None" = None,
             tend: Callable[[object], None] = lambda page: None, ask: "_Ask | None" = None,
             before_press: Callable[[object], None] = lambda page: None,
             fill_again: Callable[[], bool] = lambda: False, held: Callable[[], str] = lambda: "", dismiss: Callable[[], None] = lambda: None,
             let_go: Callable[[], bool] = lambda: False,
             note: "Callable[[], tuple[str, bool]] | None" = None, sent: Callable[[], None] = lambda: None,
             keep: "keepalive.Keeper | None" = None, approve: Callable[[], bool] = lambda: False,
             approved: Callable[[str, bool], None] = lambda why, handoff: None,
             changed: Callable[[], None] = lambda: None, override: Callable[[], bool] = lambda: False,
             heal: "Callable[[object, list[refused_submit.FieldError]], bool]" = lambda page, found: False,
             unsent: Callable[[str], None] = lambda why: None, code_given: Callable[[], str] = lambda: "",
             code_said: Callable[[str], None] = lambda why: None, signing_in: bool = False,
             sending: Callable[[bool, bool], None] = lambda now, maybe: None,
             idle: Callable = nullcontext) -> str:
        """Each answer Lisul gives in the window meanwhile, of `answers()`,
        `fill(page, question, answer)` puts on the page. Keep the page open where it stopped until `release` is set or its
        window is closed. Apply is done with it, so it is Lisul's: the submit
        guard comes off, and his own Submit goes through. Once he has clicked
        one and `job_system` confirms the application went in, `submitted(page)`
        runs, once, and CLOSE_AFTER_S later the window closes, while its page is
        still confirmed or went to about:blank, unless a pop-up or another page has opened:
        then it closes once only its page is left, or SENT_KEEP_S after the
        confirmation. Its note shows `warning`, red when an answer is `wrong`. When a
        press of his brings a step asking for an emailed code, `code` types it
        in and presses nothing. AGAIN when he presses Fill again, or `fill_again()` says it was asked
        from outside the page (`POST /fill-again`) before his Submit: fill the form anew.
        A paused rehearsal passes `resume(page)`, whether Lisul pressed Resume and
        it can go on: then RESUME, with the page still his until rearm(). Once he presses the form's own Submit
        (a Submit or Send button not on a sign-in, account or code step: submit_guard's signInStep), or the job
        system confirms a press of his sent it (a sign-in step's press too), Resume goes on no more, and `sent()` runs, once, so the window stops offering it. His
        other presses (Apply now, a profile pop-up's Complete) leave Resume his to press.
        A captcha that shows after a press of his calls `challenged()`, once:
        he does it himself, and Apply never touches it. A bot block after a press
        of his (Lever's captcha turning the token down) calls `refused(said)`, once.
        Each answer Claude wrote, of `redo.written()`, gets an "Add context and
        regenerate" button beside its field; each press, there or in the window
        (`redo.asked()`), goes to `redo(page, name, context)`.
        `tend(page)` runs on each turn: Needs you on the page (Go to question, and answers typed there).
        Each Ask Claude message for the page (`ask.asked()`, until he presses Submit) goes to `ask(page, message)`.
        While `held()` names a reason (a legal answer the Pre-submit review found wrong), his Submit stays
        blocked under a red note; its Dismiss button calls `dismiss()`, and once `held()` is "" (dismissed
        there or in the window) the note says so and Submit is his again: `note()` is its warning and
        wrong then, as they are now (`warning` and `wrong` as given, without it).
        `keep` keeps the job site's session alive until he presses Submit, and tells when it ends (apply.keepalive):
        its stay press runs with the guards back on, as Claude's drive does, and then holds his Submit, the guard
        whole, until he presses the note's Dismiss: a page whose button sends later, at any delay, sends nothing.
        `let_go()` says the student pressed Not applying to this one: the page is let go, unsubmitted.
        `approve()` says the student pressed Approve and submit (ADR 0006): Apply presses the form's own Submit
        (apply.send_button) as theirs, once, and the job system's confirmation goes on as for their own press. Never
        while Submit is held, nor after any Submit: `approved(why, False)` says why not. No confirmation within
        CONFIRM_S, and no captcha or refusal to explain it, is `approved(UNCONFIRMED, True)`: it may have gone in,
        so it is the student's, and Apply never presses it again. Before that, HEAL_AFTER_S after the press, a form
        that shows field errors (apply.refused_submit) sent nothing: `heal(page, errors)` fixes those fields, with
        both guards on, and when it did and the page shows none any more, Apply presses Submit once more, once a
        hold; otherwise `unsent(why)` hands it over with the page's own words. A code step after the press waits on
        `code`'s ask, never handed over. `changed()` runs whenever Apply changes an answer on
        the page (one from the window, a regenerated one, Ask Claude's): Auto-submit's countdown ends.
        `override()`, read with each Approve, is whether the student sent it anyway (`--override`, Send anyway): the
        form's legal holds are dismissed first, so only a session hold (apply.keepalive) still stops the press.
        `code_given()` is the emailed code the student gave in the window (`POST /code`, `apply window code`), after
        a Submit: Apply enters it in the code field with both guards on, reads every box back, and presses the form's
        Submit once (apply.code_box). `code_said(why)` says how it went: "" once the job site confirms it (and
        `submitted` runs), else why not (a wrong code, a field that doesn't fit, no confirmation in CONFIRM_S).
        `signing_in`: the page is held at a sign-in ("needs sign-in"), before any Submit: a code given then is the
        sign-in's (Oracle's "Confirm your identity"). Apply enters it with both guards on and presses that step's
        own Verify, never a Submit (code_box.sign_in), and `resume(page)` goes on with the fill once it is signed in.
        `sending(now, maybe)` hears each time a Submit pressed on the page (theirs, or Apply's for them) starts or stops
        waiting for the job system's confirmation: CONFIRM_S at most, and not past the form's own errors. `let_go()`
        isn't asked meanwhile, nor once it went in: closed then, an application that went in would be forgotten.
        "" when the page closed, `release` was set or `let_go()` said so."""
        if let_go() or self._page is None or release.is_set():  # let go while it filled: the guard never comes off
            return ""
        pressed, final, signing, again, hooks, regenerates = [], [], [], [], self._hooks, []
        # When a Submit was pressed last (0: none, or nothing of it went in), whether the job site may still confirm it,
        # and which press of Apply's own was counted.
        submitted_at, flying, counted = [0.0], False, 0.0

        def heard(words: str, account: bool = False) -> None:
            if account:  # a sign-in, account or code step's press sends no application: Resume still goes on (KAN-781)
                signing.append(words)
            else:
                pressed.append(words)
                if FINAL.search(words):  # the form's own Submit: the form is his to send (KAN-690)
                    final.append(words)
                    submitted_at[0] = time.monotonic()
            if code:
                code.pressed(words)
        def none_sent() -> None:  # the job site, or the form, showed that the Submit pressed sent nothing
            nonlocal flying
            submitted_at[0], flying = 0.0, False
            sending(False, False)
        form_held = held  # the Pre-submit review's holds alone, which Send anyway lifts (a stay press's it doesn't)
        if keep:  # a stay press holds Submit too, until his Dismiss, which takes back both (apply.keepalive)
            held_by_form, dismiss_form = held, dismiss
            held = lambda: held_by_form() or keep.holding()
            dismiss = lambda: (dismiss_form(), keep.dismiss())
        dismissed = []
        hooks |= {"pressed": heard, "again": lambda: again.append(True),
                  "regenerate": lambda name, context: regenerates.append((name, context)),
                  "dismissed": lambda: dismissed.append(True),
                  "dismiss": lambda: dismissing.append(True)}
        dismissing, holding = [], held()

        def hand_over() -> None:  # the guard comes off: the page is Lisul's
            # The form's own site, as Apply first handed it over: what Apply fills in on it from now on (_engine_fill).
            self.form_origin = self.form_origin or upload_origin.origin(self._page.url)
            lift(self._page, pressed=lambda words, account=False: hooks["pressed"](words, account), again=lambda: hooks["again"](),
                 warning=warning, wrong=wrong, bound=self._bound, held=holding, dismiss=lambda: hooks["dismiss"]())
            self._lifted = self._bound = True

        @contextmanager
        def driving():
            """Apply acts on the held page (an Ask Claude message, a session dialog's stay press, an answer from the
            window): both guards back
            on, in each document it loads too (going back a step loads one, which lift()'s script would hand to
            Lisul). His again after."""
            nonlocal holding
            guarded = self._lifted
            if build.STUDENT:
                _close_pop_ups(self._page)
            if guarded:
                rearm(self._page)
            try:
                yield
            finally:
                if guarded:
                    holding = held()  # a stay press just made: his Submit stays held, the guard whole (KAN-776)
                    hand_over()
                    renote(self._page, *(note() if note else (warning, wrong)), holding)
        # Go to question's, from the hold's tend (acting). Weak: the closure holds self, and a cycle kept an unclosed
        # _Kept's browser (and its Playwright) alive past its test.
        self._acting = weakref.ref(driving)
        blocked = bool(self.applied) and not self._dismissed  # he applied already: Submit stays blocked
        try:
            if code:
                code.tick(self._page)  # the form as Apply hands it over, before any press of his
            if blocked:
                warn_applied(self._page, self.applied, None if self._warned else lambda: hooks["dismissed"]())
                self._warned = True
            else:
                hand_over()
        except Exception:
            return ""  # its browser was quit
        if redo and (written := redo.written()):
            try:
                regenerate.offer(self._page, written, None if self._offered else
                                 lambda name, context: hooks["regenerate"](name, context))
                self._offered = True
            except Exception:
                pass  # the page closing: the window's button still says so
        kept, closing, told, turned_down, said_sent, pressing = False, None, False, False, False, 0.0
        retried, codes = False, set()  # Apply's Submit pressed once more; the form's code boxes before its press
        site_said: dict[str, None] = {}  # the lines saying a send failed that the page showed before Apply's press
        document, never_sent = NEVER_SENT.get(job_system, (lambda page: None, lambda page, before: False))
        pressed_on = None  # the page's document at Apply's press (NEVER_SENT)
        coding = 0.0  # when Apply pressed Submit after entering a code the student gave
        stale = False  # the page said a code was wrong before that press: a last try's words, read again only later
        code_wrong = False  # Apply said the code was wrong: taken back if the job site confirms it after all
        # An Eightfold page's own confirmation that shows from now on is his Submit's, heard or not (KAN-771): Lisul's
        # Submit on Microsoft's form went unseen, and its "Application Submitted" page was never recorded.
        unheard = _eightfold(self._page) and not _confirmed(self._page, job_system)
        if ask:
            ask.open(self._page)  # the caller closes it once hold() returns
        while not release.is_set():
            try:
                if self._page.is_closed():
                    try:
                        connected = self._page.context.browser.is_connected()
                    except Exception:
                        connected = False
                    if connected:
                        return ""  # the tab was closed for real
                    # CDP connection lost; Chrome window may still be open (KAN-1009, Windows).
                    # Try to reconnect so the hold loop can observe the page again.
                    print("hold: CDP connection lost — reconnecting",
                          file=sys.stderr, flush=True)
                    profile = getattr(self._site, "profiles", None)
                    if profile is not None:
                        profile = profile / f"worker-{self._worker + 1}"
                    try:
                        if profile is None:
                            raise RuntimeError("no profiles path")
                        from apply import browsers
                        was_headed = browsers.headed(self._page)
                        new_page, cleanup = browsers.reconnect_cdp(profile, headed=was_headed)
                        if self.form_origin and not new_page.url.startswith(self.form_origin):
                            cleanup()
                            raise RuntimeError(f"reconnected page is not the form ({new_page.url})")
                        self._page = new_page
                        # The page is already lifted (the student has it). The in-page JS guards
                        # persist in Chrome — only the Playwright WebSocket dropped. No reload,
                        # no re-guard: that would destroy whatever the student typed.
                        old_cleanup, self._cdp_cleanup = self._cdp_cleanup, cleanup
                        if old_cleanup:  # a second reconnect: clean up the previous one
                            try:
                                old_cleanup()
                            except Exception:
                                pass
                        print("hold: reconnected to Chrome",
                              file=sys.stderr, flush=True)
                        continue  # resume the hold loop with the new page
                    except Exception as reconnect_err:
                        print(f"hold: reconnect failed ({reconnect_err}) — keeping tile alive",
                              file=sys.stderr, flush=True)
                    # Reconnect failed: keep the tile alive until the run ends or the student lets go.
                    # idle() marks this thread as not blocking the run's natural end (waiting_only).
                    with idle():
                        while not release.is_set():
                            if let_go():
                                return ""
                            time.sleep(1)
                    return ""
                if blocked and dismissed:  # he dismissed the note on purpose: now Submit is his
                    blocked, self._dismissed = False, True
                    applied_dismissed(self._page)
                    hand_over()
                if not kept:
                    if (newest := max(pressing, coding)) > counted:  # Apply's own press, once
                        submitted_at[0], counted = newest, newest
                    began, age = submitted_at[0], time.monotonic() - submitted_at[0]
                    if flying and age > HEAL_AFTER_S and refused_submit.errors(self._page) \
                            and not _confirmed(self._page, job_system):
                        none_sent()  # the form's own errors: only a new press may go in
                    elif flying != (waits := bool(began) and age <= CONFIRM_S):
                        flying = waits
                        sending(waits, True)
                if again or (fill_again() and not pressed):
                    return AGAIN
                if not (flying or kept) and let_go():  # Not applying to this one: let go, as if its window closed
                    return ""
                if approve():
                    if override() and holding and (now := held()) != holding:
                        holding = now
                        renote(self._page, *(note() if note else (warning, wrong)), holding)
                    why = (APPLIED_FIRST if blocked else (HELD_FIRST if form_held() else SESSION_HELD) if holding
                           else PRESSED_ALREADY if pressed or kept else "")
                    if not why:
                        try:
                            codes = {key for key, _ in code_box.boxes(self._page)}
                            site_said = refused_submit.site_errors(self._page)
                            pressed_on = document(self._page)
                            # Oracle's unconfirmed application (its code never given): his Approve is CONFIRM's,
                            # never REMOVE's, and the code step it goes on to asks for the code (code_given).
                            before_press(self._page)  # what the form shows as Apply sends it (apply.sent_capture)
                            heard(oracle.confirm(self._page) if oracle.unconfirmed(self._page)
                                  else send_button.press(self._page))  # theirs, as if they had pressed it
                            pressing = time.monotonic()
                        except send_button.Unsure as unsure:  # pressed, its reply lost to the page it sent away
                            heard(unsure.words)
                            pressing = time.monotonic()
                        except send_button.NotPressed as refused_press:
                            why = str(refused_press)
                        except Exception:
                            why = send_button.NONE
                    if why:
                        approved(why, False)
                if (pressing and not kept and not told and not turned_down
                        and (said := refused_submit.new_site_error(self._page, site_said))
                        and not _confirmed(self._page, job_system)):
                    pressing = 0.0  # the site's own toast: nothing went in, read at once, as it goes within seconds
                    none_sent()
                    unsent((OTHER_TAB_REFUSED if refused_submit.OTHER_TAB.search(said) else SITE_REFUSED).format(said=said))
                if pressing and not kept and not told and not turned_down and code_box.new_boxes(self._page, codes):
                    pressing = 0.0  # a code step: it went on, and the code is asked for (code), not handed over
                # A confirmation in an alert (Oracle's "Thank you for your job application.", BGC's, live 2026-11-27)
                # is no refusal: it went in.
                if (pressing and not kept and not told and not turned_down
                        and time.monotonic() - pressing > HEAL_AFTER_S and (found := refused_submit.errors(self._page))
                        and not _confirmed(self._page, job_system)):
                    pressing = 0.0
                    with driving():  # Apply fixes the fields the page named with both guards on, as any drive of its
                        fixed = not retried and heal(self._page, found) and not refused_submit.errors(self._page)
                    if fixed:
                        retried = True
                        try:
                            heard(send_button.press(self._page))  # once more, once: the first sent nothing
                            pressing = time.monotonic()
                        except send_button.Unsure as unsure:
                            heard(unsure.words)
                            pressing = time.monotonic()
                        except Exception:
                            none_sent()
                            unsent(REFUSED.format(said=refused_submit.words(found)))
                    else:
                        none_sent()
                        unsent((STILL_REFUSED if retried else REFUSED).format(said=refused_submit.words(found)))
                if (given := code_given()) and signing_in and not (pressed or kept or blocked):
                    try:  # the sign-in's code: no application is sent, so no Submit is held for it (KAN-781)
                        with driving():
                            given, why = "", code_box.sign_in(
                                self._page, given, lambda let: submit_guard.let_account_click(self._page, let))
                    except Exception:
                        given, why = "", code_box.NOT_ENTERED
                    code_said(why)
                if given:
                    why = (APPLIED_FIRST if blocked else PRESSED_ALREADY if kept else HELD_FIRST if holding
                           else "" if pressed or signing else code_box.NOT_SENT_YET)
                    if not why and not (boxes := code_box.code_field(self._page)):
                        why = code_box.NO_FIELD
                    if not why:
                        try:
                            with submit_guard.paused(self._page):  # a page that sends once its last box is full sends nothing
                                why = code_box.put(boxes, given)
                        except Exception:
                            why = code_box.NOT_ENTERED
                    if not why:
                        stale, code_wrong = code_box.wrong(self._page), False
                        try:
                            # The code step's own VERIFY when it has one (Oracle's "You're almost done", live
                            # 2026-11-27): it finishes the Submit he approved. Else the form's Submit (Greenhouse's).
                            if verified := code_box.verify(
                                    self._page, lambda let: submit_guard.let_account_click(self._page, let)):
                                heard(verified, account=True)
                            else:
                                heard(send_button.press(self._page))  # the student's, as their Approve's is
                            coding = time.monotonic()
                        except send_button.Unsure as unsure:
                            heard(unsure.words)
                            coding = time.monotonic()
                        except send_button.NotPressed as refused_press:
                            why = str(refused_press)
                        except Exception:
                            why = send_button.NONE
                    if why:
                        code_said(why)
                if coding and not kept:
                    if code_box.expired(self._page) and (not stale or time.monotonic() - coding > CODE_STALE_S):
                        coding, code_wrong = 0.0, True  # a new code is asked for, and given again in the window
                        code_said(code_box.resend(self._page, lambda let: submit_guard.let_account_click(self._page, let))
                                  or code_box.EXPIRED_SENT)  # on his lifted page, as VERIFY: it sends no application
                    elif code_box.wrong(self._page) and (not stale or time.monotonic() - coding > CODE_STALE_S):
                        coding, code_wrong = 0.0, True
                        code_said(code_box.WRONG_CODE)
                    elif time.monotonic() - coding > CONFIRM_S:
                        coding = 0.0
                        code_said(code_box.NO_ANSWER)
                if pressing and not kept and not told and not turned_down and time.monotonic() - pressing > CONFIRM_S:
                    pressing = 0.0
                    if never_sent(self._page, pressed_on):  # nothing went in: the student's to send, never marked sent
                        none_sent()
                        unsent(NOT_SENT)
                    else:
                        approved(UNCONFIRMED, True)
                # Only his Submit, or a press the job system confirms sent the form, makes the page his to send, never
                # Apply's to drive. His other presses (Apply now, a profile pop-up's Complete) leave Resume his to press.
                # A press read as a sign-in's that the job system confirms sent the form is his Submit all the same.
                gone = bool(final) or kept or bool(pressed or signing) and _confirmed(self._page, job_system)
                if resume and gone and not said_sent:
                    said_sent = True
                    sent()
                if resume and not gone and resume(self._page):
                    return RESUME
                for question, answer in answers():
                    changed()
                    # Both guards on while the answer goes in, so its clicks send nothing (KAN-855's review).
                    # A checkout's Rescue also arms its own drive guard; the outer one is harmless beside it
                    # and needed when the fill falls back to the engine (a checkout's NoClaude, KAN-1009).
                    with driving():
                        fill(self._page, question, answer)
                if dismissing:  # on the page's own thread: the binding only says he pressed it
                    dismissing.clear()
                    dismiss()
                if (now := held()) != holding:  # dismissed, on the page or in the window
                    holding = now
                    renote(self._page, *(note() if note else (warning, wrong)), holding)
                if redo:
                    if self._offered:  # a plain page's frames loaded since get the button too
                        regenerate.keep(self._page, redo.written())
                    asked, regenerates[:] = regenerates + redo.asked(), []
                    for name, context in asked:
                        changed()
                        with driving():  # the new answer goes in with both guards on (KAN-855's second review)
                            redo(self._page, name, context)
                if ask:
                    if pressed or kept:  # his Submit: the form is his to send, and Claude acts on it no more
                        ask.close()
                    for item in ask.asked():
                        changed()
                        with driving():  # Claude drives the page again
                            ask(self._page, item)
                if not pressed:  # once he pressed Submit, the form is his to send: nothing more is read off it
                    tend(self._page)
                    if keep:
                        keep.tick(self._page, driving)
                if code and not kept:
                    code.tick(self._page)
                if pressed and not kept and not told and captcha.shows(self._page):
                    told = True
                    challenged()
                if pressed and not kept and not turned_down and (why := captcha.blocks(self._page)):
                    turned_down = True
                    none_sent()
                    refused(why)
                if (pressed or signing or unheard) and not kept and _confirmed(self._page, job_system):
                    kept = True
                    submitted(self._page)
                    if coding or code_wrong:  # after Sent shows, so a reader never sees the code done, the form unsent
                        coding, code_wrong = 0.0, False  # a code read as wrong that went in after all: it was right
                        code_said("")
                    closing = time.monotonic() + CLOSE_AFTER_S
                # Sent: its window closes CLOSE_AFTER_S later, on its confirmation or on about:blank (a cleared page
                # whose window was never closed, live 2026-11-26); a page that went on to another step stays his. A
                # pop-up keeps it open, at most SENT_KEEP_S: a sent form waits on no one, and its window must not stay.
                if closing and (now := time.monotonic()) > closing and (
                        len(self._page.context.pages) == 1 or now > closing - CLOSE_AFTER_S + SENT_KEEP_S) and (
                        self._page.url == "about:blank" or _confirmed(self._page, job_system)):
                    return ""  # done: its window closes
                self._page.wait_for_timeout(500)
            except Exception as hold_error:
                try:
                    gone = self._page is None or self._page.is_closed()
                except Exception:
                    gone = True  # can't even check: it's gone
                if gone:
                    return ""  # its browser was quit
                # Transient error (a flaky CDP connection on Windows, say): the page is still alive.
                print(f"hold: transient error (page still open): {type(hold_error).__name__}: {hold_error}",
                      file=sys.stderr, flush=True)
                try:
                    self._page.wait_for_timeout(500)
                except Exception:
                    return ""  # and now it's really gone
        return ""

    def rearm(self) -> None:
        """Apply drives the held page again (Resume): the submit guard goes back on, with no reload."""
        if self._page is not None:
            rearm(self._page)
        self._lifted = False

    def held_page(self):
        """The open page, while Apply still drives it (not yet handed to Lisul); else None."""
        try:
            return self._page if self._page is not None and not self._lifted and not self._page.is_closed() else None
        except Exception:
            return None

    def is_open(self) -> bool:
        try:
            return self._page is not None and not self._page.is_closed()
        except Exception:
            return False

    def title(self) -> str:
        try:
            return self._page.title().strip() if self._page else ""
        except Exception:
            return ""

    def screenshot(self) -> bytes:
        """What the page shows now, for a Record; none once it is gone. A plain Worker's page
        (KAN-611), the whole page: its scroll and stitch never lays the form out anew in his window."""
        try:
            if not self._page or self._page.is_closed():
                return b""
            if hasattr(self._page, "record_html"):  # its password boxes the vault's sign-in emptied (vault_sign_in)
                return self._page.screenshot(full_page=True, timeout=15_000)
            # Each password box masked too: a "show password" toggle never puts one in a Record (apply.vault).
            try:
                mask = [self._page.locator("input[type=password]")]
            except Exception:
                mask = []
            return self._page.screenshot(timeout=15_000, mask=mask) if mask else self._page.screenshot(timeout=15_000)
        except Exception:
            return b""

    def html(self) -> str:
        """The page's HTML for a Record, from a plain Worker's page; "" from any other, or none."""
        try:
            return page_html(self._page) if self._page and not self._page.is_closed() else ""
        except Exception:
            return ""

    def empty(self) -> bool:
        """Whether no page is open: none was, or its window closed."""
        try:
            return self._page is None or self._page.is_closed()
        except Exception:
            return True

    def close(self) -> None:
        self.form_origin, self._acting = "", None
        cdp_cleanup, self._cdp_cleanup = self._cdp_cleanup, None
        stack, self._stack, self._page, self._lifted, self._bound = self._stack, None, None, False, False
        self._offered = False
        self._hooks = {}
        if cdp_cleanup:
            try:
                cdp_cleanup()
            except Exception:
                pass
        if stack:
            try:
                stack.close()
            except Exception:
                pass  # its browser was already gone (quit, or Ctrl-C reached it first)
