# CLAUDE.md

Repo-wide rules, always loaded. Each code folder below (`frontend/`,
`backend/`, `scout/`, `scraper/`, `autofiller_extension/`, `apply-agent/`,
`.github/`, `.sandcastle/`) has its own `CLAUDE.md` that loads on top of this one when you
touch a file in it; read it before writing code there. A rule lives at the
deepest level that fully contains it, with a pointer above rather than a copy.

## Replies

Write every reply to the user in ASD-STE100 Simplified Technical English:
short sentences, one idea per sentence, active voice, common words. Lead with
the answer or the result, then give only the context the user needs to act on
it. Name things with the ubiquitous language: the terms in `GLOSSARY.md` when
it exists, and the job terms under Conventions. Define any other jargon in one
clause the first time it appears. When you offer options, give each one's
consequence in one plain line.

## Layout

Each half is self-contained: its own manifest, lockfile and toolchain, so the
halves keep separate dependency trees and each one's guidance loads only when
you work there. Python tooling stays inside its package; the repo root holds
none.

- `frontend/` — the Next.js app and the whole JS build. `npm install` runs
  here, never at the root (`frontend/CLAUDE.md`, Commands). Its
  `src/shared-ui/` is the one folder another half reads: WorkIt Auto
  Apply's window imports the UI both draw from it (KAN-944,
  `docs/shared_ui.md`).
- `backend/` — the Python API (FastAPI, SQLAlchemy, Alembic). Owns the
  database. Driven by `uv run ...` from inside `backend/`.
- `scout/` — Scout, the job assistant's brain (KAN-138): a plain package the
  API installs, with no database and no HTTP. Running it locally needs Ollama
  (`scout/CLAUDE.md`, "Which model, where").
- `scraper/` — the job-board scraper (KAN-55). Standard library only, never
  touches the database; runs with `python3 -m workit_scraper`, tests under
  `uvx pytest`.
