"""Seam 2: the Rippling Filler against Rippling's saved job API answers and a fake Rippling form."""

import time

import pytest
from conftest import FIXTURES, FORMS
from fake_rippling import FakeRipplingServer

from apply import company, fill_engine, request
from apply.fill_engine import plan
from apply.fillers import FILLERS
from apply.model import FillError, Handoff, Posting
from apply.profile import ApplicantProfile
from apply.rippling import RipplingFiller

RIPPLING_FORM = FORMS / "rippling-rippling"
RIPPLING_URL = "https://ats.rippling.com/rippling/jobs/a07e4e46-3721-4934-b57b-0d58412e22ba"
TIVE_FORM = FORMS / "rippling-tive"
TIVE_URL = "https://ats.rippling.com/tive-careers/jobs/c88ab3d3-a8e7-4639-b95b-d6c9b5290dd0"

SUMMER = "customQuestions.6ab5476a04b5920be3201cdf.a66b1a66-c374-4fde-91b4-92b33796320d"
GRADUATION = "customQuestions.6ab5476a04b5920be3201cdf.bb2d2547-3e43-4ac6-a86e-3c783e576065"
SCHOOL = "customQuestions.6ab5476a04b5920be3201cdf.8c66b335-b966-4b8a-93d7-7a858dc71dd7"
AUTHORIZATION = "customQuestions.6ab5476a04b5920be3201ce0.76bae754-0426-42f6-8c66-298e0797525c"


def test_attaches_the_resume_first_then_fills_over_what_rippling_parsed_and_reads_back(one_pager):
    filler = RipplingFiller()
    answers = {
        "resume": one_pager,
        "first_name": "Test",
        "last_name": "Person",
        "email": "test.person@example.com",
        "pronouns": "He/him/his",  # a dropdown you can type in
        "phone_number": "+15165550199",
        "location": "Woodbury, NY, USA",  # Google's city search
        "linkedin_link": "https://www.linkedin.com/in/test-person",
        SUMMER: "Yes",  # a knockout dropdown
        GRADUATION: "Between January 2028 - May 2028",
        SCHOOL: "Stony Brook University",
        AUTHORIZATION: "No",  # radios
        "eeoc.gender": "Male",
        "eeoc.race": "Asian",
    }
    with FakeRipplingServer(RIPPLING_FORM) as server:
        questions = filler.question_set(RIPPLING_URL, server)
        with server.open(RIPPLING_URL) as page:
            readback = filler.fill(page, questions, answers)

    assert server.parsed == ["one-pager.pdf"]
    assert readback == {**answers, "resume": "one-pager.pdf"}
    assert server.submissions == []


def test_a_rippling_posting_is_filled_by_the_rippling_filler():
    posting = Posting("p", "Rippling", "Intern", RIPPLING_URL)

    assert posting.job_system == "rippling"
    assert isinstance(FILLERS[posting.job_system], RipplingFiller)


def test_the_location_is_planned_as_rippling_s_city_search_names_it():
    # The page asks "Location", a search of Google's cities ("Woodbury, NY, USA").
    profile = ApplicantProfile.load(FIXTURES / "planner-profile.yaml")
    with FakeRipplingServer(RIPPLING_FORM) as server:
        questions = RipplingFiller().question_set(RIPPLING_URL, server)

    planned = plan(questions, Posting("p", "Rippling", "Intern", RIPPLING_URL), profile)

    assert planned.answers["location"] == "Springfield, IL, USA"


def test_a_pasted_rippling_link_is_named_and_its_posting_text_read_from_the_job_api():
    with FakeRipplingServer(TIVE_FORM) as server:
        posting, ended = request.resolve(TIVE_URL, server)
        material = company.description(posting, server)

    assert ended is None
    assert (posting.company, posting.title) == ("Tive Inc", "Software Engineer Co-op")
    assert "Tive" in material and "<p" not in material


def test_submits_the_filled_form_once_and_waits_for_rippling_to_confirm(one_pager):
    filler = RipplingFiller()
    with FakeRipplingServer(RIPPLING_FORM) as server:
        questions = filler.question_set(RIPPLING_URL, server)
        with server.open(RIPPLING_URL) as page:
            filler.fill(page, questions, {"resume": one_pager, "first_name": "Test", SUMMER: "Yes"})
            filler.submit(page)

    [submission] = server.submissions
    assert (submission.application["first_name"], submission.application[SUMMER]) == ("Test", "Yes")


