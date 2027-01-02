# Plain Workers in Apply

Reference for Apply, reached from `apply-agent/CLAUDE.md`. Paths are relative to `apply-agent/`. A change in this area updates this file in the same PR.

## Plain Workers: the submit and drive guards (KAN-610)

On a plain Worker's page (a PortPage, `apply-agent/docs/plain-workers/PROTOCOL.md`),
`submit_guard.guard`, `lift`, `rearm`, `renote` and `DriveGuard` hand over to
`apply.plain.guards`. The CDP path is unchanged: its scripts are byte for byte the same.

- **The same scripts, as files.** `apply plain prepare` writes `submit_guard`'s scripts into
  `worker-extension/vendor/guards/` (the rehearsal guard and the four drive guards). Each
  holds this run's tokens (KAN-710), so each Apply process writes a vendor set of its own. The extension registers one as a MAIN-world content script at `document_start` in
  every frame, so it runs before the page's code with no eval. It refuses
  a file whose sha256 is not Apply's: re-run `prepare` after changing `submit_guard.py`.
- **Below them, declarativeNetRequest.** `guard` puts one session rule per final application
  URL (the guard script's FINAL_URLS, which cover ROUTED) on the tab, the tabs it opens and
  service workers. It blocks a non-GET before it leaves Chrome: page code from another realm,
  a worker, a beacon, or a form's native POST. A second rule set (`WORKER_RULES`, KAN-791) blocks
  a non-GET to Ashby's GraphQL from no tab alone (a service or shared worker): no rule reads a
  body, and the guard script, which reads the page's, refuses the page any new worker. `lift`
  takes both off and `rearm` puts them back.
- **One rule set per Worker** (KAN-793). Chrome caps a profile's regex rules at about 1000. Each
  guarded tab had 7 rules of its own, and a closed tab's rules stayed until `guard.reset`, which
  comes only when no other form is open in the Worker. After about 142 guarded tabs (a long test
  run; a form held through many `--into` postings and Fill agains), every `guard()` failed with
  "Session rule count for regex rules exceeded". Now the routes with the same regexes (and the
  same `workers`) share one rule per regex, on all of their tabs, so a Worker holds
  `len(RULES) + len(WORKER_RULES)` rules however many tabs it guards. A closed tab leaves every
  route, and a route with no tab left goes, as does a tab's `WORKER_RULES` route. Their sets'
  rules stay on -1 (requests from no tab) until `guard.reset`: a service worker the page started
  outlives its tab and could post (the review of #555). A pop-up the extension opens for a
  refused `window.open` (`accounts.js`) opens blank and takes its opener's rules before its page
  loads; a tab a guarded page opens joins them on `tabs.onCreated` or
  `webNavigation.onCreatedNavigationTarget`.
  PlainDriveGuard arms the drive guard in each tab its page opened too, found by
  `tabs.get`'s `opener` (Chrome's `openerTabId`), and raises a Handoff for one that
  won't hear it (KAN-796: a pop-up open before the arm kept on_open's lifted copy).
- **Fails closed.** When Chrome refuses an update, it keeps its rules as they were, the extension
  puts its memory back to match, and the op raises. `guard` and `rearm` put the page's own guard on
  before the rules, so the page is then Apply's and blocked, never lifted, and the error stops
  the caller (the hold ends; Resume raises). A page `guard` can't put rules on goes to
  about:blank first, so no worker it started is left to send. A tab that a guarded tab opens is
  closed if its rules can't go on. `lift` takes the rules off before its note, so a refusal there
  leaves the page guarded.
- **The guards' state** (KAN-710) is set only by token-named control events the extension sends
  from its isolated world (`guard.control`, `guard.lift`, `guard.rearm`, `guard.applied`); no page sees
  or sends them. `guard.tokens` tells the extension the run's touch and tell events once.
- **One drive guard for every tab.** The drive guard is one registration, `drive`: on_open's
  lifted copy, until a `DriveGuard` replaces it with its armed one. From then a later `on_open`
  keeps the armed one (`guards.drive_armed`, cleared by `guards.reset`), so a second form sent in
  with `--into` never lifts the first form's guard, and its own tab starts armed (PR 477's third
  review, `docs/claude-fill.md`).
- **Presses are untrusted.** The plain copy of the guard script (`port=True`) counts as a touch
  the token-named touch the extension sends before each press (a page can't send one): Apply's own (`page/dom.js`) and
  Lisul's from the tile (`tile.input` calls `touch()` in `ops/guard.js`, which also sends `guard.touched`
  up the port). It also reports each block as a `guard.said` event, which `PlainDriveGuard.blocked()`
  reads, since no console reaches Apply.
- **Bindings.** `expose_binding` defines `window[name]` in each document of the tab. A call
  comes up as a `binding` event, and the callback runs on its own thread.
- **Live runs.** Nothing here adds a guard to a live run. `filler.submit` clicks Submit only
  where the live-run rules already allow it. DriveGuard lifts only for Claude fill's own submit
  click, as under CDP.
- Tests: `tests/test_plain_guards.py` (Chrome for Testing). A fake job system on 127.0.0.1
  records every POST. A page that sends by script (fetch from a fresh realm, a worker, a beacon,
  requestSubmit, a native POST) sends nothing once guarded, and the rules alone stop it too.
  A tile press shows the blocked note, and a lifted page's Submit goes through and is heard.
  160 tabs guarded, lifted, rearmed and closed in one Worker keep one rule set; with Chrome's
  regex cap full, `rearm` raises and the page's Submit still sends nothing, and `guard` takes a
  page whose worker would post away. `test_submit_guard_hostile.py` has a service worker that posts
  after its guarded tab closed, and a worker in a pop-up the extension opened.

## Plain Workers: trusted text and choices (KAN-716)

amazon.jobs's text boxes showed every answer a plain Worker typed and took none: Claude fill's
fill, Ask, the tile's text and keys. "This field is required" stayed, the auto-save failed, and a
reload emptied the box. Every path was a synthetic event or `execCommand("insertText")`, and
neither fires what a keyboard fires: measured in Chromium, `execCommand` gives a trusted `input`
but no `beforeinput` and no `textInput`; CDP's `Input.insertText` gives all three, trusted. So
text goes in through the worker extension's own `chrome.debugger` (`ops/typing.js`, the `debugger`
permission):

