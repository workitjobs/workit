"""
The retention purge (KAN-482), against real Postgres: for each table, a row
just past its period is deleted and a row just inside it is kept.
"""

import datetime
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_engine
from app.services import retention
from app.services.retention import Rule, purge

pytestmark = pytest.mark.anyio

NOW = datetime.datetime(2026, 10, 31, 12, 0, tzinfo=datetime.UTC)
MINUTE = datetime.timedelta(minutes=1)


async def _account(session) -> uuid.UUID:
    account_id = uuid.uuid4()
    await session.execute(text("INSERT INTO auth.users (id) VALUES (:id)"), {"id": account_id})
    return account_id


async def _fill_report(session, note: str, created_at, account_id=None) -> None:
    await session.execute(
        text(
            "INSERT INTO fill_reports (account_id, job_system, posting_url, engine_version,"
            " fields, note, created_at)"
            " VALUES (:account_id, 'greenhouse', 'https://example.com/job', '0.3.1',"
            " '[]'::jsonb, :note, :created_at)"
        ),
        {"account_id": account_id, "note": note, "created_at": created_at},
    )


async def _notes(session) -> set[str]:
    return set((await session.scalars(text("SELECT note FROM fill_reports"))).all())


async def test_fix_reports_past_a_year_are_deleted_with_or_without_an_account(database):
    year = datetime.timedelta(days=365)
    async with database() as session:
        account_id = await _account(session)
        await _fill_report(session, "old", NOW - year - MINUTE, account_id)
        await _fill_report(session, "old, no account", NOW - year - MINUTE)
        await _fill_report(session, "recent", NOW - year + MINUTE, account_id)
        await _fill_report(session, "recent, no account", NOW - year + MINUTE)
        await session.commit()

    async with database() as session:
        counts = await purge(session, now=NOW)
        await session.commit()

    assert counts["fill_reports"] == 2
    async with database() as session:
        assert await _notes(session) == {"recent", "recent, no account"}


async def test_ai_usage_counters_past_30_days_are_deleted(database):
    today = NOW.date()
    async with database() as session:
        account_id = await _account(session)
        for days_ago in (31, 30):
            day = today - datetime.timedelta(days=days_ago)
            # One account row and one pool row (account_id NULL) per day.
            for owner in (account_id, None):
                await session.execute(
                    text(
                        "INSERT INTO ai_usage_counters (account_id, feature, day, count)"
                        " VALUES (:a, 'tailor', :day, 3)"
                    ),
                    {"a": owner, "day": day},
                )
        await session.commit()

    async with database() as session:
        counts = await purge(session, now=NOW)
        await session.commit()

    assert counts["ai_usage_counters"] == 2
    async with database() as session:
        days = (await session.scalars(text("SELECT DISTINCT day FROM ai_usage_counters"))).all()
    assert days == [datetime.date(2026, 10, 1)]


async def test_daily_counts_past_30_days_are_deleted(database):
    today = NOW.date()
    async with database() as session:
        account_id = await _account(session)
        for days_ago in (31, 30):
            await session.execute(
                text("INSERT INTO daily_counts (account_id, kind, day, count) VALUES (:a, 'fill_report', :day, 4)"),
                {"a": account_id, "day": today - datetime.timedelta(days=days_ago)},
            )
        await session.commit()

    async with database() as session:
        counts = await purge(session, now=NOW)
        await session.commit()

    assert counts["daily_counts"] == 1
    async with database() as session:
        days = (await session.scalars(text("SELECT day FROM daily_counts"))).all()
    assert days == [datetime.date(2026, 10, 1)]


async def test_uninstall_answers_past_a_year_are_deleted(database):
    year = datetime.timedelta(days=365)
    async with database() as session:
        for detail, at in (("old", NOW - year - MINUTE), ("recent", NOW - year + MINUTE)):
            await session.execute(
                text("INSERT INTO uninstall_answers (reason, detail, created_at) VALUES ('other', :d, :at)"),
                {"d": detail, "at": at},
            )
        await session.commit()

    async with database() as session:
        counts = await purge(session, now=NOW)
        await session.commit()

    assert counts["uninstall_answers"] == 1
    async with database() as session:
        assert (await session.scalars(text("SELECT detail FROM uninstall_answers"))).all() == ["recent"]


