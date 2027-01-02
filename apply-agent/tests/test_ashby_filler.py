"""Seam 2: the Ashby Filler against a saved Ashby form."""

from datetime import date

import pytest
from conftest import (
    AMPLIFY_FORM,
    AMPLIFY_URL,
    APPLY,
    FIXTURES,
    SEMGREP_FORM,
    SEMGREP_URL,
    SKYDIO_FORM,
    SKYDIO_URL,
)
from fakes import FakeJobServer

from apply import bot_signals
from apply.ashby import AshbyFiller
from apply.fill_engine import plan
from apply.model import Closed, Handoff, Posting, Question
from apply.profile import ApplicantProfile


def test_fills_and_reads_back_a_saved_form_and_stops_before_submit(ashby_server, one_pager):
    filler = AshbyFiller()
    questions = filler.question_set(SKYDIO_URL, ashby_server)
    answers = {
        "_systemfield_name": "Test Person",
        "_systemfield_email": "test.person@example.com",
        "6165f03b-05a6-4df2-be8d-7a7cda5b110c": "+1 555 010 0199",  # Phone Number
        "c844e287-5fe4-4294-9317-9f17ca09f26e": "https://www.linkedin.com/in/test-person",  # Linkedin URL
        "6740d716-7398-44bc-acc7-f6c9ab74edd5": "No",  # Prior US Government Employment? (Yes/No buttons)
        "e3b7defc-c91c-4b8a-bde2-b838f2ed0a6f": ["May 2027"],  # start month(s) (checkboxes)
        "_systemfield_eeoc_veteran_status": "I am not a protected veteran",  # radios
        "_systemfield_resume": one_pager,
    }

    with ashby_server.open(SKYDIO_URL) as page:
        readback = filler.fill(page, questions, answers)

    assert readback == {**answers, "_systemfield_resume": "one-pager.pdf"}
    assert ashby_server.submissions == []


def test_reads_the_question_set_from_the_page_when_the_query_fails():
    filler = AshbyFiller()
    with FakeJobServer(SKYDIO_FORM) as up:
        from_query = filler.question_set(SKYDIO_URL, up)
    with FakeJobServer(SKYDIO_FORM, question_api_down=True) as down:
        from_page = filler.question_set(SKYDIO_URL, down)

    assert Question("6740d716-7398-44bc-acc7-f6c9ab74edd5", "Prior US Government Employment?", "select", True, ("Yes", "No")) in from_page
    assert from_page == from_query


NAME = "_systemfield_name"
RESUME = "_systemfield_resume"


UNAVAILABLE = "Application submission is unavailable at this time, please try again later."


def test_a_form_ashby_wont_serve_is_a_handoff_in_its_words_not_a_timeout(one_pager):
    # Seen live on Base Power and Cohere (2026-10-19): the notice stood where the form should be.
    filler = AshbyFiller()
    with FakeJobServer(SKYDIO_FORM) as up:
        questions = filler.question_set(SKYDIO_URL, up)
    with FakeJobServer(SKYDIO_FORM, unavailable=True) as server:
        with server.open(SKYDIO_URL) as page, pytest.raises(Handoff) as handoff:
            filler.fill(page, questions, {NAME: "Test Person", RESUME: one_pager})

    assert str(handoff.value) == f"Ashby showed no form: {UNAVAILABLE}"
    assert handoff.value.bot_signal == bot_signals.REFUSED


def test_reading_the_question_set_from_a_form_ashby_wont_serve_is_a_handoff():
    with FakeJobServer(SKYDIO_FORM, question_api_down=True, unavailable=True) as server:
        with pytest.raises(Handoff, match="Ashby showed no form"):
            AshbyFiller().question_set(SKYDIO_URL, server)


