# Building and testing WorkIt Auto Apply

How to build the app, change what goes into it, and test the built app on a
Mac (KAN-833, W8 of `../../docs/desktop_application_auto_apply.md`). The
rules and their reasons are in `../CLAUDE.md`, "Building the app".

## Build

From `apply-agent/`, on an Apple Silicon Mac with Xcode's Command Line Tools
and uv:

| Command | What it builds | Time |
|---|---|---|
| `python3 scripts/build_mac.py` | A test build from the working tree, uncommitted changes too | About 1.5 minutes with a warm compile cache, 6 to 7 from cold |
| `python3 scripts/build_mac.py --release` | A build for students, from the current commit's files only, with complete notices and no ccache. It refuses to start while `scripts/build_mac.py` or `scripts/build_common.py` has uncommitted changes | 6 to 7 minutes, as a cold test build (it compiles every C file) |

Each build signs every program in the app with the hardened runtime, with
no flag: with the Developer ID when the Mac's keychains hold one (only
`publish-app.yml`'s run does), else ad hoc, and then the app opens on that
Mac only.

Both write `build/out/WorkIt.app` (about 223 MB) and
`build/out/WorkIt.dmg` (about 73 MB), and replace the last ones.
`build/` is git-ignored. Each app names its commit in `Info.plist`
(`WorkItCommit`; `+changes` on a test build of a changed working tree) and
whether it is a release (`WorkItRelease`):
`plutil -p "build/out/WorkIt.app/Contents/Info.plist"`.

A failed check stops the build with one sentence that says what to fix.
Nuitka's report, `build/out/report.xml`, lists every module it compiled and
why.

### The Windows installer

`scripts/build_windows.py` ends with Velopack's `vpk pack`, which writes
`build\out\releases\`: `WorkItAutoApply-win-Setup.exe` (the download),
the app's `.nupkg` (what an update downloads; each build clears the
folder first, so it holds this build's release only, as the publish's)
and `releases.win.json` (the feed that `updates.WINDOWS_FEED` names). It
needs, once per computer:

```
winget install Microsoft.DotNet.SDK.8
dotnet tool install -g vpk --version 1.2.161
```

`vpk` must be the `velopack` library's own version in `uv.lock`: the build
refuses another and prints the `dotnet tool update` line. A release's
version is pyproject's with the build's UTC time (`0.1.0-b202612220251`),
so it grows with each build, as the Mac's `CFBundleVersion` does; a
number of 12 digits (`0.1.202612211530`) is refused, since NuGet's parts
are 32-bit. Windows' Apps list shows only `0.1.0`. There is no portable
zip (`--noPortable`): it runs with no hooks.

**Test an install** on a Windows account whose app data you can lose, or
move `%LocalAppData%\WorkIt Auto Apply` aside first and back after: the
uninstall hook clears that folder (all but `secrets.bin`, any
`secrets-unreadable-*.bin` and `workit-queue.json`) whatever `APPLY_HOME`
says, and deletes the Workers' host key. `APPLY_HOME` still moves the
app's own data while it runs; only the hook ignores it (2026-12-23: a
developer's `APPLY_HOME` set for their whole account would have gone with
the uninstall). In PowerShell, from `apply-agent\`:

```
& build\out\releases\WorkItAutoApply-win-Setup.exe
& "$env:LOCALAPPDATA\WorkItAutoApply\Update.exe" --uninstall --silent
```

Tested on 2026-12-21: Setup took 4 s and opened the window; it added
`%LocalAppData%\WorkItAutoApply\`, both shortcuts, the sign-in link's key
and the Apps list's entry (WorkIt Auto Apply, 0.1.0, WorkIt). The
uninstall took 2 s and removed all of them and the host key, and the data
folder kept only those two files.

**WorkIt's copy of Dependency Walker**, once (the user's step, with an R2
token that writes the bucket): every Windows build checks a zip against
`DEPENDS_SHA256` and tries `tools/depends22_x64.zip` on R2 before
dependencywalker.com, which is old and could go away. Upload the zip a
build downloaded (`build\depends22_x64.zip`, or the site's own) to
`s3://auto-apply-desktop/tools/depends22_x64.zip`. Until then the build
uses the site; a wrong copy fails the sha256 check and is never used.

### The Windows icon

The Windows build takes `assets/app-icon.ico`, the same picture as
`assets/app-icon.png` at the 10 sizes Windows draws (16 to 256 px). It is
committed, not made at each build: the build once made it with Pillow, and
pypdf took that Pillow into the app with no notice (2026-12-16). After a
change to `app-icon.png`, make it again and commit both (from
`apply-agent/`):

```
uv run --no-project --with pillow==13.0.0 python -I -c "import sys; from PIL import Image; Image.open(sys.argv[1]).save(sys.argv[2], sizes=[(n, n) for n in (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)])" assets/app-icon.png assets/app-icon.ico
```

## What goes into the app, and how to change it

Three lists decide what the app holds. Change only these:

