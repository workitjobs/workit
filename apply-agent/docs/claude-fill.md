# Claude fill and form pages

Reference for Apply, reached from `apply-agent/CLAUDE.md`. Paths are relative to `apply-agent/`. A change in this area updates this file in the same PR.

## Claude fill

- Claude fill stops at the form's last step and names the button that
  sends; it never clicks it. A PreToolUse hook (`apply.send_click`, passed
  with `--settings` in `claude_cli.drive`) refuses a click Claude names as
  that button, with word to stop. A click the drive guard still blocked on
  the button Claude then names as the submit leaves the form filled
  (`claude_fill._only_its_submit`); any other block is a Handoff.
- A step where Claude names no Next and no button that sends is a Handoff
  (KAN-636), unless plain code finds the job system's own last-step Submit
  (`claude_fill.LAST_STEP_SUBMIT`: Oracle Recruiting's pagination Submit,
  whose words come from i18n). It must show, be enabled (plain code waits
  up to `SUBMIT_SETTLES_S` while Oracle disables it to check the last
  answers), and be the one button of its words. Then the form is held at its last step as when
  Claude names it: nothing presses it until Approve and submit.
- Claude's stop for a captcha holds the fill only when Apply's own check
  sees the challenge or its box showing to a person (`captcha.shows`,
  `captcha.unsolved`; KAN-760, `docs/captchas-and-bot-blocks.md`). Else
  Claude is told that no challenge is open (`NO_CAPTCHA`) and drives once
  more, and a second such stop is a Handoff (`UNSEEN_CAPTCHA`). The rules
  tell Claude that an invisible captcha's frame or its words in the
  snapshot ("Please try again", "Verify") don't stop it.
- Claude's "blocked" on a page that shows a provider sign-in ("Sign in using Google" and the like) is
  a Needs sign-in Handoff, read by plain code, never Claude's free-text reason (KAN-763,
  `docs/sign-in.md`). Its pause goes on by itself once Lisul signs in.
- Only what the drive guard blocked during that drive stops it. A block of
  an earlier drive was its Handoff already: after Lisul's Resume, the next
  read or fill goes on (LinkedIn's SmartRecruiters page posts a form of its
  own while Claude reads it).
- A careers page that embeds a Greenhouse form goes to the Greenhouse Filler
  (`greenhouse.board_behind`): by `?gh_jid=`, or by a job id in its path
  that the job API says is shown on that same host (Roblox). The board is
  guessed from the company and host, then read from the page itself where
  those miss: IXL's own form calls the job API for `ixllearning` (KAN-980),
  and its job page names it in a script string with escaped slashes
  (`\/v1\/boards\/`, read as plain ones since 2026-12-06),
  and the board is kept only if Greenhouse has the job. **A board the page
  names must also show that job on the link's own host** (KAN-1033): a
  page's text is anyone's to write, and a link that carried another
  board's name and job id, on a page that repeats its address, would send
  the student's answers to that board's form. Failing that,
  `embedded.form_behind` opens a page of no known job system, reads its
  frames (after one click on its Apply button outside any form) and sends an
  embedded Greenhouse, Lever or Ashby form to that system's Filler. Claude
  fill is only the fallback.
- A careers page that frames another known job system's form (ADP, UKG, Dayforce, Taleo, SuccessFactors, Phenom,
  iCIMS, Workday, Jobvite, SmartRecruiters, Avature, BrassRing...) gets the frame's own URL as the Posting's link, with
  its id, company and role kept (KAN-797, `embedded.framed`). The Worker opens it as its own top page, and Claude fill
  fills it there, files and all. In the frame, PR 556's rule closed it to every press, so such a form was handed over.
  The URL is opened only when it is the frame's as the browser loaded it (never an attribute the page wrote), https on
  a known job system's host (`KNOWN_HOSTS`: `upload_origin.JOB_SYSTEM_HOSTS` and `FRAMED_HOSTS`; no user part, no
  other port), with every frame above it of the top page's own origin, and the frame shows a field or an Apply
  button. The Fill engine's `jobOf` is not used: it names `?ats=workday` on any host Workday's. A sign-in frame (a
  sign-in word in its path or query, or a password box) is never opened: it stays the applicant's. Any other frame of
  another site leaves the Posting as it is, and the fill hands it over as before. Each trick a page could use to steer
  the opened URL is a case in `tests/test_embedded.py` (`HOSTILE`). What stays open: a job system's host serves every
  tenant, so a hostile careers page can frame another tenant's posting, and Apply fills that one (as `upload_origin`
  notes for files).
