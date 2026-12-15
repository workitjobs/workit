"""KAN-1009: a Developer checkout without Claude falls back to the Fill engine when answering a Needs You question.

Before the fix, `_fill_answer()` took the Rescue path (which needs Claude) in a Developer checkout
(`build.STUDENT = False`). With NoClaude, the Rescue raised `AIModelError` and the answer was never placed.
After the fix, the `AIModelError` is caught and the Fill engine fills the field instead.

Also: the hold loop now wraps every answer fill in `driving()` unconditionally, so the submit guard
is on when the Fill engine runs in a Developer checkout.
"""

from unittest.mock import MagicMock

from apply import build, rehearsal
from apply.adapters import AIModelError
from apply.model import Question

# -- helpers ------------------------------------------------------------------

def _page():
    page = MagicMock()
    page.frames = []
    page.title.return_value = "Application - Acme Corp"
    page.url = "https://boards.greenhouse.io/acme/jobs/1234"
    return page


def _adapters(claude_raises=True):
    """An Adapters mock. When `claude_raises` is True, its claude.drive raises AIModelError (NoClaude)."""
    adapters = MagicMock()
    if claude_raises:
        adapters.claude.drive.side_effect = AIModelError("WorkIt Auto Apply doesn't let a model drive the form")
    adapters.board = MagicMock()
    return adapters


def _done(question_label="What is your current visa status?"):
    done = MagicMock()
    done.posting.company = "Acme Corp"
    done.posting.url = "https://boards.greenhouse.io/acme/jobs/1234"
    done.posting.id = "1234"
    done.posting.job_system = "greenhouse"
    done.title = "Software Engineer"
    done.missing = (question_label,)
    done.filled = 7
    done.line.return_value = "ready to submit"
    done.why = ""
    done.warning.return_value = ""
    done.wrong.return_value = ""
    done.holding.return_value = ""
    q = MagicMock(spec=Question)
    q.label = question_label
    q.name = "visa_status"
    q.kind = "text"
    done.questions = [q]
    done.where = {}
    done.files = []
    done.outcome = "ready_to_submit"
    return done


def _profile():
    profile = MagicMock()
    profile.policy.return_value = None
    return profile


# -- tests --------------------------------------------------------------------

def test_fill_answer_falls_back_to_engine_when_claude_raises(monkeypatch):
    """The core KAN-1009 fix: AIModelError from NoClaude is caught and the Fill engine is tried."""
    monkeypatch.setattr(build, "STUDENT", False)

    page = _page()
    adapters = _adapters(claude_raises=True)
    done = _done()
    said = []
    engine_called = []

    # Stub `_engine_fill` to record the call and report success.
    def fake_engine_fill(pg, dn, question, answer, own=""):
        engine_called.append((question, answer))
        return True

    monkeypatch.setattr(rehearsal, "_engine_fill", fake_engine_fill)
    # Stub `_filled_in` so the success path runs without a real page.
    monkeypatch.setattr(rehearsal, "_filled_in", lambda *args, **kwargs: None)

    rehearsal._fill_answer(page, "What is your current visa status?", "US Citizen",
                           adapters, _profile(), 1, done, said.append)

    # The engine was called as the fallback.
    assert engine_called == [("What is your current visa status?", "US Citizen")]
    # The success message was printed, not the error message.
    assert any("filled" in s and "visa status" in s for s in said), f"expected a 'filled' message, got: {said}"
    assert not any("couldn't fill" in s for s in said), f"unexpected failure message in: {said}"


def test_fill_answer_uses_rescue_first_before_falling_back(monkeypatch):
    """In a Developer checkout, the Rescue path is tried first. Only when it raises AIModelError
    does the Fill engine take over."""
    monkeypatch.setattr(build, "STUDENT", False)

    page = _page()
    adapters = _adapters(claude_raises=True)
    done = _done()
    said = []
    rescue_tried = []
    engine_called = []

    def fake_engine_fill(pg, dn, question, answer, own=""):
        engine_called.append(True)
        return True

    monkeypatch.setattr(rehearsal, "_engine_fill", fake_engine_fill)
    monkeypatch.setattr(rehearsal, "_filled_in", lambda *args, **kwargs: None)

    # Patch the Rescue class so we can confirm it was tried.
    import apply.rescue as rescue_mod
    original_rescue = rescue_mod.Rescue

    class TrackedRescue(original_rescue):
        def __init__(self, claude, **kwargs):
            rescue_tried.append(True)
            super().__init__(claude, **kwargs)

    monkeypatch.setattr(rescue_mod, "Rescue", TrackedRescue)

    rehearsal._fill_answer(page, "What is your current visa status?", "US Citizen",
                           adapters, _profile(), 1, done, said.append)

    # Rescue was tried (and raised AIModelError through the mock claude.drive).
    assert rescue_tried, "Rescue should have been tried first"
    # Then the engine filled it.
    assert engine_called, "Fill engine should have been called as fallback"


