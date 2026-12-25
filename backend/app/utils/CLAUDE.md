# CLAUDE.md -- utils

Utility modules that are not models, routers, or config. Imported by routers
and services, never by models.

## resume_parser.py -- heuristic resume parser

Pure-function pipeline that turns extracted resume text into a `ParsedResume`
Pydantic object (defined in `app/models/dto.py`). No I/O, no LLM -- regex and
string splitting only. Single external dependency: `ftfy` for mojibake repair.

### Pipeline

```
raw_text -> _clean_text -> _split_sections -> per-section parser -> ParsedResume
```

1. **`_clean_text`** -- `ftfy.fix_text`, normalize bullet chars to `*`, collapse
   blank lines.
2. **`_split_sections`** -- `section_of` reads each line; a header line
   starts a section and the lines up to the next header are its text.
   Returns `{}` when no headers are found, which makes `parse_resume`
   return `None`. Two headers that name one section (Experience, then
   Research Experience) are joined in resume order; before, the second
   replaced the first.
3. **Per-section parsers** -- each returns a list of the matching Pydantic model
   or `[]` on empty input.

### Section headers (`section_of`, KAN-348)

**An unknown header is not a section**: its text joins the section above
it. "Research Experience" and "Publications" were unknown until KAN-348, so
a lab and a paper below Education read as schools. The header words come
from career-center guides (Cornell, Purdue, Windsor, Resume Worded) and
cover the other names for each bank section: Employment History and
Internships are Experience; Volunteer Experience, Community Service,
Affiliations and Athletics are Leadership (the model's reading files
volunteering there too); Educational Background and Relevant Coursework are
Education; Core Competencies, Programming Languages and Tools are Skills;
Papers, Presentations and Patents are publications.

