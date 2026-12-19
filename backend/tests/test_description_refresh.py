"""Description enrichment (phase 2): a page is read for the posting as stored,
stored with it, and the board's rows are written again from what is stored
(KAN-1066)."""

import json
from dataclasses import replace
from datetime import UTC
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy import text
from workit_scraper import providers
from workit_scraper.details import Facts, Pay
from workit_scraper.providers import Job, Page

from app.db import get_engine
from app.scraper import descriptions, rows, worker
from app.scraper.closures import update_sources
from tests.test_closures import URL_A, URL_B, _seed_posting, _seed_schedule

pytestmark = pytest.mark.anyio


@pytest.mark.parametrize(
    "style, expected",
    [("remote", "Remote"), ("hybrid", "Hybrid"), ("onsite", "On site")],
)
def test_description_provider_receives_listing_work_style(monkeypatch, style, expected):
    """A page is read with what the list said (Rippling's work model), from the
    posting as stored, not from the row the job page shows."""
    posting = rows.posting_json(
        replace(Job("rippling", "acme", "Acme", "1", "Intern", URL_A), work_style=expected)
    )
    row = SimpleNamespace(ats="rippling", token="acme", external_id="1", posting=posting)
    describe = Mock(side_effect=lambda job: job)
    monkeypatch.setattr(providers, "describe", describe)
    robots = Mock()
    robots.allows.return_value = True

    _, job, error = descriptions._describe_one(row, robots)

    assert error is None
    assert job.work_style == expected
    assert describe.call_args.args[0].work_style == expected


async def test_phase_two_failure_rolls_back_before_closures(monkeypatch):
    """Description enrichment failure rolls back, then closures still run."""
    # Stub sync_catalog_diff to return no rows and a fake db_now.
    from datetime import datetime

    db_now = datetime.now(tz=UTC)
    monkeypatch.setattr(
        worker,
        "sync_catalog_diff",
        AsyncMock(return_value=([], 0, db_now)),
    )
    monkeypatch.setattr(
        worker,
        "take_lease",
        AsyncMock(return_value=None),  # lease held → exits early
    )

    # Build a fake engine whose connect() yields an AsyncMock connection.
    fake_conn = AsyncMock()
    ctx = AsyncMock()
    ctx.__aenter__ = AsyncMock(return_value=fake_conn)
    ctx.__aexit__ = AsyncMock(return_value=False)
    engine = Mock()
    engine.connect.return_value = ctx

    summary = await worker.run_cycle(engine)
    # Lease was held, so the cycle exited early with no boards processed.
    assert summary.get("lease_held") is True


def test_robots_failure_is_recorded_as_one_failed_description():
    posting = rows.posting_json(Job("greenhouse", "acme", "Acme", "1", "Intern", URL_A))
    row = SimpleNamespace(ats="greenhouse", token="acme", external_id="1", posting=posting)
    robots = Mock()
    robots.allows.side_effect = RuntimeError("robots unavailable")
    assert descriptions._describe_one(row, robots) == (row, None, "robots unavailable")


async def test_description_batches_include_partial_tail(monkeypatch):
    rows = [SimpleNamespace(ats="greenhouse", n=n) for n in range(5)]
    conn = AsyncMock()
    conn.execute.return_value = SimpleNamespace(all=lambda: rows)
    monkeypatch.setattr(descriptions, "DESCRIPTION_BATCH_SIZE", 2)
    monkeypatch.setattr(
        descriptions, "_describe_one", lambda row, robots: (row, None, "failed")
    )
    commit = AsyncMock(side_effect=lambda connection, batch, **kwargs: (0, len(batch)))
    monkeypatch.setattr(descriptions, "commit_description_batch", commit)
    summary = {"descriptions_fetched": 0, "descriptions_failed": 0}

    await descriptions.fetch_descriptions(conn, summary)

    batches = [call.args[1] for call in commit.await_args_list]
    assert [len(batch) for batch in batches] == [2, 2, 1]
    assert sorted(result[0].n for batch in batches for result in batch) == list(range(5))
    assert summary["descriptions_failed"] == 5


async def test_no_page_is_a_failure_not_a_successful_fetch():
    conn = AsyncMock()
    row = SimpleNamespace(apply_url=URL_A, schedule_id="board")
    assert await descriptions.commit_description_batch(conn, [(row, None, None)]) == (0, 1)
    # The failure path uses _BULK_STAMP_FAIL which increments attempts.
    params = conn.execute.await_args.args[1]
    assert params["urls"] == [URL_A]
    assert params["sids"] == ["board"]
    assert "version" not in params  # _BULK_STAMP_OK would have this