- **What it sends, and nothing else.** `typing.send` refuses any other command, and any other
  parameter, by exact list:
  - `Input.insertText`: text at the caret of the focused field, never with a line break.
  - `Input.dispatchKeyEvent` for Backspace and Delete only, with no text and no modifiers.
  - `Input.dispatchMouseEvent`: one plain left press and release, for a choice (below).
  - `Emulation.setFocusEmulationEnabled {enabled: true}`: the tab acts as focused while the
    debugger is attached, as Playwright's CDP pages do, so the box hears its focus and blur.
- **Never a line break** (the review of #521). `Input.insertText("\n")` into a one-line box is
  an Enter to Blink, and submits its form. So a one-line box gets text without its line breaks,
  a lone line break is the Enter key (which never sends a form), and a textarea or editable
  content gets each line break untrusted between trusted runs (`lineBreak`).
- **Choices: radios, checkboxes, options.** Live (2026-11-10), a reload of amazon.jobs showed blank
  two radios an earlier synthetic click had set. So `dom` `click` and `check` of a radio, a
  checkbox or an option (`CHOICE` in `page/dom.js`) is a trusted click at its centre, in the top
  frame only, and only when the choice alone is under the point (`onlyChoice`: no button, link,
  frame or other field between them). Never a button, a link or a choice inside one (`PRESSES`):
  those stay synthetic, and the guards judge them as before. The click has no move before its
  press, and sends no `__apply_touch` ahead of it (its own trusted pointerdown is its touch), so
  a page has no signal to time a change by. The page is scrolled to it at once, never smoothly.
  Lisul's tile clicks stay synthetic.
- **Checked before, fenced during, verified after** (`finish`):
  - Before: `aim` checks that the request is this frame's own, and still holds: the field has
    the focus, or the choice alone is under the point. Else nothing is sent: a click is tried
    again (`{retry}`), and text is an error.
  - During: every other frame of the tab cancels trusted input (`fence`), so a page that moves
    the focus or a frame under the point gets nothing there. In the frame itself, a trusted
    `beforeinput`, press or click aimed at anything else is cancelled (`hear`). `hear` is one
    layer, not the backstop: a page's own listener added before it can stop it.
  - After: `landed` checks the effect: the text arrived; the click reached the choice and
    changed it. A miss is an error for Apply (`KAN-716 trusted input: ...`), never a second
    try. Only input the debugger couldn't send (no permission, a DevTools window on the tab, an
    old extension) goes in untrusted, as before.
  - The submit guard and its network rules stand behind all of it.
- **Attached briefly.** The debugger is on a tab only while input goes in, and off 4 s after the
  last, unless `ops/cdp.js` keeps the tab for its early scripts (KAN-839) or `ops/screencast.js`
  keeps the shown tab for the tile's picture (below, "Frames: the screencast"; the one attachment per
  tab is `ops/debug.js`'s, shared by all three). So once text went in, the shown tab's focus emulation
  stays on while its tile streams. Workers start with `--silent-debugger-extension-api`, so Chrome shows no "started
  debugging this browser" bar; that switch covers any extension's debugger in the Worker's
  Chrome, never Lisul's own Chrome. No CDP port opens, `Runtime` is never on, and
  `navigator.webdriver` stays false. A page can see `document.hasFocus()` true while attached,
  and input in CDP's pattern (a press with no path of moves before it).
- **The guards see it as a keyboard.** `PlainDriveGuard.asking` and its driving state now set
  the drive guard's `asking`, `askTick` and `driving` by its control (`guard.control`, KAN-710: the
  guard's own state, never a window flag a page could set), so the drive guard's Ask checks (no typing in a password, code or attestation box) and the captcha frame's
  refusal act on a plain Worker's trusted input as on a CDP one.
- **Where it applies.** Every `dom` text call (Claude fill and Ask through Apply's MCP server,
  Fillers through PortPage) and the tile's `text` and `key` events: Lisul's typing on the tile
  reaches Amazon's sign-in and its questions. Other clicks stay synthetic. The Fill engine's own
  `type()` (MAIN world, in its job-system adapters) is unchanged; amazon.jobs has no adapter.
- **Rolling it out.** The new manifest asks for `debugger`, and Workers need the new switch. A
  running Worker keeps its old code and switches: Apply replaces a profiles folder's extension
  copy only while none of its Workers runs (below, "The worker extension's copy"). With every
  Worker of the folder stopped, the next Worker starts on the new copy and switch. For a branded
  seed, run `uv run apply plain seed` once then; its real hello checks the copy loads.
- Tests: `tests/test_plain_typing.py` (Chrome for Testing; in CI's plain-Worker step): a box that takes only a keyboard's
  text, the old path's failure on it (the control, in Playwright's Chromium), fill, type,
  insert_text, the tile's text and keys, Backspace and Delete, a cross-origin frame, Enter, a
  page that moves the focus mid-key or into another frame, a radio that takes only a trusted click,
  a Submit moved under the pointer, a smooth-scrolling page, and a reload that shows only what the
  fake job system saved. `tests/test_submit_guard_hostile.py -k "typing or lifted or misses"` runs
  both typing paths (line breaks included) and Apply's choice clicks on every hostile page, and,
  lifted, on pages built to steer a trusted click (`STEERS`: a button put inside the label or an
  option, a frame moved under the point, a listener that runs first). `tests/test_plain_trusted_rules.py`
  (in CI) checks the source, and runs `send`'s allowlist in Node.

## Plain Workers: page code through the debugger (KAN-839, a spike)

WorkIt Auto Apply puts the worker extension on the Chrome Web Store
(`../../../docs/desktop_application_auto_apply.md`, D4 and W6). A store copy may run code that
isn't in its package only through the Debugger API or the User Scripts API, and the User Scripts
API is for the user's own code. Until KAN-839 the extension ran Apply's page code (`eval`) through
`chrome.userScripts`, and loaded the engine from a file Apply writes into its folder (`vendor/`),
which a store install's folder doesn't allow. Now (features 5):

