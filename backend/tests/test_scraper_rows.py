"""The worker writes each job's row with the scheduled scrape's own code
(app/scraper/rows.py, KAN-1066). Against real Postgres (backend/CLAUDE.md,
"Tests against real Postgres"). No test here reads a real board or site, or
asks a model."""

import datetime
from dataclasses import replace
from types import SimpleNamespace

import pytest
from sqlalchemy import text
from workit_scraper import logos, providers
from workit_scraper.board_read import BoardRead, ReadStatus
from workit_scraper.details import Facts, Pay
from workit_scraper.providers import Job, Page
from workit_scraper.store import RunStats, Store, save

from app.db import get_engine
from app.scraper import descriptions, rows, schedules, worker
from app.scraper.closures import touch_unchanged_sources
from app.scripts import backfill_worker_store as backfill
from app.scripts import import_jobs
from tests.test_closures import URL_A, URL_B, _seed_schedule
from tests.test_closures import _seed_source as _seed_listed
from tests.test_scrape_worker import _seed_cycle_lease

pytestmark = pytest.mark.anyio

KEY = "greenhouse/acme"
LOGO = "https://acme.example/logo.png"


def _listed(number: int, title: str = "Software Engineering Intern") -> Job:
    return Job(
        "greenhouse", "acme", "Acme", str(number), title,
        f"https://job-boards.greenhouse.io/acme/jobs/{number}", location="New York, NY",
    )


# ---------------------------------------------------------------------------
# The site read (no database)
# ---------------------------------------------------------------------------


def test_a_board_never_read_has_its_logo_and_website_read_once(monkeypatch):
    calls = []

    def fetch(boards, robots):
        calls.append((boards, robots))
        return {KEY: LOGO}, {KEY: "https://acme.example"}

    monkeypatch.setattr(logos, "fetch", fetch)
    robots = object()

    site = rows.read_site("greenhouse", "acme", "Acme", None, robots)

    assert calls == [([("greenhouse", "acme", "Acme")], robots)]
    assert site == {
        "logo": LOGO, "website": "https://acme.example", "logo_version": logos.VERSION
    }
    # Read once: the next cycle finds it and reads nothing.
    assert rows.read_site("greenhouse", "acme", "Acme", site, robots) is None
    assert len(calls) == 1


def test_a_board_whose_page_could_not_be_read_is_tried_again(monkeypatch):
    monkeypatch.setattr(logos, "fetch", lambda boards, robots: ({}, {}))
    site = rows.read_site("greenhouse", "acme", "Acme", None, object())
    assert site == {"logo_version": logos.VERSION}
    assert logos.needs_read(KEY, *rows.site_maps({KEY: site})[:2])


def test_a_newer_logo_reader_reads_a_board_with_no_logo_again(monkeypatch):
    monkeypatch.setattr(logos, "fetch", lambda boards, robots: ({KEY: LOGO}, {}))
    old = {"logo": None, "logo_version": logos.VERSION - 1}
    assert rows.read_site("greenhouse", "acme", "Acme", old, object())["logo"] == LOGO


def test_the_feed_row_is_the_scrapes_own():
    """An intern is a student's internship whatever its page states, and its
    logo and domain come from the board's site."""
    page = Page(providers.PAGE_VERSION, "About the role.", Facts(job_type="full_time"))
    [listing] = rows.listings(
        [replace(_listed(1), page=page)],
        {KEY: {"logo": LOGO, "website": "https://www.acme.com"}},
    )
    assert listing.experience_level == "student"
    assert listing.job_type == "internship"
    assert listing.logo_url == LOGO
    assert listing.company_domain == "acme.com"
    assert listing.description == "About the role."


def test_only_postings_the_shortlist_may_keep_are_kept():
    assert rows.may_keep(_listed(1))
    assert not rows.may_keep(_listed(2, "Senior Account Executive"))


# ---------------------------------------------------------------------------
# Cycles against the database
# ---------------------------------------------------------------------------