- **A header is a whole line** that `SECTION_RE` matches in full: terms
  joined by "&" or "and", maybe ending in any one word ("Skills &
  Abilities"). A bullet line is never a header.
- **Two words side by side, with no "&", are one term only when `_TERM`
  lists them** (KAN-263): "Leadership Activities", "Leadership Roles" and
  "Campus Leadership" are. "Leadership Activities" was not, so the resume
  KAN-263 names put its Resident Assistant role inside its last project.
  A new heading of that shape goes into `_TERM` with a line in `HEADINGS`;
  `SECTION_RE` does not accept any two terms in a row, which would let
  ordinary body lines ("Research Tools") read as headings.
- **Formats come off first**: a colon ("Education:"), a rule or dash
  ("EXPERIENCE ____", "— Experience —"), a symbol or number in front ("■
  Experience", "01 Experience"), spaced letters ("E X P E R I E N C E") and
  a slash for "&" ("Honors / Awards"). Before KAN-348 a colon alone made
  every header unknown.
- **The first term decides** (`_section_name`, `_SECTION_WORDS`): "Experience
  & Leadership" is Experience, "Activities and Honors" Leadership. Within a
  term the words are checked in `_SECTION_WORDS` order: publications, then
  projects ("Research Projects"), leadership ("Leadership Experience",
  "Volunteer Work"), awards, certifications, education ("Coursework" holds
  "work"), experience, skills.
- **A heading the bank has no section for is kept** (KAN-498): Summary,
  Qualifications, Interests, Hobbies, Additional Information, Other and the
  learned "other" labels are headers, each under its own name, and
  `parse_resume` returns their text as `ParsedResume.others` (the heading as
  the resume first wrote it, in title case when it was all upper or all
  lower case: `display_heading`), which import saves as a Lines section of
  that name (`../../../docs/custom_sections.md`). **References** is the one it
  drops. The lines (`_plain_lines`): with bullet markers, as `_bullets`
  reads them; without, a line continues the one above when it starts in
  lower case, or the line above ends in a comma or filled the column (70
  characters or more, not ending a sentence), so a wrapped summary is one
  line and a list of interests stays several.
- **A coursework header keeps its label** in Education's text, and the line
  after a label ending in ":" continues it, so the school's parser still
  finds "Relevant Coursework: ...".
- **A new header word goes into `_TERM` and `_SECTION_WORDS` together**,
  with a line in `HEADINGS` in `tests/test_resume_parser.py`, or into the
  learned labels below. Common words ("Research", "Tools", "Languages",
  "Other") are headers only alone on a line. `count_sections` uses
  `section_of` too, so a header word also changes which PDF extraction mode
  wins: run the fixtures.

### The header (`read_header`, KAN-436)

`_split_sections` drops every line above the first heading. `read_header`
reads those lines, by these rules alone and never by a model (ADR 0007,
"The contact block stays home"), so upload can fill the profile's empty
fields (`services/header_fill.py`, below).

- **Only a header near the top**: the lines above the first heading when
  that heading is in the first `HEADER_LINES` (12) lines; none otherwise,
  since a resume that opens with paragraphs has no contact block to read.
- **A line splits into pieces** at "|", "•", "·", a tab, a PDF gap (two
  spaces or more) and a spaced dash; a label ("Email:", "LinkedIn:") comes
  off. In each piece the email, links and phone are taken out by pattern,
  and what is left is a "City, ST" place (a US code; a street before it is
  dropped, never kept) or free text.
- **The first line is the name** and is skipped, unless it holds a contact
  detail ("Jane Doe | jane@x.com": then only the name piece is skipped).
- **Links**: linkedin.com is LinkedIn, github.com is GitHub (github.io is a
  site), any other is `links`, in order. A bare host counts with a path or
  on a usual site ending (.com, .dev, .io and the like).
- **Free text is a short phrase, never a sentence**: 8 words and 60
  characters at most, and not ending in a full stop (an abbreviation such
  as "U.S." is no sentence end). An objective written above the first
  heading is a sentence, so it is never taken. "U.S. Citizen" is never
  taken either: Application Questions owns it and the header prints it.
- **Links behind its words** (KAN-896): a link the file holds on a header
  line counts after the text's own links, by the same LinkedIn and GitHub
  rule (`header_links`: the link's words are on that line, and its own line
  shares three in four of the shorter one's words, since plain mode can
  split one line of the page in two; a project's "GitHub" on its own line
  is no header link). An address the text already shows is read once
  (`url_key`). The words a link covers are no free text: "LinkedIn |
  GitHub" went to the Additional line before. A "mailto:" link gives the
  email when the text shows none. An icon link with no words counts by its
  line alone.
- **Known ceilings**: US places only, as `_extract_location`; a headline
  under the name ("Computer Science Student") reads as free text.

### Upload fills the profile (`services/header_fill.py`, KAN-436)

Every upload (POST and PUT `/resumes`, onboarding's Save Resume included)
and Import Again plans from `read_header` and writes in the same commit:

- **Only an empty field is filled. A value is never overwritten.** One that
  differs (a phone compared by its last ten digits, a link without its
  scheme, "www." or trailing slash, the rest in any case) is an offer, which
  the upload's note shows with Use This.
- **The email fills `contact_email`**, unless it is the sign-in email,
  which an empty contact email already means.
- **A link that is neither LinkedIn nor GitHub** takes Portfolio, then
  Other Link; one with no free field joins the Additional line.
- **Free text goes to the Additional line** (`resume_header_extra`), its
  phrases joined with " | ", only when the line is empty and the text fits
  (100 characters); text over that sets `overflow`, and the note says to
  add it in the Header panel.
- Every value passes My Profile's own check (`ApplicantProfileUpdate`)
  first, so a link that is no web address is left out.
- The answer is `ImportResult.header` (`HeaderFill`: `added`, `offers`,
  `overflow`). Tests: `tests/test_resume_header.py` (pure), and the upload
  and Import Again tests in `tests/test_bank_import.py`.

### Learned headings (KAN-348)

A heading the rules miss is looked up in `learned_headings.json`: labels a
model gave once, the scraper's learned headings (`../../scraper/docs/sections.md`)
for resumes. The rules always win; "none" keeps a line as body text, and
"other" makes it a section import does not save, under its own name. The
lookup is the heading's form (`heading_form`: formats off), case and spacing
ignored.

- **`app/scripts/label_resume_headings.py`** asks Groq (`openai/gpt-oss-20b`,
  `GROQ_API_KEY`, the scraper's key, so Scout's quota is untouched) for a
  label for each line of `../../data/resume_heading_candidates.txt` that no
  rule or label names yet, 50 a request.
- **The candidates are a word list, never a resume.** The scraper's labeler
  reads public postings; a heading-shaped line on a resume can be the
  student's name, school or employer, and ADR 0003 keeps the model off a
  resume the student has not asked it to read. A heading found in a resume
  someone shared (the dry run) is retyped into the list by hand.
- **Never at upload**: a committed file, so an upload calls no model, costs
  no quota and reads the same every time.
- **Review every label before committing**: a wrong label files a whole
  section's text in the wrong place. The model's first run (2026-11-03)
  put a capstone, a thesis, conferences and workshops in Education, where
  each would read as a school; 13 of 105 were changed by hand (capstones and
  theses to Projects, online courses and professional development to
  Certifications, conferences, workshops and highlights to "other").
  `test_every_learned_label_is_known_and_no_rule_names_its_heading` fails
  on an unknown label or a heading the rules have since learned.

### Entry splitting (`_split_entries`)

Shared by education, experience, and projects. A date-bearing non-bullet line
is an **anchor**; non-date lines immediately above it are that entry's header
(company name, institution). The anchor rules:

- Full date ranges (`DATE_RANGE_RE`) and `Expected` dates are always anchors.
- Bare dates (`BARE_DATE_RE`, e.g. "May 2025" at end-of-line) are anchors
  **only if** `_is_header_line` returns True (starts uppercase). This prevents
  PDF continuation lines like "completing the rollout by May 2025" from
  splitting an entry in two.

### Experience layout detection

Resumes put company, title, dates, and location in different orders.
`_parse_experience` detects layout per-entry using these signals:

| Signal | Layout |
|--------|--------|
| Date line is bare (only dates + location) | Title / Company / Dates above |
| Pipe in the header line | `Title \| Company` or `Company \| Title` (ROLE_KEYWORDS decides) |
| ROLE_KEYWORDS on the line after the date | Company+Date / Title+Location / bullets |
| The entry's first line is `Company - Title - Dates` (` - `, ` – ` or ` — `), the role keyword on one side only | Company, Title, Dates on one line / bullets |
| None of the above | Company / Title+Date / bullets (default) |

The one-line dash layout (`_split_dash_title_company`) needs the role keyword
on exactly one side, so "Software Engineer - Backend Lead" stays one title.
Before it, the title held the company too, and a second such entry took the
first one's company as "a second role at the previous company"
(`dash_separated_one_line.txt`, Apply's sample resume, 2026-11-08).

`ROLE_KEYWORDS` is the set of common job title words (Engineer, Manager, Intern,
etc.) used to tell title from company when both are plain text. A club's
roles are in it too (Treasurer, Captain, Founder, Volunteer and the like,
2026-11-12), so "Chess Club – Treasurer" splits as the dash layout does; it
stayed one title, with no organization.

### Location detection (`_extract_location`)

Matches `City, ST` at the end of a line, where ST is a US state/territory code
from `US_STATES`. Two passes: first looks for a multi-space gap (PDF extraction
preserves these), then falls back to a 1-2 word city regex. "Remote" or "Hybrid" after a multi-space gap
is the location too ("Engineer| Ruby, Rails  Remote").

**After a gap, a place may be written out** (2026-11-12): a full state name
("Stony Brook, New York"), a Canadian province code ("Toronto, ON") or a
country from `COUNTRIES` ("Incheon, South Korea"). Before, those stayed in
the organization ("Signal Lab Stony Brook, New York"). Only after the gap,
where a right-aligned place sits; without one these words could be part of
a name.

Known ceilings:
- Without a gap, US state codes only
- Countries not in `COUNTRIES` (a short list) stay in the name
- Max 2-word city names without a gap -- misses "New York City, NY"
- No apostrophes in city names without a gap -- misses "O'Fallon"

### Bullet joining (`_bullets`)

Handles two cases:
- **Marked bullets** (`•`, `-`, etc.) -- strips the marker, joins PDF
  continuation lines (no marker) back onto the previous bullet. A line before
  the first marker becomes its own item rather than being dropped.
  A project's line that is only its link is left out first: it is the
  project's `url`, and once such lines were kept it became a bullet too.
- **No markers** (PDF drew bullets as shapes) -- a line that does not start
  lowercase, after a line ending in a period, starts a new item.

A hyphen before a digit is a minus sign, not a marker. "-20% churn" read as a
marker made the section look marked, and every unmarked line above it was
dropped (KAN-224). A hyphen glued to a word ("-Built X") is still a marker.

### Leadership & Activities and Awards (KAN-211)

Leadership & Activities reuses `_parse_experience`: a club role has the same
organization, role, dates and bullets as a job, so `ParsedResume.leadership`
holds `Experience` objects. Awards are one per line (`_parse_awards`):
"Award – Issuer  Date" or "Award | Issuer | Date", issuer and date optional. A
year alone at the end of the line ("Merit Scholarship  2024") becomes January
of that year.

### Research and Publications (KAN-348)

"Research Experience" and a lone "Research" header are Experience: a lab
role has an organization, a role, dates and bullets, so it is a job in the
bank. "Publications" (and "Research Publications", checked before
"research") are Projects, since the bank has no Publications section
(`_parse_publications`): one project per citation, named by the whole
citation, because no rule tells a paper's title from its authors. `_bullets`
joins a citation's wrapped lines; its link becomes the project's `url` and
its month and year the end ("May 2025", taken out of the name), else its
year alone (January). Known ceilings: a citation over 200
characters is clipped by import, and unmarked citations that do not end in
a full stop merge into one.

### Date parsing

Four patterns, checked in priority order:
1. `Expected Month Year` -- education graduation dates, also "Expected
   Graduation: May 2027" and "Anticipated Grad Date May 2027". Without the
   longer forms, "Expected Graduation:" stayed in the school's name.
2. `Month Year - Month Year` (or Present/Current/Now) -- date ranges
3. `Month Year` alone at end of line -- bare date, treated as end date
4. In Projects only, a year alone after a PDF gap at the end of the
   project's line ("Signal Lab Website | Research Group Site  2024") --
   the end date too, marked year only (KAN-890). It stayed in the name.
   Without a gap the year may be the name's own ("Hackathon Entry 2024").

Day is always 1 (resumes don't specify days). "Present", "Current", "Now" store
as `None` (null end date).

Forms read since the 2026-11-12 audit, each found on a real upload:
- **A month may end in a period** ("Aug. 2024", `MONTH`): Jake's template,
  and so WorkIt's own PDFs, write months so, and a re-uploaded WorkIt resume
  read "Acme Corp Aug." as the company and January as the month.
- **"to" joins a range** ("May 2024 to Aug 2024").
- **A month in numbers** ("06/2024") becomes its name in `_clean_text`.
- **A season becomes a month, only where a date goes** (`_SEASON_START_RE`,
  `_SEASON_END_RE`): in a range, after "Expected", or alone after a PDF gap
  at a line's end. As a start it is the season's first month (Spring
  January, Summer June, Fall September, Winter December), as an end its last
  (May, August, December, February), so a spring graduation is May. Never
  inside a sentence: "in Fall 2026, picked 13 of 101" stays. Before, the
  season stayed in the title ("Team Captain Spring") and the date read
  January. The bank keeps months, so the season's word goes.

A range in one year names it once: "Jun-Aug 2026" becomes "Jun 2026 - Aug
2026" in `_clean_text`, before any pattern runs. Before, only "Aug 2026" was
read, as the end. Only whole month names count (`_MONTH_NAME`), since `MONTH`
would read "Marketing - May 2026" as a range.

### Education fields

- **A degree said only by its level is no degree name** (`is_degree_level`:
  "Bachelor's", "a master's degree", "Doctorate"). It names no subject, so
  the Apply import leaves such a degree empty and intake asks once which
  one it is: "Bachelor's" alone printed as the degree on generated
  resumes (KAN-812).
- The degree keeps its full name ("Bachelor of Science", not "Bachelor"),
  up to three capitalized words after "of" ("Bachelor of Computer Science",
  "Associate of Arts"), and an abbreviation keeps its last period ("B.S.").
  **`DEGREE_RE` ends in `(?!\w)`, never `\b`**: no word boundary falls
  between "." and the space after it, so the match backed up to "B.S", and
  every abbreviated degree printed without its period (13 of 15 resumes in
  the 2026-11-12 audit). B.Sc., M.Eng., MBA and the like are degrees too.
- **The degree is read with each "City, ST" out of the way**: "Northeast
  Tech University  Boston, MA" gave the degree "MA".
- **The field after the degree, in every common form** (`DEGREE_FIELD_RE`):
  "B.S. in X", "B.S., X", "Bachelor's in X", "Bachelor's degree in X", "Bachelor
  of Business Administration in X", and after an abbreviation the field with
  nothing between ("B.S. Computer Science", the conditional `(?(abbr)...)`).
  A date after the degree is no field ("B.S. Expected May 2027"). Before,
  the field was empty for "B.S. Computer Science" and "Bachelor's in X".
- **The minors and the concentration have fields of their own** (KAN-891,
  `split_study`, `Education.minors` and `.concentration`), so the field of
  study holds the major alone, which a form's Discipline asks for. A part
  starts at its word (Minor, Minors, Double Minor, Concentration,
  Specialization, Emphasis, Track) with "in" or ":", with what joins it to
  the text before (", ", "|", "(", "with a", "and a"); the text before the
  first part is the major. Each is read from the major's own text ("B.S. in
  Biology with a Minor in Chemistry") and from every field of the entry's
  lines (`_STUDY_FIELDS_RE`: PDF gaps, "|", ";", spaced dashes, line ends,
  "GPA"), a bullet's too; a bullet that only states one ("• Minor in
  Chemistry") is no bullet, since the degree line prints it. A minor list
  splits at commas, and a plural or double one ("Minors in Art and Music")
  at "and" too; a singular one keeps "and" ("Minor in Science and
  Society"). The concentration keeps the resume's word, capitalized, as
  "<Word> in <subject>" ("Specialization in AI/ML", "Track in Systems").
  Honors written after a part stay with the major (KAN-813). **A second
  major stays in the field of study** ("Computer Science and Economics"):
  the team chose separate fields for the minors and the concentration over
  one line (2026-11-16), and Majors as a list is out of scope. Until KAN-891
  the minor and a specialization were joined into the field of study
  ("Computer Science, minor in Writing & Rhetoric"), and a form got the
  whole line; migration `d0f6c68dae1d` moved the bank's old rows out by the
  same rule, in Postgres's regex syntax (`_PART` there): change the two
  together.
- **Honors written after the major stay in it** (`DEGREE_HONOR_RE`):
  "Computer Science, Honors", "Biology, magna cum laude". The comma ended
  the field, and they were dropped (KAN-813). "Honors:" starts a label
  line instead, never part of the major.
- **The GPA is the cumulative one** (`gpa_matches`): a major's GPA ("Major
  GPA: 3.95/4.00", "GPA: 3.95/4.00 (Major)") stays a line of its own, as
  written, and never fills the GPA, which a form's "GPA" asks for. The
  first GPA found filled it until KAN-813, so "Major GPA: 3.95 | Cumulative
  GPA: 3.72" saved 3.95. The import drops a line of GPAs from the bullets,
  since the GPA prints from its field, but keeps any major GPA on it
  (`bank_import._gpa_kept`).
- **The school's place comes off its name** (`Education.location`, saved as
  the entry's `location`): after a gap, or as its own "|" field. It stayed
  in the name ("Stony Brook University Stony Brook, NY") or was lost.
- **A second degree at the school above is that school**: a dated degree
  line with no school name of its own, under a school's entry ("M.S. ...
  Expected May 2028" then "B.S. ... Expected May 2027"), takes that school's
  name and place. Before, the degree line became a school.
- **A school named on its own date line keeps its name**
  (`_school_on_date_line`): when the date line holds the school ("Lakeside
  Global Campus  February 2026 – June 2026") and the lines above it hold
  no school or degree, those lines go back to the school before. Before,
  they became this school's name and its own name was lost.
- **A school keeps its start date** ("Aug 2023 – May 2027" printed "May
  2027" alone): only the end was kept.
- **A long course list wraps mid-name**: a line after a course line of 60
  characters or more that does not end in a full stop continues it
  ("…, Artificial" / "Intelligence"), and a label wrapped onto it
  ("Honors:", "Awards:") starts a line of its own (`_EDUCATION_LABEL_RE`).
- The field of study ends at a PDF gap or "GPA": "Bachelor of Science,
  Computer Science  GPA: 3.81/4.00" gives "Computer Science".
- `GPA_RE` reads the scale too: "3.81/4.00" fills `Education.gpa_scale`.
- A plain line after a coursework or bullet line that ends in a comma, or that
  starts lowercase, is that line wrapped by the PDF and joins it. Before
  this, the second line of a two-line coursework list was dropped.
- **A school's line in dash fields** ("School - B.S. Computer Science - May
  2028 - GPA 3.7", three fields or more, no "|"): the school is every field
  before the first one holding a degree, date or GPA, so "University of
  Wisconsin - Madison" keeps "Madison"; the date is read from its own field,
  since `BARE_DATE_RE` wants it at a line's end. Before, the whole line was
  the school and it had no date.

### Projects and skills

- **A project takes the file's link on its line** (KAN-896,
  `bank_import.with_page_links`, on both readings): only when it has no
  link, a link whose line holds every word of its title (common words
  aside), never a header link or an address another entry already holds.
  Where several do, a line that starts with the title wins, then a link on
  the title's own words, then the first. So "Gitlytics" shown as a linked
  name with no address printed keeps its link, which neither reader saw:
  the model sees `[link]`, and `with_links` gives only the parser's link.
  **A link's words at the title's end are its label** (`_without_label`):
  after a "|", a spaced dash or in brackets ("Gitlytics | GitHub", "Budget
  Buddy | TypeScript, Firebase | Demo") they come off, and the tools they
  hid split out as a title's do (`title_and_tools`) and reach the skills.
  The rule-based parser's reading is split before the links come
  (`tidy_drafts`), so its "Budget Buddy | Demo" is already "Budget Buddy"
  with the Context "Demo": a Context that is only the label goes too.
  WorkIt's own PDFs print a project's address after "|" and link it, so the
  parser's "Gitlytics | github.com/..." reads "Gitlytics", with links or
  without, as the model reads it: the address is its own link's words,
  never a Context (the split, below).
- **Undated projects** give `_split_entries` no date to split on, so
  `_split_undated_projects` splits them: where bullets carry markers, a plain
  line is a new project when it holds a "|" or opens a new sentence after a
  finished bullet. Jake's Resume from LaTeX lists projects this way; before
  this, three projects merged into one.
- **A project's tools** follow the last "|" as a comma list ("Robot | C++,
  Python") or sit in parentheses with a comma; they go to
  `Project.technologies`, which import saves as the project's own `tools`
  (KAN-738, below) and also adds, where the skills section left them out,
  as ungrouped skills. One phrase after the bar is a subtitle, which
  the parser keeps in the name and `tidy_drafts` then makes the project's
  Context ("WorkIt | Full Stack Recruiting Platform", below); with a
  subtitle and a list ("Robot | Club| C++, Go") the name keeps both phrases
  and only the list is tools (`split_tools`). Before, the first bar split,
  and "Club| C++" became a skill. **Tools on their own line** under the name,
  before the first bullet ("Next.js, TypeScript, Supabase (PostgreSQL)", or
  after a "Tech Stack:" label), are the project's tools the same way
  (`is_tools_line`: three short comma items or more, no full stop; commas in
  parentheses do not split). Before (a real resume, 2026-11-09), that line
  was saved as the project's first bullet, and tools named only there never
  reached the skills.
- **A project keeps its tools** (KAN-738, `bank_entries.tools`, migration
  `f4c7a2d9b318`): the stack in the resume's spelling and order, each
  clipped to 60 characters and kept once, at most 30
  (`bank_import._tools`). They are not checked against the skills catalog:
  the line prints what the student wrote, while the skills keep only
  catalog names as before. Only a project holds them
  (`schemas/bank.py`'s `SECTION_FIELDS`); a role's tools are skills only.
  A built resume prints them on a line of their own under the project's
  heading (`resume_render/CLAUDE.md`), so the heading's first line keeps
  its organization and link. **An upload read before these rules is
  fixed in place, not read again** (KAN-1131,
  `app/scripts/fix_project_tools.py`): readings before KAN-732
  (2026-11-09) saved the stack line as the project's first bullet,
  readings before KAN-738 left its tools empty, and readings before
  2026-12-01 kept "Name | phrase" whole in the title. Import Again would
  read them right but replaces every entry the upload owns, which deletes
  the student's edits and drops those entries from built resumes. The
  script moves a project's leading stack bullets into its empty tools,
  splits the title into the name and its Context (the name alone when the
  phrase is the project's own link, as the import does since KAN-896), adds
  the tools the upload's skills lack, and leaves a project the student
  typed as it is.
  It takes a bullet as a stack line only when at least half its items are
  catalog skills, since the tools-line shape alone takes "Mentored 3
  interns, ran standups, wrote docs", and a run that deletes saved
  bullets must not. A phrase before a stack line's semicolon
  ("Full-Stack Recruiting Platform; Next.js, Python") is the Context when
  the project has none, or the bullet stays: read whole, it made
  "Full-Stack Recruiting Platform; Next.js" a tool in the first dry run
  (2026-12-21). **The import still has that gap**: `with_tools_split`
  reads such a bullet whole. A person runs the script against the shared
  database, the dry run first (`backend/CLAUDE.md`, Commands).
- **A role's tools** work the same way: "Software Engineer Intern| C++, Go"
  keeps only the role as the title, and the list goes to
  `Experience.technologies` (jobs and leadership), then to ungrouped skills.
  Before, the whole tail stayed in the title.
- **Skills a reading keeps** (`bank_import.skill_pairs`, for the parser's and
  the model's readings alike) are only those the skills catalog knows
  (`services/skill_catalog.py`, `data/skills.txt`, KAN-369): tools,
  languages, frameworks and hard skills, each with its other spellings. A
  soft skill ("Teamwork"), a qualification ("Computer Science degree") or a
  vague phrase ("AI tools") is no catalog line, so it is left out; a name
  still holding a "|" is too (`not_a_skill`). The resume's spelling is kept,
  once per catalog skill ("ReactJS" then "React" keeps "ReactJS"). A real
  skill the catalog lacks is left out as well: add its line to
  `data/skills.txt`. The clean-up script checks only skills read from an
  upload; one the student typed is never removed. The entry editor's Tools
  field offers the catalog's names (`GET /skills/catalog`,
  `routers/skills.py`, KAN-894) and saves a tool the catalog lacks as typed:
  `bank_entries.tools` is never checked against it.
  upload; one the student typed is never removed.
- **Spoken languages are a Languages section, never skills** (2026-12-01,
  `bank_import.with_languages`, on both readings; the user's rule). The
  catalog keeps its "Spoken languages" lines, so a posting's "Spanish"
  still spells and matches as a keyword (`skill_catalog.is_spoken_language`
  reads that block), but a reading's skills lose them, and the resume's
  languages become one custom Lines section (`languages_entry`): the lines
  under a Languages heading (named as the resume names it, "Language
  Proficiencies"), a "Languages:" or "Languages-" line that names a spoken
  language, and, outside a role's, school's or award's section, a line with
  no label that starts with a fluency word or a language ("Bilingual in
  Spanish", "Fluent in Mandarin", "French: Advanced"). A list splits one
  language a line ("English (fluent), Bengali (fluent)"); a sentence stays
  whole ("Bilingual in Spanish, conversational in French and Italian",
  "Fluently speak, read, and write Tagalog"); a mixed list keeps its
  spoken items ("Python, Java, Spanish"); a wrapped line joins the one it
  continues. The same line read into another entry (an Additional
  Information line, or a job's bullet the heading was glued to) is taken
  out there. Before, they saved as skills and the section was lost on 24 of
  the 75 real resumes; the combined reading went from 79.6% to 81.1%, and
  extra skills from 55 to 22. Seventeen languages joined the catalog's
  block (Norwegian, Swedish, Danish, Ilocano and others the resumes name).
- **A skills line that ends in a comma** continues on the next line, which
  keeps its group. Before this, a wrapped "Concepts:" list lost its group.
- **A skills list splits at commas, semicolons, bars and bullets, never
  inside brackets** (`_skill_items`), and a name with a list in brackets is
  the name and each item ("React (Next.js, Redux)" is three). A short label
  before a spaced dash is the group ("Languages – Python, Java"). Split at
  commas alone, "Python | Java | C++" and "Python; Java" saved no skills.
- **A skills line that lists certifications is certifications, never
  skills** (KAN-890, `_CERT_LABEL_RE`): a label of "Certificates",
  "Certifications", "Certs", "Licenses" or two of them joined
  ("Licenses & Certifications"), with a colon or a spaced dash, and the
  lines it wraps onto. Each item is one certification entry, as written,
  with no issuer: the list splits as a skills list does (`_list_items`),
  but brackets stay in the name ("NSF I-Corps (Customer Discovery)").
  `parse_resume` adds them after the Certifications section's own. Read as
  a skill group, the catalog dropped every item, so a certificate the
  model missed (1 of 5 live readings) was saved nowhere. The merge adds
  them when the model's reading has none, and a twin keeps one copy when
  it has them. A one-word certificate ("CPR") has no twin by words
  (`_twin` needs two shared), but both copies are the same entry word for
  word, so `tidy_drafts` keeps one.

### An organization's description (KAN-893)

"Lakeside Labs (Series A Fintech Startup)" was saved whole as the company,
by the model (five live readings of five: its prompt copies names as
written) and by this parser, so every form got the description as part of
the company's name. `split_organization_note` splits it into the name and
`organization_note`, which the bank keeps beside the organization. Both
readings use it: this parser's roles and awards (`bank_import._role`,
`_organization`), and the model's every entry (`bank_import._with_note`).
A resume still prints the two together (`resume_render/CLAUDE.md`).

**The rule is conservative**, since a bracket can be part of a name. The
bracket is a description only when all of these hold; otherwise the text
stays the name, whole:

- it ends the text, with a name before it, and neither part holds another
  bracket ("Lakeside (Series A) Labs" and "Acme (LL) (Series A Startup)"
  stay);
- it holds no comma or semicolon: a list in brackets is tools ("(React,
  Firebase)", `split_tools`) or a place ("(Riverside, CA)");
- it holds two words or more: one word is an acronym, a parent company or
  an old name, so "brightwell (Lakeside)" and
  "Association for Computing Machinery (ACM)" stay;
- two plain capitalized words read as a name ("Signal Lab (Riverside State)"),
  unless one says what kind of organization it is (`_KIND_WORDS`: "(Series
  A)", "(Stealth Startup)"); three words or more, a word in lower case
  ("acquired by Initech") or one with a digit ("YC W24", "Fortune 500")
  describe it.

A wrong split costs little: the page prints the two together again, and
only a form gets the shorter name. A missed one is the old bug, for that
entry. Known ceilings: a three-word proper name in brackets ("(Lakeside
Labs Cloud)") is read as a description, and a description after a dash
("Lakeside Labs – Series A Fintech Startup") stays in the name. Tests:
`tests/test_organization_note.py`.

### Clean-up

- A run of spaces inside a bullet is a PDF gap (after a bold phrase), not
  wording, and becomes one space.
- **`fix_symbols`** runs on both readings' text (the model's in
  `bank_import.read_resume`): a ring after a number (◦, ∘, º) is a degree
  sign, since LaTeX's "$^\circ$" reads as "◦", which the bullet clean-up made
  "•" ("2.75 • to 1.01 •"); `∼` (U+223C, which resume fonts lack) becomes
  `~`, set apart from a word right before it ("to∼40 ms" is "to ~40 ms": math
  spacing put the gap there, and extraction drops it).
- More bullet glyphs are bullets (`_BULLET_GLYPHS_RE`: ➢ ► ▸ ➤ ✓ ✔ and Word's
  Symbol-font U+F0B7), and "* " opening a line. Not "■" or "❖", which also
  mark section headings.
- **A project titled by its own site takes it as its link** (KAN-892,
  `bank_import.with_title_link`, run in `tidy_drafts` on both readings):
  "budgetbuddy.app | Personal Finance Tracker" saves
  `https://budgetbuddy.app` as its link when it has none and turns on
  `link_on_title`; the split below then makes "Personal Finance Tracker"
  its Context, so the resume prints the line as the student wrote it, the
  address clickable, with no second address after the bar. It reads the
  title before the split, which leaves the address alone. Before, neither
  reader saved a link: this parser's `URL_RE` reads only a scheme or
  github.com, and the model sees a bare host as text (the seam makes only
  a scheme, "www." or a host with a path `[link]`). The address must start
  the title and end it or meet a separator or bracket ("|", ":", " - ",
  "(", `title_address` in this parser): a bare host only on a site's usual
  ending (`SITE_ENDINGS`, the header's list), so "main.py | Script" is no
  site, and a tool's name never is ("Socket.io | Chat", "ASP.NET", checked
  against the skills catalog in `bank_import`), nor "Socket.io Chat App",
  with no separator. A project whose link names the same site gets the
  choice on and keeps its link; one whose link is another site keeps it
  after the bar and the choice off. The confirm of a preview saves the
  reading as sent, so a student who turned it off there keeps it off.
- **Both readings end in `bank_import.tidy_drafts`**: a "|" in a title or
  organization spaced on both sides ("thinkwell (Pulp) |AI Platform"), each
  field's text where it belongs (`_split_fields`, below), and an entry the
  reading holds twice word for word kept once (a PDF editor left a resume's
  whole text in it twice).
- **A field another field's text was copied into gives it back**
  (`_split_fields`, 2026-12-01), found scoring the 75 real resumes: both
  readings copied a line whole where the resume put two fields on it.
  - A US place or a country at the end of a role's organization, or of a
    school's title (or a role's, with no organization), goes to the
    location: "Department of Psychology, College Park, MD", "Study Abroad,
    Valencia, Spain". "University of Maryland, College Park" has no state
    and stays, and a company's ending is no city ("Acme, Inc, CA").
  - A role and its group on one title split at the comma (with no
    organization, or one the group repeats: "Member, SIUE Accounting
    Club" at "SIUE"; a space the model copied before the comma, "Member ,",
    comes off first), the side whose last word is a role being the title: "Member,
    SIUE Accounting Club", "Beta Alpha Psi, Member", "Counselor
    (Pre-doctoral Practicum), Disability Support Services, Seton Hall
    University". The role's word must end its side (a note in brackets
    aside), or "SIUE Student Chapter" read as a role; the list is the
    parser's `ROLE_KEYWORDS` and the club roles it leaves out (Member,
    Participant, Leader and the like, `_ROLE_RE`). With an organization the group does not repeat it changes
    nothing: "Software Engineer, Backend" at Google must not become
    "Backend, Google".
  - **A project's subtitle is its Context**: "workitjobs.ai | AI Job Search
    Platform" with no organization is the name and the organization, which
    the Experiences form calls Context and the PDF prints after the name
    with a bar, as the resume had it. It stayed in the title before, where
    Tailor, the keyword match and the skills read it as the name. A phrase
    that is the project's own link's address ("Gitlytics |
    github.com/jd/gitlytics", as WorkIt's own PDFs print one) only comes
    off: as a Context the PDF printed the address twice.
  - A role's title or organization loses a sentence's full stop ("Local
    part-time youth pastor.").
  - A degree that repeats the major loses the repeat ("Bachelor of
    Science in Accountancy" with the major "Accountancy").
  On the real resumes the combined reading went from 78.8% to 79.5% (45
  fields fixed); the made-up set stayed at 96.5% and its rule-based reading
  rose from 71.8% to 73.1%. Left alone: a note in brackets that describes an
  employer ("Pulp Internet Corporation (Seed-Stage AI Startup)"), which the
  answer keys leave out of the organization; where it should go is open.

### Known ceilings

- Section headers must be standalone lines. Inline bold headers won't split.
- Entry boundaries depend on dates. A dateless entry merges into the previous,
  except in Projects (above).
- `_is_header_line` requires uppercase start -- lowercase company names (eBay,
  npm) are not recognized as headers when they're the 2nd+ entry.
- Single-column assumption. Multi-column PDFs may interleave columns.
- No OCR. Scanned-image PDFs produce no text, so nothing to parse.

### The model reads first (KAN-222, KAN-732)

Every upload is read by the model first, and this parser runs behind it on
every upload (ADR 0007; it reversed ADR 0003's "only when the student
asks"). `app/services/bank_import.py`'s `read_resume` sends the stored
`raw_text` and the `ModelReading` schema through `LLM.complete_json`, the
provider seam that removes identity data from every message first;
`services/resume_reading.py` decides whether a use is left and counts it.
Rules:

- **This parser always runs, and stays free.** Its reading is saved when the
  student has no AI reading left today (cap 1, 10% of the pool), the model
  fails, is slower than its wait (`MODEL_WAIT_SECONDS`, more when long),
  answers in the wrong shape, or keeps no entry the text backs. **Each model in the chain gets
  `MODEL_TRY_SECONDS` (10), the whole reading `MODEL_WAIT_SECONDS` (20)**
  (2026-11-19): a stalled Gemini gives way to gpt-oss-20b, not to the
  parser. KAN-900's scoring runs set the numbers: a reading took 3.9 s on
  Gemini (8.3 s at the slowest), 1.3 s on gpt-oss-20b (4.2 s), and Gemini's
  503 came back within 4 s; time grows with the reply, so a two-page resume
  on Gemini is near 10 s. The 45 s before it was set with no measurement,
  and covered the whole chain, so a stalled Gemini held the student for
  45 s and then gave them the parser's reading. **A long resume gets more
  time** (KAN-1014, 2026-12-01, `extra_seconds`): each model gets 3.5 s a
  thousand characters it is sent, at least 10 s and at most 30 s, and the
  whole reading the same time more (at most 40 s). Gemini writes about
  1.8 s a thousand tokens and at most 1.3 tokens a character, so 2.3 s a
  thousand characters at worst; 3.5 s is half again over it. On the real
  resumes a 9,000-character CV took it 13.0 s, so the flat 10 s cut it off
  every time and saved the parser's reading (9.6% of its fields right, 64%
  to 76% once Gemini finished). A resume under about 2,900 characters keeps
  10 s and 20 s. A resume that parses wrong still becomes a
  fixture here before the parser changes: the model is not a reason to stop
  fixing it, since the parser reads whenever the model does not.
- **The model reads at temperature 0** (KAN-889, `bank_import.READING_TEMPERATURE`,
  the one call that sends a temperature; `../scout/CLAUDE.md`, Structured
  output): a reading copies, so one resume should read the same each time.
  It helps only where the provider honours it. Five readings of one
  made-up resume each way (2026-11-16): Groq's `gpt-oss-120b` saved the
  same entries 5 times in 5 at 0, against 4 in 5 at its default; Gemini
  3.5 Flash-Lite (effort `minimal`) saved 3 different readings in 5 at 0
  and at its default alike, and missed the certificates once in 5 at both.
  So 0 narrows the spread and fixes no reading: the checks and the merge
  below still decide what is saved, and a field the model drops needs a
  rule here, not a lower temperature. Google advises 1.0 for Gemini 3
  models (a lower value can loop on hard reasoning); no reading at 0
  looped, ran past its length or came back in the wrong shape, and Gemini
  3.6 and later ignore the setting.
- **The model's reading is checked, never trusted.** `ModelReading` is loose so
  one odd field does not throw away the whole reply (a `null` list, which
  Groq's gpt-oss sends for a job's coursework, is an empty one); each entry then passes
  the entry schema on its own (`model_drafts`), which clips text, drops an
  entry with no title and drops dates that do not fit together. A reply that
  is not JSON or misses the shape raises `InvalidReply` and counts no use.
- **Every field must be on the resume** (`_backed`, KAN-732). A title,
  organization, location, degree, field, honor, bullet, course or skill the
  model wrote stays only when the resume's words back it: every number in
  it is on the resume, every word of a field of three words or fewer
  (common words aside), and three in four of a longer one, which lets a
  word the PDF broke in two through. A date whose year is not on the resume
  takes the entry's dates; a GPA not on it (3.8 may be "3.80") goes with its
  scale; an entry whose title goes is dropped. The prompt asks for names
  copied as written ("B.S." stays "B.S."): an expanded degree fails the
  check and is dropped, not saved wrong. **A degree must appear on the
  resume word for word** (case and spacing aside, `_degree_key`): the word
  check passed "Bachelor's" for "Bachelor of Science" ("bachelor" and "s"
  are on most resumes) and "BS" for "B.S."; dropped, the parser's reading
  fills it (2026-11-12 audit). **A minor or a concentration the model
  left in the major goes to its own field** (KAN-891, `split_study`, as
  this parser reads it), as written or joined ("with a Minor in", "|
  Minor in", "(Minor in", "Double Minor"). The prompt asks for `minors` (each
  name) and `concentration` (with its word); a minor item that holds its word
  ("Minor in Economics") is the name alone (`_minors`), and a concentration
  the model gives as its subject alone takes the word the resume writes
  before it (`_concentration`: "Genetics" from "Specialization in Genetics").
  Each minor and the concentration must be on the resume (`_backed`), and an
  entry that is no school holds neither: a role's would fail the entry
  schema and drop the whole role. The live AI dropped both in 5 of 5
  readings of a "B.S. in X | Minor in Y | Concentration in Z" line
  (2026-11-16); the parser's fill them then (`_fill_blanks`). **"Expected" is a school's word**: any other
  entry keeps it only where the resume writes Expected before that date
  (`_says_expected`), since "Expected Aug 2025" printed on a finished
  internship. **"Present" is checked the same way and kept when the other
  dates go** (2026-12-01): career-center samples print "May 20XX –
  Present", and the model wrote the start as "20xx-05" (no date, so the
  entry schema refused it and the fallback dropped every date) or guessed a
  year the resume lacks (so the check dropped them all); "Present" names no
  year, so both now keep it (`_valid`, `_backed_fields`), 76 fields on the
  real resumes. But the model also wrote "Present" for internships dated
  "Spring 20xx", which the bad start had hidden, so it stays only where the
  resume says Present, Current or Now near the title (`_says_present`: the
  line before, the title's own and the two after, blank lines aside, and
  spaces inside the word aside, "2023-Pr esent"). A degree's honors the model put in `honors` ("magna cum
  laude") go after the major, and a GPA the text shows only as a major's
  is dropped so the parser's cumulative one fills it (KAN-813). An organization that only repeats
  the title is left out, as this parser leaves it out: the model sometimes
  sent the school as its own organization (a real resume, 2026-11-09).
- **It never sees links or the contact block.** URLs reach the model as
  `[link]`, so the model schema has no `link` field and a field holding a
  placeholder is emptied; `with_links` gives a model project the link of
  this parser's project with its title (word for word, or two words or more
  as the start of the other's), and `with_page_links` the file's link on
  the project's line (KAN-896, Projects and skills above). When the first heading this parser knows
  (`section_of`) is in the first 12 lines, the model gets the text from it
  on (`_from_first_heading`), so a name the resume spells unlike the
  profile never reaches it; this parser drops that block too.
- **A bullet the seam put a placeholder in takes this parser's words**
  (`with_own_wording`). The seam removes every part of the name, in any
  case, even where it is a common word, so the shared test account (Test
  User) got "[name] flow" and "[name] stories" back from the model for
  "user flow" and "user stories" (found 2026-11-06); a Page or a Drew would
  lose "landing page" or "drew". Such a bullet becomes the bullet of this
  parser's reading it matches (three in four of its other words): a line
  of the resume, never a value put back for the placeholder. One with no
  match is dropped (`model_drafts`), never saved with "[name]".
- **The model reads the extra sections too** (2026-12-01): the prompt asks
  for any section the six do not hold (an Objective, a Summary, Interests)
  as `custom`, its heading as written and its lines, and `checked_drafts`
  makes each a Lines section of that heading (`display_heading`) with only
  its lines kept, a line the column wrapped joined to the one it continues
  (`_joined`). Before, only this parser's rules saved them, and a heading
  they missed (two columns, a heading glued to its text) lost the section.
  **Asked for "any other section" alone, the model moved a school's
  courses, the skills and some jobs into such sections**, and the real
  set fell from 85.9% to 84.0%; so the prompt says jobs, clubs, projects,
  courses and skills under any heading stay where they belong, and a
  section whose heading names a fixed one is dropped in code whatever the
  model does (`_fixed_heading`: `section_of` maps it, or it names courses
  or skills; References too). A parser section of the same heading is the
  model's (`_same_heading`) and adds nothing: its lines were the same text
  wrapped differently more often than lines the model lacked. Real set
  85.9% to 86.4% (students 89.1% to 89.6%), made-up 96.5% to 96.7%.
- **A field the seam put "[name]" in takes the resume's own words**
  (`with_text_names`, 2026-12-01), before `with_own_wording`: the field is
  matched against the resume's text with each "[name]" as one word, and the
  one part of the text it fits is used ("[name] Teacher (Third Grade)" for a
  student named "Ima Student" finds "Student Teacher (Third Grade)"; "Seton
  [name] University" for a Hall finds "Seton Hall University"). A field
  that is only the name, or fits no part or two different parts, keeps its
  placeholder and is dropped as before, so the name is never put back where
  the resume has none. Before, a title holding "[name]" dropped the whole
  entry: 183 titles in the saved replies for the 75 real resumes, whose
  stand-in names are common words ("Ima Student", "First Last"), so the
  set overstates how often a real student meets it; a Hall, a Park or a
  Hill still does. Combined reading on the real set: 82.5% to 85.2%.
- **What the model loses, the parser's reading puts back** (found 2026-11-08,
  reading this folder's fixtures with Gemini 3.5 Flash-Lite; the replies are
  tests in `tests/test_bank_import.py`):
  - **A year alone is January of it.** For "2022 - current" the model sends
    `"2022"`, which is no `YYYY-MM`, so the entry lost its dates; an award
    dated "2024" lost itself, since `_valid`'s undated retry left
    `award_date` in place. Both now read as this parser reads them.
    **And it is marked** (KAN-808): the entry's `year_only` names each
    date given as a year alone, from this parser (`_years_only`, the
    DTOs' `year_only`) and from the model (`model_drafts`), and keeps
    its mark when the merge fills it (`_fill_blanks`), so it prints as
    the year, not "Jan.".
  - **One date sent as a start is the end** (KAN-890, `model_drafts`).
    The model sent a project dated "2024" as `("2024", null, "month")`
    in 2 of 5 readings: an end kind that needs an end month, and none.
    The entry check dropped all its dates. A start with no end and an end
    kind of `month` or `expected` now becomes the end, with its year-alone
    mark, as this parser reads a date alone, so it prints "2024" once.
    The other shapes it sent stand: `("2024", "2024", "month")` prints
    once, and `("2024", null, null)` is a start alone. **The parser's span
    wins when that one date is where it starts** (`_fill_blanks`): the
    start of "Sept. 2025 – Present" sent so would print "Sept. 2025",
    as if it ended there.
  - **The two readings are combined, entry by entry**
    (`with_parsers_reading`). Both run on every upload, and the model's
    reading is the base: it reads layouts this parser has no rule for.
    Each of this parser's entries is matched to the model's entry for the
    same thing (`_twin`: two words or more of title and organization
    shared, three in four of the shorter one's, in any section, since the
    two file a Resident Assistant differently; "Sales Associate, Target"
    and "Sales Associate, Walmart" share one word and stay two jobs).
    **A twin is the same kind of entry and the same role** (KAN-805): a
    role (experience, leadership, project) never twins a school or an
    award (`_KINDS`), and one side's title words, its organization's
    aside, must be three in four in the other's name (`_one_role`;
    "Engineer" counts for "Engineering"). A TA job twinned the school it
    shared three name words with, and "Teaching Assistant" twinned the
    model's "Research Assistant" at one university, so the job was lost
    and its bullets joined the other entry.
    **The same title word for word is a twin first** (KAN-888), whatever
    the organization, when only one model entry of that kind has it and
    this parser read that title once. On a WorkIt PDF this parser gave a
    job the job above's title as its company (four of six name words
    shared, short of three in four), and a project titled "Gitlytics"
    shares one word, so each was added a second time beside the model's
    correct entry. Two jobs with one title (two "Teaching Assistant"
    roles) still go by the words rule, so a role the model left out is
    added.
    - **No twin: the entry is added whole**, unless the model's reading
      already holds it (`_already_said`, 2026-12-01: three in four of its
      words, dates and numbers aside, in the model's entries; never a
      custom section). The model left out both papers under
      "Publications"; the prompt names where a paper goes too. But on the
      75 real resumes most entries added this way were the parser's
      misreadings of what the model had read right: a school's degree line
      as a second school, "President of Drexel Animation Club" as an award,
      course lists as certifications. Extra entries fell from 282 to 150
      there (14 to 6 on the made-up set) for one field right lost.
    - **A twin: the parser fills only its empty fields** (`_fill_blanks`):
      the dates when the model gave none (a paper's year), a start the model
      left out of the same span, the award date, location, link, degree,
      field, minors, concentration, GPA and courses, and each bullet no model entry holds (three in
      four of its words), except a line that only lists tools and one that
      repeats an entry's name (this parser saved a project's "Stony Brook
      University" line as its bullet; the model read it as the
      organization), or its name and place with dates aside (`_is_header`:
      the next job's "Acme Robotics  Boston, MA  June 2024 – Aug 2024"
      joined the job above, KAN-805). A word the PDF broke at a line's end
      ("De- signed") reads as one (`_BROKEN_RE`), or the bullet printed
      twice beside the model's "Designed". **The
      model's value wins wherever both have one**, and the title and
      organization are never filled: on a layout this parser misreads, they
      are where its mistakes are, so it must not judge the model there.
    - **Skills are both readings'**: the model's first, so its groups win.
    - **Nothing marks a field for the student to check.** The preview says
      once to look the reading over (`frontend/docs/screens.md`, the resume
      step); a disagreement keeps the model's value silently.
    - **What neither reader saved, the preview lists** (KAN-897,
      `services/not_saved.py`, pure, `tests/test_not_saved.py`): the
      resume's lines whose words no field of the combined reading holds,
      as `ResumePreview.not_saved`, shown under Not Saved. The word check
      is `_backed` the other way round: every number on the line (a year
      included) must be in a saved field, and every word of a line of
      three words or fewer, or three in four of a longer one, common words,
      date words, one letter alone and a label before a colon aside. All
      saved fields and skills count at once, since one line can fill two
      entries ("Certificates: A, B") and one entry spans lines; every field
      the entry schema has counts, so a new field needs no change there.
      **Never listed**: the lines above the first heading `section_of`
      knows (the header block; a text with none lists nothing), headings,
      and lines of dates, bullet marks or common words alone. Found
      2026-11-16 on a made-up resume: in 5 live readings the model left
      out a "Certificates:" line once, which the parser saves nowhere, and
      the minor and concentration beside the major every time.
  - **A title ending in `[link]` keeps the rest**: a citation that ends in
    its URL came back as "... arXiv preprint, [link]", and the placeholder
    emptied the whole title, so the paper was dropped. The tail is cut, and
    `with_links` gives the project this parser's link.
  - **Tools come out of titles** (`with_tools_split`): the truth rule has
    the model copy "Budget Buddy (React, Firebase)" whole, so the tools
    become skills as this parser splits them (`split_tools`, a comma list
    in parentheses). "(Pulp)" holds no list and stays.
  - **A project's tools** (KAN-738): the prompt asks for them as the
    project's `tools`, and each must be on the resume (`_backed`), as any
    field. A project also takes the tools split out of its title when the
    model gave it none, and its leading bullets that only list tools
    (`is_tools_line`): the model copied the stack line as a bullet. The
    parser's tools fill a twin's empty list (`_fill_blanks`). Tools the
    model gives an entry that is not a project are cleared before the entry
    schema, which would refuse the whole role for them, and become skills
    when the resume backs them (`role_tools`). Every project's tools also
    reach the skills. A project whose title is one word ("Robot") twins
    by its title (KAN-888); until then it had no twin, and the parser's
    copy was added beside the model's.
  - **An organization's description is a field of its own** (KAN-893,
    "An organization's description" above): the prompt asks for it as
    `organization_note`, and it must be on the resume (`_backed`), as any
    field. Gemini 3.5 Flash-Lite gave it apart in five live readings of five
    (2026-11-16, KAN-893's made-up resume); a reply that still copies the
    name whole is split by this parser's rule (`_with_note`);
    one it copied into both fields comes off the name, and one with no
    organization left goes. The parser's description fills a twin's empty
    one only when both name the same organization (`_fill_blanks`), and
    `_twin` and `_is_header` read the two together, since one reading may
    split them and the other not.
  - **An award's giver is its organization** (`with_award_givers`): "Dean's
    List – Riverside State University" splits as this parser's
    "Award – Issuer" does.
  - **The model reads NFKC text**, so a PDF's "ﬁ" ligature ("Chick-ﬁl-A")
    is not copied into a field; this parser's `ftfy` clean-up fixes it on
    its side.
- Either reading goes straight into the experience bank through
  `services/bank.py`'s `import_upload`; nothing keeps the reading itself
  (`resumes.parsed_json` was dropped in KAN-240). The upload response's
  `read_by` says which one it was.

## Text extraction (lives in `app/services/text_extraction.py`, not here)

Extraction runs on the uploaded file bytes before the parser, and moved out
of the router so the router stays the HTTP layer. Two extractors:

- **`extract_pdf_text`** -- pypdf with two modes: layout (glyph positions) and
  plain (content-stream order). Picks the winner by comparing section header
  counts, with a median-words-per-line guard against fragmented output.
- **A visible gap between two words is a space** (KAN-303,
  `services/pdf_spaces.py`). A PDF shows a space as a character or as a gap,
  and pypdf dropped some gaps, so "scanning 2,000+" read "scanning2,000+".
  Layout mode rounds a gap to whole spaces (under half is none), plain mode
  spaces a TJ kern only from half a space, and neither moves past a run shown
  before a font change or a new TJ array, so the gap after it is measured
  from the wrong place. `gapped_words` walks each page's runs itself
  (pypdf's layout-mode text state, a private API that
  `tests/test_pdf_spaces.py` checks) and finds the chains of **whole
  words** a gap of `GAP_EM` (0.08 em) or more separates on one baseline;
  `restore_spaces` splits a whitespace-separated token of either mode's
  text only when it is exactly some of those words glued in order. It only
  adds spaces, never moves text, and a walk that fails changes nothing.
  - **Whole words, matched whole.** pdfTeX breaks a word into runs at its
    kerns ("over" as "o" + "ver"). The first version kept a pair as
    ("with", "o") and added a space wherever "with" met "o", which read
    "without" on Xiang's resume as "with out".
  - **No space before closing punctuation or after an opening bracket**
    (`CLOSES`, `OPENS`), whatever the gap: Word set a comma, and pdfTeX a
    closing bracket, a little apart ("JavaScript ,", "(Protobuf )").
  - **Checked against the team's real resumes** (2026-11-05, read-only, the
    five uploads on the shared test account): the pdfTeX resume KAN-303
    names read 17 places glued ("scanning2,000+", a number against the word
    before or after it) and now reads them spaced; another pdfTeX resume
    gains spaces around its "|" separators; the Google Docs and Word resumes
    read the same. Overleaf's pdfTeX is where the glue comes from: Tectonic
    (XeTeX) and Chrome PDFs already kept every space.
  - **A lone letter is never split off** (2026-12-01, `_LONE_LETTER_RE`):
    a Word PDF kerns a word's last letter apart, and the split read
    "durin g", "f rom", "Marketplac e" and "Peer T utor". 83 of the 1,483
    two-piece splits on the real resumes left a lone letter, nearly all
    wrong; "a", "A", "I" and "X" (a sample's stand-in for a name) still
    split. Four resumes read better (02: 87.7% to 94.7%). **Nor is a split
    made at a hyphen attached to a word** ("scholar -athletes", "door
    -to-door": the hyphen is often a glyph run of its own, so `_hugs`
    cannot see it, and the finished split is checked instead), **nor
    between two numbers** ("April 20 21").
  - **Ceilings:** text inside a Form XObject is not walked, and a glued
    token is split everywhere it appears on that page. A re-upload of a
    resume this fixes has a new `text_hash`, so the duplicate check lets it
    through once.
- **The links behind a PDF's words come beside the text** (KAN-896,
  `services/pdf_links.py`). A resume that shows a link as a word ("GitHub",
  "Portfolio", a project's name) keeps the address only in the page's link
  annotation, which extraction never read, so the address was lost.
  `page_links` reads each /Link annotation with a /URI and finds the words
  under its rectangle by position (a word's middle inside it), from
  `pdf_spaces`'s walk of the page's runs, each character measured by the
  font's own widths. Each comes back as a `TextLink`
  (`utils/resume_parser.py`): the address, the words it covers and the
  whole line they sit on. Only http, https and mailto addresses are kept
  (`TextLink.of`; a bare "www." gets "https://"), at most 100 a file. **A
  page with no link annotations is never walked**, so it reads as before.
  - **Beside the text, never in it**: `extract` answers `Extracted(text,
    links)`. Written into `raw_text`, the addresses would change every
    linked resume's `text_hash` (a re-upload of an old resume would then
    pass the duplicate check once), and the model would still see each as
    `[link]`. Nothing stores them: upload, the preview, Import Updated
    Resume and Import Again each extract the file, so each has them. Import
    Again on the stored text (Storage down), Tailor's one-time read and a
    frozen sent resume read the text alone, with no links.
  - **Readers match a link to the text by words, never by position**: the
    text keeps no positions, and plain mode may split a line of the page
    in two. `link_words` compares them (case, "|" and spacing aside). The
    rules are in The header and Projects and skills above.
  - **Ceilings:** a link over an image places itself by its line alone,
    and only when it has words on it; text in a Form XObject is not walked
    (as `pdf_spaces`); a rotated run is skipped.
- **A space layout mode puts inside a word comes out** (2026-12-01,
  `pdf_spaces.join_split_words`): the reverse fault. Layout mode rounds the
  room before each glyph run to whole spaces, so a Word PDF whose runs are
  kerned apart reads "i mproving deliver y" and "S oci ol ogy", while plain
  mode reads the same page whole. So a run of up to six pieces in the
  layout text, one or two spaces apart, is joined when the plain text holds
  it as one word and never holds those pieces side by side. Letters only: a
  number never joins a word, since plain mode glues those
  ("scanning2,000+"). On the 75 real resumes, key bullets found only with
  the spaces taken out fell from 145 to 50, bullets read right from 61% to
  66%, and the combined reading from 75.4% to 78.0%; every one of the 406
  words it joined was a real word. **It also joins** (2026-12-01, a second
  pass on the bullets still missed) up to 12 pieces with a closing mark
  alone at the end ("p ro j e c t s ."), pieces holding a hyphen or an
  apostrophe ("mi d-si z ed", "Dea n’s"), a number at a hyphen ("3,000-
  person"), and a number layout mode spaced out ("2 0 0"), each only where
  plain mode reads the whole word. Key bullets found only without spaces
  fell to 34. What it leaves: "aero- medical" (the PDF holds the space),
  "618-650 -33 33", and lines plain mode splits differently.
- **Characters a Word PDF stores under the wrong code are put back**
  (2026-12-01, `text_extraction.repair_codes`), on a PDF's text only. Two
  faults, each a fixed table: Calibri through Word's export stores glyph
  numbers as rare letters ("SƵƌgeƌǇ ;Ϯ ŵŽŶƚhƐͿ" for "Surgery (2 months)",
  "ϵϯϱϱ" for "9355"), changed only on a text holding three of the table's
  codes or more, so a real Greek letter stays; and another export shifts
  punctuation ("Children¶s", "³Top 100´", "20xx ± Present"), changed only
  on a text with a letter, "¶" and a letter. A C1 control character where
  a bullet was drawn is a bullet, and so is Word's Wingdings bullet read as
  "x" or "o" before a wide gap at a line's start ("x  Taught full-day...",
  16 Seton Hall samples), on a text with three such lines or more: the
  model copied the "x" into bullets once asked for extra sections. Match the PDF's code point, not one that
  looks like it: "ʹ" was typed as U+02B9 where the PDF has U+0374, and the
  dates beside it stayed unread. On the 75 real resumes, 12 Seton Hall
  samples read better and the combined reading went from 78.0% to 78.8%.
  Not covered: two PDFs (51, 53) remap letters too ("AccoXnWanW" for
  "Accountant"), with no table to go by.
- **Text drawn invisible beside visible text is left out** (2026-12-01,
  `text_extraction._drop_hidden_text`): an accessibility tool ("Recite Me
  PDF Remediator", three Xavier samples) wrote each page's text again in
  render mode 3, garbled and in another order, so a one-page resume read
  15,000 to 19,000 characters, near the model's 20,000 cap, with every line
  twice. A page that sets mode 3 is copied into a `PdfWriter` (pypdf
  changes content only there) and its invisible text-showing operators
  dropped, **only when the page also shows 200 characters or more**: a
  scanned page's OCR text is invisible too, over the picture, and is all
  the text it has. On the three resumes the text fell to about 3,000
  characters; the combined reading went from 79.5% to 79.6%, since the
  model had read through the copy, but each now sends a sixth of the
  tokens and sits far from the cap and the time limit. Text in a Form
  XObject is not checked. **Not fixed: section labels set sideways** (86):
  they come out glued on one line ("EducationExperienceMembership") away
  from their sections, and pypdf warns "Rotated text discovered".
- **`extract_docx_text`** -- python-docx, iterating paragraphs and tables in
  document order. Restores bullet markers that Word stores as numbering
  properties. Deduplicates merged table cells. Its hyperlinks
  (`paragraph.hyperlinks`) come beside the text the same way (KAN-896),
  each with its paragraph, or its single-line table row, as the line; a
  link to a place in the document (no address) is left out.

`extract_pdf` and `extract_docx` return `Extracted`; `extract_pdf_text` and
`extract_docx_text` its text alone (`str | None`). Errors are logged and
read as no text -- extraction failure does not block the upload.

**A PDF edited in a PDF editor reads out of order in plain mode.** The editor
writes each changed line as a new object at the end of the page's content
stream, so plain mode puts those lines after the last section. On the test
account's Brian_Cao_Resume.pdf (uploaded 2026-10-26, read by the parser) the
edited name "BRIAN CAO", a filled-in Tools line and a rewritten bullet came
after Projects; the parser made "BRIAN CAO" a project with the other two as
its bullet, while the Tools line and the first bullet stood empty where they
belong. Signs in `raw_text`: an empty label or "•" line, and lines with
non-breaking spaces (`\xa0`) at the end. Layout mode orders text by
position, so it may put them back (not checked). Not fixed in the parser:
AI reads every upload first (ADR 0007), and a fix here needs that resume as
a fixture first.

## Tests

`tests/test_resume_parser.py` with fixtures in `tests/fixtures/*.txt`. Each
fixture is the extracted text of a real resume layout. The heuristics
interact -- a fix for one layout has broken another more than once. When a new
resume parses wrong, add it as a fixture with expected output before touching
the parser.

The tests check that a fixed layout stays fixed; their expected output was
written to match this parser, so they pass by design and measure no
accuracy. The score below does.

## The reading score (KAN-900)

`uv run python -m app.scripts.reading_score` reads every resume in
`data/reading_set/` as an upload reads it and scores three readings against
each resume's answer key, field by field: this parser alone, the AI reading
alone (after the check against the text, before this parser fills it), and
the combined reading an upload saves. By hand, never in CI: it asks the
model. Run it before and after a change to this parser, the merge or the
prompt, and before a model joins the chain.

- **One field is one unit**: a title, organization, location, start, end,
  degree, major, GPA, link, issuer or award date, and each bullet, course
  and tool. A missing entry loses all its units. A field the key leaves out
  must be empty. Text is compared after folding case, spaces, dashes,
  quotes and a bullet's last period, and nothing more ("B.S" is not
  "B.S."). Entries pair by the words of their title and organization, in
  any section. Skills count only when the skills catalog knows them, since
  only those are saved, and a project's tools are skills.
- **The model's replies are saved** in `backend/.reading_cache/`
  (git-ignored), keyed by the prompt and the model, with each call's time
  and tokens. A rerun asks the model only for what changed, so a parser
  change scores for free. `--fresh` asks again; `--offline` asks nothing.
  A failed call (a 503, a 429) is tried twice more, 5 seconds apart, and
  the report counts every failure: an upload does not retry, so each one
  is an upload that saved this parser's reading.
- **A failed AI reading names its reason** (`Reading.reason`): ran past
  its wait, no entry the text backs, a reply in the wrong shape, no model
  answered, or no saved reply under `--offline`. A timeout raises inside
  `read_resume`, so the calls show no error, and the report called every
  one "no entry the text backs" until KAN-1014. A reply that never came
  is not saved: `--offline` has none for it. The saved replies are keyed
  by the prompt and the call's arguments, the model's wait among them, so
  a change to a resume's wait asks the model again for that resume.
- **`--chain gemini`, `gpt-oss-20b` or `gpt-oss-120b`** (comma-separated
  for a chain) scores another model with the root `.env`'s keys
  (`SCOUT_API_KEY` for Gemini, `GROQ_API_KEY`); unset, it is the `SCOUT_*`
  chain, as the API's. Groq's free tier answers 429 to readings back to
  back (one is about 2,700 tokens): pass `--pause 30`.
- **`--show <name>`** prints one resume through each step: the extracted
  text, what the model was sent (from the first heading, identity removed),
  and each reading's entries. `--misses` lists every miss; `--json` writes
  the whole result for a diff between branches.
- **The answer key** is `<name>.json` beside the resume: `file`, `layout`,
  `person` (`name`, `email`, `phone`, `links`, which the seam removes),
  `entries` and `skills`. An entry has `section` and `title`, and as its
  section takes them `organization` (an award's giver too), `location`,
  `start` and `end` (`YYYY-MM`, `YYYY` for a year alone, `end: "present"`,
  `expected: true` for a graduation still to come), `degree`,
  `field_of_study`, `gpa`, `coursework`, `issuer`, `date` (an award's),
  `link`, `tools` and `bullets`. A custom section is `section: "custom"`
  with its heading as `title` and its lines as `bullets`.
- **The committed set is made up**: `app.scripts.make_reading_set` draws
  20 people from its pools with a fixed seed and prints each in one of 11
  layouts through LaTeX (Tectonic), Chrome's Save as PDF and Word
  (python-docx). The key is what the layout prints, so it is right by
  construction. It needs Tectonic and a Chrome; its output is committed.
  **Real resumes go in `backend/reading_set_private/`** (git-ignored) with
  keys written by hand, scored with `--set reading_set_private`. Never
  commit one; the made-up set's layouts are ours, and real ones are harder.
- **The hard made-up set** (KAN-1007, `data/reading_set_hard/`,
  `app.scripts.make_hard_reading_set`, needs a Chrome; its output is
  committed): 10 of the same made-up people printed with what the real
  resumes did and the clean set never does: three pages, "Acme Robotics,
  Boston, MA" on one line, "Treasurer, Robotics Club" on one line, a
  project's "| subtitle", spoken languages (a Skills line or a heading of
  their own), and an invisible second copy of the page. Score it with
  `--set data/reading_set_hard`. **It was built after the fixes it
  measures** (2026-12-01), from the same faults: it guards them, and finds
  no new fault; the real set does that. Faults from how a PDF stores text
  (Word's kerned words and glyph codes) are not in it, since no tool the
  script runs makes them. Combined reading: `main` 73.2% (three of the
  four long resumes timed out), the KAN-1014 branch 99.4%.

**First scores** (2026-11-17, `main` at `8dc611af`, the 19 resumes every
model read; fields right):

| Reading | Gemini 3.5 Flash-Lite | Groq gpt-oss-20b | Groq gpt-oss-120b |
| --- | --- | --- | --- |
| This parser alone | 71.5% | 71.5% | 71.5% |
| The AI reading alone | 93.0% | 90.2% | 90.6% |
| Combined (saved) | 96.8% | 95.7% | 94.4% |

Per reading, Gemini took 4.3 s (median; slowest 8.3 s) and about 2,600
tokens; gpt-oss-20b 1.6 s (slowest 4.2 s) and about 2,700; gpt-oss-120b
5.0 s (slowest 9.7 s) and about 4,000, most of it reasoning. Extraction and
this parser take under 0.2 s. gpt-oss-120b copied a Word list's "•" into
21 bullets, and twice sent a reply that failed the schema. Its combined
reading also took more of this parser's junk (18 extra entries and 43
lines, against Gemini's 14 and 27).

**The KAN-888 group, scored before it merged** (2026-11-17, the 15
resumes every model read on both; combined reading, `main` then the
group): Gemini 96.2% to 96.7%, gpt-oss-120b 94.4% to 94.7%, gpt-oss-20b
95.5% to 93.1%. This parser alone went from 74.9% to 76.4%, and the junk
entries the merge adds fell by a third (Gemini 9 to 6, gpt-oss-120b 12 to
6). gpt-oss-20b fell because KAN-893's `organization_note` took the place:
it filed "Milwaukee, WI" as the note and left the location empty, 26
times over 20 resumes (location 96% to 68%); gpt-oss-120b did it less
(88% to 75%), and Gemini never. Gemini read all 20 that run, with no 503. That day Gemini's free tier answered 503
("high demand") to about half the calls, and Groq's 429 to readings back to
back: an upload saves this parser's reading on each. What the combined
reading still gets wrong: the merge adds this parser's junk (14 extra
entries over 20 resumes, such as "awards: May" from a two-column page, and
27 bullets glued into one line from browser-printed lists); a year alone
saved as January to December; words the PDF's gaps split ("Peer T utor").