- A profile pop-up before the application is never the form's last page
  (KAN-647). When the button Claude names as the one that sends sits in an
  open dialog that is a profile step and nothing more
  (`submit_guard.PROFILE_DIALOG`: titled "Create your profile" or the like,
  naming no application, job or role; no file, essay, box, choice or
  password in it; and no form field of the page's own behind it), and the
  button names no application, plain code presses it
  (Microsoft's names it Submit; `_through_profile_step`) under
  `DriveGuard.let_profile_click()`, which lets that dialog's button through
  the drive and rehearsal guards and nothing else, waits for the dialog to
  go, and the fill goes on to the real form. A button that holds a frame
  is never pressed (`DriveGuard.may_press`, KAN-710).
- A form's Apply button sends, but for a posting's Apply that only opens the application (KAN-725,
  `opens`): TAL.net's posting posts a form of its anti-forgery token alone to `.../opp/<id>/apply/<lang>`.
  Only on a job system proven to open the form there and send nothing: TAL.net alone for now
  (`claude_fill.OPENS_ONLY`, and the guard's own `START_HOSTS`, kept the same; a host joins both only
  once its posting is proven so). Claude fill vouches for the page only at its first drive, on the
  Posting's own URL (`DriveGuard.let_start_click`), in the top frame alone. The vouch is the guards' own
  state (`start`, set by `submit_guard.control` in both guards, cleared by `arm()`), never a `window`
  flag: a page that sets `__applyStartClick`, or sends a control event without the run's token, changes
  nothing (KAN-710). Then Apply's own press of that button (a trusted click, or a plain Worker's marked
  one; never a page script's click) goes through once, while its words name no send, its form holds a
  hidden token (named as one and naming nothing that sends: no `finalSubmitToken`) and buttons and nothing else, bound for its own origin and no final URL, no field on the
  page holds an answer, and the page shows no draft, review or saved-profile apply (`DRAFT` in its text,
  `HEADED` in its title or headings). A key, input or change, a click on anything but that Apply or a
  cookie banner's button, or the page changing its URL by script (the `navigate` event) takes the word
  back. A frame takes back the top page's word by an event of its guard's (`__<key>Unvouch`), which any
  page may send, since it can only take the word away. Once the Apply went through, only that form's own
  submission goes, once, still a token alone: the guard sends its own copy of it (the hidden fields and the
  button's name), and each guard lets that one post leave (`startPost`, at its `navigate` event) only with
  those entries, to that form's target, and only one such post is let go at all (`startSent`), never one
  into a frame (PR 477's second review: the page's own copies, posted into a frame of its own, each went).
  Nothing else is posted to the site (its other subdomains too) from
  that page. A reopened form's and every later page's Apply stay blocked: the word is gone with the
  Posting's document. Elsewhere a posting's Apply may apply at once from a profile the site holds, in any
  words, so it stays blocked there. Without this, Claude's first click on TAL.net's posting was a Handoff
  with no field filled. Still open: an answer typed in another site's frame on the Posting's page can't
  take the word back, since that frame can't reach the top page's guard.
- A POST to a final application URL stays blocked under plain code's Next and profile clicks (KAN-639,
  `postsFinal`). A path ending in `/apply` is final by its name alone, so there a Next goes on only when
  the page says steps remain ("Step 2 of 5", or a list past its `aria-current=step` item) where a person
  sees it (a readable size, on the page, not clipped away: KAN-710), the form has no button that sends
  (KAN-656), and the button plain code pressed sends it: never a script's post or a step list's link.
  **What no guard can tell:** a last step whose only button says Next, which posts to a URL that names no
  submit, looks like any other step, so plain code's press would send it. Nothing on such a page says it is the
  last one (`submit_guard.py`'s docstring has the same limit for a page's own saves).
- Plain code's press (KAN-710): `DriveGuard.let_account_click(element)` arms the account click with the
  element, in that element's frame alone, on a plain Worker too. There the press is the extension's click
  right after its touch on that same element (`page/dom.js`'s `touch`, sent between mouseup and click; PR
  477's second review found a touch on the window, before the pointer events, let a page's pointerdown
  handler click its own button and have that count). A touch on the window only shows the note. It returns False, and plain code hands off unpressed, when the element holds
  a frame. The guard lets a form post only for a press that lands on that element in that frame: the pressed
  button's own submission, the pressed element's own form, or (for a Next in no form) a form that shows a
  field of the step, posted while the click is still dispatched. A form with any button that sends (hidden,
  another language, outside it by `form=`, an input with no value, an icon with a title, a role=button), or
  that had one as the press landed, never posts under it, whatever its submitter says. A form in a shadow
  root never posts as a step. A link's `ping` never leaves a guarded page: the guard takes it off as the link
  is clicked (in a shadow root, or by a script's `click()` on a link in no document, too) and refuses any
  script that sets one.
- The guards' state (KAN-710) is in each guard's closure, never on `window`: lifted, held, paused (an
  emailed code), the account, profile and upload allowances, Ask's, the captcha frame's, the Posting's Apply's vouch (KAN-725). Apply sets it only
  with `submit_guard.control`: an event named with a per-run token (`TOKENS`), sent from a CDP isolated world
  (`Page.createIsolatedWorld`), the worker extension's isolated world (`guard.control`), or an init script
  (`_init`) before any page code. The rehearsal guard tells Apply of Lisul's own presses (his Submit, Fill
  again, Dismiss) by a console line with the token (`TELL_PREFIX`), or on a plain Worker an event the relay
  hears (`TELL_TYPE`): no page can call those, as it could call a binding. Each secret is a random value of its
  own (`TOKENS` for the controls, `TOUCHES`, `TELL`), and the install mark each guard leaves on `window`
  (`MARKS`), which any page can read, names none of them: PR 477's second review found the mark carried the
  control's token, so a page could lift both guards.
- The drive guard runs before each page's code (PR 477's second and third reviews): `on_open`, which a
  Worker calls on every page before its first load, puts its init script on the context there
  (`DRIVE_AT_OPEN`), in a live run and in a rehearsal, and `guard()` puts it on before its reload. That
  copy starts lifted, as no guard, so a Filler's own submit in a live run goes on as ever, and it takes no
  lift until it is armed (a rehearsal's `rearm()` of a page no `DriveGuard` drove leaves it as it was).
  `DriveGuard` arms it (`arm`), with Lisul's opt-ins (`optSms`, `optMarketing`, from his tick settings by
  `tick_settings.opt_ins`: `optSms` is `texts`, and `optMarketing` needs `marketing` and `job_alerts` both, since
  the guard's marketing words take in job alerts; KAN-1037), by the control in the open
  document and in every other page of the context (a pop-up the page opened before), and by an init script
  for each document after. A page that `lift()` or a `DriveGuard` set already keeps what it has, so Lisul's
  held page stays his. Only Apply's control changes it. So a rehearsal's page never gets the drive guard's
  full copy after its own code: PR 477's third review found a page that heard the control's name there kept
  it in `sessionStorage` and lifted the drive guard in each later document. A page opened before either
  (none that a Worker opens) gets a block-only copy (`LATE`): one evaluated after the page's code, which may
  have wrapped `addEventListener` and heard its control event's name, takes no lift and no allowance
  (account, profile, upload, start, Ask's tick, an opt-in), so a send there is left to Lisul. A page that
  replaced a built-in the guard reads with before such a copy came defeats it. The guard takes every
  built-in it reads with before any page code, and a guard listener that throws blocks what it judged.
- On a plain Worker the drive guard is one registration, `drive`, for every tab of the Worker, which
  `DriveGuard`'s armed one replaces. Once a `DriveGuard` has armed it, a later `on_open` (a second form sent
  in with `--into`) keeps it: PR 477's third review found on_open's lifted copy took its place and lifted
  the first form's guard in its next document. So a new tab on that Worker starts armed, and a plain
  Filler's own submit there is blocked until `guard.reset` (fail closed). Still open on a plain Worker:
  `asking` and `driving` reach only the open document (no init script carries them to the next one, as
  `_init` does on CDP); `plain.tools` judges each of Ask's presses and refuses each action on a captcha
  (KAN-617) all the same. The tokens are per process, not per run: no copy put in after a page's code
  takes a lift, so a page that heard one can only block more.
- Each form post is judged again as it leaves (KAN-710): at its `navigate` event, with the URL and entries
  it really carries. Entries its own fields don't make (a `formdata` handler's), a final URL, or a form that
  had a Submit, are cancelled there. URLs resolve against the document's base; an empty action or formaction
  is the page's own URL. A sign-in relay is only the top page's own post into itself, once the page loaded.
  fetch makes its request once and sends that one. fetchLater keeps none while a guard is on (the review of
  KAN-957): the browser sends it later, or as the page closes, where nothing is left to judge it, and Playwright
  routes none of it. It is refused as past its quota, and noted only when it is the application's. XHR's and the beacon's bodies are read too: a string,
  URLSearchParams, bytes (an ArrayBuffer or a view of one) or form data's entries (PR 477's third review:
  Ashby's multipart `operations` by XHR or beacon went unread); a Blob or a document, which can't be read
  at once, is refused in a non-GET to Ashby, whose submit is named only in its body (PR 477's second
  review). A form
  in another site's frame (a sandboxed one runs no guard) that posts into the top page is beyond the
  guard: the browser fires no `navigate` event for a navigation another site's document starts. A profile pop-up may post to its own page there. A known final URL
  (Lever's, Greenhouse's, a segment with `submit`) never goes, whatever the page says. TAL.net's
  (`/eform/<n>/page/<k>`, `save_page`), Oracle's (`/apply/section/<n>`, `/apply/email`), iCIMS's, Workday's
  (`/apply/applyManually`) and Microsoft's (`/careers/job/<id>`) URLs match no final rule at all
  (`tests/test_submit_guard.py -k every_real_step`). On a plain Worker the declarativeNetRequest rule on
  `/apply` still blocks such a step (it can't read the page), so that Next hands off and nothing is sent.
- Before each Next, plain code checks what the step shows (`cant_be_right`, KAN-652): an address part
  holding a whole address, or a school's start year after this one. It reads every visible box of the
  step (`_on_step`, `STEP_VALUES`), not only the ones Apply filled, so a value an earlier run saved
  is checked too; a label that shows twice (a home and a campus address) is numbered, "#7: City/Town".
  Address line 1 holding a whole address is wrong too when the step asks a part of it (City, State
  or Zip, KAN-684). A bare "Start date" beside school
  fields may be the internship's, so it stops the fill only in a section headed clearly as education
  (`_sections`, `clearly_education`) or at a year past `PLAUSIBLE_YEARS` (KAN-659).
- A question Claude finds on a step (`unlisted`, then MoreQuestions) belongs to that step
  (`_found_at`). Once the fill has gone past it, its answer is never sent to a later step: TAL.net's
  Save and Continue goes on with a required box blank, and Lisul's answer came steps later
  (KAN-687). It is `left_behind` instead. The Worker holds the form for it ("Not filled: ... its
  answer came after the form saved its step without it"). A rehearsal lists it as left blank and,
  once held, fills it on its own step through the window's in-place fill (`docs/held-forms.md`,
  KAN-686). A question the read pass listed has no step of its own and is carried on as before.
- A file that brings on a consent dialog (Microsoft's Eightfold "Data Privacy Notice": I understand /
  Cancel) is the applicant's to let go (KAN-768). Plain code (`attach.attach_resume`, `attach.CONSENT`) gives
  the file, sees the dialog, presses none of its buttons (Cancel drops the file, and Claude's Cancel left the
  Resume empty on 2026-11-10), and raises `attach.Consent`, a Handoff: 'Press "I understand" on the "Data
  Privacy Notice" dialog yourself ..., then press Resume'. On Resume the fill attaches again, and finds the file
  his press let through. A dialog still open is never given another file, and the pop-up clearer
  (`clear_pop_up`) never closes one. A cookie banner is no such dialog. On a plain Worker, Claude's
  `browser_click` refuses any button in such a dialog, and `browser_file_upload` tells Claude to stop when its
  file brought one on (`plain.tools.CONSENT`). `CONSENT` is a fixed function (`plain/fixed.py`): run `apply
  plain prepare` (or seed again) before a plain Worker uses it.
- A file goes only to the form's own site (KAN-795, `apply.upload_origin`): the top frame, a frame of the top
  frame's own origin, or a job system's embedded form (`JOB_SYSTEM_HOSTS`: Greenhouse's
  `job-boards.greenhouse.io/embed/job_app`, an iCIMS careers frame, Ashby's embed), and every frame between it and
  the top is the top's own origin. An adversarial review found that Claude's upload tool and plain code gave a file
  to an input in any frame, so a hostile page's frame from another site could take the resume. PR 556's review then
  found five more ways, each now a hostile page in `tests/test_upload_origin.py`: a job system's form inside another
  site's frame (a free tenant's form), a dispatched click on a detached input, a closed shadow root's slotted
  label, a scriptless sandboxed frame that a scripted parent reads, and a pop-up that another site's frame opens.
  - Every place a file is set checks the frame where and as it sets: `upload_origin.give` on a CDP Worker (the
    input's ElementHandle first, so a frame that navigated meanwhile fails the set; a pop-up whose opener page is of
    another site is refused), page/dom.js's `files` and ops/tile.js's `chooser.set` on a plain Worker. Plain code
    (`attach_resume`) skips such frames, and one whose only resume input is there raises `upload_origin.Elsewhere`.
  - While a guard is on, a frame that may not take a file is closed to every press, so Claude (Playwright MCP's own
    set is unchecked) gets no chooser there and opens nothing from there (PR 556's re-review: a declarative closed
    shadow root, a pop-up chain, a pop-up with no opener, a sandbox flipped then un-fenced). Every click is
    cancelled at the window and at each shadow root the page makes or reaches (`attachShadow`,
    `ElementInternals.shadowRoot`); a script's `click()`, `showPicker()`, dispatched click, `window.open()` and form
    submission are refused; every frame in it is `inert`. A frame that runs no script (a sandbox without
    `allow-scripts`) runs no guard, so it is `inert` anywhere. A fenced frame stays `inert` until the hand-over,
    whatever its attributes say later. A top frame whose opener is a frame is such a frame. The guard notes
    `upload_origin.BLOCKED` for a picker and "a click in another site's frame" for any other press, and Claude fill
    hands the form over. The cost: Claude can press nothing in another site's frame (a Google sign-in button's frame
    too). A known job system's framed form is opened as its own page first (KAN-797, above), so this cost falls
    only on an unknown site's frame. The guard's block is off only on a page handed to Lisul (`lift()` with its note), never for the drive
    guard's lifted copy at open.
  - On a plain Worker, `browser_file_upload` also refuses such a frame and a tab of another origin than the drive's
    own, and the input must be the one the chooser opened for: `plain.tools` pins it in the isolated world when a
    tool's answer first shows the chooser, and a script's new input with the old one's mark gets nothing
    (`SWAPPED`). Lisul's own pick from a tile goes where he picked it.
  - `give` refuses a pop-up with a page of another origin anywhere up its chain of openers (Playwright knows the
    opener even under COOP or `noopener`).
  - What stays open: a job system's host serves every tenant's form, so a hostile top page could embed another
    board's form (no worse than its own input).
- Eightfold's dropdowns are toggles: a click on the option a list already holds (`aria-selected`) empties the
  field (KAN-767; Microsoft's "worked with Microsoft" and "subsidiary" went blank so in an Ask). On a plain Worker
  `browser_click` makes no click on an option its single-choice list holds already (`plain.tools.PICKED`) and
  tells Claude so. The engine's Eightfold Filler leaves such a dropdown alone too. A CDP Worker's Playwright MCP has
  no such rule yet.
- A label the page shows on more fields than Apply knows is another section's question (KAN-642), but a
  radio or checkbox group is one field, however many of its options the page labels with the question
  (`_labelled_fields`), and a label is named as another section's at most once on a step (`_sectioned`, by
  step and entries added). Claude lists a question it wasn't given to fill again in every round. On
  JPMorgan's Oracle form (2026-11-10), each round named Ethnicity, Gender, Veteran Status and the military
  questions again under new names, about 45 times, till the fill's cap of 300 turns and 6,000,000 tokens
  (KAN-788).
- Each fill session gets every file the plan gives the form, not only that round's (KAN-789): a slot an earlier
  round filled may need its file again, and Claude's upload tool sees only the files passed to it. The résumé that
  plain code attached is never passed, so Claude can't put it in another slot.
- Dropdowns that list their choices only once opened are read and picked
  by plain code (`_with_options`, `_pick_in_comboboxes`). Each one's name is
  read off the very element Playwright clicks (`_comboboxes`), never from a
  page script's own list: the two counted visibility apart on Microsoft's
  profile step, and each question opened its neighbour (KAN-646). The name is
  the element's ARIA name, else its `<label>`: Oracle's cx-select names its box
  only by `<label for>`, so plain code found no Oracle dropdown and Claude clicked
  each one, leaving Honeywell's required Country empty (2026-11-25). A label read
  under its section's heading ("Address: Country") also fits the dropdown named
  by the part after it, and a box that shows its choice only as its value
  (Oracle's) reads back as picked, as does one that shows only the code of a
  "<code> (<name>)" choice (Oracle's phone "+1 (United States)" shows "+1"; read
  as unpicked, BGC's went to Claude each round, 2026-11-27). An option a click can't reach is pressed on
  its own element (`_press_option`, the engine's `press`): Oracle's required
  field's error paragraph lay over the open graduation month list and took every
  click on its options.
- A dropdown that lists nothing until searched (Oracle's address City, County
  and Zip Code, read with no choices) is searched by plain code
  (`_search_pick`): it types the answer and picks the one option whose first
  comma part is the answer, else the one whose other parts the plan also gives
  ("Springfield, Sangamon, IL" for a plan with Sangamon and IL). Two that fit, or
  none, and it clears the typed words and leaves the field to Claude. Skipped
  before, Honeywell's three took Claude 21 turns and 5 million tokens
  (2026-11-27).
  Such a box's first places, listed when it opens unsearched, are never read
  as its choices (`_searched`: Oracle's geography fields but Country): read so,
  County's first 500 held no applicant's county, and the plan left all three
  blank. An answer that names a whole option ("Springfield, Sangamon, IL")
  fits that option, and a box that already shows its place is never pressed
  again (a press on the picked option empties it). "Address: County" is
  planned as the bare "County", never as the home address's.
- A box the job site locked (read-only) that already shows its answer
  (Oracle's email once signed in) is read back by plain code and never given
  to Claude: its fill failed, and every field of the same batch with it.
- A choice question asked as a group of checkboxes (Oracle's races) is ticked by
  plain code too (`_tick_in_groups`), after the dropdowns: the group's name is its
  `aria-labelledby`, `aria-label` or legend, its options are its boxes' labels,
  and `_with_options` gives the planner those options. It ticks only choices the
  group lists, never unticks a box, and skips attestations and radio groups,
  which stay Claude's. Oracle's Ethnicity group is one box beside the race list:
  read without its options, its question took the race (Honeywell's, 2026-11-25).
- A text box whose placeholder is a date format ("YYYY-MM") gets that format after its label,
  "(YYYY-MM)", as the planner reads a format (`_with_formats`, KAN-714): Amazon's graduation month box
  says its format only there, and refused "May 2028". (amazon.jobs has its own Filler since KAN-765:
  `docs/fill-engine.md`.)
- A date Claude fills is typed in the box's format and left; one that then shows an error, stays empty or reads
  back another date is picked with its calendar and read back (FILL's date rule, KAN-716). amazon.jobs held no
  typed date and held every date picked from its calendar, which a later page can show a day early: Claude lists
  that in `for_lisul` and never picks another day to make up for it. Workday's dates are the Fill engine's: it
  picks a date its "current value is" line doesn't hold as typed from Workday's Calendar (`docs/fill-engine.md`).
- On a plain Worker (KAN-612; a PortPage, no CDP), `claude_cli.drive` gives
  `claude -p` Apply's own MCP server under the same name, `playwright`
  (`apply.plain.mcp`, a stdio relay, and `apply.plain.tools`, which runs
  each tool on the page through the Worker's port). Its tools are Playwright
  MCP's, by name and input (`apply/plain/mcp_tools.json`, from
  @playwright/mcp@0.0.83's own list), so the prompts, `BROWSER_TOOLS`,
  `NO_BROWSER_TOOLS` and the `send_click` hook don't change. Keep that file
  in step with `PLAYWRIGHT_MCP` when the pin moves. Dialogs are answered as
  they open (`browser_handle_dialog` sets the next answer), and a file is
  attached only to a chooser a click opened and only from the drive's own
  folder. The CDP-only calls and their stand-ins are listed in
  `docs/plain-workers/PROTOCOL.md` ("Ops (S6)"). Test with
  `tests/test_plain_claude.py`.
- A section of jobs or schools is read as "Work Experience (entries)" or "Education (entries)", also one
  that shows entries as cards an old profile on the job site left (Oracle's, Workday's My Experience,
  Amazon's tabs, KAN-762). Its fill gets the profile's jobs and school in an `<entries>` block
  (`entry_history`), and Claude deletes each entry no item names, sets the title and dates of each one an
  item names, and for a job held now ticks its current-job box before the dates and leaves the end empty
  (Oracle refused a start typed after an old end: "Enter a date that's on or before {END_DATE}"). Each
  entry's current-job box comes before its dates in `<fields>` too (the engine's `currentFirst`). An entry
  Claude couldn't delete (`entries_kept`) holds the form: "Verify: Remove this entry, which your profile
  doesn't list: ..." (`ClaudeFill.extra_entries`, `worker.EXTRA_ENTRY`). Verifying holds a section read back
  with more entries than planned too (`docs/held-forms.md`).
- A jobs or schools section with fewer entries than planned has its add button pressed by plain code, by the name
  Claude gives it (`add_button`, `steps._the_add`, KAN-728): the first such section's on the page. A jobs section
  Claude names by its own heading ("Experience (entries)", SmartRecruiters') is read as "Work Experience", the name
  the Fill engine answers (`_entry_label`). An entry that opens in an editor of its own (SmartRecruiters') is kept
  only once its own Save is pressed, which Claude does before it reads the section's count back. Where several visible buttons share that name
  (SmartRecruiters' "Add" in Experience and in Education, live 2026-11-27), the one pressed is the one whose
  part of the page (the widest around it with no other such button) has an aria-label or first heading with a
  word of the short section's name ("Work Experience"). None, or more than one, stays a Handoff. The look crosses
  shadow roots: SmartRecruiters' "Add" is an spl-button's own button, named by its host's aria-label ("Add experience
  entry"), and a step's fields are read in shadow roots too (`steps.FIELDS_SHOWN`), where its spl-inputs hold them.

## Form pages

- A Filler with a `form_url(url)` method names the page that holds its
  form. The Worker opens that page, not the posting link. Lever's form is
  on `/apply`; a link without it opens the job description. So is
  Workable's (KAN-839): its posting link, the one WorkIt's Jobs page and
  Workable's widget give, opens the job's overview, which holds only a
  link to the form, and the Filler waited there for a Submit that never
  showed. Both take the engine's `form` for the link (`job_of`).
- A Workday step that Save and Continue refuses ("won't leave its ... step")
  is filled once more, after a second's wait, and saved again; a second
  refusal is the Handoff. ASML's Application Questions showed every pick,
  yet Workday held two of them empty (`WorkdayFiller.fill`).
- Workday may answer Save and Continue with its error page, "Something
  went wrong. Please refresh the page and then try again." That page is
  Workday's React error boundary: the page's own script threw. It is not a
  refused answer, which shows as a "Page Error" banner. The engine's `next`
  names it at once ("showed its error page"). Before, it waited 30 s and
  failed the Application, since the progress bar still named the step
  (NVIDIA's My Experience, 2026-11-10, KAN-758). Apply reloads the page, as
  it asks, and goes on from the step the reload shows. It fills that step
  again if it is the same one. A second error page on the step is the
  Handoff (`WorkdayFiller._save_and_continue`).
