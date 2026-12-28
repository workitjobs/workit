# Tailor Resume: one click, changes in place

Status: **built 2026-10-25** (placement, the truth rule's known words,
resume-local skills (migration `a3d7f1c9e2b4`), the run that saves, and
the editor's review); the clean-up is still open (the end of this file).
It replaced Tailor's proposals and Done (KAN-217, `backend/CLAUDE.md`,
"Tailor").

## Goal

A student tailors a resume to a job posting in one click and lands in the
editor with the tailored resume already compiled. There are no proposal
cards to accept and no Done. Every change WorkIt made is marked in the
editor, and the student can revert each one there until they click Save.

**One tailored resume per posting; running Tailor again replaces it.** The
posting's page opens its tailored resume's review once it has one. The
review's Back opens Choose Keywords again on the resume the run started
from, and a new run replaces the tailored resume in place: the same id,
name and star, made again (2026-10-26). Step 2 says so above Tailor Resume,
since the run asks for no confirmation.

## The flow

The screen shows three steps (`TAILOR_STEPS`), each under the same top
row in the brand tint (`TailorBar`): Back, the step on one line ("Choose
Keywords · Step 2 of 3"), and the step's way on (Next, Tailor
Resume, Finish). The steps: Pick a Resume (1 below),
Choose Keywords (3 and 4), and Review Changes (6). The run (5) is a
loader over Choose Keywords, not a step.

1. **The student picks a resume** on the posting's Tailor screen, from the
   shared resume list every resume dialog uses (KAN-318, KAN-406): a built
   resume or an upload. It never starts on a resume tailored to another
   posting, which would carry that job's changes in.
2. **The API builds the view** of that resume once (`build_view`). Every
   later step reads this one view.
3. **The keyword match.** The posting's keywords (`keywords.ensure`, KAN-215)
   are matched against the view (`keywords.match`). The screen shows the share
   as a ring, the matched keywords beside it, and the missing ones to pick.
4. **The student picks the missing keywords to add as skills.** A keyword
   the student does not pick is never written into the resume. A picked
   skill goes on the tailored resume only, never into the experience bank
   ("A picked skill belongs to the tailored resume", below). The missing
   keywords show In Your Experiences first (KAN-587: those the student's
   whole bank already shows in an entry, a bullet or a skill, though this
   resume leaves them out, so a pick there claims nothing new; the match
   answers them as `in_experiences`), then Required, then Preferred. KAN-587
   asked for Add All back; the user chose this grouping instead, so no pick
   is made in bulk. A note says a picked skill may
   be named in the bullets and that an interviewer can ask about it. A pick
   never moves the score, and each keyword takes its own click: a score that
   rose with each pick, and Select All, paid the student to claim skills
   (2026-11-01).
5. **The student clicks Tailor Resume.** One request does all of this,
   with no confirmation step:
   - places each picked skill in the resume's skills (group and position,
     from the model's answer, below),
   - rewrites the bullets the posting cares about (the model, under the
     truth rule),
   - orders each entry's bullets by rank (Postgres text search, as today),
   - saves the result as the posting's one tailored resume, named
     "{student's name} {company} {title} Resume" (`routers/tailor.py`'s
     `_name`): the title loses any bracketed part ("(Seattle, WA)",
     "[Remote]"), and a name over Rename's 80 characters cuts the title,
     never "Resume",
   - saves the job posting to the student's Tracker as
     `saved`, in the same commit (KAN-217, 2026-11-05): a student who
     tailored for a job is preparing to apply, so it leaves the Jobs page
     and waits on the tracker. A job already queued or applied keeps its
     stage. Jobs tailored before this were saved once by the data
     migration `b6d2e8f4a1c7` (the listed ones, dated when they were
     tailored),
   - answers with the tailored resume's id and the **changes**: what each
     change replaced (below).

   While it waits, a loader in the middle of the window (`TailorRunning`,
   a modal that Esc and a click outside do not close) shows a small page being rewritten and the run's real phases as a list:
   a check on each done, a spinner on the one running. The screen runs it through
   `/api/tailor`, which streams the API's `POST .../tailor/stream` as
   NDJSON: the loader reads your resume and the job until the
   `asking` line (the prompt has gone to the model), rewrites your bullets
   until `generating` (its answer is back and the run applies and saves it),
   builds the tailored resume until `done`, then opens it while the editor
   loads. Every check before the model call (an empty bank, a posting
   already tailored) still answers as an HTTP status, since the route runs
   to the model call before it starts the stream; a failure after that is
   an `error` line with the same status and message. A failure closes the
   loader and shows its message on the Choose Keywords card. `POST .../tailor`
   answers the same run as one JSON body and stays for other callers.
