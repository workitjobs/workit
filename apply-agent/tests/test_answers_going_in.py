"""A job stays in view from its Start to its end: while it opens, and while an answer the student gave in the window goes
onto its held form. A student's run said "Every application is done" for 47 s in that time (NixOS, 2026-12-26). No browser."""

import json
from types import SimpleNamespace

from apply import build, fill_engine, rehearsal, upload_origin
from apply.dashboard import Dashboard, NoFrames
from apply.model import Question

URL = "https://jobs.lever.co/acme/1"
READY = rehearsal.READY


def board(saved=lambda *a: "Saved.") -> Dashboard:
    return Dashboard(1, NoFrames(), answer=saved, serve=False)


def answer(window: Dashboard, question: str, text: str) -> None:
    item = next(i for i in window.state()["items"] if question in i.get("questions", []))
    status, _, body = window.respond("POST", "/answer", {"X-Apply-Token": window.token},
                                     json.dumps({"id": item["id"], "question": question, "answer": text}).encode())
    assert status == 200, body


def held(window: Dashboard, *missing: str, **more) -> None:
    window.update(0, company="Acme", role="Intern", posting_url=URL, status="filling")
    window.update(0, status=READY, missing=list(missing), **more)


def putting(window: Dashboard) -> bool:
    return bool(window.state()["tiles"][0].get("putting"))


def test_an_answer_is_on_its_way_from_its_save_till_apply_says_it_is_on_the_form():
    """Fault: nothing tells the window an answer is still going in, so a job with all its questions answered is in none
    of its lists."""
    window = board()
    held(window, "City", again=True)
    assert not putting(window)
    answer(window, "City", "Acton, MA")
    assert putting(window)
    assert window.answered(0) == [("City", "Acton, MA")]
    assert putting(window)  # Apply types it now
    window.update(0, status=READY, missing=[])
    window.filled(0, ["City"])
    assert not putting(window)
    assert window.state()["tiles"][0]["tone"] == "ready"


def test_an_answer_the_form_wont_take_is_asked_again_with_what_the_student_wrote():
    """Fault: the question stays answered, so the form waits with a blank field and no one is asked."""
    window = board()
    held(window, "City", "Pronouns", again=True)
    answer(window, "City", "Acton")
    window.answered(0)
    window.untaken(0, "City")
    window.update(0, status=READY, missing=["City", "Pronouns"])
    state = window.state()
    [item] = state["items"]
    assert item["questions"] == ["City", "Pronouns"] and item["planned"]["City"] == "Acton"
    assert item["untaken"] == ["City"] and not putting(window)
    answer(window, "City", "Acton, MA")  # given again, and taken
    window.answered(0)
    window.update(0, status=READY, missing=["Pronouns"])
    window.filled(0, ["City"])
    assert window.state()["tiles"][0]["untaken"] == []


def test_an_answer_lost_with_its_page_is_asked_again():
    """Fault: an answer handed to the form, whose page failed under it, is on its way for ever."""
    window = board()
    held(window, "City", again=True)
    answer(window, "City", "Acton, MA")
    window.answered(0)
    assert window.answered(0) == []  # the hold's next look: the last one was never heard of again
    assert not putting(window) and window.state()["items"][0]["questions"] == ["City"]


def test_a_paused_form_stays_in_work_till_it_fills_again():
    """Fault: between its last answer and the fill that goes on, the job is in none of the window's lists."""
    window = board()
    held(window, "City", again=True, resume={"ok": True, "why": "Answer the question"})
    answer(window, "City", "Acton, MA")
    window.answered(0)
    window.update(0, status=READY, missing=[], resume={"ok": True})
    window.filled(0, ["City"])
    assert putting(window)  # its Resume is queued
    assert window.resumed(0)
    window.update(0, again=False)
    assert putting(window)
    window.update(0, company="Acme", posting_url=URL, status="filling")
    assert not putting(window) and window.state()["tiles"][0]["tone"] == "filling"


def test_a_form_closed_or_sent_has_no_answer_on_its_way():
    """Fault: a job whose form is gone stays "in work" for good."""
    for end in ({"again": False}, {"status": "submitted"}):
        window = board()
        held(window, "City", again=True)
        answer(window, "City", "Acton, MA")
        window.update(0, **end)
        assert not putting(window), end


def test_a_place_the_forms_search_words_its_own_way_is_the_students_answer(monkeypatch):
    """Fault: Lever's location shows "Acton, MA, USA" for "Acton, MA", and Apply says the form wouldn't take it: the job
    left the window till Apply read the same answer off the page."""
    shown = {"location": "Acton, MA, USA"}
    monkeypatch.setattr(fill_engine, "fill", lambda frame, site, questions, answers: shown)
    monkeypatch.setattr(upload_origin, "frame_may_upload", lambda frame: True)
    page = SimpleNamespace(url=URL, main_frame=SimpleNamespace(url=URL))
    page.frames = [page.main_frame]
    q = Question("location", "Current location", "text")
    form = SimpleNamespace(posting=SimpleNamespace(job_system="lever", url=URL), questions=(q,), where={})
    assert rehearsal._engine_fill(page, form, "Current location", "Acton, MA")
    assert not rehearsal._engine_fill(page, form, "Current location", "Salem, MA")
    shown["location"] = "Actonville, MA"
    assert not rehearsal._engine_fill(page, form, "Current location", "Acton")


def test_the_windows_board_hears_how_each_answer_went(monkeypatch):
    """Fault: the fill ends and the window never hears whether the form took the answer."""
    monkeypatch.setattr(build, "STUDENT", True)
    monkeypatch.setattr(rehearsal, "renote", lambda *a: None)
    for took in (True, False):
        window = board()
        held(window, "City", again=True)
        answer(window, "City", "Acton, MA")
        [(question, text)] = window.answered(0)
        monkeypatch.setattr(rehearsal, "_engine_fill", lambda *a: took)  # noqa: B023
        done = SimpleNamespace(posting=SimpleNamespace(company="Acme", url=URL, id="1"), title="", missing=("City",), filled=3,
                               files=[], questions=(), listed=(), outcome=READY, why="", saved=None, line=lambda: "", warning=lambda: "",
                               wrong=lambda: False, holding=lambda: "")
        rehearsal._fill_answer(SimpleNamespace(title=lambda: "Form", url=URL), question, text, SimpleNamespace(board=window),
                               None, 0, done, lambda line: None)
        asked = [q for i in window.state()["items"] for q in i.get("questions", [])]
        assert not putting(window) and asked == ([] if took else ["City"])

