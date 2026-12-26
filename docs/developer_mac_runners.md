# Developer Mac runners

KAN-1150. Agreed and built 2026-12-26. **No Mac is registered yet, and no job
has run on one** (Before the merge, below).

The tests that need a Mac run on the developers' own Macs, not on GitHub's.
The repo will become private on the GitHub Free plan, which includes $12 of
usage a month. That buys about 194 minutes on GitHub's Macs. The Mac jobs used
7,002 minutes from 2026-11-22 to 2026-12-21, or about $434. A job on our own
Mac is free.

## Words

- **Runner:** GitHub's small program on a developer's Mac. It takes jobs from
  GitHub, runs them and reports the results. It takes one job at a time.
- **Runner label:** a tag on a runner. A job goes only to a runner that has
  every label the job asks for.
- **PR label:** a tag that a person adds to a PR, from the repo's list.
- **Shared Mac:** a Mac whose owner lets teammates' tests run on it.

## Which jobs move

| Job | Workflow before | Moved? |
|---|---|---|
| `apply`, `apply-hostile`, `extension` | `ci.yml` | Yes |
| Apply nightly, Extension nightly | their own files | In a later PR (below) |
| Publish WorkIt Auto Apply | `publish-app.yml` | **No.** It holds the Apple signing keys, which never go on a person's computer |

The three PR jobs left `ci.yml` for a workflow of their own, `mac-tests.yml`, so a PR label
starts only them again and not all of CI.

## The labels

`<username>` is the owner's GitHub username.

| Label | Runner label | PR label | Meaning |
|---|---|---|---|
| `mac-<username>` | On that person's Mac | Yes | That person's Mac |
| `apply-mac` | On every shared Mac | No | Any shared Mac |
| `run-on-any-mac` | No | Yes | Send this run to any shared Mac |
| `run-on-github-mac` | No | Yes | Send this run to GitHub's Mac, with paid minutes |

**The repo's list of PR labels is also the list of Mac owners.** The setup
script creates `mac-<username>` there, so no second list can disagree with it.
Its description, which people see when they choose a label, is
`Run on <username> mac`, with `(not shared)` after it for a Mac that is not. The
rules read that text: to change it by hand is to change who may use the Mac.

## Where a run goes

Tests start by themselves on each push to a PR that changes what they test, and
when a draft is marked ready: a draft runs none, whatever its label (KAN-1035). No
one has to add a label. A short Linux job reads the labels and decides, in this
order:

1. **The PR has a label from the table:** go where it says.
2. **The list has `mac-<username>` for the person who pushed:** go to their
   own Mac.
3. **Otherwise** they have no registered Mac: go to any shared Mac. GitHub
   picks one that is online and free.

| Who pushes | Label added | Tests run on |
|---|---|---|
| A developer with a registered Mac | None | Their own Mac |
| A developer with no Mac, or one they never registered | None | Any shared Mac |
| Anyone | `mac-<username>` | That Mac |
| Anyone | `run-on-any-mac` | Any shared Mac |
| Anyone | `run-on-github-mac` | GitHub's Mac, about $1.15 for all three jobs |

- **A PR has at most one of these labels.** GitHub cannot enforce that, so when
  someone adds one, the Linux job removes the older one. On a draft nothing removes
  it: if two are left when you mark it ready, the job fails and asks you to remove
  one.
- **A label stays, and counts on every push,** until a person changes it. The
  exception is `run-on-github-mac`: the Linux job removes it once its run has
  started, so the next push does not spend another $1.15.
- **Removing a label** goes back to the default at once: the PR's Mac tests
  start again on the pusher's own Mac, or on any shared Mac if they have none.
- **Nothing switches to GitHub's Macs by itself.** Only a person who adds
  `run-on-github-mac` spends money.
- **A Mac that is not shared runs only its owner's pushes.** When a teammate
  adds its label, the Linux job fails at once and says why. Without that, the
  tests would wait for a Mac that can never take them. As a second guard, a
  teammate's job asks for both `mac-<username>` and `apply-mac`.
- **"Not shared" is a rule for where tests go, not a security limit.** When a
  label or a reopen starts the run, the PR's author counts as the pusher, so a
  teammate's commit on the owner's PR can run there. Anyone who can push can also
  name the Mac in a workflow.
- **If the labels cannot be read, the Linux job fails.** It never guesses.

### The same rules while the repo is public

Decided 2026-12-26: these rules hold from the day this merges, public repo or
private. No run falls back to GitHub's Macs, so **at least one shared Mac must
be registered before this merges**, or every run waits.

**The risk of a public repo:** a stranger can open a PR that changes a workflow
to run their code on our Macs. Two guards stop it until the repo is private:

- The repo's setting "Require approval for all external contributors" stays on
  (it was on, 2026-12-26). **Never approve a run for an outside PR before you
  read its changes under `.github/`.**
- Our workflow never sends a PR from a fork to a developer's Mac. This alone is
  not enough, since such a PR can change the workflow.

## What people see

**The check's name** shows where the run was sent:

- `apply (mac-xiang1103)`: a known Mac
- `apply (any shared Mac)`: GitHub has not picked one yet. It cannot change the
  name afterwards
- `apply (GitHub Mac)`

**The job's first step** writes which Mac took it, as `mac-<username>`, never the
computer's own name: logs of a public repo are public. For
"any shared Mac", this is the only place that shows it.

**The owner** sees each job start and end in the Terminal window where the
runner was started. Extra windows on the screen are not a reliable sign: many
tests open none. An admin also sees each Mac as Idle, Active or Offline in the
repo's Settings, Actions, Runners.

## When a Mac is busy or offline