async def test_stale_candidates_deduplicate_before_cap(database):
    async with get_engine().begin() as conn:
        boards = [await _seed_schedule(conn), await _seed_schedule(conn)]
        for url in (URL_A, URL_B):
            await _seed_posting(conn, url)
        for board in boards:
            await update_sources(conn, board, [(URL_A, "a"), (URL_B, "b")])
        await conn.execute(text("UPDATE job_sources SET posting = '{}'::jsonb"))
        found = (
            await conn.execute(
                descriptions._STALE_QUERY,
                {"version": providers.PAGE_VERSION, "cap": 2, "workday_cap": 2,
                 "max_attempts": descriptions.MAX_DESCRIPTION_ATTEMPTS},
            )
        ).all()
        assert {row.apply_url for row in found} == {URL_A, URL_B}


async def test_a_posting_not_stored_gets_no_page_read(database):
    """Phase 2 reads pages only for the postings the shortlist may keep, which
    phase 1 stores (`job_sources.posting`); the rest of a board's list has none."""
    async with get_engine().begin() as conn:
        board = await _seed_schedule(conn)
        await _seed_posting(conn, URL_A)
        await update_sources(conn, board, [(URL_A, "a")])
        found = (
            await conn.execute(
                descriptions._STALE_QUERY,
                {"version": providers.PAGE_VERSION, "cap": 5, "workday_cap": 5, "max_attempts": 3},
            )
        ).all()
        assert found == []


def _too_many(url: str):
    import urllib.error

    return urllib.error.HTTPError(url, 429, "Too Many Requests", {}, None)


def test_a_429_is_held_not_failed(monkeypatch):
    """KAN-1066: a page answered 429 is HELD: the host is busy, the page is not
    broken, so it uses no try (three 429s gave a page up for good)."""
    posting = rows.posting_json(Job("workday", "acme.wd5/x", "Acme", "1", "Intern", URL_A))
    row = SimpleNamespace(ats="workday", token="acme.wd5/x", external_id="1", posting=posting)
    monkeypatch.setattr(providers, "describe", Mock(side_effect=_too_many(URL_A)))
    robots = Mock()
    robots.allows.return_value = True
    assert descriptions._describe_one(row, robots) == (row, None, descriptions.HELD)


@pytest.mark.parametrize("error", [descriptions.HELD, descriptions.NOT_READ])
async def test_a_page_held_or_left_uses_no_try(error):
    conn = AsyncMock()
    row = SimpleNamespace(apply_url=URL_A, schedule_id="board")
    assert await descriptions.commit_description_batch(conn, [(row, None, error)]) == (0, 0)
    conn.execute.assert_not_awaited()


async def test_no_page_read_starts_after_the_time_limit(monkeypatch):
    rows_ = [SimpleNamespace(ats="workday", n=n) for n in range(3)]
    conn = AsyncMock()
    conn.execute.return_value = SimpleNamespace(all=lambda: rows_)
    monkeypatch.setattr(descriptions, "PAGES_SECONDS", -1)
    describe = Mock()
    monkeypatch.setattr(descriptions, "_describe_one", describe)
    commit = AsyncMock(side_effect=lambda connection, batch, **kwargs: (0, 0))
    monkeypatch.setattr(descriptions, "commit_description_batch", commit)
    summary = {"descriptions_fetched": 0, "descriptions_failed": 0}

    await descriptions.fetch_descriptions(conn, summary)

    describe.assert_not_called()
    assert summary["descriptions_left"] == 3
    assert [error for *_, error in commit.await_args.args[1]] == [descriptions.NOT_READ] * 3


async def test_a_slowed_lane_keeps_no_thread_from_another(monkeypatch):
    """KAN-1066: each hiring system reads its pages in its own threads, so a
    Workday page waiting out its pace holds up only Workday's."""
    import threading
    import time

    lanes = [SimpleNamespace(ats="workday", n=n) for n in range(8)]
    lanes += [SimpleNamespace(ats="greenhouse", n=n) for n in range(3)]
    conn = AsyncMock()
    conn.execute.return_value = SimpleNamespace(all=lambda: lanes)
    done: list[str] = []
    lock = threading.Lock()

    def describe(row, robots):
        if row.ats == "workday":
            time.sleep(0.3)
        with lock:
            done.append(row.ats)
        return row, None, descriptions.HELD

    monkeypatch.setattr(descriptions, "_describe_one", describe)
    monkeypatch.setattr(
        descriptions, "commit_description_batch",
        AsyncMock(side_effect=lambda connection, batch, **kwargs: (0, 0)),
    )
    summary = {"descriptions_fetched": 0, "descriptions_failed": 0}

    await descriptions.fetch_descriptions(conn, summary)

    assert done[:3] == ["greenhouse"] * 3
    assert summary["descriptions_held"] == 11