@pytest.fixture
def board(tmp_path, monkeypatch):
    """One Greenhouse board, whose list the test sets in `board.jobs`; no page
    or site is read and no model asked. The cycle's vector and keyword passes
    run, with the import's two functions replaced: what each was asked for is
    in `board.embedded` and `board.keywords`."""
    path = tmp_path / "boards.csv"
    path.write_text("ats,token,company\ngreenhouse,acme,Acme\n", encoding="utf-8")
    monkeypatch.setattr(schedules, "BOARDS_CSV", path)
    state = SimpleNamespace(jobs=[], embedded=[], keywords=[], csv=path)

    def read(board, robots=None):
        kept = [job for job in state.jobs if rows.may_keep(job)]
        return BoardRead(ReadStatus.OK, jobs=list(state.jobs)), kept, 0.1

    async def no_pages(conn, summary, **kwargs):
        pass

    async def embed(conn, *, limit=None, ids=None):
        state.embedded.append(list(ids))
        return len(ids)

    async def read_keywords(conn, llm, *, limit, ids=None):
        state.keywords.append((limit, list(ids)))
        return 0

    monkeypatch.setattr(worker, "read_board_listing", read)
    monkeypatch.setattr(worker, "fetch_descriptions", no_pages)
    monkeypatch.setattr(logos, "fetch", lambda boards, robots: ({KEY: LOGO}, {}))
    monkeypatch.setattr(import_jobs, "_embed_jobs", embed)
    monkeypatch.setattr(import_jobs, "_extract_keywords", read_keywords)
    monkeypatch.setattr("app.services.models.get_small_llm", lambda: None)
    return state


async def _cycle(board) -> dict:
    async with get_engine().begin() as conn:
        await _seed_cycle_lease(conn)
        await schedules.sync_catalog(conn, board.csv)
    return await worker.run_cycle(get_engine())


async def _job(url: str):
    async with get_engine().connect() as conn:
        return (
            await conn.execute(
                text("SELECT * FROM job_postings WHERE apply_url = :url"), {"url": url}
            )
        ).one()


async def test_a_pageless_list_keeps_the_page_read_before(database, board):
    """Greenhouse's list sends no description: a later read of the board keeps
    the description and pay phase 2 read, as the scrape's store keeps them.
    Rebuilt from the list alone, they were lost on every change to the board."""
    first = _listed(1)
    board.jobs = [first]
    summary = await _cycle(board)
    assert summary["boards_ok"] == 1
    job = await _job(first.apply_url)
    assert job.description is None
    assert job.company_logo_url == LOGO
    assert (job.experience_level, job.job_type) == ("student", "internship")

    # Phase 2 reads its page.
    async with get_engine().connect() as conn:
        sid = await conn.scalar(text("SELECT id FROM scraper_schedules"))
        page = Page(
            providers.PAGE_VERSION, "The page's description.",
            Facts(pay=Pay("USD", 40.0, 50.0, "hour")),
        )
        await descriptions.commit_description_batch(
            conn,
            [(SimpleNamespace(apply_url=first.apply_url, schedule_id=sid),
              replace(first, page=page), None)],
        )

    # The board changes (a second posting), and its list still has no page.
    board.jobs = [first, _listed(2, "New Grad Software Engineer")]
    await _cycle(board)

    job = await _job(first.apply_url)
    assert job.description == "The page's description."
    assert (job.salary_min, job.salary_max, job.salary_period) == (40, 50, "hour")
    assert job.company_logo_url == LOGO
    second = await _job(_listed(2).apply_url)
    assert (second.experience_level, second.status) == ("new_grad", "published")
    # Each cycle's new and changed jobs got their vectors and keywords asked for.
    assert set(await _urls(board.embedded[-1])) == {_listed(2).apply_url}


