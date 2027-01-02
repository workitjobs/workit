# CLAUDE.md — GitHub Actions

Loaded on top of the root `../CLAUDE.md` when working in `.github/`. The jobs
themselves are in `workflows/*.yml`; this file holds why they are shaped that
way and what bites.

## The cost goal: as close to $0 as possible (KAN-1035)

The repo will go private, and then every minute on a GitHub runner costs
money. **The goal is a bill as close to $0 a month as possible, so Linux
minutes count too**, not only Mac ones. GitHub Free includes $12 of runner
time a month, about 2,000 Linux minutes for the whole organization. That is
a limit to stay well under, not a budget to use up.

- **Rates a minute** (GitHub's list, 2026-12-25): Linux $0.006, Windows
  $0.010, macOS $0.062. Each job is rounded up to a full minute, so many
  short jobs cost more than one longer job. A self-hosted runner's minutes
  are free.
- **A month at these rates** (estimated 2026-12-25 from the runs since
  2026-11-25): about 7,800 Linux and 4,700 Mac minutes for `ci.yml`, about
  2,200 Mac minutes for the two nightly test runs, and about 3,900 Linux
  minutes for everything else.
- **Before you add a job, a trigger or a schedule**, ask whether it must
  run, whether it can run less often, and whether it can run on Linux or on
  a self-hosted runner. Give a new job a path filter, so that a PR that
  can't break it skips it.
- Never save minutes by cancelling a run that deploys, publishes or writes
  data (the next section).

## Which workflows cancel an older run (KAN-1035)

A run that only tests may be cancelled. A run that writes data, deploys
production or publishes is never cancelled once it starts: that could leave
it half done.

- **Cancel:** `ci.yml` and `mac-tests.yml` (one group per PR, by the PR's number, since two
  forks can share a branch name), `publish-extension.yml`'s PR check (a
  group per PR) and `deploy-preview.yml` (the last run wins).
- **Never cancel:** `deploy.yml`, `publish-app.yml`, `publish-engine.yml`,
  `publish-extension.yml`'s publish, and every workflow that writes data or
  opens PRs.
- **A PR run never shares a group with a run that must finish.** GitHub
  keeps one waiting run per group and cancels the one already waiting, and
  `cancel-in-progress: false` protects only the active run. Two
  still share: `scrape.yml` (KAN-1118 fixes it) and `job-alerts.yml`, where
  the risk is low, since it has no schedule and runs rarely.
- **No `if: always()` in `ci.yml`:** such a step keeps running after a
  cancel. Use `!cancelled()`.
- A cancelled run is not a failed one: the merge rule reads the newest
  commit. Quick pushes can hide which commit broke a test, because the runs
  between them do not finish.

## The Mac tests (`workflows/mac-tests.yml`)

KAN-1150, 2026-12-26: `apply`, `apply-hostile` and `extension` run on the
developers' own Macs, self-hosted runners, never on GitHub's unless a person
adds `run-on-github-mac` to the PR. `docs/developer_mac_runners.md` has the
rules, the labels and a Mac's setup (`scripts/mac-runner.sh`). What a change
here must keep:

- **Only `scripts/mac-place.mjs` picks the Mac,** and an unread label fails the
  run: it never guesses. A rule changed there changes `mac-place.test.mjs` and
  the doc's table too.
- **No fork's PR reaches a developer's Mac** (the `place` job's `if`). While the
  repo is public, read an outside PR's changes under `.github/` before you
  approve its run: it can take that line out.
- **A step must be safe on a person's Mac,** which keeps its files between jobs:
  no `sudo`, no write outside the checkout and the runner's folder, and
  `runner.environment` where GitHub's Mac needs something else
  (`actions/setup-python` works only in `/Users/runner`).
- **`-n 3`, never `-n auto`:** a developer's Mac has 10 cores or more, and more
  processes made plain Workers miss their timing (below).
- The workflow's `paths:` and the `place` job's filters name the same files: a
  path in only one of them starts nothing.

## A closed PR's runs (`workflows/cancel-closed-pr.yml`)

Closing a PR without a merge cancels every run of its branch that a
`pull_request` event started, in any workflow (KAN-1150). It finds them by
branch, so a second open PR from the same branch loses its runs too: run them
again. A merged PR's runs go on, and a fork's are left alone (its token can
cancel nothing).

## CI (`workflows/ci.yml`)

**A draft PR runs no job in `ci.yml` or `mac-tests.yml`, on any system**
(KAN-1035): the team treats a draft as unfinished, and drafts used 53% of
CI's Linux minutes and 59% of its Mac minutes (200 runs, 2026-12-20 to
2026-12-25). Run the tests on your own computer while the PR is a draft.
Marking it ready starts a full run, and so does each push after it.
Claude asks which one to open (root `CLAUDE.md`, Conventions).

- Each job with no `needs` has `if: github.event.pull_request.draft ==
  false`. A job that needs one of them skips with it, so a new job either
  needs one or takes the same `if:`. A job whose own `if:` uses
  `!cancelled()` or `always()` would run even so: add the draft check there.
- **A required check that a filter can skip runs when `setup` fails**
  (KAN-1168): `!cancelled()`, the draft check, then `needs.setup.result !=
  'success'` or its filter. GitHub counts a skipped check as passed, so with
  the filter alone a broken `setup` would let an untested PR merge.
  `frontend` and `api-worker` have this form. Other jobs name only their filter: `setup`
  itself is red then.
- `ready_for_review` stays in the trigger's `types`: it is not a default
  type, and without it marking a PR ready would start no run.
- A skipped job counts as passed, so a draft's checks look green though
  nothing ran. After you mark a PR ready, wait for the new run, its Mac jobs
  too (they are not required checks), before you merge.
- Re-running a draft's old run still skips every job, because a re-run keeps
  the first run's event. Mark the PR ready or push instead.

`scout/` has no job of its own: the backend installs it, so the backend job
lints and tests it too. **`scraper/` has none either** (KAN-1168): its tests,
lint and format check are steps of the backend job, since a job of 18 seconds
was billed a full minute on every PR. They run only when the `setup` job's
`scraper` filter matches, and each path in that filter must be in the
`backend` filter too, or the backend job never starts for it. They run
through `uvx`, outside the backend's venv, so they still prove that the
package needs nothing installed. The `api-worker` job type-checks the API's Cloudflare
Worker (`backend/cloudflare/`, `npm run check`), which nothing else builds
before the deploy on `main`, and checks that `deploy.yml` sends every
`FORWARDED` name (Deploy to Cloudflare). It runs only on a PR that touches
what it reads (the `api_worker` filter): the Worker's folder, `deploy.yml`,
the check script, `.nvmrc` or `ci.yml`.

The backend job runs `pgvector/pgvector:pg15` as a service on port 54330,
the same image and port as the local test container, and sets
`TEST_DATABASE_URL` to it. The tests migrate their own database to head on it
(`backend/CLAUDE.md`, "Tests against real Postgres"). Because `CI` is set
there, a test database that cannot be reached fails the job instead of
skipping the tests.

