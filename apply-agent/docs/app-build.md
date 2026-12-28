# Building and testing WorkIt for Mac

How to build the app, change what goes into it, and test the built app on a
Mac (KAN-833, W8 of `../../docs/desktop_application_auto_apply.md`). The
rules and their reasons are in "Build rules", below.

## Build

From `apply-agent/`, on an Apple Silicon Mac with Xcode's Command Line Tools
and uv:

| Command | What it builds | Time |
|---|---|---|
| `python3 scripts/build_mac.py` | A test build from the working tree, uncommitted changes too | About 1.5 minutes with a warm compile cache, 6 to 7 from cold |
| `python3 scripts/build_mac.py --release` | A build for students, from the current commit's files only, with complete notices and no ccache. It refuses to start while `scripts/build_mac.py` or `scripts/build_common.py` has uncommitted changes | 6 to 7 minutes, as a cold test build (it compiles every C file) |

Each build signs every program in the app with the hardened runtime, with
no flag: with the Developer ID when the Mac's keychains hold one (`signer`; only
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
and the Apps list's entry (WorkIt Auto Apply, 0.1.0, WorkIt; now WorkIt). The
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
- A new rule about what ships goes in "Build rules", below, in the same
  change.

## Build rules

The rules for `scripts/build_*.py`, `scripts/notarize_app.py` and
`scripts/publish_app.py`, each with the failure it prevents. A new rule
about what ships goes here, in the same change; `../CLAUDE.md`, "Building
the app", names the hardest.

### Every OS

- **One build script for each OS, one file of shared stages** (KAN-859):
  `scripts/build_common.py` holds what every OS's build does alike (the
  venv, `STUDENT = True`, the comment strip, the inputs, the release's copy
  of the commit, `LEAVE_OUT`, and `check_app`, the checks that refuse an
  app), and each OS's script (`build_mac.py`; `build_windows.py`, P10 of
  `../../docs/windows_desktop.md`) keeps its own compile, signing and
  package. A change to a shared stage changes every OS's app, so test it on
  each.
