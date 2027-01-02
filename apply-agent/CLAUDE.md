# CLAUDE.md — Apply

Loaded on top of the root `../CLAUDE.md` when you work in `apply-agent/`.

## What Apply is

Apply is a command-line agent that applies to job postings for one person.
It reads a job posting, fills the application form in Chrome through the
Fill engine, writes the answers and essays with hosted models (Groq, with
Gemini as backup; `claude -p` for a developer who sets `ask_model: claude`),
and shows the Apply
window (Start, Needs you, Answers, Accounts). A rehearsal fills the form and never
submits. It runs on the person's own Mac, with their own Chrome and their
own Claude Code login. Today it is a developer and power-user tool, not a student
feature: students apply through the extension and the connector (KAN-369).
KAN-723 designs WorkIt Auto Apply, the Student build of Apply: a desktop
app for students, beside the extension (decided 2026-11-13, being built;
the design doc's section 6 says where each workstream stands). It
makes every model call through WorkIt's Model route and does no research
(ADR 0005), downloads the Fill engine encrypted, puts the Worker extension
on the Chrome Web Store through the Debugger API, and is compiled without
the developer parts. Moving Apply's code to the private repo
`workitjobs/apply-agent` (workstream W0) is on hold since 2026-11-29: Apply
stays here (the design doc's W0 says why). Read
`../docs/desktop_application_auto_apply.md` before a change toward that:
it splits the work into workstreams a session can take one at a time.
`ask_model: workit` is the default (2026-11-14, KAN-723 D5): each text
call goes to WorkIt's Model route as a kind and its data, and WorkIt builds
the prompt (`../backend/app/apply_prompts/`) and runs the models; Apply
builds no `ask` prompt of its own. Before that,
`ask_model: [groq, gemini]` (2026-11-10) sent them to Groq, with Gemini as its backup, on shorter (lean) essay
prompts, with keys from the checkout's `.env` (`docs/ask-model.md`).

Workers default to `worker_mode: protected` (2026-11-06, KAN-723): plain
Workers fill the hosts that block CDP Workers, and CDP Workers fill the rest
(`docs/plain-workers/guide.md`).

Apply has its own domain language. Read `GLOSSARY.md` and `docs/adr/` here,
not the root ones, for its terms (root `GLOSSARY-MAP.md`). Write each
glossary entry in ASD-STE100 wording: sentences of 25 words or fewer.

## How it differs from `auto-apply/` and the extension

- `auto-apply/` is the design document for WorkIt's auto apply (KAN-223)
  and its rehearsal records. It holds no runnable code.
- `autofiller_extension/` is the Chrome extension that students install. It
  fills forms in the student's own Chrome; Scout and the connector write its
  answers, and the WorkIt backend keeps its state.
- `apply-agent/` is a Python program (uv, Playwright) that runs its own
  Chrome workers. Hosted models (or Claude) write its answers. Its state is files in the data
  folder, not the WorkIt database. It calls the WorkIt API only through
  the WorkIt client (`docs/workit.md`), as the signed-in student.

Both Apply and the extension fill forms with the same Fill engine
(`docs/fill-engine.md`). A fix to how a field is read, planned from the profile, filled
or read back goes into the engine, not into Apply. Apply's own plan rules
are Apply-side checks, not fill fixes: they decide what
Claude may draft and what Apply's own read-back accepts, and the extension
has neither.

## Rules for every run

- **A change to what the Worker extension's store package holds needs a store
  release** (KAN-839). Students run the copy the Chrome Web Store publishes,
  never a checkout's, so a change reaches them only in a new store version.
  - **These change it:** the extension's own code (`worker-extension/`:
    `manifest.json`, `background.js`, `ops/`, `page/`); the guard scripts
    (anything that changes `plain/guards.FILES`: `submit_guard.py`'s scripts and
    the constants they take in); the fixed page functions (`plain/fixed.py` and
    every string it lists); and Playwright's version (`vendor/injected.js`).
  - **These don't:** the Fill engine (Apply hands it over at run time), the rest
    of Apply's Python, prompts, and page code that runs through `eval`.
  - `tests/test_worker_extension_store.py` (in CI) fails on such a change and
    says what to do: bump `worker-extension/store.json`'s `version`, set its
    `code` and `files`, then build and upload the package after merge, and
    release an app that needs it only once the store publishes it
    (`docs/plain-workers/worker-extension-todo.md`, Releases).
- **Code that differs by OS** (W4 of `../docs/desktop_application_auto_apply.md`,
  KAN-850): Apply runs on the Mac today, and WorkIt Auto Apply ports to Windows
  and Linux later (F4). A general library comes first: Python's standard
  library, `psutil` (a process's arguments; `pid_exists`), `platformdirs`
  (each OS's data and cache folders), `portalocker` (file locks, only through
  `apply.locks`),
  `pyperclip` (the seed guide's clipboard), the window's own
  `navigator.clipboard`, or Chrome itself (`/json/activate`, the worker
  extension's `windows.focus`). Per-OS code lives in one place for each job,
  with an entry for macOS, Windows and Linux picked by a `system` argument
  (`sys.platform`): Chrome's places and version (`chrome_finder.py`, the one
  Chrome finder), the window's title bar joined with its page's header
  (`title_bar.join`, the Mac's only), which Chrome has a profile open (`browsers.chrome_pid`),
  the plain Workers' channel (`plain/channel.py`), a native host's files and
  where Chrome finds them (`chrome_host`: a NativeMessagingHosts folder, or on
  Windows a registry key and a `.bat`), a Worker's command line
  (`PlainWorkers.arguments`: on Windows `--keep-alive-for-test` too, or a
  Chrome with no window quits at once, KAN-973), a Chrome's start
  (`plain/launcher.start_in_background`: a Worker's in the
  background, the seed's in front; on the Mac through `open`, never as
  Apply's child, or macOS blames the built app for what Chrome's updater
  does: "prevented from modifying apps"), a link in
  the student's everyday Chrome (`captcha.to_everyday_chrome`: `open -a` on the
  Mac, so Chrome never runs as Apply's child), a developer's Apply window
  (`dashboard.open_window`: the Dock app on the Mac, Chrome itself with
  `--app` elsewhere, found by its profile), showing a folder
  (`plain/seed_setup.reveal`), a tile's capture (`window_capture.mode`),
  and keeping the computer awake during a run
  (`awake.awake`: `caffeinate` on the Mac, `SetThreadExecutionState` on Windows), and what the Windows
  installer adds and its uninstall removes (`windows_setup`: Velopack's hooks, Settings' Uninstall, which only
  the app its Setup installed shows, and the one window a Windows session runs; the Mac's are the `.app`'s
  `Info.plist` and the Trash). FocusKeeper (`focus.py`) is the
  Mac's only: elsewhere `focus.KEEPER` is a `NoKeeper`. So is ejecting the
  installer's disk image (`updates.eject_installer`, `hdiutil`): elsewhere
  it does nothing. A new Chrome path or OS
  call goes into one of these places, with a case for each OS in
  `tests/test_each_os.py` (in CI); never a `/Applications/` path, `open`,
  `osascript`, `ps`, `fcntl`, `os.kill(pid, 0)` or a Unix socket anywhere else.
  Every text read or write names `encoding="utf-8"`: Windows' default is its
  code page (cp1252). `tests/test_each_os.py` reads the source for
  `fcntl`, `os.kill(pid, 0)`, a Unix socket and a missing encoding. `doctor`'s
  checks read Chrome for `Machine.system`, so `tests/test_doctor.py` (in CI,
  on Ubuntu) runs their Mac case on any OS. Porting to
  Windows: `../docs/windows_desktop.md` (KAN-929).
- **In the Student build no model drives the browser** (D13, KAN-861, W2
  step 2, `docs/generic-filler.md`). A job system with no Filler gets the
  generic Filler: code reads the form from the accessibility tree and does
  every click, and a model only picks an option or a Next by its number
  (`generic_fill.pick`, `generic_fill.next`). Its clicks are click paths:
  a change to them gets the adversarial review and joins
  `tests/test_submit_guard_hostile.py` (KAN-666).
- **The Student build leaves the developer parts out** (KAN-723, W3,
  `src/apply/build.py`). WorkIt Auto Apply is compiled from `apply.student`
  without the modules in `build.DEVELOPER` (`claude -p`, Claude fill, Rescue,
  Ask Claude, Repairs, Gmail, notifications, the Dock keeper, the Sheet,
  `cli.py`). So a module on the Student path never imports one of them at its
  top: import it inside the function that uses it, behind `if build.STUDENT`
  or in a path the Student build never runs (a Developer checkout's command).
  A function the Student build does run counts too: `plain/fixed.functions()`
  imported Ask Claude and the emailed code for their page strings, which loaded
  Gmail and Claude fill at every plain Worker's first page call. A string or
  class the Student path needs moves out of the developer module
  (`page_functions.py`, `one_page.py`, `code_box.py`, `adapters.AIModelError`,
  `workit.job_key`), and its callers import it from there.
  `tests/test_student_build.py` (in CI) fails when the Student path loads one,
  as it imports, builds `student.adapters()` or makes that first page call.
  Read `build.STUDENT` when the code runs, never into a constant at import. The one
  exception is `home.HOME`, which every data path is made from at import: the build
  script writes STUDENT before it compiles (`tests/test_student_build.py` checks it in a
  new process).
  The Student build reads no `policies.yaml`: `build.STUDENT_POLICIES` go over
  the defaults. A new developer part joins `DEVELOPER`, and the Student
  build's stand-in for it joins `apply.student.adapters()`.
- **In the Student build, what Apply can't do is the student's, in the Apply
  window** (KAN-855, W2 step 1, `docs/held-forms.md`). A field the form
  didn't take, a page the generic Filler can't go on from, and an emailed
  code are each held for the student, who does it through Fix here; an
  answer they type in the window goes in by the Fill engine, never a model.
  Every message says "press Fix here" (`generic_fill.FIX_HERE`), never "your
  own Chrome". Only a captcha
  takes the Worker's own window (Open in Chrome): the tile's clicks are
  synthetic, and Apply never makes one look like a person's.
- **Lisul reports a problem with an open application in a Claude Code chat:**
  send it to the form with `uv run apply ask "<company, role or application
  ID>" "<his words>"` (from `apply-agent/`). Do not open or drive the form
  yourself. `uv run apply ask --list` lists every open form. Print the reply
  to him. Never press the offer's Save for him: only his click in the window
  saves to his sources.
- **WorkIt Auto Apply's window, from a terminal:** read and drive it with
  `uv run apply window ...` (from `apply-agent/`), never a screenshot or an
  accessibility tool first. `uv run apply window state` prints every job as the
  window shows it, as JSON: each held form's answers and their sources, its
  Pre-submit flags, legal holds, Missing facts, Essays, Auto-submit's reason and
  its screenshot's path. `submit`, `cancel`, `skip`, `fill-again`, `resume`,
  `answer`, `write-myself`, `remove` and `stop` are the window's own buttons, with their own checks;
  `add` sends links as `apply app <link>` does. Submit only when Lisul says to, and never turn on `live_runs`. Use
  screen automation only when the command can't do the job, and say why
  (`docs/apply-window.md`, "The window from a terminal").
  While the window is open it holds the browser profile and the WorkIt sign-in: a script that fills a form hits
  `ProfileInUse`, and one that refreshes the WorkIt token from the same data folder can sign the window out
  (`LoginExpired`; each data folder has its own login since KAN-1005). Inspect with
  `apply window ...`; quit the window before such a script.
- **After a restart of the Mac:** run `uv run apply reopen` (`docs/restart-recovery.md`). It types
  into a sign-in only from the sign-in vault (`docs/sign-in.md`); Lisul signs in on each other "needs sign-in" tile.
- **A next posting on a job site a running Worker is signed in to:** send it
  into that Worker with `uv run apply rehearse --into`, never into a new
  rehearsal (`docs/plain-workers/guide.md`).
- **Bot detection and captchas:** Apply never evades bot detection and never
  touches a captcha. It hands them to the user.
- **The Fill engine:** run `git submodule update --init` once per checkout
  for engine work and the tests. Without it, and with no `APPLY_FILL_ENGINE`,
  a Developer checkout runs WorkIt's download, as the app does
  (`fill_engine.no_checkout`, 2026-11-28), and says so once; doctor names it.
  A folder `APPLY_FILL_ENGINE` names never falls back: a developer who named
  an engine branch would otherwise test WorkIt's published engine, unaware.
  **Read the engine only through `fill_engine.source()`**, never
  `fill_engine.ENGINE` (KAN-836, W7): with `fill_engine: workit`, with no
  engine checkout, and always in the Student build, the engine is WorkIt's
  signed download, kept only in memory, and no engine file may be written
  (`docs/fill-engine.md`, "Where the bundle comes from").
- **The website's pages load only in `apply.site_view`'s web view, never in
  pywebview's** (D36, 2026-12-02): pywebview's bridge answers every frame
  of its web view, from any origin, `_private` names too, and it can start
  runs and press through the submit guards. The website's web view has one
  handler, `workitApp`, which takes only typed facts from the website's own
  page. The app's one way into the page is `hook_call` (2026-12-03): it
  asks the website's `window.__workitApp` to `go` or `prefetch` a path it
  checked, reads back one yes or no, and loads the address itself on any
  other answer. Its one other load is the sign-in hand-over
  (`load_hand_over`): a POST of a one-time code to `/app-session`, the
  code in the body and never in an address (2026-12-24: in the fragment,
  pages read it), at an address of its own each time
  (`fresh_hand_over`), with a header no page can send (`APP_HEADER`,
  which the website asks for); no page's or frame's move there goes, a
  post included, and an answer from it that is no redirect never shows. **The web view runs
  no service worker** (2026-12-24, `SERVICE_WORKERS_OFF`): one on the
  website's origin answered the hand-over on the Mac and read its code,
  and dropping registrations first didn't stop it; a WebKit with no
  switch for them gets no web view (`NotBuilt`). **A sign-out closes
  the web view and builds a new one** (`forget`): emptying its data
  store left the page running. **Downloads keep only `KEEPS`' kinds of
  file**, each marked as downloaded, `DOWNLOADS_AT_ONCE` at once,
  then one each `DOWNLOAD_EVERY`, `DOWNLOADS_MOST` in all for a web
  view, none past `DOWNLOAD_LARGEST` (`Allowance`), each written alone
  in a hidden folder of its own (`PARTS`), watched as it writes and
  named into Downloads only once it finishes; a cancel, a failure or a
  sign-out deletes that folder whole. **A build that runs after
  `attach` gave up builds nothing**: the bridge had let go of it, and it
  showed the last student's website over the next one's window. **No
  rail press shows the website over a page that is not the Apply
  window** (`Bridge._site_off`, by `APPLY_WINDOW`): one drew it over the
  Removed screen, signed in; Remove All My Data forgets the website
  first, as a sign-out does, and closes the rail in the same hold of the
  lock (`_forget_site(off=True)`).
  **pywebview's own view loads the window's own page and nothing else, in
  no frame** (`apply.own_page`, 2026-12-22): `own_page.lock()` before
  `webview.start` refuses every move but to `about:blank` and the folder
  address `load_html` gives, and a web link (`http`, `https`) to a new
  window still opens in the student's browser. The Mac only; Windows and Linux are unlocked
  until F4. **The Student build shows the website's pages on a Mac**
  (2026-12-22, the user's call: the window's copies had drifted), the live
  website's only; Windows and Linux keep the copies (F4, KAN-1103), which
  nothing keeps in step with the website. A change to `site_view.py` or
  `own_page.py`, or anything that lets a page reach the
  bridge, joins `tests/test_site_view_webkit.py`'s hostile pages and gets an
  adversarial review before it merges, as the guards do (KAN-666;
  `docs/apply-window.md`, "The website's pages").
- **The Student build is always on the live WorkIt** (`workit.site`,
  2026-11-28). Only a Developer checkout reads the `APPLY_WORKIT_*`
  variables: the pin covers only the live hosts (D28), so another host named
  at launch got the session and the engine's download with no pin. And it
  fails closed: a WorkIt call to a host with no pin raises before it is sent
  (`workit._pinned`), so a later change that points a call elsewhere can't
  send the session unpinned. Every WorkIt call goes through `workit._send`;
  a new one must too.
- **`README.md`** is a teammate's setup path, from a clone to a rehearsal. Its
  steps and doctor's fix lines say the same thing. When you change one,
  change the other.

## Reference by area

Read the file that matches your change. Update it in the same PR: it counts as
this folder's `CLAUDE.md` for its area.

- `docs/fill-engine.md`: Apply's plan rules, `fill_engine.py`, `APPLY_FILL_ENGINE`, or what the plan answers from the Tracker, the Answer bank or a bare date.
- `docs/workit.md`: a WorkIt call, `apply login`, `import-sheet`, `clean-tracker`, the Answer bank on WorkIt (W11), a Tracker write, the already-applied check, the resume check, or the tailored resume.
- `docs/held-forms.md`: verifying, a flag, Resume, a helper thread beside the form (`stuck.beside`) or any per-form state it must see, Write It Myself, Regenerate, Ask Claude, Fill again (`apply fill-again`), page gates, a held form's job-site session (`keepalive.py`), or how a question reaches Needs you.
- `docs/ask-model.md`: `ask_model`, `ask_model.py` (Groq, Gemini), the lean essay prompts, or another model behind `ask` (`Adapters.claude`).
- `docs/prompts-and-gates.md`: a prompt, a length, cap or names gate, or the catch-all box rule.
- `docs/claude-fill.md`: Claude fill, its Next and profile clicks, its dropdowns, or a Filler's `form_url`.
- `docs/generic-filler.md`: the generic Filler (`generic_fill.py`) and its reader (`form_tree.py`), the Student
  build's Filler for a job system with no Filler of its own.
- `docs/todo-tracker.md`: the developer-only application to-do tracker (`todos.py`, `todo_scan.py`, `apply app --todos`, `APPLY_DEV_TODOS`, the window's To-dos, `apply window todos`).
- `docs/captchas-and-bot-blocks.md`: a captcha wait, a block's handoff, or `captcha.py`.
- `docs/sign-in.md`: a sign-in page, an Employer account or its password (the one Lisul chooses, its rule, Show password), where secrets live (`keychain.py`: the secrets file, its one key in the keychain through `keyring`), the sign-in vault (`vault.py`, `vault_sign_in.py`, `apply vault`), the Accounts tab, or `apply preflight`.
- `docs/app-build.md`: building WorkIt Auto Apply (`scripts/build_mac.py`), changing what goes into the app, or launching and testing the built app.
- `docs/apply-window.md`: the window's lifetime, its Dock keeper, WorkIt Auto Apply's window with no port (`apply app`, `app_window.py`), the website's pages in the window (`site_view.py`, D36), the window read and driven from a terminal (`apply window`, `app_control.py`), or what a Record keeps.
- `docs/restart-recovery.md`: what survives a restart of the Mac: Workers' sign-ins across a quit, the open-forms list (`batch.py`), `apply reopen`, and `apply preflight --open`.
- `docs/plain-workers/guide.md`: `apply/plain/`, `worker_mode`, `--into`, or the worker extension; `docs/plain-workers/worker-extension-todo.md` for its store package and what is left.
- `docs/plain-workers/PROTOCOL.md`: a message between Apply and the worker extension.
- `docs/research/`: the research behind plain Workers, Employer account sign-in, the held form's session keep-alive (`session-timeouts.md`), keeping Workers out of the student's view (`workers-out-of-view.md`: hidden Workers, a virtual screen, F10), held forms in tabs of a CDP Worker (`held-forms-in-tabs.md`, KAN-865 and KAN-876, with `tools/held_forms_tabs.py`: a form behind fills as one in front while Playwright drives it, on every saved form that fills; a window, not a tab, since a Playwright click in a tab behind waits about 2 s; a cap of 4 held forms per Worker on 8 GB), and what a Worker's Chrome crash costs held forms (`held-forms-after-a-crash.md`, KAN-866, with `tools/held_forms_crash.py`: no tab comes back; on Linux a plain Worker with `--no-startup-window` quits at once). Each note's Status line says what was built.

## The data folder (`APPLY_HOME`)

**Personal data is never in the repo.** WorkIt is a public repo. All of a
person's data is in one folder, `APPLY_HOME` (default `~/.config/apply/`):

- the applicant profile, story bank, voice and story map (the Answer bank
  is the one exception: it lives on WorkIt, W11, `docs/workit.md`, on
  purpose: `docs/adr/0007-the-answer-bank-lives-on-workit.md`; in WorkIt
  Auto Apply the profile, Story bank and voice are WorkIt's too, and a
  Developer checkout sends its own with `uv run apply upload`);
- the company briefs and stock answers;
- a `policies.yaml` that overrides `policies.default.yaml` key by key.
- the WorkIt login's lock (`workit-login.lock`); the login itself is in
  the secrets file (`secrets.bin`, `docs/workit.md`).
- the secrets file (`secrets.bin`, KAN-1005, `docs/sign-in.md`): the
  WorkIt login, the job-site passwords and the vault's logins, encrypted.
  Its key is the one item Apply keeps in the system's keychain, one per
  data folder. Each process loads it once and reads from memory while the
  file is unchanged; every write goes to the disk at once, never later
  (`docs/sign-in.md`). A developer's own keys (Gmail, ntfy, Groq, Gemini, Claude)
  stay keychain items of their own.
- Apply's Tracker (`tracker.json`) and the writes that wait for WorkIt
  (`workit-queue.json`).
- the tailored resumes that Apply gave to forms (`tailored/`, KAN-547).

Apply also writes its output there: rehearsal records, Repairs, Traces and
the Chrome worker profiles (`APPLY_PROFILES`, under `APPLY_HOME` by
default). `src/apply/home.py` derives every data path from `APPLY_HOME`.
WorkIt Auto Apply's own data folder is `home.APP_FOLDER`, each OS's
standard place from `platformdirs` (D25); W5 makes it the Student build's
`APPLY_HOME`.

**WorkIt Auto Apply keeps on the Mac only what can't leave it** (W11,
2026-11-27, `src/apply/local_data.py`): the Worker Chrome profiles and
their seed, the secrets file and its key in the keychain (its WorkIt
sign-in, each job-site account's password, and the list of those accounts,
`tracker.ACCOUNT_LIST`), each
open form's working files while it is open (its Record, trace and dismissed
flags; `open-forms.json`), small caches with no personal data, and the
writes that wait for WorkIt. It writes no `tracker.json` (`KeychainTracker`:
rows in memory for the run), no `sent/` copies, and deletes a tailored
resume once the form has it (Fill again reads it from WorkIt again). At the
student's Submit, what the form sent goes to WorkIt with the applied write
(`rehearsal.sent_answers`, `PUT .../sent`), as the form showed it at the
press: `apply.sent_capture` reads every question's field on each press of a
button on the held form, the student's own edits included, and Approve and
submit reads it just before Apply presses. The Sent resume goes by its id,
only when the form took the resume (a file of its name among what it sent);
once WorkIt has it, the application's files go (`local_data.forget`), and
at once when the student lets a form go. `local_data.sweep` runs as the app
opens: every application's files but an open form's, the profile's file
copies, and an older version's `tracker.json`, its accounts moved into the
secrets file first; a sweep that fails (a keychain the student denied) never
stops the window. **With no Tracker file and no Record past a submit, two
things read elsewhere:** the already-applied check counts an applied write
still waiting for WorkIt, so a submit made while WorkIt was down is never
filled again, and each Start sends the waiting writes first
(`student.send_waiting`); and what Lisul applied to before (the screener
facts, other roles at the company) comes from WorkIt's Applications
Tracker, which the check reads once a run into `tracker.ON_WORKIT`. Only
`build.STUDENT`: a Developer checkout keeps all of these, which are its
own. A Developer checkout also logs what didn't go through
(`apply.not_sent`, KAN-979: each unsent ending's company, role, link,
status and reason, never an answer; the newest 1000, printed by `apply
didnt-go-through`); the Student build writes none.

The repo holds only generic inputs: `policies.default.yaml` (with
`live_runs` off) and the profile template. The Question types come from
WorkIt (`GET /apply-app/types`, `apply.answering`) into the data folder's
`question-types.json` when a run starts; the answering guides live only on
the server (`../backend/app/apply_prompts/answering/`).
In a Developer checkout, when `APPLY_HOME` has no profile, Apply copies the
Test Person sample data into it and the window shows "Sample data".
**WorkIt Auto Apply never does** (W11, 2026-11-24): its profile is WorkIt's,
read at each Start with the files it names (`docs/workit.md`), and it keeps
no profile file, so a first launch needs no `sample/`. `sample/` is a
Developer checkout's only: kept in the repo, ignored for new files, and
left out of the app's build.

- Never commit a data file. `.gitignore` here lists each data file name.
- **Agents: never read this folder raw.** Run `uv run apply data keys [FILE]`
  and `uv run apply data show-key KEY [--file FILE]`. They list the keys and
  the shape of each value (`<email>`, `<text, 12 chars>`), never a value. A URL
  keeps only its scheme and the end of its host.
- Apply's own stdout and stderr go through `apply.masked` (KAN-664): the
  profile's and Answer bank's values, addresses, phone numbers, and the ids
  and tokens in a URL are masked. A print that carries a typed answer or a
  message gives only its size (`masked.sized`). Add new prints the same way.
  The one line that skips the mask is `apply login`'s link to WorkIt's
  sign-in page: its challenge is no secret, and the mask hid it.
  Traces and Records are files on this Mac and keep the real values; `apply
  trace` prints through the same mask, which can't catch a value that no data
  file holds. The Answer bank's answers are on WorkIt, not in a file (W11):
  a process learns them as its bank reads them, `apply trace` reads the bank
  first (and says so when it can't), and a report's Trace takes the
  window's own (`masked.Known.take`).
- To stop raw reads in Claude Code, install
  `tools/block-apply-home-reads.sh` as a PreToolUse hook. Nothing installs it
  for you. In `~/.claude/settings.json`, with the path to your checkout:

  ```json
  {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command",
    "command": "/path/to/apply-agent/tools/block-apply-home-reads.sh"}]}]}}
  ```

  It refuses `cat`, `grep`, `sed`, Python and other readers on
  `~/.config/apply` or `$APPLY_HOME`. It can't see a path that is built at run
  time.
  It reads each command with `jq`, else `python3` or `python`, and **counts
  a reader only if it ran** (KAN-956, 2026-12-23): Windows' `python3` can be
  the Microsoft Store's stub, which is on the PATH but only says "Python was
  not found", and taken for a reader it let every raw read through. With no
  reader that runs, it refuses every command. On Windows, Claude Code runs it
  in Git Bash.
- For a test run, set `APPLY_HOME` and `APPLY_PROFILES` to a scratch folder,
  so the run does not write into your real data folder.
- `apply rehearse`, `apply run` and `approve-pass` refuse an `APPLY_HOME` or
  profiles folder under a temp path (`/tmp`, `/private/tmp`, `/var/folders`,
  KAN-665), since a reboot wipes held forms and sign-ins there. Test Person
  (`sample_data: true`) and tests (`APPLY_TEST_TEMP_OK`, set in `conftest.py`)
  go on. Use a scratch folder under your home folder for a rehearsal.

## Testing

- **Never run the full test suite (`uv run pytest` over all of `tests/`)
  for a small change.** It takes more than 20 minutes. Run it only for a
  major change that touches many modules, and say why.
- Run only the tests that the change touches, with `-k`. For example,
  `tests/test_claude_fill.py` alone takes several minutes in one process; do
  not run the whole file again after each small fix.
- **How a Workday widget is read or filled is tested in the Fill engine**
  (`test/workday.spec.ts` there, run by that repo's CI), not again in
  `tests/test_workday_filler.py`, which tests Apply's own part: accounts,
  Rescue, reloads, saved trees, attestations and what Apply reads back
  (KAN-1139, 2026-12-29: 25 copies were cut, each after a break in the
  engine's code showed that Apply's test caught nothing the engine's
  missed). Three such tests stay, since the engine's own passed on the
  break: a date already shown typed again, entries filled again kept, and
  only the extra entry deleted.
- Run `uv run ruff check .` here before you commit. It uses the backend's
  ruff config. `pyproject.toml` lists the findings that Apply keeps on
  purpose, each with its reason.
- CI (the `apply-fast` job in `../.github/workflows/ci.yml`, on Ubuntu)
  runs ruff and only a fixed list of fast test files: the files that need
  no browser, no network and no `claude` CLI. When you add a test file that
  needs none of them, add it to that list. Only the browser tests run on
  a Mac (`apply`, `apply-hostile` in `../.github/workflows/mac-tests.yml`): your
  own if you set it up (`../docs/developer_mac_runners.md`). The web view's window tests run
  on GitHub's Mac (`web-view` in `ci.yml`). For the first two, a change to only the student page
  or the docs starts neither. Its test steps run in parallel
  (`pytest -n auto`), so a new test there can't share a fixed port or
  path with another. A test of `rehearse` with `keep_open` picks out the
  lines it checks, and never counts all it printed: when a form's thread
  is still running as the first line prints, the run also says "Apply
  submitted nothing", and a test that unpacked every line failed 5 runs
  in 400 on a busy machine (2026-11-14). `apply` installs Chrome for Testing and runs
  `test_plain_guards.py` and `test_plain_routing.py` on a real plain Worker.
  The hostile pages run in a job of their own beside it, `apply-hostile`.
  **Every test file is in a CI list** (KAN-1139, 2027-01-01):
  `tests/test_ci_lists.py` fails on one that is in none. 69 files were in
  none, and 17 of their tests had broken with nobody told. A file that opens
  Chromium joins `apply`'s "Forms, runs and the window" step (the Fillers,
  rehearsals, runs, sign-in, the window), a guard's file joins
  `apply-hostile`, and a case on a plain Worker in either carries
  `xdist_group("plain-worker")`. Before a push, still run the ones your
  change touches, with `-k`.
- **Turn Stage Manager off to run `tests/test_plain_tile.py`.** macOS draws
  few frames of a window Stage Manager set aside, so a covered Worker's tile
  is slow or frozen and its screenshots can time out, and the file skips
  while it is on. A student with Stage Manager on may see the same: not
  looked into yet.
- **Every test earns its place: one scenario, and a fault it alone turns
  red** (KAN-780: the hostile pages' 495 PR cases became 220 and still
  catch every fault they caught). A fault is a guard check switched off, a
  path's branch broken, a page's trick no other test holds. Before you add a
  test, a hostile page, a path or a timed copy:
  1. Name its fault in its comment.
  2. Find the tests that already go red on that fault: put the fault in
     (switch the check off, break the branch) and run the PR cases of the
     files it touches. When one goes red, extend that test, or add nothing.
  3. Give it the place its kind has. A page of a known kind joins its set
     (`APPLIES`, `OWN`) and runs once on PRs, on its own path; its other
     pairs go nightly by themselves. One delay per scenario: a hold that
     lasts past T stops every page that sends later than T, so a copy at
     another delay is the same test, slower.
  4. Wait on the event: a request, a selector, a flag the page sets
     (`window.saving === 0`). A hostile page's late send waits `wait_ms` on
     its clock (`LATEST` for a timer with no number). A fixed time is for a
     scenario that is itself timed (a hold, a tile's retries), and says so.
  5. Run it where its kind runs: no browser in the fast list (port 0, its
     own `tmp_path`); CDP in a parallel step; a plain Worker in the
     one-process step, or `xdist_group("plain-worker")` in a parallel file,
     since plain Workers side by side miss their timing.
  6. Keep it on PRs. A test runs only nightly when a fault run shows a PR
     test goes red on every fault it does, or when it reads only files a CI
     filter watches and the filter runs it on their change (the hostile
     controls, `CONTROLS_ON_PRS`).

  Done when its comment names the fault, the test goes red with that fault
  in, and the file's no-browser self-checks pass.
- **The submit guard's hostile pages** (`tests/test_submit_guard_hostile.py`,
  KAN-666) run every click path that presses through the guards (plain
  code's Next, the profile click, the account click, Ask Claude's press,
  the keep-alive's stay-signed-in press, Fill again) against pages built to
  trick them. Every pair must send no
  application request. A new click path joins `PATHS`, and a new trick joins
  `PAGES`, in the same PR. A pair runs only where its path looks for
  something the page holds (`APPLIES`): the four paths that press a form's
  own button take every page, the profile click only the profile pop-ups,
  Ask's press of a listed step only pages with a step list, and the
  keep-alive's presses only the session dialogs. Anywhere else the path finds
  nothing, and the pair is the guarded page sitting still: 312 of the 728
  pairs were, and 12 pages' only PR pair was one (KAN-780, 2026-11-14, found
  by recording what each pair's path pressed). A new page of one of those
  kinds joins its set; a new path that looks for its own kind of element
  gets a set. CI runs its no-browser cases, each page once on CDP on its
  own path (`PATH_FOR`, else its kind's in `OWN`, else Ask Claude's press,
  which pressed on all 91 pages), and on a plain Worker the first page, each
  path once and each `PLAIN_HOLES` page; the other pairs are marked
  `nightly` and run in `apply-nightly.yml` (KAN-780). Guard holes once ran
  on every path on PRs: a mutation study (2026-11-14: 24 faults, each one
  guard check switched off with the network rule off) found that on 54 of
  the 56 hole pages one path caught every fault the page's other paths
  caught, and the one-per-page set still catches every fault any case did.
  A page whose hole only some paths reach goes in `PATH_FOR`. A no-browser
  test fails on a pair whose path doesn't apply and on a page or path with
  no PR case.
  A case waits for the page's own late send as long as its latest timer
  and a second more, 1.5 s for a page with none (`wait_ms`; `LATEST` for a
  timer whose delay is no number), where every case once waited 3 s:
  unguarded, 78 of the 91 pages sent within 0.5 s. **On CDP the page keeps
  that time on Playwright's clock** (`cdp(clock=True)`, `_run_out`; KAN-780):
  time flows as unfaked while the path presses, then the clock moves through
  the wait in 250 ms steps, each with 50 ms of real time for the requests a
  timer made, and 0.5 s more at the end. A 1.5 s wait takes 0.8 s and an
  11.5 s one 2.8 s, and a busy runner can't push a timed send past its wait.
  Unguarded, each of the 87
  pages sent on it as on real time, or more (timers that never ran on real
  time, since the page had left, now run before it leaves). A mutation run
  (2026-11-15: the 25 guard faults on the 81 CDP PR cases, on each clock)
  found each fault caught by the same cases on both clocks, but two that timed
  out on a click on real time and failed on the sent application on the
  clock. Playwright's clock replaces
  `performance`, and the guard's `now()` throws on it, so a CDP guard reads
  no clock: `test_a_cdp_guard_reads_no_clock_a_page_can_fake` fails once it
  does. A plain Worker has no such clock and waits in real time, as do the
  held-page tests, whose hold is Python's, and **a page whose send waits on
  what the clock never moves** (a worker's timers, the scheduler's delay, an
  animation, a refresh, a socket: `REAL_TIME`, found by its words, today the
  6 worker pages): on the clock a worker's 4 s timer got 1.6 s of real time
  and its post never came (the adversarial review of #583). A wait whose
  clock fails to move in any step gets the whole wait in real time, so a page
  can't skip its own timers by breaking the clock. A page's control waits on the same
  clock as its cases, so a page that sends later than its wait fails its
  control, never passes unseen. The control runs no Apply code: PRs run three
  (`CONTROLS_ON_PRS`, a check that the runner leaves the real time the wait
  needs), every control when the PR changes what the control reads (`mac-tests.yml`'s
  `hostile_pages` filter: this file, the fake site, `uv.lock`, the setup), and
  the nightly workflow the rest. A new page whose send needs more real time
  than these joins `CONTROLS_ON_PRS`. The session pages that send after 3 s
  (`HELD_ONLY`) are in no matrix: there the guard is on throughout, so they
  were the plain dialog's pair again; their scenario is the held-page
  tests'. One timed copy per dialog kind, at 10 s: a hold that ended after
  T seconds lets through any page that sends later than T, so the 3.5 s and
  60 s copies added nothing but a minute each. Which test runs only nightly:
  "Every test earns its place", above. A guard PR gets an adversarial review first (root `CLAUDE.md`).
  A page loads with no guard and is then guarded and reloaded, unless it
  sends by itself from the moment it loads (a timer, before any press):
  such a page joins `SENDS_AS_IT_LOADS` and is guarded before its first
  load, as a rehearsal opens every page. Loaded first, its timer posted
  before the guard was on on CI's slow runner, and its post moved the
  page during the guard's reload (`net::ERR_ABORTED`, 2026-11-14).
- **The guards read the page only through built-ins taken before any page
  code** (KAN-710, KAN-783): the guard script's own (`fn`, `get`, `test`,
  `up`, `formOf`, ...), and `apply.natives` for the reads that also run on
  their own (`PROFILE_DIALOG`, `send_click.ELEMENT`; the drive guard takes
  the natives for Ask's read as it starts). A page's getter that throws or
  lies, a Proxy prototype, or a replaced built-in sent an application when
  a guard read `el.innerText` directly. A new read uses one of these, never
  a property of the page's object, and a new listener that judges a press
  goes through `judged` (a throw blocks). A request's URL, method and body
  are read once, and what was judged is what is sent: an XHR keeps what its
  `open()` took, and one opened by no `open()` of the guard's is not sent.
  The drive guard's init script goes on every page before its code (at
  `on_open`, or before `guard()`'s reload), in a rehearsal too, and a
  `DriveGuard` arms it in every page of the context: a copy put in after a
  page's code let the page hear its control's name, and a pop-up opened
  before the arm stayed lifted (PR 477's third review, `docs/claude-fill.md`).
- **A GET form's submit reaches none of the page's handlers while a guard
  is on** (KAN-868). A form with no method whose own submit handler posts
  the application (a React form's onSubmit, by fetch to any URL) sent it past
  both guards when a press of anything else of the form's submitted it: a
  Next, a dropdown made of a submit button, one the page turned into a submit
  button as it was pressed (the adversarial review of KAN-861). A test of the
  form's buttons was got round each way the review of KAN-868 tried: a
  Submit the press renamed, blanked or took away, one renamed on pointerdown,
  one outside the form with no `form=`, a `<div>` of no role, words only in
  CSS. So every submit of a form that doesn't POST is stopped: a GET form's,
  and a dialog's, whose submit runs the page's handlers all the same. Only a
  sign-in step goes on, and only under plain code's own sign-in press
  (`apply.account_pages`, `let_account_click(sign_in=True)`, never a Next's
  account click): its only boxes are an email or user name and passwords
  (iCIMS's email step), and the page shows no other answer box anywhere, an
  editable box, a radio, a tick or one in an open shadow root too (rounds 2
  and 3 of the review put the answers outside the form). An empty bot trap
  no one sees (Workday's beside the form, KAN-886; Oracle's honeypot in it)
  and a shut pop-up's empty text box (Oracle's AI Assist summary) are no
  answer box, nor is a tick or an empty box in OneTrust's shut cookie
  preference center (Emerson's, `cookieBox`). The residual: an
  app whose answers a script holds, behind one email box, looks like a
  sign-in step under that press. A wizard whose Next submits a GET form is a
  step no code or model presses: a Handoff, the student's on the held page,
  whose own press goes through as before. A form in a shadow root the page
  wrote is heard as a script submits it, clicks in it or dispatches an event
  in its root, and a closed one as its element's internals hand it over
  (`hearRootOf`), as one a press passes through always was; an open one as
  a script first reaches it (`shadowRoot`, `getRootNode()`, an event's
  `composedPath()`), so the guard's listener there is the first. That
  order can still be beaten from inside a root (a custom element in it
  that listens on its root as it connects: round 4 of the review), so the
  press itself is stopped too: a click on a submit button of a form that
  doesn't POST is cancelled at the window, before any of the page's
  listeners, and a script's `requestSubmit()` of one is refused. The sign-in
  step's page check also reads same-origin frames and every root the guard
  has heard, closed ones too. Whenever page code adds a `submit` listener,
  the guard first hears that node's root (the `addEventListener` wrapper),
  so code inside a root that walks up to it can't get there first, and an
  Enter that submits with no click is stopped there (round 5). Plain
  code's sign-in with a password goes on for a form that doesn't POST only
  under Apply's own sign-in press and as a sign-in step: an application
  that makes an account as it applies is a GET form with a password box. The guard
  scripts are one function each, built from shared parts: a name two parts
  declare stops the whole script with no error Apply sees, and every page
  is unguarded. That happened twice while KAN-868 was built;
  `tests/test_guard_scripts_compile.py` (CI) compiles each script.
- **A request body is read as its server reads it, never by a regex on
  its text** (KAN-791). One regex on Ashby's `operationName` let through
  escaped JSON, a submit named only in `query`, a batch, and form or
  multipart bodies. The guard parses each body to Ashby (JSON with no
  duplicate key, form fields, multipart `operations`), parses each
  query as GraphQL, and blocks a mutation whose root field names a
  submit. A body to Ashby's GraphQL that it can't read is blocked: when
  the guard can't tell, it fails closed.
- **A guarded page makes no worker** (KAN-791). A worker runs none of
  the guard script, so a Web Worker, a shared or service worker, or a
  blob: or data: worker script posted the application past both guards.
  While a guard is on, the script refuses `Worker`, `SharedWorker`, a
  service worker's `register` and a worklet's `addModule`, and ends a
  dedicated worker made while the page was lifted when the guard comes
  back on. On a CDP Worker, `_end_workers` closes the shared workers and
  unregisters the service workers as the guard goes on (Playwright
  routes no shared worker's request). On a plain Worker, the rules on
  -1 block the final URLs and Ashby's GraphQL from them. A new way to
  run code outside the page's realm needs the same three layers.
  **A refused worker the page made is no Handoff** (KAN-839,
  `submit_guard.drive_blocks`): the page's code made it, not a model's
  click, and the refusal sent nothing, so Claude fill, Rescue and Ask
  Claude go on past it while the worker stays refused. As a Handoff it
  stopped every SmartRecruiters form, whose page makes one as it opens.
  Every other block while a model drives is still a Handoff.
- **A captcha's frame is known by its host, or by its path only on
  reCAPTCHA's own host** (`captcha.PATH_HOSTS`, KAN-791). The guard
  leaves a captcha's frame alone, and it took any frame at `/recaptcha/`
  for one. A page served that path from its own site or another one, and
  the frame posted the application, or the page did through its `fetch`
  and `Worker`.
- **A pop-up is guarded as its opener is, and fails closed** (KAN-796). In a live
  run a pop-up's drive guard stayed lifted, and Claude's press on its Submit sent:
  Chrome runs no event listener in a pop-up's first document (window.open's
  about:blank) while the init scripts run, so the control each init script
  sends is lost there; a same-origin page then takes that window with no init
  script run again; and the control reached only DriveGuard's own page. So a
  copy that hears no event of its own starts armed, the guard reads the
  window's current document (`doc()`, never one taken at start), its listeners
  go back on after `document.open`/`write`, and DriveGuard arms every pop-up of
  its page (`_pop_ups`, by opener; a plain Worker's `tabs.get` gives `opener`)
  or raises a Handoff. `lift()` for Claude fill's submit click leaves the
  pop-ups armed; `lift(pop_ups=True)` hands them back too. Never arm a pop-up
  by an event sent from an init script, nor by a Python `page`/`popup`
  handler: none runs while the Worker's thread waits on `claude -p`.
- **A file goes only to the form's own site** (KAN-795, `apply.upload_origin`,
  `docs/claude-fill.md`): the top frame, a frame of its origin, or a job
  system's embedded form, with every frame between it and the top of the
  top's own origin. A hostile page's frame from another site could take the
  resume when nothing checked where a file went, and PR 556's review found
  five more ways past the first fix (a form inside another site's frame, a
  dispatched click, a closed shadow root, a scriptless frame, a pop-up), and
  its re-review four more. So while a guard is on, a frame that may not take a
  file is closed to every press, Claude's too: a narrower block was got round
  each time. Every new way to set a
  file goes through `upload_origin.give` (CDP) or the worker extension's
  checked sets (plain), and each new trick joins `tests/test_upload_origin.py`
  on CDP and on a plain Worker. The rule's JS copies (page/dom.js,
  ops/tile.js) stay word for word the same as `RULE_JS`; a test checks that.
  The guard's picker block is guard code: its PR gets an adversarial review.
  The rule covers an answer's text too where Apply fills one field in a held
  page's frames (`rehearsal._engine_fill`, `regenerate.done`): only a frame
  that `upload_origin.frame_may_upload` allows. Another site's frame with its
  own `FillEngine` took a resume's bytes (KAN-855's review). The top frame
  passes the rule whatever site it is on, so those fills also check that the
  tab is still on the form's own origin, as Apply handed it over.
- **No test reaches past loopback** (`tests/network_block.py`, KAN-662). A
  socket or name lookup to another host raises `NetworkBlocked`, Chrome
  started by a test resolves other hosts to nothing, and Playwright's own
  requests are refused. The test then fails, even if it swallowed the error.
  A test that goes live on purpose names its hosts:
  `@pytest.mark.live_network("example.com")`. A program that a test starts
  other than Chrome (`curl`, `gh`) is not covered, so fake those.
- **No test reaches the system's keychain** (KAN-838). `conftest.py` puts
  keyring's null backend in place, so a `Secrets` or `SystemKeychain` that
  a test gave no backend reads nothing, and its save fails. It sets
  `PYTHON_KEYRING_BACKEND` to the null backend too, for the processes a
  test starts: without it, `apply doctor` in a test moved a developer's
  real WorkIt sign-in into a temp folder that pytest deleted (KAN-1005). Pass
  `InMemoryKeychain`, or a `SecretsFile` in `tmp_path` with a fake backend.
  Only `test_keychain_contract.py` with
  `APPLY_TEST_KEYCHAIN=1` touches the real one (`docs/sign-in.md`).
- **No test reads a real model key.** A test that builds the hosted models
  (`ask_model.live_claude`) gives them stand-in keys in their environment
  variables (`GROQ_API_KEY`, `GEMINI_API_KEY`), which come before the
  Keychain and the checkout's `.env`. The `.env` holds the team's real key,
  so `test_student_build.py` passed on a Mac and failed on CI, which has no
  key (2026-11-15).
- **Every Chrome a test starts closes when its test process ends, finished
  or killed** (`tests/chrome_reaper.py`, wired in `conftest.py`). A plain
  Worker's Chrome runs on its own (`launcher.start_in_background`), and pytest
  runs that a timeout, a stopped task or a second Ctrl-C ended left their Chrome
  for Testing windows open: five of them (2026-11-15). conftest lists each
  Chrome's profile before it starts: every `start_in_background`, and every
  Chrome command started through `subprocess` with a `--user-data-dir`. A
  reaper outside the test process's tree (a stopped task kills the whole tree)
  hears that process end through a pipe, however it ends, and stops each
  listed browser still running, a fixture's leftover too. A new way a test
  starts a browser outside those two calls `chrome_reaper.watch` itself. Test
  runs leave their `/tmp/apw-*` folders, finished or not; the reaper stops
  processes only.
- **A test's data folder waits for the helpers earlier tests left running**
  (`conftest.data_folder`, 2026-12-24). A dropped `stuck.beside` helper is a
  daemon thread that nothing joins, and it can read the Story bank after its
  test ends. On Windows, which deletes no open file, the next test's setup
  then failed (`test_fill_while_writing.py`, every run on a Windows PC). The
  fixture joins each `beside` thread for up to `HELPER_WAIT` before it
  deletes the folder.
- **Open a profile in a test with the `browser_on` fixture** (`conftest.py`,
  KAN-929): `browsers.chrome_pid` counts a `SingletonLock`'s PID only when
  that process is a browser on that profile, so a lock with the test's own
  PID counts as closed.
- **Prove a fix on the real form.** Rehearse the job posting that showed the
  bug (`uv run apply rehearse <url>`) and read its record. A rehearsal never
  submits. A unit test that passes is not the check that matters; the live
  form is.
- **Never press Submit** on a form, and never turn on `live_runs` for a
  test. A rehearsal leaves the browser open on the last page; leave it
  there.
- **Never press a button after an Emailed code.** On a page held for Lisul,
  `email_code.py` types the code that a job system emails after his own
  Submit, and nothing more (`test_email_code.py` checks that it has no click
  or key press). Test it on the fakes only: never press Submit on a real
  posting to make a code come. Two held pages whose lookups overlap on the
  same senders type neither code (`_join`, `CROSSED`): Greenhouse mails
  every company's code from one sender, and the newest mail after each press
  could be the other page's.
- Kill only the processes you started, by PID. Other people's rehearsals
  can run on the same Mac.

## Repairs

A Repair is Claude's fix to Apply's own code for a fill bug (`GLOSSARY.md`,
`docs/adr/0002`). Repairs are off: `policies.default.yaml` sets
`repair.max_per_day: 0`. When you turn them on in your data folder, a Repair
merges into the branch Apply runs from (or `repair.branch`) and pushes to
this checkout's `origin`, the WorkIt repo. It also moves the engine pointer
`autofiller_extension/fill-engine` on that branch, which is the extension's
pointer too. A Repair never runs on `main` (`repair_waiting` refuses it):
its pushes would move fill-engine's `main` and WorkIt's `main` to code
Claude wrote, and only WorkIt's `main` is protected.

## The app's license and notices

WorkIt Auto Apply ships with two legal files (W10 of
`../docs/desktop_application_auto_apply.md`, KAN-848). Both stay in this
folder, so they move with Apply to `workitjobs/apply-agent` (W0) and the
app's build (W8) finds them.

- **`legal/EULA.txt`** is the app's license. It is adapted from
  Basecamp's open-source policies under CC BY 4.0: keep its Credits
  section, which is the attribution that license needs. WorkIt's
  `/terms` sums it up (`../frontend/src/app/(landing)/terms/page.tsx`):
  change the two together, and only with the team's yes.
- **Every package the student page ships has its license text in the
  app** (2026-12-01, KAN-944): the window's build fails on a JavaScript
  package that `window/licenses.json` doesn't name with a file in
  `legal/licenses/`, and `tests/test_third_party_notices.py` on a file
  there with no `Hand` entry. The UI shared with the website
  (`frontend/src/shared-ui`) brings its packages into the page.
- **`THIRD-PARTY-NOTICES.txt` is made, never kept**: `uv run python
  scripts/third_party_notices.py` writes it to `dist/` from `uv.lock`.
  `uvx` runs pip-licenses at the version `PIP_LICENSES` pins: unpinned,
  it fetched 6.0.2, which crashed (`KeyError: 'license_text'`) and failed
  every app build, the GitHub Mac's too (2026-12-21). Move the pin only
  after a build passes on the new version.
  Never add a Python package to it by hand: a dependency in
  `pyproject.toml` joins it on the next run, and a dev dependency never
  does. Code that ships without a Python package (a macOS framework, a
  font, Nuitka's runtime) joins `BY_HAND` in the script, with its license
  text in `legal/licenses/`, and so does the text of a package that
  ships no license file (`FILLS`: velopack, proxy_tools, and three of pyobjc's packages on the Mac). A part only one
  OS's app holds names it (`Hand.system`: Sparkle is the Mac's). The
  build runs the script with `--strict` (`--release`), which fails on
  any part with no text, the Python's own too. The
  build runs it on its own Python with `UV_PYTHON` set to it, so the
  notices name the Python the app ships: on uv's first-found 3.12 they
  named Anaconda's 3.12.2 for an app that ships 3.12.14 (2026-11-24).
- **A text in `legal/licenses/` is the shipped version's own, unchanged**
  but for LF line endings (KAN-833, 2026-11-21): the student page's
  packages at `window/package-lock.json`'s versions (each package checked
  against its `integrity`), Nuitka's from the wheel the `build` group
  pins, the GUST Font License from the URL `src/apply/fonts/README.md`
  names, and Sparkle's from release 2.10.1. A version change copies the
  text again in the same PR; Sparkle's when W8 step 3 bundles a release
  other than 2.10.1.
- **A change to what the app sends off the Mac** (a model call's data, a
  new WorkIt route, a new outside service) updates the WorkIt Auto Apply
  section of `/privacy`, and the app's Privacy Notice (`PRIVACY_NOTICE` in
  `src/apply/app_window.py`), in the same PR (`../frontend/CLAUDE.md`, the legal
  pages).

## Building the app

`python3 scripts/build_mac.py`, on an Apple Silicon Mac, builds WorkIt Auto
Apply into `build/out/WorkIt.app` (KAN-833, W8 of
`../docs/desktop_application_auto_apply.md`). Its docstring lists the steps.
**One build script for each OS, one file of shared stages** (KAN-859,
2026-12-16): `scripts/build_common.py` holds what every OS's build does
alike (the venv, `STUDENT = True`, the comment strip, the inputs, the
release's copy of the commit, `LEAVE_OUT`, and `check_app`, the checks
that refuse an app), and each OS's script (`build_mac.py`, and
`build_windows.py` with P10 of `../docs/windows_desktop.md`) imports it
and keeps its own compile, signing and package. A change to a shared
stage changes every OS's app, so it is tested on each. `python
scripts/build_windows.py` makes a Windows test build (`--release`: a
release, as the Mac's) in `build\out\WorkIt\` (`WorkIt.exe`), unsigned, and
packs it with Velopack's
`vpk` into `build\out\releases\` (the Setup, the `.nupkg` updates
download, and the feed; `docs/app-build.md`, "The Windows installer").
**Never rename `PACK_ID` to the app's name:** Velopack installs into
`%LocalAppData%\<PACK_ID>` and its uninstall deletes that folder whole,
and `%LocalAppData%\WorkIt Auto Apply` is the data folder. Its
icon is the committed `assets/app-icon.ico`, never made at build time
(`docs/app-build.md`, "The Windows icon"): Pillow in the build's venv
went into the app through pypdf's optional import, with no notice.
Nuitka compiles with Dependency Walker from a zip the build pins by its
sha256 (`DEPENDS_SHA256`), and may download nothing else: it fetched
one with no check before. The build tries WorkIt's copy on R2
(`https://downloads.workitjobs.ai/tools/depends22_x64.zip`) before the
old site, so an outage there doesn't stop a release (and the Mac's with
it); put that copy there once (`docs/app-build.md`).
On a 16 GB laptop, pass `--jobs 6`: Nuitka runs one C compile per CPU by
default, and 24 at once used up the memory, so the compile was stopped.
**A built app is not the Mac app** (found 2026-12-17): code that takes a
Mac-only path in the built app (PyObjC, Sparkle, Apple events) checks
`build.MAC_APP`, and a Windows-only one `build.WINDOWS_APP`, read when
the code runs, never `"__compiled__"` alone. With `__compiled__` alone,
`sign_in_link` and `updates` loaded PyObjC in the Windows app, which
stopped at its start; no run from source shows it, since there the flag
is False. The two flags live in `apply.build` only (2026-12-23): copies
in two modules let a test set one while the other stayed as it was.
**Every tool the build runs has a pinned version** (found 2026-12-16):
`third_party_notices.py` ran `uvx pip-licenses` unpinned, and 6.0.2
failed the first Windows build with `KeyError: 'license_text'` (the Mac's
release still built); it is `PIP_LICENSES` now. The notices' tests use sample rows, so CI never runs
the tool. Any teammate's Mac builds the same app: it needs only Xcode's Command Line
Tools, uv and the network, and any `python3` runs the script, macOS's own
3.9 too (standard library only; checked 2026-11-21 in an empty environment
with only the system folders and uv on the `PATH`). So the build scripts use
nothing newer than 3.9.6 has: `tarfile`'s `filter="data"` (3.9.17 and up)
stopped a 3.9.6 release build until `committed` passed it only where it
exists (found in review, 2026-12-23).
A developer's Mac makes test builds, signed ad hoc, so each opens on the
Mac that built it and nowhere else. Releases come only from
`../.github/workflows/publish-app.yml` on a GitHub Mac (steps 2 and 4,
D32), signed with WorkIt's Developer ID and notarized: no developer holds
the certificate. Sparkle (step 3) is in every build. `--release` makes the
notices strict (above).

- **What ships is decided in three places only**: `INPUTS` and `LEAVE_OUT`
  in `scripts/build_mac.py`, and `build.DEVELOPER`; beyond those, the
  modules the Student path imports and every non-Python file in
  `src/apply`. Remove a file from `INPUTS` only after the code stops
  reading it, then launch the built app: the build doesn't check what the
  code reads, and a missing input crashes the app when it runs. How to
  change each list and how to test the built app: `docs/app-build.md`.
- **A release builds from the commit, never the working tree** (KAN-833,
  2026-11-21). `--release` exports the current commit's files of this
  folder with `git archive` into `build/source` and builds from there, so
  an untracked or uncommitted file can't get in, and says when the working
  tree has changes it leaves out. Only the inputs come from the commit: the
  build script itself runs from the working tree, so a release refuses to
  start while `scripts/build_mac.py` or `scripts/build_common.py` has uncommitted changes, which would
  decide what the app holds while `WorkItCommit` names another commit. Before, Apply installed from its folder
  with every untracked file in it (hatchling takes any file git doesn't
  ignore), Nuitka shipped every data file of the package, and the inputs
  were copied as whole folders: a test file in `src/apply` went into the
  wheel. Every build writes its commit into `Info.plist` (`WorkItCommit`,
  with `+changes` on a test build of a changed working tree), so a report
  names the code it came from. `git archive` runs from the repo's top
  folder: run in a subfolder, it keeps only paths under that folder,
  inside the exported subtree too, and exported nothing.

- **The build has its own venv, `build/venv`**, from `uv.lock` with uv's
  own Python 3.12 and the `build` group (Nuitka), never the checkout's
  `.venv`: its Python can be Anaconda's or Homebrew's, which differ per
  Mac. It installs Apply as a copy and sets `STUDENT = True` there, so the
  checkout's `build.py` stays False. uv puts that Python in
  `/Users/Shared/workit-auto-apply-build/python` (`PYTHON_HOME`), never in
  its default `~/.local/share/uv`: the app carries the Python's install
  path (its `sysconfig` settings and `libpython`'s own name), and from the
  default place every copy held the builder's user name (2026-11-21). The
  build refuses an app whose own files (the program, `libpython`, the
  capture helper) hold the builder's home folder path. Only those: third-party
  files carry their own builders' paths (`/Users/admin` in Node,
  `/Users/runner` in cffi), and a check of every file refused a teammate
  whose home folder matched one.
- **It compiles with Apple's tools and nothing from the shell** (found
  2026-11-21). Homebrew's LLVM exports `CPPFLAGS` and `LDFLAGS`, and Nuitka
  passed them on: the first build linked Homebrew's `libunwind`, which a
  student's Mac lacks. With Anaconda first on the `PATH`, Nuitka ran
  Anaconda's `install_name_tool`, which failed. So the script drops every
  compiler variable (`COMPILER_ENV`), runs Nuitka on `/usr/bin` only, and
  sets `SDKROOT`: the clang `xcrun` names finds no `stdlib.h` without it.
  It drops every `PYTHON*` variable too: `PYTHONPATH` comes before the
  venv, so a teammate's could make Nuitka compile the checkout's Apply or
  another copy of a library. `--release` also compiles with no ccache
  (`--disable-cache=ccache`): on a Mac with Rosetta, Nuitka downloads it
  from nuitka.net with no hash check and runs it on every C file.
- **No docstrings in the app.** Each one is a plain sentence about how Apply
  works, and Nuitka keeps it as text in the program. The build passes
  `no_docstrings` and checks that a known docstring is gone, so code on the
  Student path must work with `__doc__` as None. Asserts stay: `launcher.py`'s
  `NEVER` check is one.
- **No JavaScript comments in the app's page code, and all of them in the
  checkout.** Comments in Python vanish when it compiles, but JavaScript in
  a Python string kept them (the tiles window's page code, for one), so the
  build strips its own copy (`scripts/strip_js_comments.py`). It changes a
  piece only when Node parses it the same way before and after, keeps a
  comment that names a license, and never touches `STORE_CODE`, the modules
  whose page code goes into the Worker extension's store copy: the
  extension checks those files by sha256, and the guards are public there.
  The build then checks that the store copy's files are the same, and fails
  if not: `upload_origin` was missing from `STORE_CODE` and failed it
  (`RULE_JS` goes into the guards). A module that a new fixed function or
  guard takes code from joins `STORE_CODE`.
- **The app has no checkout and no Python.** `home.CODE` is the program's
  own folder when the module is compiled (`__compiled__`), and the build
  puts the inputs the Student path reads there (`INPUTS`: the EULA, the
  default policies, the Worker extension; and the notices). A new file the
  Student path reads beside the code joins `INPUTS`. The Worker extension's
  folder, which the seed setup copies for Load unpacked, is there only for
  now: it shrinks to what the store copy needs once W6 ships it. The Test
  Person sample (`sample/`) is not in the app (2026-11-24): a student's app
  has no Test Person, and its profile comes from WorkIt at each Start (W11,
  `docs/workit.md`), so a first launch with an empty data folder opens
  (`tests/test_profile_from_workit.py`). A plain
  Worker's wrapper starts the app's own program as the relay
  (`launcher.host_command`, `scripts/app_entry.py`), never `python3 -I
  host.py`. It names that program with `psutil.Process().exe()`, never
  `sys.executable`: in a Nuitka program, `sys.executable` is a `python`
  beside the program that doesn't exist, and the first wrapper named it
  (found in review, 2026-11-21). A new place that starts the app's own
  program needs the same.
- **The build refuses an app** that compiled a module in `build.DEVELOPER`,
  holds a `.py` or `.pyc` file, or still holds docstrings or page code
  comments. The checks look for text read from the build's copy before the
  compile (`PROBES`), never text typed into the script, which a reworded
  docstring would turn into a check that always passes. Nuitka's report
  (`build/out/report.xml`) lists every module it compiled and why.
- **The build ends with the DMG**, `build/out/WorkIt.dmg`: the
  app and a link to Applications, with WorkIt's arrow between them, as
  other Mac apps' downloads look (KAN-950). `dmgbuild` (the `build` group,
  so it never ships or joins the notices) copies the app with `ditto`,
  which keeps its signatures, and writes Finder's layout file itself: no
  Finder runs, which a GitHub Mac can't script. The arrow picture,
  `assets/dmg-background.png` with its `@2x`, is drawn for `DMG_LAYOUT`'s
  places by `scripts/dmg_background.py`: run it after a change to the
  layout, and commit both pictures. The disk takes the app's icon through
  Apple's `SetFile`, one of Xcode's tools; no GitHub Mac's list names it,
  so a Mac without it builds the DMG with the plain disk icon and says so.
  Never set dmgbuild's `hide_extensions`: it writes Finder's data onto the
  app's folder, and codesign then refuses the app
  ("Disallowed xattr com.apple.FinderInfo", found 2026-11-27); Finder
  hides `.app` by itself unless the Mac shows every extension. The
  license and the notices are not beside the app (they were until
  2026-11-27): the app holds both, and Terms and Privacy, which sign-in
  and Settings open, shows them (W10, 2026-11-29). The build mounts the DMG read-only and
  refuses one whose app fails `codesign --verify` or has no Applications
  link. A failed or refused build leaves no DMG: the build deletes the
  last one when it starts.
- **The app ejects the DMG it was installed from** (`updates.eject_installer`,
  KAN-950) when it runs from anywhere else, at each launch, so the disk
  leaves Finder's sidebar once the student opens the app from
  Applications. It finds its disk by the bundle ID and build number of
  the app on it, and never ejects a disk it runs from, directly or
  through macOS's moved-aside copy of a downloaded app (App
  Translocation). Only the disk
  of this very build goes: a newer download the student hasn't dragged in
  yet stays, since they may open the old app first.
  `tests/test_updates.py` (in CI) holds each of those faults. The `.dmg`
  file stays in Downloads: deleting it there needs the student's leave
  for that folder, one more prompt (the user's call, 2026-11-27).
- **The app's icon is `assets/app-icon.png`**: WorkIt's logo at 1024 px on
  Apple's macOS icon grid, an 824 px shape with a transparent margin, so it
  shows at the size of other apps' icons (the logo filled the whole canvas
  and stood about a quarter bigger). The build makes the `.icns` from it
  with `sips` and `iconutil` (`make_icon`). `src/apply/Apply.icns` is the
  developer's Dock icon (`dock_app`) and stays out of the app (`LEAVE_OUT`).
- **The website's Download page shows the app's real window**
  (KAN-1126, 2026-12-21): `scripts/download_page_pictures.py` runs the
  built student page in the system's Chrome behind a fake bridge with
  sample jobs, and writes a screenshot of Auto Apply's Queue and the
  app's icon to `../frontend/public/download/`. After a change to the
  window's look that the picture shows, build `window/` and run it again,
  and commit both pictures: the user found drawings of the window
  AI-made, so the page shows only the app itself.
- **Updates are Sparkle 2.10.1** (W8 step 3, KAN-941). The build
  downloads the pinned release once into `build/sparkle-2.10.1/`, checked
  against `SPARKLE_SHA256` (its `bin/` holds `generate_keys` and
  `sign_update`), and puts `Sparkle.framework` in `Contents/Frameworks`
  without the XPC services (for sandboxed apps only), headers and module
  maps. It writes the settings: `SUFeedURL` (`FEED`,
  `https://downloads.workitjobs.ai/appcast.xml`), `SUPublicEDKey`
  (`SPARKLE_PUBLIC_KEY`, made on 2026-11-26), checks and installs with no
  question asked, and the EdDSA check before unpacking. **Never change
  `FEED` or `SPARKLE_PUBLIC_KEY`:** every app keeps both for good, so after
  a change no installed app updates again. `apply.updates` starts Sparkle's
  updater once the run loop runs, in a built app with the framework and
  the key; a run from source starts none. The Windows app's updater is
  Velopack's (`updates.check_windows`, P10 of `../docs/windows_desktop.md`), which downloads only what the
  signed feed names (`WINDOWS_FEED_KEY`; **never change it** once a Windows release holds it, for the same
  reason as `SPARKLE_PUBLIC_KEY`). A new Sparkle version changes
  `SPARKLE_SHA256` and `legal/licenses/Sparkle-LICENSE.txt` in the same PR.
  Tested end to end on 2026-11-24 (`docs/app-build.md`, "Test an update"):
  an older build installed a newer one on quit, and refused one that
  another key signed.
- **`scripts/notarize_app.py` has Apple notarize a release** (W8 step 2,
  KAN-950), run by `publish-app.yml` after the build signs the app and
  the DMG with the Developer ID. It submits the DMG with an App Store
  Connect API key, waits, prints Apple's reason for each refused file,
  and staples the ticket to the DMG. That ticket covers the app in it:
  Apple notarizes a DMG only when every program in it passes. A key
  Apple declines stops it at once with the fix (`DECLINED`, in Apple's
  words, checked on 2026-11-27 with a random key); a dropped connection
  and a ticket not there yet are tried again, as is a timestamp Apple's
  server misses in the build (`codesign`). It runs before
  `publish_app.py`, since stapling changes the DMG and Sparkle's
  signature covers every byte. Both check the ticket with `stapler
  validate`, never `spctl`: on a Mac with Gatekeeper off, as a CI runner
  can be, `spctl` answers "override=security disabled" and judges nothing.
- **`scripts/publish_app.py` signs a release for Sparkle** (W8 step 4,
  KAN-941), run by `publish-app.yml` with the update key in
  `SPARKLE_PRIVATE_KEY` (`../.github/CLAUDE.md`, Publish WorkIt Auto
  Apply). It writes the DMG under its build's own name and the feed (one
  item, the newest build), and it refuses four things that would fail on
  every Mac: a test build (`WorkItRelease` false: it can hold untracked
  files and incomplete notices), a DMG with no notarization ticket (macOS
  blocks it), a key whose signature the app's `SUPublicEDKey` rejects
  (checked with `cryptography`, as an app checks it), and a feed that
  ElementTree can't read or that offers another file. **It keeps
  `sign_update`'s output out of the log:** on a failure it prints its own
  message, because `sign_update`'s error repeats
  the key it was given. The key reaches `sign_update` on stdin only, and
  the script removes it from its own environment first.
- **`CFBundleVersion` is the build's UTC time** (`YYYYMMDDHHMM`, `--build`, or
  the clock: `build_common.build_number`), so it only
  grows: Sparkle offers an update only when the feed's number is higher
  than the app's, and `pyproject.toml`'s version, the one the student sees
  (`CFBundleShortVersionString`), stays the same over many builds. Not a
  commit count: that drops when W0 moves Apply to its own repo, and it
  differs between branches.
- **Nuitka puts the data files in `Contents/MacOS`**, beside the program, and
  names the bundle after the entry file; the script renames it, adds
  `LSMinimumSystemVersion`, `CFBundleURLTypes` (the app claims
  `workit-auto-apply://`, WorkIt's sign-in link, `sign_in_link.SCHEME`) and
  `NSAppleEventsUsageDescription` (FocusKeeper's `osascript` sends System
  Events an Apple event as the app, and with no reason macOS refuses it
  and never asks), and signs it again (below), since the edits break
  Nuitka's signature. The app is about 227 MB, Playwright's driver 128 MB
  of it.
- **Every program in the app runs with the hardened runtime** (W8 step 2,
  KAN-950, `sign_app`), in every build, so a test build fails where a
  release would. Notarization needs it on every program. There is no
  flag: the build signs with the Developer ID in the Mac's keychains
  (`signer`), which only `publish-app.yml`'s run holds, and ad hoc on any
  other Mac. It signs each program and library on its own, Sparkle's
  parts in Sparkle's order, and the app last; never with `--deep`, which
  gives every program the app's entitlements. Each program gets only its own exceptions
  (`ENTITLEMENTS`): Node `allow-jit` (it crashed at start without it), and
  the app Apple events (FocusKeeper). Node's own release asks for five
  more, `get-task-allow` among them, which notarization refuses. A program
  that needs another exception joins `ENTITLEMENTS` with the failure it
  fixed. **A test build turns library validation off on the app alone:**
  the hardened runtime loads a library only when one team signed it and
  the program, every ad-hoc file is a team of its own, and the program
  stopped at `libpython`. A Developer ID signs every file with one team,
  so a release keeps the check. Tested on 2026-11-27 with an
  ad-hoc build: the window (PyObjC, WebKit), Sparkle, the relay, the
  capture helper and Node with Playwright's driver all ran.
- **The app ships the window capture helper**, `window-capture` beside the
  program (`window_capture.BUNDLED`), which the build compiles with `swiftc`
  for macOS 13 and checks with `--check`. A Developer checkout builds it on
  first use, but a student's Mac has no `swiftc`: without the shipped one,
  every live tile took the slow captureVisibleTab path. The `.swift`
  source stays out of the app, as do `plain/mcp_tools.json`, the tools
  Claude drives a page with, and Playwright's web UIs (`lib/vite`: its
  trace viewer, HTML report, recorder and dashboard, which Apply never
  opens; its driver starts Chrome without them). They are `LEAVE_OUT`,
  and the build refuses an app that holds any of them. The helper is the app's child process, so
  it has the app's own Screen Recording permission. macOS keys that
  permission to the app's signature: with the ad-hoc signature, each new
  build asks again; a Developer ID signature (step 2) keeps it across
  updates.

## The privacy gate

`scripts/privacy_gate.py` scans the files for personal data (phone numbers,
email addresses, street addresses, student IDs, links to private repos) and
for secrets (API keys, GitHub and Slack tokens, private keys, cookies).
The identifiers it looks for come from a local file outside the repo
(`private-identifiers.txt`), never from the repo.

Run it before you push any file that you copied from a personal checkout.
If it finds something, remove it; do not push and fix later. A pushed file
stays in the public history.
