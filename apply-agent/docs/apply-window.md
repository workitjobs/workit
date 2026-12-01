# The Apply window and rehearsal records

Reference for Apply, reached from `apply-agent/CLAUDE.md`. Paths are relative to `apply-agent/`. A change in this area updates this file in the same PR.

## The Apply window

- The status line counts a link as "queued" only until a Worker starts it.
  A rehearsal sends `board.run(queued=...)` each time a link starts.
- When a run or rehearsal ends, its window closes (`Dashboard.__exit__`).
  A window with no server shows a run that is gone.
- A click on Apply in the Dock goes to the window's Chrome, which counts no
  app window as a browser window and opens a New Tab window, every click.
  The window's keeper (`dock_app.keep`) closes it at once and brings the
  window forward. The bundle's launcher starts the keeper beside the
  window's Chrome, so it lives as long as that Chrome. Never move it back
  into the process that opens the window: `apply watch` exits right after.
- `kill <pid>` (SIGTERM) stops Apply as Ctrl-C does: the Worker browsers
  and the window close. Ctrl-C does not reach Apply when it runs in the
  background, so use SIGTERM there.

## WorkIt Auto Apply's window (`uv run apply app`, KAN-858)

`src/apply/app_window.py`, started by `apply.student.app`: a native window
(pywebview, WKWebView on a Mac) with no port (D11). Read the module's
docstring first.

- A run keeps the computer awake (KAN-885): `student.Runs.run` runs inside
  `awake.awake()`. On the Mac it starts `caffeinate -dims -w <Apply's PID>`
  and stops it when the run ends; `-w` ends it with Apply too, even on a
  crash or SIGKILL. On Windows it calls `SetThreadExecutionState`, which
  Windows clears when the calling thread ends (KAN-929). Linux does nothing
  yet. `awake.py` is the one place for that OS call (`tests/test_each_os.py`).
- Links sent in (`uv run apply app <link>...`): an agent or a script hands
  the window links with no port and no clicks. `send_links` writes them as
  one file in `APPLY_HOME/app-inbox/`; the window takes them every 2 s
  (`Bridge._take_inbox`) once signed in and set up. With no run going they
  start one, as Start does; during a run each joins it (`Dashboard.into`),
  else it waits for the next run. Each posting is taken once
  (`workit.job_key`): a Greenhouse board's link and its embed's link with
  the same token are one job, both in one take and against the links
  already waiting or in the run (`rehearse`'s `into` answers with the
  tile that has it). With no window open, the command opens
  one, which starts them. `APPLY_HOME/app.pid` names the running window.
  Its stdout and stderr are line-buffered (`line_by_line`), so a log
  written under nohup can be followed live.