def test_semgrep_s_start_days_are_answered_from_his_term_and_filled():
    # Semgrep (seen live, 2026-10-20): left blank as a Missing fact.
    filler = AshbyFiller()
    profile = ApplicantProfile.load(FIXTURES / "planner-profile.yaml", APPLY / "policies.default.yaml")
    with FakeJobServer(SEMGREP_FORM) as server:
        questions = filler.question_set(SEMGREP_URL, server)
        [start] = [q for q in questions if q.label.startswith("Are you available to start on either")]
        planned = plan(questions, Posting("p", "Semgrep", "Intern", SEMGREP_URL), profile)
        with server.open(SEMGREP_URL) as page:
            readback = filler.fill(page, questions, {start.name: planned.answers[start.name]})

    assert start not in planned.missing
    assert readback == {start.name: "Yes"}
    assert server.submissions == []


def test_an_answer_ashby_s_saved_form_lacks_reads_back_blank():
    # Whatnot (seen live, 2026-10-20): the page showed answers Ashby had not
    # saved, so the readback passed and only Lisul's own submit found them.
    # Fault (KAN-1055): fill_more, the essays' fill once WorkIt wrote them, reads the first fill's fields again with
    # the engine's readback, which reads the page, so the lost answer passes again.
    filler = AshbyFiller()
    linkedin, email = "question_9925006007", "_systemfield_email"
    with FakeJobServer(SEMGREP_FORM, lost_saves=(linkedin,)) as server:
        questions = filler.question_set(SEMGREP_URL, server)
        assert any(q.name == linkedin for q in questions)
        with server.open(SEMGREP_URL) as page:
            readback = filler.fill(page, questions, {NAME: "Test Person", linkedin: "https://www.linkedin.com/in/test"})
            more = filler.fill_more(page, questions, {email: "test.person@example.com"}, readback)

    assert readback == {NAME: "Test Person", linkedin: ""}
    assert more == {**readback, email: "test.person@example.com"}


EDUCATION = "_systemfield_education_history"
SCHOOL, DEGREE, MAJOR = f"{EDUCATION}-school", f"{EDUCATION}-degree", f"{EDUCATION}-major"
START, END, STILL = f"{EDUCATION}-startDate", f"{EDUCATION}-endDate", f"{EDUCATION}-isCurrent"


def _amplify_plan():
    profile = ApplicantProfile.load(FIXTURES / "planner-profile.yaml", APPLY / "policies.default.yaml")
    with FakeJobServer(AMPLIFY_FORM) as server:
        questions = AshbyFiller().question_set(AMPLIFY_URL, server)
    return questions, plan(questions, Posting("p", "Amplify", "Intern", AMPLIFY_URL), profile, today=date(2026, 10, 21))


def test_amplify_s_education_history_is_asked_as_one_entry_and_planned_from_the_profile():
    # Amplify (seen live, 2026-10-21): the required Education History was never
    # in the Question set, so it was left empty.
    questions, planned = _amplify_plan()
    asked = {q.name: q for q in questions}

    assert asked[SCHOOL] == Question(SCHOOL, "Education 1 / School", "text", True)
    assert [asked[n].label for n in (DEGREE, MAJOR, STILL)] == [
        "Education 1 / Degree", "Education 1 / Field of Study", "Education 1 / Still Student?"]
    assert asked[END].label == f"Education 1 / End Date, up to December {date.today().year + 1} (MM/YYYY)"
    assert planned.answers[SCHOOL] == "Example State University"
    assert planned.answers[DEGREE] == "Bachelor's Degree"
    assert planned.answers[MAJOR] == "Computer Science"
    assert planned.answers[STILL] == "Yes"
    assert END not in planned.answers  # May 2028 isn't offered; "Still Student?" says it instead
    assert not {SCHOOL, DEGREE, MAJOR, START, END, STILL} & {q.name for q in planned.missing + planned.drafts}


def test_a_posting_ashby_says_is_not_found_is_closed_not_a_timeout():
    # Cursor's (live, 2026-11-25): Ashby's job query still answered, but its page said "Page not found".
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content('<h1 class="_title_dea4p_33">Page not found</h1><p>The page you requested was not found</p>')
        with pytest.raises(Closed, match="Page not found"):
            AshbyFiller().fill(page, [], {})
        browser.close()
