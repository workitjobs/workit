"""The tick settings (apply.tick_settings, KAN-1037): one switch for each kind of box, over policies.default.yaml's
defaults, and Auto-submit's switch."""

import json

import pytest

from apply import auto_submit, build, fill_engine, home, profile, tick_settings
from apply.model import Posting, Question

DEFAULTS = {"privacy": True, "truth": True, "policies": True, "texts": True, "job_alerts": True, "marketing": False,
            "checks": False, "signatures": True}


@pytest.fixture
def mine(tmp_path, monkeypatch):
    """The data folder's policies.yaml and app.json, both empty at first."""
    policies, state = tmp_path / "policies.yaml", tmp_path / "app.json"
    monkeypatch.setattr(profile, "OVERRIDE", policies)
    monkeypatch.setattr(tick_settings, "STATE", state)
    return policies, state


# Fault: a student who never opened Settings given other defaults than the ones agreed (KAN-1037), or a rule the
# Safety level set dropped with it (D1: Balanced's values, fixed).
@pytest.mark.parametrize("student", [False, True])
def test_no_choice_is_the_agreed_defaults(mine, monkeypatch, student):
    monkeypatch.setattr(build, "STUDENT", student)
    rules = profile.load_policies()
    assert rules["tick"] == DEFAULTS and rules["auto_submit"] is False
    assert (rules["calibration_run"], rules["high_stakes_job_systems"], rules["hold_high_stakes_essays"]) == (10, ["ashby"], True)
    assert rules["answer_opinion_questions"] is True and rules["auto_submit_essays"] is False
    assert not {"safety_level", "tick_consent_when_true", "sms_opt_in", "marketing_opt_in"} & set(rules)


# Fault: a policies.yaml that names one category drops the other categories' defaults (a merge of whole keys).
def test_a_category_set_alone_keeps_the_others(mine):
    mine[0].write_text("tick: {marketing: true, privacy: false, bogus: true}\n")
    assert profile.load_policies()["tick"] == DEFAULTS | {"marketing": True, "privacy": False}


# Fault: the update to 0.2.0 drops a student's Careful level (app.json, or a checkout's policies.yaml) and ticks
# certifications, terms and signatures they never allowed; or a switch they turned on since is undone; or Full auto
# turns Auto-submit on.
@pytest.mark.parametrize("student", [False, True])
def test_a_careful_level_from_before_is_every_switch_off(mine, monkeypatch, student):
    policies, state = mine
    monkeypatch.setattr(build, "STUDENT", student)
    (state if student else policies).write_text(json.dumps({"safety_level": "careful", "tick": {"privacy": True}}))
    assert profile.load_policies()["tick"] == dict.fromkeys(DEFAULTS, False) | {"privacy": True}
    (state if student else policies).write_text(json.dumps({"safety_level": "full_auto"}))
    assert profile.load_policies()["tick"] == DEFAULTS and profile.load_policies()["auto_submit"] is False


# Fault: the Student build reading a policies.yaml, or ignoring the switches the window keeps in app.json (D2: its
# Auto-submit too), or taking a wait for Auto-submit that Settings never offers (a hand-edited app.json).
def test_the_student_build_keeps_its_choices_in_app_json(mine, monkeypatch, tmp_path):
    policies, state = mine
    monkeypatch.setattr(build, "STUDENT", True)
    policies.write_text("tick: {privacy: false}\nauto_submit: true\n")
    assert profile.load_policies()["tick"]["privacy"] is True and profile.load_policies()["auto_submit"] is False
    state.write_text(json.dumps({"tick": {"checks": True}, "auto_submit": True, "auto_submit_wait": 1}))
    rules = profile.load_policies()
    assert rules["tick"] == DEFAULTS | {"checks": True} and rules["auto_submit_wait"] == 10
    applicant = tmp_path / "applicant-profile.yaml"
    applicant.write_text("identity: {}\n")
    assert auto_submit.on(profile.ApplicantProfile.load(applicant)) is True