async def _urls(ids) -> list[str]:
    async with get_engine().connect() as conn:
        return list(
            await conn.scalars(
                text("SELECT apply_url FROM job_postings WHERE id = ANY(:ids)"),
                {"ids": list(ids)},
            )
        )


async def test_a_job_the_scrape_wrote_waits_for_its_page(database, board):
    """A job the scheduled scrape wrote from its store, with a description,
    is not overwritten by a list with no page while its posting has none
    stored: it waits for phase 2."""
    first = _listed(1)
    async with get_engine().begin() as conn:
        await rows.publish(
            conn,
            [replace(first, page=Page(providers.PAGE_VERSION, "From the store.", Facts()))],
            {},
        )
    board.jobs = [first]
    await _cycle(board)
    assert (await _job(first.apply_url)).description == "From the store."
    async with get_engine().connect() as conn:
        stored = await conn.scalar(text("SELECT posting FROM job_sources"))
    assert stored is not None and stored.get("page") is None


async def test_a_job_the_board_dropped_closes_while_the_board_stays_unchanged(
    database, board
):
    """Two reads without a job close it, even when the board then stays the
    same: the touch for an unchanged board no longer marks every job it ever
    listed as seen."""
    kept, dropped = _listed(1), _listed(2, "Data Science Intern")
    board.jobs = [kept, dropped]
    await _cycle(board)
    board.jobs = [kept]
    await _cycle(board)  # changed: the second read without it
    summary = await _cycle(board)  # unchanged: the touch
    assert summary["jobs_closed"] == 1
    assert (await _job(dropped.apply_url)).status == "closed"
    assert (await _job(kept.apply_url)).status == "published"


async def test_the_touch_skips_a_posting_the_last_read_did_not_list(database):
    async with get_engine().begin() as conn:
        sid = await _seed_schedule(conn)
        await _seed_listed(conn, sid, URL_A)
        await _seed_listed(conn, sid, URL_B, stale=True)
        await touch_unchanged_sources(conn, [sid])
        stale = await conn.scalar(
            text(
                "SELECT last_seen_at < now() - interval '1 hour' FROM job_sources"
                " WHERE apply_url = :url"
            ),
            {"url": URL_B},
        )
    assert stale is True


async def test_a_cycle_gives_its_jobs_vectors_and_keywords(database, board):
    """As the scheduled import does after its commit: the cycle's own new and
    changed jobs only, and at most KEYWORDS_PER_RUN model calls."""
    board.jobs = [_listed(1)]
    summary = await _cycle(board)
    assert await _urls(board.embedded[0]) == [_listed(1).apply_url]
    assert board.keywords == [(import_jobs.KEYWORDS_PER_RUN, board.embedded[0])]
    assert summary["jobs_embedded"] == 1

    await _cycle(board)  # unchanged: nothing new to embed
    assert len(board.embedded) == 1


# ---------------------------------------------------------------------------
# One job per requisition across batches, and the scrape's close reasons
# ---------------------------------------------------------------------------


def _copy(site: str, path: str, requisition: str | None = "R-1") -> Job:
    """A Workday posting on Acme's careers site `site`, its record read."""
    page = Page(providers.PAGE_VERSION, "Build things.", Facts(), requisition=requisition)
    return Job(
        "workday", f"acme.wd5/{site}", "Acme", f"/job/{path}", "Software Engineering Intern",
        f"https://acme.wd5.myworkdayjobs.com/{site}/job/{path}", page=page,
    )


def test_a_copy_that_does_not_lead_is_replaced_and_a_dropped_title_filtered_out():
    ext, uni = _copy("ext", "R-1-1"), _copy("uni", "R-1-3")
    roles = rows.pick([ext, uni], is_new=lambda job: False)
    assert [role.apply_url for role in roles] == [uni.apply_url]
    assert rows.unshown([ext, uni], roles, unkept=[URL_A]) == {
        ext.apply_url: "replaced",
        URL_A: "filtered_out",
    }


