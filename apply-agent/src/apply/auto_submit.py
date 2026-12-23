"""Auto-submit (ADR 0006): a held form Apply submits by itself once it is ready, after the wait the student chose in
Settings (`auto_submit_wait`, 10 minutes unless they picked another), unless they press Cancel first.

It is the `auto_submit` policy: off by default, and turned on by the student in the window's Settings, in the Student
build too (KAN-1037, D2), where app.json keeps it. A form goes only when nothing about it needs a person:

- it passed the Pre-submit check with no flags: no problem, no Missing fact, no legal hold, no answer left behind,
  and no reason to hold it (a review flag, an overused answer, the Calibration run): no `Reason` of the form's
  holds (apply.reasons), read by its kind, never its words, and the words are its reasons joined (words with no
  Reason hold it). A box ticked from the facts is listed, never a hold;
- Claude wrote no Essay for it, in a text box or as a file, unless `auto_submit_essays` is on (off, and no switch
  shows it): then an Essay that passed every check (no hold) goes too;
- it names its company;
- it never paused for the student (a sign-in, a captcha, an emailed code);
- it isn't for a Target company;
- its job system doesn't email a code after Submit (Greenhouse's security code);
- Apply didn't make an Employer account for it in this run (today);
- Apply has submitted to its job system before, so the job system's confirmation is a known one ("other", any
  careers site Apply doesn't know, never counts as known).

Once it counts down, any change Apply makes to the held page (an answer from the window, Ask Claude, a regenerated
answer) ends the countdown: what changed wasn't checked.

Anything else stays a Review card for the student to approve. The press itself is Approve and submit's
(apply.send_button), with its confirmation and its Handoff when none comes.
"""

import sys
from datetime import date

from apply import build, tick_settings
from apply.model import Status, is_company
from apply.reasons import joined

TITLE = "WorkIt Auto Apply"
NOTICE = "Submitting {} in {} minutes. Open Auto Apply to cancel."
CANCELLED = "Auto-submit cancelled: it's yours to approve."
CHANGED_SAID = "Auto-submit stopped: an answer changed after the check, so it's yours to approve."
TURNED_OFF = "Auto-submit stopped: you turned it off in Settings, so it's yours to approve."
SESSION_ENDED = "Auto-submit stopped: the job site ended this form's session, so it can't be sent from here."
# Job systems that can email a code once Submit is pressed (apply.email_code): never auto-submitted.
CODES = frozenset({"greenhouse"})

FLAGGED = "the Pre-submit check flagged something"
HELD = "it's held for a review"
NO_AI = "WorkIt AI didn't check it: it was filled while WorkIt AI was off"
NO_COMPANY = "Apply couldn't tell which company it's for"
ESSAY = "it has an Essay"
PAUSED = "it paused for you"
TARGET = "it's a Target company"
CODE = "{} can email a code after Submit"
ACCOUNT = "Apply made its account today"
NEW_SYSTEM = "Apply hasn't submitted to {} before"
NOT_READY = "it isn't ready to submit"


def desktop(notifier):
    """macOS Notification Center, beside the run's own `notifier` (a checkout's `apply rehearse` only records its
    notices); None where the run already notifies there, off a Mac, or in the Student build, which compiles no
    apply.notify (build.DEVELOPER, D10): only the window shows its countdown."""
    import sys

    if build.STUDENT:
        return None
    from apply.notify import MacNotifier

    return None if sys.platform != "darwin" or isinstance(notifier, MacNotifier) else MacNotifier()


def chosen(profile) -> dict:
    """Auto-submit's switch and wait as Settings keeps them now, read again where `profile`'s policies were read
    (ApplicantProfile.policies_now: app.json in the Student build; a Developer checkout's policies.yaml, and the one
    beside its profile), not the copy the run's Start read: a student who turns it off during a run, or picks another
    wait, is heard by the next countdown, and the switch again just before the press (KAN-1082). One that can't be
    read is off."""
    try:
        rules = profile.policies_now()
    except Exception as failed:  # a broken app.json or policies.yaml: never a press the student can't stop
        print(f"Couldn't read Auto-submit's setting ({type(failed).__name__}), so it's off.", file=sys.stderr)
        rules = {}
    return {"auto_submit": rules.get(tick_settings.AUTO_SUBMIT) is True,
            "auto_submit_wait": tick_settings.minutes(rules.get(tick_settings.AUTO_SUBMIT_WAIT))}


def wait_s(profile) -> int:
    """How long a form that can go waits for the student's look or Cancel, in seconds: the wait Settings keeps now
    (`chosen`), in minutes."""
    return 60 * chosen(profile)["auto_submit_wait"]


def on(profile) -> bool:
    """Whether Auto Apply auto-submits now: the policy the run started with, set to true on purpose, and the switch as
    Settings keeps it now (`chosen`). Both, so neither a switch turned off during the run nor a run started without
    one presses."""
    return profile.policy("auto_submit") is True and chosen(profile)["auto_submit"] is True


def why_not(done, ready: str, profile, tracker, today: date) -> str:
    """Why the held form `done` (rehearsal.Rehearsed) can't be auto-submitted; "" when it can. `ready` is the
    outcome of a form filled to its last page."""
    p = done.posting
    system = (p.job_system or "").lower()
    if done.outcome != ready:
        return NOT_READY
    if done.problems or done.missing or done.legal or done.left_behind:
        return FLAGGED
    # A box the plan ticked from the facts is listed for the student, never a hold (KAN-1037, D3). Words no Reason
    # carries (a hold made without its Reason, words written outside Rehearsed.add) hold the form: the gate fails closed.
    if done.why != joined(done.reasons) or any(reason.holds for reason in done.reasons):
        return HELD
    if done.no_ai:
        return NO_AI
    essay = done.saved and done.saved.essays or done.form and any(w.essay is not None for w in done.form.written)
    if essay and profile.policy("auto_submit_essays") is not True:  # with it, an essay that passed every check goes
        return ESSAY
    if done.history:
        return PAUSED
    if not (p.company or "").strip():
        return NO_COMPANY
    if any(is_company(p.company, name) for name in profile.policy("target_companies") or []):
        return TARGET
    if system in CODES:
        return CODE.format(p.job_system)
    if any(a.created == today and is_company(p.company, a.company) for a in tracker.employer_accounts()):
        return ACCOUNT
    if system in ("", "other") or not any(r.status == Status.SUBMITTED and (r.job_system or "").lower() == system
                             for r in tracker.rows()):
        return NEW_SYSTEM.format(p.job_system or "this job system")
    return ""