async def test_email_sends_past_a_year_are_deleted_and_suppressions_kept(database):
    year = datetime.timedelta(days=365)
    async with database() as session:
        for campaign, at in (("old", NOW - year - MINUTE), ("recent", NOW - year + MINUTE)):
            await session.execute(
                text("INSERT INTO email_sends (campaign, email, sent_at) VALUES (:c, 'sam@example.com', :at)"),
                {"c": campaign, "at": at},
            )
        # SES compliance: a suppression is never purged, however old.
        await session.execute(
            text("INSERT INTO email_suppressions (email, reason, created_at) VALUES ('gone@example.com', 'BOUNCE', :at)"),
            {"at": NOW - 5 * year},
        )
        await session.commit()

    async with database() as session:
        counts = await purge(session, now=NOW)
        await session.commit()

    assert counts["email_sends"] == 1
    assert "email_suppressions" not in counts
    async with database() as session:
        assert (await session.scalars(text("SELECT campaign FROM email_sends"))).all() == ["recent"]
        assert await session.scalar(text("SELECT count(*) FROM email_suppressions")) == 1


async def test_read_notifications_past_90_days_are_deleted_unread_ones_kept(database):
    period = datetime.timedelta(days=90)
    async with database() as session:
        applicant_id = await _account(session)
        await session.execute(
            text("INSERT INTO applicant_profiles (id, email, full_name) VALUES (:id, 'sam@example.com', 'Sam')"),
            {"id": applicant_id},
        )
        for title, created_at, read_at in (
            ("old read", NOW - period - MINUTE, NOW - period),
            ("old unread", NOW - period - MINUTE, None),
            ("recent read", NOW - period + MINUTE, NOW),
        ):
            await session.execute(
                text(
                    "INSERT INTO notifications (applicant_id, type, title, body, created_at, read_at)"
                    " VALUES (:a, 'job_alert', :title, 'digest', :created_at, :read_at)"
                ),
                {"a": applicant_id, "title": title, "created_at": created_at, "read_at": read_at},
            )
        await session.commit()

    async with database() as session:
        counts = await purge(session, now=NOW)
        await session.commit()

    assert counts["notifications"] == 1
    async with database() as session:
        titles = set((await session.scalars(text("SELECT title FROM notifications"))).all())
    assert titles == {"old unread", "recent read"}


async def test_fill_events_past_90_days_are_deleted(database):
    # KAN-476's table does not exist yet: a temporary one of the same name
    # stands in (it shadows a real one too, so this keeps working after).
    # The session is held to one connection, where the temporary table lives.
    period = datetime.timedelta(days=90)
    async with get_engine().connect() as connection, AsyncSession(bind=connection) as session:
        await session.execute(
            text("CREATE TEMPORARY TABLE fill_events (name text, created_at timestamptz)")
        )
        await session.execute(
            text("INSERT INTO fill_events VALUES ('old', :old), ('recent', :recent)"),
            {"old": NOW - period - MINUTE, "recent": NOW - period + MINUTE},
        )
        counts = await purge(session, now=NOW)
        await session.commit()
        names = (await session.scalars(text("SELECT name FROM fill_events"))).all()

    assert counts["fill_events"] == 1
    assert names == ["recent"]


