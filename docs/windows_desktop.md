# WorkIt for Windows

**Status (KAN-929):** being built. P1 to P5, P7 to P9, P12, P13 and
P11's keep awake, notices and temp folder are built and tested on the Mac. The Windows checks began on 2026-11-29:
P6 was measured and fixed there (KAN-973), and section 7's check list goes on.
P10, the package, is built (KAN-859, PR #935): Velopack, decided 2026-12-16; its
steps 1 to 5 are in (merged 2026-12-24). The first joint publish, Mac and
Windows, passed on 2026-12-25 (`publish-app.yml`, run 51733848530) and
put the Windows feed on R2. Step 6, the download page's link, is not
built: `/download` still says "Windows coming soon". This note takes F4 and W4's "Found on the way" list
(`desktop_application_auto_apply.md`) one problem at a time. Paths
without a folder are under `apply-agent/src/apply/`.

## 1. Goals

- **A Windows developer** runs Apply from a checkout (`uv run apply ...`)
  and runs its tests.
- **A Windows user** downloads WorkIt for Windows and runs it.

Every problem that stops a developer also stops a user, so the developer
goal comes first. The user goal adds the seed in Google Chrome and a
Windows package. These already work on Windows (W4, KAN-850): the Chrome
finder, showing a folder, the clipboard, the keychain (Credential
Manager), a Worker's background start, and the window's build (KAN-867).

## 2. How a plain Worker works

```
Apply process: the Bridge (plain/bridge.py)
   |  the channel (plain/channel.py, P4)
   v
the host (plain/host.py): a relay that Chrome starts, one per Worker (P5)
   |  native messaging: Chrome joins the extension to the host's stdin and stdout
   v
the Worker extension, in Worker k's Chrome, on profile APPLY_PROFILES/plain-<k>
```

- **A Worker** is one Chrome process on its own profile. Apply starts it
  (`PlainWorkers.launch`) and stops it by its PID. One to three Workers
  (D24).
- **The host file** is the native messaging manifest that tells Chrome
  which program is the host. `PlainWorkers.install_host` writes it, with
  a wrapper, where the Worker's Chrome looks (`chrome_host.folder`): on
  macOS and Linux a `#!/bin/sh` wrapper in each Worker profile's
  `NativeMessagingHosts/`, on Windows a `.bat` in
  `APP_FOLDER/native-hosts`, which a registry key names (P5).
- **CDP Workers** (`browsers.WorkerBrowsers`) need no extension, host or
  seed. Lever, SmartRecruiters and Workable block them, so
  `worker_mode: protected` sends those hosts to plain Workers.

### How Apply knows its processes

The OS gives a dead process's PID to a new process. So Apply keeps each
PID with proof of which process it is, or keeps the live process object.

| What | Kept where | The proof |
|---|---|---|
| The Workers this Apply started | Memory: `PlainWorkers.running` and `_starting` | The `Popen`, or on the Mac `launcher.Chrome`'s `psutil.Process` |
| A Worker that outlived its Apply | `apply-owner.json` in its profile (`launcher.own`, KAN-885) | Apply's PID and start time (`_owner_alive`) |
| The Chrome that has a profile open | `browsers.chrome_pid` (P3) | A browser whose `--user-data-dir` is the profile |
| The open Apply windows | `APPLY_PROFILES/windows/` (`into.windows`) | `psutil.pid_exists` |

Apply stops a process only through an object that remembers it (`Popen`,
`psutil.Process`): psutil refuses to signal a reused PID. P7 is how to
stop a Chrome cleanly on Windows.

## 3. Why Workers copy a WorkIt-only seed

Decided (2026-11-21): each Worker has its own profile, a copy of the
seed. The seed (`APPLY_PROFILES/plain-seed`) is a WorkIt-only profile in
which the student adds the Worker extension once (`apply plain seed`).
Apply never uses or copies the student's own profile:

- Apply must start the Chrome process itself. Its switches
  (`launcher.FLAGS`) work only at start, and a profile is open in one
  Chrome at a time. Workers run side by side, so each needs its own.
- Google Chrome ignores `--load-extension`, and Chrome 136 and later
  ignore the debugging port on the default profile.
- A copy of the student's profile has no Worker extension either. It
  needs the same Windows fixes (P3 to P5). It also brings Chrome Sync,
  every sign-in, the student's own extensions (which change form
  fields), gigabytes for each copy, and cookies whose key may not move
  with the copy.
- "Sign in with Google" gives an app a token, not a browser profile. The
  student signs in to Google once in the seed, and each copy has it.

