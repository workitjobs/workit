# Developer Mac runners

KAN-1150, built 2026-12-26. The PR tests that need a Mac (`apply`,
`apply-hostile`, `extension`) run on the developers' own Macs, for free.
GitHub's Macs would cost about $434 a month at our use, and the Free plan
includes $12, about 194 Mac minutes for the whole team.

A **runner** is GitHub's program on a developer's Mac: it takes one job at a
time. A **shared Mac** is one whose owner lets teammates' tests run on it.

## Set up your Mac

You need Apple Silicon and `gh`, signed in (`gh auth login`). Run each command
from the repo root. `mac-runner.sh` with no command lists the rest.

**Once for each Mac:**

1. Get a token, which works for one hour. An admin runs
   `.github/scripts/mac-runner.sh token`.
2. Run `.github/scripts/mac-runner.sh setup`, paste the token, and choose
   whether to share the Mac.

**Each time you want your Mac online:** quit WorkIt for Mac, run
`.github/scripts/mac-runner.sh start` and keep the Terminal window open. Close
it to take the Mac offline. What `start` asks: "One job at a time" below.

## Where a run goes

Each push to a PR that changes what the Mac tests read starts them, and so does
marking a draft ready. A draft starts none.

| The PR's label | Tests run on |
|---|---|
| None, and the pusher has a registered Mac | The pusher's own Mac |
| None, and the pusher has no registered Mac | Any shared Mac that is online and free |
| `mac-<username>` | That person's Mac, if it is shared or the pusher's own |
| `run-on-any-mac` | Any shared Mac |
| `run-on-github-mac` | GitHub's Mac, once: about $1.15 for all three jobs |

- **To choose:** on the PR page, right column, Labels. `<username>` is the GitHub
  login, which can differ from the git name.
- **One of these labels at a time:** adding one takes the older one off. It stays
  across pushes until a person removes it, which returns the PR to the default.
  `run-on-github-mac` comes off by itself once used.
- **Adding or removing one starts all three jobs again,** in the new place. Other
  labels change nothing.
- **Of these, only `run-on-github-mac` spends money.** With no Mac online, the tests wait.
  GitHub's Macs can be full too: on 2026-12-26 two jobs were dropped after 15
  minutes with no Mac free.
- When a label, a reopen or "ready for review" starts the run, the PR's author
  counts as the pusher.

The check's name shows the PR, its author and the place: `apply (#971 by ann, mac-ann)`,
`apply (#971 by ann, any shared Mac)` or `apply (#971 by ann, GitHub Mac)`. The Mac's
Terminal prints the same name, so its owner sees whose tests run there. For "any shared Mac", the job's first step names the Mac.

## One job at a time

**One PR's three jobs take about 15 minutes on a Mac, one after another, and
every PR sent to that Mac joins the same queue.** Three PRs pushed together take
about 45 minutes. CI's Linux and Windows jobs do not wait: they run on GitHub.

- **A new push to a PR cancels that PR's older run,** never another PR's.
- **Offline or busy, the jobs wait.** GitHub drops a job after 24 hours in the
  queue.
- **`start` asks y or n for each PR waiting for that Mac,** its own and, on a shared
  Mac, the ones for any shared Mac (`.github/scripts/mac-queue.mjs`). GitHub sends an
  online Mac every waiting job that fits it, so an `n` cancels the PR's Mac tests;
  "Re-run jobs" starts them again. It leaves the jobs for any shared Mac alone while
  another shared Mac is running tests. A second `start` on the same Mac is refused.
- **`start` also shows how much of the month's free $12 of GitHub Actions is used,** with a
  warning from 50% (`.github/scripts/actions-usage.mjs`). Only an organization owner's `gh`
  login can read that, so a teammate sees no line.
- **Your own PRs go first at `start`:** teammates' kept tests are cancelled and started
  again, which puts them behind yours. GitHub usually takes the oldest first and does
  not promise it. A PR pushed while the Mac is online joins the back, and is not asked about.
- **Closing a PR without a merge cancels all its runs;** a merged PR's go on.
- **A waiting job does not block a merge,** as these checks are not required. A PR
  that changes the submit guards still waits for `apply-hostile` (root
  `CLAUDE.md`).
- **One runner for each Mac, on purpose** (2026-12-26): `apply` and
  `apply-hostile` type in real Chrome windows and time what follows, so side by
  side they fail at random. More shared Macs shorten the queue.

## While your Mac is online

- **A job runs as you.** It can read your files and use your `gh` login. Accepted
  2026-12-26, since everyone who can push is an admin already. A separate macOS
  account for the runner would end it.
- **While the repo is public, approve no workflow run for an outside PR:** it could
  send its own code to your Mac.
- **Quit WorkIt for Mac first, and keep it closed.** `start` refuses while it is
  open. Opened later, it fails Apply's jobs or upsets their timing.
- Test windows can appear. Ctrl-C takes the Mac offline and fails a job under way.
- "Not shared" decides where tests go and is no security limit: anyone who can push
  can name your Mac in a workflow.

## When a Mac changes

- **Offline for 14 days:** GitHub removes the runner. Set it up again.
- **Change your sharing choice:** run `setup` again, with a new token. The label's
  description holds the choice, and the rules read its exact text, so change it
  only this way.
- **Leaving the team:** `mac-runner.sh remove`, with an admin's `remove-token`. A
  label left behind sends that person's tests to a Mac that is gone.
- **A new Mac:** `remove` on the old one first, then `setup` on the new one. If the
  new one is already set up, delete `~/.workit-mac-runner` on the old one instead:
  both have one name, so `remove` there would take the new one's label.

## Still to do

- **The nightly runs** (`apply-nightly.yml`, `extension-nightly.yml`) still use
  GitHub's Macs, about $6 a night once the repo is private. **Turn their schedules
  off before that switch.** Decided 2026-12-26: a person runs them before each
  release instead.
- Check one PR from a developer with no Mac.

**Always on GitHub's Mac:** `publish-app.yml`, which holds the Apple signing keys,
and CI's `web-view` job, whose windows would take your focus. It runs only on a PR
that changes the website's web view, about $0.20 a run.
