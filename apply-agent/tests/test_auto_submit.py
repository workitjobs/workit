"""Auto-submit's eligibility (ADR 0006): only a form that needs nobody goes by itself."""

from dataclasses import dataclass, field, replace
from datetime import date
from types import SimpleNamespace

from apply import auto_submit, build, fill_engine
from apply.model import Posting, Status

TODAY = date(2026, 11, 26)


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


@dataclass
class Tracker:
    submitted: list = field(default_factory=lambda: ["ashby"])
    accounts: list = field(default_factory=list)

    def rows(self):
        return [SimpleNamespace(status=Status.SUBMITTED, job_system=s) for s in self.submitted]

    def employer_accounts(self):
        return self.accounts


def done(**kw) -> Done:
    return Done(Posting(id="1", company="Notion", title="SWE", url="https://jobs.ashbyhq.com/notion/1"), **kw)


def why(d, tracker=None, profile=None):
    return auto_submit.why_not(d, "ready", profile or Profile(), tracker or Tracker(), TODAY)


def test_a_clean_form_on_a_known_job_system_can_go():
    assert why(done()) == ""


def test_a_form_ai_never_checked_waits_for_the_student():
    """Fault: a form filled at the usage limit, with no Pre-submit review, sends itself."""
    assert why(done(no_ai=True)) == auto_submit.NO_AI


def test_anything_that_needs_a_person_keeps_it_for_the_student():
    """Fault: a flagged, essay, paused, target, code-asking, new-account or new-system form is sent unseen."""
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
    assert why(done(why="calibration run: 3 of 10 held")) == auto_submit.HELD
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
    assert why(done(form=essay, why="'Why Notion?' claims what no source backs: 40%"), profile=profile) == auto_submit.HELD


def test_an_account_made_on_an_earlier_day_doesnt_hold_it():
    before = Tracker(accounts=[SimpleNamespace(company="Notion", created=date(2026, 11, 1))])
    assert why(done(), before) == ""


def test_it_is_on_only_when_the_switch_says_true_in_either_build(monkeypatch):
    """Fault: Auto-submit on with the switch not turned on, or the Student build refusing a student who turned it on
    (KAN-1037, D2)."""
    assert auto_submit.on(Profile()) is True
    assert auto_submit.on(Profile(auto_submit=False)) is False
    assert auto_submit.on(Profile(auto_submit="yes")) is False
    monkeypatch.setattr(build, "STUDENT", True)
    assert auto_submit.on(Profile()) is True


def countdown(monkeypatch, board):
    from datetime import datetime

    from fakes import FakeClock

    from apply import rehearsal
    from apply.notify import RecordingNotifier

    monkeypatch.setattr(auto_submit, "desktop", lambda notifier: None)
    monkeypatch.setattr(auto_submit, "WAIT_S", 0)
    run = SimpleNamespace(board=board, clock=FakeClock(datetime(2026, 11, 26, 9)), notifier=RecordingNotifier(), phone=None)
    return rehearsal._Auto(done(outcome=rehearsal.READY), run, Profile(phone_push=False), 0, Tracker())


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


def test_the_countdown_presses_once_and_a_hand_approval_ends_it(monkeypatch):
    from fakes import RecordingBoard

    board = RecordingBoard()
    auto = countdown(monkeypatch, board)
    assert [auto.due(), auto.due()] == [True, False]
    auto = countdown(monkeypatch, board)
    assert [auto.due(asked=True), auto.due()] == [True, False]


def test_a_box_ticked_from_the_facts_is_listed_but_a_box_left_to_the_student_waits():
    """Fault (KAN-1037, D3): an "Attested from sources" line, listed for the student's check, stops the countdown; or a
    "Yours to tick" line beside it, a box no one ticked, lets the form go."""
    attested = fill_engine.attested_line("I am 18 or older", "you are 18 or older")
    assert why(done(why=attested)) == ""
    assert why(done(why=f"{fill_engine.to_tick('I agree to the arbitration agreement')}; {attested}")) == auto_submit.HELD


def test_the_student_builds_countdown_starts_with_no_notification_module(monkeypatch):
    """Fault: the Student build's first form that can go imports apply.notify, which the app doesn't compile
    (build.DEVELOPER), and the held form's countdown crashes."""
    import sys
    from datetime import datetime

    from fakes import FakeClock, RecordingBoard

    from apply import rehearsal

    monkeypatch.setattr(build, "STUDENT", True)
    monkeypatch.setitem(sys.modules, "apply.notify", None)  # an import of it raises, as in the app
    monkeypatch.setattr(auto_submit, "WAIT_S", 0)
    board = RecordingBoard()
    run = SimpleNamespace(board=board, clock=FakeClock(datetime(2026, 11, 26, 9)), notifier=None, phone=None)
    auto = rehearsal._Auto(done(outcome=rehearsal.READY), run, Profile(phone_push=False), 0, Tracker())
    assert board.captions[0]["auto_at"] and auto.due() is True
