# Developer Apply agent testing framework (KAN-723, KAN-845)

**Status (2026-11-28): partly built; the workflow below is checked.** A developer runs WorkIt's prompts
on Claude again: `claude -p` fetches each kind's prompt from the API it
points at, `POST /apply-app/prompt` (KAN-928, below), which builds it as
`POST /apply-app/ask` does. So a checkout needs no `backend/` beside it,
as after W0 moves Apply to `workitjobs/apply-agent`. This doc records how
developers test Apply and WorkIt Auto Apply now that its prompts live on
WorkIt's server (D5).

## The workflow, step by step

**Once per person.**

1. Join Infisical and its three projects, then `infisical login`
   (`docs/secrets.md`, "Get your local `.env` files"). Only the local API,
   the website and the backend's tests need the `.env` files.
2. Have a WorkIt student account with data on WorkIt: your own (sign up on
   workitjobs.ai, fill in Application Info, upload a resume) or the shared
   test account (`frontend/CLAUDE.md`). Never a throwaway account: the one
   Supabase project is production. `uv run apply upload` sends your own
   files to your own account once.
3. Optional: Claude Code with your own plan (`--max-plan`, a rehearsal's
   Claude fill; `--max-plan` also needs your WorkIt account on the API's
   `DESKTOP_APP_DEVELOPERS`, below), and read access to `workitjobs/fill-engine` (engine work
   and Apply's tests). Without that access a checkout runs WorkIt's engine.

**Once per checkout** (from `apply-agent/`, `apply-agent/README.md`):

1. `git clone --recurse-submodules https://github.com/workitjobs/workit.git`
   (without the flag if you have no engine access), then `cd
   workit/apply-agent`. `uv run` makes the environment by itself (checked
   2026-11-28 on a copy with no `.venv` and no engine).
   On Linux, first the system packages (the README's "On Linux").
2. `uv run apply app`: it runs this checkout's code, uncommitted changes
   too, never the installed app. Sign In with WorkIt there (on Linux, paste
   the code the sign-in page shows), then first run
   (Chrome, what leaves the Mac, Screen Recording, the Worker setup;
   `plain_chrome: testing` skips the last). The window's page is the built
   file in `src/apply/student_page/`: after a change under `window/src/`,
   run `npm run build` in `window/` first (`apply-agent/docs/apply-window.md`).
3. Only for terminal work with no window (a rehearsal, `apply upload`):
   `uv run apply login`, the same sign-in from a terminal. Both keep the
   one login in the keychain (`apply-workit`), which every command, the
   window and the installed app share, so one sign-in is enough.
4. For Apply's tests: `uv run playwright install chromium`. For the
   backend's database tests: the local Postgres container
   (`backend/CLAUDE.md`, "Tests against real Postgres").
5. For a local API: `npm run env`, then run it (`backend/CLAUDE.md`,
   Commands) and start Apply with `APPLY_WORKIT_API=http://localhost:8000`.

**For each change, test it where it runs:**

| You changed | Test it with |
|---|---|
| The window's page (`window/src/`, React) | `npm test` and `npm run build` in `window/`, then `uv run apply app`. The real window is the one way: no dev server, no pretend Apply (removed 2026-11-28), and no hot reload, since the window opens no port (D11) |
| Apply's code on the window's path | `uv run apply app`; read and drive it with `uv run apply window ...` (`apply-agent/docs/apply-window.md`) |
| A Filler, or a fill bug | `uv run apply rehearse <the posting's link>` and its Record (the proof), then the touched `tests/test_*_filler.py` with `-k` |
| A prompt or the Model route (`backend/app/apply_prompts/`) | the local API with `APPLY_WORKIT_API`, or `uv run apply app --max-plan` for the same prompts on Claude |
| The Fill engine | `APPLY_FILL_ENGINE=<your engine checkout>`, and the engine repo's own tests |
| What the app holds (`INPUTS`, `LEAVE_OUT`, `build.DEVELOPER`, a Student-path import) | `tests/test_student_build.py`, then `python3 scripts/build_app.py` and open the app (`apply-agent/docs/app-build.md`) |
| A guard or a click path | `tests/test_submit_guard_hostile.py` and the adversarial review (root `CLAUDE.md`) |
| The Worker extension's store files | `tests/test_worker_extension_store.py`, which says what to bump |
| The engine's publish (`backend/app/scripts/publish_engine.py`) | `backend/tests/test_apply_engine.py`, its two real-esbuild tests on your Mac too (`npm ci --prefix autofiller_extension/store` first) |

**Before a PR.** `uv run ruff check .` in each half you touched; the
tests your change touches, with `-k` (never the whole Apply suite, over
20 minutes, for a small change); a fix proved on the real form; the area's
doc in the same PR. Stage `autofiller_extension/fill-engine` only in a PR
meant to move the engine: a merge that moves it publishes that engine to
every app.

**After the merge.** The API deploys by itself. `publish-engine.yml` runs
when the engine pointer, `engine_min_app.txt` or `publish_engine.py`
changes: read its log for "Published". A release of the app is
`python3 scripts/build_app.py` on `main`, a test of that app, then
`gh workflow run publish-app.yml --ref main` (blocked until the Apple keys,
`docs/secrets.md`, Still open).

**In every test.** Never press Submit on a real posting, and never turn on
`live_runs`. Give a rehearsal an `APPLY_HOME` under your home folder, never
a temp folder. Never read the data folder raw (`uv run apply data keys`).
Stop only processes you started, with `kill -TERM`.

## How a developer tests the app today

Three ways, from the fastest to the most real. Setup is in
`apply-agent/README.md`.

| Way | Command (from `apply-agent/`) | What it runs |
|---|---|---|
| The window from source | `uv run apply app` | The student window and first run from the checkout's code, as a Developer checkout (`build.STUDENT` False), with the Worker profiles and Records in `~/.config/apply`. No compile step. The everyday way |
| The built app | `python3 scripts/build_app.py`, then open `build/out/WorkIt.app` | The compiled Student build, as a student gets it but signed ad hoc (`apply-agent/docs/app-build.md`) |
| A rehearsal from the terminal | `uv run apply rehearse <link>` | One form, filled and held, with the developer parts (Claude fill, research). For a Filler fix on the real form |

In the window from source, these choose where the work goes:

| To test | Set | Then |
|---|---|---|
| WorkIt's live Model route | nothing (`ask_model: workit`) | Each call goes to `api.workitjobs.ai` as the signed-in account, under its Usage cap |
| A backend change, such as a prompt | `APPLY_WORKIT_API=http://localhost:8000`, with the API running | Each call goes to your API, with the model keys in the root `.env` |
| Prompts on Claude, with no Usage cap | `uv run apply app --max-plan`, or `ask_model: claude` in `policies.yaml` for every command | `claude -p` runs on your own plan, with each prompt from the prompt route of the API it points at (`apply-agent/docs/ask-model.md`) |
| The engine download | `fill_engine: workit` in `policies.yaml`, or a checkout with no engine submodule | Apply downloads WorkIt's signed engine, as the Student build does (`apply-agent/docs/fill-engine.md`) |
| Another engine checkout | `APPLY_FILL_ENGINE=<folder>` | Apply loads that folder's `dist/engine.js` |
| No Worker setup | `plain_chrome: testing` in `policies.yaml` | Workers run on Chrome for Testing, and first run skips the seed |

The built app reads none of these: it reads no `policies.yaml`
(`build.STUDENT_POLICIES` go over the shipped `policies.default.yaml`),
has no `--max-plan`, and is always on the live WorkIt, whatever the
`APPLY_WORKIT_*` variables say (the pin covers only the live hosts, D28).
So a backend change is tested from source.

**Whose data a test fills with.** The window, from source or built, fills
with the signed-in account's data on WorkIt (W11, KAN-834,
`apply-agent/docs/workit.md`): its profile and Application Info answers,
its default resume, its Answer bank, and the Story bank and voice built
from its writing samples, read at each Start. It reads no Test Person and
no profile file, so a developer tests it as a student does: sign in, fill
the account in on the website, press Start. `uv run apply upload` sends a
developer's own `applicant-profile.yaml`, `story-bank.md` and `voice.md`
to their own account once, and WorkIt keeps only what it lacks. A
developer's own student account (signed up on the website, with their own
real data) keeps their profile, Tracker and Usage cap apart from everyone
else's. The shared test account is one profile for every developer and the
only account Claude uses: a Needs-you answer saves there, so nobody uploads
their own data to it. Nobody makes throwaway accounts: the one Supabase
project is production. Only the terminal commands
still read the data folder's files and Test Person.

