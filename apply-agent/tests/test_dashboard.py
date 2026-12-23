"""The dashboard: one window with a live tile per Worker, served on
127.0.0.1. Its frames come from a frame source; here a fake one."""

import base64
import json
import queue
import struct
import threading
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from apply import dashboard, rehearsal, worker
from apply.browsers import WorkerBrowsers
from apply.dashboard import (
    READY,
    CdpFrames,
    Dashboard,
    NoFrames,
    grid,
    is_view,
    jpeg_size,
    raise_window,
    summary,
    to_page,
    verdict,
)
from apply.plain import seed_setup
from apply.reasons import Kind, Reason, as_json

JPEG = b"\xff\xd8\xff\xe0 a frame"


class FakeFrames:
    """Stands in for the dashboard's own CDP connection to each Worker's Chrome."""

    def __init__(self, frames: dict[int, bytes]):
        self.frames = frames
        self.inputs: list[tuple[int, dict]] = []

    def frame(self, worker: int) -> bytes | None:
        return self.frames.get(worker)

    def wait(self, worker: int, after: int, timeout: float) -> tuple[bytes | None, int]:
        frame = self.frames.get(worker)
        return (frame, after + 1) if frame else (None, after)

    def input(self, worker: int, event: dict) -> None:
        self.inputs.append((worker, event))

    def chooser(self, worker: int) -> str | None:
        return None


class TickingFrames(FakeFrames):
    """A new frame for every Worker five times a second, as a busy screencast sends them."""

    def wait(self, worker: int, after: int, timeout: float) -> tuple[bytes | None, int]:
        tick = lambda: int(time.monotonic() * 5)
        if tick() <= after:
            time.sleep(min(timeout, 0.2))
        return self.frames.get(worker), tick()