| To | Change | Then |
|---|---|---|
| Ship, or stop shipping, a file or folder that the app reads beside its program (`home.CODE`) | `INPUTS` in `scripts/build_mac.py` | Launch the built app (below). |
| Keep out a file that would come in by itself: Apply's package data (any non-Python file in `src/apply`) or a library's data | `LEAVE_OUT` in `scripts/build_mac.py` | The build refuses an app that still holds it. |
| Keep a Python module out of the compile | `DEVELOPER` in `src/apply/build.py` | `tests/test_student_build.py` fails while the Student path still imports it. |

- **A module is compiled only when the Student path imports it**, from
  `scripts/app_entry.py`. A module nothing imports stays out with no list.
- **A non-Python file in `src/apply` ships by itself**, as package data. A
  file outside `src/apply` ships only through `INPUTS`.
- **Remove a file from `INPUTS` only after the code stops reading it.** The
  build doesn't check what the code reads: a missing input crashes the built
  app when it runs. `worker-extension/` is read by the Worker setup (until
  W6 uses the Chrome Web Store copy). `sample/` left the app on
  2026-11-24, ahead of the code: a built app whose data folder had no
  Applicant profile stopped at launch until W11 (KAN-834) stopped
  `student.app` from copying it, its profile now WorkIt's.
- **A release sees only committed files.** Commit a change before a
  `--release` build.
- A new rule about what ships goes in `../CLAUDE.md`, "Building the app", in
  the same change.

## Launch and test the built app

`open "build/out/WorkIt.app"` starts it as a student starts it:
the compiled Student build, with no uv, Python or source code. After a code
change, build again before you test: `uv run apply app` runs the checkout's
source instead, with `STUDENT = False` and the data folder `~/.config/apply`.

- **Its data folder** is `~/Library/Application Support/WorkIt Auto Apply`.
  For a first run from the start, quit the app and move that folder aside.
  Never read the files in it raw (`../CLAUDE.md`, "The data folder").
- **Its data is the signed-in account's on WorkIt** (W11, `docs/workit.md`):
  the profile, the Answer bank, the Story bank and voice, read at each
  Start. A new data folder opens, with no Test Person. Fill the account in
  on the website before a test; on the shared test account, a Needs-you
  answer you give saves into the profile every developer shares.
- **It reads no `policies.yaml`**, not even one in its data folder: the
  shipped `policies.default.yaml` with `build.STUDENT_POLICIES` over it
  (`ask_model: workit`, `fill_engine: workit`). So every call goes to
  WorkIt's Model route, the Fill engine is always downloaded, and a
  checkout's settings (`plain_chrome`, `worker_mode`, `--max-plan`) never
  reach it. It always calls the live WorkIt, `api.workitjobs.ai`, pinned:
  it ignores the `APPLY_WORKIT_*` variables (`docs/workit.md`), so test a
  local API from source (`uv run apply app`). `uv run apply window` doesn't
  answer it: drive it by hand.
- **Its WorkIt session** is in its own data folder's secrets file
  (`docs/sign-in.md`, KAN-1005), so a checkout's login is another one:
  signing out in one leaves the other signed in. The file's key is the
  app's one Keychain item, `WorkIt Auto Apply`. When the app's signer
  changes (an ad-hoc build after another, or a new Team ID), macOS may ask
  once whether the app may use that item: Always Allow.
- **First run** asks, one step at a time: Google Chrome, Screen Recording,
  then the Worker setup (`docs/apply-window.md`).
  Workers on Chrome for Testing (`plain_chrome: testing`) need no Worker
  setup, so first run skips it.
  - Screen Recording: with today's ad-hoc signature, macOS forgets the
    permission after each build. Turn it on again in System Settings and
    reopen the app; remove an old entry with "-" first.
  - Worker setup: Chrome opens a new tab (Chrome 157 opens no `chrome://`
    page from its command line). Paste `chrome://extensions` from the
    clipboard into the address bar, turn on Developer mode, then Load
    unpacked the folder the app puts on the clipboard. It ends when a real
    Worker says hello through the app's relay.
- **Sign-in:** Settings, Sign Out, then Connect in Browser, and Connect on
  WorkIt's page. The browser asks to open WorkIt Auto Apply; the app comes to the front, signed in. A
  checkout's sign-in helper also claims `workit-auto-apply://`. If the link
  goes to it, unregister it (`lsregister -u ~/.config/apply/"WorkIt Auto
  Apply Sign-In.app"`, the full `lsregister` path is in
  `src/apply/sign_in_link.py`); a checkout's next sign-in registers it
  again. `lsregister -dump URLSchemeBinding | grep workit-auto-apply`
  names the app that gets the link.
- **To see what it prints**, start its program directly instead of with
  `open`: `"build/out/WorkIt.app/Contents/MacOS/WorkIt"`. `APPLY_HOME=<folder>` gives it another data folder, never under
  a temp folder for a run (`home.temp_state`).
- **A Chrome the app started and left behind** (the setup's, a Worker's):
  stop it with `kill -TERM <pid>`, never `-KILL`, which loses its profile's
  last changes. Kill only processes you started.
