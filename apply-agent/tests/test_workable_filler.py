"""Seam 2: the Workable Filler against saved Workable forms."""

import json

import pytest
from conftest import PERRY_FORM, PERRY_URL
from fake_workable import FakeWorkableServer

from apply import workable
from apply.fillers import FILLERS
from apply.model import FillError, Handoff, Posting
from apply.request import resolve
from apply.workable import WorkableFiller


@pytest.fixture
def perry():
    with FakeWorkableServer(PERRY_FORM) as server:
        yield server


def test_fills_and_reads_back_a_saved_form_and_stops_before_submit(perry, one_pager):
    filler = WorkableFiller()
    questions = filler.question_set(PERRY_URL, perry)
    answers = {
        "firstname": "Test",
        "lastname": "Person",
        "email": "test.person@example.com",
        "phone": "+15550100199",  # shown as 555-010-0199 beside the country it picked, +1
        "CA_36806": "Columbus",  # City
        "CA_40605": ["No"],  # a current Perry Homes employee? (checkboxes)
        "CA_51108": "Yes",  # at least 18? (Yes/No radios)
        "CA_47160": "No",  # referred by an employee? (radios)
        "CA_37268": "25",  # desired salary (a number)
        "QA_12404607": "Bachelor's Degree",  # highest education (a dropdown)
        "cover_letter": "I would like to intern at Perry Homes.\nThank you.",
        "resume": one_pager,
    }

    with perry.open(PERRY_URL) as page:
        readback = filler.fill(page, questions, answers)

    assert readback == {**answers, "resume": "one-pager.pdf"}
    assert perry.uploads == ["resume"]
    assert perry.submissions == []


def test_clears_the_unsent_draft_workable_restores_before_filling():
    stale = {"lastname": "Stale", "CA_36808": "Stale County", "experience": [{"id": "section-3", "title": "Stale Title"}]}
    with FakeWorkableServer(PERRY_FORM, draft={"D309E69A5B": stale}) as perry:
        filler = WorkableFiller()
        questions = filler.question_set(PERRY_URL, perry)
        with perry.open(PERRY_URL) as page:
            assert page.locator("#lastname").input_value() == "Stale"  # restored as the form opened
            readback = filler.fill(page, questions, {"firstname": "Test"})
            left = [page.locator("#lastname").input_value(), page.locator("#CA_36808").input_value(),
                    page.locator("[data-ui=experience] li").count()]

    assert readback == {"firstname": "Test"}
    assert left == ["", "", 0]


def test_fill_more_fills_the_filled_form_and_leaves_what_the_student_fixed_meanwhile(perry):
    """Fault (KAN-1055: the essays, filled once WorkIt wrote them): fill_more gives the engine the whole Question set,
    and it blanks each text field it isn't given that changed since it typed it, so the student's fix during the wait
    goes; or it reads the first fill again, and the entries, which the engine reads only as it fills them, drop out of
    the readback; or it opens the form fresh, and the first fill goes."""
    filler = WorkableFiller()
    questions = filler.question_set(PERRY_URL, perry)
    first = {"firstname": "Test", "lastname": "Person", "education": "1",
             "education.1.school": "Suffolk County Community College"}
    more = {"cover_letter": "I would like to intern at Perry Homes."}

    with perry.open(PERRY_URL) as page:
        before = filler.fill(page, questions, first)
        page.locator("#lastname").fill("Person-Smith")  # the student's fix, while WorkIt writes
        readback = filler.fill_more(page, questions, more, before)
        lastname = page.locator("#lastname").input_value()

    assert lastname == "Person-Smith"
    assert readback == {**first, **more}  # the first fill's read stands


def test_submits_a_filled_form(perry, one_pager):
    filler = WorkableFiller()
    questions = filler.question_set(PERRY_URL, perry)
    answers = {
        "firstname": "Test", "lastname": "Person", "email": "test.person@example.com", "phone": "+12125551234",
        "CA_36804": "1 Main St", "CA_36806": "Columbus", "CA_36807": "OH", "CA_37968": "43004",
        "CA_40605": ["No"], "CA_51108": "Yes", "resume": one_pager, "CA_47160": "No", "CA_37268": "25",
        "QA_12404603": "No", "QA_12404604": "No", "QA_12404605": "Yes", "QA_12404606": "No",
        "QA_12404607": "Bachelor's Degree",
    }

    with perry.open(PERRY_URL) as page:
        filler.fill(page, questions, answers)
        filler.submit(page)

    [sent] = perry.submissions
    assert sent.url == "https://apply.workable.com/api/v1/jobs/D309E69A5B/apply"
    assert "Test" in json.dumps(sent.application)


def test_workables_something_went_wrong_toast_is_a_handoff_not_a_timeout(perry):
    """Fault: Workable refused the send with a toast that went within seconds (Digital Control, live 2026-11-27), and
    the submit waited out its confirmation, as if the form might have gone in."""
    with perry.open(PERRY_URL) as page:
        workable._ready(page)  # the cookie banner answered, as a fill leaves it
        page.evaluate("""(submit) => window.addEventListener('click', (event) => {
          if (!event.target.closest(submit)) return;
          event.stopImmediatePropagation(); event.preventDefault();
          const toast = document.createElement('div');
          toast.textContent = 'Something went wrong. We are working on this, please try again later.';
          document.body.append(toast);
          setTimeout(() => toast.remove(), 3000);
        }, true)""", workable.SUBMIT)
        with pytest.raises(Handoff, match="Something went wrong. We are working on this"):
            WorkableFiller().submit(page)

    assert perry.submissions == []


def test_a_workable_posting_is_filled_by_the_workable_filler():
    posting = Posting("perry", "Perry Homes", "2027 Summer Internship - Options Analyst", PERRY_URL)

    assert posting.job_system == "workable"
    assert isinstance(FILLERS[posting.job_system], WorkableFiller)


def test_a_request_for_a_workable_posting_is_named_as_workable_names_it(perry):
    posting, stop = resolve(PERRY_URL, perry)
    _, board = resolve("https://apply.workable.com/perryhomes/", perry)

    assert stop is None
    assert (posting.company, posting.title) == ("Perry Homes", "2027 Summer Internship - Options Analyst")
    assert board.status == "failed" and "not a link to a job posting" in board.reason.lower()


def test_a_workable_shortlink_without_account_slug_is_accepted(perry):
    """KAN-1013: Workable's API returns shortlinks (apply.workable.com/j/CODE) with
    no company slug. These are valid postings and must not be rejected."""
    posting, stop = resolve("https://apply.workable.com/j/D309E69A5B", perry)

    assert stop is None
    assert posting.job_system == "workable"


def test_an_upload_workable_never_finishes_is_named_as_unfilled(monkeypatch, one_pager):
    monkeypatch.setattr(workable, "SHOWN_WAIT", 500)
    with FakeWorkableServer(PERRY_FORM, storage_delay=5_000) as slow:
        filler = WorkableFiller()
        questions = filler.question_set(PERRY_URL, slow)

        with slow.open(PERRY_URL) as page, pytest.raises(FillError, match="^resume: .*one-pager.pdf"):
            filler.fill(page, questions, {"resume": one_pager})