async def test_model_usage_past_90_days_is_deleted_but_a_developers_is_kept(database, monkeypatch):
    """Fault: the purge deletes a developer's Model route counts (KAN-1048), by either way the list names them, or
    keeps a student's past 90 days."""
    today, old = NOW.date(), NOW.date() - datetime.timedelta(days=91)
    async with database() as session:
        accounts = {}
        for name in ("student", "by email", "by id"):
            accounts[name] = await _account(session)
            await session.execute(
                text("INSERT INTO applicant_profiles (id, email, full_name) VALUES (:id, :email, :name)"),
                {"id": accounts[name], "email": f"{name.replace(' ', '-')}@example.com", "name": name},
            )
            for day in (old, today):
                await session.execute(
                    text("INSERT INTO model_usage (applicant_id, day, input_tokens, output_tokens, calls, minute,"
                         " minute_calls) VALUES (:a, :day, 10, 5, 1, :at, 1)"),
                    {"a": accounts[name], "day": day, "at": NOW},
                )
        await session.commit()
    monkeypatch.setattr(get_settings(), "desktop_app_developers", f"BY-EMAIL@example.com, {accounts['by id']}")

    async with database() as session:
        counts = await purge(session, now=NOW)
        await session.commit()
        kept = (await session.execute(text("SELECT applicant_id, day FROM model_usage"))).all()

    assert counts["model_usage"] == 1
    assert set(kept) == {(account, day) for account in accounts.values() for day in (old, today)} - {
        (accounts["student"], old)}


async def test_resume_readings_past_90_days_are_deleted(database):
    period = datetime.timedelta(days=90)
    async with database() as session:
        applicant_id = await _account(session)
        await session.execute(
            text("INSERT INTO applicant_profiles (id, email, full_name) VALUES (:id, 'jr@example.com', 'Jordan')"),
            {"id": applicant_id},
        )
        for route, at in (("upload", NOW - period - MINUTE), ("preview", NOW - period + MINUTE)):
            await session.execute(
                text(
                    "INSERT INTO resume_readings (applicant_id, created_at, route, read_by, duration_ms,"
                    " entries, skills) VALUES (:a, :at, :route, 'model', 1000, 3, 2)"
                ),
                {"a": applicant_id, "at": at, "route": route},
            )
        await session.commit()

    async with database() as session:
        counts = await purge(session, now=NOW)
        await session.commit()

    assert counts["resume_readings"] == 1
    async with database() as session:
        assert (await session.scalars(text("SELECT route FROM resume_readings"))).all() == ["preview"]


async def test_the_ai_call_log_past_90_days_is_deleted(database):
    period = datetime.timedelta(days=90)
    async with database() as session:
        for model, hour in (("old", NOW - period - MINUTE), ("kept", NOW - period + MINUTE)):
            await session.execute(
                text(
                    "INSERT INTO ai_calls (hour, feature, provider, model, answered)"
                    " VALUES (:hour, 'parsing', 'api.groq.com', :model, 1)"
                ),
                {"hour": hour, "model": model},
            )
        await session.commit()

    async with database() as session:
        counts = await purge(session, now=NOW)
        await session.commit()

    assert counts["ai_calls"] == 1
    async with database() as session:
        assert (await session.scalars(text("SELECT model FROM ai_calls"))).all() == ["kept"]


async def test_rules_tokens_past_a_day_and_rules_fetches_past_90_days_are_deleted(database):
    async with database() as session:
        account_id = await _account(session)
        for table, days in (("rules_tokens", 1), ("rules_fetches", 90)):
            for name, at in (("old", NOW - datetime.timedelta(days=days) - MINUTE), ("recent", NOW - datetime.timedelta(days=days) + MINUTE)):
                extra = (", token_hash, expires_at", ", :token, :at") if table == "rules_tokens" else ("", "")
                await session.execute(
                    text(f"INSERT INTO {table} (account_id, job_system, created_at{extra[0]}) VALUES (:a, :name, :at{extra[1]})"),
                    {"a": account_id, "name": name, "at": at} | ({"token": f"hash-{name}"} if extra[0] else {}),
                )
        counts = await purge(session, now=NOW)
        await session.commit()
        for table in ("rules_tokens", "rules_fetches"):
            assert counts[table] == 1
            assert (await session.scalars(text(f"SELECT job_system FROM {table}"))).all() == ["recent"]


