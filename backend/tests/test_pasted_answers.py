"""
Written Answers without Claude (KAN-385), spec seam 2: the webapp's page
lists every question the open batch tabs need written, and the student
pastes an answer to each, driven through the API the page calls, against
this run's throwaway test database. A pasted answer goes through the same
save and checks as the connector's (pipeline.save_answers, checks.py), so a
failing one is refused with its reasons and never reaches the tab, and a
passing one is what the tab reads and fills. The one check a paste skips
is copying the student's own writing samples: the student put the text
there themselves, and that check exists to stop their Claude parroting
the samples.
"""

import base64
import uuid

import pytest
from sqlalchemy import text

from app.auto_apply import pipeline, written
from app.services.resume_render import Rendered
from tests.test_connector import (  # noqa: F401  (fixtures)
    _api,
    _signed_in_as,
    _student_queues,
    _tab_asks,
    applicant,
    claude,
    running,
)
from tests.test_connector_checks import CHECKS, CLEAN, SAMPLE, WHY, _company

pytestmark = pytest.mark.anyio

PROUD = {"name": "question_8", "label": "Tell us about a project you are proud of.", "required": False, "max_length": None}


async def _page(me: str) -> list[dict]:
    """What the Written Answers page lists."""
    async with _api() as webapp:
        res = await webapp.get(f"{me}/written-questions")
    assert res.status_code == 200, res.text
    return res.json()


async def _paste(me: str, job: str, **answers: str):
    async with _api() as webapp:
        return await webapp.put(
            f"{me}/applications/{job}/written-answers",
            json={"answers": [{"name": n, "answer": a} for n, a in answers.items()]},
        )


async def test_the_page_lists_every_unanswered_question_by_posting(running, applicant, database):  # noqa: F811
    me, (first, second, _asked_nothing, gone) = await _student_queues(database, applicant, 4)
    await _company(database, second, "Globex")
    await _tab_asks(me, first, WHY)
    await _tab_asks(me, second, WHY, PROUD)
    await _tab_asks(me, gone, PROUD)
    # Third's form asked nothing written; gone's application was skipped, so its form is closed.
    async with _api() as extension:
        assert (await extension.post(f"{me}/applications/{gone}/finish", json={"outcome": "skipped"})).status_code == 200
    # First's question is answered already.
    assert (await _paste(me, first, question_7=CLEAN)).status_code == 200

    page = await _page(me)

    assert [p["job_id"] for p in page] == [second]
    assert page[0]["company"] == "Globex" and page[0]["title"]
    assert [(q["name"], q["label"], q["max_length"]) for q in page[0]["questions"]] == [
        ("question_7", WHY["label"], 300), ("question_8", PROUD["label"], None),
    ]


# Every check but copying the student's own samples, which a paste skips (below).
PASTE_CHECKS = {name: check for name, check in CHECKS.items() if name != "copied from a writing sample"}


@pytest.mark.parametrize("check", PASTE_CHECKS)
async def test_a_pasted_answer_that_fails_a_check_is_refused_with_its_reason(running, applicant, database, monkeypatch, check):  # noqa: F811
    failing, reason = PASTE_CHECKS[check]

    async def samples(db, applicant_id):
        return [SAMPLE]

    monkeypatch.setattr(written, "writing_samples", samples)
    me, (job, other) = await _student_queues(database, applicant, 2)
    await _company(database, other, "Globex")
    await _tab_asks(me, job, WHY)

    refused = await _paste(me, job, question_7=failing)

    assert refused.status_code == 422, refused.text
    reasons = refused.json()["detail"]["reasons"]
    assert list(reasons) == ["question_7"] and any(reason in r for r in reasons["question_7"]), reasons
    # Nothing reached the tab, and the page still lists the question.
    assert (await _tab_asks(me, job))[0]["answer"] is None
    assert [q["name"] for q in (await _page(me))[0]["questions"]] == ["question_7"]