async def test_a_workday_job_on_two_careers_sites_is_one_job_across_batches(
    database, tmp_path, monkeypatch
):
    """KAN-1066: the scrape picks every board at once and shows one job per
    requisition, on its students' site. The worker writes boards in batches:
    each site in a batch of its own wrote two jobs for one. Now the second
    batch picks with the first site's stored copy, and that copy closes."""
    path = tmp_path / "boards.csv"
    path.write_text(
        "ats,token,company\nworkday,acme.wd5/ext,Acme\nworkday,acme.wd5/uni,Acme\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(schedules, "BOARDS_CSV", path)
    ext, uni = _copy("ext", "R-1-1"), _copy("uni", "R-1-3")

    def read(board, robots=None):
        job = ext if board.token.endswith("/ext") else uni
        return BoardRead(ReadStatus.OK, jobs=[job]), [job], 0.1

    async def no_pages(conn, summary, **kwargs):
        pass

    async def nothing(*args, **kwargs):
        pass

    monkeypatch.setattr(worker, "read_board_listing", read)
    monkeypatch.setattr(worker, "fetch_descriptions", no_pages)
    monkeypatch.setattr(worker, "_embed_and_read_keywords", nothing)
    monkeypatch.setattr(rows, "read_site", lambda *args: None)
    monkeypatch.setattr(worker, "BATCH_BOARDS", 1)
    async with get_engine().begin() as conn:
        await _seed_cycle_lease(conn)
        await schedules.sync_catalog(conn, path)

    # One reader: ext's batch is written before uni's is read.
    summary = await worker.run_cycle(get_engine(), workers=1)

    assert summary["boards_ok"] == 2
    assert (await _job(uni.apply_url)).status == "published"
    replaced = await _job(ext.apply_url)
    assert (replaced.status, replaced.closed_reason) == ("closed", "replaced")


async def test_a_job_retitled_out_of_the_shortlist_closes_as_filtered_out(
    database, board
):
    """A listed job whose new title the shortlist does not keep closes, as the
    scrape's import closes it. It stayed published: still listed, it was never
    gone from its board."""
    retitled, kept = _listed(1), _listed(2, "Data Science Intern")
    board.jobs = [retitled, kept]
    await _cycle(board)
    board.jobs = [replace(retitled, title="Senior Software Engineer"), kept]
    await _cycle(board)
    job = await _job(retitled.apply_url)
    assert (job.status, job.closed_reason) == ("closed", "filtered_out")
    assert (await _job(kept.apply_url)).status == "published"


# ---------------------------------------------------------------------------
# The scrape's store copied in at the switch (app/scripts/backfill_worker_store.py)
# ---------------------------------------------------------------------------


FIRST_SEEN = "2026-11-01T00:00:00+00:00"
PAGE = Page(
    providers.PAGE_VERSION, "From the store.", Facts(pay=Pay("USD", 40.0, 50.0, "hour"))
)


def _store(*jobs, **maps) -> Store:
    return Store(
        scraped_at="2026-12-13T00:00:00+00:00",
        stats=RunStats(),
        jobs=list(jobs),
        boards={},
        logos=maps.get("logos", {KEY: LOGO}),
        websites=maps.get("websites", {KEY: "acme.example"}),
        addresses=maps.get("addresses", {}),
    )


def test_it_copies_only_what_the_shortlist_may_keep_once_per_board_and_url():
    kept = replace(_listed(1), page=PAGE, first_seen_at=FIRST_SEEN)
    senior = _listed(2, "Senior Staff Engineer")
    store = _store(kept, senior, replace(kept, external_id="1b"), addresses={"lever/x": None})

    found = backfill.postings(store)

    assert [p["url"] for p in found] == [kept.apply_url]
    assert found[0]["version"] == providers.PAGE_VERSION
    assert found[0]["first"] == datetime.datetime(2026, 11, 1, tzinfo=datetime.UTC)
    assert backfill.sites(store) == {
        KEY: {"logo": LOGO, "website": "acme.example", "logo_version": 1},
        "lever/x": {"address": None, "logo_version": 1},
    }


async def test_after_the_backfill_a_job_the_scrape_wrote_is_written_with_its_page(
    database, board, monkeypatch
):
    """Without the backfill, the first cycle holds a job the scrape wrote
    until phase 2 reads its page again (`_with_pages_kept`), and reads every
    board's site again. With it, the cycle carries the store's page onto the
    fresh list: a new title lands at once, with the description and pay kept,
    and no site is read."""
    stored = replace(_listed(1), page=PAGE, first_seen_at=FIRST_SEEN)
    async with get_engine().begin() as conn:
        await _seed_cycle_lease(conn)
        await schedules.sync_catalog(conn, board.csv)
        await rows.publish(conn, [stored], {})  # the scrape's row

    async with get_engine().begin() as conn:
        counts = await backfill.backfill(conn, _store(stored))
    assert counts == {
        "postings_in_store": 1, "sources_filled": 0, "sources_added": 1,
        "with_page": 1, "sites": 1,
    }

    monkeypatch.setattr(logos, "fetch", lambda *args: pytest.fail("read a site"))
    board.jobs = [_listed(1, "Software Engineer Intern")]
    await _cycle(board)

    job = await _job(stored.apply_url)
    assert job.title == "Software Engineer Intern"
    assert job.description == "From the store."
    assert (job.salary_min, job.company_logo_url) == (40.0, LOGO)
    async with get_engine().connect() as conn:
        source = (await conn.execute(text("SELECT * FROM job_sources"))).one()
    assert source.description_version == providers.PAGE_VERSION
    assert source.posting["page"]["description"] == "From the store."
    assert source.first_seen_at == datetime.datetime(2026, 11, 1, tzinfo=datetime.UTC)


async def test_it_fills_an_empty_source_and_keeps_its_earlier_dates(database, board):
    stored = replace(_listed(1), page=PAGE, first_seen_at=FIRST_SEEN)
    board.jobs = [_listed(1)]
    await _cycle(board)  # a worker cycle before the switch: posting kept
    async with get_engine().begin() as conn:
        await conn.execute(text("UPDATE job_sources SET posting = NULL"))
        await conn.execute(text("UPDATE scraper_schedules SET site = NULL"))
        counts = await backfill.backfill(conn, _store(stored))
        source = (await conn.execute(text("SELECT * FROM job_sources"))).one()
    assert (counts["sources_filled"], counts["sources_added"]) == (1, 0)
    assert source.posting["page"]["description"] == "From the store."
    assert source.first_seen_at == datetime.datetime(2026, 11, 1, tzinfo=datetime.UTC)


async def test_it_refuses_once_the_worker_keeps_postings_of_its_own(database, board):
    """The store is the last scrape's; the worker's postings are newer."""
    board.jobs = [_listed(1)]
    await _cycle(board)
    stored = replace(_listed(1), page=PAGE)

    async with get_engine().connect() as conn:
        with pytest.raises(backfill.Refused, match="already keeps postings"):
            await backfill.backfill(conn, _store(stored))
        await conn.rollback()
        posting = await conn.scalar(text("SELECT posting FROM job_sources"))
    assert posting.get("page") is None


async def test_the_command_writes_nothing_in_a_dry_run(database, board, tmp_path, capsys):
    stored = replace(_listed(1), page=PAGE)
    async with get_engine().begin() as conn:
        await _seed_cycle_lease(conn)
        await schedules.sync_catalog(conn, board.csv)
    path = tmp_path / "jobs.json"
    save(_store(stored), path)

    assert await backfill.main(path, dry_run=True) == 0
    assert '"sources_added": 1' in capsys.readouterr().out
    async with get_engine().connect() as conn:
        written = await conn.scalar(text("SELECT count(*) FROM job_sources"))
    assert written == 0
    assert await backfill.main(tmp_path / "none.json") == 2
