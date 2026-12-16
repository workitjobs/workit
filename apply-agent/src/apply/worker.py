"""A Worker carries one Application: the Posting's own text, Question set, plan, fill, check, submit.

Every file a form is given (the résumé, a cover letter, the transcript) is
also copied to the Application's folder under SENT, on this Mac only (the
transcript holds a student ID, so never to the Records repo), and listed to
`on_files` each time the plan changes, so the Apply window can show Lisul
exactly what was sent."""

import re
import shutil
import subprocess
import tempfile
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path
from urllib.error import HTTPError

from apply import (
    asking,
    brief,
    browsers,
    build,
    captcha,
    company,
    cover_letter,
    description,
    eligibility,
    essays,
    gates,
    other_roles,
    private,
    recording,
    regenerate,
    sameness,
    stuck,
    unsent,
    verify,
)
from apply.adapters import Claude, JobSite, UsageLimitHit
from apply.answer_bank import AnswerBank
from apply.applicant import as_applicant
from apply.fill_engine import (
    attested_line,
    context_free,
    left_blank,
    not_called_for,
    plan,
    posting_ai_trap,
    posting_bans_ai,
    readback_problems,
    remember,
    shows,
    ticked,
    to_tick,
    trap_handoff,
)
from apply.fillers import Filler, Handoff, MoreQuestions
from apply.gates import UNTRACED_NAME, UNTRACED_NUMBER
from apply.home import HOME
from apply.model import (
    NOT_A_POSTING,
    Blocked,
    Captcha,
    Closed,
    FillError,
    NotAPosting,
    Posting,
    Question,
    Status,
    host_company,
    is_company,
    job_title,
    one_line,
)
from apply.presubmit import Found, backed_by_policies, replan, review
from apply.presubmit import fix as ask_fix
from apply.profile import ApplicantProfile
from apply.records import SECRET, Filled

SENT = HOME / "sent"
# How many times the Pre-submit review's problems are fixed, the form filled again and reviewed again, before what
# is still wrong reaches the student: Apply fixes what it can itself (Lisul, 2026-11-26).
SELF_FIXES = 2


def sent_folder(company: str, application_id: str, day: date) -> Path:
    """The Application's folder under SENT, where a copy of each file its form is given is kept."""
    return SENT / day.isoformat() / sent_name(company, application_id)


def sent_name(company: str, application_id: str) -> str:
    """An Application's folder name under SENT's day folders: its company's slug, then its id."""
    slug = re.sub(r"[^a-z0-9]+", "-", company.lower()).strip("-") or "company"
    return f"{slug}-{re.sub(r'[^A-Za-z0-9_-]+', '-', application_id)}"


def sent_resume(application_id: str, name: str, sent: Path | None = None) -> str:
    """The resume the Application's form was given, from its newest folder
    under SENT (KAN-544): the file named `name` (the profile's resume), else a
    PDF whose name says resume; "" when none was kept."""
    safe = re.sub(r"[^A-Za-z0-9_-]+", "-", application_id)
    folders = sorted((f for f in (sent or SENT).glob(f"*/*-{safe}") if f.is_dir()), key=lambda f: f.parent.name,
                     reverse=True)
    for folder in folders:
        named = [folder / name] + sorted(f for f in folder.glob("*.pdf") if "resume" in f.name.lower())
        if found := next((f for f in named if f.is_file()), None):
            return str(found)
    return ""


def sent_files(company: str, application_id: str, sent: Path | None = None) -> list[Path]:
    """Every file kept for the Application's form under SENT (the resume, the cover letter Apply wrote for it, a
    transcript), its newest folder's first (KAN-789). Only its own folder, by its whole name: a suffix match
    (`*-<id>`) also took another Application's whose id ends in this one's ("acme-9-123" for id 123)."""
    root, name = sent or SENT, sent_name(company, application_id)
    days = sorted((day for day in root.iterdir() if (day / name).is_dir()), reverse=True) if root.is_dir() else []
    folders = [day / name for day in days]
    return [f for folder in folders for f in sorted(folder.iterdir()) if f.is_file() and not f.name.startswith(".")]


def keep_sent(folder: Path, path: Path) -> Path:
    """A copy of `path` in `folder` (an Application's under SENT) by its own name; another
    file kept there by that name already: the copy's name is numbered before it."""
    folder.mkdir(parents=True, exist_ok=True)
    name, n = path.name, 1
    while (kept := folder / name).is_file() and kept.read_bytes() != path.read_bytes():
        n += 1
        name = f"{n}-{path.name}"
    if not kept.is_file():
        shutil.copyfile(path, kept)
    return kept


# Ends a Handoff's reason when the rest of the form was filled.
FILLED_BUT = "Every other answer was filled in; the Record has them all"
# Why an optional catch-all box ("Additional information") is blank: on purpose, always (KAN-625).
CATCH_ALL_BLANK = "an optional catch-all box, which Apply always leaves blank"

# Where an answer on the filled form came from, as the student page's "What we filled" says it: the student's
# profile, their own saved answer (the Answer bank's, one they gave in the window or put on the page), or one WorkIt
# wrote (an essay, a draft, an earlier unreviewed draft, the Pre-submit review's fix).
PROFILE, SAVED, WRITTEN = "profile", "saved", "written"
# The answers a student most needs to glance at before Submit, by the question's words (`topic`): legal and
# eligibility (verify.LEGAL), demographic (EEO), school and graduation, and pay.
EEO = re.compile(r"\bgender\b|\bsex\b|\brace\b|ethnic|hispanic|latin[oax]|veteran|disabilit|sexual orientation"
                 r"|\blgbt|transgender|pronoun", re.IGNORECASE)
SCHOOL = re.compile(r"graduat|\bdegree\b|\bschool\b|universit|college|\bmajor\b|\bgpa\b|education", re.IGNORECASE)


def topic(question: Question) -> str:
    """What of an answer the student most needs to check: "legal", "eeo", "school", "pay" or "file"; "" else."""
    label = question.label
    if verify.LEGAL.search(label):
        return "legal"
    if EEO.search(label):
        return "eeo"
    if question.kind == "file":
        return "file"
    if verify.PAY_QUESTION.search(label):
        return "pay"
    return "school" if SCHOOL.search(label) else ""


def as_text(answer: object) -> str:
    """An answer as the window shows it: a file by its name only (never its path on the Mac), a list joined by "; "."""
    if isinstance(answer, Path):
        return answer.name
    if isinstance(answer, bool):
        return "Yes" if answer else "No"
    if isinstance(answer, (list, tuple)):
        return "; ".join(as_text(a) for a in answer)
    return "" if answer is None else str(answer)


@dataclass
class Result:
    """What a Worker reports to the Orchestrator, which writes the Tracker row."""

    status: Status
    reason: str = ""
    filled: Filled | None = None  # set once the form was filled; kept as the Record
    missing_fact: str = ""  # the question Lisul must answer, when status is Missing fact
    essay: str = ""  # a held Application's Claude-written essays, for Lisul to edit
    missing: tuple[str, ...] = ()  # every Missing fact a rehearsal left blank, in form order
    choices: dict[str, dict] = field(default_factory=dict)  # each Missing fact's options, by question (choices())
    required: dict[str, bool] = field(default_factory=dict)  # whether its form requires each Missing fact, by question
    where: dict[str, str] = field(default_factory=dict)  # each Missing fact's context line, by question (apply.asking)
    traceback: str = ""  # where a Failed Application's error came from, for its Repair request
    problems: tuple[str, ...] = ()  # answers the Pre-submit check found wrong, or a rehearsal couldn't fill
    drafted: tuple[tuple[str, str], ...] = ()  # (question, answer) Claude drafted into the Answer bank, in form order
    no_ai: bool = False  # a rehearsal's AI was refused at the usage limit, so it went on without (_Planned.no_ai)
    named_facts: tuple[tuple[str, str], ...] = ()  # (question, Named fact) of each essay that names one, in form order
    briefs: tuple[tuple[str, str], ...] = ()  # (question, Recording brief) of each video link Lisul makes (apply.recording)
    named: tuple[str, str] = ("", "")  # the company and role the form's own page named (Claude fill)
    bot_signals: tuple[str, ...] = ()  # what suggested the job system took the browser for a bot (apply.bot_signals)
    verification: "verify.Verification | None" = None  # how verifying the filled form went (apply.verify)
    # each answer Claude wrote for the form, kept so Lisul can have one written again (apply.regenerate)
    regenerable: "regenerate.Form | None" = None
    # (label, answer) of each answer that came after its step was saved without it (KAN-687): never on the form
    left_behind: tuple[tuple[str, object], ...] = ()
    # each answer the form was filled with, as the window lists it (_Planned.listed): never a secret or a file's path
    listed: tuple[dict, ...] = ()
    # (question, answer before, answer after) of each the Pre-submit review's fix changed, in the order it changed them
    fixed: tuple[tuple[str, str, str], ...] = ()

    def drafted_note(self) -> str:
        """The drafts, as the Tracker row and the Record list them."""
        return "Claude drafted: " + "; ".join(f"{q} → {a}" for q, a in self.drafted) if self.drafted else ""


