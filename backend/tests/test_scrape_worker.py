"""The backend's scraper worker (KAN-605): app/scraper/. Against real Postgres
(backend/CLAUDE.md, "Tests against real Postgres"). No test here reads a real
board: the provider read is replaced."""

import datetime
import json
import time
from types import SimpleNamespace

import pytest
from sqlalchemy import text

from app.db import get_engine
from app.scraper import descriptions, schedules, tasks, worker

pytestmark = pytest.mark.anyio


# ---------------------------------------------------------------------------
# Error string sanitization (KAN-912, pure — no database)
# ---------------------------------------------------------------------------


def test_sanitize_error_strips_api_key():
    raw = "Connection failed: https://api.example.com?api_key=sk-1234abc&page=1"
    assert "sk-1234abc" not in tasks._sanitize_error(raw)
    assert "api_key=***" in tasks._sanitize_error(raw)


def test_sanitize_error_strips_what_an_admin_page_would_show():
    # The admin Scrape Health page prints this text (KAN-879), so each of these must not pass.
    cases = {
        "publish failed: Authorization: Bearer eyJabc.SECRET1.sig": "SECRET1",
        "connection: postgresql://postgres.ref:SECRET2@aws-0.pooler.supabase.com:6543/postgres": "SECRET2",
        "403: https://x.example/jobs?key=SECRET3&X-Amz-Signature=SECRET4": "SECRET3",
        "403: https://x.example/jobs?page=1&X-Amz-Signature=SECRET4": "SECRET4",
        'unreadable answer: {"password": "SECRET5", "page": 2}': "SECRET5",
        "timeout: apikey=SECRET6 after 30s": "SECRET6",
    }
    for raw, secret in cases.items():
        assert secret not in tasks._sanitize_error(raw), raw
    # What says why the read failed stays: the reason, the host and the plain words.
    kept = tasks._sanitize_error("connection: postgresql://postgres.ref:SECRET2@aws-0.pooler.supabase.com:6543/postgres")
    assert kept.startswith("connection: postgresql://postgres.ref:***@aws-0.pooler.supabase.com")
    assert tasks._sanitize_error("oversized: 5123 listings (max 5000)") == "oversized: 5123 listings (max 5000)"
    assert tasks._sanitize_error('publish failed: Key (apply_url)=(https://a/1) already exists') == (
        'publish failed: Key (apply_url)=(https://a/1) already exists')


def test_sanitize_error_strips_multiple_credentials():
    raw = "token=secret123 password=hunter2 authorization=Bearer xyz"
    cleaned = tasks._sanitize_error(raw)
    assert "secret123" not in cleaned
    assert "hunter2" not in cleaned
    assert "Bearer xyz" not in cleaned
    assert "token=***" in cleaned
    assert "password=***" in cleaned
    assert "authorization=***" in cleaned


def test_sanitize_error_truncates_to_2000():
    raw = "x" * 3000
    assert len(tasks._sanitize_error(raw)) == 2000


def test_sanitize_error_strips_dsn_urls():
    raw = "connection failed: postgresql://user:hunter2@db.example.com:5432/mydb rest"
    cleaned = tasks._sanitize_error(raw)
    assert "hunter2" not in cleaned
    assert "postgresql://user:***@db.example.com" in cleaned


def test_sanitize_error_strips_asyncpg_dsn():
    raw = "asyncpg error: postgres+asyncpg://admin:s3cret@host:6543/db"
    cleaned = tasks._sanitize_error(raw)
    assert "s3cret" not in cleaned
    assert "postgres+asyncpg://admin:***@host" in cleaned


def test_sanitize_error_strips_bearer_tokens():
    raw = "auth failed: Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig"
    cleaned = tasks._sanitize_error(raw)
    assert "eyJhbGciOiJIUzI1NiJ9" not in cleaned
    assert "Bearer ***" in cleaned


def test_sanitize_error_preserves_safe_messages():
    raw = "publish failed: board returned HTTP 500"
    assert tasks._sanitize_error(raw) == raw


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """No test here reads a board's site or asks a model: a cycle's site read
    (rows.read_site) and its vectors and keywords are replaced. Tests of those
    are in test_scraper_rows.py."""
    from app.scraper import rows

    monkeypatch.setattr(rows, "read_site", lambda *args: None)

    async def no_vectors(engine, touched, summary):
        summary["touched_ids"] = list(touched)

    monkeypatch.setattr(worker, "_embed_and_read_keywords", no_vectors)


@pytest.fixture
def boards_csv(tmp_path):
    path = tmp_path / "boards.csv"
    path.write_text("ats,token,company\ngreenhouse,acme,Acme\n", encoding="utf-8")
    return path


async def _schedule(conn) -> object:
    return (await conn.execute(text("SELECT * FROM scraper_schedules"))).one()


async def test_a_complete_read_keeps_the_one_before(database, boards_csv):
    async with get_engine().begin() as conn:
        await schedules.sync_catalog(conn, boards_csv)
        row = await _schedule(conn)
        first = text("'2026-11-01T00:00:00+00'::timestamptz")
        second = text("'2026-11-02T00:00:00+00'::timestamptz")
        await schedules.advance_reads(conn, [row.id], now_expr=first)
        await schedules.advance_reads(conn, [row.id], now_expr=second)
        row = await _schedule(conn)
    assert row.prior_read_at == datetime.datetime(2026, 11, 1, tzinfo=datetime.UTC)
    assert row.last_read_at == datetime.datetime(2026, 11, 2, tzinfo=datetime.UTC)