## What only a Developer checkout has

The Student build leaves out every module in `build.DEVELOPER`
(`apply-agent/CLAUDE.md`). Besides `claude -p` and the model that drives
a page (Claude fill, Rescue, Ask Claude):

- **The terminal commands** (`apply.cli`): `rehearse`, `run` and
  `approve-pass`, `doctor`, `trace`, `data`, `plain` (`ping`, `fill` and
  `tile` on saved forms, `seed`, `package`), `reopen`, `preflight`,
  `vault`, `upload`, `import-sheet`, `clean-tracker` and
  `chrome-passwords`.
- **`apply window`** (`apply.app_control`): the window read and driven as
  JSON. It answers only a window from source, never the built app.
- **Mail:** Gmail's emailed codes (`email_code`), employer mail, and the
  to-do tracker (`apply app --todos`). The Student build makes an emailed
  code a Needs-you item (D9).
- **Notifications** (the Mac's and ntfy), **the Daily sweep**
  (`apply schedule`), **the Dock keeper**, **Repairs** (off by default) and
  the retired Tracker Sheet.
- **Settings in `policies.yaml`:** `worker_mode`, `plain_chrome`,
  `fill_engine`, `ask_model`, `records_remote` and `live_runs`. The Student
  build fixes each one.
- **The Worker extension loaded unpacked** from the checkout, so a change
  runs without a store release.

## What developers test that students never do

- What the compile leaves out: `tests/test_student_build.py`, and a
  launch of the built app after a change to `INPUTS`.
- The build, its signatures and an update (`apply-agent/docs/app-build.md`,
  "Test an update").
- First run from the start: quit the app and move its data folder aside.
- The engine download and its signature (`fill_engine: workit`).
- The guards against hostile pages (`tests/test_submit_guard_hostile.py`).
- The Worker extension's store package (`tests/test_worker_extension_store.py`).

## Not built

- **Test Person on WorkIt.** The window has no sample data since W11, so a
  test needs an account with data on WorkIt, and the shared test account's
  profile changes with each developer's answers. A developer account
  whose WorkIt data starts as the sample's would give each developer a
  known Test Person in the window again.
- **Replay:** run a captured `{kind, version, data}` against the server's
  prompts, to compare a prompt change on the same form.
- **A developer Usage cap** of its own, so testing does not spend the
  shared free tiers that students' calls use.
- **`apply window` for the built app.** A developer drives the built app
  by hand: `app_control` is a developer part, and the Student build keeps
  it out on purpose.
- **A beta channel for testers** (W8 step 3), and a notarized download
  that opens on a Mac that never built the app (W8 step 2).

## The prompt route (built 2026-11-28, KAN-928)

`POST /apply-app/prompt {kind, version, data}` has the same body as
`/apply-app/ask`, builds the prompt with the same code (`_built` in
`backend/app/routers/apply_app.py`) and answers `{size, system, prompt,
schema}` without calling a model, so nothing counts against the Usage
cap. The Developer checkout's `claude` provider (`ClaudeCLI.ask_kind`)
sends each kind there, at the version `ask_model: workit` sends, and runs
what comes back with `claude -p`, on the model `claude_cli.model` picks
for its size. The prompts stay as the server built them, placeholders
included (`@NAME@`, D8): the app puts the values back into the answer, as
it does for `/ask`. The Student build never calls it: `claude -p` is a
developer part (`build.DEVELOPER`).

- **Who is a developer: a setting, `DESKTOP_APP_DEVELOPERS`** (decided
  2026-11-28): emails or account IDs, comma-separated, as `WORKIT_ADMINS`
  is, in the API's secrets (Infisical's `workit-prod/api`, and the root
  `.env` for a local API; `docs/secrets.md`). Every other account gets
  403, and Apply says to ask the team. Adding a developer is an Infisical
  edit and a deploy: no migration and no app release. Not `WORKIT_ADMINS`:
  that list opens the admin pages, and a developer no longer joins it to
  sign in (`apply-agent/docs/workit.md`). Not a flag in Supabase's
  `app_metadata`: setting one needs a script with the service key.
- **A developer has no Usage cap** (KAN-1048): the Model route counts
  their tokens in `model_usage` as it counts a student's, so the team can
  see what developers spend, but never refuses them at the cap, and their
  app reads 0% used. The retention purge keeps those counts past its 90
  days (the privacy policy says so). The per-minute limit still holds. To
  test the cap itself (its warning, a form filled with WorkIt AI off), sign
  in with the shared test account, which is not on the list. Their use comes out of
  the same free tiers as every student's (D6).
- **Each fetch is logged** with the developer's account id and the kind,
  never the prompt, as `/ask` logs its calls.
