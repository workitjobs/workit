# CLAUDE.md — resume rendering

How a built resume becomes a PDF: Jake's Resume's own LaTeX, compiled by
Tectonic inside the API (ADR 0002), which runs in the Cloudflare Container
(ADR 0004; it was a Vercel Function before Vercel was retired). And a plain Word file.
Loaded on top of `../../../CLAUDE.md`. KAN-204 proved Tectonic with a fixed
resume; KAN-207 renders the bank and retired the proof endpoint.

## The interface

- **`render(view, identity, template, page)` is the one way to a PDF.** It takes a
  built resume view (`../resume_view.py`, the shape every resume feature
  reads), the profile's `HeaderIdentity` (`built_resumes.load_header_identity`), a template id
  and the resume's `PageSettings`, and returns
  `Rendered(pdf, page_count, missing_characters, boxes, wrapped_line)`. An unknown template
  id is a `ValueError`. Add fields to `Rendered`, never a second render
  function.
- **A page only the editor draws runs TeX once; every file a student keeps
  runs it twice** (`bookmarks`, KAN-919). Each compile starts in an empty
  folder, so Tectonic always ran a second pass for the new `.aux`, and
  that pass only adds hyperref's PDF outline (the section bookmarks a
  viewer's sidebar lists): the page, its text, links, boxes, points and
  shrinks are the same after one (`test_one_pass_prints_the_same_page_without_bookmarks`).
  One pass is about 30% less compile time (175 against 255 ms on an
  M-series Mac, 2026-11-18), and on the API's 1/4-vCPU container the
  compile is nearly all of an edit's 4.5 to 5.4 s. So `POST .../render`
  and `POST .../fit` pass `bookmarks=False`, and so does `GET .../render`
  with `?bookmarks=false` (KAN-1061): the editor's first page, its reload
  and Tailor's review ask for it (`renderResumePdf(id, { bookmarks: false
  })`), since pdf.js lists no outline. The first page's second pass ran
  past the website's 10 s read limit on production, and the page showed
  "This Resume Isn't Loading Right Now". Download, the resume preview and
  sent resumes keep the default. A new caller whose PDF leaves the editor
  keeps it too. A template that
  reads the `.aux` for its page (a `\pageref`, "page 1 of 2") would need
  the second pass back: the test catches it.
- **A source compiled before is answered from memory** (`_compiled`,
  2026-12-03): `render` keeps the newest `COMPILED_SIZE` compiles, each by
  the sha256 of its whole TeX source and `bookmarks`, since the same source
  always compiles to the same pages, and a `Rendered` is frozen, so a kept
  one is shared as it is. Documents' grid compiled every card's first page
  on each visit, two at a time, more than 9 s on production that day; a
  page drawn before now comes back in about 1 ms against 400 on a Mac.
  Per process; a test that stands in for the compile clears it
  (`forget_compiles`). A field that changes the page must change the
  source: anything printed that `_document` does not write (a font file
  swapped under the same name) would be served from an old compile.
- **A template is a function from the view and identity to a LaTeX body**
  (`jakes.py`), registered by its stable id in `_document()`. The id is stored
  on `built_resumes.template`, so never rename one.
- **`fields.py` is how a field reads as text** (dates, GPA, headings, skill
  groups), shared by the PDF and the Word file so the two never disagree.
  Change wording there, not in a layout.
- **Group names that differ only in case or "&" print as one line**
  (`resume_view.grouped_skills`, `group_key`, KAN-810): "Frameworks" and
  "frameworks", "Tools & Platforms" and "tools and platforms", and a group
  named "other" with the skills that have none. The line takes the first
  name with a capital letter, else the first in title case (`group_label`).
  Tailor's prompt (`tailor.skill_groups`), Fit to One Page and the
  editor's outline (`printedSkills`, `groupKey`) group the same way;
  change them together.
- **A heading wraps only when it is wider than its row leaves** (KAN-807,
  `jakes.FIT`, `_fitted`): Jake's `l` column never breaks, so a long title
  or organization ran under the dates and off the page. `\wifit` measures
  each left side against what the right side leaves; a heading that fits
  keeps Jake's own table (no fitting page moved: every box of a page with
  each heading kind matched main, and Jake's sample pixel for pixel), and
  one that does not puts its left sides in a `\parbox` 1em short of the
  right side. Two traps, each found by a test: `\wiw` is a `\newdimen`,
  since a `\newlength` glue assignment looks ahead for "plus" and ran the
  next `\ifdim` early; and the `\wifit` line ends in `%`, since its line end
  read as a space set two one-row headings 13.5 pt apart. A box over two
  lines stops 4 pt short of its own item's next box on its first line
  (`_short_of_beside`), so a wrapped title's box never covers its dates.
- **The font and a size per kind of text are page settings too** (KAN-435):
  `font_family` from `FONT_FAMILIES`, and `name_size`, `heading_size`,
  `title_size` and `body_size`, each null until set, which follows `font_size`
  as Jake's does. **A family is written straight to its bundle files**
  (`_font_lines`, NFSS shapes on `[file]`), never through fontspec, which would
  load on every edit's compile: all eight compile offline in about 0.48 s, as
  Latin Modern does. Tinos, Arimo, Carlito and Caladea match Times New Roman,
  Arial, Calibri and Cambria letter for letter. The lines sit behind
  `\ifdefined\XeTeXversion`, or the student's `.tex` file fails on Overleaf,
  whose default is pdfLaTeX. Titles and body are `\normalsize` and `\small`
  redefined after the preamble, since Jake's commands all name those two; headings
  go in `_section_format` and the name in `jakes._header`. **A student types a
  size**, so each has a scale in place of a list (`NAME_SIZES` and the rest, a
  lowest and a highest point, in half points; `_on_scale`). The warm-up prints
  every half point of every scale, the bar of the header's contact line with
  them: that bar is math, and at 8 pt it needs `cmsy8`, which no text loads, so
  a page failed with `Cannot proceed without .vf or "physical" font` until
  `sample.fonts` printed it. **After pulling a new family or scale, run `python3
  scripts/fetch_tectonic.py` again**, or that page answers 503 offline. The
  schema's `Literal` and `Field` limits repeat these, and a test holds them
  equal.
- **Date format and Education order are page settings that change what
  prints** (KAN-435): `date_format` from `DATE_FORMATS` and `education_first`
  from `EDUCATION_FIRST`. Both act in `fields.py`, so the PDF and the Word file
  say the same thing, and each defaults to Jake's own. Degree first swaps the
  two rows' text and their box kinds (`degree_leads`, `heading_fields`), so
  each box keeps its field; an entry with no degree line keeps the school on
  top, or the top row would print empty. Dates are never typed in the editor,
  so no format needs reading back.
- **Experience order and project tools are page settings too** (2026-11-17):
  `experience_first` from `EXPERIENCE_FIRST` ("role", Jake's, or "company":
  the company and its place on the top row, the role and its dates under it,
  as many career-center templates and finance and consulting resumes set a
  job; Experience and Leadership) and `project_tools` from `PROJECT_TOOLS`
  ("below", ours since KAN-738, or "after_name": "Gitlytics | Python, Flask",
  Jake's own sample, the project's context then on the line under it). They
  follow Education order's rule: the text and the box kinds move together
  (`company_leads`, `tools_lead`, `heading_fields`), and an entry with no
  company, or no tools, keeps the default look. Every layout choice is read
  in one place, `fields.page_heading`, which the PDF and the Word file both
  call. **Only two styles per heading**, the ones students use: each choice
  doubles the layouts the PDF, the Word file and Fit must print, so a
  one-line job or roles grouped under one company wait until students ask.
- **`PageSettings` is how a resume's page is set** (KAN-435): font size,
  line spacing, side and top margins, alignment, section and entry spacing,
  accent color, bullet, the rule under section titles, header alignment and
  section order (`section_order`, every fixed section once, then any
  custom section the student moved as its `resume_view.custom_key`, each
  once: `valid_order`; `jakes.body` and the Word file both print by
  `printed_order`, which puts a custom section the order does not name
  first when its name reads as a summary, else last; KAN-498),
  each from a fixed list at the top of `__init__.py`, stored on
  `built_resumes.page_settings`. Section and entry spacing, the accent, the
  bullet and the rule are preamble lines; the accent on the name and the
  header's alignment are written by `jakes._header`, which at the default
  writes Jake's own header. A value off the lists raises `ValueError`,
  so nothing a student sends reaches the LaTeX, and the warm cache can hold
  every font a page can reach. The defaults are Jake's page. Word ignores
  them: its one plain layout has no template id either.
- **`latex(view, identity, template, page)` is the same document's source**,
  for the editor's Download LaTeX (`GET .../built-resumes/{rid}/tex`): the
  body with `marks=False`, so the student gets Jake's own `.tex` with no
  `\wimark` lines, ready for Overleaf. It shares `_document()` with
  `render()`, so the two never print different text. It needs no Tectonic.
- **A cover letter is `letter.py`'s `render_letter(text, identity)`**
  (KAN-766), the one PDF here that is not a resume: Jake's document with 1in
  margins, his header with the phone, email, LinkedIn and GitHub alone, then
  the letter's paragraphs and line breaks. It heads a letter as the Mac app's
  and the extension's do; change the three together. A line ends in
  `\newline`, never `\\`, which reads a next line that opens with "[" or "*"
  as its own argument; control characters go, since TeX fails on one. One TeX
  pass: it has no section, so no outline. Tests: `tests/test_letter_render.py`.
- **The Word file is `word.py`'s one plain layout**, Letter only. It is not a
  copy of Jake's look and has no template id.
- **Boxes place the editor's click targets** (KAN-209): one `Box(item_id,
  kind, page, x0, y0, x1, y1)` per bullet, skill and shown entry field, in
  PDF points from the page's top left, y growing down. `item_id` is the
  bank id (the entry's for its fields), and `kind` is `bullet`, `skill` or
  the field: `title`, `organization`, `location`, `dates`, `degree`
  (Education's subtitle, which also names the school), `gpa`, `coursework`,
  `honors`, and a project's `tools` line. `fields.heading_fields()` says
  which field each heading slot shows. The header's boxes have `item_id` `HEADER` ("header", not a
  bank id) and the profile column as `kind`: `full_name`, `phone_number`,
  `email`, `location`, `linkedin_url`, `github_url`, `portfolio_url`,
  `other_url`, which is why `HeaderIdentity.links` carries each link's
  column. `location` is also an entry field's kind, so the box's item id
  decides which it is (`resume_lines.parse(..., header=)`, KAN-436). The `email` box
  prints the profile's `email_for_employers`: the contact email, else the
  sign-in email (KAN-262). The editor never types it; My Profile sets it.
  **"U.S. Citizen"** (`fields.US_CITIZEN`) leads the contact line, PDF,
  LaTeX and Word alike, when `HeaderIdentity.us_citizen` is set: the
  answer bank's `work_authorization_status` is `us_citizen` (My Profile's
  Application Questions, onboarding's Profile step). It has
  no box, since the editor types only fields it can save. The line's
  order is U.S. Citizen, phone, email, location, LinkedIn, GitHub,
  portfolio, other. **The location is the profile's** (`location`, KAN-436,
  asked in onboarding and on My Profile): Simplify's header prints it, and
  until KAN-436 a resume left it out though the profile held it. A sent
  resume's hash and snapshot leave `us_citizen` out while it is false and
  `location` while it is empty (`sent_resumes._identity`), so a resume sent
  before either still repeats.
  **A resume can hide any header field but the name and "U.S. Citizen"**
  (`PageSettings.hidden_header`, from `HEADER_FIELDS`, KAN-436; the
  editor's Header panel): the value stays on the profile for every other
  resume. `shown_header(identity, page)` takes the hidden ones out, and
  `_document()` and `word.render_docx` call it themselves, so no caller
  can print a hidden field. The render still answers the whole identity
  (`RenderResponse.identity`), so the editor's copy keeps a hidden value
  and showing it again needs no read. A sent resume hashes and keeps only
  the shown header, and leaves `hidden_header` out of its page: hiding a
  field with no value changes nothing, and a hidden value never sits in a
  snapshot. The list is kept in `HEADER_FIELDS`' order, so two resumes
  hiding the same fields hash the same.
  **The Additional line** (`HeaderIdentity.extra`, the profile's
  `resume_header_extra`, KAN-436) prints on a line of its own under the
  contact line, in its `\small` type, PDF, LaTeX and Word alike, with a
  box of kind `resume_header_extra` the editor types into the profile. It
  can be hidden as any other field. Fit to One Page never cuts a header
  line: the header is part of the page it measures, not a cut. "U.S.
  Citizen" stays on the contact line, never in this line, since
  Application Questions owns it.
  The name's box
  reaches `NAME_ASCENT`/`NAME_DESCENT`, since it prints `\Huge`. The editor
  types them into the profile. The render route sends them as `RenderResponse.boxes`
  (`schemas/built_resume.py`).
  **Each box carries the words it prints** (`Box.text`, KAN-391), labels
  included ("GPA: 3.8/4.0"): `jakes.body(..., printed=)` notes each marked
  line's plain text under its marker's name as it writes the line, and
  `render()` puts it on the box. The editor opens its typing field on it
  and the live page draws it (`../../../../docs/live_page.md`), so the
  browser holds no copy of `fields.py`. A new template notes its text the
  same way, from the same string it escapes, never from a second rule.
- **`Rendered.lines_over` is read from the boxes** (KAN-218): the distinct
  baselines past page 1, a wrapped box counting each line
  (`box_lines`, `Rendered.wrapped_line`, which is `PageSettings.wrapped_line`:
  a bullet's `\small` leading at that font size, times the line spacing).
  Section headings and the space
  between entries have no box, and blocks move whole across the page
  break, so it can run several lines short (`line_count` is the shared
  count): the editor's chip shows it. Fit to One Page does not use it.
- **The markers also measure the page for Fit to One Page**
  (`docs/cut_to_one_page.md`): `MARKS` writes the text area's top,
  height and right edge (`Rendered.area`), read from TeX, so a change to
  the paper, margins or font size needs no constant anywhere; each start
  marker writes `\pagetotal` and `\pageshrink` as it is set
  (`Rendered.shrinks`), how far the page's glue can squeeze; and
  `\wipoint` marks where each skill line starts (`Rendered.points`), with
  no box. None of them adds a node: the page stays the same with and
  without markers, which `tests/test_resume_render.py` checks.
- **Page count and missing characters come from Tectonic itself**: the page
  count from XeTeX's "Output written on ... (N pages" log line
  (`--keep-logs`), the missing characters from its "Missing character: There
  is no X (U+XXXX)" warnings on stderr, read by code point because stderr
  can garble the character. Each is reported once, in page order. No PDF
  library is needed, so the render path stays stdlib.

## Rules

- **Jake's preamble stays byte for byte.** `jakes.tex` is the KAN-176
  prototype's copy of jakegut/resume (MIT, Jake Gutierrez), and only that file
  is reused from the prototype. Its one change from the published original,
  commented in the file, skips the two pdfTeX-only `\pdfgentounicode` lines,
  which XeTeX lacks and does not need. `tests/test_resume_render.py` pins its
  SHA-256. Never edit it to fix a layout; write the body differently.
  **Page settings do not edit it either** (KAN-435): `jakes_document()`
  changes the class's size option and adds its lines (`_page_lines`) after
  the preamble, before `\begin{document}`, in the document it writes, never
  in the file. `\\titleformat` for sections repeats Jake's line with the
  page's changes (`_section_format`); the `color` package has no HTML model,
  so an accent is `rgb`. At the default page it writes Jake's template byte for byte,
  and only a setting that differs adds a line. The margins and `\linespread`
  must sit there: after `\begin{document}` the lists have already read the
  width. Justified text takes back the preamble's `\raggedright`, and adds
  `\sloppy` and no hyphenation: without them a line that cannot stretch
  pokes into the margin, and a split word reads as two to a hiring system.
  Its
  header comment names `to_latex.py`, a prototype file that does not exist
  here: the body goes in at `%%BODY%%` through `jakes_document()`.
- **A bullet's bold and italic are `**` and `*` in the resume's own wording**
  (KAN-435): no column and no migration, and the bank stays plain.
  `resume_view.runs` reads them, only from a choice's wording, never the
  bank's text. `ViewBullet.text` is always the plain words, so Tailor, keywords,
  the assistant and Word never see a star; `marked` is for `jakes._rich` alone.
  A box's `text` keeps the markers, because the editor opens the line on it. A
  star pair typed around a word prints it italic: that is the known ceiling of
  markers in text. Empty `marked` stays out of `content_hash`, so a resume with
  no marks still matches a sent resume kept before.
- **All applicant text goes through `escape()`**, the one escape function,
  tested directly with `\input{/etc/passwd}` and newlines. It also turns every
  newline into a space: a blank line ends a command's argument early. Never
  put applicant text into the LaTeX any other way. **A `\href` target is the
  one exception, and goes through `escape_url()`**: the same table, except
  `~` and `^` become `\string~` and `\string^`, because hyperref turns
  `\textasciitilde{}` into `~{}` and the link breaks
  (`cs.example.edu/~jdoe`). `\_`, `\%` and `\#` already reach the link as
  the bare character. `tests/test_resume_render.py` reads the PDF's link
  targets back.
  **The PDF's Title is the other exception, and goes through `pdf_title()`**
  (KAN-317): "Jane Doe Resume", from the identity's name, written by
  `render()` at the start of every template's body as an xdvipdfmx
  `\special{pdf:docinfo ...}`. The name goes in as UTF-16 hex digits, so it
  never meets the TeX parser or PDF string syntax; the test renders a name
  holding `\input{...}`, brackets and `>>` and reads it back. With no Title,
  Chrome's viewer showed the in-app dialog's `blob:` link id as the name.
  A special is a whatsit, so the page and its content stream are unchanged,
  and the sent resume's content hash (view, identity, template) is too.
  `latex()` leaves the Title out: pdfLaTeX, Overleaf's default, ignores an
  xdvipdfmx special with a warning, and the student's `.tex` should be
  Jake's own.
  **`--untrusted` is not what keeps this safe:** it turns off shell escape,
  but Tectonic still reads any file the process can (`\input{/etc/hosts}`
  compiled in the prototype, 2026-10-12). Escaping is the guard.