**The backend job runs only on a PR that touches `backend/`, `scout/`,
`scraper/`, the fill-engine submodule's pin, `.nvmrc`, `ci.yml`, the
`actions/tectonic` action or an extension file its tests read** (the `setup` job's `backend` filter). The API
installs both packages (`workit-scout` and `workit-scraper`, path
dependencies in `backend/pyproject.toml`). The extension files are
`src/background/` and `src/shared/` (`test_engine_profile.py` runs the
extension's `engine.js`) and `store/build.mjs` (`test_apply_engine.py` reads
its `BANNER`); until KAN-1168 the filter left them out, so a PR that broke
those tests merged with the job skipped. The root `.env` is absent in CI, and
the Fill engine test skips without the submodule. A new path dependency joins
the filter too.
**The backend job checks out the fill-engine submodule when
`FILL_ENGINE_TOKEN` is set** (KAN-756), pinned as the other engine jobs
pin it, and sets up Node 22: the Rules table's tests read the engine's
`dist/rules-table.json` and run its round trip on the built engine
(`backend/tests/test_rules_watermark.py`). Without the token those tests
skip and the rest of the job runs. Only 3 of the 40 PRs merged before
2026-11-04 touched either folder; the rest waited about 7 minutes for a
job their change could not fail. A skipped job passes a required check. A
new backend test that reads a file outside those folders adds that folder
to the filter, or a PR that changes the file merges untested.

The backend job runs pytest with one worker per core (`-n auto`,
pytest-xdist). One at a time, its 2,368 tests took 6.5 of the job's 7.3
minutes (2026-11-04): about 40% resume tests that each compile a real PDF
(about 1 s), the rest database tests that each emptied every table after
them. Since KAN-1168 a test empties only the tables it filled, and the PDF
tests check Tectonic once a worker, not once a test. Each worker imports
`tests/conftest.py` on its own, so each makes and migrates its own randomly
named database and the workers share no table.

The backend job installs real Tectonic with `backend/scripts/fetch_tectonic.py`
(the `actions/tectonic` action, kept in the Actions cache) before pytest.
**`workflows/tectonic-cache.yml` saves that cache on `main`** (KAN-1168) when
a file in its key changes. GitHub gives a PR only its own caches and `main`'s,
and no run on `main` made one, so each PR's first run fetched Tectonic again
(a median 63 s, against 22 s from the cache; 21 runs, 2026-12-26). From the
cache the action only runs the script's `--check`, an offline compile. GitHub
deletes a cache that nothing read for 7 days, and the oldest ones past 10 GB
for the repo: `gh workflow run tectonic-cache.yml --ref main` makes it again,
and until then a PR only runs slower. Because `CI` is set, the resume
template text test fails, never skips, when Tectonic is missing
(`backend/app/services/resume_render/CLAUDE.md`).

The `extension-store-build` job (KAN-463) builds the Chrome Web Store package
(`autofiller_extension/store/build.mjs`), which fails if a packaged file names
localhost, vercel.app or "Prototype", and runs `store-build.spec.ts` and
`extension-id.spec.ts`. The package needs the private fill-engine submodule,
which the default token can't read, so the build steps run only once a
`FILL_ENGINE_TOKEN` secret (read access to workitjobs/fill-engine) is set;
without it they show as skipped and the job checks the extension ID only.
The build first runs `npm ci` in `store/` for esbuild, which minifies every
packaged script (KAN-744). The job runs only when the `extension_store`
filter matches: `autofiller_extension/`, `.nvmrc`, `ci.yml`, and
`frontend/src/lib/autofill-extension.ts`, which `extension-id.spec.ts` reads.

**`ci.yml`'s `setup` job answers what the other jobs ask first** (KAN-1168):
whether `FILL_ENGINE_TOKEN` is set (its `engine` output) and which parts the
PR touches (`dorny/paths-filter`, one output per filter). It was two jobs,
`engine` and `changes`, of 3 and 7 seconds, and GitHub bills each job at
least a minute. So a new question for the whole run is a step here, never a
job. It names `contents: read` beside `pull-requests: read`: naming one
permission removes every other, and without `contents` its checkout works
only while the repo is public.

**Without `FILL_ENGINE_TOKEN`, the engine's tests are skipped, never green.**
`extension-nightly.yml` and `apply-nightly.yml` each first call
`workflows/engine-token.yml` (a reusable workflow, job `engine`), which
answers whether the secret is set and, when it isn't, writes "SKIPPED: ..."
to its job summary and a warning. `ci.yml` does the same in a step of its
`setup` job. A job that needs the engine depends on it
(`needs.engine.outputs.set == 'true'`, in `ci.yml`
`needs.setup.outputs.engine == 'true'`), so it shows as skipped instead of a
run of tests that did nothing. `live-canary.yml` checks the secret in its
one job's first step, which fails the run without it (KAN-1168). Those jobs share their setup after the
checkout (Node, `autofiller_extension/test`'s `npm ci`, Playwright's
Chromium) in the composite action `actions/extension-setup`; the checkout
stays in each job, since a local action can't check out its own repo.

The `extension` job (`mac-tests.yml`, KAN-464) runs the smoke specs listed in
`autofiller_extension/test/ci-smoke.txt` headless (both projects) on the
engine the submodule pins. `ci.yml`'s `extension-store-build`, on Linux, fails if a PR
moves the pin to an engine commit whose committed `dist/` differs from what its
`src/` builds: that check must never wait for a Mac. The `extension` job runs only on a PR touching `autofiller_extension/`
(the engine pointer included) or `mac-tests.yml`: the `place` job
(`dorny/paths-filter`) decides, and a skipped job counts as passed. The whole
suite is about 40 minutes on one worker, so PRs get the smoke
set (an 8-minute limit, KAN-736) and `workflows/extension-nightly.yml` runs
every spec on 3 workers, but not the `speed.extension.spec.ts` timing harness
(it checks nothing and runs only with `SPEED_OUT` set, KAN-1168), every night at
07:41 UTC (and by hand: `gh workflow run extension-nightly.yml`). Both need
`FILL_ENGINE_TOKEN`, as `extension-store-build` does, and are skipped
without it. Both need a Mac (the nightly's is GitHub's `macos-latest`): on Linux, Chromium
asks `accounts.google.com` on its own (which `practice.extension.spec.ts`'s
request list catches) and a field a panel row scrolls to doesn't come into
view (`panel-reopen`, `workday-show`), found in the Playwright image
2026-10-31. On CI each spec gets two retries; a broken one fails all three.

**`timeout-minutes` on this job was never validated against a real run
until 2026-11-03** (KAN-447): every PR before that one shows the job as
skipped (no `FILL_ENGINE_TOKEN` yet), so the original 30-minute figure
was a guess, never measured. The first real run reached 329 of 388 tests
at the 30-minute mark and was cancelled; raised to 45, which is what
showed the full suite needs about 40 minutes on one worker — the measurement
KAN-736 then acted on by moving PRs to the smoke set above, at an 8-minute
limit. Raise that 8 if the smoke set itself ever gets close, rather than
guessing a second time.

**`actions/checkout@v4`'s own submodule handling can silently land `fill-engine`
on the wrong commit, and `fetch-depth: 0` alone does not fix it** (found
2026-11-08, revised 2026-11-09): without `fetch-depth: 0`, the submodule
fetch is shallow too, and when the pinned commit isn't on the default
branch's shallow history (true as soon as `main` moves past it, which it
usually has) it silently checks out the submodule's current branch tip
instead — no error, no warning. A run pinning `fill-engine@0.3.26` built
and tested `0.3.30` instead. Adding `fetch-depth: 0` to the checkout
**did not stop this from recurring** on a later run, for a reason not yet
root-caused (a plain local `git clone` + `git submodule update --init`
reaches the pinned commit fine, so it isn't simply "the commit is
unreachable" — something in `actions/checkout`'s own submodule step
behaves differently). Rather than keep chasing that action's internals,
every job now forces it explicitly right after the checkout: read the
gitlink `git ls-tree HEAD` actually records, then `git -C
autofiller_extension/fill-engine fetch --depth 1 origin <that SHA> &&
checkout --detach <that SHA>`. This is the "Pin fill-engine to the commit
this branch actually records" step in `ci.yml` (`extension-store-build`)
and `mac-tests.yml` (`extension`), the `apply-setup` action (`apply-fast`,
`apply`, `apply-hostile` and `apply-nightly.yml`), `extension-nightly.yml`,
`live-canary.yml`, `publish-extension.yml` and `publish-engine.yml` — seven places, one pattern. If `actions/checkout`
ever fixes this upstream, these steps are redundant but harmless; don't
remove them without confirming a real run's build log prints the version
`git ls-tree HEAD` actually names, not just that the step exists.
A plain local `git submodule update --init` was never affected (no
`--depth` flag, so it always resolves the real pinned commit) — this was
CI-only, and the most serious place it bit was `publish-extension.yml`,
which could have shipped students an unreviewed engine build with no
record of having done so.

