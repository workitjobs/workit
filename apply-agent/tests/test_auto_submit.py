"""Auto-submit's eligibility (ADR 0006): only a form that needs nobody goes by itself."""

from dataclasses import dataclass, field, replace
from datetime import date
from types import SimpleNamespace

import pytest

from apply import auto_submit, build, fill_engine
from apply.model import Posting, Status
from apply.reasons import Kind, Reason, joined

TODAY = date(2026, 11, 26)


@pytest.fixture(autouse=True)
def settings_now(monkeypatch):
    """Auto-submit's switch and wait as Settings keeps them now (auto_submit.chosen): on, 10 minutes, unless a test
    changes them."""
    now = {"auto_submit": True, "auto_submit_wait": 10}
    monkeypatch.setattr(auto_submit, "chosen", lambda: now)
    return now


class Profile:
    def __init__(self, **policies):
        self._policies = {"auto_submit": True, "target_companies": ["Stripe"]} | policies

    def policy(self, key):
        return self._policies.get(key)


@dataclass
class Done:
    posting: Posting
    outcome: str = "ready"
    problems: tuple = ()
    missing: tuple = ()
    legal: tuple = ()
    left_behind: tuple = ()
    history: tuple = ()
    form: object = None
    saved: object = None
    why: str = ""
    no_ai: bool = False
    title: str = ""
    reasons: tuple = ()


@dataclass
class Tracker:
    submitted: list = field(default_factory=lambda: ["ashby"])
    accounts: list = field(default_factory=list)

    def rows(self):
        return [SimpleNamespace(status=Status.SUBMITTED, job_system=s) for s in self.submitted]

    def employer_accounts(self):
        return self.accounts


def done(**kw) -> Done:
    kw.setdefault("why", joined(kw.get("reasons", ())))  # a held Result's words are its reasons joined (worker._apply)
    return Done(Posting(id="1", company="Notion", title="SWE", url="https://jobs.ashbyhq.com/notion/1"), **kw)


def why(d, tracker=None, profile=None):
    return auto_submit.why_not(d, "ready", profile or Profile(), tracker or Tracker(), TODAY)


def test_a_clean_form_on_a_known_job_system_can_go():
    assert why(done()) == ""


def test_a_form_ai_never_checked_waits_for_the_student():
    """Fault: a form filled at the usage limit, with no Pre-submit review, sends itself."""
    assert why(done(no_ai=True)) == auto_submit.NO_AI


def test_anything_that_needs_a_person_keeps_it_for_the_student():
    """Fault: a flagged, essay, paused, target, code-asking, new-account or new-system form is sent unseen, or one
    whose Record wasn't saved."""
    essay = SimpleNamespace(written=[SimpleNamespace(essay=object())])
    assert why(done(outcome="handoff")) == auto_submit.NOT_READY
    assert why(done(problems=("Pre-submit review: GPA",))) == auto_submit.FLAGGED
    assert why(done(missing=("Why us?",))) == auto_submit.FLAGGED
    assert why(done(legal=(("Sponsorship", "says no"),))) == auto_submit.FLAGGED
    assert why(done(form=essay)) == auto_submit.ESSAY
    assert why(done(history=("10:00 Paused: captcha",))) == auto_submit.PAUSED
    stripe = done()
    stripe.posting = replace(stripe.posting, company="Stripe")
    assert why(stripe) == auto_submit.TARGET
    gh = done()
    gh.posting = replace(gh.posting, url="https://job-boards.greenhouse.io/notion/jobs/1")
    assert why(gh, Tracker(submitted=["greenhouse"])) == auto_submit.CODE.format("greenhouse")
    made = Tracker(accounts=[SimpleNamespace(company="Notion", created=TODAY)])
    assert why(done(), made) == auto_submit.ACCOUNT
    assert why(done(), Tracker(submitted=["lever"])) == auto_submit.NEW_SYSTEM.format("ashby")
    assert why(done(left_behind=(("GPA", "3.9"),))) == auto_submit.FLAGGED
    assert why(done(reasons=(Reason(Kind.CALIBRATION, "Calibration run: Application 3 of 10"),))) == auto_submit.HELD
    from apply.rehearsal import Rehearsed

    unsaved = Rehearsed(done().posting, "ready")
    unsaved.add(Reason(Kind.RECORD, "Record not saved: disk full"))
    assert why(unsaved) == auto_submit.HELD
    assert why(done(saved=SimpleNamespace(essays="Why Notion? (cover letter file)"))) == auto_submit.ESSAY
    nameless = done()
    nameless.posting = replace(nameless.posting, company="")
    assert why(nameless) == auto_submit.NO_COMPANY
    other = done()
    other.posting = replace(other.posting, url="https://careers.example.com/jobs/1")
    assert why(other, Tracker(submitted=["other"])) == auto_submit.NEW_SYSTEM.format("other")