async def test_a_passing_answer_is_what_the_tab_fills_and_leaves_the_page(running, applicant, database):  # noqa: F811
    me, (job,) = await _student_queues(database, applicant, 1)
    await _tab_asks(me, job, WHY, PROUD)

    saved = await _paste(me, job, question_7=f"  {CLEAN}\n")

    assert saved.status_code == 200, saved.text
    assert saved.json() == {"saved": 1, "left": 1}
    # The tab's poll (GET .../questions) reads it, trimmed, as it reads the connector's.
    assert [q["answer"] for q in await _tab_asks(me, job)] == [CLEAN, None]
    assert [q["name"] for q in (await _page(me))[0]["questions"]] == ["question_8"]
    # The student's Claude is not asked for it again.
    async with database() as db:
        left = await pipeline.next_to_write(db, applicant)
    assert [q.name for q in left.questions] == ["question_8"]


async def test_a_paste_is_refused_for_a_question_or_application_that_isnt_open(running, applicant, database):  # noqa: F811
    me, (job, closed) = await _student_queues(database, applicant, 2)
    await _tab_asks(me, job, WHY)
    await _tab_asks(me, closed, WHY)
    async with _api() as extension:
        await extension.post(f"{me}/applications/{closed}/finish", json={"outcome": "submitted"})

    unknown = await _paste(me, job, question_9=CLEAN)
    empty = await _paste(me, job, question_7="   ")
    sent = await _paste(me, closed, question_7=CLEAN)

    assert unknown.status_code == 422 and list(unknown.json()["detail"]["reasons"]) == ["question_9"]
    assert empty.status_code == 422 and list(empty.json()["detail"]["reasons"]) == ["question_7"]
    assert sent.status_code == 409, sent.text
    assert [p["job_id"] for p in await _page(me)] == [job]


async def test_only_the_student_reads_or_pastes_their_answers(running, applicant, database):  # noqa: F811
    me, (job,) = await _student_queues(database, applicant, 1)
    await _tab_asks(me, job, WHY)
    async with database() as session:
        other = (await session.execute(text("SELECT gen_random_uuid()"))).scalar_one()
    _signed_in_as(other)

    assert (await _paste(me, job, question_7=CLEAN)).status_code == 403
    async with _api() as webapp:
        assert (await webapp.get(f"{me}/written-questions")).status_code == 403


async def test_the_student_may_paste_their_own_writing_sample_but_their_claude_may_not(running, applicant, database):  # noqa: F811
    """The 5-word copy check stops the student's Claude parroting their
    samples; a sample the student pastes in themselves is their choice. It
    is saved and stays through the tab's re-check (PUT .../questions with
    the form's limit), while their Claude saving the same words is still
    refused."""
    me, (job, claudes, later) = await _student_queues(database, applicant, 3)
    async with _api() as webapp:
        added = await webapp.post(f"{me}/writing-samples", json={"text": SAMPLE})
    assert added.status_code == 201, added.text
    for each in (job, claudes, later):
        await _tab_asks(me, each, PROUD)

    pasted = await _paste(me, job, question_8=SAMPLE)
    async with claude(applicant) as client:
        parroted = await client.call_tool("save_answers", {"job_id": claudes, "answers": [
            {"name": "question_8", "answer": SAMPLE, "unsupported": []}]})

    assert pasted.status_code == 200, pasted.text
    assert [q["answer"] for q in await _tab_asks(me, job, PROUD)] == [SAMPLE]
    assert parroted.is_error and "writing samples" in parroted.content[0].text
    assert (await _tab_asks(me, claudes))[0]["answer"] is None
    async with database() as db:
        bank = await pipeline.answer_bank(db, applicant, later)
    # A question in words the tab sent may be an essay: the paste stays on its application (W11).
    assert bank.answers == {}


