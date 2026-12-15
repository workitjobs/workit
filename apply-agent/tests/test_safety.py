"""The Safety level (apply.safety): one choice that sets several policies, under the applicant's own keys."""

import json

import pytest

from apply import auto_submit, build, essays, fill_engine, home, profile, safety
from apply.model import Posting, Question


@pytest.fixture
def mine(tmp_path, monkeypatch):
    """The data folder's policies.yaml and app.json, both empty at first."""
    policies, state = tmp_path / "policies.yaml", tmp_path / "app.json"
    monkeypatch.setattr(profile, "OVERRIDE", policies)
    monkeypatch.setattr(safety, "STATE", state)
    return policies, state


# Fault: an applicant who never opened Settings given another level than balanced, in a checkout or the Student build.
@pytest.mark.parametrize("student", [False, True])
def test_no_level_is_balanced(mine, monkeypatch, student):
    monkeypatch.setattr(build, "STUDENT", student)
    rules = profile.load_policies()
    assert rules["safety_level"] == "balanced"
    assert (rules["calibration_run"], rules["high_stakes_job_systems"], rules["auto_submit"]) == (10, ["ashby"], False)
    assert rules["tick_arbitration"] is rules["answer_opinion_questions"] is True
    assert not any(rules[key] for key in ("tick_attestations", "sign_self_id", "auto_submit_essays"))
    assert rules["willing_to_undergo_checks"] is None


# Fault: full_auto left a review-only hold on, or a key the applicant set lost to the level.
def test_full_auto_lifts_the_holds_under_the_applicants_own_keys(mine):
    policies, _ = mine
    policies.write_text("safety_level: full_auto\ncalibration_run: 3\n")
    rules = profile.load_policies()
    assert rules["auto_submit"] is rules["auto_submit_essays"] is rules["sign_self_id"] is True
    assert (rules["high_stakes_job_systems"], rules["hold_high_stakes_essays"]) == ([], False)
    assert rules["calibration_run"] == 3


# Fault: full_auto holding a certification or consent box for the applicant, or balanced ticking one (Lisul, 2026-11-27).
def test_only_full_auto_ticks_every_agreement(mine):
    policies, _ = mine
    for level, ticks in (("careful", False), ("balanced", False), ("full_auto", True)):
        policies.write_text(f"safety_level: {level}\n")
        rules = profile.load_policies()
        assert rules["tick_attestations"] is ticks
        assert rules["willing_to_undergo_checks"] is (True if ticks else None)
    policies.write_text("safety_level: full_auto\ntick_attestations: false\nwilling_to_undergo_checks: false\n")
    rules = profile.load_policies()
    assert rules["tick_attestations"] is rules["willing_to_undergo_checks"] is False


# Fault: the window's choice (app.json) ignored, or put over the level the applicant wrote in policies.yaml.
def test_policies_yaml_beats_the_windows_choice(mine):
    policies, state = mine
    state.write_text(json.dumps({"safety_level": "balanced"}))
    assert profile.load_policies()["tick_arbitration"] is True
    assert profile.load_policies()["sign_self_id"] is False
    policies.write_text("safety_level: careful\n")
    assert profile.load_policies()["tick_arbitration"] is False


# Fault: a misspelt level stopping the run, or kept as a level no policy knows.
def test_an_unknown_level_is_the_default(mine):
    mine[0].write_text("safety_level: yolo\n")
    assert profile.load_policies()["safety_level"] == "balanced"


# Fault: a level lifting a hard guard (the caps, captchas, live runs), whatever the applicant chose.
def test_no_level_sets_a_hard_guard():
    keys = {level: set(rules) for level, rules in safety.LEVELS.items()}
    assert all(not rules & safety.HARD_GUARDS for rules in keys.values())
    assert len({frozenset(rules) for rules in keys.values()}) == 1  # each level sets every key it names


# Fault: the Student build reading a level from a policies.yaml, or auto-submitting at full_auto.
def test_the_student_build_keeps_its_level_in_app_json(mine, monkeypatch, tmp_path):
    policies, state = mine
    monkeypatch.setattr(build, "STUDENT", True)
    policies.write_text("safety_level: full_auto\n")
    assert profile.load_policies()["safety_level"] == "balanced"
    state.write_text(json.dumps({"safety_level": "full_auto"}))
    rules = profile.load_policies()
    assert rules["sign_self_id"] is True
    applicant = tmp_path / "applicant-profile.yaml"
    applicant.write_text("identity: {}\n")
    assert auto_submit.on(profile.ApplicantProfile.load(applicant)) is False