def test_auto_submit_essays_lets_a_checked_essay_go_but_never_a_held_one():
    """Fault: auto_submit_essays ignored (auto-submit still waits on every essay), or sending an essay a check held."""
    essay = SimpleNamespace(written=[SimpleNamespace(essay=object())])
    profile = Profile(auto_submit_essays=True)
    assert why(done(form=essay), profile=profile) == ""
    held = Reason(Kind.PLAN, "'Why Notion?' claims what no source backs: 40%")
    assert why(done(form=essay, reasons=(held,)), profile=profile) == auto_submit.HELD


def test_an_account_made_on_an_earlier_day_doesnt_hold_it():
    before = Tracker(accounts=[SimpleNamespace(company="Notion", created=date(2026, 11, 1))])
    assert why(done(), before) == ""


def test_it_is_on_only_when_the_switch_says_true_in_either_build(monkeypatch, settings_now):
    """Fault: Auto-submit on with the switch not turned on, or the Student build refusing a student who turned it on
    (KAN-1037, D2), or on after the student turned it off in Settings during the run (KAN-1082)."""
    assert auto_submit.on(Profile()) is True
    assert auto_submit.on(Profile(auto_submit=False)) is False
    assert auto_submit.on(Profile(auto_submit="yes")) is False
    monkeypatch.setattr(build, "STUDENT", True)
    assert auto_submit.on(Profile()) is True
    settings_now["auto_submit"] = False  # the run's copy still says on
    assert auto_submit.on(Profile()) is False


def test_a_setting_that_cant_be_read_is_off(monkeypatch):
    """Fault: an app.json or policies.yaml Apply can't read leaves Auto-submit on, or stops the hold with an error."""
    from apply import profile

    monkeypatch.undo()  # the real chosen()
    monkeypatch.setattr(profile, "load_policies", lambda: {}["broken"])
    assert auto_submit.chosen() == {"auto_submit": False, "auto_submit_wait": 10}


def countdown(monkeypatch, board):
    from datetime import datetime

    from fakes import FakeClock

    from apply import rehearsal
    from apply.notify import RecordingNotifier

    monkeypatch.setattr(auto_submit, "desktop", lambda notifier: None)
    monkeypatch.setattr(auto_submit, "wait_s", lambda: 0)
    run = SimpleNamespace(board=board, clock=FakeClock(datetime(2026, 11, 26, 9)), notifier=RecordingNotifier(), phone=None)
    return rehearsal._Auto(done(outcome=rehearsal.READY), run, Profile(phone_push=False), 0, Tracker())


def test_the_countdown_waits_the_minutes_settings_chose(monkeypatch, settings_now):
    """Fault: Auto-submit waits ten minutes, or the wait the run started with, whatever Settings chose since; or its
    notice names another wait than it keeps."""
    import time
    from datetime import datetime

    from fakes import FakeClock, RecordingBoard

    from apply import rehearsal
    from apply.notify import RecordingNotifier

    monkeypatch.setattr(auto_submit, "desktop", lambda notifier: None)
    board, notifier = RecordingBoard(), RecordingNotifier()
    run = SimpleNamespace(board=board, clock=FakeClock(datetime(2026, 11, 26, 9)), notifier=notifier, phone=None)
    settings_now["auto_submit_wait"] = 30  # chosen during the run: the Start's copy says 5
    began = time.time()
    rehearsal._Auto(done(outcome=rehearsal.READY), run, Profile(phone_push=False, auto_submit_wait=5), 0, Tracker())
    assert 30 * 60 <= board.captions[0]["auto_at"] - began < 30 * 60 + 5
    assert "in 30 minutes" in notifier.sent[0][1]


