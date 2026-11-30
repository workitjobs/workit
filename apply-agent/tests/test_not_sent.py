"""The log of what didn't go through and why (KAN-979): every ending but a sent or held form, kept past the run."""

import json

from test_dashboard import FakeFrames

from apply import build, not_sent
from apply.dashboard import Dashboard


def test_an_ending_that_wasnt_sent_is_logged_with_its_reason_and_a_sent_one_is_not(tmp_path, monkeypatch):
    monkeypatch.setattr(not_sent, "LOG", tmp_path / "didnt-go-through.jsonl")
    board = Dashboard(2, FakeFrames({}))
    board.update(0, company="ZOLL", role="SWE Intern", posting_url="https://z.example/1", job_system="workday",
                 status="failed", why="Workday's Next button never answered")
    board.update(0, status="failed")  # the same ending told again is one entry
    board.update(1, company="Roku", role="SWE Intern", posting_url="https://r.example/2", status="submitted")
    board.note("PayPal", "SWE Intern", "Already applied on 2026-11-20", "https://p.example/3")

    entries = not_sent.read()

    assert [(e["company"], e["status"], e["why"]) for e in entries] == [
        ("ZOLL", "failed", "Workday's Next button never answered"),
        ("PayPal", "skipped", "Already applied on 2026-11-20")]
    assert entries[0]["posting_url"] == "https://z.example/1" and entries[0]["job_system"] == "workday"
    assert entries[0]["at"]
    assert all(set(e) <= set(not_sent.FIELDS) for e in entries)  # no answers, no files: only what names the job


def test_the_log_keeps_its_newest_entries(tmp_path, monkeypatch):
    monkeypatch.setattr(not_sent, "LOG", tmp_path / "didnt-go-through.jsonl")
    monkeypatch.setattr(not_sent, "KEEP", 3)
    for n in range(5):
        not_sent.write({"company": f"C{n}", "status": "failed", "why": "x"}, f"2026-11-30T00:00:0{n}")
    assert [e["company"] for e in not_sent.read()] == ["C2", "C3", "C4"]
    assert [e["company"] for e in not_sent.read(limit=1)] == ["C4"]


def test_a_broken_line_is_skipped_not_fatal(tmp_path, monkeypatch):
    log = tmp_path / "didnt-go-through.jsonl"
    monkeypatch.setattr(not_sent, "LOG", log)
    log.write_text('{"company": "A", "status": "failed"}\nnot json\n' + json.dumps({"company": "B"}) + "\n")
    assert [e["company"] for e in not_sent.read()] == ["A", "B"]


def test_a_log_that_cant_be_written_or_read_never_stops_the_run(tmp_path, monkeypatch):
    # A page's words cut in the middle of an emoji (JavaScript's slice) hold half of it, which no file can take; and a
    # line cut off as the Mac went down is no text. Fault: either raises in the fill's own thread, at its end.
    log = tmp_path / "didnt-go-through.jsonl"
    monkeypatch.setattr(not_sent, "LOG", log)
    not_sent.write({"company": "A", "status": "failed", "why": "Sorry \ud83d"}, "2026-11-30T00:00:00")
    assert [e["why"] for e in not_sent.read()] == ["Sorry ?"]
    log.write_bytes(b'{"company": "\xf0\x9f\n')
    not_sent.write({"company": "B", "status": "failed", "why": "x"}, "2026-11-30T00:00:00")
    assert [e["company"] for e in not_sent.read()] == ["B"]


def test_the_cli_prints_the_newest_entries(tmp_path, monkeypatch, capsys):
    from apply import cli
    monkeypatch.setattr(not_sent, "LOG", tmp_path / "didnt-go-through.jsonl")
    for n in range(3):
        not_sent.write({"company": f"C{n}", "status": "skipped", "why": "y"}, "2026-11-30T00:00:00")
    monkeypatch.setattr("sys.argv", ["apply", "didnt-go-through", "--limit", "2"])
    cli.main()
    assert [e["company"] for e in json.loads(capsys.readouterr().out)] == ["C1", "C2"]


def test_the_student_build_keeps_no_log(tmp_path, monkeypatch):
    monkeypatch.setattr(not_sent, "LOG", tmp_path / "didnt-go-through.jsonl")
    monkeypatch.setattr(build, "STUDENT", True)
    not_sent.write({"company": "A", "status": "failed", "why": "x"}, "2026-11-30T00:00:00")
    assert not_sent.read() == []