def apply_to(
    posting: Posting,
    filler: Filler,
    site: JobSite,
    profile: ApplicantProfile,
    claude: Claude,
    before_submit: Callable[[], str] = lambda: "",
    answered: dict[str, str] | None = None,
    approved: str | None = None,
    rehearse: bool = False,
    bank: AnswerBank | None = None,
    today: date | None = None,
    on_files: Callable[[list[dict]], None] = lambda files: None,
    before_fill: Callable[[], None] = lambda: None,
    on_missing: Callable[[tuple[str, ...], dict[str, dict], dict[str, bool], dict[str, str]], None] = lambda *heard: None,
    on_verify: Callable[["verify.Verification | None"], None] = lambda verification: None,
    on_pause: Callable[[Result, Callable[[object], str]], bool] = lambda stopped, blocked: False,
    on_captcha: Callable[[str, object, str], bool] = lambda why, page, company: False,
    anyway: bool = False,
    fetched: str | None = None,
    draft: dict | None = None,
) -> Result:
    """`before_submit` runs just before the form is submitted. It returns why
    the Orchestrator holds the Application anyway (the Calibration run), or "". `answered`
    holds Lisul's answers to Missing facts, by question; they join the
    Applicant profile first (the Orchestrator saves it). `approved` is the
    Essay cell of a Hold Lisul approved: his essays are sent as he left them,
    Claude writes none, and no Hold rule holds it again; only the Pre-submit
    check can. A Filler that can't finish the form without Lisul raises Handoff.
    `rehearse` fills the form to its last page and stops there: it never
    submits, and the Result is Held with why a run would hold it, if it would.
    A Missing fact doesn't stop a rehearsal: its field is left blank and listed.
    A one-off question is answered from `bank`, the Answer bank, else drafted
    by Claude in the Application's essay call and added to it, first seen `today`.
    `on_files` hears the files the form is given, as {label, name, path} of
    each kept copy, whenever they change. `before_fill` runs once, with the
    form open and its answers planned, just before the first field is filled;
    for a Filler that signs in to read its questions (Workday), before it does.
    `on_missing` hears a rehearsal's Missing facts (each one's options,
    whether its form requires it, and its context line: apply.asking)
    whenever the list changes: first as the planner finds them, before Claude
    is asked to draft or write anything, so Lisul can answer them up front.
    A Posting whose own text rules Lisul out (eligibility.py) is Not eligible
    before its Question set is read: no form opens and Claude is never asked.
    That text, the Posting description, is read once (apply.description) and
    every Claude call for the Application gets it. Read from its job system's
    API, else its page with a plain fetch, it is also checked before any form
    opens: one that speaks to AI agents is a Handoff quoting it, and no page
    opens and Claude is never asked.
    Once the form is filled, and before any submit, it is verified
    (apply.verify): `on_verify` hears None as verifying starts, then the
    Verification. A flag that needs Lisul holds a run's Application, unless
    Lisul approved it after he saw the flags, or dismissed that flag for this
    Application before (verify.dismiss); verifying never submits.
    A rehearsal that stops mid-form for Lisul (a Handoff while it signs in
    to read its questions or fills a step) is paused, not ended: `on_pause`
    gets that Handoff's Result and `blocked(page)`, why Resume can't go on
    now ("" when it can), and waits on him. True: he fixed the page and
    pressed Resume, so the fill goes on on the same page, from the step it
    shows, with the values he put there kept as his answers (`resumed`).
    False: the Handoff ends the rehearsal as before.
    A captcha that stops the fill (model.Captcha), in a run or a rehearsal,
    goes to `on_captcha` first, with its reason, its page and the company
    that the link or the page names (captcha.Waiter): True, Lisul did it, and the fill goes on on that page.
    False, the time ran out: it is a Handoff (or a rehearsal's pause).
    With `anyway` (Lisul pressed Fill it anyway on a rehearsal that ruled him out), the Posting's
    text eligibility check is skipped: the form is filled as in any rehearsal.
    `fetched` is the Posting's page as a plain fetch read it, when the caller
    read it already (embedded.form_behind), so it is not fetched again.
    `draft` is what a reopened form held before Apply stopped (`apply reopen`, KAN-720: its Record's answers,
    by field name, each with its question, kept only where the field asks the same question now): before each fill, it and what the job system's own saved draft shows on the step
    (the Filler's `resumed`) are kept, as a Resume keeps Lisul's, so the form comes back as it was."""
    planned = _Planned(posting, site, profile, claude, answered or {}, approved, rehearse, bank or AnswerBank(),
                       today or date.today(), on_files, on_missing)
    planned.anyway = anyway
    try:
        try:
            result = _apply(planned, filler, site, before_submit, rehearse, before_fill, on_verify, on_pause,
                            on_captcha, fetched, draft)
        finally:
            planned.drop()  # essays still being written beside the fill (KAN-1055): no one takes them now
    except Handoff as handoff:
        result = _handed_off(handoff)
    except Closed as closed:  # skipped before any form is filled
        result = Result(Status.CLOSED, f"Closed: {closed}, so it was skipped")
    except NotAPosting as what:
        result = Result(Status.FAILED, f"{NOT_A_POSTING}: {what}")
    except UsageLimitHit as hit:
        result = Result(Status.PAUSED, f"Usage limit reached until {hit.resets_at or 'it resets'}")
    except stuck.LetGo:  # the student stopped it: no next attempt
        unsent.forget(planned.posting)
        raise
    except BaseException:  # a Worker gone (WorkerGone), a crash: its next attempt takes what it wrote
        unsent.keep(planned.posting, planned.written + planned.unsettled, planned._today)
        raise
    if result.status in (Status.FAILED, Status.PAUSED):
        unsent.keep(planned.posting, planned.written + planned.unsettled, planned._today)
    else:
        unsent.forget(planned.posting)
    if result.status == Status.SUBMITTED:  # only what an employer was sent: never a fill, a Hold or a rehearsal
        ledger = sameness.Ledger()
        for e in planned.written:
            if e.text:
                ledger.add(planned.posting.company, one_line(e.question.label),
                           e.plan.type if e.plan else essays.question_type(e.question), e.text,
                           story=e.plan.story if e.plan else "")
    result.no_ai = planned.no_ai
    result.drafted = tuple((one_line(planned.wording(d.question)), d.shown) for d in planned.drafted)
    if result.filled is not None:
        result.listed, result.fixed = tuple(planned.listed()), tuple(planned.fixed)
    result.named_facts = tuple((one_line(e.question.label), e.named) for e in planned.written if e.named)
    result.briefs = tuple((question, shown) for question, shown in planned.briefs.items() if shown)
    if rehearse and result.filled is not None:  # a page held for Lisul: each answer Claude wrote has its regenerate
        result.regenerable = regenerate.form_of(planned)
    return result


def _held(draft: dict, questions: list[Question]) -> dict:
    """A reopened form's draft (apply.batch.draft), by field name, where the field asks the same question now."""
    asks = {q.name: one_line(q.label) for q in questions}
    return {name: value for name, (label, value) in draft.items() if asks.get(name) == label}


def _saved_draft(filler, page) -> dict:
    """What the job system's own saved draft shows on the step open now, by field name (the Filler's `resumed`,
    Workday's), for a reopened form; {} for a Filler that can't read it."""
    try:
        return dict(getattr(filler, "resumed", lambda page: {})(page))
    except Exception:
        return {}


class ResumeCheck:
    """A Filler's checks on a paused page: called, why Resume can't go on now ("" when it can; `resume_blocked`);
    `signed_in(page)`, whether the page is past its sign-in (the check its own sign-in makes, so a Fill again signs
    in no more), or None when the Filler has none. A rehearsal paused at a sign-in goes on by itself once it is."""

    def __init__(self, filler):
        self._blocked = getattr(filler, "resume_blocked", None)
        self._filler = filler

    @property
    def signed_in(self):
        """Read at the pause, not before: Claude fill's check depends on where it stopped (KAN-763)."""
        return getattr(self._filler, "signed_in", None)

    def __call__(self, page) -> str:
        return self._blocked(page) if self._blocked else ""


