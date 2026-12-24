"""The tick settings (GLOSSARY, KAN-1037): which kinds of checkbox Auto Apply may tick for the student, one switch for
each category, and Auto-submit's switch and its wait. They replaced the Safety level and its three modes (Careful, Balanced, Full
auto) on 2026-12-15.

The Fill engine decides every checkbox, certification and signature by the categories it names, never word by word
(fill-engine src/tick.ts):

1. Never ticked, whatever the settings say (NEVER): a box aimed at bots or hidden from people, a legal waiver
   (arbitration, a jury or class-action waiver, a release of liability) and a confidentiality agreement.
2. Ticked when the form requires it and the profile backs it, with no setting (FACTS): work authorization, no
   sponsorship needed, 18 or older, no non-compete (the Screener Facts answer) and the workplace. An optional box is
   never ticked for a fact.
3. Ticked when the student allows every category the box names (CATEGORIES): the `tick` policy, one switch each. A box
   that also names a category they don't allow, or one the engine doesn't know, is theirs to tick.

The defaults are policies.default.yaml's `tick`. The engine keeps none of its own: only `true` allows a category.
Where the window keeps the student's switches is where policies are read: the data folder's app.json in the Student
build, which reads no policies.yaml, and a Developer checkout's policies.yaml. Each switch is kept on its own, so a
policies.yaml that names one category keeps the others' defaults (`resolve`).
"""

from pathlib import Path

from apply.home import HOME

# Where the window keeps what the first run and Settings chose (apply.first_run's STATE).
STATE = HOME / "app.json"
TICK, AUTO_SUBMIT, AUTO_SUBMIT_WAIT = "tick", "auto_submit", "auto_submit_wait"
WAITS = (5, 10, 15, 30, 60)  # the minutes Settings offers for Auto-submit's wait (apply.auto_submit.wait_s)
DEFAULT_WAIT = 10  # policies.default.yaml's


def minutes(wait) -> int:
    """Auto-submit's wait as it is used, in minutes: a whole number above 0, else the default. A developer's
    policies.yaml can name any such number; Settings offers only WAITS."""
    return wait if type(wait) is int and wait > 0 else DEFAULT_WAIT
# The retired Safety level's key and its Careful level, which an app before 0.2.0 kept in app.json and a Developer
# checkout in policies.yaml: Careful ticked only what the facts back, so it is every switch off (`resolve`).
LEVEL, CAREFUL = "safety_level", "careful"

# Settings' words for each category: its name in the engine, what the switch says, and examples from real forms.
CATEGORIES = (
    ("privacy", "Privacy and data", "“I agree to the Privacy Policy”, consent to process or keep your data, GDPR notices"),
    ("truth", "True and complete answers", "“I certify the information I provided is true and complete”"),
    ("policies", "Terms and company policies", "Terms of use, an AI or interview policy, a code of conduct, at-will "
     "employment"),
    ("texts", "Texts about your application", "“I agree to receive text messages about my application”"),
    ("job_alerts", "Job alerts", "Job alerts, a talent community, “keep my resume on file for future roles”"),
    ("marketing", "Marketing", "Marketing emails, newsletters and promotions"),
    ("checks", "Background, drug and reference checks", "“Are you willing to undergo a background check?” is "
     "answered Yes"),
    ("signatures", "Signatures", "Your typed name as an e-signature, and a self-identification form's signature and "
     "date"),
)
NAMES = tuple(name for name, _, _ in CATEGORIES)
# What no switch changes, for Settings to say in plain words.
FACTS = "Auto Apply ticks a required box when your profile backs it: you may work in the US, you need no sponsorship, " \
        "you are 18 or older, you have no non-compete, and you can work where the job is."
NEVER = "You always tick an arbitration or other legal waiver, a confidentiality agreement, and a box that names " \
        "something you didn't allow above."
# An opt-in the student didn't allow is answered No where the form offers a No.
OFF = "Off: you tick it, and an opt-in is answered No."


def opt_ins(profile) -> dict[str, bool]:
    """The drive guard's two opt-in flags (apply.submit_guard, `optSms` and `optMarketing`), from the tick settings.
    While a model drives a form, it may tick an opt-in to texts only where `texts` is on, and one to marketing only
    where `marketing` and `job_alerts` both are: the guard's marketing words take in job alerts and talent communities
    too. The engine's own fill follows each switch alone. A guard with a flag for each would change its scripts, and so
    the Worker extension's store package (apply.plain.guards.FILES)."""
    tick = profile.policy(TICK) or {}
    return {"sms_opt_in": tick.get("texts") is True,
            "marketing_opt_in": tick.get("marketing") is True and tick.get("job_alerts") is True}


def resolve(defaults: dict, user: dict, state: Path | None = None) -> dict:
    """The policies: `defaults`, then the window's choices kept in `state` (the Student build's app.json), then the
    applicant's own keys (`user`, a Developer checkout's policies.yaml), each over the last. The tick switches are
    merged one category at a time, so a key that names one keeps the rest. A Careful Safety level kept from before
    (KAN-1037) turns every switch off first, so the update ticks nothing its student didn't allow; a switch turned on
    since still counts. No level turns Auto-submit on: Full auto never did in the Student build."""
    kept = _kept(state) if state else {}
    tick = {**(defaults.get(TICK) or {})}
    for over in (kept, user):
        if over.get(LEVEL) == CAREFUL:
            tick = dict.fromkeys(NAMES, False)
        tick |= {name: on for name, on in (over.get(TICK) or {}).items() if name in NAMES}
    chosen = {AUTO_SUBMIT: kept[AUTO_SUBMIT]} if isinstance(kept.get(AUTO_SUBMIT), bool) else {}
    if kept.get(AUTO_SUBMIT_WAIT) in WAITS:  # only a wait Settings offers
        chosen[AUTO_SUBMIT_WAIT] = kept[AUTO_SUBMIT_WAIT]
    return defaults | chosen | user | {TICK: tick}


def _kept(state: Path) -> dict:
    import json

    try:
        kept = json.loads(state.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return kept if isinstance(kept, dict) else {}