6. **The review opens on the tailored resume**, compiled, in the editor
   on Tailor's page, with a Suggestions panel beside it (below,
   "Suggestions"): one row per change with Undo, and Undo All by the
   filter. The run's keyword match before and after
   is kept with the record but not shown: Choose Keywords already showed
   the match. Each change's line is tinted on the resume
   until the student undoes it. The student edits directly, and editing a
   changed item removes its mark and card.

## What is removed

| Today | After |
|---|---|
| `propose()` returns change cards (reword, order) | The run applies the changes itself |
| Accept and reject per card, before saving | The change is saved; its card's Undo reverts it |
| `POST .../tailor/done` | Gone: the run saves |
| "Have you used X?" questions, and `show_skill` changes | Gone: step 4 picks the skills before the run |
| Yes added the skill to the experience bank | A picked skill stays on the tailored resume only |
| Done's second truth-rule check (the browser could send any text) | Gone: no text comes from the browser; the run checks the model's text once |

## The view is the working copy

The run changes the resume as a view: it starts from the picked resume's
view and changes it in memory (new wording, new order, new skills). The
editor and the PDF read a view too, so what the student sees is what the
run made.

**A view is never stored.** It is a pure function of the bank and a
resume's choices (`resume_view.py`). So the run saves its changes as the
tailored resume's **choices** (and each new wording as a bullet variant,
as Done did), and the editor builds the same view from them. The
rule in `backend/CLAUDE.md` holds: every resume feature reads the built
resume view, and a rule about what shows lives in `build_view` only.

## The model's job

One call per run, as today. The prompt holds the posting's job part, its
keywords, the view (entries and bullets with handles, in the resume's own
order and wording, and only the skills it shows), and the picked skills to
place. The reply has two lists:

```json
{
  "rewords": [{"bullet": "b2", "text": "..."}],
  "placements": [{"skill": "Go", "group": "Languages", "after": 2}]
}
```

`rewords` keeps today's rules: the handle check, the truth rule, the
overlap check (`keeps_its_bullet`), the token budget and the reply cap
(`backend/CLAUDE.md`, "Tailor"). **A rewording that changes only case,
spacing or punctuation is no change** (`same_words`: the same words,
numbers and symbols in order), so "Built X." for "built X" is skipped,
not counted as dropped: until KAN-811 a period alone was marked as
Tailor's rewrite.

## Skill placement

The prompt numbers each skill the resume shows once, by group. The numbers
never change during the run:

```
The resume's skills:
Languages: [1] Python, [2] Java
Tools: [3] Git, [4] Docker

Place these skills: Go, Kubernetes, Terraform
```

For each picked skill the model answers a **group** (an existing one, or a
new name when none fits) and **after**: the number of the existing skill it
goes after, or 0 for first in its group. The model copies a number it can
see, like a bullet handle; it never counts or shifts numbers.

Code checks each placement on its own, so one bad line loses nothing else:

| The placement | Code does |
|---|---|
| `after` is a skill in the same group | Insert after it |
| Two placements share one `after` | Both go there, in reply order |
| `after` is out of range | End of its group |
| `after` names a skill in another group | Trust the group: end of its group |
| A near name of one group ("Programming Languages" for "Languages", "Cloud" for "Cloud & DevOps": one name's words hold the other's, plurals and "and" aside) | That group; two groups that match are no match |
| A new group name | Keep it if it is short, is not an existing group in other case ("tools" for "Tools"), holds no identity placeholder, and the run has made at most two new groups; else "Other". Its words in lower case are written as a resume writes them ("cloud & devops" to "Cloud & DevOps") |
| A picked skill with no placement, or a name the model changed | End of "Other" |

**The group wins over the number**: the student sees the group label, and
a skill under the wrong label looks wrong, while one place off in its line
does not. Code then walks the existing skills in order, inserts the new
ones after the skill each names, puts `after: 0` first in its group and new
groups last, and renumbers every position from 0. The model's numbers never
become positions, so the saved list has no duplicate or gap.

Built: `place_skills` (`services/tailor.py`) does the insert with
renumbering; `with_changes` could only append a skill at the end.

## The truth rule