- **Tectonic runs `--untrusted --only-cached`**, so a render never reaches the
  network. `offline=False` exists only for the build script's warm-up.
- **A compile never sees the API's environment.** `_env()` passes `PATH`,
  `HOME` and the cache location only, never the database URL or the
  service-role key, plus, on Windows, `SYSTEMROOT`, `WINDIR`, `TEMP` and
  `TMP` (`_WINDOWS_ENV`, system folders, no secret): a Windows program
  cannot open a network connection without `SYSTEMROOT`, so warming the
  cache failed "couldn't get it from the internet" (2026-11-05).
- **An empty itemize is a LaTeX error**, so a bullet list opens only around
  bullets.
- **A project's tools print on a line of their own** (KAN-738), under the
  heading's first line, in the italic `\small` of `\resumeSubheading`'s
  second row, as a student's own resume printed them; `fields.heading`
  puts them in a one-row section's `subtitle`, and the Word file adds an
  italic row. Jake's `\resumeProjectHeading` has one row and `jakes.tex`
  stays byte for byte, so `jakes._entry` writes that heading's tabular
  itself with the second row; a project with no tools still uses the
  macro, so its page is as before. The heading's first line keeps the
  organization and link after the bar: Jake's sample puts the stack
  there, but WorkIt already prints those, and the student chose the
  second line (2026-11-09). Its box's kind is `tools`, which the editor
  types as a list split at commas (`../resume_lines.py`). There is no
  toggle on a built resume: emptying the project's tools takes the line
  off every resume that shows it. Fit to One Page never cuts the line; it
  is part of its entry's height.