- **A release builds from the commit, never the working tree** (KAN-833).
  `--release` exports the current commit's files of this folder with `git
  archive` into `build/source` and builds from there, so an untracked or
  uncommitted file can't get in, and says when the working tree has
  changes it leaves out. The build script itself runs from the working
  tree, so a release refuses to start while it has uncommitted changes,
  which would decide what the app holds while `WorkItCommit` names another
  commit. Before, a test file in `src/apply` went into the wheel
  (hatchling takes any file git doesn't ignore). `git archive` runs from
  the repo's top folder: run in a subfolder, it exported nothing.
- **Releases come only from `../../.github/workflows/publish-app.yml`** on
  a GitHub Mac (steps 2 and 4, D32), signed with WorkIt's Developer ID and
  notarized: no developer holds the certificate. Sparkle is in every
  build. `--release` makes the notices strict (`../CLAUDE.md`, "The app's
  license and notices").
- **Every tool the build runs has a pinned version**: an unpinned `uvx
  pip-licenses` once failed every app build (`PIP_LICENSES`, `../CLAUDE.md`,
  "The app's license and notices"). The notices' tests use sample rows, so
  CI never runs the tool.
- **The build scripts use nothing newer than Python 3.9.6**: any
  teammate's Mac builds the same app with only Xcode's Command Line Tools,
  uv and the network, and any `python3` runs the script, macOS's own 3.9
  too (standard library only). `tarfile`'s `filter="data"` (3.9.17 and up)
  stopped a 3.9.6 release build until `committed` passed it only where it
  exists.
- **A built app is not the Mac app**: code that takes a Mac-only path in
  the built app (PyObjC, Sparkle, Apple events) checks `build.MAC_APP`, and
  a Windows-only one `build.WINDOWS_APP`, read when the code runs, never
  `"__compiled__"` alone. With `__compiled__` alone, `sign_in_link` and
  `updates` loaded PyObjC in the Windows app, which stopped at its start;
  no run from source shows it. The two flags live in `apply.build` only:
  copies in two modules let a test set one while the other stayed as it
  was.
- **The build has its own venv, `build/venv`**, from `uv.lock` with uv's
  own Python 3.12 and the `build` group (Nuitka), never the checkout's
  `.venv`: its Python can be Anaconda's or Homebrew's, which differ per
  Mac. It installs Apply as a copy and sets `STUDENT = True` there, so the
  checkout's `build.py` stays False. uv puts that Python in
  `/Users/Shared/workit-auto-apply-build/python` (`PYTHON_HOME`), never in
  its default `~/.local/share/uv`: the app carries the Python's install
  path, and from the default place every copy held the builder's user
  name. The build refuses an app whose own files (the program,
  `libpython`, the capture helper) hold the builder's home folder path.
  Only those: third-party files carry their own builders' paths, and a
  check of every file refused a teammate whose home folder matched one.
- **No docstrings in the app.** Each one is a plain sentence about how
  Apply works, and Nuitka keeps it as text in the program. The build passes
  `no_docstrings` and checks that a known docstring is gone, so code on the
  Student path must work with `__doc__` as None. Asserts stay:
  `launcher.py`'s `NEVER` check is one.
- **No JavaScript comments in the app's page code, and all of them in the
  checkout.** JavaScript in a Python string keeps its comments through the
  compile, so the build strips its own copy
  (`scripts/strip_js_comments.py`). It changes a piece only when Node
  parses it the same way before and after, keeps a comment that names a
  license, and never touches `STORE_CODE`, the modules whose page code goes
  into the Worker extension's store copy: the extension checks those files
  by sha256, and the guards are public there. The build then checks that
  the store copy's files are the same, and fails if not. A module that a
  new fixed function or guard takes code from joins `STORE_CODE`.
- **The app has no checkout and no Python.** `home.CODE` is the program's
  own folder when the module is compiled (`__compiled__`), and the build
  puts the inputs the Student path reads there (`INPUTS`: the EULA, the
  default policies, the Worker extension, the notices). A new file the
  Student path reads beside the code joins `INPUTS`. The Test Person
  sample (`sample/`) is not in the app: its profile comes from WorkIt at
  each Start (`tests/test_profile_from_workit.py`). A plain Worker's
  wrapper starts the app's own program as the relay
  (`launcher.host_command`, `scripts/app_entry.py`), never `python3 -I
  host.py`, and names it with `psutil.Process().exe()`, never
  `sys.executable`: in a Nuitka program that is a `python` beside the
  program that doesn't exist. A new place that starts the app's own
  program needs the same.
- **The build refuses an app** that compiled a module in `build.DEVELOPER`,
  holds a `.py` or `.pyc` file, or still holds docstrings or page code
  comments. The checks look for text read from the build's copy before the
  compile (`PROBES`), never text typed into the script, which a reworded
  docstring would turn into a check that always passes.

### The Mac

- **It compiles with Apple's tools and nothing from the shell.** Homebrew's
  LLVM exports `CPPFLAGS` and `LDFLAGS`, and Nuitka passed them on: the
  first build linked Homebrew's `libunwind`, which a student's Mac lacks.
  With Anaconda first on the `PATH`, Nuitka ran Anaconda's
  `install_name_tool`, which failed. So the script drops every compiler
  variable (`COMPILER_ENV`), runs Nuitka on `/usr/bin` only, and sets
  `SDKROOT`: the clang `xcrun` names finds no `stdlib.h` without it. It
  drops every `PYTHON*` variable too: `PYTHONPATH` comes before the venv,
  so a teammate's could make Nuitka compile the checkout's Apply.
  `--release` also compiles with no ccache (`--disable-cache=ccache`): on a
  Mac with Rosetta, Nuitka downloads it from nuitka.net with no hash check
  and runs it on every C file.
- **Nuitka puts the data files in `Contents/MacOS`**, beside the program,
  and names the bundle after the entry file; the script renames it, adds
  `LSMinimumSystemVersion`, `CFBundleURLTypes` (the app claims
  `workit-auto-apply://`, WorkIt's sign-in link, `sign_in_link.SCHEME`) and
  `NSAppleEventsUsageDescription` (FocusKeeper's `osascript` sends System
  Events an Apple event as the app, and with no reason macOS refuses it and
  never asks), and signs it again, since the edits break Nuitka's
  signature. Playwright's driver is 128 MB of the app.
- **`CFBundleVersion` is the build's UTC time** (`YYYYMMDDHHMM`, `--build`,
  or the clock: `build_common.build_number`), so it only grows: Sparkle
  offers an update only when the feed's number is higher than the app's,
  and `pyproject.toml`'s version, the one the student sees
  (`CFBundleShortVersionString`), stays the same over many builds. Not a
  commit count: it differs between branches.