def test_a_turnstile_challenge_at_submit_is_a_handoff_and_sends_nothing(one_pager):
    filler = RipplingFiller()
    with FakeRipplingServer(RIPPLING_FORM, turnstile=True) as server:
        questions = filler.question_set(RIPPLING_URL, server)
        with server.open(RIPPLING_URL) as page:
            filler.fill(page, questions, {"first_name": "Test"})
            with pytest.raises(Handoff, match="captcha") as handoff:
                filler.submit(page)

    assert handoff.value.bot_signal == "captcha"
    assert server.submissions == []


def test_waits_for_rippling_to_put_in_what_it_parsed_before_filling_over_it(one_pager):
    # Rippling's parse empties Location; put in after the city was picked, it left the field required.
    filler = RipplingFiller()
    answers = {"resume": one_pager, "first_name": "Test", "location": "Woodbury, NY, USA"}
    with FakeRipplingServer(RIPPLING_FORM, parse_settles=2000) as server:
        questions = filler.question_set(RIPPLING_URL, server)
        with server.open(RIPPLING_URL) as page:
            readback = filler.fill(page, questions, answers)
            page.wait_for_timeout(2500)  # any parse still to come has come
            filler.submit(page)

    assert readback == {**answers, "resume": "one-pager.pdf"}
    [submission] = server.submissions
    assert submission.application["location"] == "Woodbury, NY, USA"


def test_a_posting_link_opens_its_form_page():
    # Rippling's Posting page shows the role and an "Apply now" link; the form is at /apply.
    assert RipplingFiller().form_url(RIPPLING_URL) == RIPPLING_URL + "/apply?step=application"


def test_fill_more_reads_the_phone_as_the_first_fill_did_while_the_page_holds_its_digits(monkeypatch):
    """Fault (KAN-1055): fill_more reads the first fill's fields again with the engine's `readback`, which gives the
    phone as "+<code><digits>" where `fill` gave it as planned, so a profile's "1-516-555-0199" reads otherwise and
    costs a replan and a fill again; or a number the student changed during the wait reads as the planned one."""
    shown = {"phone_number": "+15165550199", "first_name": "Test"}

    def call(page, function, site, *args):
        assert (function, site) == ("readback", "rippling"), f"the engine's {function} was called"
        return dict(shown)

    monkeypatch.setattr(fill_engine, "call", call)
    before = {"phone_number": "1-516-555-0199", "first_name": "Test"}

    assert RipplingFiller().fill_more(None, [], {}, before) == before
    shown["phone_number"] = "+16315550142"  # typed during the wait
    assert RipplingFiller().fill_more(None, [], {}, before)["phone_number"] == "+16315550142"


def test_a_crashed_form_is_loaded_again_and_filled():
    # Overland AI's (seen live 2026-11-27): "We're experiencing an issue. Check back shortly." and no fields.
    filler = RipplingFiller()
    with FakeRipplingServer(RIPPLING_FORM, crashes=1) as server:
        questions = filler.question_set(RIPPLING_URL, server)
        with server.open(filler.form_url(RIPPLING_URL)) as page:
            filler.form_shown(page)
            readback = filler.fill(page, questions, {"first_name": "Test"})

    assert server.form_loads == 2
    assert readback == {"first_name": "Test"}


def test_a_form_that_stays_crashed_fails_in_seconds_saying_what_rippling_said():
    # Fault: waiting out the engine's 30 s for a field (Overland AI's failed after 275 s).
    filler = RipplingFiller()
    with FakeRipplingServer(RIPPLING_FORM, crashes=99) as server:
        with server.open(filler.form_url(RIPPLING_URL)) as page:
            began = time.monotonic()
            with pytest.raises(FillError, match="We're experiencing an issue. Check back shortly.") as error:
                filler.form_shown(page)
            took = time.monotonic() - began

    assert str(error.value).startswith("the form never showed")
    assert server.form_loads == 3 and took < 10
    assert server.submissions == []
