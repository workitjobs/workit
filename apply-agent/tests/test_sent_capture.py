"""What a held form shows on each press (apply.sent_capture, W11): the values WorkIt keeps as what the application
sent, the student's edits on the form included. Chromium: run by hand with the Filler tests (CI runs no such file)."""

import http.server
import tempfile
import threading
import time
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from apply.model import Question
from apply.sent_capture import Capture, not_ours

STEP_ONE = """<form onsubmit="return false">
<label for="first_name">First Name</label><input id="first_name" value="Sam">
<label for="year">Graduation Year</label>
<select id="year"><option value="">Pick one</option><option>2027</option><option>2028</option></select>
<div class="field"><label id="school-label">School</label>
  <div class="select__control"><div class="select__singleValue" id="pill">Stony Brook University</div>
  <input role="combobox" aria-labelledby="school-label"></div></div>
<label for="why">Why Acme?</label><textarea id="why">I rode their trains.</textarea>
<label for="pw">Password</label><input id="pw" type="password" value="hunter2">
<button type="button" id="next">Next</button></form>"""
STEP_TWO = """<label for="email">Email</label><input id="email">
<button type="button" id="submit">Submit application</button>"""
QUESTIONS = [Question("first_name", "First Name", "text"), Question("year", "Graduation Year", "select"),
             Question("school", "School", "select"), Question("why", "Why Acme?", "textarea"),
             Question("email", "Email", "text")]


@pytest.fixture
def page():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            yield browser.new_page()
        finally:
            browser.close()


def test_each_press_keeps_what_its_page_shows_and_every_step_stays(page):
    """Fault: an edit typed on the held form, a custom list's new pick or an earlier step's answer was missing from what
    the form sent, or the listener stopped or changed the press."""
    captured = Capture()
    page.set_content(STEP_ONE)
    captured.watch(page, QUESTIONS)
    page.fill("#first_name", "Samuel")
    page.select_option("#year", "2028")
    page.evaluate("document.getElementById('pill').textContent = 'Mansfield University'")  # the list's own pick
    page.fill("#why", "I rode their trains every day.")
    page.evaluate("document.getElementById('next').addEventListener('click', () => window.pressed = true)")
    page.click("#next")
    page.wait_for_function("window.pressed === true")  # the page's own handler still ran

    page.set_content(STEP_TWO)  # the next step is a new document: the next turn puts a listener in it
    captured.watch(page, QUESTIONS)
    page.fill("#email", "sam@example.com")
    page.click("#submit")
    page.wait_for_timeout(200)  # the binding's call lands after the click

    assert captured.values == {"first_name": "Samuel", "year": "2028", "school": "Mansfield University",
                               "why": "I rode their trains every day.", "email": "sam@example.com"}


def test_approve_and_submit_reads_the_form_as_it_is_before_apply_presses(page):
    """Fault: Apply's own press sent a form whose last edit (made with no press since) the record missed."""
    captured = Capture()
    page.set_content(STEP_ONE)
    captured.watch(page, QUESTIONS)
    page.fill("#first_name", "Samuel")

    captured.read_now(page)

    assert captured.values["first_name"] == "Samuel" and "email" not in captured.values


# --- on a plain Worker (WorkIt Auto Apply's): its own bridge, page and bindings (apply.plain.page)

def _pages():
    class Pages(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(f"<!doctype html>{STEP_TWO if self.path.startswith('/two') else STEP_ONE}".encode())

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Pages)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@pytest.fixture
def plain_page():
    from apply.plain.launcher import PlainWorkers, chrome_for_testing
    from apply.plain.page import PortPage

    try:
        chrome_for_testing()
    except FileNotFoundError:
        pytest.skip("needs Chrome for Testing")
    server, folder = _pages(), Path(tempfile.mkdtemp(prefix="apw-sent-", dir="/tmp"))
    workers = PlainWorkers(folder, kind="testing")
    try:
        worker = workers.launch(0).connection
        page = PortPage(worker, worker.call("tabs.create", url="about:blank", active=False)["tab"])
        page.base = f"http://127.0.0.1:{server.server_address[1]}"
        yield page
    finally:
        workers.stop_all()
        server.shutdown()


@pytest.mark.xdist_group("plain")
def test_a_plain_workers_held_form_keeps_each_press_too(plain_page):
    """Fault: WorkIt Auto Apply's Workers (plain, through the worker extension) never heard the press or never got the
    binding, so every edit on the held form was lost and the Record's answers went as sent."""
    page, captured = plain_page, Capture()
    page.goto(f"{page.base}/one")
    captured.watch(page, QUESTIONS)
    page.fill("#first_name", "Samuel")
    page.fill("#why", "I rode their trains every day.")
    page.click("#next")
    page.goto(f"{page.base}/two")  # the next step: a new document, so the next turn puts a listener in it
    captured.watch(page, QUESTIONS)
    page.fill("#email", "sam@example.com")
    page.click("#submit")
    for _ in range(40):  # the binding's call comes on a thread of its own
        if "email" in captured.values:
            break
        time.sleep(0.05)

    assert {k: captured.values.get(k) for k in ("first_name", "why", "email")} == {
        "first_name": "Samuel", "why": "I rode their trains every day.", "email": "sam@example.com"}


def test_a_value_the_page_put_in_an_unanswered_field_is_read_by_the_fields_own_name(page):
    """Fault: Lever's own "Other website" is read by nothing; or a field the page holds under no such name is given the
    value of another one its label's words happen to find (KAN-860)."""
    page.set_content("""<form><label>Full name <input name="name" value="Sam"></label>
    <label>Other website <input name="urls[Other]" value="https://sam.example"></label>
    <label>GitHub URL <input name="urls[GitHub]"></label>
    <label>School <select name="school"><option value="0">Select...</option><option>Acme</option></select></label>
    <label>Pronouns <input name="p" value="they/them"></label></form>""")
    asked = [Question("name", "Full name", "text"), Question("urls[Other]", "Other website", "text"),
             Question("urls[GitHub]", "GitHub URL", "text"), Question("school", "School", "select"),
             Question("elsewhere", "Pronouns", "text")]
    assert not_ours(page, asked, {"name": "Sam"}) == {"urls[Other]": "https://sam.example"}