- **Every program in the app runs with the hardened runtime** (W8 step 2,
  KAN-950, `sign_app`), in every build, so a test build fails where a
  release would: notarization needs it on every program. It signs each
  program and library on its own, Sparkle's parts in Sparkle's order, and
  the app last; never with `--deep`, which gives every program the app's
  entitlements. Each program gets only its own exceptions
  (`ENTITLEMENTS`): Node `allow-jit` (it crashed at start without it), and
  the app Apple events (FocusKeeper). Node's own release asks for five
  more, `get-task-allow` among them, which notarization refuses. A program
  that needs another exception joins `ENTITLEMENTS` with the failure it
  fixed. **A test build turns library validation off on the app alone:**
  the hardened runtime loads a library only when one team signed it and
  the program, every ad-hoc file is a team of its own, and the program
  stopped at `libpython`. A Developer ID signs every file with one team, so
  a release keeps the check.
- **The app ships the window capture helper**, `window-capture` beside the
  program (`window_capture.BUNDLED`), which the build compiles with
  `swiftc` for macOS 13 and checks with `--check`. A student's Mac has no
  `swiftc`: without the shipped one, every live tile took the slow
  captureVisibleTab path. The `.swift` source stays out of the app, as do
  `plain/mcp_tools.json`, the tools Claude drives a page with, and
  Playwright's web UIs (`lib/vite`, which Apply never opens). They are
  `LEAVE_OUT`, and the build refuses an app that holds any of them. The
  helper is the app's child process, so it has the app's own Screen
  Recording permission, which macOS keys to the app's signature: with the
  ad-hoc signature each new build asks again; a Developer ID signature
  keeps it across updates.
- **The app's icon is `assets/app-icon.png`**: WorkIt's logo at 1024 px on
  Apple's macOS icon grid, an 824 px shape with a transparent margin, so it
  shows at the size of other apps' icons. The build makes the `.icns` from
  it with `sips` and `iconutil` (`make_icon`). `src/apply/Apply.icns` is
  the developer's Dock icon (`dock_app`) and stays out of the app
  (`LEAVE_OUT`).