- **`eval` runs through the debugger** (`ops/cdp.js`, PROTOCOL.md "Ops (the debugger)"), in the
  frame's MAIN world, which the page's CSP doesn't govern. The manifest asks for no user scripts,
  so the seed has no Allow User Scripts step, and a code-only init script is refused
  (`NoCodeScripts`: the guards' state goes by `guard.control`).
- **The Fill engine is never a file here.** Each connection hands it to the extension's memory
  once (`cdp.keep`, checked by its sha256; again when the bundle on disk changed), and
  `engine.load` runs it through the debugger. `vendor/` holds no engine, and `prepare` removes one
  an older Apply wrote.
- **The guard scripts, `fixed.js` and `injected.js` stay files**, registered or injected through
  `chrome.scripting` as before: the guards must reach pop-ups, which only a registered content
  script does (measured below). A Developer checkout's copy gets them as vendor sets (below); the
  store package has them built in (`apply plain package`), and the bridge welcomes a package to its
  own files when they are Apply's (`Bridge.packaged`) and refuses a store copy whose files aren't.

**What the spike measured** (`tests/test_plain_debugger.py`, Chrome for Testing 158 with user
scripts off, 2026-11-13, while both paths were there; `eval` itself has gone through the debugger since):

| Check | Result |
|---|---|
| The `eval` op on a page whose CSP forbids eval | Fails (`UserScriptsOff`): the problem |
| `cdp.eval` there: the top frame, a same-site frame, a frame from another site (its own process) | Each frame's MAIN world, under the CSP |
| Runtime on? A page that watches for it (a getter DevTools would read off a console call's argument) | Never seen, after page code and early scripts |
| The Fill engine (590 KB) through native messaging, then the debugger | 0.14 s in the top frame; loads in every frame |
| An early script (`cdp.script`, with `Page.enable`) | Runs before the page's own code in every frame of the tab |
| An early script in a pop-up the page opens | **Never**: a pop-up is a new tab, outside the tab's debugger session |
| `lever-immuta`, a saved form, through `apply plain fill` | The same read-back as through user scripts (13 of 13 answers shown) |

**Three live postings, both paths** (`apply rehearse` as Test Person in a scratch data folder,
plain Workers in Chrome for Testing, `plain_chrome: testing`; 2026-11-13). Each posting ended the
same way on both paths, and no Trace held a captcha, a challenge or a block:

| Posting | Both paths |
|---|---|
| Lever: `jobs.lever.co/xcimer/fee9965c-…` (a Summer 2027 internship) | Held on its last page and verified; the same fields, every planned value on the page. Only the essay's wording differed, as the model writes it fresh |
| Workable: `apply.workable.com/perryhomes/j/D894A62691` | Failed before the form: the Workable Filler waits for `button[data-ui=apply-button]`, which the page (no challenge) never showed. A Filler fix, not the debugger |
| SmartRecruiters: `jobs.smartrecruiters.com/BoschGroup/744000159649749-…` (an engineering internship) | Handoff: the guard refused a worker the page made while Claude filled it (KAN-791) |

Both were fixed in KAN-839 and rehearsed again on both paths: Workable's Filler now opens the
form's `/apply` page (`WorkableFiller.form_url`), and the form was held on its last page with
the Pre-submit check passed; a worker the page makes is still refused but is no Handoff
(`submit_guard.drive_blocks`), so Claude fill went on into the SmartRecruiters form, where it
handed off later for the form's own reasons (two "Add" buttons on one run, a City list that
covered its options on the other).

**So the guards stay registered content scripts.** Chrome puts them in every tab and frame
itself, pop-ups included, and the debugger can't. For a store copy they are packaged files, not
`vendor/` files that Apply writes: the guard scripts, `fixed.js`, `injected.js` (Playwright's
injected script) and `page/relay.js`, each checked against Apply's sha256 as `guard.script`
checks a guard file now. A guard change then needs a store release before the app that expects
it. The debugger carries only what may change between store releases: the Fill engine and the
page code that has no fixed copy.

**The package can't be used yet.** The guard scripts carry each Apply process's own random tokens
(KAN-710), so a package built once never matches a student's app, and the bridge refuses it: it fails
closed. `worker-extension-todo.md`, item 0, has the constraints for the fix.

**Still open** (W6): `worker-extension-todo.md` lists it: the first store upload and its ID
(`extension.STORE_ID`), the seed from the store, releases, bot signals in branded Chrome on a
real seed, a multi-step form, and the tile's screencast. The `about:blank` failures seen early in the spike were a plain Worker's
`tabs.goto` answering on a new tab's about:blank (fixed in KAN-780).

## Plain Workers' tiles and Fix from the window (KAN-609)

Plain Workers (KAN-606, `apply/plain/`, protocol in
`docs/plain-workers/PROTOCOL.md`) have no CDP, so `CdpFrames` can't reach
them. `apply.plain.tile.PortFrames` is their frame source for the same
`Dashboard`: `Dashboard(n, PortFrames(n, workers.bridge.connection))`.

- **Frames: filmed (KAN-635).** With Screen Recording permission, Apply films
  each Worker's own window with ScreenCaptureKit (`apply.plain.window_capture`):
  `window_capture.swift`, built once by swiftc into `~/Library/Caches/apply/`
  (the built app ships it built, `window-capture`: `../../CLAUDE.md`, "Building the app"),
  finds the window of the Worker Chrome's PID (the browser above the native host) nearest
  the bounds the extension sends (`tile.shown`), crops it to the tab's viewport,
  and streams 30 fps JPEGs (quality 0.85) at the screen's pixel scale (2560 x
  1626 for a 1280 x 813 viewport). By window ID: nothing is focused, raised or
  moved, and a covered window still streams. Measured live: 29.6 fps through the
  window's `/frames` (`FRAME_GAP` now allows about 60).
- **Frames: the screencast (off the Mac, and without the permission).** The
  worker extension films the shown tab through its debugger
  (`ops/screencast.js`, `Page.startScreencast`): JPEG quality 88, at the tab's
  CSS size, a frame each time the tab paints: at most 20 a second for the
  form the student watches alone (the live view, Watch or Fix), and about 2 a
  second for every other form (`fast` in `tile.start`, from
  `PortFrames.watching`). On a form being filled, 20 a second cost about
  twice the CPU of 2 a second and 10 times the data (2026-12-09: 62 to 82%
  of a core against 30 to 36%, 31 to 82 MB a minute against 3 to 8); a still
  form costs nothing at either rate, where `captureVisibleTab` took 21% of a
  core to learn that nothing changed. Measured on
  Windows, 2026-12-06, on a page that changes every frame: 20.9 fps (55 with
  no limit), against 1.1 to 1.6 from `captureVisibleTab`. In a rehearsal of
  two Lever postings there, the window's `/frames` carried up to 20 frames in
  a second while a form filled. The debugger then
  sends three more commands (start, ack, stop), which read the picture only:
  no input, no page code, no domain turned on. It stays attached to the shown
  tab while the tile streams, as it already does for a form's early scripts;
  Workers show no debugging bar (`--silent-debugger-extension-api`). It leaves
  when the tile stops, and when Apply's connection closes (a quit, a crash):
  no screencast runs for no one. A frame can be 1 pixel off the CSS size on a
  scaled screen, since Chrome keeps the picture's shape. A tab the
  debugger can't film (a DevTools window on it, no first frame in 2 s) takes
  the next path, and its screencast is tried again 10 s later. Protocol: `PROTOCOL.md`, "The tile's screencast".