# Fault (KAN-1082 review): a Developer checkout's profile with its own policies.yaml beside it turns Auto-submit on
# and picks a wait, and the countdown reads only the data folder's, so no form ever counts down; or a change there
# during the run is not read.
def test_auto_submit_reads_the_policies_beside_a_profile_as_they_are_now(mine, tmp_path):
    applicant = tmp_path / "elsewhere" / "applicant-profile.yaml"
    applicant.parent.mkdir()
    applicant.write_text("identity: {}\n")
    beside = applicant.parent / "policies.yaml"
    beside.write_text("auto_submit: true\nauto_submit_wait: 20\n")
    loaded = profile.ApplicantProfile.load(applicant)
    assert auto_submit.on(loaded) is True and auto_submit.wait_s(loaded) == 20 * 60
    beside.write_text("auto_submit: false\n")
    assert auto_submit.on(loaded) is False


def box(label, *options, required=True):
    return Question(name=label, label=label, kind="select", required=required, options=options)


# A real kind of box for each switch, worded as Settings' example says.
BOXES = {
    "privacy": box("I have read and agree to the Privacy Policy.", "I agree"),
    "truth": box("I certify that the information I provided is true and complete.", "I certify"),
    "policies": box("I agree to the Terms of Use.", "I agree"),
    "texts": box("I agree to receive text messages about my application.", "Yes", "No"),
    "job_alerts": box("Sign me up for job alerts about future opportunities.", "Yes", "No"),
    "marketing": box("Send me marketing emails and newsletters.", "Yes", "No"),
    "checks": box("Are you willing to undergo a background check?", "Yes", "No"),
}


def planned(question, tick):
    """The plan's answer to `question` with the switches `tick`, on the sample profile."""
    applicant = profile.ApplicantProfile.load(home.SAMPLE / "applicant-profile.yaml")
    applicant._policies = applicant._policies | {"tick": tick}
    posting = Posting("p", "Acme", "Intern", "https://jobs.lever.co/acme/1", "lever")
    return fill_engine.plan([question], posting, applicant).answers.get(question.name)


# Fault: Settings says a switch decides a kind of box, and the Fill engine ticks it with the switch off, or leaves it
# with the switch on; or an opt-in that is off answered other than No.
@pytest.mark.parametrize("name", list(BOXES))
def test_each_switch_decides_its_kind_of_box(name):
    assert [c[0] for c in tick_settings.CATEGORIES] == list(DEFAULTS)
    question, on = BOXES[name], dict.fromkeys(DEFAULTS, True)
    assert planned(question, on) == question.options[0]
    off = planned(question, on | {name: False})
    assert off == ("No" if name in ("texts", "job_alerts", "marketing") else None)


# Fault: a legal waiver ticked because every switch is on (tick_settings.NEVER).
def test_no_switch_ticks_a_legal_waiver():
    assert planned(box("I agree to binding arbitration and waive a jury trial.", "I agree"), dict.fromkeys(DEFAULTS, True)) is None


class _Policies:
    def __init__(self, tick):
        self.tick = tick

    def policy(self, key):
        return self.tick if key == "tick" else None


# Fault: the drive guard's marketing flag set while job alerts are off, so a model could tick a job-alerts box the
# guard reads as marketing; or its texts flag not following the texts switch.
@pytest.mark.parametrize(("changed", "flags"), [
    ({}, (True, False)),
    ({"texts": False, "marketing": True}, (False, True)),
    ({"marketing": True, "job_alerts": False}, (True, False)),
])
def test_the_drive_guards_opt_ins_follow_the_switches(changed, flags):
    opt_ins = tick_settings.opt_ins(_Policies(DEFAULTS | changed))
    assert (opt_ins["sms_opt_in"], opt_ins["marketing_opt_in"]) == flags


# Fault: Apply's attestation check drops the Posting's company, so at Visa an opt-in that names the employer reads as
# a visa question: the plan decides it as a box and the Filler doesn't (asksAttestation, KAN-1037).
def test_the_attestation_check_reads_the_employers_own_name_as_the_company():
    talent = [Question("q1", "Will you join Visa's talent network?", "select", True, ("Yes", "No"))]
    assert fill_engine.attestations(talent, "Visa") == {"q1"} and fill_engine.attestations(talent) == set()
