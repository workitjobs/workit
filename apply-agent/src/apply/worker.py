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
from collections.abc import Callable, Collection, Iterable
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
    sent_capture,
    stuck,
    unsent,
    verify,
)
from apply.adapters import Claude, JobSite, UsageLimitHit
from apply.answer_bank import AnswerBank
from apply.applicant import as_applicant
from apply.fill_engine import (
    asks_for,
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
from apply.presubmit import backed_by_policies, copied, replan, review
from apply.profile import ApplicantProfile
from apply.records import SECRET, Filled
from apply.send_click import ATTEST

SENT = HOME / "sent"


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
# On the form, but not from Apply: the job system put it there (from the resume it read), or the student did.
NOT_OURS = "form"
# No fact of the student's is behind it: the profile doesn't say, so the engine gave an optional Yes/No its No.
GUESSED = "guessed"
# The answers a student most needs to glance at before Submit, by the question's words (`topic`): legal and
# eligibility (verify.LEGAL), demographic (EEO), school and graduation, and pay.
EEO = re.compile(r"\bgender\b|\bsex\b|\brace\b|ethnic|hispanic|latin[oax]|veteran|disabilit|sexual orientation"
                 r"|\blgbt|transgender|pronoun", re.IGNORECASE)
# The profile's facts that settle whether a student may be hired at all.
ELIGIBILITY = ("work_authorization.", "identity.age_18_or_over", "screeners.felony", "screeners.non_compete")
SCHOOL = re.compile(r"graduat|\bdegree\b|\bschool\b|universit|college|\bmajor\b|\bgpa\b|education", re.IGNORECASE)


def topic(question: Question, fact: str = "") -> str:
    """What of an answer the student most needs to check: "legal", "work" (where and when they can work: a move, on-site
    days, hours, dates), "eeo", "school", "pay" or "file"; "" else. `fact` is the profile's fact the engine answers it
    from (fill_engine.asks_for): a legal or work answer can end the application, so it is told by what the engine
    knows it asks, never by more words of ours (KAN-860)."""
    label = question.label
    if verify.LEGAL.search(label) or fact.startswith(ELIGIBILITY):
        return "legal"
    if fact.startswith("logistics."):
        return "work"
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


def with_answer(listed: Iterable[dict], questions: Iterable[Question], label: str, answer: object,
                posting: Posting) -> tuple[dict, ...]:
    """`listed` (_Planned.listed) once the field labelled `label` holds the student's own `answer`, given on the held
    form or in the window: its row is theirs, in the form's order. It was missing from "What we filled" (KAN-860)."""
    order = {one_line(q.label): at for at, q in reversed(list(enumerate(questions)))}
    q = next((q for q in questions if q.label.strip() == label.strip()), None)
    said = as_text(answer)
    if q is None or not said.strip() or SECRET.search(q.label) or SECRET.search(q.name):
        return tuple(listed)
    row = {"question": one_line(q.label), "answer": said, "from": SAVED, "kind": q.kind,
           "topic": topic(q, asks_for(q, posting))}
    return tuple(sorted([r for r in listed if r["question"] != row["question"]] + [row],
                        key=lambda r: order.get(r["question"], len(order))))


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

    def drafted_note(self) -> str:
        """The drafts, as the Tracker row and the Record list them."""
        return "Claude drafted: " + "; ".join(f"{q} → {a}" for q, a in self.drafted) if self.drafted else ""


@dataclass(frozen=True)
class Remembered:
    """One answer of a form's memory (FormMemory), exactly as it goes on the form."""

    answer: str | list[str]
    theirs: bool = False  # the student typed it on the page; else the AI wrote it
    essay: "essays.Essay | None" = None  # an AI essay's own checks, so its flags come back with no model call


class FormMemory:
    """One open form's answers, by question key (its field's name and its label on one line), each exactly as it
    goes on the form, kept in Apply's memory while the form is open, never on disk (KAN-774). The rehearsal makes
    one for each form and gives it to each fill of that form, in whichever Chrome fills it: Fill again, and the fill
    after its Chrome closed mid-fill. That fill types each answer again and asks no model to write any of them:

    - what the AI wrote (an essay, a draft), as the page took it (`took`: a replan's wording), and as Regenerate
      wrote it again (`rewrote`). An answer the page did not take stays as it was, and the read-back flags it again;
    - what the student typed on the held page, read as they press Resume or Fill again (`typed`), which wins over
      the AI's;
    - the last Pre-submit review's problems (`problems`), shown again with no review until a model writes again.

    An answer is taken only where its field asks the same question now. The profile's and the Answer bank's answers
    are not kept: code plans them again, so a fix there reaches the form, unless the student typed over one. A
    flag never has an answer written again: it is typed as it was, and flagged again for the student."""

    def __init__(self):
        self._answers: dict[tuple[str, str], Remembered] = {}
        self.problems: list[str] | None = None  # the last review's problems; None: a model wrote since, or none ran

    def _get(self, q: Question) -> Remembered | None:
        return self._answers.get((q.name, one_line(q.label)))

    def essay(self, q: Question) -> "essays.Essay | None":
        """The AI's essay for `q`, as the form had it."""
        kept = self._get(q)
        return replace(kept.essay, question=q, text=kept.answer) if kept and kept.essay and not kept.theirs else None

    def draft(self, q: Question) -> "essays.Draft | None":
        """The AI's draft for `q`, as the form had it, while it is still one of the question's options."""
        kept = self._get(q)
        if kept is None or kept.theirs or kept.essay is not None:
            return None
        picked = kept.answer if isinstance(kept.answer, list) else [kept.answer]
        if q.options and not all(a in q.options for a in picked):
            return None
        return essays.Draft(q, kept.answer)

    def theirs(self, questions: list[Question]) -> dict[str, str | list[str]]:
        """What the student typed for each of `questions`, by field name."""
        return {q.name: kept.answer for q in questions if (kept := self._get(q)) and kept.theirs}

    def wrote(self, written: list["essays.Essay"], drafted: list["essays.Draft"]) -> None:
        """What the AI just wrote. Never over the student's own answer."""
        new = {e.question: Remembered(e.text, essay=e) for e in written if e.text}
        new |= {d.question: Remembered(d.answer) for d in drafted if not d.needs_applicant}
        for q, kept in new.items():
            if not ((old := self._get(q)) and old.theirs):
                self._answers[(q.name, one_line(q.label))] = kept

    def rewrote(self, q: Question, text: str, essay: "essays.Essay | None" = None) -> None:
        """Regenerate wrote `q`'s answer again (apply.regenerate), and put it on the page: the next fill types it."""
        self._answers[(q.name, one_line(q.label))] = Remembered(text, essay=essay)
        self.problems = None  # no review read it

    def took(self, q: Question, answer: str | list[str]) -> None:
        """The page shows the AI's answer to `q` as `answer` (a replan's wording): the next fill types it that way."""
        if (kept := self._get(q)) and not kept.theirs:
            self._answers[(q.name, one_line(q.label))] = replace(kept, answer=answer)

    def ai(self, q: Question) -> bool:
        """Whether the form's answer to `q` is the AI's, kept here."""
        return bool((kept := self._get(q)) and not kept.theirs)

    def mine(self, q: Question, answer: object) -> None:
        """The student put `answer` on the form for `q`: the next fill types it, and the AI writes nothing over it.
        Never a file (each fill gives the form its files again), nor an attestation, which stays theirs to tick."""
        if q.kind != "file" and not ATTEST.search(q.label):
            self._answers[(q.name, one_line(q.label))] = Remembered(answer, theirs=True)

    def typed(self, questions: list[Question], now: dict[str, object], before: dict[str, object],
              readback: dict[str, object], same_document: bool = False) -> None:
        """Keep what the student typed on the held form: each of `questions` whose field's value `now` differs
        from what the page showed as Apply handed it over (`before`), else from what the fill read back. A field
        whose earlier value is unknown (a step the fill never reached, a fill that failed first) is never theirs:
        the page may show what the job site kept, and typing it again would only repeat it. Nor is the AI's own
        answer, which Regenerate put on the page after the hand-over (KAN-693). A blank is theirs only where they
        cleared an answer the page showed as Apply handed it over, in the page's document Apply handed over
        (`same_document`), on a form that still shows another such answer. A page the student reloaded, or the
        site loaded anew, reads blank where it kept nothing, though it may keep a field or two (a default, an
        email from the account); one the site reset in place reads blank everywhere. Blanks kept from either
        would leave the form empty on every Fill again."""
        shown = any(then not in (None, "", []) and now.get(name) == then for name, then in before.items())
        for q in questions:
            value = _picks(q, now.get(q.name))
            blank = value in ("", [])
            if value is None or blank and not (same_document and shown):
                continue
            if (kept := self._get(q)) and not kept.theirs and shows(value, kept.answer):
                continue
            if q.name in before:
                then = _picks(q, before[q.name])
            elif q.name in readback and not blank:  # a step's field the site may not have kept
                then = _picks(q, readback[q.name])
            else:
                continue
            if value == then or blank and then in (None, "", []) \
                    or not blank and then not in (None, "", []) and shows(value, then):
                continue
            self.mine(q, value)


def _picks(q: Question, value: object) -> object:
    """A multi-select's value as the list of its picks: the page reads it as one string, "; " between picks
    (on_page.FIELD), and a Filler fills a list. Any other value as it is."""
    if q.kind == "multi_select" and isinstance(value, str):
        return [pick for pick in value.split("; ") if pick]
    return value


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
    memory: FormMemory | None = None,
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
    (the Filler's `resumed`) are kept, as a Resume keeps Lisul's, so the form comes back as it was.
    `memory` is this form's answers from its earlier fills (FormMemory): the AI's are taken, never written again,
    and the student's win over them."""
    planned = _Planned(posting, site, profile, claude, answered or {}, approved, rehearse, bank or AnswerBank(),
                       today or date.today(), on_files, on_missing, memory=memory)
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
        result.listed = tuple(planned.listed())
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

    def __init__(self, filler, from_posting: bool = False):
        self._blocked = None if from_posting else getattr(filler, "resume_blocked", None)
        self._filler = filler

    def from_posting(self) -> "ResumeCheck":
        """The check for a pause before the form's questions were read: Resume reads them again from the
        Posting, which opens the application wherever he left the page (a job page, an account home), so no
        page blocks it. Any job system."""
        return ResumeCheck(self._filler, from_posting=True)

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
                if isinstance(handoff, Blocked) or not (rehearse and on_pause(_handed_off(handoff, named=_names(filler)),
                                                                           blocked.from_posting())):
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
        # A fill again after a readback mismatch, once. The Pre-submit review runs once, and what it finds is the
        # student's: Apply no longer fills its fixes and reviews again (KAN-774: up to three reviews and two fix
        # calls a form).
        replanned = False
        attempts = 2  # the first fill and the replan's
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
                            if planned.memory is not None:  # what they typed on the held form (Resume, Fill again)
                                planned.keep(planned.memory.theirs(planned.questions))
                            with stuck.by_step(take):
                                readback = filler.fill(page, planned.questions, planned.answers)
                            if planned.writing:  # filled, but for the answers WorkIt writes beside it (KAN-1055)
                                filled_now, resumed = dict(planned.answers), False
                                stuck.doing(f"Writing answers for {_where(filler)}")  # the window's "Writing answers"
                                try:
                                    stop = planned.written_now()
                                except stuck.Stopped:  # Resume: what WorkIt still wrote is theirs, and the form
                                    go_on(page)  # goes on from the page as they left it, never filled again
                                    stop, resumed = None, True
                                if stop:
                                    return stop
                                # A form in steps took each step's answers on that step (`take`): any left here are
                                # for questions no step it passed showed, so they have no field to go to.
                                if hasattr(filler, "fill_more"):
                                    stuck.doing(f"Filling WorkIt's answers into {_where(filler)}")
                                    more = {name: answer for name, answer in planned.answers.items()
                                            if name not in filled_now or filled_now[name] != answer}
                                    # Pass 1's fields read again too: the page could change while WorkIt wrote.
                                    first = {name: shown for name, shown in readback.items() if name in planned.answers}
                                    # After Resume, each Missing fact's text field too, blank in pass 1: the essays
                                    # WorkIt had not written yet are theirs, and they likely typed one before Resume.
                                    # Only text, as `_typed_over` keeps; Lever's read throws on a field not shown.
                                    asked = {q.name: "" for q in planned.questions if resumed and q.name not in first
                                             and q.kind in ("text", "textarea") and q.label.strip() in planned.missing}
                                    readback = filler.fill_more(page, planned.questions, more, first | asked)
                                    if resumed:  # what they typed during the wait is theirs, as on a Workday step
                                        planned.keep(_typed_over(planned.questions, first | asked, readback))
                                        # still blank: no answer, so no field filled (Verification.filled)
                                        readback = {n: v for n, v in readback.items()
                                                    if n not in asked or n in planned.answers}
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
                planned.not_ours = sent_capture.not_ours(page, questions, answers)
                filled = Filled(questions, answers, readback | planned.not_ours, _screenshot(page), html=page_html(page))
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
                                if planned.memory is not None:  # a model's new wording: a review reads it
                                    planned.memory.problems = None
                        except stuck.Stopped:  # Resume: the answers stay as planned, and his from the page
                            go_on(page)
                        except UsageLimitHit as hit:  # the answers stay as planned
                            planned.without_ai(hit)
                    continue
                planned.remember_shown(readback)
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
                    # spoken: "Other" on Point72's list) is no fact "no source" holds. His facts as the plan read
                    # them: a past application the Tracker holds is no wrong Yes (KAN-753). With no essay, no
                    # Company material (KAN-774): this form's one-off drafts came from the profile alone, and an
                    # earlier form's model draft in the Answer bank, which may quote the Story bank, gets the Story
                    # bank too, or a false flag would take a true answer out of the bank (drop_flagged).
                    own = planned.own()
                    if planned.written:
                        sources = essays.sources(profile, planned.known(), facts=True, posting=posting,
                                                 types=[e.plan.type for e in planned.written if e.plan])
                    elif any(q.name not in own for q in planned.banked):
                        sources = essays.sources(profile, facts=True, posting=posting)
                    else:
                        sources = essays.profile_sources(profile, posting)
                    # Fill again with nothing new written: the last review's problems again, with no review (KAN-774).
                    if (before := planned.reviewed_before()) is not None:
                        found = before
                    else:
                        reviewer = as_applicant(claude, profile)  # its reasons say the applicant's own pronouns
                        try:
                            found = review(reviewer, posting, questions, readback, sources, planned.text,
                                           own, private.self_id(profile), copied(profile),
                                           bool(planned.written))
                        except UsageLimitHit as hit:  # filled and not reviewed
                            planned.without_ai(hit)
                        found = backed_by_policies(found, questions, readback, profile, planned.text)
                    if planned.memory is not None and not planned.no_ai:
                        planned.memory.problems = list(found)
                    planned.drop_flagged(found)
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


def _typed_over(questions: list[Question], first: dict, now: dict) -> dict[str, str]:
    """Each text field of a one-page form that reads otherwise now than pass 1 read it (blank for a Missing fact's), as
    it reads now: what the student typed while WorkIt wrote, theirs once they pressed Resume (`planned.keep`). Only
    text: a pick, a tick or a file reads in the page's words, never an answer's. A field emptied stays the plan's."""
    kinds = {q.name: q.kind for q in questions}
    return {name: shown for name, shown in now.items()
            if kinds.get(name) in ("text", "textarea") and isinstance(shown, str) and shown.strip()
            and name in first and shown != first[name]}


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


class _Ended(BaseException):
    """The Application ends while a step of its form waits on what WorkIt wrote for it (`_apply`'s `take`): `result`
    says how. Not an Exception, as stuck.LetGo, so no step of the Filler takes it for a failure and goes on."""

    def __init__(self, result: Result):
        super().__init__(result.reason)
        self.result = result


@dataclass
class _Writing:
    """A step's essays (`new`) and short questions (`to_draft`) WorkIt writes beside the fill (KAN-1055), with what
    `_Planned._settle` needs once they're written: the step's plan, the essays an earlier fill or attempt wrote
    (`taken`), the step's name, this form's earlier drafts (`again`) and what the student typed before Fill again
    (`theirs`)."""

    pending: stuck.Pending
    planned: object  # fill_engine.Plan
    new: list[Question]
    taken: list
    to_draft: list[Question]
    where: str
    again: list
    theirs: set[str]


class _Planned:
    """One Application's answers, planned as its form shows its questions:
    all at once, or a step at a time."""

    def __init__(self, posting, site, profile, claude, answered, approved, rehearse: bool, bank: AnswerBank, today: date,
                 on_files: Callable[[list[dict]], None] = lambda files: None,
                 on_missing: Callable[[tuple[str, ...], dict[str, dict], dict[str, bool], dict[str, str]], None] = lambda *heard: None,
                 memory: FormMemory | None = None):
        asking.ONLY_HERE.pop(posting.url, None)
        self.memory = memory  # this form's answers from its earlier fills (FormMemory)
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
        self.not_ours: dict[str, str] = {}  # what the form shows in fields Apply gave no answer, by name (sent_capture)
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
        self.sources: dict[str, str] = {}  # where the engine's plan took each answer from, by name (fill_engine.Plan.sources)
        self.attestations: dict[str, str] = {}  # attestations and signatures, by name: their wording, Lisul's to tick
        self.attested: dict[str, str] = {}  # attestations the plan answered from the profile's facts, by name: that fact
        self.filed: dict[str, str | None] = {}  # each bare date's Answer bank wording, by name (fill_engine.Plan.filed)
        self.sections: dict[str, str] = {}  # each bare date's section, by name (fill_engine.Plan.sections)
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
        # What Apply already held is the answer to a field it would have asked; what Lisul put on the page wins
        # over both.
        # An attestation is never Apply's to answer, from any of them: only what Lisul ticked himself (KAN-676).
        self._answers = {n: a for n, a in (answers | self.found).items() if n not in self.attestations} | self.lisuls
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
        self.sources = planned.sources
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
        # What this form's earlier fill wrote (FormMemory), else what an earlier attempt wrote before it failed (a
        # Worker gone mid-fill, apply.unsent): taken, not written again.
        remembered = self.memory if self._approved is None else None
        # What the student typed on the page before Fill again is theirs (`_apply` keeps it): never written.
        theirs = set(remembered.theirs(self.questions)) if remembered else set()
        new = [q for q in new if q.name not in theirs]
        taken = [e for q in new if (e := remembered.essay(q))] if remembered else []
        new = [q for q in new if q not in {e.question for e in taken}]
        taken += unsent.take(posting, new, self._today) if self._approved is None else []
        new = [q for q in new if q not in {e.question for e in taken}]
        to_draft = [q for q in planned.drafts if q not in self._asked and q.name not in self.kept_blank
                    and q.name not in theirs]
        again = [d for q in to_draft if (d := remembered.draft(q))] if remembered else []
        to_draft = [q for q in to_draft if q not in {d.question for d in again}]
        if later and (new or to_draft):  # written beside the fill, which fills the rest now (KAN-1055)
            self._writing = _Writing(stuck.beside(lambda: self._write(planned, new, taken, to_draft, where, quiet=True)),
                                     planned, new, taken, to_draft, where, again, theirs)
            # `_settle`'s answers, less the ones being written: what WorkIt wrote for the steps before stays. Without
            # it, a fill that put those steps again left them blank, and its Readback cost a replan and a fill again.
            self.answers = {n: a for n, a in (planned.answers | self._wrote).items() if n not in self._skipped}
            return None
        try:
            wrote = self._write(planned, new, taken, to_draft, where)
        except stuck.Stopped:
            self._to_lisul(planned, new + to_draft, taken, again, theirs)
            raise
        except UsageLimitHit as hit:
            wrote = self._refused(hit, new, to_draft)
        if wrote is None:  # planned again, the material read with the posting: its essays are Lisul's
            return self.add([], where)
        return self._settle(planned, new, taken, to_draft, *wrote, again=again, theirs=theirs)

    @property
    def writing(self) -> bool:
        """Whether WorkIt writes this step's essays and short questions beside the fill now (`add(later=True)`)."""
        return self._writing is not None

    def writes(self, names: Collection[str]) -> bool:
        """Whether WorkIt writes any of the questions `names` beside the fill now, or holds this form's earlier answer
        to one (FormMemory) till what it writes is settled: either way, their step waits for it."""
        writing = self._writing
        return writing is not None and any(q.name in names for q in writing.new + writing.to_draft + [
            e.question for e in writing.taken] + [d.question for d in writing.again])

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
            self._to_lisul(writing.planned, writing.new + writing.to_draft, writing.taken, writing.again, writing.theirs)
            raise
        except UsageLimitHit as hit:
            wrote = self._refused(hit, writing.new, writing.to_draft)
        except BaseException:  # a Stop as the wait began (`waiting`'s check), before `take` could drop the helper; or
            self._drop(writing)  # what the helper raised: either way, what it was given and wrote is kept, as `drop`'s
            raise
        if wrote is None:
            return self.add([], writing.where)
        return self._settle(writing.planned, writing.new, writing.taken, writing.to_draft, *wrote,
                            again=writing.again, theirs=writing.theirs)

    def drop(self) -> None:
        """The fill ended with essays still being written beside it: no one waits for them, and a WorkIt call out
        for them is hung up (stuck.Pending.drop). The essays already written (`unsettled`) are kept for the
        Application's next attempt, as `written` is, but for those the student took to write themselves; and so
        are those an earlier attempt kept (`taken`), though the helper wrote nothing yet, failed or was refused."""
        writing, self._writing = self._writing, None
        if writing is not None:
            self._drop(writing)

    def _drop(self, writing: _Writing) -> None:
        wrote = writing.pending.drop()
        self.unsettled = [e for e in writing.taken + (wrote[0] if wrote else []) if e.question.name not in stuck.yours()]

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
                self.brief = brief.brief(posting, self._site, self.claude, self._today, self.questions,
                                         self.profile.policy("research_budget") is True)
            given = planned.answers | {d.question.name: d.answer for d in self.drafted + self.unbanked}
            answered = {q: given[q.name] for q in self.questions if q.name in given}  # "the area you picked above"
            if not (ask or to_draft):
                return [], []
            say(f"Writing answers for {where}")
            if self.memory is not None:  # what a model writes now no review has read
                self.memory.problems = None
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
                drafted: list, again: list, theirs: set[str], stopped: bool = False) -> Result | None:
        """Plan the form with what WorkIt wrote for it (`_write`), this form's earlier drafts (`again`, FormMemory)
        and what the student typed before Fill again (`theirs`): the holds, the Answer bank, the follow-ups it
        settles and the Missing facts. A Result if the Application ends here; never once a Resume `stopped` the
        writing (`_to_lisul`), whose Missing facts are listed and the form goes on."""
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
        self._asked |= set(to_draft) | {d.question for d in again}
        if self.memory is not None:
            self.memory.wrote(written, drafted)
        for draft in again:  # this form's earlier draft: on the form again, and never sent to the Answer bank again
            (self.unbanked if self.filed.get(draft.question.name, "") is None else self.drafted).append(draft)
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
        # Never one whose question is now the student's (a Resume, Write It Myself): they may answer Yes on the page,
        # and the Pre-submit check flags the follow-up if it stays blank (`verify._blanks` skips what is `left`).
        students = {q.name for q in self._yours}
        self.left |= {q.name for q in waiting if q not in moot and q not in called_for
                      and planned.waiting[q.name] not in students}
        answered = {d.question for d in self.drafted + self.unbanked} | set(moot) \
            | {q for q in planned.drafts if q.name in self.kept_blank or q.name in theirs}
        asks = [asked for essay in self.written if essay.plan for asked in essay.plan.asks]
        if (stop := self._missing(planned.missing + planned.optional + [q for q in planned.drafts if q not in answered]
                                  + list(self._yours) + called_for, asks)) and not stopped:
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

    def _to_lisul(self, planned, questions: list[Question], taken: list, again: list, theirs: set[str]) -> None:
        """A Resume stopped WorkIt before it wrote `questions`: they are Lisul's, as he fills them on the page, and
        listed as Missing facts till he does. The plan's other answers and WorkIt's from before stay, and what
        needed no model is settled as `_settle` does once WorkIt wrote: this form's earlier essays (`taken`) and
        drafts (`again`). Left out, Fill again's Resume during the wait left those fields blank, and listed them
        nowhere, and the next attempt wrote them again."""
        self._yours |= set(questions)
        self._asked |= set(questions)
        self._settle(planned, [], taken, [], [], [], again=again, theirs=theirs, stopped=True)

    def verify(self, readback: dict, review: list[str], rescued: tuple[str, ...]) -> "verify.Verification":
        """Verify the filled form (apply.verify), with the Pre-submit review's findings and what Claude guessed."""
        guessed = [(one_line(d.question.label), d.shown) for d in self.drafted + self.unbanked] \
            + [(str(r).split(":", 1)[0], "filled by Claude for the Filler (a Rescue)") for r in rescued]
        return verify.check(
            self.questions, self.answers, readback, self.profile, self.posting, asked=self.missing,
            left=self.left | self._skipped, blanks=self.blanks | self.kept_blank, accepted=self.accepted, today=self._today, guessed=guessed, review=review,
            essays={e.question.name: e.text for e in self.written if e.text},
            allowed=essays.sources(self.profile, self.known(), facts=True, employer=self.posting.company), posting_text=self.text,
            dismissed=verify.dismissed(self.posting.id), not_ours=self.not_ours, attested=self.attestations)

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

    def remember_shown(self, readback: dict) -> None:
        """After the fill's last read-back, each answer the AI wrote as the page took it, as a replan worded it,
        for the form's next fill (FormMemory). One the page did not take stays as it was: the read-back flags it,
        and the student's fix on the page is what the next fill types. Never Lisul's own answer, nor a file."""
        if self.memory is None:
            return
        for q in self.questions:
            answer = self._answers.get(q.name)
            if self.memory.ai(q) and q.name not in self.lisuls and isinstance(answer, (str, list)) \
                    and shows(readback.get(q.name), answer, self.accepted.get(q.name, ())):
                self.memory.took(q, answer)

    def reviewed_before(self) -> list[str] | None:
        """The form's last Pre-submit review's problems (FormMemory), while no model wrote for it since: shown again
        with no review, but for a problem with an answer the student typed over. None: this fill is reviewed."""
        if self.memory is None or self.memory.problems is None:
            return None
        changed = [one_line(q.label) for q in self.questions if q.name in self.lisuls]
        return [p for p in self.memory.problems if not any(label in p for label in changed)]

    def drop_flagged(self, problems: list[str]) -> None:
        """Each model draft a Pre-submit review problem names (by its label on one line, as the review was given
        it), this form's or an earlier form's, out of the Answer bank, so it fills no later form: the student
        fixes it on this page, and that fix never reaches the bank. The student's own answer stays
        (AnswerBank.drop_draft)."""
        for q in [d.question for d in self.drafted] + self.banked:
            if any(one_line(q.label) in problem for problem in problems):
                self._bank.drop_draft(self.wording(q))

    def wording(self, q: Question) -> str:
        """The wording the Answer bank files `q`'s answer under: a bare date's section and label, else its label."""
        return self.filed.get(q.name) or q.label

    def listed(self) -> list[dict]:
        """Each answer the form is filled with, in form order, as the student page's "What we filled" lists it:
        {question, answer, from (PROFILE, GUESSED, SAVED, WRITTEN or NOT_OURS), kind, topic}, and each value the form holds that
        Apply didn't put there. Never a secret (a job-site password Apply made), a blank, or a file's path: a file is
        named only."""
        own, banked = self.own(), {q.name for q in self.banked}
        written = {e.question.name for e in self.written} | {d.question.name for d in self.drafted + self.unbanked}
        rows = []
        for q in self.questions:
            answer = as_text(self._answers.get(q.name, self.not_ours.get(q.name)))
            if not answer.strip() or SECRET.search(q.label) or SECRET.search(q.name):
                continue
            yours = q.name in self.lisuls or q.name in own or q.name in self.found or q.label.strip() in self._answered
            source = NOT_OURS if q.name not in self._answers else SAVED if q.name in self.lisuls or yours \
                else WRITTEN if q.name in written or q.name in banked else PROFILE
            fact = asks_for(q, self.posting)
            if source == PROFILE and fact and self.sources.get(q.name) == "guessed" and self.profile.get(fact) is None:
                source = GUESSED  # a policy's answer is the student's own choice, and no guess
            rows.append({"question": one_line(q.label), "answer": answer, "from": source, "kind": q.kind,
                         "topic": topic(q, fact)})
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
            holds.append(f"'{one_line(q.label)}' still gives away how it was written ({said}) after the editor's pass")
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