def _apply(planned: "_Planned", filler, site, before_submit, rehearse, before_fill=lambda: None,
           on_verify=lambda verification: None, on_pause=lambda stopped, blocked: False,
           on_captcha=lambda why, page, company: False, fetched: str | None = None, draft: dict | None = None) -> Result:
    posting, profile, claude = planned.posting, planned.profile, planned.claude
    read = description.from_api(posting, site)
    if (why := eligibility.not_eligible(read)) and not planned.anyway:  # before any form opens or Claude is asked
        return Result(Status.NOT_ELIGIBLE, why)
    fetched = read or (description.from_link(posting, site) if fetched is None else fetched)  # no browser yet
    if trap := posting_ai_trap(fetched):  # else Claude fill's Claude would read it on the open page
        return Result(Status.HANDOFF, trap_handoff(trap))
    with tempfile.TemporaryDirectory(prefix="apply-") as scratch:
        planned.scratch = Path(scratch)
        if getattr(filler, "signs_in_to_read", False):  # reading its questions types into the page
            if rehearse:
                with site.open(posting.url):  # its posting shows while it waits, nothing typed
                    before_fill()
            before_fill()
            before_fill = lambda: None
        blocked = ResumeCheck(filler)

        def go_on(page) -> None:
            """Lisul pressed Resume while Apply filled (apply.stuck): what he put on the page is his answer."""
            planned.keep(getattr(filler, "resumed", lambda page: {})(page))
            stuck.resumed()
        while True:
            try:
                stuck.doing("Reading the form's questions")
                questions = filler.question_set(posting.url, site)
                break
            except HTTPError as error:
                if error.code in (404, 410):
                    raise Closed(f"the job system no longer has this Posting (HTTP {error.code})") from error
                raise
            except Handoff as stopped:  # a sign-in Lisul finishes himself, then Resume reads the questions
                handoff = captcha.as_block(stopped, getattr(stopped, "page", None), _company(planned.posting, filler),
                                           posting.url)
                if isinstance(handoff, Captcha) and on_captcha(str(handoff), handoff.page, _company(planned.posting, filler)):
                    continue  # he did the captcha: the questions are read again, from the page he left
                if handoff is not stopped:  # a bot block: at once, to his own Chrome, never paused for a Resume that retries
                    raise handoff from stopped
                if isinstance(handoff, Blocked) or not (rehearse and on_pause(_handed_off(handoff, named=_names(filler)), blocked)):
                    raise
        # No API for it: what the Filler read off the open posting page (Claude fill), else the plain fetch.
        planned.text = read or getattr(filler, "posting_text", "") or fetched
        # A Request on a job system with no Filler: its link named no company, but its open page did
        # (Claude fill). Planned with that name, "why <company>?" is the High-stakes essay it is.
        # Else its link's host, when it is a job site known to be one company's (amazon.jobs: Amazon).
        company, title = _names(filler)
        planned.posting = posting = replace(posting, company=posting.company or company or host_company(posting.url),
                                            title=posting.title or job_title(title))
        # A rehearsal shows its form while Claude writes its answers; a run opens it only once they're written.
        if not rehearse and (stop := planned.add(questions)):
            return stop
        form_url = getattr(filler, "form_url", lambda url: url)(posting.url)  # where its form is, if not the posting
        # A rehearsal's essays are written while the rest of its form fills, on a Filler that can fill more into a form
        # it filled, or that takes them on their own step before it leaves it (KAN-1055); on any other, before the
        # fill, as a run's are.
        beside = rehearse and (hasattr(filler, "fill_more") or getattr(filler, "by_step", False))

        def take(names) -> dict | None:
            """The step that shows the fields `names` waits here, before its Filler leaves it, for what WorkIt writes
            beside the fill for them (stuck.written): the form's answers with it; None when it writes none of them."""
            if not planned.writes(names):
                return None
            stuck.doing(f"Writing answers for {_where(filler)}")  # the window's "Writing answers"
            if stop := planned.written_now():
                raise _Ended(stop)
            stuck.doing(f"Filling {_where(filler)}")
            return dict(planned.answers)
        replanned, self_fixed = False, 0  # a fill again after a readback mismatch, once; after the review's fixes, twice
        attempts = 2 + SELF_FIXES  # the first fill, the replan's and each self-fix's
        for attempt in range(attempts):
            with site.open(form_url) as page:
                # A form that won't show fails here, in seconds, not after Claude planned it (Rippling's crashed form).
                getattr(filler, "form_shown", lambda page: None)(page)
                if rehearse and attempt == 0 and (stop := _plan(planned, questions, filler, page, go_on, beside)):
                    return stop
                before_fill()
                before_fill = lambda: None
                while True:
                    try:
                        with stuck.stoppable():
                            if stuck.pressed():  # a Resume pressed while Apply was busy, not waiting: taken here
                                raise stuck.Stopped("you pressed Resume")
                            stuck.doing(f"Filling {_where(filler)}")
                            if draft is not None:  # a reopened form: what it held, and the site's saved draft (KAN-720)
                                planned.keep(_held(draft, planned.questions) | _saved_draft(filler, page))
                            with stuck.by_step(take):
                                readback = filler.fill(page, planned.questions, planned.answers)
                            if planned.writing:  # filled, but for the answers WorkIt writes beside it (KAN-1055)
                                filled_now = dict(planned.answers)
                                stuck.doing(f"Writing answers for {_where(filler)}")  # the window's "Writing answers"
                                if stop := planned.written_now():
                                    return stop
                                # A form in steps took each step's answers on that step (`take`): any left here are
                                # for questions no step it passed showed, so they have no field to go to.
                                if hasattr(filler, "fill_more"):
                                    stuck.doing(f"Filling WorkIt's answers into {_where(filler)}")
                                    more = {name: answer for name, answer in planned.answers.items()
                                            if name not in filled_now or filled_now[name] != answer}
                                    # Pass 1's fields read again too: the page could change while WorkIt wrote.
                                    readback = filler.fill_more(page, planned.questions, more,
                                                                {name: shown for name, shown in readback.items()
                                                                 if name in planned.answers})
                        break
                    except stuck.Stopped:  # Resume, while Apply waited inside the fill
                        go_on(page)
                    except _Ended as ended:  # while a step waited on what WorkIt wrote for it
                        return ended.result
                    except MoreQuestions as more:  # the form's next step asks these
                        if stop := _plan(planned, more.questions, filler, page, go_on, beside):
                            return stop
                    except FillError as error:
                        # A rehearsal goes on without the field and says so; a run stops.
                        if not (rehearse and planned.skip(error)):
                            raise
                    except Handoff as handoff:  # a rehearsal says which blanks may have stopped it
                        handoff = captcha.as_block(handoff, page, _company(planned.posting, filler), posting.url)
                        if isinstance(handoff, Captcha) and on_captcha(str(handoff), handoff.page, _company(planned.posting, filler)):
                            continue  # he did the captcha: the fill goes on from the page he left
                        # What it planned and what the page showed so far, for its Record: a step Workday won't
                        # leave is read from it.
                        shown = dict(getattr(filler, "shown_so_far", {}))
                        stopped = _handed_off(handoff, named=_names(filler), missing=planned.missing, choices=planned.choices,
                                              left_behind=_left_behind(filler),
                                              required=planned.required, where=planned.where,
                                              filled=Filled(planned.questions, planned.answers, shown, _screenshot(page),
                                                            html=page_html(page)))
                        if isinstance(handoff, Blocked) or not (rehearse and on_pause(stopped, blocked)):
                            return stopped  # a bot block is never paused: Resume would only try again
                        # Resume: what Lisul put on the step it stopped on stays, as his answers.
                        planned.keep(getattr(filler, "resumed", lambda page: {})(page), getattr(filler, "paused", None))
                questions, answers, holds = planned.questions, planned.answers, list(planned.holds)
                behind = _left_behind(filler)
                holds = ([f"Not filled: {e}" for e in planned.unfilled] + holds
                         + [f"Not filled: {label} ({LEFT_BEHIND})" for label, _ in behind] + planned.to_tick
                         + [f"Verify: {EXTRA_ENTRY}: {entry}" for entry in getattr(filler, "extra_entries", None) or ()])
                if build.STUDENT:  # no Rescue: each field its Filler failed on is the student's, in Needs you (KAN-855)
                    behind += tuple(dict(planned.failed).items())  # once each, though a fill again failed it too
                filled = Filled(questions, answers, readback, _screenshot(page), html=page_html(page))
                # A search result the fill picked for an answer, worded the form's own way, is that answer: the
                # Pre-submit check takes the Filler's word for it ("Stony Brook University - SUNY", live: Airbnb).
                for name, wordings in getattr(filler, "picked", lambda answers, readback: {})(answers, readback).items():
                    planned.accepted[name] = tuple(dict.fromkeys((*planned.accepted.get(name, ()), *wordings)))
                problems = readback_problems(questions, answers, readback, planned.accepted)
                if problems and not replanned and attempt < attempts - 1:
                    # Perhaps a timing glitch, or the page words it its own way: Sonnet plans
                    # those answers again, and the form is filled once more in a fresh page.
                    replanned = True
                    if not planned.handoffs:  # a form Lisul finishes gets no Claude call
                        stuck.doing("Planning again the answers the page showed otherwise")
                        try:
                            with stuck.stoppable():
                                planned.answers = replan(claude, questions, answers, readback, planned.accepted,
                                                         posting, planned.text)
                        except stuck.Stopped:  # Resume: the answers stay as planned, and his from the page
                            go_on(page)
                        except UsageLimitHit as hit:  # the answers stay as planned
                            planned.without_ai(hit)
                    continue
                problems += _unasked(filler, page, questions)
                if planned.handoffs:  # filled but for what only Lisul may answer; no Claude call
                    checked = ["Pre-submit check failed. " + "; ".join(problems)] if problems else []
                    return Result(Status.HANDOFF, "; ".join(planned.handoffs + checked + planned.to_tick + [FILLED_BUT]), filled)
                holds += planned.unreviewed()
                on_verify(None)  # Verifying: the window shows it while the form is read back and checked
                found = []
                if problems:
                    holds.insert(0, "Pre-submit check failed. " + "; ".join(problems))
                else:
                    # Every answer is checked against his profile: a fact a rule answered from it (Sinhala,
                    # spoken: "Other" on Point72's list) is no fact "no source" holds.
                    drafted = bool(planned.drafted or planned.unbanked or planned.banked)
                    # His facts as the plan read them: a past application the Tracker holds is no wrong Yes (KAN-753).
                    sources = essays.sources(profile, planned.known(), facts=True,
                                              types=[e.plan.type for e in planned.written if e.plan], posting=posting) \
                        if planned.written or drafted else essays.profile_block(profile, posting)
                    reviewer = as_applicant(claude, profile)  # its reasons say the applicant's own pronouns
                    try:
                        found = review(reviewer, posting, questions, readback, sources, planned.text,
                                       planned.own(), private.self_id(profile))
                    except UsageLimitHit as hit:  # filled and not reviewed; a fix waiting for a second review goes (unfix)
                        planned.without_ai(hit)
                        found = Found(f"{one_line(q.label)}: not reviewed again" for q in questions if q.name in planned.trials)
                    found = backed_by_policies(found, questions, readback, profile, planned.text)
                    if self_fixed and attempt < attempts - 1 and planned.unfix(found):
                        continue  # a fix over a profile answer the next review still flags: the plan's answer again
                    if found and self_fixed < SELF_FIXES and attempt < attempts - 1:
                        # The review named the right answer for a wrong one (an internship start in a school's
                        # From), or the fix call gave one for a problem it named none for (Abridge's state, given
                        # as city, state and country): it is filled in its place, and the form filled and
                        # reviewed again, before Lisul sees it as ready. Only what Apply can't fix reaches him.
                        stuck.doing("Fixing the answers the Pre-submit review found wrong")

                        def asked(unfixed: list[str]) -> dict[str, str]:
                            try:
                                return ask_fix(reviewer, posting, questions, readback, unfixed, sources, planned.text,
                                               planned.own(), private.self_id(profile)).fixes
                            except UsageLimitHit as hit:  # what the review found stays, for the student to fix
                                planned.without_ai(hit)
                                return {}
                        fixes = _self_fixes(found, asked)
                        if planned.fix(fixes, readback, found, trial=self_fixed < 1):
                            self_fixed += 1
                            continue
                    holds += [f"Pre-submit review: {p}" for p in found]
                # For Repair requests: a field Claude filled for the Filler (apply.rescue) is its code's to fix.
                rescued = tuple(getattr(filler, "rescued", ()))
                verification = planned.verify(readback, found, rescued)
                on_verify(verification)
                if planned.approved is None:  # once Lisul approved it, he saw them: no flag holds it again
                    holds += [verify.PREFIX + f.line() for f in verification.needs
                              if f.kind not in (verify.READBACK, verify.REVIEW)]  # those two hold it already
                wrong = tuple(planned.unfilled + problems + found) + rescued
                if rehearse:  # on its last page, never submitted
                    holds += filter(None, [before_submit()])
                    return Result(Status.HELD, "; ".join(holds), filled, essay=planned.essay_cell, missing=planned.missing,
                                  choices=planned.choices, required=planned.required, where=planned.where, problems=wrong,
                                  verification=verification, left_behind=behind)
                if holds:
                    return Result(Status.HELD, "; ".join(holds), filled, essay=planned.essay_cell, problems=wrong,
                                  verification=verification)
                hold = before_submit()
                if hold:
                    return Result(Status.HELD, hold, filled, essay=planned.essay_cell, problems=rescued,
                                  verification=verification)
                try:
                    # A captcha after the click: Lisul does it, and the confirmation is waited for again.
                    with captcha.at_submit(lambda page: on_captcha(captcha.AT_SUBMIT, page,
                                                                   _company(planned.posting, filler))):
                        met = filler.submit(page)
                except Handoff as handoff:  # it may have gone: the Record shows where the click left the page
                    handoff = captcha.as_block(handoff, page, _company(planned.posting, filler), posting.url)
                    return _handed_off(handoff, filled=replace(filled, after_submit=_screenshot(page)))
                return Result(Status.SUBMITTED, filled=replace(filled, after_submit=_screenshot(page)),
                              bot_signals=tuple(met or ()), problems=rescued, verification=verification)