@pytest.fixture
def window():
    """The dashboard's window: a page in a throwaway headless Chromium."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            yield browser.new_page(viewport={"width": 900, "height": 600})
        finally:
            browser.close()


def jpeg(width: int, height: int) -> bytes:
    """The start of a baseline JPEG of that size: SOI, then a SOF0 segment."""
    return b"\xff\xd8\xff\xe0\x00\x04ab\xff\xc0\x00\x11\x08" + height.to_bytes(2, "big") + width.to_bytes(2, "big") + b"\x03"


def get(url: str) -> tuple[int, str, bytes]:
    with urllib.request.urlopen(url) as response:
        return response.status, response.headers["Content-Type"], response.read()


@pytest.mark.parametrize("workers, cells", [(1, (1, 1)), (2, (2, 1)), (3, (2, 2)), (4, (2, 2)), (5, (3, 2)), (9, (3, 3))])
def test_tiles_make_a_grid_of_ceil_sqrt_columns(workers, cells):
    assert grid(workers) == cells


def test_the_page_has_a_tile_per_worker_in_its_grid():
    with Dashboard(3, FakeFrames({})) as board:
        status, kind, page = get(board.url + "/")

    assert (status, kind.split(";")[0]) == (200, "text/html")
    assert page.decode().count('class="tile"') == 3
    assert "repeat(2, minmax(0, 1fr))" in page.decode()  # 3 Workers: 2 columns, 2 rows


def test_the_window_says_sample_data_while_apply_runs_as_the_sample_applicant():
    with Dashboard(1, FakeFrames({}), sample=True) as board:
        assert ">Sample data<" in get(board.url + "/")[2].decode()
    with Dashboard(1, FakeFrames({})) as board:
        assert "Sample data" not in get(board.url + "/")[2].decode()


def test_each_workers_latest_frame_is_served_as_a_jpeg():
    with Dashboard(2, FakeFrames({0: JPEG})) as board:
        assert get(board.url + "/frame/0") == (200, "image/jpeg", JPEG)
        assert get(board.url + "/frame/1")[0] == 204  # no frame yet


def test_each_worker_streams_live_as_mjpeg():
    with Dashboard(2, FakeFrames({1: JPEG})) as board:
        with urllib.request.urlopen(board.url + "/stream/1") as response:
            kind = response.headers["Content-Type"]
            parts = response.read(3 * (len(JPEG) + 80)).split(b"--frame")

    assert kind == "multipart/x-mixed-replace; boundary=frame"
    assert parts[1].startswith(b"\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(JPEG) + JPEG)


def test_every_workers_frames_come_on_one_stream():
    with Dashboard(2, FakeFrames({0: JPEG, 1: JPEG + b"!"})) as board:
        with urllib.request.urlopen(board.url + "/frames") as response:
            data = response.read(2 * (8 + len(JPEG)) + 1)

    first, second = data[:8 + len(JPEG)], data[8 + len(JPEG):]
    assert first == struct.pack(">II", 0, len(JPEG)) + JPEG
    assert second == struct.pack(">II", 1, len(JPEG) + 1) + JPEG + b"!"


def test_a_tile_never_gets_more_frames_than_the_window_can_draw():
    # FakeFrames has a new frame on every call, as six busy screencasts can.
    with Dashboard(1, FakeFrames({0: JPEG})) as board:
        with urllib.request.urlopen(board.url + "/frames") as response:
            started = time.monotonic()
            response.read(10 * (8 + len(JPEG)))

    assert time.monotonic() - started >= 9 * dashboard.FRAME_GAP


def test_the_window_shows_the_frames_it_streams(window):
    shot = window.screenshot(type="jpeg")
    with Dashboard(2, TickingFrames({1: shot})) as board:
        window.goto(board.url + "/#workers")
        window.wait_for_function("document.getElementById('frame-1').naturalWidth > 0", timeout=10_000)


def test_captions_say_what_each_worker_is_on():
    with Dashboard(2, FakeFrames({})) as board:
        board.update(1, company="Arc Boat Company", role="Software Engineering Intern", job_system="greenhouse",
                     status="filling")
        board.update(1, status="ready to submit", line="Arc Boat Company | ... | ready to submit")
        _, kind, state = get(board.url + "/state")

    assert kind == "application/json"
    tiles = json.loads(state)["tiles"]
    assert isinstance(tiles[1].pop("since"), float)  # when it took its status: the window says how long it waits
    assert tiles == [
        {"tone": "idle", "label": "Waiting for the next job", "detail": "", "thread": []},
        {"company": "Arc Boat Company", "role": "Software Engineering Intern", "job_system": "greenhouse",
         "status": "ready to submit", "line": "Arc Boat Company | ... | ready to submit",
         "tone": "ready", "label": READY, "detail": dashboard.verdict({"status": "ready to submit"})["detail"],
         "kind": "ready to submit", "system": "Greenhouse", "thread": []},  # Ask Claude's thread (KAN-638), none yet
    ]


CALIBRATION = "Calibration run: Application 4 of 10, held so you can judge Claude's answers"


@pytest.mark.parametrize("caption, tone, label", [
    ({"status": "filling"}, "filling", "Filling"),
    ({"status": rehearsal.READY, "why": CALIBRATION}, "ready", "Filled, not sent"),
    ({"status": rehearsal.READY, "why": "", "missing": ["Pronouns", "Expected graduation term"]},
     "needs", "Answer a question only you know"),
    ({"status": rehearsal.READY, "why": f"Not filled: school--0: two Stony Brooks; {CALIBRATION}"},
     "needs", "Fix an answer before it's sent"),
    ({"status": rehearsal.READY, "why": "Pre-submit check failed. phone reads 555"},
     "needs", "Fix an answer before it's sent"),
    ({"status": rehearsal.READY, "why": f"Yours to tick: I certify that all of the above information is true; {CALIBRATION}"},
     "needs", "Tick or sign what is yours before it's sent"),
    ({"status": rehearsal.READY, "why": f"Attested from sources: you are 18 or older (I am at least 18); {CALIBRATION}"},
     "needs", "Check what Apply attested from your facts before it's sent"),
    ({"status": rehearsal.SIGN_IN, "why": "jobs.example.com wants a password", "company": "Zipline",
      "job_system": "workday"}, "needs", "Sign in to Zipline's Workday site once"),
    ({"status": "handoff", "why": "Claude fill can't finish this form: a captcha"}, "needs", "Finish this one yourself"),
    ({"status": "held", "why": "Target company: Stripe"}, "needs", "Review and approve before it's sent"),
    ({"status": "missing fact", "why": "Missing fact: Pronouns"}, "needs", "Answer a question only you know"),
    ({"status": rehearsal.FAILED, "why": "TimeoutError: page never loaded"}, "failed",
     "Couldn't finish: the page took too long to respond"),
    ({"status": rehearsal.FAILED, "why": "Not a job posting: a careers home page."}, "failed",
     "Couldn't finish: Not a job posting: a careers home page"),
    ({"status": "not eligible", "why": "Master's only"}, "ended", "Skipped: you don't qualify (Master's only)"),
    ({"status": "closed", "why": ""}, "ended", "Skipped: no longer taking applications"),
    ({"status": "submitted", "why": ""}, "submitted", "Sent"),
    ({"status": "submitted", "why": "", "missing": ["Pronouns"]}, "submitted", "Sent"),
    ({}, "idle", "Waiting for the next job"),
])
def test_each_tile_says_at_a_glance_how_its_application_went(caption, tone, label):
    assert (verdict(caption)["tone"], verdict(caption)["label"]) == (tone, label)


def test_a_check_card_reads_its_reasons_kinds_while_the_tiles_words_are_them_joined():
    """Fault (KAN-1082): the card reads the words: a failed Pre-submit check's second problem, after its own "; ", is
    left off, since only its first part begins "Pre-submit"; and a box ticked from the facts, listed in other words,
    is no check. Fault: reasons kept from a form's held caption under its handoff's words put a Check card on it."""
    failed = "Pre-submit check failed. Email: meant 'a', page shows 'b'; Phone: meant '1', page shows '2'"
    held = {"status": rehearsal.READY, "why": failed, "reasons": as_json([Reason(Kind.CHECK, failed)])}
    assert verdict(held)["why"] == "Email: meant 'a', page shows 'b'; Phone: meant '1', page shows '2'"
    attested = "Checked from your profile: you are 18 or older"
    listed = {"status": rehearsal.READY, "why": attested, "reasons": as_json([Reason(Kind.ATTESTED, attested)])}
    assert verdict(listed)["label"] == dashboard.ATTESTED_CHECK
    handoff = held | {"status": "handoff", "why": "Claude fill can't finish this form: a captcha"}
    assert verdict(handoff)["label"] == "Finish this one yourself"


def test_a_failure_says_what_happened_in_plain_words_with_the_raw_error_kept_for_details():
    shown = verdict({"status": rehearsal.FAILED, "why": "TimeoutError: Page.goto: Timeout 30000ms exceeded"})

    assert shown["detail"] == "Nothing was sent. Apply keeps a note to fix this and tries again"
    assert shown["error"] == "TimeoutError: Page.goto: Timeout 30000ms exceeded"
    assert "error" not in verdict({"status": rehearsal.FAILED, "why": "Not a job posting."})


@pytest.mark.parametrize("key, name", [("greenhouse", "Greenhouse"), ("smartrecruiters", "SmartRecruiters"),
                                       ("workday", "Workday"), ("newsite", "Newsite")])
def test_a_job_system_shows_by_its_proper_name(key, name):
    assert verdict({"status": "filling", "job_system": key})["system"] == name


def test_another_tiles_file_bar_never_covers_the_enlarged_tile(window):
    with Dashboard(2, TickingFrames({0: jpeg(1280, 800), 1: jpeg(1280, 800)})) as board:
        window.goto(board.url + "/#workers")
        window.evaluate("document.getElementById('file-1').hidden = false")
        window.click(".tile[data-k='0'] img")
        window.wait_for_selector(".tile.big[data-k='0']")

        assert not window.is_visible("#file-1")


def test_filled_not_sent_and_sent_never_share_a_colour(window):
    with Dashboard(2, FakeFrames({})) as board:
        board.update(0, status=rehearsal.READY)
        board.update(1, status="submitted")
        window.goto(board.url + "/#workers")
        window.wait_for_function("document.getElementById('banner-1').className.includes('submitted')", timeout=10_000)
        colours = [window.eval_on_selector(f"#banner-{k}", "e => getComputedStyle(e).backgroundColor") for k in (0, 1)]

        assert colours[0] != colours[1]


def test_the_enlarged_tile_keeps_a_failures_raw_error_behind_details(window):
    with Dashboard(1, TickingFrames({0: jpeg(1280, 800)})) as board:
        board.update(0, status=rehearsal.FAILED, why="TimeoutError: Page.goto: Timeout 30000ms exceeded")
        window.goto(board.url + "/#workers")
        window.wait_for_selector("#detail-0 details", state="attached")
        window.click(".tile[data-k='0'] img")

        assert window.inner_text("#detail-0 summary") == "Details"
        assert window.eval_on_selector("#detail-0 details", "e => e.open") is False
        window.click("#detail-0 summary")
        assert "Page.goto: Timeout 30000ms" in window.inner_text("#detail-0 details")


RAW = ["held", "missing fact", "handoff", "needs sign-in", "ready to submit", "not eligible", "Error", "Exception"]


@pytest.mark.parametrize("status, why", [
    ("held", "Target company: Stripe; High-stakes essay: 'Why Stripe?'"), ("missing fact", "Missing fact: Pronouns"),
    ("handoff", "a captcha"), (rehearsal.SIGN_IN, "jobs.example.com wants a password"), (rehearsal.READY, CALIBRATION),
    (rehearsal.FAILED, "TimeoutError: Page.goto: Timeout 30000ms exceeded"), ("not eligible", "Master's only"),
    (rehearsal.FAILED, "KeyError: 'name'"), ("paused", ""), ("closed", ""),
])
def test_no_tile_label_shows_a_raw_status_or_an_error_class(status, why):
    label = verdict({"status": status, "why": why})["label"]
    assert not [raw for raw in RAW if raw in label], label


def test_a_needs_you_tile_says_what_to_do_why_and_what_then_happens():
    held = verdict({"status": "held", "why": f"Target company: Stripe; High-stakes essay: 'Why Stripe?'; {CALIBRATION}"})

    assert (held["kind"], held["do"]) == ("held", "Review and approve before it's sent")
    assert held["why"] == ("Stripe is on your check-first list; it has an essay about the company ('Why Stripe?'); "
                           "it's one of your first 10 applications (4 of 10), so you can check Claude's answers")
    assert held["then"].startswith("Approve it here")
    asked = verdict({"status": "missing fact", "why": "Missing fact: Do you have a driver's license?"})
    assert (asked["kind"], asked["why"]) == ("missing fact", "Do you have a driver's license?")


def test_a_ready_tile_keeps_why_a_run_would_hold_it_for_its_detail():
    detail = verdict({"status": rehearsal.READY, "why": CALIBRATION})["detail"].splitlines()
    assert detail[0].startswith("Nothing has been sent. This page is yours now")
    assert detail[1] == ("In a real run this would wait for your OK: it's one of your first 10 applications (4 of 10), "
                         "so you can check Claude's answers")


DRAFTED = ["Do you have housing within 30 miles of our office? → Yes", "Skill areas → Software, Robotics"]


def test_a_tile_lists_what_claude_drafted_under_its_verdict():
    submitted = verdict({"status": "submitted", "why": "", "drafted": DRAFTED})
    held = verdict({"status": "held", "why": "Target company", "drafted": DRAFTED[:1]})

    assert (submitted["tone"], submitted["label"]) == ("submitted", "Sent")  # a draft needs no one by itself
    assert submitted["detail"] == f"{dashboard.DRAFTED}\n{DRAFTED[0]}\n{DRAFTED[1]}"
    assert held["detail"].splitlines() == ["Target company", held["then"], dashboard.DRAFTED, DRAFTED[0]]


def test_the_enlarged_tile_shows_each_drafted_answer_on_its_own_line(window):
    with Dashboard(2, TickingFrames({0: jpeg(1280, 800)})) as board:
        board.update(0, company="MetOx", status="submitted", why="", drafted=DRAFTED)
        window.goto(board.url + "/#workers")
        window.wait_for_function("document.getElementById('banner-0').className.includes('submitted')", timeout=10_000)
        window.click(".tile[data-k='0'] img")
        window.wait_for_selector(".tile.big[data-k='0'] .detail", state="visible")

        assert window.inner_text("#detail-0").splitlines() == [dashboard.DRAFTED, *DRAFTED]


def test_a_hold_stays_listed_after_its_worker_takes_the_next_application():
    with Dashboard(1, FakeFrames({})) as board:
        board.update(0, company="Stripe", role="SWE Intern", posting_url="https://stripe.example/1", status="filling")
        board.update(0, status="held", why="Target company: Stripe")
        board.update(0, company="Arc", role="Intern", posting_url="https://arc.example/2", status="filling", why="")
        state = board.state()

    [held] = state["items"]
    assert (held["company"], held["status"], held["tone"], held["kind"]) == ("Stripe", "held", "needs", "held")
    assert state["tiles"][0]["company"] == "Arc" and not state["tiles"][0]["why"]
    assert state["summary"] == "nothing sent yet · 1 needs you · 1 filling"


def test_an_application_ending_again_takes_the_place_of_its_last_item():
    with Dashboard(1, FakeFrames({})) as board:
        board.update(0, company="Arc", role="Intern", posting_url="https://arc.example/2", status="filling")
        board.update(0, status=rehearsal.READY)
        board.update(0, status="submitted", why="you submitted it yourself")
        board.update(0, company="Rhombus", role="Intern", posting_url="https://rhombus.example/3", status="filling")
        board.update(0, status="submitted")
        items = board.state()["items"]

    assert [(i["company"], i["status"]) for i in items] == [("Rhombus", "submitted"), ("Arc", "submitted")]
    assert board.state()["summary"].startswith("2 sent")


def test_tiles_and_items_carry_the_logo_sources_job_system_and_progress_apply_has():
    """Fault: the Student window drew a queued job with its initials though WorkIt gave its logo, lost the logo once
    the form's own link took the place of the queue's, or had no job system or progress to show (KAN-871)."""
    queued = "https://www.linkedin.com/jobs/3"
    sources = {"logo_url": "https://www.google.com/s2/favicons?domain=acme.com", "company_domain": "acme.com"}
    with Dashboard(2, FakeFrames({})) as board:
        board.logos({queued: sources, "https://boards.greenhouse.io/y/1": {"logo_url": None, "company_domain": None}})
        board.update(0, company="Acme", role="Intern", link=queued, posting_url="https://jobs.lever.co/acme/3",
                     job_system="lever", status="filling")
        board.update(1, company="Pasted", role="Intern", link="https://jobs.ashbyhq.com/p/1",
                     posting_url="https://jobs.ashbyhq.com/p/1", job_system="ashby", status="filling")
        tiles = board.state()["tiles"]
        board.update(0, status=rehearsal.READY, why=CALIBRATION, filled=17, asked=18, missing=[])
        item = board.state()["items"][0]

    assert (tiles[0]["logo_url"], tiles[0]["company_domain"], tiles[0]["system"]) == (
        sources["logo_url"], "acme.com", "Lever")
    assert "logo_url" not in tiles[1] and "company_domain" not in tiles[1]  # a pasted link: no WorkIt job, initials
    assert (item["company"], item["logo_url"], item["company_domain"], item["system"], item["filled"], item["asked"]) \
        == ("Acme", sources["logo_url"], "acme.com", "Lever", 17, 18)


def test_a_form_that_has_not_read_its_company_yet_is_named_by_its_queued_job():
    """Fault: a picked job's row read "A job" while its form loaded, since only the queued job's logo came along."""
    queued = "https://jobs.lever.co/motorolasolutions/1"
    with Dashboard(1, FakeFrames({})) as board:
        board.logos({queued: {"company": "Motorola Solutions", "title": "Software Intern", "company_domain": "motorolasolutions.com"}})
        board.update(0, link=queued, status="filling")
        named = board.state()["tiles"][0]
        board.update(0, company="Motorola", role="SWE Intern")
        read = board.state()["tiles"][0]

    assert (named["company"], named["role"]) == ("Motorola Solutions", "Software Intern")
    assert (read["company"], read["role"]) == ("Motorola", "SWE Intern")  # what the form says wins


def test_the_windows_title_counts_what_waits_on_lisul(window):
    with Dashboard(2, FakeFrames({})) as board:
        board.update(0, company="Stripe", status="held", why="Target company: Stripe")
        board.update(1, company="Cohere", status="missing fact", why="Missing fact: Pronouns")
        window.goto(board.url + "/#workers")
        window.wait_for_function("document.title === 'Apply (2)'", timeout=10_000)


def test_a_line_on_top_sums_up_every_tile():
    tiles = [{"status": s} | verdict({"status": s}) for s in
             [rehearsal.READY] * 4 + ["handoff", rehearsal.FAILED, "filling", "not eligible", ""]]
    assert summary(tiles) == "nothing sent yet · 1 needs you · 1 filling · 4 filled, not sent · 1 couldn't finish · 1 skipped"
    assert summary([{"status": "held", "tone": "needs"}] * 2 + [{"status": "submitted", "tone": "submitted"}]) \
        == "1 sent · 2 need you"
    assert summary([{"tone": "idle"}]) == "nothing sent yet"


def test_the_window_shows_each_verdict_and_keeps_a_long_reason_inside_its_tile(window):
    why = "Claude fill can't finish this form: " + "the posting opened a sign-in page in a new tab " * 20
    window.set_viewport_size({"width": 480, "height": 320})  # a small window, six tiles
    with Dashboard(6, FakeFrames({})) as board:
        board.update(0, company="Rhombus", status=rehearsal.READY, why=CALIBRATION, filled=17, asked=18, missing=[])
        board.update(4, company="TikTok", status="handoff", why=why)
        window.goto(board.url + "/#workers")
        window.wait_for_function("document.getElementById('banner-4').className.includes('needs')", timeout=10_000)

        assert window.inner_text("#banner-0 .label") == READY
        assert window.inner_text("#banner-0 .fields") == "17 of 18 answers"
        assert window.get_attribute("#banner-4", "title") == f"Finish this one yourself\n{why.strip()}\n" \
            "Nothing was sent. Open it and finish the form, then press Submit"
        label = window.eval_on_selector("#banner-4 .label", "e => [e.scrollWidth > e.clientWidth, e.getBoundingClientRect().right]")
        tile = window.eval_on_selector(".tile[data-k='4']", "e => e.getBoundingClientRect().right")
        assert label[1] <= tile  # inside its tile, cut short with an ellipsis if need be
        assert window.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert window.inner_text("#runline") == "nothing sent yet"


def test_six_streaming_tiles_leave_the_window_room_to_ask_for_their_captions(window):
    # A browser opens at most six connections to one host: six MJPEG streams,
    # one per tile, took them all, and the window never heard how a tile ended.
    shot = window.screenshot(type="jpeg")
    with Dashboard(6, TickingFrames({k: shot for k in range(6)})) as board:
        board.update(5, company="Rhombus", status="ready to submit")
        window.goto(board.url + "/#workers")
        window.wait_for_function("document.getElementById('caption-5').textContent.includes('Rhombus')", timeout=10_000)
        assert window.inner_text("#banner-5 .label") == READY


def test_frames_are_taken_over_cdp_from_a_workers_own_browser(tmp_path):
    form = tmp_path / "form.html"
    form.write_text("<!doctype html><title>Form</title><h1>An application form</h1>")
    browsers = WorkerBrowsers(tmp_path / "profiles", headless=True, channel=None)

    with browsers.open(form.as_uri(), worker=0) as page, CdpFrames(1, browsers.endpoint) as frames:
        deadline = time.monotonic() + 15
        while frames.frame(0) is None and time.monotonic() < deadline:
            page.wait_for_timeout(200)  # the Worker's own thread, meanwhile, keeps its page

    assert frames.frame(0).startswith(b"\xff\xd8")  # a JPEG


def test_a_workers_stream_keeps_moving_while_its_own_thread_is_busy(tmp_path):
    # A Worker thread blocks on `claude -p` for seconds at a time; its tile must stay live.
    form = tmp_path / "form.html"
    form.write_text("<!doctype html><title>Form</title><h1 id=h>Step 1</h1>")
    browsers = WorkerBrowsers(tmp_path / "profiles", headless=True, channel=None)

    with browsers.open(form.as_uri(), worker=0) as page, CdpFrames(1, browsers.endpoint) as frames:
        first, seen = frames.wait(0, 0, 15)
        page.evaluate("setTimeout(() => { document.getElementById('h').textContent = 'Step 2 of the form' }, 500)")
        time.sleep(3)  # the Worker's thread is blocked: nothing pumps its Playwright
        later, moved = frames.wait(0, seen, 0)

    assert first and first.startswith(b"\xff\xd8")
    assert moved > seen and later != first


def test_the_tiles_come_back_after_the_frames_thread_hits_an_error(tmp_path, monkeypatch):
    # An error outside its own guards ended the frames thread for good: every tile froze, and took no input.
    form = tmp_path / "form.html"
    form.write_text("<!doctype html><title>Form</title><input id=name style='position:fixed;left:0;top:0;width:400px;height:40px'>")
    browsers = WorkerBrowsers(tmp_path / "profiles", headless=True, channel=None)
    follow, failed = CdpFrames._follow, []

    def fails_once(self, *args):
        if not failed:
            failed.append(True)
            raise RuntimeError("Browser.contexts: the connection closed")
        return follow(self, *args)

    monkeypatch.setattr(CdpFrames, "_follow", fails_once)
    with browsers.open(form.as_uri(), worker=0) as page, CdpFrames(1, browsers.endpoint) as frames:
        frame, _ = frames.wait(0, 0, 15)
        frames.input(0, {"type": "down", "x": 20, "y": 20, "button": "left", "clicks": 1})
        frames.input(0, {"type": "up", "x": 20, "y": 20, "button": "left", "clicks": 1})
        frames.input(0, {"type": "text", "text": "Lisul"})
        deadline = time.monotonic() + 15
        while page.input_value("#name") != "Lisul" and time.monotonic() < deadline:
            page.wait_for_timeout(200)

        assert failed and frame and frame.startswith(b"\xff\xd8")
        assert page.input_value("#name") == "Lisul"


@pytest.mark.parametrize("width, height, shown", [(1280, 800, True), (1440, 900, True), (1280, 4200, False)])
def test_a_tile_skips_the_tall_frames_of_a_workers_full_page_screenshot(width, height, shown):
    # While a Worker takes its Record's full-page screenshot, Chrome briefly lays the
    # whole form out at once; streamed, the tile would flash a thumbnail of it.
    assert is_view({"deviceWidth": width, "deviceHeight": height}) is shown


def test_a_jpegs_size_is_read_from_its_header():
    assert jpeg_size(jpeg(1280, 800)) == (1280, 800)


@pytest.mark.parametrize("x, y, page", [
    (0, 50, (0, 0)),  # the frame's top-left corner, under a 50 px band the tile letterboxes above it
    (320, 250, (640, 400)),  # its middle: the tile shows it at half size
    (640, 450, (1280, 800)),
    (320, 10, None),  # in the band above it: not on the page
])
def test_a_point_in_a_tile_maps_to_the_page_it_shows(x, y, page):
    # A 640x500 tile showing a 1280x800 frame, fitted (contained) and centred.
    assert to_page(x, y, 640, 500, 1280, 800) == page


def test_clicks_and_keys_in_a_tile_reach_the_workers_page_in_page_coordinates():
    frames = FakeFrames({1: jpeg(1280, 800)})
    with Dashboard(2, frames) as board:
        for event in (
            {"type": "down", "x": 320, "y": 250, "w": 640, "h": 500, "button": "left"},
            {"type": "up", "x": 320, "y": 250, "w": 640, "h": 500, "button": "left"},
            {"type": "wheel", "x": 320, "y": 250, "w": 640, "h": 500, "dx": 0, "dy": 120},
            {"type": "text", "text": "Lisul"},
            {"type": "key", "key": "Backspace"},
            {"type": "key", "key": "Tab", "modifiers": ["Shift", "Hyper"]},
            {"type": "down", "x": 320, "y": 10, "w": 640, "h": 500, "button": "left"},  # off the page: dropped
            {"type": "up", "x": 320, "y": 10, "w": 640, "h": 500, "button": "left"},  # let go off it: at its edge
        ):
            urllib.request.urlopen(urllib.request.Request(board.url + "/input/1", data=json.dumps(event).encode(),
                                                          method="POST", headers=_window(board)))

    assert frames.inputs == [
        (1, {"type": "down", "x": 640, "y": 400, "button": "left", "clicks": 1}),
        (1, {"type": "up", "x": 640, "y": 400, "button": "left", "clicks": 1}),
        (1, {"type": "wheel", "x": 640, "y": 400, "dx": 0, "dy": 120}),
        (1, {"type": "text", "text": "Lisul"}),
        (1, {"type": "key", "key": "Backspace"}),
        (1, {"type": "key", "key": "Tab", "modifiers": ["Shift"]}),
        (1, {"type": "up", "x": 640, "y": 0, "button": "left", "clicks": 1}),
    ]


def test_input_from_a_tile_types_into_a_workers_page_over_cdp(tmp_path):
    form = tmp_path / "form.html"
    form.write_text("<!doctype html><title>Form</title><input id=name style='position:absolute;left:0;top:0;width:400px;height:40px'>")
    browsers = WorkerBrowsers(tmp_path / "profiles", headless=True, channel=None)

    with browsers.open(form.as_uri(), worker=0) as page, CdpFrames(1, browsers.endpoint) as frames:
        frames.input(0, {"type": "down", "x": 20, "y": 20, "button": "left", "clicks": 1})
        frames.input(0, {"type": "up", "x": 20, "y": 20, "button": "left", "clicks": 1})
        frames.input(0, {"type": "text", "text": "Lisul"})
        frames.input(0, {"type": "key", "key": "Backspace"})
        deadline = time.monotonic() + 15
        while page.input_value("#name") != "Lisu" and time.monotonic() < deadline:
            page.wait_for_timeout(200)

        assert page.input_value("#name") == "Lisu"


def test_cmd_a_selects_a_field_and_a_copy_reads_what_is_selected(tmp_path):
    form = tmp_path / "form.html"
    form.write_text("<!doctype html><input id=name value='Lisul Vitigala' style='position:absolute;left:0;top:0;width:400px;height:40px'>")
    browsers = WorkerBrowsers(tmp_path / "profiles", headless=True, channel=None)

    with browsers.open(form.as_uri(), worker=0), CdpFrames(1, browsers.endpoint) as frames:
        frames.input(0, {"type": "down", "x": 20, "y": 20, "button": "left", "clicks": 1})
        frames.input(0, {"type": "up", "x": 20, "y": 20, "button": "left", "clicks": 1})
        frames.input(0, {"type": "key", "key": "a", "modifiers": ["Meta"]})
        copied = frames.input(0, {"type": "copy"})

    assert copied == {"text": "Lisul Vitigala"}


@contextmanager
def a_worker_on(tmp_path, html: str):
    """Worker 0's Chrome open on a page of `html`, kept by a thread of its own
    as a Worker keeps it; yields its browsers and a way to read the page."""
    form = tmp_path / "form.html"
    form.write_text(html)
    browsers = WorkerBrowsers(tmp_path / "profiles", headless=True, channel=None)
    asks, answers, ready = queue.Queue(), queue.Queue(), threading.Event()

    def keep():
        with browsers.open(form.as_uri(), worker=0) as page:
            ready.set()
            while (script := asks.get()) is not None:
                answers.put(script(page) if callable(script) else page.evaluate(script))

    thread = threading.Thread(target=keep, daemon=True)
    thread.start()
    assert ready.wait(30)

    def read(script: str):
        asks.put(script)
        return answers.get(timeout=10)

    try:
        yield browsers, read
    finally:
        asks.put(None)
        thread.join(10)


def until(read, script: str, expected, seconds: float = 10):
    """What `script` reads on the page once it is `expected`, or when `seconds` run out."""
    deadline = time.monotonic() + seconds
    while (value := read(script)) != expected and time.monotonic() < deadline:
        time.sleep(0.2)
    return value


def take_control(window, k: int) -> dict:
    """Click tile `k` to enlarge it and take its browser; returns where its frame now is."""
    window.click(f".tile[data-k='{k}'] img")
    window.wait_for_selector(f".tile.big[data-k='{k}'] .note", state="visible")
    window.wait_for_timeout(300)  # the enlarged tile laid out
    return window.locator(f"#frame-{k}").bounding_box()


TWO_FIELDS = ("<!doctype html><style>input { display: block; width: 90%; height: 45vh; font-size: 40px }</style>"
              "<input id=a><input id=b>")


def test_keys_typed_in_the_window_reach_the_workers_page(tmp_path, window):
    with a_worker_on(tmp_path, TWO_FIELDS) as (browsers, read), CdpFrames(1, browsers.endpoint) as frames, \
            Dashboard(1, frames) as board:
        window.goto(board.url + "/#workers")
        window.wait_for_function("document.getElementById('frame-0').naturalWidth > 0", timeout=10_000)
        frame = take_control(window, 0)
        window.mouse.click(frame["x"] + frame["width"] / 2, frame["y"] + frame["height"] * 0.25)  # field a
        window.keyboard.type("Lisul O'Neil-Vitigala, #42 (SBU) & \"Q\"!?")
        window.keyboard.press("Backspace")
        window.keyboard.press("Tab")
        window.keyboard.type("BC")
        window.keyboard.press("ArrowLeft")
        window.keyboard.type("x")
        window.keyboard.press("Shift+Tab")
        window.keyboard.press("Meta+a")
        window.keyboard.press("Meta+c")
        window.keyboard.type("A")

        assert until(read, "[a.value, b.value]", ["A", "BxC"]) == ["A", "BxC"]


def test_a_select_pressed_in_the_window_opens_its_options_there_to_pick_from(tmp_path, window):
    # Headless Chrome draws no menu for a <select>: the tile draws its options instead.
    html = ("<!doctype html><select id=s style='width: 100%; height: 50vh; font-size: 40px'>"
            "<option>Choose one<option>Yes<option>No</select><script>s.onchange = () => document.title = 'changed'</script>")
    with a_worker_on(tmp_path, html) as (browsers, read), CdpFrames(1, browsers.endpoint) as frames, \
            Dashboard(1, frames) as board:
        window.goto(board.url + "/#workers")
        window.wait_for_function("document.getElementById('frame-0').naturalWidth > 0", timeout=10_000)
        frame = take_control(window, 0)
        window.mouse.click(frame["x"] + frame["width"] / 2, frame["y"] + frame["height"] * 0.2)
        options = window.locator(".menu div")
        options.first.wait_for(timeout=10_000)
        assert options.all_inner_texts() == ["Choose one", "Yes", "No"]
        options.nth(2).dispatch_event("mousedown")

        assert until(read, "[s.value, document.title]", ["No", "changed"]) == ["No", "changed"]
        assert window.locator(".menu").count() == 0


def test_a_file_the_page_asks_for_is_picked_in_the_window(tmp_path, window):
    # Headless Chrome opens no file picker: the tile asks for the file instead.
    html = ("<!doctype html><input id=f type=file style='width: 100%; height: 50vh'>"
            "<script>f.onchange = () => document.title = f.files[0].name + ' ' + f.files[0].size</script>")
    resume = tmp_path / "Lisul Resume.pdf"
    resume.write_bytes(b"%PDF-1.4 a resume")
    with a_worker_on(tmp_path, html) as (browsers, read), CdpFrames(1, browsers.endpoint) as frames, \
            Dashboard(1, frames) as board:
        window.goto(board.url + "/#workers")
        window.wait_for_function("document.getElementById('frame-0').naturalWidth > 0", timeout=10_000)
        frame = take_control(window, 0)
        window.mouse.click(frame["x"] + frame["width"] / 2, frame["y"] + frame["height"] * 0.2)
        window.locator("#file-0").wait_for(timeout=10_000)
        window.set_input_files("#file-0 input", resume)

        assert until(read, "document.title", "Lisul Resume.pdf 17") == "Lisul Resume.pdf 17"
        window.wait_for_selector("#file-0", state="hidden", timeout=5_000)


def test_a_click_on_a_small_tile_only_enlarges_it_and_esc_hands_the_browser_back(window):
    # A click meant to pick a tile must never land on the page: it might be on Submit.
    frames = TickingFrames({0: jpeg(1280, 800)})
    with Dashboard(2, frames) as board:
        window.goto(board.url + "/#workers")
        assert not window.is_visible(".tile[data-k='0'] .note")
        window.click(".tile[data-k='0'] img")
        window.wait_for_selector(".tile.big[data-k='0'] .note", state="visible")
        assert "You're controlling this browser — Esc to return" in window.inner_text(".tile[data-k='0'] .note")
        assert frames.inputs == []

        window.keyboard.press("Escape")
        window.wait_for_selector(".tile.big", state="detached")
        window.wait_for_timeout(500)

    assert frames.inputs == [(0, {"type": "key", "key": "Escape"})]


def test_cmd_v_in_the_window_pastes_the_macs_clipboard_into_the_page(window):
    window.context.grant_permissions(["clipboard-read", "clipboard-write"])
    frames = TickingFrames({0: jpeg(1280, 800)})
    with Dashboard(1, frames) as board:
        window.goto(board.url + "/#workers")
        window.evaluate("navigator.clipboard.writeText('Pasted from the Mac ✓')")
        window.click(".tile[data-k='0'] img")
        window.wait_for_selector(".tile.big")
        window.keyboard.press("Meta+v")
        window.wait_for_timeout(500)

    assert frames.inputs == [(0, {"type": "text", "text": "Pasted from the Mac ✓"})]


class _Done:
    def __init__(self, stdout: str = "", returncode: int = 0):
        self.stdout, self.returncode = stdout, returncode


def test_raise_window_brings_the_dashboard_chrome_to_the_front(monkeypatch, tmp_path):
    calls = []

    def run(cmd, **kwargs):
        calls.append(cmd)
        return _Done("4242\n") if cmd[0] == "pgrep" else _Done("true\n")

    monkeypatch.setattr(dashboard.subprocess, "run", run)
    assert raise_window(tmp_path / "dashboard", system="darwin")
    assert calls[0][-1].startswith("MacOS/Google Chrome --app=") and str(tmp_path / "dashboard") in calls[0][-1]
    assert calls[1][0] == "osascript" and "unix id is 4242" in calls[1][-1]


def test_raise_window_waits_for_the_window_to_be_drawn(monkeypatch, tmp_path):
    answers = iter(["false\n", "false\n", "true\n"])
    monkeypatch.setattr(dashboard.subprocess, "run",
                        lambda cmd, **kwargs: _Done("4242\n") if cmd[0] == "pgrep" else _Done(next(answers)))
    monkeypatch.setattr(dashboard.time, "sleep", lambda s: None)
    assert raise_window(tmp_path / "dashboard", system="darwin")


def test_raise_window_gives_up_when_the_window_never_appears(monkeypatch, tmp_path):
    monkeypatch.setattr(dashboard.subprocess, "run", lambda cmd, **kwargs: _Done())
    monkeypatch.setattr(dashboard.time, "sleep", lambda s: None)
    assert not raise_window(tmp_path / "dashboard", timeout=0, system="darwin")


def test_window_open_says_whether_the_windows_own_chrome_still_runs(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(dashboard.subprocess, "run", lambda cmd, **kwargs: seen.append(cmd) or _Done("4242\n"))
    assert dashboard.window_open(tmp_path / "answers", "darwin")
    assert seen[0][0] == "pgrep" and f"--user-data-dir={tmp_path / 'answers'}" in seen[0][-1]

    monkeypatch.setattr(dashboard.subprocess, "run", lambda cmd, **kwargs: _Done(""))
    assert not dashboard.window_open(tmp_path / "answers", "darwin")


def test_the_page_cannot_be_selected_into_a_blue_wash():
    assert "user-select: none" in dashboard.STYLE  # the tiles: the page served carries it


def test_the_workers_own_upload_still_gets_the_file_picker_while_the_window_watches(tmp_path, window):
    # Live, Claude fill's upload on Jobvite found no file picker: the window had caught it.
    html = ("<!doctype html><input id=f type=file>"
            "<script>f.onchange = () => document.title = f.files[0].name</script>")
    resume = tmp_path / "one-pager.pdf"
    resume.write_bytes(b"%PDF-1.4")

    def upload(page):
        with page.expect_file_chooser(timeout=5_000) as chosen:
            page.click("#f")
        chosen.value.set_files(resume)
        return page.title()

    with a_worker_on(tmp_path, html) as (browsers, read), CdpFrames(1, browsers.endpoint) as frames, \
            Dashboard(1, frames) as board:
        window.goto(board.url + "/#workers")
        window.wait_for_function("document.getElementById('frame-0').naturalWidth > 0", timeout=10_000)

        assert read(upload) == "one-pager.pdf"


def test_a_tile_serves_the_files_its_form_was_sent_and_nothing_else(tmp_path):
    letter = tmp_path / "Test_Person_Cover_Letter.pdf"
    letter.write_bytes(b"%PDF-1.4 a letter")
    (tmp_path / "secret.txt").write_text("not listed")
    with Dashboard(2, FakeFrames({})) as board:
        board.update(1, files=[{"label": "Cover Letter", "name": letter.name, "path": str(letter)}])
        _, kind, body = get(board.url + "/file/1/0")
        missing = [code for url in ("/file/1/1", "/file/0/0", "/file/1/x")
                   if (code := _status(board.url + url)) != 200]

    assert (kind, body) == ("application/pdf", b"%PDF-1.4 a letter")
    assert missing == [404, 404, 404]


def test_a_file_picked_in_a_tile_for_its_page_is_kept_by_its_name_and_listed_on_the_tile(tmp_path):
    resume = tmp_path / "Lisul_Elvitigala_Resume.pdf"
    resume.write_bytes(b"%PDF resume")
    frames = FakeFrames({})
    with Dashboard(1, frames, now=lambda: datetime(2026, 11, 2, 9)) as board:
        board.update(0, company="Appian Corporation", application_id="request-17", status="filling")
        event = {"type": "files", "files": [{"name": "Lisul_Elvitigala_Writing_Sample.pdf",
                                             "data": base64.b64encode(b"%PDF sample").decode()}]}
        urllib.request.urlopen(urllib.request.Request(board.url + "/input/0", data=json.dumps(event).encode(), method="POST",
                                                      headers=_window(board)))
        board.update(0, files=[{"label": "Resume", "name": resume.name, "path": str(resume)}])  # the plan's files, later
        files = board.state()["tiles"][0]["files"]

    [(_, given)] = frames.inputs
    [kept] = given["paths"]
    assert [f["name"] for f in files] == ["Lisul_Elvitigala_Resume.pdf", "Lisul_Elvitigala_Writing_Sample.pdf"]
    assert files[1]["path"] == kept
    assert Path(kept).read_bytes() == b"%PDF sample"
    assert Path(kept).parent == worker.SENT / "2026-11-02" / "appian-corporation-request-17"


def test_show_in_finder_reveals_a_listed_file_only_for_the_window_itself(tmp_path, monkeypatch):
    letter = tmp_path / "Test_Person_Resume.pdf"
    letter.write_bytes(b"%PDF")
    opened = []
    monkeypatch.setattr(seed_setup, "reveal", opened.append)  # each OS's file manager: test_each_os.py
    with Dashboard(1, FakeFrames({})) as board:
        board.update(0, files=[{"label": "Resume", "name": letter.name, "path": str(letter)}])
        reveal = lambda token: _status(board.url + "/reveal/0/0", data=b"", headers={"X-Apply-Token": token})
        codes = (reveal("wrong"), reveal(board.token))

    assert codes == (403, 204)
    assert opened == [letter]


def test_the_window_lists_each_file_sent_with_view_and_show_in_finder(tmp_path, window):
    letter = tmp_path / "Test_Person_Cover_Letter.pdf"
    letter.write_bytes(b"%PDF")
    with Dashboard(2, FakeFrames({})) as board:
        board.update(1, files=[{"label": "Cover Letter", "name": letter.name, "path": str(letter)}])
        window.goto(board.url + "/#workers")
        window.wait_for_function("!document.getElementById('sent-1').hidden", timeout=10_000)
        row = window.locator("#sent-1")

        assert "Attached Test_Person_Cover_Letter.pdf" in row.inner_text()
        assert row.locator("a").get_attribute("href") == "/file/1/0"
        assert row.locator("button").inner_text() == "Show in Finder"
        assert window.locator("#sent-0").is_hidden()


def _status(url: str, data: bytes | None = None, headers: dict | None = None) -> int:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers or {})) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code


# The Inbox: what waits on Lisul, kept after its Worker moves on.

def test_the_inbox_lists_each_ask_most_blocking_first_with_what_to_do_and_one_action(window):
    with Dashboard(3, FakeFrames({}), tracker_url="https://workitjobs.ai/applications", approve=lambda i: "ok") as board:
        board.update(0, company="Stripe", role="SWE Intern", job_system="greenhouse", posting_url="https://s.example/1",
                     application_id="s1", status="held", why="Target company: Stripe")
        board.update(1, company="Cohere", role="ML Intern", posting_url="https://c.example/2", status="missing fact",
                     why="Missing fact: Do you have a valid driver's license?")
        board.update(2, company="Zipline", role="Embedded Intern", job_system="workday", posting_url="https://z.example/3",
                     status=rehearsal.SIGN_IN, why="zipline.wd1.myworkdayjobs.com wants a password")
        board.update(2, company="Arc", posting_url="https://arc.example/4", status="filling")  # its Worker moved on
        window.goto(board.url)
        window.wait_for_selector("#inbox .item", timeout=10_000)
        rows = window.eval_on_selector_all("#inbox .item", "rs => rs.map(r => [r.querySelector('.kind').textContent, "
                                           "r.querySelector('.do').textContent])")
        held = window.locator("#inbox .item", has_text="Stripe")

        assert rows == [["Sign in", "Sign in to Zipline's Workday site once"], ["Question", "Answer a question only you know"],
                        ["Approve", "Review and approve before it's sent"]]
        assert "Stripe · SWE Intern · Greenhouse" in held.inner_text() and "Stripe is on your check-first list" in held.inner_text()
        assert held.locator("button.primary").inner_text() == "Approve"
        assert window.get_attribute("#inbox .item:has-text('Stripe') .who a", "href") == "https://s.example/1"
        assert window.inner_text("#tab-inbox") == "Needs you · 3"


def test_an_inbox_row_whose_page_is_still_open_offers_to_open_it(window):
    with Dashboard(1, TickingFrames({0: jpeg(1280, 800)})) as board:
        board.update(0, company="Harvey", posting_url="https://h.example/1", status="handoff", why="a captcha")
        window.goto(board.url)
        window.click("#inbox button:has-text('Fix here')")

        window.wait_for_selector(".tile.big[data-k='0']")
        assert window.is_visible("#workers") and not window.is_visible("#inbox")


def test_a_dismissed_row_leaves_the_inbox_and_undo_brings_it_back(window):
    with Dashboard(1, FakeFrames({})) as board:
        board.update(0, company="Harvey", posting_url="https://h.example/1", status="handoff", why="a captcha")
        window.goto(board.url)
        window.click("#inbox button.close")

        window.wait_for_selector("text=Nothing needs you right now.")
        window.click("#toast button:has-text('Undo')")
        window.wait_for_selector("#inbox .item:has-text('Harvey')")


def test_failures_fold_away_below_the_asks(window):
    with Dashboard(1, FakeFrames({})) as board:
        board.update(0, company="Harvey", posting_url="https://h.example/1", status="failed",
                     why="TimeoutError: Page.goto: Timeout 30000ms exceeded")
        window.goto(board.url)
        window.wait_for_selector("#inbox .failures", timeout=10_000)

        assert window.inner_text("#inbox .failures summary").startswith("1 couldn't finish · nothing was sent")
        assert not window.is_visible("#inbox .item:has-text('Harvey')")


def held_row(**more):
    from apply.model import Status
    from apply.tracker import Row
    return Row(**({"application_id": "a1", "company": "Stripe", "role": "SWE Intern", "posting_url": "https://s.example/1",
                   "job_system": "greenhouse", "status": Status.HELD, "reason": "Target company: Stripe"} | more))


def test_with_no_run_going_the_inbox_lists_what_the_tracker_says_still_waits(window):
    from apply.model import Status
    rows = [held_row(), held_row(application_id="a2", company="Done Co", approve=True),
            held_row(application_id="a3", company="Cohere", status=Status.MISSING_FACT, missing_fact="Pronouns", reason="")]
    approved = []
    with Dashboard(0, NoFrames(), past=lambda: rows, tracker_url="https://workitjobs.ai/applications",
                   approve=lambda i: approved.append(i) or "Approved.") as board:
        window.goto(board.url)
        window.wait_for_selector("#inbox .item", timeout=10_000)
        names = window.eval_on_selector_all("#inbox .item .name", "ns => ns.map(n => n.textContent)")

        assert names == ["Cohere · SWE Intern · Greenhouse", "Stripe · SWE Intern · Greenhouse"]  # not the approved Hold
        assert window.get_attribute("#history-tracker a", "href") == "https://workitjobs.ai/applications"
        window.click("#inbox .item:has-text('Stripe') button:has-text('Approve')")
        window.wait_for_function("() => !document.querySelector('#inbox .item .name')"
                                 " || ![...document.querySelectorAll('#inbox .item .name')].some(n => n.textContent.startsWith('Stripe'))")
        assert approved == ["a1"]


def post_approve(board, item, token=None, essays=None):
    body = json.dumps({"id": item["id"]} | ({"essays": essays} if essays is not None else {})).encode()
    return urllib.request.urlopen(urllib.request.Request(board.url + "/approve", body,
                                                         {"X-Apply-Token": token or board.token}))


def test_a_hold_is_approved_in_the_window_and_waits_no_more():
    # KAN-544: the Tracker Sheet is gone, so the window's button ticks Approve in Apply's Tracker.
    approved = []
    with Dashboard(0, NoFrames(), past=lambda: [held_row()], approve=lambda i: approved.append(i) or "Approved.") as board:
        [item] = board.state()["items"]
        assert item["kind"] == "held" and board.state()["context"]["approve"] is True
        reply = json.loads(post_approve(board, item).read())

        assert (reply["message"], approved) == ("Approved.", ["a1"])
        assert [i.get("answered") for i in board.state()["items"]] == [True]
        with pytest.raises(urllib.error.HTTPError) as gone:  # a second press: it no longer waits
            post_approve(board, item)
        assert gone.value.code == 404


# A held cell as essays.as_cell writes it: each essay's heading, its Plan line, then its text.
HELD_CELL = ("## Why Stripe?\nPlan: why-company | Hitachi Rail | Payments are infrastructure.\nClaude's draft\n\n"
             "## A project you're proud of?\nMy bus tracker.")


def test_a_held_essay_edited_in_the_window_is_approved_as_edited():
    # The retired Tracker Sheet let Lisul edit a held essay before he ticked Approve: the window does too,
    # one box per question with only its text. The heading and Plan line stay as Apply wrote them.
    approved = []
    approve = lambda i, essay=None: approved.append((i, essay)) or "Approved."
    with Dashboard(1, NoFrames(), past=lambda: [held_row(essay=HELD_CELL)], approve=approve) as board:
        [item] = board.state()["items"]
        assert item["essays"] == [{"question": "Why Stripe?", "text": "Claude's draft"},
                                  {"question": "A project you're proud of?", "text": "My bus tracker."}]
        post_approve(board, item, essays=["My own words", "My bus tracker."])
        board.update(0, company="Arc", role="Intern", posting_url="https://arc.example/1", application_id="arc-1",
                     status="held", why="High-stakes essay: Why Arc?", essay="## Why Arc?\nDraft")
        [live] = [i for i in board.state()["items"] if i["company"] == "Arc"]
        assert live["essays"] == [{"question": "Why Arc?", "text": "Draft"}]
        post_approve(board, live)  # not edited: the row's essay stays

    assert approved == [("a1", HELD_CELL.replace("Claude's draft", "My own words")), ("arc-1", None)]


def test_an_empty_held_essay_is_refused_and_not_approved():
    approved = []
    approve = lambda i, essay=None: approved.append((i, essay)) or "Approved."
    with Dashboard(0, NoFrames(), past=lambda: [held_row(essay=HELD_CELL)], approve=approve) as board:
        [item] = board.state()["items"]
        for essays, said in [(["  ", "My bus tracker."], 'The essay for "Why Stripe?" is empty.'),
                             (["Only one"], "The essays changed since the window showed them.")]:
            with pytest.raises(urllib.error.HTTPError) as refused:
                post_approve(board, item, essays=essays)
            assert refused.value.code == 400 and json.loads(refused.value.read())["error"].startswith(said)
        assert [i.get("answered") for i in board.state()["items"]] == [None]  # it still waits on him

    assert approved == []


def test_lisul_edits_a_held_essay_on_its_card_and_approve_sends_his_words(window):
    approved = []
    approve = lambda i, essay=None: approved.append((i, essay)) or "Approved."
    with Dashboard(0, NoFrames(), past=lambda: [held_row(essay=HELD_CELL)], approve=approve) as board:
        window.goto(board.url)
        card = "#inbox .item:has-text('Stripe')"
        window.wait_for_selector(f"{card} textarea")
        boxes = window.locator(f"{card} textarea")
        # One box per question, each with the essay's text only: no heading or Plan line to edit.
        assert [boxes.nth(i).input_value() for i in range(boxes.count())] == ["Claude's draft", "My bus tracker."]
        assert "Why Stripe?" in window.inner_text(card) and "Plan:" not in window.inner_text(card)
        boxes.first.fill("My own words")
        window.reload()  # the edit is kept until he approves
        assert window.locator(f"{card} textarea").first.input_value() == "My own words"
        assert "Approve sends your edit" in window.inner_text(card)
        window.click(f"{card} button:has-text('Approve')")
        window.wait_for_selector(card, state="detached")
        window.reload()  # approved: the edit is not kept any longer
        assert window.evaluate("sessionStorage.getItem('apply.essays')") == "{}"

    assert approved == [("a1", HELD_CELL.replace("Claude's draft", "My own words"))]


def test_an_approval_from_anywhere_but_the_window_is_refused():
    approved = []
    with Dashboard(0, NoFrames(), past=lambda: [held_row()], approve=approved.append) as board:
        [item] = board.state()["items"]
        with pytest.raises(urllib.error.HTTPError) as refused:
            post_approve(board, item, token="guessed")
    assert refused.value.code == 403 and approved == []


def test_a_tracker_missing_fact_brings_the_options_its_form_offered():
    from apply.model import Question, Status
    from apply.tracker import options_cell
    from apply.worker import choices
    asked = Question("q", "Which offices?", "multi_select", True, ("Select...", "Austin", "Denver"))
    rows = [held_row(status=Status.MISSING_FACT, missing_fact="Which offices?", reason="",
                     missing_fact_options=options_cell(choices(asked)))]
    with Dashboard(0, NoFrames(), past=lambda: rows) as board:
        [item] = board.state()["items"]

    assert item["choices"] == {"Which offices?": {"kind": "multi_select", "options": ["Austin", "Denver"]}}


def test_a_window_that_never_ran_says_what_apply_does_and_the_first_steps(window):
    with Dashboard(0, NoFrames(), past=list) as board:
        window.goto(board.url)
        window.wait_for_selector("#inbox .empty-state", timeout=10_000)
        text = window.inner_text("#inbox")

        assert text.startswith("Apply fills internship applications for you.")
        assert "apply rehearse <job link>" in text and "apply run" in text
        assert "Apply never sends without your OK" in text


def test_with_no_run_and_nothing_waiting_the_inbox_says_when_apply_runs_next(window):
    from datetime import date

    from apply.model import Status
    today = date.today()
    rows = [held_row(status=Status.SUBMITTED, date_applied=today, reason="")]
    with Dashboard(0, NoFrames(), past=lambda: rows, sweep_at="07:00") as board:
        window.goto(board.url)
        window.wait_for_selector("text=All done.", timeout=10_000)

        assert "Next daily check for new jobs at 07:00. 1 sent today." in window.inner_text("#inbox")


def test_a_tracker_that_cant_be_read_still_leaves_the_window_working():
    def unreachable():
        raise OSError("no network")

    with Dashboard(0, NoFrames(), past=unreachable) as board:
        state = board.state()

    assert state["items"] == [] and state["context"]["tracker_error"]


# The status bar: the run as a whole.

def test_a_run_paused_at_a_usage_limit_says_why_and_when_it_goes_on(window):
    with Dashboard(1, FakeFrames({})) as board:
        board.run(mode="run", queued=18, today=7, cap=25)
        window.goto(board.url)
        window.wait_for_function("document.getElementById('runline').textContent.includes('18 queued')", timeout=10_000)
        assert window.inner_text("#mode") == "Live run"
        assert window.inner_text("#runline") == "18 queued · nothing sent yet · 7 of 25 today"

        board.run(paused_until="2026-10-20T14:05")
        window.wait_for_selector("#runline.paused")
        assert window.inner_text("#runline") == "Paused: Claude's usage limit is reached. Picks up again at 14:05."


def test_a_run_paused_at_the_usage_cap_carries_the_paused_flag_and_why():
    with Dashboard(1, FakeFrames({})) as board:
        board.run(mode="rehearsal", queued=2)
        assert board.state()["run"]["paused"] is False
        assert "reason" not in board.state()["run"]

        board.run(paused_until="2026-11-16T00:00")
        run = board.state()["run"]
        assert run["paused"] is True
        assert run["reason"] == "usage cap"
        assert run["paused_until"] == "2026-11-16T00:00"

        board.run(paused_until=None)  # the cap reset: it goes on
        assert board.state()["run"]["paused"] is False


def test_the_daily_cap_shows_in_the_status_bar(window):
    with Dashboard(1, FakeFrames({})) as board:
        board.run(mode="run", cap=25, capped=True, tomorrow=11)
        window.goto(board.url)
        window.wait_for_selector("#runline.paused", timeout=10_000)

        assert window.inner_text("#runline") == "Today's limit reached (25). 11 more go tomorrow."


def test_a_practice_run_says_nothing_will_be_sent_and_what_apply_never_does_alone(window):
    with Dashboard(1, FakeFrames({})) as board:
        board.run(mode="rehearsal", queued=1)
        window.goto(board.url)
        window.wait_for_selector("#mode.rehearsal", timeout=10_000)
        assert window.inner_text("#mode") == "Practice run · nothing is sent"



def test_with_no_run_the_status_bar_says_when_the_daily_check_runs(window):
    with Dashboard(0, NoFrames(), sweep_at="07:00") as board:
        window.goto(board.url)
        window.wait_for_function("document.getElementById('runline').textContent.length > 0", timeout=10_000)

        assert window.inner_text("#runline") == "Idle until the daily check at 07:00"
        assert not window.is_visible("#mode")


# Answering a question only Lisul can answer, from the Inbox.

def test_an_answer_typed_in_the_inbox_is_saved_and_its_row_leaves(window):
    saved = []

    def answer(item, question, text):
        saved.append((item["company"], question, text))
        return "Saved your answer for Cohere: it goes on at the next check."

    with Dashboard(1, FakeFrames({}), answer=answer) as board:
        board.update(0, company="Cohere", posting_url="https://c.example/2", application_id="c2", status="missing fact",
                     why="Missing fact: Do you have a valid driver's license?")
        window.goto(board.url)
        window.fill("#inbox input.answer", "Yes")
        window.press("#inbox input.answer", "Enter")

        window.wait_for_selector("text=Nothing needs you right now.", timeout=10_000)
        assert "Saved your answer for Cohere" in window.inner_text("#toast")
        assert saved == [("Cohere", "Do you have a valid driver's license?", "Yes")]
        assert window.title() == "Apply"


def test_a_question_with_options_is_answered_by_picking_them(window):
    saved = []

    def answer(item, question, text):
        saved.append((question, text))
        return "Saved to your facts: every form that asks it gets this answer."

    choices = {"Authorized to work in the US?": {"kind": "select", "options": ["Yes", "No"]},
               "Which offices?": {"kind": "multi_select", "options": ["Austin", "Boston", "Denver"]}}
    with Dashboard(1, FakeFrames({}), answer=answer) as board:
        board.update(0, company="Acme", posting_url="https://a.example/1", status=rehearsal.READY,
                     missing=list(choices), choices=choices)
        window.goto(board.url)
        window.select_option("#inbox .ask:has-text('Authorized') select", "Yes")
        window.click("#inbox .ask:has-text('Authorized') button:has-text('Save answer')")
        window.wait_for_selector("#inbox .ask:has-text('Authorized')", state="detached", timeout=10_000)
        window.check("#inbox .ask label:has-text('Austin') input")
        window.check("#inbox .ask label:has-text('Denver') input")
        window.click("#inbox .ask button:has-text('Save answer')")

        window.wait_for_selector("text=Nothing needs you right now.", timeout=10_000)
        assert saved == [("Authorized to work in the US?", "Yes"), ("Which offices?", "Austin; Denver")]


def test_a_file_question_offers_this_mac_dropbox_and_google_drive_and_attaches_the_file(window, tmp_path):
    sample = tmp_path / "Writing Sample.pdf"
    sample.write_bytes(b"%PDF-1.4 sample")
    choices = {"Writing sample": {"kind": "file", "options": []}}
    with Dashboard(1, FakeFrames({}), answer=lambda *a: "Saved.") as board:
        board.update(0, company="Appian", posting_url="https://a.example/1", status=rehearsal.READY,
                     missing=list(choices), choices=choices, required={"Writing sample": True})
        window.goto(board.url)
        window.wait_for_selector("#inbox .ask .file-options", timeout=10_000)
        offered = window.eval_on_selector_all("#inbox .ask .file-options button", "bs => bs.map(b => b.textContent)")
        window.click("#inbox .ask button:has-text('Google Drive')")  # picked on the form itself, in its tile
        assert window.is_visible("#workers .tile.big[data-k='0']")
        window.evaluate("tab('inbox')")
        with window.expect_file_chooser() as chooser:
            window.click("#inbox .ask button:has-text('Attach from this Mac')")
        chooser.value.set_files(sample)
        window.wait_for_selector("text=Nothing needs you right now.", timeout=10_000)
        (question, attached), = board.answered(0)

    # No Skip: the form requires it. Go to question (KAN-600): the form is still held open in its Worker.
    assert offered == ["Attach from this Mac", "Dropbox", "Google Drive", "Go to question"]
    assert (question, attached.name, attached.read_bytes()) == ("Writing sample", "Writing Sample.pdf", b"%PDF-1.4 sample")


def test_a_file_claude_gave_the_form_stops_the_tile_asking_for_one():
    class Asking(FakeFrames):
        asked = "selectSingle"

        def chooser(self, worker):
            return self.asked

        def forget_chooser(self, worker):
            self.asked = None

    with Dashboard(1, Asking({})) as board:
        board.update(0, company="Appian", status="filling")
        assert board.state()["tiles"][0]["file"] == "selectSingle"
        board.file_given(0)

        assert "file" not in board.state()["tiles"][0]


def test_each_question_says_whether_its_form_requires_it(window):
    with Dashboard(1, FakeFrames({}), answer=lambda *a: "Saved.") as board:
        board.update(0, company="Point72", posting_url="https://p.example/1", status=rehearsal.READY,
                     missing=["Certifications", "Pronouns", "Essay fact: what did the robot do?"],
                     required={"Certifications": False, "Pronouns": True})
        window.goto(board.url)
        window.wait_for_selector("#inbox .ask", timeout=10_000)
        flags = window.eval_on_selector_all("#inbox .ask > label", "ls => ls.map(l => l.querySelector('.need')?.textContent)")

    assert flags == ["Optional", "Required", None]  # one with no flag read says neither


def test_each_question_card_says_where_it_sits_or_which_essay_it_is_for(window):
    from apply import essays, notify
    from apply.answer_bank import AnswerBank
    from apply.model import Posting, Question, Status

    step = "Application Questions 1 of 2"
    worked, start, end = (Question(f"{step} / {label}", label, kind, True) for label, kind in [
        ("Have you worked for a made-up fund before?", "select"), ("From (MM/DD/YYYY)", "text"), ("To (MM/DD/YYYY)", "text")])
    essay = essays.Essay(Question("e", "Tell us about a made-up robot", "textarea", True), "",
                         plan=essays.Plan("general", asks=("Essay fact: What did the robot do?",)))
    planned = worker._Planned.__new__(worker._Planned)
    planned.questions, planned.written, planned.lisuls, planned.found = [worked, start, end], [essay], {}, {}
    planned._rehearse, planned.missing, planned._on_missing = True, (), lambda *heard: None
    planned.profile = type("Profile", (), {"get": lambda self, key: None})()  # made up: it holds nothing
    planned._bank, planned.briefs = AnswerBank(), {}
    planned.posting = Posting("p", "Example Co", "Software Engineer Intern", "https://jobs.example.com/example/1")
    planned._missing([start], ["Essay fact: What did the robot do?"])

    assert planned.where == {
        "From (MM/DD/YYYY)": f"{step} · after 'Have you worked for a made-up fund before?' · paired with To (MM/DD/YYYY)",
        "Essay fact: What did the robot do?": "For the essay 'Tell us about a made-up robot': Claude writes it from "
                                              "your answer, which joins your Story bank"}
    with Dashboard(1, FakeFrames({}), answer=lambda *a: "Saved.") as board:
        board.update(0, company="Made-up Fund", role="Intern", posting_url="https://m.example/1", status=rehearsal.READY,
                     missing=list(planned.missing), required=planned.required, where=planned.where)
        window.goto(board.url)
        window.wait_for_selector("#inbox .ask .where", timeout=10_000)
        shown = window.eval_on_selector_all("#inbox .ask .where", "ws => ws.map(w => w.textContent)")
        assert "Made-up Fund · Intern" in window.inner_text("#inbox .item")
    assert shown == list(planned.where.values())
    planned._rehearse = False  # a run: its Tracker reason and the push carry the line too
    stopped = planned._missing([start])
    assert stopped.reason == f"Missing fact: From (MM/DD/YYYY); In: {planned.where['From (MM/DD/YYYY)']}"
    _, pushed = notify.waiting([(Status.MISSING_FACT, "Made-up Fund", "Intern", stopped.reason.removeprefix("Missing fact: "))])
    assert pushed.endswith(f"From (MM/DD/YYYY) ({step} · after 'Have you worked for a made-up fund before?' · "
                           "paired with To (MM/DD/YYYY))")


def test_a_refused_answer_keeps_the_draft_and_says_why(window):
    from apply.answers_tab import Refused

    def answer(item, question, text):
        raise Refused("That question looks like it asks for a password; answer it on the form.")

    with Dashboard(1, FakeFrames({}), answer=answer) as board:
        board.update(0, company="Acme", posting_url="https://a.example/1", status=rehearsal.READY, missing=["Password"])
        window.goto(board.url)
        window.fill("#inbox input.answer", "hunter2")
        window.click("#inbox button:has-text('Save answer')")

        window.wait_for_selector("#inbox .ask .status.error")
        assert "looks like it asks for a password" in window.inner_text("#inbox .ask .status")
        assert window.input_value("#inbox input.answer") == "hunter2"


def test_an_answer_from_anywhere_but_the_window_itself_is_refused():
    saved = []
    with Dashboard(1, FakeFrames({}), answer=lambda *a: saved.append(a) or "ok") as board:
        board.update(0, company="Cohere", status="missing fact", why="Missing fact: Pronouns")
        [item] = board.state()["items"]
        body = json.dumps({"id": item["id"], "question": "Pronouns", "answer": "he/him"}).encode()
        request = urllib.request.Request(board.url + "/answer", body, {"X-Apply-Token": "guessed"})
        with pytest.raises(urllib.error.HTTPError) as refused:
            urllib.request.urlopen(request)

    assert refused.value.code == 403 and saved == []


def post_answer(board, item, question, answer):
    body = json.dumps({"id": item["id"], "question": question, "answer": answer}).encode()
    return urllib.request.urlopen(urllib.request.Request(board.url + "/answer", body, {"X-Apply-Token": board.token}))


def test_a_form_still_filling_asks_its_missing_facts_at_once_and_not_again_once_it_ends():
    saved = []
    with Dashboard(1, FakeFrames({}), answer=lambda item, q, a: saved.append((item["status"], q, a)) or "ok") as board:
        board.update(0, company="Coinbase", posting_url="https://c.example/1", status="filling")
        board.update(0, missing=["Certifications", "Pronouns"])
        [item] = board.state()["items"]
        assert (item["kind"], item["questions"]) == ("missing fact", ["Certifications", "Pronouns"])
        assert [t["tone"] for t in board.state()["tiles"]] == ["filling"]  # the tile still fills
        post_answer(board, item, "Pronouns", "he/him")
        assert board.state()["items"][0]["questions"] == ["Certifications"]

        board.update(0, status=rehearsal.READY, why="")  # it ends: only what is still unanswered is asked
        [ended] = board.state()["items"]
        assert (ended["kind"], ended["questions"]) == ("missing fact", ["Certifications"])

    assert saved == [(dashboard.ASKING, "Pronouns", "he/him")]  # saved to his facts, not a Tracker row


def test_a_rehearsed_answer_goes_to_its_open_form_but_a_runs_and_an_essays_do_not():
    with Dashboard(2, FakeFrames({}), answer=lambda *a: "Saved.") as board:
        board.update(0, company="Point72", posting_url="https://p.example/1", status=rehearsal.READY,
                     missing=["Certifications", "Essay fact: what did the robot do?"])
        board.update(1, company="Cohere", posting_url="https://c.example/2", application_id="c2", status="missing fact",
                     why="Missing fact: Pronouns")
        rehearsed, run = sorted(board.state()["items"], key=lambda i: i["worker"])
        reply = json.loads(post_answer(board, rehearsed, "Certifications", "None").read())
        post_answer(board, rehearsed, "Essay fact: what did the robot do?", "It solved the maze")
        post_answer(board, run, "Pronouns", "he/him")

        assert reply["message"] == "Saved. Claude fills it in on the open form now."
        assert board.answered(0) == [("Certifications", "None")]
        assert board.answered(0) == board.answered(1) == []  # each given once; a run's goes on from its Tracker row


def test_a_paused_form_goes_on_by_itself_once_its_last_answer_is_on_the_page():
    """KAN-981 (Brian, 2026-11-29): a form paused on questions only he knows stayed paused after he answered them all,
    so he pressed Fill again, which starts it over. Fault: the last answer queues no Resume, or the Resume goes before
    the answers are filled in, or it goes on while a question still waits."""
    with Dashboard(1, FakeFrames({}), answer=lambda *a: "Saved.") as board:
        board.update(0, company="ZOLL", posting_url="https://z.example/1", status="handoff",
                     missing=["Speaking", "Writing"], resume={"ok": True, "why": "Answer the questions"})
        [item] = board.state()["items"]
        post_answer(board, item, "Speaking", "5 - Fluent")
        assert board.answered(0) == [("Speaking", "5 - Fluent")]
        assert not board.resumed(0)  # "Writing" still waits on him

        post_answer(board, item, "Writing", "3 - Intermediate")
        assert not board.resumed(0)  # not before the answer is on the page
        assert board.answered(0) == [("Writing", "3 - Intermediate")]
        assert board.resumed(0) and not board.resumed(0)  # then it goes on, once


def test_a_form_filled_again_asks_again_what_was_answered_on_it_and_no_other_forms():
    with Dashboard(2, FakeFrames({}), answer=lambda *a: "Kept on this application only.") as board:
        for k in (0, 1):
            board.update(k, company=f"C{k}", posting_url=f"https://j/{k}", status="ready to submit", missing=["Why us?"])
            post_answer(board, board.state()["items"][0], "Why us?", "Because")
        board.ask_again(0)
        board.update(0, company="C0", posting_url="https://j/0", status="filling")
        board.update(0, status="ready to submit", missing=["Why us?"])
        board.update(1, status="ready to submit", missing=["Why us?"])
        assert {i["company"]: i["questions"] for i in board.state()["items"]} == {"C0": ["Why us?"], "C1": []}


def test_a_form_that_pauses_on_questions_answered_while_it_filled_goes_on_once_and_never_loops():
    """KAN-981: a form asks its Missing facts while it fills. Fault: answered then, it pauses on them with no question
    left to answer, and waits for a Resume nobody knows to press; or it goes on and pauses, over and over, on an
    answer the form won't take."""
    paused = {"status": "handoff", "missing": ["Speaking"], "resume": {"ok": True}, "why": "Answer the question"}
    with Dashboard(1, FakeFrames({}), answer=lambda *a: "Saved.") as board:
        board.update(0, company="ZOLL", posting_url="https://z.example/1", status="filling", missing=["Speaking"])
        post_answer(board, board.state()["items"][0], "Speaking", "5 - Fluent")
        assert not board.resumed(0)  # still filling: no pause to end
        board.update(0, **paused)
        assert not board.resumed(0)  # not before the answer is on the page
        assert board.answered(0) == [("Speaking", "5 - Fluent")]
        assert board.resumed(0) and not board.resumed(0)

        board.update(0, company="ZOLL", posting_url="https://z.example/1", status="filling")
        board.update(0, **paused)  # the form wouldn't take it: theirs now
        assert board.answered(0) == [] and not board.resumed(0)


