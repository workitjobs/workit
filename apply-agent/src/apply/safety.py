"""The Safety level (GLOSSARY): one setting, "How careful should Auto Apply be?", that sets several answer and hold
policies at once. It is balanced until the applicant changes it in the window's Settings, the one place that shows
it (no first-run step asks it, 2026-11-29), and kept as `safety_level` in the developer's policies.yaml (a Developer
checkout) or in the data folder's app.json (the Student build, which reads no policies.yaml).

- careful: every attestation and acknowledgment is the applicant's to tick, an opinion question with no backed fact
  waits for them, every Ashby essay and the first ten Applications are held, nothing auto-submits.
- balanced (the default): arbitration, GDPR and privacy acknowledgments are ticked and opinion questions are answered
  from the closest backed facts; the holds stay and nothing auto-submits.
- full_auto: balanced, and every certification, acknowledgment, release and consent box is ticked (truth
  certifications, "I have personally completed this application", reference and background-check releases, at-will,
  drug-test and security-check acknowledgments), a background check, drug screen or reference check an offer depends
  on is agreed to, an e-signature or self-ID form's signature is signed with the name and today's date, the
  review-only holds (High-stakes essays, the Calibration run) are lifted, and a ready form auto-submits, essays and
  all (Lisul, 2026-11-27). A box that states a fact ("I have a valid driver's license") still follows the profile.

A level only sets each policy's default: a key the applicant's policies.yaml sets itself wins over its level.

No level ever touches the hard guards (HARD_GUARDS): bot checks and captchas stay the applicant's, essays never invent
a fact or name the tools that wrote them, take-home tests are never done, and the company and daily caps hold. Nor does
any level tick a box aimed at bots or hidden from people (the Fill engine's traps): a person leaves those unticked.
"""

from pathlib import Path

from apply.home import HOME

# Where the window keeps what the first run and Settings chose (apply.first_run's STATE).
STATE = HOME / "app.json"
CAREFUL, BALANCED, FULL_AUTO = "careful", "balanced", "full_auto"
DEFAULT = BALANCED
KEY = "safety_level"

LEVELS: dict[str, dict] = {
    CAREFUL: {
        "tick_arbitration": False,
        "tick_attestations": False,
        "willing_to_undergo_checks": None,
        "sign_self_id": False,
        "answer_opinion_questions": False,
        "hold_high_stakes_essays": True,
        "high_stakes_job_systems": ["ashby"],
        "calibration_run": 10,
        "auto_submit": False,
        "auto_submit_essays": False,
    },
    BALANCED: {
        "tick_arbitration": True,
        "tick_attestations": False,
        "willing_to_undergo_checks": None,
        "sign_self_id": False,
        "answer_opinion_questions": True,
        "hold_high_stakes_essays": True,
        "high_stakes_job_systems": ["ashby"],
        "calibration_run": 10,
        "auto_submit": False,
        "auto_submit_essays": False,
    },
    FULL_AUTO: {
        "tick_arbitration": True,
        "tick_attestations": True,
        "willing_to_undergo_checks": True,
        "sign_self_id": True,
        "answer_opinion_questions": True,
        "hold_high_stakes_essays": False,
        "high_stakes_job_systems": [],
        "calibration_run": 0,
        "auto_submit": True,
        "auto_submit_essays": True,
    },
}

# Settings' words. Each row of DIFFERENCES is what a form asks, with examples, then who does it at careful, balanced
# and full_auto, as the Fill engine's plan and the app's window really do it (tests/test_safety.py plans each one).
# The app fills every form to its last page and waits for Approve and submit, so the High-stakes essay and Calibration
# run holds change nothing in it and aren't named. Nor are the company and daily caps: only `apply run` keeps them.
NAMES = {CAREFUL: "Careful", BALANCED: "Balanced", FULL_AUTO: "Full auto"}
DIFFERENCES = (
    ("Consents to share or keep your data", "Sharing it with partner companies, or keeping it for a set time or for "
     "future roles",
     "You", "Auto Apply agrees", "Auto Apply agrees"),
    ("Arbitration agreements", "Including giving up a jury trial or a class action",
     "You", "Auto Apply agrees", "Auto Apply agrees"),
    ("Opinion questions your experiences and answers don't cover", "“What's your favorite product?”",
     "You", "Auto Apply answers from your closest facts", "Auto Apply answers from your closest facts"),
    ("Terms of service, certifications and at-will employment", "“I certify this is true”, terms of use, “I understand "
     "that employment is at-will”, also when a box above adds one",
     "You", "You", "Auto Apply agrees"),
    ("Background, drug and reference checks", "“Are you willing to take a drug test?”", "You", "You", "Auto Apply says yes"),
    ("Signatures", "Your name, initials and the date, and a disability self-identification form's signature",
     "You", "You", "Auto Apply signs with your name and today's date"),
)
SUBMITS = ("Pressing Submit", "", "After you approve", "After you approve", "After you approve")
# Each level in one line, for the rail's Mode menu (window/src/app.tsx): DIFFERENCES above, said short. Change both
# together.
SUMMARIES = {
    CAREFUL: "You answer every consent, agreement, opinion question, check and signature.",
    BALANCED: "Auto Apply agrees to arbitration and to sharing or keeping your data, and answers opinion questions "
              "from your facts. "
              "You certify, sign and agree to checks.",
    FULL_AUTO: "Auto Apply also certifies, agrees to terms of service and background checks, and signs with your name "
               "and today's date.",
}
# Auto-submit (apply.auto_submit), which only a Developer checkout has: SUBMITS' last cell there.
AUTO_SUBMITS = "After you approve, or 10 minutes after a form is ready unless you cancel"
ALWAYS = (
    "Auto Apply ticks a box that only asks you to accept a privacy policy or a GDPR notice, to follow an AI or interview "
    "policy, or to confirm that your answers are true.",
    "You do captchas and bot checks, videos, take-home tests, and any question that asks whether you used AI.",
    "You tick a box that states a fact about you that your profile doesn't have, such as a driver's license.",
    "You tick a box that agrees to anything else, such as a code of conduct or a non-compete, or that says more than "
    "Auto Apply can read for certain.",
)

# Policies a level must never set: what stays the applicant's, or stays capped, whatever they choose.
HARD_GUARDS = frozenset({"company_cap", "daily_cap", "captcha_wait_minutes", "page_gates", "live_runs",
                         "attest_from_sources", "employer_limits"})


def level_of(user: dict, state: Path | None = None) -> str | None:
    """The level the applicant chose: their policies.yaml's, else the data folder's app.json's; None when neither
    names a known one."""
    for chosen in (user.get(KEY), _kept(state).get(KEY) if state else None):
        if chosen in LEVELS:
            return chosen
    return None


def resolve(defaults: dict, user: dict, state: Path | None = None) -> dict:
    """The policies: `defaults`, then the chosen level's (DEFAULT when none is chosen), then the applicant's own
    keys (`user`), each over the last."""
    level = level_of(user, state) or DEFAULT
    return defaults | LEVELS[level] | user | {KEY: level}


def _kept(state: Path) -> dict:
    import json

    try:
        kept = json.loads(state.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return kept if isinstance(kept, dict) else {}