def _self_fixes(found: Found, ask: Callable[[list[str]], dict[str, str]]) -> dict[str, str]:
    """The answer to enter for each problem the review found, by the question as it named it: its own fixes, then
    the fix call's (`ask`) for each problem that names none of their questions."""
    fixes = dict(found.fixes)
    unfixed = [problem for problem in found if not any(question in problem for question in fixes)]
    if unfixed:
        fixes |= {question: answer for question, answer in ask(unfixed).items() if question not in fixes}
    return fixes


def _repeats(questions: Sequence[Question]) -> dict[str, set[str]]:
    """Each question's repeats in another section, by name: Oracle asks "<question>" and again "Application
    Questions: <question>", one label after a section's name and ": " the other's whole."""
    by_label: dict[str, set[str]] = {}
    labels = {one_line(q.label).casefold() for q in questions}
    for q in questions:
        label = one_line(q.label).casefold()
        _, _, rest = label.partition(": ")
        by_label.setdefault(rest if rest in labels else label, set()).add(q.name)
    return {name: same - {name} for same in by_label.values() if len(same) > 1 for name in same}


def _ticks(answer: str, options: Sequence[str]) -> list[str]:
    """The boxes of a group (`options`) a fix names, as the review writes them on one line ("Robotics Club",
    "Robotics Club, Hackathons"; Shield AI's on Ashby, live 2026-11-27, which no fix could change): each option
    named whole, in the group's order, when the fix names nothing else; else none."""
    rest, named = one_line(answer).casefold(), set()
    for option in sorted(options, key=len, reverse=True):  # "Other student groups" before "Other"
        if (said := one_line(option).casefold()) and re.search(rf"(?<!\w){re.escape(said)}(?!\w)", rest):
            rest = re.sub(rf"(?<!\w){re.escape(said)}(?!\w)", " ", rest)
            named.add(option)
    return [o for o in options if o in named] if not re.sub(r"[\s,;/&'\"“”.]|\band\b", "", rest) else []


def _narrows(answer: object, shown: object) -> bool:
    """Whether `answer` says only part of what the field shows, in its words ("New York" of "Riverton, New York,
    United States"): the same facts, fewer of them, so no fact the profile doesn't hold."""
    if not isinstance(answer, str):
        return False
    words = re.findall(r"\w+", answer.casefold())
    return bool(words) and isinstance(shown, str) and set(words) <= set(re.findall(r"\w+", shown.casefold()))


def _where(filler) -> str:
    """The step the form shows, for the tile ("'Application Questions'"), when its Filler names it; else "the form"."""
    step = getattr(filler, "step", "")
    return f"'{step}'" if step else "the form"


def _plan(planned: "_Planned", questions: list[Question], filler, page, go_on: Callable[[object], None],
          later: bool = False) -> "Result | None":
    """Plan the form's `questions`. A Resume pressed while Apply waits on Claude
    for them stops that wait (apply.stuck): they are Lisul's, as he left them on the page.
    `later`: their essays and short questions are written beside the fill (KAN-1055, `_Planned.add`)."""
    where = _where(filler)
    stuck.doing(f"Planning answers for {where}")
    try:
        with stuck.stoppable():
            return planned.add(questions, where, later)
    except stuck.Stopped:
        go_on(page)
        return None


PLACEHOLDER = re.compile(r"^\W*(select|choose|pick)\b.*|^\W*$")  # "Select...", or no words: not an option


def choices(question: Question) -> dict | None:
    """What a Missing fact offers to pick from, for the Inbox: {"kind": "select" or
    "multi_select", "options": [...]}; None for one answered in words, or whose
    options weren't read; {"kind": "file", "options": []} for one that takes a file."""
    if question.kind == "file":
        return {"kind": "file", "options": []}
    options = [o for o in question.options if not PLACEHOLDER.match(o.strip().lower())]
    return {"kind": question.kind, "options": options} if question.kind in ("select", "multi_select") and options else None


def _company(posting: Posting, filler) -> str:
    """The company the link names, else the one its open page names (Claude fill), else its known host's."""
    return posting.company or _names(filler)[0] or host_company(posting.url)


def _names(filler) -> tuple[str, str]:
    """The company and role the open page named (Claude fill), else none."""
    return getattr(filler, "names", None) or ("", "")


# Why a left-behind answer is not on the form (KAN-687).
LEFT_BEHIND = "its answer came after the form saved its step without it"


# An entry an old profile on the job site carried over that the fill couldn't delete (KAN-762): Lisul removes it.
EXTRA_ENTRY = "Remove this entry, which your profile doesn't list"


def _left_behind(filler) -> tuple[tuple[str, object], ...]:
    """The answers a Filler found no field for, since their step had gone by (ClaudeFill's `left_behind`)."""
    return tuple(getattr(filler, "left_behind", None) or ())


def _handed_off(handoff: Handoff, **more) -> Result:
    return Result(Status.HANDOFF, str(handoff), bot_signals=tuple(filter(None, [handoff.bot_signal])), **more)


def _unasked(filler, page, questions: list[Question]) -> list[str]:
    """The required fields on the filled page that the Question set missed, as
    a Pre-submit problem, from a Filler that can tell (one with `unasked`)."""
    missed = filler.unasked(page, questions) if hasattr(filler, "unasked") else []
    return [f"Required on the form but not in the Question set, so left empty: {', '.join(missed)}"] if missed else []


# A Pre-submit review's reason that rests on the applicant's profile ("the profile says Woodbury, NY and willing to
# relocate"), not on its own reading of the form.
# A reason that the answer contradicts another of the form's (its graduation date) rests on the profile too: the
# form's dates and education come from it (Honeywell's "Yes" to full time within 12 months, live 2026-11-27).
PROFILE_REASON = re.compile(r"\bprofile\b|\bcontradict", re.IGNORECASE)


def _flagged(q: Question, problems: Sequence[str]) -> list[str]:
    """The reasons `problems` ("<question>: why") give against `q`. A problem may instead open on the question in
    quotes, with no colon, and name its repeat under a section (Honeywell, live 2026-11-27: "'If you are currently
    enrolled...?' (and its 'Application Questions:' repeat) is answered Yes..."): then the whole problem is the
    reason, for the question and for its repeat ("Application Questions: If you are currently enrolled...?")."""
    label = one_line(q.label).casefold()
    section, _, base = label.partition(": ")
    reasons = []
    for p in problems:
        said = one_line(str(p))
        low = said.casefold()
        lead = next((lead for lead in (label, f"'{label}'", f'"{label}"') if low.startswith(f"{lead}:")), None)
        if lead is not None:
            reasons.append(said[len(lead) + 1:].strip())
        elif low.startswith((f"'{label}'", f'"{label}"')) or (
                base and low.startswith((f"'{base}'", f'"{base}"')) and f"{section}:" in low):
            reasons.append(said)
    return reasons


class _Ended(BaseException):
    """The Application ends while a step of its form waits on what WorkIt wrote for it (`_apply`'s `take`): `result`
    says how. Not an Exception, as stuck.LetGo, so no step of the Filler takes it for a failure and goes on."""

    def __init__(self, result: Result):
        super().__init__(result.reason)
        self.result = result


@dataclass
class _Writing:
    """A step's essays (`new`) and short questions (`to_draft`) WorkIt writes beside the fill (KAN-1055), with what
    `_Planned._settle` needs once they're written: the step's plan, the essays an earlier attempt wrote (`taken`) and
    the step's name."""

    pending: stuck.Pending
    planned: object  # fill_engine.Plan
    new: list[Question]
    taken: list
    to_draft: list[Question]
    where: str