def test_an_answer_given_at_a_captcha_never_ends_a_later_pause():
    """KAN-981: the last question asked so far, answered at a captcha, queued a Resume that the captcha's end never
    took. Fault: the form's next pause ends by itself, with a new question still waiting."""
    with Dashboard(1, FakeFrames({}), answer=lambda *a: "Saved.") as board:
        told = {"company": "ZOLL", "posting_url": "https://z.example/1"}
        board.update(0, **told, status="filling", missing=["Speaking"])
        board.update(0, status="handoff", captcha=True, resume={"ok": True}, why="Do the captcha")
        post_answer(board, board.state()["items"][0], "Speaking", "5 - Fluent")
        board.update(0, **told, status="filling")  # the captcha is done
        board.update(0, status="handoff", missing=["Speaking", "Salary"], resume={"ok": True}, why="Answer the questions")
        assert board.answered(0) == [("Speaking", "5 - Fluent")]
        assert not board.resumed(0)  # "Salary" waits


@pytest.mark.parametrize("answer_first", [False, True])
def test_a_form_sent_with_questions_open_shows_as_sent_and_leaves_needs_you(answer_first):
    # Saronic, 2026-11-04: Lisul sent the held form himself, and its tile still asked its Missing and Essay facts.
    with Dashboard(1, FakeFrames({}), answer=lambda *a: "Saved.") as board:
        board.update(0, company="Saronic", posting_url="https://s.example/1", status=rehearsal.READY,
                     missing=["Pronouns", "Essay fact: what did the boat do?", "Essay fact: who was it for?"],
                     required={"Pronouns": True}, where={"Pronouns": "About you"})
        [asking] = board.state()["items"]
        assert asking["kind"] == "missing fact"
        if answer_first:
            post_answer(board, asking, "Pronouns", "he/him")
        board.update(0, status="submitted", why="you submitted it; it is in the Tracker")
        [tile], items = board.state()["tiles"], board.state()["items"]
        with pytest.raises(urllib.error.HTTPError) as late:  # a question answered after the submit
            post_answer(board, items[0], "Essay fact: who was it for?", "The Navy")

    assert (tile["tone"], tile["label"], tile["detail"]) == ("submitted", "Sent", "you submitted it; it is in the Tracker")
    assert tile["missing"] == [] and "do" not in tile
    assert [(i["company"], i["tone"]) for i in items] == [("Saronic", "submitted")]  # no card waits on him
    assert late.value.code == 404


