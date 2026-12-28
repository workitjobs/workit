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
    reason) and the path of its Record's `screenshot`. A filling form has
    `writing`: each essay and short question WorkIt writes now, with its
    `stage`, `usage_spent` and the text `written` so far. `applied` lists
    what WorkIt's Tracker says was applied to.
  - `submit <tile> --yes`, `cancel <tile>`, `skip <tile> --yes`,
    `fill-again <tile>`, `resume <tile>` (a paused form, once its step
    is done on its page), `answer <id> "<question>" "<answer>"` (or
    `--file <path>`), `write-myself <tile> <question>` (a question WorkIt
    writes now: its name from the job's `writing`), `remove <link>` and
    `stop --yes` (or `--new-only`) are the page's buttons. Each posts to the route its button posts to,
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
  "Quit WorkIt? Your 3 filled forms waiting for you will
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
  every reference the page must not call behind an underscore. **That hides
  a name, it never guards it** (found 2026-12-02, the Option B gate): a
  page that posts to `window.webkit.messageHandlers.jsBridge` itself reaches
  any attribute by name, `_private` ones too (pywebview's `js_bridge_call`
  skips no underscore), and pywebview registers that handler for every
  frame of its web view, from any origin, and injects `window.pywebview`
  after every navigation. So only the app's own page ever loads in the
  app's web view: the website loads in `apply.site_view`'s (below).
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
  same word (`/app-sign-in`: "Connect the WorkIt App", the account it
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
  On Windows the installed app takes the link with no helper (KAN-859):
  its installer's key (`windows_setup.installed`) has Windows start a new
  copy of the program with the link, which writes it to the same inbox
  (`sign_in_link.deliver`) and quits with no window; `ready` is true only
  when that key starts this very program (`windows_setup.claimed`), so a
  test build that Velopack never installed asks for the pasted code.
  Windows writes the link as `signed-in/?code=`, which reads the same.
  The window doesn't come in front there yet: `bring_forward` is the
  Mac's only.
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
  it shows, the tick settings' words too; each change saves as it is made
  (`set_workers`, `set_tick`, `set_auto_submit`, `set_best_model`), and one that
  isn't kept goes back to what was. Add a setting there as a `Row` of a
  `Section`, and its value to `settings_state`. Its Job-site accounts
  section moved to Auto Apply's Job-Site Accounts tab on 2026-12-09
  (`docs/sign-in.md`). **One row's value is on WorkIt, not in
  `app.json`:** Write optional cover letters (KAN-1075), the website's
  Settings' Optional Cover Letters, so the two show one choice. It has
  calls of its own, `Bridge.cover_letters` and `set_cover_letters` (the
  profile's GET and PATCH), never `settings_state`, which every page reads
  for the rail's Mode: a slow or down WorkIt would hold back or break it.
  The row reads as Settings opens, shows WorkIt's reason when it can't, and
  takes back a change WorkIt refused. **Its switch is off while a save runs,
  and the row shows the value WorkIt's reply names**: pywebview runs each
  bridge call on a thread of its own, so two quick clicks sent two saves at
  once, and WorkIt could keep the first while the row showed the second (the
  review of KAN-1075). A Start sends it to the Fill engine
  as `cover_letter` (`docs/workit.md`).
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
  (the strip a press moves the window from) and `--lights` (where the
  Mac's buttons end). The header is the website's 64px top bar since
  2026-12-02 (below), beside the rail whose top cell holds the buttons. Never write either as a number:
  they are measured from the window, since macOS lays its buttons out
  differently from one version to the next. WKWebView takes every press in the bar, so each page, sign-in
  and first run too, sends a press on an empty part of it to
  `Bridge.drag_window`, which has macOS move the window. macOS takes the
  rest of that press, so the page dispatches its click itself, or an open
  menu would stay open; and a press on the scroll bar, which runs through
  the bar, is left alone. A control in the
  bar that isn't a button, link or field joins `title_bar.TAKES_PRESSES`,
  or a press on it moves the window.
- **The profile menu** (`window/src/account.tsx`, 2026-11-29; the
  website's own `AccountMenu` since 2026-12-02, below) is the last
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
- **The rail's foot holds Usage alone** (KAN-1037, 2026-12-15). Mode, a
  tile there that showed the Safety level and opened its menu of three
  levels (2026-12-02), went with the levels: the tick settings are eight
  switches, too many for a menu, and they live in Settings only.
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
- **The window's frame is the website's own** (2026-12-02, D36's choice
  that the app draws the rail and the bar, KAN-944): `app.tsx` builds it
  from `frontend/src/shared-ui/` as the website's `(seeker)/layout.tsx`
  does, the rail (`app-sidebar.tsx`, `RailSidebarProvider`), its rows
  (`shell.tsx`'s `seekerRail`: **Home, Jobs, Auto Apply, Tracker,
  Experiences, Resumes & Letters, Profile**, and To-dos for a developer) and the
  top bar (`TopBar`). Measured against the website: every tile, the bar's
  64px, the title, the bell and the photo stand where the website's do.
  - **The rail runs the window's height**, and its top cell, where the
    website shows WorkIt's mark, holds the Mac's three buttons. The bar
    starts at the rail's edge. The lockup (the app's icon, Auto Apply, "by
    WorkIt") went with the old bar. **The cell shows WorkIt's mark only
    where the buttons are not** (2026-12-02, the user's call): in full
    screen, where macOS hides them, and on every other OS. `brand` is the
    website's own mark (`RailMark`, linked to Home), hidden while
    `title_bar.py` marks `<html>` with `data-lights`. Empty in full screen,
    the cell read as a part that had not loaded. In a window, no logo: the
    one way weighed was the logo just under the buttons, above Home, as
    Slack's and Linear's Mac apps put their mark, with the rows about 36px
    lower than the website's. Never move the buttons themselves: macOS
    places them.
  - **A row is a link, as on the website.** The shared parts render
    `account.tsx`'s `WindowLink` where the website renders next/link's,
    and it hands the website's path to `app.tsx`'s `go`. Auto Apply's
    Queue is the window's own page, always; every other row (Home, Jobs,
    Tracker, Experiences, Resumes & Letters, Profile) and Auto Apply's Application
    Info tab is the website's own page in the window's web view where it
    has one (`Bridge.show_site`, below). Where it has none, Jobs, Tracker
    and Application Info are the window's own copies (`PATH` lights their
    rows), and the rest open on WorkIt in the student's browser
    (`Bridge.open_workit`).
  - **The bar's title is the website's** (`BAR_TITLE`, `app.tsx`'s
    `TITLE`): the section's name, the h1 on a section's own page (Jobs,
    Auto Apply, whose page draws no heading of its own now) and a plain
    line over a page with its own h1 (the to-do page, Tracker's Applied,
    Settings, To-dos).
  - **Its end**: the website's bell (`NotificationsBell`, through
    `Bridge.notifications` and `read_notifications`, with the website's
    rows by `notificationItems`) and its account menu (`AccountMenu` with
    `AccountChip`: the photo, the name and email from lg), whose rows are
    the app's: Open WorkIt, Settings, and Sign Out, off with the reason
    under it while a run goes (the menu asks `Bridge.status` as it opens).
    It is the website's modal menu: open, it holds the page, and the arrows
    stop at its last row.
  - Auto Apply's count on the rail is the window's (`RailCount`): what
    waits on the student. The website's counts the queue. **Kept on
    purpose** (2026-12-02, the user's call, after the design review): the
    app fills the queue by itself, so the number that needs the student's
    action is the forms held for them, as a mail app counts unread mail,
    not all of it. The two badges still mean different things; making the
    website's count what waits on the student too is open.
  - The window still scrolls its document (`scroll.ts`), so the bar sticks
    to the top; the website scrolls only its page.
- `app.json` is written whole or not at all (`first_run._keep`, the one
  place that writes it): a file a full disk emptied would turn every
  switch the student turned off back to its default (found 2026-11-29,
  for the Safety level).
- First run's steps and the app's settings (`app.json` in the data folder:
  the tick settings and Auto-submit, the Screen Recording ask, the Worker
  count, which is Automatic, from the computer's memory, until Settings
  sets one: D24) are in
  `apply/first_run.py`, each check a callable that tests replace. The seed
  step (Set Up the Worker Extension) comes only when the Workers run on
  Google Chrome (`plain_chrome: chrome`, the default). With
  `plain_chrome: testing` or `APPLY_PLAIN_CHROME=testing`, Workers load the
  worker extension with `--load-extension`, so first run skips the step.
- **The tick settings and Auto-submit are switches in Settings**
  (`apply/tick_settings.py`, KAN-1037): "What Auto Apply ticks for you",
  one switch for each kind of box, each with an example of its wording,
  then what no switch changes (`tick_settings.FACTS`, `NEVER`), and the
  Auto-submit switch and its wait under Applying. **Every on/off setting
  is the website's switch** (`frontend/src/shared-ui/switch.tsx`, as the
  website's own Settings draws one; settings.tsx's `Switch`): the tick
  settings, Auto-submit, Write optional cover letters and the developer's
  Opus row were checkboxes until 2026-12-23, and beside Auto-submit's
  switch they read as two kinds of control for one kind of choice (the
  user's call). Its `id` goes to Base UI's hidden input, so the row's
  label names it, and a test finds it by role and name (`setting` in
  `tests/test_app_window_page.py`). Auto-submit has an info icon beside
  its name: the icon gives the warning ("This will submit
  applications for you automatically once a form is completed, after N
  minutes. Make sure to review everything.", the user's words,
  2026-12-22), and turning the switch on asks first in a dialog with the
  same words; only Turn On saves it, and turning it off saves at once.
  Each is its default until the student
  changes it, and a change saves one switch, so the others keep following
  the defaults (`tick_settings.resolve`). No first-run step asks them. In
  a Developer checkout a change is written to policies.yaml too (round
  trip, comments kept), since a `tick` or `auto_submit` there wins over
  app.json; the Student build reads only app.json. They replaced the
  Safety level (careful, balanced, full_auto, `apply/safety.py`), a select
  with a table of what each level did, which named groups of boxes the
  student couldn't pick apart, and which never let the Student build
  auto-submit.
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
  deletes the secrets file and its key in the keychain (KAN-1005): the
  file holds the job-site passwords, their list, the password chosen for
  new accounts and the WorkIt sign-in. A key the keychain won't delete is
  named in what it says; without the file it opens nothing. Its
  button is red, and one press only opens a confirmation that lists what
  goes (the Worker windows and their sign-ins, the job-site passwords, the
  WorkIt sign-in, any open form) with Remove Everything and Cancel.
- Uninstall the App is under it, only in a Windows app that Setup
  installed (`settings_state`'s `uninstall`): the same red confirmation, with the
  tick box "Also delete my saved job-site passwords", off at each ask.
  Ticked, it is Remove All My Data first; then Velopack's uninstall
  (`Bridge.uninstall`, `../docs/windows_desktop.md` P10 step 4).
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

## The website's pages (Option B, D36, W14)

`src/apply/site_view.py`, the gate of W14 (2026-12-02): the website's own
pages in WorkIt Auto Apply's window, in a web view that can't reach the
app's bridge. Read the module's docstring first. `tools/site_view_try.py`
shows it in a window with a stand-in rail and bar.

- **The Student build shows the website's own pages** (2026-12-22, the
  user's call: the window's copies of Jobs, Tracker and Application Info
  had drifted from the website, and students saw screens behave
  differently). On a Mac it shows the live website (`workit.LIVE.web`),
  whatever the environment says (`site_view_for`). A Developer checkout
  shows its own WorkIt's website (`workit.site().web`), or a local one
  named in `APPLY_SITE_VIEW` (`http://localhost:3100`, the
  `frontend-live-api` server, whose pages read the live API);
  `APPLY_SITE_VIEW=off` keeps the copies, and any other site it names is
  refused with a line that says so. Every rail row but Auto Apply (Home,
  Jobs, Tracker, Experiences, Resumes & Letters, Profile, the mark in full
  screen) and Auto Apply's Application Info tab show the website's page
  beside the rail and under the bar (`Bridge.show_site`, at `site_left`
  and `SITE_TOP`). The window
  opens on the website's Jobs, where it would open on its own copy
  (2026-12-02, the user's call: the copies of Jobs, Tracker and
  Application Info had drifted, Jobs with no Split view and its own gap
  over the list). On the website's Jobs, Auto Apply adds the job to the
  queue on WorkIt, and the student presses Start on the window's Queue:
  the copy's pick that started a run at once has no place there.
  **Job-Site Sign-Up heads the Job-Site Accounts tab** (2026-12-22, the
  user's call; KAN-1005's review, round 15, found the gap): the general
  job-site password that Start needs and the email for new accounts are
  this Mac's (`sign-up.tsx`), and the website's Application Info has no
  such card (its Workday Sign-Up sets the extension's password, not
  Apply's), so with the card in the window's own Application Info a new
  student could start no run. NO_GENERAL_YET and a Handoff's NO_GENERAL
  name Job-Site Accounts. The website draws that tab in the app only
  (`/auto-apply/accounts`, a stand-in, not found outside it), and its
  move there opens the window's own tab (`OWN_PAGES`), so the tabs are
  the same three over the window's Queue and over the website's
  Application Info. The web view
  goes in at the first press (`attach`), and every load of the window's
  own page hides it first (`Bridge._load`: sign-in, first run, Removed).
  Off the Mac (Windows and Linux have no web view yet: F4, KAN-1103),
  with `APPLY_SITE_VIEW=off`, or in a Developer checkout that names a site
  that is neither its own WorkIt's nor local, the window shows its own
  copies of Jobs, Tracker and Application Info and opens the rest in the
  browser (`site_view_for`). **The copies are no longer kept in step with
  the website**: nothing checks them, and a Mac student never sees them.
  **The web view's traffic is not pinned** (D28; accepted 2026-12-22, the
  user's call): WKWebView takes the system's trust, so a proxy the Mac
  trusts can read the website's session in it. The app's own WorkIt calls
  stay pinned, so the Model route, the Fill engine's download and the
  app's own session are not exposed; the session the web view holds is a
  web view session (`docs/auth.md`), which the API refuses for the app's
  routes and the download. **The
  website's `/login` and `/signup` never show in the window** (2026-12-02,
  the user's call: inside the rail and bar it read as the app's sign-in,
  which fills the whole window): a page that goes there stays put, and the
  page area says the page isn't signed in, to try again in a minute and
  else to sign out and in (`workitSiteSignedOut`, an `EmptyState`) until a
  page of the website's loads again. Until 2026-12-22 it said the sign-in
  wasn't built and named a terminal command, words a student would have
  seen. **A sign-in WorkIt refuses for good shows the window's sign-in
  screen** (`Bridge.account`, 2026-12-22, the user's report): with its
  refresh token gone, the account menu said "Signed In" (`AccountChip`'s
  words when no name comes) over pages that the hand-over couldn't sign
  in. Not while a run is going. **The window signs the web view in as its own student** (the hand-over,
  2026-12-03): at the first rail press, and at the next one after any
  sign-out (the website's move to its sign-in, or the window's own sign-in,
  first run or Removed screen), `Bridge.show_site` asks WorkIt for a
  one-time code (`WorkIt.web_view_link`, `POST /apply-app/web-view-code`)
  and posts it to the website's `/app-session` as the web view's own load
  (`load_hand_over`, the code and the page in the body:
  `hand_over_request`), which signs the web view in and redirects to the
  page pressed. **The code is in no address** (2026-12-24, the adversarial
  review's third round): in the address's fragment, the page the
  hand-over replaced read it as it unloaded (`pageswap`), and an error
  answer kept it in the history for the next page to read. **An answer
  from `/app-session` that is no redirect never shows**: the response
  policy cancels it and the web view counts as signed out. Each load has a
  random query of its own
  (`fresh_hand_over`, 2026-12-22): at WorkIt's address as it was, a
  website page that had set its own address to `/app-session` got the
  load as a move inside itself and read the code. The hand-over shows the
  web view, as `show` does (2026-12-24, the user's report): after the
  window's own sign-in, which hides it, the page loaded hidden and the page
  area stayed blank under a lit row. `site_view` lets that one POST
  through, once, and no page's move to `/app-session`, a post included.
  Until 2026-12-24 a page the website served posted the code on, through a
  gate the app opened once the hand-over committed: a page in the web view
  posted its own code into the gap before that (2026-12-03), and an error
  answer opened the gate too (2026-12-24); `tests/test_site_view_webkit.py`
  still floods the gap. **A sign-out or a new sign-in of the window closes
  the web view and builds a new one** (`SiteView.forget`, `_replace_web`,
  2026-12-24), hidden, with a data store of its own: emptying the old
  one's store left its page running, which planted a cookie and storage
  for the next student and came back on Back from WebKit's cache. A press
  on the sign-in screen shows nothing (`Bridge.show_site`), and the
  window's own screens set that mark under the presses' lock
  (`Bridge._load`): a press that waited on WorkIt for a code drew the
  website over the sign-in screen. The rail presses take turns
  (`_site_lock`), so two at once never attach two web views. When
  WorkIt gives no code (an API without the web view routes, WorkIt down, a
  login from before WorkIt kept Apply's sessions, which answers 401: sign in
  to the window again), the press loads the page as it is, says "site view:
  no hand-over", and asks again only 30 seconds later (`HAND_OVER_AGAIN`;
  a sign-out or sign-in clears it), so the rail is never slowed by a round
  trip each press. The routes need
  the migration `a16dd9dcd8ee` (applied to the shared database
  2026-12-03) and an API with KAN-944's routes. **`site-sign-in`, the shared
  test account from a terminal, stays as the fallback** for an API without
  them: the one time `/login` shows.
  From a terminal: `uv run apply window site` says where the web view is,
  `uv run apply window site-go /jobs` presses that rail row, `site-eval
  <script>` runs a check in the website's page and prints its answer (a
  measure, or `location.assign(...)` to a page no row reaches), `site-awake`
  brings the window onto the desktop in use without the keyboard and keeps
  both web views drawing (out of sight, the website's page loaded but
  never showed, so a check captured a blank page area), and `uv run apply
  window site-sign-in --env <the primary checkout's .env>` signs the web
  view in with TEST_ACCOUNT_EMAIL and TEST_ACCOUNT_PASSWORD, neither ever
  printed (`app_control.site`). It sends the form only once
  the page has settled on `/login` and React has taken the form (`READY`):
  sent sooner, a late load cut the sign-in off and the page went back to
  `/login`. The web view keeps no session past a quit, so sign it in
  again after each launch. **The web view is hidden while it signs in**
  (2026-12-03, the user's report): the website's `/login` flashed inside
  the rail and the bar, a sign-in screen no student sees. A hidden web
  view still loads and runs its page; it shows again when the sign-in
  ends, whatever its result.
  - **The window's page** (`app.tsx`): the page `site`, with
    `data-site` on `<html>`, an empty page area and no white of the
    window's under it, so the website shows through where the window's
    page is raised. The rail lights the website's path and the bar names
    its row (`currentIndex`, the rail's own rule). On the website's Home the
    bar greets instead, as the website's bar does ("Good Afternoon, Test"):
    the shared `Greeting` (`shared-ui/greeting.tsx`), with the first name
    from the window's own sign-in (`app.account`). The website's own
    greeting is in the web view but hidden, since inside the app the
    website draws no bar (2026-12-02, the user's call: the app draws it,
    rather than taking the website's title in a message, which would let a
    page put its own words in the app's bar). The website's own
    moves come back through `window.workitSitePage` (`on_page`): to its
    Queue (`/auto-apply`) or Job-Site Accounts (`/auto-apply/accounts`),
    `OWN_PAGES`, the window shows its own and hides the web view; any
    other page lights its row.
  - **A menu, popover or dialog of the window's raises its page over the
    website** (`Bridge.cover_site`) while one is open (`OVER_THE_PAGE`: a
    menu, dialog, alert dialog or list box), since the bell, the account
    menu, Mode and Usage open into the page area. A toast does not: raised
    for its 5 seconds, the window's page would take every press meant for
    the website, so a toast over the website is hidden under it. Still
    open.
  - **Tried end to end against the live API** (2026-12-24, from a
    Developer checkout, with this branch's website on localhost): the app
    signed in, the hand-over signed the web view in, and Home, Jobs,
    Application Tracker, Experiences, Documents and Application Info each
    loaded. **Still open:** the same with the Student build on the live
    website, once the merge deploys and before a publish (build the app
    from `main`, sign in and press each rail row, `docs/app-build.md`,
    "Launch and test the built app"); the website's `queue-changed`
    only logs, so a job queued on the website's Jobs during a run waits
    for the next Start; a toast over the website; the window's own copies
    of Jobs, Tracker and Application Info stay for Windows and Linux
    until their web views (F4, KAN-1103).

- **A rail press moves the website's page as a link does; it never loads
  the page again** (2026-12-03). The website, in the app's mode, puts
  `window.__workitApp` in its page (`AppNavigation` in the website's
  `components/workit-app.tsx`; `APP_HOOK` in `lib/workit-app.ts`, the
  same name as `site_view.HOOK`, which a test holds). `show` calls its
  `go(path)` (`hook_call`), which moves the page with the website's own
  router, so the rail, the shell and their scripts stay and only the
  page's own data loads; the page's load clock never restarts. Before,
  each press loaded the whole address (`loadRequest`): the shell, its
  scripts and the page again, 0.8 to 3.2 s a press. The website keeps no
  copy of a page to draw on a return (frontend/CLAUDE.md, "No copy of a
  page": a copy lost a student's edit), so a press still waits for the
  page's data. **Only the app asks, and it reads one yes or no**:
  the script is built from one of two names (`HOOK_CALLS`) and a path
  `is_path` takes, the path as JSON; anything but `true` (no hook, a
  throw, a page off the website, an answer of another type) loads the
  address as before. Nothing of the page's reaches the app's bridge.
  **A rail row warms its page on hover** (`WindowLink` in
  `window/src/account.tsx`, `warm` in `app.tsx`, `Bridge.prefetch_site`):
  after the pointer rests 80 ms on a website row (focus and touch at once),
  the page fetches that page's shell and skeleton ahead through
  `__workitApp.prefetch` (Next's own kind, never its data), so the press
  shows the page's frame at once. Never for the window's own pages (the Queue,
  To-dos) or the page that shows.
- **The window's Queue keeps its last read** (`lastUpNext` in
  `window/src/progress.tsx`, 2026-12-03): a return to Auto Apply shows the
  rows it read last at once and reads again behind them, so the skeleton
  shows only on the first visit. Only the newest read sets the rows: an
  older read that answers after a Remove's own put the job back. A failed
  read still shows its error. A sign-out loads the sign-in page, a new
  document, so the next account never sees the last one's queue.
- **Only the newest press shows its page** (`pressSeq` in `app.tsx`): each
  bridge call runs on a thread of its own, so a slow `show_site` could
  answer after a later press (Auto Apply) and put the website back over
  the Queue; a stale answer is dropped, and hides the web view again
  unless the website's page shows. **A move to `/login` or `/signup` is
  signed out** (`sitePage`): a press moves the page with the website's
  router, so a lost session's redirect arrives as a move, which WebKit's
  check of a load (`decide`) never sees; the window hides the web view and
  says so, as it does for a load.
- **A second WKWebView of its own** (`SiteView`, `attach`): its own
  configuration and user content controller, no user script, and one
  message handler, `workitApp`. Its data store is in memory only
  (`nonPersistentDataStore`): no session of the website's is written to
  disk, nothing is shared with the app's page, and the app hands it a
  session at each launch (W14's web session). Its user agent ends in
  `WorkItAutoApply/1`, so the website can draw its in-the-app mode on the
  first paint.
- **`workitApp` takes facts, never orders** (`read`, `MESSAGES`): a plain
  object `{v: 1, type, ...its fields}`, exactly those keys, under 4096
  characters as JSON, from the main frame, on the website's own origin
  (WKFrameInfo's `securityOrigin`, never the web view's address: a frame of
  another site inside the page has the page's address). Today `ready`
  (a full load) and `page` (each later move, the path only), `signed-out`
  and `queue-changed` (the student's queue changed on WorkIt), which only
  log. No type asks the app to act on a run, a form, a file or this Mac,
  and none may: the website's origin runs code the app doesn't vet. So
  `queue-changed` carries nothing: the app reads the queue from WorkIt
  itself and its own rule decides what to start. The website's side is
  the in-app mode's typed client (2026-12-02, the user's call that
  messages only tell). WebKit drops a body it can't copy (a
  function in it) without a word.
- **Where the page may go** (`decide`): the website's own origin stays;
  `/login` and `/signup` are caught (`on_signed_out`: Google refuses its
  sign-in in an app's web view, and the app hands the web view its
  session), as a move by the website's own router is (the address watcher:
  a rail press moves the page without a load, so a lost session's redirect
  never reached the load check, 2026-12-03); the hand-over
  (`HAND_OVER_PATHS`, `/app-session`) loads only as the app's own POST
  (`load_hand_over`, once), never as a page's move, post or new window: a new
  window the app loaded said `Sec-Fetch-Site: none`, which the hand-over
  takes for the app's, and signed the web view in to an attacker's account
  (the adversarial review, 2026-12-03); another site's `http`, `https` or
  `mailto` opens in the default browser only on the student's press (a
  link they pressed, a new window, which WebKit opens only on a press),
  at most once a second: a page's own timer sent the browser anywhere;
  a frame of another site moves the page only on a press (it switched the
  window to the Queue, or hid the website); anything else (data:, blob:, file:,
  about:, the app's own `workit-auto-apply:`) never loads as the page. A
  frame inside the page may load the web's own schemes: it never reaches
  `workitApp`. WebKit asks the policy again on each redirect, so a
  website link that redirects to another site (`/connect/claude/add` to
  claude.ai) opens in the browser and the page stays; a request of the
  page's in flight at that moment fails ("Load failed"), as in a browser.
  No new window ever opens: `window.open` and `target="_blank"` give no
  web view (one would take this one's configuration and handler); a page
  of the website's own is moved to from inside the page (`location.assign`
  in WebKit's client world, never the app's load), another site's goes to
  the browser. No `alert` or `confirm` shows: each put a sheet over the
  whole window in the app's voice, one after another, with no press.
  **The keyboard is the page's only on the student's way in** (a click in
  it, or Tab, while it shows: `WorkItSiteWebView.becomeFirstResponder`),
  and `hide` hands it back to the app's page: a page's `focus()`, hidden
  or not, took the keys typed into the app's own screens (Fix here, an
  emailed code, a Needs you answer); a refused `focus()` hands it back to
  the app's page too, or the window held it and Fix here dropped keys. **The
  press is WebKit's own mark** (`_isUserInitiated`), never the link type: a
  page's `a.click()` is a link activation too. **The hook runs without a
  gesture** (`_in_page`, WebKit's no-gesture evaluate): WebKit runs its
  public evaluate as the student's press, so the page's hook, called on a
  hover, opened the browser inside the app's own call. **A hook that says
  yes but moves nothing gets the address loaded** after `MOVE_WAIT`: it
  kept its page, and any code put in it, through every rail press. **Still
  open, accepted:** a hook that writes the asked path with `pushState` and
  says yes keeps its page; telling that from a real move would need a full
  load now and then, which the hook is there to avoid.
- **What the web view does itself:** a file box opens an `NSOpenPanel`
  sheet (only for the website's own page), a download the website's page
  asks for (Download PDF's blob link with a name, a response marked as an
  attachment) is written into a hidden folder of its own in Downloads
  (`PARTS`), then goes into Downloads under a name no file there has
  (`file_name`, `_place`) once it finishes, and only the website's own
  files and blobs are saved
  (`may_save`, for an asked download too: never a data: file, which saved
  "Open Me.command", or another site's, which a frame of another site
  could use to fill the folder), Cmd+R reloads it and Cmd+[ and Cmd+] go back and
  forward while it has the focus, and a trackpad swipe does too.
  **The app's Back and Forward run the page's own `history.go`** (`_history`,
  in WebKit's client world, so the page's code can't change or block it, and
  through its private evaluate with no gesture, so the page's popstate gets
  no press: from the public evaluate's, a page opened the browser):
  signed in on the website (2026-12-02), WebKit's own `goBack:` skipped
  the three pages the website had added by its own links and the full load
  before them, while the page's `history.back()` stepped through each. A
  plain test page doesn't make WebKit skip, so that case is checked by hand
  in the try-out. An
  uploaded resume's Download is a link to Supabase Storage, another
  origin: it opens in the default browser, which saves it.
- **Where it sits: option (a), the app draws the rail and the bar** and
  this web view fills the page area under the bar and right of the rail
  (`attach`'s `left` and `top`). **The page area follows the rail's
  width** (KAN-1133, 2026-12-24): the rail is 88px, and a 224px panel from
  a 1280px window, so `left` is a rule of the window's width
  (`app_window.site_left`), read again on every resize by the frame's
  `resizeSubviewsWithOldSize_`. At a fixed 88px the website covered the
  panel's names. The website's web view has no autoresizing mask, since
  the frame sets its place: with one, AppKit first gave it a frame between
  the old and the new, and the website laid out twice on each resize (the
  adversarial review, 2026-12-24). `tests/test_site_view_mac.py`
  resizes a frame through both widths. `tests/test_app_window.py` reads the built page's
  `RAIL_WIDTH` classes, so a change to the rail's widths or breakpoint in
  `shared-ui` fails there until `site_left` matches. The window's content view becomes a frame
  holding the app's web view and this one; `SiteView.cover` raises the
  app's page over it while a menu or dialog of the app's is open (the
  app's page is clear where the website shows). Why (a): the app's chrome
  never reloads between the website's pages and the app's own screens; the
  Mac's bar (`title_bar`, the window's drag) stays the app's, so
  `workitApp` needs no message to move the window; the app draws its run's
  status itself; and a page can't draw anything in the bar or the rail
  that looks like the app's. Its cost: the rail and bar move into
  `frontend/src/shared-ui` so both apps draw the same, the app's menus,
  dialogs and toasts call `cover`, and the website's in-the-app mode draws
  no shell of its own.
- **Every callback runs on a thread of its own** (`SiteView._later`), in
  order: a callback that waited on the window (pywebview's `evaluate_js`)
  held the main thread waiting for itself, and the window never drew. The
  delegate fails closed: a navigation or message its code couldn't read is
  refused, and says why on stdout.
- **A page loaded while the window isn't on screen shows its first frame
  until the window shows** (2026-12-02): minimized or on another desktop,
  its page reports `visibilityState` hidden and WebKit paints no new frame
  (1 `requestAnimationFrame` in 2 s, against 136 in front). An entrance
  animation that needs a paint (the sign-in page's rows rise from behind
  a clip) stays at its first, clipped frame in the window's picture,
  although its own clock has finished; one made of transforms alone (the
  four cards) finishes anyway, since macOS runs it without a paint. So the
  sign-in page drew its cards and an empty form column, and drew whole as
  soon as the window was back. Nothing to fix in the app, whose window is
  in front when used; check a page's look with the window in front, never
  from a capture of a hidden one (as KAN-887 found for a window in the
  background).
- **The try-out's sign-in through `/login` is a test shortcut only**
  (`--let-login`, `sign-in`): in the app the web view never shows `/login`
  or `/signup`. A signed-out app shows its own sign-in screen over the whole
  window, with no rail (`window/src/sign-in.tsx`), and a web view whose
  session ran out gets a new one from the app without showing a page (W14's
  web session).
- **Signed in, it works** (2026-12-02, the try-out on the local website
  with `main`'s code, the shared test account): Home, Jobs, Tracker,
  Experiences, Documents, a built resume, an uploaded resume and Profile
  load with their data; the resume upload's file picker opens (`.pdf`,
  `.docx`) and Cancel chooses nothing; a built resume's Download PDF saves
  the API's PDF into Downloads; Cmd+R reloads and keeps the session; Back
  and Forward step through every page. **A page loaded while the window is
  hidden is also unfinished, not only unpainted**: the website streams a
  page's main part in, and React shows it only on a new frame, so it stays
  hidden, with no handlers, until the window is on screen (an uploaded
  resume's Download did nothing then).
- **Still open** (W14, after the gate): signed in, the job page's Apply
  link (another site, `target="_blank"`) and an uploaded resume's own
  Download were not pressed, since the try-out's window was on another
  desktop (a link of the same shape went to the browser both times); the web session's hand-over
  (`WorkIt.web_view_link`, a native load of the website's `/app-session`)
  needs the policy to refuse any `/app-session` the app didn't start, and
  the website's sign-out before the app quits (the in-memory store leaves
  each launch's session alive at Supabase); the app's toasts need a place that doesn't raise its page
  over the website (`cover` blocks the website's clicks while it is up);
  Cmd+R with the app's page focused is unchecked.
- **The window's own page loads nothing else, in no frame**
  (`apply.own_page`, 2026-12-22, the user's call). pywebview's bridge
  answers any page in its view, and its view followed wherever its page
  went: a link with no target, a form's submit, a script's `location`, a
  refresh, a frame. A posting's link or a site's text drawn in the page
  would have handed that site the bridge. `own_page.lock()`, called before
  `webview.start`, puts a subclass of pywebview's navigation delegate in
  its place, which refuses every move of the view's main frame or of a
  frame in it but to the page's own addresses: `about:blank` (pywebview's
  first load, and a blank or srcdoc frame) and the folder address each
  later `load_html` gets. A web link (`http`, `https`) to a new window
  still goes to pywebview, which opens it in the student's browser and
  loads nothing in the view; a link of any other scheme is refused, since
  pywebview handed macOS any address, which opened whatever app claimed
  it (the adversarial review). A refusal prints the address's scheme only. The
  Mac only: Windows and Linux are unlocked until F4.
  `tests/test_site_view_webkit.py` loads a hostile page as the window's
  own (`tests/own_page_host.py`): each trick, with its control run with
  no lock, which shows it loads its page.
- Tests: `tests/test_site_view.py` (no window, CI's fast list),
  `tests/test_site_view_mac.py` (no window, a developer's Mac) and
  `tests/test_site_view_webkit.py` (GitHub's Mac, in `web-view`): hostile
  pages that try every way to the bridge, in every kind of frame, and each
  test names the fault it alone catches (a fault run, 2026-12-02, put each
  one in). **A change to `site_view.py`, `own_page.py` or to what reaches
  the bridge gets an adversarial review before it merges** (root
  `CLAUDE.md`, KAN-666). **On macOS 26's WebKit (found 2026-12-22) the app's
  own load of the hand-over ends the page's pending requests** (a fetch
  waiting on the server fails at once), and each post it refuses can end
  that load: the flood test marks the gap by that failure, caps its posts
  at 200 and loads the hand-over again, as the app's next press does once
  the website's page is signed out. That is a denial a page on the
  website's own origin could cause, never a sign-in to its account.
  **Still open:** that denial lasts, since the app hands over again only
  once the website's page moves to its sign-in, which a hostile page
  never does; and each refused post prints a line, thousands a second.
  **The web view runs no service worker** (2026-12-24, fixing the
  adversarial review's second round, 2026-12-22): one on the website's
  origin answered the app's hand-over load on the Mac itself, before any
  request left, read the code from the address, and its page committed as
  the app's own load, so its post of another code went through.
  `site_view` turns WebKit's private Service Workers switch off
  (`SERVICE_WORKERS_OFF`, `_no_service_workers`), so `navigator.serviceWorker`
  is gone; the website registers none, so its pages lose nothing.
  Dropping the registrations before each hand-over was tried first and
  failed: WebKit keeps a worker that controls the open page, and it
  answered all the same. `tests/test_site_view_webkit.py`'s worker run
  shows the page finds no workers and the server answers the hand-over;
  its control run, with the switch left on, shows the worker reading the
  code, so the test can fail; with the code in the app's POST now, the
  worker reads it from the body. **A WebKit without the switch gets no web
  view** (`site_view.NotBuilt`, 2026-12-24): the rail opens the website in
  the browser there, as with no web view at all. It printed a warning and
  kept workers on before.
  **Downloads keep only the website's kinds of file** (`KEEPS`: `.pdf`,
  `.docx`, `.tex`, `.txt`, `.md`; 2026-12-24; never `.doc`, which can
  hold macros and which the website never makes): a website page's
  script saved a blob named "Open Me.command" with no press, which a
  double-click in Downloads ran. Each file kept gets macOS's quarantine
  mark (`_mark_downloaded`), as a browser's downloads do, with the
  file's address and its page's. **`DOWNLOADS_AT_ONCE` (5) downloads at
  once, then one each `DOWNLOAD_EVERY` (1 s), `DOWNLOADS_MOST` (100) in
  all for a web view, none past `DOWNLOAD_LARGEST` (10 MB)** (`Allowance`,
  `_too_large`, 2026-12-24, the review's fourth to sixth rounds): a page's
  script, with no press, saved a file at each click of a link it made,
  under any name of a kept kind, with no end; one each 3 s dropped the
  website's own second download (the resume editor's Word file a second
  after its PDF) with no word to anyone; and a rate with no total and no
  size still let a page fill the disk. A press can't tell the page's
  downloads from the website's: the website saves its file after an
  await on its server, and WebKit no longer counts that as the student's
  press. A size WebKit knows as the download begins is refused then; the
  watch (`_watch`, each `DOWNLOAD_WATCH`, 0.25 s) cancels one that grows
  past it as it writes, and a finished one is checked again, so a
  length WebKit doesn't know, a gzip answer's packed length or a stream
  with no end fills nothing. A cancelled, failed or refused download
  leaves nothing: what it wrote is alone in its own folder, which goes
  whole, so no other file of its name is ever touched. A sign-out
  cancels the downloads under way (`forget`), and its new web view
  starts the total again, as does the app's next launch. A finished file
  is marked, then linked into Downloads under a free name, one at a
  time, so two of one name at once, in any case, never share a file.
  A name is cut to `NAME_BYTES` (200 bytes of UTF-8), since 200
  characters of emoji were past the disk's 255.
  A refused download is only printed: the student sees no word of it,
  which the website's own pace (one each 1.5 s at most) never meets.
  **The fourth round** (2026-12-24) also closed these. A build that ran
  after `attach` stopped waiting (10 s, a busy main thread) put the web
  view up, shown and signed in, after the bridge had let go of it, so no
  hide or sign-out reached it: `attach` now marks that it gave up, and a
  late build builds nothing (`tests/test_app_window.py`). A frame inside
  the page posted to `/app-session`, which only the page itself was
  refused: `decide` refuses the hand-over in every frame, and the
  response policy shows its answer in none. The app's own post carries
  `APP_HEADER` (`X-WorkIt-App: web-view`), which the website asks of
  every hand-over, since a page makes `Origin: null` at will. A late
  answer to a show's hook call from a web view a sign-out closed loads
  nothing into the new one, and a window that opens on the sign-in
  screen marks it, as `_load` does, so no rail press draws the website
  over it.
  **The fifth round** (2026-12-24) closed these. Remove All My Data
  kept the web view's website session (no `_forget_site`), and a rail
  press that went out just before its Removed screen loaded drew the
  website over it, signed in, since only the sign-in screen was marked:
  Remove All My Data now forgets the website first, and every page that
  is not the Apply window (sign-in, first run, Removed, the developer
  page: none has a rail) marks the window so that no press shows the
  website (`Bridge._site_off`, by `APPLY_WINDOW`, the Apply window's own
  token script). `show_site` reads the web view again under its lock, so
  a press queued behind one whose web view was not built attaches
  nothing, and any error from `attach` (a window closing under it) is
  the browser's, never a raw toast on the rail.
  **The sixth round** (2026-12-24) closed these. Remove All My Data
  closed the rail only once its Removed screen loaded, and never in the
  branch that quits in 2 s: a press between the forget and that load,
  with the app's sign-out refused at the keychain (locked, or a Deny),
  signed the new web view in again. `_forget_site(off=True)` now closes
  the rail with the forget, and `WorkIt.sign_out` drops this process's
  access token even when the keychain refuses. `_load` marks the window
  and loads its page under one hold of the lock, since two loads at once
  left the mark of one page and the window on the other. A build that
  fails once its web view is in closes that web view, since the bridge
  lets go of it.
  **The seventh round** (2026-12-25) closed these. `WorkIt.sign_out`
  took no part in the login's lock: a token refresh under way (the
  window's Usage read, near the hour) saved the rotated login back after
  a Sign Out, and after Remove All My Data made the data folder again
  for it. It now holds the lock throughout, so it waits for the refresh
  and ends the session that refresh gave. Downloads still filled the
  disk: a failed one kept its part, a gzip one or one with no length was
  checked only at its end and an endless one never, and one ran on after
  a sign-out; the watch, the downloads' own folders and the cancel at
  `forget` closed them (above). A name of 130 emoji raised inside
  WebKit's call: every download callback now refuses on an error. CI's
  flood test kept 3 of 12 since two downloads of one name, begun at
  once, got one file, and WebKit failed the second.
  **Still open** (KAN-1158): each hand-over makes a Supabase session for
  the web view, and nothing ends one: the app's sign-out, an account
  switch and Remove All My Data drop its cookies on this Mac only, and
  the website's Sign Out is scope local. A refresh token read once (a
  proxy the student trusts) outlives every sign-out.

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
  page), a captcha's Chrome only. The Queue tab's pictures open it too; a captcha's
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
- **Auto Apply is the website's Auto Apply** (2026-12-01, the user's
  calls; `src/progress.tsx`, `view.inProgress`): the h1 "Auto Apply" and the
  website's tabs (`ui.Tabs`, `tabs.tsx`'s ruled `TabButtons`), **Queue** and
  **Application Info**, the website's two (its third, Desktop App, offered
  this app until 2026-12-21, KAN-1126). The
  rail's Answers tile went: Application Info is today's Answers page
  (below), under the tab. A rail with Answers beside Auto Apply read as two
  places for one thing, and the website keeps Application Info under Auto
  Apply. The tabs are the frame (`AutoApply`); the to-do page under the
  Queue (`Home`) draws no tabs and has "Back to Queue", as the website's
  Written Answers is a page under its Queue with its own Back.
  A third tab is the window's own: **Job-Site Accounts** (2026-12-09,
  the user's call; `src/job-site-accounts.tsx`), each job-site account's
  site, email and password as a table, with Show, Copy and Edit
  (`docs/sign-in.md`). It shows where the bridge has `accounts`, and has
  no page on the website: the passwords are only on this Mac.
- **The Queue tab holds every job once, in two views of the same jobs**
  (the user's call, after weighing the website's table against KAN-957's
  live board: the app does more than the website, so neither replaced the
  other). The views follow the website's view rule
  (`components/views.tsx`): **Card View** (`RowsIcon`, the website's
  name and glyph for one card a row; Grid View's squares until
  2026-12-03, the user's catch) is the work list, **List View** (`ListBulletsIcon`) Up Next's table
  (`src/queue-table.tsx`), switched by the website's segmented toggle
  (`ui.ViewToggle`) beside the toolbar's main button. Card View comes
  first, since watching and fixing forms is what the app does that the
  website can't; the pick is kept in this browser (`apply.queue-view`) and
  never changes by itself. **Both views come from one list** (`rowsOf`)
  under the same filters. **Card View is rows only** (2026-12-02, the
  user's call; rows since 2026-12-03): a job with no form yet (Queued,
  Posting Closed) is a row too. Its filters are the website's
  drop-downs, Status among them, as in List View: status chips with
  counts were tried for a day and went (the user's call, 2026-12-03),
  since the website filters by drop-down. Until then those jobs were a table under the cards, which made one
  view two. Its rows are grouped by status, always, under List View's
  group headings (a fold, the status's glyph in its colour, the name and
  its count, and Posting Closed's Remove All; the glyph since 2026-12-03,
  in List View's headings too, and All Filters' chips colour theirs, as
  `frontend/docs/design.md` asks): one list of every job, with no groups, was hard to scan
  (the user's call, the same day). Table Settings' Group By works in
  both views (2026-12-03, the user's call): by status, by match, or
  None, one list with no headings. Card View has no select boxes: each row has its own
  button (Auto Apply on a job of the WorkIt queue, Remove From Queue on a
  closed posting), and picking several jobs at once is List View's.
  - **The data is the website's Up Next read** (`Bridge.up_next`, GET
    `.../applications?stage=queued&scored=true`, as `getRunApplications`):
    each queued job's WorkIt id, match score, date added, whether its
    posting is open, and the resume the student picked for it. A closed
    posting stays in, as the website's **Posting Closed** group. A job
    keeps these facts as it starts, found by its link (`jobKey`). The first
    cut (2026-12-01) had only Job, Status and ⋯, since `queue()` reads
    none of them; the user found the table plainly not the website's.
  - **Up Next's toolbar, both rows**: the search and the view switch,
    where the website has Add Jobs; then Sort
    (Queue Order, Best Match, Company A to Z), Status and Match (the
    website's four bands and Not Scored, each band the score ring filled
    to its middle), with no Company, as on the website (2026-12-03: the
    search matches the company, word by word), Clear
    Filters, All Filters (the two as chips, in a panel under its round
    button rather than a dialog) and, in List View, Table Settings (Group
    By Status, Match or None, kept in `apply.queue-group-by`).
  - **Built from the website's own parts** (KAN-944, 2026-12-01): the
    tabs, search, view switch, Sort and the two filters,
    All Filters, Table Settings, the table's cells and group heads, its
    select boxes, the match badge, the ⋯ menu (Base UI's), the picks'
    bar, the notices and the empty states are `frontend/src/shared-ui`'s,
    and `queue-table.tsx` ports only the composite's layout from the
    website's `queue-table.tsx` and `queue-filters.tsx`. `main` is the
    website's `@container/main`, so the table folds Match and Date Added
    into the Job cell below its width as the website's does. The hand-made
    copies in `ui.tsx` (Notice, EmptyState, Tabs, ViewToggle, RowMenu) are
    gone. The rail keeps its own bolt until the shell moves onto the
    shared icons.
  - **Copy the website's markup, never redraw it by eye** (2026-12-01).
    The window can't import the website's components (another build, no
    shadcn), so a part is ported from its source class for class: the
    element tree, every class, and the shared parts it uses (shadcn's
    `TableHead`/`TableCell`, `text-roles.ts`, `fill-page.ts`). The first
    redrawn table put the select box in a 56px column of its own, with
    14px text and an 8px-round logo; the website has it in the Job cell,
    12px from a 4px-round logo, at 12px and 13px. **Then measure both**:
    one script reads the same boxes on workitjobs.ai (in Chrome) and on the
    window's page (Playwright, at the same table width): row and head
    heights, the box's size, corners and edge, the gaps from box to logo
    to title, font sizes and colours, filter and search sizes, and each
    column's start. A port is done when they match; after this port every
    one did, to 2px from a narrower table.
  - **The table is Up Next's**: a select box on every row and in the head
    (the website's 16px box, `PickBox`, in the Job cell), Job ruled off
    from the rest, Status, Resume, Match (the website's match badge), Date
    Added and ⋯; a head over each group with its caret
    that folds it, its glyph and count, and Remove All on Posting Closed.
    Its groups are the run's (Needs You, Ready to Submit, Filling, Queued,
    Posting Closed), finer than the website's In Progress and Queued: the
    window holds each form, so it knows which wait on the student.
  - **Picks and their bar** (`SelectionBar`, the website's): while any row
    is picked, the bar takes the filter row's place: the count, **Auto
    Apply** (starts the picked jobs of the WorkIt queue through
    `Bridge.start`, the queue screen's Start, which it replaced: "Starting…"
    until the run's board shows, or `notStarted` says why; during a run they
    join it and the toast says how many did) and **Remove**; Escape unpicks.
  - **Remove** (the bar, a row's ⋯, Remove All): a form being filled or held
    stops (asked first, in a notice: its form closes and nothing is
    submitted), a job of the run not started leaves the run
    (`Bridge.remove`), and a job of the WorkIt queue leaves the queue
    (`Bridge.dequeue`, DELETE `.../applications/{id}`, as the website's
    `dequeueJob`), with **Undo** in the toast (`dequeue(id, true)`, POST
    `.../applications`), which queues it again at the end. The toast holds
    an Undo for 8 s, as the website's does with an action.
  - **A row's status is its one action**, as on the website: the website's
    batch-tab colours and glyphs (Needs Your Input amber, Ready to Submit
    green, Filling blue), then what it asks or how long after a dot. A
    to-do's opens its card on the to-do page; a form being filled opens its
    live view (Watch). A job of the WorkIt queue has no status, as on the
    website (its group says it); one of the run not started yet says
    "Waiting to start" in grey. The ⋯ menu (`ui.RowMenu`): Fix Here or
    Watch on a to-do's form, Open the Posting, Stop Applying (asks first),
    Remove From This Run, Remove From Queue.
  - **A row** (Card View) is one job (`Tile`, the user's pick,
    2026-12-03, of a work list over the Jobs page's card): its logo, the
    role on one line with the company and the match under it, the line of
    steps (`FormSteps`, after the Tracker's `stage-steps.tsx`, each name
    over its dot) at one width, and its one button at one width, so the
    steps and the buttons make two columns down the list; then ⋯. About
    ten fit on a screen: the Jobs page's card took six screens for 18
    jobs, most of it facts the student weighed when they chose the job. **The steps are always Fill,
    Review and Submit** (`stepsOf`, the user's calls, 2026-12-03), and a
    step's name and dot say its state: upcoming, the bare verb on a
    hollow grey dot, and a queued job (on WorkIt or in the run) is all
    three, since a clock for the run's turns and a starting spinner meant
    nothing to the student; **a hold is always on Fill**, in the hold
    button's amber (`warning-button`) with an ink "!", so the dot and the
    button are one colour as Review's green is, whatever holds the form (a
    question, a captcha, a sign-in, a field to check, a code), since it
    is the student's to do before the form goes on; Filling and
    Submitting have a turning ring; a Ready to Submit job's Review is a
    dashed green circle, the student's review not started (a solid green
    dot read as done); done, the past tense (Filled, Reviewed, Submitted)
    on WorkIt's purple with a white check, the rail after it purple. **A step's name only changes tense, never to another
    word** (the user's call, 2026-12-03): "Needs You" and "Ready to
    Submit" in a step's place made the same spot read three ways on
    three cards, and hid which step had stopped. A screen reader hears
    the state with the name (`SAYS`). **Why:** the first spot was "Queued" on one card and
    "Filling" on another; a done step looked like the current one and
    took its colour, so a form ready to submit showed Filling and Ready
    to Submit both green. Purple is done because it is WorkIt's work
    finished, and the Tracker's Applied, where a submitted form goes, is
    purple. The tense, the check and the "!" carry the meaning with the
    colour. The website Tracker's line of steps keeps its own rule
    (every reached step in the current stage's colour, no check): the
    two differ until the Tracker's is brought to this one. A closed
    posting has no steps: it wears the website Tracker's solid ink
    Posting Closed pill (`applications/closed-saved.tsx`) in their place,
    its title in the body grey and its logo grey, and its Remove From
    Queue stays a full button. **Why** (the user's call, 2026-12-03): it
    looked like a queued card, and its steps promised a Ready to Submit
    that never comes. Greying the whole card, the first idea, was turned
    down: its text fell under 4.5:1, its one button looked disabled, a
    card already fades while it is removed, and grey alone fails WCAG
    1.4.1; the Tracker's pill says it in words. The button's colour says what kind of act it
    is, and every one has a glyph (the user's picks, 2026-12-03, from
    `acts.tsx`): **the kit's solid amber button** for anything held for
    the student (`warning-button`, made for it, with ink words, 10.5:1;
    `opensFor`: Answer 2 Questions with a chat bubble, Solve the
    Captcha with a shield, Sign In with its arrow, Enter the Code with an
    envelope, Check an Answer with a magnifying glass, Fix with a
    wrench); **filled green** (`positive`) for Review and Submit with a
    paper plane; **filled violet** for Auto Apply (a job of the WorkIt
    queue) with its bolt; **grey-bordered** for Watch (a form being
    filled or sent) with an eye and for Remove From Queue (a closed
    posting) with the website's trash can, since both only look or tidy.
    **Why these:** grey-bordered, the first look, was the row's own white
    and as grey as the step names; violet on every act made Fix look like
    Auto Apply; and of the ambers tried in the page, ink on the kit's
    bright amber read as odd, white on the deeper amber read as brown, and
    a true yellow (#facc15) was outside the kit and the loudest thing in
    the window, and the kit's soft amber was the one button in a row of
    filled ones that wasn't. The filled ones go past the kit's one filled button in
    sight (`frontend/docs/design.md`, "Which button look") on purpose.
    **Why the words name the act:** "Needs You" was said by the group,
    the step and its dot already, and Fix told a captcha from a field
    only once opened. The window's Jobs page
    cards draw the same button for a job in the run (`JobActions`, from
    `acts.tsx` and the stage's `opens`), so one job's button looks the
    same on both pages; a run that didn't go through offers a bordered
    See Why there. The
    groups come most urgent first (Needs You, Ready to Submit, Filling,
    Queued, Posting Closed). **Why, in one day of reviews:** four small
    cards across, each group on its own row, left most of the width empty
    and the picture too small to read; then one wide card a row was
    "abnormally large" (the user's words); then two a row, the picture
    beside the text, read as too rectangular. A grey line under the steps
    ("Needs your OK · just now") said the step again; the steps alone say
    it. One list with no groups was hard to scan, so the groups came back
    as List View's headings. A held form's card had
    two buttons to two places (Fix here on its picture and the to-do's
    button). The role was cut ("Software Engineer Intern,…"), and the
    cards had no match where the table's rows did. Then the Jobs page's card, with the form's
    picture on its right, then its six facts: six screens for 18 jobs, so
    the rows came (2026-12-03). **No picture in the list:** a form being
    filled or sent has Watch, which opens its live view, and a held
    one's Fix Here is in its ⋯; the list asks for no screens. The role is
    one line, cut off; its whole name is the link's title. Every row has
    the website's `border-surface` edge. While the queue is read, two row
    skeletons hold the place.
  - **Notices** over the toolbar are the website's amber notice
    (`ui.Notice`): today's use at the Usage cap (`AI_UP`), "N applications
    didn't go through." with See Why (the to-do page's list), and a queue
    WorkIt didn't answer. Why a run couldn't start (`status.said`, such as
    no general job-site password yet) is the notice's red `blocked` tone
    (KAN-1172), here and over the Jobs page's list: in amber, and as a
    grey line on Jobs, students pressed Auto Apply again without reading
    it. Chrome missing is `ChromeNotice`, amber, with
    Download Chrome.
  - **No Paste a Link and no how-it-works strip** (2026-12-01, the user's
    call): the website's page has neither, and each broke the match. A
    link pasted in belongs on the Jobs page, for a job it doesn't list,
    once that is designed to match the website; until then the window has
    no way to paste a link.
  - **Empty** is the website's empty state (`ui.EmptyState`): "Nothing
    Queued Yet" with Find Jobs; filters that match nothing, "No Matching
    Jobs" with Clear Filters.
  - **Still differs from the website's Queue tab** (a comparison of the
    two codes on 2026-12-01; the user's call: listed now, fixed later,
    each one discussed first). Waiting on a decision:
    1. **Add Jobs** (the website's filled button and its saved-jobs
       dialog) is missing: the window reads no saved jobs yet.
    2. **Status groups:** the website has In Progress, Queued and Posting
       Closed; the window splits In Progress into Needs You, Ready to
       Submit and Filling, in the groups, the Status filter and its chips.
    3. **The Resume cell:** the website's View (the preview) and Choose
       Resume (the picker); the window names the resume, else "Picked at
       Start", since it has no preview or picker.
    4. **The ⋯ menu:** the window lacks Change Resume and I Already
       Applied (Did You Apply?), and adds Fix Here or Watch, Open the
       Posting, Stop Applying and Remove From This Run.
    5. **A row's click:** the website opens the job's page, with a hover
       tint; the window's row does nothing, and its title opens the
       posting on the job site.
    6. **Notices:** the website's extension notice, its questions notice
       (Write Answers) and its closed-postings notice, between the filters
       and the table; the window's AI limit, run-stopped and "didn't go
       through" notices, all over the search.
    7. **The empty queue's words:** the website's "Add Jobs from your saved
       ones, or click Auto Apply on any job.", with no button; the
       window's own line and Find Jobs.
    8. **After Auto Apply:** the website's toast ("N jobs are filling in
       background tabs, five at a time."); the window's grey "Starting N
       applications…" line.
    9. **Stop Applying's question** under a row is the window's only.

    Clear-cut, to match the website:
    10. **The frame:** the website's title is in its bar and the tabs come
        first, in a 1440px column (`max-w-dashboard`, `py-6`); the window
        draws an h1 over the tabs, with no cap and `pt-10`.
    11. **A failed read:** the website's page-wide "Your Applications
        Aren't Loading Right Now"; the window's amber notice over an empty
        table.
    12. **Loading:** the website's skeleton of both toolbar rows and four
        rows; the window's one "Reading your Auto Apply queue…" row.
    13. **Toasts:** the website's stack of three, each with a close cross
        and paused on hover, announced politely; the window's one, with
        neither, as an alert.
    14. **Table Settings** shows in both views on the website, only in
        List View in the window.
    15. **Status words:** the website's "N Questions to Write", "Fill
        Failed", "Submitted" and "Tab Closed, Not Submitted" are missing;
        the window's "Waiting to start" is not Title Case. Where a state is
        the same, the words should be.
    16. **The picks' bar:** the trash is "Remove From Queue" on the
        website, "Remove" in the window.
    17. **Words:** "Up Next" on the website where the window says "your
        queue" (no matches, the search's label, All Filters' company
        search).
    18. **Date Added** shows the year for another year's date on the
        website, never in the window.
    19. **The table's height:** the website's scrolls in its card to the
        page's foot; the window's grows with the page.
    20. **Rows come in** 25 ms apart on the website, all at once in the
        window.
    21. **The list's name** for a screen reader ("Up Next") is missing.
  - The queue screen (`Start`, "What should we apply to?") is gone: the
    Queue tab does its work. Find jobs' "Paste a Link or Use Your Queue"
    (`PICK_SHORTCUTS`, off) went to the Queue tab, which has no paste box
    now: bring it back only as the Jobs page's own design.
- **The main page is Find jobs** (`App`'s `main`, 2026-11-30; home was):
  the window opens on it, and its logo and a tab pressed again go back to
  it. While a run goes it opens on Apply, since the window's page is loaded
  again as a run starts and ends. A window that can't read the student's
  matches opens on Apply. Home, with the to-do cards, is a click from its
  jobs: a Needs You tile on Apply ("Answer", "Fix", "Review and Submit",
  `Listed.opens`), or a card in Find jobs.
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
- **Application Info is the website's Application Info** (W11, KAN-957, 2026-11-29;
  Auto Apply's second tab since 2026-12-01, with no heading of its own;
  its menu in the website's order, Work Authorization first, then the
  window's own parts, Contact & Links and Education & Work, and it opens on
  the first, as the website's does: the Answer Bank led it until then;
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
    rows as the website's Answers From the WorkIt App. Shown only once it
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
    window less its rail (88px, 224px from 1280px). It is a media query, not a container one:
    a container's containment made the column the containing block of the
    pick bar, which is fixed to the window. Narrower (the 900px smallest
    window), Split View is the list alone in one white card, and a job
    opens by itself with Back, which goes back to where the list was. At
    the default 1280px the rail is the 224px panel (KAN-1133), so the list
    is narrower than the 376px it had beside the 88px rail, and each
    compact card shows its ring alone under Save (the website's below 26rem of card). **The frame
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
  - **The last six lists are kept** in memory (`kept` in `find.tsx`), each
    by its name (`listKey`), beside the filters, order, picks and hidden
    jobs, so coming back from another page, or to an order or filters used
    before, shows the list with no read (2026-12-07, KAN-1001: one list was
    kept, and Best Match to Newest and back read Best Match again). Six
    (`LISTS`, `keptLists`) holds both orders under a few filters; the
    oldest goes first, so they don't grow with each filter tried. **A kept
    list holds its first page only** (50 jobs, `PAGE`), and Load More goes
    on from there (2026-12-08): six lists of 500 jobs, every page loaded,
    measured 4 MB in the page and 8 MB in the Bridge, with 500 real
    WorkIt rows; six first pages are a tenth of that. The list shown keeps
    every page loaded while the window's page lives, so the student who
    comes back from another tab sees all of it; one switched away from, or
    brought back after a run, shows its first page. Each ages after 60 minutes (`FRESH_FOR`, the
    website's `LIST_FRESH_FOR`: the two change together), checked as the
    student comes back or changes a filter, since jobs close. **A run that
    starts or ends loads the window's page again** (`Bridge.show_board`),
    so the Bridge keeps all of it in memory, till another sign-in:
    `keep_find` the filters, order, picks and hidden jobs, `keep_list` each
    list's first page as it is read (as many, `FIND_LISTS`), and
    `find_kept` hands both to the new page. Until then the new page read
    the list again. **A kept list was read
    before the run that just ended**, so it still holds the jobs that run
    applied to, and the idle board after a run lists none of them. So the
    new page shows the lists only after its first read of WorkIt's stages
    (`readStages`, `landed`), which tells the jobs WorkIt has as applied.
    Only the lists wait: the filters, order and words come back at once,
    since a stages read can take WorkIt's 20 s, and the kept ones put back
    after it replaced what the student typed meanwhile (the review of
    2026-12-08). With no list kept, nothing waits. And
    `find_kept` marks `applied` each job whose record still waits for
    WorkIt (`_sent_waiting`, as `matches` marks it). When the stages read
    fails, the list is read again. A run that has its board
    takes its own jobs out of the picks (`_unpick`); one that couldn't
    start leaves them, to try again. A list of newest jobs shown for
    want of experiences (`emptyBank`) is never kept, and is read again as
    the student comes back to the window: told to add them on WorkIt, they
    still saw the notice for the hour. A hidden job comes back with Show
    the job you hid, under the list. A list's name leaves out an
    empty filter and the order picks were made in.
  - **A card follows its job through the run** (`inRun`, `Stage`,
    2026-11-29; it said only "In progress"): Waiting to start (or Starts
    when this run ends), Filling it out (or the step `words.step` knows:
    "Writing answers"), Checking the answers, then Filled, ready to submit,
    over a bar of four parts (`STEPS`). One that waits on the student says
    what it asks, in the Queue tab's words, and its button opens that to-do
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
    "Paste a Link or Use Your Queue" opens Auto Apply's Queue tab. **It and
    Add My Top 5 are off for now** (`find.tsx`'s `PICK_SHORTCUTS`,
    2026-12-01, the user's call): neither matched the website's Jobs page,
    which has no such buttons. `topPicks` stays.
- **Add jobs (decided, stories 33 and 41).** The caught-up card on the
  to-do page has Add jobs whenever no run is going (`addsJobs`), which goes
  to the Queue tab. The rail's Add Jobs tile went with the queue screen
  (2026-12-01): the Queue tab's picks do its work.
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
  (`worker._Planned.listed`). **Only the answers, never where each came
  from** (the user's call, 2026-12-16): a "Your profile" line under each
  told the student nothing to act on. The ones worth a glance come first,
  in groups named for what they are, in this order: Written answers (what
  WorkIt wrote), Work authorization, Demographics, Education, Pay, Files
  (`worker.topic`); the rest are behind "Show the other N answers", as
  Other answers. Each group is a list with hairlines, never a box per
  answer: the question in `ink-meta`, the answer beside it in `ink` at
  600, so the eye runs down one column of answers to check them (the
  design system's "rank with size and weight before colour"; violet
  boxes on every answer broke "violet means acts, never important"). An
  answer over 80 characters runs under its question at the body's
  weight, and one longer than 220 characters is cut at a word with Show
  more (`clip`). The columns need 36rem of the list's own width
  (`@xl/filled`); narrower, every answer runs under its question. `listed` never
  holds a secret (`records.SECRET`: a job-site password Apply made) or
  a file's path, only its name, and it reaches the page only through
  `/state`.
- **The Check card** (`toCheck`) lists every flag verifying says needs
  the student, each with its question, in WorkIt's words (`flagged`).
  With no flags it lists each part of the form's reasons of a kind it
  checks (`dashboard.to_check`) in the same words, never "Something went wrong" for a reason that names the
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
  on the Queue tab. Any other refusal stays a line. The earlier redesign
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
- **Usage (KAN-837).** At the rail's foot under Mode, on every page
  (`app.tsx`'s `UsageMeter`; the user's calls: in the top bar from
  2026-12-01, since it matters on every page and at each page's foot it was
  seldom seen; at the rail's foot from 2026-12-02, beside Mode). It is a
  ring round Auto Apply's bolt, since Auto Apply is what spends it, over
  the word Usage ("Today's AI" was turned down): the ring fills as the
  day's AI is used, with no number on the tile, and its name says the
  share ("Usage: 42% used today").
  A press opens the bell's own popover (`shared-ui/popover.tsx`) beside the
  rail, laid out as Claude's own usage reads (the user's call,
  2026-12-03): the title with when it resets in grey at its right, in the
  student's time ("Resets at 12:00 AM", `view.resetWords`), a bar, the
  share used as a number ("42% used today"), from 80% "You're close to
  today's limit.", and what the limit means (`view.AT_THE_LIMIT`: WorkIt
  still autofills the forms, but WorkIt AI stops writing and checking the
  answers; "forms still fill" said little). Until then it said what was
  left in words only ("Less than half left", 2026-12-02, since "65%" read
  as a quota), which told the student too little. Never a token count, which means nothing
  to a student. The window reads `usage` (`GET /apply-app/usage`) each minute,
  and again each time a form leaves "Still working on", so the ring moves on
  by what that form used. A failed reading keeps the last one, and an older
  reading that arrives late never moves the ring back. The share is rounded
  down: rounded, 79,700 of 80,000 read "100% used" while forms still
  filled. From 80% the ring turns amber and the words say "a little left". At the cap forms fill on without AI
  (`ask-model.md`), and the Queue tab alone says so, in a notice over its jobs
  (`view.aiUp`): "Your WorkIt AI usage is up. Form answers are not checked or
  filled by WorkIt AI, you should review them for accuracy." It shows only while
  the reading is at the cap, and goes at the reset (midnight UTC: 7 PM
  Eastern in winter, 8 PM in summer). Until 2026-12-08 it also stayed while a form filled at the cap
  (`no_ai`) waited on the student, which read as a limit that never reset
  (KAN-977). Such a form says so on its own card instead, the Submit card
  and the Check card alike, since both have Submit (`view.AI_OFF`): "Filled while WorkIt AI was off. Check these answers." A
  developer's run that waits at Claude's own limit
  (`rehearsal._after_the_limit`: its `paused_until` makes `run.paused`) has
  a banner on every page that says when it starts again; one refused
  mid-drive (Claude fill) reads "Stopped at today's limit. Try again once it
  resets", from UsageLimitHit's "Usage limit reached".
- **Stop and Remove, one application at a time** (KAN-957, 2026-11-29;
  KAN-874's Stop applying in the header, for the whole run, until then).
  On the Queue tab, each application whose form is open has Stop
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
  before and after each captcha wait; `tests/test_stop_one.py`): a press under way is
  never cut short, and nothing after it is made. A WorkIt model call under way
  (`/apply-app/ask`), or a wait to try one again, ends at once: the call runs on
  a helper thread, the fill hangs up its connection so WorkIt asks no more
  models, and drops whatever comes back (`stuck.call`, KAN-988,
  `docs/ask-model.md`). Every other WorkIt call still runs to its end (the
  tailored resume's read, up to 20 s a call), and so does a Developer
  checkout's `claude -p` call. A new slow call goes through `stuck.call` too. It ends by `stuck.LetGo`, a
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
- **Write It Myself, one essay or short question at a time** (KAN-1055,
  2026-12-15; `docs/held-forms.md`, "Write It Myself"). While a form
  fills, its Queue row lists each question WorkIt writes for the step now,
  with its stage in words (`words.STAGE`: not sent yet, planning, waiting
  for a fact from you, writing, checking, written, you'll write it) and a
  quiet Write It Myself. On a question WorkIt already sent to the model,
  the button first says that today's usage for it is spent, and that the
  answer box starts with what WorkIt wrote; the student then picks Write
  It Myself or Keep WorkIt's. The press posts `/write-myself`
  (`Dashboard.write_myself`): a rehearsal's filling form only, and only a
  question that still has a row. The rows go when the step's writing ends,
  so a later press is refused, never lost.
- **A job paused at a developer's usage limit hears Remove and Stop**
  (`_after_the_limit`'s `ended`; the Usage cap's wait too, till 2026-11-30):
  it slept to the reset, so a run whose last
  waiting job was removed at the cap went on for hours and took no other
  job (live, 2026-11-29).
- **A job the run can't take waits for it to end, in sight** (`run.later`,
  `Dashboard.later`, 2026-11-29). A run of CDP Workers takes no new link, so
  a job added during it goes into `Bridge._waiting` and starts the next run.
  The Queue tab lists it ("Starts when this run ends") with its Remove, and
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
- **Auto-submit** (ADR 0006, `apply.auto_submit`). With the Auto-submit
  switch on in Settings (off by default, in the Student build too since
  KAN-1037; a Developer checkout can set `auto_submit: true` in its
  policies.yaml), a held form that needs nobody counts down the wait
  the student picked in Settings (`auto_submit_wait`: 5, 10, 15, 30 or
  60 minutes, `tick_settings.WAITS`; 10 until they pick one) and then is
  pressed as Approve and submit presses it. Settings keeps the wait as it
  keeps the switch, and refuses one it doesn't offer, so a hand-edited
  app.json can't make the wait shorter. Its Review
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
  refused, never both (`Dashboard.auto_go`). So does a session the job
  site ends (`keepalive`, "the job site ended this form's session"): a
  wait of 15 minutes or more can outlast a site's idle limit.
  **The switch and the wait are read as Settings keeps them now, not as
  the Start read them** (`auto_submit.chosen`, KAN-1082 review, from
  where the profile's policies were read, `ApplicantProfile.policies_now`:
  app.json, or a Developer checkout's policies.yaml and the one beside
  its profile): each countdown reads both as it starts, and the switch
  again just before the press. Turning the switch off ends every
  countdown on screen at once (`Dashboard.cancel_every_auto`), and the
  read before the press catches one that started as it was turned off.
  Before, a student who turned it off during a run saw it off while Apply
  still pressed Submit. A switch or wait that can't be read is off. A
  developer's own wait in policies.yaml (any whole minutes above 0) is
  used and shown in Settings' list too; one that isn't is 10.
- **Review card, Approve and submit** (ADR 0006). A form ready to submit
  is a Review card: what was checked, what the Pre-submit review changed,
  the answers worth a look (written answers, work authorization,
  demographics, education, pay, files), and every other answer folded under What we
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
  `choices`: up to four options as buttons, more as a dropdown (KAN-1062: a
  long list of buttons filled the card), a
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
  with Cmd, Ctrl or Alt held. **The answer box takes more than one
  line** (KAN-1064, `sends`): Enter saves and Shift+Enter starts a new
  line, and the box grows a row per line up to 8 (to its text's height,
  wrapped lines too, where the web view knows `field-sizing`). The Enter
  that takes an IME's word never saves: the Mac's WebKit sends it with
  `isComposing` false and `keyCode` 229. It was a one-line
  input, so a short answer of two lines could not be typed.
- **`src/bridge.ts`** is the spec's bridge contract. `routes(token)`:
  `/state`, `/answer`, `/approve`, `/show/<k>`, `/fill-again`, `/let-go`,
  `/write-myself`, `/stop` and `/remove` through plain `fetch` with `X-Apply-Token`, which app_window's SHIM carries to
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
- **Look:** WorkIt's tokens, the website's own file:
  `src/theme.css` imports `frontend/src/shared-ui/tokens.css` (KAN-944,
  2026-12-01), where it held a hand copy of 62 of them until then. A
  token's change there reaches the window at its next `npm run build`,
  which the same PR commits. The window defines the two faces the tokens
  name (`--font-inter`, `--font-geist-mono`) and keeps only its own
  tokens beside them. Its card animation is `card-rise`, never `rise`,
  which the shared tokens name. Inter's Latin subset is inlined.
- **The website's parts, not copies** (KAN-944): `ui.tsx`'s `cx` is the
  website's `cn` (`frontend/src/shared-ui/cn.ts`), and a part both apps
  draw is imported from `frontend/src/shared-ui/` (the Apply tab's AI
  usage warning is its `Notice`), never copied into `src/`. A package a
  shared part imports joins the window in four places
  (`frontend/src/shared-ui/CLAUDE.md`, Rules). `npm test` ends with
  `scripts/shared-check.mjs` (every shared file bundles with this
  folder's packages alone), and the build fails on a shipped package
  that `licenses.json` doesn't name. The page
  follows `frontend/docs/design.md`: the type scale's `text-*` tokens, its
  radii and shadows, no hex, px or arbitrary value. Its own tokens are
  `--container-window` (its column) and `--color-updates-tint` (a logo
  tile's pink, beside the website's tints).
