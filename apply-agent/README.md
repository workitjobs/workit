# Apply

Apply fills job applications in its own Chrome windows. WorkIt's models
write the answers and essays, or Claude does for a developer who asks for
it. A rehearsal fills the form and stops. **A rehearsal never submits.**
Apply runs on macOS. The Linux port (KAN-860) is being built: "On Linux",
below, sets a developer up. Before you change code here, read `CLAUDE.md`.
How to test the app, and what only a Developer checkout has:
`../docs/developer_apply_agent_testing_framework.md`.

## You need

- A Mac with Google Chrome in `/Applications`, or Linux with what "On Linux"
  lists.
- [uv](https://docs.astral.sh/uv/) (`brew install uv` on a Mac).
- For engine work and the tests only: read access to the private
  `workitjobs/fill-engine` repo (the Fill engine is a git submodule). git
  must sign in to GitHub without a prompt: run `gh auth login` and then
  `gh auth setup-git` once. Without it, clone without
  `--recurse-submodules`: Apply runs WorkIt's download of the engine, as the
  app does, once you sign in (`docs/fill-engine.md`).
- A WorkIt student account: your own (sign up on workitjobs.ai, with your
  own real data), or the shared test account (`../frontend/CLAUDE.md`,
  "Auth and the API"), which is the only one Claude uses. Never make
  throwaway accounts for tests: there is one Supabase project, and each
  account is a live one.
  Apply's answers and essays go to WorkIt's Model route on
  `api.workitjobs.ai` as that account (`ask_model: workit`, the default),
  under its daily Usage cap.
- Claude Code, logged in with your own Claude plan (`claude auth login`),
  only for Claude: `uv run apply app --max-plan`, `ask_model: claude`,
  and a rehearsal's Claude fill, Rescue and company briefs.

## On Linux

x86_64 only: Ubuntu 22.04 and 24.04, Fedora, Arch Linux and NixOS. Do this
before "Set up". `uv run apply doctor` then checks it: its lines "Chrome",
"Window libraries" and "Secret Service".

1. Install a compiler, the headers PyGObject builds with, and what the window
   loads (GTK 3, WebKitGTK 4.1). Without them, `uv sync` or the window fails.

   ```sh
   # Ubuntu
   sudo apt install build-essential pkg-config python3-dev libcairo2-dev libgirepository1.0-dev gir1.2-gtk-3.0 gir1.2-webkit2-4.1 glib-networking
   # Fedora
   sudo dnf install gcc pkgconf-pkg-config cairo-gobject-devel gobject-introspection-devel libffi-devel gtk3 webkit2gtk4.1 glib-networking
   # Arch Linux
   sudo pacman -S --needed base-devel cairo gobject-introspection gtk3 webkit2gtk-4.1 glib-networking
   ```

2. Install git, uv (its installer needs `curl`; a new Ubuntu lacks both) and Google
   Chrome (<https://www.google.com/chrome/>, or the
   AUR's `google-chrome` on Arch Linux).
3. Have a Secret Service, which keeps the key to Apply's sign-ins. GNOME and
   KDE Plasma bring one. On Hyprland and Sway, install one, then log in again:

   ```sh
   sudo apt install gnome-keyring          # Ubuntu
   sudo dnf install gnome-keyring          # Fedora
   sudo pacman -S --needed gnome-keyring   # Arch Linux
   ```

   "Secret Service" warns while its keyring is locked or not made yet. That is
   no fault: its first use, which can be doctor's own WorkIt check, opens a
   prompt for its password.

**On NixOS**, `nix develop` in `apply-agent/` replaces steps 1 and 2: it opens
a shell with Python, uv, Node and Chrome. Run every `uv` command in it. You
need git before that, to clone: `nix shell nixpkgs#git` gives it. For
step 3 without GNOME or KDE Plasma, set
`services.gnome.gnome-keyring.enable = true;` in your NixOS configuration.

## Set up: three commands

Run every `uv run apply` command from `apply-agent/`. In another folder,
your shell runs macOS's own `apply`, an unrelated command that prints only
`usage: apply [-a magic] ...`.

```sh
git clone --recurse-submodules https://github.com/workitjobs/workit.git
cd workit/apply-agent
uv run apply app
```

If you cloned without the submodule and have access, run `git submodule
update --init` in the checkout; with no submodule, Apply runs WorkIt's
engine and says so. `uv run` installs Apply's dependencies by itself the
first time, so there is no `uv sync` step.

The window does the rest, as it does for a student. Connect in Browser
opens WorkIt's sign-in page in your browser; press Connect there, and the
window comes back signed in. Connecting agrees to the terms the screen
links (Terms and Privacy). First run then asks for Google Chrome, Screen Recording, and the Worker setup: Developer mode and
Load unpacked of the Worker extension in a new Chrome. With
`plain_chrome: testing` in `~/.config/apply/policies.yaml`, Workers run on
Chrome for Testing, and first run skips the Worker setup.

The window fills with the signed-in account's data on WorkIt, as a
student's app does (W11, `docs/workit.md`): its profile and Application
Info answers, its default resume, its Answer bank, and the Story bank and
voice WorkIt builds from its writing samples. It reads no Test Person and
no profile file. So fill in the account on the website first. To send your
own `applicant-profile.yaml`, `story-bank.md` and `voice.md` from the data
folder once, run `uv run apply upload`: WorkIt keeps only what it lacks.
**On the shared test account, every developer's data is one profile:** a
Needs-you answer saves there, so never upload your own data to it.

Paste a job posting's link and press Start. Each form stops on its last
page; never press Submit on a real posting in a test. Apply keeps the
login in your keychain (`apply-workit`), never in the repo, and refreshes
it by itself.

To try a change to your own API, run it (`../backend/CLAUDE.md`,
Commands) and set `APPLY_WORKIT_API=http://localhost:8000`. That API reads
its model keys from the team's `.env` in the checkout's root;
`npm run worktree` copies it into a new worktree.

## Rehearsals from the terminal

The terminal commands (`uv run apply rehearse` and the others) are a
Developer checkout's only. They need more setup than the window.

1. Check the setup: `uv run apply doctor`. It changes nothing: each line
   says ok, warn or fail, with a fix. It reads your `policies.yaml`, so
   its lines follow your `worker_mode` and `ask_model`. On a new Mac, four
   lines fail: "WorkIt" (step 2 fixes it), "Applicant profile" (step 3
   fixes it), "Worker profiles" (step 5 fixes it; after step 3 doctor lists
   each Worker profile, `worker-1` and on) and "Plain seed" (`uv run apply
   plain seed`, or the window's first run, fixes it: the default
   `worker_mode: protected` fills Lever, SmartRecruiters and Workable in
   plain Workers). With `worker_mode: plain` in `policies.yaml`, doctor
   checks only "Plain seed"; with `cdp`, only "Worker profiles". "Ask
   model" fails only with `ask_model: groq` or `gemini` and no key for
   them (step 6). Fix every other fail first. The warn lines are for
   optional features and optional facts (`identity.phone_type`).
   "Chromium for tests" warns until you run `uv run playwright install
   chromium`, which only the tests need.

2. Sign in to WorkIt: run `uv run apply login`, or use the window's
   Connect in Browser (above); both keep the same login, which every command uses. Sign in
   on the page it opens, and allow the browser to open the sign-in link:
   Apply takes it, with no code to paste. `uv run apply doctor` then says
   "WorkIt: logged in as" your email. If it says that the login expired,
   sign in again.

   The login also lets Apply write your applications to your Applications
   Tracker on WorkIt: a submit as Applied (with the resume sent), a
   Handoff, a missing fact or a held application as Needs you.

3. Rehearse one Greenhouse job posting as Test Person:

   ```sh
   uv run apply rehearse https://job-boards.greenhouse.io/formlabsinternships/jobs/8223362
   ```

   Your data folder (`APPLY_HOME`, default `~/.config/apply/`) is empty, so
   Apply copies the Test Person sample data (`sample/`) into it, and the
   rehearsal's window says "Sample data". Only the terminal commands read
   it: the app's window reads WorkIt. Apply fills the form as Test Person
   and stops. The result is "Filled, not
   sent". The first time takes about ten minutes, because Claude researches
   each company before it writes. The record (the answers and a
   screenshot) is in `~/.config/apply/rehearsals/<date>/`. Chrome stays
   open on the filled form; press Ctrl-C to stop Apply.

   Greenhouse and Lever postings work with the sample data. **Workday
   does not.** Workday refuses the sample's `example.com` email and 555 phone
   number. A Workday rehearsal also makes an employer account, and Workday
   sends mail to that address. Rehearse Workday only with your own data
   (step 4).

4. Use your own data. Replace the Test Person files in `~/.config/apply/`:
   `applicant-profile.yaml` (copy `applicant-profile.template.yaml` from
   this folder and fill it in),
   `story-bank.md`, `voice.md`, your resume PDF and
   `company-briefs/`. A relative path under `files:` in the profile is read
   from the data folder. If you edit the sample profile instead, delete its
   `sample_data: true` line, or the window keeps saying "Sample data". Never
   put these files in the repo. The terminal commands read these files;
   `uv run apply upload` sends them to your own WorkIt account for the
   app's window. The Answer bank is not a file: it is on WorkIt.

   To keep test data apart from real data, set `APPLY_HOME` to another
   folder under your home folder (a run refuses a temp folder). Set
   `APPLY_PROFILES` too, or the Chrome profiles go under
   `APPLY_HOME/profiles`.

5. Sign in to Google in Worker profile 1, by hand. Use the account you
   apply with. Quit Chrome (Cmd-Q) when you are done:

   ```sh
   "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
     --user-data-dir="$HOME/.config/apply/profiles/worker-1" \
     --use-mock-keychain --password-store=basic
   ```

   With `APPLY_HOME` or `APPLY_PROFILES` set, use the folder that `uv run
   apply doctor` prints. A run copies this profile to the other Workers.

6. Optional Keychain items. Save each one from `apply-agent/` with
   `uv run keyring set <service> <account>`, which asks for the value:
   - `apply-gmail`: a Gmail app password, so Apply can read Workday and
     Greenhouse verification codes (also the code a job site emails after
     you press Submit on a rehearsal's page: Apply types it in, and Submit
     stays yours to press)
     ([docs/accounts-setup.md](docs/accounts-setup.md)).
   - `apply-ntfy`: an ntfy topic for phone notifications
     (`./scripts/setup-wizard.sh` sets it up).
   - `apply-groq` (account `api.groq.com`) and `apply-gemini` (account
     `generativelanguage.googleapis.com`): your own Groq and Gemini API
     keys, only for `ask_model: groq` or `gemini`, which can't run a call
     whose prompt moved to WorkIt; used before the `.env`'s
     ([docs/ask-model.md](docs/ask-model.md)). Doctor's "Ask model" line
     checks them.

7. Optional: if you used a Tracker Sheet before, put its submitted applications into
   your Applications Tracker one time. Apply first lists each add and skip,
   and writes only when you type yes:

   ```sh
   uv run apply import-sheet
   ```

   Then you can delete the saved and queued applications of jobs that you
   did not apply to. Apply first lists each delete and keep, and deletes
   only when you type yes. It never deletes an application at applied or
   later. Use `--keep <link>` for a job that you still follow:

   ```sh
   uv run apply clean-tracker
   ```

8. Optional: let the WorkIt extension in your own Chrome sign you in to the
   Workday accounts that Apply made, so Chrome saves each password in its
   password manager (KAN-592). The extension must be loaded in that Chrome.

   ```sh
   uv run apply chrome-passwords
   ```

   It installs the Apply accounts host for Chrome, and lists each account
   that Keychain has (service `apply-ats`) in the Tracker. Then open the
   extension's options page and turn on Use My Apply Accounts. On a Workday
   Sign In page of such a tenant, press Sign In with Your Apply Account in
   the WorkIt panel, then Save when Chrome asks. `uv run apply doctor` then
   says "Apply accounts host: installed". Run the command again after you
   move the checkout: the host runs this checkout's Python.

Run `uv run apply doctor` again. Then rehearse a Workday posting.

## The demo

```sh
uv run apply rehearse --start-button --workers 3 <url> <url> <url>
```

Apply opens each form and plans its answers, then waits. Press Start in the
Apply window, and the Workers fill all the forms at once, each in its own
Chrome. Nothing is sent.

## Tests

Install Chromium for the tests once: `uv run playwright install chromium`.
Ubuntu 24.04 stops that Chromium's sandbox, so the browser tests and
`plain_chrome: testing` fail there. To run them, run this once for each boot:
`sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0`. It loosens a
security setting for the whole computer. Google Chrome works without it.
CI runs ruff and only the fast test files (no browser, network or `claude`
CLI). The Filler tests need Chromium, so run the ones that your change
touches on your Mac, with `-k`: `uv run pytest tests/test_workday_filler.py
-k <name>`. Never run the full suite for a small change (over 20 minutes).

## More setup

- [docs/app-build.md](docs/app-build.md): build WorkIt Auto Apply and test
  the built app.
- [docs/accounts-setup.md](docs/accounts-setup.md): Gmail, Keychain, Google
  sign-in.
- [docs/records-setup.md](docs/records-setup.md): Records repo and
  notifications.
- [docs/tracker-setup.md](docs/tracker-setup.md): Apply's Tracker (a file
  in the data folder) and what Apply writes to your Applications Tracker.
- `./scripts/setup-wizard.sh` walks through all of them.
