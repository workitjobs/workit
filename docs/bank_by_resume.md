# The experience bank by resume (KAN-343)

Status: **built 2026-10-23** (ADR 0005). Each uploaded resume owns its own
entries and skills; nothing is shared or merged across uploads. Apply
migration `b5e1c3a7d920` before the deploy and `c8f2a4e6b913` after it
(`backend/CLAUDE.md`, Deployment). The first design merged every upload
into one bank and recorded each entry's uploads in link tables
(`bank_entry_sources`, `bank_skill_sources`, migration `7c2e9a4b1f63`);
"What changes from the first design" below lists what went.

**Scope: the experience bank only.** Import, the bank's API and the
Experiences view change. Generate, Tailor's ranking, the recommender,
Scout, intake and the autofiller still read every entry in the bank, as
today. The same job on two uploads is two rows, and those readers see both;
that is accepted.

## Goal

A student with three uploads and two built resumes sees **All
Experiences**, everything they hold with copies shown once (KAN-440).
Each upload's entries are its own, so an edit on one upload's entry
never changes another's, and an import runs no duplicate check. The
**resume filter**, which showed one resume's facts at a time, is off the
page since KAN-1129 (below, "The Experiences view").

## The rule

- **An upload owns what its reading found.** Every entry and skill an
  import writes carries the upload's id (`resume_id`). An import never
  looks for the same entry under another resume and never merges. One
  exception (ADR 0006): an upload that confirms onboarding's parse preview
  (`?replace=matching`) replaces the other uploads' entries and skills it
  matches.
- **Two uploads that list the same job hold two entries.** Each is edited
  on its own.
