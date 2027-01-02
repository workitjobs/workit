"""Seam 1: whole runs with several Workers, Max usage limits and interruptions."""

from datetime import datetime

import pytest
from conftest import ARC_FORM, ARC_URL, FIXTURES
from fakes import (
    FakeClaude,
    FakeClock,
    FakeJobServer,
    FakeMailbox,
    Killed,
    RecordingBoard,
    ScriptedUsage,
)
from test_claude_answers import ResearchForm
from test_claude_answers import run as run_form
from test_run import a_profile

from apply.adapters import Adapters, UsageLimitHit, UsageReading
from apply.cli import main
from apply.model import Posting
from apply.orchestrator import INTERRUPTED_SUBMIT
from apply.tracker import InMemoryTracker

START = datetime(2026, 10, 15, 9, 30)
RESET = datetime(2026, 10, 16, 10, 0)  # a day later, so it shows in Date applied


class PostingsFeed:
    """A Feed of `count` Postings at different companies. All are copies of
    the saved Arc form (FakeJobServer ignores the `copy` parameter)."""

    def __init__(self, count: int):
        self._postings = [
            Posting(id=f"posting-{n}", company=f"Company {n}", title="Software Engineer Intern", url=f"{ARC_URL}?copy={n}")
            for n in range(1, count + 1)
        ]

    def postings(self) -> list[Posting]:
        return self._postings


class RefusedAtTheLimit(FakeClaude):
    """Claude refusing each call while `usage` reads limited, as the live one does once the limit is hit."""

    def __init__(self, usage: ScriptedUsage):
        super().__init__()
        self._usage = usage

    def ask_kind(self, kind: str, data: dict) -> dict:
        if (reading := self._usage.reading()).limited:
            raise UsageLimitHit(reading.resets_at)
        return super().ask_kind(kind, data)


def run(job_server, *, postings=3, workers=3, usage=None, clock=None, tracker=None, claude=None,
        profile=FIXTURES / "profile.yaml", **more) -> InMemoryTracker:
    tracker = tracker if tracker is not None else InMemoryTracker()
    adapters = Adapters(
        feed=PostingsFeed(postings),
        tracker=tracker,
        site=job_server,
        claude=claude or FakeClaude(),
        mailbox=FakeMailbox(),
        usage=usage or ScriptedUsage(),
        clock=clock or FakeClock(START),
        **more,
    )
    main(["run", "--profile", str(profile), "--workers", str(workers)], adapters=adapters)
    return tracker


def statuses(tracker: InMemoryTracker) -> dict[str, str]:
    return {row.application_id: str(row.status) for row in tracker.rows()}


def test_workers_fill_in_parallel_each_in_its_own_worker_profile():
    # Every form waits until three are open at once, so this only passes if
    # three Workers fill at the same time.
    with FakeJobServer(ARC_FORM, together=3) as job_server:
        tracker = run(job_server, postings=3, workers=3)

    assert statuses(tracker) == {f"posting-{n}": "submitted" for n in (1, 2, 3)}
    assert len(job_server.submissions) == 3
    assert sorted(job_server.workers) == [0, 1, 2]


@pytest.mark.parametrize("used", [
    UsageReading(five_hour=0.85, five_hour_resets_at=RESET, weekly=0.2),
    UsageReading(five_hour=0.2, weekly=0.70, weekly_resets_at=RESET),
], ids=["85% of the five-hour window", "70% of the week"])
def test_no_application_starts_past_a_threshold_until_the_window_resets(used):
    clock, board = FakeClock(START), RecordingBoard()
    with FakeJobServer(ARC_FORM) as job_server:
        # The first Application pushes usage past the threshold until RESET.
        usage = ScriptedUsage(lambda: used if job_server.submissions and clock.now() < RESET else UsageReading())
        tracker = run(job_server, postings=2, workers=1, usage=usage, clock=clock, board=board)

    assert clock.slept == [RESET]
    assert statuses(tracker) == {"posting-1": "submitted", "posting-2": "submitted"}
    dates = {row.application_id: row.date_applied for row in tracker.rows()}
    assert dates == {"posting-1": START.date(), "posting-2": RESET.date()}
    assert len(job_server.submissions) == 2
    # The window says it is paused, and when it goes on, then that it goes on.
    assert (board.runs[0]["mode"], board.runs[0]["queued"], board.runs[0]["today"]) == ("run", 2, 0)
    paused = board.runs.index({"paused_until": RESET.isoformat(timespec="minutes")})
    assert board.runs[paused + 1] == {"paused_until": None}


def test_applications_keep_starting_just_under_the_thresholds():
    clock = FakeClock(START)
    usage = ScriptedUsage(lambda: UsageReading(five_hour=0.84, weekly=0.69, five_hour_resets_at=RESET))
    with FakeJobServer(ARC_FORM) as job_server:
        tracker = run(job_server, postings=2, workers=1, usage=usage, clock=clock)

    assert clock.slept == []
    assert {row.date_applied for row in tracker.rows()} == {START.date()}


