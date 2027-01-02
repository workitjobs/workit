"""
The real-Postgres test database (KAN-203), shared by every test that asks for
the `database` fixture. backend/CLAUDE.md's Tests section has the how-to.

TEST_DATABASE_URL names a local Postgres with pgvector (default: the Docker
container on port 54330). The run creates its own database there, named
per run so parallel runs from several worktrees never share tables, migrates
it to head, and drops it at the end. A host other than localhost is refused:
nothing here may reach Supabase.

DATABASE_URL and DIRECT_URL are pointed at that database before anything
reads them, so the app's own get_session (and Alembic) use it, and a test
that forgets an override still cannot reach the root `.env`'s database.
CONNECTOR_API_URL, CONNECTOR_WEB_URL and CONNECTOR_LOOPBACK_REDIRECTS are pinned
to the config defaults the same way, so a local `.env` serving the connector
elsewhere, or allowing Claude Code's loopback sign-in, changes no test.
"""

import asyncio
import os
import uuid
from pathlib import Path

import asyncpg
import pytest
from sqlalchemy.engine import make_url

DEFAULT_SERVER_URL = "postgresql://postgres:postgres@localhost:54330/postgres"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
BACKEND = Path(__file__).parents[1]

_server = make_url(os.environ.get("TEST_DATABASE_URL", DEFAULT_SERVER_URL))
if _server.host not in LOCAL_HOSTS:
    raise RuntimeError(
        f"TEST_DATABASE_URL must point at localhost, not {_server.host!r}: "
        "tests drop and truncate tables."
    )
_test_url = _server.set(database=f"workit_test_{uuid.uuid4().hex[:8]}")

# Before any import of app.config: exported variables beat the root .env.
os.environ["DATABASE_URL"] = os.environ["DIRECT_URL"] = _test_url.render_as_string(
    hide_password=False
)
# Keep connections open during a test, as the container does in production: a new
# one costs 17 ms and a query 0.3 ms, so one per request was most of the suite (KAN-1168).
os.environ["DB_POOL_SIZE"] = "3"
# The connector's own addresses, as the tests call it (tests/test_connector.py's
# API and WEB): a developer's .env pointing them at another port breaks OAuth.
os.environ["CONNECTOR_API_URL"] = "http://localhost:8000"
os.environ["CONNECTOR_WEB_URL"] = "http://localhost:3000"
os.environ["CONNECTOR_LOOPBACK_REDIRECTS"] = "false"


def _dsn(url) -> str:
    return url.set(drivername="postgresql").render_as_string(hide_password=False)


async def _create_database() -> None:
    server = await asyncpg.connect(_dsn(_server))
    try:
        await server.execute(f'CREATE DATABASE "{_test_url.database}"')
        # Supabase's search path, so pgvector's operators (in `extensions`)
        # resolve as they do in production: without it `<=>` is not found.
        await server.execute(
            f'ALTER DATABASE "{_test_url.database}" SET search_path = "$user", public, extensions'
        )
    finally:
        await server.close()

    db = await asyncpg.connect(_dsn(_test_url))
    try:
        # Supabase owns auth.users; the account tables' foreign key needs a stub.
        await db.execute(
            "CREATE SCHEMA auth; CREATE TABLE auth.users (id uuid PRIMARY KEY)"
        )
    finally:
        await db.close()


async def _drop_database() -> None:
    server = await asyncpg.connect(_dsn(_server))
    try:
        await server.execute(f'DROP DATABASE IF EXISTS "{_test_url.database}" WITH (FORCE)')
    finally:
        await server.close()


async def _tables_to_clean() -> list[str]:
    # Every table the migrations left empty. The seeded ones (job_roles,
    # countries, states) keep their rows, so a test can rely on them.
    db = await asyncpg.connect(_dsn(_test_url))
    try:
        names = await db.fetch(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
            " AND tablename <> 'alembic_version'"
        )
        empty = ["auth.users"]
        for (name,) in names:
            if not await db.fetchval(f'SELECT EXISTS (SELECT 1 FROM public."{name}")'):
                empty.append(f"public.{name}")
        return empty
    finally:
        await db.close()