async def test_a_pasted_answer_is_deleted_from_the_page_and_asked_again(running, applicant, database):  # noqa: F811
    """Every saved answer is deletable (KAN-369): `own_only=false` takes back one
    saved with Check and Save, not own; the guess card's Undo (the default) never
    does. The question the tab still asks shows on the page again, unanswered."""
    me, (job,) = await _student_queues(database, applicant, 1)
    await _tab_asks(me, job, WHY)
    assert (await _paste(me, job, question_7=CLEAN)).status_code == 200

    async with _api() as webapp:
        undo = await webapp.delete(f"{me}/applications/{job}/answers", params={"name": "question_7"})
        kept = [q["answer"] for q in await _tab_asks(me, job)]
        deleted = await webapp.delete(f"{me}/applications/{job}/answers", params={"name": "question_7", "own_only": "false"})

    assert (undo.status_code, deleted.status_code) == (204, 204)
    assert kept == [CLEAN]
    assert [q["answer"] for q in await _tab_asks(me, job)] == [None]
    assert [q["name"] for q in (await _page(me))[0]["questions"]] == ["question_7"]


COVER = {"name": "question_9", "label": "Cover Letter", "required": False, "max_length": None}


async def _cover_letters(me: str):
    async with _api() as webapp:
        return await webapp.get(f"{me}/cover-letters")


async def test_the_cover_letters_tab_lists_only_cover_letters_last_saved_first(running, applicant, database):  # noqa: F811
    """Documents' Cover Letters tab (KAN-766): each saved answer whose
    Question type is cover-letter, with its posting and stage; a plain
    written answer is not one."""
    me, (first, second) = await _student_queues(database, applicant, 2)
    await _company(database, first, "Globex")
    await _tab_asks(me, first, WHY, COVER)
    await _tab_asks(me, second, COVER)
    assert (await _paste(me, first, question_7=CLEAN, question_9=CLEAN)).status_code == 200
    assert (await _paste(me, second, question_9=CLEAN)).status_code == 200

    res = await _cover_letters(me)

    assert res.status_code == 200, res.text
    letters = res.json()
    assert [(c["job_id"], c["name"]) for c in letters] == [(second, "question_9"), (first, "question_9")]
    globex = letters[1]
    assert globex["company"] == "Globex" and globex["title"] and globex["label"] == "Cover Letter"
    assert globex["text"] == CLEAN and globex["own"] is False and globex["answered_at"]
    assert globex["stage"] == "queued" and globex["closed"] is False


async def test_a_letter_their_claude_wrote_is_known_by_its_plan_not_its_label(running, applicant, database):  # noqa: F811
    me, (job,) = await _student_queues(database, applicant, 1)
    await _tab_asks(me, job, WHY, COVER)
    assert (await _paste(me, job, question_7=CLEAN, question_9=CLEAN)).status_code == 200
    # Their Claude planned WHY as a cover letter and COVER as something else.
    async with database() as session:
        for name, kind in (("question_7", "cover-letter"), ("question_9", "why-company")):
            await session.execute(
                text("UPDATE written_answers SET review = CAST(:r AS jsonb) WHERE job_id = :j AND name = :n"),
                {"r": f'{{"plan": {{"type": "{kind}"}}}}', "j": job, "n": name},
            )
        await session.commit()

    assert [c["name"] for c in (await _cover_letters(me)).json()] == ["question_7"]


async def test_only_the_student_reads_their_cover_letters(running, applicant, database):  # noqa: F811
    me, _ = await _student_queues(database, applicant, 1)
    async with database() as session:
        other = (await session.execute(text("SELECT gen_random_uuid()"))).scalar_one()
    _signed_in_as(other)

    assert (await _cover_letters(me)).status_code == 403


LETTER = "Dear Hiring Team,\n\n" + "I built a train tracker that riders use every day. " * 8 + "\n\nSincerely,\nSam"


async def _submitted(me: str, database, job: str, *answers: dict) -> None:
    """The student submits `job`'s form in WorkIt Auto Apply, which keeps what it sent."""
    async with database() as session:
        await session.execute(
            text("UPDATE job_applications SET stage = 'applied', applied_at = now() WHERE job_id = :j"), {"j": job}
        )
        await session.commit()
    async with _api() as app:
        res = await app.put(f"{me}/applications/{job}/sent", json={"answers": list(answers)})
    assert res.status_code == 204, res.text