def test_a_limit_hit_pauses_every_worker_then_resumes_after_the_reset():
    paused_rows = []
    clock = FakeClock(START, on_sleep=lambda: paused_rows.append(statuses(tracker)))
    tracker = InMemoryTracker()
    with FakeJobServer(ARC_FORM, together=3) as job_server:
        # The limit is hit while all three Workers have a form open: each one's next call is refused.
        usage = ScriptedUsage(lambda: (
            UsageReading(five_hour=1.0, limited=True, resets_at=RESET)
            if len(job_server.workers) >= 3 and clock.now() < RESET else UsageReading()
        ))
        run(job_server, postings=3, workers=3, usage=usage, clock=clock, tracker=tracker,
            claude=RefusedAtTheLimit(usage))

    assert paused_rows == [{f"posting-{n}": "paused" for n in (1, 2, 3)}]
    assert clock.slept == [RESET]
    assert statuses(tracker) == {f"posting-{n}": "submitted" for n in (1, 2, 3)}
    assert {row.date_applied for row in tracker.rows()} == {RESET.date()}
    assert len(job_server.submissions) == 3


def test_a_form_whose_last_call_reaches_the_limit_is_sent_not_filled_again():
    # Fault: the check before submit pausing at the limit. WorkIt checks its Usage cap before each call, so the
    # pre-submit review can be the call that reaches it: the form was filled, paused at submit, then filled again
    # from the start after the reset, its tokens spent twice.
    clock, claude = FakeClock(START), FakeClaude()
    usage = ScriptedUsage(lambda: (
        UsageReading(limited=True, resets_at=RESET)
        if any(asked["kind"] == "presubmit.review" for asked in claude.kinds) and clock.now() < RESET
        else UsageReading()
    ))
    with FakeJobServer(ARC_FORM) as job_server:
        tracker = run(job_server, postings=1, workers=1, usage=usage, clock=clock, claude=claude)

    assert clock.slept == [] and len(job_server.submissions) == 1
    assert statuses(tracker) == {"posting-1": "submitted"}
    assert {row.date_applied for row in tracker.rows()} == {START.date()}


@pytest.mark.parametrize("refused", ["presubmit.review", "essays.write"])
def test_a_live_run_never_submits_a_form_ai_was_refused_on_at_the_limit(refused, tmp_path):
    """Fault: a rehearsal's form goes on at the limit without AI, for the student to check; a live run submits by
    itself, so one that went on too would send a form that nobody checked, or with its essay blank."""
    class Refused(FakeClaude):
        def ask_kind(self, kind: str, data: dict) -> dict:
            if kind == refused and clock.now() < RESET:
                refusals.append(kind)
                raise UsageLimitHit(RESET)
            return super().ask_kind(kind, data)

    sent_before_reset, refusals = [], []
    clock = FakeClock(START, on_sleep=lambda: sent_before_reset.append(len(job_server.submissions)))
    limited = lambda: UsageReading(limited=True, resets_at=RESET, capped=True) \
        if refusals and clock.now() < RESET else UsageReading()
    # Arc's form asks no essay. A letter with every form, optional there, gives AI one to write.
    claude = Refused(essays={"Cover Letter": "I build software that has to work the first time."})
    profile = a_profile(tmp_path / "mine", "cover_letter: always\n")
    with FakeJobServer(ARC_FORM) as job_server:
        tracker = run(job_server, postings=1, workers=1, usage=ScriptedUsage(limited), clock=clock, claude=claude,
                      profile=profile)

    assert refusals == [refused]
    assert sent_before_reset == [0] and clock.slept == [RESET]
    assert statuses(tracker) == {"posting-1": "submitted"} and len(job_server.submissions) == 1


def test_a_second_run_never_reapplies():
    tracker = InMemoryTracker()
    with FakeJobServer(ARC_FORM) as job_server:
        run(job_server, postings=1, tracker=tracker)
        run(job_server, postings=1, tracker=tracker)

    assert statuses(tracker) == {"posting-1": "submitted"}
    assert len(job_server.submissions) == 1


def test_a_run_killed_mid_application_is_finished_by_the_next_run_with_one_submission():
    tracker = InMemoryTracker()
    with FakeJobServer(ARC_FORM, kill="open") as job_server:
        with pytest.raises(Killed):
            run(job_server, postings=1, tracker=tracker)
        assert job_server.submissions == []

        run(job_server, postings=1, tracker=tracker)

    assert statuses(tracker) == {"posting-1": "submitted"}
    assert len(job_server.submissions) == 1


def test_a_run_killed_just_after_submitting_is_never_submitted_again():
    tracker = InMemoryTracker()
    with FakeJobServer(ARC_FORM, kill="submit") as job_server:
        with pytest.raises(Killed):
            run(job_server, postings=1, tracker=tracker)

        run(job_server, postings=1, tracker=tracker)

    assert len(job_server.submissions) == 1
    [row] = tracker.rows()
    assert row.status == "handoff"
    assert "may have been submitted" in row.reason


class SubmitBreaks(ResearchForm):
    """The submit click goes out, then the confirmation never shows."""

    def submit(self, page):
        super().submit(page)
        raise TimeoutError("no confirmation in 30 s")


def test_a_submit_that_errors_is_a_handoff_that_may_have_been_submitted(monkeypatch):
    form = SubmitBreaks("Northwood Space")

    row = run_form(monkeypatch, form, FakeClaude())

    assert len(form.submitted) == 1
    assert row.status == "handoff"
    assert row.reason.startswith(INTERRUPTED_SUBMIT)
    assert "TimeoutError" in row.reason