- **Frames: `captureVisibleTab`, the fallback.** With `screencast: false` in
  `tile.start`, or on a tab the screencast gave nothing for, the extension
  captures the shown tab at most every 500 ms (Chrome's quota is about
  two a second per browser), JPEG quality 88, at the tab's CSS size, sent only when the picture
  changed: about 2 fps. On a Mac without the permission, the tile shows one line (`PortFrames.notice`, the
  caption's `capture`): "Sharper live tile: turn on <app> in System Settings >
  Privacy & Security > Screen & System Audio Recording, then quit and reopen
  <app>". macOS gives the permission to the app at the top of Apply's process
  chain (Terminal, iTerm, Paradev, Apply.app). Apply only looks
  (`CGPreflightScreenCaptureAccess`); it never asks for or changes it: Lisul
  turns it on himself. `APPLY_TILE_CAPTURE=extension` forces this path. Tile
  frames and `page.screenshot` share one gate (`ops/shared.js: capture`), so
  neither hits the quota error.
- **Never blank (KAN-643).** A filmed tile with no frame within 3 s of
  `tile.start` (`FIRST_FRAME`: an extension too old to send `tile.shown`, or a
  helper that never aimed, as when ScreenCaptureKit waits on a macOS prompt),
  or with none for 20 s after a `tile.shown` (`STALLED`), stops being filmed:
  `tile.start` again with `native: false`, and the extension's frames show.
  Apply prints one line saying why.
- **Filmed again (KAN-751).** A fallback is not for the rest of the run. A
  page's title and the title macOS lists for its window can disagree for a
  while (a sign-in's redirects), and then the helper refuses the window
  (KAN-717). Apply tries filming again `RETRY` (5 s) after a fallback: `tile.start` with
  `native: true`, the extension's `tile.shown` aims a new helper, and a verified
  frame keeps the tile filmed ("filmed again"). A try that fails falls back the
  same way and doubles the wait, up to `RETRY_MOST` (60 s); a filmed frame
  resets it. The tile keeps its last frame while a try waits, so it never
  blanks, and each try checks the window as strictly as the first. Only the
  first fallback prints. Tests: `tests/test_plain_tile_refilm.py`.
- **An extension too old to film (KAN-764).** Since KAN-717 Apply films a
  window only by its tab's title, and an extension from before KAN-717 sends
  `tile.shown` with no `title`. Its helper is never aimed, so before KAN-764
  every try waited 3 s and fell back, all run, with only "helper: never
  aimed" to say why. That was the cause on amazon.jobs and JPMorgan
  (2026-11-10): their Workers loaded a shared seed folder's copy from
  KAN-645, and the hello's `features` (3) can't tell it from newer code. Now
  a `tile.shown` with no `title` gives that tile the extension's frames at
  once, with no retries. The tile says why and how to fix it (`UNTITLED`:
  once no Worker runs, `uv run apply plain seed`), and Apply prints one line.
  A new Connection (the extension reloaded, or the Worker started again) is
  tried from the start.
  Clicks map by the frame's own size
  (`page/tile.js` scales by `width` x `height`), so a 2x filmed frame and a 1x
  extension frame both land on the element under the pointer.
- **Only its own window and tab (KAN-717).** A tile shows its own Worker's
  window only. A Connection whose Chrome (the browser above the host) isn't the one that
  has Worker k's profile open (`chrome_pid`), or whose Chrome PID can't be told,
  shows nothing on tile k and takes none of its input; it is looked at again each
  turn. The helper films a window of that PID only while macOS lists exactly one
  of its windows with the shown tab's title (`tile.shown`'s `title`;
  `window_capture.title_matches`). A page sets its own title, so the rule is
  strict: Chrome's " - Google Chrome" suffix only at the end, and a title cut
  with a middle "…" must keep 8 characters of each end. With no such window, or
  two, it says `mismatch`, sends nothing, and the tile takes the extension's
  frames. Each tile also shows its own form's tab: `--into` tiles share one
  Worker, so `Dashboard.showing(tile, tab)` makes `PortFrames` give that tile only
  the frames that showed its tab, and send its clicks, keys and files there.
  `PlainSite.open` tells the tab as soon as it exists, before its first load
  (`site.telling`, from the rehearsal's `_Kept.open`). Until then, a tile that
  shares its Worker shows nothing and takes no input (`Dashboard.blind`). A file
  request is kept by the tab that asked, so a file picked on one tile never
  reaches another form. A form's own pop-ups and the tabs its page opens (their
  `tab.created` opener, or `popup.blocked`) show on its tile too: it shows and
  presses whichever of them showed last, and goes back when one closes. A tile
  whose tab isn't the window's active one keeps its last frame of that tab.
  Filmed frames within `SETTLE` (0.25 s) of a tab switch go to neither tab.
  Tests: `tests/test_plain_tile_identity.py` (two fake Workers) and
  `tests/test_review_kan717_hostile.py` (forged presses, loading tiles, files,
  titles, unknown PIDs, pop-ups).
- **Out-of-date extensions (KAN-643).** The hello's `features` says what the
  loaded extension's code can do (`bridge.FEATURES`, 2). An older one with
  `extension.reload`, in a profile with Developer mode on, is reloaded in place
  before its welcome (`chrome.runtime.reload()`: tabs, pages and sign-ins stay).
  Still older, it is welcomed as `stale`: Apply prints one line and the tile says
  "Worker extension is out of date: quit Apply and start it again". The run goes
  on. Never reload from chrome://extensions or raise a Worker's window.
- **Covered windows still stream** because of
  `--disable-backgrounding-occluded-windows`. A minimized window doesn't:
  never minimize a plain Worker.
- **Input.** The window's events go to `tile.input`, which replays them as
  synthetic DOM events (`page/tile.js`). It handles press, release, move,
  wheel, keys, text, copy, and choosing from a `<select>` menu, and it
  reaches into iframes, cross-origin ones too. Keys reuse `page/dom.js`'s
  `press`, which now moves the caret for Arrow, Home and End. Enter never
  sends a form, from a field or a focused submit button (KAN-716): Lisul
  clicks the button himself. `tests/test_submit_guard_hostile.py -k lifted_page`
  proves it on a lifted page, where no guard would stop it.
- **Files.** An untrusted click opens no file picker. The extension marks
  the input a click asked for: an input or its label, or a page script's
  `input.click()` or `showPicker()`. The tile then asks Lisul for the file,
  and `chooser.set` gives it to the input through DataTransfer. The hook acts
  only without user activation, so Lisul's real mouse in the Worker's window
  still gets the real picker. `PortPage.expect_file_chooser` and
  `PortPage.mouse` use the same ops (`attach.py`'s upload behind a button
  works on a plain Worker).
- **Never take Lisul's focus.** On the Mac, plain Workers start with `open -g -n`
  (`launcher.start_in_background`; on Windows and Linux, the binary itself as a
  plain background process, W4) with `--no-startup-window` (on Windows and
  Linux with `--keep-alive-for-test` too, or that Chrome quits at once: KAN-973, KAN-1094), then the
  extension opens the window unfocused (`windows.create`), 1280 x 900 (readable at 100%),
  shrunk to the main screen's visible area, at its top-left corner. Only his Show brings one forward. Tests share one Worker and
  stop it when they end. A Chrome that comes forward on its own (a launch, a
  new tab, a pop-up) goes back behind his app (`focus.FocusKeeper`). One he
  switches to stays in front and is his: a click on its window, a click in the
  Dock or Mission Control, or Cmd-Tab. A click counts by whose window was
  under the pointer, not only by the time of the click: macOS makes the
  clicked app the front app a moment after the mouse-down, and a Worker he
  clicked went straight back behind (KAN-752). FocusKeeper is the Mac's only:
  Windows and Linux keep a background program behind themselves, so there
  `focus.KEEPER` is a `NoKeeper`, and Show brings the Worker forward through
  its extension (`windows.focus`), as it does on the Mac when FocusKeeper
  can't (KAN-850).
- **Wired into runs (S8, KAN-614).** `cli._dashboard` builds `PortFrames` when
  `worker_mode: plain`, and `EitherFrames` (each Worker's current kind) when `protected`.
- **Live check.** `uv run apply plain tile lever-immuta` fills a saved form
  in a plain Worker and prints the window's address. Click the tile and type.
  The tests are in `tests/test_plain_tile.py`: they need Chrome for Testing,
  each run takes about 30 s, and they use their own socket. The `frames`
  fixture is the extension's path; `filmed` (`-k filmed`) needs Screen
  Recording for the app pytest runs in, else it skips.

## Plain Workers: Records, Needs you, Resume and the emailed code (KAN-611)

A plain Worker is a Chrome with no CDP, driven by the worker extension
(`docs/plain-workers/PROTOCOL.md`). On its page (`apply.plain.page.PortPage`):

- **Full-page screenshot.** `page.screenshot(full_page=True)` scrolls the page
  one viewport at a time and joins the strips (`tabs.fullScreenshot`). Fixed
  and sticky elements show once, at the top. The image has 1 px for each CSS
  px, and it covers at most `FULL_PAGE_MAX` (20000) CSS px of the page.
  Each strip takes about 0.55 s (captureVisibleTab allows about 2 a second).
  The page scrolls in its window for that time, then goes back to where it was.
  `worker._screenshot` and `_Kept.screenshot` take the whole page for a plain
  page. A CDP page keeps its old screenshot.
- **Page HTML in a Record.** A plain page's Record has `page.html`
  (`Filled.html`, from `PortPage.record_html()`). It has each field's value as
  the page shows it, but no scripts, no Apply note and no password value. It
  has a `<base>`, so it opens with its styles. `records.record_files` replaces
  each secret question's answer with REDACTED. A CDP page's Record has no
  `page.html`: `worker.page_html` gives "" for it.
- **Fixed page functions.** On a plain page, `evaluate(code)` is a round trip
  and a debugger command (KAN-839). So the page functions that the held
  page runs on each turn are fixed extension code: `on_page.FIELD` (Go to
  question and the Watch), `stuck.FIELD_ERROR` (Resume), and
  `page_functions.WORDS` (the emailed code's), `ARM` and `DISARM`. `apply.plain.fixed` lists them.
  `apply plain prepare` writes them into `vendor/fixed.js` from these same
  strings. `PortPage.evaluate` and `Locator.evaluate` run the fixed copy when
  they get one of these strings (the `fixed.call` op). Thus `on_page`,
  `stuck` and `email_code` don't change, and one source serves both kinds of
  Worker. To run new page code on each turn of a held plain page, add its
  string to `apply.plain.fixed`. Do not use eval for it.
- **Focus.** Go to question focuses the field. The Worker's window is behind
  Lisul's apps, so `:focus` doesn't match. `document.activeElement` is set,
  and that is what the Watch reads.
  Nor does the page hear any focus events: `focus()`, `blur()`, a Tab or a
  click elsewhere fire no `blur` or `focusout`. Workday's text boxes keep a
  value only as they are left (React's onBlur), so each focus move the
  extension makes (page/dom.js `leaving`, also the tile's presses) and the
  Fill engine's `leave` tell the box left by hand when it went unheard
  (KAN-709, `tests/test_plain_focus.py`).
- The window's own field-error read (`CdpFrames._read_errors`) needs CDP.
  For a plain Worker, the window reads `stuck.field_error(page)` over the
  port, from its own thread (S3's frames).

`tests/test_plain_records.py` proves all of it on a page whose CSP forbids
eval. It includes a held rehearsal in a plain Worker: the fill pauses, Lisul
presses Resume, he uses Go to question, and his answer typed on the page is
taken. The Record has a full-page `form.png` and `page.html`. Until S4
(KAN-610) puts the submit guard on PortPage, that test turns the guard off.

## Plain Workers: Workday's accounts (KAN-613)

What Workday's Create Account, Sign In and steps need from a plain Worker's
page (`docs/plain-workers/PROTOCOL.md`, S7):

- **Frame locators.** `frame_locator` and `Locator.content_frame` work on a
  plain page, also for a frame on another origin.
- **Locator handlers.** `add_locator_handler` clears an overlay before each
  action and before each retry, as Playwright's does.
- **Requests and responses.** `page.on("request" | "response" | ...)` works.
  A response's body is read only for a fetch or XHR call that isn't a GET.
  That covers Workday's Create Account answer, which is how
  `exists_quietly` and `hides_errors` refusals are read.
- **Blocked pop-ups.** A synthetic click gives no user activation, so Chrome
  blocks the page's `window.open`. The extension then opens that URL in a new
  tab, with the page as its opener, and `page.on("popup")` fires.
- **Navigation mid-call.** A page call whose document goes away (Workday's
  Save and Continue inside `engine.call next`) fails as `Navigated` rather
  than hanging, and `fill_engine.call` retries it.
- **A goto in a new tab waits for its own page.** A tab `tabs.create` just
  made is still loading about:blank when it answers, and those events
  arrive later. `tabs.goto` once took them as its own and answered before
  its page had committed; the guard's reload then ran into the page's own
  load and Chrome aborted it (`net::ERR_ABORTED`), failing about one
  hostile plain-Worker case in five (2026-11-13). Now a goto anywhere but
  about:blank ignores the tab's about:blank events
  (`tests/test_plain_guards.py`, a goto in a tab just made).

`tests/plain_fakes.py` runs a fake site's handler from an HTTPS server on
127.0.0.1 and points every host there with test-only Chrome for Testing
switches (`PlainWorkers(test_flags=...)`, refused for branded Chrome). Pages
keep their real URLs. One server and one Worker serve the whole test run.
Each fake opens a new tab. `FakeWorkdayServer(plain=True)`, the default when
`APPLY_TEST_PLAIN` is set, runs the Workday tests on that Worker:
`APPLY_TEST_PLAIN=1 uv run pytest tests/test_workday_filler.py -k ...`.
`tests/test_plain_accounts.py` covers the four S7 features.

## Plain Workers in runs and rehearsals: `worker_mode` (KAN-614)

`policies.yaml: worker_mode` picks the Worker each form opens in (`apply.plain.site.live_site`):

- `cdp`: CDP Workers, as before. Policies with no `worker_mode` key (a test's) read as `cdp`;
  `tests/conftest.py` takes the key out of the default policies, so a test that needs a plain
  Worker sets it itself.
- `plain`: every form on a plain Worker (`PlainSite`). `apply rehearse` and `apply run` use it.
- `protected` (**the default** since 2026-11-06, KAN-723, `policies.default.yaml`; the team chose it
  before the planned week of side-by-side runs, `../../../docs/desktop_application_auto_apply.md`): plain only for
  `plain_worker_hosts` (jobs.lever.co, smartrecruiters.com,
  apply.workable.com, and their subdomains) and the hosts in `APPLY_HOME/plain-hosts.json`, which
  `captcha.blocked` writes. A block itself is always handed off to the student. The other forms use
  CDP Workers (`RoutedSite`).

What changes on a plain Worker:

- **One Chrome per Worker, reused.** It starts on its Worker's first form and stays up for the next.
  Each reuse calls `guards.reset(worker)` and closes the last form's tabs. After each form, one blank
  tab stays, so the window stays. The run or rehearsal stops each Chrome by its PID as it ends
  (`cli._close_workers`, before the rehearsal's `os._exit`).
- **A rehearsal keeps no Chrome that no form holds.** Each link's end (sent, let go, its tab closed,
  skipped, already applied, or the rehearsal moving on) closes its page and calls `site.release(worker)`
  (`rehearsal.rehearse`'s `let_chrome_go`). `PlainSite.release` stops that Worker's Chrome once no other
  form is open in it, and every other Worker's Chrome that no form holds now. So the Chromes up are never
  more than the forms filling or held for the student. Without it, each ended form left its Chrome on
  `about:blank` till the run ended: 17 Chromes in one run (2026-11-26). A Worker's next form (Fill again,
  a link sent in) starts its Chrome again, its sign-ins kept (`--restore-last-session`), so `into` takes
  a link for a plain Worker of the run whose Chrome stopped. Tests: `tests/test_plain_window_close.py`
  (in CI).
- **The tile** uses `PortFrames`, which reads the field error for the stuck detector over the port
  (`stuck.field_error(page)`) on the window's own thread.
- **Go to question never raises a plain Worker** (`Dashboard(quiet=site.plain)`). It scrolls and
  focuses the field, and the tile shows it. Only Lisul's own Show brings the window forward.
- **Claude fill and Rescue** run on a plain Worker as on a CDP one: `claude_cli.drive` gives Claude
  Apply's own MCP server (S6, KAN-612) when the page is a PortPage, so a run or rehearsal in `plain`
  or `protected` mode needs no other wiring.
- **An engine call has 60 s** (`bridge.CALL_TIMEOUT`). The engine's Workday `fill` ends inside it: past
  45 s, the field still going fails as a FillError that names it (KAN-702). A field whose call still
  times out (`PortTimeoutError`) goes to the Rescue, as a FillError does
  (`WorkdayFiller._put_or_rescue`). Without a Rescue, it becomes a FillError naming the field, which a
  rehearsal skips.
- **The production seed.** `uv run apply plain seed` is a guided setup of `APPLY_PROFILES/plain-seed`
  (`apply.plain.seed_setup`, KAN-677). `plain_chrome: chrome` (the default) then copies that seed to each
  Worker. `plain_chrome: testing` (Chrome for Testing) needs no seed, and the Apply window's first run then
  skips its seed step. See "The seed's guided setup" below.
- **`apply doctor`** checks the Workers `worker_mode` runs: the CDP Worker profiles for `cdp`, the
  "Plain seed" line for `plain` (the seed exists, Load unpacked registered the worker extension in it,
  that folder holds this checkout's extension code (KAN-764), and Developer mode is on), and both for
  `protected`. With `plain_chrome: testing` the seed line is ok.
- **Held Submit and the already-applied note** (KAN-629, KAN-621) work on plain pages:
  `submit_guard.lift(held=, dismiss=)`, `renote(held=)`, `warn_applied` and `applied_dismissed`
  hand over to `apply.plain.guards` (`guard.lift`'s events and `onlyLifted`, `guard.applied`). The
  bindings Lisul's presses call (`TELLS`) fire only on the guard's own tell, never on a page's call. A
  `renote` of a page still guarded leaves it guarded.
- Tests: `tests/test_plain_routing.py`. Its live test rehearses the fake Greenhouse form twice in
  one reused plain Worker. `tests/test_plain_guards.py -k "held_submit or already_applied"`.

## A Worker's Chrome after its Apply is gone (KAN-885)

A plain Worker's Chrome runs on its own (`start_in_background`), so it outlives an Apply that crashed, was
killed with SIGKILL, or quit while that Chrome was still starting. The next run then found the profile in use
and failed the job (`ProfileInUse`, "Didn't go through").

- **Ownership.** Before a Worker's Chrome starts, `launcher.own` writes `apply-owner.json` into its profile:
  the Apply process's PID and its start time (psutil), so a PID the OS later gives to another process never
  counts as that Apply.
- **Reclaim.** `PlainWorkers.launch` and `PlainSite.refuse_in_use` call `launcher.reclaim` on each profile
  first. It stops the Chrome that holds the profile (`ask_to_quit`, then a kill, as Apply's own stop) only when
  all of these hold: the profile names an owner, that owner no longer runs, and the process the
  SingletonLock names is a browser (no `--type=`) whose `--user-data-dir` is this very profile.
- **Never reclaimed:** a Chrome a live Apply run or rehearsal owns (it stays `ProfileInUse`), a profile with
  no owner file (a Chrome from before KAN-885, or one started another way), and a stale lock whose PID is
  now another process, such as the student's own Chrome.
- **No hello fails the rest at once.** A branded Worker that sends no hello in `HELLO_WAIT` (a seed
  without the worker extension) fails with the fix: run `uv run apply plain seed`. Its `PlainWorkers`
  then fails each next launch from the same seed at once, with that message, and starts no Chrome:
  16 links once failed one by one, 30 s each (run7, 2026-11-26). A seed made again (its preferences
  change, `seed_stamp`) is tried anew, and any Worker's hello clears it. Chrome for Testing loads its
  extension by flag and always waits. Tests: `tests/test_plain_no_hello.py` (in CI).
- **A quit mid-launch.** `PlainWorkers.stop_all` (the app's quit, `Runs.close`) also stops a Chrome that
  started but hasn't said hello yet (`_starting`), so a quit during a Worker's launch leaves none behind.
  It sends SIGTERM to every Chrome first, then waits, so a quit waits `STOP_WAIT` once, not once each.
- **Any exit.** `launcher.stop_everyone` runs at this process's exit (`atexit`) and stops every Chrome
  each `PlainWorkers` of the process still runs: an exception or a quit by signal leaves none. The app
  turns SIGTERM, SIGINT (Ctrl-C) and SIGHUP (a closed terminal) into its window's close
  (`app_window.QUITS`), so its `finally` runs too. Only SIGKILL or a hard crash skips both: then the app,
  as it starts, reclaims every plain profile's orphan Chrome (`student.reclaim_left`,
  `launcher.reclaim_all`), not only once a run reaches each profile.
- Tests: `tests/test_plain_orphans.py` (in CI), with stand-in processes for Chrome and the gone Apply.

## One sign-in per job site: `apply rehearse --into` (KAN-645)

Job sites keep their sign-in only for the browser's session. A new Worker Chrome signs in again,
and a restart signs Lisul out. So **agents send each next posting into the running Worker that is
signed in to its site, never into a new rehearsal**:

```
uv run apply rehearse <first link>               # starts the window and its plain Worker
uv run apply rehearse --into 54321 <next link>   # the window's port: Browser 1
uv run apply rehearse --into 54321:2 <link>      # Browser 2 of that window
uv run apply rehearse --into <application id> <link>  # the Worker that fills that Application
```

- `apply.into` finds the window by the notes in `APPLY_PROFILES/windows/` (`ask.register`, 0600)
  and POSTs `/rehearse {url, worker?, application?}` with its `X-Apply-Token`. It then waits for
  the new tile to stop filling and prints how it stopped. Ctrl-C stops the wait, not the fill.
- The rehearsal (`rehearsal.rehearse`'s `into`, via `Dashboard.taking`) fills it in that Worker's
  running Chrome, in a tab of its own, with its own tile (`Dashboard.add_tile`: the tile shows
  that Worker's window), its own Record and the same guards. It never submits. A run's window
  takes it as a Request for that Worker, once that Worker is free.
- A form still open in the Worker (held, paused or filling) keeps its tab: no guard reset, no
  reload, no close (`PlainSite.open`). Only blank tabs go. Only a plain Worker that is running
  takes a link (409 otherwise): CDP Workers start a new browser per form.
- Before each posting, `fill_engine.fresh()` restarts the long-lived Node if the bundle on disk
  changed, and `PlainWorkers.refresh` writes a new vendor set (`vendor.use`) and reloads the
  Worker's extension when its code changed and no other form is open in it. So a merged engine
  fix needs no Chrome restart.
- Tests: `tests/test_into.py` (in CI). The live check is in the PR: one rehearsal, a second
  posting sent in, one Chrome PID, the job site's session cookie on the second form's requests.

## The worker extension's copy and vendor sets (KAN-645)

Chrome restarts an MV3 service worker from disk. A Worker that loads a shared checkout (the
old seed loaded `wt/sync`) runs whatever that folder holds after a pull, and a guard file that
differs from its Apply's crashed the page guard. So:

- **Each profiles folder has its own copy**, `APPLY_PROFILES/worker-extension/`
  (`extension.install`, with `.apply-code`, the code's hash). Chrome for Testing's
  `--load-extension` and the seed's Load unpacked name it. Apply replaces it only while none of
  that folder's Workers runs (`PlainWorkers.idle`; one Apply process drives a profiles folder,
  KAN-634), whole, by a rename. A `git pull` in any checkout never reaches a running Worker.
- **Generated files are write-once sets**: `vendor/sets/<id>/` (`extension.vendor_set`; the
  engine bundle, injected script, fixed functions and guards, `<id>` a hash of their bytes). The
  welcome names this Apply's set (`vendor`); the extension reads every generated file from it
  (`ops/shared.js: vendor`). A set is never changed, so Workers of another Apply on the same
  folder keep theirs. Sets unused for 7 days go.
- A reload keeps the guards (KAN-657). `extension.reload`, by `bridge.reload` or at hello, writes the
  registered scripts, session rules, lifts, held notes and bindings to `chrome.storage.local` first, and the
  code that starts next puts them back and a new relay in each open document. A held page's Submit stays
  blocked. A document that loads in the moment between the two has only what Chrome keeps: none of it.
- An older Worker on a shared folder: the bridge reloads it at hello when it can (KAN-643),
  before any engine check. If it still reads no sets and its guard files are another Apply's,
  `launch` stops it with `launcher.OutOfDate` (a SetupError: the rehearsal's line says how to fix
  it), never a crash. Its refusal for another engine names the folder to update.
- **A folder of older code is never silent (KAN-764).** A seed copied from another profiles folder
  registers that folder's copy, and nothing kept it current: on 2026-11-10 every new Worker of
  `profiles-jpm` loaded `~/.config/apply/profiles/worker-extension` from 5 days before, with older
  guard, tile and typing code, at the same feature level as current code. Now:
  - Before a Worker starts, Apply brings the folder it will load up to its own code
    (`extension.refresh`): only a copy `install` made (it has `.apply-code`; a checkout is never
    replaced), and only while no running Chrome loads it (`extension.loaders`: each browser
    process's `--load-extension`, or its `--user-data-dir` profile's registration), of any
    profiles folder. It says so in one line. The profiles folder's own copy is replaced under the
    same rule. A running Worker's code still never changes.
  - At each hello the bridge hashes the folder that Worker loads (`Bridge.code`,
    `extension.code_hash`, the same hash `refresh` uses). Other code than this Apply's makes the
    Connection `stale`, whatever its feature level: the tile shows `OUT_OF_DATE` and Apply prints
    one line with the folder and the fix (`bridge.STALE_FIX`). The hash is taken by Apply, not sent
    in the hello: old code could never send a new field, and Apply reads the very folder Chrome's
    preferences name.
  - `apply doctor` fails "Plain seed" when the seed's folder holds other code than the checkout's
    (`doctor.STALE_SEED`).
  - Tests: `tests/test_plain_stale_extension.py` (in CI) and `tests/test_doctor.py`.
- Rolling it out: no running Worker is touched. When no plain Worker runs, `uv run apply plain
  seed` once: it shows the copy to load and checks it. New Worker profiles copy that seed; an
  existing idle `plain-<k>` profile keeps its old registration until it is deleted.

## The seed's guided setup: `apply plain seed` (KAN-677)

Branded Chrome takes the worker extension only by the user's own clicks. `apply.plain.seed_setup.Wizard`
helps with each click and confirms it. It refuses to start while a plain Worker of the folder runs.

- **What Apply does.** It opens branded Chrome on the seed, in front, through `open` on the Mac
  (`launcher.start_in_background`), so Chrome is never the app's child: as one, macOS blamed WorkIt Auto
  Apply when Chrome's updater changed Google Chrome.app ("prevented from modifying apps", 2026-11-21).
  Chrome 157 opens no `chrome://` page named on its command line (a New Tab instead), so for Developer
  mode Apply puts `chrome://extensions` on the clipboard and the step says to paste it in the address
  bar; the "check the card" step does the same with the card's details page. At Load unpacked it
  puts the copy's path on the clipboard (pyperclip, on every OS) and shows the copy in Finder (`Desk.reveal`:
  `open -R` on the Mac, File Explorer on Windows, its folder through `xdg-open` on Linux), so the user
  can drag it onto the page or paste it in the picker. The steps name each OS's file manager and keys
  (`seed_setup.WORDS`): Finder and Cmd+Shift+G on the Mac, File Explorer and Ctrl+L on Windows,
  "your file manager", Home and Ctrl+L on Linux. The window reads three of the setup's
  lines (`OPENING`, `NOW`, `REVEALED`), so a change to one changes `first_run.py` or `first-run.tsx` too.
  A Linux with no clipboard tool is told which to install, and to type. There is no
  Allow User Scripts step since KAN-839: the
  extension asks for no user scripts.
- **What Apply never does.** It never clicks a `chrome://` page, never changes a Chrome setting and never
  writes the seed's preference files. Those clicks are the user's. It only launches Chrome with normal
  switches and reads files.
- **How it sees each step.** It reads `Default/Secure Preferences` (then `Preferences`) once a second
  (`read_state`): `extensions.ui.developer_mode`, `extensions.settings.<id>.path` and its
  `disable_reasons`. Chrome writes a click to disk about 10 s after it (measured on Chrome for
  Testing 157). `first_problem` gives the first step not saved, with one message for each problem: no
  extension, wrong folder (names both folders: Remove that card), card turned off.
  A step that is saved and then goes back says "did not stick". A step still unsaved after 45 s gets a
  nudge, and the path goes on the clipboard again.
- **Quit.** When all steps show, Apply asks the seed's Chrome to quit (`launcher.ask_to_quit`: SIGTERM, or on
  Windows `taskkill` with no /F), sent to the PID of the browser that holds the seed (`chrome_pid`). A SIGTERM
  saves pending changes; a SIGKILL loses them (measured on both Chromes), so Apply never kills it. If Chrome is still up
  after 15 s (a dialog or the folder picker open), Apply says so and waits. Ctrl-C quits it the same way.
  After the quit, Apply reads the files again. A step that a clean exit didn't save is named and shown again.
- **Done only after a real hello.** Apply starts one Worker from the seed on a new `plain-<k>` profile (so an
  old Worker profile can't answer for the seed) and needs its hello. Then that profile goes. No hello or a
  refused hello is not done: Apply opens the extension's Details page and asks the user to press Return to
  try again.
- **Old Worker profiles** keep their own registration. The wizard lists them; delete them to copy the seed again.
- Tests: `tests/test_plain_seed_setup.py` (in CI), with fixture preference files and a fake Chrome and Worker.
  A live run with Chrome for Testing on a scratch `APPLY_PROFILES` needs a stand-in for the user's clicks,
  since the wizard makes none. Branded Chrome needs a person for the three clicks and the folder picker.