- `autofiller_extension/` — the ATS autofiller (KAN-164): a Manifest V3
  Chrome extension, no build step, no dependency manifest (the Store
  package's build minifies a copy). It fills through
  the Fill engine, the git submodule `autofiller_extension/fill-engine`
  pinned to a commit on its `main` (`git submodule update --init` once per
  checkout; moving it: `autofiller_extension/CLAUDE.md`, "Move the engine
  pointer"). Batch
  apply (KAN-369) fills up to five tabs at once and gave it routes of its
  own in `backend/app/routers/auto_apply.py` (a tab's state, its written
  questions and answers, the answer bank, finish), plus the connector its
  essays come from (`backend/app/connector/`); `autofiller_extension/CLAUDE.md`
  lists every endpoint it calls.
- `apply-agent/` — Apply (KAN-534): a Python command-line agent (uv,
  Playwright) that fills job applications in its own Chrome workers, writes
  answers with Claude and never submits in a rehearsal. A developer tool
  today; KAN-723 designs WorkIt for Mac, its downloadable student app
  (`docs/desktop_application_auto_apply.md`; named WorkIt Auto Apply until
  2026-12-21, the name older docs and its identifiers still use). **Apply stays here for now**
  (decided 2026-11-29): moving it to its own private repo (W0) is on hold,
  and the design doc's W0 says why and how to redo it.
  It loads the Fill engine from the extension's
  submodule, keeps personal data only in `APPLY_HOME`, never in the repo,
  and has its own glossary and ADRs (`GLOSSARY-MAP.md`). Read
  `apply-agent/CLAUDE.md` before any change there. To read or drive a
  running WorkIt for Mac window, use `uv run apply window ...` (from
  `apply-agent/`) before any screen automation.
- `.github/` — CI and the scheduled scrape-and-import (KAN-160).
- `.sandcastle/` — Sandcastle, an unattended agent loop that works through
  KAN issues labelled `sandcastle` in a sandbox and leaves each on a branch
  for a person to PR. Its own `package.json`; `.sandcastle/CLAUDE.md`.
- `docs/` — team prose that spans the repo (below).

## The database

Postgres on Supabase, reached only by the backend through SQLAlchemy. The
Next.js app holds no ORM, connection string or schema: a query you want in a
React component belongs in an endpoint.

**Alembic is the single source of truth for schema.** Every schema change is a
migration. **Schema edits through the Supabase dashboard are banned**: they
bypass Alembic silently; revoke dashboard write access if the plan allows it.
The schema notes in `docs/` hold design rationale only.

**Claude never runs `uv run alembic upgrade head`** — nor `downgrade`, `stamp`,
or anything else that writes to the database. Write the migration, check it
offline with `--sql`, then tell the user to run the command. Applying one
changes a shared database, and applying one whose file wasn't committed broke
every teammate's Alembic on 2026-09-21 (`backend/alembic/CLAUDE.md`).

## Auth

Supabase Auth issues session tokens; the Python API authorizes requests. The
Next server forwards the access token as a Bearer header; FastAPI verifies it
and decides what the account may do. Signup goes through FastAPI so the account
type lands in `app_metadata`. Authorization lives in Python (SQLAlchemy
bypasses RLS); every new table's migration enables RLS with no policies as a
deny-all backstop. The **anon** key goes to `frontend/`; the **service-role**
key and every connection string stay in `backend/`.

Before touching sign-in on either half, read `backend/CLAUDE.md`'s Auth
section and `frontend/CLAUDE.md`'s "Auth and the API". To test a page behind
sign-in, use the shared test account in `frontend/CLAUDE.md`; never create one.

## Commands

The root `package.json` forwards every `frontend/` script via
`npm --prefix frontend run <script>`, so `npm run dev` works from the root or
from `frontend/`. A script added to `frontend/package.json` needs its
forwarding line added at the root too; a script that takes flags of its own
(`worktree`) ends its forwarder in `--` so npm passes them through.
`frontend/CLAUDE.md` adds what the scripts don't say; first-time setup is
`npm ci` inside `frontend/`.

The root forwards frontend scripts only. Backend commands run through
`uv run` inside `backend/` (listed in `backend/CLAUDE.md`); no npm script
shells into it.

## CI and deployment

CI runs on every PR to `main`; merge only on a green check. The jobs, the
scheduled scrape and its gotchas are in `.github/CLAUDE.md`.

**Both halves run on Cloudflare Workers Paid** (KAN-169,
`docs/adr/0004-host-on-cloudflare.md`): production is the app on Workers
through OpenNext at https://workitjobs.ai and the API in a Container at
https://api.workitjobs.ai, both deployed by `.github/workflows/deploy.yml` on
every merge to `main` that changes either half, with no Cloudflare login on anyone's machine. The
Cloudflare account is owned by the team Gmail, never one person's login;
teammates are members with Developer Platform Admin on the account and
Administrator on the `workitjobs.ai` zone only. Migrations stay a manual,
local step, never part of a deploy. **One part does not deploy on merge:
the bank job** (KAN-726) runs on the team computer from its own checkout,
so a change to the code it runs needs a pull and a restart there: tell the
user to remind the team, with the steps in `backend/CLAUDE.md`
(Deployment, "The bank job does not deploy on merge"). Supabase (Authentication → URL
Configuration) must list each deployed origin's `/auth/callback`, or OAuth
sign-in bounces. Settings: a `NEXT_PUBLIC_*` value is in Infisical's
`workit-prod/github`, which syncs it to a GitHub repo secret that `deploy.yml`
passes to the app's build, and an API value is in
Infisical's `workit-prod/api`, which syncs to the `API_*` repo secrets that
`deploy.yml` sends to the Worker (`docs/secrets.md`); each half's
Deployment section has the rest.

**Vercel is retired** (2026-10-29): set nothing up there and check nothing
there. Its two projects (https://workit-web-gamma.vercel.app,
https://workit-api.vercel.app) still build every PR and every merge until
KAN-296 deletes them, after the Chrome extension, which still accepts both
host pairs, is updated; a Vercel check on a PR says nothing about production.
`backend/vercel.json` and `[tool.vercel]` in `backend/pyproject.toml` go with
those projects.

## Cross-platform

The team works on macOS and Windows.

- Every npm script is a single binary invocation, using npm's own flags
  (`--prefix`) to reach other folders. Anything needing more steps becomes a
  Node script under `frontend/scripts/` (see `clean.mjs`). Shell syntax (`rm
  -rf`, `&&`, `$(...)`, `cd`) breaks on Windows.
- Line endings are LF, normalized by `.gitattributes`; only
  `.bat`/`.cmd`/`.ps1` use CRLF.
- Build paths with `node:path`, never by joining strings with `/`; scripts
  carry no POSIX path separators.

## Documentation

**Every code change updates the nearest `CLAUDE.md`, or the doc it points to
for that area, in the same change**: a new command, a changed convention or invariant, a decision made or reversed, a
"still open" item closed. Record the rule a folder follows, never a list of its
files: a directory listing already shows them, and per-file lists conflict on
every parallel PR. A change that leaves
its `CLAUDE.md` describing the old behaviour is incomplete and does not merge.
When something is learned the hard way, write it into the nearest `CLAUDE.md`
with the failure it prevents.

- `CLAUDE.md` — all guidance for Claude, never a `README.md`: conventions,
  invariants, rationale, what must not change and why, what is still open.
- `README.md` — deliberately short. Explanatory prose goes in a `CLAUDE.md`
  or the docs folders below, and stays out of any README once trimmed.
- `frontend/docs/`, `scraper/docs/`, `apply-agent/docs/` — each part's prose
  too long for its `CLAUDE.md`, reached through a pointer in it.
- `docs/job_posting.md`, `resume.md`, `avatar.md`, `auth.md` — design
  rationale: the schema notes and the auth flow. Alembic stays the source of
  truth for what the schema is.
- `docs/sent_resume.md` — KAN-267's design, built: each application names
  the sent resume it went out with (`job_applications.sent_resume_id`); a
  sent resume is an uploaded resume's file (frozen as parsed JSON once the
  upload is replaced or deleted) or a gzipped snapshot of a built resume,
  rendered again on view; downloads keep nothing; uploads refuse
  duplicates, and Generate asks before it makes one (KAN-444). Read it before changing sent resumes, applications,
  resume upload or delete, Generate or the editor's Download.
- `docs/bank_by_resume.md` — KAN-343's design, built, as revised by ADR
  0005: each upload owns its own entries and skills (no merge, no
  duplicate check across resumes; an import replaces what the upload
  owned), and the Experiences view shows All Experiences, copies shown
  once (KAN-440). Its resume filter, which showed one resume's entries
  (KAN-361, 2026-12-03), is off the page since KAN-1129 (2026-12-21, the
  user's call), so Add saves into no upload.
  Read it before changing import, the bank's API shape or the Experiences
  view.
- `docs/tailor_resume.md` — Tailor's redesign, built (2026-10-25): the student picks a resume and the missing keywords to
  add, one click rewrites and saves the posting's tailored resume with no
  proposals and no Done, and the editor marks each change and reverts it.
  Holds the skill placement rule. Read it before changing Tailor or its
  screen.
- `docs/cut_to_one_page.md` — Fit to One Page, built (KAN-320): it cuts
  one item at a time, each checked by a prediction from one render and
  confirmed by a render at the end, with one database read and one write;
  bullets to two per entry, then to one, then whole entries (Leadership
  to Experience, which keeps one), with Skills, Awards, Certifications
  and Education on schedules opened by the share of entries cut, until
  the page fits; by the posting's rank on a
  resume with a job posting and by position on one without. Read it
  before changing Fit to One Page.
- `docs/custom_sections.md` — custom sections, built (KAN-498): a section
  the student names, Entries or Lines, five per owner, owned as entries are;
  import keeps each heading the bank has no section for as a Lines section;
  it prints last (a Summary first), Fit cuts it first and Tailor reads it as
  any entry. Read it before changing the bank's sections, a resume's
  section order or import's headings.
- `docs/cover_letters.md` — KAN-766's cover letters design, step 1 built:
  the Resumes & Letters page's Cover Letters tab lists the letters WorkIt wrote
  as written answers, and those WorkIt for Mac sent
  (`GET /applicants/{id}/cover-letters`). The rest is
  a draft for review: uploads (a new `cover_letters` table), then the
  letter each application sent (`sent_cover_letter_id`), then writing one
  in WorkIt. Read it before building any of it.
- `docs/live_page.md` — the editor's live page (KAN-391), step 1 partly
  built: each edit renders from the editor's copy with no database read
  while its save writes beside it, and the page below a typed line
  reflows as the student types, while the LaTeX PDF compiles behind it;
  the PDF stays the only output. The whole page as HTML is
  not built yet. Typst,
  for editing in place, is under consideration and would supersede ADR
  0002. Read it before changing how the editor shows an edit or choosing
  a renderer.
- `docs/fill-reports.md` — fix reports (KAN-369): what a fill report from
  the extension holds, and the Markdown fix brief admins export for a
  coding agent (sections, markers, where the fixture goes).
- `docs/email_tracker.md`: KAN-413's email tracker design, a draft not yet
  reviewed. A student connects Gmail (read-only); WorkIt reads only job
  emails, matches each to an application, and proposes a stage change or a
  dated event that the student accepts or rejects. It stores no email
  bodies. Build step 1 is built: the `interviewing`, `offer` and
  `rejected` stages, the stage menu, `application_events` added by hand
  (which feed the Calendar), and the Inbox (`/inbox`), where emails live;
  reading Gmail is not. **The Inbox is archived** (KAN-428): reading Gmail
  waits on money for Google's verification, so every screen that shows or
  promises emails is hidden behind `INBOX_LIVE`
  (`frontend/src/app/(seeker)/inbox/live.ts`), and students track
  applications by hand. Read it before changing
  application stages, the tracker's dated events or anything that reads a
  student's email.
- `docs/whats-new-2026-11-05.md` — what a teammate must do after the rename to
  `workitjobs`, and the new Apply settings and commands.
- `docs/desktop_application_auto_apply.md` — KAN-723's design for WorkIt
  Auto Apply, decided 2026-11-13, being built (its section 6 says where
  each workstream stands): Apply as a downloadable Mac
  app beside the extension. Its 36 decisions (the website's own pages
  in the app's window, D36, 2026-12-02; every model call through
  WorkIt's Model route with a daily Usage cap and personal data
  replaced; no research in the app; the Fill engine downloaded encrypted;
  the Worker extension on the Chrome Web Store through the Debugger API;
  a native window with no port; Apple Silicon only; Apply moved to the
  private repo `workitjobs/apply-agent`), the v1 app end to end,
  workstreams W0 to W13 that sessions can take one at a time, future work
  (a hosted `drive` loop next, the company brief pipeline with Tavily,
  Windows and Linux), and the costs. Built (2026-11-14): Apply's prompts are on the
  server (`backend/app/apply_prompts/`, D5): the app sends a kind and its
  data, never a prompt. Built (2026-11-21, W11, D34; designed 2026-11-18,
  redesigned 2026-11-20): the Answer bank lives on WorkIt, one row for
  each student, which the app reads once into memory and the extension
  reads whole, and only the server decides what enters it (ADR 0007 in
  `apply-agent/docs/adr/`; its migrations applied to the shared database). Read it before changing Apply toward a
  download, the Model route, or where Apply's data comes from.
- `docs/windows_desktop.md` — KAN-929, being built (its section 7 says
  where): what stops Apply on Windows, one problem per section with its
  fix and test, and why Workers copy a WorkIt-only seed. Read it before
  porting any part of Apply to Windows.
- `docs/linux_desktop.md` — KAN-1090, being built: the Linux port's
  decisions (Ubuntu, Fedora, Arch and NixOS; GNOME, KDE Plasma, Hyprland
  and Sway on Wayland, X11 on Ubuntu's GNOME only; a Nuitka folder in a
  `.deb`, an `.rpm`, the AUR and a flake), its eight-row test matrix, and
  what stops Apply on Linux, one problem per section. Read it before
  porting any part of Apply to Linux.
- `docs/shared_ui.md` — KAN-944, being built: one copy of the UI that the
  website and WorkIt Auto Apply's window both draw, in
  `frontend/src/shared-ui/` (decided 2026-12-01, in place of a new repo;
  its rules are that folder's `CLAUDE.md`). The design tokens are built
  there; the class helper, logic, icons, leaf components and composites
  follow. The window stops copying website code by hand: a part both apps
  draw moves into the folder. Read it before copying website code into
  `apply-agent/window/` or moving a `ui/` component.
- `docs/developer_apply_agent_testing_framework.md` — partly built:
  how developers test Apply and WorkIt Auto Apply (from source, the built
  app, a rehearsal), what only a Developer checkout has, and how
  `ask_model: claude` runs the server's prompts (fetched from
  `POST /apply-app/prompt`, for the accounts on `DESKTOP_APP_DEVELOPERS`).
  Read it before changing how a Developer checkout reaches a model or how
  developers test the app.
- `docs/scraper_gh_action/plan.md` — KAN-726, built: the scheduled
  scrape runs on a team computer as a self-hosted runner (PR runs stay on
  GitHub's), with keywords from a local Qwen and every vector, jobs and
  banks, from a local Qwen3 embedding model that only that computer runs
  (its bank job listens for bank changes); everywhere else the embedding
  provider is `none`. A bank change marks its vector stale instead of
  clearing it. Holds the computer's setup and the cutover order. Read it
  before changing the scrape workflow, the embedding provider or how a
  bank is embedded.
- `docs/developer_mac_runners.md` — KAN-1150, built: the PR tests that need a
  Mac run on developers' own Macs, and PR labels choose which. Read it before
  you change `mac-tests.yml`, answer where a PR's Mac tests run or why they
  wait, or help someone set up a Mac.
- `docs/auto_apply_in_jobs.md` — a plan, superseded the same day
  (2026-11-09) by a 1024px Cards column and a queue count on the sidebar's
  Auto Apply row, which stays; kept for its reasons. A right column came
  back from 102rem of page (KAN-1132, 2026-12-21). It proposed: the
  Auto Apply queue becomes a tab of the Jobs page (`/jobs/queue`, with a
  redirect from `/auto-apply`), the Jobs page gets a 960px column and a
  right column, and the sidebar loses its Auto Apply row. Application
  Info never went back to Profile (KAN-550); since 2026-12-21 it is in
  Settings (`/settings/<part>`), and `/auto-apply/info` forwards there.
  Read it before changing the seeker sidebar, the Jobs page's layout or
  any `/auto-apply` address.
- `docs/secrets.md` — KAN-899, being set up: every shared secret lives in
  Infisical (`workit-dev`, `workit-prod` and `workit-logins`, every team
  member an Admin of all three), and GitHub and Cloudflare hold copies a sync or a workflow
  writes; how to pull a `.env`, change a value and load the first values.
  Read it before adding, changing or sharing any secret.
- `docs/search.md` — how the Jobs page's search reads a query.
- `docs/architecture.md` — how the halves fit together, for a reader new to
  the repo.
- `docs/job-pipeline.md` — the job pipeline end to end, in plain terms. A
  change to how jobs are scraped, imported, stored, served or filtered updates
  it alongside the `CLAUDE.md` beside the code.
- `docs/agents/` — configuration for the `mattpocock-skills` plugin; edit
  these files directly to change how the skills behave.

## Conventions

- Work happens on Jira-style branches (`KAN-13-testing`) off `main`, one
  ticket per worktree. `npm run worktree -- KAN-13-testing` creates
  `../workit-KAN-13` (the primary checkout's folder name plus the key) from a
  fresh `origin/main` and copies the env files, the sample resumes
  (`frontend/CLAUDE.md`) and Tectonic with its warm cache
  (`backend/vendor/tectonic`, so resume PDFs work at once) from the primary
  checkout (`frontend/scripts/new-worktree.mjs`). A worktree missing them
  gets them with `npm run worktree -- --env-only`. **The env files come
  from Infisical:** `npm run env` pulls the root `.env` and `frontend/.env`
  in any checkout, keeping the lines only that computer has
  (`docs/secrets.md`).
- Superset workspaces run `.superset/setup.sh` on creation: that same
  `--env-only` copy, then `npm ci` in `frontend/` and `uv sync` in `backend/`,
  then `git submodule update --init` and, once the branch has Apply,
  `uv sync` in `apply-agent/` (`npm run worktree` does these two as well),
  then `backend/scripts/fetch_tectonic.py` where the branch has it: without
  that once-per-checkout step every resume showed "This Resume Isn't Loading
  Right Now". It downloads Tectonic's own pinned build on Windows, macOS
  and Linux alike (2026-11-05; Windows had no way before, and a Mac needed
  `brew install tectonic`), and only warns on failure.
  It warns when the copied `.env` has no `SCOUT_API_KEY`: the API would then
  run Scout on a local Ollama instead of Groq without saying so. The key lives
  only in the primary checkout's `.env`, never in a committed script.
  Setup starts no processes. Env files that `$SUPERSET_ROOT_PATH` has
  replace the copied ones; it can be a checkout with no `.env`, so the
  primary-checkout copy always runs first.
- The Run button (`.superset/run.sh`) starts the API and the app on the first
  free ports from :8000 and :3000 and prints both, so parallel workspaces never
  collide; it sets the app's `API_URL` to its own API's port. It records its
  PID in `.superset/run.pid` (gitignored), and `.superset/teardown.sh` stops
  that process tree when the workspace is deleted. Google sign-in on a port
  other than :3000 needs Supabase's redirect list to allow
  `http://localhost:*/auth/callback`.
- Prettier formats code and runs from `frontend/`. It skips the markdown docs
  and never reaches the root `CLAUDE.md` or `README.md`.
- Ghostwrite every commit message and every PR title, body and comment, with
  no mention of Claude Code or AI assistance. This overrides any attribution
  instruction from the harness or a skill, such as a `Co-Authored-By: Claude …`
  trailer, a "Generated with Claude Code" line or a 🤖 marker: Claude Code adds
  these by default, so without this rule they land in the history.
  `.claude/settings.json` sets `attribution` to empty, so Claude Code stops
  asking for them in every session here, cloud ones included.
- **Job terms, in anything written for people:** a **hiring system**
  (Greenhouse, Workable: an ATS) hosts **company job boards** (one company's
  page of open jobs), which list **job postings**. A hiring system is never
  a "job board", and WorkIt's own `/jobs` is "the Jobs page". The scraper's
  code keeps its older names (`board`, `provider`); leave them as they are.
- **Every PR opened with Claude is chosen to be a draft or open (ready for
  review)** (KAN-1035). Before Claude opens one, it asks the user which,
  unless the user already said, and recommends one: **draft** while work or
  local tests remain (no CI job runs, so it costs nothing), **open** when
  the PR is finished and needs its CI run (`gh pr create --draft`, or
  without the flag). Claude marks a draft ready (`gh pr ready`) only when
  the user says so, since that starts a full run. Why:
  `.github/CLAUDE.md`, "The cost goal".
- **Mac tests queue one job at a time on the pusher's own Mac** (KAN-1150), about
  15 minutes for each PR, and all of that person's PRs share the queue. Before
  Claude opens, marks ready or pushes to a PR whose change starts them, it checks
  the queue (`gh run list --workflow mac-tests.yml`), tells the user what is
  ahead, and puts finished commits in one push: each push cancels that PR's run
  and starts it again. With several PRs, it recommends which goes first and
  keeps the others as drafts.
- **Where Mac tests run is the user's choice, never Claude's.** Claude leaves a PR
  on its default, and adds or removes `mac-<username>`, `run-on-any-mac` or
  `run-on-github-mac` only when the user asks for that place on that PR: the
  first two take a teammate's Mac, the last spends the team's $12. On a
  teammate's PR it changes no label and starts, reruns or cancels no run unless
  the user asks. When no Mac is online, it says so and waits for the user.
- Pre-PR review and bug hunts use the `pr-review` skill
  (`.claude/skills/pr-review/`).
- **Write only useful tests.** A test is useful when it fails because a
  behaviour that someone needs has broken.
  - **Test what the change touches:** its rules, its result, and the corner
    cases the code must handle, such as a limit, another student's data, the
    same request twice or two at once, or a failure halfway.
  - **Search first.** If a test already checks the behaviour, add nothing. If
    one almost does, extend it.
  - **Test the real code.** Fake only what is outside the app, such as a model
    or a paid service. Never test a fake's reply, a library, or a value that no
    rule asks for.
  - **See it fail once.** Break the behaviour, run the test, then undo the
    break. A test that still passes is useless: fix it or delete it.
  - **One rule, one test.** The same rule on many inputs or routes is one test
    that names the one that failed. Different rules stay separate.
  - **Keep it fast.** Use the cheapest level that reaches the rule, share slow
    results such as a PDF, and wait for an event, never a fixed time.
- To decide which tests to keep, group or cut, use the `test-review` skill
  (`.claude/skills/test-review/`), only when the user asks for it. A test that checks
  anticipated behaviour stays.
- **A PR that touches the submit or drive guards gets an adversarial review
  before it merges** (KAN-666). The guards are `apply-agent/src/apply/submit_guard.py`,
  `plain/guards.py`, `send_click.py`, and any code that sets a guard flag or
  presses through one (the keep-alive's stay press, `keepalive.press`). A second reviewer tries to make the change send an
  application, and the PR merges only once each way they find is fixed **and
  `apply-hostile` has passed on its last commit** (2026-12-26). GitHub does not
  enforce that, and the job can wait a day for a Mac: if none is online, ask
  the user about `run-on-github-mac` (`docs/developer_mac_runners.md`). A
  new click path, or a new way a page can trick the guard, joins
  `apply-agent/tests/test_submit_guard_hostile.py` in the same PR. The same
  holds for the website's web view in WorkIt Auto Apply's window
  (`apply-agent/src/apply/site_view.py`, D36) and for the lock on the
  window's own page (`apply-agent/src/apply/own_page.py`): the reviewer
  tries to make a page reach the app's bridge, a new way joins
  `apply-agent/tests/test_site_view_webkit.py`, and CI's `web-view` job has passed.

## Agent skills

`mattpocock-skills` (`/grill-with-docs`, `/to-spec`, `/to-tickets`,
`/implement`, `/triage`, `/wayfinder`...) reads its configuration from
`docs/agents/`. Each person installs the plugin themselves.

- **Issue tracker:** Jira, project KAN on workitsbu.atlassian.net, through the
  Atlassian MCP server. Ask before creating tickets. Epic, Story and Task only
  (no Bug, no Subtask): every Story and Task has an Epic as its parent.
  `docs/agents/issue-tracker.md`.
- **Triage labels:** the five default roles, as Jira labels under their own
  names. `docs/agents/triage-labels.md`.
- **Domain docs:** multi-context. `GLOSSARY-MAP.md` at the root names two
  contexts: WorkIt (`GLOSSARY.md`, `docs/adr/`) and Apply
  (`apply-agent/GLOSSARY.md`, `apply-agent/docs/adr/`). `docs/agents/domain.md`.