A wording may hold a number or tool only if its original bullet or what
the student has already said holds it (`tailor.known`, decided
2026-10-25): the view's skills, **the picked skills** (picking one says
the student has it), and **the posting's keywords the resume already shows
anywhere** (`keywords.match`, coursework included). So "algorithms", in
the resume's coursework, may go in a bullet; "backend", missing and not
picked, may not. Each missing keyword has one way in: the student's pick.

## Marking and reverting changes

The editor needs to know what the run changed, and what was there before,
to colour it and to undo it. The browser keeps that record in sessionStorage;
it is never stored in the database.

**The run answers with the record, and the browser keeps it.** The run's
response lists each change with what it replaced, by handle and id:

```json
{
  "resume": {"id": "...", "name": "Sam Seeker Acme Backend Intern Resume"},
  "edits": [
    {"kind": "reword", "bullet_id": "...", "text": "Built Python billing services",
     "before": "Wrote billing services in python", "before_variant_id": null},
    {"kind": "order", "entry_id": "...", "label": "Software Intern, Acme",
     "bullet_ids": ["<b2 id>", "<b1 id>"], "before_ids": ["<b1 id>", "<b2 id>"]},
    {"kind": "skill", "skill_id": "...", "label": "Go", "group": "Languages"}
  ]
}
```

| Change | Revert | Through |
|---|---|---|
| A new wording | Show the `before` wording again | The editor's choices PATCH: `variant_id` = `before_variant_id` (null: the bank's own wording) |
| A new bullet order | Put the entry's bullets back in `before_ids` order | The choices PATCH: the entry's positions |
| A picked skill | Take it off the resume | The choices PATCH: `shown` false (the skill row goes with the resume) |

- **Not in the server's memory.** The API runs as several instances that
  restart (Cloudflare Containers, `backend/CLAUDE.md`, Deployment), so a
  record kept in one instance's memory is gone on the next request. The
  browser holds it in the editor's state.
- **The run saves the tailored resume before the editor opens**, so the
  editor, the PDF and Fit to One Page work on it as on any built resume.
  The record only colours and undoes; the resume never depends on it.
- **Undo or an edit drops that change from the record**, so its
  tint and card go. The record stays while it holds the run's match, so
  the panel keeps the score once every card is gone.
- **The record lives in `sessionStorage`** (per tab, wrapped in
  try/catch), so a reload in the same tab keeps the suggestions; a new tab
  or device starts with none and the page says so in one line.
- **The student's own edits are not marked.** Only the run's changes are.

## Suggestions

The review step (`/jobs/[jobId]/tailor?resumeId=`) shows one resume, the
tailored one in the editor, with its changes marked on the page and listed
in a Suggestions panel beside it, as a Google Doc's suggestions sit in its
margin (`jobs/[jobId]/tailor/tailor-suggestions.tsx`, KAN-499). A before
and after side by side showed too much at once, and was replaced.

- **The page's top row**: Back at the left (`TailorBack`: Choose Keywords
  again on the run's source, to pick other keywords and run again, which
  replaces this resume; Pick a Resume when this tab has no record of the
  run), the step in the middle on one line ("Review Changes · Step 3 of
  3"), and Finish at the right. **Finish opens Your Resume Is Ready**
  (`ready-to-apply.tsx`, KAN-217): a status line, "Saved to your Tracker."
  with View, then Apply Yourself, two numbered steps, Download PDF and
  Open <Company>'s Application (the employer's form in a new tab, then
  "Did You Apply?" on this resume). The primary button is always the next
  step: Download PDF until the file is saved, then Open, which also takes
  focus. Or Let Auto Apply Do It is a block of its own, only where the
  form can be filled; its Auto Apply attaches this resume. Closing it goes
  back to the page that opened Tailor, else the job posting. Every change
  is saved as it is made, so Finish saves nothing, and suggestions not
  handled stay as the run made them.