async def test_a_table_that_does_not_exist_is_skipped(database, monkeypatch):
    monkeypatch.setattr(
        retention,
        "RETENTION",
        (Rule("no_such_table", "created_at", 1), *retention.RETENTION),
    )
    year = datetime.timedelta(days=365)
    async with database() as session:
        await _fill_report(session, "old", NOW - year - MINUTE)
        await session.commit()

    async with database() as session:
        counts = await purge(session, now=NOW)
        await session.commit()

    assert counts["no_such_table"] is None
    assert counts["fill_reports"] == 1


async def test_a_dry_run_counts_what_it_would_delete_and_deletes_nothing(database):
    year = datetime.timedelta(days=365)
    async with database() as session:
        await _fill_report(session, "old", NOW - year - MINUTE)
        await _fill_report(session, "recent", NOW - year + MINUTE)
        await session.commit()

    async with database() as session:
        counts = await purge(session, now=NOW, dry_run=True)

    assert counts["fill_reports"] == 1
    async with database() as session:
        assert await _notes(session) == {"old", "recent"}


async def test_the_job_logs_a_count_per_table_and_never_a_row(database, caplog):
    from app.scripts.purge_old_data import run

    year = datetime.timedelta(days=365)
    async with database() as session:
        await _fill_report(session, "secret note", NOW - year - MINUTE)
        await session.commit()

    with caplog.at_level("INFO"):
        await run(dry_run=False, now=NOW)

    assert "fill_reports: 1 deleted" in caplog.text
    assert "ai_usage_counters: 0 deleted" in caplog.text
    assert "notifications: 0 deleted" in caplog.text
    assert "secret note" not in caplog.text


async def test_a_dry_run_of_the_job_says_would_delete(database, caplog):
    from app.scripts.purge_old_data import run

    year = datetime.timedelta(days=365)
    async with database() as session:
        await _fill_report(session, "old", NOW - year - MINUTE)
        await session.commit()

    with caplog.at_level("INFO"):
        await run(dry_run=True, now=NOW)

    assert "[dry run] fill_reports: 1 would be deleted" in caplog.text
    async with database() as session:
        assert await _notes(session) == {"old"}


# Closed job postings (KAN-1117): purge_closed_postings, after the rules.
POSTING_DAYS = datetime.timedelta(days=60)


async def _posting(session, name: str, *, closed_at=None, status="closed", **columns) -> uuid.UUID:
    """A scraped posting named *name* (its title), closed at *closed_at* and
    last updated then; *columns* override any column."""
    job_id = uuid.uuid4()
    at = closed_at or NOW - POSTING_DAYS - MINUTE
    values = {
        "id": job_id, "title": name, "status": status, "company_name": "Acme",
        "apply_url": f"https://boards.greenhouse.io/acme/jobs/{job_id}",
        "closes_at": at if status == "closed" else None, "updated_at": at, **columns,
    }
    names = ", ".join(values)
    await session.execute(
        text(f"INSERT INTO job_postings ({names}) VALUES ({', '.join(f':{n}' for n in values)})"),
        values,
    )
    return job_id


async def _titles(session) -> set[str]:
    return set((await session.scalars(text("SELECT title FROM job_postings"))).all())


async def _student(session) -> uuid.UUID:
    applicant_id = await _account(session)
    await session.execute(
        text("INSERT INTO applicant_profiles (id, email, full_name) VALUES (:id, :email, 'Sam')"),
        {"id": applicant_id, "email": f"{applicant_id}@example.com"},
    )
    return applicant_id


async def test_postings_closed_past_60_days_are_deleted_and_the_rest_kept(database):
    async with database() as session:
        await _posting(session, "old closed")
        await _posting(session, "recent closed", closed_at=NOW - POSTING_DAYS + MINUTE)
        # Closed long ago but changed since (reopened and closed again).
        await _posting(session, "touched since", updated_at=NOW - POSTING_DAYS + MINUTE)
        await _posting(session, "old open", status="published")
        await _posting(session, "added by a student", added_by_student=True)
        await session.commit()

    async with database() as session:
        counts = await purge(session, now=NOW)
        await session.commit()

    assert counts["job_postings"] == 1
    async with database() as session:
        assert await _titles(session) == {
            "recent closed", "touched since", "old open", "added by a student"}