The first design filled in the student's everyday Chrome, and the team
dropped it (`apply-agent/docs/research/everyday-chrome-fill-design.md`).
Chrome for Testing (`plain_chrome: testing`) needs no seed, and the store
copy (W6) makes the seed one "Add to Chrome". The profiles are in
`home.APP_FOLDER/profiles/`: on Windows
`%LOCALAPPDATA%\WorkIt Auto Apply\profiles\`, the local AppData, as
Chrome's own. Remove All My Data deletes them.

## 4. The problems

Each problem that is not built says what breaks, whom it stops, the fix,
and when it is done. Section 5 gives each fix's kind, section 6 its
test, and section 7 the order.

### P1. File locks: built

`import fcntl` stopped every command on Windows. Every lock goes through
`apply.locks` (`held`, `tried`) now, on portalocker. Its docstring has the
rules. What the code doesn't say:

- **portalocker, not filelock:** filelock opens its lock file with
  `O_TRUNC`, which empties it. portalocker uses `fcntl.flock` on macOS and
  Linux, so the Mac's locks act as before.
- **Every lock is exclusive:** portalocker has no shared lock on Windows
  without pywin32. On Windows a lock also blocks reads of the locked
  file, so the Answer bank locks `answer-bank.lock`, not its YAML.
- **A wait on Windows gives up after about 10 s,** and `held` tries again.
- **Two jobs in one folder need two lock files:** a second lock on a file
  that this process holds waits for good. So the Repair's one-at-a-time
  lock is `repairs/.running.lock` (`repairer.RUNNING`).
- **Unix-only calls that are left** fail only when they run: in a
  developer-only module, `os.getuid()` in `schedule.Launchctl` (the Mac's
  scheduled runs, which D10 drops). `claude_cli.stream_claude`
  (`ask_model: claude`) stopped claude with `os.killpg`, which raised on
  each stop on Windows: `claude_cli.kill_tree` kills the tree through
  psutil there (2026-11-27).

### P2. "Is it still running?": built

On Windows `os.kill(pid, 0)` is no check: signal 0 is `CTRL_C_EVENT`, and
any other signal ends the process. Every check is `psutil.pid_exists`
now. On macOS and Linux it calls `os.kill(pid, 0)` itself, and another
user's process counts as running. So "it runs" never proves "it is
Apply's": `chrome_pid` checks the arguments (P3), and `_owner_alive` the
start time.

### P3. Which Chrome has a profile open: built

Chrome writes `SingletonLock`, which holds the PID, on macOS and Linux
only. Windows' `lockfile` holds no PID. `browsers.chrome_pid(profile,
system)` has an entry for each OS, and both end in one check
(`_browser_on`): a browser (no `--type=`) whose `--user-data-dir` is the
profile. On Windows it scans every process's arguments, with no filter
by program name: the check proves the Chrome, and the tests' stand-in
browser is a Python process. The scan takes 8–16 ms over 600 processes
on a Mac. Apply asks a few times for each Worker start, and once a second
during the seed's setup.

**Still open (Windows):** does the browser process carry
`--user-data-dir` as Apply starts it, and how long does the scan take?

### P4. The channel between Apply and the hosts: built

Python on Windows has no `AF_UNIX` and no `os.getuid`. `plain/channel.py`
is the one channel for the Bridge, the host, `tools.py` and `mcp.py`: a
Unix socket on macOS and Linux, a named pipe on Windows, and on every OS
a check in both directions before any message. Its docstring has the
design, and `apply-agent/docs/plain-workers/PROTOCOL.md` has the wire
format.

- **Decided (2026-11-24): a named pipe, not a port.** Every program on
  the computer, and every web page in a browser on it, can send to a
  local port: Zoom's local server let web pages start calls until 2019.
  Chrome and VS Code use named pipes on Windows. `multiprocessing
  .connection` makes and opens the pipe, so no `pywin32`.
- **Two Windows traps, read in Python's source:** a close stops a blocked
  pipe read only with `RuntimeError("shouldn't get here")`, so `Messages`
  counts every failed read as closed. And a blocked `accept` never wakes
  when the listener closes. So `close` connects once to wake it, and
  waits till it gave its pipe back: else the same process can't make
  that pipe again (`Busy`).
- **The security review (2026-11-26)** found no way past the check. Below
  its bar: Python opens the pipe with no limit on impersonation, and lets
  remote clients connect, with read access only.
- **Still open (Windows):** a close cancels a blocked read, the wake
  frees a real pipe's accept, and a second Apply gets `BridgeBusy`.

**After a pull of P1 or P4, restart every running Apply.** An old Apply
locks `answer-bank.yaml` and a new one `answer-bank.lock`. And an old
Bridge sends no challenge, so a new host waits 5 s and gives up.

### P5. The host file (native messaging manifest and wrapper): built

- **What broke.** Chrome on Windows finds a host only through the
  registry (Chromium's `launch_context_win.cc`, read 2026-11-26): the
  default value of
  `HKEY_CURRENT_USER\Software\Google\Chrome\NativeMessagingHosts\<name>`
  (then `HKLM`) is the manifest's path (`chrome_host.KEY`). Every build
  reads this key, Chrome for Testing too. And Windows can't run a
  `#!/bin/sh` wrapper.
- **Who.** Both, for plain Workers. A developer, for the accounts host.
- **Built: the host finds its Worker from its Chrome, on every OS.** The
  key is one per Windows user, so one wrapper serves every Worker and
  every profiles folder, and can name neither a Worker nor a channel.
  - The host takes the nearest browser above it (`host.browser_of`):
    Chrome starts a `.bat` host through `cmd.exe /d /s /c`, so its parent
    is no Chrome. That browser's `--user-data-dir`, `plain-<k>`, gives
    the Worker, and the folder above it the channel
    (`channel.socket_path`).
  - So a Bridge listens only there: `PlainWorkers` takes no Bridge of its
    own. The long-path fallback is always `/tmp`, never `$TMPDIR`: the
    host runs in its Chrome's environment, launchd's on the Mac.
  - The host imports psutil (decided 2026-11-26): the standard library
    can't read another process's arguments on Windows.
  - The tile takes the same browser (`window_capture.chrome_of`), for its
    check that a connection is its Worker's own (`tile._foreign_to`).
- **Built: the key and a `.bat` for the Workers' host** (`chrome_host`).
  - The manifest and the `.bat` go in one fixed folder,
    `APP_FOLDER/native-hosts`, never a profile: a key that named a test's
    temporary folder would name a deleted file once that test ended.
  - The `.bat` starts with `@echo off`, or cmd.exe writes the command into
    Chrome's pipe. Each part is quoted with each `%` doubled, then `%*`
    passes on Chrome's arguments. It is UTF-8, and its `chcp 65001 >nul`
    makes cmd.exe read it so: the OEM code page (437 on US Windows) can't
    hold a path such as `C:\Users\Łukasz`, and every Worker's start failed
    (found in review, 2026-11-26).
  - A file is written only when its text changes: on Windows a file that
    Chrome or cmd.exe has open can't be replaced.
  - The student's everyday Chrome sees the key too. That is safe: only
    the Worker extension may call the host (`allowed_origins`), and the
    host connects only from a `plain-<k>` profile. The seed's extension
    tries every 2 s, so during the seed's setup a host starts and exits
    every 2 s.
  - A checkout and the installed app on one Windows user share the key:
    the last one that starts a Worker owns it. Either one's host serves
    the other's Workers while their channel code is the same.
  - The package can use its own `.exe`, which starts through cmd.exe
    too, unless the `NativeHostsExecutablesLaunchDirectly` policy is on.
- **Built: the accounts host** (`native_host.install`, `apply
  chrome-passwords`) takes the same key and `.bat`, whose `set` line
  gives the host its data folder (`APPLY_HOME`). `doctor` reads the
  manifest that the key names (`chrome_host.found`), and its test of
  that runs on the Mac and in CI (`Machine.system`).
- **Measured (2026-11-29).** Chrome found the key and ran the `.bat`,
  the host said hello for a Worker on Chrome for Testing, and a venv's
  `python.exe` finds psutil under `-I`.
- **Still open (Windows):** `chcp 65001` in the hidden cmd.exe that Chrome starts, with a user
  folder such as `C:\Users\Łukasz`.
- **Done when.** A plain Worker on Chrome for Testing says hello on
  Windows.

### P6. A Worker with no window at start (`--no-startup-window`): built

- **What it is.** A Worker's Chrome starts with no window, so it takes no
  focus. The extension opens the window, unfocused, after its hello.
- **What broke** (measured on Windows 11, Google Chrome 158, 2026-11-29,
  KAN-973). On Windows such a Chrome quits within a second, before the
  Worker extension loads, so no Worker said hello: `apply plain seed`
  ended with "no hello from plain Worker 1 in 30 s". On empty profiles,
  after 5 s: with a window, alive; with `--no-startup-window`, gone; with
  `--no-startup-window --keep-alive-for-test`, alive. On Linux it quits
  too (`apply-agent/docs/research/held-forms-after-a-crash.md`), not
  fixed here.