def test_an_optional_question_saved_blank_is_skipped_and_kept_and_a_file_is_attached_but_not_kept_as_a_fact():
    # His Skip goes to the save as an empty answer (KAN-759): kept, so no later form asks it again.
    saved = []
    with Dashboard(1, FakeFrames({}), answer=lambda item, q, a: saved.append((q, a)) or "Skipped, and kept.") as board:
        board.update(0, company="Appian", posting_url="https://a.example/1", status=rehearsal.READY,
                     missing=["Certifications", "Writing sample", "Pronouns"],
                     required={"Certifications": False, "Writing sample": True, "Pronouns": True},
                     choices={"Writing sample": {"kind": "file", "options": []}})
        item = board.state()["items"][0]
        skipped = json.loads(post_answer(board, item, "Certifications", "").read())
        body = json.dumps({"id": item["id"], "question": "Writing sample", "answer": "",
                           "file": {"name": "../essay.pdf", "data": base64.b64encode(b"%PDF-1.4 essay").decode()}}).encode()
        attached = json.loads(urllib.request.urlopen(urllib.request.Request(
            board.url + "/answer", body, {"X-Apply-Token": board.token})).read())
        with pytest.raises(urllib.error.HTTPError) as blank:
            post_answer(board, item, "Pronouns", "")  # a required one can't be skipped

        assert skipped["message"] == "Skipped, and kept." and attached["message"].endswith("essay.pdf on the open form now.")
        assert blank.value.code == 400 and saved == [("Certifications", "")]
        (q1, none), (q2, file) = board.answered(0)
        assert (q1, none, q2, file.name, file.read_bytes()) == ("Certifications", None, "Writing sample", "essay.pdf", b"%PDF-1.4 essay")
        assert board.state()["items"][0]["questions"] == ["Pronouns"]