async def test_a_letter_workit_auto_apply_sent_is_listed(running, applicant, database):  # noqa: F811
    """Fault: the Mac app's letters were kept in sent_applications, which the tab never read."""
    me, (job, saved) = await _student_queues(database, applicant, 2)
    await _company(database, job, "Globex")
    await _tab_asks(me, saved, COVER)
    assert (await _paste(me, saved, question_9=CLEAN)).status_code == 200
    await _submitted(
        me, database, job,
        {"question": "Email", "answer": "sam@example.com"},
        {"question": "Why Globex?", "answer": LETTER, "ai": True},
        {"question": "Cover Letter", "answer": LETTER, "ai": True},
    )

    letters = (await _cover_letters(me)).json()

    assert [(c["job_id"], c["name"]) for c in letters] == [(job, "sent-2"), (saved, "question_9")]
    sent = letters[0]
    assert sent["company"] == "Globex" and sent["label"] == "Cover Letter" and sent["stage"] == "applied"
    assert sent["text"] == LETTER and sent["own"] is False and sent["answered_at"]


async def test_a_letter_downloads_as_a_pdf_named_for_its_company(running, applicant, database, monkeypatch):  # noqa: F811
    me, (job,) = await _student_queues(database, applicant, 1)
    await _company(database, job, "Globex")
    await _submitted(me, database, job, {"question": "Cover Letter", "answer": LETTER, "ai": True})
    made = []

    def render(text_, identity):
        made.append((text_, identity.name))
        return Rendered(b"%PDF", 1, ("\U0001f680",))

    monkeypatch.setattr("app.routers.pasted_answers.render_letter", render)
    async with _api() as webapp:
        res = await webapp.get(f"{me}/cover-letters/{job}/pdf", params={"name": "sent-0"})
        gone = await webapp.get(f"{me}/cover-letters/{job}/pdf", params={"name": "sent-9"})
        _signed_in_as(uuid.uuid4())
        stranger = await webapp.get(f"{me}/cover-letters/{job}/pdf", params={"name": "sent-0"})

    assert res.status_code == 200, res.text
    assert res.json() == {
        "pdf": base64.b64encode(b"%PDF").decode(), "file_name": "Globex Cover Letter.pdf",
        "missing_characters": ["\U0001f680"],
    }
    assert [t for t, _ in made] == [LETTER] and made[0][1]
    assert gone.status_code == 404 and stranger.status_code == 403


async def test_a_sent_file_name_or_a_yes_is_no_letter(running, applicant, database):  # noqa: F811
    """Fault: the student's own file, kept by its name alone, was listed as the letter's text."""
    me, (job,) = await _student_queues(database, applicant, 1)
    await _submitted(
        me, database, job,
        {"question": "Cover Letter", "answer": "Sam_Cover_Letter.pdf"},
        {"question": "Did you attach a cover letter?", "answer": "Yes"},
        {"question": "Cover letter topics", "answer": ["Trains", "Maps"]},
    )

    assert (await _cover_letters(me)).json() == []


async def test_an_application_lists_the_letter_it_sent_not_the_one_saved_before(running, applicant, database):  # noqa: F811
    me, (job,) = await _student_queues(database, applicant, 1)
    await _tab_asks(me, job, COVER)
    assert (await _paste(me, job, question_9=CLEAN)).status_code == 200
    await _submitted(me, database, job, {"question": "Cover Letter", "answer": LETTER})

    letters = (await _cover_letters(me)).json()

    assert [c["name"] for c in letters] == ["sent-0"] and letters[0]["own"] is True


@pytest.mark.parametrize(("answer", "is_long"), [
    (LETTER, True),
    ("word " * written.LETTER_WORDS, True),
    ("word " * (written.LETTER_WORDS - 1), False),
    ("Sam_Cover_Letter.pdf", False),
    (["word"] * 50, False),
])
def test_only_a_long_text_may_be_a_sent_letter(answer, is_long):
    assert written.long_answers([[1, "sam@example.com"], [2, answer, 1]]) == ([(1, 2, answer, True)] if is_long else [])