- **Built.** On Windows only, a Worker's command line adds
  `--keep-alive-for-test` (`launcher.KEEP_ALIVE`, in
  `PlainWorkers.arguments`). The Mac's command line is unchanged. The
  real Worker test on Chrome for Testing
  (`tests/test_plain_workers.py`, the hello) fails without it and passes
  with it on Windows.
- **Why not a window at start,** which this note planned first. With
  `--restore-last-session`, a window at start loads the last session's
  tabs, so a job page loads before Apply guards it
  (`apply-agent/docs/restart-recovery.md`). It would also make a second
  window beside the one the extension opens. That way needs the last
  session's tabs cleared first and the guards' adversarial review
  (KAN-666).
- **What it costs.** It is a Chrome test switch, which a later Chrome may
  drop: the real Worker test then fails. And a Chrome kept alive ignores
  a close of its windows (P7).
- **Measured in review (2026-11-29, Chrome for Testing 156, a probe
  extension, not the Worker extension).** No tab of the last session
  loaded again in four cases: every window closed and a new one made in
  the same Chrome; a close, a kill and a new start; a kill with the page
  open and a new start; a click on X and a new window. `navigator
  .webdriver` stayed false, and Chrome showed no bar for the switch.
- **Built with it: a stopped Worker's connection is forgotten before its
  Chrome starts again** (`Bridge.forget`, in `PlainWorkers.launch`). The
  extension connects again 2 s after its port closes, so a stopped Chrome
  that is still up says hello again, and the next start of that Worker
  could take the dead Chrome's connection.
- **Checked in Google Chrome 158 (2026-11-29).** A Worker from the seed
  said hello: `apply plain seed` ended with "Done: a real Worker said
  hello with extension 0.3.0" and "Setup is done" (P8's "Done when").
  Then a rehearsal with `worker_mode: plain` filled a Greenhouse form in
  a Worker from that seed, 22 of 29 fields, in 165 s: the Apply window,
  Resume, answers typed on the form and in the window, and the Tracker
  write all worked.
- **Still open (Windows), in Google Chrome:** Chrome shows
  no warning bar for the switch, the window the extension opens takes no
  focus, and that window holds no tab of the last session, after a stop
  and after a click on X of the Worker's window. Also not checked: the
  switch with Chrome's "Continue running background apps" setting off,
  or under a school's policy that turns it off.

### P7. Stopping a Chrome cleanly: built from the Mac

- **What broke.** Apply stopped a Chrome with SIGTERM, then SIGKILL after
  10 s. SIGTERM lets Chrome save. On Windows, SIGTERM, `Popen.terminate()`
  and psutil's `terminate` all end the process at once, with no save. A
  Worker lost the session cookies that `--restore-last-session` keeps, so
  its job-site sign-ins went (KAN-718). The seed lost Developer mode and
  Load unpacked.
- **Built.** `launcher.ask_to_quit` is the one ask, for a Worker
  (`_stop`, `reclaim`) and the seed (`Desk.terminate`): SIGTERM on macOS
  and Linux, and on Windows `taskkill /PID <pid>` with no `/F`, which asks
  its window to close, as a click on X does (with `CREATE_NO_WINDOW`:
  from the app, a console program would flash a console). A Worker that is still up
  after `STOP_WAIT` is killed, as before. The seed is never killed: the
  wizard says what to close, and waits.
- **Measured (2026-11-29, Chrome 158).** The seed's Chrome saved
  Developer mode and the loaded extension on that close. A Worker's
  Chrome, kept alive (P6), does not quit on it: `taskkill` with no `/F`
  closed its window and the process stayed, with a window and with none.
  So every Worker's stop on Windows waits `STOP_WAIT` (10 s) and ends in
  a kill. A kill keeps the session cookies that Chrome has written
  (`apply-agent/docs/restart-recovery.md`); a sign-in from the last
  seconds before the stop may be lost. With two windows open, one
  `taskkill` closed only the newer one.
- **Not fixed: a Worker's stop on Windows** (found in review,
  2026-11-29). Each of these comes from the kept-alive Chrome:
  - Each stop takes 10 s: a form's end holds its Worker for that long
    (`PlainSite.release`), a failed start says so 10 s later, and
    `apply plain seed` ends 10 s later.
  - Orphan Workers are stopped one at a time (`launcher.reclaim_all`), so
    four of them hold a run's start for 40 s.
  - When Apply ends with no stop of its own (a crash, a closed console)
    and the student closes each Worker's window, each Chrome stays up
    with no window and no taskbar entry until the next Apply reclaims
    it. Its extension starts the host every 2 s meanwhile, and `apply
    plain seed` refuses to run ("a plain Worker ... is running"): the
    wizard reclaims no orphan.
- **Still open (Windows):** a Worker signed in to a job site is still
  signed in after its stop. And a close, as a click on X, runs a page's "Leave site?" check
  (`beforeunload`): a job site's form that Apply typed into can keep its
  Worker open, and then the kill after 10 s loses its sign-ins.
- **Done when.** On Windows, a setting changed in the seed's Chrome is on
  disk after that Chrome stops.

### P8. The seed wizard on Windows: built from the Mac

- **What it is.** `apply plain seed`, and the app's first-run Seed step,
  which runs the same wizard (`first_run.seed`).
- **What broke.** P5 and P7, and its words were the Mac's: "Finder",
  "Cmd+Shift+G", "Cmd+V", "Return" and "Cmd+Q".
- **Who.** The user. A developer skips the seed (P9).
- **Built.** `seed_setup.WORDS` has each OS's file manager and keys, which
  `instruction` and the `Wizard` pick by `system`. On Windows: File
  Explorer; in the folder picker Ctrl+L, Ctrl+V, Enter, then Select
  Folder; and to quit, Exit in Chrome's three-dot menu.
- **Still open (Windows):** the folder picker takes those keys, and a
  folder dragged from File Explorer loads.
- **Done when.** `uv run apply plain seed` ends with "Setup is done" on
  Windows.

### P9. The developer's way past the seed: built