def test_a_student_runs_file_question_is_answered_from_the_card_while_its_form_fills_or_once_it_is_held():
    """Fault (KAN-867): a Student run's file question can't be answered from the window's card, because /answer
    refuses a file for it ("Attach the file on the form itself", which is only a live run's Tracker row's)."""
    pdf = base64.b64encode(b"%PDF-1.4 transcript").decode()
    with Dashboard(2, FakeFrames({}), answer=lambda item, q, a: "Saved.") as board:  # a Student run's saving_answers
        asked = {"missing": ["Transcript"], "choices": {"Transcript": {"kind": "file", "options": []}}}
        board.update(0, company="Ramp", posting_url="https://r.example/1", status="filling", **asked)
        board.update(1, company="Plaid", posting_url="https://p.example/1", status=rehearsal.READY, **asked)
        live, held = sorted(board.state()["items"], key=lambda i: str(i["company"]) != "Ramp")
        for item in (live, held):
            body = json.dumps({"id": item["id"], "question": "Transcript", "answer": "",
                               "file": {"name": "transcript.pdf", "data": pdf}}).encode()
            urllib.request.urlopen(urllib.request.Request(board.url + "/answer", body, {"X-Apply-Token": board.token}))

        assert live["live"] and not held.get("live")
        assert [(q, f.read_bytes()) for q, f in board.answered(0)] == [("Transcript", b"%PDF-1.4 transcript")]
        assert [(q, f.read_bytes()) for q, f in board.answered(1)] == [("Transcript", b"%PDF-1.4 transcript")]