- **An entry or skill no upload owns** (`resume_id` null) was made by
  intake, by Tailor's "Have you used X?", by Add (since KAN-1129; before
  it, by Add under a built resume pick), or before this change. The
  Experiences view shows it under All Experiences (below, "Unowned
  entries").
- **A custom section is owned as an entry is** (KAN-498,
  `custom_sections.md`): an import's sections belong to the upload and
  are replaced with its entries; one added on the page belongs to the
  student (no upload; under an upload's pick, before KAN-1129, it belonged
  to that upload). Its entries carry their own owner, which
  may differ from the section's.
- **Built resumes still point at entries** through their choice rows
  (`built_resume_entries`, `built_resume_skills`, KAN-207). A built resume
  holds what it shows, owns nothing and copies nothing (ADR 0001).
- **Sent resumes are not listed**: a sent resume is a frozen record
  (`sent_resume.md`), not a view of the bank.

| Kind | A resume holds an entry or skill when… | Stored where |
|---|---|---|
| **Uploaded resume** | the entry or skill carries its id | **new:** `bank_entries.resume_id`, `bank_skills.resume_id` |
| **Built resume** (base or tailored) | a choice row shows it | already there: `built_resume_entries`, `built_resume_skills` |

## Schema

| Table | Change |
|---|---|
| `bank_entries` | add `resume_id uuid NULL`, FK `resumes.id` **ON DELETE CASCADE**, index `(applicant_id, resume_id)` |
| `bank_skills` | add `resume_id uuid NULL`, same FK and index |
| `bank_skills` | the unique index `bank_skills_applicant_name_key` becomes `(applicant_id, resume_id, lower(name)) NULLS NOT DISTINCT`: one "Python" per upload, and one among the unowned skills (Postgres 15+; Supabase runs 15) |
| `bank_entry_sources`, `bank_skill_sources` | dropped |

- **One column, not a link table.** The first design needed a link table
  because a merged entry came from several uploads. With no merge, an
  entry has at most one upload.
- **Cascade on the upload's delete:** deleting an upload deletes its
  entries, their bullets and its skills, and so drops them from every
  built resume that showed them.
- **No new table, so no new RLS.** Both tables already have RLS on with no
  policies.
- **Existing data:** the migration sets an entry's or skill's `resume_id`
  when it has exactly one source row. An item with two or more sources, or
  none, stays unowned. Plain SQL; a migration must not run the parser.
- **Order:** the columns are nullable, so migration 1 is safe on the
  running code; apply it before the deploy. Dropping the link tables
  breaks the running code (`load_holdings` reads them on every
  `GET /bank`), so migration 2 goes on only after the deploy, as
  `9e4b2d7a5c18` did for skill links (`backend/CLAUDE.md`, Deployment).

## Writes

| Action | Route | What it does to the bank |
|---|---|---|
| **Upload** | `POST /applicants/{id}/resumes` | Inserts every entry and skill the reading found, owned by the new row. Flush the `Resume` row first (the entries point at it). Every screen sends the reading the student checked in the review (KAN-895). |
| **Import Updated Resume** (the resume picker's replace at the limit; off the Resumes page's rows since KAN-362) | `PUT /applicants/{id}/resumes/{resume_id}` | **Replaces** the upload's entries and skills: delete what it owns, insert the new reading, which the student checked first. The picker and the review say first that the old entries and the edits to them go (KAN-895; "No warning" until then). |
| **Import Again** (read like an upload: AI first, the parser behind it, KAN-732) | `POST /applicants/{id}/bank/import` | **Replaces**, as Import Updated Resume does. |
| **Delete an upload** | `DELETE /applicants/{id}/resumes/{resume_id}` | Deletes its entries and skills (cascade). The confirm is unchanged. |
| **Add an entry or skill** | the bank's create routes | The page sends no pick (KAN-1129), so the item is unowned. The routes still take `?resume_id=`: an upload's id makes it owned by that upload; a built resume's id leaves it unowned and shows it on that built resume (a shown choice row at the end of its section). |
| **Intake, Tailor's "Have you used X?"** | their own routes | Unowned, as today. |

- **A replace deletes the student's edits** to that upload's entries, and
  drops those entries from any built resume that showed them. Accepted:
  the student asked for the file to be read again.
- **The duplicate warning on Add** (`DuplicateEntryError`, "Save as new")
  checks only the same owner's entries: the unowned ones when Add sends
  no pick, else the picked upload's.
- **Every write still goes through `services/bank.py`** and clears the
  bank embedding.
- **Tailor's upload source must stop re-importing.** Today
  `tailor.upload_source` calls `merge_import` on every run and Done. Under
  a replace, each Tailor run would delete and rewrite the upload's
  entries, and the tailored resume's choice rows with them. It reads the
  entries the upload owns instead (no `find_duplicate`). This is the one
  change outside the bank, and only to keep Tailor working.

## The API

`GET /applicants/{id}/bank` keeps its shape: `resume_ids` on each entry and
skill, and `resumes` (kind, name, posting, primary, created_at, and
`edited_at` for the resume list's date, KAN-361), which the resume filter
read and which now names a section's owning upload.

- **`resume_ids`** is the owning upload (at most one), then the built
  resumes that show the item. `load_holdings` reads the owner from the
  column and the built resumes from their choice rows; the two link-table
  queries go.
- **Filtering stays in the browser** (`holdings.ts`): an upload pick shows
  the items it owns; a built pick shows what it shows. The page uses no
  pick since KAN-1129; the rules stay for the filter's return.

## The Experiences view

- **The page has no resume filter since 2026-12-21** (KAN-1129, the
  user's call): it shows All Experiences only, Add saves into no upload,
  and a `?resume=` is ignored. The notes below on the filter, the pick,
  Open Resume, Clear All and the old-upload prompt describe the page as it
  was; `resume-filter.tsx` and `holdings.ts`'s pick rules stay, so the
  filter can come back. What went with it: Open Resume, Clear All on a
  section (it was offered only under a pick), the old-upload prompt
  (Import Again on an upload that owns nothing, still on the Jobs page's
  Import Your Resume), the editor note's links (its names are plain words
  now) and Scout's switch to a resume that holds the entry it visits.
- **The resume filter named the pick** (the design review of 2026-12-03):
  a dropdown in the toolbar's filter row, as the Tracker's Company dropdown,
  with a search over the names and postings: All Experiences, then the
  uploads, the generated and the tailored resumes, each with its kind or
  posting under its whole name and the Primary badge. It is tinted while a
  resume is picked; a pick applies at once, and Clear goes back to All
  Experiences. It replaced the Showing card below, which looked like
  content and took three presses to a pick.
- **The Showing card named the pick, until 2026-12-03** (KAN-361, KAN-363): the resume's
  name, its type or the posting it was tailored for, the Primary star, and
  **Change Resume**, drawn as the Resumes page draws a resume. Change Resume opens **Choose a Resume to Show**, the resume
  list Auto Apply, Tailor and Did You Apply? share (KAN-360, grouped as
  the Resumes page since KAN-406): a search, then Uploaded, Generated and
  Tailored, names that wrap. A click or the arrow keys move
  the pick, and **Show Resume** applies it; Cancel leaves the page as it
  was. All Experiences is a card over the list, in the dialog's radio
  group.
  The table carries no counts; the section nav shows them for the pick.
- **All Experiences is the only view** (KAN-440, KAN-1129). It was removed
  with the owner column, which left a student with a resume no view of the
  whole bank, and came back as the filter's first choice.
  - **Copies show once.** `GET /bank` gives each entry a `copy_group`, from
    `copy_key`, so the rule stays in the API and the browser only groups by
    it (`holdings.ts`, `rowsOf`). The row is the primary resume's copy, else
    the first. Skills group by name in the browser. Nothing is merged.
  - **A copy with other bullets has no mark for now** (2026-11-09). A
    line under the row, "Other bullets on …", named the resumes that show
    it, and a "2 Other Versions" button replaced it in KAN-740; both read
    as clutter. All Experiences shows one copy, so the others show by
    picking their resume. `otherVersions` (`holdings.ts`) still finds them. A note on every copy repeated itself on every row of a
    Generated resume's bank, as the "Also on" pill did before KAN-363.
  - **An edit changes the one copy.** Deleting it leaves the next copy as
    the row. Clear All is off here, since a row stands for copies on several
    resumes; it worked under one resume only, so it went with the filter.
  - **Not From an Upload is gone** (KAN-440). It was there so no item fell
    out of every view, as 96 entries of 8 students did on 2026-10-24. All
    Experiences holds them now. A copy no resume holds, with bullets the row
    does not show, stays a row of its own, so it cannot hide behind its twin.
    Bullets compare in any order (KAN-815): a copy whose bullets the row
    shows in another order hides nothing, and compared in order, a reorder
    on the entry's form brought such a copy back as a second row.
  - **The rule is exact.** A copy with a month missing is a separate row
    (two "Stony Brook University" rows, one with no start date).
  - It replaced a dropdown (2026-10-24) that put uploads, built resumes and
    Not From an Upload in one flat list, with no search, long names cut
    short, and one more line for every tailored resume.
  - The bar it became (KAN-361) was loose text, with Change Resume at the
    page's far edge and Not From an Upload as a link under it; it looked
    like no resume anywhere else in the app (KAN-363, 2026-10-24).
- **The side menu** (2026-12-03) stands beside the cards, under the held
  toolbar: every section with its count, the one in view
  lit, a click gliding to its card. Where the page is too narrow for it,
  the section nav (KAN-349) takes its place: a sticky row of the same links.
- **Every section shows under every pick, empty too** (KAN-814), in one
  order: Education, Work Experience, Projects, Leadership & Activities,
  Awards, Certifications, Skills, then the student's own sections. An empty
  section is a short card, its heading, + and pencil and one line on what
  goes there: "No awards yet. Add scholarships, honors and prizes.", or
  "No awards on this resume." under a pick. Its link in the section nav
  shows a muted 0. A search still hides a card it finds nothing in.
  - **This reverses KAN-440's quiet line.** KAN-440 put every empty
    section on one line under the cards ("Nothing yet in Awards +
    Certifications +"), since three "Nothing here yet" cards pushed Skills
    off the screen. In small grey type at the page's foot, it went unseen,
    so a student with no awards could not tell the bank had an Awards
    section. A short card keeps the page compact and in view.
  - **The section is "Work Experience" on every screen** (KAN-814): beside
    the page's name, "Experience 14" in the section nav read as a count for
    the whole Experiences page. A printed resume keeps the heading
    "Experience"; its entries are still a "Job" ("Add Job").
- **The page opens on All Experiences**, always (KAN-1129). It ignores a
  `?resume=`. Until KAN-1129 it opened on the primary resume, else the
  newest of any kind.
- **Unowned entries** show under All Experiences.
  - **Intake's entries**, a Tailor "Have you used X?" skill with no Done,
    and the multi-source entries the migration left unowned land there.
    Removing that pick (2026-10-23) left them under no pick: on
    2026-10-24 the shared database held 96 such entries and 242 skills
    for 8 students, which every reader still used and no student could
    see, edit or delete. The pick came back for that.
- **Add** (each card's +) saves into no upload (above, "Writes") and stays
  in view, so the "Saved to your bank. It's under All Experiences…" notice
  goes.
- **The editor names the other built resumes a save changes** (KAN-363):
  "Saving also changes this entry on Resume #3 and The Allen Institute…"
  (no full stop), over the editor's buttons, with two names at most and
  then "and N more".
  Each name has a document mark and is plain words; until KAN-1129 it was
  a link that showed that resume on this page (`?resume=`). An upload's
  entry is never on another upload, so uploads are never
  named. The entry's view names none: it was an "Also used in …" line
  under the title, then an "Also on" pill at its foot, and Generate puts
  most entries on every base resume, so nearly every entry carried it,
  long before the student edited, when it matters.
- **Open Resume opened the picked resume, until KAN-1129**, beside the
  filter, as a Resumes row does: a built resume in the editor, an upload
  on its own page (KAN-366), and the Back of either returned here.
- **The old-upload prompt, until KAN-1129** ("This resume has no entries
  in your bank yet. [Import Again]"), showed for an upload that owned
  nothing. Import Again on the Jobs page's Import Your Resume still writes
  that upload's own entries.
- **Delete** deletes that one row, from the foot of the entry's form
  (KAN-363, a dialog since KAN-740), which the entry's pencil opens in its
  section's list (the card's heading pencil opens the list). Its question, across the form's foot,
  still counts the built resumes that show it. An edit there changes the one
  copy too, so under All Experiences an edited entry with a copy on another
  resume comes back from the form as two rows.
- **Clear All, until KAN-1129** (KAN-352), in the ⋯ of a section's list
  (KAN-740; a card's ⋯ from KAN-732), deleted every row the section showed
  under the pick, as Delete Entry does each one. Under a built resume's
  pick those rows belonged to uploads, so the confirm named the uploads
  that lost them too.
- **Scout's walk** (intake marking an entry) stays on All Experiences: an
  entry that is a copy becomes its row while Scout is on it, so the mark
  lands. Until KAN-1129 it switched to a resume that held the entry when
  the pick hid it.

## What changes from the first design

| Goes | Why |
|---|---|
| `merge_import`'s merge (`find_duplicate`, `_merge_entry`) | an upload never merges |
| `bank_entry_sources`, `bank_skill_sources`, `_add_sources`, `clear_sources` | the owner column replaces them |
| Import Again "only adds" | it replaces the upload's entries |
| ADR 0003's merge rule and "delete leaves the bank" | ADR 0005 |

Stays: Generate, Tailor's ranking, Scout, the recommender, intake and the
autofiller read the whole bank as today (`copy_key` stays in Generate and
intake); every reading asks the model first, the parser behind it
(KAN-732, ADR 0007, which replaced "the parser only, unless the student
asks"); one
transaction for the row and the bank writes; the 5-upload limit. The import
summary (`lib/import-summary.ts`) loses "filled in", since nothing merges.

## Considered options

- **Keep the merge** (the first design). Rejected on 2026-10-23: one
  entry shared by several uploads made each upload's view hard to reason
  about, and an edit on one view changed the others.
- **Give Generate and the readers one source** so copies do not count
  twice. Rejected: out of scope. Copies are accepted in every reader.
- **Warn before a replace.** Rejected: the student clicked to have the
  file read again.

## Build order (done)

1. **Migration 1**: add the two `resume_id` columns, fill them from
   single-source links, swap the skill index. Check offline with `--sql`;
   the user applies it before the deploy.
2. **`services/bank.py`**: an import inserts owned rows with no duplicate
   check; `replace_upload(resume_id)` deletes the upload's rows first;
   `create_entry` and `add_skill` take an owner, and Add's duplicate check
   scopes to it; `load_holdings` reads the column.
3. **Routes**: upload, Import Updated Resume and Import Again (replace);
   the bank's create routes take the pick (an upload owns, a built resume
   gets a shown choice row); Tailor's `upload_source` reads owned entries.
4. **Tests** against real Postgres: an upload owns what it read; a second
   upload of the same job makes a second entry; a replace drops and
   rewrites only that upload's rows; deleting an upload deletes its rows;
   Add under an upload owns the entry, under a built resume shows it
   there; the skill index allows one name per upload; a Tailor run on an
   upload leaves its entries as they were.
5. **Frontend**: drop All Experiences from `holdings.ts` and
   `resume-picker.tsx` (Not From an Upload was dropped too, then brought
   back on 2026-10-24); Add sends the pick; "Also used
   in" from built resumes; the Scout switch; the import summary.
6. **Migration 2**, after the deploy: drop the link tables.
7. **Docs**: `backend/CLAUDE.md` and `frontend/CLAUDE.md` lose the merge
   and link-table rules; `GLOSSARY.md`'s **Import** loses "merging"; ADR
   0005's status and this file's become built.
