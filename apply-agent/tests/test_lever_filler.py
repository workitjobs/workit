"""Seam 2: the Lever Filler against a saved Lever form."""

import pytest
from conftest import (
    IMMUTA_FORM,
    IMMUTA_URL,
)
from fake_lever import FakeLeverServer

from apply import bot_signals
from apply.lever import LeverFiller
from apply.model import Blocked

WORK_AUTH_CARD = "cards[db60ba3f-3128-46de-8310-9d3a73d8a6c8]"
def test_fills_and_reads_back_a_saved_form_and_stops_before_submit(lever_server, one_pager):
    filler = LeverFiller()
    questions = filler.question_set(IMMUTA_URL, lever_server)
    answers = {
        "resume": one_pager,
        "name": "Test Person",
        "email": "test.person@example.com",
        "phone": "+1 555 010 0199",
        "location": "Columbus, OH, USA",
        "urls[LinkedIn]": "https://www.linkedin.com/in/test-person",
        f"{WORK_AUTH_CARD}[field0]": "Yes",  # authorized to work in the US
        f"{WORK_AUTH_CARD}[field1]": "No",  # needs sponsorship
        "eeo[veteran]": "I decline to self-identify for protected veteran status",
        "consent[store]": "Yes",  # data processed per the privacy policy
    }

    with lever_server.open(IMMUTA_URL) as page:
        readback = filler.fill(page, questions, answers)

    # Lever's résumé parser prefills the contact fields with what it read, so
    # the form is settled only once the parse is back; the answers must win.
    assert lever_server.parsed == [one_pager.read_bytes()]
    assert readback == {**answers, "resume": "one-pager.pdf"}
    assert lever_server.submissions == []


def test_lever_turning_the_captcha_token_down_at_the_submit_is_a_bot_block(one_pager):
    # Simbe Robotics, 2026-11-03: "There was an error verifying your application", not a confirmation timeout.
    filler = LeverFiller()
    with FakeLeverServer(IMMUTA_FORM, parse_delay=0, refuse=True) as server:
        questions = filler.question_set(IMMUTA_URL, server)
        with server.open(IMMUTA_URL) as page:
            filler.fill(page, questions, {
                "resume": one_pager, "name": "Test Person", "email": "test.person@example.com",
                "phone": "+1 555 010 0199", "location": "Columbus, OH, USA",
                f"{WORK_AUTH_CARD}[field0]": "Yes", f"{WORK_AUTH_CARD}[field1]": "No", "consent[store]": "Yes",
            })
            with pytest.raises(Blocked) as handoff:
                filler.submit(page)

    assert handoff.value.said == "There was an error verifying your application"
    assert handoff.value.bot_signal == bot_signals.BLOCKED
    assert server.submissions == []


def test_a_posting_link_without_apply_opens_the_form_page():
    # Hermeus's link (seen live) opened the job's description, which has no form.
    from apply.lever import LeverFiller
    posting = "https://jobs.lever.co/hermeus/5b08e2df-c9db-4831-aece-67d89e744796"
    assert LeverFiller().form_url(posting) == posting + "/apply"
    assert LeverFiller().form_url(posting + "/apply") == posting + "/apply"


def _confirmed_at(url: str, html: str) -> bool:
    """lever.confirmed of `html` served at `url`, as a page after Apply's press."""
    from playwright.sync_api import sync_playwright

    from apply.lever import confirmed

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.route("**/*", lambda route: route.fulfill(content_type="text/html", body=html)
                   if route.request.url == url else route.abort())
        page.goto(url)
        seen = confirmed(page)
        browser.close()
    return seen


def test_lever_thanks_and_a_companys_own_received_page_are_confirmations():
    """Fault: Zoox's form sent the browser to Zoox's own "Application Received!" page, not Lever's /thanks, so a
    sent application was handed over as one that may not have gone in (live, 2026-11-26)."""
    posting = "https://jobs.lever.co/zoox/8b32157b-ab44-4078-85ea-1d8d7b747a20"
    assert _confirmed_at(posting + "/thanks", "<title>Zoox</title><h3>Application submitted!</h3>")
    assert _confirmed_at("https://zoox.com/careers/received", "<title>Application Received!</title><p>Thanks</p>")
    assert _confirmed_at("https://zoox.com/careers/received", "<h1>Thank you for applying</h1>")


def test_a_lever_form_or_a_page_that_says_no_such_thing_is_no_confirmation():
    """Fault: the form itself, which a refusal or a captcha keeps on screen, or any page after it, reads as sent."""
    posting = "https://jobs.lever.co/zoox/8b32157b-ab44-4078-85ea-1d8d7b747a20"
    form = ('<title>Application submitted</title><h3>Application submitted!</h3>'
            '<form id="application-form"><button>Submit application</button></form>')
    assert not _confirmed_at(posting + "/apply", form)
    assert not _confirmed_at("https://zoox.com/careers", "<title>Zoox careers</title><h1>Open roles</h1>")


def test_a_press_that_left_lever_s_form_where_it_was_never_sent_it():
    """Fault: Lever's invisible hCaptcha never answered Apply's press (Palantir, Veeva, live 2026-11-27), the form
    stayed as it was, and Apply said it may have gone in, so a form that sent nothing was never sent again. A page
    the press replaced (Lever's /thanks, its "error verifying" page) is no such form."""
    from playwright.sync_api import sync_playwright

    from apply.lever import document_of, never_sent

    posting = "https://jobs.lever.co/palantir/b3d81928-6c26-432f-8a0a-36602c2eefcb"
    form = ('<form id="application-form" method="post"><button id="btn-submit" type="button">Submit application'
            '</button></form>')
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.route("**/*", lambda route: route.fulfill(content_type="text/html", body=form))
        page.goto(posting + "/apply")
        before = document_of(page)
        page.click("#btn-submit")  # hCaptcha's check, which never answers: nothing is posted
        assert never_sent(page, before)
        page.goto(posting + "/apply")  # Lever's answer to a post: its page again, with "error verifying" on it
        assert not never_sent(page, before)
        assert not never_sent(page, None)  # the document was never read: it may have gone in
        browser.close()