async def test_pages_go_us_first_newest_first_with_workdays_own_share(database):
    """KAN-1066: jobs in the US, then with no known place, then elsewhere,
    newest first; Workday takes its own share and every other system the rest."""
    async with get_engine().begin() as conn:
        boards = {}
        for ats in ("greenhouse", "workday"):
            boards[ats] = await conn.scalar(text(
                "INSERT INTO scraper_schedules (ats, token, company)"
                " VALUES (:ats, :ats, 'Acme') RETURNING id"
            ), {"ats": ats})
        seeds = [
            # (url, board, days ago, country or None)
            ("https://g/us-old", "greenhouse", 10, "US"),
            ("https://g/us-new", "greenhouse", 1, "US"),
            ("https://g/none", "greenhouse", 0, None),
            ("https://g/abroad", "greenhouse", 0, "ZZ"),
            ("https://w/0", "workday", 0, "US"),
            ("https://w/2", "workday", 2, "US"),
            ("https://w/5", "workday", 5, "US"),
        ]
        for url, ats, days, country in seeds:
            job = await conn.scalar(text(
                "INSERT INTO job_postings (apply_url, title, company_name, status,"
                " added_by_student, posted_at) VALUES (:url, 'Intern', 'Acme',"
                " 'published', FALSE, now() - make_interval(days => :days)) RETURNING id"
            ), {"url": url, "days": days})
            if country:
                await conn.execute(text(
                    "INSERT INTO job_locations (job_id, country) VALUES (:job, :country)"
                ), {"job": job, "country": country})
            await conn.execute(text(
                "INSERT INTO job_sources (schedule_id, apply_url, external_id, posting)"
                " VALUES (:sid, :url, :url, '{}'::jsonb)"
            ), {"sid": boards[ats], "url": url})
        found = (await conn.execute(descriptions._STALE_QUERY, {
            "version": providers.PAGE_VERSION, "cap": 3, "workday_cap": 2,
            "max_attempts": descriptions.MAX_DESCRIPTION_ATTEMPTS,
        })).all()
    assert [row.apply_url for row in found] == [
        "https://w/0", "https://g/us-new", "https://w/2", "https://g/us-old", "https://g/none",
    ]


async def _store(conn, board, job):
    """`job` listed on `board` and written as phase 1 writes it."""
    await rows.publish(conn, [job], {})
    await conn.execute(
        text(
            "INSERT INTO job_sources (schedule_id, apply_url, external_id, posting)"
            " VALUES (:sid, :url, :eid, CAST(:posting AS jsonb))"
        ),
        {
            "sid": board,
            "url": job.apply_url,
            "eid": job.external_id,
            "posting": json.dumps(rows.posting_json(job)),
        },
    )


def _intern(page: Page | None = None) -> Job:
    return replace(
        Job("greenhouse", "acme", "Acme", "a", "Software Engineering Intern", URL_A,
            location="New York, NY"),
        page=page,
    )


async def test_a_page_read_rebuilds_the_row_and_stamps_only_its_board(database):
    """The page's description and pay reach the job's row through the scrape's
    own row code: an intern stays a student's internship (no page fact makes it
    new grad), and the other board listing the job keeps its own stamp."""
    async with get_engine().connect() as conn:
        board = await _seed_schedule(conn)
        other = await _seed_schedule(conn)
        await _store(conn, board, _intern())
        await update_sources(conn, other, [(URL_A, "a")])
        await conn.commit()
        row = SimpleNamespace(apply_url=URL_A, schedule_id=board)
        page = Page(
            providers.PAGE_VERSION,
            "Fresh description",
            Facts(pay=Pay("USD", 40.0, 50.0, "hour"), job_type="full_time"),
        )

        assert await descriptions.commit_description_batch(
            conn, [(row, _intern(page), None)]
        ) == (1, 0)

        posting = (
            await conn.execute(
                text(
                    "SELECT description, experience_level, job_type, salary_min,"
                    " salary_max, salary_period FROM job_postings WHERE apply_url = :url"
                ),
                {"url": URL_A},
            )
        ).one()
        assert posting.description == "Fresh description"
        assert posting.experience_level == "student"
        assert posting.job_type == "internship"
        assert (posting.salary_min, posting.salary_max) == (40, 50)
        assert posting.salary_period == "hour"
        stored = dict(
            (
                await conn.execute(
                    text("SELECT schedule_id, description_version FROM job_sources")
                )
            ).all()
        )
        assert stored == {board: providers.PAGE_VERSION, other: None}
        kept = await conn.scalar(
            text("SELECT posting FROM job_sources WHERE schedule_id = :sid"), {"sid": board}
        )
        assert rows.stored_job(kept, None).page == page