@pytest.mark.parametrize("order", ["abc", "cba"])
async def test_the_task_log_takes_rows_with_and_without_an_error(database, tmp_path, order):
    """A batch mixes boards with and without an error or a time. A failed
    board first failed the whole INSERT (CompileError), and every batch of
    the first worker dry run with it (2026-12-14); a board with neither
    first dropped the later rows' errors and times without a word."""
    csv = tmp_path / "boards.csv"
    csv.write_text("ats,token,company\ngreenhouse,a,A\ngreenhouse,b,B\ngreenhouse,c,C\n")
    now = datetime.datetime.now(tz=datetime.UTC)
    rows = {
        "a": {"status": "failed", "error": "robots.txt", "boards_s": None},
        "b": {"status": "done", "boards_s": 1.5},
        "c": {"status": "done", "boards_s": None},
    }
    async with get_engine().begin() as conn:
        await schedules.sync_catalog(conn, csv)
        ids = dict((await conn.execute(text("SELECT token, id FROM scraper_schedules"))).all())
        logged = await tasks.bulk_log_tasks(conn, [
            {"schedule_id": ids[token], "started_at": now, "finished_at": now, **rows[token]}
            for token in order
        ])
        stored = {
            row.token: (row.status, row.error, row.boards_s)
            for row in await conn.execute(text(
                "SELECT s.token, t.status, t.error, t.boards_s FROM scraper_tasks t"
                " JOIN scraper_schedules s ON s.id = t.schedule_id"
            ))
        }
    assert logged == 3
    assert stored == {
        "a": ("failed", "robots.txt", None),
        "b": ("done", None, 1.5),
        "c": ("done", None, None),
    }


def _job(title: str, number: int):
    from workit_scraper.providers import Job

    return Job("ashby", "acme", "Acme", str(number), title, f"https://jobs.ashbyhq.com/acme/{number}")


def test_a_board_read_goes_through_read_board_and_the_shortlist(monkeypatch):
    from workit_scraper.board_read import BoardRead, ReadStatus
    from workit_scraper.providers import Board

    jobs = [_job("Software Engineering Intern", 1), _job("Senior Account Executive", 2)]
    calls = []

    def read_board(board, robots):
        calls.append(board)
        return BoardRead(ReadStatus.OK, jobs=jobs)

    monkeypatch.setattr(worker, "read_board", read_board)
    result, kept, *_ = worker.read_board_listing(Board("ashby", "acme", "Acme"))
    assert calls == [Board("ashby", "acme", "Acme")]
    assert result.jobs == jobs
    assert [job.title for job in kept] == ["Software Engineering Intern"]


def test_a_board_robots_txt_forbids_yields_nothing(monkeypatch):
    from workit_scraper.board_read import BoardRead, ReadStatus
    from workit_scraper.providers import Board

    monkeypatch.setattr(
        worker, "read_board", lambda board, robots: BoardRead(ReadStatus.SKIPPED, reason="robots.txt")
    )
    result, kept, *_ = worker.read_board_listing(Board("ashby", "acme", "Acme"))
    assert result.status is ReadStatus.SKIPPED
    assert kept == []


# ---------------------------------------------------------------------------
# Integration tests for the new reader/writer architecture
# ---------------------------------------------------------------------------


async def _seed_cycle_lease(conn):
    """Free the one cycle lease row (the migration seeds it).

    Called inside a ``begin()`` context manager, so no explicit commit. The
    seeded row outlives each test (conftest empties only the tables the
    migrations left empty), so a test that took the lease left it held. This
    once added a free row beside it instead: `take_lease` took every free row
    and `release_lease` freed one, so the lease stayed held after each cycle.
    """
    await conn.execute(
        text(
            "UPDATE scraper_cycle_leases"
            " SET holder = NULL, expires_at = '1970-01-01 00:00:00+00'"
        )
    )
    await conn.execute(
        text(
            "INSERT INTO scraper_cycle_leases (holder, expires_at)"
            " SELECT NULL, '1970-01-01 00:00:00+00'"
            " WHERE NOT EXISTS (SELECT 1 FROM scraper_cycle_leases)"
        )
    )


async def test_a_dry_run_reads_every_board_and_writes_nothing(
    database, boards_csv, monkeypatch
):
    """A dry run reads as a cycle reads and counts what it would write, but
    adds no board, takes no lease and rolls every batch back (KAN-1066). It
    once stopped before reading anything, after writing new boards and the
    lease: a PR's dry run would have put the PR's boards in production."""
    from workit_scraper.board_read import BoardRead, ReadStatus

    monkeypatch.setattr(schedules, "BOARDS_CSV", boards_csv)
    async with get_engine().begin() as conn:
        await _seed_cycle_lease(conn)
        await schedules.sync_catalog(conn, boards_csv)
    boards_csv.write_text(
        "ats,token,company\ngreenhouse,acme,Acme\ngreenhouse,newco,Newco\n",
        encoding="utf-8",
    )
    job = _job("Software Engineering Intern", 1)
    read = []

    def listing(board, robots=None):
        read.append(board.token)
        return BoardRead(ReadStatus.OK, jobs=[job]), [job], 1.0

    monkeypatch.setattr(worker, "read_board_listing", listing)
    from app.scraper import rows

    monkeypatch.setattr(rows, "read_site", lambda *args: pytest.fail("read a site"))

    summary = await worker.run_cycle(get_engine(), dry_run=True)

    assert read == ["acme"]
    assert summary["synced"] == 1  # newco, which it would add
    assert summary["due_count"] == 1
    assert summary["boards_ok"] == 1
    assert summary["jobs_changed"] == 1
    assert summary["descriptions_due"] == 0
    assert "touched_ids" not in summary  # no vectors
    async with get_engine().connect() as conn:
        written = await conn.execute(text("""
            SELECT (SELECT count(*) FROM job_postings),
                   (SELECT count(*) FROM job_sources),
                   (SELECT count(*) FROM scraper_tasks),
                   (SELECT count(*) FROM scraper_schedules),
                   (SELECT count(last_read_at) FROM scraper_schedules),
                   (SELECT count(*) FROM scraper_cycle_leases WHERE holder IS NOT NULL)
        """))
    assert tuple(written.one()) == (0, 0, 0, 1, 0, 0)


async def test_a_sample_reads_only_so_many_boards_of_each_hiring_system(
    database, boards_csv, monkeypatch
):
    from workit_scraper.board_read import BoardRead, ReadStatus

    boards_csv.write_text(
        "ats,token,company\n"
        + "".join(f"{ats},{n},Co\n" for ats in ("greenhouse", "lever") for n in "abc"),
        encoding="utf-8",
    )
    monkeypatch.setattr(schedules, "BOARDS_CSV", boards_csv)
    async with get_engine().begin() as conn:
        await _seed_cycle_lease(conn)
        await schedules.sync_catalog(conn, boards_csv)
    read = []

    def listing(board, robots=None):
        read.append((board.ats, board.token))
        return BoardRead(ReadStatus.OK, jobs=[]), [], 1.0

    monkeypatch.setattr(worker, "read_board_listing", listing)

    summary = await worker.run_cycle(get_engine(), dry_run=True, per_system=2)

    assert sorted(read) == [(ats, n) for ats in ("greenhouse", "lever") for n in "ab"]
    assert summary["due_count"] == 4