- The window from a terminal (`uv run apply window ...`,
  `src/apply/app_control.py`): an agent reads and drives the window as
  JSON, with no screen automation. Use it before any screenshot or
  accessibility tool. It works in a Developer checkout's window only
  (`build.DEVELOPER`), and a window opened before the command existed
  never answers: quit it and open it again.
  - `state` prints what the window shows, sorted as the student page sorts
    it: `needs_you`, `working`, `applied`, `stopped` and `waiting` (queued
    links), plus `window` (sign-in, first run or the page), `summary` and
    `run`. Each job has its `tile` and `id`, company, title, URL, `status`,
    `stage` and `doing`. A held form also has every answer and its
    `source`, its Pre-submit `flags` (dismissed ones left out),
    `legal_holds`, `missing` (each question, whether it is required, its
    choices and the planned answer), `essays`, `why_not` (Auto-submit's
    reason) and the path of its Record's `screenshot`. `applied` lists
    what WorkIt's Tracker says was applied to.
  - `submit <tile> --yes`, `cancel <tile>`, `skip <tile> --yes`,
    `fill-again <tile>`, `resume <tile>` (a paused form, once its step
    is done on its page), `answer <id> "<question>" "<answer>"` (or
    `--file <path>`), `remove <link>` and `stop --yes` (or `--new-only`)
    are the page's buttons. Each posts to the route its button posts to,
    through `Bridge.request` with the board's token, so it has the same
    checks and refusals. `submit` is Approve and submit: POST /submit, and
    the run presses the form's Submit (`send_button.press`), reads the
    confirmation and makes a Handoff without one. `--yes` stands in for
    the window's second question. `add <link>...` sends links through
    `app-inbox`, as `apply app <link>` does: the window takes them once
    signed in and set up.
  - `submit <tile> --yes --override "<reason>"` is the card's Send
    anyway: it sends a form past the Pre-submit review's holds (a legal
    answer it flagged) and keeps the reason in the Record. Every other
    refusal stands.
  - `code <tile-or-id> <CODE> --yes` enters the code a job site emailed
    after Submit (Greenhouse's eight case-sensitive boxes) and presses
    Submit again: POST /code, the same as the card's "Paste the code from
    your email" box. The run types one character per box
    (`code_box.put`: fill, then a change event, then real keys for a box
    the fill left empty), reads every box back and presses only when each
    holds its character, case kept. The command then waits up to 150 s:
    it exits 0 once the job site's confirmation page marks the tile sent,
    and 1 with the job site's words for a wrong or expired code, or when
    no confirmation came. The code is never logged.
  - The same `code <tile> <CODE> --yes` answers a form held at its
    sign-in (ask `sign-in`): Oracle's "Confirm your identity" six-digit
    code, which the Student build reads from no mail. Before any Submit,
    on a hold paused at a sign-in (`_Kept.hold`'s `signing_in`), the run
    enters the code with both guards on and presses only that step's own
    Verify, Continue or Next (`code_box.sign_in`, `GO_ON`), never a
    Submit or Send, let through as a sign-in press
    (`let_account_click`). It exits 0 once the code field is gone (the
    paused fill then goes on by itself, as after a sign-in on the page),
    and 1 for a wrong code or a step that didn't go on. Any other form
    with no Submit pressed yet still says `NOT_SENT_YET`.
  - The channel is a folder, `APPLY_HOME/app-control/`. The command writes
    one `.request` file (written whole, then renamed). The window looks
    every 0.25 s, renames it `.taken`, answers in a thread of its own and
    writes a `.reply` the same way. A request carries when it expires, so
    a submit the window hadn't taken when the command gave up (after 30 s)
    is never pressed later. One it took but answered late may still go
    through: the command says so, and `state` shows whether it did.
    The folder takes action names, never routes: `/start`, Settings and
    the developer routes can't be reached through it.
  - Output goes through the masked printer, like every command: a value
    from the profile prints as its key, never the value. The exit code is
    1 when the window refused or isn't open.
- `Dashboard(serve=False)` binds nothing. The window loads the Apply
  window's page as a string, with `app_window.SHIM` right after its first
  `<meta charset="utf-8">`, before the page's scripts.
- The shim sends every `fetch` of a path through pywebview's bridge to
  `Bridge.request`, which runs the server's own handler in this process
  (`Dashboard.respond`, `dashboard._InProcess`): the same routes, the
  same token and Origin checks. A new route needs nothing more. The
  frame streams (`/frames`, `/stream/k`) never go through it, since their
  answer never ends: the shim makes `/frames` from `Bridge.frames`.
- A `js_api` method's return that comes back after its page was
  replaced (`load_html`: Go on, the board), such as a `matches`
  wait of up to 90 seconds, finds no callback on the new page.
  `late_replies` drops it, so pywebview's reply thread logs no
  JavascriptException; any other script's error still raises.
- Closing the window or quitting the app closes every form held for the
  student, so it asks first only while one is (`guard_close`): pywebview's
  `confirm_close`, with its question naming how many (`close_words`:
  "Quit WorkIt Auto Apply? Your 3 filled forms waiting for you will
  close."). The `closing` event sets `confirm_close` just before pywebview
  reads it; on a Mac the question's words are read before that event, so a
  thread sets them again each `CLOSE_GUARD_EVERY`. The count is
  `Dashboard.held`: each tile whose page is held (`again`), not submitted.
- `kill <pid>`, Ctrl-C in its terminal and a closed terminal (`QUITS`)
  close the window as its own close does (`closing`), so each `finally`
  stops the run's Workers' Chromes. Without it, Ctrl-C aborted the app
  inside Cocoa and SIGHUP ended it at once, and their Chromes stayed open
  (`docs/plain-workers/guide.md`, "Any exit"). A second one while it
  closes ends the app at once, after the atexit sweep stops the Chromes.
- On a Mac, pywebview's window list (`BrowserView.instances`) is a
  `SteadyWindows` (`steady_windows`, in `run`): its reads are snapshots. A
  quit (Cmd-Q, the Dock's Quit) reads each window's close question in
  turn, and with held forms that is a dialog whose run loop ran the
  `closing` thread's `window.destroy`. The window left the dict mid-read,
  and the app died with `<class 'RuntimeError'>: dictionary changed size
  during iteration` (run7, 2026-11-26). Test: `tests/test_app_window.py`.
- A link to `/...` opens through `Bridge.open`, which opens only a file
  a tile or History lists (`Dashboard.listed`). `sendBeacon('/closed')`
  does nothing: the window's own close ends the app.
- pywebview gives the page every public method and attribute of
  `Bridge`, nested ones too, and nothing whose name starts with `_`. Keep
  every reference the page must not call behind an underscore.
- What the window shows comes from one place, `Bridge._html`: the connect
  screen signed out (`sign_in_page`), first run (`first_run_page`) while
  `first_run.FirstRun.step()` isn't `READY`, else the student page
  (`Bridge._page`, `student_page`; see below). A window given no `start`
  (a Developer checkout's) keeps the developer page (`page`). A new screen
  before the student page is a screen of the student page, asked for by
  `window.APPLY_SCREEN` (KAN-934), and one branch in `main.tsx`; any other
  is a page of the student page, with its way in from the header.
- Sign-in (KAN-883, KAN-934): the student page draws the connect screen
  (`window/src/sign-in.tsx`) when `sign_in_page` sets
  `window.APPLY_SCREEN = "sign-in"`, with no token, since it makes no
  route call. **It is worded as connecting the app to the WorkIt account
  the student already has** (decided 2026-11-22): "Sign in" twice, then
  "Finish in your browser" on a button while "Create Account" still
  showed, read as steps that went nowhere. Connecting agrees to the terms
  (Terms and Privacy, below): no first-run screen asks for them. The browser's page uses the
  same word (`/app-sign-in`: "Connect WorkIt Auto Apply", the account it
  connects, a Connect button and one safety line), so a change of
  words changes both. Three states, each saying one thing:
  - **First:** "Connect your WorkIt account", what the app uses from
    WorkIt, **Connect in Browser**, the line on the terms, and "No WorkIt
    account yet? Create one".
  - **Waiting for the browser:** "Waiting for WorkIt…", a spinner and one
    way out, "Page didn't open? Open it again". No button to press, no
    Create one and no Cancel: the next step is in the browser (whose
    `/login` offers Create Account too), and the window goes on by itself.
  - **No link can arrive** (`Bridge.takes_link` false: not a Mac, a data
    folder in a temp folder; the app then opens the page with `code=1`,
    the only case the page shows an admin the code): "Paste your code" with its box and Connect,
    in the waiting state's place, since nothing else will come. Where the
    link can arrive, the screen never shows a code box: only WorkIt's
    admins are ever shown a code, and a box beside the spinner read as a
    step every student had to take.
  - **After Create one:** "Finish setting up on WorkIt" and Connect in
    Browser again with Back. A new account goes to onboarding first, and
    an email sign-up's confirm link can't carry `next`, so nothing comes
    back by itself; the screen waits on no link here.

  It wears the website's auth screens' look, the login redesign of
  2026-11-22 (`frontend/src/components/auth-frame.tsx`): a white page on
  the marketing pages' drafting grid, with a top row for the logo (the
  window's one bar, below: `--bar` tall, the logo past `--lights`), the
  grid's rails, a foot row with Privacy and Terms (opened in the default
  browser) and ink marks where lines meet; the form is the left half's
  column with no card, its heading in Plus Jakarta Sans and left aligned,
  centred on the half's height, level with the right half's middle rule
  (the website's column hangs from the top, since its forms grow as they
  fail; each state here is a whole screen).
  The right half is the home hero's four products two by two, as on the
  website (`window/src/pipeline.tsx` and `pipeline.css`, copies of
  `PipelineQuad` and its loop in `frontend/src/app/(landing)/`), with
  their fixed demo data written in the copy, the window's own logos
  (Brandfetch, then initials) and Phosphor's bolt for Auto Apply. The
  frame (`Frame` in `window/src/frame.tsx`), the cells and the logo
  (`window/src/workit-logo.tsx`) are copies: change each with the
  website's. **Its sizes are the website's, in px** (written when a rem
  here was 14px; they hold at 16px too), but for the top row, which is the
  window's bar.
  Its button is the marketing site's call to action (the auth screens'
  `AuthSubmit`: violet, an arrow tile whose arrow slides on hover), with
  an up-right arrow, since it opens the browser; only this screen has it,
  and the app's other screens keep `ui.tsx`'s `Button`. It has no email,
  password, Google or LinkedIn: Google refuses sign-in in an app's own web
  view, and the app never sees a password (D12). The website's own
  `/app-sign-in` page moves into the same frame once the login redesign
  merges.

  Connect in Browser calls `Bridge.sign_in`, which first readies the helper
  that takes the page's `workit-auto-apply://` link (`sign_in_link.ready`,
  then `clear` to forget an old link), then opens WorkIt's page. Create one
  calls `Bridge.sign_up`, the same with WorkIt's `/signup`
  (`workit.sign_up_page`), whose `next` is that page: an account that
  already exists comes back as Connect in Browser's does. While it waits
  the screen asks `Bridge.take_link` each second; once the helper has the
  link, `take_link` trades its code as a pasted one (`Bridge.trade`) and
  brings the window in front of the browser (`bring_forward`), signed in
  or saying why not. A trade the API refuses or fails is said in plain
  words ("WorkIt couldn't finish connecting"), with the host and status in
  the log, and needs a new sign-in: the code is spent at its first trade.
  `docs/workit.md` has the PKCE flow. The page waits for each bridge method wrapped, never
  `window.pywebview.api` itself: a promise settled with an object that
  answers `then` waits on it forever, and the page test's stand-in answers
  every name.
- **Terms and Privacy** (2026-11-29) holds the Privacy Notice, the
  license's whole text, and links to the Terms of Service, the Privacy
  Policy and the third-party notices: `TermsAndPrivacy` in
  `window/src/settings.tsx`, the one copy, which Settings shows and the
  connect screen opens. The connect screen says that connecting agrees to
  the terms, with one link that opens them in place, over the screen, with
  Back in the bar. The screen stays mounted under it, never a page of its
  own: a `load_html` would stop the sign-in's poll for its link. The
  Privacy Notice's words are `PRIVACY_NOTICE`, the one copy, from
  `Bridge.legal`. `Bridge.open_legal` opens only those pages. The Privacy
  Notice sums up `/privacy`'s WorkIt Auto Apply section and never promises
  more than it: the first-run screen it replaced said AI calls hold no
  self-identification answers and that the app never presses Submit, and
  neither was true.
- **Settings is a page of the student page** (`window/src/settings.tsx`,
  2026-11-29), like Applied and Answers: the window's header stays. The
  profile menu opens it. It was a page constant of
  its own that `load_html` put over the window, with its own style and
  Back, and it looked like another app. `Bridge.settings_state` gives all
  it shows, the Safety levels' words too; each change saves as it is made
  (`set_workers`, `set_safety_level`, `set_best_model`), and one that
  isn't kept goes back to what was. Add a setting there as a `Row` of a
  `Section`, and its value to `settings_state`.
- **One bar** (`apply/title_bar.py`, 2026-11-29). On a Mac the window has
  no title bar of its own: the page fills it, and the close, minimize and
  zoom buttons sit on the header's line. macOS's bar over the header said
  the app's name a second time. An empty toolbar in macOS's unified style
  moves the buttons down to a taller bar's line, and the header is as tall
  as puts its middle on that line (52 px). Measure it from the buttons,
  never from the title bar (`contentLayoutRect`): in the built app, linked
  with the macOS 26 SDK, that is 66 px with the buttons still centered at
  26, and the buttons sat above the header's words (2026-11-30). The
  toolbar's view is hidden: with that SDK it covers those 66 px and takes
  each press, so no tab answered. A Developer checkout's Python is linked
  with an older SDK and shows neither, so **check a change to the bar in
  the built app**. Set the toolbar, then its style: the other way round
  the buttons stay in the corner, with no error. A window in full screen
  has no such toolbar, which macOS would keep on screen over the header.
  `title_bar` tells each page where things are before it draws: `--bar`
  (the header's height, `h-(--bar)`, and what sticks under it) and
  `--lights` (where the header starts). Never write either as a number:
  they are measured from the window, since macOS lays its buttons out
  differently from one version to the next. WKWebView takes every press in the bar, so each page, sign-in
  and first run too, sends a press on an empty part of it to
  `Bridge.drag_window`, which has macOS move the window. macOS takes the
  rest of that press, so the page dispatches its click itself, or an open
  menu would stay open; and a press on the scroll bar, which runs through
  the bar, is left alone. A control in the
  bar that isn't a button, link or field joins `title_bar.TAKES_PRESSES`,
  or a press on it moves the window.
- **The profile menu** (`window/src/account.tsx`, 2026-11-29) is the last
  thing in the header, as on the website (`account-menu.tsx`): the
  student's photo or initials, which opens on their name and email,
  Open WorkIt, Settings and Sign Out. Settings has no tab in the header.
  Open WorkIt opens WorkIt's home in the student's own browser
  (`Bridge.open_workit`, 2026-11-30), where the rest of WorkIt is.
  `Bridge.account` gives the name and email (`WorkIt.account`, read once)
  and `Bridge.photo`, a call of its own so a slow photo never holds the
  name back, the photo as a `data:` URI. Never hand the page the photo's signed
  Supabase link: the window's own requests are not pinned, and
  `WorkIt.photo`'s go through `workit._send`, which is (D28), with no
  session on them. Without an answer from WorkIt the button shows a person
  and the menu still has its rows. **While a run goes, Sign Out is off,
  with the reason under it** (2026-11-30): Apply refuses it then
  (`Bridge.sign_out`). The menu asks `Bridge.status` as it opens, which
  knows of a run before its board does. A Sign Out that is refused anyway
  says why in the toast.
- **The top bar shows the Safety level** (`settings.tsx`'s `Mode`), with
  Settings' own list to change it and its info icon. The window keeps the
  settings once (`useSettings`), for the top bar and Settings alike, so the
  two never show different levels. It sits at the bar's end, beside the
  account; on the smallest window (900 px) the word Mode is for screen
  readers only.
- **The window has the website's sizes** (2026-11-30): a rem is 16px
  (`theme.css`), so a class copied from the website has its size here too.
  It was 14px, which made every size an eighth smaller: the website's 12px
  note came out 10.5px, and a 36px button 31.5px. Text with no class is
  `text-body` (14px), and that is what a sentence takes. `text-detail`
  (13px, the window's own) is a row's second line, and `text-note` (12px,
  the floor) a badge or a count in a card. A section's name is
  `text-subtitle`.
- **What can be pressed is a button's size, never a bare line of text**
  (2026-11-30): a row's own button is `Button size="sm"` (32px), words that
  read as a link are `tone="link"`, and a close or an info glyph is `GLYPH`
  (32px), all in `ui.tsx`. "Watch", "Report a problem" and "Show" were 14px
  tall, and a card's close 21px. Set a Button's height and text by its
  `size`, never by a class: `h-8` beside its `h-9` did nothing.
- **Skip to Content** (2026-11-30) is the page's first link. It shows
  only once Tab reaches it, and moves the focus past the top bar to the
  page (`main#content`). It moves the focus itself: the window's page has
  no address for `#content` to go to. While a form is open over the page,
  it is gone, as the rest is (`inert`).
- **The pages are on a left rail, as on the website** (2026-11-30, the
  user's call: tabs in the bar read as another app). `app.tsx`'s `Rail`
  copies the website's (`app-sidebar.tsx`, variant `rail`, and
  `seeker-sidebar.tsx`'s names and order): **Jobs, Auto Apply, Tracker,
  Answers**, and To-dos for a developer, each a 64px tile with a 24px icon
  over its 12px name. The current tile is `--color-rail-selected` with a
  brand-ink name, a hover `--color-rail-hover`; the icon is never filled.
  The rail's Phosphor icons get the website's thin outline (about 1.7px,
  its globals.css rule from KAN-365, which the window has nowhere else),
  and Auto Apply's is the website's rounded bolt (`LightningRoundedIcon`).
  Auto Apply's count (to-dos waiting) is the tile's description, never
  its name, so the tile is "Auto Apply" whatever waits. A tile pressed
  again stays on its page, as on the website; it went back to Find jobs
  as a tab. The rail is 88px, the width of the Mac's buttons, and sits
  under the bar, which stays the window's whole width (the one bar
  above). The bar holds the lockup, as a Mac app shows itself (the
  user's pick of seven, 2026-12-01): the app's icon (WorkIt's figure in
  white on violet), **Auto Apply** in Figtree, the face WorkIt's
  wordmark is drawn in, and under it "by" and WorkIt's logo. The product
  leads and the brand signs it: with the logo first and Auto Apply after
  it, beside it or past a hairline, it read as WorkIt's app on its Auto
  Apply page. Then Mode and the account. The
  bar's rule is an inset shadow: a border takes a pixel off the bar, and
  its content sat half a pixel above the Mac's buttons.
- `app.json` is written whole or not at all (`first_run._keep`, the one
  place that writes it): a level that can't be read is Balanced, so a file
  a full disk emptied put a Careful student on Balanced, which ticks
  arbitration agreements (found 2026-11-29).
- First run's steps and the app's settings (`app.json` in the data folder:
  the Safety level, the Screen Recording ask, the Worker
  count, which is Automatic, from the computer's memory, until Settings
  sets one: D24) are in
  `apply/first_run.py`, each check a callable that tests replace. The seed
  step (Set Up the Worker Extension) comes only when the Workers run on
  Google Chrome (`plain_chrome: chrome`, the default). With
  `plain_chrome: testing` or `APPLY_PLAIN_CHROME=testing`, Workers load the
  worker extension with `--load-extension`, so first run skips the step.
- The Safety level (`apply/safety.py`) is a select in Settings, Balanced
  until the student changes it. No first-run step asks it (2026-11-29).
  Its info icon opens what each level does: `safety.DIFFERENCES` and
  `ALWAYS`, which `tests/test_safety.py` plans on forms' real wordings, so
  a change to what a level or the Fill engine ticks or signs changes the
  words too. The screen it replaced said Careful leaves every
  acknowledgment to the student, and the plan ticks "I understand" and
  plain privacy consents at every level. The holds and the company and
  daily caps aren't named: this window holds every form till it is
  approved, and only `apply run` keeps the caps. In a Developer checkout
  the Submit row says Full auto's Auto-submit, and the choice
  is written to policies.yaml too (round trip, comments kept), since a
  `safety_level` there wins over app.json; the Student build reads only
  app.json and never auto-submits, whatever the level.
- First run's screens (KAN-934) are the student page's too
  (`window/src/first-run.tsx`, `first_run_page` sets
  `window.APPLY_SCREEN = "first-run"`), in the connect screen's frame
  (`window/src/frame.tsx`): the step's words and one main button on the
  left, and on the right one round glass chip (the site's `.glass-card`, its blur frosting the home tour's brand backdrop, `backdrop()` in the site's `features/catalog.ts`, which fills the half; copied, so change them with the site's; flat, since a blur inside a 3D turn drew nothing; no ground shadow) (`window/src/coin.tsx`)
  floating and tilting, its face
  the step's mark (Chrome, a monitor with a record dot), with
  "Step N of 3" under it; it pops in with the next mark as the step
  changes. The Chrome extension's step is Chrome's puzzle piece, but for
  `FirstRun.state`'s `developer` stage, where it is the Developer mode
  switch the student turns on, and its `check` stage, the piece with a
  check (a browser icon at the start read as no extension at all); the
  left shows only what to do now, by `stage`, and one waiting line; the
  setup's own lines (paths, timings) show under "Show details" only when
  the setup failed or waits on Try Again. On the folder stage the two ways to add the
  folder are two rows of the app's icon-row pattern with an "or" between
  them, never numbered (they are alternatives, not steps): drag it from the
  Finder window the setup opened, or Load unpacked and paste its path. The
  path shows `~` for the home folder and breaks only after a slash, with an
  icon-only Copy at its end that turns to a check (2026-11-30, the user's
  review: as one sentence with an "Or" they read as one long instruction,
  and boxed "Option 1/2" cards with a text Copy button read as heavy). The window is no secure page, so Copy goes through a text
  box and `execCommand`, as `live.tsx`'s copy does.
  The page asks `first_run` every
  1.5 s and calls `go_on` once the step is `ready`, showing "You're all set"
  till the Apply window loads. There is no mock: check either screen in
  the real window (`uv run apply app`), signed out for the connect screen.
- A run is `student.Runs.run` in a thread of the bridge's: one at a time,
  its own `Dashboard(serve=False)` shown while it goes, the queue's again
  after. A `SetupError` (no engine, a profile in use) is its one-line
  reason (`Bridge.status`).
- Remove All My Data deletes the data folder only when `build.STUDENT`:
  in a Developer checkout it says the folder is the developer's. It
  forgets each job-site password the keychain's account list names (and an
  older version's `tracker.json`, still there), the list, and the password
  chosen for new accounts first: once they go, nothing names them. Its
  button is red, and one press only opens a confirmation that lists what
  goes (the Worker windows and their sign-ins, the job-site passwords, the
  WorkIt sign-in, any open form) with Remove Everything and Cancel.
  It sends the writes still waiting for WorkIt first, while the student is
  signed in, since their queue goes with the folder. A submit WorkIt still
  can't take is named in the result (`first_run.UNSENT`), to mark applied
  on WorkIt by hand, and the window stays open on it instead of closing,
  with nothing else on its page (`REMOVED`): a line in Settings went at a
  click on another tab. The reason:
  with the queue gone, nothing else remembers it was sent, and the next
  Start could fill it again.
- Report a problem (Settings, and an Application's card with its id) is
  two calls: `review_report` builds the report and keeps it, the page
  shows its `parts`, and `send_report` sends that kept report, never the
  form's answers again. A changed answer hides Send Report till it is
  reviewed again. A card's `send_report` names its Application's id, and
  one whose kept report is about another (or about none, Settings') is
  refused: the window keeps one report, which another form's Review Report
  replaces. The log is masked with `app_window.PROFILE`, the
  profile's file: a folder masks nothing (`report.build` refuses it).
- A link to a new window (`target="_blank"`: a posting, History's
  Applications Tracker on WorkIt) opens in the default browser: pywebview
  does that itself. The app's windows pass `tracker_url` (`student.tracker_url`).
- The application to-do tracker (developer only, `docs/todo-tracker.md`): with `apply app --todos`, `run` starts
  its scan schedule and the bridge's `todos`, `scan_todos` and `mark_todo` answer; without it they refuse and the
  page shows no To-dos.
- `pywebview` is imported only in `app_window.run`, so the bridge and its
  tests need no window. `tests/test_app_window.py` (no browser, CI) and
  `tests/test_app_window_page.py` (the shim in Chromium, with Playwright
  in pywebview's place: it puts `window.pywebview` in after the page
  loads, as pywebview does, since `set_content` runs no init script).
  **Run `test_app_window_page.py` on a Mac after any change to the
  student page or a new bridge method:** CI never runs it. Its fake
  bridge answers any name it doesn't know with `{}`, so a new method that
  must answer a list breaks the page's script. KAN-882's Find jobs did
  that, and it moved the page's start from the queue: two tests failed
  unseen from 2026-11-16 to 2026-11-26. Give each new method its answer
  in the test, of the type the real `Bridge` returns.

## Rehearsal records

A Workday link is named from the Feed; one the Feed lacks is named by
Workday's job API, its legal entity trimmed to the company
(`workday.company_of`: "ASML US, LP. (US30)" is ASML). Unnamed, ASML's
Record was headed "# : " in a folder named `company-...`.

Every rehearsal outcome writes its Record (`rehearsals/<date>/`), a Handoff or
a failure too, not only a filled form. A step Workday won't leave keeps what
was planned and what each field showed up to there
(`WorkdayFiller.shown_so_far`); an outcome before any form opened keeps a
screenshot of the page it stopped on.

## The student page (`window/`, KAN-867)

The page WorkIt Auto Apply's window shows (design doc, W5). It is built
for a student, not from `dashboard_page.py`.

- **One screen, one pile.** Everything that waits on the student is a
  to-do: a sign-in, a question, an emailed code, a captcha, an answer to
  check, an Essay to approve, a form to finish or to submit. The window
  shows one at a time, most blocking first, with "1 of 4" and Skip for
  now. The card comes first, right under the headline, so the one thing
  to do is the first thing seen. Under it, when there is more than one,
  "Needs you" lists every to-do in one row each, forms ready to submit first, with what it asks and how long it has waited
  ("Ready to submit · 12 min", from the tile's `since` or the item's `at`);
  a row jumps to its card. Below it, "Still working on" lists only the jobs WorkIt is filling
  or checking, so no job shows twice. A job WorkIt hasn't counted the
  questions of yet (Apply counts them when a fill pauses or ends) or is
  checking has a bar that moves (`bar`), never a made-up share. Each one's
  Watch opens its form's live view.
- **The live view: Watch and Fix here** (`src/live.tsx`, KAN-855, back in the
  student page on 2026-11-29; the page that replaced the developer window on
  2026-11-15 had neither). It shows a form as its Chrome has it now, over the
  whole window: the page asks `Bridge.frames` for a newer screen of that one
  tile, again and again, while it is open. A form still filling, and one at
  a captcha (which takes no relayed click), is only watched. One held for
  the student is theirs to fix here (`view.fixes`): clicks, the wheel, keys,
  a paste, an accent's two keys, a `<select>`'s choices and files go to the
  page through `/input/<k>` as their own, in the order they came, and the
  form's own Submit is theirs to press. A hidden box over the form takes the
  keys, and a key of the window's own (Cmd+Q) never reaches the form
  (`live-view.ts`), nor does an input method's own Enter (`keyCode` 229): the
  Mac's WebKit sends it after the word is in, and it would submit the form.
  While a form is open, watched or fixed, no key is the card's behind it
  (`ui.pressed`) and Tab reaches nothing there (`inert`): a key typed over a
  watched form answered the question behind it, unseen. Copy goes by the box
  and `execCommand`: the app's page is no secure one, so it has no
  `navigator.clipboard`. Cut deletes only what it copied. Escape and Done
  leave. It is open by its job in `App`, never on a card: a new
  to-do that takes the card's place would close it under the student's hands.
  It goes back to watching as the form goes back to filling, and closes as
  the form is sent or stopped. Each to-do's button is Fix here first, then
  Open in Chrome; a sign-in's is Chrome first (its saved passwords, Google's
  page), a captcha's Chrome only. The Apply tab's pictures open it too; a captcha's
  opens to say so, with Open in Chrome. `_InProcess` gives `/input` the window's Origin: without it
  every press was refused in the app's window (2026-11-15 to 2026-11-29).
  **A form's tab comes forward before it takes a press** (`front`): a plain
  Worker that holds a form and fills the next has both as tabs, and only the
  one that shows has new frames. A press on an old picture would land on
  whatever the page has at that point now, its Submit even, so a press on a
  hidden tab only brings it forward (`PortFrames.input`). The live view sends
  `front` as it opens, and for each form being filled as it closes, and Open
  in Chrome sends it too (`Dashboard._to_front`): it opened on whichever form
  the Worker showed. A press or key there ends an Auto-submit countdown, so
  it never sends a form in the middle of a change.
- **Every page fills the window**, at one width (`App`'s `main`, 2026-11-29):
  the to-dos, Applied, Answers, Settings and Start were a narrow column
  before. A list of jobs is in a box with a line between its rows (`Rows`),
  which leads the eye from a company to its status, and Start's button stays
  small.
- **The run's count** (`runLine`) sits under the heading while a run goes:
  "3 of 10 done · 2 need you · 4 filling · 1 waiting". It counts this run's
  jobs only. Each "Still working on" row says "Filling · 6 min" (from the
  tile's `since`) and, when Apply's `doing` line is one `words.step` knows,
  its step: "Writing answers".
- **The Apply tab** (the most left one; `src/progress.tsx`,
  `view.inProgress`, 2026-11-29, In progress at first) lists every job the
  student has going. A job's title is its posting's link, opened in their
  own browser (`target="_blank"`; a web address only). **Needs You** is the
  forms waiting on the student, first, **Ready to Submit** those filled and
  checked, and **Filling Now** those being filled or checked, each a grid
  that shows every form's screen at once, about once a second each
  (`live.useScreens`): nine forms' full screens at the rate one is watched at
  are more than the window can draw. One held for the student has a purple
  edge. Every picture is one size, four across, fewer where the window is
  narrow. A picture is a button that opens its form large, to watch it
  or fix it there, and never takes a click for the form: at that size it
  could land on its Submit. The grid asks for screens while any of its
  sections has a form open (with **Ready to Submit** left out, a run whose
  forms were all ready showed "Opening the form…" in each for good), and for
  none while a form is open large or the window is hidden. **In the Queue** is the jobs a Start
  just took ("Starting…", `run.starting`, which the window has before the run
  has a board), then the run's jobs not started ("Waiting to start"), then those that wait for the run to end
  ("Starts when this run ends"), then the rest of their Auto Apply queue on
  WorkIt ("In your WorkIt queue"), which is read once as the page opens and
  doesn't start by itself. A queued job this run has had is told by its
  `jobKey`, in any form of its link, so it shows once. A section with
  nothing in it is not shown, and with nothing at all the page is one
  sentence that says so, with a link to Find jobs.
  Apply says why a run couldn't start (`status.said`), and links to the
  jobs that didn't go through.
- **The main page is Find jobs** (`App`'s `main`, 2026-11-30; home was):
  the window opens on it, and its logo and a tab pressed again go back to
  it. While a run goes it opens on Apply, since the window's page is loaded
  again as a run starts and ends. A window that can't read the student's
  matches opens on Apply. Home, with the to-do cards, is a click from its
  jobs: a Needs You tile on Apply ("Answer", "Review and submit", "See what
  it needs", `Listed.opens`), or a card in Find jobs.
- **Notifications and the Dock badge.** While the window is behind, a
  macOS notification titled "WorkIt Auto Apply" names each form newly
  waiting and what it asks ("Amazon: sign in needed", "Stripe: ready to
  submit"), at most one a minute (`Dashboard._tell`). The Dock icon's badge
  (`app_window.badge`, through pyobjc on a Mac) is the number of to-dos
  (`dashboard.todo_count`), and clears when the run ends.
- **A checkout's name and icon.** `apply app` from a Developer checkout
  runs as Python, so the Dock showed Python's blank-page icon and the menu
  bar said "Python". `app_window.look_like_the_app` sets WorkIt's logo
  (`assets/app-icon.png`, the built app's icon) as the Dock icon and
  "WorkIt Auto Apply" as the menu bar's name, before the window starts. The
  built app's bundle gives both itself, so the Student build skips it.
- **The heading** (`headline`) counts the questions waiting, not the jobs
  that ask them, and with only stopped jobs left it says how many didn't go
  through. Apply's own lines (a route's refusal, an app method's error,
  `Bridge.status`) reach the page in its own words (`src/words.ts`, `said`);
  a line it doesn't know passes as it is unless it has a developer word.
- **Applied** (`appliedJobs`) is this run's submitted jobs, then what the
  student applied to on WorkIt before (`Bridge.applied`:
  `GET /applicants/{id}/applications?stage=applied`), each once by its link,
  form address, or company and role, latest applied first: this run's by
  when each was sent, WorkIt's by `applied_at`. A job of this run with no
  logo sources takes WorkIt's for the same job, so a link nothing named
  still shows its company's logo once WorkIt has one. Its button is on the
  start screen too.
  - **It is the website's Tracker table** (`src/tracker.tsx`, 2026-11-30;
    a box of rows with an inline Report a problem before): a search (role
    or company), Sort (Date Applied, or Company A to Z: `appliedRows`),
    then one table of Job (logo, role over company), Status, Date Applied
    and a ⋯ menu. Sort is Find jobs' own control (`find-filters.tsx`'s
    `Facet`), so the two pages' Sorts never differ. Date Applied is the
    job's `since`: when this run sent it, or WorkIt's `applied_at`
    (`appliedDay`, "Nov 15", the year only when it isn't this one); none is
    a dash. While WorkIt's list comes, the table shows grey rows in the
    rows' shape; a read that fails shows Try Again, as a page of its own
    with no rows and as a line over this run's rows. Nothing applied to
    says so, with Find Jobs.
  - **The ⋯ menu holds every action a row had**: Open on WorkIt (the
    Tracker searched for the company, `?q=`: the window has no WorkIt id
    for an application) and Report a problem, which opens its form in a
    row of its own under the job. The toolbar's Open on WorkIt opens the
    whole Tracker. Both are `target="_blank"` links to `tracker_url`, from
    `/state`'s `context`; a window with none shows neither.
  - **Left out, since the bridge doesn't give it:** the stage (every row is
    Applied; the window can't move a stage), notes, filters, and a row that
    opens the application's own page on WorkIt.
- **Answers is the website's Application Info** (W11, KAN-957, 2026-11-29;
  `src/answers.tsx`, `src/profile.tsx`, `src/answer-card.tsx`): a menu
  beside one part at a time, each part the website's white cards (a glyph on
  a grey tile, a title over a line, glyph buttons). It was one 600px column
  of headings and rules with no cards, which the user found hard to read. A
  change to the website's cards (`../../frontend/docs/screens.md`) goes into
  these too. The menu's names and glyphs are the website's where it has the
  part; a part with nothing to show is left out.
  - **The Answer Bank part stays mounted, only hidden**, so an answer being
    edited survives a look at another part. The other parts only read.
  - **One read** (`Bridge.bank`, `GET /answers`), with Try Again when it
    fails or when the bank or the profile hasn't come from WorkIt. Each
    change goes through the Answers tab's routes (`Bridge.changeBank`,
    `POST /answers/bank/{save,add,review,delete}`), which wait for WorkIt's
    reply and answer the new view. A save WorkIt's rule keeps out says the
    rule's reason (`words.ts` keeps it, where every other "Not saved" line
    reads "Your answer wasn't saved"). Remove's toast has Undo for the
    student's own answer only: a draft is drafted again by the next form.
  - **Your Needs You Answers** is the part's second card, with Edit and
    Remove (`Bridge.changeAnswered`, `POST /answers/answered/{save,delete}`;
    Remove sends `remove_answered`, so the next form asks again), the same
    rows as the website's Answers From WorkIt Auto Apply. Shown only once it
    holds something, as there.
  - **The profile WorkIt gave is read only** (`src/facts.ts`): `CARDS` says
    which card, group and label each fact has, as the website names them. A
    fact no line names still shows, on its section's card (Application
    Answers for a section no card owns), by its key in words, so nothing
    that fills forms is hidden. **A new key in the API's
    `services/engine_profile.py` gets its line here.** A list of records
    (jobs, past schools) comes with each record's own pairs
    (`answers_tab._flat`) and is drawn a row each, never as one run of text.
    Self-Identification stays hidden until Show, as on the website. Stock
    answers and the style card follow the files. All of it changes on the
    website, which the next Start reads; the page reads the profile from
    WorkIt the first time it opens before any Start (`AnswersTab(read=)`,
    `student.read_profile`).
- **Find jobs is the website's Jobs page** (KAN-882, KAN-957, 2026-11-29;
  `src/find.tsx`, `src/find-filters.tsx`, `src/find-view.ts`). When the
  window has `Bridge.matches`, the start screen is Find jobs: every job
  the website lists, 50 a page (`MATCHES`, its `PAGE_SIZE`) with Load More
  Jobs, in its two orders (Best Match, Newest), under its search (asked
  half a second after the last key, and not again for the same words), its
  filter row and its All Filters panel, on its cards. It read
  `auto-apply/matches` until then, which has no pages: 30 jobs, and none
  below a score of 74. **Now it reads the routes the website reads**:
  `GET /jobs/recommended/{id}` (Best Match, whose scored list WorkIt keeps
  between pages), `GET /jobs` (Newest, and Best Match with nothing to score
  against, which says to add experience on WorkIt), `GET /jobs/locations`
  and `/jobs/facets` (`filter_options`: what Location, Role and Start Date
  offer), `GET /jobs/count` (`count_matches`: Show 4,321 Jobs) and the
  student's preferences (`saved_filters`: the filters it opens with).
  `find-view.ts` ports the website's `filter-query.ts`, `format.ts` and
  `lib/match.ts`: **a change there changes both** (its match bands were
  an old copy, Excellent from 85, until this).
  - **Best Match ends at the jobs WorkIt scored** (the API's `CANDIDATES`,
    500), as on the website. The end of that list offers Newest, which
    goes on through every job.
  - **It opens on the jobs Auto Apply fills** (`NO_FILTERS`, the website's
    Auto Apply Supported, off there). Taken off in All Filters, the list is
    the website's whole one; a job Auto Apply can't fill has Apply Now, a
    link to its posting, and is never picked. Clear puts it back on.
  - **A card has the website's controls** (2026-12-01, the user's call: a
    card that looked like the website's but acted otherwise read as
    broken). At its top right Save (the bookmark: `Bridge.save_job`, POST
    or DELETE `/jobs/{id}/saved`, as the website's) and ⋯ with View on
    WorkIt and Share (the job's link copied, with a toast: the window has
    no share sheet); at its foot Tailor My
    Resume, which opens Tailor on WorkIt in the student's browser, and the
    website's split Auto Apply button: Auto Apply picks the job for this
    window's run (Added once picked), and its arrow has Apply Manually, the
    posting in the student's browser. **What still differs:** Auto Apply
    picks for the pick bar's Start applying, not the WorkIt queue; the
    title and View on WorkIt open the job's page on WorkIt (`page`), which
    has Scout. A Save WorkIt refuses goes back, with a line that says so.
    The controls are drawn once (`jobs-ui.tsx`) for both views.
  - **Card View and Split View, as the website's** (2026-12-01, the
    user's call; `find.tsx`'s `ViewSwitch`, `job-view.tsx`). The search
    row ends in the website's switch: two glyphs on its segmented track,
    named by their tooltips, Card View (rows) and Split View (a sidebar).
    The search is the website's 320px at most. The choice is kept on this
    computer (`localStorage` `workit-jobs-view`, the website's cookie
    name, `find-view.ts`'s `readView`), read in a `try`: storage that
    throws opens Card View. Split View is the website's frame
    (`jobs-rail.tsx`): the header over one edged panel to the window's
    foot, the list of compact cards down its left (20rem to 34rem, what
    the job's 48rem leaves) and the open job's page beside it, each pane
    scrolling on its own; the list's first job is open until another is
    pressed. The open card is edged in brand over its tint, the others in
    `border-surface`. A job's page reads `Bridge.job` (`GET /jobs/{id}`,
    `/requirements`, `/company`, the website's job page's reads; the id
    checked before it goes in the path, a refusal in plain words) once,
    and keeps it while the page is loaded. It has the website's bar (the
    tabs Overview and Company, Tailor My Resume, the split Auto Apply
    button), its header (logo, company and age, Save, ⋯,
    the title, the six facts, the match tile with its reasons), Key
    Requirements with Hide, and the description in its sections
    (`posting.ts`, a copy of `description.tsx`'s and
    `key-requirements.tsx`'s rules). Auto Apply there picks the job for
    this window's run, as a card's does; a run's stage shows on the
    compact card and in the page's bar, with its button to the to-do.
    **Two panes need 984px of window** (`TWO_PANES`): the website's
    `@4xl/main` is 56rem of its column, and the window's column is the
    window less its 88px rail. It is a media query, not a container one:
    a container's containment made the column the containing block of the
    pick bar, which is fixed to the window. Narrower (the 900px smallest
    window), Split View is the list alone in one white card, and a job
    opens by itself with Back, which goes back to where the list was. At
    the default 1280px the list is 376px, so each compact card shows its
    ring alone under Save (the website's below 26rem of card). **The frame
    is held to the height under the window's bar, and each pane's height
    comes from `absolute inset-0`**, never a flex basis of 0 in a column:
    WebKit, which draws the app, gave such a child no height (All
    Filters, 2026-12-01). With no page foot under it, the AI usage bar is
    hidden while two panes show (`data-fills-window`, app.tsx's `Limit`);
    it shows on every other page and in Card View. **What differs from the
    website:** no Ask Scout or I Already Applied (WorkIt has them);
    a Card View card still opens its job on WorkIt, as before, since only
    Split View has a job page here.
  - `Bridge.matches` passes on only the Jobs page's own filters
    (`MATCH_FILTERS`), and no more values of one than its route takes
    (`MATCH_MOST`: 13 start seasons, where it takes 12, refused the list), gives each job as the queue names one with its
    card's facts (`MATCH_FACTS`), and keeps each one's logo by its link, as
    `Bridge.queue` does. A refusal other than an empty bank's 404 or a
    company account's 403 is an error with Try Again, never an empty list,
    in words with no route or status in them.
  - **The last list is kept** in memory (`kept` in `find.tsx`), with its
    pages, filters, order, picks and hidden jobs, so coming back from
    another page shows it as it was with no read. It ages after 60 minutes
    (`FRESH_FOR`, the website's `LIST_FRESH_FOR`: the two change together),
    checked as the student comes back or changes a filter, since jobs close.
    **A run that starts or ends loads the window's page again**
    (`Bridge.show_board`), which reads the list anew; the Bridge keeps the
    filters, order, picks and hidden jobs over it (`keep_find`,
    `find_kept`), in memory, till another sign-in. A run that has its board
    takes its own jobs out of the picks (`_unpick`); one that couldn't
    start leaves them, to try again. One list, not one
    for each filter: those only grew. A list of newest jobs shown for
    want of experiences (`emptyBank`) is never kept, and is read again as
    the student comes back to the window: told to add them on WorkIt, they
    still saw the notice for the hour. A hidden job comes back with Show
    the job you hid, under the list. Its name (`listKey`) leaves out an
    empty filter and the order picks were made in.
  - **A card follows its job through the run** (`inRun`, `Stage`,
    2026-11-29; it said only "In progress"): Waiting to start (or Starts
    when this run ends), Filling it out (or the step `words.step` knows:
    "Writing answers"), Checking the answers, then Filled, ready to submit,
    over a bar of four parts (`STEPS`). One that waits on the student says
    what it asks, in the Apply tab's words, and its button opens that to-do
    on home. A job is told by the link the run was given or its form's
    address, in any form of it (`jobKey`, as `workit.job_key`). One that failed says Didn't go through, with See why, and is
    not offered again while the run goes: the run takes no posting twice
    (`posted` in `rehearsal.py`), so an add did nothing and the toast said
    "Added 1 job". Its Try again is on home.
  - **Add to this run stays on Find jobs** (2026-11-29; it went home). The
    jobs sent say Starting until the run shows their stage, and only they
    are unpicked: a job picked while it says "Adding…" stays picked.
  - **A job that is over leaves the list at once**: sent, already applied to,
    or found taken down. WorkIt leaves an applied one out of every list read
    later; one whose applied write still waits for WorkIt
    (`workit.waiting_writes`) is told by `Match.applied`, so it never comes
    back as new.
  - **What the student does to a job on WorkIt changes the list too.** A job
    saved or applied to on WorkIt leaves too, and a queued, Needs you or
    Skipped one says so: `Bridge.stages` reads every application's stage as
    Find jobs opens, and again when the student comes back from a link of
    it (View Job), the one time they were away changing it. The run's own
    stage shows before WorkIt's mark. The old route
    left out every job with an application; the website's leaves out only
    the saved and applied ones, so a form that waits for the student looked
    new (2026-11-29).
  - **The next page skips no job** (`nextPage`): it starts one earlier for
    each job known to have left, and 10 earlier again (`OVERLAP`) for those
    that closed, and a job already shown is not added again.
  - **Add my top 5 takes each company and title once** (`topPicks`), no
    job WorkIt has already, and five in all: a second press adds no more. The website's list holds one posting per office
    (34 of 500 internships on 2026-11-29 repeat one), and a top 5 of one
    role was five applications to it.
  - **A job system WorkIt turned off** (KAN-467) is not offered to Auto
    Apply: `Bridge.matches` reads `GET /extension/config` with each list's
    first page, and tells its jobs by `link_pattern`, WorkIt's own. An API
    from before it names none.
  - **A filter's list closes at a click outside it, once the click is done**
    (`useAway`). Closed on lost focus or as the mouse went down, it took the
    row or chip being pressed from under it, so All Filters' places, roles
    and dates couldn't be ticked by their words. WorkIt's own lists
    (`filter_options`) are read once while the page is loaded; a read that
    fails offers Try Again, in the row and in All Filters.
  - **Each card is drawn again only when its own job changes** (`memo`): the
    window's state comes each second, over every page loaded.
  - **While the first page is read, four cards in a job card's shape
    hold its place** (`CardsSkeleton`, 2026-11-30): its logo tile, its
    lines, its facts, its buttons and its match ring, so the list lands
    where they were (Split View: `RailSkeleton`, the compact card's
    shape). Three plain grey boxes stood there before. **No status row
    sits over the list** (2026-12-01): a 36px row ("Finding jobs that fit
    you…", and the two pick shortcuts) stayed after the list loaded and,
    with the shortcuts off, left a gap over the first card. Now, as on the
    website (`still-loading.tsx`), a wait past 5 seconds adds one sentence
    over the skeleton, in a live region (`StillLoading`). **A filter,
    sort or search change keeps the cards in place, dimmed and not
    pressable,** till the new list comes (the website's `PendingFeed`),
    rather than jumping to a skeleton.
  - **On a narrow window the filter row loses facets, not lines**
    (`STEPS` in `find-filters.tsx`, 2026-11-30): Job Type goes first, then
    Workplace, Role and Location, each at the row width it needs, measured
    in the window's type with room for Clear. The row stays one line, and
    All Filters still has every facet. A longer label moves the widths. The
    smallest window (900 px) shows all four.
  - **A job in more than one place shows the first, then "+2 more"**
    (`Places`, 2026-11-30). A rest of the mouse on it, a press or Enter
    opens every place in a small list; a press outside or Escape closes it.
    A press on it never picks the card. It showed all places only in a
    tooltip before.
  - **An empty experience bank is a card with two buttons** (`BankPrompt`,
    2026-11-30) over the newest jobs: Upload a Resume and Add What You Did
    open WorkIt's Resumes and Experiences pages in the student's own browser
    (`Bridge.open_workit`, which opens only `home`, `resumes` and
    `experiences`). Back in the window, the list is read again (`emptyBank`
    above). It was one line that said to add experiences on WorkIt, with
    no way there.
  - A card's click or Add to Auto Apply picks it, Add my top 5 picks the
    first five, and Start applying runs the picked links through
    `Bridge.start`, as ticked queued jobs run. Find jobs stays in the
    header during a run (`findsJobs`): a run started by `apply app
    <link>...` lasts till its last form closes, and Find jobs was out of
    reach all that time (2026-11-26). There its button says Add to this
    run, and `Bridge.start` hands the picks into the run going
    (`Bridge._join`, `Dashboard.into`), as links sent in go; a run that
    takes no new links keeps them for the next run. The queue's link is
    hidden then: the queue starts runs. **Not Interested is off**, as on
    the website (`jobs-ui.tsx`'s `NOT_INTERESTED_LIVE`, the website's
    `not-interested-button.tsx`, 2026-12-01): WorkIt stores nothing for it
    yet, and the window's own hid a card on this page only. Its hiding
    stays (a list kept from before still hides its jobs); turn the two
    switches on together. The search and filter header draws a hairline
    once the list scrolls under it, as the website's `feed-header.tsx`.
    "Paste a Link or Use Your Queue" opens the queue screen, and the rail's
    Jobs comes back. **It and Add My Top 5 are off for now** (`find.tsx`'s
    `PICK_SHORTCUTS`, 2026-12-01, the user's call): neither matched the
    website's Jobs page, which has no such buttons. Turned back on, they
    sit at the search row's end, before the view switch. The queue screen and
    `topPicks` stay; the queue screen is reached only by a window with no
    `matches` meanwhile. Two page tests wait on them (a skip and a note in
    `test_app_window_page.py`). A window with no `matches` keeps Add jobs and the
    queue screen.
- **Add jobs (decided, stories 33 and 41).** The header's Add jobs shows
  whenever no run is going (`addsJobs`) and is hidden during a run, because
  `Bridge.start` refuses a second run. The caught-up card has Add jobs too,
  which goes back to the queue screen (with Back to your applications).
  Pressed, the queue screen's Start reads "Starting…" in place, as Find
  jobs' does, until the run's board shows or `notStarted` says why it
  didn't start.
- **The Submit card** (`checks`) lists only what Apply says it did:
  "Checked against your WorkIt profile" when `verified`, and "Resume
  attached" when a file the form was given answers its resume question
  (`files`' label). **No AI answer goes on a form unsaid** (2026-11-26):
  under the checks, with an info mark and never a green check, `aiReview`
  says how many answers the AI wrote on it, above What we filled and that each has a mark beside
  it on the form (the tile's `written`, `regenerate.form_of`: its essays,
  its drafts and an Answer bank draft not reviewed yet). The mark is the
  form's "↻ AI wrote this · Add context and regenerate" button
  (`held-forms.md`). An Essay fact's card says its answer is for that
  application's essay only (`reuse`).
- **What we filled** (the Submit and Check cards, `filledIn`): every
  answer the form was filled with, from the tile's `answers`
  (`worker._Planned.listed`), each with where it came from (Your
  profile, Your saved answer, Written by WorkIt). The ones worth a
  glance come first and are marked, in this order: what WorkIt wrote,
  work authorization and sponsorship, demographics, school and
  graduation, pay, the files attached (`worker.topic`); the rest are
  behind "Show the other N answers". An answer longer than 220
  characters is cut at a word with Show more (`clip`). `listed` never
  holds a secret (`records.SECRET`: a job-site password Apply made) or
  a file's path, only its name, and it reaches the page only through
  `/state`. When the Pre-submit review changed answers after checking
  (the tile's `fixed`, from `_Planned.fix`), the card says "We changed
  N answers after checking" with each "question: old → new"
  (`changes`).
- **The Check card** (`toCheck`) lists every flag verifying says needs
  the student, each with its question, in WorkIt's words (`flagged`).
  With no flags it lists each part of the form's reason in the same
  words, never "Something went wrong" for a reason that names the
  Pre-submit review; with no part left, "One answer doesn't match your
  WorkIt profile." Then "Fix it in the form, then press Submit there." Like every card, it has no
  Submit of its own: Apply never submits.
- **Open cover letter / Open resume.** A flag on the Check card, or a
  file answer in What we filled, that names a file the form was given
  (by its question or name, else "cover letter" or "resume" of a file
  that is one: `fileIn`) gets a link that opens that very file in the
  computer's own viewer (`openLabel` names it). The link is the tile's
  `/file/<k>/<i>`, or `/file/item/<id>/<i>` for an ended Application
  Apply keeps (`view`'s `files`), so the shim hands it to `Bridge.open`,
  which opens only a file the tile or item lists. A live item's
  `live-<k>` id names no file, so it gets none.
- **Handing back.** Each to-do card says how the student hands the form
  back (`HANDOFF` in `view.ts`): sign in yourself in the window that
  opens; check your email for the code and type it (Apply reads no email);
  finish the captcha check (Apply never solves one); fix a flagged answer
  and press Submit there. A handoff whose reason names the fields a
  Workday step won't leave (`wantedFields`, from its "Error-<field> The
  field ..." lines) lists them and says to press Next there. Once the
  student presses Open in Chrome on a card, it says "Waiting for you in
  Chrome…":
  Apply tells the page nothing of Chrome's focus, so this is only what the
  page itself knows.
- **A card's press says what it does, and where it failed** (`usePress` in
  `src/cards.tsx`, 2026-11-30, from the earlier redesign's cards). While a
  press runs, its button says so ("Saving…", "Skipping…", "Attaching…",
  "Cancelling…", "Closing…"; Submit and the emailed code say it in their
  status line) and the card's other buttons wait. A refusal (Apply's or
  WorkIt's words, through `said`) shows under the buttons that made it
  (`role="alert"`), where the eye already is, never only in the toast at
  the window's foot. One that comes back after its card has gone goes to
  the toast, so none is lost.
- **The focus follows the work** (`FocusFollows`). Home notes whether the
  focus is in the to-do card, by where it lands (`focusin`), never by a
  blur: WKWebView fires none for a button removed with its step. When a
  step ends (an answer saved, a to-do skipped or done) and the focus has
  fallen to the page, the next step's title takes it, so a keyboard user
  goes on from there and not from the top. A text box that takes the focus
  by itself (`autoFocus`) keeps it.
- **Google Chrome missing** (`chromeMissing`, `ChromeNotice` in
  `src/ui.tsx`). A run refused or stopped because Chrome isn't installed
  says so in a warning notice with Download Chrome, which opens Google's
  page in the student's own browser: on the queue screen, on Find jobs and
  on the Apply tab. Any other refusal stays a line. The earlier redesign
  also had notices for written questions waiting and for closed postings
  in the queue; they are not here, since `Bridge.queue` lists only open
  postings and counts no questions.
- **Empty and waiting states.** Start shows a one-time, dismissible "How
  it works" strip (remembered in the page's local storage only). When
  nothing is left to do, the home page says how many applications this
  run submitted (`submittedLine`, not the student's earlier ones from
  WorkIt) with a link to Applied. Watch's blank screen says "It can take a
  minute the first time."
- **The Approve card stays (decided, stories 16 and 17)**,
  though no Hold reaches a Student run yet: a rehearsal maps Held to ready.
- **Didn't go through (KAN-873).** A failed or skipped job (not eligible,
  closed, already applied, paused, an employer's limit) is listed with its
  reason (`reason`: `verdict()`'s label, without "Skipped:" and with no
  developer words). Try again shows only where Apply still holds the
  job's page (the tile's `again`, `askable` or `refill`): it posts
  `/fill-again` for that tile, and the job moves back to "Still working
  on" as the form fills anew. A job whose Worker moved on, one never
  opened (already applied) and one paused have none. Every row says what
  to do (`stopOf`, `stopActions`): a closed posting ("This job was taken
  down. Nothing to do.") and an already applied one ("You already
  applied. Nothing to do.") offer nothing; any other failure reads "We
  couldn't finish filling this one." and never shows the raw error (a
  timeout, `PortTimeoutError: ...`), with Try again, "Open the form and
  finish it yourself" while its page is held, and "Apply on the company's
  site", which calls `Bridge.open_posting` (opens only a posting this run
  lists, in the student's own browser).
- **Today's AI Usage (KAN-837).** At the foot of every page, a bar shows the
  share of today's Usage cap used ("66% used · resets at 7:00 PM"), like
  Claude's usage bar, never a token count, which means nothing to a
  student. The window reads `usage` (`GET /apply-app/usage`) each minute,
  and again each time a form leaves "Still working on", so the bar moves on
  by what that form used. A failed reading keeps the last one, and an older
  reading that arrives late never moves the bar back. The share is rounded
  down: rounded, 79,700 of 80,000 read "100% used" while forms still
  filled. From 80% the bar turns amber and says "You're
  close to today's limit." At the cap forms fill on without AI
  (`ask-model.md`), and the Apply tab alone says so, over its lists
  (`view.aiUp`): "Your AI usage is up. Form answers are not checked or
  filled by AI, you should review them for accuracy." It stays, the usage
  reset since, while a form filled so (`no_ai`) waits on the student. A
  developer's run that waits at Claude's own limit
  (`rehearsal._after_the_limit`: its `paused_until` makes `run.paused`) has
  a banner on every page that says when it starts again; one refused
  mid-drive (Claude fill) reads "Stopped at today's limit. Try again once it
  resets", from UsageLimitHit's "Usage limit reached".
- **Stop and Remove, one application at a time** (KAN-957, 2026-11-29;
  KAN-874's Stop applying in the header, for the whole run, until then).
  On the Apply tab, each application whose form is open has Stop
  (`view.openForm`: filling, being checked, at a captcha, or held), asked
  once more before it posts `/let-go`, as Not applying to this one does. A
  form being submitted has none, and `/let-go` refuses it: Apply's press
  (Approve and submit, Auto-submit's, an emailed code: `submitting`,
  `coding`) and the student's own (`sending`). `hold()` asks for no Stop
  from a Submit's press until the job site confirms it, CONFIRM_S passes or
  the form shows its own errors: closed in between, an application that went
  in was kept nowhere, and filled and sent again (the review of KAN-957).
  One never confirmed may have gone in (`maybe_sent`): the window asks in
  those words, and the closed form stays on the open-forms list as `sent`
  with `let_go`, which the already-applied check reads for a week
  (`already_applied.MAYBE_FOR`). A held form closes at once. One still filling
  leaves the window at once and ends at its next step (`stuck.check`,
  asked as the fill says what it does, before each Fill engine call, each
  field and Next of the generic Filler, each of Claude fill's sessions, and
  before and after each captcha wait; `tests/test_stop_one.py`): a press or an AI call under way is
  never cut short, and nothing after it is made. It ends by `stuck.LetGo`, a
  BaseException, so no step's recovery takes it for a failed field;
  `_rehearse` keeps no Record and files no Repair of it, and `hold()` lets
  its page go before it lifts any guard. Each job waiting to start
  (`run.waiting`, named as the queue named it; a link sent in or pasted as
  `apply.queued_names` names it, else by its site) has Remove, there and
  under "Still working on", which posts `/remove` with its link: the run
  drops it before its turn (`rehearse`'s remove), and refuses one that
  started already. Both routes take only the window's token. A run ends
  once each of its jobs is sent, stopped or removed. A posting stopped in
  a run joins that run no more (`into` refuses it, so it waits for the next
  one), and shows in no list while that run goes (`View.over`). A form still
  filling is taken only from a rehearsal's board: a live run looks for no
  Stop, and would send it.
- **A job paused at a developer's usage limit hears Remove and Stop**
  (`_after_the_limit`'s `ended`; the Usage cap's wait too, till 2026-11-30):
  it slept to the reset, so a run whose last
  waiting job was removed at the cap went on for hours and took no other
  job (live, 2026-11-29).
- **A job the run can't take waits for it to end, in sight** (`run.later`,
  `Dashboard.later`, 2026-11-29). A run of CDP Workers takes no new link, so
  a job added during it goes into `Bridge._waiting` and starts the next run.
  The Apply tab lists it ("Starts when this run ends") with its Remove, and
  Find jobs says which picks joined the run and which wait
  (`joinedWords`, from Start's `{added, later}`). The whole run's stop
  clears the list at the press, so a Start pressed after it, while the run
  ends, stays. Before, such a job was nowhere in the window, Start said
  "Added", Remove was refused, and it started by itself.
- **The whole run's stop is a developer's** (`apply window stop`, `/stop`):
  no job waiting starts, each held page is let go unsubmitted, a fill under
  way ends on its own (a rehearsal never submits) or when the run's Workers
  close, `on_done` still runs, and `app_window.Bridge` shows the queue
  again. `--new-only` (`{"new_only": true}`) keeps every held page open and
  takes no new link. Quitting the app stops a run too.
- **At most five forms wait, and every Worker fills.** Each open form is
  a browser window, so a rehearsal opens at most `rehearsal.OPEN_FORMS`
  (5) forms waiting on the student plus one filling in each Worker: with
  four Workers, nine at once. The forms waiting never take a Worker's
  turn, so while jobs are queued every Worker fills one until all the
  places hold forms waiting on the student. A job takes
  a slot before its form opens and gives it back when its page closes
  (sent, let go, or its window closed). A form gives it back at once,
  with its tab still open, when it is sent, when the student presses Not
  applying to this one, and when Apply pressed its Submit but the job
  site never confirmed it (that Handoff waits on no Worker). A job that
  ends with no page left (failed, already applied, ruled out with its
  page gone) gives it back too, and every path gives it back once only
  (`rehearsal._Slot`); Fill it anyway takes one again before it fills
  (`tests/test_open_slots.py`). The run says the cap
  (`run.open_forms`, every place: `OPEN_FORMS` plus the Workers); while nothing fills, jobs wait and the to-dos fill
  every slot, "Still working on" says the next starts when the student
  submits, lets go of, or closes one (`view`'s `full`). Start together is
  not capped.
- **A Worker whose Chrome goes mid-fill** (`WorkerGone`). Apply starts
  that Worker's Chrome again on the same profile (`PlainSite.relaunch`)
  and fills the job anew there, once; a second WorkerGone fails the job.
  If Chrome won't start again, Apply retires the Worker and moves the job,
  and every later one, to another Worker this run fills in. A link sent
  in for a retired or closed Worker goes to a running one instead, so no
  job waits on a dead Chrome (`tests/test_open_slots.py`).
- **Auto-submit** (ADR 0006, `apply.auto_submit`). With `auto_submit: true`
  in a Developer checkout's policies.yaml (off by default; the Student build
  reads no policies.yaml), a held form that needs nobody counts down ten
  minutes and then is pressed as Approve and submit presses it. Its Review
  card shows "We'll submit this in 9:42 unless you cancel." with Cancel
  (`POST /auto-cancel`) and Submit now, and a notification says it is
  coming ("Open Auto Apply to cancel": macOS notifications from osascript
  carry no buttons, so Cancel lives in the window). A form needs nobody
  when it passed the Pre-submit check with no flags, no Missing fact, no
  legal hold and no reason to hold it (so never in the Calibration run);
  has no Essay, in a text box or as a file; never paused (a sign-in,
  captcha or code); names its company, and it isn't a Target company; is
  on a job system that emails no code after Submit (Greenhouse does); had
  no Employer account made for it today; and is on a job system Apply has
  submitted to before ("other", any careers site Apply doesn't know, never
  counts). Any other form's card says why it waits ("Waiting for you: it
  has an Essay."). Any answer Apply changes on the page during the wait
  (from the window, Ask Claude or a regenerate) ends the countdown, and a
  Cancel that lands as the wait runs out either stops the press or is
  refused, never both (`Dashboard.auto_go`).
- **Review card, Approve and submit** (ADR 0006). A form ready to submit
  is a Review card: what was checked, what the Pre-submit review changed,
  the answers worth a look (Essays, work authorization, demographics,
  school, pay, files), and every other answer folded under What we
  filled. The decision (Approve and submit, Fix here) sticks to
  the window's foot while the answers scroll by, so it never sits below
  the fold. Approve and submit (`POST /submit`) has the run press the held
  form's own Submit (`apply.send_button`): only the one visible Submit or
  Send button, in the page or a frame, and with none or several it
  presses nothing and the card says why. It refuses while an answer is
  still needed, while Submit is held on the page (a red note, an earlier
  application), and after any Submit. A click that never answers, as a
  Submit that sends the whole page away can end it (`send_button.Unsure`),
  counts as pressed. The job system's confirmation is
  read as for the student's own press. With none after 15 s
  (`rehearsal.HEAL_AFTER_S`), the form is read for the job system's own
  refusal in the page (`apply.refused_submit`: a field marked invalid, a
  red message, as Greenhouse's "Please accept the terms to proceed."
  under an unticked consent): nothing was sent, so Apply fills each
  field it names again from the Plan with the Fill engine, and when the
  page then shows no error, presses Submit once more, once. A message
  about no question Apply planned, a field the Plan leaves to the student
  (a Missing fact, "Yours to tick"), a file, or a second refusal makes the
  form a Handoff that quotes the page's words (`REFUSED`,
  `STILL_REFUSED`), never marked sent. A code step after the press is
  asked for on its card ("needs code"), never handed over. A captcha is
  never touched. With no confirmation within two minutes
  (`rehearsal.CONFIRM_S`) and nothing of these to explain it, the
  form becomes a Handoff that says it may have gone in, and Apply never
  presses its Submit again. A card with flags leads with Fix here
  and offers Submit as it is. Opening the form and pressing Submit by
  hand still works.
- **Not applying to this one.** A to-do card whose form is held (its
  tile's `again`) has Not applying to this one, asked once more before it
  posts `/let-go` with the tile (`Dashboard.let_go`). The tile gets
  `let_go`, so `view` drops its card at once, and the run lets that one
  page go unsubmitted, as if its window closed (`hold`'s `let_go`, through
  `Board.let_go_asked`); the other forms stay held. The route takes only
  the window's token, and refuses a tile with no held form or one
  submitted.
- **`src/view.ts`** turns `Dashboard.state()` into that pile and that list
  (`view`), names the pile in the heading (`headline`), says the Usage
  cap in words (`limit`, `aiUp`) and gives its bar's share and line (`usedShare`,
  `usageLine`). For the start screen it picks what Start runs
  (`chosen`: the ticked jobs, then a pasted link not ticked already) and
  says why there is no queue to tick (`queueNote`). A tile wins over its
  item for the same posting, but the job keeps the item's `id` and questions (what `/answer` names),
  and the tile's place on the board (what `/show/<k>` names). Its tests:
  `npm test` (Node's test runner, in CI).
- **The to-do on top stays the same job** (`view.placeOf`, 2026-11-29): home
  tells it by its key, so a new to-do that comes before it (a sign-in) or
  one that leaves moves the rows around it and never the card. It was told
  by its place, and the card became another job's while the student read
  it, with the same button. Once it leaves, the one in its place shows.
- **Questions.** A question to-do asks its job's questions one at a time;
  once one is answered the next shows at once, before Apply's next state
  drops the answered one. `asking` picks each question's form from
  `choices`: up to four options as buttons, more as a list, a
  pick-all-that-apply as boxes to tick (sent joined by "; " in the form's
  order, `answerOf`, as today's window sends them), a file as a file
  picker (sent in `/answer`'s `file` field), else a box pre-filled with
  the answer Apply planned but the form refused. A question the form
  marks optional (`required` false) has Skip, which saves an empty
  answer. **A choice is picked, then saved** (2026-11-30): a click on an
  option picks it and Save sends it, as the boxes to tick always did.
  One click sent the option at once before, and an answer goes into every
  application that asks, so a slip sent the wrong one. Keys
  (`shortcut`): 1 to 9 pick an option, and each option shows its number;
  Enter saves, S is Skip for now; none fires while typing in a box or
  with Cmd, Ctrl or Alt held.
- **`src/bridge.ts`** is the spec's bridge contract. `routes(token)`:
  `/state`, `/answer`, `/approve`, `/show/<k>`, `/fill-again`, `/let-go`,
  `/stop` and `/remove` through plain `fetch` with `X-Apply-Token`, which app_window's SHIM carries to
  `Dashboard.respond`. `app`: `app_window.Bridge`'s `js_api` methods (`queue`, `applied`, `matches`, `start`,
  `status`, `usage`, `account`, `photo`, `settings_state` and Settings' own, `open_workit`, `review_report`, `send_report`), feature-detected at
  `pywebviewready`; it never settles in a window that has none. With no
  `window.APPLY_TOKEN` the page only says it runs in Apply's window: there
  is no pretend Apply (2026-11-28). `src/mock.ts` and `npm run dev` gave a
  second way to test that never met the real Apply, and the mock's job list
  shipped inside every app's page.
- **Report a problem (D26)** is under each to-do card and each "Didn't go
  through" row, and in the ⋯ menu of each Applied row whose job has an
  `application_id` (`src/report.tsx`): what it is about (`window.REPORT_CATEGORIES`, which
  `student_page` puts in from `report.CATEGORIES`), what happened, whether
  to include what was filled in and the log (ticked), and whether WorkIt
  may email the student. Review Report lists what goes; Send Report sends
  that, named by the same id. The list names each file by what it holds
  ("The answers we filled in (4 KB)", `FILE_WORDS`, 2026-11-30), not by
  its file name: a student can't read `answers.json`. A new file in
  `report.TEXT_FILES` or `SCREENSHOTS` gets its words there, or shows by
  its name. A changed answer hides Send Report, and the
  form is held still while a press is answered. A row's form opens under
  the row, so its logo and button stay where they were. Settings has the
  same form (`ReportForm`) with no Application, its id `""`. The Chromium test
  (`tests/test_app_window_page.py`) drives it on the real page.
- **Logos (KAN-871)** come as the website finds them (`jobLogo`):
  Brandfetch's icon by `company_domain`, through `fallback/404` and
  WorkIt's public client id, then the scraper's `logo_url`, then the
  site's own icon (Google's favicon service, by `company_domain`), then the
  initials tile (`src/logo.ts`, `Logo` in `src/ui.tsx`). No domain is
  guessed from a name. A job WorkIt keeps neither source for (one it no
  longer lists, or one sent in by link: 56 of one student's 196 applied
  jobs on 2026-11-30) takes the one its job board names
  (`apply.company_site`, for Applied, the queue and Find jobs): Ashby's
  `publicWebsite`, Lever's footer, Workday's home link, a Greenhouse
  board's logo link or upload, an Oracle site's links, or a link on the
  board whose name matches the board or company (`stated_site`). Each board
  is read once a session, and a list waits 4 seconds for its boards, no more
  (`PATIENCE`): a logo that comes later shows at the next look. A board that
  names nothing (a Greenhouse board with no logo, an Ashby board since renamed) keeps the initials until its
  row is in the scraper's `checked_websites.csv`, which `company_site`
  reads first, keyed by board as the scraper keys it. A link sent in or pasted is named in the
  background as it waits (`Dashboard.names_by`, `apply.queued_names`), with
  plain reads and no browser: WorkIt's job when WorkIt lists the link (its
  logo sources too), else its job system's names (`request.resolve`), and a
  careers page's Greenhouse job (`greenhouse.board_behind`) with the page's
  own registered domain as `company_domain`. One nothing names shows its
  host and initials. Each
  image stays hidden until it loads; one that fails moves on to the next
  source, so no broken image shows. `Bridge.queue` passes on each job's
  `logo_url` and `company_domain`, keeps them by link, and gives them to
  every board it shows (`Dashboard.logos`). The board adds them to each
  tile and item by the link the run was given (`link`, which a rehearsal
  now puts in its captions) or by `posting_url`.
- **Build:** in `window/`, `npm ci`, then `npm run build` writes one
  self-contained file into the package, `src/apply/student_page/index.html`.
  `npm run build` and `npm test` are Node scripts (`window/scripts/`), so they
  run the same on Windows.
  Commit it with the source change: CI's `apply-window` job rebuilds it and
  fails on any difference. The page is built with WorkIt's public
  Brandfetch client id, `NEXT_PUBLIC_BRANDFETCH_CLIENT_ID`: from the
  environment (CI sets it from the repo's secrets), else
  `frontend/.env.local` or `frontend/.env`, else the id `vite.config.ts`
  keeps as its default, so a plain `npm run build` matches the committed
  file. **There is one way to test the page: the real window.** Run `npm
  run build`, then `uv run apply app` (`npm test` checks the view models).
  No dev server serves it, and the window has no hot reload, since it opens
  no port (D11).
- **Token:** `app_window.student_page(board)` puts SHIM and
  `<script>window.APPLY_TOKEN = "<board.token>"</script>` right after the
  page's charset meta, before its module script (`_before_scripts`, which the
  developer page's `page` uses too; with no charset meta, at the very start). A board
  swap (`Bridge.show_board`) reloads the page with the new board's token.
- **Look:** WorkIt's tokens from `frontend/src/app/globals.css`, under the
  same names (`src/theme.css`), and Inter's Latin subset inlined. The page
  follows `frontend/docs/design.md`: the type scale's `text-*` tokens, its
  radii and shadows, no hex, px or arbitrary value. Its own tokens are
  `--container-window` (its column) and `--color-updates-tint` (a logo
  tile's pink, beside the website's tints).