- **The page is laid out as a Google Doc.** Under the top row, the name's
  row: the resume's name over the job, and at its right the Original and
  Suggestions icons (`FileIcon` and a lightbulb with the count, never the
  sparkle, which reads as Scout's), then Download. Each icon is tinted
  while its column is open and closes it when pressed again. The name
  renames in place (`ResumeTitle`). Under that, the editor's one slim bar
  (`SLIM_BAR`, the same as the editor's own page): editing tools only; its
  layout and folding rules are in the comment on `Bar` in
  `resumes/[resumeId]/toolbar.tsx`. No Ask Scout on this page: the panel
  holds the column beside the page, and a second AI entry split the page.
  The page runs to its edges: a 16px gutter and no width cap.
- **The views beside the page open from a rail** (2026-11-23, after
  Gmail's): a column of icons down the page's right edge, on the page's
  own ground with no box, holds Suggestions (with its count), Sections,
  Format and Original, each named by its tooltip. A press opens that view
  beside the rail, sliding out over 200ms (still with reduced motion),
  and tints the icon; a press on the open one closes it. The chevron at
  the rail's foot folds it away, with any open view, to a tab at the
  window's right edge ("Show Side Panel"), kept per browser
  (`workit:review-rail-folded`). One column shows at a time. **The panels
  are white with the desk's outline, never the brand tint**, the colour
  every picked control wears, so a panel read as picked. Below @4xl,
  where the rail does not show, the title row's icons open the views.
- **The Suggestions panel's top is two rows**: "Suggestions" with a grey
  count and its close, then the type filter and a ⋯ holding Show or Hide
  Marks on the Page and Undo All Suggestions, in words, Undo All last and
  red. **The top stays put and only the list scrolls**: the column caps
  the panel's height at the window below the column's top, less 24px,
  measured on every scroll and resize (`useFitToWindow` in the editor),
  read no higher than where the column sticks (reading past it grew the
  cap as the page scrolled). The list is `relative`, or the sr-only
  labels of cards past its fold stretched the page's scroll. Neither the
  page nor the list bounces at its end (`data-no-bounce`, y only, so the
  trackpad's swipe back still works).
- **A section per resume entry, top to bottom as on the page**
  (`pageOrder`), Skills where its lines sit: the entry's title, its
  organization, how many suggestions it holds and a caret. Only sections
  fold. Entries sit under hairlines with no box, and a change has no box
  either: each row's badge sits on its entry title's edge, and its name
  and change after it. A card's Undo is "Undo This Change" in its
  tooltip.
- **A rewording shows Was over Now, both always** (`wordChanges`, a
  longest common run of words; the user's pick of three): the student
  keeps or undoes it by comparing the two. When at most half its words
  are new, the gone ones are struck in grey and the new ones tinted the
  reworded blue, as the page tints the line; when more changed, neither
  line is marked, since a line all marked marks nothing. **Added and
  removed show as pairs**: a skill as a chip, green added or grey struck
  removed; a line beside a bar, green added or red removed, its words
  plain.
- **Four change types, each a colour and a glyph** (`ChangeKind`):
  added (green, +), reworded (blue, pencil), removed (red, minus) and
  moved (amber, up and down arrows), so the type reads without telling
  colours apart. The run's changes map onto them (`changesOf`): a new
  wording is reworded, an entry's new order is moved, an added skill is
  added. **A type filter in the panel's top** (`TypeFilter`), a dropdown
  drawn as the Resumes page's Type filter is (`facetClasses`): its button
  names the type shown with its badge, and its menu lists All Types and
  each type present, each with its badge and count.
- **Changes show on the resume.** Every changed line is tinted in its
  type's colour, with an outline while its card is pointed at or open. **A
  click on one opens its line and Suggestions, on its card**: the panel
  opens if it was closed, its list scrolls to the card, and the card
  takes the same outline as the line. Hiding the marks takes the tints off
  the page; a click then opens the line alone, and the changes stay.
  Pointing at a row highlights its lines and turns it faint grey, never
  brand (a purple row read as selected); a click on its name also scrolls
  the page to them. **Hover never scrolls**: it made the page swim. The
  panel scrolls its own list to a row shown from the page, never the
  page: a `scrollIntoView` there cancelled the page's smooth scroll in
  Chrome. A small card beside the clicked line (`SuggestionPopup`) is
  **archived**, so one place holds every suggestion: `POPUP_LIVE` in
  `tailor-suggestions.tsx` says how to bring it back.
- **Original sets the source resume beside the tailored one**, in place
  of the panel, the two at one width, so a line reads against its twin.
  **The comparison only reads:** a plain heading over each, Tailored
  Resume and Original Resume, no toolbar on either, and no click targets
  or marks on the tailored page. The two scroll together, and the
  Original Resume heading has an X, the way out. The source (the record's
  `source`) draws read-only through the preview loader (`OriginalResume`
  in `resume-preview.tsx`), kept for the page's life.
- **Added bullets and removed lines are drawn but not yet made.** The
  run makes rewordings, moves and added skills only. **`?sample=1` on the
  dev server** adds a made-up change of each type, drawn from the
  resume's own entries (`sampleChanges` in `tailor-suggestions.tsx`);
  never in production, and their Undo does nothing. A run that adds or
  drops a line needs its `TailorEdit` kind, its `changesOf` mapping and
  its revert (`revertOf`).
- **Undo reverts a change** through the choices PATCH (`revertOf`, above)
  and drops it, so its card and marks go at the click (KAN-524), not
  after the compile, and no Undo waits for one (`live_page.md`). A
  reworded line's old words are drawn over the page until the PDF lands
  (`wordsBack`); a move back or a skill shows then. A change the render
  refuses gets its card back. Undo All is one PATCH (`revertAll`), each
  bullet's parts merged into one row. **There is no Accept** (KAN-499):
  every change is saved before the review opens, so Accept did nothing. A
  change stays marked until it is undone or its line is edited.
- **Reverting a move.** An order is read against the current choices:
  every bullet at another place than in `before_ids` is marked moved,
  even one a sibling's move pushed there. Each reverts on its own to its
  before place, its siblings shifting around it; the order change goes
  once no bullet is out of place. `untouched` drops a change the
  student's own PATCH touches, and `reverted` a reverted one.
- **Only Tailor's page reviews.** The editor takes the panel as a prop
  (`suggestions`); without it, as on `/resumes/[id]`, it shows no marks,
  and the top bar's Scout opens its assistant.
- **On a phone** the panel is a sheet opened by "Suggestions (5)" in the
  bottom bar, with the same cards; an open card's Show on Resume closes
  the sheet and tints its line, and a dot in the margin opens the sheet
  on its card. The phone editor covers the step's row, so its header
  carries the job, the step and Finish, and its arrow goes to the step
  before (KAN-574).
- **When every card is handled**, the panel says so in one line under the
  score.

## Other rules

- **One run, one `TAILOR` use**, counted after the model answers (lifted
  for now, KAN-319).
- **One tailored resume per posting, replaced by a new run** (above). The
  run finds it with `tailored_for(applicant, posting)`, refuses (422) a
  source that is that resume before any model call, and after the model
  answers clears what it alone owns (`clear_run`) and writes it again.
- **The source resume never changes.** The run writes only the posting's
  tailored resume, its local skills and the new wordings' variants.

## A picked skill belongs to the tailored resume

A picked skill is never written into the experience bank (decided
2026-10-25): it shows on the tailored resume and nowhere else. But a
resume shows a skill through a choice row (`built_resume_skills`) that
points at a `bank_skills` row, so the skill still needs a row.

**A resume-local skill** (decided 2026-10-25), as the bank already has
resume-local wording (`bank_bullet_variants.built_resume_id`, the editor's
typed wording). It needs the database, not the browser: the server builds
the resume from saved rows every time it shows it (the PDF, the Word file,
Apply's snapshot, auto apply with no tab open, another device), and
`built_resume_skills.skill_id` must point at a `bank_skills` row. A new
table (`built_resume_local_skills`) was the other option: bank readers
could never see it, but `build_view`, positions, the editor and the
renderer would each handle two kinds of skill. The column reuses all of
them:

- `bank_skills` gains `built_resume_id uuid NULL`, FK `built_resumes.id`
  **ON DELETE CASCADE**: deleting the tailored resume deletes its skills.
  A skill has at most one owner: an upload (`resume_id`), a built resume
  (`built_resume_id`), or neither (the student's own); a CHECK allows only
  one.
- **`load_bank` leaves resume-local skills out by default**, so the
  Experiences view, Generate, Scout, the recommender, the embedding and
  essay answers never see them. Only the tailored resume's own view loads
  them (one filter, in one place). Without that default, every reader
  that lists "every skill" would need its own filter, and one would miss
  it.
- The skill name index (`NULLS NOT DISTINCT`, ADR 0005) gains the new
  column, so "Go" on one tailored resume does not clash with "Go" in the
  bank.
- One migration, applied before the deploy that maps the column
  (`backend/CLAUDE.md`, Deployment).
- **A failed run saves nothing.** The skills, variants and choices go in
  one commit after the model answers; a model failure answers 503 with the
  message from `services/ai_messages.py`.

## Still open

**Clean up**: remove the questions, `show_skill`, `TailorChange` and the
proposal schemas left from the old flow, and update `backend/CLAUDE.md`
and `frontend/CLAUDE.md`. Everything else in this file is built.