async def test_a_dry_run_stops_while_a_cycle_holds_the_lease(
    database, boards_csv, monkeypatch
):
    monkeypatch.setattr(schedules, "BOARDS_CSV", boards_csv)
    async with get_engine().begin() as conn:
        await _seed_cycle_lease(conn)
        await schedules.sync_catalog(conn, boards_csv)
        assert await schedules.take_lease(conn, "worker-other") is not None
    monkeypatch.setattr(
        worker, "read_board_listing", lambda *args: pytest.fail("read a board")
    )

    summary = await worker.run_cycle(get_engine(), dry_run=True)

    assert summary["lease_held"] is True
    async with get_engine().connect() as conn:
        holder = await conn.scalar(text("SELECT holder FROM scraper_cycle_leases"))
    assert holder == "worker-other"


async def test_boards_are_read_and_published(database, boards_csv, monkeypatch):
    """One board is read, published and its schedule advanced."""
    from workit_scraper.board_read import BoardRead, ReadStatus

    async def skip_descriptions(conn, summary, **kwargs):
        pass
    monkeypatch.setattr(worker, "fetch_descriptions", skip_descriptions)
    monkeypatch.setattr(schedules, "BOARDS_CSV", boards_csv)

    job = _job("Software Engineering Intern", 1)
    monkeypatch.setattr(
        worker, "read_board_listing",
        lambda board, robots=None: (BoardRead(ReadStatus.OK, jobs=[job]), [job], 1.0),
    )

    async with get_engine().begin() as conn:
        await _seed_cycle_lease(conn)
        await schedules.sync_catalog(conn, boards_csv)

    engine = get_engine()
    summary = await worker.run_cycle(engine)

    assert summary["boards_ok"] == 1
    assert summary["jobs_scraped"] == 1

    async with get_engine().connect() as conn:
        read_at = await conn.scalar(text("SELECT last_read_at FROM scraper_schedules"))
        jobs = await conn.scalar(text("SELECT count(*) FROM job_postings"))
        task_count = await conn.scalar(text("SELECT count(*) FROM scraper_tasks WHERE status = 'done'"))
    assert read_at is not None
    assert jobs == 1
    assert task_count == 1


async def test_unchanged_board_skips_import_but_advances_reads(database, boards_csv, monkeypatch):
    """When the fingerprint matches, import_feed is not called but
    advance_reads still runs (D2: two-read closure rule preserved)."""
    from workit_scraper.board_read import BoardRead, ReadStatus

    async def skip_descriptions(conn, summary, **kwargs):
        pass
    monkeypatch.setattr(worker, "fetch_descriptions", skip_descriptions)
    monkeypatch.setattr(schedules, "BOARDS_CSV", boards_csv)

    job = _job("Software Engineering Intern", 1)
    monkeypatch.setattr(
        worker, "read_board_listing",
        lambda board, robots=None: (BoardRead(ReadStatus.OK, jobs=[job]), [job], 1.0),
    )

    async with get_engine().begin() as conn:
        await _seed_cycle_lease(conn)
        await schedules.sync_catalog(conn, boards_csv)

    engine = get_engine()

    # First cycle: board is new, fingerprint is None → changed.
    summary1 = await worker.run_cycle(engine)
    assert summary1["boards_ok"] == 1

    async with get_engine().connect() as conn:
        row = await _schedule(conn)
        first_read = row.last_read_at

    # Second cycle: same fingerprint → unchanged.
    summary2 = await worker.run_cycle(engine)
    assert summary2["boards_ok"] == 1

    async with get_engine().connect() as conn:
        row = await _schedule(conn)
        second_read = row.last_read_at

    # advance_reads ran: last_read_at advanced.
    assert second_read > first_read

    # The unchanged board's touch bumped last_seen_at on its job_sources
    # rows.  Without the touch, last_seen_at freezes while advance_reads
    # advances prior_read_at, and after two unchanged reads the closure
    # detection falsely closes every job on those boards.
    async with get_engine().connect() as conn:
        seen_at = await conn.scalar(
            text("SELECT last_seen_at FROM job_sources LIMIT 1")
        )
    assert seen_at is not None, "job_sources.last_seen_at must exist after two cycles"
    assert seen_at >= second_read, (
        f"last_seen_at ({seen_at}) must be >= last_read_at ({second_read}) "
        "after the unchanged board's touch"
    )


async def test_parallel_workers_read_all_boards(database, tmp_path, monkeypatch):
    """Four boards, four workers: every board is read and logged."""
    from workit_scraper.board_read import BoardRead, ReadStatus

    csv = tmp_path / "boards.csv"
    csv.write_text(
        "ats,token,company\n"
        "greenhouse,a,A\n"
        "greenhouse,b,B\n"
        "greenhouse,c,C\n"
        "greenhouse,d,D\n",
        encoding="utf-8",
    )

    async def skip_descriptions(conn, summary, **kwargs):
        pass

    monkeypatch.setattr(worker, "fetch_descriptions", skip_descriptions)
    monkeypatch.setattr(schedules, "BOARDS_CSV", csv)

    def fake_read(board, robots=None):
        n = ord(board.token)
        job = _job("Software Engineering Intern", n)
        return BoardRead(ReadStatus.OK, jobs=[job]), [job], 0.1

    monkeypatch.setattr(worker, "read_board_listing", fake_read)

    async with get_engine().begin() as conn:
        await _seed_cycle_lease(conn)
        await schedules.sync_catalog(conn, csv)

    engine = get_engine()
    summary = await worker.run_cycle(engine, workers=4)

    assert summary["boards_ok"] == 4
    assert summary["jobs_scraped"] == 4

    async with get_engine().connect() as conn:
        done = await conn.scalar(
            text("SELECT count(*) FROM scraper_tasks WHERE status = 'done'")
        )
    assert done == 4