def asks(label, *options, kind="select"):
    return Question(name=label, label=label, kind=kind, required=True, options=options)


def opinion(label):
    return asks(label, kind="textarea")


# Settings' words (safety.DIFFERENCES, ALWAYS) against what the Fill engine plans: forms' questions for each row, and
# for each line of ALWAYS, and whether Auto Apply does it at careful, balanced and full_auto.
# Fault: Settings tells a student that a level leaves a box to them, and the plan ticks or signs it; or the reverse.
ROWS = {
    "Consents to share or keep your data": [
        asks("I agree to the Privacy Policy, including sharing my data with partner companies.", "I agree"),
        asks("I consent to the retention of my personal data for 2 years.", "Yes", "No")],
    "Arbitration agreements": [
        asks("Arbitration Agreement: I agree to binding arbitration.", "I agree"),
        asks("I agree to waive a jury trial and class action and to arbitrate.", "I agree")],
    "Opinion questions your experiences and answers don't cover": [
        opinion("What is your favorite product and why?"), opinion("Describe yourself in three words")],
    "Terms of service, certifications and at-will employment": [
        asks("I certify that the information in this application is true and complete.", "I certify"),
        asks("I agree to the Terms of Service.", "I agree"),
        asks("I understand that employment is at-will.", "I understand"),
        asks("I agree to the arbitration agreement and the Terms of Use.", "I agree")],
    "Background, drug and reference checks": [
        asks("Are you willing to take a drug test?", "Yes", "No"),
        asks("Are you willing to undergo a background check?", "Yes", "No"),
        asks("Can you pass a reference check?", "Yes", "No")],
    "Signatures": [
        asks("E-Signature: Full Name", kind="text"), asks("Signature date", kind="text"),
        asks("Please type your initials to acknowledge the statement above.", kind="text"),
        asks("Disability self-identification signature: Name", kind="text")],
}
ALWAYS = {
    0: [asks("I have read and agree to the Privacy Policy.", "I agree"),
        # A notice to acknowledge and nothing more: the engine's privacy kind, ticked from careful up (KAN-1004).
        asks("GDPR Acknowledgement", "I Acknowledge/Accept this Statement"),
        asks("Do you acknowledge and agree to comply with Acme's AI policy during the interview process?", "Yes", "No"),
        asks("I confirm all answers provided by me within this application are true and correct.", "I confirm")],
    1: [asks("Please record a 60 second video introducing yourself (link)", kind="text"),
        asks("Link to your completed take-home challenge", kind="text"),
        asks("Did you use AI to complete this application?", "Yes", "No")],
    2: [asks("I certify that I have a valid driver's license.", "Yes")],
    # Fault: a box no kind of the engine's explains word for word ticked at some level, full_auto too (KAN-1004).
    3: [asks("I acknowledge that I have personally completed this application.", "I acknowledge"),
        asks("I agree to the Code of Conduct.", "I agree"), asks("I agree to a non-compete for 12 months.", "I agree"),
        asks("I agree to the Privacy Policy and the Code of Conduct.", "I agree")],
}


def auto_apply_does(level, questions, policies):
    """Whether Auto Apply does each of `questions` at `level`, by its label: answered in the plan, or an opinion question
    written from the closest facts."""
    policies.write_text(f"safety_level: {level}\n")
    applicant = profile.ApplicantProfile.load(home.SAMPLE / "applicant-profile.yaml")
    posting = Posting("p", "Acme", "Intern", "https://jobs.lever.co/acme/1", "lever")
    # Each alone: one that asks whether AI was used hands off the form's essays.
    return {q.label: essays.closest(q, applicant) if q.kind == "textarea"
            else q.name in fill_engine.plan([q], posting, applicant).answers for q in questions}


def test_settings_says_what_each_level_really_does(mine):
    assert list(ROWS) == [row[0] for row in safety.DIFFERENCES] and list(ALWAYS) == list(range(len(safety.ALWAYS)))
    for at, level in enumerate(safety.LEVELS):
        for asked, _, *cells in safety.DIFFERENCES:
            does = cells[at] != "You"
            assert auto_apply_does(level, ROWS[asked], mine[0]) == {q.label: does for q in ROWS[asked]}, (level, asked)
        for line, questions in ALWAYS.items():
            assert auto_apply_does(level, questions, mine[0]) == {q.label: line == 0 for q in questions}, (level, line)