- **A school's degree line names its minors and concentration after the
  major** (KAN-891, `fields._degree_line`): "B.S. in Computer Science,
  Minor in Economics, Concentration in Human-Computer Interaction", then
  the college. "Minor" is capitalized; two minors or more are "Minors in
  Art and Music" (`minors_text`). A concentration prints as stored, with
  its own word and the first letter capitalized, or as "Concentration in
  X" when the student typed the subject alone (`concentration_text`). The
  PDF and the Word file read the same line. A view's empty `minors` and
  `concentration` stay out of `sent_resumes.content_hash`, so a resume sent
  before them still hashes the same, and an old snapshot reads them back as
  none (`view_from_json`).
- **An organization prints with its description, as the upload wrote it**
  (KAN-893, `fields.organization`): "Lakeside Labs (Series A Fintech
  Startup)", the PDF, LaTeX and Word alike, wherever the organization
  prints (a job's second row, a degree line, a project's or award's tag).
  The bank keeps the two apart (`organization_note`) so a form gets the
  name alone. A description with no name prints nothing. The box's kind
  stays `organization` and its text is the joined line; a line typed
  there is split again by the upload's rule (`../resume_lines.py`). An
  empty `organization_note` stays out of `content_hash`, so a resume sent
  before the field still repeats.
- **A two-row heading with nothing at the left of its second row prints
  as one row** (KAN-503, `fields.one_row`): a school with no degree line,
  a job or club role with no organization. Drawn as two rows, the second
  row's place or dates sat alone on a line of their own, which read as a
  stray blank line (an upload that read a lab as a school showed it most).
  The one row is the title, then at the right the place and the dates
  joined by Jake's `$|$`, the place first, so the dates keep the right
  edge every other entry's dates sit on. Each value keeps the look its
  row gave it (the second row's italic `\small`), so a school's place
  stays upright and its dates italic, and the editor's field over each
  still matches (`typeOf` in the editor). `jakes._entry` writes the
  tabular itself, since `jakes.tex` stays byte for byte; the Word file
  joins the two with " | " on the title's row. A second row with words at
  its left keeps Jake's `\resumeSubheading`, so those pages are as
  before.
- **A custom section prints its own name** (`ViewSection.label`, KAN-498,
  `../../../../docs/custom_sections.md`), escaped as any applicant text.
  Its Entries print as a project's (`fields.heading`'s one-row branch).
  **A Lines section prints its entries' bullets as plain lines**
  (`jakes._lines`): no heading, no dot, each a `\resumeItem` with
  `\ignorespaces` in the list the skills sit in (`label={}`), each with its
  bullet box, and no section when it has no line. The Word file prints them
  as plain paragraphs under the heading. A fixed section's `label` and
  `layout` are None, and `sent_resumes.content_hash` leaves them out, so a
  resume with no custom section hashes as before.
- **Every `\resumeItem` argument ends in `\ignorespaces`** (KAN-391). Jake's
  macro puts a space after its argument (`{#1 \vspace{-2pt}}`); when a
  bullet's last line was full, TeX broke at that space and printed an
  empty line after the bullet, 14.9 pt where bullets sit 2.9 pt apart, in
  Overleaf too. `\ignorespaces` swallows the space, so `jakes.tex` stays
  byte for byte. A new template whose macros leave a space before a
  `\vspace` needs the same.
- **Position markers never move the page.** `MARKS` (in `__init__`) goes at
  the start of the body, after `\begin{document}`, so the preamble stays
  byte for byte; `mark(id, kind, latex)` wraps each line. `\pdfsavepos`
  writes each start and end point to `resume.pos` at shipout, and
  `_boxes()` turns them into boxes: a wrapped line runs to the text's right
  edge, a line split across pages gives a box on each, and a box reaches
  `ASCENT`/`DESCENT` around its baselines. Three things learned the hard
  way (research branch `research/KAN-181-pdf-click-targets`, and here):
  `\leavevmode` first, or a marker records the margin; `\/` before each end
  marker, or an italic field loses its italic correction (dates moved
  0.4 to 0.8 pt); and **no marker between two characters**, which drops
  their kerning ("NumPy," moved when a marker sat before the comma, so each
  skill's comma is inside its markers). `body(..., marks=False)` exists for
  the test that compares each page's content stream with and without
  markers; every new template must pass it.
- **Everything the build script imports stays stdlib**: this package's
  `__init__`, `fields.py`, `jakes.py`, `sample.py` and `../resume_view.py`.
  `scripts/fetch_tectonic.py` imports them before the retired Vercel build
  installs anything (`backend/vercel.json`, until KAN-296 deletes it);
  only `word.py` may use a dependency. `python3 -I -c "import sys;
  sys.path.insert(0, '.'); import app.services.resume_render.sample"` from
  `backend/` checks it.
- **TeX's ligatures stay off typed text, but for quotes** (`escape()`,
  2026-11-12): `--` prints as typed (`-{}-`), a backtick as a backtick
  (`\textasciigrave{}`, which also breaks "!`" and "?`" from printing
  "¡" and "¿"), and a straight `"` as an opening or closing curly quote by
  its place (`_OPEN_QUOTE_RE`), as `'` prints `’`. TeX's mapping had printed
  "--dry-run" as "–dry-run", "reviews!`" as "reviews¡", and both ends of
  "smart" as closing quotes, which the Word file never did. A text test
  expects the curly apostrophe. Tested in a real render: `-{}-` keeps two
  hyphens under XeTeX's TeX mapping, and an empty group alone does not
  stop a backtick from curling.
- **A phone prints as the Profile shows it** (`fields.phone_text`, the web
  app's `phoneText`): a U.S. number of 10 digits, or 11 starting with 1, as
  "+1 646-555-0142" however it was typed; any other as typed. The profile
  keeps what was typed, and the resume printed it bare ("16465550142"). PDF,
  LaTeX and Word alike; the box's text is the printed form.
- **A date given as a year alone prints as the year** (`dates`, the
  entry's `year_only`, KAN-808): "2019 – 2023", "Expected 2027", never
  "Jan. 2019". The Experiences view's `formatDates` shows it the same way.
- **Numbers and dates print once and whole** (2026-11-12): a GPA keeps a
  whole number's zeros ("90/100"; `_number` stripped them, so it printed
  "9/100") and prints one of ten or more with no decimals ("85/100", not
  "85.0/100.0"). **A GPA or scale under ten prints two decimals**
  (`_grade`: "3.80/4.00", "8.50/10"), as career centers ask ("to two
  decimal points", Concordia University Wisconsin's resume rubric) and a
  transcript prints it: the database keeps two decimals and nothing of how
  many were typed (the editor sends a number), so "3.80/4.00" printed
  "3.8/4.0" until KAN-813. Printing each GPA as typed would need the typed
  text kept: a migration, and the editor sending it as text; one month, or one year in the year format, names it once
  ("June 2024", never "June 2024 – June 2024"); a field the degree already
  names prints once (`_degree_line`).
- **A project's link prints as the header's do** (`fields.heading`'s tag):
  `link_text` ("github.com/jd/robot"), not the whole address, and the PDF
  makes it clickable (`\href` in `jakes._entry`'s tag slot, one marker
  around the organization and the link, kind `organization` as before).
- **Or the title is the link** (KAN-892, the entry's `link_on_title`, the
  editor's Put Link on Title): `fields.title_link` gives the title its
  link and `fields.tag_link` takes the address out of the tag, so
  "budgetbuddy.app | Personal Finance Tracker" prints as written, once,
  clickable. The PDF wraps the title's escaped words in `\href` inside
  the title's marker, so its box (kind `title`, `Box.text` the title) and
  the link's click area match; the tag box covers the organization alone,
  and none prints with no organization. **No `\underline` on a linked
  title**, unlike the tag's and the header's links: an underline is a box,
  which never breaks, and a long title wraps (KAN-807); xdvipdfmx carries
  the link across the break, one click area per line. The Word file makes
  the title's run a hyperlink (`word._linked`, python-docx has no call for
  it). With no link the choice prints nothing. It is false on every entry
  until chosen, so every page is as before, and `sent_resumes.content_hash`
  leaves it out while false, so a sent resume made before it still
  repeats. `tests/test_resume_render.py` reads the link targets and their
  click areas back.
- **Read the PDF in plain mode** (pdfminer `extract_text`, pypdf plain). The
  PDF is untagged, and LaTeX places words rather than writing spaces. pdfminer
  reads the right-hand column (places, dates) as its own block, so the text
  test checks each field alone, never a whole row.

## Tectonic: build and runtime

- **Pinned:** `scripts/fetch_tectonic.py` holds the version (0.17.0) and,
  in `BUILDS`, each system's official release asset and its SHA-256 (Linux
  x86_64 and ARM, macOS Intel and Apple Silicon, Windows x86_64), and
  refuses a download that does not match. Raising the version means new
  assets and digests, read from the GitHub release's own digests.
  The container image runs it in `backend/Dockerfile`, after `uv sync`. It is
  stdlib only because the retired Vercel build ran it as its build command
  (`backend/vercel.json`) before anything was installed; keep it so until
  KAN-296 deletes that file.
- **What it builds:** `backend/vendor/tectonic/` (gitignored): the binary
  (`tectonic`, or `tectonic.exe` on Windows: `binary_name()`), and a package
  cache warmed by compiling `sample.py` (Jake's sample content as a view,
  through the real `jakes.py`) once online (~44 MB). A system with no pinned
  build falls back to a `tectonic` on PATH. Until 2026-11-05 only Linux
  downloaded: a Mac needed `brew install tectonic`, and on Windows every new
  worktree's resumes failed. Run `python3 scripts/fetch_tectonic.py` from
  `backend/` once; `--check` compiles offline from the cache.
  `npm run worktree` copies the primary checkout's folder into a new
  worktree, so it is fetched once per computer, not once per worktree.
- **Warming gets 10 minutes, a render 60 s** (`WARM_TIMEOUT_SECONDS`,
  `COMPILE_TIMEOUT_SECONDS`). The online compile downloads every package,
  and under the render's 60 s it failed CI on a cold cache; a build that
  starts cold (each image build) could fail a deploy the same way.
- **Runtime:** `compile_pdf` uses `vendor/tectonic/tectonic` (`.exe` on
  Windows), else `tectonic` on PATH. A read-only cache (a Vercel Function, now retired,
  wrote only under `/tmp`) is copied to `/tmp` once per process, and a binary that lost its
  execute bit runs from a copy there. Each copy is made under a staging name
  and renamed into place only when finished (`_copy_once`): a Function
  serves several renders at once on threads, and a plain "copy if missing"
  let a second render read a half-copied cache, and a copy that died partway
  failed every render on that instance until it recycled. **In the
  container none of that copying runs**: the Dockerfile gives `vendor/` to
  the user the API runs as, so the binary keeps its execute bit and the
  cache is written in place. Keep that `chown`, or every render pays the
  ~44 MB copy once per instance. No binary or cache raises
  `TectonicUnavailable`, and the endpoint answers 503. There is no fallback
  renderer.
- **Warming also compiles `sample.fonts()`**: a word in every size, shape
  and weight of Jake's preamble. The sample alone missed `\large` upright
  (`lmroman12-regular`), which a section heading selects only at some page
  breaks: Fit to One Page moved "Technical Skills" across one and every
  render of that resume answered 503 offline (KAN-218). After pulling this
  change, run `python3 scripts/fetch_tectonic.py` again (without
  `--check`) so a local cache gets the missing files.
- **Warming compiles the sample and the fonts in each of `FONT_SIZES`**
  (`sample.warm_documents()`, KAN-435). Each size is its own article size
  file and its own optical sizes, and an uncached one fails offline with
  503. A new font size must join `FONT_SIZES` so it warms. After pulling
  this change, run `uv run python scripts/fetch_tectonic.py` from `backend/`.
- **After warming, the script trims the cache** (`trim`, KAN-1061). Every
  compile read two of its files whole: the bundle's index of every file it
  has (134,980 names, 5 MB) and xdvipdfmx's font map, `pdftex.map` (38,046
  fonts, 4.3 MB). The cache holds 366 files and 6 Type 1 fonts, and a
  compile `--only-cached` can read no other, listed or not, so `trim` keeps
  the index lines and the font lines for files the cache holds (368 and 33
  lines). That was about 40% of an edit's CPU on a 1/4 vCPU: 1.5 to 1.6 s
  to about 0.9 s at `docker run --cpus=0.25`, 5 pages 1.7 to 1.0 s, two
  passes 2.4 to 1.7 s (2026-12-11). Lossless: all 16 warm documents and a
  6-page resume compiled to the same PDF bytes and the same `.pos` file
  with the full cache and the trimmed one. **A warm-up deletes both files
  first** (`untrim`), and the online compile downloads them whole again
  (checked with 0.17.0), since a trimmed index would hide a file a new
  font or package needs and the warm-up would fail. Tectonic checks
  neither file against a digest. To get the faster compile in a checkout
  warmed before, run `python3 scripts/fetch_tectonic.py` again. A new
  Tectonic version must be checked again: the index and map formats are
  its bundle's, and `tests/test_fetch_tectonic.py` tests the trim on a
  made-up cache only.
- **Warming covers only what `sample.py` draws.** Latin Modern keeps each
  optical size in its own file, and a package fetches no font until a glyph is
  drawn: in the prototype a `\LARGE` name the warm-up missed failed offline.
  The warm-up goes through `jakes.py`, so it fetches what a real resume uses;
  a template change that adds a size or shape must show up in `sample.py`'s
  render too (GPA and coursework lines are there for that reason).
- **Tests:** `tests/test_resume_render.py` (seam 3: text, page count,
  missing characters, the unchanged content stream, and boxes checked
  against where pdfminer finds each line) and the render route's tests in
  `tests/test_built_resumes.py` skip their Tectonic tests when the cache is
  missing, unless `CI` is set (GitHub sets it; the job runs the
  script first), so in CI they fail instead.
- **Measured:** about 0.3 to 0.5 s a render on an M-series Mac, warm. The
  prototype measured 0.7 s in AWS Lambda's Python image, read-only and
  offline, in a 236 MB bundle (limit 500 MB). The container image rendered
  `sample.py` in 0.8 s, warm, under linux/amd64 emulation on an M-series Mac
  (2026-10-20). With the trimmed cache (KAN-1061) a 1-page edit compiles
  in about 0.1 s on an M-series Mac and 0.9 s in a Linux container held
  to 1/4 CPU, as production's `basic` instance is; before it, production
  took 4 to 6 s an edit, which the 1/4-CPU container does not explain.
  `GET` and `POST .../render` answer the compile's own time as
  `Server-Timing: compile;dur=<ms>` (about 1 ms when `_compiled` had the
  source). `/api/resume-edit` passes an edit's on, so the browser's
  Network panel shows it beside the whole request; a GET's reaches only
  the Next server, which reads it as a server component. The editor's Render Again
  shows the round trip from the browser (KAN-209).

## Still open

- **Why production's compile took 4 to 6 s** (KAN-1061): 3 times the
  1/4-CPU container's. Read the `Server-Timing` of a few edits on
  workitjobs.ai after the trimmed cache deploys: a compile near 1 s puts
  the rest in the network, a compile near 3 s in the instance itself.
- **The edit-to-PDF round trip in production, warm and cold** (KAN-209):
  read it on a phone after a save, as the "resume edit round trip"
  performance measure in Safari's Web Inspector (the phone's bar showed
  "Saved, 412 ms" from KAN-218 until KAN-799).
  The team chose the HTML copy of the page for typing (research option 4)
  as step 1, with this package's PDF still the only output, and is
  considering Typst for step 2 (`docs/live_page.md`, ADR 0002's status).

- **Each PDF download renders again** (about a second of function time).
  A sent resume from a built resume is a snapshot that renders again too
  (KAN-267, `docs/sent_resume.md`); only an upload's file is stored.
- **No Cyrillic or CJK.** The template's font covers accented Latin only.
