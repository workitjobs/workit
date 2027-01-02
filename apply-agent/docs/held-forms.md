# Held forms: verifying, Resume, Regenerate, Ask Claude and Needs you

Reference for Apply, reached from `apply-agent/CLAUDE.md`. Paths are relative to `apply-agent/`. A change in this area updates this file in the same PR.

## Verifying a filled form (KAN-549)

After Apply fills a form, and before any submit, the Worker verifies it
(`worker._Planned.verify`, `verify.check`). This is the last part of the
Pre-submit check. It applies to rehearsals and to live runs. It only
reads: it does not click, type or submit.

- `apply_to(on_verify=...)` gets `None` when verifying starts, then the
  `verify.Verification`. The rehearsal and the Orchestrator send it to the
  window with `verify.verifying()`: the tile shows "Verifying…" with a
  spinner, then "Verified" with a check mark, or "Verified with N items
  that need you".
- Plain code makes the checks: a blank field that is not a Missing fact
  and not left blank on purpose (`_Planned.left`), the read-back
  (`fill_engine.readback_problems`), an empty file or a file in the wrong
  field, a value that is not one of the field's options, a graduation
  year that is not the profile's or a span of months that does not hold
  its month (never a high school's graduation: `verify.OTHER_SCHOOL`), a start date in the past, pay out of the
  posting's range (else off `compensation.fallback_hourly`), and in each
  essay a wrong pronoun or name for the applicant and another company's
  name (`verify.COMPANIES` and the policies' companies, less any that the
  sources or the posting name). A field that the engine's plan left blank
  because the profile has none of it (no minor: `education.minors: []`)
  and that offers no None, but that still shows a value, holds as a
  leftover (`verify._leftovers`, `fill_engine.left_as_none`): an old
  profile on the job site carried it over (Amazon's Minor, KAN-754). A
  None or N/A that the plan picked and the page does not show is the
  read-back's flag. A field whose fact the profile only lacks is never a
  leftover. Entries an old profile on the job site carried over hold as
  leftovers too (`verify._extra_entries`, KAN-762): a jobs or schools
  section read back with more entries than the plan gave it (JPMorgan's
  Oracle kept a Princeton entry the profile doesn't list), and an employer
  field of a work entry Apply didn't fill that names no job on file.
  **A value Apply did not put there holds** (`sent_capture.not_ours`,
  `verify._not_ours`, KAN-860). The engine reads back only the fields it
  filled, so a value the job system put in a field Apply left blank
  (Lever reads the resume and fills "Other website") was seen by
  nothing: the form was Verified, with a note that the field was blank.
  After the fill, each field with no answer is read once more, and only
  where the page holds it under its own id or name: one found by its
  label's words may be another question's. On a form of steps that reads
  the last step alone. The value is in the Record and in What we filled,
  marked, and never goes to the Pre-submit review's model. A Missing
  fact and a box that is the student's to tick or sign get no such flag.
  The engine reads Greenhouse's location from the form's own state, not
  from the text of its box. A place that the box shows but that the form
  does not hold reads back blank, so the read-back flags it. Submit
  refuses such a place with "Please enter your location" (Addepar's).
  Claude makes only the judgment checks, in
  the Pre-submit review call (`presubmit.SYSTEM`: contradictions, wrong
  answers); its findings join the flags. Its `<profile>` block holds
  the facts as the plan read them, the Tracker's past applications too
  (`docs/fill-engine.md`, KAN-753). **It reads only what the form's answers
  came from** (KAN-774): the Story bank, Stock answers, Company material
  and the posting's description only when the form has an essay; else
  the profile (`essays.profile_sources`), which every one-off draft on
  the form came from, and the posting's company, role and pay
  (`description.head`). A form that takes an earlier form's model draft
  from the Answer bank also gets the Story bank and Stock answers: that
  draft may quote them, and a false flag would take a true answer out of
  the bank (`drop_flagged`). A
  typed field holding a contact detail, a link or a job's description
  (Workday's Role Description) copied from the profile as it is
  (`presubmit.copied`) is not sent: the read-back checks it. A field
  with options always is, since a rule picked it. With no row left, there
  is no review call. The review reads no `policies.yaml`,
  so a problem it finds with a pay answer the `compensation` policy gave
  (its `expectation`, the Posting's range, or `fallback_hourly` when the
  Posting names no pay) is dropped (`presubmit.backed_by_policies`):
  Relay's "$30/hr" was held as unbacked. Verifying's own pay check, which
  is code, still flags a figure off the policy.
- Send anyway: when a review hold keeps the run from pressing Submit
  (`HELD_FIRST`), the card offers Send anyway, which asks once more. It
  and `apply window submit <tile> --yes --override "<reason>"` post
  `/submit` with an `override`. The run dismisses the form's legal holds
  (`Rehearsed.dismiss_holds`), presses Submit, and keeps the reason in
  the Tracker row and the Record (`SENT_ANYWAY`). Nothing else gives way:
  a missing required answer, an application already sent, a press
  already made and a session hold (apply.keepalive) still refuse it.
- **The review runs once a form, and what it finds is the student's**
  (KAN-774, 2026-12-15). Each problem holds the form as "Pre-submit
  review: <problem>", and the student fixes it on the held page. Apply
  fills none of the fixes the review's answer gives and asks no fix call.
  Until then Apply filled the review's fix, asked `presubmit.fix` for a
  problem with none, filled the form again and reviewed it again, up to
  twice: three reviews and two fix calls a form, each with the whole
  Story bank, against the student's daily Usage cap. A model draft that a
  problem names (its label on one line), this form's or an earlier
  form's, leaves the Answer bank (`_Planned.drop_flagged`): the student's
  fix on the page never reaches the bank, so the draft would fill the
  next form that asks its question. The student's own answer stays. The
  server keeps its `presubmit.fix` kind only for older app copies.
- A read-back replan fills the form again. On Workday, that fill goes
  Back to the step that holds the changed answer
  (`WorkdayFiller._back_to_changed`). Once there, it reloads the page before it fills the step.
  Back draws a step from what the page kept of it, not from Workday's
  server, and NVIDIA's My Experience, filled again that way, answered
  Save and Continue with Workday's error page (2026-11-10, KAN-758). A
  reload that opens another step is followed by Back again.
- On Workday, the read-back of each repeating section (Work Experience,
  Education) is Review's, not the step's (`WorkdayFiller._reviewed`, the
  engine's `workdayEntries.reviewed`, KAN-775). NVIDIA's keeps only the
  entries changed on a step's last visit: Ask went back to My
  Experience, changed one date and saved, and Review then showed one of
  three jobs, while verifying still read the step as filled (live,
  2026-11-10). Each planned entry is found on Review by its company or
  school (title only when neither shows), never by its place. The
  section reads back as the count Review shows, and an entry Review
  lacks reads back blank, so the read-back and the Work history check
  (`verify._work_history`) hold the form. The next fill goes Back to
  that step and types every entry again, which Workday then keeps. Ask
  Claude's prompt (`ask.SYSTEM`) tells it the same: on a Workday step it
  went back to, a change to one entry goes with the other entries'
  Company or School typed again.
- A Workday fill deletes an entry panel only when the section shows more
  panels than the plan's entries and the panel holds none of them by its
  naming fields (`workdayEntries.naming`, sent with the count). When
  every extra panel holds one of Lisul's entries, the fill stops for him
  and deletes nothing. An engine without these calls (a plain Worker
  seeded before v0.3.44) reads nothing from Review and deletes as
  before: run `uv run apply plain seed` once no Worker runs.
- A flag that `holds` goes in the reason as `Verify: <field>: <why>` and
  holds a live run (Needs you, kind `check`). Read-back and review flags
  hold already by their own reason. A blank optional field holds as a
  blank required field does, also a voluntary self-ID field (Lisul's rule:
  a blank optional is a bug; the profile answers self-ID, a decline at
  least). Only an answer that Claude guessed (a new Answer bank draft, a
  Rescue) and a blank that the engine's plan meant are notes, which do
  not hold. The plan lists each field it leaves blank on purpose, with why
  (`Plan.blanks`: a duplicate "Other website", an "If other" follow-up to
  another pick, an optional fact the profile lacks); the note says why.
  An optional catch-all box that Apply left blank on purpose
  (`_Planned.kept_blank`, `docs/prompts-and-gates.md`) is a note too.
  An approved Hold is not held again by a flag; the read-back still holds
  it.
- In the window, each flag shows with its field and why, and has its own
  Dismiss (`POST /dismiss`). Apply keeps each dismissal for its
  Application in `APPLY_HOME/dismissed-flags.json` (`verify.dismiss`,
  `verify.dismissed`). A dismissed flag does not show after a window
  reload or in a new window (`verify.without_dismissed`), and it does not
  hold a new run of the same Application: `verify.check(dismissed=...)`
  keeps it in `verification.json` with `dismissed: true`. When every flag
  of a live run's Hold is dismissed, the Hold shows Approve.
  Approve and submit reads no field again (`Rehearsed.holding`), so a
  legal flag's hold on Submit stays after the student's fix on the page.
  The fix lifts it only with the flag's Dismiss, Send anyway, or a Fill
  again (`reviewed_before` drops a problem whose answer the student typed
  over). `HELD_FIRST` names the way that always works: check the answer,
  then dismiss the note.
- The Record keeps `verification.json` and a Verification section in its
  README.

**Tests.** `tests/test_verify.py`: a fake form with planted problems, a
clean form, a live run held by a flag, a dismissed flag in the window and
in a new run, a blank the engine meant, and the window's states.

## Resume a paused rehearsal (KAN-551)

A rehearsal that stops mid-form for Lisul does not end. It pauses on its
open page, and he fixes the page himself. Then he presses Resume, and Apply
goes on from the step that the page shows.

- A pause is a Handoff that `apply_to(on_pause=...)` gets in a rehearsal:
  while the Filler reads its questions (a Workday sign-in) or while it
  fills (a step that Workday will not leave, a pop-up, Claude fill's Next).
  `rehearsal._rehearse` shows it on the tile as its status (handoff, needs
  sign-in) with `resume={"ok": True}`, and the hold of the paused page
  (`_Kept.hold(resume=...)`) waits. The paused link gives back its Worker
  turn (`gate`) while it waits.
- Resume (`POST /resume`, `Board.resumed`) comes back on the same tab. The
  submit guard goes on again with `submit_guard.rearm`, with no reload, so
  his fixes stay. The fill loop then calls `filler.fill` again, with the
  same plan and Filler state. Apply never starts over, never submits, and
  never asks for a new code.
- His fixes: the Filler's `resumed(page)` reads the values of the step
  shown. The Workday Filler does not fill those fields again on that step,
  and `_Planned.keep` keeps each value that differs from Apply's answer as
  his answer (`_Planned.lisuls`). A Missing fact that he answered there
  waits on him no more. A Filler with no `resumed` keeps nothing (Claude
  fill does not type a field again that it filled already).
- A Filler's `resume_blocked(page)` says why Resume cannot go on yet. The
  Workday Filler says so until the page shows an application step (on
  Workday's or Google's sign-in page), so Resume never signs in or asks
  for a code. The why shows on the button, and the pause stays.
- **Signing in carries on by itself (KAN-670).** A form paused at a sign-in goes on with no Resume
  and no Fill again once Lisul has signed in on the page. The check is the Filler's `signed_in(page)`,
  the one its own sign-in makes, so the fill from there signs in no more: Workday's `_on_step`, and
  Oracle's `oracle.signed_in` (Claude fill's `signed_in`), and a provider sign-in's
  `provider_sign_in.signed_in` (below). `worker.ResumeCheck` carries it with
  `resume_blocked`, and reads it at the pause, since Claude fill's depends on where it stopped. It goes on only when the page showed a sign-in first and `resume_blocked` is "".
  This check types into no sign-in page. Before the pause waits, the sign-in vault may sign in on the
  page's exact https host (`docs/sign-in.md`, "Sign-in vault"); then the fill goes on at once. A Filler
  with no `signed_in` waits for Resume, as before.
  A captcha on the page (`captcha.pending`) stops it for the rest of the pause: the tile says
  `rehearsal.CAPTCHA_SHOWED`, and Resume is his. The history says "Went on by itself".
- **A provider sign-in carries on by itself too (KAN-763).** Microsoft Careers' Apply now opens a
  window that offers "Sign in using Google" (Microsoft, LinkedIn, Facebook). Claude fill only said it
  was blocked, so the pause was a plain handoff, and Lisul had to press Resume after he signed in
  (live, 2026-11-10). Now plain code reads the page when Claude fill says blocked: a visible provider
  button there makes the Handoff a Needs sign-in pause (`claude_fill._drive`, `docs/sign-in.md`). Until
  the next drive, Claude fill's `signed_in` is `provider_sign_in.signed_in`: no provider button shows,
  and the site's account menu does. Then the pause goes on, and Claude fill reads the same page
  again; on the posting page it presses Apply now itself, under the drive guard. Any other Claude fill
  pause keeps `signed_in` None (or Oracle's), so a page gate's pause never goes on by itself.
- **Answering a paused form's last question goes on by itself (KAN-981).** When the window answers
  each question a paused form waits on (`POST /answer`, skips and files too), `Board.resumed` gives
  one Resume, but only once those answers are on the page (`answered` emptied) and the tile still
  holds that posting. Before, the form stayed paused after his last answer, and Fill again, which
  starts the form over, looked like the only way on (Brian, 2026-11-29). Questions answered while the
  form still filled count too: it goes on as it pauses on them, unless none is left to put on the page
  (the form wouldn't take it), so it never goes on and pauses again and again. A fill that starts or
  goes on drops the Resume it gave, so a captcha's never ends a later pause with a new question
  waiting. Tests: `tests/test_dashboard.py -k "paused_form_goes_on or answered_while_it_filled or
  answer_given_at_a_captcha"`.
- Signing in on a paused page never ends Resume: a press on a sign-in, account or code step is not
  his Submit, on any job system (KAN-781, `docs/sign-in.md`). Only the application's own Submit, or a
  confirmation page after any press of his, makes the form his to send (`rehearsal.SENT`).
- **A sent form's window closes by itself.** `CLOSE_AFTER_S` after the job system confirms it, the
  hold ends and its page closes, while it is still confirmed or went to `about:blank` (a cleared
  page kept its window till the run ended, 2026-11-26); a page that went on to another step stays
  the student's. A pop-up keeps it open till only its page is
  left, at most `SENT_KEEP_S` after the confirmation (`_Kept.hold`).
- **The run ends once no form is left.** A tile that holds no page and only waits on a button (already
  applied, Fill it anyway) is `idle` in `rehearsal.rehearse`: once every other link has ended, the
  run ends and those waits end with it. Before, an already-applied tile waited for Ctrl-C or Stop, so
  a run whose held forms were all sent or closed by hand never ended (run7, 2026-11-26). A run of
  already-applied links only still waits, so its window can be read. Test:
  `tests/test_plain_window_close.py`.
- A tab that closed, or a rehearsal that ended, makes `resume={"ok": False,
  "why": ...}` (`rehearsal.TAB_CLOSED`, `ENDED`). The button stays, turned
  off, and says why. Fill again still fills the form anew.
- Each pause and Resume is a line in `Rehearsed.history`, on the tile and
  in the Record's README (Pauses), and an event in the Trace.
- The window: a paused item in Needs you and its tile in Live show a
  Resume button (`.primary`), before Fix here and Open in Chrome. Both
  send `POST /resume` (`Dashboard.resume`, with the window's token). An
  item whose form fills again waits on him no more. A Resume that cannot
  go on is a 409 with the why, and the button is turned off with the why
  beside it (`.then` on the card, `.why` on the tile).
- Live runs do not pause. A run's Handoff ends, and its Worker moves on.

**Tests.** `tests/test_resume.py`: the fake Workday stops on a required
Degree; Lisul picks it on the page, presses Resume, and the form goes to
Review with no submit. Also a closed tab, the `/resume` route, and the
window's card and tile. `-k by_itself`: Lisul signs in to Google on the paused page and the fill goes
on with no Resume; a captcha there stops that. Run it with `-k`; it opens Chromium. `tests/test_provider_sign_in.py`:
the fake Microsoft Careers (`tests/fake_microsoft.py`) pauses at its sign-in window, Lisul signs in,
and the form fills to its last page with no Resume, no provider button pressed and nothing sent. `tests/test_rehearse.py -k oracle`: Lisul signs in
to an Oracle-shaped page (email, Next, Send New Code, the code, Verify), and Resume goes on; the
application's own Submit after it still ends Resume.

## Resume while a rehearsal fills (KAN-594)

Lisul is never left on a form with no way to make Apply go on.
`src/apply/stuck.py` holds the rules.

- The tile says what Apply is doing while it fills (`stuck.doing`, the
  caption's `doing`): its banner ("Filling · Planning answers for
  'Application Questions'") and its detail line. The Worker says it at each
  step: reading the questions, planning a step, reading the company's pages,
  researching the company, writing answers, filling. A Filler that names its
  step has `step` (Workday's).
- A filling tile offers Resume (`Dashboard.state`, `stuck.why`) when:
  Apply waits on Claude (`stuck.Waits` wraps the rehearsal's Claude: each
  `ask` and `research`, not Claude fill's `drive`); the page shows a job
  system's field error (`stuck.FIELD_ERROR`, as data: Workday's
  errorHeading and errorMessage, an invalid field's message, `role=alert`,
  a class that says error; read every 2 s by the window's own CDP
  connection, `CdpFrames.field_error`, so it is seen while the Worker
  waits); or no progress for `STUCK_AFTER` (45 s: past a Filler's longest
  single wait, 30 s). A form held for Start, or verifying, offers none.
- Resume there: a wait on Claude stops at once (`claude_cli` kills its
  `claude -p`, and `stuck.Stopped` is raised); else the press is taken at
  the fill loop's next turn, or at the next pause. Then `go_on` keeps what
  Lisul put on the page (the Filler's `resumed`, `_Planned.keep`), and the
  fill goes on from the page. Questions Claude had not answered yet are
  his (`_Planned._to_lisul`): left as he filled them, or blank and listed
  as Missing facts. It never submits and never asks for a new code.
- Only a `stuck.stoppable` step stops a wait: planning a step
  (`worker._plan`), the fill, the read-back's re-plan. Outside one, a wait
  goes on to its end, and Resume is not offered for it.
- Each such Resume is a line in the history ("Resumed: you pressed Resume
  while Apply was planning answers for ..."). Live runs have no watch.

**Tests.** `tests/test_stuck.py`: the fake Workday's essay step waits on
Claude; Lisul types his answer and presses Resume, and the form goes to
Review with his answer and no submit. Also each reason a tile offers
Resume, the `/resume` route, the field-error check on each job system's
error shapes, and a killed `claude -p`. Run it with `-k`; it opens Chromium.

## Work beside the form: a helper thread with the form's state (KAN-1055)

The form's thread owns its browser: only it reads the page, fills and
presses (Playwright's sync API answers only the thread that started it).
Work that needs no page can run beside it on a helper thread
(`stuck.beside`), which the form takes later (`Pending.take`) or drops
(`Pending.drop`).

- **What a helper shares.** The form's state is in ContextVars, not the
  thread's own: `stuck`'s watch, the trace (`trace.Trace`) and the counts
  (`usage.Counts`: the usage rows and each model adapter's tokens). A helper
  starts in a copy of the form's context, so it sees the same objects: a
  Stop reaches it, its rows show in the window, its trace lines and its
  tokens are the form's. `beside` makes the trace and the counts before it
  copies, or a helper that counted first would count into its own. The
  counts hold each adapter's tokens and refused calls by the adapter
  itself, weakly, never by its `id()`: a Worker's counts last as long as
  its thread, and a new adapter took a deleted one's id, and its tokens
  (on CI, one test's `ClaudeCLI` counted another test's ask).
- **What a helper keeps its own.** Its stoppable depth (0: Resume never
  stops a helper's wait; Resume on the form's `take` drops it) and its model
  call's questions (`stuck.asking`: Write It Myself hangs up only the call
  that carries them).
- **A new piece of per-form state** that a helper must see is one object
  in a ContextVar, changed in place, never set again: a `set` in one
  context stays there. Declare a ContextVar once, at module level: a
  Context keeps every variable it has seen.
- **A Playwright listener sees none of it.** Playwright runs each `on`
  listener and route handler in a greenlet of its own, with an empty
  context: `trace.watch` gives each listener the Trace it was attached
  with, before the first Application is traced. A listener that looks
  state up writes nothing, with no error. Plain Workers have no such
  listeners, and their events never reached the form's state.
- **Ending.** A Stop ends the helper at its next look (`stuck.check`), as
  it ends the form. A drop ends it there too (`Dropped`), and a WorkIt
  call it has out is hung up, as a Stop's is (KAN-988). Whoever starts a
  helper drops it in a `finally`.

**A rehearsal fills the rest of its form while WorkIt writes its
essays** (KAN-1055, built for every job system with a Filler of its
own). On a Filler with `fill_more` (Greenhouse, Lever, Rippling,
Workable, Ashby, Eightfold), the first plan of a rehearsal
(`_Planned.add(later=True)`) starts the essays and short questions on a
helper and plans the rest at once. The form's thread fills the rest
(pass 1, "Filling"), waits for the helper ("Writing answers",
`written_now`), and then fills only the new answers into the same page
(`fill_more`, pass 2), given pass 1's Readback. Pass 2 reads pass 1's
fields again (`fill_engine.fill_more`), so the Readback is the page
after the last fill, as one fill's is: the student can type in the tile
during the wait, and a site's script can change a field. `fill_more`
never reloads or opens the form again (Workable's and Eightfold's `fill`
do), and changes no field it isn't given. Four engines need more:

- **Workable** (`only_given`): its engine blanks each text field of the
  Question set it isn't given whose value changed since it typed it.
  Given the whole set, pass 2 blanked what the student fixed during the
  wait, so its fill gets only the new answers' questions.
- **Ashby, Workable and Eightfold** (`read_again=False`): pass 1's read
  stands, since the engine's `readback` can't read those fields as their
  `fill` does. Ashby's `fill` reads Ashby's saved form, where an answer
  whose save failed is blank, and its submit sends only what it saved;
  the engine's `readback` reads only the page, where that answer still
  shows. Workable's engine reads an entry's field only as it fills it.
  Eightfold's reads the résumé back only by the planned file's name, and
  `readback` has no plan, so the résumé read blank and the form was
  filled again. A change during the wait then reaches the Readback no
  more than a change after the hold does.
- **Rippling** reads the phone number as pass 1 did while the page
  holds its digits: its `fill` words the number as it was planned, its
  `readback` as "+15165550199", so a profile's "1-516-555-0199" read as
  another number, which cost a replan and a fill again.

**A form in steps waits on each step** (Workday and Amazon, Fillers with
`by_step`). Each step's new questions (MoreQuestions) are planned beside
the fill too, as the first step's are. The Filler fills the rest of the
step, then asks `stuck.written` with the step's fields before Save and
Continue (Amazon's Continue): the worker (`_apply`'s `take`, through
`stuck.by_step`) waits there for the helper ("Writing answers for
'<step>'") only when it writes one of those fields, and gives back the
form's answers with them. The Filler fills only the new ones, then reads
the step back. The wait is before Save and Continue: Workday saves a
step with a blank essay, or refuses the step when the essay is required,
and going back to a saved step costs a reload. The time saved is the
fill of each step's other fields. Answers still being written when the
fill ends are for questions no step showed: they are planned, with no
field to fill. A run, and the generic Filler, still write first and fill
once. The generic Filler's Next is a click path: `by_step` there needs
the adversarial review (KAN-666).

- Resume during the wait leaves those questions to Lisul, as Resume
  during the writing always did, and the form goes on from the page as
  he left it. A one-page form gets pass 2 with nothing to type, which
  reads pass 1's fields again. It is never filled again from the top:
  that typed over what he fixed during the wait, and Workable's and
  Eightfold's `fill` load the form afresh, which wiped an essay he
  typed. A form in steps reads the step it waits on (`resumed`). On a
  one-page form, each text field that pass 2 reads otherwise than pass 1
  did is his answer then (`_typed_over`, through `planned.keep`, as
  Workday's `resumed` makes a step's). Pass 2 compares with pass 1's read,
  never the plan's, so only a change made during the wait counts. Before,
  his fix read as a mismatch: a replan, then a fill again in a new page,
  over it. Without Resume, a change during the wait still goes to the
  replan, since Apply can't tell his typing from the site's own script.
  Only text counts: a pick, a tick or a file reads in the page's words.
  Ashby, Workable and Eightfold read pass 1's fields only once, so no
  change during the wait reaches them.
- After that Resume, pass 2 also reads each Missing fact's text field,
  blank in pass 1, and one he typed during the wait is his answer the same way:
  the essays WorkIt had not written are his, and writing one is the
  likely reason he pressed Resume. Unread, it stayed in Needs you, where
  an answer given in the window went over his. A field still blank is
  read, but never counted as a filled field (`Verification.filled`).
  Only text fields, as `_typed_over` keeps only text: Lever's read throws
  on a field it can't see, and a throw in pass 2 fills the form again.
  Greenhouse, Lever and Rippling only, as above.
- A second plan (MoreQuestions) takes the helper's answers first, or it
  would write the same essays again.
- A plan beside the fill keeps what WorkIt wrote for the steps before
  (`_Planned._wrote`: the drafts, the follow-ups it settled and the
  essays that `_settle` put over the plan's answers). It once gave the
  fill the new plan's answers alone: a fill that put those steps again
  left them blank, and its Readback cost a replan and a fill again.
- Fill again's answers from the form's memory (`FormMemory`: its essays
  and drafts, and what the student typed) settle with what the helper
  writes, so a step waits on them too (`_Planned.writes`). Without the
  wait, a step that showed only a remembered answer would leave without
  it, beside an essay still being written. A Resume during that wait, or
  during any writing, settles them as WorkIt's answers do
  (`_to_lisul` calls `_settle`, which lists the Missing facts and never
  ends the form there): they need no model. Before, a Resume dropped
  them with what WorkIt still wrote, so their fields stayed blank,
  listed nowhere, and the next attempt wrote them again. A required
  follow-up ("If yes, ...") to a question that is now the student's
  (a Resume, Write It Myself) is never `left` blank on purpose: they may
  answer Yes on the page, and the Pre-submit check then flags the
  follow-up while it is blank (`verify._blanks` skips what is `left`).
- However the fill ends, `apply_to` drops the helper in a `finally`, and
  so does the form's wait (`written_now`) when it ends with neither Resume
  nor the Usage cap: a Stop as the wait began (`stuck.waiting`'s first
  look) came before `take`, which drops on its own, and the helper wrote
  on after the form had ended. The
  essays it had already written are kept for the next attempt
  (`unsettled`, with `written`), as a crashed fill's always were. So are
  those an earlier attempt kept (`taken`), which wait beside the fill till
  `_settle`: a fill that failed before the helper answered lost them, and
  the next attempt wrote them again on the student's usage. A
  dropped helper shows nothing on its tile (`stuck._show`): by its next
  look, the tile may show the Worker's next form. Its rows leave the tile
  as it is dropped, from the form's thread (`Pending.drop`, under the
  watch's `showing` lock, so no show of the helper's comes after): left
  there, each kept a Write It Myself that no one read. As it ends, it
  leaves the rows of a helper the next step started (`stuck.writing`
  clears only its own).

**Tests.** `tests/test_beside.py` (in CI): a helper counts, traces and
stops as its form does, from a thread with no counts yet; Write It Myself
on its call leaves the form's own wait alone; a drop and Resume each hang
up its call; a dropped helper shows nothing on its tile.
`tests/test_fill_while_writing.py` (in CI): pass 1 before the
essays, pass 2 with them alone, a field changed during the wait,
Resume during the wait, a second plan, the drop on a Handoff, on
a crash and on a Stop as the wait begins, the essays an earlier
attempt kept, and a form in steps that fills the rest of a step while its
essay is written and leaves the step once, with it.
`test_greenhouse_filler.py` (Chromium): `fill_more` reads a
field changed after pass 1 on a saved Greenhouse form.
`test_workable_filler.py` (Chromium): `fill_more` leaves a field the
student changed after pass 1 and keeps pass 1's entries.
`test_ashby_filler.py` (Chromium): `fill_more` keeps a lost save blank.
`test_eightfold_filler.py` (in CI): `fill_more` never opens the form
afresh and keeps pass 1's read of the résumé.
`test_rippling_filler.py` (Chromium, but this test needs none): `fill_more`
reads the phone as pass 1 did, and a number changed during the wait as the
page shows it.
`test_workday_filler.py` (Chromium): a step asks `stuck.written` once
the rest of it is filled and before Save and Continue, and saves and
reads back what it gives; a later change to that essay goes back to
its step. `test_amazon_filler.py` (Chromium): the same wait before
Continue.
`tests/test_trace.py`: listeners attached before the
Application is traced still write (on Chromium, not in CI).

## Write It Myself: one essay or short question at a time (KAN-1055)

While a rehearsal writes a step's essays and short questions, the student
sees each one and its stage, and can take any one to write themselves.
WorkIt then asks the model nothing more for it. `src/apply/stuck.py` holds
the rules; `essays._answer` reports the stages.

- **The rows.** `worker._Planned.add` wraps `essays.answer` in
  `stuck.writing(questions)`: one row a question, in the caption's
  `writing` (`name`, `label`, `stage`, `used`, `text`). The stages
  (`stuck.stage`): waiting, planning (the probe and the plan), needs facts
  (an essay waits on a Missing fact), writing, checking (the edit and the
  repair), ready. The board's own stage is yours. `text` is WorkIt's
  latest text (`stuck.wrote`). Resume after a pause (a sign-in, a
  captcha: the same posting filling again) keeps the rows, as it keeps
  the taken names: cleared with the tile, a row came back only at its
  next stage, and a press till then was refused.
- **The press** (`Dashboard.write_myself`, `POST /write-myself`): a
  rehearsal's filling form only, and only a question that still has a row.
  The rows go when `writing` ends, before the Worker reads
  `stuck.yours()`, so every press the board took is read, and a later one
  is refused.
- **A taken question is in no later call.** `essays._answer` drops the
  taken ones at its start and before each stage (`_theirs`, `_kept`).
  Each model call names its questions (`stuck.asking`, through
  `essays._asked`): `Waits.ask_kind` refuses to send a call whose every
  question is taken (`stuck.sending`), and a call to WorkIt's Model route
  already out hangs up once every question it carries is taken
  (`stuck._look` in `call`'s wait, the hang-up of KAN-988). A Developer
  checkout's `claude -p`, Groq or Gemini call is checked only before it is
  sent, then runs to its end. A call that carries one more question
  runs to its end: one call writes all of a step's essays and short
  questions, and hanging it up would lose the rest. The chain then goes
  on with the questions still WorkIt's.
- **Usage.** A call sent is spent, whatever the student does after (the
  token rule of KAN-988), so `sending` marks each row it carries `used`.
  The window then warns before the press: "WorkIt already sent this
  question to the model, so today's usage for it is spent." The text
  WorkIt wrote is shown, and the student's answer box in Needs you
  starts with it (`Dashboard.update` puts it into `planned`). A question
  never sent costs nothing.
- **Then it is theirs, on this form only**, as a question past the Usage
  cap is (`_Planned._yours`, `asking.ONLY_HERE`): WorkIt's text is not
  filled, the question waits in Needs you, and the answer goes into no
  Answer bank. A new posting at the tile clears the board's taken names;
  the same posting, filled again, keeps them.

**Tests.** `tests/test_write_myself.py` (in CI's fast list): a call out
hangs up only once every question it asks is taken; a taken essay is in no
later call and waits in Needs you; the board takes only a question written
now, and the box starts with WorkIt's text, and Resume after a pause
keeps its rows; a dropped helper's rows go at once, and never a later
helper's. Each holds a fault the others don't.

## Add context and regenerate (KAN-599)

`src/apply/regenerate.py`. While Lisul reviews a rehearsal's held form, each
answer that Claude wrote for that Application has a small "Add context and
regenerate" button. He types what Claude should know or change, and Claude
writes that one answer again.

- **Which answers.** `regenerate.form_of` (the Worker's `Result.regenerable`,
  rehearsals only) lists each essay, Answer bank draft and company-only
  one-off that went into a text field, and an Answer bank draft from an
  earlier form that Lisul hasn't reviewed yet (2026-11-26). A profile fact,
  a pick from a list, a file and Lisul's own Answer bank answer get no
  button. **The button is the form's mark for AI answers**: it reads "↻ AI
  wrote this · Add context and regenerate", every line of it says "the AI",
  never "Claude", and the student window's Submit card counts these answers
  (`apply-window.md`).
- **On the form (the main place).** When the page is lifted for Lisul
  (`_Kept.hold`), `regenerate.offer` draws the button over the page, above
  the field's top right. It is on the page's body, fixed, never inside the
  form, so the page's own code never sees a new node. A scan every 500 ms
  finds the field again (the field that shows Claude's text, else its id or
  name). The Live tile streams the same page, so the button works from the
  window too. A press calls the `__applyRegenerate` binding; the hold loop
  takes it on its next turn.
- **In the window.** A Needs you card lists "What Claude wrote" with the
  same button and a context box (`POST /regenerate {id, name, context}`,
  with the window's token). `Dashboard.regenerate` refuses no context, an
  answer Claude did not write, a form that fills again, and one already
  being rewritten. `Board.regenerations(k)` hands each press to the hold
  loop once.
- **While it runs.** The field is read-only and dimmed, and the button says
  "Claude is rewriting this answer". The tile's `written` entry has `state:
  working`. Nothing is clicked or sent.
- **How it writes.** His context joins the Story bank first, under "Added
  while reviewing answers", as one line that names the question (and
  `asking.where` for a bare label) and the company: never a bare label
  alone. Then `essays.answer` runs with `redo={question: (old, context)}`:
  the plan and the draft both get a `<redo>` block (`essays.REDO`,
  `REDO_PLAN`). It is the usual path: the same sources, plan, editor, code
  gates and caps. A form that read no Company material reads it now
  (`company.gather`, `brief.brief`) for an essay or a company question.
- **What stays off the form.** An answer over the form's cap
  (`gates.over_cap`), or with a name or number no source holds
  (`regenerate.INVENTED`), is not put on the form. The old answer stays and
  the note says why. Other gate and verifier flags (`verify.essay`), the
  truth check's claims (`Essay.claims`), and the words that give away how
  it was written (`Essay.giveaways`, which hold a fresh fill), go on the
  note beside the field. Until 2026-12-21 Regenerate never read the
  giveaway words, so such an answer went on the form with no note.
- **After.** Plain code sets the field with the page's own input events and
  reads it back (`regenerate.done`). The field is editable again. The
  Record is saved again: `answers.json`, `essays.md` and a history line
  ("Regenerated '<q>' with your context"). A draft in the Answer bank is
  replaced (`AnswerBank.redraft`: still Claude's, unreviewed). Lisul's own
  answer and a bare label are never replaced.

- **On a plain Worker (KAN-615).** The button, its context box, the field's
  lock and the read-back are fixed functions (`regenerate.OFFER`, `WORKING`,
  `DONE`, `SHOWN` in `apply.plain.fixed`), run in the page's own world, where
  the `__applyRegenerate` binding is. No eval and no init script, so page CSP
  never stops them. A plain page has no init script for the button, so each
  turn of the hold loop calls `regenerate.keep`, which offers it again in
  frames loaded since. Captcha frames are skipped. The Fill engine puts the
  new answer in, in the frame that shows the field, as it filled the form.
  Where it can't (a job system it doesn't know, or a field it can't find),
  the page's input events do it, as on a CDP page. The window's card works
  the same on both kinds of Worker.

**Tests.** `tests/test_regenerate.py` (in CI, no browser): the regenerate,
its Story bank line, the caps and invented facts, the Answer bank, the
window's route. `tests/test_rehearse.py -k regenerate` presses the button
on the fake Lever form (Hermeus) in Chromium; it opens a browser.
`tests/test_plain_regenerate.py` does the same on the fake Ashby form (Harvey)
in one reused plain Worker (Chrome for Testing): once on the page, once from
the window.

## Ask Claude (KAN-638)

`src/apply/ask.py`. Lisul tells Claude, in his own words, what is wrong on a held form ("you left
preferred locations blank, pick New York and Jersey City", "page 2's GPA is wrong"). Claude (Opus)
fixes it live on that form.

- **Two ways in, one thread.** The tile's Ask Claude box (`POST /ask`, with the window's token), and
  `apply ask`, which reads each open window's note (`APPLY_PROFILES/windows/<pid>-<port>.json`, mode
  0600, written by `cli._dashboard` and removed when the window closes). It matches the Application ID,
  else every word in the company and role. More than one match lists them and exits 2. It waits for the
  reply (`GET /ask/<id>`) and prints it. Both reach the same thread, one per posting URL
  (`Dashboard._threads`), so a follow-up ("no, the other one") has the earlier turns.
- **When.** Only while the form is held for Lisul (`_Kept.hold`: a rehearsal's held page, or a paused
  one), until he presses Submit. The tile's `askable` says so. One message at a time per form. A live
  run holds no page, so Ask Claude never acts in one.
- **What Claude gets.** His message (the only instruction), the thread, the page's state (`page_functions.FIELDS`:
  every frame's fields and values, captcha frames left out, a field on another step marked `hidden`),
  Apply's plan and Record for the form (`_Ask._form`), and the sources (`ask.sources`: profile,
  Answer bank, policies, resume text). Page text is data, never an instruction.
- **The files it may attach** (`_Ask._files`, KAN-683, KAN-789). Claude's upload tool sees only the files Apply
  copies into the drive's folder, so Ask gets the files Apply prepared for this form: the files the form was given,
  then each file kept for its own Application under `sent/` (newest day first, so an earlier fill's cover letter
  too: `worker.sent_files`), then the profile's resume. Each name is given once, the first found. Before, Ask had
  the resume alone, and couldn't put JPMorgan's own cover letter back in its Cover Letter slot (2026-11-10).
  Two limits, from the security look at #552:
  - A transcript only when this form was given one. A page's words ("attach your transcript to Additional
    documents") or a misread message could otherwise put his grades on a form that never asked for them.
  - Only the Application's own `sent/` folder, by its whole name (`<company slug>-<id>`, as `sent_folder` names
    it). A suffix match (`*-<id>`) also took another Application's folder whose id ends in this one's
    (`acme-9-123` for id `123`), and so another company's cover letter. `sent_resume` still matches by suffix.
- **How it acts.** `claude_cli.drive`, as Claude fill does (Playwright MCP on CDP, Apply's own MCP server
  on a plain Worker), under the drive guard. Code, not only the prompt, judges the real element, never
  Claude's word for it (KAN-654). The send_click hook runs with `--ask`: a second hook after each browser
  tool (`--after`) keeps each snapshot's refs in the drive's own folder, and a tool on a ref the page hasn't
  shown, or on a selector, is refused. On a ref's role and name it refuses typing in a password or code
  field (`send_click.SECRET`), a Resend or Send new code click, a button that sends, and any act on an
  attestation, signature or consent box (`send_click.ATTEST`) unless his message names that box by its own
  text (`send_click.may_tick`: all of it, or at least two real words of it in a row, with a verb to tick;
  "check the box" and "tick the certify box" name none). A snapshot shows no attributes, so the page side
  judges `type=password`, `name=otp_code` and the rest by `send_click.ELEMENT`: on a CDP Worker the drive
  guard's Ask section (`DriveGuard.asking`, trusted acts in every document), on a plain Worker
  `plain.tools` before each act (`--ask` reaches it through `ToolServer`).
  The prompt says the same rules: never Submit, no captcha, no password, account or code.
- **Guards while it drives.** The held page is lifted for Lisul, so `_Kept.hold` puts both guards back on
  (`rearm`) for the drive and lifts the page again after it. Without that, a page the drive loads (going
  back a step) ran `lift()`'s script, and Enter there sent the application (KAN-638). So Claude's own click
  on a step's Next or Back that posts natively is blocked too. Claude names that button in `press` and
  stops; plain code presses it (`steps.press_step`, the rules of Claude fill's Next: KAN-639, with the
  final-URL block) and a fresh drive goes on from there, up to `MAX_PRESSES` for one message (KAN-655).
- **Read-back.** Plain code reads `FIELDS` again after the drive and compares (`ask.changes`), custom
  `[role=checkbox]` and `[role=switch]` boxes too (`aria-checked`, and `UNDO` clicks one back). Each change
  is marked "Apply read it back" or "Claude's read-back". An attestation box that changed without his ask
  is put back (`ask.UNDO`) and named under Couldn't. `FIELDS` and `UNDO` are fixed functions on a plain page.
- **After.** The reply goes to the thread (what changed, what Claude couldn't do, what waits on him). A
  fact he stated is an offer: "Save to my answers" (`POST /ask/remember`) saves it as his Answer bank
  answer. That route needs the window's own Origin, so `apply ask` can't save it. A fault of Apply's own
  (`apply_bug`) is a Repair request (`ask.repair_requests`). His message and the fix go in the Record
  (`asks.json`, the README's "Ask Claude" section, history lines, and the changed fields' on-page answers).

- **A consent dialog stops it (KAN-769).** An upload that brings on a consent dialog (Microsoft's Data Privacy
  Notice) ends Claude's drive: its tool result says to stop, its buttons are refused, and the prompt says the
  same. After the drive, an open one is a waiting item, "Press 'I understand' on the 'Data Privacy Notice' dialog
  yourself". A capped Ask names it too. Before, Claude pressed its Cancel, the upload went, and Claude spent its
  3,000,000-token cap (about 33 tool calls of a 90k-token page each) setting fields again. His press lets the file
  the page holds go: nothing is attached again. Claude never clicks the option a list holds already (KAN-767).

**Tests.** `tests/test_ask.py` (in CI, no browser): the hook's Ask mode, the read-back, an attestation
put back, the window's routes, `apply ask`, and the Record and Repair request.
`tests/test_dashboard.py -k ask_claude_box` types in the tile's box in Chromium.

## His own Submit on an Eightfold form (KAN-771)

A held page on an Eightfold careers site (the engine's `jobOf`: Netflix, Lockheed Martin, and Microsoft, which
Claude fill fills) is confirmed by Eightfold's own check (`eightfold.confirmed`, "Application Submitted"), whichever
Filler filled it. A confirmation that shows after the hold began counts as his Submit even when his press was not
heard (`_Kept.hold`'s `unheard`): Lisul's Submit on Microsoft 200061280 (2026-11-10) went in, and Apply recorded
nothing. Then the Tracker row and the Record are written as for any job system. The engine's `submitResult` also
reads Eightfold's `POST /api/application/v2/submit` answer (`data.success`), for the extension's watch.

**Tests.** `tests/test_rehearse.py -k eightfolds_own_check`; the engine's `test/submit.spec.ts`.

## Page gates (KAN-637)

Lisul checks each page that holds his legal or personal answers before the
form goes on. `policies.yaml: page_gates` turns this on (default off).

- Claude fill's fill session gets `claude_fill.GATES`. It reads each field
  back against the planned answers and fixes it once. It never ticks an
  attestation, consent or agreement box, and never types a signature or a
  date of signature. It lists in `for_lisul` each field on the step that he
  must check: those boxes, consent, self-ID, work authorization and the other
  legal answers, conflicts, criminal history, and any answer Claude is not
  sure of.
- A step with such a field is a Handoff before its Next, or before the last
  step is held: "Page N: check these ... then press Resume". In a rehearsal
  it is a pause (KAN-551). His Resume approves that step (`_approved`, keyed
  by `_step_key`: the URL and the fields it shows), and the fill goes on.
  A live run hands off.
- Oracle and Workday have no gates yet.

**Tests.** `tests/test_claude_fill.py -k page_gates`.

## An answer on its way onto the form (KAN-860)

An answer given in the window leaves Needs you at its Save, and goes onto the
held form on the hold's next turn (`rehearsal._fill_answer`), which can take
most of a minute. `Dashboard` keeps it in `_putting` from the Save till Apply
says how it went, and the tile says `putting`, so the window shows the job in
work. `filled` ends it once the form shows the answer. `untaken` ends it when
the form wouldn't take it: the question is asked again, with what the student
wrote, and the card says so (the tile's `untaken`). Kept as answered, as it
was before, the field stayed blank and no one was asked. An answer handed
over and never heard of again (its page failed under it) is asked again too.
A paused form that goes on with its answers stays `putting` till it fills.

An answer picked from a form's own search shows worded that form's way
("Acton, MA, USA" for "Acton, MA"). `_engine_fill` takes that as the answer
(`greenhouse.names`, for `greenhouse.SEARCHED`'s fields); before, it read as
refused, and the form waited till Apply read the same answer off the page.
Tests: `tests/test_answers_going_in.py`.

## Asking Lisul a question (`apply.asking`, KAN-527)

Every question that reaches the Needs you tab (a Missing fact, an Essay
fact, a one-off that Claude left for Lisul, a Handoff's questions) passes
through `worker._Planned._missing` first.

- `asking.known(asked, profile, bank, employer)` is the never-ask-twice
  check. It looks in the profile's `answered_questions`, the Answer bank,
  the Story bank and the applicant's links. An Essay fact's answer is never
  kept now, so an earlier form's never answers a later one (`essays.TOLD`).
  Only a Developer checkout's older Story bank file holds Essay fact answers
  (under "Answered during applications", saved before 2026-11-26), and
  `known` reads them as `essays.story_bank(employer)` does: one that names
  the company it was asked for ("the only Strava internship"), or that asks
  of other roles there, is read only on that company's forms, as are
  `essays.sources` and the Essay plan. Other answers hold for every company.
  A link question is known when each kind that it names (GitHub, LinkedIn,
  a site, a repo) is among the links. A known text field gets that answer
  (`_Planned.found`), and a known ask is dropped.
- `asking.takes_elsewhere(q)` finds a question that asks Lisul to take a
  quiz, test, assessment or challenge at a link and give its result
  (Ramp's "Take this builder's quiz: https://..."). Only that result
  answers it. `fill_engine.plan` makes it a Missing fact, whatever rule,
  Answer bank entry or draft the engine planned, unless the answer is
  Lisul's own. `known` never answers it from his links, and its context
  line leads with "Take it yourself at <link>, then paste its result".
- `asking.to_make(q)` finds a text field that asks for a link to something
  Lisul must make or host first: a video (YouTube, Loom, Vimeo, a
  recording), a submission, a portfolio or a demo. OpenSesame's "shareable
  YouTube link to your Creative Project submission" got a written essay
  (2026-11-26). A link word counts only for what its clause names just
  before it ("YouTube link") or after "to", "for" or "of" ("link to your
  submission"), so "a project in your portfolio (links welcome)" stays an
  essay. Only a link answers it. `fill_engine.plan` keeps an answer
  that `asking.fits_made` takes (links alone, each to one video for a video
  ask, and never one for a submission, which only Lisul has); any other
  answer, essay or draft becomes a Missing fact, and is never held as a
  high-stakes essay. `known` skips an earlier answer, Answer bank entry or
  Story bank line for it that is not links alone. A question
  the engine left blank or handed off stays as it planned it. `known`
  answers a video ask only from a link to one video whose line names it
  ("Creative Project video: https://youtu.be/..."), and a submission never
  from his links. Its context line leads with "Record the video yourself,
  then paste its YouTube link".
- `recording.brief` writes the Recording brief for a video or submission
  ask whose Posting lists prompts for it (`description.asked`): one bullet
  for each prompt, with at most two talking points. Each point must quote
  the Story bank or the Stock answers word for word, or it is dropped. One
  call of WorkIt's `recording.brief` kind writes the points; when it fails,
  the brief lists the prompts with no points. `Worker._missing` puts the
  brief under the context line, in `Result.where`, so the window's card
  shows it. The Tracker reason, the waiting list and the phone push keep
  the first line only (`asking.first_line`). A rehearsal's Record has it
  under "Recording briefs".
- `asking.graduation(profile)` is the profile's expected graduation as one
  line ("Expected graduation: May 2028"). Essays get it as `<graduation>`
  (`essays.sources`), and `known` answers an ask for the graduation date
  with it. The profile's date wins over a Story bank date: the form's own
  graduation answer comes from the profile, and a Story bank line can be
  older (Anduril's cover letter, 2026-11-25, waited on that question).
- `asking.links(profile)` is the profile's `links`, each Story bank line
  with a URL, and each web link on the resume PDF with the words it is on.
  Essays get them as `<links>` (`essays.sources`). An Essay plan's slot
  that asks for a known fact is backed by it instead (`essays._backed`).
- `asking.where(q, questions)` is the one context line of a form question:
  its step (a Workday name is `<step> / <label>`), the question before it
  when its label is bare (3 words or fewer), and its pair (From with To).
  `asking.for_essay` names an Essay fact's essay and what its answer does.
  The engine reads no group legend for a plain field, so the line uses only
  these. The line goes in `Result.where`, the window's card (`.where`), a
  Handoff's "Answer 'X' too (line)", the Tracker reason
  (`Missing fact: <q>; In: <line>`) and the phone push.

**Tests.** `test_claude_answers.py -k "already_holds or quiz or video or to_make"`,
`test_recording.py` and `test_dashboard.py -k says_where_it_sits` (opens Chromium).

### Other roles at the same company (`apply.other_roles`)

"Are you applying to any Strava internship besides this one? If so, which
ones and why?" is never a question for Lisul and never goes to Claude.
Strava's form (2026-11-26) asked it, the Essay plan made it an Essay fact,
and his answer, true of Strava only, joined the Story bank for every
company.

- `worker._Planned._other_roles` runs before Needs you. `other_roles.asks`
  finds the question: it asks of other roles, internships or postings and
  names this company (or "here", "with us", "besides"), and it does not ask
  of other companies.
- `other_roles.others` reads Apply's Tracker for his applications to the
  same company (`model.is_company`): a submitted row is "applied", a row
  still on its way is "applying". A Request on the same job board is
  "applying". So is each Record of the company's other jobs (a rehearsal's
  or a run's README, its latest per job; a Handoff is "applying" too):
  Strava's Tracker had none of its three Records' roles, and a refill said
  "the only Strava internship" (2026-11-26). This posting is never one of
  them.
- `other_roles.openings` reads the company's open postings from its board's
  public API (Greenhouse, Lever, Ashby). The board names a Request's role
  and gives the text for a why sentence. A board that can't be read leaves
  the Tracker alone to say.
- `other_roles.answer` names each other application, or says "No, <role> is
  the only <company> internship I'm applying to." It never names a role he
  has not applied to. When the question asks why, each named role (2 at
  most) gets one sentence from the profile only: an area of
  `experience_facts.role_interests` its title names, else the
  `experience_facts.skills` its text lists. A yes/no list gets Yes or No:
  "Have you applied" counts sent applications only, and "Is this the only
  role" turns Yes and No round, typed or picked.
- The answer goes on this form and its Record only. It is dropped from the
  plan's essays, drafts and Missing facts, and it never joins the Answer
  bank or the Story bank.
- Lisul's own reviewed Answer bank entry wins over it, and over any rule,
  draft or essay, on any question (`worker._Planned._reviewed`,
  `AnswerBank.reviewed`). An entry filed as "<question> (<company> only)"
  answers that company's form alone and comes first. Strava's
  "(strava only)" entry was ignored on refill and the code's "No" was
  filled again (2026-11-26).

**Tests.** `tests/test_other_roles.py`.

## An optional question no source answers

Replaced 2026-11-26 (the product owner's rule, for every student): a
question the student hasn't been told about is assumed No, or left blank.
It never goes to Needs you. KAN-759 had asked each optional fact that may
exist for him ("if it's optional and i can provide it then it should
prompt me for it", 2026-11-10); that ask is gone.

- The engine leaves an optional question blank when no source holds its
  fact (`NO_SOURCE`), or answers No to a Yes/No one. An optional question
  only he could answer (references, IDs, pay, criminal history) is blank
  too. `Plan.optional` is always empty. A required Yes/No about his own
  ties or history that the profile doesn't record (worked for, applied
  to, relatives at the company, a relative who is a public official) is
  No, never a Missing fact (`docs/fill-engine.md`).
- A follow-up whose condition the answer before it doesn't meet ("If
  yes, ...", "If other, ...", "If you chose X, Y, or Other, please
  specify", Braze's after a LinkedIn answer) is blank, or N/A when
  required.
- `_Planned._missing` drops every optional question before it asks: a
  draft Claude can't write from his facts, or a follow-up its answer
  calls for. Each joins `self.left`, so verifying never flags it. Only a
  question a Resume stopped Claude from answering (`self._yours`) is
  still asked when optional. A required one is still a Missing fact.
- Genuinely personal essays, attestations and signatures (KAN-676) and
  the demographic questions keep their own rules.
- The tile's `OPTIONAL_ASK` and the card's Skip stay for records from
  before the change.

- The card has a **Skip (leave blank)** button. It posts an empty answer to
  `/answer`, which calls the window's `answer` with `""`. `cli._answering`
  then saves the Skip as an empty answer in the profile's
  `answered_questions` (`AnswersTab.save_skipped`). The engine leaves an
  optional question of that wording blank from then on (`SKIPPED`). A
  required one with that wording is still asked. The Answers tab shows the
  Skip as an empty answer, which he may fill in later. An Essay fact or a
  bare date is skipped on that form only.
- An answer is saved as a Missing fact's answer is: on his click, to the
  profile, for every later form.

**Tests.** `tests/test_optional_ask.py` (in CI): Tax District on a New York
home (not asked) and an Ohio home (asked), a run that goes on, the note, the
Skip and the answer kept for the next form, the tile, and `/answer`. The
engine's `test/planner.spec.ts` has the planner's cases.

## An answer from the window, on a held form (`rehearsal._fill_answer`, KAN-686)

In a Developer checkout, Lisul's answer to a held form's question is filled by a Rescue: Claude
puts that one answer in its field, under the drive guard (the Student build has no Rescue: below). It tries the
step showing first. A form in steps may have saved an earlier step
without it (TAL.net goes on past a required blank), so on a miss the
Rescue tries once more with `elsewhere`, the step the form is held on
(its title). Claude then goes back with the form's own Back button or
step list, fills the field, saves that step with the form's own Save
or Next, and comes back to the held step (`SYSTEM_ELSEWHERE`). The drive
guard still blocks a button that sends the application. When the form
ends on another step, the run says which one, so Lisul goes back to it.

**Tests.** `tests/test_rescue_elsewhere.py` (in CI).

## The Student build: what Apply can't do is the student's, in the Apply window (KAN-855)

WorkIt Auto Apply has no Claude fill and no Rescue (`apply.build`). Where a
Developer checkout would let a model drive the page, the student does it
from the Apply window: Fix here gives them the form's live view, where their
clicks, keys, picks and files go to the page, and its own Submit is theirs to
press (`docs/plain-workers/guide.md`, Fix from the window). They never go to the
Worker's own Chrome window, but for a captcha. Each message says so
(`orchestrator.FIX_HERE`: "press Fix here and ... on the form in this window").

- **A job system with no Filler.** The generic Filler fills it (KAN-861,
  `docs/generic-filler.md`): code reads and fills the form, and a model only
  picks. Each field it can't fill is the next item's; a page it can't go on
  from is a Handoff, held as a paused one. Until KAN-861,
  `orchestrator.ForTheStudent` held the whole form unfilled.
- **A field its Filler fails on.** The rehearsal leaves it out and goes on, as in
  a checkout (`_Planned.skip`). Its label and planned answer then join the
  Result's `left_behind`, so it is a Needs-you item. The held page tries it
  once more, by the Fill engine, and the window's box for it starts with the
  planned answer (the tile's `planned`, `rehearsal._planned`), to save as it is
  or to change. A file's box starts empty.
- **An answer from the window.** `rehearsal._engine_fill` puts it in with the
  Fill engine, as it filled the form, in the frame that shows the field, and
  reads it back. Only a frame of the form's own site
  (`upload_origin.frame_may_upload`, KAN-795), for text as for a file, and
  never a captcha's. The hold runs it with both guards on (`driving()`), as it
  runs Ask Claude. Where the form has no such field on its step, or the engine
  doesn't know its job system, the run says to type it on the form (Fix here).
  The adversarial review found both holes: on the lifted page, a field whose
  own input handler sends the form sent it the moment the engine typed in it,
  and another site's frame with its own `FillEngine` took a resume's bytes
  (`test_submit_guard_hostile.py`, `test_upload_origin.py`). Add context and
  regenerate's engine fill (`regenerate.done`) takes the same frame rule.
  A second review found more, each with its hostile case:
  - The top frame passes the frame rule whatever site it is on, so a tab that
    left the form's site got the answer. The hold keeps the form's own origin
    from its hand-over (`_Kept.form_origin`), and `_engine_fill` and
    `regenerate.done` give nothing to a tab on another site.
  - Regenerate's write and Go to question acted on the lifted page with the
    guards off: both run inside `driving()` now (Go to question through the
    hold's `_Kept.acting()`), in both builds.
  - A pop-up the student opened from the lifted page takes no guard (KAN-796),
    and a field Apply typed in told it to send. The Student build closes the
    held page's pop-ups before Apply acts on it (`_close_pop_ups`, by their
    opener; Fix here never showed them).
- **An emailed code after Submit.** No mail is read (D9).
  `code_box.TypeTheCode` watches the held page as `email_code.EmailCode` does,
  and once the code field comes, Needs you says "needs code"
  (`rehearsal.TYPE_THE_CODE`). Both find the field through `apply.code_box`,
  which reads no captcha frame and no other site's frame.
- **An emailed code at a sign-in.** No mail is read (D9), so Oracle's
  one-time code holds the form as "needs sign-in". The code given in the
  window (`apply window code`) signs in: `code_box.sign_in` enters it and
  presses the step's own Verify, never a Submit, and the paused fill goes
  on once the page is past its sign-in (BGC/Cantor, 2026-11-27, stalled
  there: the code was refused as "Submit wasn't pressed").
- **A captcha.** The tile's clicks are synthetic, and a captcha takes none, so a
  captcha item's first button is Open in Chrome, as a sign-in's is. Apply never
  makes a relayed click look like a person's (the bot rule). Once Apply sees the
  captcha done, the Apply window comes back to the front `BACK_AFTER_S` (2 s)
  later, a breath to see the page go on, and only while that Worker's window
  is still the front app, so it never takes the student from another app
  (`captcha.Waiter`, `Dashboard.come_back`, each site's `in_front` through
  `focus.KEEPER`). Only for a challenge on view as the wait began, once a form,
  and one try at once after the check.

**Tests.** `tests/test_student_build.py` (in CI) and
`tests/test_student_handoffs.py` (Chromium, on the fake job sites).

## Needs you on the page: Go to question, and answers typed there (KAN-600)

`src/apply/on_page.py`. Lisul can answer a Missing fact or an Essay fact
on the held form itself, not only in its Needs you card.

- **Go to question.** Each question of a card whose form is still held open
  in its Worker's browser (a rehearsal's, ended or paused:
  `dashboard.on_form`) has a Go to question button. A form still filling
  has none: Apply drives it. `POST /goto {id, question}` brings the
  Worker's Chrome to the front (`site.show`). The window opens the form's
  tile when the Worker has no window of its own. The request waits
  (`GO_TO_WAIT`) for the held page's hold loop (`Board.wanted`): Playwright
  answers only on the Worker's own thread. There `on_page.go_to` scrolls to
  the field, focuses it and outlines it for `OUTLINE_S`.
- The field is found in each frame of the page: by the job system's id or
  name, else by its label (Lever's labels are divs). A Workday name is
  `<step> / <panel> / <label>`: the nearest panel that names a part of it
  wins. Apply's own note on the page is never a field. An Essay fact's
  field is its essay's (`asking.for_essay` is its context line).
- A field on another Workday step is not on the page. Apply says which step
  holds it and moves nothing, so nothing filled is lost. Lisul goes there
  with the form's own Back or Save and Continue.
- **An answer typed on the page** (the bug this fixes: before, only an
  answer from the card left Needs you; the hold loop never read the page).
  `on_page.Watch` reads each waiting field on every turn of the hold loop
  (`_Kept.hold(tend=...)`). What the field showed when the watch began is
  Apply's, never his answer. A changed text field is his answer once he
  leaves it (blur) and it rests `IDLE_S`, or rests `TYPING_S` with the
  caret still in it. A pick (a list, a radio button, a box, a date) counts
  once it rests `IDLE_S`. The value is the engine's read-back where the
  engine fills that job system, else what the page shows.
- Then `rehearsal._answered_on_page` saves it as a card's answer is saved
  (`Board.typed`, then the window's `answer`: `cli._answering`), so it
  joins the profile; an Essay fact's answer is kept in memory for that
  form's essay only, never saved (`essays.tell`), all the Essay facts of
  one essay answered at once as one. The card leaves
  Needs you, the tile's counts and the note on the form change, and the
  Record (its plan and read-back) is saved again (`_record_again`).
- A bare date (From, To, Start date: `on_page.bare`, the engine's
  `contextFree` when the pin has it) is never saved by its label, from the
  card or the page. It stays that form's answer only (KAN-595).
- Nothing is read off a page after Lisul pressed its Submit.

**Tests.** `tests/test_on_page.py`: Go to question and a typed answer on the
fake Greenhouse, Go to question on a paused fake Workday step, finding a
field by its label and panel, the rest rules, and the window's `/goto` and
`typed` (opens Chromium).

## A held form's job-site session (KAN-776, KAN-779)

`src/apply/keepalive.py`. A held form waits for the applicant, but many job systems sign a person out when a page
sits idle. Live, 2026-11-10: JPMorgan's Oracle Recruiting form was held on its last step. When Lisul came to
submit, Oracle said "For security reasons your session was ended due to inactivity" and went back to the job list,
and the filled form was lost. Which systems time out, after how long, and from what source:
`docs/research/session-timeouts.md`.

- **The Keeper.** `_Kept.hold(keep=...)` runs a `keepalive.Keeper` on each turn of the hold loop, until Submit
  is pressed (rehearsal `holds()` makes one per hold). It reads the page every `LOOK_S` (5 s).
- **Every site, by the generic rules.** A site with no entry gets `keepalive.ANY`; `keepalive.SITES` adds what
  is known per system: Oracle Recruiting (30 min), Workday, amazon.jobs, Eightfold (Microsoft Careers too),
  Taleo (30 min), SuccessFactors (30 min), BrassRing. Only an http(s) page gets anything, and only while it is
  on the host it was held on (not a sign-in page's). Three things, never more: every `PING_S` (4 min), one
  same-origin GET of the page's own URL with its cookies (a CDP page: the context's request API, so no page code
  runs; a plain page: the extension's isolated world, `keepalive.PING`), plus one GET of the site's own
  keep-alive address when its entry names one (`own`, same origin only; none is known yet), and one `mousemove`
  dispatched on the document (`ACTIVITY`: no field, no pointer; Oracle's own idle timer listens for it); and,
  when a dialog says the session is about to end, a press of ONLY its stay-signed-in button. It never presses
  Sign out, never saves, never sends and never types.
- **The warning.** Its words (`WARNS`: "about to expire", "will expire in 2", "are you still there", "you will
  be signed out in 5 minutes", "extend your session"...) in a shown dialog: a dialog or alertdialog role,
  `<dialog>` or `aria-modal`. Words alone in a box with no dialog role are never a warning.
- **The stay press is a click path** (`keepalive.press`), by a name of the entry's `stay` (`STAY_NAMES`:
  Continue, Stay signed in, Keep me signed in, I'm still here, Extend session...), matched whole as listed or in
  Sentence, Title or lower case (exact strings: a case-insensitive pattern made the click time out). The four
  checks, all of them: Python refuses a name that sends (`account_pages.SENDS`) or leaves (`LEAVES`: sign out,
  cancel, close, end, a bare Yes, No or OK), and `STAY` (a fixed function, isolated world, on a plain page)
  refuses the element when its own words, value, label or title send or leave; it must be in a dialog whose words
  warn; it is no form's (nor `form=` or `formaction`), no input and no link away, with nothing inside it; and the
  dialog holds no form and no field. Then the press runs in `driving()`, the same context Ask Claude's drive
  uses: both guards back on (`rearm`). After it (and `SETTLE_MS`, 3 s), the page is the applicant's again, but
  their Submit is held (`Keeper.holding`, `keepalive.STAY_HELD`): `lift(held=...)`, under the red note with
  Dismiss, where the in-page guard stays whole. Only their Dismiss on the note gives Submit back (`Keeper.dismiss`,
  with any flag's hold). That Dismiss is the guard's own tell (PR 477's design: `submit_guard.TELLS`, from the
  guard's closure, for a trusted press or the worker extension's marked one), so nothing the page can reach
  releases it: not a call of `__applyDismissHold`, nor a script's click on the note's button, nor a console line
  that looks like the tell (the re-review of #541). So a button that sends the form at any delay after the press
  sends nothing while the form is held. A fixed 3 s of guard was not enough: in the adversarial review of #541, a Continue that sent 3.5 s later
  went through. From the press on, the Keeper sends no more mouse moves on that page, since a page could arm on
  the press and send on the next one; the GET, which the page's code never sees, goes on. The same holds on a site
  with no entry. It is in `tests/test_submit_guard_hostile.py` (`PATHS`: the stay press and the generic stay
  press; `SESSION_PAGES`, sending 1.5 s, 3.5 s, 10 s and 60 s after the press or after the next mouse move, or after
  dismissing the hold itself, and `GENERIC_SESSION_PAGES`, the same on a site with no entry): a change here gets an adversarial review
  before it merges (KAN-666).
- **When a session ends anyway.** On every site the Keeper reads for `ENDED` (past tense only: "was ended due to
  inactivity", "has expired"; never "will expire" or "will be signed out due to inactivity") showing anew, the
  address turning to a timeout page (`ENDED_PATH`: Eightfold's `/session_timeout`), or, where the entry knows the
  form's own pages (`form`: Oracle's `/apply/section/<n>`, Workday's `/apply`), the page leaving them. Words or an
  address there from the first look (a sign-in page's) are no new end. Then, once (`rehearsal.session_lost`): the
  tile goes to handoff with "<company>'s session ended; press Fill again after signing in", the phone push says
  the same (`phone_push` on), Ask Claude stops (`askable` off), and the open-forms list notes `session ended`.
  The page stays held: Fill again, from its note or the window (`refill` lets `POST /fill-again` take it), fills
  it anew.
- **The tile's session line** (`session` in the caption, `.session`): "Held since 10:42; Apply keeps Oracle
  Recruiting's session alive; it signs you out after about 30 min idle" ("the site's" and "its idle limit isn't
  known" on a site with no entry), then the last stay press, or "Session ended at 11:15". `Site.minutes` is a
  system's published default; an employer can change it.
- **Still open.** No site's dialog words or stay name are verified live, nor Taleo's beacon address (the first
  `own` to fill). The GET of a page's own URL reloads it on the server: a system that keeps one flow per page
  load could take it as a second window; if one does, set `ping=False` in its entry. A stay button that is an
  `<input type=button>` is never pressed (an input is refused). A rehearsal held past each limit is the live proof
  still to make; put what is seen in the site's entry.

**Tests.** `tests/test_keepalive.py` (in CI; its browser cases skip there without Chromium): the table and the
generic rules, the warning and ended words, the names never pressed, the Keeper's turns on a fake page (generic
ping, host change, timeout address, the site's own address), a fake Oracle form whose session dialog gets only
Continue, the dialogs of Taleo, SuccessFactors, iCIMS, a TAL.net-like site and an unknown site each getting only
their stay press, warning words with no dialog role getting none, the expiry told through `_Kept.hold` with Fill
again after, the ping on loopback with its cookie (and the own address, same origin only), and the same press and
ping on a plain Worker, and the Submit held after a stay press until the Dismiss. `tests/test_into.py -k session`: Fill again on a form whose session ended.
`tests/test_submit_guard_hostile.py -k "session or stay"`: both stay presses against every hostile page, and on a
held page through `_Kept.hold`.

## Fill again from outside the page: `POST /fill-again` and `apply fill-again` (KAN-672)

Agents and Lisul can press Fill again without a click in the Worker's page:

```
uv run apply fill-again 54321            # the window's port, when it holds one form
uv run apply fill-again <application id>  # the form on that tile
```

- `POST /fill-again` takes `X-Apply-Token` and `{"id": "tile-0"}`. `Dashboard.fill_again` accepts it only
  while the tile's `askable`, `refill` or `again` is on: a rehearsal's held or paused page, before Lisul presses
  Submit. Else it is a 409 or a 404 with the why. `again` is on while the Worker holds the page, whatever
  stopped the fill (failed, ruled out, ready), so a Student run, which has no Ask Claude and so no `askable`,
  can fill it again too: the student window's Try again (KAN-873).
- `_Kept.hold` takes it at its next turn (`Board.fill_again_asked`) and returns AGAIN, as the page's button
  does. The form fills anew under the same guards. It never submits.
- **Fill again types the form's answers as they were; no model writes or reviews them again** (KAN-774,
  2026-12-16). The rehearsal keeps one `worker.FormMemory` for each form: a Python object in Apply's own
  process, never in Chrome and never on disk, for as long as the form's thread runs. Each fill of the form gets
  it: Fill again, and the fill after its Chrome closed mid-fill, in whichever Worker fills it. It holds one
  answer for each question key (the field's name and its label on one line), exactly as it goes on the form,
  and the last Pre-submit review's problems. A large form's memory is about 16 KB (four 350-word essays).
  - **What the AI wrote** goes in as it is written: each essay and AI draft, and Regenerate's new answer.
    After the fill's last read-back (`_Planned.remember_shown`), an answer the page took in other words (a
    replan's) is kept in those words. One the page did not take stays as it was: the read-back flags it, and
    the student's fix on the page is what the next fill types. Apply never presses Fill again by itself.
  - **What the student put on the form** goes in too, and wins over the AI's: what they typed on a held or
    paused form. The rehearsal reads the form as it hands it over (`as_handed`, with
    `sent_capture.Capture.read`), and again as the student presses Resume or Fill again: a field whose value
    changed between the two is theirs, and each later fill of the form keeps it (`_Planned.keep`), the fill
    right after a Resume too, for every Filler. A value `_Planned.keep` takes from a Filler's own read of a
    paused step (`resumed`) is not kept past that fill: with no read of the step at the pause, it can be one
    the job site put there itself. A reopened form's own answers come with each of its fills (`draft`). A
    field whose value at the hand-over is unknown is never theirs (a step the fill never reached, a fill that
    failed before it was held): the site may show what it kept itself, and a wrong value would come back on
    each Fill again. Nor is the AI's own answer that Regenerate put on the page after the hand-over: what
    Apply or Claude changed on the page is never the student's (KAN-693). A field they cleared is theirs, as
    a blank, so no fill types it back, but only in the page's document Apply handed over (its
    `performance.timeOrigin`, read at the hand-over and again), and only while the form still shows another
    answer it showed then. A page the student reloaded, or the site loaded anew, reads blank where it kept
    nothing, though it may keep a field (a default, the email from the account); a page the site reset in
    place reads blank everywhere. Blanks kept from either would leave the form empty on every Fill again. A
    field cleared on an earlier step of a form whose Next loads a new document is filled again. Never a file,
    which each fill gives again, nor an attestation, which stays theirs to tick. A multi-select is kept as the
    list of its picks (`_picks`): the page reads it as one string with "; " between picks, which no Filler
    can pick, and an untouched one compared as that string with the read-back's list looked changed.
  - **Only an answer whose field asks the same question now is taken.** The profile's and the Answer bank's
    answers are not kept: code plans them again, so a fix there, or a changed bank answer, reaches the new
    fill, unless the student typed over one. A flag never has an answer written again: a flagged answer is
    typed as it was and flagged again.
  - **No review on Fill again** while no model wrote for the form since its last review
    (`_Planned.reviewed_before`): the last review's problems show again, but for one with an answer the
    student typed over. Each model write makes the memory's last review stale (`FormMemory.problems = None`):
    an answer to a question the form did not ask before, a replan's wording, and Regenerate's new answer. So
    the next fill reviews it, even when the fill that wrote it was never reviewed (its review hit the Usage
    cap, or its read-back failed). A flag shown again is never one for an answer no review read. So Fill again makes no
    essay, draft or review call, which before cost a form's essays and its review again against the
    student's daily Usage cap. A form that failed before it was held takes its essays from `apply.unsent`
    (on disk) as before.
- A port with several held forms is refused, and the error lists their Application IDs. `into.fill_again`
  never guesses. The command then waits for the new fill to stop and prints how it stopped.
- Tests: `tests/test_into.py` (in CI), `tests/test_rehearse.py -k "fill_again or try_again"` (Chromium).

## A fresh page is guarded before its first load (KAN-682)

Fill again, and each rehearsal's first page, opens the link in a fresh page.
`_Kept.open` opens it inside `submit_guard.guarding_on_open()`. The Worker
browsers (`browsers.py`) and plain Workers (`plain/site.py`) then call
`submit_guard.on_open(page)` before they navigate, so the rehearsal's guard is
on before the page's own code first runs. `guard()` then needs no reload.
Before this, the page loaded once with no guard, and a page whose own script
sent the application as it loaded sent it then. The test fakes don't call
`on_open`: they are guarded after the load and reloaded, as before. A live
run's page is not opened inside `guarding_on_open`, so nothing changes there.
`tests/test_submit_guard_hostile.py` has the case.

## What a held form sent (W11, `apply.sent_capture`)

WorkIt keeps what each application sent (`PUT .../applications/{job}/sent`), and the student may change a field on
the held form after the fill. So on each turn of the held page (`tend`) a click listener goes into each frame's
document, and on a press of any button there (Submit, Next, Save and Continue), before the page's own handlers run, it
reads every question's field with `on_page.FIELD` (a custom list's picked option too) and hands the values to Apply
through a binding. Each press keeps what that page shows, so a form of many steps keeps each step as it was left.
Approve and submit reads the form the same way just before Apply presses (`before_press`): a plain Worker's press is
the worker extension's. At the confirmed submit, `rehearsal.sent_answers` takes each field's value from the press,
else the Record's; an AI answer the student rewrote is no longer marked AI.

- **It only reads.** It never prevents, delays or changes a press, so it is no guard code and needs no Worker
  extension release. A read that fails sends nothing, and the Record's value stands.
- **A page could call its binding with values of its own:** that changes only the student's record of what was sent,
  never what is submitted. Only this form's questions are kept, and a call past `MOST` characters is dropped, so a
  page's calls can't grow Apply's memory.
- **A secret's field is never read** (`records.SECRET`: a password, a PIN), so it never comes into Apply's memory.
- **A text box read empty at the press sent nothing**: an AI answer the student cleared is not recorded as sent.
- **Not read:** Workday's Review page has no fields, so its answers are those each step showed as it was left.
- **A file the student swapped in** goes by its own name, never as AI's: Chrome reads every chosen file as
  `C:\fakepath\<name>`, and a name other than the fill's is theirs. The Sent resume is then named only when that name
  is the resume's (`student.resume_ref`).
- **Cost** (2026-11-27, a 60-question form, Chromium and a plain Worker alike): about 2 ms a turn to put the listener
  in, and 7 ms of a press to read every field.
- Tests: `tests/test_sent_capture.py` (Chromium and a plain Worker, run by hand) and `tests/test_local_data.py`.