async def test_a_posting_a_students_work_names_is_kept(database):
    async with database() as session:
        student = await _student(session)
        applied = await _posting(session, "applied")
        tailored = await _posting(session, "tailored resume")
        sent = await _posting(session, "sent resume")
        await _posting(session, "nobody's")
        await session.execute(
            text("INSERT INTO job_applications (applicant_id, job_id, stage) VALUES (:a, :j, 'saved')"),
            {"a": student, "j": applied},
        )
        await session.execute(
            text("INSERT INTO built_resumes (applicant_id, name, template, job_posting_id)"
                 " VALUES (:a, 'For Acme', 'classic', :j)"),
            {"a": student, "j": tailored},
        )
        await session.execute(
            text("INSERT INTO sent_resumes (applicant_id, storage_path, name, job_posting_id)"
                 " VALUES (:a, 'resumes/x.pdf', 'x', :j)"),
            {"a": student, "j": sent},
        )
        await session.commit()

    async with database() as session:
        counts = await purge(session, now=NOW)

    assert counts["job_postings"] == 1
    async with database() as session:
        assert await _titles(session) == {"applied", "tailored resume", "sent resume"}


async def test_every_foreign_key_to_job_postings_is_kept_or_goes(database):
    # A new table naming a posting must say whether its rows keep the posting
    # (KEEPS) or go with it (GOES), or the purge could delete a student's work.
    async with database() as session:
        rows = (await session.execute(text(
            "SELECT c.conrelid::regclass::text AS tbl, a.attname AS col FROM pg_constraint c"
            " JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = ANY(c.conkey)"
            " WHERE c.contype = 'f' AND c.confrelid = 'job_postings'::regclass"
        ))).all()

    assert {(r.tbl, r.col) for r in rows if r.tbl not in retention.GOES} == set(retention.KEEPS)
    assert {r.tbl for r in rows} >= set(retention.GOES)


async def test_postings_go_in_batches_up_to_the_runs_limit(database):
    async with database() as session:
        for n in range(5):
            await _posting(session, f"old {n}", closed_at=NOW - POSTING_DAYS - n * MINUTE - MINUTE)
        await session.commit()

    async with database() as session:
        deleted = await retention.purge_closed_postings(session, now=NOW, batch=2, pause_s=0, max_rows=3)

    # Two batches (2, then the limit's 1), oldest closed first.
    assert deleted == 3
    async with database() as session:
        assert await _titles(session) == {"old 0", "old 1"}

    async with database() as session:
        assert await retention.purge_closed_postings(session, now=NOW, batch=2, pause_s=0) == 2
        assert await _titles(session) == set()


async def test_the_postings_period_is_a_setting(database, monkeypatch):
    async with database() as session:
        await _posting(session, "closed 40 days", closed_at=NOW - datetime.timedelta(days=40))
        await _posting(session, "closed 20 days", closed_at=NOW - datetime.timedelta(days=20))
        await session.commit()
    monkeypatch.setattr(get_settings(), "job_posting_retention_days", 30)

    async with database() as session:
        assert await retention.purge_closed_postings(session, now=NOW, dry_run=True) == 1
        assert await retention.purge_closed_postings(session, now=NOW) == 1

    async with database() as session:
        assert await _titles(session) == {"closed 20 days"}


async def test_a_dry_run_counts_old_postings_and_deletes_none(database):
    async with database() as session:
        await _posting(session, "old closed")
        await session.commit()

    async with database() as session:
        counts = await purge(session, now=NOW, dry_run=True)

    assert counts["job_postings"] == 1
    async with database() as session:
        assert await _titles(session) == {"old closed"}