class _Planned:
    """One Application's answers, planned as its form shows its questions:
    all at once, or a step at a time."""

    def __init__(self, posting, site, profile, claude, answered, approved, rehearse: bool, bank: AnswerBank, today: date,
                 on_files: Callable[[list[dict]], None] = lambda files: None,
                 on_missing: Callable[[tuple[str, ...], dict[str, dict], dict[str, bool], dict[str, str]], None] = lambda *heard: None):
        asking.ONLY_HERE.pop(posting.url, None)
        self._on_files, self._shown_files = on_files, None
        self._on_missing = on_missing
        self.posting, self._site, self.profile, self.claude = posting, site, profile, claude
        self._answered, self._approved = answered, approved
        self.approved = approved
        self._rehearse, self._bank, self._today = rehearse, bank, today
        self.scratch: Path | None = None  # where cover letters are written, while the form is filled
        self.missing: tuple[str, ...] = ()  # left blank, in a rehearsal
        self.choices: dict[str, dict] = {}  # the options of each of those that offers some, by question
        self.required: dict[str, bool] = {}  # whether its form requires each of those, by question
        self.where: dict[str, str] = {}  # each one's context line, by question (apply.asking), and its brief's lines
        self.briefs: dict[str, str] = {}  # the Recording brief of each link to a video he makes, by question ("" for none)
        self.found: dict[str, str] = {}  # what Apply already held for a field it would have asked, by name (asking.known)
        self.unfilled: list[str] = []  # why a rehearsal's Filler couldn't fill each answer it left out
        self.failed: list[tuple[str, object]] = []  # each of those fields, by its label, with its planned answer
        self._skipped: set[str] = set()
        self.left: set[str] = set()  # fields left blank on purpose: an N/A optional, a follow-up not called for
        self.lisuls: dict[str, object] = {}  # what Lisul put on a paused form's step before Resume, by name
        # Questions a Resume stopped Claude from answering, or AI was refused at the usage limit: Lisul's, on the page.
        self._yours: set[Question] = set()
        self.no_ai = False  # AI was refused at the usage limit (without_ai): the form isn't checked, or written, by it
        self.questions: list[Question] = []
        self.anyway = False  # Lisul pressed Fill it anyway: the Posting's text eligibility check is skipped
        self._answers: dict = {}
        self.accepted: dict[str, tuple[str, ...]] = {}  # other wordings Lisul accepts for an answer, by Question name
        self.blanks: dict[str, str] = {}  # fields the engine's plan leaves blank on purpose, by name: why
        self.attestations: dict[str, str] = {}  # attestations and signatures, by name: their wording, Lisul's to tick
        self.attested: dict[str, str] = {}  # attestations the plan answered from the profile's facts, by name: that fact
        self.filed: dict[str, str | None] = {}  # each bare date's Answer bank wording, by name (fill_engine.Plan.filed)
        self.sections: dict[str, str] = {}  # each bare date's section, by name (fill_engine.Plan.sections)
        self.fixes: dict[str, object] = {}  # the Pre-submit review's fixes, by name: no plan writes over them
        self.fixed: list[tuple[str, str, str]] = []  # (question, answer before, answer) of each, for Verifying to list
        self.trials: dict[str, object] = {}  # fixes over a profile answer, by name: the plan's answer, till reviewed again
        self.kept_blank: dict[str, str] = {}  # optional catch-all boxes Apply leaves blank on purpose, by name: why
        self.holds: list[str] = []
        self.handoffs: list[str] = []  # what Lisul must answer himself; the rest is still filled
        self.written: list[essays.Essay] = []
        self._writing: _Writing | None = None  # essays WorkIt writes beside the fill now (`add(later=True)`, KAN-1055)
        self._wrote: dict = {}  # what `_settle` put over the plan's answers (drafts, settled follow-ups, essays), by name
        self.unsettled: list[essays.Essay] = []  # what it wrote that no fill took before the fill ended (`drop`)
        self.drafted: list[essays.Draft] = []  # one-off answers Claude drafted, sent to the Answer bank
        self.unbanked: list[essays.Draft] = []  # Claude's answers to bare dates no section places: never banked
        self.roles: dict[str, str] = {}  # answers to "applying to other roles here?", by name (apply.other_roles)
        self.banked: list[Question] = []  # one-off questions the Answer bank answered
        self._asked: set[Question] = set()  # one-off questions sent to Claude to draft
        self.material: str | None = None  # the <company> block, read once the form has essays
        self.brief = ""  # the Company brief's facts: web text, so never searched for traps or bans as the material is
        self.text = ""  # the Posting description, read once before any Claude call
        self._posting_text: str | None = None  # the Posting's own text, when no description was read
        if approved is None and _is_target(posting, profile):
            self.holds.append(f"Target company: {posting.company}")

    @property
    def answers(self) -> dict:
        return self._answers

    @answers.setter
    def answers(self, answers: dict) -> None:
        # What Apply already held is the answer to a field it would have asked; the review's fix wins over the
        # plan; what Lisul put on the page wins over both.
        # An attestation is never Apply's to answer, from any of them: only what Lisul ticked himself (KAN-676).
        self._answers = {n: a for n, a in (answers | self.found | self.fixes).items() if n not in self.attestations} | self.lisuls
        self._keep_files()

    @property
    def to_tick(self) -> list[str]:
        """The Check before Submit lines for the attestations Lisul has not ticked on a paused step ("Yours to tick: ..."),
        then each the plan answered from his facts under attest_from_sources ("Attested from sources: ...")."""
        return [to_tick(wording) for name, wording in self.attestations.items() if name not in self.lisuls] + [
            attested_line(q.label, self.attested[q.name]) for q in self.questions  # KAN-761: listed for his check
            if q.name in self.attested and q.name in self._answers and q.name not in self.lisuls]

    def keep(self, values: dict, paused: dict | None = None) -> None:
        """Keep what Lisul put on a paused form before Resume (the Filler's
        `resumed`) as his answers: no plan, Claude or Filler writes over them,
        and a Missing fact he answered there waits on him no more. An
        attestation is his only once he ticked it himself: a tick other than
        what the page showed at the pause (`paused`, the Filler's read of it).
        Unread at the pause, or untouched, it stays on his list (KAN-676)."""
        by_name = {q.name: q for q in self.questions}
        values = {name: value for name, value in values.items()  # what Apply had put there itself stays Apply's
                  if (name not in self._answers or not shows(value, self._answers[name], self.accepted.get(name, ())))
                  and (name not in self.attestations or (paused is not None and name in paused and value != paused[name]
                                                         and ticked(value, by_name.get(name))))}
        if not values:
            return
        self.lisuls |= values
        self.answers = self._answers
        missing = [q for q in self.questions if q.label.strip() in self.missing]
        self._missing(missing, [a for a in self.missing if a.startswith(essays.ASK)])

    def _keep_files(self) -> None:
        """Copy each file the form is given to the Application's folder under
        SENT, and tell `on_files` when the list changed. WorkIt Auto Apply keeps
        no copy (W11): its window names each file by its own path, and WorkIt
        keeps the Sent resume by its id."""
        folder = sent_folder(self.posting.company, self.posting.id, self._today)
        files, taken = [], set()
        for q in self.questions:
            path = self._answers.get(q.name)
            if not isinstance(path, Path) or not path.is_file():
                continue
            if build.STUDENT:
                files.append({"label": one_line(q.label), "name": path.name, "path": str(path)})
                continue
            name = path.name if path.name not in taken else f"{len(taken) + 1}-{path.name}"
            taken.add(name)
            kept = folder / name
            try:
                folder.mkdir(parents=True, exist_ok=True)
                if not kept.is_file() or kept.read_bytes() != path.read_bytes():
                    shutil.copyfile(path, kept)
            except OSError:
                continue  # the form still gets its file; only the window's copy is missing
            files.append({"label": one_line(q.label), "name": path.name, "path": str(kept)})
        if files != self._shown_files:
            self._shown_files = files
            self._on_files(files)

    @property
    def essay_cell(self) -> str:
        return essays.as_cell(self.written) if self._approved is None else ""  # the Essay cell is Lisul's once held

    def add(self, questions: list[Question], where: str = "the form", later: bool = False) -> Result | None:
        """Plan the form again with `questions` added. A Result if the
        Application ends here: Not eligible or a Missing fact. A form with
        questions only Lisul may answer (an essay on a form that bans AI
        text, a video) is still filled, without Claude, and then handed off;
        so is one whose Posting description or Company material bans AI text
        or speaks to AI agents, which then never reaches Claude. A Resume
        pressed while Claude is asked (apply.stuck.Stopped) leaves the questions
        Claude had not answered to Lisul, and raises Stopped again.
        `later` (KAN-1055): WorkIt writes the essays and short questions on a
        helper thread (stuck.beside), and `answers` holds the rest, to fill
        now; `written_now` takes them once they're written."""
        if stop := self.written_now():  # what WorkIt still writes for the questions planned before: those first
            return stop
        posting, profile = self.posting, self.profile
        for q in questions:
            # A bare date's answer (From, To) is one section's: it is this form's alone, never kept by its wording.
            if q.label.strip() in self._answered and not context_free(q.label):
                remember(profile, posting, q, self._answered[q.label.strip()], self._bank)
        for asked, answer in self._answered.items():  # what an essay asked him: for this form alone, never saved
            if asked.startswith(essays.ASK):
                essays.tell(posting.url, asked, answer)
        self.questions = self.questions + list(questions)
        planned = plan(self.questions, posting, profile, self._bank, posting_text=self.posting_text,
                       employer_text=f"{self.text}\n{self.material or ''}", today=self._today)
        # A secret (a password the Filler types itself) is never Claude's to draft nor the Answer bank's to keep:
        # it stays blank in the plan (Answer optional questions too had sent an optional one to Claude).
        planned.drafts = [q for q in planned.drafts if not (SECRET.search(q.label) or SECRET.search(q.name))]
        self.banked = planned.banked
        self.accepted = planned.accepted
        self.blanks = planned.blanks
        self.attestations = planned.attestations
        self.attested = planned.attested
        self.filed, self.sections = planned.filed, planned.sections
        for q in self.questions:  # Lisul's answer to a bare date on this form, as he gave it
            if q.name in planned.filed and (given := self._answered.get(q.label.strip())) is not None:
                planned.answers[q.name] = given
                planned.missing = [m for m in planned.missing if m.name != q.name]
                planned.drafts = [d for d in planned.drafts if d.name != q.name]
        self._other_roles(planned)
        self._reviewed(planned)
        # KAN-1013: screener answers ("No" to a graduation question, say) no longer block the application.
        # The form offers "No" as an option; the user chose to apply; the system fills it and continues.
        if planned.handoffs:  # a form Lisul finishes gets no Claude call: its one-off questions are his too
            yours = [q for q in self.questions if q in planned.missing + planned.drafts]
            self.handoffs = planned.handoffs + [f"Answer '{q.label.strip()}' too"
                                                + (f" ({line})" if (line := asking.where(q, self.questions)) else "")
                                                for q in yours]
            self.answers = {n: a for n, a in planned.answers.items() if n not in self._skipped}
            return None
        if stop := self._missing(planned.missing + planned.optional):
            return stop
        # An optional catch-all box ("Additional information", "Anything else?") stays blank on purpose, always:
        # Claude never drafts it and Lisul is never asked it (Lisul, 2026-11-04). A required one is answered.
        self.kept_blank |= {q.name: CATCH_ALL_BLANK for q in planned.essays + planned.drafts if essays.catch_all(q)}
        done = {essay.question for essay in self.written}
        new = [q for q in planned.essays if q not in done and q not in self._yours and q.name not in self.kept_blank]
        # What an earlier attempt wrote before it failed (a Worker gone mid-fill): taken, not written again.
        taken = unsent.take(posting, new, self._today) if self._approved is None else []
        new = [q for q in new if q not in {e.question for e in taken}]
        to_draft = [q for q in planned.drafts if q not in self._asked and q.name not in self.kept_blank]
        if later and (new or to_draft):  # written beside the fill, which fills the rest now (KAN-1055)
            self._writing = _Writing(stuck.beside(lambda: self._write(planned, new, taken, to_draft, where, quiet=True)),
                                     planned, new, taken, to_draft, where)
            # `_settle`'s answers, less the ones being written: what WorkIt wrote for the steps before stays. Without
            # it, a fill that put those steps again left them blank, and its Readback cost a replan and a fill again.
            self.answers = {n: a for n, a in (planned.answers | self._wrote).items() if n not in self._skipped}
            return None
        try:
            wrote = self._write(planned, new, taken, to_draft, where)
        except stuck.Stopped:
            self._to_lisul(planned.answers, planned.missing, new + to_draft)
            raise
        except UsageLimitHit as hit:
            wrote = self._refused(hit, new, to_draft)
        if wrote is None:  # planned again, the material read with the posting: its essays are Lisul's
            return self.add([], where)
        return self._settle(planned, new, taken, to_draft, *wrote)

    @property
    def writing(self) -> bool:
        """Whether WorkIt writes this step's essays and short questions beside the fill now (`add(later=True)`)."""
        return self._writing is not None

    def writes(self, names: Collection[str]) -> bool:
        """Whether WorkIt writes any of the questions `names` beside the fill now."""
        writing = self._writing
        return writing is not None and any(q.name in names for q in writing.new + writing.to_draft)

    def written_now(self) -> Result | None:
        """Wait for the essays and short questions WorkIt writes beside the fill (`add(later=True)`), and plan the form
        with them, as `add` does once they're written: `answers` then holds them too. A Result if the Application
        ends here. A Resume pressed during the wait (stuck.Stopped) leaves them to Lisul, and raises Stopped again."""
        writing, self._writing = self._writing, None
        if writing is None:
            return None
        try:
            with stuck.waiting():  # Resume stops the wait: they are Lisul's
                wrote = writing.pending.take()
        except stuck.Stopped:
            self._to_lisul(writing.planned.answers, writing.planned.missing, writing.new + writing.to_draft)
            raise
        except UsageLimitHit as hit:
            wrote = self._refused(hit, writing.new, writing.to_draft)
        if wrote is None:
            return self.add([], writing.where)
        return self._settle(writing.planned, writing.new, writing.taken, writing.to_draft, *wrote)

    def drop(self) -> None:
        """The fill ended with essays still being written beside it: no one waits for them, and a WorkIt call out
        for them is hung up (stuck.Pending.drop). The essays already written (`unsettled`) are kept for the
        Application's next attempt, as `written` is, but for those the student took to write themselves."""
        writing, self._writing = self._writing, None
        if writing is not None and (wrote := writing.pending.drop()):
            self.unsettled = [e for e in writing.taken + wrote[0] if e.question.name not in stuck.yours()]

    def _write(self, planned, new: list[Question], taken: list, to_draft: list[Question], where: str,
               quiet: bool = False) -> tuple[list, list] | None:
        """WorkIt's essays (`new`) and short questions (`to_draft`) for this step, the company's pages read first for
        the essays: (written, drafted). None when those pages ban AI text or speak to AI agents: the form is planned
        again with them (`add`). `quiet` on a helper thread (KAN-1055): the tile's line stays the fill's."""
        posting, profile, name = self.posting, self.profile, self.posting.company or "the company"
        say = (lambda what: None) if quiet else stuck.doing
        ask = new if self._approved is None else []
        with stuck.writing(ask + to_draft):  # a row each in the student's window, with Write It Myself
            if (new or taken) and self.material is None:  # the review reads them, with the essays
                say(f"Reading {name}'s pages for an essay")
                self.material = company.gather(posting, new or [e.question for e in taken], self._site)
                if posting_ai_trap(self.material) or posting_bans_ai(self.material):
                    return None
                say(f"Researching {name} for an essay")
                self.brief = brief.brief(posting, self._site, self.claude, self._today, self.text, self.questions,
                                         self.profile.policy("research_budget") is True)
            given = planned.answers | {d.question.name: d.answer for d in self.drafted + self.unbanked}
            answered = {q: given[q.name] for q in self.questions if q.name in given}  # "the area you picked above"
            if not (ask or to_draft):
                return [], []
            say(f"Writing answers for {where}")
            return essays.answer(self.claude, posting, ask, to_draft, profile, self.known(), self.text,
                                 answered=answered, sections=self.sections, mine=self._bank.own_lines())

    def _refused(self, hit: UsageLimitHit, new: list[Question], to_draft: list[Question]) -> tuple[list, list]:
        """AI was refused at the usage limit while it wrote: each of these is theirs to write, listed as a Missing
        fact, and no AI is asked it again on this form."""
        self.without_ai(hit)
        self._yours |= set(new)
        asking.ONLY_HERE.setdefault(self.posting.url, set()).update(q.label.strip() for q in new + to_draft)
        return [], []

    def _settle(self, planned, new: list[Question], taken: list, to_draft: list[Question], written: list,
                drafted: list) -> Result | None:
        """Plan the form with what WorkIt wrote for it (`_write`): the holds, the Answer bank, the follow-ups it
        settles and the Missing facts. A Result if the Application ends here."""
        posting = self.posting
        # Write It Myself (KAN-1055): theirs to write in Needs you, for this form alone, whatever WorkIt wrote of it
        if yours := {q for q in new + to_draft if q.name in stuck.yours()}:
            self._yours |= yours
            asking.ONLY_HERE.setdefault(posting.url, set()).update(q.label.strip() for q in yours)
            written = [e for e in written if e.question not in yours]
            drafted = [d for d in drafted if d.question not in yours]
        written = taken + written
        if self._approved is not None:
            written = essays.from_cell(self._approved, new)
        self.written += written
        self._asked |= set(to_draft)
        for draft in drafted:
            if draft.needs_applicant:
                continue
            # A bare date no section places: drafted again each time, never banked. Any other draft goes to WorkIt,
            # whose rule alone decides whether it enters the bank (one about the company stays on this form, W11).
            if self.filed.get(draft.question.name, "") is None:
                self.unbanked.append(draft)
            else:
                self._bank.add(draft.question, draft.answer, posting.company, wording=self.wording(draft.question),
                               job_id=posting.job_id or None)
                self.drafted.append(draft)
        given = {d.question.name: d.answer for d in self.drafted + self.unbanked}
        # A follow-up to a question Claude just answered ("If yes, ...", answered No) that the answer doesn't call for.
        # One the engine held for that answer (Plan.waiting) is decided the same way: blank when not called for,
        # asked of Lisul with the form's own label when it is, and still waiting while its question is unanswered.
        waiting = [q for q in self.questions if q.name in planned.waiting]
        moot = {q: answer for q in planned.drafts + waiting
                for is_moot, answer in [not_called_for(q, self.questions, planned.answers | given)] if is_moot}
        called_for = [q for q in waiting if q not in moot and planned.waiting[q.name] in planned.answers | given]
        self.left |= {q.name for q in waiting if q not in moot and q not in called_for}
        answered = {d.question for d in self.drafted + self.unbanked} | set(moot) \
            | {q for q in planned.drafts if q.name in self.kept_blank}
        asks = [asked for essay in self.written if essay.plan for asked in essay.plan.asks]
        if stop := self._missing(planned.missing + planned.optional + [q for q in planned.drafts if q not in answered]
                                 + list(self._yours) + called_for, asks):
            return stop
        for essay in written:
            self.holds += self._holds(essay, essay.question in planned.high_stakes)
        for draft in self.drafted + self.unbanked:  # the hard guard on short answers too, at every level
            if isinstance(draft.answer, str) and (tools := essays.names_tools(draft.answer)):
                self.holds.append(f"'{one_line(draft.question.label)}' names {', '.join(tools)}, which says the "
                                  "application was automated")
        wrote = {d.question.name: d.answer for d in self.drafted + self.unbanked
                 if not left_blank(d.question, d.answer) and d.question not in moot}
        wrote |= {q.name: answer for q, answer in moot.items() if answer is not None}
        self.left |= {q.name for q in moot} | {d.question.name for d in self.drafted + self.unbanked
                                               if left_blank(d.question, d.answer)}
        for n, essay in enumerate(self.written):
            q = essay.question
            if not essay.text:
                continue
            if long := gates.over_cap(essay.text, q):
                if (hold := f"'{one_line(q.label)}' is left off the form: {long[0]}") not in self.holds:
                    self.holds.append(hold)  # never sent over its limit, Claude's or Lisul's
                continue
            if q.kind == "file":  # each in its own folder, so the employer still sees its own file name
                folder = self.scratch / str(n)
                folder.mkdir(exist_ok=True)
                wrote[q.name] = self._letter_file(essay.text, folder)
            else:
                wrote[q.name] = essay.text
        self._wrote = wrote
        self.answers = {name: answer for name, answer in (planned.answers | wrote).items() if name not in self._skipped}
        return None

    def _other_roles(self, planned) -> None:
        """Answer each question whether Lisul applies to other roles at this company in code, from his Tracker
        and the company's job board (apply.other_roles), once: never Claude's to write, never his to answer
        (Strava, 2026-11-26), and never banked, since it is true of this company only."""
        if new := [q for q in self.questions if q.name not in self.roles and other_roles.asks(q, self.posting.company)]:
            board = other_roles.openings(self.posting, self._site)
            found = other_roles.others(self.posting, board)
            for q in new:
                if (text := other_roles.answer(q, self.posting, found, board, self.profile,
                                               self.text or self.posting_text())) is not None:
                    self.roles[q.name] = text
        if not self.roles:
            return
        planned.answers.update(self.roles)
        for part in ("essays", "drafts", "missing", "optional", "high_stakes", "banked"):
            setattr(planned, part, [q for q in getattr(planned, part) if q.name not in self.roles])
        planned.waiting = {name: on for name, on in planned.waiting.items() if name not in self.roles}

    def _reviewed(self, planned) -> None:
        """Fill each question Lisul's reviewed Answer bank entry answers (apply.answer_bank.AnswerBank.reviewed, its
        "(<company> only)" form first) with that answer, over any rule, draft, essay or other-roles answer: Strava's
        "(strava only)" entry was ignored on refill and the textarea drafted again (2026-11-26). Never an
        attestation, a file, a secret, nor a choice none of whose options is the answer."""
        for q in self.questions:
            wording = None if q.name in self.filed and self.filed[q.name] is None else self.wording(q)  # a bare date no section places
            if (not wording or q.kind == "file" or q.name in planned.attestations or SECRET.search(q.label)
                    or not (entry := self._bank.reviewed(wording, self.posting.company)) or entry.none):
                continue
            answer = entry.answer
            picked = answer if isinstance(answer, list) else [answer]
            if (q.options and not all(a in q.options for a in picked)) or isinstance(answer, list) != (q.kind == "multi_select"):
                continue
            planned.answers[q.name] = answer
            self.roles.pop(q.name, None)
            if q not in planned.banked:
                planned.banked.append(q)
            for part in ("essays", "drafts", "missing", "optional", "high_stakes"):
                setattr(planned, part, [m for m in getattr(planned, part) if m.name != q.name])
            planned.waiting.pop(q.name, None)

    def without_ai(self, hit: UsageLimitHit) -> None:
        """AI was refused at the usage limit. A rehearsal goes on without it: the engine's answers stay, the rest are
        the student's, and nothing is reviewed, so Auto-submit never sends the form and the window says so (`no_ai`).
        A live run submits by itself: it raises, and pauses till the reset."""
        if not self._rehearse:
            raise hit
        self.no_ai = True

    def _to_lisul(self, answers: dict, missing: list[Question], questions: list[Question]) -> None:
        """A Resume stopped Claude before it answered `questions`: they are
        Lisul's, as he fills them on the page, and listed as Missing facts till
        he does; the plan's other answers, and Claude's from before, stay."""
        self._yours |= set(questions)
        self._asked |= set(questions)
        before = {n: a for n, a in self._answers.items() if n not in answers}
        self.answers = {n: a for n, a in (answers | before).items() if n not in self._skipped}
        self._missing(missing + list(self._yours))

    def verify(self, readback: dict, review: list[str], rescued: tuple[str, ...]) -> "verify.Verification":
        """Verify the filled form (apply.verify), with the Pre-submit review's findings and what Claude guessed."""
        guessed = [(one_line(d.question.label), d.shown) for d in self.drafted + self.unbanked
                   if d.question.name not in self.fixes] \
            + [(question, f"{answer} (the Pre-submit review's fix, filled in place of the plan's)")
               for question, _, answer in self.fixed] \
            + [(str(r).split(":", 1)[0], "filled by Claude for the Filler (a Rescue)") for r in rescued]
        return verify.check(
            self.questions, self.answers, readback, self.profile, self.posting, asked=self.missing,
            left=self.left | self._skipped, blanks=self.blanks | self.kept_blank, accepted=self.accepted, today=self._today, guessed=guessed, review=review,
            essays={e.question.name: e.text for e in self.written if e.text},
            allowed=essays.sources(self.profile, self.known(), facts=True, employer=self.posting.company), posting_text=self.text,
            dismissed=verify.dismissed(self.posting.id))

    def _letter_file(self, text: str, folder: Path) -> Path:
        """An essay asked as an upload, as the PDF cover letter; as plain text
        when Chrome can't print one, so the form still gets the letter."""
        path = folder / cover_letter.file_name(self.profile)
        try:
            cover_letter.pdf(text, self.posting, self.profile, path, self._today)
        except (OSError, RuntimeError, subprocess.SubprocessError):
            path = path.with_suffix(".txt")
            path.write_text(text, encoding="utf-8")
        return path

    def own(self) -> set[str]:
        """The questions the form took Lisul's own Answer bank answer for."""
        return {q.name for q in self.banked if self._bank.reviewed(self.wording(q), self.posting.company)
                or ((entry := self._bank.get(self.wording(q))) and entry.own)}

    def wording(self, q: Question) -> str:
        """The wording the Answer bank files `q`'s answer under: a bare date's section and label, else its label."""
        return self.filed.get(q.name) or q.label

    def fix(self, fixes: dict[str, str], readback: dict, problems: Sequence[str] = (), trial: bool = False) -> bool:
        """Fill the Pre-submit review's `fixes` (its right answer, by the question's label on one line) in
        place of Claude's guesses: its drafts, and its earlier drafts the Answer bank answered with. Never over
        an answer the plan took from the profile (General Motors' degree, live: the review called "Bachelor
        Degree" wrong), Lisul's own answer (on the page or in the Answer bank), an essay, a file or a secret,
        nor an answer that isn't one of the question's options. So no plan writes over them, and a draft it
        fixes leaves the Answer bank: the bank never keeps an answer known wrong. True if any answer changed.
        A fix that only narrows a profile answer (worker._narrows: Abridge's "New York" for the city, state and
        country its state question was given) states no new fact, so it is filled over the profile's too.
        A legal or eligibility question (verify.LEGAL: U.S. Person, work authorization, age...) is the one
        exception to the profile's: the review read it against the profile and found it wrong (Saronic's U.S.
        Person "No", live), so its fix, one of the question's options, is filled there too, and reviewed again.
        With `trial` (a fill and a review still to come), so is a fix over another choice the plan took from the
        profile, when the review's reason for it (in `problems`, "<question>: why") rests on the profile: Pylon's
        "SF / Bay Area" for a home in New York the profile will move from, CesiumAstro's GPA 3.8 for 3.86. It is
        kept only if the second review passes it (`unfix`)."""
        own, essays_asked = self.own(), {e.question.name for e in self.written}
        guessed = {d.question.name for d in self.drafted + self.unbanked} | {q.name for q in self.banked if q.name not in own}
        legal = {q.name for q in self.questions if q.options and verify.LEGAL.search(q.label) and q.name not in own}
        backed = {q.name for q in self.questions if trial and q.options and q.name not in own | guessed | legal
                  and any(PROFILE_REASON.search(why) for why in _flagged(q, problems))}
        repeats = _repeats(self.questions)

        def kept(q: Question, answer: object) -> bool:  # an answer no fix may change, or a fix not to take
            return (answer is None or q.kind == "file" or q.name in self.lisuls or q.name in own
                    or q.name in self.attestations or q.name in self.attested
                    or q.name in essays_asked or SECRET.search(q.label) or SECRET.search(q.name)
                    or (q.options and isinstance(answer, str) and answer not in q.options)
                    or shows(readback.get(q.name, ""), answer))

        changed = False
        for q in self.questions:
            answer: object = fixes.get(one_line(q.label))
            if q.kind == "multi_select" and isinstance(answer, str):  # a group of boxes: the ones the fix names
                answer = _ticks(answer, q.options) or None
            if kept(q, answer) or (q.name not in guessed | legal | backed and not _narrows(answer, readback.get(q.name))):
                continue
            changed |= self._take(q, answer, trial=q.name in backed - legal)
        for q in self.questions:
            # Its repeat in another section (Oracle's "Application Questions: <question>") takes the same fix, so the
            # form never says both (Honeywell, live 2026-11-27: the review fixed one, then held the form for the other).
            taken = [(self.fixes[o], o in self.trials) for o in repeats.get(q.name, ()) if o in self.fixes]
            if taken and q.name not in self.fixes and not kept(q, taken[0][0]):
                changed |= self._take(q, taken[0][0], trial=taken[0][1])
        if changed:
            self.answers = self._answers
        return changed

    def _take(self, q: Question, answer: object, trial: bool) -> bool:
        """Fill the fix `answer` for `q` (see fix); with `trial`, kept only if the next review passes it (unfix)."""
        for draft in [d for d in self.drafted if d.question.name == q.name]:
            self._bank.drop_draft(self.wording(q))  # the model's draft only: the student's own answer stays (W11)
            self.drafted.remove(draft)
        self.fixed.append((one_line(q.label), as_text(self._answers.get(q.name)), as_text(answer)))
        if trial:
            self.trials[q.name] = self._answers.get(q.name)
        self.fixes[q.name] = answer
        return True

    def unfix(self, problems: Sequence[str]) -> bool:
        """Undo each trial fix over a profile answer (`fix`) the second review still flags in `problems`: the
        plan's answer is filled again, and the review's problem stays for Lisul. True if any was undone."""
        flagged = {q.name for q in self.questions if q.name in self.trials and _flagged(q, problems)}
        repeats = _repeats(self.questions)
        undone = [q for q in self.questions if q.name in self.trials
                  and (q.name in flagged or flagged & repeats.get(q.name, set()))]  # a repeat with its question
        for q in undone:
            self.fixes.pop(q.name)
            self.fixed = [f for f in self.fixed if f[0] != one_line(q.label)]
            self._answers[q.name] = self.trials.pop(q.name)
        self.trials.clear()  # the rest passed the second review: kept
        if undone:
            self.answers = self._answers
        return bool(undone)

    def listed(self) -> list[dict]:
        """Each answer the form is filled with, in form order, as the student page's "What we filled" lists it:
        {question, answer, from (PROFILE, SAVED or WRITTEN), kind, topic}. Never a secret (a job-site password Apply
        made), a blank, or a file's path: a file is named only."""
        own, banked = self.own(), {q.name for q in self.banked}
        written = {e.question.name for e in self.written} | {d.question.name for d in self.drafted + self.unbanked}
        rows = []
        for q in self.questions:
            answer = as_text(self._answers.get(q.name))
            if not answer.strip() or SECRET.search(q.label) or SECRET.search(q.name):
                continue
            yours = q.name in self.lisuls or q.name in own or q.name in self.found or q.label.strip() in self._answered
            source = SAVED if q.name in self.lisuls else WRITTEN if q.name in self.fixes else SAVED if yours \
                else WRITTEN if q.name in written or q.name in banked else PROFILE
            rows.append({"question": one_line(q.label), "answer": answer, "from": source, "kind": q.kind, "topic": topic(q)})
        return rows

    def unreviewed(self) -> list[str]:
        """Why the Answer bank answers the form took that no one has reviewed hold the Application, under the
        unreviewed_answers policy: `use` (the default) fills them at once and holds nothing; `hold` holds the
        Application until each is reviewed in the Answers tab. Never an approved Hold."""
        if self.profile.policy("unreviewed_answers") != "hold" or self._approved is not None:
            return []
        waiting = [entry for q in self.banked if q.name in self.answers
                   if (entry := self._bank.get(self.wording(q))) and not entry.own]
        return [f"'{one_line(e.question)}': an answer that waits for your review: review it in the Answers tab"
                for e in waiting]

    def known(self) -> str:
        """What the essays know of the company: the Company material, with the Company brief in it."""
        return company.with_source(self.material or "", brief.SOURCE, self.brief)

    def posting_text(self) -> str:
        """The Posting's own text, read once; "" when it can't be read."""
        if self.text:
            return self.text
        if self._posting_text is None:
            try:
                self._posting_text = company.description(self.posting, self._site)
            except Exception:
                self._posting_text = ""
        return self._posting_text

    def _missing(self, missing: list[Question], asks: list[str] = ()) -> Result | None:
        """A Missing fact Result for the first required one of `missing`, in
        form order, then of `asks` (what an essay asks Lisul for,
        apply.essays.ASK); a rehearsal lists them all instead and goes on. An
        optional one is never asked: no fact of his is behind it, so it is left blank (Lisul, 2026-11-26),
        unless a Resume stopped Claude from answering it on the page. A question Apply already
        holds the answer to (apply.asking.known) never reaches him: a text
        field gets that answer, and an ask is dropped. Each one asked has its
        context line (apply.asking): its step, the question it follows and its
        pair, or the essay it is for."""
        missing, was = [q for q in self.questions if q in missing and q.name not in self.lisuls], self.missing
        # An optional one he hasn't been told about (an "If you chose ..." follow-up, a draft Claude can't write from his
        # facts) never interrupts him: it is left blank, as a planned one is.
        unasked = {q.name for q in missing if not q.required and q not in self._yours}
        if unasked:
            self.left |= unasked
            missing = [q for q in missing if q.name not in unasked]
        found = {q.name: asking.value(facts) for q in missing if q.kind in ("text", "textarea") and q.name not in self.found
                 and (facts := asking.known(q.label, self.profile, self._bank, self.posting.company))}
        if found:
            self.found |= found
            self.answers = self._answers
        missing = [q for q in missing if q.name not in self.found]
        asks = [asked for asked in asks if not asking.known(asked, self.profile, self._bank, self.posting.company)]
        self.missing = tuple(dict.fromkeys([*(q.label.strip() for q in missing), *asks]))
        self.choices = {q.label.strip(): offered for q in missing if (offered := choices(q))}
        # The form's own required flag, for what an essay asks him too: its essay's (Saronic's optional
        # follow-up showed Required, live 2026-11-04).
        essay_of = {asked: e.question for e in self.written if e.plan for asked in e.plan.asks}
        self.required = {q.label.strip(): q.required for q in missing} \
            | {asked: essay_of[asked].required if asked in essay_of else True for asked in asks}
        self.where = {q.label.strip(): line for q in missing if (line := asking.where(q, self.questions))} \
            | {asked: asking.for_essay(essay_of[asked]) for asked in asks if asked in essay_of}
        for q in missing:  # a video he records for prompts the Posting lists: what to say, under its line
            if shown := self._brief(q):
                self.where[q.label.strip()] = "\n".join(filter(None, [self.where.get(q.label.strip(), ""), shown]))
        if self._rehearse and self.missing != was:
            self._on_missing(self.missing, self.choices, self.required, self.where)
        # Only a required one stops a run; what an optional essay asks him is listed, and the form goes on.
        if (stops := [asked for asked in self.missing if self.required.get(asked, True)]) and not self._rehearse:
            question = stops[0]
            where = self.where.get(question, "")
            line = asking.first_line(where)  # a Recording brief's lines stay out of the Tracker reason
            return Result(Status.MISSING_FACT, f"Missing fact: {question}" + (f"; {asking.IN}{line}" if line else ""),
                          missing_fact=question,
                          choices={question: self.choices[question]} if question in self.choices else {},
                          required={question: self.required[question]}, where={question: where} if where else {})
        return None

    def _brief(self, q: Question) -> str:
        """The Recording brief's lines for a link to a video or submission Lisul makes (apply.recording), written
        once per question; "" for any other question, or one whose Posting lists no prompts for it."""
        label = q.label.strip()
        if label not in self.briefs:
            made = asking.to_make(q) in ("video", "submission")
            try:
                found = made and recording.brief(self.claude, self.posting, q, self.profile, self.text or self.posting_text())
            except UsageLimitHit as hit:
                self.without_ai(hit)
                found = None
            self.briefs[label] = found.shown() if found else ""
        return self.briefs[label]

    def skip(self, error: FillError) -> bool:
        """Drop the answer a Filler couldn't fill, named first in its error
        ("<field>: why"), so the rest can be filled. False if it names none."""
        field = str(error).split(":", 1)[0].strip()
        q = next((q for q in self.questions if field in (q.name, q.label.strip())), None)
        if q is None or q.name not in self.answers:
            return False
        self._skipped.add(q.name)
        self.failed.append((q.label.strip(), self.answers[q.name]))
        self.answers = {n: a for n, a in self.answers.items() if n != q.name}
        self.unfilled.append(str(error))
        return True

    def _holds(self, essay: "essays.Essay", high_stakes: bool) -> list[str]:
        q = essay.question
        if not essay.text and essay.plan and essay.plan.asks:
            asked = "; ".join(a.removeprefix(essays.ASK) for a in essay.plan.asks)
            return [f"'{one_line(q.label)}' is written once you answer: {asked}"]
        if not essay.text:
            writer = "Claude wrote" if self._approved is None else "The approved Essay column has"
            return [f"{writer} nothing for '{one_line(q.label)}'"]
        holds = []
        # Lifted with hold_high_stakes_essays: false (the Safety level's full_auto); the truth checks below still hold it.
        if high_stakes and self._approved is None and self.profile.policy("hold_high_stakes_essays") is not False:
            holds.append(f"High-stakes essay: '{one_line(q.label)}'")
        if essay.needs_applicant:
            holds.append(f"'{one_line(q.label)}' needs your input beyond the Story bank")
        if essay.unsupported:
            holds.append(f"'{one_line(q.label)}' states {', '.join(essay.unsupported)}, which no source backs")
        if essay.claims:  # the truth check: held for Lisul to read, never cut or rewritten here
            holds.append(f"'{one_line(q.label)}' claims what no source backs: {'; '.join(essay.claims)}")
        if essay.sensitive:  # for Lisul to look at: an essay may mean to say it, so it is never cut here
            holds.append(f"'{one_line(q.label)}' may share something private: {'; '.join(essay.sensitive)}")
        if tools := essays.names_tools(essay.text):  # a hard guard: no Safety level lifts it
            holds.append(f"'{one_line(q.label)}' names {', '.join(tools)}, which says the application was automated")
        if essay.giveaways:
            said = ", ".join(f"'{words}'" for words in essay.giveaways)
            holds.append(f"'{one_line(q.label)}' gives away how it was written ({said}), even drafted again")
        # A number or a name no source backs is said once, above, not again as a failed gate.
        named = " ".join(essay.claims)
        if failed := [f for f in essay.failed
                      if not (f.startswith(UNTRACED_NUMBER) and f.removeprefix(UNTRACED_NUMBER) in essay.unsupported)
                      and not (f.startswith(UNTRACED_NAME) and f'"{f.removeprefix(UNTRACED_NAME)}"' in named)]:
            holds.append(f"'{one_line(q.label)}' fails its checks: {'; '.join(failed)}")
        return holds