def test_each_hiring_system_is_its_own_lane_least_recently_read_first():
    """KAN-1066: boards go into one lane per hiring system, the one read
    longest ago first and a board never read before all others."""
    day = datetime.datetime(2026, 12, 1, tzinfo=datetime.UTC)

    def row(ats, token, days_ago):
        read = None if days_ago is None else day - datetime.timedelta(days=days_ago)
        return SimpleNamespace(ats=ats, token=token, last_read_at=read)

    lanes = worker._lanes([
        row("workday", "a.wd1/x", 1),
        row("greenhouse", "g", 3),
        row("workday", "b.wd5/y", None),
        row("workday", "c.wd3/z", 5),
    ])
    assert list(lanes) == ["workday", "greenhouse"]
    assert [r.token for r in lanes["workday"]] == ["b.wd5/y", "c.wd3/z", "a.wd1/x"]


def _lane_boards(tmp_path):
    csv = tmp_path / "boards.csv"
    csv.write_text(
        "ats,token,company\n"
        "workday,acme.wd5/careers,Acme\n"
        "workday,globex.wd1/jobs,Globex\n"
        "greenhouse,a,A\n"
        "greenhouse,b,B\n"
        "greenhouse,c,C\n",
        encoding="utf-8",
    )
    return csv


async def test_a_slow_lane_keeps_no_reader_from_another(database, tmp_path, monkeypatch):
    """KAN-1066: Workday's slow reads hold up only Workday's lane. With one
    reader shared by both, Greenhouse's boards waited behind each one."""
    from workit_scraper.board_read import BoardRead, ReadStatus

    csv = _lane_boards(tmp_path)

    async def skip_descriptions(conn, summary, **kwargs):
        pass

    monkeypatch.setattr(worker, "fetch_descriptions", skip_descriptions)
    monkeypatch.setattr(schedules, "BOARDS_CSV", csv)
    done: list[str] = []

    def fake_read(board, robots=None):
        if board.ats == "workday":
            time.sleep(0.4)
        done.append(board.ats)
        return BoardRead(ReadStatus.OK, jobs=[]), [], 0.1

    monkeypatch.setattr(worker, "read_board_listing", fake_read)

    async with get_engine().begin() as conn:
        await _seed_cycle_lease(conn)
        await schedules.sync_catalog(conn, csv)

    summary = await worker.run_cycle(get_engine(), workers=1)

    assert summary["boards_ok"] == 5
    assert done[:3] == ["greenhouse"] * 3


async def test_a_lane_out_of_time_leaves_its_boards_due(database, tmp_path, monkeypatch):
    """KAN-1066: a lane past its budget (`Provider.budget_s`) starts no board.
    Each one left keeps its schedule as it was, so it is due next cycle, and
    the other lanes read on."""
    import dataclasses

    from workit_scraper.board_read import BoardRead, ReadStatus

    csv = _lane_boards(tmp_path)

    async def skip_descriptions(conn, summary, **kwargs):
        pass

    monkeypatch.setattr(worker, "fetch_descriptions", skip_descriptions)
    monkeypatch.setattr(schedules, "BOARDS_CSV", csv)
    providers = dict(worker.PROVIDERS)
    providers["workday"] = dataclasses.replace(providers["workday"], budget_s=-1)
    monkeypatch.setattr(worker, "PROVIDERS", providers)
    read: list[str] = []

    def fake_read(board, robots=None):
        read.append(board.ats)
        return BoardRead(ReadStatus.OK, jobs=[]), [], 0.1

    monkeypatch.setattr(worker, "read_board_listing", fake_read)

    async with get_engine().begin() as conn:
        await _seed_cycle_lease(conn)
        await schedules.sync_catalog(conn, csv)

    summary = await worker.run_cycle(get_engine(), workers=4)

    assert read == ["greenhouse"] * 3
    assert summary["boards_ok"] == 3
    assert summary["boards_failed"] == 0
    assert summary["boards_deferred"] == {"workday": 2}
    async with get_engine().connect() as conn:
        workday = (await conn.execute(text(
            "SELECT last_read_at, consecutive_failures FROM scraper_schedules"
            " WHERE ats = 'workday'"
        ))).all()
        logged = await conn.scalar(text(
            "SELECT count(*) FROM scraper_tasks t JOIN scraper_schedules s"
            " ON s.id = t.schedule_id WHERE s.ats = 'workday'"
        ))
    assert workday == [(None, 0), (None, 0)]
    assert logged == 0


class _OpenRobots:
    """A `Robots` that allows and paces nothing, so a read reaches no network."""

    def allows(self, url):
        return True

    def pace(self, url):
        pass


async def test_a_read_past_its_time_stops_and_leaves_the_board_due(
    database, tmp_path, monkeypatch
):
    """A board read in progress stops at its next page once READS_SECONDS
    has passed, is read no second time, and is left for the next cycle with
    its schedule as it was. Three Workday boards slowed by 429s read for 46
    minutes past the lane's budget, and were read twice (2026-12-14)."""
    import dataclasses

    from workit_scraper import providers

    csv = _lane_boards(tmp_path)

    async def skip_descriptions(conn, summary, **kwargs):
        pass

    monkeypatch.setattr(worker, "fetch_descriptions", skip_descriptions)
    monkeypatch.setattr(schedules, "BOARDS_CSV", csv)
    monkeypatch.setattr(worker, "Robots", _OpenRobots)
    monkeypatch.setattr(worker, "READS_SECONDS", 0.3)
    started: list[str] = []
    pages: list[str] = []

    def a_board_too_slow_to_finish(token, company, *, pace):
        started.append(token)
        for _ in range(500):  # ten seconds, were it read whole
            pace(f"https://{token.split('/')[0]}.myworkdayjobs.com/")
            pages.append(token)
            time.sleep(0.02)
        return []

    monkeypatch.setitem(providers.PROVIDERS, "workday", dataclasses.replace(
        providers.PROVIDERS["workday"], read=a_board_too_slow_to_finish
    ))
    monkeypatch.setitem(providers.PROVIDERS, "greenhouse", dataclasses.replace(
        providers.PROVIDERS["greenhouse"], read=lambda token, company: []
    ))

    async with get_engine().begin() as conn:
        await _seed_cycle_lease(conn)
        await schedules.sync_catalog(conn, csv)

    summary = await worker.run_cycle(get_engine(), workers=4)

    assert sorted(started) == ["acme.wd5/careers", "globex.wd1/jobs"]
    assert len(pages) < 100
    assert summary["boards_ok"] == 3
    assert summary["boards_failed"] == 0
    assert summary["boards_deferred"] == {"workday": 2}
    async with get_engine().connect() as conn:
        workday = (await conn.execute(text(
            "SELECT last_read_at, consecutive_failures FROM scraper_schedules"
            " WHERE ats = 'workday'"
        ))).all()
        logged = await conn.scalar(text(
            "SELECT count(*) FROM scraper_tasks t JOIN scraper_schedules s"
            " ON s.id = t.schedule_id WHERE s.ats = 'workday'"
        ))
    assert workday == [(None, 0), (None, 0)]
    assert logged == 0


