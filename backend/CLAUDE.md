# CLAUDE.md — backend

The Python API. Loads on top of the root `../CLAUDE.md`, which holds the
repo-wide database and auth guardrails; this file does not repeat them.

## Where this folder sits

`backend/` is the whole Python project: its own `pyproject.toml`, `.venv`,
lockfile and tooling. It shares no code with `frontend/`; the two talk over
HTTP. The scraper is no exception: `app/scripts/import_jobs.py` reads
`scraper/feed.json` (or the committed `data/feed.json` snapshot) as data and
imports none of its code.

**The one exception is `../scout/`**, installed here as the `workit-scout`
package: a library with no database or HTTP of its own, handed everything by
`routers/scout.py`. Read `../scout/CLAUDE.md` before touching Scout.

**The second exception is `../scraper/`**, installed as `workit-scraper`
(KAN-605): `app/scraper/worker.py` calls provider readers through
`asyncio.to_thread` and publishes directly through `import_feed`. The
scraper stays stdlib-only; the backend uses it as a library. Three tables
(`scraper_schedules`, `scraper_tasks`, `job_sources`) track board catalogs,
task leasing and which boards list which jobs. **It is a copy, as Scout's
is, rebuilt on the next `uv run` after a change** (`cache-keys` in
`../scraper/pyproject.toml`, KAN-1066): without them the copy kept the
scraper as it was when the venv was built, so a long-lived checkout such
as the team computer's ran old scraper code, and it left out
`learned_headings.json`, so the worker filed fewer page headings than a
scrape run. `checked_websites.csv` sits beside the package, not in it, so
`app/scraper/rows.py` reads it from the repo, as `schedules.py` reads
`boards.csv`, and the image copies both.

### Scraper cycle phases