# History: what Apply did, and why.

def test_history_lists_each_decision_newest_first_with_why(window, tmp_path):
    resume = tmp_path / "Lisul Resume.pdf"
    resume.write_bytes(b"%PDF-1.4 resume")
    clock = iter(datetime(2026, 10, 20, 9, m) for m in range(60))
    with Dashboard(1, FakeFrames({}), now=lambda: next(clock)) as board:
        board.update(0, company="Skydio", role="Autonomy Intern", job_system="ashby", posting_url="https://s.example/1",
                     status="filling", files=[{"label": "Résumé", "name": resume.name, "path": str(resume)}])
        board.update(0, status="submitted", why="", drafted=["Why drones? → I build them"])
        board.note("OpenAI", "Research Intern", "OpenAI takes at most 5 applications in any 180 days")
        window.goto(board.url + "/#history")
        window.wait_for_selector("#history .done", timeout=10_000)
        rows = window.eval_on_selector_all("#history .done", "rs => rs.map(r => r.innerText)")

        assert len(rows) == 2 and "OpenAI takes at most 5 applications" in rows[0]  # skips are listed too
        rows = rows[1:]
        assert "✓ Sent" in rows[0] and "Skydio · Autonomy Intern · Ashby" in rows[0]
        assert "Every answer was checked against your facts before it was sent" in rows[0]
        assert "1 answer written by Claude: check it in Saved answers" in rows[0]
        assert get(board.url + window.get_attribute(f"#history .links a:has-text('Sent: {resume.name}')", "href"))[2] == b"%PDF-1.4 resume"


def test_history_says_so_before_anything_ends(window):
    with Dashboard(1, FakeFrames({})) as board:
        window.goto(board.url + "/#history")
        window.wait_for_selector("#history .history-empty", timeout=10_000)

        assert window.inner_text("#history .history-empty").startswith("Nothing has ended yet.")


# The keyboard.


def test_while_a_tile_is_controlled_number_keys_go_to_the_page_not_the_tabs(window):
    frames = TickingFrames({0: jpeg(1280, 800)})
    with Dashboard(1, frames) as board:
        window.goto(board.url + "/#workers")
        window.click(".tile[data-k='0'] img")
        window.wait_for_selector(".tile.big")
        window.keyboard.press("3")
        window.wait_for_timeout(300)

        assert window.is_visible("#workers")
    assert frames.inputs == [(0, {"type": "text", "text": "3"})]



def test_the_tile_s_ask_claude_box_sends_his_words_to_claude_not_to_the_page(window):
    """Ask Claude (KAN-638): typed in the tile's box, also while the tile is controlled, his message goes to the
    window, not as keys to the page; Claude's reply then shows in the tile's thread."""
    frames = TickingFrames({0: jpeg(1280, 800)})
    with Dashboard(1, frames) as board:
        board.update(0, company="Acme", posting_url="https://jobs.example.com/acme/1", status="ready to submit",
                     askable=True)
        window.goto(board.url + "/#workers")
        window.click(".tile[data-k='0'] img")
        window.wait_for_selector(".tile.big")
        window.fill("#ask-0 input", "page 2's GPA is wrong")
        window.click("#ask-0 button.go")
        window.wait_for_selector("#ask-0 .claude.working")
        [item] = board.asks(0)
        board.replied(0, item["id"], state="done", reply="Changed the GPA to 3.7.",
                      changed=[{"field": "GPA", "step": "page 2", "shown": "3.7", "read_back": "Claude's read-back"}],
                      offers=[{"question": "GPA", "answer": "3.7", "saved": False}])
        window.wait_for_selector("#ask-0 .offer button")

        assert item["message"] == "page 2's GPA is wrong"
        assert "Changed GPA (page 2) → 3.7" in window.inner_text("#ask-0")
    assert frames.inputs == []  # nothing he typed reached the page


# Notifications.

def test_a_tile_says_when_it_took_its_status_and_keeps_it_while_the_status_holds():
    with Dashboard(1, FakeFrames({})) as board:
        board.update(0, status="filling", company="Stripe")
        first = board.state()["tiles"][0]["since"]
        time.sleep(0.02)
        board.update(0, doing="Reading the form")
        assert board.state()["tiles"][0]["since"] == first
        board.update(0, status="ready to submit")
        assert board.state()["tiles"][0]["since"] > first