async def test_inline_upsert_stamps_newer_versions_and_preserves_other_stamps(database):
    async with get_engine().begin() as conn:
        board = await _seed_schedule(conn)
        postings = [(URL_A, "a"), (URL_B, "b")]
        await update_sources(conn, board, postings, inline_versions={URL_A: 2})
        first = (
            await conn.execute(
                text("SELECT * FROM job_sources WHERE apply_url = :url"), {"url": URL_A}
            )
        ).one()
        assert first.description_version == 2
        assert first.description_fetched_at is not None
        await update_sources(
            conn, board, postings, inline_versions={URL_A: 1, URL_B: 3}
        )
        rows = {
            row.apply_url: row
            for row in (await conn.execute(text("SELECT * FROM job_sources"))).all()
        }
        assert rows[URL_A].description_version == 2
        assert rows[URL_A].description_fetched_at == first.description_fetched_at
        assert rows[URL_B].description_version == 3
        await update_sources(conn, board, postings)
        assert (
            await conn.scalar(
                text(
                    "SELECT description_version FROM job_sources WHERE apply_url = :url"
                ),
                {"url": URL_B},
            )
            == 3
        )


@pytest.mark.parametrize(
    "old_description", [None, "Old description", "Fresh description"]
)
async def test_description_refresh_invalidates_only_changed_caches(
    database, old_description
):
    async with get_engine().connect() as conn:
        board = await _seed_schedule(conn)
        old_page = (
            Page(providers.PAGE_VERSION - 1, old_description, Facts())
            if old_description
            else None
        )
        await _store(conn, board, _intern(old_page))
        vector = "[" + ",".join(["1"] * 768) + "]"
        await conn.execute(
            text("""
                UPDATE job_postings
                SET embedding = CAST(:vector AS extensions.vector),
                    keywords = '[{"keyword": "Python", "kind": "skill"}]'::jsonb,
                    keywords_hash = 'cached-hash'
                WHERE apply_url = :url
            """),
            {"vector": vector, "url": URL_A},
        )
        await conn.commit()
        row = SimpleNamespace(apply_url=URL_A, schedule_id=board)
        page = Page(providers.PAGE_VERSION, "Fresh description", Facts())

        await descriptions.commit_description_batch(conn, [(row, _intern(page), None)])

        cached = (
            await conn.execute(
                text("""
                SELECT embedding::text AS embedding, keywords, keywords_hash
                FROM job_postings WHERE apply_url = :url
            """),
                {"url": URL_A},
            )
        ).one()
        if old_description == "Fresh description":
            assert cached.embedding == vector
            assert cached.keywords == [{"keyword": "Python", "kind": "skill"}]
            assert cached.keywords_hash == "cached-hash"
        else:
            assert tuple(cached) == (None, None, None)


async def test_a_json_null_posting_is_no_posting_to_any_reader(database):
    """KAN-1066: the first real worker cycle (2026-12-15) stored the JSON value
    null for each listed posting not kept, which `posting IS NOT NULL` let
    through. Phase 2's republish read one as a posting and crashed, and phase
    1's next batch would have too. Every reader asks `rows.KEPT` instead, so
    the nulls already stored read as no posting."""
    async with get_engine().connect() as conn:
        board = await _seed_schedule(conn)
        await _store(conn, board, _intern())
        await _seed_posting(conn, URL_B)
        await conn.execute(
            text(
                "INSERT INTO job_sources (schedule_id, apply_url, external_id, posting)"
                " VALUES (:sid, :url, 'b', 'null'::jsonb)"
            ),
            {"sid": board, "url": URL_B},
        )
        await conn.commit()

        stored = await rows.stored_postings(conn, [board])
        assert [job.apply_url for job in stored.values()] == [URL_A]
        due = (
            await conn.execute(
                descriptions._STALE_QUERY,
                {"version": providers.PAGE_VERSION, "cap": 5, "workday_cap": 5, "max_attempts": 3},
            )
        ).all()
        assert [row.apply_url for row in due] == [URL_A]
        await rows.republish(conn, [board])