- **The build ends with the DMG**, `build/out/WorkIt.dmg`: the app and a
  link to Applications, with WorkIt's arrow between them (KAN-950).
  `dmgbuild` (the `build` group, so it never ships or joins the notices)
  copies the app with `ditto`, which keeps its signatures, and writes
  Finder's layout file itself: no Finder runs, which a GitHub Mac can't
  script. The arrow picture, `assets/dmg-background.png` with its `@2x`, is
  drawn for `DMG_LAYOUT`'s places by `scripts/dmg_background.py`: run it
  after a change to the layout, and commit both pictures. The disk takes
  the app's icon through Apple's `SetFile`; a Mac without it builds the DMG
  with the plain disk icon and says so. Never set dmgbuild's
  `hide_extensions`: it writes Finder's data onto the app's folder, and
  codesign then refuses the app ("Disallowed xattr
  com.apple.FinderInfo"). The license and the notices are not beside the
  app: the app holds both, and shows them in Terms and Privacy. The build
  mounts the DMG read-only and refuses one whose app fails `codesign
  --verify` or has no Applications link. A failed or refused build leaves
  no DMG: the build deletes the last one when it starts.
- **The app ejects the DMG it was installed from**
  (`updates.eject_installer`, KAN-950) when it runs from anywhere else, at
  each launch. It finds its disk by the bundle ID and build number of the
  app on it, and never ejects a disk it runs from, directly or through
  macOS's moved-aside copy of a downloaded app (App Translocation). Only
  the disk of this very build goes: a newer download the student hasn't
  dragged in yet stays, since they may open the old app first.
  `tests/test_updates.py` (in CI) holds each of those faults. The `.dmg`
  file stays in Downloads: deleting it there needs the student's leave for
  that folder, one more prompt (the user's call).
- **Updates are Sparkle 2.10.1** (W8 step 3, KAN-941). The build downloads
  the pinned release once into `build/sparkle-2.10.1/`, checked against
  `SPARKLE_SHA256` (its `bin/` holds `generate_keys` and `sign_update`),
  and puts `Sparkle.framework` in `Contents/Frameworks` without the XPC
  services (for sandboxed apps only), headers and module maps. It writes
  the settings: `SUFeedURL` (`FEED`,
  `https://downloads.workitjobs.ai/appcast.xml`), `SUPublicEDKey`
  (`SPARKLE_PUBLIC_KEY`), checks and installs with no question asked, and
  the EdDSA check before unpacking. **Never change `FEED` or
  `SPARKLE_PUBLIC_KEY`:** every app keeps both for good, so after a change
  no installed app updates again. `apply.updates` starts Sparkle's updater
  once the run loop runs, in a built app with the framework and the key; a
  run from source starts none. A new Sparkle version changes
  `SPARKLE_SHA256` and `legal/licenses/Sparkle-LICENSE.txt` in the same
  PR. How to test one: "Test an update", below.
- **`scripts/notarize_app.py` has Apple notarize a release** (W8 step 2,
  KAN-950), run by `publish-app.yml` after the build signs the app and the
  DMG with the Developer ID. It submits the DMG with an App Store Connect
  API key, waits, prints Apple's reason for each refused file, and staples
  the ticket to the DMG. That ticket covers the app in it: Apple notarizes
  a DMG only when every program in it passes. A key Apple declines stops
  it at once with the fix (`DECLINED`, in Apple's words); a dropped
  connection and a ticket not there yet are tried again, as is a timestamp
  Apple's server misses in the build (`codesign`). It runs before
  `publish_app.py`, since stapling changes the DMG and Sparkle's signature
  covers every byte. Both check the ticket with `stapler validate`, never
  `spctl`: on a Mac with Gatekeeper off, as a CI runner can be, `spctl`
  answers "override=security disabled" and judges nothing.
- **`scripts/publish_app.py` signs a release for Sparkle** (W8 step 4,
  KAN-941), run by `publish-app.yml` with the update key in
  `SPARKLE_PRIVATE_KEY` (`../../.github/CLAUDE.md`, Publish WorkIt Auto
  Apply). It writes the DMG under its build's own name and the feed (one
  item, the newest build), and it refuses four things that would fail on
  every Mac: a test build (`WorkItRelease` false: it can hold untracked
  files and incomplete notices), a DMG with no notarization ticket (macOS
  blocks it), a key whose signature the app's `SUPublicEDKey` rejects
  (checked with `cryptography`, as an app checks it), and a feed that
  ElementTree can't read or that offers another file. **It keeps
  `sign_update`'s output out of the log:** on a failure it prints its own
  message, because `sign_update`'s error repeats the key it was given. The
  key reaches `sign_update` on stdin only, and the script removes it from
  its own environment first.
- **The website's Download page shows the app's real window** (KAN-1126):
  `scripts/download_page_pictures.py` runs the built student page in the
  system's Chrome behind a fake bridge with sample jobs, and writes a
  screenshot of Auto Apply's Queue and the app's icon to
  `../../frontend/public/download/`. After a change to the window's look
  that the picture shows, build `window/` and run it again, and commit
  both pictures: the user found drawings of the window AI-made.

### Windows

`python scripts/build_windows.py` makes an unsigned test build in
`build\out\WorkIt\` (`WorkIt.exe`; `--release` for a release, as the
Mac's), then packs it ("The Windows installer", above).

- **Never rename `PACK_ID` to the app's name:** Velopack installs into
  `%LocalAppData%\<PACK_ID>` and its uninstall deletes that folder whole,
  and `%LocalAppData%\WorkIt Auto Apply` is the data folder.
- **Never change `WINDOWS_FEED_KEY`** once a Windows release holds it: the
  Windows app's updater (`updates.check_windows`) downloads only what the
  signed feed names, so after a change no installed app updates again.
- **The icon is committed, never made at build time** ("The Windows icon",
  above).
- **Nuitka compiles with Dependency Walker from a zip pinned by its
  sha256** (`DEPENDS_SHA256`), and may download nothing else: it fetched
  one with no check before. WorkIt's copy on R2 comes first ("WorkIt's
  copy of Dependency Walker", above).
- On a 16 GB laptop, pass `--jobs 6`: Nuitka runs one C compile per CPU by
  default, and 24 at once used up the memory.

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
  WorkIt's page. The browser asks to open WorkIt; the app comes to the front, signed in. A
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
  `xattr -dr com.apple.quarantine "/Applications/WorkIt.app"`
  lets it open for a test.

## Publish a release

A GitHub-hosted Mac and a GitHub-hosted Windows computer build every
release (D32), one run publishes both or neither, and every installed app
installs it, with no question.

1. Test `main`: pull it, `python3 scripts/build_mac.py`, launch the app and
   run it (above); on Windows, `python scripts/build_windows.py --release`
   and install its Setup ("The Windows installer"). The workflow builds the same commit, with the same
   hardened runtime. Two things differ: the signer, and library
   validation, which a test build turns off ("Build rules", "Every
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
(`get-task-allow`) must stay out of `ENTITLEMENTS` ("Build rules", "Every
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
