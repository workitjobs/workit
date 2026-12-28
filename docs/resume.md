# Resume — Schema Design

Defines the `resumes` table and where a resume's facts live. KAN-50
explicitly deferred resume work (line 257: "Leave resume storage and parsing
to Brian's separate work"), so this doc owns the full resume domain.

## The experience bank replaces the content tables (KAN-206)

The `resume_*` content tables first designed here were never built; an upload's reading
goes into the experience bank (ADR 0003). Resume facts now live in
the **experience bank** (terms: `GLOSSARY.md`), stored once per student and
not per resume, so a built resume is a live view of it (ADR 0001):

```
applicant_profiles
  ├── experience_banks   one row per student: the bank embedding and when it was made, and the skills the student removed
  ├── bank_entries       one per job, degree, project, club role, award or certification
  │     └── bank_bullets the entry's lines, in order, in their original wording
  └── bank_skills        a plain list, each with an optional group, in the student's order (KAN-816)
```

- **Six fixed entry sections, and `custom`.** Skills is the seventh
  section, but a skill is its own row (`bank_skills`), so the `bank_section`
  enum has the six fixed entry sections and `custom`, a section the student
  names (KAN-498, `custom_sections.md`): seven values.
- **One entry shape for every section.** Title (required), organization,
  the organization's description (what the resume writes in brackets after
  its name, kept apart so a form gets the name alone, KAN-893), location,
  start month, and an end that is a month, Present or expected.
  The few fields one section needs are columns on the same row and stay null
  elsewhere: Education's degree, field of study (the major alone), minors,
  concentration (KAN-891), GPA and scale, coursework and honors; Projects'
  link, whether the link goes on the title (`link_on_title`, KAN-892), and
  tools (the project's stack, KAN-738);
  Certifications' issuer; Awards' one date.
  `backend/app/schemas/bank.py` decides which section owns which field.
- **Months are dates on the first of the month**, sent as `YYYY-MM`: a
  resume shows a month, never a day.
- **The embedding moves to the bank row.** A null embedding means "remake it
  on the next recommendations request", so every change to an entry, bullet
  or skill sets it back to null. The recommender and Scout read the bank
  (KAN-212); `resumes.embedding` is no longer mapped and is dropped once that
  code is deployed (expand, then contract).
- **The duplicate check matches section, title and organization, ignoring
  case.** It warns and never blocks: two real roles may share a title.
- **A skill is one list per student, never tied to an entry.** KAN-216
  linked a skill to the entries that showed it, as proof for Tailor; that
  use was never built, no upload wrote a link, and only the bank screen
  read them, so the links were removed (`9e4b2d7a5c18`).
- **A bullet variant is another wording kept beside the original**
  (`bank_bullet_variants`, KAN-217), never in its place. It belongs to a
  job posting (made by Tailor) or to one built resume (typed on it, the
  editor), never both. The same wording for the same bullet is stored
  once and reused. Variants never reach the embedding. The rules live in
  `backend/app/services/bank.py` and `tailor.py`.
- **Typing on a bullet in the editor makes a local variant** (KAN-218):
  at most one per bullet and built resume, updated in place as the student
  types, and deleted when they type the original back. The bank's bullet
  never changes there; an entry's title, organization, location, GPA,
  coursework, honors and a project's tools typed in the editor do change
  the bank, so those
  facts match on every resume. The header's name, phone and links typed
  there change the profile, for the same reason.
  Rules: `backend/app/services/built_resumes.py`'s `update_choices`.
- **The bank page shows the original wording only** (settled in KAN-218,
  the spec's open question for slice 7). Local wording stays on its
  resume: the bank lists what the student did, once, and a resume's
  wording is a choice of that resume. Making a local wording the original
  is still edited by hand in the bank's own bullet field.

### An upload fills the bank (KAN-240, ADR 0003)

Every upload is **imported** at once: the heuristic parser reads its text
and the API writes the entries and skills into the bank, in the same
transaction as the `resumes` row. Nothing waits for review; the student
fixes an entry in the bank, where every fact is edited. The parser reads all
seven sections, Leadership & Activities and Awards included.

**Each upload owns what it imported** (ADR 0005, `bank_by_resume.md`):
`bank_entries.resume_id` and `bank_skills.resume_id`. An import never
looks at another resume's entries, so the same job on two uploads is two
rows. **Import Again** (intake's Use One I Uploaded, the Jobs page's
empty-bank card) reads a stored upload again and **replaces** what it owns,
so a parser fix reaches old uploads. **Import Updated Resume** (`PUT`, now only the resume picker's replace at
the 5-upload limit; on each upload's row on the Resumes view until
KAN-362) takes a newer version of that file: it replaces the file on the
same row and the upload's entries with the new reading. On the Resumes
view a newer version is a delete and an upload, which leaves the bank the
same. Deleting an upload deletes its entries and skills. Until 2026-10-23
an import merged into the entry the bank already had (ADR 0003).

**Each import records what it found** (KAN-343, ADR 0005,
`bank_by_resume.md`): each entry and skill it writes carries its upload's
`resume_id`. The first design's source tables were dropped. Built resumes
need none; their choice rows say what they show.

KAN-211 had import return drafts the student saved one by one, and wrote
nothing itself. Students uploaded, saw nothing happen and never found the
review, so the bank stayed empty. The parser's own copy,
`resumes.parsed_json`, was dropped with it: two stores of the same facts
drift apart.

**Model parsing** (KAN-222, KAN-732, ADR 0007): every reading of an
upload asks the model first and keeps the parser's reading when the model
cannot give one: upload, the parse preview, Import Updated Resume and
Import Again. The model gets the text from the first section heading on,
with identity data removed; each entry it returns is checked against the
entry schema, and each field against the resume's words. It costs one AI
reading a day (the parsing cap), counted only when the model's reading is
saved; past it, the parser reads. "Read It With AI" asked for it by hand
until KAN-353 took the button off; KAN-732 made it the default.

## Built resumes (KAN-207)

A built resume is a choice over the bank, never a copy of it (ADR 0001):

```
applicant_profiles
  └── built_resumes            name, template id, optional job posting
        ├── built_resume_entries   entry: shown, position in its section, GPA and coursework toggles
        ├── built_resume_bullets   bullet: shown, position in its entry, variant (null: the original)
        └── built_resume_skills    skill: shown, position, its group on this resume (null: the bank's)
```

- **No text on a built resume.** The view (`backend/app/services/resume_view.py`)
  joins the choices to the bank's current text, so a fix in the bank shows
  everywhere. A bullet choice may name a variant (`variant_id`), whose
  text then shows in place of the original; deleting the variant brings
  the original back (`ON DELETE SET NULL`).
- **No choice row, not on the resume.** Generate writes a row for everything
  in the bank at that moment; what is added later stays off in the editor's Experiences picker
  instead of appearing on old resumes. Bullets and skills follow the same
  rule as entries, so a bullet added to an entry already on a resume waits
  too. A copy of an entry (same section, title, organization and months)
  gets a row with `shown` false; the picker shows the two as one row.
- **Base or tailored by `job_posting_id`.** Null is a base resume. A posting
  has at most one tailored resume per student (a unique key; NULLs distinct).
  Deleting the posting deletes its tailored resume; sent resumes keep their
  own file.
- **Tailor makes the tailored resume** (KAN-217). One click rewrites and
  saves the posting's one tailored resume; `tailor_resume.md` has the
  design.
- **The limit is 5 uploaded resumes.** Built resumes (base and tailored)
  and sent resumes do not count (KAN-268; base resumes counted before).
  The API checks before writing, on upload.
- **A name, and when it last changed** (KAN-258). A resume made with no
  name is "Resume #N", one past the highest number the student's resumes
  carry; every one was "Base Resume" before, so a list of them read as one
  name repeated. The student renames it on the Resumes page, and a sent
  resume keeps the name it went out under. `updated_at` is the resume's
  last edit (its choices or its name), which the list shows as "Last
  edited". It needs no new column, since every table has `updated_at`, but
  a write to a choice row leaves the resume's own row as it was, so the
  service marks the resume itself (`touch`). A fix in the bank changes
  every resume and does not count as an edit to one.
- **The default resume is one of two pointers.** It was
  `applicant_profiles.default_resume_id`, a foreign key to `resumes`, and it
  can now be a base resume too. A single id column could not keep a foreign
  key to two tables, and a type column with no foreign key would leave a
  dangling id when a resume is deleted. So a second nullable column,
  `default_built_resume_id` → `built_resumes.id`, sits beside it, both
  `ON DELETE SET NULL`, with a check that at most one is set. Setting one
  clears the other. Deleting the default leaves no default, as before.
- **Page settings are stored, not a template copy** (KAN-435):
  `built_resumes.page_settings` holds the type, spacing, margins and style
  (`resume_render.PageSettings`), each from a fixed list, and `{}` is Jake's
  own page. A tailored
  resume takes its source's. The Word file ignores them.
- **The template id is stored, not the template.** `jakes` is the only one;
  a second template is its own slice. The Word file is one plain layout with
  no id.

## Sent resumes (KAN-208)

A sent resume is what a student applied with, kept unchanged: from Apply
Now on a job posting (KAN-220) or auto apply. Built resumes are live
views, so without it there would be no record of what an employer
actually received. **`sent_resume.md` is the design** (KAN-267): a built
resume's send is a gzipped JSON snapshot rendered again on open, not a
stored PDF; an uploaded resume's points at the upload's file until that
upload is replaced or deleted, then becomes a parsed snapshot; a download
keeps nothing.

- **The sources are a record, not an owner.** Deleting the built or uploaded
  resume nulls the link and keeps the sent resume, with the name it had.
  At most one source is set (`sent_resumes_one_source`).
- **Repeats merge by a hash taken before rendering**: the view, the template
  id, the page settings when they differ from Jake's page (so an older hash
  still matches) and the header's identity text (sha256), within one job
  posting. The name is not in the hash: it is not printed on the page.
- **Sent resumes kept before KAN-267** keep their PDF (or Word file) in
  Storage, some with no job posting (downloads), and open as before.

## Re-upload behavior

Each upload creates a **new `resumes` row**. Old resumes are kept.
The applicant's active ("primary") resume is
`applicant_profiles.default_resume_id`, a nullable FK with `ON DELETE SET
NULL` — one per applicant by construction, cleared when that resume is
deleted. A `resumes.is_default` column was designed and never built; the
pointer replaced it. The applicant can switch
their default (`PUT /applicants/{id}/resumes/{resume_id}/default`) or delete
old versions.

## Authorization

SQLAlchemy connects as a privileged role, so Postgres RLS policies do not
fire. Authorization lives in FastAPI — endpoints verify that the authenticated
user owns the `applicant_profiles` row before allowing resume operations.
No RLS policies are defined for these tables.
