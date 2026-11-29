# WorkIt Auto Apply: the server side

**Status (2026-11-28, KAN-928):** Apply, which WorkIt Auto Apply (the
downloadable student app, KAN-723) is built from, moved with its history to
the private repo `workitjobs/apply-agent` (workstream W0). Its design docs
went with it: `docs/desktop_application_auto_apply.md` (the design and its
workstreams), `docs/windows_desktop.md` (the Windows port) and
`docs/developer_apply_agent_testing_framework.md` (how developers test the
app), with ADR 0005 and its other ADRs. This doc lists what stays here and
what ties the two repos together.

## What stays in WorkIt

- **The routes the app calls**, `/apply-app/...` in
  `backend/app/routers/apply_app.py` (its docstring is the contract), the
  Send report route (`routers/apply_reports.py`) and what each application
  sent (`routers/sent_applications.py`). `backend/CLAUDE.md`, "WorkIt Auto
  Apply's Model route", has the rules.
- **The prompts** (`backend/app/apply_prompts/`, D5): the app sends a kind
  and its data, never a prompt.
- **The developer list**, `DESKTOP_APP_DEVELOPERS`: the accounts whose
  `apply app --max-plan` gets each prompt from `POST /apply-app/prompt`, to
  run on their own `claude -p`. Production's is in Infisical's
  `workit-prod/api`; a local API reads the root `.env` (`docs/secrets.md`).
- **The app's release** (`publish-app.yml`; `.github/CLAUDE.md`, Publish
  WorkIt Auto Apply): it checks out Apply's `main` with
  `APPLY_AGENT_READ_TOKEN` and builds, signs, notarizes and publishes it
  here, where the keys sit in the `main`-only `auto-apply-desktop`
  environment. It stays here because GitHub's Free plan gives a private
  repo no environments.
- **The engine's publish** (`publish-engine.yml`,
  `backend/app/scripts/publish_engine.py`; `.github/CLAUDE.md`, Publish the
  Fill engine): the engine every app downloads is the one this repo's
  `autofiller_extension/fill-engine` pointer names.
- **The website's pages**: the download page (`/auto-apply/desktop`), the
  app's sign-in page (`/app-sign-in`), and the WorkIt Auto Apply sections
  of `/terms` and `/privacy`.

## What ties the two repos together

- **Copies Apply keeps of WorkIt's files.** Apply's CI reads these from a
  sparse checkout of this repo and fails when its copy differs, so a change
  here is followed by a PR there:
  - `backend/app/auto_apply/truth.py`, which Apply runs byte for byte
    (`src/apply/truth.py`);
  - `publish_engine.APP_PUBLIC_KEY`, the key every app checks a build
    with (Apply's `engine_download.PUBLIC_KEY`);
  - the extension's `manifest.json` key, which gives the ID Apply's native
    host accepts (`native_host.EXTENSION_ID`);
  - the extension's `src/shared/config.js`, the live sites' public values
    (`workit.LIVE`).
- **The Fill engine pointer.** Apply's `fill-engine/` submodule pins the
  same engine commit as `autofiller_extension/fill-engine` here. A PR that
  moves one names the PR that moves the other: a Developer checkout on
  another commit tests an engine no student downloads.
- **Pages here that describe the app.** No CI compares these, so a change
  on one side is followed by a PR on the other:
  - `/terms`' WorkIt Auto Apply section sums up Apply's `legal/EULA.txt`;
  - `/privacy`'s WorkIt Auto Apply section says what the app sends off the
    Mac: a new model call's data, a new WorkIt route or a new outside
    service in Apply changes it, with `LEGAL_UPDATED`;
  - Application Info's Answer Bank (`(seeker)/auto-apply/info/answer-bank.tsx`)
    has the same design as the app's window (Apply's
    `window/src/answers.tsx`).
- **A change on both sides is two PRs.** When the app calls a new route or
  a new kind, WorkIt's PR merges and deploys first: an app that calls a
  route the API lacks gets 404.
- **Paths named `apply-agent/...`** in this repo's comments and docs name
  files in Apply's repo, at its root (root `CLAUDE.md`, Layout).

## Still open

- **This repo is still public** (2026-11-28). The team decided on
  2026-11-14 to make it private (Apply's design doc, W10). Until then the
  prompts in `backend/app/apply_prompts/` and every commit of Apply before
  W0 stay readable by anyone; W0 protects only Apply's code after it.
  Making it private breaks Apply's CI until that repo has a
  `WORKIT_READ_TOKEN` secret that can read this one (none on 2026-11-28):
  its sparse checkout of the copied files (above) falls back to its own
  `github.token`, which reads this repo only while it is public.
- **Apply's `main` has no branch protection**: GitHub's Free plan gives a
  private repo none (Apply's `CLAUDE.md`, This repo).
- **Making WorkIt private also ends its environments** on the Free plan:
  `auto-apply-desktop`, which `publish-app.yml` and `publish-engine.yml`
  read, stops working. Move the organization to GitHub Team first, or
  move those keys before WorkIt goes private.