**The pin step's paths are repo-root-relative; a job's `defaults.run.working-directory`
breaks it silently** (found 2026-11-09, fixed 2026-11-10): `extension-store-build`,
`extension` (both files) and `apply` each set a job-wide working directory
(`autofiller_extension`, `autofiller_extension/test`, `apply-agent`), and the
pin step's `git ls-tree HEAD autofiller_extension/fill-engine` and `git -C
autofiller_extension/fill-engine ...` resolve those paths against *that*
directory, not the repo root — so in `autofiller_extension/test` it looked
for `autofiller_extension/test/autofiller_extension/fill-engine`, found
nothing, and failed every run with "fatal: cannot change to
'autofiller_extension/fill-engine': No such file or directory" right after a
successful submodule checkout. Fixed by adding `working-directory: .` on the
pin step itself in every job that sets a non-root default (five of the seven:
all but `publish-extension.yml` and `publish-engine.yml`, which set no
job-wide default). A step's own `working-directory:` is always resolved from
`$GITHUB_WORKSPACE`, never nested inside the job's default, so this is safe
to copy into another place if one is ever added. The `apply-setup` action's
copy sets it too.

The fill-engine repo has its own CI (its `.github/workflows/ci.yml`):
typecheck, the same stale-`dist/` check, and its tests, on every PR.

**Apply (`apply-agent/`, KAN-535) is three jobs side by side: `apply-fast`
on Ubuntu and Windows (`ci.yml`), `apply` and `apply-hostile` on a developer's Mac
(`mac-tests.yml`)** (KAN-837, 2026-11-17; Windows since KAN-956, 2026-12-23).
**Only what needs a Mac runs on one:** a runner takes one job at a time, on a
Mac that someone also works on. So:

- **`apply-fast` (Ubuntu)** runs `uv run ruff check .`, the fast tests and
  the tile's tests, on any PR that touches `apply-agent/`, the engine
  pointer, the backend's `truth.py`, `ci.yml` or the
  Apply setup actions (the `apply` output: `apply_agent` or
  `apply_shared`), or one of the website's, extension's or scraper's files
  that a fast test reads. Those are named one by one in `apply_agent`
  (KAN-1168); the Mac jobs have filters of their own in `mac-tests.yml`. A fast
  test that reads a new file outside `apply-agent/` adds it there. The fast tests are a fixed list of the files that need no
  browser, no network and no `claude` CLI. In a Linux container with 4
  CPUs (2026-11-17) they took 34 s and the tile's 57 s, against 69 s and
  60 s on the Mac runner; the one difference was
  `test_restart.py`'s first test, which needs Google Chrome installed
  (Ubuntu's runner has it, the container did not). **It never installs the
  browsers**: some of the fast tests' files have browser cases that skip
  without one, and with the browsers installed first they ran in parallel
  and hung the fast tests at 96% until the step's 5 minutes ran out
  (2026-11-15). **When the step times out, read its `--durations=15`
  list** in a passing run of the same branch against another PR's: on
  2026-11-26 `test_profile.py`'s save loop starved the threads it waited
  for and took 140 s instead of 8 s, and once past the 5 minutes. A test
  that loops until other threads finish pauses between turns.
- **`apply-fast` runs on Windows too** (KAN-956, 2026-12-23): a matrix of
  `ubuntu-latest` and `windows-2025` (the image `publish-app.yml`'s
  `build-windows` uses), so both run **the same two lists**. A test that
  can't run on Windows skips itself there with its reason (a POSIX signal,
  the Mac's Dock or capture, Unix file modes); one that only assumed a POSIX
  computer was fixed to run on both, never skipped. So a new file joins
  both OS's at once, and the next Mac-only change turns Windows red before
  a publish finds it. Its steps run in bash (Windows' default is
  PowerShell), with `PYTHONUTF8=1` (P13 of `../docs/windows_desktop.md`)
  and longer limits; ruff runs on Linux only; `fail-fast: false`, so a red
  Windows run never cancels the Linux one. The checks are
  `apply-fast (ubuntu-latest)` and `apply-fast (windows-2025)`. **Not a required check yet:**
  it becomes one in the ruleset after a week of green PR runs, since a
  test timed in real seconds may be flaky on the slower runner.
- **`apply` (macOS)** runs `test_plain_focus.py`, `test_plain_guards.py`,
  `test_plain_routing.py` and `test_upload_origin.py`, the last three on a
  real plain Worker (KAN-667; `test_upload_origin.py`'s hostile upload pages
  also run on CDP, KAN-795, in a parallel step of their own, since only
  plain-Worker cases need one process). macOS, because a plain Worker
  starts through `open` and the browser's `.app`; a step fails the job if
  the browser is missing, since these tests skip without it.
- **The Mac jobs run only on a change a Mac step can read** (the
  `place` job's `apply` output): the same paths as `apply-fast`, less
  `apply-agent/window/**`, the built student page, `apply-agent/docs/**` and
  Markdown under `apply-agent/`. Those have their own checks
  (`apply-window`, and `apply-fast`'s `test_app_window.py`), so a PR that
  changes only them, as #637 did, starts no Mac job. A second
  `dorny/paths-filter` step (`apply_code`) takes them out with `!` patterns
  under `predicate-quantifier: every`; in the first step's default
  (`some`) a `!` pattern takes nothing out. A new folder that no Mac step
  reads can join its `!` list.

The tests read the engine's saved forms, so every Apply job needs the
fill-engine submodule: each needs `FILL_ENGINE_TOKEN` and is skipped
without it. Their setup is two actions shared with `apply-nightly.yml`:
`apply-setup` (the engine pin, Python, `uv sync`) and, in the Mac jobs
only, `apply-browsers`, which installs Chrome for Testing (cached by
`uv.lock`). A test file that needs no browser, network or `claude` CLI joins
`apply-fast`'s list; one that needs a plain Worker joins `apply`'s
Plain-Worker step.
**`test_submit_guard_hostile.py` runs in its own job, `apply-hostile`**, apart
from `apply` (KAN-780, 2026-11-14), so two shared Macs can take one each. On
one Mac they run one after the other.
**`test_site_view_webkit.py` runs in `ci.yml`'s `web-view` job, on GitHub's
Mac** (KAN-1150, 2026-12-26; D36, 2026-12-02): the website's web view in WebKit
against its hostile pages, in pywebview windows. It is the one PR job that spends
Mac minutes, about $0.20 a run once the repo is private, so it runs only when the
`web_view` filter's files change. It stays off developers' Macs: its windows take
the focus, and with the focus forbidden macOS suspended the page and 23 tests
failed. **A web view test that needs no window stays out of it:** the rules go in
`test_site_view.py` (`apply-fast`, any OS), and what needs macOS's own classes in
`test_site_view_mac.py` (the `apply` job, a developer's Mac).
**`apply-hostile`'s limit was 25 minutes** (KAN-780, 2026-11-10; raised from 15 on
2026-11-11, to 35 on 2026-11-13, and back to 25 on 2026-11-14): the job took 16 to 20 minutes once the hostile pages'
plain-Worker cases ran there (it was raised to 35 for that), about 6 after
KAN-780 (below), about 13 once the guard holes' pages ran on every CDP
path (KAN-710, KAN-783), and 22 once KAN-793's and KAN-795's pages
took the hostile step to 710 cases (2026-11-14), and about 15 once each page
ran once on PRs, for as long as it can send (303 cases, 486 s). Each step has its own
limit too, so a hang fails in that step. But the steps' limits came to 38
minutes under the job's 25, so the job's limit could stop a run whose every
step was inside its own. **Since the split, every step of both jobs has a
limit, setup included, and each job's limit is the sum of its steps'**
(`apply` 55, `apply-hostile` 34): a hang fails in its own step, and the job's
limit never fires first. A step added to either job adds its limit to the
job's.
**Every Apply test file runs on PRs** (KAN-1139, 2027-01-01), and
`apply-agent/tests/test_ci_lists.py` (in `apply-fast`) fails on a file that no
workflow names. Before, 69 files were in no list, and 17 of their tests had
broken unseen. First the tests nobody needed were cut; then the Filler,
rehearsal, run, sign-in and window files became `apply`'s "Forms, runs and the
window" step (11 minutes on a developer's 10-core Mac, 5 processes), the guards'
review files joined `apply-hostile` (about 2 minutes), and the live tile,
Record, Regenerate and reopen files joined the Plain-Worker step (about 2.5
minutes). These are measured on a developer's Mac; no run on GitHub's has
timed them yet, and its slower cores are why the limits are loose.

Each test step has its own `timeout-minutes` and skips tests marked
`nightly` (KAN-780). The fast tests (`pytest -n auto`,
pytest-xdist) and the hostile pages (`-n 3`) run in parallel, but plain-Worker cases always run one at
a time in one process (the hostile pages' `xdist_group`, `--dist
loadgroup`, and the plain-Worker step without `-n`): in parallel, plain
Workers' trusted typing missed its field. The tile's tests, which time
frames in real seconds, have their own one-process step too. Before KAN-780 the job took 16 to 20 minutes,
10 to 15 of them in the hostile pages' matrix. PRs now run every hostile
page on its own path and every path at least once, a pair only where its path
presses something the page holds (`APPLIES`, `apply-agent/CLAUDE.md`);
`workflows/apply-nightly.yml` (07:53
UTC, or `gh workflow run apply-nightly.yml`) runs every `nightly` test,
with a 90-minute step: its plain-Worker cases run one at a time. 887 took
about 65 minutes on the runner (KAN-841; at 30 it stopped at 57% every
night); leaving out the pairs whose path finds nothing took them to 574,
and the timed session copies' going to 512 of 787 (KAN-780, 2026-11-14).
The pages of PR 477's guard holes (KAN-710: `GUARD_HOLES` in
`test_submit_guard_hostile.py`, among them a page that sets the guards' old
`window.__apply*` flags itself) are never only nightly: PRs run each one
once, on the path that reaches its hole (until 2026-11-14, on every CDP path:
a mutation study found the other paths caught no fault the one didn't,
`apply-agent/CLAUDE.md`). Leaving out the pairs whose path finds nothing on
its page, each page once on PRs, a wait as long as the page's own timers and
one timed session copy took the step from 710 cases to 303 (KAN-780,
2026-11-14). The holes that hang on how a plain Worker carries the guards'
state, touches, controls and network rules (`PLAIN_HOLES`) also run on one
plain-Worker path; the rest of their plain-Worker pairs run nightly, since the
guard script is the same on both kinds of Worker. A page added for a new
guard hole joins `GUARD_HOLES`, and `PLAIN_HOLES` too when it is about a plain
Worker. With all 38 on a plain Worker the hostile step took 551 s on CI
(2026-11-11) and hit its 9-minute limit, so only `PLAIN_HOLES` run there on
PRs. Even then the step took 505 s for 350 cases, and 547 s for 398 once
KAN-783's eight pages joined (about five times its time on a 14-core Mac),
so its limit was 12 minutes. KAN-793's and KAN-795's pages took it to 710
cases, 1199 s on CI (2026-11-14; 6 minutes on a 10-core Mac, and the runner
starts 3 processes): from 2026-11-11 every apply job stopped at 60 to 70% of them
when the 12 minutes ran out, and PRs merged with it red. So its limit went
to 25 minutes, and back to 12 once each page ran once (303 cases, 486 s,
2026-11-14). On a 10-core Mac the cases mostly wait (the run used about one
core), but **not on the runner: 8 processes on its 3 cores were no faster**
(2026-11-15: 220 cases in 237 s, as 303 had taken on 3). The held-page tests
ran half again as long, and three plain-Worker cases missed their timing: a
service worker's post came later than its control's 8 s and landed in the next
test, before its guard was on, and trusted typing missed its field. So the step
stays at three processes, on a developer's Mac too. The CDP cases keep the page's time on
Playwright's clock, where a timed send fires by that clock whatever the
runner's speed, and three controls on every PR fail if the real time left
after the clock is too short (`apply-agent/CLAUDE.md`, "The submit guard's
hostile pages"). The other controls run nightly, and every control on a PR
that changes what the control reads (the `hostile_pages` filter: the hostile
pages' file, the test modules it and `conftest.py` import, `uv.lock`'s
Playwright, the setup), in a step of its own that runs even after a red
hostile step.
The Plain-Worker step's limit is 12 minutes (101 tests took 233 s,
2026-11-14; KAN-1139's eleven files add about 190 s). While the hostile step ran out of time, no step after it ran
on CI, so what broke there stayed hidden: a fixed 300 ms wait for an
auto-save in `test_plain_typing.py` failed the first time it ran again. A
fake that a page saves to keeps the newest save and the test waits for the
answers, never a fixed time. A
test safe only on its own (a fixed port or path) can't join a parallel step.

**The `apply-window` job** (KAN-867) checks the student page, the Student
build's window (`apply-agent/window/`, Vite + React). On Ubuntu, in that
folder, it runs `npm ci`, `npm test` (the view model's and bridge's tests,
Node's own runner), `npm run build`, then `git diff --exit-code` on
`apply-agent/src/apply/student_page/`. That folder holds the built page,
one self-contained HTML file committed into the Python package so a
Student build ships it with no Node. So a PR that changes the page's source
without rebuilding, or rebuilds it differently, fails here. The build bakes
in Brandfetch's public client id from the repo secret
`NEXT_PUBLIC_BRANDFETCH_CLIENT_ID` (Infisical's `workit-prod/github`), as
`deploy.yml` builds the website with it. The committed page is built with it too, so a local rebuild must set it
(`apply-agent/docs/apply-window.md`), or the diff fails. It runs only when
the `setup` job's **`apply_window` filter** matches: `apply-agent/window/**`,
the built page, `frontend/src/shared-ui/**` (the tokens and parts the page
shares with the website, KAN-944: a change there changes the built page),
`.nvmrc` (its Node) or `ci.yml`. It needs no fill-engine
submodule and no Python, so it has its own filter, and an Apply change that
leaves the page alone skips it. A change to the page alone starts no Mac
job (the `place` job's `apply` output, above). The build is deterministic on a
Mac. A Linux build that differs from a Mac's would show here first.

**Lint runs last in `apply-fast` and `backend`, and after a
failed test step too** (`if: ${{ !cancelled() && steps.<setup>.outcome ==
'success' }}`; 2026-11-28). Lint ran first, and a failed step skips every
step after it, so one ruff finding (#785's, RUF059) hid `apply-fast`'s
tests on every PR from #785 to #789: #786, #788 and #789 merged with test
failures no run showed. A new test step in these jobs takes the same `if:`,
so one failed step never hides the next. The backend job's scraper steps
leave out the setup's outcome, since they do not need `uv sync`.

**Only `frontend` and `api-worker` are required to merge into `main`**
("Main is protected", below). A PR whose other checks are red still merges,
so "merge only on a green check" (the root `CLAUDE.md`) is a habit for them.

The frontend job runs the website's tests (`npm test`, since 2026-12-24: it
ran none before, so a broken one merged green). It runs only on a PR that
touches `frontend/`, `.nvmrc`, `ci.yml` or the root `.editorconfig`, which
Prettier reads (the `frontend` filter, KAN-1168): 108 of 187 PRs touched
neither `frontend/` nor `.nvmrc`. Code there that starts to read a file
outside `frontend/` adds that file to the filter.

The frontend job runs `format:check`, so an unformatted file fails the PR.
Run `npm run format` before pushing. Markdown docs are in
`frontend/.prettierignore`, so Prettier never rewrites prose.

## Deploy to Cloudflare (`workflows/deploy.yml`, KAN-169)

A push to `main` that changes either half deploys both to Cloudflare Workers Paid
(`../docs/adr/0004-host-on-cloudflare.md`): the API job builds
`backend/Dockerfile` into a Container behind the Worker in
`backend/cloudflare/` (`api.workitjobs.ai`), and the web job builds the app
with OpenNext and deploys it (`workitjobs.ai`). A branch never deploys on
push, because each deploy overwrites production. To try one before merge, run
it by hand: `gh workflow run deploy.yml --ref <branch>`. Every run shares one
concurrency group (`deploy-cloudflare`), whatever its ref: a group per ref let
a branch run and a push to `main` deploy at once, so the app could end up on
one's code and the API on the other's.

- **A push that changes neither half deploys nothing** (the workflow's
  `paths`, KAN-1168): 134 of 299 pushes from 2026-11-16 to 2026-12-26 changed
  neither. A new file outside those paths that the image (`backend/Dockerfile`'s
  `COPY` lines) or the website's build reads joins the list, or a change to it
  waits for the next deploy. **Never deploy only the half that changed** by
  comparing with the push before: GitHub cancels the older waiting run, and a
  change to the other half in it would never deploy.
- **Run it by hand** (`gh workflow run deploy.yml --ref main`) after a changed
  secret, which changes no file; after a failed deploy, or one GitHub held
  (`action_required`), since the next push may start none; after a try of a
  branch, to put `main` back, since the next merge may not; and after a push
  of more than 300 files with no deploy, since GitHub matches `paths` against
  the first 300 only.
- **The API job checks out the fill-engine submodule** with
  `FILL_ENGINE_TOKEN`, pinned to the commit `main` records, because the image
  copies the engine's Rules table from it (`backend/Dockerfile`, KAN-756). A
  missing table fails the image build, never a deploy without it. The pin
  step's fetch needs the token the checkout leaves on the runner, so
  the next step removes it (KAN-1106); `persist-credentials: false` would
  make that fetch fail on the private repo. **Since v6 `actions/checkout`
  keeps the token in `$RUNNER_TEMP/git-credentials-*.config`**, and
  `.git/config` only names that file: a removal that cleaned `.git/config`
  alone found nothing, passed and left the token for `npm ci` (found
  2026-12-21, before it shipped). So the step also checks that git can no
  longer read the private repo. Read this step again at each major
  `actions/checkout` update: no PR runs `deploy.yml`. A step that must reach
  fill-engine again goes before the removal.
- **Secrets:** `CLOUDFLARE_API_TOKEN` (account token from the "Edit Cloudflare
  Workers" template, scoped to the WorkIt account and the `workitjobs.ai`
  zone) and `CLOUDFLARE_ACCOUNT_ID`, which wrangler reads from the env.
  **Only the steps that call Cloudflare get them** (`ensure-worker.sh`,
  `wrangler whoami`, the runtime-secrets steps and the two deploys), never
  as workflow-level `env`: the token can rewrite both production Workers,
  and at workflow level `npm ci`'s install scripts and the website's build
  saw it too (KAN-1106). A new step that calls wrangler or the Cloudflare
  API names both in its own `env`; without them wrangler stops with "you
  must be logged in" in CI. The workflow's `GITHUB_TOKEN` is
  `contents: read`, and its actions are pinned to full commit SHAs with
  the release in a comment (`actions/checkout@<sha> # v7.0.1`), since a
  tag can be moved to other code. To update one, take the SHA from
  `gh api repos/<owner>/<action>/git/ref/tags/<tag>` (an annotated tag
  answers with a tag object; follow it to its commit).
- **The API's runtime values are the `API_*` repo secrets** that Infisical's
  `workit-prod/api` sync writes (key schema `API_{{secretKey}}`,
  `../docs/secrets.md`, which lists every key). The step names each
  `API_*` secret in its `env`, one per name in the Worker's `FORWARDED`
  list (`backend/cloudflare/src/index.ts`) less the `vars` in
  `wrangler.jsonc`, drops the prefix and any empty value (GitHub passes a
  missing secret as `""`, so a name Infisical doesn't hold costs nothing),
  and pipes the JSON to `wrangler secret bulk`
  **before** the deploy: the image rollout restarts the containers with the
  secrets of that moment, and a secrets-only version restarts none, so set
  after, the new values reach no container until each sleeps (found
  2026-10-21). With no `API_*` secret at all the step fails, since the sync
  then wrote nothing. `secret bulk` never deletes a secret, so a key removed
  from Infisical keeps its old value on the Worker until someone deletes it
  in the Cloudflare dashboard. **To change a value, change it in Infisical**
  and run this workflow; never `gh secret set` an `API_*` secret, which the
  next sync overwrites, and never put a value in the workflow. `DIRECT_URL`
  never goes in `/api`: migrations stay a local step. The web job does the
  same with the `WEB_*` secrets (`workit-prod/web`) and skips when there is
  none. **Never `toJSON(secrets)`:** until KAN-1106 both steps read every
  repo secret that way, the Chrome, fill-engine and Cloudflare keys
  included, and on 2026-12-19 GitHub held a push's deploy as "may be
  malicious" for it (a by-hand run went through). **A new API key joins
  the step in the PR that adds it to `FORWARDED`**; CI's `api-worker` job
  fails when the two differ (`scripts/check-deploy-secrets.mjs`). A new
  `/web` key gets its `WEB_<NAME>` line in the web step by hand, with no
  check. `/web` holds `GOOGLE_CLIENT_SECRET` since 2026-12-19 (KAN-1105), so
  each deploy sets it from there. The old single secret, `CF_API_SECRETS_JSON`, is no longer
  read; delete it after the first good deploy from the `API_*` secrets.
- **`NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`,
  `NEXT_PUBLIC_BRANDFETCH_CLIENT_ID` (KAN-442) and
  `NEXT_PUBLIC_TURNSTILE_SITE_KEY` are repo secrets from Infisical's
  `workit-prod/github`** (KAN-928, 2026-11-28; repo variables set by hand
  before). Next inlines them at build time and all are public by design,
  but Infisical syncs only secrets, so each one lives in one place
  (`../docs/secrets.md`). GitHub masks them in
  logs, which changes nothing. `deploy.yml` and `deploy-preview.yml` stop
  before the build unless the Supabase pair works: the URL a plain
  `https://<project>.supabase.co`, the key a publishable key or the anon
  JWT (never a service key, which would ship to every browser), and
  Supabase taking the pair. Only empty values were refused until
  2026-11-29, when a reference's text in the URL passed, and every page
  behind the proxy answered 500 for half an hour (`../docs/secrets.md`,
  References). Setting them as Worker secrets would do
  nothing. Without the Brandfetch one, every company
  logo falls back to what the scraper found. The Turnstile site key and the
  API's `TURNSTILE_SECRET_KEY` go in together: the secret alone makes every
  signup answer 400, since the form then sends no token.
- **A new Worker's first deploy needs `scripts/ensure-worker.sh`.** For a
  Worker that does not exist yet, Cloudflare answers wrangler's secrets lookup
  with "No access to the specified resource" rather than "not found" when the
  token is an account token, and the deploy fails. The script uploads a
  one-line placeholder first, only when the Worker is missing from the
  account's script list. A failed lookup is never read as "missing": it
  stops the deploy, because the placeholder answers 503, and put over the
  live Worker it would take the site down until the real deploy lands.
- **The token's account permissions must be scoped to the account**, not to
  the `workitjobs.ai` zone. Scoped to the zone, Workers Scripts Write grants
  nothing and every call answers "No access" (found 2026-10-21). Zone scope is
  right only for Workers Routes Write.
- **The health check** polls `https://api.workitjobs.ai/health/db` for five
  minutes, the database route because `/health` answers 200 with every
  secret wrong (it did, with `[SENSITIVE]` placeholders). Five minutes,
  because a fresh Container takes a while to start and a rollout replaces
  instances in steps; a red API job with a green deploy step usually means
  the rollout is not finished.

## Deploy preview (`workflows/deploy-preview.yml`)

Shows one branch's website at https://preview.workitjobs.ai (the Worker
`workit-web-preview`), so the team can compare it with production before
it merges. Actions → Deploy preview → Run workflow, "Use workflow from:
main", and the branch's name; or `gh workflow run deploy-preview.yml --ref
main -f branch=<branch>`. **Never use `deploy.yml` for this**: run by hand
on a branch, it deploys that branch to production.

- **The website only.** The preview talks to the production API and
  database, like `workitjobs.ai`, so it is for pages that need no sign-in
  (the marketing site). It gets no runtime secrets, and Google sign-in is
  not set up for its address (`../frontend/CLAUDE.md`, Deployment).
- **One preview at a time.** The last run wins; a newer run cancels an
  older one still going (group `deploy-preview`).
- **Any branch deploys, even one older than this workflow.** The workflow
  checks out the branch, then copies `frontend/wrangler.preview.jsonc` and
  `scripts/ensure-worker.sh` from its own commit on `main` over it. So a
  branch whose own `wrangler.jsonc` adds a binding deploys without it until
  `wrangler.preview.jsonc` gets it too.
- **Only the wrangler steps get the Cloudflare token** (`wrangler whoami`,
  `ensure-worker.sh` and the deploy), never workflow-level `env`: the
  workflow runs any branch's `npm ci` and build, and the token can rewrite
  the production Workers too (KAN-1106).
- **Search engines are kept out** by a `robots.txt` that disallows every
  path, written into the branch's `public/` before the build. The app has
  no robots file of its own, so nothing is overwritten.
- **The first run creates the Worker and the address** (`ensure-worker.sh`,
  then the custom domain from the config). If it fails with "No access",
  the token's Workers Routes permission must cover the `workitjobs.ai` zone
  (above); an Admin fixes it in the dashboard.
- **Cost:** none beyond Workers Paid, whose requests and CPU time the
  Workers on the account share (`../docs/adr/0004-host-on-cloudflare.md`).
  It needs no second API container.

## Scheduled scrape and import (KAN-160)

`workflows/scrape.yml` runs the scraper and then
`app.scripts.import_jobs` into Supabase **every three hours at :17 UTC** (off the
hour: GitHub delays, and under load drops, runs scheduled on it). Daily is what
the big internship lists do and hourly the most any aggregator does; every few
hours gets a new posting onto the site the same day for a ~15 minute run that
only writes the rows that changed. Twelve of those minutes are Workday's (KAN-134):
its boards are read for a fixed share of each run and take about four runs to go
round, page reads stop 20 minutes in (`PAGES_UNTIL_S`), no lane starts a board
after 30 (`BOARDS_UNTIL_S`) and no board's read goes past 40 (`READS_UNTIL_S`),
which keeps the job inside its 90-minute timeout (15 on a PR)
(`scraper/CLAUDE.md`, "Page reads have a deadline too"): a run cut off by the
timeout saves no store, so the next one repeats it. The scraper runs with `-u`, so
a slow run's log shows where it is.
**A change to the cron changes `RUN_EVERY` in `scraper/workit_scraper/store.py`
too**: quiet boards take turns by that slot. Each run keeps `feed.json`,
`closings.json` (why each stored job is not in the feed, which the import
reads beside `feed.json`), `internships.html` and `metrics.json` (each
provider's share of the run) as an artifact for a week.

**Two ways to scrape, one setting** (KAN-1066, 2026-12-13). The repo
variable `SCRAPER` picks the way (Settings → Secrets and variables →
Actions → Variables): `worker` runs the backend's scraper worker
(`app.scripts.scrape_worker`; `backend/CLAUDE.md`, "Scraper worker"),
which reads the due boards, writes them batch by batch, reads pages and
closes jobs in one step; anything else, or no variable, runs the scraper
package and then the import, as before. A manual run's `scraper` input
overrides it for that run. A PR run follows it, so a PR proves the way the
schedule runs, and a change under `backend/app/scraper/` starts one too.
**Switching back is the setting, with no commit**: the scrape's steps stay
until a week of worker runs has been measured, then go in their own PR. A
worker run saves no `jobs.json`, so a switch back starts from the last
scrape's store: that run reads more, and its import closes what the
worker's week stopped listing (the half-of-all-jobs guard still holds).
Never run the two ways at once: the lease keeps two cycles apart, not a
cycle and the import (the concurrency group does that in CI).

- **The switch, in order:** (1) the PR merged and migration `44bba7e46be1`
  applied (the worker's `posting` and `site` columns; a cycle fails
  without them); (2) a manual run with `scraper: worker` and `dry_run` and
  `backfill` on, which writes nothing and shows on the run's page what the
  cycle would write; (3) a manual run with `scraper: worker` and
  `backfill` on, which copies the last scrape's store into the worker's
  empty columns (`app.scripts.backfill_worker_store`, run once: it refuses
  once the worker keeps postings) and runs the first cycle; (4) `SCRAPER`
  set to `worker`. Without the backfill the first cycles read every
  company's site and some 39,000 pages again.
- **What a worker run keeps:** the run's page shows the cycle as a table
  (`--report`: boards read, failed and left for the next cycle, jobs added
  or changed, pages due, read, held by a 429 and left, closures, vectors,
  the hosts a 429 slowed, minutes per part), and the artifact
  `scrape-<run id>` holds `metrics.json`: the summary under `worker` and
  `boards_without_domain` from the database, which the company-websites job
  reads as it read the scrape's. The admin page's scrape health
  (`/admin/scrape-health`) reads the worker's tables day by day per hiring
  system. **To measure a day**, read eight scheduled runs' tables beside
  that page and the scrape's `metrics.json` from the week before.
- **When a worker run fails:** the command exits 1 only when the cycle
  failed as a whole (more than half the boards read failed, the lease was
  lost, or phase 2 crashed) or a batch could not be written, of boards
  (the writer wrote the batches after it; the log names the batch's boards
  and the error) or of pages (phase 2 wrote the other batches; the
  batch's pages are read again next cycle); some boards fail every cycle.
  Each batch
  commits on its own, so a run cut off by the timeout keeps what it wrote,
  where the scrape kept nothing, and its lease expires 30 minutes after its
  last renewal. A run that finds the lease held reads nothing and passes.

It was every six hours until KAN-166. GitHub started those runs up to five hours
late and skipped some outright (2026-10-08 to 10-09), so a posting could wait
twelve hours. Three hours halves the average wait (about 1.5 hours) and the gap a
skipped run leaves, at no cost on a public repo, for twice the requests to the
boards; the scraper's robots.txt and per-site pacing still govern each run, and
the concurrency group queues a late run rather than overlapping it. Going below
an hour buys minutes, multiplies that traffic and raises the odds of a board
rate-limiting the shared GitHub runners, which would stall every job on it.

**Still open: GitHub runs about half of the schedule.** Between 2026-10-16 and
10-27 it started 50 of the 94 runs due at :17 (53%), a median 102 minutes late,
so the real gap between runs was a median 5.5 hours, at most 8.7. The fix being
weighed is a Cloudflare Cron Trigger that starts this workflow through GitHub's
API at exact times (`scraper/docs/coverage.md`, "Later").

**Scheduled and manual runs go to a self-hosted runner** (KAN-726) on a
team computer with Ollama, picked by its `workit-scraper` label; PR runs
stay on `ubuntu-latest`, since the repo is public and a PR run executes the
PR's code. With no such runner online, a scheduled run waits in the queue
and none runs. **A PR run reads about 20 small
boards** (`scraper/pr_boards.csv`, KAN-1168; the worker takes two of each
hiring system, `--per-system`), not all 5,000: full reads took 70 to 90
minutes of GitHub's time each, from an empty store every time. Its import
is `--dry-run --partial`, so it closes none of the jobs the sample lacks,
and it saves no store. It proves the scrape and the import work together; a
problem on one company's board, or at full size, shows on the next
scheduled run. A board on the list that disappears is one failed line, not a
failed run: replace it. The job runs bash on both (a Windows runner needs Git for
Windows' bash on its PATH) and calls `python`, not `python3`, which Windows
lacks. A Windows runner also needs the machine's PowerShell policy at
`RemoteSigned`: Windows' default blocks `setup-python`'s installer script,
which failed the first dry run there (2026-11-08). It also needs Python
3.12 put in its tool cache once by an admin, because the installer cannot
install as Network Service; a change to `python-version` in `scrape.yml`
needs that step again (the plan, step 5). And Git's `bin` folder must be
first in the `PATH=` line of the runner's own `C:\actions-runner\.env`
(a `.path` file did nothing for the service): the machine PATH holds
only `Git\cmd`, and the scrape step failed with "bash: command not found".
The job sets `PYTHONUTF8=1`: Windows' default output encoding (cp1252)
failed the import's report on a place name, after the import had worked.
The setup (the runner
and the bank job), why every import embedded 0
before are in
`../docs/scraper_gh_action/plan.md`.

- **Secret:** `API_DATABASE_URL`, the API's own pooler URL, which
  Infisical's `workit-prod/api` sync writes (`../docs/secrets.md`); the step
  passes it as `DATABASE_URL`. The scrape, the purge and the job alerts read
  the API's `API_*` copies, never a second copy of the same value: one
  change in `/api` reaches the API and every workflow. Without it a run
  fails at the import step and says so, except a PR's: Dependabot's and a
  fork's get no secrets, so theirs warns first, scrapes and skips the import.
  Before, they scraped for over an hour and then failed.
- **The keyword pass's model** (`backend/CLAUDE.md`, The feed import):
  `SCOUT_ENDPOINTS_SMALL` is a plain value in the workflow, the computer's
  own Ollama (`qwen3.5:9b` at `localhost:11434`), since it holds no key; the
  hosted default chain, the API's own `API_SCOUT_ENDPOINTS` secret passed
  as `SCOUT_ENDPOINTS`, is its fallback. The four single `SCOUT_*`
  variables are not passed. These are the import's own: the deployed API
  reads its chains from its `API_*` secrets. The step unsets an empty
  one, because GitHub passes a missing secret as `""`, which Scout's
  settings refuse as a list. No `SCOUT_ENDPOINTS_SMALL` or `GEMINI_API_KEY`
  secret is read here, and the repo holds neither (2026-11-20).
  **`RECORD_AI_CALLS` is on for every run but a PR's** (KAN-439): the
  keyword pass's calls go into the admins' AI call log, since its fallback
  is the deployed API's chain and shares its limits. The API leaves the log
  off unless told (`backend/app/config.py`), so a laptop records nothing;
  a PR's run is the PR's code, so it records nothing either.
- **`EMBEDDING_PROVIDER: ollama`**: the import embeds jobs on the
  computer's Ollama with the code's default model, `qwen3-embedding:4b`, the
  one model every vector comes from (the computer's bank job embeds the
  banks). Every other workflow leaves the default, `none`.
- **The company list** (`scraper/boards.csv`) is grown by `build_boards.py`
  before every scrape, from the curated GitHub lists, so a company they name
  today is read on the next run without a commit. It only ever adds; the rules
  are in `scraper/CLAUDE.md`.
- **The import retries its own transaction when the connection drops**
  (`import_jobs.IMPORT_ATTEMPTS`, three tries 10 seconds apart), so a
  `DATABASE_URL` pooler disconnect doesn't fail a good scrape. Nothing else is
  retried: an `ImportRefused` or a bad row fails the same way again, and the
  keyword pass after the commit makes paid Scout calls, so the workflow step
  itself runs the import once.
- **The scraper's memory** (`scraper/jobs.json`) lives in the Actions cache,
  restored from the newest entry and saved only after a scrape that finished. A
  missed cache is safe, just slow: that run re-reads every Greenhouse page and
  counts nothing as new.
- **Manual run:** Actions → Scrape jobs → Run workflow, or
  `gh workflow run scrape.yml` (inputs `full`, `dry_run`, `scraper` and
  `backfill`). A PR that touches the scraper, the import, the worker or this
  workflow runs it too, always as a dry run.
- **It stops silently after 60 days without a commit** to `main` (GitHub pauses
  idle schedules). Re-enable with `gh workflow enable scrape.yml`.
- **When it fails, GitHub emails whoever last edited the cron line.** The import
  refuses to close more than half the jobs at once, so a broken scrape fails the
  run instead of emptying the site; nothing is written either way.

## Job alerts (KAN-298)

`workflows/job-alerts.yml` **no longer carries the real daily schedule.**
The digest (every opted-in applicant's best new matches, scored by the
same `fetch_recommended` + `pick_batch` auto apply's own batch uses,
`backend/app/auto_apply/rules.py`; `backend/app/services/job_alerts.py`) now sends through AWS SES
(`backend/app/services/email.py`), authenticated by the sending EC2
instance's IAM role — a role's credentials never leave that instance, so
GitHub's runners structurally cannot send the real mail anymore. The live
run is a crontab entry on that instance, daily at 13:13 UTC (off the
hour, same reasoning as the scrape's own cron), running the same
`app.scripts.send_job_alerts` this workflow calls.
The same instance runs `app.scripts.send_fill_report_alerts` hourly
(KAN-478; e.g. `17 * * * *`), which emails the admins new fix report
groups through the same SES sender and role.

This workflow still exists for two things, both free of real AWS access:
a PR that touches the digest, the script, `email.py` or this workflow
runs it once, always `--dry-run` (never calls `send_email` at all); and
`workflow_dispatch` (Actions → Job alerts → Run workflow, or
`gh workflow run job-alerts.yml`, input `dry_run`) is still there for a
manual non-dry run, but with no IAM role attached it can only prove the
bell-notification path — `send_email` catches the missing-credentials
error, logs it, and returns `False`, the same best-effort outcome as a
bounced send.

- **Secret:** `API_DATABASE_URL` only, passed as `DATABASE_URL`. **It makes no embeddings** (KAN-726):
  the default provider `none` reads the bank vectors the team computer
  stores. It set `EMBEDDING_PROVIDER=gemini` until then, which wrote
  Gemini bank vectors beside the others; **the EC2 crontab's environment
  must drop it too**, since that crontab lives outside this repo.
- **One run at a time**, same reasoning as the scrape's concurrency group:
  two overlapping runs would double-send the same applicant. This guards
  against two *workflow* runs overlapping; it says nothing about the EC2
  crontab, which is the user's own to keep from overlapping a workflow run.
- **It stops silently after 60 days without a commit** to `main`, same as
  the scrape. Re-enable with `gh workflow enable job-alerts.yml`.
- **No retry and no queue.** One applicant's failure (an empty bank, a
  bounced email) is caught, counted in the run's report, and logged; it
  never stops the rest of the run, and nobody is sent two digests to make
  up for a missed day.
- **Still open:** the EC2 crontab has no built-in failure alerting the
  way this workflow's schedule trigger got from GitHub for free. Not set
  up yet (a dead-man's-switch ping or a CloudWatch alarm would do it).

## Retention purge (KAN-482)

`workflows/retention-purge.yml` runs `app.scripts.purge_old_data` against
production **daily at 07:43 UTC** (off the hour, same reasoning as the
scrape). It deletes rows past their retention period and logs a count per
table, never a row. The periods live in one place,
`backend/app/services/retention.py`'s `RETENTION`, and the privacy policy's
retention section quotes the same numbers (KAN-474): change both together.
A rule whose table does not exist yet (`fill_events`, until KAN-476) is
skipped and logged as such.

- **Closed job postings go too** (KAN-1117, `purge_closed_postings`): a
  scraped posting closed for more than `JOB_POSTING_RETENTION_DAYS` (default
  60) and untouched since, unless an application, a tailored or sent resume
  or a tailored bullet names it (`KEEPS`). Its locations, role tags and team
  brief go with it. It deletes 500 a batch, commits each and pauses 2 s
  after it, at most 20,000 a run, so it never spends Supabase's disk I/O
  budget in one burst; a backlog takes several days. A published posting is
  never deleted: closing it is the scrape's job.

- **It never runs from a PR.** Every run reaches the production database,
  so unlike the scrape and job alerts there is no `pull_request` trigger.
  Only the schedule, on `main`, deletes. A manual run (Actions → Retention
  purge → Run workflow, or `gh workflow run retention-purge.yml`) is always
  a dry run: it logs what it would delete and deletes nothing.
- **Secret:** `API_DATABASE_URL`, passed as `DATABASE_URL`, the one the scrape already uses.
  `API_DESKTOP_APP_DEVELOPERS`, passed as `DESKTOP_APP_DEVELOPERS`: the
  developers whose Model route counts the purge keeps (KAN-1048). Missing,
  the purge keeps no one's, which is what the privacy policy says of a
  student.
- **A failed scheduled run opens an issue** titled "Retention purge failed"
  (or comments on the open one) with the run's link, so the team is told.
  Close it once fixed. GitHub also emails whoever last edited the cron line.
- **It stops silently after 60 days without a commit** to `main`, same as
  the scrape. Re-enable with `gh workflow enable retention-purge.yml`.

## Live canary (`workflows/live-canary.yml`, KAN-468)

The saved forms under `autofiller_extension/fill-engine/test/fixtures/forms/`
are frozen recordings, so a job system that changes its markup or API would
otherwise surface only as students' fix reports. Each night (and by hand:
`gh workflow run live-canary.yml`) the canary reads live forms and compares
them with those saved forms.

- **What it reads.** `autofiller_extension/test/canary/postings.json` names,
  per job system, one board, its pinned postings and the fields its form
  page must show. Each run lists the board's open postings with the job
  system's public API (never the production database) and reads `count`
  of them: the pinned ones still open, then listed ones. For each, the
  engine's own read gives the Question set (`questionSet`), the form is
  opened headless, and the engine's `readback` must find the `onPage`
  fields there (Ashby's `readQuestions` too, its host's fallback). The
  Question set must hold every field all of that system's saved
  `question-set.json` files share, with the same kind, and no kind they
  never have. A form that differs is read once more before it counts.
- **It never fills.** It types nothing, uploads nothing and presses no
  button. `test/canary.spec.ts` runs first and fails if `canary/*.mjs` calls
  any engine function but `jobOf`, `questionSet`, `readback` or
  `readQuestions`, or any of Playwright's fill, click or press calls.
- **A changed form opens an issue** "Live canary: `<site>` form changed"
  (or comments on the open one) naming each posting and its field-kind diff,
  with the default `GITHUB_TOKEN`. A crash before the comparison opens "Live
  canary failed". Close the issue once the engine is fixed.
- **A closed posting is not a change.** A pinned posting the board no longer
  lists is reported in the run's summary as "posting closed" and another
  listed one is read instead; replace it in `postings.json` when convenient.
- **A listing is asked twice.** A board's listing that times out or answers
  5xx is asked once more before the run reports it, since a single slow
  answer opened #646 (Greenhouse) and the first #501 (Lever).
- **A board with no open posting is a dead test board**, not a change: the
  run reports "`<board>` lists no open posting" and fails. Swap in another
  board of the same job system that has a saved form and open postings
  (Lever's `shieldai` emptied in 2026-12 and was replaced by `hermeus`). Pin
  postings whose form asks what the saved forms share: an employer can drop
  an optional field from one posting (one in about twelve Rippling postings
  has no `linkedin_link`), which reads as a change.
- **Covered:** Greenhouse, Lever, Ashby, Rippling, Workable, the systems
  whose form opens with no sign-in and whose saved forms have a Question
  set.
- **Rippling is read by its Question set only.** Since 2026-12
  `ats.rippling.com` (its form pages and its `/api/v1` and `/api/v2` board
  API) answers every headless client, curl and headless Chrome alike, with a
  Cloudflare challenge (403 "Just a moment..."). `api.rippling.com/platform/
  api/ats/v1/board` serves the same posting document with no challenge, so
  `run.mjs` lists Rippling boards there and sends the engine's Rippling
  reads there too. Its `onPage` is empty, which tells `run.mjs` not to open
  the form page. So the canary still catches a changed Rippling form, but no
  longer sees that the engine's own host is challenged; whether the engine
  should read `api.rippling.com` itself is a Fill engine question.
- **Skipped, and why:**
  - **Workday, Oracle, iCIMS, SuccessFactors, TikTok:** the form sits behind
    an Apply button or a sign-in, which the canary never presses.
  - **Eightfold, Waymo:** no saved field list (Question set) to compare.
  - **SmartRecruiters:** a bot check (and its robots.txt); so is any other
    system that adds one.
- **Secret:** `FILL_ENGINE_TOKEN`: without it the job's first step fails the
  run and says so. It fails, where CI skips, because the check is a step of
  the one job (KAN-1168): a job whose other steps all skipped would show green. The schedule runs only on `main`, and stops after 60 days
  without a commit there (`gh workflow enable live-canary.yml`).
- **Run it locally:** `cd autofiller_extension/test && npm ci && node
  canary/run.mjs` writes `canary-out/report.md` and `canary-out/issues/`.

## Publish extension to Chrome Web Store (`workflows/publish-extension.yml`, KAN-447)

Keeps the Store listing in step with `autofiller_extension/` (its own
`CLAUDE.md` has the extension itself), so published users run what a PR
here actually reviewed, never a build off someone's machine. Against the
Chrome Web Store API's **v2** endpoints (`chromewebstore.googleapis.com`)
— v1.1 (`www.googleapis.com/chromewebstore`) stopped taking requests on
2026-10-15. v2's resource name is `publishers/<PUBLISHER_ID>/items/<id>`,
never the item id alone, and upload/publish each return a `state`-style
enum (`uploadState`, `state`) rather than v1.1's `status` array. Two jobs:

- **`check-version-bump`**, every PR touching the extension's own files
  (`manifest.json`, `icons/`, `fonts/`, `src/`, `store/`; KAN-669): fails unless
  `autofiller_extension/store/store.json`'s `version` is strictly greater
  than `main`'s (`dpkg --compare-versions`) — the Store package's own
  version (`store/build.mjs`, KAN-463, writes it over whatever
  `manifest.json`'s own `version` says, which is the unpacked dev build's
  only; the two are deliberately separate numbers, so bumping the wrong
  one here is a real, easy mistake). The Store API refuses a re-upload of
  a version it already has, so this catches a forgotten bump before merge
  rather than after, with no PR left open to fix it from. **The bump is a
  one-line, by-hand part of the PR**, on purpose — not something this
  workflow writes and commits itself, which would need write-back
  permissions and risks a loop for little gained.
- **`publish`**, on a push to `main` that touches those same files (or by
  hand — **main only**: a push trigger is already branch-filtered, but `workflow_dispatch` has no such
  filter on GitHub's side, so the job itself checks `github.ref ==
  'refs/heads/main'` or a dispatch from any other branch would submit
  unreviewed code for real Store review). Runs `store/build.mjs` (the
  same Store package `extension-store-build` already builds and checks
  in CI, above — never a second, ad-hoc zip step here) and pushes the
  result through the Chrome Web Store API, then submits it for review.

An engine pointer move alone needs no bump and starts no publish, so Store
users get that engine with the next bump. To ship an engine fix sooner, bump
`store.json` in the pointer's PR: that PR then publishes the new pointer too.
These path filters skip the whole workflow, so GitHub reports no check for a
skipped PR. Do not make `check-version-bump` a required check, or those PRs
wait for it forever.

**This does not make an update live by itself.** The extension asks for
sensitive permissions (`cookies`, several hosts), so Google reviews every
submission by hand regardless of this workflow — a green run here means
"queued for review," not "published." A failed or stuck review needs a
human in the [Developer Dashboard](https://chrome.google.com/webstore/devconsole),
not a re-run.

- **Secrets:** `CHROME_CLIENT_ID`, `CHROME_CLIENT_SECRET`,
  `CHROME_REFRESH_TOKEN` (a Google Cloud OAuth client with the Chrome Web
  Store API enabled, and a refresh token for the account that owns the
  Store listing — a one-time human setup, not reproducible from this
  file), `CHROME_EXTENSION_ID` (the Store item id; this extension pins it
  via `manifest.json`'s `key`, so it matches the id Chrome already
  assigns the unpacked dev build, `nejadaaigpkenldhafhhogbmhlfhabda`; the
  old `cpklhd…` was a dev key's, before KAN-447) and
  **`CHROME_PUBLISHER_ID`** (Publisher > Settings in the Developer
  Dashboard — a different value from the item id, and new with the v2
  endpoints above; v1.1 never needed it) and **`FILL_ENGINE_TOKEN`** (a
  PAT with read access to the private `workitjobs/fill-engine` repo
  — the same secret `ci.yml`'s `extension-store-build` job uses; without
  it `publish`'s checkout can't read the submodule at all, since the
  default `GITHUB_TOKEN` has no cross-repo access, and the job fails at
  checkout rather than silently skipping, unlike CI's own gentler
  `engine-token.yml` skip-when-unset pattern — a real publish with no
  engine isn't something to skip quietly).
  **All six must be Actions *secrets*, never Actions *variables*:**
  a repo variable's value is plaintext, readable by anyone with
  Settings access and unmasked in logs — found live on 2026-10-31, all
  three sensitive values set as variables instead (the fourth, the
  Store item id, under a typo'd name a variable never read by this
  workflow at all). Fixed by resetting the OAuth client secret, minting
  a fresh refresh token (Google's Desktop-app loopback flow:
  `accounts.google.com/o/oauth2/v2/auth` with `redirect_uri=
  http://localhost:<port>`, copy the `code` off the failed redirect's
  address bar, then `POST oauth2.googleapis.com/token` for the
  `refresh_token` — the OAuth Playground's "use your own credentials"
  only works for a *Web application* client, which this one isn't),
  deleting the leaked variables, and `gh secret set`-ing all four as
  secrets. The workflow already read `secrets.*`, never `vars.*`, the
  whole time — so this cost no code change, only means the publish job
  silently couldn't have authenticated until the real secrets existed.
- **The API can only update an existing Store item.** The very first
  submission — store listing, screenshots, privacy-practice
  justifications — is a one-time manual step in the Dashboard; this
  workflow has nothing to push to until that exists.
- **One publish at a time**, same reasoning as the other workflows: two
  overlapping publishes could submit two versions out of order. The PR
  check has a group per PR, so a PR push never cancels a waiting publish
  ("Which workflows cancel an older run", above).
- **Still open:** no notification when a submitted version clears (or
  fails) Google's review — that's checked by hand in the Dashboard for
  now.
- **Still open: no publish from a merge has passed** (2026-11-26). From
  2026-11-03, after KAN-447's key, to 2026-11-05 every upload failed with
  "Permission denied on resource 'publishers/…/items/…' (or it might not
  exist)": a wrong item or publisher id in the secrets, or an account that
  doesn't own the item (the upload reads the secrets, never the key).
  Since 2026-11-10 the step before it fails, "Get an access token": Google answers
  `invalid_grant`, "Token has been expired or revoked", for the refresh
  token set 2026-11-01. Most likely the OAuth consent screen is in
  Testing, where Google expires a refresh token after 7 days: set it to
  In production, then mint a new token (above). Done 2026-11-30 under
  the team Gmail: a new Google Cloud project with its consent
  screen In production, a new client and token, and a new publisher
  (`docs/secrets.md`). The old item stays under a team member's own
  publisher, so instead of a transfer the WorkIt publisher got a new item
  (KAN-1087); publishing waits on that item's first review.

## Chrome publish check (`workflows/chrome-publish-check.yml`, KAN-949)

Mondays at 13:00 UTC, or by hand: checks the `CHROME_*` secrets above
without uploading anything. It gets an access token from the refresh token,
then reads the item's `fetchStatus`. A failure means:

- **"The refresh token no longer works"** (`invalid_grant`): mint a new
  one (above). If it happens again within a week, the consent screen is
  back in Testing.
- **"The Store refused the item"** (`PERMISSION_DENIED`): the account that
  signed the token doesn't own the item, or `CHROME_PUBLISHER_ID` or
  `CHROME_EXTENSION_ID` is wrong.

GitHub turns off a scheduled workflow after 60 days without a commit to
the repo; re-enable it from the Actions tab.

## Publish the Fill engine (`workflows/publish-engine.yml`, KAN-836)

Signs the engine that `main`'s fill-engine pointer records and puts it last
in the private `ApplyEngine` Storage bucket's `builds.json`, where WorkIt
Auto Apply downloads it (`GET /apply-app/engine`, W7 of
`../docs/desktop_application_auto_apply.md`). It runs
`backend/app/scripts/publish_engine.py publish`.

- **When.** A push to `main` that moves the engine pointer, changes
  `backend/app/scripts/engine_min_app.txt` or changes
  `backend/app/scripts/publish_engine.py` (it decides the bytes signed: the
  minify of 2026-11-28 reached no app until the next pointer move), and by
  hand from `main`
  (`gh workflow run publish-engine.yml`). Never on a PR: whoever holds the
  key makes every app run what it signs, and a PR's run is the PR's code.
  A run whose engine is already last in `builds.json` at that min app
  uploads nothing, so a re-run is safe. A pointer moved back to an older
  engine puts that build last again, so moving it back rolls the engine
  back, as long as `engine_min_app.txt` stays: lowered in the same PR, it
  leaves the apps at the higher version on the bad build. The steps to move
  the pointer, and to roll it back, are in `../autofiller_extension/CLAUDE.md`,
  "Move the engine pointer".
  An edit to the workflow starts no publish.
- **The min app** (`engine_min_app.txt`) is the oldest app version that the
  pointer's engine fits. Raise it in the PR that moves the pointer to an
  engine older apps can't run: they keep the build before it. The workflow
  publishes only `main`'s engine, so a fix for older apps alone is a
  hand-run publish with its own `--engine` and `--min-app`.
- **It publishes the engine minified, with its copyright notice first**
  (2026-11-28). The submodule's `dist/engine.js` is the plain bundle, every
  name kept. `publish_engine` minifies it with the store build's
  esbuild (the workflow's `npm ci --prefix autofiller_extension/store`, pinned
  by that lockfile, as the extension's own package is minified), with
  `NOTICE` as esbuild's banner (`--banner=`, as `store/build.mjs` puts
  `BANNER` first), runs one real call in Node (`FillEngine.call("textOf")`:
  a check that the function exists passed a bundle that can't fill), and
  signs that. Without the esbuild install the script stops before it signs.
  esbuild and Node run with only `PATH` and `SYSTEMROOT` (`CHILD_ENV`): the step's
  environment holds the signing key and the service key. A change to the
  flags or the check is tested by `backend/tests/test_apply_engine.py`'s two
  esbuild tests, which CI skips (no store install there), so run them on
  your Mac. `NOTICE` names the same people as `BANNER`; a test checks it.
- **It signs only a reviewed engine.** The pin step makes it the commit
  `main` records, and on the pointer's PR `ci.yml`'s `extension-store-build` job
  checked that this commit's `dist/` is what its `src/` builds.
- **The script refuses a key whose public half Apply doesn't hold**
  (`PUBLIC_KEY` in `apply-agent/src/apply/engine_download.py`). Signed by
  another key, the build is refused by every app, with a message that
  blames the student's network. When W0 moves Apply to its own repo,
  `publish_engine.APP_KEY` must read the key from there.
- **Secrets:**
  - `APPLY_ENGINE_SIGNING_KEY`, the private key's PEM from `make-key`, is a
    secret of the **`auto-apply-desktop` environment**, which holds every
    publish secret of the desktop app, never a repo secret. Infisical's
    `workit-prod/auto-apply-desktop` sync writes it (`../docs/secrets.md`). The
    environment takes jobs from `main` only, so a workflow pushed to any
    other branch can't read it; a repo secret reaches every branch's
    workflows. A job that names an environment that doesn't exist makes it
    with no branch rule, so make the environment before the first run.
  - `API_SUPABASE_URL` and `API_SUPABASE_SERVICE_KEY`, the repo secrets
    Infisical's `workit-prod/api` sync writes (`../docs/secrets.md`), so the
    build goes to the project the deployed API reads, with no second copy of
    the service key. The environment job reads repo secrets too.
  - `FILL_ENGINE_TOKEN`, for the submodule, as in `publish-extension.yml`.
    Without it the job fails at checkout.
- **One run at a time** (group `publish-engine`): each run reads
  `builds.json` and writes it back, so never run the script by hand while a
  run is going.
- **A failed run leaves the last build served.** GitHub emails the person
  whose merge started it; nothing else tells the team.
- **Setup, once, in this order.** The key and the bucket are the user's
  steps (a script that writes production Storage, the dashboard), never
  Claude's.
  1. Done 2026-11-17: the key (`cd backend && uv run python -m
     app.scripts.publish_engine make-key <file outside every checkout>`;
     it makes no folder, so the file's folder must exist) and the PR that
     put the public half it prints in `engine_download.PUBLIC_KEY`. Keep a
     backup of the file outside GitHub, which never shows a secret again.
     A new key needs a new app: every installed app refuses its builds.
  2. The private `ApplyEngine` bucket: Supabase dashboard, Storage, New
     bucket, Public off.
  3. The environment, then its secret (done 2026-11-26):
     `gh api -X PUT repos/workitjobs/workit/environments/auto-apply-desktop -F
     'deployment_branch_policy[protected_branches]=false' -F
     'deployment_branch_policy[custom_branch_policies]=true'`, then
     `gh api -X POST
     repos/workitjobs/workit/environments/auto-apply-desktop/deployment-branch-policies
     -f name=main -f type=branch`. The secret comes from the Infisical
     sync, never `gh secret set`.
  4. `gh workflow run publish-engine.yml --ref main`, then check its log for
     "Published".

## Publish WorkIt Auto Apply (`workflows/publish-app.yml`, KAN-941, KAN-950, KAN-859)

Builds a release of the Mac app from `main` on a GitHub-hosted Apple
Silicon Mac, signs it with WorkIt's Developer ID, has Apple notarize it,
signs it for Sparkle, builds the Windows app on a GitHub-hosted Windows
computer and packs it with Velopack, and puts both in the R2 bucket
`auto-apply-desktop` behind https://downloads.workitjobs.ai (W8 steps 2
and 4 of `../docs/desktop_application_auto_apply.md`, P10 step 5 of
`../docs/windows_desktop.md`). Every installed app reads its feed there,
`appcast.xml` or `windows/releases.win.json`, and updates itself; the
website's downloads link `WorkIt-Auto-Apply.dmg` and
`windows/WorkIt-Auto-Apply-Setup.exe`. How a person publishes:
`apply-agent/docs/app-build.md`, Publish a release. The workflow's comments
give each step's mechanism; these are its rules.

- **Both or neither** (KAN-859, 2026-12-22): four jobs. `prepare` makes
  the run's one build number and refuses a commit that isn't `main`'s
  newest; `build-mac` and `build-windows` build side by side from it and
  upload nothing, only the files for `publish` (artifacts kept a day);
  `publish`, on Ubuntu with the R2 keys and the Windows feed key only, starts once both pass, runs
  every check for both, then uploads. So one run never gives Mac and
  Windows students different commits, and one release has one number
  (Mac build `202612221530` is Windows `0.1.0-b202612221530`). There is
  no way to publish one OS alone, on purpose: fix or revert what broke
  the other, then publish both. The two feeds go up seconds apart, so a
  feed upload that fails all its tries leaves them apart until a new run.
- **Windows releases are full packages, with no Authenticode** (for now;
  the feed itself is signed, below): no deltas,
  each update about 70 MB, while releases come once or twice a month (add
  `vpk download` before the pack when they come weekly). Signing comes
  as `vpk pack`'s own options and one secret of the environment, which
  `build-windows` already runs in.
- **A release is built and signed here only** (D32): the Developer ID
  certificate, the notarization key and the update key live in the
  environment, and the build is a clean checkout of `main`. The
  certificate goes into a keychain the run makes, which only `codesign`
  may use, on a runner thrown away after the job.
- **Every installed app installs what it publishes,** at its next check
  (at launch and each day), when the student quits, with no question.
  Test `main`'s app on a Mac first.
- **The refusals that guard every app.** A commit that isn't `main`'s newest:
  a re-run of an old run would publish old code under a new build number.
  A DMG with no notarization ticket (`publish_app.py`): macOS would block
  it on every student's Mac. A build number that isn't higher than the
  live feed's, on either OS: every app would ignore it while the run
  passed (numbering: `apply-agent/CLAUDE.md`, `CFBundleVersion`). A
  Windows build whose `build-info.json` isn't this commit's release, or
  whose `releases.win.json` names another file, size or sha256 than the
  `.nupkg` it uploads: every app checks those, so each update would fail.
  A live feed that can't be read: only a 404 counts as none live (the
  first publish), so an R2 outage never skips the version check.
  `prepare` refuses a commit that isn't `main`'s newest; `publish` again
  refuses one that isn't on `main` (GitHub's compare: ahead or
  identical), since "Re-run failed jobs" runs no `prepare`. Not "newest"
  there: a merge during the build would refuse every run on a busy day,
  and a newer published build is refused by its number anyway. To undo a
  bad build, revert it on `main` and publish again, **never lowering
  `pyproject.toml`'s version**: Velopack installs only a higher one, so a
  revert of a version raise publishes a build every Windows app ignores,
  and the Mac's with it (both or neither). Fix forward instead.
- **Every action is pinned to a commit** (2026-12-23), with its release
  in a comment: the `publish` job holds the R2 keys, and a moved tag
  would run another's code there. Move a pin on purpose, in a PR.
- **Cloudflare, in front of R2, refuses Python's `Python-urllib` agent**
  (403 on every file, found 2026-12-23); curl, Sparkle and Velopack's
  `ureq` pass. Code that fetches from `downloads.workitjobs.ai` with
  `urllib` sends a `User-Agent` of its own.
- **The feeds go last.** Each build's own file (the DMG, the Windows
  `.nupkg`), then the website's links (`WorkIt-Auto-Apply.dmg`,
  `windows/WorkIt-Auto-Apply-Setup.exe`), then `appcast.xml` and
  `windows/releases.win.json`, so a feed only ever names a file that is
  there. An R2 upload replaces a file whole or not at all,
  so the workflow retries a dropped upload freely.
- **A declined key stops the run at once, with its fix; a missed answer
  is tried again.** Each step names the secret and what to do: a
  certificate that isn't base64, a wrong `.p12` password, an expired or
  revoked certificate, a notarization key Apple declines (401) or a
  missing agreement (403), and a token R2 declines. A failure no try
  again fixes is never retried. Tried again: an upload R2 dropped, a
  timestamp Apple's server missed, a notarization whose connection
  dropped, and a ticket not there yet to staple.
- **After a failed run, start a new run** (`gh workflow run
  publish-app.yml --ref main`): a re-run builds again, and is refused once
  `main` has a newer commit. A run that failed after the website's DMG
  leaves the website on the new build and the feed on the last one until
  the next publish; any other failure leaves the live build as it was.
- **Secrets,** of the `auto-apply-desktop` environment only (`main` only),
  from Infisical's `workit-prod/auto-apply-desktop`
  (`../docs/secrets.md`): the five `APPLE_*` keys (the Developer ID
  certificate and its password, the notarization key, its ID and issuer),
  `SPARKLE_PRIVATE_KEY`, `WINDOWS_FEED_SIGNING_KEY`, and the three
  `R2_AUTO_APPLY_DESKTOP_*` keys of a token that writes only this bucket.
- **The Windows feed is signed** (2026-12-23): `publish` signs
  `windows/releases.win.json`'s bytes with `WINDOWS_FEED_SIGNING_KEY`
  (Ed25519, `openssl pkeyutl`), checks the signature against the app's own
  `WINDOWS_FEED_KEY` (a sparse checkout of `updates.py`) and refuses on
  any doubt: no public half in the app, no secret, a key that isn't the
  app's. It uploads `releases.win.json.sig` just before its feed. Every
  Windows app downloads only an update whose version and SHA256 the
  signed feed names (`updates.signed`): Velopack checks a package only
  against the feed beside it on R2, so without this whoever could write
  the bucket could put code on every Windows student's computer.
  Whoever can change a workflow on `main` can read them, so a workflow
  change gets the same review as code.
- **Not run yet in this shape** (2026-12-22): a workflow runs only from
  `main`, so the four jobs first run after the merge. Checked before:
  actionlint, the Windows release build on a laptop, and the publish
  job's checks on its files. The first two runs after the merge are the
  Windows update test (P10 step 5).
- **Time and cost.** `windows-2025` builds the Windows app, not measured
  yet (a 16 GB laptop: about 7 minutes). `macos-15` has 3 M1 cores and 7 GB. The first run
  (2026-11-27, before step 2) took 10 minutes 16 seconds: 9 minutes 58
  seconds to build, then seconds to sign for Sparkle and to upload.
  The first notarized run (2026-12-22) took 32 minutes 41 seconds: 10
  minutes 42 seconds to build and 21 minutes 39 seconds for Apple to
  notarize, which varies from run to run. The job's
  timeout is 90 minutes, the notarize step's 45. The run takes one of the
  organization's 5 macOS jobs (CI, the Apply jobs) and can queue behind
  them. Free while the repo is public; once W0 makes Apply's repo private,
  a Mac minute counts as about 10 of the plan's free minutes.
- **Setup, once** (the user's steps): the bucket `auto-apply-desktop`, its
  custom domain `downloads.workitjobs.ai`, the token, and the
  `/auto-apply-desktop` sync to the environment (done 2026-11-26). Then,
  for step 2, the Apple enrollment and its five keys (`../docs/secrets.md`,
  Load the Apple keys), done 2026-12-22 (KAN-1045).

## Harvest Common Crawl boards (`workflows/harvest-commoncrawl.yml`)

Runs `scraper/harvest_commoncrawl.py` on the 1st and 15th of each month at
09:17 UTC on `ubuntu-latest`, or manually on main. It queries Common Crawl's
CDX index for ATS board URLs across 13 hiring systems, extracts board tokens
with `board_keys()`, and writes `scraper/commoncrawl-boards.json`. If the CDX
API fails (504s are common), it falls back to `--direct`, which reads the raw
shard files instead.

- **Runs only on `main`** (`github.ref == 'refs/heads/main'`), same as the
  publish workflow. A dispatch from another branch is rejected.
- **Timeout is 90 minutes.** The CDX API is slow (~1 s per request, 17
  patterns, many pages each). A full harvest can take 30–60 minutes when the
  API is healthy.
- **Opens a PR if the pool changed.** Compares the committed
  `commoncrawl-boards.json` against the harvest's output; if different, pushes
  a `chore/commoncrawl-harvest-<crawl>` branch and opens a PR. A person
  reviews the diff and merges; the daily `discover-boards.yml` reads the file
  on main with no HTTP.
- **A rerun replaces its own branch.** The branch is named per crawl, so a
  second harvest of the same crawl (or one whose `gh pr create` failed) finds
  it pushed already. The push uses `--force-with-lease` pinned to the SHA it
  just listed, so it replaces the bot's last harvest but never a commit
  someone pushed meanwhile, and it skips `gh pr create` when that branch
  already has an open PR. Run 49717455894 failed on exactly this ("fetch
  first").
- **Transient reads are retried.** Each CDX or shard read gets four attempts
  (2, 4, 8 s backoff) on a 429, a 5xx, a timeout, a dropped connection or a
  body cut short (`IncompleteRead`); a page that fails all four is skipped
  and logged, and a client error such as 404 is not retried.
- **No secrets needed.** Uses only `github.token` for the PR.
- **Needs "Allow GitHub Actions to create and approve pull requests"**, same
  as discovery and company-domains.
- **It stops silently after 60 days without a commit** to `main`, like every
  schedule here (`gh workflow enable harvest-commoncrawl.yml`).

## Company websites from Wikidata (`workflows/company-domains.yml`)

Runs `scraper/domain_pr.py --publish` daily at 07:29 UTC on `ubuntu-latest`.
It downloads the newest scheduled scrape's `metrics.json` artifact (hence
`actions: read`; a worker run's carries the same `boards_without_domain`,
KAN-1066), looks up on Wikidata up to 150 of the companies whose jobs
have no `company_domain`, and adds the websites that pass its rules to
`scraper/checked_websites.csv` on one rolling PR from a
`codex/company-domains-after-<n>` branch, with `scraper/company-domains.json`
recording every board looked up. It never pushes to main and never merges.
A person checks each row's note (the Wikidata item and its description) and
removes the wrong ones before merging; the rules and why are in
`scraper/docs/logos.md`, "Wikidata proposals".

- **Like discovery, it needs "Allow GitHub Actions to create and approve pull
  requests"** (Settings, Actions, General, Workflow permissions; a repo admin
  turns it on), and its PR, opened with `github.token`, starts no CI until a
  person pushes to the branch. With the setting off, each run from
  2026-11-12 to 2026-11-16 pushed its rows to the branch and then failed at
  `gh pr create`, so no one saw them. A run that fails there keeps its rows
  on the branch, and the next run opens the PR once the setting is on.
- **Main's changes to the review files never stop it** (KAN-1068). From
  2026-11-17 to 2026-12-14 every run failed at its merge of main: teammates'
  PRs (KAN-881, KAN-871) added checked rows at the end of
  `checked_websites.csv`, where the branch had added its own, and git cannot
  order two sets of rows added at one place. `domain_pr.merge_main` now
  settles a conflict in the two review files row by row: main's file, less
  the rows the branch removed, then the branch's rows for boards main does
  not hold yet (a person's row on main wins), and the two ledgers joined. A
  conflict in any other file still stops the run. So teammates may add
  checked rows on main at any time.
- **A PR closed without merging pauses it**: its ledger never reached main, so
  every board in it would be proposed again. Reopen it, remove the rows you
  reject and merge it, ledger included.
- **It needs a scheduled scrape from the last week**, whose artifact it reads;
  with none it fails and says so.
- **It stops silently after 60 days without a commit** to `main`, like every
  schedule here (`gh workflow enable company-domains.yml`).

## Dependabot (`dependabot.yml`, KAN-1106)

Dependabot alerts and security updates are on for the repo (Settings, Code
security). **The config keeps its PRs few**, since each one runs CI on
Actions minutes: the Actions in `workflows/` get at most one grouped version
PR a week, and the npm and uv directories get no version PRs at all
(`open-pull-requests-limit: 0`), only security PRs, grouped into one per
ecosystem and directory. A new `package-lock.json` or `uv.lock` joins its
ecosystem's `directories`, or Dependabot still alerts on it but opens one
PR per advisory. Dependabot's PRs read Dependabot secrets, not Actions
secrets, so the jobs that need `FILL_ENGINE_TOKEN` skip on them.

**Its npm PR can break the lockfile** (2026-12-24): one dropped
`@opennextjs/cloudflare`'s own `diff`, and `npm ci` failed with "Missing:
diff@9.0.0 from lock file". Start from `main`'s lockfile, change only the
bumped package's entry, and check it with `npm ci`. **It also can't update a
package whose parent pins an exact version**: its run fails with
`security_update_not_possible`. `terser` is one (`@node-minify/terser`, under
OpenNext, pins 5.46.0), so `frontend/package.json` sets it in `overrides`;
drop that line once OpenNext brings 5.51.3 or later. CI never runs
`cf:build`, so run it before merging a change to anything OpenNext uses.

## Main is protected (ruleset "Protect main", KAN-1106)

`main` takes changes only through a PR: no direct push, force-push or
deletion. A PR needs no approval (each person merges their own) but needs
CI's `frontend` and `api-worker` checks. Each skips when its files did
not change, and that counts as passed.
Repo admins may bypass only through a PR ("Merge without waiting for
requirements"), which is how a bot PR merges: a PR the workflows open with
`GITHUB_TOKEN` (`harvest-commoncrawl.yml`, `discover-boards.yml`,
`company-domains.yml`) starts no CI of its own. No workflow pushes to
`main`. To require another CI job, add it to the ruleset (Settings, Rules); a job
skipped by the `setup` job's filters counts as passed.