def test_fill_answer_reports_failure_without_the_fix(monkeypatch):
    """Without the KAN-1009 fix (if AIModelError were not caught), the fill would fail.
    This test simulates that by making both paths fail."""
    monkeypatch.setattr(build, "STUDENT", False)

    page = _page()
    adapters = _adapters(claude_raises=True)
    done = _done()
    said = []

    # Make _engine_fill also fail — simulates the old behavior where the engine was never tried.
    def failing_engine(pg, dn, question, answer, own=""):
        return False

    monkeypatch.setattr(rehearsal, "_engine_fill", failing_engine)

    rehearsal._fill_answer(page, "What is your current visa status?", "US Citizen",
                           adapters, _profile(), 1, done, said.append)

    # With both paths failing, the error message is shown.
    assert any("couldn't fill" in s for s in said), f"expected failure message, got: {said}"


def test_student_build_uses_engine_directly(monkeypatch):
    """The Student build (`build.STUDENT = True`) goes straight to the Fill engine, unchanged by the fix."""
    monkeypatch.setattr(build, "STUDENT", True)

    page = _page()
    adapters = _adapters(claude_raises=False)  # doesn't matter — Rescue is never tried
    done = _done()
    said = []
    engine_called = []

    def fake_engine_fill(pg, dn, question, answer, own=""):
        engine_called.append(True)
        return True

    monkeypatch.setattr(rehearsal, "_engine_fill", fake_engine_fill)
    monkeypatch.setattr(rehearsal, "_filled_in", lambda *args, **kwargs: None)

    rehearsal._fill_answer(page, "What is your current visa status?", "US Citizen",
                           adapters, _profile(), 1, done, said.append)

    assert engine_called, "Student build should use the engine directly"
    assert any("filled" in s for s in said)


def test_developer_with_working_claude_uses_rescue(monkeypatch):
    """A Developer checkout with a working Claude still uses Rescue, not the engine."""
    monkeypatch.setattr(build, "STUDENT", False)

    page = _page()
    done = _done()
    said = []
    engine_called = []

    # Stub the Rescue to succeed without calling Claude.
    import apply.rescue as rescue_mod

    class SucceedingRescue:
        def __init__(self, claude, **kwargs):
            pass

        def field(self, page, question, answer, blank, elsewhere=None):
            return True  # the first call succeeds

    monkeypatch.setattr(rescue_mod, "Rescue", SucceedingRescue)
    monkeypatch.setattr(rehearsal, "_filled_in", lambda *args, **kwargs: None)

    def fake_engine_fill(pg, dn, question, answer, own=""):
        engine_called.append(True)
        return True

    monkeypatch.setattr(rehearsal, "_engine_fill", fake_engine_fill)

    adapters = _adapters(claude_raises=False)
    rehearsal._fill_answer(page, "What is your current visa status?", "US Citizen",
                           adapters, _profile(), 1, done, said.append)

    # The engine was NOT called — Rescue handled it.
    assert not engine_called, "Engine should not be called when Rescue succeeds"
    assert any("filled" in s for s in said)


def test_real_claude_error_propagates_not_swallowed(monkeypatch):
    """A real AIModelError (quota, connection) must NOT be caught by the NoClaude fallback.
    Only errors from NoClaude ('WorkIt Auto Apply doesn't ...') fall back to the engine."""
    monkeypatch.setattr(build, "STUDENT", False)

    page = _page()
    done = _done()
    said = []
    engine_called = []

    import apply.rescue as rescue_mod

    class QuotaRescue:
        def __init__(self, claude, **kwargs):
            pass

        def field(self, page, question, answer, blank, elsewhere=None):
            raise AIModelError("WorkIt's Model route: HTTP 429 rate limited")

    monkeypatch.setattr(rescue_mod, "Rescue", QuotaRescue)

    def fake_engine_fill(pg, dn, question, answer, own=""):
        engine_called.append(True)
        return True

    monkeypatch.setattr(rehearsal, "_engine_fill", fake_engine_fill)

    adapters = _adapters(claude_raises=False)
    rehearsal._fill_answer(page, "What is your current visa status?", "US Citizen",
                           adapters, _profile(), 1, done, said.append)

    # The engine must NOT be called — a real Claude error should propagate, not silently fall back.
    assert not engine_called, "Real AIModelError must not silently fall back to the engine"
    # The outer except catches it and reports the error.
    assert any("429" in s for s in said), "The error message should surface to the user"


def test_driving_guard_is_always_on_in_hold_loop():
    """The hold loop wraps the fill in `driving()` unconditionally, not only when `build.STUDENT` is True.
    This is a source-level check: the guard must not be conditional on the build flag."""
    import inspect
    source = inspect.getsource(rehearsal._Kept.hold)
    # The old code was: `with driving() if build.STUDENT else nullcontext():`
    # The fix changed it to: `with driving():`
    assert "driving() if build.STUDENT" not in source, \
        "The driving() guard in hold() must not be conditional on build.STUDENT (KAN-1009)"
    assert "with driving():" in source, \
        "The hold loop must wrap the fill in driving() unconditionally"