def test_new_asks_are_told_in_one_notification_a_minute_while_the_window_is_behind(monkeypatch):
    monkeypatch.setattr(dashboard, "NOTIFY_EVERY", 0.5)
    told = []
    with Dashboard(3, FakeFrames({}), notify=lambda title, message: told.append(message)) as board:
        board.update(0, company="Stripe", status="held", why="Target company: Stripe")
        board.update(1, company="Cohere", status="missing fact", why="Missing fact: Pronouns")
        board.update(2, company="Arc", status="submitted")  # nothing to do: never told
        time.sleep(0.8)

    assert told == ["Stripe: your OK needed", "Cohere: question for you"]


def test_a_notification_is_titled_for_the_app_and_names_each_company_and_what_it_asks(monkeypatch):
    monkeypatch.setattr(dashboard, "NOTIFY_EVERY", 0.2)
    sent = []
    with Dashboard(3, FakeFrames({}), notify=lambda title, message: sent.append((title, message))) as board:
        board.update(0, company="Amazon", status="needs sign-in", job_system="workday")
        board.update(1, company="Stripe", status="ready to submit")
        board.update(2, company="Arc", status="submitted")
        time.sleep(0.6)

    assert sent == [("WorkIt Auto Apply", "Amazon: sign in needed"), ("WorkIt Auto Apply", "Stripe: ready to submit")]


def test_a_long_notification_names_three_forms_and_counts_the_rest():
    assert dashboard.notice_text([{"company": "Amazon", "status": "needs sign-in"}, {"company": "Stripe", "status": "ready to submit"}]) \
        == "Amazon: sign in needed; Stripe: ready to submit"
    items = [{"company": c, "status": "ready to submit"} for c in ("A", "B", "C", "D", "E")]
    assert dashboard.notice_text(items) == "A: ready to submit; B: ready to submit; C: ready to submit; and 2 more"


def test_the_dock_badge_counts_the_forms_waiting_and_clears_when_the_window_closes():
    badges = []
    with Dashboard(2, FakeFrames({}), badge=badges.append) as board:
        board.state()
        board.update(0, company="Stripe", status="ready to submit", posting_url="https://s")
        board.update(1, company="Amazon", status="needs sign-in", posting_url="https://a")
        board.state()
        board.state()  # unchanged: said once
        board.update(1, company="Amazon", status="filling", posting_url="https://a")
        board.state()

    assert badges == [2, 1, 0]


def test_todo_count_counts_each_job_once_by_where_it_is_now():
    tiles = [{"tone": "needs", "posting_url": "https://a"}, {"tone": "filling", "posting_url": "https://b"}, {"tone": "idle"}]
    items = [{"tone": "needs", "posting_url": "https://a", "id": 1},  # the same job as its tile
             {"tone": "needs", "posting_url": "https://b", "id": 2},  # its tile fills it again
             {"tone": "ready", "posting_url": "https://c", "id": 3},
             {"tone": "needs", "posting_url": "https://d", "id": 4, "answered": True},
             {"tone": "ready", "posting_url": "https://e", "id": 5, "let_go": True}]  # the student let it go
    assert dashboard.todo_count(tiles, items) == 2


def test_nothing_is_told_while_the_window_is_in_front():
    told = []
    with Dashboard(1, FakeFrames({}), notify=lambda title, message: told.append(message)) as board:
        board.focused(True)
        board.update(0, company="Stripe", status="held", why="Target company: Stripe")

    assert told == []


def test_a_link_to_a_tab_opens_it_without_a_reload(window):
    with Dashboard(1, FakeFrames({})) as board:
        window.goto(board.url)
        window.wait_for_selector("#inbox", state="visible", timeout=10_000)
        window.evaluate("location.hash = '#history'")

        window.wait_for_selector("#history", state="visible")
        assert not window.is_visible("#inbox")



# Open in Chrome: a Worker's own window, for what the tile cannot do.

def post_show(board, k, token=None):
    request = urllib.request.Request(f"{board.url}/show/{k}", b"", {"X-Apply-Token": token or board.token}, method="POST")
    try:
        with urllib.request.urlopen(request) as reply:
            return reply.status
    except urllib.error.HTTPError as refused:
        return refused.code


def test_open_in_chrome_brings_the_workers_window_forward_only_for_the_window_itself():
    """Fault: a page of another site opens a Worker's window; or it opens on another form's tab (KAN-957)."""
    shown = []

    class Frames(FakeFrames):
        def input(self, worker, event, tab=None):
            shown.append((worker, event["type"]))

    with Dashboard(2, Frames({}), show=lambda k: shown.append(k) or k == 1) as board:
        assert post_show(board, 1) == 204
        assert post_show(board, 0) == 409  # no window: headless, or closed
        assert post_show(board, 1, token="guessed") == 403
        assert post_show(board, 7) == 404

    assert shown == [(1, "front"), 1, (0, "front"), 0]


def test_a_sign_in_card_leads_with_open_in_chrome_and_a_fix_with_fix_here(window):
    shown = []
    with Dashboard(2, FakeFrames({}), show=lambda k: shown.append(k) or True) as board:
        board.update(0, company="Zipline", posting_url="https://z.example/1", status=rehearsal.SIGN_IN, why="wants a password")
        board.update(1, company="Harvey", posting_url="https://h.example/2", status="handoff", why="a captcha")
        window.goto(board.url)
        window.wait_for_selector("#inbox .item", timeout=10_000)
        buttons = lambda name: window.eval_on_selector_all(f"#inbox .item:has-text('{name}') .actions button",
                                                           "bs => bs.map(b => [b.textContent, b.className])")

        assert buttons("Zipline") == [["Open in Chrome", "primary"], ["Fix here", ""]]
        assert buttons("Harvey") == [["Fix here", "primary"], ["Open in Chrome", ""]]
        window.click("#inbox .item:has-text('Zipline') button:has-text('Open in Chrome')")
        window.wait_for_timeout(300)

    assert shown == [0]


def test_without_a_window_to_open_the_cards_offer_fix_here_alone(window):
    with Dashboard(1, FakeFrames({})) as board:
        board.update(0, company="Harvey", posting_url="https://h.example/2", status="handoff", why="a captcha")
        window.goto(board.url)
        window.wait_for_selector("#inbox .item", timeout=10_000)

        assert window.eval_on_selector_all("#inbox .actions button", "bs => bs.map(b => b.textContent)") == ["Fix here"]


def test_the_enlarged_tile_offers_open_in_chrome(window):
    shown = []
    with Dashboard(1, TickingFrames({0: jpeg(1280, 800)}), show=lambda k: shown.append(k) or True) as board:
        window.goto(board.url + "/#workers")
        window.click(".tile[data-k='0'] img")
        window.click(".tile.big .note button:has-text('Open in Chrome')")
        window.wait_for_timeout(300)

    assert shown == [0]


def test_start_holds_until_the_window_presses_it_and_only_the_window_may():
    with Dashboard(2, FakeFrames({})) as board:
        waited = threading.Thread(target=board.wait_for_start, args=(10,))
        waited.start()
        time.sleep(0.2)
        assert board.state()["run"]["start"] == "ready"
        assert _status(board.url + "/start", data=b"guessed") == 403
        time.sleep(0.2)
        assert waited.is_alive()
        assert _status(board.url + "/start", data=board.token.encode()) == 204
        waited.join(2)
        assert not waited.is_alive()
        assert board.state()["run"]["start"] == "started"


def test_stop_applying_ends_the_run_and_only_the_window_may():
    """KAN-874. Fault: a page of another site stops the student's run, or Stop does nothing."""
    stopped = []
    with Dashboard(2, FakeFrames({})) as board:
        assert _status(board.url + "/stop", data=b"{}", headers={"X-Apply-Token": board.token}) == 409  # no run
        board.stopping(lambda: stopped.append(True))
        assert _status(board.url + "/stop", data=b"{}", headers={"X-Apply-Token": "guessed"}) == 403
        assert _status(board.url + "/stop", data=b"{}") == 403
        assert stopped == []
        assert _status(board.url + "/stop", data=b"{}", headers={"X-Apply-Token": board.token}) == 204

    assert stopped == [True]


def test_stop_new_ones_only_reaches_the_run_as_its_own_stop():
    """Fault: Stop new ones only ends the whole run, closing the forms held for the student."""
    stopped = []
    with Dashboard(2, FakeFrames({})) as board:
        board.stopping(lambda new_only=False: stopped.append(new_only))
        post = lambda body: _status(board.url + "/stop", data=body, headers={"X-Apply-Token": board.token})
        assert post(b'{"new_only": true}') == 204
        assert post(b"not json") == 400
        assert post(b"{}") == 204

    assert stopped == [True, False]


def test_not_applying_lets_go_only_a_held_form_and_only_the_window_may():
    """Fault: another site's page closes a held form, one not open (or submitted, or being submitted) is let go, or the
    run never hears."""
    post = lambda body, token: _status(board.url + "/let-go", data=json.dumps(body).encode(),
                                       headers={"X-Apply-Token": token})
    with Dashboard(3, FakeFrames({})) as board:
        board.update(0, status="ready", again=True)
        board.update(1, status="failed")
        board.update(2, status="submitted", again=True)
        assert post({"id": "tile-0"}, "guessed") == 403
        assert post({"id": "tile-1"}, board.token) == 409  # ended: no form open to let go
        assert post({"id": "tile-2"}, board.token) == 409  # sent already
        assert post({"id": "tile-9"}, board.token) == 404
        assert post({}, board.token) == 400
        assert board.held() == 1
        assert post({"id": "tile-0"}, board.token) == 200
        assert board.held() == 0  # it waits for the student no more, before the run lets its page go
        assert board.state()["tiles"][0]["let_go"] is True
        assert [board.let_go_asked(0), board.let_go_asked(0), board.let_go_asked(1)] == [True, False, False]
        for pressed in ("submitting", "coding", "sending"):  # it may go in, so it is never closed unrecorded
            board.update(1, status="ready", again=True, **{pressed: True})
            assert post({"id": "tile-1"}, board.token) == 409
            board.update(1, **{pressed: False})
        board.update(0, status="ready", again=True)
        assert post({"id": "tile-0"}, board.token) == 200
        board.update(0, status="filling")  # its next job, before the run saw the press: that job's form isn't let go
        assert board.let_go_asked(0) is False


def test_stop_reaches_a_form_still_filling_or_at_a_captcha_until_its_fill_ends():
    """Fault: Stop on one application is refused while it fills, its fill never sees it, it stays in the window, or a
    notification asks the student for a form they stopped."""
    told = []
    with Dashboard(3, FakeFrames({}), notify=lambda title, text: told.append(text)) as board:
        board.update(0, company="Acme", status="filling")
        with pytest.raises(dashboard.Refused):  # a live run's board: nothing looks for the press, and its form would be sent
            board.let_go("tile-0")
        board.run(mode="rehearsal")
        board.update(1, company="Beta", status="filling")
        board.update(1, status="handoff", captcha=True)
        with pytest.raises(dashboard.Refused):  # a captcha after the student's Submit, its window closed: no fill waits on it
            board.let_go("tile-1")
        board.update(1, resume={"ok": True})
        told.clear()  # Beta's own captcha
        board.update(2, company="Gamma", status="filling")
        for k in (0, 1):
            assert board.letting_go(k) is False
            board.let_go(f"tile-{k}")
            assert [board.letting_go(k), board.letting_go(k)] == [True, True]  # each step of the fill sees it
            assert board.state()["tiles"][k]["let_go"] is True
        assert board.letting_go(2) is False
        board._told_at = -1e9  # the last notification was long ago
        board.update(0, status="ready to submit")  # the fill ended before it saw the stop
        assert told == []
        assert board.let_go_asked(0) is True and board.letting_go(0) is False  # its hold took the press


def test_a_stop_stays_while_the_same_posting_goes_back_to_filling():
    """Fault: a Stop pressed in the last moment of a sign-in is taken back as the tile says filling again."""
    with Dashboard(1, FakeFrames({})) as board:
        board.run(mode="rehearsal")
        board.update(0, status="needs sign-in", again=True, posting_url="https://j/1")
        board.let_go("tile-0")
        board.update(0, status="filling", posting_url="https://j/1", company="Acme")
        assert board.letting_go(0) and board.state()["tiles"][0]["let_go"] is True
        board.update(0, status="ended", posting_url="https://j/1")
        board.update(0, status="filling", posting_url="https://j/2")  # the next job's form is another
        assert not board.letting_go(0) and "let_go" not in board.state()["tiles"][0]


def test_auto_submits_press_cant_be_stopped_and_a_sent_form_shows_again():
    """Fault: Stop closes a form as Auto-submit presses it, or a form sent after its Stop was pressed stays hidden."""
    with Dashboard(1, FakeFrames({})) as board:
        board.update(0, status="ready to submit", again=True, auto_at=time.time())
        assert board.auto_go(0)
        with pytest.raises(dashboard.Refused, match="being submitted"):
            board.let_go("tile-0")
        board.update(0, submitting=False, maybe_sent=True)
        assert "may have been sent" in board.let_go("tile-0")
        board.update(0, status="submitted")
        assert not board.state()["tiles"][0]["let_go"]


def test_remove_takes_a_job_that_hasnt_started_out_of_the_run_and_only_the_window_may():
    """KAN-874. Fault: another site's page removes a job, or Remove takes out one that already started."""
    removed = []
    post = lambda body, token: _status(board.url + "/remove", data=json.dumps(body).encode(),
                                       headers={"X-Apply-Token": token})
    with Dashboard(2, FakeFrames({})) as board:
        assert post({"link": "https://jobs.example/2"}, board.token) == 409  # no run takes a removal
        board.removing(lambda link: removed.append(link) or link == "https://jobs.example/2")
        assert post({"link": "https://jobs.example/2"}, "guessed") == 403
        assert removed == []
        assert post({"link": "https://jobs.example/1"}, board.token) == 409  # started: it isn't waiting any more
        assert post({}, board.token) == 400
        assert post({"link": "https://jobs.example/2"}, board.token) == 204

    assert removed == ["https://jobs.example/1", "https://jobs.example/2"]