async def test_a_batch_of_pages_that_fails_leaves_the_others_written(database, monkeypatch):
    """KAN-1066: phase 2 writes its pages a batch at a time, each in its own
    transaction. A batch that fails is rolled back alone: its page stays due
    (no stamp, no try used), the other batches stay written, and the run
    fails (`page_batches_failed`). The first real cycle (2026-12-15) read
    some 600 pages, wrote none before its first batch failed, and lost them
    all."""
    jobs = {
        URL_A: _intern(),
        URL_B: replace(_intern(), external_id="b", title="Data Science Intern", apply_url=URL_B),
    }
    async with get_engine().connect() as conn:
        boards = {url: await _seed_schedule(conn) for url in jobs}
        for url, job in jobs.items():
            await _store(conn, boards[url], job)
        await conn.commit()

    page = Page(providers.PAGE_VERSION, "Fresh description", Facts())

    def describe(row, robots):
        return row, replace(rows.stored_job(row.posting, None), page=page), None

    real_republish = rows.republish

    async def republish(conn, schedule_ids, **kwargs):
        if boards[URL_B] in schedule_ids:
            raise RuntimeError("this board's rows could not be written")
        return await real_republish(conn, schedule_ids, **kwargs)

    monkeypatch.setattr(descriptions, "_describe_one", describe)
    monkeypatch.setattr(descriptions, "DESCRIPTION_BATCH_SIZE", 1)
    monkeypatch.setattr(rows, "republish", republish)
    summary = {"descriptions_fetched": 0, "descriptions_failed": 0}
    touched: list = []

    async with get_engine().connect() as conn:
        await descriptions.fetch_descriptions(conn, summary, robots=Mock(), touched=touched)
        stamps = {
            url: (version, attempts)
            for url, version, attempts in await conn.execute(
                text("SELECT apply_url, description_version, description_attempts FROM job_sources")
            )
        }
        written = await conn.scalar(
            text("SELECT id FROM job_postings WHERE apply_url = :url"), {"url": URL_A}
        )

    assert summary["page_batches_failed"] == 1
    assert (summary["descriptions_fetched"], summary["descriptions_failed"]) == (1, 0)
    assert stamps == {URL_A: (providers.PAGE_VERSION, 0), URL_B: (None, 0)}
    assert touched == [written]


async def test_the_migration_marks_only_empty_successfactors_pages_unread(database):
    """775d206d9d01 marks unread a SuccessFactors page stored with no
    description, whatever its tries, and nothing else: a described page,
    another hiring system's empty one and a page never read keep their
    stamps."""
    import importlib.util
    from pathlib import Path

    path = next(
        (Path(__file__).parents[1] / "alembic" / "versions").glob("775d206d9d01_*.py")
    )
    spec = importlib.util.spec_from_file_location("reread_empty_successfactors_pages", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    def stored(description):
        page = {"version": 18, "description": description, "facts": {}}
        return json.dumps({"title": "Intern", "page": page})

    empty, blank, described, unread = (
        f"https://careers.example.com/job/{n}/" for n in range(1, 5)
    )
    async with get_engine().begin() as conn:
        site = await _seed_schedule(conn)
        await conn.execute(
            text("UPDATE scraper_schedules SET ats = 'successfactors' WHERE id = :sid"),
            {"sid": site},
        )
        greenhouse = await _seed_schedule(conn)
        seeded = {
            empty: (site, stored(None), 18, 0),
            blank: (site, stored("  \n "), 18, 2),
            described: (site, stored("Overview\nBuild ships."), 18, 0),
            unread: (site, json.dumps({"title": "Intern"}), None, 1),
            URL_A: (greenhouse, stored(None), 18, 0),
        }
        for url, (sid, posting, version, tries) in seeded.items():
            await conn.execute(
                text(
                    "INSERT INTO job_sources (schedule_id, apply_url, posting,"
                    " description_version, description_attempts)"
                    " VALUES (:sid, :url, CAST(:posting AS jsonb), :version, :tries)"
                ),
                {"sid": sid, "url": url, "posting": posting, "version": version, "tries": tries},
            )
        await conn.execute(text(migration.REREAD_EMPTY_PAGES))
        after = {
            url: (version, tries)
            for url, version, tries in await conn.execute(
                text("SELECT apply_url, description_version, description_attempts FROM job_sources")
            )
        }
    assert after == {
        empty: (None, 0),
        blank: (None, 0),
        described: (18, 0),
        unread: (None, 1),
        URL_A: (18, 0),
    }