- **The DMG:** `open "build/out/WorkIt.dmg"` shows the app, an
  arrow and the Applications link. A Mac set to show every file extension,
  the path bar or the status bar shows those in this window too; a Mac
  with Apple's defaults shows "WorkIt Auto Apply" and no bars. Once the app
  runs from anywhere else, it ejects the DMG. Until step 2 signs it with a
  Developer ID, another Mac blocks the downloaded app: there,
  `xattr -dr com.apple.quarantine "/Applications/WorkIt Auto Apply.app"`
  lets it open for a test.

## Publish a release

A GitHub-hosted Mac and a GitHub-hosted Windows computer build every
release (D32), one run publishes both or neither, and every installed app
installs it, with no question.

1. Test `main`: pull it, `python3 scripts/build_mac.py`, launch the app and
   run it (above); on Windows, `python scripts/build_windows.py --release`
   and install its Setup ("The Windows installer"). The workflow builds the same commit, with the same
   hardened runtime. Two things differ: the signer, and library
   validation, which a test build turns off (`../CLAUDE.md`, "Every
   program in the app runs with the hardened runtime").
2. `gh workflow run publish-app.yml --ref main`. Its rules, and what to do
   when a run fails: `../../.github/CLAUDE.md`, Publish WorkIt Auto Apply.

The website's Download for Mac links
`https://downloads.workitjobs.ai/WorkIt-Auto-Apply.dmg`
(`DESKTOP_DOWNLOAD_URL` in `frontend/src/lib/auto-apply-desktop.ts`, set
on 2026-12-22, KAN-1045). Each run writes its build to that address, so
a release reaches the website with no other change.

A test build signs ad hoc, so a developer needs no key. The Developer ID
certificate, the notarization key and the update key live in Infisical and
the `auto-apply-desktop` environment only (`../../docs/secrets.md`).

**When Apple refuses a build**, the notarize step prints each refused file
and Apple's reason. `sign_app` signs every program and library it finds,
but it signs Sparkle's framework part by part, so a new part of a new
Sparkle needs its own line there; and an exception notarization forbids
(`get-task-allow`) must stay out of `ENTITLEMENTS` (`../CLAUDE.md`, "Every
program in the app runs with the hardened runtime"). On your own Mac,
`codesign -dv <file>` shows `runtime` in its `flags` once a file has the
hardened runtime.

## Test an update

Test Sparkle on one Mac with a throwaway key and a local feed. Keep all of
it out of git, and delete the test build afterwards: it allows plain HTTP.

1. Make a throwaway Ed25519 key with Python's `cryptography`: write the
   private key's 32 raw bytes, base64, to a file, and keep the public key's
   32 bytes, base64. `build/sparkle-2.10.1/bin/sign_update --ed-key-file
   <file>` takes that file.
2. Build through a small driver that imports `scripts/build_mac.py`, sets
   `SPARKLE_PUBLIC_KEY` to the throwaway public key and `FEED` to
   `http://127.0.0.1:8765/appcast.xml`, adds
   `NSAppTransportSecurity: {NSAllowsArbitraryLoads: true}` to the
   Info.plist it writes (macOS refuses plain HTTP without it), and calls
   `main()`. Copy that app aside: it is version N.
3. Build again a minute later (`CFBundleVersion` is the minute): version
   N+1. Sign its DMG (`sign_update --ed-key-file <file> <dmg>` prints the
   enclosure's `sparkle:edSignature` and `length`), write an
   `appcast.xml` with one `<item>` for it, and serve the folder with
   `python3 -m http.server 8765 --bind 127.0.0.1`.
4. So that N checks at once instead of in a day: `defaults write
   ai.workitjobs.autoapply SUHasLaunchedBefore -bool true` and `defaults
   write ai.workitjobs.autoapply SULastCheckTime -date "2020-01-01 00:00:00
   +0000"`. Start N with `APPLY_HOME` set to a data folder that has a
   profile. Within 30 s it fetches the feed and the DMG. Quit it
   (`kill -TERM`): N+1 replaces it in place.
5. To see a refusal, offer a higher version signed with another key: it is
   downloaded and never installed.
6. Clean up: stop the server, delete every `SU*` key from the
   `ai.workitjobs.autoapply` defaults, and delete the test app and DMG.

## Still open

- Step 2 ran: the first notarized release, `202612220306`, went live on
  2026-12-22 (KAN-1045). It must still be opened on a Mac that never
  built the app, from the website's link, for W8's "Done when".
- Step 3: a beta channel for testers is not built. Sparkle and the update
  key are in every build (2026-11-26).
- `worker-extension/` leaves `INPUTS` with W6.
- CDP Workers' Chrome is started by Playwright inside the app, so macOS may
  blame the app for Chrome's updater ("prevented from modifying apps")
  during a run on a host outside `plain_worker_hosts`.
- The app doesn't yet check that it runs from Applications; Sparkle can't
  update a copy that macOS runs from a translocated, read-only folder.