# A bot block (KAN-590): LinkedIn's SmartRecruiters form, refused by DataDome, finished in Lisul's own Chrome.
BLOCKED = {"company": "LinkedIn", "role": "Software Engineer Intern", "job_system": "other",
           "posting_url": "https://jobs.smartrecruiters.com/LinkedIn3/744000158394370", "status": "handoff",
           "blocked": True, "why": "LinkedIn blocked Apply's Chrome as a bot. "
                                   "Finish LinkedIn in your Chrome: the extension fills it"}


def post_everyday(board, key, token=None):
    body = json.dumps({"id": key}).encode()
    return urllib.request.urlopen(urllib.request.Request(board.url + "/everyday", body,
                                                         {"X-Apply-Token": token or board.token}))


def test_a_bot_block_waits_on_lisul_to_finish_it_in_his_own_chrome():
    shown = verdict(BLOCKED)

    assert (shown["tone"], shown["kind"]) == ("needs", "blocked")
    assert shown["do"] == "Finish LinkedIn in your Chrome: the extension fills it"
    assert "Open in my Chrome" in shown["then"]


def test_open_in_my_chrome_opens_the_posting_only_when_lisul_presses_it():
    opened = []
    with Dashboard(1, NoFrames(), everyday=opened.append) as board:
        board.update(0, **BLOCKED)
        board.update(0, status="")  # its Worker moved on: the item stays in Needs you
        [item] = [i for i in board.state()["items"] if i.get("kind") == "blocked"]
        assert opened == []  # a rehearsal never pops a window by itself

        with pytest.raises(urllib.error.HTTPError) as refused:
            post_everyday(board, item["id"], token="not the window's")
        assert refused.value.code == 403
        reply = json.loads(post_everyday(board, item["id"]).read())

    assert opened == [BLOCKED["posting_url"]]
    assert "your Chrome" in reply["message"]


def test_open_in_my_chrome_with_no_chrome_says_how_to_get_it():
    from apply.chrome_finder import NO_CHROME

    def no_chrome(url):
        raise FileNotFoundError(NO_CHROME)  # as captcha.to_everyday_chrome does when the finder finds none

    with Dashboard(1, NoFrames(), everyday=no_chrome) as board:
        board.update(0, **BLOCKED)
        [item] = [i for i in board.state()["items"] if i.get("kind") == "blocked"]
        with pytest.raises(urllib.error.HTTPError) as refused:
            post_everyday(board, item["id"])

    assert refused.value.code == 404 and json.loads(refused.value.read())["error"] == NO_CHROME


def test_a_live_runs_bot_block_in_the_tracker_offers_open_in_my_chrome(window):
    # KAN-590: a live run opened it already; the window opens it again only on Lisul's press.
    from apply.model import Status
    row = held_row(company="LinkedIn", job_system="other", posting_url=BLOCKED["posting_url"], status=Status.HANDOFF,
                   reason=BLOCKED["why"], bot_signals="headed: blocked")
    opened = []
    with Dashboard(0, NoFrames(), past=lambda: [row], everyday=opened.append) as board:
        window.goto(board.url)
        window.wait_for_selector("#inbox .item", timeout=10_000)
        window.get_by_role("button", name="Open in my Chrome").click()
        window.wait_for_function("() => document.body.innerText.includes('the extension fills it there')", timeout=5_000)

    assert opened == [BLOCKED["posting_url"]]


# The Accounts tab (KAN-591, KAN-838): each Employer account with Show password, Copy password and Open sign-in
# page, and the password Lisul chooses for new accounts. A password is in the page only once he presses Show.

def test_the_accounts_tab_shows_copies_and_takes_lisuls_password(window):
    from datetime import date
    from types import SimpleNamespace

    from apply.accounts_tab import AccountsTab
    from apply.keychain import CHOSEN, InMemoryKeychain
    from apply.tracker import EmployerAccount

    password, posting = "Fake-Keychain-Pw-7x!Q", "https://asml.wd3.myworkdayjobs.com/en-US/ASMLExternal/job/X_R1"
    account = EmployerAccount("ASML", "asml.wd3.myworkdayjobs.com", "lisul@example.com", date(2026, 11, 2))
    opened = []
    keychain = InMemoryKeychain({account.site: password})
    tab = AccountsTab(lambda: [account], keychain,
                      rows=lambda: [SimpleNamespace(posting_url=posting)], everyday=opened.append)
    with Dashboard(0, NoFrames(), accounts=tab) as board:
        # The window's own clipboard (D35), read back here: headless Chromium's, never this Mac's.
        window.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=board.url)
        window.goto(board.url)
        window.get_by_role("tab", name="Accounts").click()
        window.wait_for_selector("#accounts .account", timeout=10_000)
        assert "asml.wd3.myworkdayjobs.com" in window.inner_text("#accounts")
        assert password not in window.content()  # not in the page until Lisul asks
        assert "None yet" in window.inner_text("#chosen-help") and "not your email's" in window.inner_text("#chosen-help")
        window.get_by_role("button", name="Show password").click()  # with the email it signs in with
        window.wait_for_function(f"() => document.body.innerText.includes('Email: lisul@example.com · Password: {password}')",
                                 timeout=5_000)
        window.get_by_role("button", name="Hide password").click()
        window.wait_for_function(f"() => !document.body.innerText.includes({password!r})", timeout=5_000)
        window.get_by_role("button", name="Copy password").click()
        window.wait_for_function("() => document.body.innerText.includes('Copied the password for ASML. Its email is "
                                 "lisul@example.com.')", timeout=5_000)
        assert window.evaluate("navigator.clipboard.readText()") == password
        assert password not in window.inner_text("#accounts")  # copied, not shown
        window.get_by_role("button", name="Open sign-in page").click()
        window.wait_for_function("() => document.body.innerText.includes('press Sign In there')", timeout=5_000)
        window.get_by_label("General job-site password").fill("short")
        window.get_by_role("button", name="Save").click()
        window.wait_for_function("() => document.body.innerText.includes('Use 12 to 16 characters')", timeout=5_000)
        window.get_by_label("General job-site password").fill("Fake!Chosen7xQ")
        window.get_by_role("button", name="Save").click()
        window.wait_for_function("() => document.body.innerText.includes('accounts made before keep their own')",
                                 timeout=5_000)

    assert opened == [posting]
    assert keychain.password(CHOSEN) == "Fake!Chosen7xQ"


def test_copy_password_with_no_password_says_why_and_copies_nothing(window):
    from datetime import date

    from apply.accounts_tab import AccountsTab
    from apply.keychain import InMemoryKeychain
    from apply.tracker import EmployerAccount

    account = EmployerAccount("ASML", "asml.wd3.myworkdayjobs.com", "lisul@example.com", date(2026, 11, 2))
    with Dashboard(0, NoFrames(), accounts=AccountsTab(lambda: [account], InMemoryKeychain())) as board:
        window.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=board.url)
        window.goto(board.url)
        window.evaluate("navigator.clipboard.writeText('what Lisul copied before')")
        window.get_by_role("tab", name="Accounts").click()
        window.get_by_role("button", name="Copy password").click()
        window.wait_for_function("() => document.body.innerText.includes('Apply has no password')", timeout=5_000)
        assert window.evaluate("navigator.clipboard.readText()") == "what Lisul copied before"


def test_a_window_with_no_accounts_tab_shows_none():
    with Dashboard(0, NoFrames()) as board:
        assert "tab-accounts" not in board.page()


@pytest.mark.parametrize("plain", [True, False])
def test_go_to_question_never_raises_a_plain_workers_window(monkeypatch, plain):
    shown, url = [], "https://jobs.lever.co/a/1/apply"
    monkeypatch.setattr(dashboard, "GO_TO_WAIT", 0.2)
    with Dashboard(1, NoFrames(), show=lambda k: shown.append(k) or True, quiet=lambda k: plain) as board:
        board.update(0, posting_url=url, status="ready to submit")
        with pytest.raises(dashboard.Refused):  # no held form answers here: only whether it came forward
            board.go_to({"worker": 0, "posting_url": url}, "Email")
    assert shown == ([] if plain else [0])  # a plain Worker's window comes forward only by Lisul's Show


def _window(board) -> dict:
    """The headers the Apply window's own page sends with a tile's input."""
    return {"X-Apply-Token": board.token, "Origin": board.url}


def test_a_tiles_input_comes_only_from_the_window_itself():
    """A press on /input/k counts as Lisul's, so another page's request, or one with no token, reaches no tab."""
    board_frames = FakeFrames({0: jpeg(1280, 800)})
    with Dashboard(1, board_frames, now=lambda: datetime(2026, 11, 2, 9)) as board:
        board.update(0, company="Acme", application_id="a-1", status="filling")
        press = json.dumps({"type": "down", "x": 10, "y": 10, "w": 640, "h": 500, "button": "left"}).encode()
        for headers in ({}, {"Origin": "https://evil.example", "Content-Type": "text/plain"},
                        {"X-Apply-Token": "guessed", "Origin": board.url},
                        {"X-Apply-Token": board.token, "Origin": "https://evil.example"}):
            assert _status(board.url + "/input/0", data=press, headers=headers) == 403
    assert not board_frames.inputs



def test_approve_and_submit_goes_only_to_a_held_form_with_no_answers_left_and_only_from_the_window():
    """ADR 0006. Fault: another site's page submits a form, or one that still needs the student's answers is sent."""
    post = lambda body, token: _status(board.url + "/submit", data=json.dumps(body).encode(),
                                       headers={"X-Apply-Token": token})
    with Dashboard(3, FakeFrames({})) as board:
        board.update(0, status="ready", again=True)
        board.update(1, status="ready", again=True, missing=["Why us?"], required={"Why us?": True})
        board.update(2, status="submitted", again=True)
        assert post({"id": "tile-0"}, "guessed") == 403
        assert post({"id": "tile-1"}, board.token) == 409  # still needs an answer
        assert post({"id": "tile-2"}, board.token) == 409  # sent already
        assert post({}, board.token) == 400
        assert post({"id": "tile-0"}, board.token) == 200
        assert board.state()["tiles"][0]["submitting"] is True
        assert [board.submit_asked(0), board.submit_asked(0), board.submit_asked(1)] == [True, False, False]
        board.update(1, required={"Why us?": False})  # an optional one left empty doesn't hold it
        assert post({"id": "tile-1"}, board.token) == 200


def test_cancel_ends_an_auto_submit_countdown_once_and_only_from_the_window():
    """ADR 0006. Fault: Cancel doesn't stop the countdown, another site's page cancels it, or approving it by hand
    still shows the countdown."""
    post = lambda path, body, token: _status(board.url + path, data=json.dumps(body).encode(),
                                             headers={"X-Apply-Token": token})
    with Dashboard(2, FakeFrames({})) as board:
        board.update(0, status="ready", again=True, auto_at=1e10)
        board.update(1, status="ready", again=True, auto_at=1e10)
        assert post("/auto-cancel", {"id": "tile-0"}, "guessed") == 403
        assert post("/auto-cancel", {"id": "tile-0"}, board.token) == 200
        assert board.state()["tiles"][0]["auto_at"] is None
        assert [board.auto_cancel_asked(0), board.auto_cancel_asked(0)] == [True, False]
        assert post("/auto-cancel", {"id": "tile-0"}, board.token) == 409  # no countdown now
        assert post("/submit", {"id": "tile-1"}, board.token) == 200  # approved by hand first
        assert board.state()["tiles"][1]["auto_at"] is None
        assert board.auto_cancel_asked(1) is False  # approved, not cancelled


def test_a_countdown_that_runs_out_and_a_cancel_never_both_win():
    """ADR 0006. Fault: a Cancel that lands as the wait runs out is told "Cancelled" while the form is pressed."""
    post = lambda body: _status(board.url + "/auto-cancel", data=json.dumps(body).encode(),
                                headers={"X-Apply-Token": board.token})
    with Dashboard(2, FakeFrames({})) as board:
        board.update(0, status="ready", again=True, auto_at=1e10)
        board.update(1, status="ready", again=True, auto_at=1e10)
        assert board.auto_go(0) is True  # the wait ran out first: Cancel finds nothing to cancel
        assert post({"id": "tile-0"}) == 409
        assert post({"id": "tile-1"}) == 200  # Cancel first: the press doesn't happen
        assert board.auto_go(1) is False


def test_a_press_in_fix_here_ends_the_countdown_and_looking_does_not():
    """Fault: Auto-submit sends a form in the middle of the student's change to it in Fix here."""
    with Dashboard(1, FakeFrames({0: jpeg(1280, 800)})) as board:
        board.update(0, status="ready to submit", again=True, auto_at=1e10)
        press = lambda event: _status(f"{board.url}/input/0", data=json.dumps(event).encode(),
                                      headers={"X-Apply-Token": board.token, "Origin": board.url})
        for event in ({"type": "front"}, {"type": "copy"}, {"type": "move", "x": 1, "y": 1, "w": 1280, "h": 800}):
            assert press(event) == 204
        assert board.state()["tiles"][0]["auto_at"] == 1e10
        assert press({"type": "text", "text": "a"}) == 204
        assert board.state()["tiles"][0]["auto_at"] is None and board.auto_go(0) is False


def test_a_countdown_that_runs_out_never_presses_a_form_just_stopped():
    """Fault: Stop, told "Closed it, unsubmitted", lands between two looks of the hold, and the countdown submits it."""
    with Dashboard(1, FakeFrames({}), serve=False) as board:
        board.run(mode="rehearsal")
        board.update(0, status="ready to submit", again=True, auto_at=1e10, posting_url="https://j/1")
        board.let_go("tile-0")
        assert board.auto_go(0) is False
        assert board.let_go_asked(0) is True  # the hold still lets it go