`plain_chrome: testing` (or `APPLY_PLAIN_CHROME=testing`,
`launcher.chrome_kind`) runs plain Workers on Chrome for Testing, with no
seed. The app window's first run asked for the seed anyway, so
`uv run apply app` stayed on the Seed step. Now `first_run.seed_problem`
reads `chrome_kind()`, and the Seed step comes only for Google Chrome
(PR #676, 2026-11-26).

- **The Student build keeps Google Chrome (D21):** it reads no
  `policies.yaml`, and `policies.default.yaml` says `plain_chrome:
  chrome`. Only `APPLY_PLAIN_CHROME` changes it.
- **First run's first step still looks for Google Chrome**
  (`chrome_finder.find`), with Chrome for Testing too.
- **Still open (Windows):** `uv run apply app` with `plain_chrome:
  testing` gets past first run with no seed.

### P10. The Windows package: built, not yet published (KAN-859)

What a user downloads. The Mac's is a notarized DMG with Sparkle updates
(D17), for Apple Silicon only (D18). Windows needs a Nuitka build (W8),
an installer, updates, pywebview on WebView2, and a signature.

**Decided (2026-12-16):**

- **Velopack installs and updates,** not Inno Setup with WinSparkle, nor
  MSIX. One tool: a `Setup.exe` that installs for the one Windows user
  with no admin prompt and no wizard, and opens the app at once; updates
  from a static feed on R2 (full packages for now, step 5b). Its setup has no pages to configure:
  what it does beyond copying files is Apply's own code, in Velopack's
  hooks. MSIX is out: it moves an app's `HKCU` writes into its container,
  so Chrome would never see the native host key (P5).
- **The install folder is not the data folder.** Velopack's uninstall
  deletes `%LOCALAPPDATA%\<packId>` whole, so the packId is
  `WorkItAutoApply`, never `WorkIt Auto Apply` (`home.APP_FOLDER`). The
  host's `.bat` names the program in Velopack's `current\` folder, whose
  path stays the same across updates.
- **Shortcuts:** the Start menu and the Desktop.
- **Unsigned at first** (no Authenticode; the update feed is signed
  with a key of our own, step 2). SmartScreen warns at the download ("Windows
  protected your PC", then More info, Run anyway). The publish leaves a
  place for a signature: Azure Trusted Signing is the likely one, since a
  workflow can sign with it, as with the Mac's keys.
- **Uninstall removes the student's data, but not the job-site
  passwords unless the student says so.** Velopack's uninstall hook may
  show no window, must end within 30 s, and can't stop the uninstall. So:
  - **In the app,** Settings has Uninstall the App beside
    Remove All My Data: a warning and a tick box, "Also delete my saved
    job-site passwords". Ticked, it runs Remove All My Data first, which
    sends the waiting writes and deletes `secrets.bin` and its key;
    unticked, the hook keeps both and the queue of waiting writes, which a
    reinstall sends. Then it quits, and Velopack's uninstall starts once
    the window and its Workers have closed (built 2026-12-22, revised
    2026-12-23).
  - **From Windows' Settings** (the hook, no window): it deletes the data
    folder except `secrets.bin`, the keychain item that opens it, and the
    queue of writes waiting for WorkIt. A WorkIt server never holds the
    passwords (`desktop_application_auto_apply.md`, 3.5), so a deletion
    the student didn't choose would lock them out of each account Apply
    made; a reinstall finds both files and sends the waiting writes.
- **The install hook claims `workit-auto-apply://`** under
  `HKCU\Software\Classes`, so sign-in finishes on Windows (section 8's
  Developer sign-in problem is the same gap). The uninstall hook removes
  it.

**Steps:**

1. Compile on Windows: `scripts/build_windows.py`, beside
   `build_mac.py`, with the stages they share from `build_common.py` (a
   Nuitka standalone folder, an `.ico`; no swiftc, Sparkle, codesign or
   DMG). **Built (2026-12-17):** on a 16 GB laptop with `--jobs 6`, 490
   C files, 936 modules, 190 MB, and `check_app` passed. The program
   opened its window on WebView2 at the sign-in page, closed cleanly,
   and with `--worker-host` took the relay path and opened no window.
   Found by the build, and fixed:
   - **"Built" meant "built for the Mac."** `sign_in_link` and `updates`
     loaded PyObjC in any built app, so the Windows app stopped at its
     start with "No module named 'PyObjCTools'". Their flag is
     `MAC_APP` now, true only on the Mac: the Windows app has no updater
     and signs in with the pasted code until step 2.
   - **The build's Pillow shipped:** pypdf imports it when it is there,
     so the app held it with no notice. The `.ico` it made is committed
     now (`assets/app-icon.ico`), and Pillow left the `build` group.
   Not yet checked: a real Worker's Chrome starting the program as its
   host. A Mac's test build after the shared code moved works
   (`scripts/build_mac.py`, a teammate's Mac, 2026-12-23).
2. Velopack in the app: `velopack.App().run()` first in
   `scripts/app_entry.py`, the hooks above, and `updates.py`'s Windows
   entry (check at launch and daily, download in the background, apply
   when the student quits). **Velopack runs in the app (2026-12-21):**
   `velopack` is a Windows-only dependency, `App().run()` runs after the
   host check (so Chrome's relay loads none of it), and the build takes
   `--include-module=logging`. The built program opened its window, ran
   `--veloapp-install` and exited in 1.1 s with no window, and still took
   the relay path on `--worker-host`. **The hooks (2026-12-21,
   `apply.windows_setup`):** the install hook writes the link's key, with
   the program's path; the uninstall hook deletes it and the Workers' host
   key, stops every Chrome on a profile in the data folder (Windows
   deletes no open file), and deletes the data folder but for
   `secrets.bin` and `workit-queue.json`; the keychain item stays, since
   no hook touches it. A Developer checkout keeps its data. On the built
   program both hooks exited 0, the uninstall in 1 s. **The link's
   hand-off (2026-12-21):** Windows starts a new copy of the program with
   the link; it writes the link to the window's sign-in inbox
   (`sign_in_link.deliver`) and quits with no window, before Velopack.
   Tested on the built program: the open window stayed the only copy, and
   the inbox held the link. Not yet: the window coming in front of the
   browser (`bring_forward` is the Mac's only). **The updater
   (2026-12-21, `updates.check_windows`):** Velopack's `UpdateManager`
   on `https://downloads.workitjobs.ai/windows` (a folder apart from the
   Mac's files) checks at launch and each day, downloads a newer build in
   the background, and has Velopack's `Update.exe` install it when the
   student quits, with no window and no restart, as the Mac's Sparkle
   does. `Update.exe` ends our other programs in the app's folder first
   (the Workers' relays), so the app stops none itself. A failed check
   waits a day; a build Setup didn't install has no updater. Not tested
   end to end until step 3 makes a feed.
   **Found in review (2026-12-23): the install was asked for at the
   download, and closed the open window a minute later.** Velopack
   1.2.161's `wait_exit_then_apply_updates` waits only 60 s for the app
   to exit, then stops every program in its folder (`operation_wait`,
   then `force_stop_package`), and with no restart. The test's fake
   did what we assumed Velopack does, so it passed. Now the download
   only keeps the update, and `windows_setup.on_quit` asks for the
   install once the window and its Workers have closed (`app_entry.py`,
   after `app()`), as the app exits. The same review found: **one
   window at a time** (`windows_setup.only_copy`, a named mutex taken
   before Velopack runs): Windows starts a second copy from a shortcut,
   whose start swept the open forms' files, and Velopack's start could
   install a waiting update under the first window; **Settings'
   Uninstall only where Update.exe is** (`can_uninstall`), since a build
   run from `build\` removed the data and then failed; the uninstall
   starts after the normal shutdown (`request_uninstall`, `on_quit`);
   the hook clears `APP_FOLDER`, never `APPLY_HOME`, and keeps a
   `secrets-unreadable-*.bin`; and a ticked Uninstall that names
   submits WorkIt never got shows only them, as Remove All My Data does.
   **The feed is signed** (2026-12-23, review finding): Velopack trusts
   the feed beside a package, and both are on R2, so R2 access alone
   could have put code on every Windows student's computer; the Mac's
   Sparkle checks its own EdDSA key. The publish signs the feed
   (`WINDOWS_FEED_SIGNING_KEY`), and the app downloads only what it
   names (`updates.signed`, `WINDOWS_FEED_KEY`). The key was made on
   2026-12-23 with `publish_engine make-key`; its public half is in the
   app, and the publish refuses until its private half is the
   environment's `WINDOWS_FEED_SIGNING_KEY` (`docs/secrets.md`).
   Open for the release (step 5), closed in step 5a: velopack's wheel
   ships no license text (only an SBOM of its Rust crates), and the
   notices made on Windows listed Sparkle, which only the Mac's app
   holds.
3. `vpk pack` in the build: the Setup, the feed, the shortcuts.
   **Built (2026-12-21):** `build_windows.py` ends with `vpk pack`
   (`vpk` 1.2.161, the library's version, on the .NET 8 SDK) into
   `build\out\releases\`, for `win-x64` (vpk's default is x86), with no
   portable zip. The version is `0.1.0-b<UTC time>`: Velopack has one
   version, which must grow, and a 12-digit part is refused. The app
   (193 MB) packs to a 78 MB Setup. Tested: the Setup installed in 4 s
   with no question and opened the window; both shortcuts, the link's
   key and the Apps list's entry were there; the uninstall removed all
   of them in 2 s and kept the two files. Not yet: an update from one
   release to the next (it needs a feed the app reads, which is
   `downloads.workitjobs.ai` only).
4. Settings' Uninstall, with its tick box.
   **Built (2026-12-22):** `settings_state` says `uninstall` only in
   the Windows app (`build.WINDOWS_APP`) that Setup installed, and Settings'
   Account and data then shows Uninstall the App under Remove All My
   Data, with the tick box "Also delete my saved job-site passwords",
   off at each ask. `Bridge.uninstall` refuses during a run; ticked, it
   runs Remove All My Data first (the waiting writes sent, signed out,
   `secrets.bin` and its key deleted) and stops there when that names
   submits WorkIt never got, so the student reads them and presses
   again; then the window closes, and `windows_setup.on_quit` starts
   `Update.exe --uninstall --silent` from the install folder once the
   app has shut down, whose hook deletes the rest (revised 2026-12-23).
   Tested on the installed app (2026-12-22): signed in through the
   link's hand-off, then Uninstall with the box ticked removed the
   install folder, both shortcuts, the Apps list's entry, both registry
   keys and the whole data folder, `secrets.bin` too. The build's own
   `build\out\WorkIt\` stays: it is no install.
5. `publish-app.yml`: a Windows job beside the Mac's, to R2.
   **5a, the release build (2026-12-22):** `build_windows.py --release`
   builds from the commit (`build_common.committed`), refuses
   uncommitted build scripts, makes strict notices and writes
   `"release": true` into `build-info.json`; `--build` takes the build
   number (5b gives both OS's the same one). Every build compiles with
   Dependency Walker from a zip pinned by its sha256, in a download
   folder of the build's own (`NUITKA_CACHE_DIR_DOWNLOADS`), and Nuitka
   may download nothing else. Strict notices now refuse any part with
   no text, not only a hand entry's, which found three gaps on Windows:
   velopack and proxy_tools ship no license file (their texts are in
   `legal/licenses/`, through `FILLS`), and Python's `LICENSE.txt` is
   beside `python.exe` on Windows, where the script didn't look; Sparkle
   is the Mac's only (`Hand.system`). proxy_tools is in the Mac's app
   too, so its notices gain its text. Not checked: the Mac's notices
   under the new strict rule, which a Mac's next release build checks
   (a part with no text there stops it, with its name).
   **5b, the workflow (2026-12-22):** `publish-app.yml` builds both
   OS's from one commit and one build number, and publishes both or
   neither (`../.github/CLAUDE.md`, Publish WorkIt Auto Apply): full
   packages, no deltas, with no Authenticode, to `windows/` on R2 (the
   `.nupkg`, `WorkIt-Auto-Apply-Setup.exe`, `releases.win.json` and its
   signature `releases.win.json.sig`). Not run yet: a
   workflow runs only from `main`. The first two runs after the merge
   are the update test: install from the first, and the second updates
   it when the app quits.
   **The name (2026-12-23):** KAN-1126 named the Mac app WorkIt on
   `main` while this was built, and the Windows app follows its rule:
   `WorkIt.exe`, "WorkIt" in the Start menu and Apps list, "WorkIt for
   Windows" in the notices, "the app" in Settings' Uninstall, and the
   Setup saves as "WorkIt Setup.exe". The identifiers keep the old name:
   the pack ID `WorkItAutoApply` (so its install folder), the data
   folder, the link scheme and the Setup's address on R2.
6. The download page: a Windows link beside the Mac's. **Moved to a
   later PR** (2026-12-23): KAN-1126 removed the signed-in Desktop App
   tab, so the link goes on the public `/download` page once the first
   publish has put a Setup on R2.

**Left before the first Windows release** (2026-12-23):
`WINDOWS_FEED_SIGNING_KEY` is in Infisical and synced to the
`auto-apply-desktop` environment. A teammate's Mac built this branch
with `scripts/build_mac.py` (2026-12-23); its `--release` (strict
notices, signing) is first checked by the publish's `build-mac`. After the merge: test `main`'s Mac
app, run `publish-app.yml`, install from the Setup's address, and publish
again to test an update.

**To find out early:**

- **Measured (2026-12-16): Nuitka and Velopack work together, and a
  GUI program gets its pipes.** A probe built as the app is (Nuitka
  4.3.5, `--mode=standalone`, `--windows-console-mode=disable`, MSVC
  14.3, velopack 1.2.161) echoed lines through the stdin and stdout it
  was started with, one at a time as Chrome sends them, so the host
  works from the app's one program with no console. `App().run()`
  returned on a plain start, and on `--veloapp-install` it ran the hook
  and exited in 0.5 s before any of the probe's own code. Two rules for
  the build:
  - **`--include-module=logging`.** `velopack.pyd` imports `logging`
    from its Rust code, which Nuitka can't see: without it, every start
    crashed with "Failed to initialize python logging".
  - Nuitka downloaded Dependency Walker (`depends.exe`) from
    dependencywalker.com on its first Windows build, as it would ccache
    on the Mac: a release must not fetch a program with no check.
  A start of a build that Velopack didn't install prints
  `NotInstalled("Could not auto-locate app manifest")` to stderr and goes
  on: that is no error.
- Windows can't replace a running program, and Chrome starts the app's
  program as each Worker's host, again every 2 s from an orphan Worker
  (P7). An update must stop the Workers first, or it fails halfway.
- How an app starts its own uninstall: Velopack's docs don't say.
  **Found (2026-12-22):** it starts `Update.exe --uninstall --silent`,
  one folder above the program (step 4).

### P11. Smaller gaps

- **Keep awake: built from the Mac.** Windows could sleep during a run.
  `awake.awake` now calls `SetThreadExecutionState` through `ctypes`
  (system and display on), and sets it back when the run ends. Windows
  clears it when the thread ends, so a crash can't leave it on. No
  `wakepy`: it would be a library for one call. **Still open
  (Windows):** the screen stays on through a long run.
- **Notices: built from the Mac.** `apply run` and the Repairer sent
  each notice to Notification Center through `osascript`, on every OS, so
  on Windows the first notice stopped the run. Off the Mac a notice now
  goes to the terminal (`notify.desktop`, `TerminalNotifier`). A Windows
  toast needs a library: later, if a developer misses it.
- **A temp data folder: built from the Mac.** `home.in_temp` compared
  path text with "/", so on Windows a data folder in the temp folder was
  never refused (KAN-665). It compares path parts now.
- **The Repairer's programs: built from the Mac** (KAN-1116,
  developer-only). The Repairer (`apply repair`, after a run with
  `repair.max_per_day`) started `npm` by its bare name, which is
  `npm.cmd` on Windows: `subprocess` finds only an `.exe` so. `claude`
  from npm is `claude.cmd` too; the native installer's `claude.exe`
  works. Each is now started by its full path from `shutil.which`, which
  tries each PATHEXT ending (`apply.programs`): `npm test` and `npm ci`,
  every `claude -p` and doctor's `claude auth status`. **Still open
  (Windows):** a `.cmd` runs through cmd.exe, which ends a command at a
  line break, so a `claude.cmd` may get only the first line of a
  `--system-prompt` (not checked). Use the native installer's
  `claude.exe`.
- **The Dock, in words: built from the Mac** (found 2026-11-29,
  KAN-1116). A rehearsal's first lines said "open it from Apply in the
  Dock" on Windows too. They now say each OS's place
  (`dashboard.shown_in`): the Dock on the Mac, the taskbar on Windows,
  the taskbar or window list on Linux.
- **Smooth tiles.** Built (2026-12-06). The Swift capture helper is the
  Mac's. Elsewhere the Worker extension films the shown tab through its
  debugger (`Page.startScreencast`), up to 20 frames a second: 20.9
  measured on Windows, where `captureVisibleTab` gave 2 at most
  (`apply-agent/docs/plain-workers/guide.md`, "Frames: the screencast").
  Students get it with the Worker extension's next store release.
- **Focus.** Off the Mac, the extension's `windows.focus` brings a Worker
  forward. Check that Windows keeps Workers behind the student's apps
  (F4's "Test early").
- **The account list: built from the Mac** (found 2026-11-27, W11; fixed
  2026-12-07, KAN-1005). The Student build kept the list of job-site
  accounts it made in one keychain item (`tracker.ACCOUNT_LIST`), about
  143 bytes an account. A Credential Manager item holds at most 2,560
  bytes, so the 18th account would not save on Windows, and its sign-up
  would fail after the site made it. The plan was numbered items. Built
  instead: every secret Apply keeps for the student (the list, each
  password, the WorkIt sign-in) is in one encrypted file in the data
  folder, and the keychain holds only its key, 44 characters
  (`keychain.Secrets`, `apply-agent/docs/sign-in.md`). The file has no
  size limit, and the code is the same on every OS. **Still open
  (Windows):** run `tests/test_keychain_contract.py` with
  `APPLY_TEST_KEYCHAIN=1` on Windows, so the key goes in the real
  Credential Manager.

### P12. A developer's Apply window: built from the Mac

- **What broke.** Every `apply rehearse` and `apply run` opens its Apply
  window (`dashboard.open_window`) with the Dock app and `open -na`,
  finds it with `pgrep`, and raises it with AppleScript. Windows has none
  of them, so each run stopped at its start, and each window's close too.
  Found on the way (2026-11-27): M1 needed it.
- **Built.** Off the Mac the window is Google Chrome itself
  (`_open_elsewhere`), started with `--app` on the window's own profile
  through `launcher.start_in_background`, and found by that profile
  (`browsers.chrome_pid`, then its `--app`). It quits through
  `ask_to_quit`. With no Chrome, the run goes on and prints the address.
  A tile's Show in Finder goes through `seed_setup.reveal`.
- **Still open.** Off the Mac nothing raises the window: `raise_window`
  says False. The button still says "Show in Finder". **Windows:** the
  window opens behind the student's work, and closes when its run ends.
  With an answer draft not saved, its page asks "Leave site?" first
  (`dashboard_page.py`), so it stays open until the student answers.

### P13. Text in the OS's encoding: built from the Mac

- **What broke.** 177 text reads and writes named no encoding
  (`read_text`, `write_text`, `open`, and a command's output with
  `text=True`), so they used the OS's own: UTF-8 on a Mac, the code page
  on Windows (cp1252 on US Windows). A UTF-8 file with "Łukasz" in it
  failed to read there, and an answer with "→" failed to write. Chrome's
  Preferences, the profile, the Answer bank and the Fill engine are UTF-8.
  Found on the way (2026-11-27).
- **Built.** Each one names `encoding="utf-8"`, and
  `tests/test_each_os.py` fails on a new one in `src/apply`.
- **Built: the output too.** A pipe or a file takes the code page as
  well, so `apply rehearse ... > run.log` stopped at its first "→".
  `cli.main` makes stdout and stderr UTF-8 on Windows
  (`cli.utf8_streams`). The console is UTF-8 already.
- **Tests on Windows run with `PYTHONUTF8=1`:** the tests' own reads and
  writes name no encoding. The source test covers Apply's.

## 5. Kind of fix

`apply-agent/CLAUDE.md` ("Code that differs by OS") has the rules: a
library first, else one entry for each OS in one function. Two more:
Apply's code has no Windows-only file (only the package's scripts are),
and a Windows-only module (`winreg`, `msvcrt`) is imported inside its
Windows entry, since the Mac has none.

| Problem | Kind of fix |
|---|---|
| P1 to P5, P9 | Built (above) |
| P6 no startup window | Built: a Windows entry in `PlainWorkers.arguments` |
| P7 clean quit | Built: `taskkill` with no `/F` in `ask_to_quit`'s Windows entry |
| P8 wizard words | Built: a Windows text in the same function |
| P10 package | Windows-only build, installer and signing scripts, outside Apply's code |
| P11 keep awake | Built: a Windows entry in `awake.awake` |
| P12 Apply window | Built: one entry for the Mac and one for the rest, in each window function |
| P13 encoding | Built: the same code on every OS |
| P11 account list | Built: the same code on every OS, one key in the keychain and the secrets file |

## 6. Tests

Each test names the one fault that it alone turns red (`apply-agent/
CLAUDE.md`, "Every test earns its place"). The built fixes' tests are in
`tests/test_each_os.py`, `tests/test_locks.py` and
`tests/test_plain_channel.py`, all in the fast list.

| Problem | Test, new or extended | The fault it turns red |
|---|---|---|
| P5 | Built: `tests/test_plain_bridge.py`, the real host under a fake Chrome (`tests/fake_chrome.py`), with a process between them as cmd.exe | A host speaks for the wrong Worker or channel |
| P5 | Built: `tests/test_each_os.py`, the tile's `chrome_of` under the same fake | The tile takes cmd.exe for a Worker's Chrome |
| P5 | Built: `tests/test_each_os.py`, with a fake `winreg`: the key names the manifest, the `.bat` passes Chrome's arguments and echoes nothing, and only the Worker extension may call the host | Chrome on Windows finds no host, or the host gets a broken port |
| P5 | Built: `tests/test_each_os.py`, the accounts host's key, `.bat` and `chrome_host.found` | The accounts host can't start on Windows, or reads another data folder |
| P6 | Built: `tests/test_each_os.py`, a Worker's command line on each OS | A Worker on Windows quits before its hello, or the Mac's command line changes |
| P6 | Built: `tests/test_plain_bridge.py` (`Bridge.forget`) and `tests/test_plain_no_hello.py` (`launch` calls it before the Chrome starts) | A Worker's next start takes the stopped Chrome's connection or refusal |
| P7 | Built: `tests/test_plain_seed_setup.py`, the seed's Chrome is asked with `taskkill` and no `/F`, never killed; `tests/test_each_os.py`, a Worker is asked first and killed only after `STOP_WAIT`, and a reused PID is never asked | A forced stop loses the student's clicks and the Workers' sign-ins |
| P8 | Built: `tests/test_plain_seed_setup.py`, every line the wizard says on Windows | A Windows user is told Finder and Cmd keys |
| P12 | Built: `tests/test_each_os.py`, the window on Windows opens, is found by its profile, isn't opened twice, and an older one is asked to close | A developer's run on Windows stops at its start |
| P13 | Built: `tests/test_each_os.py` reads the source | A text read or write in Windows' code page |
| P9 | Built: `tests/test_first_run.py`: with `plain_chrome: testing`, first run needs no seed | Workers on Chrome for Testing wait on a seed they never use |
| P11 account list | Built: `tests/test_keychain_contract.py`, 100 accounts, their passwords and their list save and read back through a fake keychain that refuses an item over 2,560 bytes, and it holds one item; `tests/test_first_run.py`, Remove All My Data deletes the file and its key | The 18th account isn't saved on Windows |
| All | A real plain Worker on Chrome for Testing says hello and fills (`test_plain_workers.py`, `test_plain_guards.py`, `test_plain_routing.py`) | A break anywhere between Apply and the extension |

- **A Windows CI job: built** (KAN-956, 2026-12-23; decided
  2026-11-24 as a list of only the files that pass, revised the day it
  was built). `apply-fast` runs on `windows-2025` beside Ubuntu, with
  **the same lists**: a test that can't run on Windows skips there with
  its reason, and one that only assumed a POSIX computer was fixed to run
  on both (`../.github/CLAUDE.md`, the Apply jobs). Measured first on a
  Windows 11 laptop: 96 of the 113 fast files and 33 of the tile's 43
  tests passed as they were. The rest found two faults in the app, fixed:
  - **The data-folder hook let every raw read through**
    (`tools/block-apply-home-reads.sh`): with no `jq`, it took Windows'
    Microsoft Store `python3` stub for a reader. It now counts only a
    reader that ran, and refuses with none.
  - **A form's tile could show and press its old tab** (`plain/tile.py`):
    it picked the tab shown last by `time.monotonic()`, which moves in
    15.6 ms steps on Windows, so a pop-up whose first frame came in its
    opener's step tied with it. It orders by the frame's number now.
  - **Two link sends from one process named one inbox file**
    (`app_window.send_links`, found by the first CI run): its name was
    `time.time_ns()`, which moves in the same 15.6 ms steps, and Windows'
    rename refuses a file that is there. A count in the name now.
  Not looked into: `test_review_kan717_hostile.py`'s real-Worker press
  fails with "Failed to fetch" on a Windows laptop with Chrome for
  Testing; CI installs no browser there, so it skips. Next, after M2: the
  real plain Worker tests on Chrome for Testing, that one first.
- **The tests' Chrome reaper does nothing off POSIX**
  (`tests/chrome_reaper.py`): a test run that is killed on Windows leaves
  its Chromes open. Close them in Task Manager.
- **No test checks** a real Worker's start on Windows in CI (P6: only
  its command line), whether Chrome saves at P7's stop, or the host
  under a school's managed Chrome. Check them by hand on Windows, and
  write each result in section 8.

## 7. Order

| Step | Goal | Problems | Setting | What works after it |
|---|---|---|---|---|
| M1 | A developer runs CDP Workers | P1, P2, P3, P12 (built) | `worker_mode: cdp` | Every host fills except Lever, SmartRecruiters and Workable |
| M2 | A developer runs plain Workers, with no seed | P4, P5, P6, P9 (built) | `plain_chrome: testing` | Every host fills, with no seed |
| M3 | A user runs the app | P7, P8, P10, P11 | the Student build | The download, the seed in Google Chrome, first run |

**The Windows checks came last** (decided 2026-11-24): fixes went on
from a Mac until every blocker seemed fixed. A teammate on Windows began
the checks on 2026-11-29 and fixes what they find there: M1 with
`worker_mode: cdp`, then plain Workers, then section 8. Each result goes
into this note.

**Next: the Windows checks below.** Every fix that a Mac can make is in.
The "Still open (Windows)" lines need a Windows computer.

### The Windows checks, in order

On Windows 11 with Google Chrome, Git, Node.js and uv, in PowerShell. Write
each result into this note: under its problem's "Still open (Windows)",
or in section 8. A step that fails stops the steps after it only when it
says so.

1. **Set up.** `git clone --recurse-submodules` the repo, check out the
   branch under test, then in `apply-agent`: `uv sync` and
   `uv run playwright install chromium`.
2. **The per-OS tests.** `$env:PYTHONUTF8 = "1"` (P13), then
   `uv run pytest -q -n auto tests/test_each_os.py tests/test_locks.py
   tests/test_plain_channel.py tests/test_plain_bridge.py
   tests/test_doctor.py tests/test_plain_seed_setup.py
   tests/test_first_run.py`. Then every file of CI's `apply-fast` list
   (`.github/workflows/ci.yml`, its "Fast tests" step), with
   `-m "not nightly"`. Each file that passes goes into the Windows CI job
   later (section 6).
3. **doctor.** `uv run apply doctor` prints a line for each check, and
   none of them crashes.
4. **Sign in.** `uv run apply login`, or the window: `uv run apply app`.
5. **M1, CDP Workers.** `worker_mode: cdp` in
   `$HOME\.config\apply\policies.yaml`, edited in Notepad or VS Code:
   `>` in Windows PowerShell 5.1 writes UTF-16, which Apply can't read.
   Only a rehearsal or the window makes that folder, so first
   `mkdir -Force $HOME\.config\apply`. Then
   `uv run apply rehearse <link>`, with the link of an open job posting
   on a Greenhouse company job board (the posting this step named until
   2026-11-29 closed, and Apply skipped it: "Closed ... (HTTP 404)").
   **Never press Submit on the held form: it sends a real application.**
   The Apply window opens behind your work (P12), the form fills and is
   held, and the window closes when you end the run. Then the same
   command through cmd, `cmd /c "uv run apply rehearse <link> >
   run.log 2>&1"`: it ends as before, and `run.log` holds the "→" (P13). Windows
   PowerShell 5.1 would save the output again in its own encoding.
6. **M2, plain Workers.** `worker_mode: plain` and `plain_chrome: testing`,
   then the same rehearsal. The Worker says hello (P4, P5). If it never
   does, look in Task Manager for a `chrome.exe` with `plain-1` in its
   command line: none means that Chrome quit at its start with no window
   (P6, fixed: Chrome may have dropped `--keep-alive-for-test`). Then `uv run pytest -q tests/test_plain_workers.py
   tests/test_plain_guards.py tests/test_plain_routing.py`.
7. **P7, a clean stop.** In a plain Worker, sign in to a job site, end the
   run, and rehearse that site again: you are still signed in. Do it once
   more on a form that asks "Leave site?" once it has text in it, such as
   a Workday application that Apply typed into: say what Chrome shows when
   Apply asks it to close, and whether the sign-in is still there.
8. **P8, the seed.** `plain_chrome: chrome`, then `uv run apply plain
   seed`. Do each step as it says (Ctrl+L, Ctrl+V and Enter in the folder
   picker; a drag from File Explorer). It ends with "Setup is done", which
   also proves P7's save for the seed.
9. **P9, first run.** `plain_chrome: testing`, then `uv run apply app`:
   first run gets past the Seed step with no seed.
10. **P11, keep awake.** Start a run in the window. In an administrator
    PowerShell, `powercfg /requests` lists `python.exe` under SYSTEM and
    DISPLAY; after the run, it doesn't.
11. **Section 8.** Answer each open question there.

## 8. Open questions

- **Is Chrome for Testing right for students?** Then they need no seed.
  D21's reason against it (Allow User Scripts) is out of date since
  KAN-839 removed user scripts. Not checked: its bot signals on the
  protected hosts. It is built for testing, and doesn't update itself.
- Does Chrome save when `taskkill` with no `/F` stops it? The seed's
  does (2026-11-29). A Worker's is kept alive and does not quit (P7).
- Does `--no-startup-window` keep Chrome running on Windows? No
  (2026-11-29): P6.
- **The check list's step 2 on Windows (2026-11-29):**
  `tests/test_each_os.py` and `tests/test_restart.py` fail in 15 tests
  and `tests/test_plain_bridge.py` in 3, with and without P6's fix.
  `tests/test_plain_workers.py`, the real Worker on Chrome for Testing,
  passes with the fix. **Read from the Mac (KAN-1116), not yet run on
  Windows.** No failure log was kept, so these causes come from reading
  the tests:
  - **Mac and Linux entries tested with "/" paths** (about 10 in
    `test_each_os.py`). Those entries build commands from a `Path`, which
    Windows prints with "\": the Chrome version's `--version`, `open -a`
    and `open -g` with the `.app`, the everyday Chrome's link, the seed
    guide's `reveal` on each OS. Fixed in the tests: each compares with
    `str(Path(...))`, so it still runs the other OS's entry.
  - **A symlink** (`test_a_stale_lock_...`): Windows makes one only in
    Developer Mode, and Windows' Chrome makes no `SingletonLock` (P3).
    Skipped on Windows.
  - **Unix modes** (`0o600` in `test_restart.py` and
    `test_plain_bridge.py`): Windows keeps none. Checked only on POSIX.
  - **`apply reopen`'s folder check: a real bug.** `batch.plan` compared
    the text of each form's profiles folder with the resolved folder, so
    on Windows "/Users/x/..." (the test's) is not "C:\Users\x\...", and a
    short 8.3 name (`RUNNER~1`) is not its long one: every form went to
    "another profiles folder". It compares resolved, case-folded
    folders now (`batch._folder`).
  - **`test_plain_bridge.py`:** the Unix socket's long-path entry calls
    `os.getuid`, which Windows lacks (POSIX only now; the Windows pipe is
    `test_each_os.py`'s); the refusal's folder was checked with "/"; and
    the fixture made its folder in `/tmp`, which is `C:\tmp` there and
    may not exist (now the temp folder off POSIX).
  - **Still open (Windows):** run step 2 again and write each failure
    that is left here, with its error.
- `tests/test_updates.py`'s installer test fails on Windows (2026-12-17):
  it checks the Mac's `/AppTranslocation/` path, which a Windows path
  never holds. The code it tests runs on the Mac only.
- **A Developer checkout's sign-in on Windows** (found 2026-11-29).
  Nothing claims the page's `workit-auto-apply://` link, and the page
  shows its code only to WorkIt's admins, so `apply login` can't finish
  for any other account. Until Apply claims the link on Windows: copy the
  link from the browser's console ("Failed to launch ...") and paste it
  at `Code:`.
- How long does `chrome_pid`'s scan take on Windows (P3)? If it is too
  slow: if Chrome deletes its `lockfile` as it closes (Chromium's source
  seems to say so, not checked), a profile with no `lockfile` has no
  Chrome, and the scan can skip it.