# TRUNCATE costs the same for an empty table, and most of the tables are empty
# after any one test: 162 ms a test for all of them, against 24 ms for this
# (KAN-1168). `replica` turns foreign keys off for this connection, so the
# order of the tables does not matter.
_EMPTY_TABLES = """
SET session_replication_role = replica;
DO $$
DECLARE
    tables regclass[] := '{%s}';
    t regclass;
    has_rows boolean;
BEGIN
    FOREACH t IN ARRAY tables LOOP
        EXECUTE format('SELECT EXISTS (SELECT 1 FROM %%s)', t) INTO has_rows;
        IF has_rows THEN
            EXECUTE format('DELETE FROM %%s', t);
        END IF;
    END LOOP;
    -- The ids count from 1 again, as after RESTART IDENTITY.
    FOR t IN
        SELECT s.oid FROM pg_class s
        JOIN pg_depend d ON d.objid = s.oid AND d.deptype IN ('a', 'i')
        WHERE d.refobjid = ANY (tables)
            -- CASE: Postgres may test an AND's parts in any order, and this
            -- function fails on an index.
            AND CASE WHEN s.relkind = 'S' THEN pg_sequence_last_value(s.oid) END IS NOT NULL
    LOOP
        EXECUTE format('ALTER SEQUENCE %%s RESTART', t);
    END LOOP;
END $$;
"""


async def _empty(tables: list[str]) -> None:
    db = await asyncpg.connect(_dsn(_test_url))
    try:
        # The test's own connections: its event loop is gone, so only the server can close them.
        await db.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity"
            " WHERE datname = current_database() AND pid <> pg_backend_pid()"
        )
        await db.execute(_EMPTY_TABLES % ",".join(tables))
    finally:
        await db.close()


@pytest.fixture(scope="session")
def _migrated_database():
    try:
        asyncio.run(_create_database())
    except (OSError, asyncpg.PostgresError) as exc:
        message = (
            f"No test Postgres at {_server.render_as_string()} ({exc}). "
            "Start it as backend/CLAUDE.md's Tests section says."
        )
        # CI must run these tests, never skip them.
        if os.environ.get("CI"):
            pytest.fail(message)
        pytest.skip(message)

    try:
        from alembic.config import Config

        from alembic import command
        from app.config import get_settings

        get_settings.cache_clear()
        command.upgrade(Config(str(BACKEND / "alembic.ini")), "head")
        yield asyncio.run(_tables_to_clean())
    finally:
        asyncio.run(_drop_database())


@pytest.fixture
def database(_migrated_database):
    """An async_sessionmaker on the migrated test database. The API's
    get_session uses the same database; every table the migrations left
    empty is emptied again after the test."""
    from app.db import get_engine, get_sessionmaker

    # A test without this fixture may have left an engine from its own event loop
    get_sessionmaker.cache_clear()
    get_engine.cache_clear()
    try:
        yield get_sessionmaker()
    finally:
        asyncio.run(_empty(_migrated_database))
        get_engine().sync_engine.dispose(close=False)
        # Open connections belong to one event loop, so each test gets its own engine.
        get_sessionmaker.cache_clear()
        get_engine.cache_clear()


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def _model_down():
    """Every route that asks for a model gets one that is unreachable, unless
    the test installs its own (tests/fake_models.py's `use`, or its own
    dependency override). Every upload asks the model first (KAN-732): without
    this, a test's upload read with the real model the root `.env` names,
    spending its quota and depending on the network."""
    import httpx
    from openai import APIConnectionError
    from workit_scout.testing import ScriptedLLM

    from tests import fake_models

    fake_models.use(ScriptedLLM(APIConnectionError(request=httpx.Request("POST", "http://model.test/v1"))))
    yield
    fake_models.clear()


@pytest.fixture(autouse=True)
def _storage_down(monkeypatch):
    """Import Again reads the upload's file again from Storage (KAN-809). A
    test reaches no bucket: Storage fails, so Import Again reads the stored
    text, as it does when Storage is down, and never the bucket the root
    `.env` names. A test that wants a file patches
    `app.routers.bank.get_supabase` itself."""
    def down():
        raise RuntimeError("Storage is not reached from tests")

    monkeypatch.setattr("app.routers.bank.get_supabase", down)


@pytest.fixture(autouse=True)
def _researched(request, monkeypatch):
    """Every company counts as researched, so a test about something else
    gets its application without saving a brief first. Tests marked
    `research_gate` (tests/test_company_briefs.py) keep the real rule."""
    if request.node.get_closest_marker("research_gate") is None:
        from app.auto_apply import briefs

        async def researched(db, company):
            return False

        monkeypatch.setattr(briefs, "needs_research", researched)