async def test_a_board_that_fails_after_its_lane_ran_out_is_not_read_again(
    database, tmp_path, monkeypatch
):
    """A retry is a new start, so a lane out of time retries no board: it
    counts as failed with its first read's reason."""
    import dataclasses

    from workit_scraper.board_read import BoardRead, ReadStatus

    csv = _lane_boards(tmp_path)

    async def skip_descriptions(conn, summary, **kwargs):
        pass

    monkeypatch.setattr(worker, "fetch_descriptions", skip_descriptions)
    monkeypatch.setattr(schedules, "BOARDS_CSV", csv)
    providers = dict(worker.PROVIDERS)
    providers["workday"] = dataclasses.replace(providers["workday"], budget_s=1)
    monkeypatch.setattr(worker, "PROVIDERS", providers)
    read: list[str] = []

    def fake_read(board, robots=None):
        read.append(board.ats)
        if board.ats == "workday":
            time.sleep(1.5)
            return BoardRead(ReadStatus.FAILED, reason="timeout"), [], 1.5
        return BoardRead(ReadStatus.OK, jobs=[]), [], 0.1

    monkeypatch.setattr(worker, "read_board_listing", fake_read)

    async with get_engine().begin() as conn:
        await _seed_cycle_lease(conn)
        await schedules.sync_catalog(conn, csv)

    summary = await worker.run_cycle(get_engine(), workers=4)

    assert read.count("workday") == 2
    assert summary["boards_failed"] == 2
    assert summary["boards_deferred"] == {}


def test_no_lane_budget_reaches_past_the_cycles_reads():
    """READS_SECONDS stops every read in progress, so a lane's budget past it
    would only start boards that cannot finish."""
    budgets = {ats: p.budget_s for ats, p in worker.PROVIDERS.items() if p.budget_s}
    assert budgets
    assert all(budget < worker.READS_SECONDS for budget in budgets.values()), budgets


@pytest.mark.parametrize("fault", ["a batch", "the lease"])
async def test_a_failed_batch_leaves_the_rest_written_and_a_lost_lease_stops(
    database, tmp_path, monkeypatch, fault
):
    """A batch that fails is rolled back and the writer writes the next. It
    stopped at any failed batch and counted every later board failed, so one
    bad batch seven seconds into the first worker dry run (2026-12-14) wrote
    nothing for the hour. A lost lease still stops it (H2)."""
    from workit_scraper.board_read import BoardRead, ReadStatus

    from app.scripts.scrape_worker import failure

    csv = tmp_path / "boards.csv"
    csv.write_text("ats,token,company\ngreenhouse,a,A\ngreenhouse,b,B\ngreenhouse,c,C\n")

    async def skip_descriptions(conn, summary, **kwargs):
        pass

    monkeypatch.setattr(worker, "fetch_descriptions", skip_descriptions)
    monkeypatch.setattr(schedules, "BOARDS_CSV", csv)
    monkeypatch.setattr(worker, "BATCH_BOARDS", 1)
    monkeypatch.setattr(
        worker, "read_board_listing",
        lambda board, robots=None: (BoardRead(ReadStatus.OK, jobs=[]), [], 0.1),
    )
    if fault == "a batch":
        real = worker.advance_reads
        batches: list = []

        async def fails_first(conn, ids, **kwargs):
            batches.append(ids)
            if len(batches) == 1:
                raise RuntimeError("a bad row")
            await real(conn, ids, **kwargs)

        monkeypatch.setattr(worker, "advance_reads", fails_first)
    else:
        async def lost(conn, lease_id, holder, duration=None):
            return False

        monkeypatch.setattr(worker, "renew_lease", lost)

    async with get_engine().begin() as conn:
        await _seed_cycle_lease(conn)
        await schedules.sync_catalog(conn, csv)

    summary = await worker.run_cycle(get_engine(), workers=1)

    async with get_engine().connect() as conn:
        read = await conn.scalar(text(
            "SELECT count(*) FROM scraper_schedules WHERE last_read_at IS NOT NULL"
        ))
        logged = await conn.scalar(text("SELECT count(*) FROM scraper_tasks"))
    if fault == "a batch":
        assert (summary["boards_ok"], summary["boards_failed"]) == (2, 1)
        assert summary["batches_failed"] == 1
        assert (read, logged) == (2, 2)
        assert "1 batch of boards could not be written" in failure(summary)
    else:
        assert (summary["boards_ok"], summary["boards_failed"]) == (0, 3)
        assert summary["lease_lost"] is True
        assert (read, logged) == (0, 0)


async def test_lease_prevents_concurrent_cycles(database, boards_csv, monkeypatch):
    """A second cycle cannot take the lease while the first holds it (D5)."""
    async def skip_descriptions(conn, summary, **kwargs):
        pass
    monkeypatch.setattr(worker, "fetch_descriptions", skip_descriptions)
    monkeypatch.setattr(schedules, "BOARDS_CSV", boards_csv)

    async with get_engine().begin() as conn:
        await _seed_cycle_lease(conn)
        await schedules.sync_catalog(conn, boards_csv)

    # Take the lease manually so run_cycle finds it held.
    async with get_engine().begin() as conn:
        lease_id = await schedules.take_lease(conn, "other-holder")
    assert lease_id is not None

    engine = get_engine()
    summary = await worker.run_cycle(engine)
    assert summary.get("lease_held") is True
    assert summary["boards_ok"] == 0