**The cycle runs in two phases** (KAN-733). Phase 1 reads each board's
listing, keeps what the shortlist may keep (`rows.may_keep`: by title, or by
a description the list sent; no page fetches) and publishes through
`import_feed` (rows.py, below). Providers that return descriptions inline (Lever,
Ashby, Recruitee) stamp `description_version` on their `job_sources` rows
during phase 1 (`update_sources`). Phase 2, after all boards,
fetches description pages only for postings whose `description_version` is
NULL or below `PAGE_VERSION`, and only for a posting stored in
`job_sources.posting` (one the shortlist may keep). **Which pages first**
(KAN-1066): jobs in the US (a `job_locations` row with `US`), then jobs with
no known place, then the rest, newest first in each (`posted_at`, else
`first_seen_at`); before, the oldest board's oldest postings went first.
**Workday has its own share**: `WORKDAY_PAGES_PER_CYCLE` (600, ten minutes
at the one record a second a slowed Workday allows) beside
`MAX_DESCRIPTIONS_PER_CYCLE` (500) for every other system together, so its
backlog (19,566 Workday postings with no page in December 2026) never takes
their turn. **Each hiring system reads in its own threads**
(`DESCRIPTION_WORKERS`, 8 a system) with the cycle's shared `Robots`: in one
pool of 8, Workday pages waiting out their pace held every thread. **No page
read starts `PAGES_SECONDS` (10 minutes) after phase 2 starts**, so phase 2
and the closures fit the 30-minute lease it renews as it starts; the rest
wait for the next cycle, first in line. Each
success stores the page with the posting, stamps the source and writes
every row of its board again from the stored postings (`rows.republish`);
a failure increments `description_attempts` without
stamping `description_version`, so the posting is retried on the next cycle
up to `MAX_DESCRIPTION_ATTEMPTS` (3) times before it gives up. **A 429, or a
page the cycle had no time for, uses no try** (`HELD`, `NOT_READ`): a 429
says the host is busy, not that the page is broken, and three of them gave
a Workday page up for good. The summary counts them
(`descriptions_held`, `descriptions_left`). **Pages are written as they
come in**, `DESCRIPTION_BATCH_SIZE` (50) to a transaction
(`descriptions._write`), and **a batch that fails is rolled back alone**:
its pages keep their stamps and tries, so they are read again next cycle,
the phase goes on with the next batch, and the run fails
(`page_batches_failed`), as phase 1's writer does with a batch of boards.
The first real worker cycle (2026-12-15) read every page before writing
any, then wrote the batches in turn: its first batch failed, and the some
600 pages it had read for ten minutes were lost. A crash outside a batch
(`errors: ["pages"]`) still leaves closure detection to run. A page is read for the posting as
stored, so it has what the list said (Rippling's work model, a Workday
posting's places). Description is pure enrichment: it never filters
a posting out.

**A page stored read with no description is never read again by itself**:
its stamp is current. When a reader fix finds text that one hiring system's
pages were missing, mark only those rows unread (`description_version`
NULL, `description_attempts` 0) in a data migration, as `775d206d9d01` does
for SuccessFactors' empty pages (KAN-1066). Raising `PAGE_VERSION` instead
reads every system's kept pages again, about 13,000 in December 2026,
Workday's among them, while Workday's unread pages are the backlog.

### Each row is the scheduled scrape's own (KAN-1066)

**The worker builds a job's row with the scrape's own code**
(`app/scraper/rows.py`): `store.carry` puts each posting's stored page
back on the fresh listing, `shortlist.pick` makes the roles across the
batch's boards and `feed.row` writes each, the same three calls
`__main__.py` makes before `feed.json`. It once built rows from
`job_postings`' columns and the bare listing, which lost what only a page
or the whole board gives. Before, on a board's next change: a Greenhouse
or Workday job lost its description, pay, work style and places, since
its list sends no page; an intern whose page said full time became new
grad; no job had a logo or website; Workday's exact date, a job's places
from its page's offices, the company's work style and one row for a
Workday job on two careers sites were all gone. **What the store kept, two
columns keep** (`44bba7e46be1`): `job_sources.posting`, each kept
posting as the store writes it (`Job.to_row`, its page included; NULL for
one the shortlist cannot keep, so phase 2 reads no page for it), and
`scraper_schedules.site`, the board's `logo`, `website`, `address` and
`logo_version` as the store's maps hold them, a key present once read.
**No posting is SQL NULL, never the JSON value null, and a reader asks
`rows.KEPT`** (`jsonb_typeof(js.posting) = 'object'`), never `posting IS
NOT NULL`. A plain JSONB column writes Python's None as the JSON null,
which `IS NOT NULL` lets through: the first real worker cycle (2026-12-15)
stored one for each of some 292,000 listed postings not kept
(`bulk_update_sources`), phase 2's `republish` read one as a posting and
crashed (`stored_job(None)`), and phase 1's next batches would have too
(`stored_postings`). Both columns are `JSONB(none_as_null=True)` now, a
write binds the column's own type (`_STAMP_OK`, the site update), and
`a4c9e2f7d1b6` clears the nulls already stored. Tests:
`test_a_json_null_posting_is_no_posting_to_any_reader`,
`test_a_listed_posting_not_kept_stores_no_posting`.
**A board's site is read once**, in the reader's thread with the cycle's
`Robots` (`rows.read_site`: `logos.fetch`, then `check_addresses` for a
board with no domain yet), so it is paced with the board reads; a failure
there never fails the board. **A job the scheduled scrape wrote waits for
its page**: a Greenhouse or Workday posting with no stored page whose row
already has a description or pay is not written from its bare list
(`_with_pages_kept`); phase 2 reads its page and writes its board. **Each
cycle's new and changed jobs get their vectors and keywords** after the
lease is released (`_embed_and_read_keywords`: the import's `_embed_jobs`
and `_extract_keywords` with `KEYWORDS_PER_RUN`, on the cycle's own ids);
without them a job the worker wrote never reached matching or Tailor.
**One job per Workday requisition across batches**: a run picks every
board at once, the worker 50 at a time, so a job on two of a company's
careers sites in two batches was two rows. Now a batch's Workday postings
are picked with the stored copies of their requisitions on the tenant's
other sites (`rows._copies_elsewhere`), and the students' site leads as in
the scrape. **A listed job the pick does not show closes as the scrape's
import closes it** (`rows.unshown`, `feed.closings`' rule): `replaced` when
another copy of its requisition leads, `filtered_out` when the shortlist no
longer keeps it (a new title, `unkept` in `_write_batch`, or its page). It
stayed published: still listed, it was never gone from its board.
Tests: `tests/test_scraper_rows.py`. **Still open**: the worker never
closes for `board_gone`.

**`scrape.yml` runs the worker when the repo variable `SCRAPER` is
`worker`** (KAN-1066; the switch, the fallback and what a run keeps are in
`../.github/CLAUDE.md`, "Scheduled scrape and import"). For it, the command
(`app/scripts/scrape_worker.py`):
- **exits 1 only when the cycle failed as a whole** (`failure`): more than
  half the boards read failed, the lease was lost, phase 2 crashed
  (`errors`), or a batch could not be written (`batches_failed` for boards,
  `page_batches_failed` for pages; each phase goes on past it,
  "Reader/writer architecture" below and "Scraper cycle phases" above). It exited 1
  when any board failed, and some fail every cycle, so every scheduled run
  would have shown red. A held lease is no failure: another cycle is doing
  the work.
- **has a dry run that reads**: every due board is read and each batch
  written and rolled back, so the summary counts what a cycle would write
  (`jobs_changed`) and the pages due (`descriptions_due`); it adds no
  board from `boards.csv` (`synced` counts them), takes no lease (it stops
  while a cycle holds one, `lease_held`), reads no company site or page and
  closes nothing, since those follow the writes it undid (before the
  backfill, a dry run would read some 5,000 sites to throw them away). It stopped before reading,
  after writing `boards.csv`'s new boards and the lease: a PR's dry run
  would have put the PR's boards in production.
- **writes `--metrics`**, the summary beside `boards_without_domain` read
  from the database (the scrape's `feed.without_domain`), the file the
  company-websites job reads, **and `--report`**, the cycle as a Markdown
  table for the run's page. The summary times each part (`seconds`).

**The scrape's store is copied in once, at the switch**
(`app/scripts/backfill_worker_store.py`): each posting `jobs.json` may
keep, page and all, into `job_sources` (a row added where the worker never
listed it), and each board's logo, website and address into
`scraper_schedules.site`, filling only what is empty, in one transaction.
Without it the columns start empty, so the first cycles read every
company's site again and hold every job the scrape wrote until its page is
read again (`_with_pages_kept`): about 39,000 pages at 1,100 a cycle. It
refuses once the worker keeps a posting of its own (newer than the store)
or while a cycle holds the lease. Tests: the store's section of
`tests/test_scraper_rows.py`.

**The catalog sync upserts in batches of `SYNC_BATCH` (1,000) boards**
(`app/scraper/schedules.py`), in the cycle's one transaction. asyncpg takes
32,767 bind parameters a statement and a board is 8, so one INSERT of the
whole catalog failed past 4,095 boards: with 5,047 in `boards.csv`, every
cycle stopped at its first step, a dry run too (2026-11-23). A new column
on `scraper_schedules` with a Python-side default adds one parameter a
board. Tests: `tests/test_scrape_worker.py` syncs 4,200 boards.

### Reader/writer architecture and batch writes

**Phase 1 uses a reader/writer split** (KAN-945). **Each hiring system is
its own lane** (KAN-1066, as the scrape's `__main__._lane`): its own queue
of due boards, least recently read first (`worker._lanes`), and up to
`BOARD_WORKERS` (4) async reader tasks that read them over the network in
a shared thread pool (no database), compare fingerprints in memory and
put results on a results queue. In one queue for every system, a Workday
hold or Lever's one-second Crawl-delay kept all four readers from
Greenhouse. **A lane with a budget starts no board once it has run out**
(`Provider.budget_s`: Workday, Oracle, Eightfold and Jibe have 12 minutes);
each board left keeps its schedule as it was, so it is due, and first in
its lane, next cycle (`boards_deferred` in the summary). **And no board's
read goes on past `READS_SECONDS`** (15 minutes from phase 1's start, for
every lane, as the scrape's `READS_UNTIL_S`): the reader hands
`read_board` a `_ReadsUntil`, whose `pace` raises once the time is up, so
a read that pages stops at its next page, and no lane starts a board after
it. A read stopped so is left for the next cycle as one never started: the
cycle's clock stopped it, not the board, so it counts no failure and never
rests the board. **A retry is a new start**: a board whose read failed
for a passing reason (timeout, connection, incomplete) is read again only
while its lane may still start boards. On the first worker dry run
(2026-12-14) the budget only stopped Workday starting boards: three of
some 2,100 postings each, started near its end, read on under Workday's
429 slowdown (a request every 4 seconds) for 46 minutes past it, each one
twice after an "incomplete" first read, and phase 1 took 58 minutes, not
the lanes' 9 to 15. Keep `READS_SECONDS` above every budget
(`test_no_lane_budget_reaches_past_the_cycles_reads`), and above the
slowest lane without one (Lever, 8 minutes for all 378 boards that day).
The limit only stops a read: Workday's pace and its 429 holds stay as
they are. **Still open:** a board cut short every cycle stays first in
its lane and never rests; watch `boards_deferred` in the run's table.

One writer task collects results, batches
them (`BATCH_BOARDS` = 50 or `BATCH_SECONDS` = 60) and writes each batch
in one transaction: the changed boards' rows (`rows.publish`, whose
`pick` merges a posting two boards list), `update_sources` for changed
boards with each kept posting stored, each board's site read, bulk schedule updates
(`advance_reads` for all boards, `advance_fingerprint`, failures, missing),
a task-log INSERT via `bulk_log_tasks`, and a lease renewal. `--workers N`
overrides the default. **A batch that fails is rolled back and the writer
goes on with the next** (`_writer`): its boards count as failed and keep
their schedules, so they are read again next cycle, and the run fails
(`batches_failed`, `scrape_worker.failure`) so a person reads the error. A
board read fails every cycle; a batch never should. The writer stopped at
any failed batch and counted every later board failed: on the first
worker dry run one task-log row failed the first batch seven seconds in,
and all 3,437 boards read counted as failed. A real cycle would have
written nothing more for the hour. **Only a lost lease stops the writer**
(H2): another cycle holds the boards, and a batch written after would race
it.

**A cycle lease** (`scraper_cycle_leases`, D5) prevents two workers from
running at the same time: `take_lease` at the start, `renew_lease` inside
each batch (checks `holder`), `release_lease` at the end. A second cycle
that cannot take the lease exits immediately with `lease_held: true`. A
dry run takes none and checks it (`lease_held`). The table has one row, as
the migration seeds it: `take_lease` takes every free row and
`release_lease` frees its own, so a second free row stays held after a
cycle (the tests' `_seed_cycle_lease` once added one).

**Unchanged boards** (D2): when the computed fingerprint matches the stored
one, the board's kept jobs are identical. `import_feed` and
`update_sources` are skipped, saving the main disk I/O. `advance_reads`
still runs for every board (changed and unchanged) so the two-read closure
rule is preserved. **`sync_catalog_diff`** (D6) reads all schedules with
`now()` in one SELECT, diffs with `boards.csv` in memory, and writes only
changed rows — usually 0 statements between deploys. The due list is
computed in Python from the same rows.

**`scraper_tasks` is a log of finished reads** (D4): one row per board
(status done or failed, started_at, finished_at, boards_s, error) inserted
in bulk per batch. No create/claim/mark cycle: boards come from the
in-memory queue. **Every row `bulk_log_tasks` inserts carries every key**,
None where a board has none. A multi-row INSERT takes its columns from
the first row: a later row without one of them fails the statement
(`CompileError ... explicitly rendered as a boundparameter`), and a later
row's key the first lacks is dropped without a word. It added `error` only
to a failed board's row, so a batch with a failed board first failed
whole, and one with a done board first lost the later boards' errors from
the admin page's scrape health. A new multi-row INSERT builds its rows the
same way (`bulk_update_sources` does). Tests:
`test_the_task_log_takes_rows_with_and_without_an_error`, against
Postgres. Source tracking (`update_sources`) records every URL the
board listed (with its `external_id`), not just the shortlisted ones that
were published: the shortlist decides what to publish, the full listing
decides what the board says exists. A board returning more than
`MAX_BOARD_LISTINGS` (5,000) listings is treated as failed.

### Closure detection

After phase 2,
one statement runs `detect_and_close` globally: a single CTE identifies
stale jobs, counts them against the surge guard and closes in one snapshot,
so no concurrent transaction can change the row set between the check and
the close. `job_sources` drives closure detection (KAN-619): a job stale on
every enabled board (two complete reads without it,
`last_seen_at < prior_read_at`) and supported by no other enabled board is
closed with reason `gone_from_board`. **An unchanged board touches only
the postings its last read listed** (`touch_unchanged_sources`:
`last_seen_at` at or after its `last_read_at`). It touched every row the
board ever listed, so a job the board dropped looked listed again after
each unchanged read and never closed while the board stayed the same
(KAN-1066). A surge guard (the feed import's
`_MASS_CLOSE_SHARE` and `_MASS_CLOSE_FLOOR`, imported, not copied) refuses
mass closures. Tests: `tests/test_closures.py`.

### Bandwidth-saving mechanisms

**Two bandwidth-saving mechanisms on `scraper_schedules`** (KAN-722,
`app/scraper/schedules.py`). **Quiet board stagger**: boards that have never
produced a kept posting (`has_kept` false) are read on only 1 in
`QUIET_EVERY` (3) runs, staggered by CRC32 of the board key over 3-hour
slots, so each run reads a different third; boards unread for over
`QUIET_LONGEST` (1 day) are always read. `filter_quiet` is a pure function
on rows. **Fingerprint rest**: hot boards (`has_kept` true) whose content
hasn't changed rest for `FINGERPRINT_FIRST` (4 h) after the first unchanged
read, doubling each time up to `FINGERPRINT_LONGEST` (24 h).
`advance_fingerprint` is a single UPDATE with CASE expressions (no
read-then-write race); `has_kept` is sticky (once true, never resets);
`record_missing`'s second miss clears fingerprint state. Four columns:
`fingerprint` (8-char hex CRC32), `unchanged_reads`, `fingerprint_until` and
`has_kept`. `--full` bypasses both mechanisms but not health rest
(`rest_until`). Tests: `tests/test_scrape_worker.py`.

**Not PostgREST, deliberately.** Queries go to Postgres directly over asyncpg,
because the job search needs ltree containment and trigram ranking, which
PostgREST's filter syntax expresses badly. `supabase-py` is installed only for
**Storage** and the **Auth admin API**; `get_supabase()` in `app/db.py` builds
that one service-role client. Database queries always go through SQLAlchemy.

## Commands

Always `uv run ...`, which runs inside `.venv` without activating it (activate
scripts differ between macOS and Windows). Add dependencies with `uv add`;
`pip install` writes nothing to `pyproject.toml` and the next `uv sync` undoes
it.

```
uv sync                                        install deps from the lock
uv run uvicorn app.main:app --reload           dev server on :8000
uv run pytest                                  the tests in tests/ (database tests: Tests against real Postgres)
uv run pytest -n auto                          the same, one worker per core, as CI runs it
uv run ruff check .                            lint (CI runs it)
uv run alembic revision --autogenerate -m msg  write a migration
uv run alembic check                           fail if models lack a migration
uv run alembic upgrade head                    apply migrations (the user runs it, never Claude)
uv run python -m app.scripts.import_jobs       feed.json → job_postings, job_role_tags (--dry-run rolls back)
uv run python -m app.scripts.intake_test_set   intake's fixed test set against the SCOUT_* model (by hand, never CI)
uv run python -m app.scripts.reading_score     score the resume reading against data/reading_set's answer keys, KAN-900 (by hand, never CI; app/utils/CLAUDE.md, The reading score)
uv run python -m app.scripts.make_reading_set  make the made-up scoring set again (needs Tectonic and a Chrome; commit its output)
uv run python -m app.scripts.make_hard_reading_set  make the hard made-up set, data/reading_set_hard, KAN-1007 (needs a Chrome; commit its output; score it with --set data/reading_set_hard)
uv run python -m app.scripts.ship_check ...   the connector's blind read, KAN-386 (by hand, never CI; data outside the repo)
uv run python -m app.scripts.clean_bank_entries  one-off: split "| C++, Go" off older bank titles, drop read skills the catalog lacks; --typed also drops Tailor-added degrees/"AI tools" (dry run unless --apply; local DB only)
uv run python -m app.scripts.fix_project_tools  one-off, KAN-1131: projects read before KAN-732 get their stack bullet as tools, "Name | phrase" titles split, the missing tools as skills (dry run unless --apply; --applicant <id>; writes the database DATABASE_URL names, the shared one on a developer's computer: the user runs it, never Claude; app/utils/CLAUDE.md, "A project keeps its tools")
uv run python -m app.scripts.fill_report <id>   a fill report's fix brief + form fixture into fill-reports/ (--latest; reads DATABASE_URL, writes nothing)
uv run python -m app.scripts.trace_rules_leak <table.json>  the account a leaked Rules table was served to and its fetch history, KAN-756/KAN-772 (reads DATABASE_URL, writes nothing)
uv run python -m app.scripts.rules_anomalies [--days 7]  accounts whose Rules table fetches look like scraping, as a table, KAN-772 (reads DATABASE_URL, writes nothing)
uv run python -m app.scripts.reading_report [--days 14]  uploads read per day by reader and, for the parser, why, from the reading log, KAN-898 (reads DATABASE_URL, writes nothing)
uv run python -m app.scripts.import_apply_profile <applicant_id> [<apply_dir>]  a student's Apply data folder ($APPLY_HOME, else ~/.config/apply) into WorkIt (--dry-run rolls back; local DB only; app/models/CLAUDE.md, "The Fill engine's profile")
uv run python -m app.scripts.label_resume_headings  label data/resume_heading_candidates.txt's resume headings once with Groq into app/utils/learned_headings.json (--dry-run lists them; review the diff; app/utils/CLAUDE.md, Learned headings)
uv run python -m app.scripts.purge_old_data  delete rows past app/services/retention.py's periods, KAN-482 (--dry-run counts, deletes nothing; daily in CI)
uv run python -m app.scripts.clock_check     how far production's API clock is from this computer's, from /health's server_time, KAN-1027 (--url for another API, --samples; reads only)
uv run python -m app.scripts.scrape_worker   one scraper worker cycle: sync catalog, take lease, read boards, batch-write results (--dry-run reads every due board and rolls back every write; --full bypasses quiet board stagger and fingerprint rest; --workers N overrides the 4 readers per hiring system; --metrics FILE, --report FILE; exits 1 only when the cycle failed as a whole; writes the shared database: scrape.yml or the user runs it, never Claude)
uv run python -m app.scripts.backfill_worker_store ../scraper/jobs.json  copy the scrape's store into the worker's empty postings and sites, once, at the switch to the worker, KAN-1066 (--dry-run rolls back; refuses, exit 2, once the worker keeps postings; scrape.yml's `backfill` input runs it; never Claude)
uv run python -m app.scripts.publish_engine publish --key <file> [--min-app <version>]  minify a Fill engine build (needs `npm ci --prefix autofiller_extension/store` once), put its copyright notice first, sign it and put it last in the ApplyEngine bucket for WorkIt Auto Apply, KAN-836 (`publish-engine.yml` runs it on each merge that moves the engine pointer; --min-app defaults to app/scripts/engine_min_app.txt; --dry-run uploads nothing; `make-key <file>` makes the signing key once; writes Storage: CI or the user runs it, never Claude)
uv run python -m app.scripts.embed_banks     the bank job, KAN-726: listen and embed stale banks until stopped (--once sweeps once); the team computer only, with EMBEDDING_PROVIDER=ollama (app/services/matching/CLAUDE.md); it runs from its own checkout there, so a merge reaches it only after "After a merge to main" in docs/scraper_gh_action/plan.md
python3 scripts/fetch_tectonic.py              Tectonic + warm, trimmed cache into vendor/ (resume PDFs; once per checkout, again for KAN-1061's faster compile)
uv run python scripts/build_education.py       data/schools.tsv and data/fields_of_study.tsv from IPEDS, Hipo and CIP (yearly; --src DIR builds from files)
```

The container image builds from the repo root, not here (Deployment):
`docker build --platform linux/amd64 -f backend/Dockerfile -t workit-api .`

Migrations: read `alembic/CLAUDE.md` before writing one; it has the offline
`--sql` check that needs no credentials. Never run `alembic init` again: it
overwrites `alembic/env.py` and its schema filters.

### The feed import

**Claude never runs it against a shared database**, same rule as `alembic
upgrade`. The user runs it, `--dry-run` first. It upserts on `apply_url`, so a
re-run is safe, and it refuses (exit 2, nothing written) to close more than
half the published scraped jobs at once unless given `--allow-mass-close`.
`--partial` is for a feed of only some boards (a PR's run): it closes nothing. The
module docstring has the steps.

- **It is the only way scraped jobs enter the database**, because it runs the
  location and role resolvers and writes `job_locations` and `job_role_tags`. A
  scraped row written any other way never shows up in the location or role
  filter (`app/models/CLAUDE.md`, the resolver sections). Its report ends with
  the titles that named no role, most jobs first: the list to grow the aliases
  from. The one other scraped-shape row is a **job a student added**
  (KAN-515, `POST /jobs/added-by-link`), which no student search sees, so
  it needs no locations or tags until the import lists it.
- **It takes over a job a student added** (KAN-542, ADR 0008,
  `_take_over_added`): before the upsert, an added job
  (`services/postings.py`'s `ADDED`, the same rule the API uses) whose job
  the feed has under another form of the link (the same Greenhouse job, or
  the same bare link when only one feed job has it) moves onto the feed's
  link, so the upsert fills it in and clears `added_by_student`, with the
  student's application still on it. One that already has the feed's link
  needs no move. It never moves onto a link another posting holds. Tests:
  `tests/test_import_takeover.py`.
- **It refuses (exit 2, nothing written) when `job_roles` lacks a slug the
  aliases name**, which is what it does before the role migrations
  (`362182aaa4fd`, `ab07572bba38`) are applied. The API reads those tables and
  the weighted `fts` index (`a70c641b2f99`) too, so those migrations are
  applied before the code that reads them deploys. Otherwise every scheduled
  import fails, and the Jobs page's role filter and search answer 500.
- **`824f0b2e3d84` goes on *after* the deploy, alone.** It drops KAN-172's
  `roles` and `role_category` columns, which the code before KAN-155 selects
  on every `GET /jobs` and writes on every import. The order is: apply up to
  `a70c641b2f99`, merge and deploy, then `uv run alembic upgrade head`. A plain
  `upgrade head` before the deploy takes the live Jobs page and the scheduled
  import down.
- **KAN-233's contract is two migrations around one deploy.** Apply
  `aa97037c00e5` (moves the rows), merge and deploy, then `uv run alembic
  upgrade head` for `188c8c2d7c14` (drops the old levels). `188c8c2d7c14`
  before the deploy fails every Experience filter and count on the live Jobs
  page (`app/models/CLAUDE.md`, KAN-233).
- **Each close records why** (`job_postings.closed_reason`, KAN-412):
  `gone_from_board`, `board_gone`, `filtered_out` or `replaced`, from the
  scraper's `closings.json` beside the feed (`--closings` names another),
  else `unknown`. A reopen clears it with `closes_at`. **A missing or
  malformed file never stops the run**: its closes are real, so they go in
  as `unknown` and the report says so; a reason not in `CLOSED_REASONS` is
  filed as `unknown` too, so a newer scraper never fails the CHECK and rolls
  back the whole import. The report counts this run's closes by reason. To
  find a bad close, read the jobs one run closed (`closes_at`) by reason,
  then fix its cause and re-run: a job back in the feed reopens. Reopening
  by hand does nothing, since the next import closes a job the feed lacks.
- **A job a student added from its form** (`job_postings.added_by_student`,
  KAN-515, `POST /jobs/added-by-link`) is never closed, embedded or given
  keywords by the import, since the feed never had it; a feed that lists its
  link makes it an ordinary scraped job (the flag clears), keeping every
  application on it. No feed reads it: `services/postings.py`'s `LISTED`
  leaves it out, and only queries of an applicant's own applications read
  `OPEN`, which keeps it. A closed scraped job's link is refused (404), never
  reopened or retitled from the request: that would change the job for every
  student and send queued applications back into their batches. Apply's
  `track_only` add puts the student's application on the closed job as it
  is, which changes neither.
- The feed's `roles` keys (KAN-172) are ignored: `JobListing` doesn't declare
  them, so a new scraper key never fails the import. A job's roles are its
  `job_role_tags`, resolved from its title (KAN-155).
- A `--dry-run` writes and rolls back, leaving dead rows until autovacuum, so
  table sizes read right after one are inflated.
- **After it commits, it embeds and extracts keywords** (KAN-392) **for
  this run's jobs only** (KAN-726): `Report.touched` (from `RETURNING`),
  never the backlog. Keywords go through `_extract_keywords`,
  `keywords.read` and Scout's `SCOUT_*` chain, at most `--keywords-limit`
  model calls a run (default `KEYWORDS_PER_RUN`, 100; 0 skips). The
  backfills (`--embeddings-only` and `--keywords-only`) read every listed
  job and are run by a person. A closed job gets neither, and a close
  clears its vector. Both passes order by `id` and read past the last id
  tried (never "still NULL": a failed reply stays NULL and would loop).
  Each job commits on its own; no transaction stays open across a model
  call. It stops at the first `ScoutUnavailable` and counts no student's
  use. See `../docs/scraper_gh_action/plan.md`, The backfills.

### Tests

- **What makes a test useful** is in the root `CLAUDE.md`, Conventions.
- **Check database performance by counting queries, never by time:** run the code
  with a few rows and with many, and the number must stay the same. A time
  limit fails on a busy computer.
- **Never test what an AI prompt says.** Test behaviour (what a reply saves,
  counts or refuses), not wording. The tests that no identity data reaches
  the model stay (`../scout/CLAUDE.md`, Tests).
- **A change to how an upload is read needs the database tests run.** The
  upload and Import Again tests in `tests/test_bank_import.py` use the
  `database` fixture, so they skip without the local container. Run them
  with the container up, or check the reading itself with `read_resume`
  and `ScriptedLLM`, which needs no database.
- **A new resume that parses wrong becomes a fixture first.** Add its text to
  `tests/fixtures/` with its expected output in `tests/test_resume_parser.py`
  before touching `app/utils/resume_parser.py`. The heuristics interact, so
  a fix for one layout can break another. Fixtures are real resumes cut to
  start at the first section header (no contact details committed).
- **Tests that call Supabase-dependent routes monkeypatch the module's
  `get_supabase`** (not `Depends`; the routers call it directly):
  `resumes.get_supabase` and `sent_resumes.get_supabase` for resume routes
  (`tests/test_sent_resumes.py`'s `storage` fixture is the pattern),
  `app_sign_in.get_supabase` and `app_sign_in._verify` for desktop sign-in
  and the web view's session (`tests/test_app_sign_in.py`,
  `tests/test_web_view_session.py`, which also swaps
  `apply_app.decode_access_token` to read a test token's `session_id`),
  and `apply_app.get_supabase` for engine download
  (`tests/test_apply_engine.py`, which stands in `_app_session`). Without the patch, tests hit
  real Supabase.
- **A test that calls a model route swaps the model with
  `tests/fake_models.py`'s `use(fake)`**, which overrides all three
  sizes (`app/services/models.py`) at once, and `clear()` after; a test of
  which size a feature asks for overrides one itself
  (`tests/test_model_sizes.py`, Tailor's split in `tests/test_tailor.py`).
  Overriding `get_llm` alone leaves a route that asks for another size on
  the real model.
- **An auto apply test seeds a hiring system's `apply_url`** (Greenhouse in
  most; `_seed_posting(database, url)` in `tests/test_sent_resumes.py`): the
  queue refuses every host not in `app/auto_apply/hosts.py` with a 404 (a
  job board's posting with the reason, KAN-376). Tests seeding `example.com`
  fail because of the host rule; they skip without the local
  container, so only CI caught it (2026-10-17). Run them with the container
  up before pushing a change to auto apply's queue.
- **A test that counts rows by day keeps each row on its day at any hour.**
  Count back from the start of a day, never back from "now" by hours: one
  row seeded an hour before "yesterday, this time" landed on the day before
  whenever CI ran between 00:00 and 01:00 UTC, and the Resume Reading test
  failed (2026-12-06). An admin read's day is an Eastern one, so seed from
  `admin_days.period_start` and name a day with `admin_days.today`; a day
  less 24 hours is two Eastern days back once a year, the evening the
  clocks go forward.
- **The import's database half is barely tested.** Only its clearing of
  cached keywords (`tests/test_keyword_match.py`, which runs `import_feed`
  on `get_engine()`, the pattern for more) and its closes and their reasons
  (`tests/test_import_closings.py`) are; the rest can get tests the same
  way through the `database` fixture below.

### Tests against real Postgres

A test that reads or writes tables asks for the `database` fixture
(`tests/conftest.py`). It runs against a local Postgres with pgvector, never
Supabase. Start the container once; it can stay up between runs:

```
docker run -d --name workit-test-db -e POSTGRES_PASSWORD=postgres -p 54330:5432 pgvector/pgvector:pg15
uv run pytest
```

- **Each run makes its own database** (`workit_test_<random>`) on that
  container, creates the `auth.users` stub, migrates it to head through
  Alembic, and drops it at the end. Parallel runs from several worktrees share
  the container but never a table. `TEST_DATABASE_URL` points at another server
  (default `postgresql://postgres:postgres@localhost:54330/postgres`).
- **CI runs the suite on every core** (`uv run pytest -n auto`,
  pytest-xdist; the same works locally). Each worker process imports
  `conftest.py` itself, so each gets its own database by the rule above and
  pays its own migration. A test therefore never relies on another test's
  rows or order, and writes files only under `tmp_path`: a fixed path would
  be shared by every worker.
- **The test database gets Supabase's search path** (`"$user", public,
  extensions`). pgvector lives in `extensions`, so without it a cosine
  query (`<=>`) fails with "operator does not exist", which production never
  sees (KAN-212).
- **Nothing reaches Supabase.** `conftest.py` sets `DATABASE_URL` and
  `DIRECT_URL` to the test database before the app reads them (exported
  variables beat the root `.env`), and refuses a `TEST_DATABASE_URL` whose host
  is not localhost. The app's own `get_session` uses the test database, so do
  not override it in these tests. It also pins `CONNECTOR_API_URL` and
  `CONNECTOR_WEB_URL` to the config defaults (`:8000`, `:3000`), so a `.env`
  serving the connector on other ports doesn't break the connector tests.
- **Without the container, database tests skip** with a message saying how to
  start it; the rest run. In CI (`CI` set) they fail instead, so a broken
  service never passes as green. CI's backend job runs the same image as a
  service (`../.github/CLAUDE.md`).
- **Connections stay open during a test** (KAN-1168): `conftest.py` sets
  `DB_POOL_SIZE` to 3, as the container keeps 5. Opening one costs 17 ms and a
  query 0.3 ms, and the suite's test time fell from 441 s to about 200 s. An open
  connection works only in the event loop that opened it, so the `database`
  fixture gives each test a new engine and closes the connections after it. A
  test that runs a script's own `asyncio.run` clears `get_engine` and
  `get_sessionmaker` first (`test_notices.py`), or it fails with "attached to
  a different loop".
- **Cleanup:** after each test, every table the migrations left empty is
  emptied, `auth.users` included, and its ids count from 1 again. Only the
  tables with rows are touched, by `DELETE` with foreign keys off:
  `TRUNCATE` of all 64 took 162 ms a test, this takes 24 ms (KAN-1168).
  Seeded tables (`job_roles`, `countries`, `states`) keep their rows; a
  test that changes a seeded row must put it back.
- **Write them `async def` with `pytestmark = pytest.mark.anyio`** (anyio's
  pytest plugin comes with FastAPI; no pytest-asyncio). Call the API through
  `httpx.AsyncClient(transport=httpx.ASGITransport(app=app))`, which shares the
  test's event loop with the session. `database` yields an
  `async_sessionmaker`: seed with `async with database() as s:`, and
  `s.commit()` so the API's own session sees the rows.
- **Override `get_current_account`, not the token.** It verifies against
  Supabase's keys; return an `AuthenticatedAccount` for a seeded row. A
  profile row needs its `auth.users` row first. `tests/test_database_smoke.py`
  is the pattern.
- **The feed's viewer is a separate override.** `GET /jobs` reads the
  viewer from `get_signed_in_applicant_id`, not `get_current_account`, so a
  test that asks the feed as a student overrides both, or the feed serves
  it as signed out (`tests/test_tracker.py`'s `student` fixture).
- **A failed migration fails every database test.** The chain runs from
  scratch on each run, so a migration that only works on top of the shared
  database's history shows up here first.

## Code layout

Find files with a directory listing; these are the rules for where code goes.

- **Routers** (`app/routers/`): one domain per file, registered in
  `app/main.py`. Read `app/routers/CLAUDE.md` before adding or changing a route.
- **SQLAlchemy models and Pydantic schemas are separate layers.** Models
  (`app/models/`) are database rows, schemas (`app/schemas/`) are request and
  response shapes. Collapse them and the first internal column you must hide
  leaks. Read
  `app/models/CLAUDE.md` before adding or editing a model.
- **Queries** (`app/queries/`): the SQLAlchemy queries a router runs, one
  module per domain (`applications.py`), or a package split by topic
  (`jobs/`: `filters.py`, `listings.py`, `search.py`, `facets.py`,
  `recommendations.py`). No HTTP: no `HTTPException`, no
  `Query()`, no `Depends`; a query returns a value or None and the route
  decides the status code.
- **Services** (`app/services/`): logic with no HTTP or database of its own.
  Never in `models/`, whose `__init__` imports every file as a model. Job
  matching: `app/services/matching/CLAUDE.md`.
- **Every AI feature gets its model from `app/services/models.py`**
  (KAN-356), as a FastAPI dependency by size: `get_large_llm` (Tailor's
  rewrite, the editor assistant), `get_small_llm` (every keyword
  extraction) or `get_llm` (Scout, intake, and reading every upload,
  KAN-732, whose long resumes need the chain's first model, Gemini). A new
  feature picks a size there; it never builds an `LLM` itself, so the
  `SCOUT_*` settings stay the one place a model is named
  (`../scout/CLAUDE.md`, "Which model, where").
- **WorkIt Auto Apply's Send report** (`routers/apply_reports.py`, D26,
  KAN-837): `POST /apply-app/reports` keeps a report from the app's
  support form (a category, the student's words, whether WorkIt may email
  them, and an Application's Record and masked Trace if they include
  one); admins read them, with the student's email, under
  `/admin/apply-reports` and `DELETE` one once its problem is fixed, so the
  table has no retention period (`services/retention.py` says why).
- **WorkIt Auto Apply's Model route** (`routers/apply_app.py`, KAN-723,
  `../docs/desktop_application_auto_apply.md`, W1) runs the desktop app's
  `ask`s. **`POST /apply-app/ask` builds each prompt on the server** (D5):
  the app sends a kind and its data, and `app/apply_prompts/` holds each
  kind's data model, size and builder, ported from Apply's modules. A
  kind's data fields, and the fields of its answer, never change in place
  (an app copy can be older than the server): a change is a new version
  beside the old one (`essays.write` 2 renamed the answer's `needs_lisul`
  to `needs_applicant`, and `presubmit.review` 2 asks for no `fixes`,
  KAN-774; Apply's `ask_model.VERSIONS` names each kind it
  reads at a version past 1). A new kind
  joins its module's `KINDS` and a sample in `tests/test_apply_prompts.py`.
  **KAN-1088 local planning comparison.** The default remains `essays.plan`
  v1. In v3 the evidence answers the question's own requests, not its type's
  slots, and the answer's shape is one `$defs` entry, since Groq counts the
  schema as input. `essays.write` 3 goes with it: a plan's `no_evidence` names
  the parts no line backs. A v3 answer's parts take no `maxItems`: Gemini
  refuses the format with it, and a form too large for Groq then has no model
  left (2026-12-28).
  `story_ranking.shortlist` cuts a bank of more than 8,000
  characters to whole stories (never lines), by the words they share with
  each question, and only when every question shares one. A redo, and a
  posting that lists the prompts itself, get the whole bank, since the
  ranking reads only the questions. Education, Skills
  and the student's own writing always stay, and so do the line IDs. No hint
  points the model at a line: matched by words, hints led it to weaker
  stories (`apply-agent/docs/prompts-and-gates.md`, "Local planner
  comparison").
  **A kind's build puts what is the same for many calls first** (its
  instructions, then the student's sources, then the form's data), so the
  providers' prompt cache matches more of it: half price on Groq, and not
  counted against its rate limits (the design doc's W1).
  **Until Apply's calls send kinds, each ported prompt has a copy in
  `apply-agent/`; a change goes into both in the same PR**
  (`apply-agent/docs/prompts-and-gates.md`, which lists the prompts already
  gone from Apply). The guides live only here: Apply classifies
  questions and checks plans with their front matter, which it fetches
  from `GET /apply-app/types` (`guides.served`) and keeps in its data
  folder, so a change reaches every app with the deploy.
  Each kind's schema runs as data through `LLM.complete_schema`, on the
  chain size the kind names (Apply's Haiku calls on the small one, its
  Sonnet and Opus calls on the large one). It counts tokens a day (UTC)
  in `model_usage` (`queries/model_usage.py`), not uses in
  `services/usage.py`, against `APPLY_APP_DAILY_TOKENS`, and calls a
  minute against `APPLY_APP_CALLS_PER_MINUTE`. **A developer
  (`DESKTOP_APP_DEVELOPERS`) has no Usage cap** (KAN-1048): their tokens
  are counted in `model_usage` as everyone's are, so the team can see what
  developers spend, but the cap never refuses them, and `_usage` tells
  their app 0 used, since their real count would make the app warn that
  WorkIt AI is off while it answers. The retention purge keeps their
  `model_usage` rows past 90 days (`services/retention.py`'s
  `keep_developers`; the privacy policy says so), so the workflow passes
  it the list. The per-minute limit still holds. No cap means they share
  the providers' free tiers with every student (D6), so an uncapped test
  loop can use up the day for everyone. It commits before the
  model call, so no connection is held while the model writes, and adds
  the tokens after, a failed call's too. **When the app hangs up** (the
  student stopped the form, KAN-988), `_hung_up` hears it from the
  server's receive channel and sets the chain's `stopped`: no model is
  asked after that, the reply already out is waited for and counted (a
  request never sent costs nothing), and the answer is a 499 no one reads.
  The per-minute count stays taken. Behind Cloudflare, whether the Worker
  passes the hang-up on to the container is not checked yet; without it
  the chain runs on as before. It never logs a prompt or an
  answer. It passes the seam the student's identity without the name
  (the name is the app's to replace, D8, by its exact value: the design
  doc's section 3.4), and the seam puts the masked
  email, phone and links back into the answer (`Masked`). **`POST
  /apply-app/prompt` is a developer's** (KAN-928): the same body and the
  same build as `/ask` (`_built`, which both call, so a developer's
  `claude -p` runs what a student's call sends), answered as `{size,
  system, prompt, schema}` with no model call and nothing counted, for the
  accounts on `DESKTOP_APP_DEVELOPERS` only (`config.developers`, matched by
  `deps.listed` as admins are; 403 to every other, a student never gets a
  prompt, D5). It
  logs the developer and the kind. Apply's `apply app --max-plan` calls it
  (`../docs/developer_apply_agent_testing_framework.md`). **The Fill
  engine's download** (KAN-836, W7, D3 and D27) is two routes here:
  `GET /apply-app/engine?app_version=` answers the build made for the
  nearest app version at or below the app's (`engine_builds.newest_fit`),
  encrypted with AES-GCM under a key for this account, this Supabase
  session (the token's `session_id`) and this download, and `POST
  /apply-app/engine-key` makes that key again for two minutes. Both take
  only a session WorkIt made for the app itself (`app_sessions`, Auth
  below), never the web view's or a browser's. The key is
  an HMAC under a key derived from `SUPABASE_SERVICE_KEY`, so no key is
  stored and both instances make the same one, with no new setting. The
  builds live in the private `ApplyEngine` Storage bucket (made in the
  dashboard), `<sha256>.js` beside `builds.json`, put there only by
  `app.scripts.publish_engine`, which puts its copyright notice first
  (`NOTICE`, 2026-11-28: the submodule's `dist/engine.js` has none) and signs each with WorkIt's Ed25519
  engine key; `.github/workflows/publish-engine.yml` runs it on each merge
  that moves the engine pointer (`.github/CLAUDE.md`, "Publish the Fill
  engine"). The server never checks a signature: the app does, with the
  public key compiled in, so a bucket someone else wrote to still runs
  nothing. **WorkIt Auto Apply's profile is WorkIt's** (W11, 2026-11-24):
  `GET /apply-app/profile` answers the student's Fill engine profile and
  policies, built from what WorkIt holds exactly as the extension builds
  them (`queries/engine_student.py` reads the rows its routes answer,
  `services/engine_profile.py` ports its `engineProfile` and
  `enginePolicies`), and where each file the profile names is read. The
  app reads it at each Start and keeps no profile file. **Its
  `cover_letter` policy is the student's Settings switch** (KAN-1075,
  `applicant_profiles.optional_cover_letters`): `always` when on, else
  `only_when_required`, set in the route over everything else, so the
  port stays the extension's mapping and an imported `fill_policies` never
  decides it. Off by default: one optional letter used 60,112 of a form's
  86,742 tokens (KAN-774). **A change to the
  extension's mapping changes the port**: `tests/test_engine_profile.py`
  runs both on the same students (the extension's in Node,
  `tests/engine_profile_parity.mjs`) and fails when they differ. `PATCH
  /apply-app/profile` keeps what the student answered in the app's Needs
  you, by question (`answered_questions`) or as a fact by dotted key
  (never `files.*`), in `fill_profile`, under WorkIt's own fields, so the
  extension fills them too. **The Story bank and voice are WorkIt's too**
  (2026-11-26): the same read answers `writing`, the Story bank built from
  the student's writing samples and experience bank
  (`services/story_bank.py`, in Apply's layout, each entry once across
  resumes), and the style card as the voice. Nothing a fill adds joins it,
  since every essay's prompt carries all of it, and an answer to an
  essay's Essay fact never reaches WorkIt: the app keeps it in memory for
  that one form's essay. **Every answer it keeps there has a page**
  (2026-11-27): `GET /apply-app/answered` lists the Needs you answers and
  each fact of `fill_profile` that no WorkIt field holds
  (`engine_profile.workit_profile`, the same layering), for the website's
  Application Info, and the PATCH's `remove_answered` and `remove_facts`
  take one out, a section it empties too. A fact a WorkIt field holds is
  not listed: that field wins on every form, so an edit there would
  change nothing. **A Needs you fact one of the website's own fields holds
  goes into that field** (2026-11-27, `services/workit_fields.py`): an
  Application answer through `merge_answers`, My Profile's phone or a link
  set on the row, each checked by the website's own schema
  (`AutofillAnswers`, `ApplicantProfileUpdate`). The field is found by
  running WorkIt's own mapping (`workit_profile`) on each field the
  student left unanswered, never by a second table that could drift: a
  field with options takes the option that gives the fact's value, a text
  field only when the key holds its own value (a probe value checks it,
  since an address line fills the home's city from the location). A list
  field, a field the student answered, and a fact no field gives stay in
  `fill_profile`. Tests: `tests/test_apply_app.py`. **`POST
  /apply-app/profile/upload` is a Developer checkout's** (`apply upload`):
  its own files, taking only what WorkIt lacks, so a second upload changes
  nothing the student edited since. Its reply names what it took and kept
  (`took`, `kept` by dotted key, `kept_answers`) and, as a sentence the
  server owns, why it made no writing sample or style card
  (`samples_left_out`, `style_card_left_out`; the style card's rule is
  `import_apply_writing.card_left_out`, shared with the import), so `apply
  upload` prints it as is (2026-11-28); an older app reads only the counts. Writing samples and the style card
  follow the import's rules (`scripts/import_apply_writing.py`), only for a
  student with none. Tests: `tests/test_apply_app.py`,
  `tests/test_story_bank.py`.
  **No route takes a schema from a student.** If one ever does,
  it must refuse `$ref` (fetches URLs), `pattern`/`patternProperties`
  (ReDoS with Python's backtracking `re`) and more than 32 levels
  (`jsonschema` stack overflow). Tests: `tests/test_apply_app.py`.
- **Auto apply** (`app/auto_apply/`): KAN-223's layers 1 and 2. Layer 1
  is `rules.py` pure (no session) and `queries.py` database; layer 2 is
  the steps that call them, `pipeline.py`, which every caller imports.
  `stages.py` holds what every step checks first (the application exists,
  its form is open: `open_application`, `get_application`) and the errors
  for it. `written.py` holds the written-answer steps (the questions a tab
  sends, the connector's and the Written Answers page's saves, each checked
  by `checks.py`), and `answer_bank.py` the student's Answer bank (W11:
  the whole bank read, PATCH, and what the saves put in it); `pipeline.py`
  re-exports them, so
  callers keep naming them `pipeline.save_answers` and so on, but a test
  that fakes one of their layer-1 calls patches `written`. `resume.py`
  holds the resume steps (`choose_resume`, `prepare_resume`, `FileFailed`),
  re-exported the same way. `review.py` holds the pre-submit review
  (`next_to_review`, `save_review`, `reviewed_answers`, KAN-369): once an
  application's written questions are all answered, the connector's
  `get_review_task` hands its answers out for a re-read, each with its
  version (`answer_version`, a hash of its text), and `save_review` keeps
  the answers whose version still matches, with each flag, as
  `job_applications.answer_review`; an answer edited meanwhile stays due.
  A flag may quote its sentence and mark a wrong company; the tab's flag
  card answers it with `keep` (recorded as `kept`, never flagged again as
  it stands) or `rewrite` (the answer cleared, the flag kept as `rewrite`
  for `get_next_application` to hand over with the question). `redo`
  (KAN-424, `POST .../review/redo {"name", "steer"?}`) is the tab's
  Rewrite on any answer their Claude wrote, flagged or not: the same
  clear-and-hand-back, with the student's steer as the reason ("The
  student asked for another version: Make it shorter."); refused for the
  student's own words and a question with no answer.
  Re-exported the same way; tests: `tests/test_connector_review.py`. A
  question asked in words (kind NULL, "text" to the connector) is
  `models/written_answers.is_text`, for a value or, given the column, in
  SQL: test a question's kind through it, never `kind`'s truth. Unlike a
  service, its functions may
  take a session; its routes still go in `app/routers/`. Its `NotFound`
  and `WrongStage` (`stages.py`, also `pipeline.NotFound`) answer 404 and
  409 from one handler each in
  `app/main.py`: a route lets them through rather than catching them.
  **The layers' rules, before adding a step:** layer 1 does one thing,
  checks no ownership and never commits; layer 2 is one function per step
  a caller can ask for, safe to call alone: it checks the stage it needs
  first (`stages.py`) and owns its transaction; layer 3 (a route, or a
  connector tool) checks who asks and calls exactly one layer-2 step,
  never two. A layer-2 step that skips a layer-1 check lets any caller
  skip it, since every route is public to any client with a token. Its
  resume step (`prepare_resume`) keeps the file through
  `services/sent_resumes.py`, never Storage or the renderer itself, so a
  resume auto apply sends is a sent resume under Apply's rules (the repeat
  hash, the file kept while a row uses it). **A student's own pick of a queued
  job's resume** (`choose_resume`, `PUT .../applications/{job_id}/resume`,
  KAN-359) is kept the same way, as the sent resume the application names,
  and `prepare_resume` sends it in place of `pick_resume`'s (`chosen_resume`):
  no column of its own. Tests: `tests/test_auto_apply_resume.py`. **Batch
  apply's tab states live on the stage column, with no table of their own**
  (KAN-370): a ready tab stays `queued` (it waits for the student's submit),
  a tab with anything unfilled is `needs_you` (`record_fill`), and
  `next_application`'s `skip` passes over the jobs the extension already
  has open. A new stage value would be an `ALTER TYPE` and a coordinated
  deploy; add one only when a state must outlive its tab.
  **The panel's I didn't submit this** (KAN-401, `POST .../finish
  {"outcome": "unsubmitted", "state"}`) undoes a submit: only an applied
  application, its date cleared, back to the stage its tab had in
  `PUT .../fill`'s words (ready → `queued`, needs_you → `needs_you`). With
  no `state` it goes to `needs_you`, never `queued`: a queued application
  is the batch's next fill, so only a tab the extension says was Ready
  goes back into it. No column keeps the stage before applied; the
  extension, which held the tab, says it (tested in
  `tests/test_applied_at.py`). Tests: `tests/test_batch_apply.py`. **A batch tab's essay questions are
  rows in `written_answers`** (KAN-377): the tab sends the questions its
  form needs written (`PUT .../questions`), the student's own Claude saves
  each answer through the connector, and the tab reads them back
  (`GET .../questions`) to fill them. Only a queued or needs_you application
  takes questions. Tests: `tests/test_written_answers.py`. **A student
  without Claude pastes answers through the same save** (KAN-385,
  `routers/pasted_answers.py`): the Written Answers page lists every
  unanswered question by posting (`pipeline.unanswered_questions`) and
  saves through `pipeline.save_answers`, the connector's own step, so a
  pasted answer passes the same checks and the tab fills it the same way.
  Never give pasted text a save path of its own: it may come from any AI.
  The paste passes `by="student"`, which skips only the copy check against
  the student's own writing samples (that check stops their Claude
  parroting them; a student may paste their own words). Re-checks of a
  saved answer (`ask_questions`) leave the copy check out for the same
  reason: the save ran it.
  **Claude's written answer carries its Essay plan and claim check**
  (KAN-369, Apply's evidence-first writer): the plan it was written from
  (type, story, company fact, angle, and its type's slots, each with
  quotes) and the claims the prompt's check listed (`unsupported`). The
  plan is stored in `written_answers.review` as `{plan}`; the list is
  checked at the save and not kept, since nothing read it. `plans.check`
  (pure, `tests/test_plans.py`) holds the plan to the sources the
  connector gave (`written._plan_sources`: the experience as
  `bank_context` writes it, skills, posting, brief facts, the
  application's other saved answers): each quote word for word and at
  least 20 characters folded, every required slot quoted, an optional one
  without dropped, the story a line of the experience leading no other
  answer on the application (anything-else and cover letters may reuse
  one), the company fact one of the brief's on a type that links the
  company; a plan's company fact is the answer's named fact when it names
  none. **A required slot nothing backs is asked, never invented**
  (Apply's Missing fact): their Claude calls `save_fact_question`
  (`written.ask_fact`), which keeps `{"ask": {question, entry_id,
  entry}}` in the unanswered row's `review`, the question opened by
  "Essay fact: " and the entry matched by its heading line as
  `bank_context` writes it. A row waiting on one is not handed to their
  Claude (`queries._not_asked`), and `GET .../questions` and the Written
  Answers page show it as `ask` and `ask_about`. The student's answer
  (`PUT .../essay-facts`, `written.answer_fact`) joins that entry as a
  bullet through `services/bank.py` and clears the ask, so the question
  goes back to their Claude with a fact to quote. A fact that belongs to
  no entry (a favorite book) stays a question for the student, as
  before. Tests: `tests/test_essay_facts.py`. **Story rotation**
  (Apply's decision 13): `get_next_application`'s `led_before` gives, by
  Question type, the stories the student's sent (applied) answers at
  other companies led with, the 3 newest each (`written.led_before`, read
  from the plans in `review`), and the prompt steers the plan off them;
  an answer saved before plans existed steers nothing. The save refuses one
  without the plan or the list, failing the plan, or still holding a
  listed claim; a choice and a paste take none, and the
  student's edit clears it (the check was of Claude's text). The server
  can't redo the check; this makes skipping it a refusal, not silence.
  A refusal's `Refused.reasons` holds each answer's reasons by question
  name, for the page to show under its box. Tests: `tests/test_pasted_answers.py`.
  **An answer may name the brief fact it uses** (KAN-369): the connector's
  `named_fact`, `save_answers(named=...)`, must fold-match one of the
  company brief's facts, or those of the team brief the posting names
  (the same `brief_for(company, job_id)` the connector hands out, which
  also widens the number check), or the save is refused; it is kept as
  `written_answers.named_fact` (`{"fact", "url"}`), cleared with its answer
  and by the student's own words, and the Written Answers page lists it
  with the answer (`GET .../written-answers`, `pipeline.answered_questions`).
  Tests: `tests/test_named_fact.py`.
  **Each listed answer carries `answered_at`** (KAN-369), when it was last
  saved: the page marks the student's own answers (captured from a form)
  New by it until they have seen them. Tests: `tests/test_captured_answers.py`.
  **Documents' Cover Letters tab lists the cover letters** (KAN-766,
  `GET /applicants/{id}/cover-letters`, `pipeline.cover_letters`): every
  saved answer asked in words whose Question type is `cover-letter`, read
  per row as the plan's `type`, else `question_types.classify(label)`
  (`written.question_type`), at any stage, last saved first, with the
  posting's logo and the application's stage. **And every letter WorkIt
  Auto Apply sent** (2026-12-25): the Mac app never writes
  `written_answers`; it keeps what a form sent in `sent_applications` at the
  student's Submit, a letter's whole text even when the form took a PDF, so
  its letters never reached the tab. A sent answer keeps no field kind, so
  it counts as a letter only when its question's words class as
  `cover-letter` and it has `LETTER_WORDS` (30) words: the same question
  also holds the name of the student's own file, or a "Yes". An
  application that sent a letter lists that one, not an answer saved for the
  job before. Read-only. Tests: `tests/test_pasted_answers.py`.
  **`GET .../cover-letters/{job_id}/pdf?name=` makes one a PDF** for its
  page's Download and keeps nothing (`services/resume_render/letter.py`).
  `name` is in the query because a form's question key can hold a slash.
- **Problem reports from the extension's panel** (KAN-403, fix reports
  KAN-369; `routers/fill_reports.py` over `queries/fill_reports.py`, table
  `fill_reports`, migrations `c4e1a9f2d803`, `e5b8d2a7c914`): `POST
  /fill-reports` stores what the student previewed and sent: job system,
  the posting's link, Fill engine version, what opened the card
  (`trigger`), the context (extension version, browser, the engine's
  recognition of the page), each field's structure and what the fill did
  with it (name, label, kind, options, selector, visible, source, the
  planned answer's shape such as `text:12`, status, reason with values out,
  read-back, error, marked, edited), the timeline (steps, errors, stacks)
  and the form's HTML with values out (`html`, at most `HTML_MAX`), and
  their note. **The row names its sender** (`account_id`, cascading with
  the account): a student lists their own (`GET /fill-reports/mine`) and
  reads one of theirs (`GET /fill-reports/{id}`; another's is 404). Values
  never reach it by design: the extension takes them out before the
  preview; every model forbids other keys, the shapes are patterns, and
  `scrub` replaces what still looks like an email or a phone in every
  free text. The body is read in chunks and refused past `BODY_MAX` (413),
  never whole. The link is http or https with no sign-in and no fragment,
  and its query keeps only the params that name the posting
  (`schemas/fill_reports.py` POSTING_PARAMS), each an id.
  **Admins** are the emails or account ids on `WORKIT_ADMINS`
  (`app/config.py`; `deps.get_admin`, 403 to anyone else): there is no
  admin role in the database. They list (`GET /admin/fill-reports`, newest
  first, `?job_system=&status=&engine_version=&signature=`), see them
  grouped (KAN-478: `GET /admin/fill-report-groups`, one line per
  `signature`, "<job system>:<field kind>:<error>" of the first field that
  went wrong, else the first marked one as `Marked`, stored on the row by
  `schemas/fill_reports.py`'s `signature_of`, migration `b2d4f6a8c013`,
  with its count and engine versions), read, triage (`PATCH`, status new /
  triaged / fixed and a note) and export a report: `GET
  /admin/fill-reports/{id}/brief` is the Markdown fix brief
  (`services/fill_brief.py`, format in `../docs/fill-reports.md`;
  `tests/fixtures/fill_brief.md` is a golden copy, so a format change
  updates both), `.../fixture` the form's HTML as a text/plain download
  (never served as HTML: it is an employer page's markup). `uv run python
  -m app.scripts.fill_report <id>` (or `--latest`) writes the brief, the
  fixture, its question set and the report to `fill-reports/` (gitignored)
  and names the engine commit the report's engine version was built from.
  Tests: `tests/test_fill_reports.py`, `tests/test_fill_report_briefs.py`,
  `tests/test_fill_report_groups.py`.
  **Admin alerts** (KAN-478, `services/fill_report_alerts.py`, run by
  `app/scripts/send_fill_report_alerts.py` hourly from the job alerts' EC2
  crontab, migration `c5e7a9b1d024`): a group (signature) none of whose
  reports an alert has named (`alerted_at`) emails the emails on
  `WORKIT_ADMINS` through `services/email.py`, at most once an hour, then
  stamps its reports. No admin's send accepted (no IAM role, SES sandbox
  refusing an unverified address) stamps nothing, so the next run retries.
  The migration stamps the reports already stored. Links use `WEB_URL`.
  Tests: `tests/test_fill_report_alerts.py`.
  **Daily caps per account** (KAN-478, `services/daily_caps.py`, table
  `daily_counts`, migration `bafdca0d9501`): 30 fix reports, 50 job
  system requests and 2,000 fill events (KAN-476) a UTC day
  (`FILL_REPORT_DAILY_CAP`, `JOB_SYSTEM_REQUEST_DAILY_CAP`,
  `FILL_EVENT_DAILY_CAP`); the next is a 429 whose sentence the
  extension shows. `take_daily` runs after the body is validated (a 422
  costs nothing) and is one upsert that goes up only under the cap, so
  concurrent requests can't slip past it. A new capped write adds a
  `Capped` kind, its `<kind>_daily_cap` setting and its sentence.
  Tests: `tests/test_daily_caps.py`.
- **Fill numbers** (KAN-476, decided in KAN-454; `routers/fill_events.py`
  over `queries/fill_events.py`, table `fill_events`, migration
  `a7f3c9e1d476`): after every fill, single or batch, the extension sends
  `POST /fill-events` with the job system, the engine's and the
  extension's versions, `mode`, the field counts (`fields`, `filled`,
  `guessed`, `needs_you`, `failed`), the error names with a count each
  (fix reports' `ErrorName`) and `duration_ms`; optionally `step` (int) and
  `final_step` (bool), which Workday's one event per step carries (migration
  `d6f8b0c2e135`), and `skipped_by_choice`, the fields left blank because
  their category is switched off (not in `needs_you`). **Never a value, an answer
  or a link**: every part is a pattern, a count or a listed name, and any
  other key is 422. The row names no account; each account sends at most
  `FILL_EVENT_DAILY_CAP` (2,000) a UTC day through `take_daily` (the
  `fill_event` kind; 429 past it, which the extension drops).
  It is on for every student; the extension's settings have the opt-out.
  **Kept 90 days**: KAN-482's daily purge deletes older rows
  (`services/retention.py` RETENTION's `fill_events` rule). Admins read
  `GET /admin/fill-health?days=&engine_version=`: per job system per day
  (Eastern, below), fills (a Workday walk once: events with `final_step` false don't
  count), `clean_share` (pages, i.e. events, with no failed field),
  `needs_you_rate` (needs-you fields over all fields less those skipped by
  choice) and the top 3 error names, plus the
  period's engine versions for the filter. A job system that breaks shows
  as its `clean_share` dropping that day. Tests: `tests/test_fill_events.py`.
- **Resume reading for admins** (KAN-953, `routers/resume_reading.py` over
  `queries/resume_readings.py`'s `reading_health`): `GET
  /admin/resume-reading?days=` behind `get_admin`, as `/admin/fill-health`.
  For the last `days` days (Eastern, below), today included, it answers the reading
  log's rows as counts: per day by reader, why the parser's reading was
  saved (most first), the model readings' median time, each model that
  replied with its readings, median time and tokens, today's AI readings
  against the day's limit (the pool row of `ai_usage_counters` for
  `parsing`, and `ai_daily_pool * ai_parsing_share`), and the newest 50
  readings. **Nothing of a student but the account id leaves it**: the log
  holds no resume text, and the test checks the answer for the student's
  name and email. **It keeps no answer in memory** (the scraper's route
  does): the log is small and every period is its own read, since a median
  cannot be cut from a longer period's answer. **A model's cost is its
  tokens at `MODEL_PRICES`** (`Settings.prices`: JSON, a model's name to
  its input and output dollars a million tokens; `docs/secrets.md`), null
  for a model with no price: WorkIt's free tiers charge nothing, so the
  page shows what the same readings would cost on a paid plan. A value
  that is not that JSON is no prices, never an error. A new API setting
  also joins `FORWARDED` in `cloudflare/src/index.ts`, or the container
  never sees it. **`accuracy` is the newest run in
  `data/reading_scores.json`** (`services/reading_scores.py`): a committed
  record of the scoring runs the team keeps (KAN-900's
  `app.scripts.reading_score`), totals only, so a run on real resumes is
  safe to commit. A file, not a table, because a score belongs to the code
  it scored: a new one reaches the page when its change deploys. The first
  run was copied in by hand from KAN-900's notes; the scoring command does
  not write the file yet (KAN-954). Tests:
  `tests/test_resume_reading_health.py`.
- **Every admin read counts Eastern days** (2026-12-11, the user's call,
  in place of UTC; `queries/admin_days.py`): a day starts at midnight in
  New York, `America/New_York`, so "today" on an admin page is the team's
  today. A read groups by `admin_days.day_of(column)` (on `timestamptz`
  columns only: a column without a zone would be read as Eastern) and
  starts a period at `admin_days.period_start(days, now)`, midnight
  counted back by date, so a clock change moves no day's start. **The
  students' daily limits keep their UTC day** (`services/usage.py`,
  `services/daily_caps.py`): a read that shows a limit's count (Resume
  Reading's and AI Usage's AI readings today) reads it on
  `admin_days.limit_day(now)`, and the pages say the limit resets at
  7 PM ET (8 PM in summer). Moving the limits to Eastern days too would
  make "today" mean one thing to students and admins; that is still open.
  `app.scripts.reading_report` (`readings_by_day`) still counts UTC days.
  Tests: `tests/test_admin_days.py`.
- **AI use for admins** (KAN-439, `routers/ai_usage.py` over
  `queries/ai_usage.py`): `GET /admin/ai-usage?days=` (1 to 90, 14 by
  default) behind `get_admin`, as `/admin/fill-health`. It answers the
  period's calls per day by feature, each feature's and each model's calls,
  tokens and cost (`MODEL_PRICES`, as Resume Reading), each model's limits
  now, the 100 heaviest accounts (`ACCOUNTS`) and today's AI readings
  against their pool (`ai_usage_counters`' `parsing` pool row, the one
  feature limit a student meets today). **It reads the AI call log**
  (`ai_calls` and `ai_model_limits`, migration `cbc1516aedd3`;
  `app/models/CLAUDE.md`), which records every try at a model the
  deployed API makes:
  - **Only the deployed API and the scheduled import record**
    (`RECORD_AI_CALLS`, off by default; `cloudflare/wrangler.jsonc`'s vars
    and `scrape.yml` turn it on). A laptop's API writes to the production
    database too (`../docs/secrets.md`), so with the log on everywhere a
    teammate testing Tailor 30 times showed as 30 students' Tailor calls
    (2026-12-12, before it shipped). A laptop's calls on the same key are
    still in Groq's own limits, never in WorkIt's counts.
  - **Scout's `LLM` reports each try** (`../scout/CLAUDE.md`, "Each try is
    reported"), and `services/models.py` hands it `services/ai_calls.py`'s
    `record` for all three sizes, so **a call site only names its feature**
    (`feature="tailor"` on `complete_json`, `complete_schema` or `stream`).
    A new model feature names itself, or its calls show as Other on the
    page; the names are the page's keys (`frontend/src/lib/ai-usage.ts`).
    The feed import's and a company job's keyword passes go through
    `keywords.read`, so they count as `keywords` with no account. A company
    job's pass runs as the save's background task, in the request's
    context, so `_fill_keywords` clears `signed_in` first: it named the
    member who saved.
  - **The account comes from `signed_in`**, a ContextVar that
    `deps.get_current_account` sets, since a model call sits several calls
    under its route and passing the account down would touch each layer. A
    route that reads only the token (`get_signed_in_applicant_id`) or a
    script records no account.
  - **The recorder writes in a session of its own and never fails the
    call**: a try comes in the middle of a route's transaction, which the
    record must neither commit nor be rolled back with, and a write that
    fails or takes past `WRITE_SECONDS` (3) is logged and dropped. So the
    API deploys safely before the migration (its calls go uncounted), but
    the page's read fails until the migration is applied: apply it first.
  - **A call is a try**: a model that refuses and the next one in the chain
    that answers are two calls, each on its own model's row, counted as
    answered, refused (a 429, the provider's limit) or failed. Only an
    answer has tokens.
  - **A deleted account's calls stay in the totals with no account**:
    Delete Account calls `services/ai_calls.forget_account` before it
    deletes the auth user, which moves the account's rows onto the rows
    with no account (`queries/ai_calls.fold_account`, one upsert) and
    deletes its own. Without it the cascade took them, and a past week's
    totals dropped when a student left. It never stops the deletion; on a
    failure, or an account deleted in Supabase's dashboard, the cascade
    takes them as before.
  - **Limits**: Groq sends `x-ratelimit-*` on every answer (requests a day,
    tokens a minute, and when each is full again), kept as sent in
    `ai_model_limits` with the time read; a limit whose reset time has
    passed is full again (`from_headers`). Gemini sends none, so
    `MODEL_LIMITS` (`Settings.daily_limits`, `../docs/secrets.md`) gives
    its requests a day and the zone its day starts in, and the page counts
    its calls since that zone's midnight from `ai_calls`, which is kept by
    the hour for this (`day_bounds`, tested on both clock changes).
    **Never write a limit into `MODEL_LIMITS` that AI Studio's page does
    not show**: the page would say a model has room it lacks. A laptop or
    an Apply checkout on the same key is not in WorkIt's count; Groq's own
    numbers include it.
  **A developer is matched as the retention purge matches one**
  (`DESKTOP_APP_DEVELOPERS`, by lower-cased email or account id) and marked
  on their account row. **Nothing of a student but the account id leaves
  it**, and the test checks the answer for a name and an email. Every sum
  is cast to `BigInteger` (`_sum`): Postgres sums a bigint as a numeric,
  which reached `_cost` as a `Decimal` and failed against a float. The
  answer is kept 10 minutes per `days` (`KEEP_SECONDS`, `forget()`), as
  every admin read since Scrape Health. **Not recorded:** embeddings (no
  chat model) and WorkIt Auto Apply's own calls from a Developer checkout
  with `ask_model: claude`. The Model route's cap still counts in
  `model_usage`; `ai_calls` only shows its calls as `mac`. Tests:
  `tests/test_ai_usage_admin.py`, `tests/test_ai_calls.py`.
- **The scraper's health for admins** (KAN-879, `routers/scrape_health.py`
  over `queries/scrape_health.py`): `GET /admin/scrape-health?days=`
  behind `get_admin`, as `/admin/fill-health`. It answers the enabled
  boards now (all, failing, resting and stale),
  the backlog (tasks pending and claimed, and the oldest pending one's
  time: a worker that stopped leaves its tasks pending, which no finished
  read shows), the enabled boards per hiring system with how many were
  ever read,
  per day (Eastern, below) per hiring system the board reads done and failed with
  their mean seconds and the jobs first seen, up to 25 failing boards
  with their last error, and the window's failed reads by reason
  (`error_groups`: the error's text before its first ": ", with the
  boards and reads that failed for it and the newest read as an example).
  **Group failed reads by the reason, never the whole error**: the text
  after it holds one board's values ("oversized: 5123 listings"), so each
  board would be its own group. **The reasons list holds boards the
  failing list lacks**: a failed publish marks its task failed but never
  calls `record_failure` (`worker._checkpoint_board`), so on 2026-11-15 the
  page showed 2 failing boards while 90 reads had failed, 88 for one
  cause. **The page prints `scraper_tasks.error` as it is stored**, so
  `_sanitize_error` (`scraper/tasks.py`) is the only guard: it masks
  credential-like `key=value` pairs (quoted too, and the token after
  `Bearer`) and a URL's password. A new shape of secret gets a case in
  `tests/test_scrape_worker.py` first. **An answer field no page reads
  is removed**: `open_jobs` counted over all of `job_postings` on every
  fill for a caption that was gone (2026-11-23). **It reads only the worker's own tables**
  (`scraper_schedules`, `scraper_tasks`, `job_sources`) and
  `job_postings`: no new table, no migration, and the worker writes
  nothing for it. A board is failing when `consecutive_failures` is above
  0, and stale when unread for `STALE_AFTER` (2 days) or never read.
  **The answer is kept in memory for 10 minutes per `days`**
  (`KEEP_SECONDS`, per process; `forget()` for tests), with `read_at`, so
  many opens cost one read: `job_postings` is costly to read whole. Every
  admin read added later is kept the same way, and gets no Refresh.
  `last_import_at` is the newest `job_postings.updated_at`, the trace of
  the scheduled feed import (`scrape.yml`), which the worker has not
  replaced yet: **delete it and the page's line when the worker takes
  over.**
  **Still open:** `scraper_tasks` has no retention rule, so the days it
  can show are as many as the table holds. Tests:
  `tests/test_scrape_health.py`.
- **Job system requests from the extension's popup** (KAN-369,
  `routers/job_system_requests.py`, table `job_system_requests`, migration
  `d8a3f5c1e7b2`): `POST /job-system-requests {"host"}` stores the host of
  a job page WorkIt can't fill when the student presses Request this job
  system. Only a bare lower-case host name is taken (any other key, a
  scheme, port or path is 422); the row names no account, though sending
  needs a sign-in. The team ranks the next job systems with `SELECT host,
  count(*) FROM job_system_requests GROUP BY host`; nothing reads it in the
  app. Tests: `tests/test_job_system_requests.py`.
- **The uninstall survey** (KAN-471, `routers/uninstall_answers.py`, table
  `uninstall_answers`, migration `4403f420a47c`): removing the extension
  opens the webapp's `/uninstalled`, whose one question goes to `POST
  /uninstall-answers {"reason", "detail"?, "version"?}`. **The one write
  route with no sign-in**, so it is capped twice: `PER_SENDER_PER_DAY` per
  sender (the address the webapp's server forwards as `x-workit-client-ip`,
  counted in memory as a hash and never stored; per process, and a direct
  caller can set the header) and `PER_DAY` for everyone, counted in the
  table, the bound that always holds. 429 past either. The row names no
  account or address; a reason the CHECK doesn't list is 422 first. The
  team reads `SELECT reason, count(*) FROM uninstall_answers GROUP BY
  reason`. Tests: `tests/test_uninstall_answers.py`.
- **The per-job-system off switch** (KAN-467, `routers/extension_config.py`,
  table `disabled_job_systems`, migration `a7c3e9d1f467`): when a job
  system's markup changes and fills break, an admin turns it off with `PUT
  /admin/disabled-job-systems/{job_system}` (the Fill engine's id,
  `hosts.py` `JOB_SYSTEMS`; any other is 422) and on again with `DELETE`,
  both behind `get_admin` (`WORKIT_ADMINS`, as fix reports). `GET
  /extension/config` is public and answers `{"disabled_job_systems":
  [{"job_system", "name", "link_pattern"}]}`; the extension reads it every 15
  minutes and fills none of them, with no Store release. `link_pattern`
  (`hosts.py`) is for a client with a link and no engine: WorkIt Auto Apply's
  Find jobs, which offers none of their jobs. The list lives in the database,
  not in config: the backend's small settings are env vars
  (`app/config.py`), but changing one needs a redeploy
  (Infisical's `workit-prod/api`), and an admin must flip this in minutes. The queue
  reads the same list: the matches (`JobFilters.disabled_job_systems`, by
  `FORM_URL`, so a job board's posting naming a Workday form counts as
  Workday's) and `queue_applications` leave those postings out, and an Auto
  Apply click on one is 404 "WorkIt can't fill Workday right now. Try this
  job again later." Applications already queued stay; the extension's tab
  for one needs the student. The Jobs page's Auto Apply button still shows.
  Each system's link pattern is `hosts.py` `SYSTEM_URL_PATTERNS`, written
  for Python's re and Postgres's `~*` alike (the Greenhouse one uses a
  negative lookahead, which both take). Tests:
  `tests/test_job_system_off.py`.
- **The Rules table, one job system at a time** (KAN-756,
  `routers/extension_rules.py` over `queries/rules.py`,
  `services/rules_table.py` and `services/rules_watermark.py`, tables
  `rules_tokens` and `rules_fetches`, migration `b3d8e6f1a756`): the Fill
  engine's per-job-system selectors, wordings and patterns plus its answer
  rules (KAN-745), served after sign-in instead of shipped. The router's
  docstring is the contract. **Source of truth is the engine**: its build
  writes `bundledRules()` to the submodule's `dist/rules-table.json`, which
  this API reads at start (`RULES_TABLE_PATH`) and the image copies at the
  same path; never a copy here, which would drift. Without the submodule the
  app starts and both routes answer 503. Nothing here names the table's
  version or fields beyond `answers` and `systems`, so the engine's next
  schema version is a submodule bump. Since engine v0.3.35 (schema version 2,
  KAN-755) a site's data also holds its field-kind maps (`kinds`) and
  timeouts (`timeouts`), and the engine takes a served site only whole
  (every name, or `{}`, which it then refuses to fill): the cut keeps the
  site whole, and the watermark touches only strings and patterns. **Two steps**: `POST
  /extension/rules/token {"url"}` names the job system from the posting's
  link (`hosts.py` `job_system_of`; a host on none, or a system the table
  lacks, is 422) and answers a site token, kept only as its sha256 and good
  for `RULES_TOKEN_MINUTES` (5) for that account and job system; `GET
  /extension/rules` with `X-WorkIt-Site-Token` (and the account's Bearer)
  answers the table `loadRules` takes, cut to that one site, and logs the
  fetch (account, site, time) in `rules_fetches`. Stored tokens, not signed
  ones, because this API signs no token (Auth). **Capped** per account a UTC
  day (`RULES_TOKEN_DAILY_CAP`, `RULES_FETCH_DAILY_CAP`, 400 each).
  **Watermarked per account**: the order of a CSS selector list's parts,
  one never-matching `[data-v-<10 hex>]` part per site, and equivalent regex
  spellings (` ` or `[ ]`, `\d` or `[0-9]`, `\s+` or `\s{1,}` outside a
  class), each chosen by a hash of the account id, so the engine fills the
  same. Only strings every part of which reads as a selector are touched,
  and the engine must use those only whole (a test reads its source for
  that, and lists the engine's own whole-selector helpers: `$$`, `deep`,
  `first`, Lever's `shown`; a new helper fails it until added there). `uv run python -m app.scripts.trace_rules_leak <table.json>` names
  the account a leaked table was served to, from the fetch log's accounts,
  and prints its fetch history (KAN-772).
  **Anomaly report** (KAN-772, `services/rules_anomalies.py`, admins only:
  `GET /admin/rules-anomalies?days=` and `app.scripts.rules_anomalies`):
  flags accounts that fetch many job systems in a short window, fetch far
  more than they fill (the account's `fill_event` daily counts, since
  `fill_events` names no account), fetch at timer-like gaps, or reach the
  daily cap on several days. Thresholds are the `RULES_ANOMALY_*` settings
  in `app/config.py`. Whole UTC days, at most 30 (`daily_counts` is kept
  30). A flag is a lead to read, never a block.
  **Plain data only**: never encrypted, encoded, step lists or expressions
  (the Chrome Web Store's line). Tokens are purged after a day, fetches
  after 90 (`services/retention.py`). Tests:
  `tests/test_extension_rules.py`, `tests/test_rules_anomalies.py`,
  `tests/test_rules_watermark.py` (the engine's round trip on watermarked
  tables, with Node and the submodule).
- **Save to WorkIt by a page's link** (KAN-401, `POST /jobs/saved-by-link`
  in `routers/applications.py`, `queries/applications.py`
  `listed_job_by_link`): the extension's toolbar popup on a site it can't
  fill saves the feed's listed job whose apply link is the page, the exact
  link first, else **the same Greenhouse job in any link form** (KAN-526,
  `greenhouse_job`: boards. or job-boards. host, the `embed/job_app?for=&token=`
  form, a company page's `?gh_jid=`; Greenhouse job ids are unique across
  boards, so the id alone decides, as the Fill engine's `jobOf` does), else
  the same link without scheme, `www.`, query, fragment and trailing
  slash, in any case (KAN-542; SQL `_bare_link`, no index: the feed is
  small; `bare_link` is the same rule in Python), **but only
  when exactly one listed job has that bare link** (KAN-424): many postings
  carry their id only in the query (36 Waymo jobs share
  `careers.withwaymo.com/jobs`), and taking the first saved a different job
  with no error. A page no listed job links to is a 404; it never makes a
  posting. **`POST /jobs/listed-by-link`** (KAN-424) is the same lookup
  with the student's stage (`application_stage_of`) and writes nothing:
  the extension's Track on WorkIt asks it before it offers to track, then
  saves with `POST /jobs/{id}/saved` and marks the submit with `POST
  /jobs/{id}/applied`. It is a POST so the page's link travels in the body;
  a GET under `/jobs/` would also meet jobs.py's `/{job_id}` first, since
  that router is included first. Tests: `tests/test_saved_jobs.py`.
  **Apply adds a job by its link with `track_only`** (KAN-542, `POST
  /jobs/added-by-link`, `../docs/adr/0008-unlisted-job-postings.md`):
  Apply's writes and the Tracker Sheet import put a job on the student's
  Applications Tracker by its link, through the route the extension's Write
  with Claude uses (KAN-515), with `"track_only": true`. The listed job by
  the rules above, else a scraped job no feed lists (an added one, or one
  the feed closed: `job_with_link`, the same three rules), else a new
  **added job** (`add_job`: `added_by_student`, published, only company,
  title and link, plus its logo sources: `services/added_logos.py` copies
  `company_domain` and `company_logo_url` from a scraped posting of the
  same company, whole name, case aside, else reads the employer's
  registered domain and favicon from a link on its own site; a hiring
  system's, job board's or other vendor's host gives none, or the card
  drew initials for every job Apply recorded; tests
  `tests/test_added_logos.py`). A job read with neither source (one added
  before) takes its own site's at read, in the applications list
  (`auto_apply/queries._with_own_site_logo`); migration `b3e7a1c9d452`
  copies the catalog's into the added jobs from before, once. `track_only` takes any web link, not only a form auto
  apply fills; a closed job gets the application and stays closed, as it
  is (never reopened or retitled); and the application is saved unless one
  exists (`track`), where Write with Claude moves it to needs_you. New jobs
  count against `ADDED_JOB_DAILY_CAP` either way. **Each student sees their
  own company and title on an added job**: the application keeps the text
  the student typed (`job_applications.company_name`, `title`), and the
  tracker list shows it through `postings.typed_text` while the job is an
  added one (`ADDED`). A second student on the same link never sees the
  first student's text. A new query that shows a student's applications
  must use `typed_text` too. No feed reads an added job: `LISTED` leaves
  it out of the Jobs page, search, Scout and every `postings.listed`
  caller. Status `unlisted` is unused (models/CLAUDE.md). Tests:
  `tests/test_added_jobs.py`, `tests/test_unlisted_postings.py`. A Sent
  resume (`services/sent_resumes.py`) and `mark_applied` take an open
  posting or one `postings.tracked_by` the student (KAN-544): a scraped
  posting they have an application on, added or closed by the feed since.
  Tests: `tests/test_sent_resumes.py` (`-k "added or closed_after"`). The
  file Apply attached becomes a Sent resume as it is (`send_file`, `POST
  .../sent-resumes/file`: a base64 PDF, stored once per content at
  `<applicant_id>/sent/<sha256>.pdf`; `../docs/sent_resume.md`, flow 6a).
  **Apply's stages** (KAN-544): the stage PUT (`routers/tracker.py`,
  `queries/tracker.py` `set_stage`) also takes needs_you (an Apply Handoff,
  a missing fact or a held application), but only on an application that
  is not applied. It never takes queued (422): queued is the batch apply
  queue, and the extension would fill the application. Not applied: an applied or later one answers 409
  (`AlreadyApplied`) and keeps its stage, so Apply never moves a record
  back. Tests: `tests/test_tracker.py`.
- **What each application sent** (W11, `routers/sent_applications.py`,
  table `sent_applications`, `models/applications.py`'s
  `Sent_Application`): WorkIt Auto Apply's applied write keeps each
  question and the answer it filled and read back (`ai` on one AI wrote;
  never a password, PIN or SSN answer), so no Record of it stays on the
  student's Mac, and the application's page shows it under What You Sent.
  `PUT .../applications/{job_id}/sent` only for an application applied or
  later (409), **once per application** (409 again, which the app reads as
  kept: a write it sent again after WorkIt took it) and at most
  `sent_application_daily_cap` a day (100, 429), since `form_questions`
  keeps every new question's words for good and a loop of new questions
  would grow it without end; `GET` the same; deleted with the application
  (its foreign key cascades). The words go in sorted, so two sends adding
  the same new words never deadlock. A table of its own, not a column, so a Tracker list never
  reads the answers. **Kept small:** each question's words once for every
  application (`form_questions`, unique by md5, so "Email" and every question
  of a posting many students apply to are one row), and each answer as
  `[question id, answer, 1 when AI wrote it]`, never key names. On the Fill
  engine's 25 saved forms that is 2.4 KB an application at the median, from
  4.1 KB; option lists (up to 110 KB a form) are never kept. Words no
  application names any more stay (shortcut: a clean-up job if the table
  ever matters). Tests: `tests/test_sent_applications.py`.
- **A student's writing samples and style card** (KAN-384) are
  `queries/writing.py`, behind `routers/writing_samples.py` (the student's
  add, replace, remove, and their own words for the card or its delete,
  `PUT` and `DELETE /applicants/{id}/style-card`, W11) and the connector's
  tools (their Claude reads the samples and saves the card). A card needs
  a sample, from either writer. Tests: `tests/test_writing_samples.py`.
- **The connector is an MCP server inside this API** (`app/connector/`,
  KAN-377): the official MCP SDK at
  `/mcp`, with WorkIt as its own OAuth server (`connector/oauth.py`; the
  SDK's endpoints at the root, `/authorize`, `/token`, `/register`,
  `/revoke`, `/.well-known/...`, added path by path, never a catch-all
  mount). Only Claude's own callbacks register (`oauth.CLAUDE_CALLBACKS`;
  loopback only with `connector_loopback_redirects`), so no other page can
  pose as Claude on the consent page. It answers only inside the app's lifespan, so its tests run
  `app.router.lifespan_context(app)` (`tests/test_connector.py`, which
  signs in with the SDK's own client as Claude does). Its tokens reach
  `/mcp` only. Whether a student added it is `GET
  /applicants/{id}/connector` (`oauth.added`: a live refresh token; KAN-387,
  for the extension's add-Claude step; `tests/test_connector_added.py`), and
  the student's Disconnect is `DELETE` on it (`oauth.disconnect`: every
  token and approved sign-in of theirs deleted, so `/mcp` refuses at once). **Its tools are layer 3** (`connector/tools.py`): the
  student comes from the token (`connector/account.py` `current_student`,
  the one dependency every tool module uses), each tool calls one
  layer-2 step (`next_to_write`, `save_answers`; the style card's two tools,
  `connector/style.py`, read and write `queries/writing.py`), and a refusal is a
  `ToolError` with the reason. **A chat is the `chat` value Claude passes
  back** (KAN-381): the server keeps no session, so the per-chat cap
  (`connector_chat_cap`) counts the job ids in that value, and a new chat
  (no value) resumes at the oldest unanswered application. **A change to
  the prompt or the cap is checked by a person's blind read, never an AI
  judge** (KAN-386, `app.scripts.ship_check`): it runs the prompt through
  `claude -p` on the user's own login against the tools' real code with a
  stub in place of the database, then shows the connector's answers against
  another writer's, and a chat's first against its fifth, with the writer
  hidden. The question set, both answer sets and the picks hold a student's
  facts, so they live outside this public repo; only the script is here.
  **Writing rules go in the MCP prompt
  (`connector/prompt.py`), never in a tool's description**, name no
  student, and never list banned words (that primes a model; the save
  checks them, KAN-380), and nothing on this path calls a model. **Every tool takes a title and explicit annotations** (KAN-383, Anthropic's directory refuses a tool without them): `readOnlyHint=True` on a read, so Claude runs it without asking; only `save_*` tools write, each saying `destructiveHint`; `openWorldHint=False` on all. A test lists the tools and checks each one, so a new tool without them fails. **Company
  briefs are shared by every student** (KAN-382, `auto_apply/briefs.py`,
  tools in `connector/briefs.py`; `GET /jobs/{id}/company`, KAN-519, shows
  them on the job page's Company tab, with no sign-in, since they are public
  facts): a fact is kept only if WorkIt finds its
  quote on its page, so **every page a brief cites is read through
  `services/page_fetch.py`**, never a bare `httpx` call: the URL comes from
  outside, and the fetcher is what refuses internal addresses, other
  hosts, redirects off them and oversized pages. Tests swap
  `briefs.fetch_page` for a fake; nothing in the suite reads the web.
  **The brief comes before the essays** (as in Apply): while an
  application with a question in words has a company whose brief is
  missing or over 30 days old and not held back (`briefs.needs_research`),
  `get_next_application` answers `research_first` with the company and no
  application; a choice-only application still goes out.
  `get_research_task`, given the same `chat`, puts that held application
  first (`briefs.research_task(skip=)`), so it names the company
  `research_first` named, not an older application's. Tests get every
  company as researched (an autouse fixture in `tests/conftest.py`);
  mark a test `research_gate` to keep the real rule, and stub
  `needs_research` with the other brief calls wherever they are stubbed
  (`scripts/ship_check.py`).
  **Every written question has a Question type** (KAN-369, Apply's
  essay writer made general): `auto_apply/question_types.py` classifies a
  question into one of 15 types or `general`, and each type's guide is a
  file in `auto_apply/type_guides/` whose front matter code reads (its
  summary, company link, default length, match patterns and slots) and
  whose body is guidance `get_next_application` hands out as data (each
  question its type and default length, `guides` by type). A question's
  help text (`written_answers.description`, what the form shows under the
  label, which the tab sends as it sends `max_length`) goes out with it,
  is read with the label to classify it, and a length it states replaces
  the type's default; the prompt holds the stated-limit rules (a word
  limit 75-95%, a sentence range its top, a character cap 80-95%). A guide names
  no student and lists no banned word; change its slots and the save's
  plan check changes with them. Tests: `tests/test_question_types.py`.
  **Every saved answer passes the checks in code first**
  (`app/auto_apply/checks.py`, KAN-380; pure, `tests/test_answer_checks.py`):
  machine-made words, a run copied from the student's writing samples, a
  number not in the bank, posting or question, another application's
  company, a sentence over 30 words, a placeholder, the form's own
  limit (the Fill engine reads it from the live form; the tab sends it as
  `max_length`), and Apply's editor checks (how it was written, talk of
  the posting, time counted from today, signposts, more than 2 numbers,
  low-level detail, a course credited). Each reason says what to change.
  Apply's holds, in WorkIt: an answer needing the student's input is left
  out by their Claude (the row stays Needs you); a high-stakes one
  (`checks.high_stakes`) is saved and filled, and `save_answers` names it
  in `read_first` for the student to read before Submit. `save_answers` refuses the whole save with every failing
  answer's reasons, so nothing failing reaches a tab. **Then the truth
  check flags, never refuses** (`app/auto_apply/truth.py`, KAN-748; pure,
  `tests/test_truth_check.py`). It reads each saved answer in words,
  Claude's or a paste. It finds the claims that none of the student's facts
  hold: numbers, names of tools and employers, a month or season, and
  outcomes such as "went into use". An outcome counts only from a fact
  about the same project or role (KAN-750): the project the sentence (or
  the one before it, or the plan's story) names. The bank goes in one
  entry per text under a "## title, organization" heading
  (`written.bank_facts`). The student's facts are their bank, profile and
  own answers. The posting, brief and question can also give a number or
  a name. WorkIt saves such an answer as written and flags it in
  the tab (`review.flag_claims`, kept as `answer_review.truth`). The flag
  names the claims and marks the first one's sentence. It holds until the
  answer changes or the student keeps it. The pre-submit review's own flag
  shows first. An answer of their Claude's with such claims never enters
  the student's Answer bank. Plain
  code only: judgment stays with their Claude's claim check and the
  pre-submit review. **`apply-agent/src/apply/truth.py` is a byte-for-byte
  copy** that Apply's tests compare: change this one, then copy it there.
  **No saved answer is
  filled without passing that form's checks**: when a tab sends the form's
  own limit (`ask_questions`; a question read early had none), each saved
  answer of their Claude's is checked again and a failing one dropped
  (`queries.drop_written`) for their Claude to write again. **Later forms
  reuse an answer only through the student's Answer bank** (W11,
  `app/auto_apply/answer_bank.py`; models/CLAUDE.md, "The Answer bank"),
  never from `written_answers` directly. A save puts an answer there only
  for a choice or a field the tab never sent (a question in words the tab
  sent may be an essay, which the row can't tell: the extension sends no
  essay marker) and only past the one rule for what enters the bank,
  which only the server runs, at the save and not at the read: no question about the
  company or role, and no company of the student's applications (the
  form's own included; their own places excepted) named in the question
  or a text answer, and no follow-up of another question
  (`checks.FOLLOW_UP`). A model's text also goes in only when the
  student's own data holds what it states, checked with no posting
  (`answer_bank._unsupported`: `checks.problems` and the truth check,
  plain code), and names no company WorkIt knows
  (`answer_bank.companies_named`), flagged `review` for the student.
  WorkIt Auto Apply's PATCH names its form by `job_id` (a WorkIt job, whose
  company the server reads itself), else by the `company` it holds for the
  posting, and learns the bank's version from `GET
  /apply-app/usage`, which it asks before each Application. The companies WorkIt knows (`queries.fetch_company_names`)
  never include an added job's company: one student typed it (KAN-515,
  KAN-542). So the whole bank fits every form: `GET .../answer-bank`
  answers all of it, with its version as the ETag (304 for the version
  the reader holds). **The student's own words win** (KAN-379): the
  student's words in a tab (`PUT .../answers`, `own` true: written into a
  field WorkIt didn't fill, or replacing what it filled) set the row's
  `own`, which their Claude's later save never overwrites, and go in the
  bank unflagged, unchecked by the checks meant for their Claude's text;
  in the bank too their Claude's answer never replaces the student's. An
  edit of an answer WorkIt filled (`own` false) stays not own, passes the
  same checks as their Claude's save, and goes in the bank flagged. Undo
  (`DELETE .../answers`) takes the answer out of the bank too. The
  extension plans every form with the bank, so a saved question never
  reaches their Claude. Seam-2 tests:
  `tests/test_connector_saved_answers.py`, `tests/test_answer_bank.py`. Seam-2 tests:
  `tests/test_connector_checks.py`. The writing samples are KAN-384's;
  until then `pipeline.writing_samples` holds none. **Which job postings it takes is
  one list, `app/auto_apply/hosts.py`** (every hiring system the Fill engine fills, KAN-370): the matches
  and `queue_applications` require its SQL form (`AUTO_APPLY_SUPPORTED` in
  `queries/jobs/filters.py`) and `JobListing.auto_apply` its Python form,
  which the Jobs page reads to show the button. One pattern serves both, so
  they agree; the Python form is tested against URLs, the SQL form only by
  the SQL it sends (on 2026-10-17 the two agreed on all 13,308 listed jobs
  in the dev database). A job board's posting (`JOB_BOARDS`, KAN-376) is
  taken only through the employer's form its text names: `FORM_URL` reads
  it in SQL, the listing carries it as `form_url`, and `auto_apply` checks
  that form (`tests/test_job_board_links.py`).
  matching: `app/services/matching/CLAUDE.md`. Resume PDFs (LaTeX through
  Tectonic): `app/services/resume_render/CLAUDE.md`. A service that reads or
  writes rows (the experience bank, `services/bank.py`) takes the caller's
  session, flushes and never commits, so the router owns the transaction and
  one request can make many changes atomically (an import saving many
  entries).
- **A resume-local skill is not in the bank** (`docs/tailor_resume.md`):
  `load_bank` leaves out every skill a built resume owns
  (`bank_skills.built_resume_id`) unless the caller names that resume in
  `local_to`. Every reader of one built resume names it: `load_view` (the
  PDF, Word, LaTeX, keyword match, Fit, sent resumes), the choices PATCH,
  the editor assistant, Tailor's built source, Generate's duplicate check
  (all resumes), and `GET /bank?built_resume_id=` (the editor page).
  Nothing else does, so Scout, the recommender, Generate and the
  Experiences view never see one. `add_local_skill` writes one and leaves
  the bank's embedding alone. Tests: `tests/test_tailor.py`, "Resume-local
  skills".
- **The bank's skills are in the student's order** (KAN-816,
  `bank_skills.position`): `load_bank` sorts by it (`SKILL_ORDER`), then a
  skill never ordered by group and name, as all were before, then the id.
  The Experiences page's Skills dialog sets it through `PUT
  .../skills/order` (`order_skills`): the skills a pick shows, each with
  its group, so a rename, a merge and a move are one call; they take the
  places they held among all the bank's skills, so a pick's order never
  moves another resume's skills, and every bank skill is then numbered.
  A skill added by hand after that goes last (`add_skill`); a reading's
  stay unnumbered, after the ordered ones. Generate positions a new
  resume's skills in the bank's order (`all_chosen`), so it prints the
  student's group order; existing resumes keep their own choice rows.
  Tests: `tests/test_bank.py`, "the student's order of skills".
- **The experience bank is written only through `services/bank.py`.** It
  holds the ownership scoping, the duplicate check and the marking of the
  bank embedding as stale, with its notify to the bank job, on every entry,
  bullet or skill change (KAN-726); a route or script that writes `bank_*`
  rows itself leaves the recommender on an old embedding for good. Schema rationale: `../docs/resume.md`, "The experience bank".
  Clear All (KAN-352) is `delete_entries` / `delete_skills`: all or none,
  a 404 when any id is not the applicant's, and the same cascades as one
  delete (bullets, built resumes' choice rows), in one statement.
- **The recommender and Scout read the bank, never an uploaded resume**
  (KAN-212). `GET /jobs/recommended` scores against the bank and its
  embedding (`app/services/matching/CLAUDE.md`); Scout's facts come from
  the bank's API shape (`routers/bank.py`'s `bank_response`) through
  `workit_scout.facts`. An uploaded resume only feeds import.
- **A job's match score comes from `score_jobs`**, the same path everywhere.
  `GET /jobs` enriches each listing with `match` and `highlights` when the
  viewer is a signed-in applicant with a non-empty bank (KAN-309);
  `GET /jobs/recommended` uses `fetch_recommended` (which calls `score_jobs`);
  the Applications page's cards (KAN-256) get theirs through
  `GET .../applications?scored=true`, which narrows it with
  `JobFilters.job_ids`. Home's `GET /jobs/recommended/{id}/home` scores
  its three lists in one `score_job_sets` pass and keeps the result per
  applicant (`queries/jobs/home.py`, KAN-425). `GET /jobs/recommended`
  keeps each applicant's scored list per filters too, so Load More and
  Back read it (`queries/jobs/kept.py`, KAN-915), and the Tracker's and
  the queue's scored reads keep each job's score (`kept.SCORES`,
  2026-12-03: the desktop app's queue read took 2 s, every time) while the
  bank and the postings stay as they were, so a read scores only the jobs
  it has none for; a job's score is its own, so scoring a few gives each
  the number a longer list does. Auto apply's matches score fresh. Each
  pass picks its 500 candidates from the HNSW index over
  the job vectors and reads only those rows (`app/services/matching/CLAUDE.md`,
  Candidates). One scoring path, one number per job.
- **A feed page picks its rows before it reads them** (KAN-916,
  `queries/jobs/listings.py` `listing_page`): the page's ids by
  `posted_at`, then `LISTING_COLUMNS` for those rows only. `FORM_URL` runs
  regular expressions on every row it is computed for, and in one query
  Postgres computed it for all 41,000 listed jobs before the sort cut them
  to a page: 1.2 s a page against 0.14 s (2026-11-18). A query that lists
  jobs and selects `LISTING_COLUMNS` picks its rows first the same way, or
  narrows them by an indexed WHERE before `FORM_URL` runs.
  `job_postings_feed_idx` (`f45841235b98`) is the feed's order over the
  listed jobs; its WHERE spells out `LISTED`, and a test holds the two
  together, since Postgres uses a partial index only for a query whose
  WHERE implies it. With it a page reads about 51 index rows, the Auto
  Apply Supported filter included (0.8 ms on 65,000 rows locally).
- **The filter row's options are kept per process** (KAN-916,
  `queries/jobs/kept_options.py`): `GET /jobs/facets` and `GET
  /jobs/locations` answer from memory until the newest
  `job_postings.updated_at` moves (read at most once a minute, from
  `job_postings_updated_at_idx`) or an hour passes. The Jobs page asked for both on every filter change and every
  search, 1.6 to 2.0 s and 0.8 to 6.7 s on production, and Next's
  `revalidate` never kept them, since production's Next has no data cache
  (`frontend/CLAUDE.md`, Deployment). A count that changes without moving
  `updated_at` (a hand edit in the dashboard) shows within the hour. Route
  tests that stand in a fetch patch `kept_options.feed_version` and call
  `kept_options.forget()` (`tests/test_jobs.py`'s `no_database`).
- **A student reaches only the postings the Jobs page lists**
  (`services/postings.py`'s `LISTED`: published and scraped). Tailor (run
  and its match), the keyword match and Apply load a posting through
  `postings.listed`, so a company's draft or a closed posting answers 404
  and its text never reaches a model. The one exception: a tailored
  resume's keyword match against its own posting, which still works after
  the posting closes. A route that loads a `Job_Post` by id alone skips
  this check. A job a student added (KAN-515) is never listed: only the
  tracker, `POST /jobs/{id}/applied` and a Sent resume reach it, for the
  students with an application on it, and so does a scraped job the feed
  closed after they tracked it (`postings.reachable`, KAN-544). So the
  panel's resume switch on an added job works. **A closed posting's
  description stays readable to the students who track it** (KAN-1163):
  `GET /applicants/{id}/applications/{job_id}` returns it, with what it
  asks for (`requirements`, KAN-1162), and the list leaves both out. The application page said it was gone while
  `job_postings` still held it, for 77 of 79 closed postings on
  2026-12-25.
- **Identity fields load through `app/services/identity.py`**
  (`load_identity`), for Scout's model seam and the bank embedding alike.
  A resume's header prints them from `built_resumes.load_header_identity`
  (`resume_render.HeaderIdentity`): display, never model input, so the
  two names stay apart.
- **Custom sections** (KAN-498, `../docs/custom_sections.md`) are
  `routers/bank.py`'s `/sections` routes over `services/bank.py`
  (`create_section`, `rename_section`, `delete_section`), owned as entries
  are, and their entries are ordinary `POST .../entries` with section
  `custom` and `custom_section_id`. A section answers `SectionError` (409)
  at five for its owner or a name it holds. `GET /bank` sends `sections`
  with each one's `resume_ids` (the owning upload, then the built resumes
  that show one of its entries). The view groups them by name
  (`resume_view.custom_key`), the page prints them by
  `resume_render.printed_order`, Fit cuts them first, and import makes a
  Lines section for each heading the parser keeps (`ParsedResume.others`)
  and each extra section the AI reading returns as `custom` (2026-12-01;
  a parser section of the same heading adds nothing,
  `bank_import._same_heading`), at most five. An import stamps
  each section it makes with `clock_timestamp()`: under `now()`, the
  transaction's start, one import's sections tied and the bank listed them
  in a random order. Intake refuses `custom` (422). Tests:
  `tests/test_custom_sections.py`.
- **An upload fills the bank** (KAN-240, `../docs/adr/0003-upload-fills-the-experience-bank.md`).
  `POST .../resumes` extracts `raw_text`, reads it (`services/resume_reading.py`:
  the model first, the heuristic parser behind it; below) and writes it with
  `services/bank.py`'s `import_upload`, in the same transaction as the
  resume row: if the commit fails, nothing is kept and the Storage file is
  removed. The reading is stored nowhere else (`parsed_json` is
  gone). The response's `bank` says what went in (`found`,
  `entries_added`, `skills_added`) and who read it (`read_by`). A reading
  never fails an upload: a parser crash reads as nothing.
- **Each upload owns its entries and skills; uploads never merge** (ADR
  0005, `../docs/bank_by_resume.md`). `import_upload` deletes what the
  upload owns (`bank_entries.resume_id`, `bank_skills.resume_id`), then
  writes the whole reading as the upload's own, with no `find_duplicate`
  across resumes: the same job on two uploads is two rows, and Generate,
  Tailor's ranking, Scout and the recommender read both (accepted).
  **Generate shows one copy of each** (`built_resumes.base_choices`, pure,
  tested without a database): a second entry by `copy_key` and a second
  skill by name (`bank.skill_key`, ignoring case and the spaces around
  it, KAN-504) get a hidden choice row. With both skills shown the page
  printed "Python" twice, Fit cut both, and Cut From Resume listed it
  twice. Resumes generated before it still show both copies; the editor's
  Experiences picker takes both off with one untick and puts one back
  (`frontend/CLAUDE.md`). A
  re-read replaces, so the student's edits to that upload's entries and
  their places on built resumes go, with no warning. Deleting an upload
  deletes its rows (cascade). Upload flushes the `Resume` row first (the
  rows point at it). An item with no owner was made by the student, by
  intake or by Tailor's "Have you used X?" (removed). Add (`POST .../experiences/entries`
  and `.../skills`) takes `?resume_id=`: an upload owns the new item, a
  built resume gets a shown choice row; its duplicate check and the skill
  name index (`NULLS NOT DISTINCT`) look at one owner only. `GET /bank`
  sends each item's `resume_ids` (the owner, then the built resumes that
  show it, `load_holdings`) and `resumes`; other `bank_response` callers
  (Scout) send none. Tests: `tests/test_bank_import.py`, "owners" and
  "Add under a resume pick".
- **Every upload screen reads a resume before saving it** (KAN-372, ADR
  0006; every screen since KAN-895). `POST .../resumes/preview` runs
  upload's read (`_extract`, then `read_upload`) and writes nothing but the
  AI use and its row in the reading log (KAN-898): no Storage file, no
  resume row, no bank row. **It checks for a
  duplicate first** (KAN-895) and answers one with no entries and no
  reading: a file already uploaded is never saved, so reading it spent the
  day's AI reading on nothing. `?replacing=<resume_id>` (the student's own
  upload, else 404) previews Import Updated Resume: that row's own text is
  no duplicate, as the PUT's check skips it. Onboarding confirms with the
  normal upload plus `?replace=matching`, which also deletes the other uploads' entries and
  skills the reading matches (`bank.upload_matches`: section, title and
  organization, or a skill's name, ignoring case; never an entry with no
  owner), so a newer resume leaves one copy. The preview lists those rows
  beside each item, and the resume's lines no field of the reading holds
  (`not_saved`, KAN-897, `services/not_saved.py`: the header block and
  headings never), which the confirm never sends back. **The confirm sends the preview's reading back**
  (KAN-732, ADR 0007): the form field `reading` (`ConfirmedReading`, 422
  when it is not one), as the student edited it there (an entry changed or
  left out), which the upload saves, each entry checked as an
  Add is, without reading the file again; a second reading would be a
  second AI use, and at the daily limit of 1 it would give the confirm the
  parser's reading instead of what the student checked. **Every other
  upload screen confirms the same way without `replace=matching`**
  (KAN-895: the Resumes page, the resume picker's Upload Resume): it sends
  `reading` and `removed_skills` and keeps ADR 0005's no-merge rule.
  Tests: `tests/test_bank_import.py`, "the parse preview and its confirm",
  "every upload screen previews first" and "reading with the model".
- **Import Again** is `POST /applicants/{id}/bank/import`: the same read on
  a stored upload, replacing what it owns, from intake's Use One I
  Uploaded, the Jobs page's empty-bank card and the Experiences view's
  prompt for an upload that owns nothing. **It reads the upload's file
  again** (`_text_again`: `stored_files.read`, then `text_extraction.extract`),
  so a resume uploaded before a fix to extraction or the parser gets the
  fix, and keeps that text with its hash (KAN-809). The hash stays empty when another upload
  of the student holds it (the hash is unique per student), and the
  stored text stands when Storage fails or the file is gone: Import Again
  never fails over Storage. Tests reach no bucket (conftest's
  `_storage_down`). **It saves with no review, on purpose** (KAN-895):
  every way in that the app shows reads an upload that owns nothing (the
  Experiences view's prompt) or a student whose bank is empty (the Jobs
  page's card, which then opens Experiences on that upload), so it
  replaces no edits, and the student lands where every entry is in view
  and editable with the review's own rows and form. A review would need a
  preview of the stored file (a second route) and a `reading` on this one;
  add both before a screen offers Import Again on an upload that owns
  entries.
- **Import Updated Resume** is `PUT /applicants/{id}/resumes/{resume_id}`
  with a file, from an upload's row on the Resumes view: a newer version replaces the row's
  file and is read as an upload is, replacing what the upload owned. The row keeps its id and
  primary star, and its `created_at` becomes now, the upload date the row
  shows. The file goes to a new Storage path: a sent resume may point at the
  old one, and a sent resume's file never changes, so the old file goes only
  when `file_in_use` says no row needs it. A failed commit removes the new
  file and leaves the row as it was. **It takes `reading` and
  `removed_skills` as upload does** (KAN-895): the resume picker previews
  the new file with `?replacing=` this row, the student checks it, and the
  PUT saves that reading without a second AI reading; `reading` is checked
  before anything is frozen, stored or written (422 leaves the row as it
  was). Tests: `tests/test_bank_import.py`.
- **Rename** is `PATCH /applicants/{id}/resumes/{resume_id}` with
  `{"name"}` (KAN-268). It writes `original_filename`, the name every
  screen shows and a DOCX downloads under, so it adds the stored file's
  extension when the name lacks it: without it a renamed DOCX downloads
  as a file no program opens. There is no separate name column, so Import
  Updated Resume names the row after the new file again. Tests:
  `tests/test_bank_import.py`.
- **The model reads every upload first, the parser behind it** (KAN-732,
  `../docs/adr/0007-ai-reads-every-upload-with-the-parser-behind-it.md`;
  it reverses ADR 0003's "only when the student asks"). Upload, the
  preview, Import Updated Resume and Import Again all read through
  `services/resume_reading.py`'s `read_upload`, on the default model size:
  while the student has a `PARSING` use left today (cap 1, 10% of the
  pool), `bank_import.read_resume` asks the model, checks every field it
  wrote against the resume's text (`_backed`), and takes project links,
  the words of any bullet the seam put a placeholder in
  (`with_own_wording`) from the parser's reading, and a project's link
  from the file's links behind its words (KAN-896), then combines the two
  entry by entry (`with_parsers_reading`: what the model left out comes
  from the parser, and the model's value wins where both have one); the merge rules are
  in `app/utils/CLAUDE.md`, "The model reads first". It saves the parser's reading when no use is
  left, the model fails or runs past `MODEL_WAIT_SECONDS` (20; each model
  in the chain gets `MODEL_TRY_SECONDS`, 10, then the next is asked; a long
  resume gets 3.5 s a thousand characters, up to 30 s a model,
  `extra_seconds`), its reply
  fails the schema, or the text backs none of its entries. Only a model
  reading counts a use, committed with the bank writes (the preview
  commits it alone). No 429 and no 503: the limit and a failure both mean
  the parser. **Every reading adds a row to the reading log** (KAN-898,
  `resume_readings`, `app/models/CLAUDE.md`): `read_upload` writes the
  route, the reader, the reason `read_resume` gives for saving the
  parser's reading (`Reading.reason`), the time, the counts and the model's
  fields the check dropped (`checked_drafts`, `unbacked_skills`), the model
  that replied and its tokens (KAN-955: `complete_json`'s `answered`,
  through `Reading.model`, `input_tokens` and `output_tokens`), never the
  text, with the use, so a failed save keeps neither; the reason changes
  nothing the reading saves. `app.scripts.reading_report` counts them by
  day, reader and reason (KAN-806 needs those numbers). Tests:
  `tests/test_resume_readings.py`. **Every test gets an unreachable model** (`tests/conftest.py`'s
  `_model_down`) unless it installs its own: without it, a test's upload
  asked the real model the root `.env` names. The prompt and checks are in
  `services/bank_import.py`; the rules are in `app/utils/CLAUDE.md`, "The
  model reads first". Tests: `tests/test_bank_import.py` (the upload's
  writes, the merge, Import Again, no identity data or contact block in the
  prompt, a failed reply saves the parser's reading and counts nothing, the
  check against the text, the cap and the share, the confirm's one reading).
  Tailor's one-time read of an upload that owns nothing, and a frozen sent
  resume's snapshot, still read with the parser alone.
- **Uploads from before KAN-240 are not backfilled.** Their facts reach the
  bank only when the student clicks Import Again; the Jobs page's empty-bank
  card offers it in one click.
- **Every resume feature reads the built resume view**
  (`app/services/resume_view.py`, KAN-207): one pure function from the bank
  and a built resume's choices to what the resume shows. The PDF, the Word
  file, Tailor, the sent resume's hash and the editor read that shape; a rule
  about what shows goes there, never into one reader. Built resumes are
  written only through `services/built_resumes.py`. Its `touch` sets a
  resume's `updated_at`, the Resumes page's "Last edited" (KAN-258), because
  a write to a choice row leaves the resume's own row as it was:
  `write_choices` and `update_choices` call it, and any new write to a
  resume's choices goes through them or calls it too.
- **An editor edit is two requests side by side: a render that reads no
  database and a save that only writes** (KAN-391). `POST
  .../built-resumes/{rid}/render` (`EditRender`: a typed `line`, or choice
  `changes`, and the editor's copy, `source`) makes the edit in memory to
  the copy (`services/resume_copy.py`; `bank.edit_entry`,
  `built_resumes.apply_choices`, the header) and compiles it, with **no
  database at all**: the copy is required and carries the last render's
  template and file name, and the token is checked by its signature alone
  (`deps.token_applicant`, no profile row read). No ownership check of the
  path's resume is needed, since nothing of it is read and the PDF prints
  only what the student sent; `test_a_typed_line_renders_from_the_copy_with_no_database_and_names_its_compile_time` refuses
  every session to hold it. It saves nothing. It compiles with one TeX
  pass and no PDF outline (`bookmarks=False`, KAN-919;
  `app/services/resume_render/CLAUDE.md`): the page is the same, and the
  compile is most of an edit's wait in production; `GET .../render?bookmarks=false`
  does the same for the editor's first page (KAN-1061), and both answer
  the compile's time as `Server-Timing`. It answers
  what the edit changed in the copy (`choices`, `entry`; the header is
  `render.identity`), so the browser never parses typed text. `PUT
  .../lines` saves a typed line with no read first and never renders:
  `services/resume_lines.py` (pure) decides what it changes, then one
  statement per kind writes it with ownership in its WHERE: a bullet
  through `built_resumes.type_wording` (`_TYPE_WORDING`, one CTE: the
  local variant made, rewritten or, for the original typed back, deleted,
  the row pointed at it and the resume touched; answers `variant_id`), an
  entry field through `bank.write_entry` (checked whole against the
  copy's entry, read only when no copy is sent, and only the fields the
  edit names written, even when the copy already holds that value: the
  copy can predate a save still on its way, and an old value typed back
  over that save matched the copy and was dropped, so the page showed it
  and the database kept the save before; the embedding is cleared in the
  same statement), a header field as one `UPDATE ... RETURNING` (answers
  `profile`). `type_wording` and `update_choices`'s `_type_wording` must
  agree. Choice changes save through `PATCH .../choices`
  (`built_resumes.save_choices`): moves, hides, shows, toggles and wording
  switches on items that already have a row are one statement
  (`_WRITE_CHOICES`, with the row-less bullets a changed entry brings, as
  `update_choices` makes them); a change that finds no row, or types
  wording, falls back to `update_choices`, which reads and refuses. The
  editor asks `?read_back=false` (204), so the save reads nothing back.
  An empty save still checks the resume is the applicant's: without it,
  the read-back answered another student's choices. **The copy shapes only the PDF sent back** and the
  whole-entry check: every write checks ownership in the database, and
  downloads, Apply and sent resumes never read a copy. Every render
  answers the header it printed (`identity`), which the editor sends back
  in its copy, since the browser does not hold the contact email or the
  citizenship answer. `apply_choices` mirrors `update_choices`
  field for field, new rows and all; change one and the other together,
  or the PDF shows what was not saved.
  `test_the_pdf_built_in_memory_matches_the_saved_resume` checks them
  against each other.
  The rules for typed text (a GPA is a number, the label typed back is
  dropped, a link gets `https://`) live there and nowhere in the browser:
  until KAN-391 `model.ts` held them, and a GPA it could not read was
  dropped without a word; now both routes answer 422 with the reason.
  Tests: `tests/test_resume_lines.py` and the KAN-391 part of
  `tests/test_resume_editor.py`.
- **The editor writes a resume's choices in one PATCH**
  (`.../built-resumes/{rid}/choices`, KAN-218): hide, show, move (the
  client renumbers the siblings), the GPA and coursework toggles, typed
  wording and a wording switch, all saved together. Every id is checked
  against the applicant's bank first (404, nothing written). A tray item
  with no row gets one at the end of its siblings, and an entry brings its
  row-less bullets. Typed wording is the resume's one local variant
  (`bank_bullet_variants.built_resume_id`); typing the original back
  deletes it; another resume's local variant is never offered. Fit to One
  Page is `POST .../fit` (`fit_to_one_page`; the design is
  `docs/cut_to_one_page.md`, the code `services/fit_page.py`). It reads
  the resume once, cuts it in memory and saves every cut together at the
  end, so a failed render saves nothing; each render gets a second try
  first (`FIT_RENDER_TRIES` in the router), since one failed compile
  would otherwise throw away the whole run. The order: bullets down to two
  per entry, then to one, section by section (Awards, Certifications,
  Leadership, Projects, Experience), then whole entries (Leadership,
  Projects, Experience), with Skills, Awards and Certifications, and
  Education on schedules opened by the share of those entries cut, and at
  the last the floors (one skill line, one job, one school) too, so it
  always reaches one page. **The editor fits without it** (KAN-584): `POST
  .../fit/plan` takes the editor's copy and the measure of the PDF it shows
  (every render answers `points`, `area` and `shrinks` beside the boxes)
  and answers one cycle's cuts (`fit_page.next_cuts`), compiling nothing
  and reading only the resume's row and its posting; the editor renders
  and saves them as any hide. `POST .../fit` stays for an editor whose API
  sends no measure. Each change either one answers carries only the fields
  it sets: `variant_id: null` means a
  switch to the bank's wording, and the plan's first build, which sent
  every unset field as null, had its hides refused by the render (422).
  The plan answers with `response_model_exclude_none`; `/fit` drops nulls
  from `undo` only (`FitResponse`'s serializer), since its render must keep
  null page settings such as `body_size`, which the route-wide flag dropped
  (CI, 2026-11-03). A cut never leaves an entry with no bullets:
  the cut of an entry's last bullet takes the entry (the last school
  keeps its bullet instead). A tailored resume is cut by its posting's rank
  (`fit_scores`: `tailor.rank_shown` on the wording the resume shows, and
  skill levels by whole word); any other by position. Each cut is checked
  against the last render by subtraction (`Page.fits`), and a render
  confirms: about two renders, three when a prediction runs a line
  hopeful. Two things learned measuring it: the distance between two
  items' tops varies (a tall character pushes a line 1.7 pt lower), so a
  height is measured to the next item's top, not guessed from its box;
  and TeX squeezes the glue between list items (about 2 pt a bullet)
  rather than break the document's last page, so the check counts each
  item's shrink, which the markers record (`Rendered.shrinks`). Without
  the shrink it cut 2 to 4 bullets too many. The view always lists the
  sections in `SECTIONS` order and the student can drag the page's
  (`PageSettings.section_order`), so `Page` sorts them by where the boxes
  landed: reading the view's first entry as the page's top counted
  everything above Education twice, 68 cuts where 23 were needed. Undo
  sends the response's
  `undo` body. Tests: `tests/test_fit_page.py` (the plan, the check, and
  real renders: two renders, at most one cut too many),
  `tests/test_resume_editor.py`.
- **Only a send is a sent resume; a download keeps nothing** (KAN-267).
  The editor's Download takes `GET .../built-resumes/{rid}/render` (the PDF,
  base64, with its `file_name`), `.../docx` or `.../tex` (the PDF's LaTeX
  source) and stores nothing. Every
  download was kept as a sent resume (KAN-208) until then, PDF or Word,
  which filled the bucket with files no employer saw. **Apply** (KAN-220)
  is `POST /applicants/{id}/sent-resumes` with `job_posting_id`, now
  required (422 without it), and exactly one of `built_resume_id` or
  `uploaded_resume_id` (422 otherwise; 404 for a posting the Jobs page does
  not list). Sends are PDFs only: `format` went with the Word downloads,
  and Word sent resumes kept before stay as they are.
- **A sent resume's file is a snapshot or a stored file** (KAN-267,
  `../docs/sent_resume.md`; `services/sent_resumes.py` has the rules). A
  built resume's send hashes the view, template and header text first (a
  repeat for the same built resume and posting returns the last sent
  resume), renders the PDF once for the student, and keeps what it is made
  from as a `built` snapshot (`resume_snapshots`, gzipped JSON, about 2 KB;
  one per content, shared across postings). **Nothing goes to Storage**,
  so a failed commit has no file to clean up. An uploaded resume's send
  points at the upload's own file until **Import Updated Resume or the
  delete freezes it** (`freeze_upload`, before the row loses its file, in
  the same commit): its text, parsed, becomes an `upload` snapshot with
  the text itself, and the file goes. A file with no text, or one the
  parser reads nothing from, stays a file. Opening a snapshot renders it
  again (about 0.3 s; 503 without Tectonic), answered as `data` (base64);
  a stored file as a 5-minute `url`. `rebuilt` (no content hash, a
  snapshot) marks an upload's, which is approximate. The service flushes,
  never commits. **A stored file is removed only when `file_in_use` says
  no row needs it**, and a snapshot only when no sent resume does
  (`delete_sent`; its foreign key is RESTRICT).
- **Generate streams its steps** (KAN-444): `POST .../built-resumes/stream`
  runs the JSON route's Generate (`built_resumes.generate_steps`, which
  both read) as NDJSON, `checking` before the duplicate check and `saving`
  before the writes, then `done` with the resume once committed, or
  `error` with the JSON route's status and message (409 and the resume it
  matches). Like Tailor's stream it opens its own session. Generate reads
  the bank once, every resume's own skills included, and takes those out
  for the new one, and a new resume's choice rows are not deleted or
  touched first: 16 statements, from 25, each a round trip to Supabase.
  **The bank's order breaks every tie by id** (`load_bank`): Generate shows
  the first copy of a skill two uploads hold, and the duplicate check
  compares ids, so with ties left to Postgres a second Generate could show
  the other copy and pass as new (found on the test account, 2026-11-10).
  Tests: `tests/test_built_resumes.py`.
- **A duplicate resume is refused** (KAN-267, `../docs/sent_resume.md`),
  409 `{"detail": {"message": "Duplicate Resume found: <name>", ...}}`
  with nothing written. **Upload and Import Updated Resume** compare
  `resumes.text_hash` (`routers/resumes.py`'s `text_hash`: sha256 of
  `raw_text`, NFKC, whitespace folded), so the same resume exported again
  is caught although its bytes differ; a byte hash missed that. Extraction
  runs before the Storage upload, so a refusal leaves no file, and the
  check runs before the 5-upload limit. No text, no hash, no check. The
  partial unique index `resumes_text_hash_key` catches two uploads at
  once: the loser's commit fails, it removes its file and answers the same
  409. **Changing `_extract` or `text_hash` makes stored hashes stale**: a
  re-upload of an old resume then gets through (never the reverse). So the
  links behind a file's words travel beside the text (KAN-896,
  `text_extraction.Extracted`), never in it.
  Uploads from before KAN-267 have no hash (not backfilled). **Generate**
  (`generate(..., refuse_duplicate=True)`, the route only; Tailor's own
  Generate never refuses) compares the new resume's view with every built
  resume's view built from today's bank (`same_resume`), before writing:
  a resume's content changes with every edit, so no hash is stored. The
  409 names the match (`name`), and **a student who confirms the copy
  gets it**: the Resumes page asks "You Already Have This Resume" and
  sends `allow_duplicate`, which skips the check (KAN-444). A `blank`
  Generate (onboarding's build, 2026-11-18) skips it too: it starts the
  resume with its header alone, every bank entry and skill hidden on it
  (`blank_choices`), so the editor's tour has something to add. Uploads stay
  refused: `resumes_text_hash_key` keeps one upload per text. A
  test that needs two resumes from one bank adds a skill between them
  (`tests/test_built_resumes.py`'s `_another`).
- **The resume limit is 5 uploads** (`services/built_resumes.py`'s
  `check_room`, called by upload before anything is written; 409 with the
  reason). Built resumes (base and tailored) and sent resumes do not count,
  so Generate, and Tailor's Generate, are never refused for it. Base
  resumes counted until KAN-268.
- **A student's only resume is the default** (`services/built_resumes.py`'s
  `default_if_only`): upload, Generate (Tailor's too) and both deletes call
  it, so the last resume left after a delete takes the star. With two or
  more it changes nothing. Before it, a student with one resume and no star
  click had no default, and auto apply attached nothing. **Every kind
  counts: uploaded, base and tailored.** It counted base resumes only
  until KAN-267, from before a tailored resume could be the default
  (KAN-268): a tailored resume left alone kept an empty star, and beside
  one upload the upload took the star on every add or delete
  (`tests/test_built_resumes.py`). It is not
  backfilled: an older account with one resume and no default gets it on
  its next add or delete.
- **Every model feature counts its daily uses through `app/services/usage.py`**
  (KAN-210): `uses_left` before the call (429 at 0), `count_use` only after
  it succeeds, so a failed or rejected call costs the student nothing.
  What a failure says comes from one `services/ai_messages.AIMessages`
  per route (its own spent, offline and lost lines; the mapping from
  `ScoutUnavailable` is shared). Routes under `/applicants/{id}` check the
  path with `deps.owned_applicant`, or `assert_applicant_owns` when they
  also need the account.
  `count_use` flushes and never commits, like every service: the router
  commits it with the request's other writes (Tailor's generated base
  resume, the keyword cache), and a route that forgets the commit counts
  nothing (`tests/test_usage.py`). Each
  route returns the uses left (Scout: a final `usage` NDJSON line). The limits
  are `AI_*` settings in `app/config.py`: a cap per student and a share of
  `AI_DAILY_POOL` per feature, per UTC day, defaults from the spec. The counts
  live in `ai_usage_counters` (one row per account, or the pool with a NULL
  account, per feature and day). Never count in memory: a restart or a second
  container instance resets it. Check-then-count can overshoot by one under
  concurrent requests, on purpose; it errs toward the student.
  **Only the AI reading reaches a student today** (checked 2026-12-09):
  the website hides Scout and the editor assistant (`ASK_SCOUT_LIVE`) and
  intake (`FILL_WITH_SCOUT_LIVE`), both in
  `frontend/src/components/scout/live.ts`, and no screen on main calls
  the keyword match route. Their routes, caps and counters stay, so a
  route here can look live when no student can reach it: **check those
  switches and the route's callers in `frontend/` before calling a model
  feature live.**
- **Intake** (KAN-213) is `routers/intake.py` (`POST /intake/turn`) over
  `services/intake.py`, which holds its frozen system prompt. **Hidden on
  the website since 2026-11-07** (`FILL_WITH_SCOUT_LIVE`, KAN-732): no
  screen opens it, and the route stays for its return. It uses
  Scout's model chain (`get_llm`) and `LLM.complete_json` with the bank's
  entry schema (`schemas/intake.py`'s `IntakeDraft` is `EntryCreate` with an
  optional title), and stores nothing said: the browser sends this entry's
  chat and the card, edits included, every turn. Rules, each with a test in
  `tests/test_intake.py`: at most `MAX_FOLLOW_UPS` (3) questions per entry,
  counted from the assistant lines the browser sends after the student
  first speaks (an opening question before that is not a follow-up;
  the bank page keeps its opener out of the chat it sends anyway), and a fourth question
  is replaced by a fixed wrap-up line; a reply that fails the schema, or
  drafts another section, is an `error` line and does not count; a field
  the model echoes as an identity placeholder (`[link]`) keeps the card's
  value; each turn's context says what `title` and `organization` hold in
  the section (`FIELD_MEANINGS`, matching the card's labels), because
  without it a live model put the university in Education's organization.
  The prompt also says one answer can fill several fields, with examples:
  gpt-oss-120b put all of "PennyWise, a budgeting app for my CSE 316 class"
  in the title, and asked a student who had said "I was a research
  assistant in Professor Smith's AI lab" for their title and organization.
  The test set's `title=` cases check the split.
  The context also lists the facts the section needs (`_NEEDS`) that the
  card has ("never ask about these") and lacks ("ask about these, and
  about nothing else"). `_NEEDS` is what application forms take plus what a
  resume line needs (2026-10-14): Greenhouse requires a school's degree,
  discipline and start and end months, and a job's company, title, start
  and end or "current", so "dates" means a start and an end or "present".
  No hiring system asks for a project's, club role's or award's dates, so
  intake does not; `frontend/src/app/(seeker)/experiences/sections.ts` keeps the
  same list for the bank's warnings and visits. The system prompt asks only
  the listed facts ("every other field is optional, never ask for it"):
  it used to order every section's questions as title, organization, dates,
  so a live model asked a finished project for its team. It also writes
  bullets from the first answer that says what the student did, rather
  than asking for one. Education's include the GPA, so a school imported without one gets asked
  for it. A degree said only by its level ("bachelor's") is listed as still
  missing, with a note to ask once which one (Bachelor of Science or of
  Arts) and keep it if the student does not know; `_has` still counts it,
  so the `READY` guard below ends the visit rather than asking again
  (KAN-812). The GPA is optional (`_OPTIONAL`): a card without one still counts
  as complete, so after the student declines it the `READY` guard below
  ends the visit instead of asking again. Two code
  guards back the prompt, each with a test, because the local 4B model
  ignored it: a field the card had that the reply blanks keeps the card's
  value (`_keep_filled`, the three end-date fields as one), so saving a
  visit to an imported entry cannot erase it; and when the card had every
  needed fact before the turn and still has them, the reply becomes the
  fixed `READY` line with `done`, so the model gets one turn to ask what
  came of the work and no more. The draft reads a `null` list as empty and
  a blank text field as `null` (`IntakeDraft`'s validators): Groq's
  gpt-oss-120b sent `"coursework": null` and `"organization": ""` on most
  leadership turns, and each failed the whole turn as "the wrong shape".
  For the same reason a blank list item (`"bullets": [""]`) is dropped, and
  an `end_kind` of `month` or `expected` with no `end_month` becomes no
  end: "summer 2024" got both.
  **A minor or a concentration the model writes into the major goes to its
  own field** (`_study_apart`, KAN-891, the upload's rule:
  `resume_parser.split_study`), so a school's card keeps the major alone,
  which a form's Discipline asks for.
  **The code reads a month the model drops** (`_fill_dates`, for sections
  that need dates): when the card still lacks its dates after the reply, a
  month and year in the student's latest line ("August 2023", "Aug 2025",
  "2023-08", "8/2023") fills them if the reading is unambiguous: one month
  for the one missing part (a start earlier than the end, an end not before
  the start, "expected" when it is in the future), two for both, or "still"
  or "currently" for a job still going. A lone month on an undated entry
  stays the model's to ask about, since it could be either end. When the
  code fills the dates, or the card holds them and the model's line still
  asks a date question, the line becomes the next missing fact's `_ASK`
  question, or `READY`. Groq's gpt-oss-20b, the chain's second model,
  dropped "I started in August 2023" one turn in three and asked "What
  month and year did you start?" again; it and Gemini also asked for an end
  the card already had (2026-10-14). `_fill_title` does the same for a
  role said in passing, in Experience and Leadership only ("I was a backend
  intern at Initech", "I served as the treasurer of the Robotics Club"),
  when the model leaves the title empty: a live model filled Initech and
  asked "What was your official title for that role?" (2026-10-14).
  **A line that names a bank entry fills the card from it** (`bank_match`,
  `_from_bank`): the route loads the student's bank, and when the latest
  line holds a telling word of an Experience, Projects or Leadership
  entry's title and of its organization ("the IEEE Micromouse lead" finds
  the project "Micromouse" at "Stony Brook IEEE"), that entry's
  organization, location, dates and bullets go into the card's empty
  fields, and WorkIt's line becomes "I filled in what your bank has on …"
  plus the first fact still missing. When several match, the one sharing
  the most telling words with the line wins (a tie fills nothing): "robot"
  in both "Autonomous Maze Navigation Robot" and "CNN-Powered Object
  Detection Robot" made "the autonomous maze navigation robot" a guess
  that filled nothing (2026-10-14). A
  word list (`_GENERIC`) keeps "intern" or "club" from matching alone. An
  entry whose title has no telling word never matches: a leadership entry
  titled "hi" at "Stony Brook Robotics Club" matched "for my robotics team"
  in a project's visit and put the club on the project. Copies (same
  section, title and organization, as an import saved "as new" leaves)
  match as one entry: a bank holding "Autonomous Maze Navigation Robot"
  twice filled nothing. The matched entry's bullets go in when the card had
  none before the turn, over any the model wrote that turn: speech input
  heard "Thomas Mays navigation robot", the model wrote a bullet from it,
  and that bullet kept the bank's out (2026-10-14).
  **The code matches, not the model, on purpose**: given the bank in its
  context, gpt-oss-120b copied the club and left the dates, and told to
  name the matching entry's number it never did. Code matching also keeps
  the bank out of the prompt, which matters on Groq's free tier (8,000
  tokens a minute for gpt-oss-120b).
  **The reply is NDJSON like Scout's, but not streamed token by
  token, on purpose**: the draft is one JSON object that must pass the
  schema and the section check, and a fourth question is swapped for the
  wrap-up line, all before the student reads a word. Streaming the reply
  first would show text that a rejected answer then contradicts, and lose
  the chain's failover once text has gone out. The reply is one short
  sentence, so the wait is the model's, not the stream's. **The prompt wording is still open**: tune it with
  `app.scripts.intake_test_set` against a live model, and re-run that
  script before a new endpoint joins the chain.
- **A keyword reads as a resume prints it** (`keywords.resume_case`, in
  `cached` and `_cleaned`): only a word wholly in lower case changes, and the
  match ignores case. **A skill the catalog spells keeps its spelling**
  (`skill_catalog.spelled`, the same name with the catalog's case, never
  another name for it): "numpy" is "NumPy" and "grpc" "gRPC".
- **A degree is never a keyword** (`keywords.is_degree`, in `_cleaned` and
  `match`, KAN-811): "Bachelor's Degree", "BS/MS in Computer Science" and
  "PhD" are requirements, not skills. Bare "Master" stays a skill ("Scrum
  Master"), and so does "360-degree".
- **The keyword match** (KAN-215) is `GET .../built-resumes/{rid}/keyword-match`
  over `services/keywords.py` (**no screen on main calls it**: KAN-939's
  Report does, on its own branch, and Tailor reads keywords through its own
  routes): a job posting's keywords, extracted once by
  the model and cached on the posting with a hash of its title and the
  description's job part (`job_part`), all the model read, and
  the pure count of those the built resume view shows (text and skills,
  whole words, ignoring case). **Only an extraction spends a use, and it
  counts under `TAILOR`**; a cached match is free, for every student. Tailor
  (KAN-217) reads them through the same `keywords.ensure` (the cache, else
  an extraction stored on the posting) and counts its run once, not once
  more for the extraction. Which use an extraction spends stays in each
  router. **Every extraction uses the small model** (`get_small_llm`,
  KAN-356), Tailor's included: its run routes (JSON and stream) take the
  large model for the rewrite and the small one for `keywords.ensure`, and
  its match route only the small one, so a posting's keywords
  come from one chain whichever path reads them first. Routes pass the
  model in; `ensure` never loads one, so a test's dependency override
  reaches it. **Most postings are read before any student asks** (KAN-392):
  the feed import's keyword pass (The feed import, above), and for a
  company job, a background task after a save that leaves it published
  (`company_jobs._fill_keywords`, in its own session after the response,
  so the composer never waits on a model). A draft is not read: no student
  sees it and its text keeps changing. Either failure only logs, and
  `ensure` stays the fallback. **The import and `cached` hash with one
  function, `posting_text_hash`**: both paths must use the same hash, or
  the import's cache is stale to Tailor and each extraction runs twice.
  Tests:
  `tests/test_keyword_match.py` (the cache, its clearing by the import and
  by the hash, an invalid or failed reply counts nothing, the cap, the
  import's pass and the company job's task).
- **Tailor** (KAN-217, `../docs/tailor_resume.md`) is `routers/tailor.py`
  over `services/tailor.py`. `POST .../tailor/match` gives the picked
  source's keyword match (and the posting's tailored resume, if any) for
  the student to pick the missing keywords to add, with `in_experiences`:
  the missing ones the whole bank already shows (`keywords.in_experiences`
  over `all_chosen`, the same whole-word rule as the match), which the
  keyword step groups first (KAN-587). A run (`POST
  .../tailor`) then rewrites, orders and adds those skills and **saves the
  posting's tailored resume itself, with no confirmation**. It answers
  with `edits`, each change and what it
  replaced, which the editor marks and can revert until Save; the API keeps
  no record of them. **The Tailor screen runs it streamed**, `POST
  .../tailor/stream`: the same steps (`_steps`, one generator both routes
  read) as NDJSON lines, `asking` before the model call, `generating` after
  it, then `done` or `error`. It opens its own session, since the
  request's may close once streaming starts, and runs to the first line
  before it answers, so every refusal before the model call stays an
  HTTP status. Rules, each with a test in `tests/test_tailor.py`:
  - **A run saves its job to the Tracker** (KAN-217): the
    same commit upserts a `saved` application
    (`queries/applications.keep_saved`, the Save button's insert, `ON
    CONFLICT DO NOTHING`), so the job leaves the Jobs page; a job already
    queued or applied keeps its stage, and a failed run saves no job.
    **Jobs tailored before this were backfilled** by the one-time data
    migration `b6d2e8f4a1c7` (its `BACKFILL`, tested in
    `tests/test_tailored_jobs_saved.py`): a `saved` row per tailored resume
    whose posting is still listed, dated when it was tailored, no other
    stage moved. Its downgrade does nothing: its rows match saves made
    after it.
  - **One tailored resume per posting; a second run replaces it in place**.
    The run keeps the resume's row (its id, name, star), and once the model
    has answered clears what the last run and the student's edits made
    (`tailor.clear_run`: its own skills and typed wordings) before writing
    every choice afresh; a failed run leaves it as it was. The posting's
    variants stay, since another resume may show one. A source that is the
    posting's own tailored resume answers 422: it would read the lines the
    run clears. Two first runs at once: the loser's commit fails on
    `built_resumes_applicant_posting_key` and answers 409.
  - **The student picks the source** (KAN-318): the match and the run each
    take exactly one of `built_resume_id` or `uploaded_resume_id` (422
    otherwise; 404 for one not the applicant's). A built resume gives its
    choices (and its own skills: a tailored resume can be a source). An
    upload gives the entries and skills it owns (`tailor.upload_source`,
    ADR 0005), built in memory, never saved; every other entry and skill
    waits hidden. It never reads an upload that owns something again: a
    reading replaces what it owns, which would drop those entries. One
    that owns nothing is read into the bank first. An upload the parser
    reads nothing from answers 409. The source never changes.
  - **The truth rule is one pure function**, `services/truth_rule.py`'s
    `invented` (tested directly, `tests/test_truth_rule.py`): a wording
    with a number or tool in neither its original bullet nor what the
    student has already said (`tailor.known`: the resume's skills, the
    picked missing keywords, and the posting's keywords the resume already
    shows anywhere, coursework included) is dropped and counted in
    `dropped`. A missing keyword the student did not pick is in none of
    these, so "backend" on a designer's bullet is dropped while
    "algorithms", in the resume's coursework, passes. `propose` and
    `save_variants` read one `known` list.
    Change what counts as a tool there and
    nowhere else.
  - **A run tailors only what the picked resume shows, read once as its
    view** (KAN-318): the router builds `build_view(bank, choices)` once,
    and the rank, the prompt, the handles, the changes, the keyword match
    and the record of edits all read it. So the model sees the resume the
    student sees: its shown entries and bullets in the resume's own order
    and wording, and only its shown skills. `prompt` and `propose` number
    the handles from the same view, or b3 would name two bullets. A run
    never adds an entry or bullet the resume hides, so a pick keeps its
    focus and length. `on_resume`, the bank cut to what shows, was a
    second copy of the view's rule and is gone.
  - **A keyword the student does not pick is never written in.** Picked
    skills (`skills` in the run's body; only missing keywords count, any
    other name is ignored) go on the tailored resume only, as its own
    skills (`bank_skills.built_resume_id`, `place_on`), never into the
    experience bank. The prompt numbers the resume's skills by group
    (`skill_numbers`) and lists the picked ones to place; the model answers
    a group and `after` (a number it copies, 0 for first in the group) for
    each, and `place_skills` checks each placement alone and builds the
    order (the group wins over the number; at most two new groups;
    positions come from code, never the model). A hidden bank skill that
    holds a keyword is no longer offered: it was a card per skill, two
    when two uploads owned one name.
  - **The model sees handles (b1, e1), never ids**, and no links: an
    entry's link field is left out and the seam removes identity data.
    Postgres text search (`ts_rank`, the posting's words OR'd) ranks the
    resume's bullets, and a run orders each entry's bullets by it. A
    posting with no description is read by its title, with `weak_match`.
  - **A run fits Groq's free tier** (8,000 tokens a minute for
    gpt-oss-120b, prompt and reply together): the prompt is estimated at
    four characters a token, and over `PROMPT_TOKENS` (5,000) it leaves out
    the lowest-ranked bullets, keeping every entry's line; the reply asks
    for `REPLY_TOKENS` (3,000) at most. A request a provider still finds too
    large moves down the chain (Scout's `RequestTooLarge`); a reply stopped
    at its cap is `ReplyCutOff`. Each has its own line in
    `services/ai_messages.py`. There is no cap on how many bullets the model
    rewords.
  - **A rewording must keep its bullet** (`keeps_its_bullet`): a third of
    the original's words (three letters or more; a shared start of four
    letters counts) must be in it, or it is dropped and counted in
    `dropped`. The model copies handles, and one copied wrong puts a
    rewording on another bullet; the truth rule passes it when it adds no
    number or tool.
  - **A failed run saves nothing.** The tailored resume, its variants, its
    choices and its own skills go in one commit after the model answers;
    only the posting's keyword cache, and what reading an upload wrote,
    are committed earlier, since they are not the run's.
  - **An order edit names its entry with the organization** ("Software
    Intern, Acme"), since two jobs can share a title.
  - **One run is one `TAILOR` use**, counted after the model answers; a
    keyword extraction inside the run or the match is not a second use.
    **Lifted for now (KAN-319):** the route's `uses_left` check and
    `count_use` are commented out, it answers `uses_left` as the cap, the
    Tailor screen hides its "Each run uses one of today's 2 Tailor runs"
    line, and the three cap tests in `test_tailor.py` are skipped. Restore
    them together. The keyword match in `routers/built_resumes.py` still
    spends `TAILOR` uses.
- **The editor assistant** (KAN-221) is `routers/assistant.py` (`POST
  .../built-resumes/{rid}/assistant`) over `services/assistant.py`.
  **Hidden on the website with Ask Scout** (`ASK_SCOUT_LIVE`, since
  2026-11-02): it lives in Scout's panel, so no student reaches it. The
  model only **reads** the student's message into one action (fit, hide,
  move_up, move_down, shorter, none); the editor applies it through the
  choices PATCH or Fit, so the route saves nothing but the count. **Every
  line the student reads is the service's fixed text**, never the model's,
  so the assistant cannot reword by talking. The only model text that
  reaches the student is a "Make it shorter" wording, and only when it is
  shorter than what the resume shows, `truth_rule.invented` finds
  nothing against that wording, the bank's original and the skills, and
  it holds no identity placeholder (`placeholders_in`); else the answer is
  `none`. It saves only when the student uses it (as typed
  wording). One `ASSISTANT` use per answered message (cap 10, share 10%:
  on top of the spec's four shares, which already fill the pool, so a busy
  day can overshoot the pool by that much). Tests:
  `tests/test_editor_assistant.py`.
- **The daily job-alert digest** (KAN-298) is
  `app/scripts/send_job_alerts.py`, run daily from a crontab on a
  user-managed EC2 instance, not GitHub Actions
  (`.github/workflows/job-alerts.yml` keeps no schedule of its own
  anymore — `.github/CLAUDE.md`), over `services/job_alerts.py`. It
  reuses auto apply's own matching, not a second implementation:
  `build_digest` calls `routers/jobs.py`'s `fetch_recommended` and
  `auto_apply/rules.py`'s `pick_batch` exactly as `auto_apply/pipeline.py`'s
  own `_matches` does, at the same `MIN_MATCH`/`BATCH_SIZE` (imported, not
  retyped), just without `auto_apply_only=True` — a digest links to
  WorkIt's own `/jobs/{id}` page, never `apply_url`, so it needs no
  ATS-specific knowledge. `send_job_alert` writes one `notifications` row
  (`models/CLAUDE.md`, "notifications") and sends one email through
  `services/email.py`'s `send_email` (AWS SES, the one place a provider
  swap would touch) from the same computed list — never scored twice.
  The bell's title, the email's heading and its subject count the jobs
  in one word form (`_title`): one job is "Your 1 Best Match Today",
  never "1 Best Matches" (KAN-826).
  **Authenticates via the EC2 instance's IAM role, never a stored key**:
  `aws_region`/`ses_from_email` in `config.py` are the only settings, both
  plain values, nothing to rotate — a run from anywhere without that role
  (local dev, GitHub Actions) has `send_email` log and return `False`,
  same as a bounced send. **Still open: the SES account is in its
  sandbox** (production access not yet requested; the request text is in
  `docs/email-sending.md`), so a real send to an
  address SES hasn't individually verified is rejected the same
  best-effort way. The AWS/EC2-side setup (SES identity, the IAM role,
  the instance, the crontab) is a human runbook, run by hand, not code:
  the steps are in PR #172's description, not committed here, since
  they're one-time ops setup rather than something future code changes.
  Gated by `applicant_profiles.job_alerts_enabled`, the
  Settings opt-in, default off. One applicant's failure (empty bank, a
  bounced email) is caught and counted, never stopping the run;
  `--dry-run` builds and reports every digest, writing and sending
  nothing. **The email's design** (KAN-790): a purple rounded frame with the
  student's own hand-and-handle photo above it (`_BRIEFCASE_HANDLE_PATH`,
  cropped to the hand and bracket and keyed to alpha so it reads against
  the frame or a dark-mode inbox alike — KAN-924, replacing the earlier
  hand-authored SVG placeholder once the real photo was available, then
  moved from a data URI to a hosted file the same day: Gmail strips
  `data:` images from every mail it receives, any format, same as
  Outlook.com and Yahoo, which is why the WorkIt mark beside it was
  already hosted too), a colored match-score badge (the same bands as the Jobs
  page's ring), a company logo or initial, and up to three tags: work
  style, job type, and a degree level read live from the posting's own
  description text (`_degree_label`) — WorkIt stores no such field, so
  rather than a migration, `_fetch_descriptions` pulls description text for
  just the picked batch after `build_digest` (never widening
  `LISTING_COLUMNS`, which every other `fetch_recommended` caller pays
  for). Only an explicit "degree"/"pursuing" phrase next to the level
  counts; a bare mention (a founder's bio, a lab name) is left untagged on
  purpose, since a missed tag is far cheaper than a wrong one. Tests:
  `tests/test_job_alerts.py`, `tests/test_notifications.py`,
  `tests/test_email.py`.
- **Notices to every user** (KAN-483, `services/notices.py`;
  `docs/email-sending.md` has the SES and DNS steps). `scripts/send_notice.py`
  sends one notice to every active account (applicants plus active company
  members), one message per address, paced by `--rate`; `--campaign` keys
  the send log `email_sends`, so a re-run reaches only the addresses it
  missed. A real run needs `--to` (a test list) or `--all-accounts`.
  `scripts/send_closure_notice.py` sends the one closure email. Both first
  copy SES's account suppression list into `email_suppressions`, and
  nothing (including the job-alert email) is sent to an address on it.
  Every notice link must be https on workitjobs.ai (`check_link`). Tests:
  `tests/test_notices.py`, with a fake SES.
- **The autofiller calls no model** (KAN-470): the essay-answer route
  (KAN-164) is gone. A question that needs writing is the student's own
  Claude's, through the connector, or their paste on Written Answers, on a
  batch tab and on a form they opened themselves alike
  (`auto_apply/written.py`). `tests/test_model_sizes.py` lists every route
  that asks for a model.
- **The Applications Tracker's own writes** (KAN-413,
  `../docs/email_tracker.md`) are `routers/tracker.py` over
  `queries/tracker.py`: the stage menu (`PUT .../applications/{job_id}/stage`,
  applied or later, any direction; an optional `applied_on` date sets the
  applied date to that day at 12:00 UTC, for the Tracker Sheet import,
  KAN-545) and the events (`GET .../events`, with
  `?status=proposed` for Email Updates, `POST
  .../applications/{job_id}/events`, `DELETE .../events/{event_id}` (an
  event added by hand only: one from an email stays as the Inbox's record,
  and its delete answers 404), and an
  update's `POST .../events/{event_id}/accept` and `.../dismiss`), and
  the Inbox's `GET .../emails` (every email, every status) and its
  `PUT .../emails/read` (KAN-427, Mark as Read and Unread, all or none;
  `read_at` keeps the first read, and Accept and dismiss set it too), and
  a saved job's `PUT .../applications/{job_id}/apply-by` (KAN-429, the
  student's own day to apply by, null to clear; the application list
  sends it as `apply_by` beside the posting's `closes_at`). Add Event
  takes an `ends_at` after `at` (KAN-429, the Calendar's time grid; a
  CHECK keeps it after the start and only on a timed event). An
  event moves its application forward only (`advance`, Accept too). **An
  email files itself unless it would move the stage or matched no job**
  (`needs_review`, `file_email`, the Gmail reader's entry point); a stage past
  applied still counts as applied (`dto.APPLIED_STAGES`, the models'
  CLAUDE.md). Tests: `tests/test_tracker.py`.
- **Utils** (`app/utils/`): the resume parser; `app/utils/CLAUDE.md`.
- **Scripts** (`app/scripts/`): commands run by hand,
  `uv run python -m app.scripts.<name>`.
- **`data/places.tsv`** is the location resolver's gazetteer, generated from
  GeoNames by `scripts/build_geonames.py` (CC BY 4.0). Never edit it by hand.
- **`data/schools.tsv` and `data/fields_of_study.tsv`** are the Education
  form's suggestions (2026-11-17), built by `scripts/build_education.py`: US
  schools that grant degrees from IPEDS's yearly directory (public domain,
  with their aliases, so "SBU" and "UCLA" find theirs), schools elsewhere
  from Hipo's university-domains-list (MIT license), and fields of study
  from CIP 2020 (", General" dropped, ", Other" rows left out). Re-run it
  yearly, raising `IPEDS_YEAR`; never edit them by hand.
  `services/education_lists.py` searches them for `GET /education/schools`
  and `/education/fields` (`routers/education.py`, sign-in only, eight
  suggestions best first). They only suggest: the form saves whatever the
  student types, and nothing checks a saved school or field against them.
  College Scorecard, the plan's first source, is built from the same IPEDS
  directory and needs an api.data.gov key; the directory's file needs none.
  Tests: `tests/test_education_lists.py`.
- **`data/feed.json`** is the import's default input when no local scraper run
  has written one (`config.default_scraper_feed()`; `SCRAPER_FEED` overrides).
  It must validate against `app/schemas/jobs.py`: refresh it in the same
  commit as any change there.
- **The schema notes in `../docs/`** (`resume.md`, `avatar.md`,
  `job_posting.md`, `auth.md`) are design rationale, never the source of truth
  for schema.

## Conventions

- **Routes are `async def`.** Blocking work inside an async route stalls the
  event loop for every request; blocking calls go through `asyncio.to_thread`.
- **One session per request**, through `get_session` in `app/db.py`. A shared
  session shares a transaction, and concurrent requests see each other's
  uncommitted writes.
- **Prefer SQLAlchemy Core for queries**, the ORM where object graphs help.
  Core composes the search endpoints' many optional filters cleanly. The ORM's
  lazy loading fails in async code with `MissingGreenlet`: load relationships
  explicitly with `selectinload()`.
- **Comments explain why.** A non-obvious setting gets a sentence on what
  breaks without it. Moving code to another layer moves its comments with it.
- **A PR that removes imports is checked against today's main before it
  merges.** Two PRs that each pass CI alone can break `main` together
  (one removes an import, another adds a use of it). Merge `main` into the
  branch and run `uv run ruff check .` first; F821 (undefined name) and
  F401 (unused import) catch it. Check `main` once more right before
  pressing Merge.
- **The app starts with no credentials.** `/health` works without the root
  `.env`; only `/health/db` and routes that read real data need it. That lets
  someone work on one half without the other, and makes a failure point at one
  side.
- **A screen whose data is live shows an error when this API fails, never its
  `data.ts` fixture**, which would pass made-up rows off as real. Design new
  endpoints against a screen's `data.ts` fixture shape: it becomes the fetch
  once the endpoint exists, leaving `page.tsx` untouched.

## The database

| Variable               | Used by       | Value                                               |
| ---------------------- | ------------- | --------------------------------------------------- |
| `DATABASE_URL`         | The app       | Transaction pooler, port 6543                       |
| `DIRECT_URL`           | Alembic only  | Session pooler, port 5432; DDL needs one session    |
| `SUPABASE_URL`         | Storage, Auth | Project URL; also where the JWKS lives              |
| `SUPABASE_SERVICE_KEY` | Storage, Auth | Service-role key: bypasses RLS, creates users       |

- **`.env` lives at the repo root, not in `backend/`.** `npm run env` writes
  it from Infisical (`../docs/secrets.md`, "Get your local `.env` files");
  the root `.env.example` lists its keys with no values.
- **`ENV_FILE` in `app/config.py` resolves the root path from `__file__`**,
  not the working directory. pydantic's default `env_file=".env"` would find it
  from the root and silently miss it from `backend/`, where uvicorn and alembic
  run.
- **Keep the two URLs separate.** One URL appears to work until a migration
  hangs or prepared statements fail under load. Paste Supabase's strings as
  given (`config.py` rewrites them to `postgresql+asyncpg://`), URL-encoding a
  password containing `@`, `/`, `:` or `#`; otherwise the URL parses wrong and
  the error does not say why.
- **Engine settings are not optional.** `app/db.py` sets `NullPool` (unless
  `DB_POOL_SIZE` is set; Deployment) because Supavisor already pools, and
  `statement_cache_size=0` plus `prepared_statement_cache_size=0` because the
  transaction pooler hands each statement to any free backend.
  `prepared_statement_name_func` gives each a `uuid4` name to avoid collisions
  with a pool (SQLAlchemy's advice for pgbouncer-style poolers). Both cache
  settings go in `connect_args`; passed to `create_async_engine()` they raise
  `TypeError`. `hide_parameters=True` keeps statement values out of error text
  in deployed logs (KAN-283). Debug with the SQL, never by turning it off.
- **CI runs the whole migration chain** on an empty Postgres before the
  database tests, so two heads or a broken migration fail the PR. **Still
  open:** `alembic check` (model drift) is not a CI gate yet
  (`alembic/CLAUDE.md`).

## Deployment

**Production is a Cloudflare Container** at `api.workitjobs.ai` (ADR 0004,
KAN-295): `Dockerfile` here, behind the small Worker in `cloudflare/`, on
Workers Paid. **Vercel is retired** (2026-10-29): its project (Root Directory
`backend`, the app one Vercel Function from `[tool.vercel] entrypoint` and
`vercel.json`) still builds each PR until KAN-296 deletes it, and both files
go then. A change needs to work on Cloudflare only.

- **The image builds from the repo root**, `docker build --platform
  linux/amd64 -f backend/Dockerfile -t workit-api .`, because `../scout` is a
  path dependency and a build context of `backend/` cannot reach it.
  `wrangler.jsonc` sets `image_build_context` to `../..` for the same reason.
  **Every `COPY` names its paths** (`backend/app`, `scout/workit_scout`...),
  never a whole folder: `wrangler deploy` pipes the Dockerfile on stdin
  (`-f -`), so BuildKit never reads `Dockerfile.dockerignore`, and a broad
  COPY would include the host's `.venv`. A new folder the API reads at
  runtime needs its own `COPY`. Cloudflare runs linux/amd64 only: build that
  platform on an Apple Silicon Mac. The image is about 450 MB on disk (185 MB
  compressed): the venv 188 MB, Tectonic and its cache 71 MB.
- **A `docker build` that hangs at "load metadata for ghcr.io/..." on a Mac
  is Docker Desktop's keychain credential helper.** Build with `DOCKER_CONFIG`
  pointing at a folder whose `config.json` has no `credsStore` (both images
  are public). Link that folder's `cli-plugins` and `contexts` to
  `~/.docker`'s to keep the buildx plugin.
- **The image uses the base image's Python 3.12, not a uv-managed one**
  (`UV_PYTHON_PREFERENCE=only-system`), installs with `uv sync --frozen
  --no-dev`, and starts the venv's `uvicorn` directly on :8080: `uv run`
  would re-check the lock on every cold start.
- **The image fetches Tectonic at build time** (`scripts/fetch_tectonic.py`)
  and gives `vendor/` to the non-root `api` user, so the warm cache is
  writable in place and no render copies it to `/tmp`. A build that cannot
  fetch it fails (`app/services/resume_render/CLAUDE.md`).
- **The Worker (`cloudflare/`) holds no logic.** It forwards each request to
  one of 2 instances, picked at random (as the library's `getRandom`, until
  Cloudflare ships autoscaling): the API is stateless, so any instance serves
  any request, and two let renders run side by side on `basic`'s 1/4 vCPU.
  `max_instances` in `wrangler.jsonc` is twice `INSTANCES` in `src/index.ts`:
  after a rename (below) the old containers stay awake for `sleepAfter` and
  still count, so an equal cap could refuse the new ones.
- **Both instances stay awake all the time.** A cold container made the
  next request wait 6–13 s, after each idle spell and after each deploy
  (2026-10-22). So a Cron Trigger (`triggers.crons`, every 5 minutes) runs
  the Worker's `scheduled` handler, which sends `GET /health` (no database)
  to each instance. **The interval must stay shorter than `sleepAfter`** (10
  minutes), or each instance sleeps between pings. After a deploy, the first
  ping also swaps in the new version's container (below), so a user rarely
  pays that cold start. The cost is about $15 a month for two `basic`
  instances, memory and disk billed around the clock; the team chose it over
  the waits (KAN-169). A third instance adds about $7 a month. The cron needs
  no secret.
- **The containers run in eastern North America, beside the database**
  (Supabase is us-east-1): `constraints.regions: ["ENAM"]` in
  `wrangler.jsonc`. Unconstrained, Cloudflare placed them on the West Coast
  (traffic left at LAX and PDX), each database round trip took 150 ms, and
  pages took 3–9 s (2026-10-21). A location hint on the Durable Object does
  not move its container: the two need not share a location. The Worker
  still gives the objects `locationHint: "enam"`, so the hop to the
  container stays short; a hint places an object only when it is first
  made, so changing it needs new names (now `enam-N`).
- **Secrets are Worker secrets set by CI** (`wrangler secret bulk` with
  `CLOUDFLARE_API_TOKEN`, from the `API_*` repo secrets that Infisical's
  `workit-prod/api` sync writes; `../docs/secrets.md` lists every key),
  never `wrangler.jsonc`, which is committed. The
  Worker's `Api` class copies the names in its `FORWARDED` list into the
  container's environment, skipping any the Worker lacks so the code's
  default applies. **A new setting the API reads must join `FORWARDED`**,
  and one that is no `vars` entry also gets its `API_<NAME>` line in `deploy.yml`'s
  "Set runtime secrets" step (CI checks the two match, KAN-1106), or
  the container never sees it: the connector's `CONNECTOR_*` were left out,
  so production's OAuth issuer and MCP address read `http://localhost:8000`
  and no student's Claude could sign in (KAN-377, found 2026-10-31). A public
  value (the connector's two URLs) is a `vars` entry in `wrangler.jsonc`,
  forwarded the same way; never also put its name in `workit-prod/api`,
  since a var and a secret cannot share a name. **A container keeps the environment it
  started with**, and an `Api` object that finds its container running
  attaches to it as it is, so after a secret change one instance went on
  answering with the old values (2026-10-21). `Api.fetch` therefore stores
  the Worker version (`version_metadata`) its container started under and
  destroys a container from any other version before serving: the first
  request to each instance after a deploy (usually the cron's ping) pays a
  cold start. The swap runs in
  `blockConcurrencyWhile`: `destroy()` is not a storage call, so without it a
  second request read the old version mid-swap and destroyed the container
  again. CI deploys with `npm ci && npm run deploy`
  in `cloudflare/`; `npx wrangler deploy --dry-run` there checks the config
  and builds the image without deploying. Nobody runs `wrangler login` or a
  real deploy from a laptop.
- **Production env vars:** `DATABASE_URL`, `SUPABASE_URL`,
  `SUPABASE_SERVICE_KEY`, and Scout's `SCOUT_*` (`../scout/CLAUDE.md`, "Which
  model, where"); without `SCOUT_*` every Scout reply is "offline".
  `SCOUT_ENDPOINTS_LARGE` and `SCOUT_ENDPOINTS_SMALL` are optional: unset,
  each size runs on the default chain. The
  `AI_*` usage limits are optional (defaults in `app/config.py`).
  `WORKIT_ADMINS` names who reads fill reports; unset, no one can.
  `DESKTOP_APP_DEVELOPERS` names who gets WorkIt Auto Apply's prompts
  (`/apply-app/prompt`) and who has no Usage cap (KAN-1048); unset, no one
  does.
  `TURNSTILE_SECRET_KEY` turns on signup's CAPTCHA check, and goes in only
  with the web build's `NEXT_PUBLIC_TURNSTILE_SITE_KEY`: without the site
  key the form sends no token, and every signup answers 400. Neither was
  forwarded before 2026-10-31, so production signup ran with no CAPTCHA.
  The job-alert digest's `AWS_REGION`, `SES_FROM_EMAIL` and `WEB_URL` are
  not the container's: the digest runs on EC2 (`../.github/CLAUDE.md`, Job
  alerts). **Never
  `DIRECT_URL`**: migrations run by hand, locally, and the deployed API has no
  business holding that connection. **The deployed API makes no
  embeddings** (KAN-726): its provider is the default `none`, and it reads
  the vectors the team computer stores (`app/services/matching/CLAUDE.md`).
  `workit-prod/api` must not hold `EMBEDDING_PROVIDER`: the Worker
  forwards it when set, and `gemini` there would write Gemini vectors beside
  the Qwen3 ones.
- **The bank job does not deploy on merge** (KAN-726). It runs all the
  time on the team computer (`ASGAMINGPC`) as the Task Scheduler task
  `WorkIt bank job`, as SYSTEM, from its own checkout `C:\workit-bank-job`
  on `main`: two `python.exe` processes, the venv's launcher and
  `app.scripts.embed_banks` itself. It loads its code once, at start, so a
  merge reaches it only after a person pulls and restarts it there. **When
  a change touches anything the job runs, tell the user, in the PR
  description and in the reply, to have the team pull and restart it.**
  That is `app/scripts/embed_banks.py` and what it imports
  (`services/bank.py`, `services/identity.py`, `services/matching/`,
  `models/bank.py`, `config.py`, `db.py`), `pyproject.toml` or `uv.lock`,
  and a migration on `experience_banks`. The steps, on that computer:

  ```powershell
  cd C:\workit-bank-job; git pull; cd backend
  $env:UV_PYTHON_INSTALL_DIR = 'C:\workit-bank-job\.python'; uv sync --managed-python
  ```

  then, in an admin PowerShell, stop the task, wait until it has stopped,
  and start it:

  ```powershell
  Stop-ScheduledTask 'WorkIt bank job'; while ((Get-ScheduledTask 'WorkIt bank job').State -eq 'Running') { Start-Sleep 1 }; Start-ScheduledTask 'WorkIt bank job'
  ```

  **Never stop and start it with nothing between.** On 2026-12-01
  `Stop-ScheduledTask ...; Start-ScheduledTask ...` on one line stopped the
  job and never started it: no `python.exe` ran and the log stayed silent
  until a second `Start-ScheduledTask`. A log read right after the start
  shows only the old lines, so wait a few seconds, then
  `Get-Content C:\workit-bank-job\bank-job.log -Tail 20` must show
  "Listening on bank_dirty" and a "Sweep (start)" line stamped after the
  restart, and `tasklist /FI "IMAGENAME eq python.exe"` two processes. Until then the old
  code keeps running against the new schema and API. A change that needs a
  migration first follows that migration's order; a change to the
  embedding model or its prefix clears both vector columns first
  (`docs/scraper_gh_action/plan.md`, Decision 3 and "After a merge to
  main"). The runner's scrape needs none of this: each run checks out the
  commit it runs.
- **KAN-834's migrations go on around one deploy, in two commands.**
  Its `b7e4c2a9d816` adds `answer_banks`, which the new code reads for
  every Answer bank read and save, and `d6a2f8c41e07` adds
  `sent_applications` and `form_questions` (what each application WorkIt
  Auto Apply filled sent); its `c3f9a1d27b6e` drops
  `applicant_profiles.fill_answers`, which the old code selects with every
  profile read. So no one `upgrade head` is safe: before the deploy it
  drops a column the running code reads (every signed-in request 500), and
  after it the new code runs without its table (the extension's bank reads
  and saves, the Written Answers page's saves, WorkIt Auto Apply's PATCH and
  `GET /apply-app/usage` 500). The order, once the PR has merged (never from
  its branch: `alembic/CLAUDE.md`):
  1. `uv run alembic upgrade d6a2f8c41e07` right away. It only adds two
     tables, empty until the new code writes them, so the old code never
     meets them.
  2. Let the deploy finish.
  3. The one-time save of what Apply's old sync left in `fill_answers`
     into each student's Answer bank: a script run by hand and deleted,
     never committed. Skipped, those answers are lost with the column.
  4. `uv run alembic upgrade head` for `c3f9a1d27b6e`, which sits on
     `d6a2f8c41e07`.
  `b7e4c2a9d816` sits on `b3e7a1c9d452` (the added jobs' catalog logos),
  which sits on `756dd185aedb` (the scraper's cycle leases), so step 1
  applies `main`'s migrations before it first where they are not yet
  applied. It sat on `a9d4c2e7f893` until main's scraper migrations took
  that place (2026-11-26), then on `756dd185aedb` until main's
  `b3e7a1c9d452` took that one (2026-11-27): two revisions on one parent
  made two heads each time, and `upgrade head` refused to run.
- **Apply `f45841235b98` (`job_postings_feed_idx`, KAN-916) once its PR
  has merged, never from its branch.** A revision that `main` lacks breaks
  every teammate's Alembic (`alembic/CLAUDE.md`). It follows KAN-915's
  `c48811c7e5af`, so `upgrade head` takes that one first. It only adds an
  index, so the deploy may land before or after it. Until it is applied,
  each feed page still sorts every listed job (about 50 ms in Postgres) and
  the Auto Apply Supported filter runs its regular expressions on every
  listed job (1.25 s a page).
- **The resume reading group's four migrations came to `main` ahead of
  their code** (KAN-888 to KAN-898): `74b507514e4a` (`resume_readings`,
  KAN-898), `d0f6c68dae1d` (`bank_entries.minors` and `.concentration`,
  KAN-891), `e4bac6ea0c32` (`bank_entries.link_on_title`, KAN-892) and
  `a9d4c2e7f893` (`bank_entries.organization_note`, KAN-893), one line on
  `f45841235b98`. They were applied to the shared database on 2026-11-22
  from the group's local branch, before any file was on `main`, so every
  Alembic command from `main` failed with "Can't locate revision" until
  this PR (`alembic/CLAUDE.md`, "Commit the migration in the same PR that
  applies it"). No model maps the table or the columns yet, so `alembic
  check` lists them until the group's code merges. The running code
  ignores them; `d0f6c68dae1d` also moved each minor and specialization
  out of a school's `field_of_study`, which then holds the major alone.
- **`GET /jobs` reads `job_postings`**, filled by the import on a schedule
  (`../.github/CLAUDE.md`). A deploy changes no jobs, and an empty table is an
  empty feed, not an error.
- **`5cc3189af108` (`job_applications`) goes on before the deploy that reads
  it.** Every `GET /jobs` sent with an applicant's token queries that table, so
  deploying first makes the Jobs page answer 500 for every signed-in
  applicant. The new table is unused by the running code, so applying it early
  is safe. It comes after the resume builder's `bb8c9c6dee0b`, not before: the
  shared database already held that chain when KAN-232 merged without its
  table, so this order lets `upgrade head` still create it there. A local
  database that applied `5cc3189af108` first reads the resume builder's tables
  as applied; recreate it from `upgrade head`.
- **`17ea74fa4573` (the `saved` stage, KAN-261) goes on before the deploy
  that writes it.** It only adds an enum value, so the running code never
  meets it and applying it early is safe; deployed first, every Save button
  answers 500. Applied to the shared database on 2026-10-18, with KAN-240's
  `3f7a2c9d1e84` under it, after KAN-240's deploy.
- **Apply `c785e96ac011` (KAN-275) just before the deploy that drops
  `not_ruled_out`.** It clears every saved `not_ruled_out` visa preference
  and narrows the CHECK to `sponsors`. Until the deploy, the old
  onboarding's "Hide Jobs That Rule Me Out" tile fails its save on the
  CHECK. Deployed first is worse: the new `JobPreferences` refuses a saved
  `not_ruled_out`, so every such seeker's Jobs page answers 500 until the
  migration runs.
- **`3aa342c5a064` (`job_applications.sent_resume_id`, KAN-267) goes on
  before the deploy that writes it**, after `5a6e419367b8`: the model maps
  the column, so deployed first, every application insert answers 500. It
  only adds a nullable column, a unique key and a foreign key (and fills
  the column for applied rows), so applying it early is safe. **It reached
  the shared database on 2026-10-21 before its file was committed**, by
  the shell slip `alembic/CLAUDE.md` records: until the file is on `main`,
  Alembic against the shared database fails for anyone without it.
- **Apply `5a6e419367b8` (`resume_snapshots`, KAN-267) before the deploy
  that writes it**, after `d642d93fcfbc`. The model maps
  `sent_resumes.snapshot_id`, so deployed first, every Apply and auto apply
  resume answers 500. It only adds a table, a nullable column and a CHECK
  the existing rows meet, so applying it early is safe.
- **Apply `7c2e9a4b1f63` (`bank_entry_sources`, `bank_skill_sources`,
  KAN-343) before the deploy that writes them.** The models map both
  tables, so deployed first, every upload, Import Again and `GET /bank`
  answers 500. It only adds two tables, so applying it early is safe.
- **`b9e2c4d6f8a1` drops `resumes.embedding`**, the contract half of
  KAN-212: apply it only where the code that stopped mapping the column
  (`d89a4ef`, on `main` since KAN-212) is deployed. Applied first, an older
  deploy's upload INSERT names the column and fails.
- **`89d598a1667d` (KAN-298's notifications) came to main ahead of its
  code**, with the merge revision `c4e8a2f6d1b3` joining it to
  `a7d3e5f1c2b4` (both branch off `b9e2c4d6f8a1`). It was applied to the
  shared database from KAN-298's open branch (`alembic/CLAUDE.md`, "Commit
  the migration in the same PR that applies it"), so its file came to main
  first, unchanged. KAN-298's models have since merged, so main maps
  `notifications` and `applicant_profiles.job_alerts_enabled` again and
  `alembic check` is clean of them.
- **Apply `a7d3e5f1c2b4` (the stages after applied and
  `application_events`, KAN-413) before the deploy that writes them.** It
  only adds enum values and a table, so the running code never meets
  them; deployed first, the Applications Tracker, an application's page and
  Home's numbers answer 500 for every student (they ask for the new
  stages and `GET .../events`). The Jobs page and matches keep working
  either way: their applied-job filter names only the stages before applied
  (`dto.BEFORE_APPLIED`, the models' CLAUDE.md). Merge the migration to
  `main` in its own PR first, then apply it, then test the branch.
- **Apply `d0f6c68dae1d` (`bank_entries.minors` and `.concentration`,
  KAN-891) before the deploy that maps them.** Every entry INSERT names the
  columns and every bank read selects them, so deployed first, uploads,
  Import Again, Add, the Experiences page, Generate and every resume answer
  500. It adds a list with a default, a nullable column and a CHECK, and
  moves each minor and specialization joined into a school's
  `field_of_study` out to them (the parser's rule, tested against it in
  `tests/test_minors.py`). The old code then reads the major alone and
  ignores the new columns, so applying it early is safe. **The resume
  reading group's four migrations are one line** (KAN-888 to KAN-898,
  written in parallel on `36d339a2d6b4`, chained when merged, and moved
  onto `f45841235b98`, KAN-916, when main was merged in, since two heads
  fail `upgrade head`): `74b507514e4a` (KAN-898), then this one, then
  `e4bac6ea0c32` (KAN-892), then `a9d4c2e7f893` (KAN-893). All four go to
  `main` in their own PR first, then are applied with one `uv run alembic
  upgrade head`, then the code merges.
  `models/bank.py` changed, so the bank job needs a pull and a restart
  after the merge (below); its old code ignores the columns.
- **Apply `a9d4c2e7f893` (`bank_entries.organization_note`, KAN-893)
  before the deploy that maps it.** Every entry INSERT names the column
  and every bank read selects it, so deployed first, uploads, Import
  Again, Add, the Experiences page, Generate and every resume answer 500.
  It only adds a nullable column, so applying it early is safe. It sits on
  `e4bac6ea0c32` (KAN-892), the last of the resume reading group's line
  (above). `models/bank.py` changed, so the bank job needs a pull and a
  restart after the merge (below); its old code never reads the column, so
  the order between the two is free once the migration is on.
- **Apply `f4c7a2d9b318` (`bank_entries.tools`, KAN-738) before the deploy
  that maps it.** Every entry INSERT names the column and every bank read
  selects it, so deployed first, uploads, Import Again, Add, the
  Experiences page, Generate and every resume answer 500. It only adds a
  column with a default, so applying it early is safe. It sits on
  `c9e4a1d7b498` (custom sections, KAN-498), so `upgrade head` applies that
  one first where it is not yet applied. `models/bank.py`
  changed, so the bank job needs a pull and a restart after the merge
  (below); its old code ignores the column, so the order between the two
  is free once the migration is on.
- **Apply `e4bac6ea0c32` (`bank_entries.link_on_title`, KAN-892) before
  the deploy that maps it**, for the same reason as `f4c7a2d9b318` above:
  every entry INSERT names the column and every bank read selects it, so
  deployed first, uploads, Import Again, Add, the Experiences page,
  Generate and every resume answer 500. It only adds a boolean with a
  default of false, so applying it early is safe and every resume prints
  as before. It sits on `d0f6c68dae1d` (KAN-891), in the resume reading
  group's line (above). `models/bank.py` changed, so the bank job needs a
  pull and a restart after the merge (below); its old code ignores the
  column.
- **Apply `7b59d19d13a8` (`job_applications.apply_by`) and `0d8dd3b7d8fd`
  (`application_events.ends_at`), KAN-429's two, before the deploy that
  maps them.** The models select each column with every row, so deployed
  first, the Applications Tracker, the Calendar, Home, every
  application's events and auto apply's queue answer 500. They only add a
  nullable date, a nullable timestamp and a CHECK every row meets, so
  applying them early is safe. They go to `main` in their own PR first,
  then are applied, then KAN-429 merges.
- **Apply `dc36d2d2321c` (`application_events.read_at`, KAN-427) before
  the deploy that maps it.** The model selects the column with every event
  row, so deployed first, the Inbox, the Calendar and every application's
  events answer 500. It only adds a nullable column and marks the emails
  already decided as read, so applying it early is safe. It goes to `main`
  in its own PR first, then is applied, then KAN-427 merges.
- **Apply `bd730e8ab454` (`job_postings.closed_reason`, KAN-412) as soon as
  it merges.** It only adds a nullable column and a CHECK every row meets, and
  no code maps it yet, so it is safe for every deploy. The import that writes
  it (why a scraped job closed) follows in its own PR, whose dry-run scrape
  check and every scheduled import fail on a database without it; and the
  model maps it, so a company job's insert fails there too.
- **`d9b579e66623` (`job_postings.company_domain`, KAN-442) went on before
  the code that maps it** (applied to the shared database on 2026-10-29).
  The model selects the column with every listing and the import writes it,
  so a database without it fails every `GET /jobs` and every scheduled
  import.
- **Apply `c9e4a1d7b498` (custom sections, KAN-498) before the deploy
  that maps it.** The model names `bank_entries.custom_section_id` on every
  entry insert, so deployed first, every upload, Import Again and Add entry
  answers 500, and `GET /bank` too (it reads `bank_custom_sections`). It
  only adds an enum value (`ADD VALUE`, in its own autocommit block), a
  table and a nullable column with a CHECK every row meets, so applying it
  early is safe. It sits on `06edf44926a1` (the merge of KAN-733's
  `b27f4b974d5c` and KAN-726's `e8c3f1a7b925`), so `upgrade head` applies
  those too where they are not yet applied. **Pull
  and restart the bank job right after the deploy** (Deployment, "The bank
  job does not deploy on merge"): its old code reads every entry through
  `load_bank`, and its `bank_section` has no `custom`, so once a student
  adds a custom entry, every sweep that reaches that bank fails and stale
  banks wait until the restart.
- **`8bf848bb95e5` (`applicant_preferences.custom_roles`, KAN-270) went on
  before the code that maps it** (applied to the shared database on
  2026-11-17). The model selects the column on every preferences read and
  write, so a database without it fails onboarding's Find Jobs, Settings'
  Job Preferences, My Profile's preferences and the Jobs page's first
  visit. It only adds a column with a default and a CHECK every row meets.
  It sits on `57e574a6f597` (below).
- **`57e574a6f597` renames `ai_ml_engineer` to "AI/ML Engineer"** (KAN-270,
  applied to the shared database on 2026-11-17). It changes one
  `job_roles.name` and no schema; the slug every preference, link, job tag
  and the role resolver use stays. A database without it still shows "AI
  Machine Learning Engineer", which wraps onto two lines on onboarding's
  role tile.
- **Apply `0e7b3c9d5a21` (saved filters, KAN-1104) right before the deploy
  that reads it.** It adds `saved_filters`, `saved_filter_roles` and
  `saved_filter_places` and copies each student's `applicant_preferences`
  row in as their default saved filter (`app/models/CLAUDE.md`, "Saved
  filters"). It only adds: the API before it never reads the new tables,
  and the API after it never reads the old ones. Deployed first, the new
  API finds no saved filter for anyone, so the Jobs page opens with no
  filters and Top Matches look at every job until it runs. Applied long
  before, a student who saves Job Preferences on the old API meanwhile
  loses that save, since the copy already ran. A later migration drops the
  three old tables.
- **Apply `a3c6e9f1b274` (`built_resumes.page_settings`, KAN-435) as soon as
  it merges.** It only adds a JSONB column whose default `{}` is Jake's own
  page, and no code maps it yet, so it is safe for every deploy. The Format
  menu follows in its own PR. Its model selects the column with every built
  resume, so a database without it fails every built resume route.
- **Batch apply's migrations (KAN-369, `d1a7c3e5f902` through
  `f4a8c1d6e273`) are on main ahead of their code**, so they can be applied
  before the deploy that maps them. The models map
  `applicant_profiles.location` and `experience_banks.removed_skills`, so
  deployed first, every signed-in student request answers 500. They only
  add tables and nullable or defaulted columns (and re-key the new
  `company_briefs`), so applying them early is safe. Until batch apply's
  models merge, `alembic revision --autogenerate` proposes dropping its
  tables and columns: delete those lines from any migration it writes.
- **Apply `a3d7f1c9e2b4` (`bank_skills.built_resume_id`, resume-local
  skills) before the deploy that maps it.** Every skill insert names the
  column, so deployed first, uploads, Import Again and Add skill answer
  500. It only adds a nullable column, a check every row meets and
  indexes, so applying it early is safe. It sits on `c8f2a4e6b913`, which
  goes on after ADR 0005's deploy (below), so apply both in that order.
- **ADR 0005 is two migrations around one deploy.** Apply `b5e1c3a7d920`
  (adds `resume_id` to `bank_entries` and `bank_skills`, fills it from
  single-source rows, swaps the skill name index) before the deploy: the
  models map the column, so deployed first, every bank read and upload
  answers 500. Then merge and deploy, then `uv run alembic upgrade head`
  for `c8f2a4e6b913`, which drops the source tables; applied before the
  deploy, the running code's `GET /bank` and uploads answer 500. An entry
  that came from several uploads stays unowned and shows under no upload
  until Import Again.
- **`9e4b2d7a5c18` (drops `bank_skill_links`, KAN-216's skill links) goes
  on only AFTER the deploy that stopped reading it.** The code before it
  queries the table on every bank load, so applying it first makes the
  Experiences page, Generate, Tailor and Scout answer 500. The order:
  `uv run alembic upgrade 7c2e9a4b1f63`, merge and deploy, then `uv run
  alembic upgrade head`. Skill links were removed because nothing used
  them: an upload never wrote one, and Tailor, the resume view, Generate,
  Scout, the recommender and the embedding all ignored them. A skill is
  one list per student.
- **Apply `74b507514e4a` (`resume_readings`, KAN-898) before the deploy
  that writes it.** Every upload, parse preview, Import Updated Resume and
  Import Again adds a row, so deployed first, each answers 500. It only
  adds a table, so applying it early is safe. It sits on `f45841235b98`
  and reached `main` before the code did (the KAN-888 group's migrations).
  The bank job runs none of the reading code and never reads the table,
  so it needs no pull or restart for it.
- **Apply `4c07869c8bf9` (`resume_readings.model`, `input_tokens`,
  `output_tokens`, KAN-955) before the deploy that writes them.** The row
  each reading adds names the three columns, so deployed first, every
  upload, parse preview, Import Updated Resume and Import Again answers
  500. All three are nullable and old code never names them, so applying
  it early is safe. The bank job needs no pull or restart for it either.
  It sits on `c3f9a1d27b6e` (W11's drop of `fill_answers`). It sat on
  `b3e7a1c9d452` until main's `b7e4c2a9d816` took that parent
  (2026-11-30): two revisions on one parent made two heads. It was not
  applied anywhere then, so the move was safe.
- **Apply `e6a2c8f4b015` (`bank_skills.position`, KAN-816) before the
  deploy that maps it.** The model selects the column with every skill and
  `load_bank` orders by it, so deployed first, `GET /bank`, uploads,
  Import Again, Add skill, Generate and every resume answer 500. It only
  adds a nullable column (null is a skill never ordered, listed as before),
  so applying it early is safe. It goes to `main` in its own PR first (the
  branch's first commit), then is applied, then KAN-816 merges.
  `models/bank.py` and `services/bank.py` changed, so the bank job needs a
  pull and a restart after the merge (above); its old code never reads the
  column, so the order between the two is free once the migration is on.
- **Apply `d8f3b6a1c947` (`built_resume_skills.group`, KAN-586) before
  the deploy that maps it.** The model selects the column with every skill
  choice, so deployed first, every built resume, Generate, Tailor and the
  editor answer 500. It only adds a nullable column (null is the bank's
  group, so every row prints as before), so applying it early is safe. It
  sits on KAN-436's `c5e1a9d3b724` (`applicant_profiles.resume_header_extra`),
  so `upgrade head` applies that one first; both go to `main` before either
  is applied (`alembic/CLAUDE.md`, "Commit the migration in the same PR").
- **Apply `d642d93fcfbc` (`resumes.text_hash`, KAN-267) before the deploy
  that writes it.** The model maps the column, so every upload's INSERT
  names it: deployed first, every upload answers 500. It only adds a
  nullable column and an index, so applying it early is safe.
- **Apply `0457dddf041a` (name parts, KAN-326) before the deploy that maps
  them**. The model selects `first_name`,
  `middle_name` and `last_name` with every account row, so deployed first,
  every signed-in request fails, `get_current_account` included. It only
  adds nullable columns and fills them from `full_name`, so applying it
  early is safe. A branch with these models cannot run against the shared
  database until it is applied, so merge the migration to `main` in its own
  PR first, then apply it, then test the branch.
- **Apply `a7d3e5c1b942` (`autofill_answers`, KAN-283) before the deploy
  that reads it.** It sits on KAN-262's `9d3f6b1e4a72`
  (`applicant_profiles.contact_email`), which sits on `c785e96ac011`. It
  only adds a table, so the running code never meets it and applying it
  early is safe; deployed first, onboarding's Continue answers 500 and the
  Profile step never loads saved answers.
- **A new answer bank key needs the API live before the web** (KAN-299).
  The schema forbids keys it does not know (`extra="forbid"`, which catches
  a mistyped key), so a web that sends a new one to an older API gets a 422
  ("Extra inputs are not permitted") on onboarding's Continue and My
  Profile's Save until the API deploy lands. No migration is involved: the
  bank is JSONB. Merging deploys both halves with nothing ordering them; if
  the web lands first, redeploy it after the API, or wait the minutes out.
- **When the feed gains a column: migration, then import, then deploy.** An
  import against the older schema fails on the unknown column and, being one
  transaction, writes nothing.
- **Apply `bb8c9c6dee0b` with or after KAN-202's review fixes.** It only
  changes two foreign keys (no column the code maps), so either order
  works. Before it, a hard-deleted posting still cascades to tailored
  resumes and their bullet variants.
- **Apply `c3e5a7b9d146` (`writing_samples`, `style_cards`, KAN-384)
  before the deploy that reads them.** It only adds tables, so applying it
  early is safe; deployed first, the connector's get_next_application and
  the writing-samples routes answer 500.
- **Apply `b6d2e8f4a1c7` (KAN-217's backfill of tailored jobs to saved)
  right after the deploy that makes a Tailor run save its job**, or just
  before it: data only, no schema change, so either order is safe. Until
  it runs, every job tailored before that deploy stays on the Jobs page
  with a Tailored chip and is missing from the Tracker. It sits on
  `a1b2c3d4e5f6` (the scraper worker's tables), so `upgrade head` applies
  that one too where it is not yet applied.
- **Apply `f2b8d6c4a913` before deploying KAN-217.** It adds
  `bank_bullet_variants` and `built_resume_bullets.variant_id`, which the
  model maps, so Generate's inserts fail on a database without it.
- **Apply `e1c4a7b9d215` before deploying KAN-215.** It adds
  `job_postings.keywords` and `keywords_hash`, which the model maps, so
  company job creation and the feed import fail on a database without them.
- **Apply `3f7a2c9d1e84` only AFTER deploying KAN-240.** It drops
  `resumes.parsed_json`, which the code before KAN-240 names in every
  upload's INSERT, so applying it first makes every resume upload answer
  500. The order: merge and deploy, then `uv run alembic upgrade head`. The
  Chrome autofiller still reads
  `parsed_json` through `GET .../resumes/{id}`, which now returns no such
  key; its owner is moving it to the bank (`../autofiller_extension/`, not
  ours to change).
- **Apply `5753545063f3` before deploying KAN-207.** It adds
  `applicant_profiles.default_built_resume_id`, which the model maps, so the
  new code's signup INSERT fails on a database without it
  (`app/models/CLAUDE.md`, "A new column reaches the database...").
- **`c48811c7e5af` (KAN-915's two indexes) is safe before or after its
  deploy.** It only adds `job_postings_embedding_hnsw_idx` and
  `job_postings_updated_at_idx`, `CONCURRENTLY`, so the API and the import
  keep running while it builds (with 128 MB of `maintenance_work_mem`,
  which it sets for its own session along with no `statement_timeout`).
  Until it is applied, the new code still scores right, as slowly as
  before: the planner sorts every vector. **Both indexes are already on
  the shared database** (built 2026-11-18 with the migration's own
  statements, outside Alembic, to measure KAN-915 before it merged: the
  HNSW index in 71 s, 72 MB; the btree in 0.6 s). So `upgrade head` there
  finds them, skips them (`IF NOT EXISTS`) and only records the revision.
- **`vercel.json`'s build command fetches Tectonic** (pinned, SHA-256
  checked) and warms its cache into `vendor/`, which the function bundles.
  A build that cannot fetch it fails rather than shipping without TeX
  (`app/services/resume_render/CLAUDE.md`). Only the retired Vercel builds run
  it; it goes with the Vercel project (KAN-296).
- **`../scout` is installed as a non-editable path source.** uv copies it into
  site-packages at build time; an editable install would point at a folder the
  function (or the image's final layout) need not have.
- **The container keeps 5 connections open.** `DB_POOL_SIZE` (`app/config.py`) is 0 by default, which is
  `NullPool`, and the Dockerfile sets 5. Under `NullPool` in the container
  every request spent ~1 s opening its connection, and pages took 3–9 s
  (2026-10-21). The retired Vercel Function kept `NullPool`, being short-lived.
  `max_overflow` equals the pool size, so two instances hold at most 20
  Supavisor clients, which still pools them onto a few Postgres backends. `pool_pre_ping` and
  `pool_recycle` replace a connection Supavisor has dropped.
- **`/health/db?timing=true` reports `pool`, `first_ms` and `again_ms`**
  (plain `/health/db` runs one query and returns only the status, since the
  route is public), timed
  in-process: `again_ms` is one database round trip from wherever the API
  runs (8–30 ms from ENAM; 150 ms from the West Coast). Read it first when
  the deployed API turns slow. They are in the body because Cloudflare drops
  a `Server-Timing` header.

## Auth

Supabase Auth issues tokens; this API only verifies them and decides what the
account may do. It never hashes a password or signs a token. Read
`../docs/auth.md` before changing sign-up, sign-in, OAuth, token verification or a
Supabase Auth dashboard setting: it has the flow, the dashboard settings and
why each rule exists.

- **The desktop app's session is a new Supabase session, made by
  `app/services/app_sign_in.py`** (KAN-723, W5; `../docs/auth.md`, "WorkIt
  Auto Apply's sign-in"): the website's `/app-sign-in` gets a one-time code
  bound to the app's PKCE challenge, and the app trades it with its
  verifier at `POST /apply-app/session`. The service-role key makes a magic
  link's token (`generate_link`, no email), and Auth's `/verify` trades it,
  as a plain HTTP call: the shared client's `verify_otp` would keep the
  student's session on the client every route uses. The only route that
  answers a session; never hand out the website's own (Supabase rotates
  refresh tokens, so two holders sign each other out). The code's answer
  says `paste` only for `deps.is_admin`: a student's page shows no code,
  so nobody can be talked into sending one.
- **WorkIt keeps every session it makes, and only the app's downloads the
  Fill engine** (D28, D36; `../docs/auth.md`, "WorkIt Auto Apply's web
  view"): each trade keeps the new session's `session_id` in
  `app_sessions` with its kind, `app` or `web_view`, and the engine's two
  routes and `POST /apply-app/web-view-code` take only an `app` session
  of the token's account (`apply_app._app_session`, 401 otherwise: the
  app reads it as a login to redo). The app's web view gets its own
  session from a one-time code the app asks for (60 seconds, 30 an hour),
  traded by the website's `/app-session` route on its server through
  `POST /apply-app/web-view-session`; a web view session can't start an
  app sign-in (403). A session WorkIt didn't make (any browser's) is on
  no row, so it downloads nothing either.
- **Signup goes through `POST /auth/signup`, never `supabase.auth.signUp()`**,
  so the account type lands in `app_metadata` (only the service-role key can
  write it). If any profile write fails, the route deletes the auth user it
  just made; every write sits inside that one `try`.
- **Whoever acts on a token verifies its signature**, in one place, used by
  every protected route but one: `get_current_account` (`app/deps.py`), which reads `Authorization: Bearer` (never a cookie) and verifies against
  the project's JWKS, ES256/RS256 only. The legacy HS256 shared secret is
  unsupported on purpose: it can mint tokens.
- **Token checks allow 60 seconds of clock difference, and every rejection
  logs its cause** (`app/security.py`, `CLOCK_LEEWAY_S`, KAN-1019). PyJWT
  allows none by default and refuses a token whose `iat` is later than this
  server's clock. A sign-in sends its token here within a second of
  Supabase making it, so from the deploy at 8:58 PM EST on 2026-12-03,
  which changed no sign-in code, every Google sign-in on production
  answered 401 while older tokens passed: the new containers' clocks ran
  behind Supabase's. Every 401 says only "Not authenticated.", so
  `decode_access_token` logs a warning with the error's class and, for a
  token not yet valid or expired, how many seconds off its `iat` or `exp`
  is (`Token rejected: ImmatureSignatureError (iat +4 s from this server's
  clock)`); never the token, a claim or an account id. Never set the
  leeway to 0. Tests: `tests/test_token_clock.py`.
- **`GET /health` answers with the container's own clock** (KAN-1027, `server_time`,
  Unix seconds to the millisecond), and `app.scripts.clock_check` turns it
  into an offset from this computer's clock. A reply's `Date` header is
  Cloudflare's edge, not the container, so nothing else shows the clock the
  token check reads. A container behind by more than `CLOCK_LEEWAY_S`
  refuses every new sign-in; run the check after a deploy when sign-ins
  fail. Tests: `tests/test_health_clock.py`.
- **Access decisions read the profile row and `app_metadata`**, never
  `user_metadata`, which the user can edit. The one exception is the
  editor's render (`POST .../built-resumes/{rid}/render`, KAN-391), which
  reads and writes nothing: `token_applicant` checks the signature and
  `app_metadata` only, so a deleted account's token still renders its own
  copy until it expires. Never use it on a route that reads or writes. `company_id` and onboarding state
  come from the row, never the token. The one value copied the other way is
  the sign-in email: `get_current_account` writes the token's onto the row
  when they differ (Settings' Change Email, KAN-326), and keeps the old copy
  if another row holds the new address. Tests: `tests/test_sign_in_email.py`.
- **Derive identity from the verified token**, never from a client-supplied
  `company_id`, `profile_id` or role. Company-scoped endpoints check for an
  active membership; role checks are Python guards.
- **Authorization is Python.** SQLAlchemy's role bypasses RLS, so a policy
  written against it is dead code that reads as a security control. RLS stays
  enabled with no policies on every table; data a screen needs goes through an
  endpoint here, never through a policy that "opens up" a table.
- **The Next proxy is not a security boundary.** This API is reachable without
  Next, so every endpoint checks for itself.
- **"Allow new users to sign up" stays ON** in the Supabase dashboard, or
  first-time OAuth sign-in fails with `signup_disabled` (`../docs/auth.md`).
- **Deleting an account is `DELETE /auth/me`** (KAN-326, Settings' Delete
  Account): every file under `<applicant_id>/` in each bucket of
  `ACCOUNT_BUCKETS` (`routers/auth.py`), sub-folders included (the
  pre-KAN-267 `sent/`), then the auth user, whose foreign keys cascade to
  every row. Files go first because Storage has no cascade. **A new bucket
  keyed by the account joins `ACCOUNT_BUCKETS`**, or deleted accounts leave
  its files behind. Every foreign key to `applicant_profiles` or
  `auth.users` must cascade or set null, or Supabase refuses the delete
  ("Database error deleting user"). Company accounts get a 403 until a
  company owner's delete is designed. Tests: `tests/test_delete_account.py`.

- **Email verification is required** (KAN-293). Signup does not pass
  `email_confirm: True`, and then asks Supabase for the confirmation email
  itself (`auth.resend(type="signup")`): the admin `create_user` sends no
  email of its own, so without that call no new account could ever sign in.
  If the email can't be sent, signup deletes the auth user (the profile row
  cascades) and answers 502, so a retry starts clean. The frontend
  redirects to `/signup/check-email` after signup; the link lands on
  `/auth/confirm`. A taken email returns 201 silently (same response
  shape, dummy id, no profile row) and resends the email, which reaches
  only an account still unconfirmed. Supabase's own CAPTCHA setting stays
  off: its `/resend` would then want a Turnstile token, and signup has
  already spent the one it got. Tests: `tests/test_signup.py`.
- **Turnstile verification on signup** (KAN-293). The `captcha_token` field
  in `SignupRequest` is verified server-side against `TURNSTILE_SECRET_KEY`
  (`app/config.py`). When the key is `None` (local dev), verification is
  skipped.
- **Company signup is gated** (KAN-293). Both `signup()` and
  `complete_oauth_account_type()` reject `AccountType.COMPANY` with 403.
- **Password reset** is handled entirely by the frontend through Supabase's
  `resetPasswordForEmail` and `updateUser`. No API route is involved.

Still open:

- Deleting an account from the Supabase dashboard cascades its rows but
  leaves its Storage files; `DELETE /auth/me` removes both.
- A company account cannot be deleted (403).
- Joining an existing company: no endpoint; the form's Join tab is a
  placeholder.
- Nothing sets a membership's `onboarding_completed_at`, so `/auth/me` always
  reports a company as not onboarded. Whatever builds company onboarding must
  set it.

Accepted risks (KAN-293):

- Per-IP rate limiting: Turnstile is the only bot protection for now. Per-IP
  limiting is a follow-up after the Cloudflare cutover.
- OAuth account linking: with email verification on, an attacker cannot
  confirm someone else's email, so automatic linking is safe.