def test_an_answer_apply_changes_on_the_page_ends_the_countdown(monkeypatch):
    """Fault: an answer changed in the wait (Ask Claude, a regenerate, the window) goes out unchecked."""
    from fakes import RecordingBoard

    board = RecordingBoard()
    auto = countdown(monkeypatch, board)
    assert board.captions[0]["auto_at"]
    auto.stop()
    assert board.captions[0]["auto_at"] is None
    assert board.captions[0]["auto_said"] == auto_submit.CHANGED_SAID
    assert auto.due() is False


def test_turned_off_in_settings_the_countdown_never_presses_and_the_next_form_gets_none(monkeypatch, settings_now):
    """Fault (KAN-1082 review): a student turns Auto-submit off during a run, Settings shows it off, and Apply still
    presses Submit when the wait is over, or starts the next held form's countdown from the Start's copy."""
    from fakes import RecordingBoard

    board = RecordingBoard()
    auto = countdown(monkeypatch, board)  # its wait is over at once
    assert board.captions[0]["auto_at"]
    settings_now["auto_submit"] = False
    assert auto.due() is False
    assert board.captions[0]["auto_at"] is None and board.captions[0]["auto_said"] == auto_submit.TURNED_OFF
    countdown(monkeypatch, board := RecordingBoard())
    assert not board.captions.get(0, {}).get("auto_at")


def test_the_countdown_presses_once_and_a_hand_approval_ends_it(monkeypatch):
    from fakes import RecordingBoard

    board = RecordingBoard()
    auto = countdown(monkeypatch, board)
    assert [auto.due(), auto.due()] == [True, False]
    auto = countdown(monkeypatch, board)
    assert [auto.due(asked=True), auto.due()] == [True, False]


def test_a_box_ticked_from_the_facts_is_listed_but_a_box_left_to_the_student_waits():
    """Fault (KAN-1037, D3): an "Attested from sources" line, listed for the student's check, stops the countdown; or a
    "Yours to tick" line beside it, a box no one ticked, lets the form go. Fault (KAN-1082): the words decide, not the
    kind: a hold in an attested line's words lets the form go, or an attested line in other words stops it."""
    attested = Reason(Kind.ATTESTED, fill_engine.attested_line("I am 18 or older", "you are 18 or older"))
    yours = Reason(Kind.TO_TICK, fill_engine.to_tick("I agree to the arbitration agreement"))
    assert why(done(reasons=(attested,))) == ""
    assert why(done(reasons=(yours, attested))) == auto_submit.HELD
    assert why(done(reasons=(Reason(Kind.TO_TICK, attested.text),))) == auto_submit.HELD
    assert why(done(reasons=(Reason(Kind.ATTESTED, "Checked from your profile: you are 18 or older"),))) == ""
    # Fault (KAN-1082): words with no Reason of their own (a hold made without one) let the form go.
    assert why(done(why="Pre-submit review: GPA is wrong")) == auto_submit.HELD
    assert why(done(reasons=(attested,), why=f"{attested.text}; Pre-submit review: GPA is wrong")) == auto_submit.HELD


def test_the_student_builds_countdown_starts_with_no_notification_module(monkeypatch):
    """Fault: the Student build's first form that can go imports apply.notify, which the app doesn't compile
    (build.DEVELOPER), and the held form's countdown crashes."""
    import sys
    from datetime import datetime

    from fakes import FakeClock, RecordingBoard

    from apply import rehearsal

    monkeypatch.setattr(build, "STUDENT", True)
    monkeypatch.setitem(sys.modules, "apply.notify", None)  # an import of it raises, as in the app
    monkeypatch.setattr(auto_submit, "wait_s", lambda: 0)
    board = RecordingBoard()
    run = SimpleNamespace(board=board, clock=FakeClock(datetime(2026, 11, 26, 9)), notifier=None, phone=None)
    auto = rehearsal._Auto(done(outcome=rehearsal.READY), run, Profile(phone_push=False), 0, Tracker())
    assert board.captions[0]["auto_at"] and auto.due() is True