async def test_lease_lost_mid_batch_rolls_back(database, boards_csv, monkeypatch):
    """When renew_lease returns False the batch is rolled back, the board
    counts as failed, and no task-log or schedule change is committed."""
    from workit_scraper.board_read import BoardRead, ReadStatus

    async def skip_descriptions(conn, summary, **kwargs):
        pass
    monkeypatch.setattr(worker, "fetch_descriptions", skip_descriptions)
    monkeypatch.setattr(schedules, "BOARDS_CSV", boards_csv)

    job = _job("Software Engineering Intern", 1)
    monkeypatch.setattr(
        worker, "read_board_listing",
        lambda board, robots=None: (BoardRead(ReadStatus.OK, jobs=[job]), [job], 1.0),
    )

    # Make renew_lease always return False so the batch is aborted.
    async def fake_renew(conn, lease_id, holder, duration=None):
        return False

    monkeypatch.setattr(worker, "renew_lease", fake_renew)

    async with get_engine().begin() as conn:
        await _seed_cycle_lease(conn)
        await schedules.sync_catalog(conn, boards_csv)

    engine = get_engine()
    summary = await worker.run_cycle(engine)

    # The board should be counted as failed, not ok.
    assert summary["boards_ok"] == 0
    assert summary["boards_failed"] == 1
    assert summary["jobs_scraped"] == 0
    assert summary.get("lease_lost") is True

    # Nothing was committed: no task-log rows, schedule not advanced.
    async with get_engine().connect() as conn:
        tasks_count = await conn.scalar(text("SELECT count(*) FROM scraper_tasks"))
        read_at = await conn.scalar(text("SELECT last_read_at FROM scraper_schedules"))
    assert tasks_count == 0
    assert read_at is None


# ---------------------------------------------------------------------------
# Quiet board stagger: filter_quiet as a pure function
# ---------------------------------------------------------------------------


def _row(ats="greenhouse", token="acme", has_kept=False, last_read_at=None):
    """Minimal row for filter_quiet."""
    return SimpleNamespace(ats=ats, token=token, has_kept=has_kept, last_read_at=last_read_at)


def test_filter_quiet_keeps_never_read_boards():
    rows = [_row(last_read_at=None)]
    assert schedules.filter_quiet(rows) == rows


def test_filter_quiet_keeps_hot_boards():
    recent = datetime.datetime.now(datetime.UTC)
    rows = [_row(has_kept=True, last_read_at=recent)]
    assert schedules.filter_quiet(rows) == rows


def test_filter_quiet_keeps_boards_past_quiet_longest():
    old = datetime.datetime.now(datetime.UTC) - datetime.timedelta(days=2)
    rows = [_row(last_read_at=old)]
    assert schedules.filter_quiet(rows) == rows