- **The job waits.** GitHub fails it after 24 hours, and has no setting for
  that time. A waiting job costs nothing and does not block a merge, since the
  Mac checks are not required. **A PR that changes the submit guards still waits
  for `apply-hostile`** (the root `CLAUDE.md`, KAN-666).
- **When the Mac comes online, every waiting job runs,** old ones too, except
  those of a PR closed without a merge.
- **A new push** to the PR cancels its older Mac run and starts a new one.
- **Adding or removing one of these PR labels** does the same, in the new
  place. A running test cannot move, so all three jobs start from the
  beginning. Add the label when you create the PR to lose no work.
- **Closing a PR without a merge** cancels all its runs, waiting or working, CI's
  too (`.github/workflows/cancel-closed-pr.yml`). A merged PR's runs go on.
- **Any other PR label**, such as `bug`, changes nothing.
- **When a Mac turns off during a job,** that job fails. Run it again.

## Set up a Mac

You need `gh`, signed in, and a Mac with Apple Silicon. From the repo's root:

1. **An admin** runs `.github/scripts/mac-runner.sh token` and sends you what it
   prints. It works for one hour.
2. **You** run `.github/scripts/mac-runner.sh setup` and paste the token. It:
   - installs GitHub's runner in `~/.workit-mac-runner` and checks its download;
   - asks: `Share this Mac with teammates? [Y/n]`. Yes is the default;
   - registers the Mac with `mac-<username>`, and with `apply-mac` if shared;
   - creates the PR label `mac-<username>` with its description.

Run setup again, with a new token, to change your sharing choice.
**Your username is your GitHub login,** which can differ from your git name.

**No admin token is stored in the repo.** Anyone who can push a branch could
use it in a workflow, so every developer would become an admin.

## Go online and offline

Going online is always by hand: the owner runs `.github/scripts/mac-runner.sh
start`, and the Mac is online until they press Ctrl-C. It never starts at
sign-in. The start command keeps the Mac awake, but closing a laptop's lid
usually still makes it sleep.

- Stop the runner before you use Apply yourself or need your Mac. The runner
  does not know about tests or apps that you start by hand.
- Stopping during a job stops that job.
- **The runner uses your account, so a job's code can do what you can do.** It
  can read your files, your `.env` files too, and use your `gh` login. On a repo
  admin's Mac, a job therefore has admin rights on the repo. Accepted 2026-12-26:
  everyone who can push is an admin already, and no outside PR's run is approved.
  A separate macOS account for the runner would remove the risk.
- Share your Mac only because you trust everyone who can push to the repo.

## Nightly runs

Decided 2026-12-26: they stop running each night, and a person runs them by
hand before each release of the app or the extension. A later PR does this.

**Their schedules must be off before the repo is private.** The two take about
100 minutes a night on GitHub's Macs, or about $6. Two nights would use the
whole $12.

## When a Mac leaves

- **Offline for 14 days:** GitHub removes the runner, and has no setting to stop
  that. Any connection restarts the 14 days, so going online once every two
  weeks is enough. After a removal, the start command says so, and the owner
  runs setup again with a new token.
- **The owner leaves:** `mac-runner.sh remove` deletes the runner
  and the PR label. An admin prints its token with `mac-runner.sh remove-token`.
  If the label stayed, that person's tests would wait for a Mac that no longer
  exists.
- **The owner changes Macs:** run `remove` on the old Mac before `setup` on the
  new one. If the new one is already set up, never run `remove` on the old one: both
  have the same name, so it would delete the new Mac's label and maybe its runner.
  Stop the old one and delete its `~/.workit-mac-runner` folder instead.
- **WorkIt for Mac is open:** the start command refuses to go online. If you open
  the app after that, a Developer checkout's app fails Apply's jobs at once
  (`apply-agent/tests/conftest.py`), but the installed app does not: the tests run
  beside it and can slow the Mac or miss their timing. Press Ctrl-C first.

## How it is built

- `.github/workflows/mac-tests.yml`: the three jobs, and the Linux job `place`
  that decides. It starts only for a PR that changes what a Mac tests: in 30
  days, 275 of 412 CI runs did, so `place` is about 275 minutes a month, $1.65.
- `.github/scripts/mac-place.mjs`: the rules above. `mac-place.test.mjs` has a
  test for each.
- `.github/scripts/mac-runner.sh`: setup, start and remove, and the admin's
  commands.
- **Who pushed:** GitHub names the pusher only on a push. When a label or a
  reopen starts the run, the PR's author counts as the pusher.
- **Python** comes from `uv` on a developer's Mac, since `actions/setup-python`
  works only in GitHub's own `/Users/runner`.
- **Browsers** are the runner's own, in `~/.workit-mac-runner/browsers`, never
  the ones your checkouts use.
- **No key of your shell reaches a test:** the start command gives the runner a
  clean environment. Files in your home folder are still readable.
- **No cleanup step.** `apply-agent/tests/chrome_reaper.py` stops every Chrome a
  test started when its test process ends, killed or not, and no other Chrome.

## Left out until someone needs it

- More than one Mac for a person (setup on a second one replaces the first), and
  Intel Macs.
- A page that shows the Macs. GitHub's Runners page does.

## Before the merge

1. An admin runs `mac-runner.sh labels` once.
2. Register one Mac as shared, and go online.
3. On this change's own PR, check: the owner's push, each PR label, and a job
   cancelled in the middle (no Chrome of its own stays open).
4. After the merge, one PR from a developer with no Mac.

Each step's time limit was measured on GitHub's Macs. Check them on ours.

**Turn the nightly schedules off before the repo is private.**