def named(posting: Posting, result: Result) -> Posting:
    """The Posting, with the company and role its form's page named where
    its link named neither (a Request on a job system with no Filler)."""
    company, title = result.named
    return replace(posting, company=posting.company or company or host_company(posting.url),
                   title=posting.title or title)


def _screenshot(page) -> bytes:
    """The filled form, or the page its submit led to, for its Record: the whole page, else what the window
    shows, else none. A capture that hangs (seen live, while another client
    screenshotted the page) never costs the Application. A page in a Worker's
    own window gets only what the window shows: a whole-page capture lays the
    form out at full length in the window Lisul is watching (live, four such
    windows went blank as their forms were filled, and every capture hung)."""
    whole = [] if browsers.headed(page) else [{"full_page": True, "timeout": 15_000}]
    for options in (*whole, {"timeout": 15_000}):
        try:
            return page.screenshot(**options)
        except Exception:
            continue
    return b""


def page_html(page) -> str:
    """The page's HTML for its Record, from a plain Worker's page (KAN-611); "" from any other page,
    or one that can't be read."""
    record_html = getattr(page, "record_html", None)
    if record_html is None:
        return ""
    try:
        return record_html()
    except Exception:
        return ""


def _is_target(posting: Posting, profile: ApplicantProfile) -> bool:
    return any(is_company(posting.company, name) for name in profile.policy("target_companies") or [])