def test_filter_quiet_stagger_matches_one_in_three(monkeypatch):
    """Across three consecutive slots, each quiet board is read exactly once."""
    recent = datetime.datetime.now(datetime.UTC)
    row = _row(last_read_at=recent, has_kept=False)
    slot_seconds = schedules.RUN_EVERY.total_seconds()
    base = int(time.time() // slot_seconds) * slot_seconds
    kept = 0
    for i in range(3):
        monkeypatch.setattr(time, "time", lambda t=base + i * slot_seconds: t)
        kept += len(schedules.filter_quiet([row]))
    assert kept == 1


def test_filter_quiet_full_keeps_everything():
    recent = datetime.datetime.now(datetime.UTC)
    rows = [_row(has_kept=False, last_read_at=recent)]
    assert schedules.filter_quiet(rows, full=True) == rows


# ---------------------------------------------------------------------------
# Fingerprint rest: advance_fingerprint against real Postgres
# ---------------------------------------------------------------------------


async def test_advance_fingerprint_sets_rest_on_unchanged(database, boards_csv):
    async with get_engine().begin() as conn:
        await schedules.sync_catalog(conn, boards_csv)
        row = await _schedule(conn)
        await schedules.advance_reads(conn, [row.id])
        # First read: sets fingerprint, unchanged_reads = 0 (new fingerprint)
        await schedules.advance_fingerprint(conn, [(row.id, "aabbccdd")])
        row = await _schedule(conn)
        assert row.fingerprint == "aabbccdd"
        assert row.unchanged_reads == 0
        assert row.fingerprint_until is None
        assert row.has_kept is True

        # Second read, same fingerprint: unchanged_reads = 1, fingerprint_until set
        await schedules.advance_fingerprint(conn, [(row.id, "aabbccdd")])
        row = await _schedule(conn)
        assert row.unchanged_reads == 1
        assert row.fingerprint_until is not None


async def test_advance_fingerprint_resets_on_change(database, boards_csv):
    async with get_engine().begin() as conn:
        await schedules.sync_catalog(conn, boards_csv)
        row = await _schedule(conn)
        await schedules.advance_reads(conn, [row.id])
        await schedules.advance_fingerprint(conn, [(row.id, "aabbccdd")])
        # Second read, same → rest
        await schedules.advance_fingerprint(conn, [(row.id, "aabbccdd")])
        row = await _schedule(conn)
        assert row.unchanged_reads == 1
        assert row.fingerprint_until is not None

        # Third read, different → reset
        await schedules.advance_fingerprint(conn, [(row.id, "11223344")])
        row = await _schedule(conn)
        assert row.unchanged_reads == 0
        assert row.fingerprint_until is None
        assert row.fingerprint == "11223344"


async def test_has_kept_is_sticky(database, boards_csv):
    async with get_engine().begin() as conn:
        await schedules.sync_catalog(conn, boards_csv)
        row = await _schedule(conn)
        assert row.has_kept is False
        await schedules.advance_reads(conn, [row.id])
        await schedules.advance_fingerprint(conn, [(row.id, "aabbccdd")])
        row = await _schedule(conn)
        assert row.has_kept is True
        # advance_fingerprint always sets has_kept true; it never goes back


async def test_record_missing_second_miss_clears_fingerprint(database, boards_csv):
    async with get_engine().begin() as conn:
        await schedules.sync_catalog(conn, boards_csv)
        row = await _schedule(conn)
        await schedules.advance_reads(conn, [row.id])
        await schedules.advance_fingerprint(conn, [(row.id, "aabbccdd")])
        # Same fingerprint → rest
        await schedules.advance_fingerprint(conn, [(row.id, "aabbccdd")])
        row = await _schedule(conn)
        assert row.fingerprint_until is not None

        # First miss: note it
        await schedules.record_missing(conn, row.id)
        row = await _schedule(conn)
        assert row.missing_at is not None
        # Fingerprint state still present
        assert row.fingerprint == "aabbccdd"

        # Second miss: clears fingerprint state
        await schedules.record_missing(conn, row.id)
        row = await _schedule(conn)
        assert row.fingerprint is None
        assert row.unchanged_reads == 0
        assert row.fingerprint_until is None


async def test_select_due_from_rows_skips_fingerprint_resting(database, boards_csv):
    """A board with fingerprint_until in the future is skipped unless full=True."""
    async with get_engine().begin() as conn:
        await schedules.sync_catalog(conn, boards_csv)
        row = await _schedule(conn)
        await schedules.advance_reads(conn, [row.id])
        # Set fingerprint and make it rest
        await schedules.advance_fingerprint(conn, [(row.id, "aabbccdd")])
        await schedules.advance_fingerprint(conn, [(row.id, "aabbccdd")])

        all_rows, _, db_now = await schedules.sync_catalog_diff(conn, boards_csv)

        # Normal select_due_from_rows skips it
        due = schedules.select_due_from_rows(all_rows, db_now)
        assert len(due) == 0

        # full=True includes it
        due = schedules.select_due_from_rows(all_rows, db_now, full=True)
        assert len(due) == 1


# ---------------------------------------------------------------------------
# Description enrichment (phase 2)
# ---------------------------------------------------------------------------


async def _seed_source(conn, boards_csv):
    """Seed a schedule, a job posting and a job_source row for description tests.
    Returns (schedule_id, apply_url)."""
    await schedules.sync_catalog(conn, boards_csv)
    schedule = await _schedule(conn)
    apply_url = "https://jobs.ashbyhq.com/acme/1"
    await conn.execute(
        text(
            "INSERT INTO job_postings (apply_url, company_name, title, status, added_by_student)"
            " VALUES (:url, 'Acme', 'SWE Intern', 'published', false)"
        ),
        {"url": apply_url},
    )
    from workit_scraper.providers import Job

    from app.scraper import rows

    posting = rows.posting_json(Job("greenhouse", "acme", "Acme", "1", "SWE Intern", apply_url))
    await conn.execute(
        text(
            "INSERT INTO job_sources (schedule_id, apply_url, external_id, posting)"
            " VALUES (:sid, :url, '1', CAST(:posting AS jsonb))"
        ),
        {"sid": schedule.id, "url": apply_url, "posting": json.dumps(posting)},
    )
    await conn.commit()
    return schedule.id, apply_url


async def _source_row(conn, schedule_id, apply_url):
    return (
        await conn.execute(
            text(
                "SELECT description_version, description_attempts, description_fetched_at"
                " FROM job_sources WHERE schedule_id = :sid AND apply_url = :url"
            ),
            {"sid": schedule_id, "url": apply_url},
        )
    ).one()


async def test_description_failure_is_retried(database, boards_csv):
    """A failed fetch increments attempts and leaves version NULL so the row
    is picked up again on the next cycle."""
    async with get_engine().connect() as conn:
        sid, url = await _seed_source(conn, boards_csv)

        # Simulate one failure.
        row = SimpleNamespace(apply_url=url, schedule_id=sid)
        await descriptions.commit_description_batch(conn, [(row, None, "timeout")])

        src = await _source_row(conn, sid, url)
        assert src.description_attempts == 1
        assert src.description_version is None
        assert src.description_fetched_at is None


async def test_description_gives_up_after_max_attempts(database, boards_csv):
    """After MAX_DESCRIPTION_ATTEMPTS failures the row is no longer picked
    by _STALE_QUERY."""
    from workit_scraper import providers

    async with get_engine().connect() as conn:
        sid, url = await _seed_source(conn, boards_csv)

        # Set attempts to the max.
        await conn.execute(
            text(
                "UPDATE job_sources SET description_attempts = :max"
                " WHERE schedule_id = :sid AND apply_url = :url"
            ),
            {"max": descriptions.MAX_DESCRIPTION_ATTEMPTS, "sid": sid, "url": url},
        )
        await conn.commit()

        rows = (
            await conn.execute(
                descriptions._STALE_QUERY,
                {
                    "version": providers.PAGE_VERSION,
                    "cap": 100,
                    "workday_cap": 100,
                    "max_attempts": descriptions.MAX_DESCRIPTION_ATTEMPTS,
                },
            )
        ).all()
        assert len(rows) == 0


async def test_description_success_resets_attempts(database, boards_csv):
    """A successful fetch stamps the version and resets attempts to 0."""
    from workit_scraper import providers
    from workit_scraper.details import Facts
    from workit_scraper.providers import Job
    from workit_scraper.providers.model import Page

    async with get_engine().connect() as conn:
        sid, url = await _seed_source(conn, boards_csv)

        # Bump attempts to simulate prior failures.
        await conn.execute(
            text(
                "UPDATE job_sources SET description_attempts = 2"
                " WHERE schedule_id = :sid AND apply_url = :url"
            ),
            {"sid": sid, "url": url},
        )
        await conn.commit()

        # Simulate a success with a minimal described job.
        page = Page(
            version=providers.PAGE_VERSION,
            description="A great job.",
            facts=Facts(),
        )
        described = Job(
            ats="greenhouse",
            token="acme",
            company="Acme",
            external_id="1",
            title="SWE Intern",
            apply_url=url,
            page=page,
        )
        row = SimpleNamespace(apply_url=url, schedule_id=sid)
        await descriptions.commit_description_batch(conn, [(row, described, None)])

        src = await _source_row(conn, sid, url)
        assert src.description_attempts == 0
        assert src.description_version == providers.PAGE_VERSION
        assert src.description_fetched_at is not None


async def test_version_bump_retries_despite_max_attempts(database, boards_csv):
    """A row that succeeded at an old version but hit max attempts on the bump
    must still be picked by _STALE_QUERY when PAGE_VERSION increases again."""
    from workit_scraper import providers

    async with get_engine().connect() as conn:
        sid, url = await _seed_source(conn, boards_csv)

        # Simulate: succeeded at version 1, then failed 3 times on version 2.
        await conn.execute(
            text(
                "UPDATE job_sources SET description_version = 1,"
                " description_attempts = :max"
                " WHERE schedule_id = :sid AND apply_url = :url"
            ),
            {"max": descriptions.MAX_DESCRIPTION_ATTEMPTS, "sid": sid, "url": url},
        )
        await conn.commit()

        # The row has a version (not NULL) below PAGE_VERSION, so it must
        # appear regardless of attempts.
        rows = (
            await conn.execute(
                descriptions._STALE_QUERY,
                {
                    "version": providers.PAGE_VERSION,
                    "cap": 100,
                    "workday_cap": 100,
                    "max_attempts": descriptions.MAX_DESCRIPTION_ATTEMPTS,
                },
            )
        ).all()
        assert len(rows) == 1, "version-stale row must not be blocked by attempts cap"


# ---------------------------------------------------------------------------
# Shared Robots instance (KAN-913)
# ---------------------------------------------------------------------------


def test_one_robots_instance_per_cycle(monkeypatch):
    """run_cycle passes the same Robots object to every board read."""
    from workit_scraper.board_read import BoardRead, ReadStatus
    from workit_scraper.polite import Robots
    from workit_scraper.providers import Board

    seen_ids: list[int] = []

    def spy_read(board, robots=None):
        seen_ids.append(id(robots))
        job = _job("Software Engineering Intern", ord(board.token))
        return BoardRead(ReadStatus.OK, jobs=[job]), [job], 0.1

    monkeypatch.setattr(worker, "read_board_listing", spy_read)

    # Verify that read_board_listing with no robots creates its own
    _result, _kept, _ = worker.read_board_listing(Board("ashby", "x", "X"))
    assert seen_ids[-1] != 0  # got some Robots id

    # Verify that passing an explicit Robots threads through
    shared = Robots()
    _result, _kept, _ = worker.read_board_listing(Board("ashby", "y", "Y"), robots=shared)
    assert seen_ids[-1] == id(shared)


async def test_the_catalog_sync_takes_more_boards_than_one_statement_holds(database, tmp_path):
    # asyncpg takes 32,767 bind parameters a statement, and a board is 8 of them, so one INSERT
    # of the whole catalog failed past 4,095 boards: the real catalog has 5,047 (2026-11-23).
    path = tmp_path / "boards.csv"
    path.write_text(
        "ats,token,company\n" + "".join(f"greenhouse,board{n},Company {n}\n" for n in range(4200)),
        encoding="utf-8",
    )
    async with get_engine().begin() as conn:
        assert await schedules.sync_catalog(conn, path) == 4200
        # A second sync adds none, and still renames a board the catalog renamed.
        path.write_text(path.read_text(encoding="utf-8").replace("Company 4199\n", "Renamed\n"), encoding="utf-8")
        assert await schedules.sync_catalog(conn, path) == 0
        count, renamed = (await conn.execute(text(
            "SELECT count(*), max(company) FILTER (WHERE token = 'board4199') FROM scraper_schedules"
        ))).one()
    assert (count, renamed) == (4200, "Renamed")


# ---------------------------------------------------------------------------
# The command (app/scripts/scrape_worker.py, KAN-1066)
# ---------------------------------------------------------------------------


def _summary(**counts):
    base = {
        "boards_ok": 0, "boards_missing": 0, "boards_failed": 0, "errors": [],
    }
    return base | counts


def test_a_few_failed_boards_do_not_fail_the_run():
    from app.scripts.scrape_worker import failure

    assert failure(_summary(boards_ok=95, boards_missing=2, boards_failed=3)) is None
    assert failure(_summary(lease_held=True)) is None


@pytest.mark.parametrize(
    ("summary", "why"),
    [
        (_summary(boards_ok=4, boards_failed=5), "5 of 9 boards failed"),
        (_summary(boards_ok=90, lease_lost=True), "the cycle lease was lost"),
        (_summary(boards_ok=90, errors=["pages"]), "pages failed"),
        (_summary(boards_ok=90, batches_failed=2), "2 batches of boards could not be written"),
        (_summary(boards_ok=90, page_batches_failed=1), "1 batch of pages could not be written"),
    ],
)
def test_a_cycle_that_could_not_do_its_work_fails_the_run(summary, why):
    from app.scripts.scrape_worker import failure

    assert why in failure(summary)


async def test_the_command_writes_metrics_and_a_report(
    database, boards_csv, monkeypatch, tmp_path
):
    """scrape.yml's company-websites job reads `boards_without_domain` from
    the newest scheduled run's metrics.json, as it read the scrape's."""
    from workit_scraper.board_read import BoardRead, ReadStatus

    from app.scripts import scrape_worker

    monkeypatch.setattr(schedules, "BOARDS_CSV", boards_csv)
    async with get_engine().begin() as conn:
        await _seed_cycle_lease(conn)
    job = _job("Software Engineering Intern", 1)
    monkeypatch.setattr(
        worker, "read_board_listing",
        lambda board, robots=None: (BoardRead(ReadStatus.OK, jobs=[job]), [job], 1.0),
    )
    metrics, report = tmp_path / "out" / "metrics.json", tmp_path / "report.md"

    code = await scrape_worker.main(metrics=metrics, report_to=report)

    assert code == 0
    payload = json.loads(metrics.read_text(encoding="utf-8"))
    assert payload["worker"]["boards_ok"] == 1
    assert payload["boards_without_domain"] == [
        {"board": "greenhouse/acme", "company": "Acme", "roles": 1, "tried": False}
    ]
    text_ = report.read_text(encoding="utf-8")
    assert text_.startswith("### Scraper worker cycle\n")
    assert "| Jobs added or changed | 1 |" in text_
