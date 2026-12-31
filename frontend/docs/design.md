# Design system

What the two shells look like, how a page sizes itself, which colour means
what, and how the shared components are meant to be used. Read before changing
a shell, a page layout, a colour token or a `ui/` component.

## Design principles

The rules that every screen is checked against. Each rule gives its reason,
its source and the WorkIt token or component that applies it, and a reviewer
can check each one on a screen. The sections after this one hold the details
and the history; where a rule here points to one of them, that section is the
rule. Where the app breaks a rule today, the break is in **Still open** at the
end of this section. Fix the screen, not the rule. These rules are for app
screens; the marketing pages follow `docs/marketing-design-system.md`,
and only the rules that name them (Accessibility, Copy). Four once-open
choices are settled (Settled choices, near the end).

### Legibility

- **Each kind of text has one size.** The same kind of text then looks the
  same on every page (Refactoring UI, "Establish a type scale"). Write the
  token, never a stock size (`text-sm`) or a px value. Each token carries its
  own line height and, where it has one, its weight and tracking.

  | Token | Size | Use it for |
  | --- | --- | --- |
  | `text-caption` | 11px, 600, capitals | A rule label ("OR CONTINUE WITH"). Never a sentence. |
  | `text-meta` | 11px | Meta: a date, a count, a file size, a caption. |
  | `text-note` | 12px | One secondary line: an employer, a pill, a status badge, a group name, a hint or an error under a field. |
  | `text-label` | 13px, medium (450) | Field labels, buttons, links. |
  | `text-body` | 14px | Body copy, typed values, table cells, messages, menu and select rows (shadcn's `text-sm`, bound to it). |
  | `text-subtitle` | 16px, 600 | A block's name: a section's or a card's heading (`SectionHeading`), a job's title, an empty state's title. |
  | `text-title` | 20px, 600 | A dialog's title, a job card's title, a job description's section; the top bar title below md. |
  | `text-heading` | 26px, 700 | A page's name: the top bar title from md, a sub-page's h1. |

  `text-display`, `text-figure` and `text-hero` are for numbers and
  onboarding's question only, never for a heading.
- **Reading text is 12px or larger, and body copy is 14px.** Small text is
  slow to read, and many students read on a laptop at arm's length
  (Butterick, "Point size"). Any sentence, value, hint, error, status or
  group name is `text-note` or larger. 11px (`text-meta`, `text-caption`)
  holds a date, a count or a caption only. A reviewer checks every `p` and
  every `aria-describedby` target in `text-meta`.
- **Reading text holds 4.5:1, and large text, borders that mark a control,
  and icons hold 3:1.** Below these, text is hard to read for low vision
  (WCAG 2.2 SC 1.4.3 and 1.4.11). Large text is 24px, or 18.66px at 700:
  in WorkIt, `text-heading` and `text-title`. Pick the ink by its measured
  ratio:

  | Token | On `panel` (#fff) | On `well` (#f5f5f5) | Allowed for |
  | --- | --- | --- | --- |
  | `ink` #121a28 | 17.44:1 | 16.00:1 | Any text: headings, values. |
  | `ink-muted` #3b3e46 | 10.70:1 | 9.81:1 | Any text: body copy, labels. |
  | `ink-meta` #465266 | 7.90:1 | 7.24:1 | Any text: secondary lines, placeholders; icons that inform. |
  | `ink-faint` #8893a4 | 3.11:1 | 2.85:1 | No text. Marks on white only (a dash, a dot, a resting chevron). |
  | `ink-subtle` #94969d | 2.95:1 | 2.71:1 | No text. A glyph that cannot be used now (WCAG exempts inactive controls). |

  `brand` (6.26:1 on white, 5.75:1 on `app`) and `brand-ink` (7.99:1) may
  carry text. So words use `ink`, `ink-muted`, `ink-meta`, `brand` or
  `brand-ink`, never `ink-faint` or `ink-subtle`, which are for a disabled
  or decorative glyph only. A filled button's text holds 4.5:1 on its fill:
  white goes on `positive-ink`, never on `positive` (2.80:1), and words and
  glyphs on the Scout amber are `ink`, never white (3.19:1).
- **Field edges, rings and chart marks hold 3:1 on white and on grey.**
  A field's edge (`TextField`, `SearchField`) and a ring, a dash or an edge
  that alone marks a state (an empty checkbox or radio, the timeline's
  upcoming ring, the upload dropzone) use `border-control` (#929292),
  and a chart's series colours reach 3:1 on `panel` and on `app` (WCAG 2.2
  SC 1.4.11). `border-control` is 3.11:1 on white and 3.03:1 on `app`,
  so a field keeps its white fill on the ground; it is 2.85:1 on `well`, so
  a field never sits on a `bg-well` fill. A
  card's outer edge is `border-surface` (#d9d9d9, 1.4:1),
  decoration only like a rule inside a card (`border`, `border-subtle`,
  about 1.2:1); neither ever marks a control.
- **A prose block stops at about 68 characters a line.** Past about 75, the
  eye loses the next line (Butterick, "Line length": 45 to 90; Baymard: 50
  to 75). The measure is one token, `--measure-prose` (68ch, Settled
  choices), and a single-column form stops at `--measure-form` (48rem), so
  a one-line field never runs a card's full width. A `ch` cap goes on the
  element whose font size is the text's, or on the text itself: on a 16px
  wrapper over 14px text, 68ch let About the Role run about 107 characters
  a line. Check a new cap by counting characters a line. A table or a list
  of short rows has no measure.
- **Line height comes from the token.** The tokens set 1.2 to 1.45 times
  the size, tighter as the size grows (Butterick: 120 to 145%), so a call
  site sets no
  `leading-*` on token text. A prose block of three or more lines may open
  to `leading-5` on `text-note` or `leading-6` on `text-body`.
- **Four weights, one job each** (400, 450, 600, 700): Type weights, below.

### Hierarchy

- **One h1 per view.** A screen reader lists the page by its headings
  (WCAG 2.2 SC 1.3.1 and 2.4.6; GOV.UK, "Headings"). On a section's page the
  h1 is the top bar title (`(seeker)/bar-title.tsx`); on a page under a
  section (a job, a resume, an application) the page draws its own h1 and the
  bar shows a plain line. A page split into parts by its own menu
  (Application Info) keeps the bar title as the h1 on every part, each
  part's card an h2 (KAN-822). A job or a resume drawn beside its list (the Jobs
  page's Split view) is an h2 under the list's h1. A modal never changes the
  bar title: the bar names the page behind it, and the dialog's title names
  the dialog, as its h2, with its cards' titles as h3. An h1 never
  truncates to nothing: a phone takes a shorter form of it (Home's
  greeting), with the full text as its title.
- **Heading levels go in order.** h2 follows h1 and h3 follows h2, with no
  level skipped, so the outline is true. Pick the level by the outline and
  the size by the role: `SectionHeading`'s `as` changes the level, never the
  size.
- **A section heading is `SectionHeading`, at 600, with a grey glyph**
  (KAN-821). A card's or a section's title draws through
  `ui/section-heading.tsx` (Home's cards through `home/section-header.tsx`,
  which adds the link), never by copying its classes, which drift. It is
  never bold: 700 names a page only (`globals.css`). The job page's
  sections keep their 20px (`text-title`) at the same 600. A glyph beside a
  heading only informs, so it is `ink-meta`, never `brand`.
- **One primary action per view.** Two filled buttons make the student
  choose which one matters (Material 3, "Buttons": one high-emphasis
  action; Refactoring UI, "Not every button needs a background"). A view (a
  page's header, a card, a dialog) has at most one `default` Button; the
  others are `secondary` or text-only. `lg` is for the one main action of a
  page.
- **Rank with size and weight before colour.** Colour alone is a weak and
  noisy signal, and in WorkIt a colour means something (Refactoring UI,
  "Hierarchy is everything"). Make the important text larger or heavier
  first, then step it down through `ink`, `ink-muted` and `ink-meta`. Brand
  violet means "acts" or "is on", never "is important".

### Components

- **Reuse before drawing** (the user's rule): before a screen
  draws a banner, a toolbar control, a group heading or a panel, find the
  one the app already draws for that job and use it; when it lives inside
  one page, move it to `components/` and point both pages at it. A second
  look for the same job is a break, even when it is close. The shared
  parts so far: `ui/notice.tsx` (a notice over a table, below),
  `components/filter-actions.tsx` (Clear, All Filters),
  `components/all-filters-dialog.tsx` (All Filters' panel, the Jobs page's
  too since KAN-823, with `AllFiltersSkeleton` while its options load),
  `components/table-settings.tsx` (Table Settings, Group By),
  `components/table-group.tsx` (a group's heading row),
  `components/fill-page.ts` (a table that scrolls inside itself; every
  table row's fill, `rowFill`, and a frozen cell's, `frozenFill`, so a
  picked row stays purple under the pointer, frozen cell and all; and
  `FROZEN_EDGE`, a frozen column's line in `--color-border-surface`, a
  step darker than the row rules, after Notion's),
  `components/ui/option-row.tsx` (a row that is one way forward: Auto
  Apply's setup, Generate Resume's ways to start),
  `components/ui/or-divider.tsx` (the login card's "Or" rule),
  `components/stat-tile.tsx` (a number with its label and a line under it:
  Home's numbers, Activity's and an application's Open and Days Since;
  `on` sets only its fill, by what it stands on, KAN-828),
  `components/ui/tip.tsx` (a tooltip for any control), `components/side-nav.tsx`
  (a page's menu of its parts: Settings, Application Info, and Experiences,
  whose items carry a count),
  `(seeker)/section-action.tsx` (a card's own action, a bare glyph with a
  tooltip), `components/selection-bar.tsx` (a table's picked rows: the
  row's `PickBox` and the bar of actions over the filters, after
  Notion's: "N selected" in brand ink, then a glyph and word per action,
  then a delete or remove as a glyph alone, with no close button;
  Documents' resumes, Up Next and the Tracker's list), `components/views.tsx`,
  `PAGE_SEARCH`, and `components/sortable-list.tsx` (rows dragged into
  order or moved by the arrow keys: a handle and a drop line; the
  editor's Sections panel and Experiences' Skills dialog, KAN-816). Tailor's resume picker (`ResumeLists`) is the one way
  to pick a resume, in any dialog. A fix to one page table is checked on every other: the
  Tracker, Auto Apply's Up Next and Documents' resumes.
- **Pick a component by its role, never by its look.** A look picked by eye
  drifts from screen to screen (GOV.UK Design System; Material 3). The roles
  are:
  - **A button has four looks and three heights** (`ui/button.tsx`,
    KAN-1138, the user's call): `default` (filled) for the one main action,
    `secondary` (bordered) for any other, `ghost` (grey text) for a small
    action, `destructive` (red) for a delete, drawn by `ConfirmButtons`,
    so one job never wears several looks. The names left out fail the type check, so
    a new look is a change to this rule, never one screen's. A link in
    running text is `TextLink`, the only violet words that act. Sizes: "A
    button is 36px", below.
  - **Which button look, by what it does and where it sits**: **filled** (`default`) for the one main
    action of a view or dialog, at most one in sight; **bordered**
    (`secondary`) for an action that starts something new or opens a flow,
    standing on its own in a toolbar, at a section heading's end, in a
    card or a dialog's footer (Add Jobs, Upload Resume, Create Event,
    Write Answers, Cancel); **text** (`ghost`, always grey) for an action on
    what is already shown (View, Show, Hide, Clear All, Remove All, Skip,
    See More), in a heading line, a sentence or a row; **glyph**
    (`IconButton`) for a repeated per-item action with a known icon (Save,
    ⋯).
  - **An icon-only control shows a tooltip unless its glyph is read on
    sight** (the user's rule). No tooltip, `tooltip={false}` on an `IconButton` and no
    `Tip`, for: Close (×) and a chip's remove, Back, the bell, the account
    photo, the menu's open and close, ⋯, Undo and Redo, Zoom In and Out,
    Send and Dictate, Download, Rename, Remove and Delete, a Previous or
    Next arrow, a drag handle, the split button's arrow, and a job card's
    Save. A tooltip stays where the glyph alone could mean two things: the
    Cards and Split view toggle, All Filters, the editor's panel buttons
    and folded tools, Make Primary, Select By, column and table settings,
    Not Interested, Ask Scout, and every "Coming Soon" button (its tooltip
    is the only thing that says why it does nothing; `IconButton` keeps it
    even with `tooltip={false}`). A disabled Send keeps one to say why.
    Tooltips on everything flicker across rows of close icons. **Tooltips
    open after 600ms** (`TooltipProvider` in `shadcn/tooltip.tsx`, Base
    UI's own default), so a pass over a row or a scroll opens none; once one is
    open, the next opens at once (the provider's group). The `aria-label`
    stays on every icon-only control either way. A `title` alone is not
    a tooltip (it shows late and never to touch or a keyboard). **A table row holds no bordered or filled
    button and no dashed pill**: its actions are text buttons, glyphs or a
    stage's pill menu, so every row stays one height and one weight.
  - A button acts and a chip is a choice made in place: "A button is a
    rounded rectangle; a pill is a chip", below. A filter over a page's
    items is a `FieldFacet` dropdown. A choice of one among a few is a
    segmented control.
  - **One card per surface.** On a seeker page a surface is `ui/card.tsx`:
    white (`bg-panel`), `rounded-card`, the subtle border and
    `shadow-panel`, with one title style (600). A tinted block (Home's stat
    tile) is the same card with a tone, and a link that looks like a card
    is the card's link form, never a hand-built one. A card on a white
    panel takes `elevated={false}`. Inside a card, group with space or a
    hairline, not a second card (Refactoring UI, "Use fewer borders"). A
    marketing page's card is `.surface-card` or `.glass-card`
    (`frontend/CLAUDE.md`), and an auth page's is the one `AuthCard`.
  - An icon's colour says its job: clickable is `ink`, informing is
    `ink-meta`, `brand` only when on or selected ("An icon's colour says
    its job", below). The rule has no exception for brand marks beside
    labels (Settled choices).
  - A form's buttons follow the form button placement rule, and a disabled
    control takes the grey disabled fill (KAN-550, Components, below).
- **Controls come from `ui/`.** A field, a radio, a checkbox, a pill and a
  tile come from their `ui/` part, at the part's sizes: `TextField`,
  `TextAreaField`, `SelectField`, `DateField`, CheckRow and the radio row,
  `Chip`, `Badge`. No screen builds one by hand from raw classes, and no
  field opens the browser's own picker, months included ("No field opens
  the browser's own picker", below). One toolbar uses one height (`sm` and
  `icon-sm`, 36px), and a button label never wraps. An exception is named
  here, or it is a break.
- **Every control has all its states.** A missing state reads as broken
  (Material 3, "States"; NN/g, "Visibility of system status"). A reviewer
  checks each one:
  - Hover: a fill or colour change (`hover:bg-hover`, or ink to brand).
  - Focus-visible: the solid `--color-brand-ring` ring (Accessibility, next).
  - Active: the press in `docs/motion.md` (98% for a button).
  - Disabled: the grey disabled fill; where it can, a line or a tooltip
    says why (Scout's Send stays `aria-disabled` so its tooltip shows).
  - Loading: the control keeps its width, shows that it is busy and takes no
    second click.
  - Empty: `ui/empty-state.tsx`, a title that names what will fill the space
    and an action where there is one.
  - Error: a failed load is `LoadFailed` (`EmptyState` with Try Again); a
    field error is `danger` text under the field, with `aria-invalid` and
    `aria-describedby`. A toast never carries an error that a form can show
    beside its field. Where each kind goes: "An error shows where the
    student acted", below.
- **Every route group has `loading.tsx`, `error.tsx` and `not-found.tsx`.**
  A route with none shows nothing while it reads, and a failure falls to
  the root's page, out of its shell. A child page whose shape differs from
  its parent's gets its own `loading.tsx`, since a parent's covers its
  children. A card that reads its own data draws skeleton lines under its
  heading until it lands, so nothing pops in and moves the page. Settings'
  modal is the named exception (`frontend/CLAUDE.md`: a `loading.tsx` under
  `@modal` drew a second modal).
- **A skeleton shows no real text.** One finished line among the bars reads
  as the only thing done: "A skeleton shows no text the page replaces"
  (`frontend/CLAUDE.md`). Skeletons are `bg-ink/6` at the
  height of what replaces them, and copy the real layout: a list loads as
  skeleton rows, never as a "Loading…" line. A dialog that reads its
  content draws the content's frame as a bar (View Resume's page).
- **An error shows where the student acted** (KAN-819). The eye stays on
  the control just used, so an error far from it goes unseen: Tailor's
  "Tailor can't reach WorkIt's AI right now" sat at the foot of a page of
  resumes while Next was in the bar at the top. Each kind has one place:
  - **A read that failed** is `LoadFailed` (`ui/load-failed.tsx`) in the
    place of what did not load: a page's content area, or inside the card,
    tile or dialog whose part failed (`compact`: no card of its own, a
    smaller glyph, a 14px title under the card's own heading). Its title
    names what did not load ("Your Answers Aren't Loading Right Now"), its
    line says to try again in a few minutes, and it always has **Try
    Again**: never "Refresh the page" with no button, a grey line or a
    banner. Try Again reads the page again on the server
    (`router.refresh()`), or runs the part's own read in the browser
    (`onRetry`), and reads "Loading…" while it works. The pages built
    before it (Resumes, Experiences, Cover Letters, the job feed, the
    editor, an uploaded resume, Tailor's page) draw the same card with Try
    Again as a link that reloads the page.
  - **A field's error** sits under its field (Components, "A field's error
    sits under its field").
  - **A button's error** (a run, a read or a write the button started) sits
    under or beside that button, `danger` text in a `role="alert"` region:
    Tailor's Next and Tailor Resume show theirs in the step bar under the
    button (`TailorBar`'s `error`).
  - **A form's error that is no one field's** (the API's answer) sits at
    the form's foot, above its buttons; a wizard's above its footer.
  - **A toast** carries a write's result the page does not show by itself,
    or an error with nothing left on screen to sit beside (the row a
    refresh removed), with Retry or Undo where it applies. Never an error a
    field, a button or a card can show.
- **A picker's "no matches" line is `NoMatches`** (`ui/no-matches.tsx`,
  KAN-819): 14px in the meta grey, 12px above and below, `role="status"`,
  when a picker's search or filters leave no row (the resume pickers, Pick
  an Application, the editor's Experiences picker). A page or list with nothing at all to show is an `EmptyState`.
- **Every write asks first or offers Undo** (KAN-818). A
  student who slips must be able to recover (NN/g, "Preventing user
  errors"; GOV.UK, "Warning text"). A delete of the student's own content
  asks first, answered by `ConfirmButtons` (Keep It, then the red act,
  "A question before a delete", below), or acts at once with Undo in its
  toast (`useToast().show({ action })`, as Up Next's Remove does). A
  result the page does not show by itself is a toast, with Retry where it
  failed. A field error sits under its field, and the submit moves focus
  to the first bad field.
- **A one-click write acts at once and offers Undo; a write that Undo
  cannot reverse asks first** (KAN-818). A toggle, a menu row, a field
  that saves on its pick (Apply By) and a Remove do not ask. Each says
  what it did in a toast, and the toast's Undo writes the old value back
  (a job goes back in the queue). Where nothing can write it back (a
  removed photo, a removed answer, a deleted file), the write waits for
  the toast to close (`onClose`), so Undo is the write never sent
  (the toasts' rule, under Components). Marking a job applied asks first, from every place
  that offers it: it opens Did You Apply? (`ApplyDialog`), which also
  asks which resume went. A form's Save is its own question: the student
  read the fields and pressed it. One action has one name on every
  screen, in its button, menu row, hover and toast: Remove From Queue,
  I Already Applied, and Remove (not Delete) for one item that a toast
  can bring back.
- **No inert or orphan UI.** A control that does nothing reads as broken.
  A control that cannot act now is disabled and says why, in a visible
  line or a tooltip (never `title` alone, which touch and keyboard never
  see); a control with no feature behind it yet is hidden. Every route has
  a link in from at least one screen before it merges, and `screens.md`
  names it. A control that shows on hover also shows at rest where touch
  can reach it.

### Design kit and tokens

- **No raw value where a token exists.** A hand-typed value cannot move
  when the token moves (Material 3, "Design tokens"). Colours are
  `--color-*`, type is the `text-*` tokens, radii are `rounded-control`,
  `rounded-card` and `rounded-shell`, shadows are `shadow-panel`,
  `shadow-lift` and `shadow-tile`, and spacing is Tailwind's 4px steps. No
  hex, no px and no arbitrary Tailwind value (`text-[13px]`, `p-[18px]`) in a
  screen. Other companies' brand marks (`components/icons.tsx`) and data that
  is itself a colour (a resume's print colours) are not tokens.
- **A kind of text that several screens draw has a role** (KAN-927).
  `components/ui/text-roles.ts` names it once (`TEXT.tableCell`,
  `TEXT.columnHeader`), a screen imports the role and never copies its
  classes, and `/design-kit/type` draws every role with its size, line
  height, weight and colour read from the stylesheet. A role a `ui/` part
  owns (a button's label, a field's label, a section heading) stays in that
  part, and the kit draws the part itself. The tables had copied their
  header and cell classes into seven places, so a size change meant seven
  edits. Where a role's value differs from the Legibility table, the kit
  flags it and Still open lists it until the size decision lands.
- **A shadcn piece with a WorkIt wrapper goes through the wrapper.** The
  wrapper holds WorkIt's sizes and labels: `Button`, `Badge`, `Card`,
  `TextField` and `SearchField` (not `Input`), `SelectField` (not `Select`),
  `text-area-field.tsx` (not `Textarea`), `SegmentedToggle` (not
  `ToggleGroup`), `DateField` (not `Calendar`). Import from
  `components/shadcn` only a primitive WorkIt has not wrapped: a dialog, a
  menu, a popover, a tooltip, a sheet, a table, a checkbox, a switch, a
  skeleton.
- **A new pattern gets its design kit page in the same change.** A pattern
  that only lives in one screen gets copied by eye. A new token or shared
  component gets its row on `/design-kit` (`design-kit/data.ts`); a new kind
  of pattern gets a section there (`SECTIONS`). A kit page shows every
  state of its part (rest, hover, focus-visible, disabled, loading), and its
  words say what this document says.
- **The layout values are tokens too.** A page is `max-w-dashboard` with
  one top padding (`py-6`), never `max-w-app`. Prose is `--measure-prose`
  and a form `--measure-form`, never `max-w-[68ch]` or another arbitrary
  width. A list or table in a dialog is `--spacing-scroll-box`; a list in
  a tile on a page shows a fixed number of rows and See More (KAN-828).
  The second arbitrary value of one kind is a new token.

### Layout and spacing

- **Space is on a 4px grid.** Even steps make the rhythm read as one system
  (Material 3, "Layout": 4dp grid). Use Tailwind's whole steps: `1` (4px),
  `2`, `3`, `4`, `5`, `6`, `8`, `10`, `12`. A half step (`0.5`, `1.5`,
  `2.5`, `3.5`) only centres content inside a control.
- **White ground, white cards, soft edges, dark field edges.** The page
  is `bg-app` (#ffffff, KAN-1107), and every surface on it is `bg-panel`
  with a `border-surface` edge (#d9d9d9), lighter than the `border-control`
  edge its fields have: "The seeker pages stand on a white ground"
  (`frontend/CLAUDE.md`). A field on the
  ground is white with a `border-control` edge, a panel at a card's edge (the
  match rail) is white with an #e8e8e8 rule, and a grey fill (`bg-well`,
  `bg-ink/5`, never `bg-app`) sits only inside a white surface, away from
  its edge. A sticky bar on the ground is `bg-app`.
- **Every seeker page has one frame.** Pages then start at the same left
  edge beside the rail. The frame is `SEEKER_GUTTER` (16px, 24px from sm,
  32px from lg), `max-w-dashboard` (no cap since KAN-1069: the page fills
  the width beside the rail) and 24px under the bar (`py-6`), its groups
  24px apart (`gap-6`). **The top bar takes the same gutter**, so its title
  starts on the page's left edge and the account's name ends on its right
  edge at every width and zoom. A
  page's `loading.tsx` uses the same width, or the frame jumps as the page
  lands (KAN-821). A page
  breaks on its own width (`@container/main`, `@3xl/main:`), never the
  window's (`md:`).
- **Space shows what belongs together.** More space between groups than
  inside them (Gestalt proximity; Refactoring UI, "Start with too much white
  space"). Cards in a group sit 16px apart (`gap-4`, Settled choices) on
  every seeker page; groups of cards and sections sit 24px apart (`gap-6`);
  items inside a card sit 8 to 12px apart.
- **Everything starts on a shared left edge.** A ragged left edge reads as
  a mistake (Refactoring UI). Cards, the filter row and the page's content
  start at the gutter; content in a card starts at the card's padding. An
  indent shows nesting and nothing else.
- **A page's header row has a fixed order.** The student then finds the
  same control in the same place on every page. The title is in the top bar.
  Under it: the search on its own row where the page has one, then the
  filters at the left, and the view switcher (a segmented control, where
  the page has more than one view) and the
  page's actions at the right. Narrow, the row wraps, filters first. The
  Applications Tracker is the model.
- **One name and one glyph per view** (`components/views.tsx`, the user's
  rule): List View (rows, one item a line), Card View (wide
  cards, one a row), Grid View (small cards, several a row) and Split View
  (a list beside the open item, the Jobs page's). A view switch builds its
  options there, whatever its page calls its items; the same layout never
  gets a second name or glyph. A layout none of them is joins that file
  first. Only the Tracker has a switch today (List and Card): the Jobs
  page's Card View (`CARD_VIEW_LIVE`) and Documents' Grid View
  (`GRID_VIEW_LIVE`) are archived.
- **Check each screen at 375, 768, 1024 and 1440px, with no sideways
  scroll.** Students use phones, tablets and laptops, and WCAG 2.2 SC 1.4.10
  asks for no two-way scroll down to 320px. Only a wide table scrolls
  sideways, inside its own box (the Applications Tracker).
- **Narrow widths keep what the student needs.** 375 and 1024 are the
  widths that fail most, so check those two first. At a narrow width:
  - a filter pick stays visible: a facet folded into All Filters puts its
    count on that button and in its name;
  - a table that scrolls sideways keeps its action column in view (sticky
    at the right, with an edge shadow), and its low-priority columns fold
    into the first cell below `@3xl/main`;
  - a row's name keeps at least half the row: a badge moves to the date
    line, and more than two icon actions go into a More menu below `@sm`;
  - the phone keeps the desktop's one primary action (Finish, Download,
    Apply Now) and the bar's bell;
  - a `fixed` layer (a phone bar, a sheet, a toast) renders in a portal to
    `body`, since `@container/main` is its containing block.

### Accessibility

- **Focus is always visible.** A keyboard user must see where they are
  (WCAG 2.2 SC 2.4.7 and 2.4.11). Every control draws the solid
  `--color-brand-ring` ring on `focus-visible` (6.26:1 on white, 5.75:1 on
  `app`); `outline-none` never comes without a ring. **It is 2px on every
  control**: a field's border turns brand with a 1px ring on it,
  one 2px edge (`FIELD_CONTROL`, the search field); a button, an icon button,
  a check box and a switch take a 2px ring (`globals.css` sets the vendored
  check box's and switch's), and a slider's thumb a 2px ring 2px off its
  brand edge (`globals.css` too: the focus is on the range input inside it).
  A field shows focus on every click, so a thicker ring there reads as a
  heavy purple frame. A sticky bar never
  covers a focused control (`scroll-mt-*`).
- **Every control has a name.** A screen reader reads the name, and a
  placeholder goes away while the student types (WCAG 2.2 SC 1.3.1, 2.5.3
  and 4.1.2; Luke Wroblewski, "Web Form Design"; NN/g, "Placeholders in form
  fields are harmful"). A field has a visible label (`TextField` and
  `SelectField` require one; `hideLabel` only where a visible heading names
  it), and an icon-only button is `IconButton`, whose `label` is required.
- **Targets are 24px or more, and 44px on touch.** Small targets cause
  missed taps (WCAG 2.2 SC 2.5.8: 24 by 24px; Apple HIG: 44pt; Material 3:
  48dp). The `ui/` part sets the hit area, never the call site: a small
  glyph widens its target with an `::after`, as `IconButton` and the
  `inline` Button do, never by a larger box, so the desktop look stays.
  Under `pointer: coarse`, each target is 44px; a link alone on its row is
  a target, and only a link inside a sentence may be shorter.
- **Keyboard order follows reading order.** Tab must go where the eye goes
  (WCAG 2.2 SC 2.1.1 and 2.4.3). No positive `tabindex`. A group of options
  is one tab stop with arrow keys (`SegmentedToggle`, menus). Esc closes a
  dialog or a menu, and focus goes back to what opened it.
- **A control that takes itself away hands its focus on** (KAN-1162). A
  deleted row's trash, Remove All or a toast's Undo leaves the page as it is
  pressed. The browser then drops the focus on the page's body, so the next
  Tab starts at the top and a screen reader says nothing. A part of a page
  whose controls can go takes `useKeepFocus` (`src/lib/keep-focus.ts`),
  `tabIndex={-1}`, `outline-none` and a name: the focus goes to the nearest
  control before the lost one, or to the part itself. The toast gives it
  back to where it came from.
- **A focus ring moves with the focus, never alone.** The calendar drew the
  ring on the day the arrow keys reached and left the focus on the first
  one, so Enter picked the wrong day: a vendored part's `ref` was made and
  never attached. After `shadcn add calendar`, move by arrow keys, press
  Enter and read the picked day.
- **Colour is never the only signal.** About 1 in 12 men see some colours
  as alike (WCAG 2.2 SC 1.4.1). A stage carries its glyph as well as its
  colour; a match score carries its number; a link in running text is
  underlined.
- **Marketing pages have a skip link; a pause control is still open.** A
  "Skip to Content" link is the first stop (WCAG 2.2 SC 2.4.1, level A).
  The looping animations need a pause (SC 2.2.2, level A), and there is
  none yet (`frontend/CLAUDE.md`, "There is no Pause Animations button").
  They ship no placeholder
  art: a visual column with no art yet is dropped.

### Dialogs

- **A dialog is one clean sheet** (KAN-1138, the user's call): one white
  surface: no grey band behind the buttons, no rule under the
  header or over the foot, no box around a list and no rules between its
  rows. The space is `--dialog-pad` on every side, 24px and 16px below
  sm (`shared-ui/base.css`), the corners `rounded-shell` (20px), the
  shadow `--shadow-dialog`, whose first layer is its only edge, and the
  dim behind it 32% ink.
  - **A line shows only while content runs past that edge**
    (`ScrollEdges`, `shared-ui/scroll-edges.tsx`): under the header once
    something has scrolled away, over the buttons while more is below.
    `DialogBody` has it; a list with a scroll box of its own is wrapped in
    it. With no buttons under it, the list runs to the sheet's foot and has
    no line there (`TO_FOOT`, `FOOT_ROOM`).
  - **A row in a dialog is flat** (`components/dialog-rows.ts`): only the
    picked row has a fill, `brand-tint`, and the row under the pointer the
    hover grey, each rounded and 12px wider than the content on both sides,
    so the words line up with the title. A dialog's table takes `tableRow`
    and `TABLE_HEAD_ROW`, with `STICKY_HEAD` on its header, or the
    table's own rule comes back.
  - **The title and the Close are in one place in every dialog**: the
    title 24px in, the Close level with it. A count goes under the title
    ("2 jobs"), and a section's icon sits left of both.
  - **Groups are set apart by space** (`gap-6`), not by rules. A sticky
    Save bar inside Settings keeps its rule: it floats over the fields.
- **Never a dialog over a dialog.** A second layer reads as a page laid
  over a page (KAN-429). A pick or a form that opens from a dialog is a
  step of that dialog, with a Back arrow beside its title ("Never a dialog
  over a dialog", below). Only a one-line confirm may open over a dialog.
- **A dialog keeps a 16px margin at every width**, and its scrolling part
  keeps `scrollbar-gutter: stable`, so its width never jumps when a
  scrollbar shows. One exception: the experience bank's section list and
  entry form fill a phone's screen below sm (`BankDialog`, KAN-740), since
  a form of up to thirteen fields in a box 16px in from each edge showed a
  few fields at a time.
- **A dialog keeps its header and its buttons in view**: only the middle,
  `DialogBody`, scrolls (KAN-820, "A dialog's middle scrolls", below).
- **No backdrop blurs; a dialog's and a panel's backdrop dims the page**
  (KAN-563, "A panel from the right floats", below): a dialog's at 32% ink
  since KAN-1138, a panel's lighter, since the page stays in use beside it. The one
  stronger dim: a dialog that leads the student through steps over a busy
  page (Tailor's Your Resume Is Ready) sets `data-backdrop="strong"` on its
  `DialogContent` for a 55% ink dim (`globals.css`), so the page behind
  stops competing with the steps. It does not blur either.
- **A dialog of steps makes the next step its primary**, and moves the
  primary and focus on as each step is done (Your Resume Is Ready's
  Download PDF, then Open the Application).
- **A dialog's buttons sit right, the primary last**, and its close
  button is `ink`, with a 44px target on touch. Its field errors follow
  the form rule: under the field, with focus on the first bad one.

### Copy

- **Title Case for names, sentence case for sentences**: Conventions in
  `frontend/CLAUDE.md`, which lists what takes which.
- **Plain words.** Students scan; they do not read every word (NN/g, "How
  users read on the web"; GOV.UK, "Writing for user interfaces"). A button
  names its action with a verb ("Save Entry", never "OK" or "Submit";
  the duplicate resume's dialog says Make a Copy and Close, KAN-817). An
  error says what went wrong and what to do next. Put the key word first.
  Use the job terms from the root `CLAUDE.md` (a hiring system, never an
  ATS) and one name for one thing on every screen.
- **One meaning per label.** Two fields on one flow never share a title, a
  label says "Optional" once per step when every field is optional, and an
  exit names what it does ("Skip" moves one step; "Skip Setup" leaves).
  **A form with a required field marks one way**: a red * on each required
  one (`RequiredMark`) and nothing on the rest, never "Optional" beside a *
  (KAN-829). **The auth screens mark nothing** (KAN-1126, the user's call):
  every field there is required, so the * told nobody anything. Pass
  `requiredMark={false}` to `<TextField>` and keep `required`. The hidden
  company sign-up (KAN-239) has optional fields, so it keeps its marks.
  On the Jobs screens a posting is a "job" or "job posting", never a
  "role", tooltips and counts included. Labels are Title Case, tooltips
  too, in US spelling. A public page that looks like the app (a marketing
  card, a coming-soon page) follows the same copy rules.
- **Say only what stays true** (KAN-826). Never list by hand what a
  feature covers: Add Jobs said "It fills Greenhouse jobs only, for now"
  after Auto Apply filled 13 hiring systems; let each row say whether it
  can, from the API. Name a page only while it is live (`CALENDAR_LIVE`,
  `INBOX_LIVE`), and count in the right number ("Your 1 Best Match
  Today", never "1 Best Matches").

### Settled choices

Four choices settled with the user (KAN-565). Other rules here follow them;
change one only with the user.

- **Cards in a group are 16px apart** (`gap-4`), not 20px: the existing
  spacing rule, Home's gap, and a step of the 4px grid that matches the
  `gap-6` between groups.
- **The prose measure is 68ch**, as `--measure-prose`, with
  `--measure-form` at 48rem (`max-w-3xl`'s width) for a single-column form.
  68ch sits inside Baymard's 50 to 75.
- **A wizard footer is a third kind of form** (Components, "A form's
  buttons sit by what kind of form it is"): Back on the left, the one
  forward button on the right.
- **The icon colour rule has no Experiences exception.** A glyph beside a
  label only informs, so it is `ink-meta`; `brand` stays for on or
  selected. The Experiences page's group marks (Colour, below) move to
  `ink-meta` with the rest.

### Still open

Breaks found on 2026-11-02, while these rules were written. The design
audits (`design-audit/`, one report per area) add to this list.

- `ui/choice-tile.tsx` keeps off-grid values (`size-4.5`, `rounded-[5px]`).
- `ink-faint` carries words: the Calendar's Month prints the days outside
  the month in it (`calendar/month.tsx`). It needs `ink-meta`.
- `ink-subtle` (2.95:1, under 3:1) on a glyph that informs: the company
  range picker's chevron. The icon rule makes it `ink-meta`. (The stat
  tile's grey glyph went with KAN-828: a tile's glyph is in its chip.)
- Text under 11px: the score in onboarding's showcase ring is `text-[10px]`
  (`onboarding/applicant/showcase.tsx`).
- `text-area-field.tsx` prints its hint, which can be a sentence, at
  `text-meta` (11px); it moves to `text-note`. `--text-meta`'s comment in
  `globals.css` still names helper copy.
- Disabled controls on `main` still fade to `opacity-50` (Button, Chip,
  IconButton, the fields) until KAN-550's grey disabled fill reaches them.
- Touch targets under 44px below md: an `sm` Button and a Chip are 36px, a
  `quiet` IconButton's target is 32px, and the Calendar's day buttons are
  24px.
- A wrapper skipped: the company table imports shadcn's `Input`.
- Off the grid: `Card`'s `md` padding is 18px (`p-4.5`), as measured from
  the mockup.
- No token for the measures yet: `--measure-prose` (68ch) and
  `--measure-form` (48rem) are settled but not in `globals.css`. About the
  Role, the company tab and Written Answers each write `max-w-[68ch]`, and
  About the Role's sits on a 16px wrapper over 14px text.

Found by the design audit of 2026-11-03. Its tickets sit under Epic
KAN-553 (KAN-554 to KAN-582), and each one removes its line here when it
lands. These have no ticket of their own yet:

- Up Next's Resume cell is a hand-built bordered pill that acts, and the
  row's status is a hand-built text button (`auto-apply/queue-table.tsx`).
  The Resume cell becomes a `secondary` `Button` and the status a `ghost`
  one: no pill that acts is added to the exceptions.
- The design kit still says what these rules replace, until KAN-564 and
  KAN-555 correct it: `--text-meta` is "Dates, file meta, helper copy"
  and `--color-ink-subtle` is "stat tiles, a picker's chevron"
  (`design-kit/data.ts`), `Chip size="lg"` is "onboarding's answers"
  (`design-kit/buttons/page.tsx`), and the Home tiles have "no outline".
- Text roles that differ from the Legibility table, found by the type
  inventory of 2026-11-20 (KAN-927) and flagged on `/design-kit/type`; the
  size decision settles each one, by moving the role or this table. Every
  seeker table's cells are `text-note` (12px), not `text-body`, while the
  company's tables draw 14px; a row's name is 13px at 600 for a job and at
  450 for a resume, a letter or a company row; a group name is 13px at
  600, not `text-note`; a date or count is 12px in a table and 11px
  elsewhere;
  the small segmented control is 12px beside 13px buttons and chips; a
  `TextLink` draws no underline; the match score is `text-heading` at 700.
  Only the tables' headers and cells import their roles so far: a row's
  name, a hint, an error and a secondary line are still copied as classes,
  and move to `TEXT` with the size decision.

## The two shells

The two shells are separate layouts on purpose, and they no longer look
alike. The seeker shell is flat: the section panel flush with the window's
left edge and running the full height with the logo in its header, the top
bar along the top beside it, and the page under the bar, ruled apart by
`--color-border-subtle` hairlines. The panel, the bar and the page are white
(KAN-1107): a near-white page read as a dirty grey beside white cards; a
card stands on its `border-surface` edge. The panel's header and the bar
are both 64px with their bottom rule, so the two rules run as one line.
**Keep it flat**: no gaps, no rounded or shadowed shell panels, since
floating panels wasted room and read as three separate containers. Scout's
panel docks at the right the same way, with a left rule. The panel is the
rail (below). The company shell is still docked: a full-width bar with the
lavender corner cell (`components/sidebar-brand.tsx`, company only now; the
mark alone below md) over a full-bleed panel. `app-sidebar.tsx` draws both, as `variant="rail"` or
the default `docked`. Their other shared parts (the bell, the account menu,
the search field) are in `src/components`. The company bar's search is a GET
`next/form` to `/company/applicants`. **The seeker bar has no search: it holds
the page's title** (`(seeker)/bar-title.tsx`). Job search lives on the Jobs
page and /search (`(seeker)/search/job-search.tsx`). Pages add no heading or
description of their own under the bar, which gives every page about 60px. The bar
title is the view's one h1; a job beside the list (the split view) is an h2
under it, and a modal never changes it (KAN-560). The field is
`(seeker)/search/query-field.tsx`, a client component that shows `?q` while on
/search, because the split frame is drawn by a layout, which never receives
searchParams.

**The company shell follows the seeker's page decisions** (KAN-582): the
width, the bar title and the ground. Its pages take `max-w-dashboard` (no
cap) inside the seeker's gutter (`company/frame.ts`, `COMPANY_PAGE`, which
reads `SEEKER_GUTTER`), so they start at the page's left edge beside the
panel, with no empty centred margins. The bar holds the
page's title (`company/bar-title.tsx`, the seeker's `BAR_TITLE`), on the
left, with the applicant search after it, and no company page draws a heading
or description of its own; a page under a section (a job, the editor, an
applicant) keeps its own h1, as on the seeker side. The page stands on the
white ground, its sections in white cards. What still differs, until the user
decides: the company panel docks, pins and opens on hover where the seeker's
is a fixed rail, and the bar keeps its lavender corner cell and its applicant
search.

Seeker pages break on the width they actually get, not the window's: the
shell renders them inside `@container/main`. A layout that splits into
columns uses `@3xl/main:` and friends, and a card that rearranges itself
(the job card) is its own `@container`. A container is a containing block,
so a `fixed` layer inside a page is fixed to the page area, not the window:
a layer that covers the window renders in a portal to `<body>`, or it sits
offset (KAN-574). Scout's panel takes room beside the
page when open, and the page fits itself to what is left. **The panel never
changes the page's width**: it is a fixed rail. One exception: below xl
the resume editor's panel (Format Options, Sections, Experiences, Cut From
Resume, its assistant) floats over the page instead (`ScoutTakeover`'s
`float`, KAN-576), as Tailor's review's column does below `@6xl/main`,
since there the page is the work: docked at 1024, the resume drew 414px
wide with about 4px text. Applications has no
width cap (KAN-256): its list is a table that scrolls sideways, so more
width only shows more columns. **Every other seeker page takes
`max-w-dashboard`, which is no cap** (KAN-1069), so all of them start at
the same left edge beside the rail and fill the width, as Jobright's pages
do, and the top bar's title and account line up with the page's edges; a
capped, centred page grew empty margins on a wide screen. A block of prose
keeps a readable measure, since text past about 90 characters a line is
hard to follow: a wider page never means longer lines of text. **The rule
for a page's width**: a posting's own page, which reads one posting, takes
a 1008px column (`max-w-feed`, 944px of content), started at the page's
left edge under the bar's title, its spare room on the right (centred, it
stood far right of the title on a wide screen). The Jobs page's Cards view and /search's fill the
page, and from 102rem of page stop at 80rem beside a 21rem right column
(KAN-1132, `jobs/feed-columns.tsx`): wider than about 1280px a card only
spreads its parts apart, and the column fills the room a cap alone would
leave bare. Every other seeker page is a workspace of tables, grids or
columns (Home, Tracker, one application, Auto Apply, Resumes & Letters,
Experiences, Tailor) and takes `max-w-dashboard`. **A job's page is
one white panel**
(`JobPanel`, after Jobright's): the header beside the match tile, then
Key Requirements and About the Role as sections of the same panel, ruled
apart, at its whole width (about 95 characters at 16px): as three cards it
left an empty column down the right and read as pieces placed one after
another.
**A `ch` cap goes on the element that has the text's own size** (KAN-569):
`ch` is read from that element's font, and About the Role's 68ch sat on a
16px wrapper over 14px text, so its lines ran about 107 characters. Inter
draws "0", which `ch` measures, at 0.64em, wider than its average letter (0.47em): at 14px a
68ch cap prints about 92 characters a line and 75ch about 102 (measured on
a job description's sentence). Measure a new cap in characters a line (45
to 75). On Applications and
the Calendar the segmented control sits at the top right of the header
wherever it fits beside the title, the title wrapping first (below
`@3xl/main` the Calendar puts it at the start of its second row, KAN-578); Home's range
switch sits at the top right of the page, beside the greeting, and wraps
under it where the page is narrow.
Pages render a
`<div>`, not a `<main>` — shadcn's `SidebarInset` already is the `<main>`.

The seeker bar shows the signed-in account's real photo, with the full name
and email beside it from lg, at 40px like the bar's bare ink bell
(`(seeker)/bar.ts`); it reads `getCurrentAccount()` in
`lib/session.ts`, cached per render. The whole block is the trigger of
`components/account-menu.tsx`, passed in as its `children`, and opens
Settings and Sign Out (with the account header only below lg, where the
block shows just the photo). Help joins them once its page has guides
(`HELP_LIVE`, KAN-826). **No divider between its rows** (KAN-1161): one
above Sign Out cut a two-row menu in half. The
one rule left is under the account header, between who you are and what you
can click. Its rows are 32px, as every menu's, and from lg the
menu is as wide as the block that opens it. The bar holds no counts or
nudges (a new-roles pill was a distraction). The greeting is Home's
heading. The resume nudge is the Jobs page's bank prompt
(`(seeker)/jobs/bank-prompt.tsx`). Only messages backed by real data belong in
the bar — deadlines go first once the tracker has a backend, and not before.
The seeker panel holds only the search (Home, Jobs, Auto Apply,
Application Tracker, Experiences, Resumes & Letters (KAN-766), then Inbox and
Calendar while they are live: the tools for applying, then what comes back,
KAN-426; both are hidden for now, KAN-428 and `CALENDAR_LIVE`), with no caption over it. Settings and Sign Out (and Help, hidden
until its page has guides), once its General group, live in the bar's account menu and nowhere else. The
seeker layout redirects to /login when `getSessionUser()` finds no session,
so the shell never draws a signed-out state and the bar's account block is
always filled (from the session's email if /auth/me is down). The company panel keeps
Settings alone in its footer, and its account menu holds only the account
header and Sign Out. The company bar's Sign Out
is real, but its name is still hard-coded in `company/layout.tsx`.


**The seeker panel is a rail that is always open**: 88px,
each section an icon over its name, after Jobright's and LinkedIn's
navigation, so it never covers the page and never moves it. Each section has
one name, short enough for the 72px tile in at most two lines
(Application Tracker, Resumes), and the phone's sheet shows the same one,
never a second set of names. Page titles,
the bar's title and Back links use the same names. The rail's icons draw a
lighter line than the app's other icons (about 1.7px against 2px), which
read heavy at 24px. The logo is the mark alone, in a 64px header. **From xl
(1280px windows) it is a 224px panel** (KAN-1133, so a 13" or 14" MacBook
shows it): rows of a 20px icon beside
the whole name, the full logo, and the Auto Apply count at its row's end. The
88px rail is only for a window made narrower than 1280px. Below md it is
shadcn's sheet, with an icon beside each full name. `RailSidebarProvider`
(`app-sidebar.tsx`) holds shadcn's provider open, so the bar's toggle shows
below md only and opens the sheet. **The phone bar holds the toggle, the
title, the bell and the photo** (KAN-570): the logo is in the sheet's
header only, since with the mark in the bar there is no room for the bell.
The sheet is named "Menu", its toggle "Open Menu" and the sheet's own
toggle "Close Menu", over shadcn's "Sidebar" and "Toggle Sidebar"
(`docs/shadcn.md`).

**The company panel is pinned or opens on hover (KAN-300).**
Pinned, it stays open and the page makes room. Unpinned, it is the icon
rail; pointing at it opens it over the page after 150ms, and it closes
300ms after the pointer leaves, so a pointer crossing the rail neither
flashes it open nor snaps it shut. Tabbing into it opens it at once, and
focus leaving it or Escape closes it. The bar's toggle pins and unpins
(`aria-pressed`, a "Pin sidebar" / "Unpin sidebar" tooltip), as does Ctrl or
Cmd+B, and the pin is the `company_sidebar_pinned` cookie, not shadcn's
`sidebar_state`, which a Ctrl or Cmd+B on the seeker rail still writes. Below md the panel is
shadcn's sheet. `components/hover-sidebar.tsx` wraps shadcn's provider
rather than editing the vendored one: it opens the provider when pinned or
hovering. **Size anything by the pinned width with `useSidebarPin`, never
shadcn's `state`**; in CSS, key on the `data-pinned="true"|"false"` that
`HoverSidebarProvider` writes on the wrapper, for the same reason (KAN-368):
a hover sets that to "expanded", and the company bar's corner cell, sized
by it, widened and pushed the bar on every hover.

Shared shell parts in `src/components`: `app-sidebar.tsx` (the left panel both
shells use: shadcn's Sidebar with WorkIt's row spacing and current-item
marking; each shell passes its own groups and its bar's height as the offset),
`sidebar-brand.tsx` (the bar's corner cell: the panel toggle and the logo),
`hover-sidebar.tsx` (the company panel's pinned and hover states, above),
`notifications-menu.tsx` (the bell, a popover titled Notifications with
Mark All Read while anything is unread, then its notifications, each a
`Link` with IconButton's focus ring, a run of one kind as one row that
counts the earlier alerts, or an empty state; KAN-829. A row is its title,
with a violet dot at the right end while unread, its body, then its time in
grey. Rows it could not read say so, with Try Again, never "You're All
Caught Up", and a job alert drops "Today" from its title, which went stale
in a list that keeps old rows; KAN-1161) and
`account-menu.tsx` (a name and email header, the shell's rows, then Sign Out;
Sign In without `onSignOut`).

**Menus** (KAN-1161, after a review of every one). The room is set once, in
`shared-ui/dropdown-menu.tsx`, and a menu never sets its own:
- **Every row is 32px**, 8px from its icon to its words, whether it does
  something (Rename, Sign Out) or picks a value (a filter, a sort, a
  select's option); 44px on a touch screen. Taller action rows read as
  separate items, and a menu with both kinds (Saved Filters) had two rhythms.
- **One left edge**: every row, label and note starts 10px in. The corner is
  12px round 6px of padding, on menus, popovers, selects and comboboxes.
- **A divider parts two kinds of thing in a long menu** (Table Settings'
  groups, Add a Section under seven sections). A short menu has none, and
  none ever stands over a lone red row: its colour already marks it.
- **An icon is `text-ink`**, or red with its row. A row's ⋯ menu is `w-52`.

Two keep their own rows: Apply's split button, whose rows carry a line of
help, and the bell's list.

**One stat tile** (`components/stat-tile.tsx`, KAN-828): a label in 14px
medium ink, the figure in `--text-figure` with its unit beside it, then a
line under it that is always drawn (a note, a date pill, or a change as a
boxed figure and "vs last week"), so a row keeps one height. `on` sets
only the box, by what the tile stands on: `strip` is Home's four numbers,
cells of one card with hairlines between them, each named by a status badge
in its stage's tone (`badge`, KAN-1107); `card` is a white box with a
hairline on a white surface (Activity's Past Year dialog),
and `tint` a white box with a hairline inside a tinted card (an
application's Open and Days Since, drawn as the match box beside them).
`href` makes the whole tile a link. `page` (a raised tile with a
`--color-kpi-*` chip) is drawn by no screen, so the kit doesn't either.
`StatTileSkeleton` is its loading shape. The company Overview keeps the
tile's `plain` row.

**One card on seeker pages** (KAN-558): every white block on a seeker page
is `ui/card.tsx`, 16px from the next, titled with `SectionHeading` (16px at
600, the weight that names a block). `tone="tile"` is Home's tile, which keeps
KAN-173's look: no outline, `--shadow-tile`, the 20px corner; a headline
tile adds its tint as a `bg-*` token. `href` makes the whole card a link
(an outline that darkens under the pointer, a focus ring, `group/card` for
the arrow): Auto Apply's Application Info row.
A pill in a card is `<Badge variant="tag" pill>`. A seeker page draws no
card from raw classes.

The company Dashboard is cards too (KAN-582): on /company each section is
a white card on the ground (the KPI tiles with the date picker, the
chart, Highlights, the Hiring Pipeline, Needs Your Attention, Time in Stage)
beside one violet Most Urgent hero, and the Recent Applicants table keeps its
heading on the ground over its own card, as the company's other tables do.
The company hero
draws `components/hero-arcs.tsx`. A section's one way onward sits
at the top right of its heading: `ui/section-link.tsx` for a link, `<Button
variant="ghost">` for an action. A page's own action with no heading to sit
beside (Post a Job, Edit Profile) sits at the top right of the page. Each
page's docblock says what goes where.

The auth screens (/login, /signup, the two reset pages under /login,
/signup/check-email and /signup/choose-account-type) sit outside both shells.
Each is an `AuthCard` (`components/auth-card.tsx`, KAN-573): the h1, a
subtitle, the page's body and a line of links under it, in a 360px column
(`max-w-auth`) on every screen, and each page exports its own `metadata`. A
new auth page imports it and never copies its strings, which drift. The frame round it is
`AuthFrame` (`components/auth-frame.tsx`), drawn by the two layouts,
`app/login/layout.tsx` and `app/signup/layout.tsx`: a new auth screen goes
under one of those folders, or its folder gets the same one-line layout.

**Every page outside both shells and the marketing site takes this look**
(KAN-935), in one of three shapes:

| Page | Shape | Why |
| --- | --- | --- |
| A sign-in step: the six auth screens and the Claude connector's consent page (`/connect/claude`, its own layout) | `AuthFrame`: the grid, the scene and the entrance | A student sent from /login to the consent page stays in one frame |
| `/uninstalled`, `/coming-soon` | `GridFrame` alone (`components/grid-frame.tsx`): the same rows and rails with no scene and no entrance, the page in the middle two columns between two dividers | The product's pictures beside "why did you remove WorkIt?" would be noise. It loads no marketing stylesheet, so its button is the app's `Button` |
| The 404 (`app/not-found.tsx`) | One cell: a white box edged by a hairline, an ink square at each corner | Next draws it inside the layout the 404 happened under, so a page frame put a second logo row inside the marketing page. Its imports load with every route, so it is plain utilities |

`AuthFrame` is `GridFrame` with a scene and `auth-enter`. The WorkIt
app's Connect page (`/app-sign-in`, KAN-934) is a sign-in step with
`AuthFrame scene={false}`: the step in the middle cell, with the entrance,
since the app's window beside it draws the same four cells. Connected is a
`Notice` in its `done` tone, with the open-app button under it.

**The frame is the marketing pages' drafting grid, with a scene**. The auth
screens are the door between the marketing pages and the app, and they take
the marketing side's look (`docs/marketing-design-system.md`), not this
file's:

- **A white page and the grid, no card.** The two rails stand where the
  home page's do, a hairline runs under the top row and over the foot row,
  and an ink square marks each crossing (`auth-frame.css`). From lg up the
  frame is two halves: the form in the left one (the grid's cell is its
  card), and in the right one the home hero's four cells two by two
  (`PipelineQuad` in `(landing)/hero-pipeline.tsx`), each at its width on
  the home page, playing the hero's loop. Below lg there are no lines and
  no scene. The top row sits above the scene (`z-10` on `GridFrame`'s
  bar): its hairline hangs 1px below the bar, on the scene's top edge, or
  the scene's `.landing` white paints over it.
- **The scene is decoration** (`aria-hidden`,
  no links): the form says all the page needs. The scene reuses the hero's
  cells because product pictures wait for real recordings; nothing new was
  drawn for it.
- **The top row** is the marketing header's box: the logo alone, a link to
  the home page. The foot row has the year, Privacy and Terms. A screen's
  line of links ("Don't have an account? Create Account") is under its
  form, in the form's half. /login has a "Download
  desktop app" button under it, to `/download` (KAN-1126, the user's pick):
  the marketing secondary, only as wide as its words, centred, 32px under
  the account line and in the sign-in pair's weight, so it reads as an
  aside; full width and semibold, it read as one more way to sign in. The line of links under
  every form is centred with it; with no form above it (Check Your Inbox)
  it stays left. Only Apple's mark says it is for Macs. It offers the desktop app only:
  Chrome's mark beside Apple's was confusing, since Chrome is the extension.
  Windows joins it when its build ships.
  It is hidden on phones, which can't run the app, and with a `next`, since
  the Mac app sends its own students here to sign in. The column's own
  padding is smaller from lg up so that /login fits a 1024 × 768 window.
- **Type**: the h1 is Plus Jakarta Sans 500 at `TYPE.card` (28px), left
  aligned with the fields, its line in meta grey.
- **Buttons are the marketing pages'.** The submit is `AuthSubmit`
  (`components/auth-submit.tsx`): `.primary-btn` with the arrow on its
  square tile, and while the form's action runs the tile's arrows keep
  passing through it. A second action beside it is the marketing
  secondary, a soft grey fill with no border (the consent page's Deny).
  Google is the marketing sign-up button (`SocialSignUpButton`, "Continue
  with Google"), **above** the email form, over a hairline with "Or sign in
  with email" (`components/auth-alternatives.tsx`). There is no LinkedIn
  button (`frontend/docs/auth.md`).
- **Fields stay the app's `TextField`**, with no leading icon: the mail and
  lock glyphs read as a template.
- **The entrance is the home hero's, move for move** (the timeline is in
  `auth-frame.css`), about 1.7s: the top row drops down as one bar, every
  row of the form rises from behind its own foot, 60ms apart, the rails
  draw, and each of the four cells is dragged out from its corner with an
  ink square as its handle. No fades; nothing with reduced motion. A
  wrapper whose children are the rows takes `auth-rows`. **Every piece
  moves itself**: a wipe over a stack of separate things shows them one by
  one, like a list loading. **Before judging motion, check the gaps between
  `requestAnimationFrame` calls**: a steady 33ms is Chrome's Energy Saver
  cap (30 frames a second on a low battery), not the page.
- **The frame is a layout**, so the entrance plays once on the way in:
  from Sign In to Forgot Password the frame and the scene stay and only
  the new rows rise. /login and /signup have a layout each, so going
  between those two plays it again.
- **It loads the home page's stylesheet** (`app/(landing)/landing.css`,
  for the button, the pair's face, the pipeline and the entrance's
  keyframes), and takes its scene, button shape and sign-in pair from that
  folder too. The scene's wrapper is `.landing`, the class that
  stylesheet's page rules are scoped to. **Still open:**
  move those shared rules to a file of their own, so an auth screen does
  not load the whole marketing sheet.
- **Still open:** Title Case ("Welcome Back", the app's rule) or sentence
  case (the marketing pages'). /signup fits a 1024 × 768 window since
  LinkedIn's button left it; a CAPTCHA box makes either page scroll there,
  the frame's lines growing with it. With
  Turnstile on (production), its box loads into the form after the rows
  have risen and moves the button down, as it did in the card; not seen
  locally, where the site key is unset.

From lg up the column is centred in the frame's height (hung from the top
it read as stuck there), and starts at the top once it is taller than the
frame. So a line that appears (a failed sign-in's error) moves the rows by
half its height, and /signup's Company fields, hidden today, will move the
column up when they open.

## Brand and icons

`components/logo.tsx` draws the WorkIt logo as SVG (a w-shaped figure with its
arms up beside "workit" in outlined Figtree Bold); `<Logo>` picks the lockup or
a half per size, `<LogoLockup>` is the seeker shell's pair. The figure is
violet and the word ink everywhere, the shells included (KAN-300). Other companies' marks (Google,
LinkedIn, Gmail, Google Calendar, and Chrome and Claude for Auto Apply's
setup, KAN-424) are drawn in `components/icons.tsx` in their own colours;
Claude's spark is never WorkIt's AI mark. There are no logo
image files; `public/workit-icon.svg` is the favicon's source (`npm run
favicon`). Every glyph is **Phosphor's** (`@phosphor-icons/react`, KAN-350), at
its regular weight, not Lucide, which reads as the default set of every
shadcn app and AI builder. `components/icons.tsx` holds glyphs used by more than one
route, as thin wrappers over Phosphor (the brand marks stay drawn); every
per-route `icons.tsx` is the same kind of wrapper.

- **Import from `@phosphor-icons/react/ssr`**, never the main entry, whose
  icons read a React context that a server component cannot; the lint
  refuses it. Types (`Icon`) may come from the main entry. Use the `*Icon`
  names (`CheckIcon`); the bare names are deprecated.
- **Every glyph is a touch heavier than Phosphor draws it** (KAN-365). Its
  regular line is 1px at `size-4`, which reads thin, so one rule in
  `globals.css` (`svg[viewBox="0 0 256 256"]`, in base) outlines each
  glyph's shape by 5 units: about a 2px line, with Phosphor's shapes kept
  (bold reads too chunky). `custom-icons.tsx` strokes its
  glyphs to match (`STROKE`, 2 at regular); change the two together.
- **Sizes stay classes** (`size-4`): Phosphor's own default is 1em. Inside a
  Button, Chip or shadcn menu an icon with no size class takes the parent's.
- **Weight carries state.** Regular everywhere; `weight="fill"` for a
  selected or filled state (a saved bookmark, the starred resume) and
  `weight="bold"` for a small check or cross. Never a `fill` prop or a `fill-*` or `stroke-*` class: a Phosphor
  glyph is filled shapes, so either one paints all of it. A white pointer
  with a dark edge (the landing tour) is two glyphs stacked. A glyph drawn
  at a weight other than regular is named for it in
  `components/icon-weights.ts`, or it draws nothing: the bundle keeps only
  those weights (`frontend/CLAUDE.md`, Icons; KAN-801).
- **Pass `aria-hidden`** on a decorative icon: Phosphor does not add it.
- Draw no new glyph by hand while Phosphor has one. A glyph it lacks is drawn
  in `components/custom-icons.tsx` on a 24-unit grid with Phosphor's props
  and all its weights, never as a bare `<svg>`: Auto Apply's rounded bolt
  (`LightningRoundedIcon`), the Role filter's person in a suit and tie
  (`UserTieIcon`, KAN-252), a checked clipboard and file, a chat with a plus,
  a scan with a magnifier and a folder with a branch.
- Meanings stay apart: the Offer stage is `Medal` and Veteran
  `MedalMilitary`; Company is `Building` and On-Site `BuildingOffice`;
  `CalendarBlank`, not `Calendar`, which prints a date.

`components/hero-arcs.tsx` is the corner arcs on the company Dashboard's
violet hero.

**Scout and every AI action share one mark** (KAN-257): `SparkleIcon`,
Phosphor's sparkle, on the top bar's launcher, Ask Scout, Fill With Scout,
Tailor's own run and Read It Again with AI, and inside Scout's
mark (`components/scout/chat.tsx`), the gradient tile beside every
assistant line and in Scout's panel header, so the assistant wears one
mark. An ESLint rule refuses Phosphor's
`SparkleIcon` imported anywhere but `icons.tsx`.

**Tailor My Resume is the one exception** (KAN-518): the button on a job's
card and page draws `TailorIcon`, a page being rewritten. It only opens
Tailor, and beside Ask Scout a second sparkle read as a second assistant
and did not say what the button does. Scissors stay Fit to One Page's.

## Colour

**Small brand text is `text-brand-ink`, and a brand glyph `text-brand`**: on
`--color-brand-tint`, `brand-ink` reads 6.80:1 (`globals.css`). The Experiences
page's group labels use the pair (KAN-440); a mark there only informs, so
the icon colour rule makes it `ink-meta` (Settled choices). Keep a reading's own
words in ink, and siblings drawn alike: every card's heading wears the same
mark.

Each stage has one colour and one icon, `(seeker)/stage-colors.ts`, read by
Home's Up Next, the Applications list, grid, Status filter and
application page (and the archived board), and the Calendar alike. A stage
in the Status filter (its dropdown and All Filters, KAN-282) leads with its stage's glyph in the stage's text colour, not a
coloured dot, so the stage reads by shape too (KAN-256); on the board the stage tints the
column panel, never the cards inside it. **The same holds wherever a status
or a match band is offered or named**: a dropdown's option
(`FacetOption.iconClassName`), an All Filters chip (`OptionChip`'s
`iconClassName`, `shared-ui/filter-controls.tsx`) and a group heading (`GroupHeadingRow`'s `Icon`), on the
Tracker, the website's Auto Apply and the WorkIt app alike. The glyph
carries the colour and the label stays ink: amber or green words at 13px
fail 4.5:1, and colour is never the only cue. A picked chip takes the
brand's tint as every chip does; its glyph keeps its colour. Auto Apply's
Posting Closed is ink, never red: red is Rejected and Fill Failed. A dated entry wears one stage by its kind (`KIND_STAGE` there): an
interview is Interviewing's amber, an offer Offer's green, a deadline Saved's
grey, the applied date and a follow-up Applied's violet. The three views also
say the same thing about an application (the grid and list, and the board
when it returns): its role, company, date and match
score (KAN-256). There is no progress bar; it only restated the stage.

**A kind is not a status, so it takes no colour**. A status
names where something stands and changes (a stage); a kind names what
something is and never changes (a resume's type: Uploaded, Generated,
Tailored). A kind is its grey glyph and its word, as Resumes & Letters'
Type column draws it (`TypeLabel` in `components/resume-row.tsx`).
Coloured, it borrows a stage's or a match band's hue and says something
that did not happen: amber reads as Interviewing, green as an offer. On a
resume, the honest coloured status is its job's stage, which neither
Documents tab shows. **On a card, the part that can shrink is the least
useful one**: put each fact that must stay on its own line, or the one that
shrinks first vanishes at a narrow width.

A match score is red, orange, yellow or green (KAN-518), in four bands: Weak (under 40) red, Fair (40 to 64) orange, Good (65 to 79)
yellow and Excellent (80 up) green, so it says good or bad with no legend.
The yellow is dark (`#b98600`): a yellow light enough to read as plain
yellow is under 2:1 on white, and this is the darkest that still reads as
yellow at 3:1. There is one green band: two greens a step apart read as
one colour drawn twice. The four `--color-match-*` tokens in `globals.css` are read only
through `matchColor()` in `lib/match.ts`: the Applications match badge, the
job page's match rail, Tailor's ring and the company Dashboard's match bar.
They paint strokes and bars, never text; the tier words stay ink-muted, with
no dot before them, since the ring beside them already carries the colour.
**Where a filter or a heading names a band rather than a score** (the Match
filter's dropdown, All Filters' Match chips, Group By Match's headings), its
glyph is the badge's ring filled to the band's middle, Excellent 90, Good
72, Fair 52, Weak 20, and Not Scored the empty ring (`MATCH_BAND_GLYPH`,
`shared-ui/match-badge.tsx`): the ring reads by how full it is as well as
by its colour, where a dot said less. The score shares green and red with
the Offer and Rejected stages, so it says good or bad, and its shape, a ring
or a bar with a number, keeps it apart from a stage's chip. A new score
display takes `matchColor()` and a new stage display takes its stage map,
never the other's. The marketing pages' pink is `--color-updates`. **Every
band keeps its colour, Weak included**: a black ring reads as a fault
rather than a score. **Red is for under 40 only**: Fair (40 to 64,
`--color-match-fair`, 3.68:1) is its own orange band, so a feed of middling
scores does not read as failing.
**One score display per context**: a posting's tile (the ring over its
tier and reasons on a grey tile: a feed card, a job's panel), the compact
card's 48px tile in the split list, and a ring pill in a table row (the
Tracker, Home's Top Matches, Auto Apply). Home's Top Matches puts the
tier's words beside its pill from `@md/main` ("81% Excellent Match"), since its rows are for choosing a job and a bare percentage
said less than the Jobs page. A page shows a job's score once.

Intake's step chips say what became of each section with a corner badge
in two of those (KAN-257): a check on `--color-step-done` green, a dash on
`--color-ink-faint` grey for a skip, on a white chip with a
`--color-step-outline` edge (dashed when skipped). The brand marks where
the walk is, as a filled, ringed chip, and never stands for a state. The
chips sit on the stage card's lavender, `--color-stage-card`, in Scout's
panel, so their colours are measured there: the app's pale greys vanish on
that lavender and `--color-positive` is 2.38:1 on it. The ready dot takes
the done green;
the draft's "Ready to save" is words, so it takes `--color-positive-ink`,
and "Still needed" takes `--color-warning`, as the bank's own warnings do.
`globals.css` has the numbers.

## Type sizes

**Reading text is 12px or more** (KAN-554). A sentence, a value, a hint, an
error, a status and a group name take `text-note` (12px) or larger. `text-meta`
(11px) is for dates, counts, file facts, units and captions only, and for the
initials in a logo tile or avatar, since 11px sentences are hard to read. The status badge
(`ui/badge.tsx`) is `text-note` too, so a stage pill is 24px tall, and the
match rail's reasons are 12px. A lint rule (`eslint.config.mjs`, META_CLASS)
fails `text-meta` on a `<p>`, and on any element with an `id` (an
`aria-describedby` target needs one) or `role="alert"` or `"status"`. It reads
string classes, inside `cn()` too, never template strings or variables. Meta
on its own line is a `div` or a `span`. The marketing pages keep their own
sizes (`marketing-design-system.md`, Type).

## Type weights

**Inter is the app's face; Plus Jakarta Sans draws only the marketing
pages' headlines** (after Jobright): Jakarta's round, wide letters read as
marketing copy in tables, filters and job facts. **No `antialiased`** on
`<html>`: it turns off the Mac's own smoothing and thins every word, so
regular text is Inter's 400 with the Mac's smoothing.
Inter is built for screen text at 12 to 14px, where three quarters of the
Jobs page's text sits. `font-display` is the headline face's utility; the
app never uses it (`frontend/CLAUDE.md`, "Type on the marketing pages").

Four weights, each with one job, shown on `/design-kit/type` (Weights). Medium
is 450 (`--font-weight-medium`): at 500, with Inter and the Mac's own
smoothing, nav items, buttons and chips read thick.
400 to read (body copy, helper text, typed values), medium for anything a
student clicks or picks (buttons, chips, segmented controls, menu rows,
select and filter options, field labels), 600 to name a block (card and
dialog titles, a job's title, captions, and `text-title`), 700 to name a
page. **A filter or sort trigger is 400**, not 500 (`facetClasses`, which
the Jobs page's row shares): a row of medium filters read heavier than the
job cards under it.
The options in its list stay 500. A token that
carries a weight already sets it; a size with none of its own (body, note)
takes the weight of its job. shadcn's menu, select and combobox rows set no
weight and drew at 400, so the account menu read thinner than the Jobs
page's filters; `globals.css` sets them to medium by `data-slot`, in base so a
row that asks for another weight still gets it (KAN-365). The filters' own
option rows (`filter-controls.tsx`) set theirs and are left alone: a nested
option is regular under its medium parent. Regular is
`--font-weight-normal`, Inter's 400. `font-normal`, the body's
default and `--text-hero` all read it, so never write the weight as a
number.

## Components

**Edges and greys live in the tokens**, so every screen moves together:
tune a token, never one screen. The ground (`app`) is white (#ffffff,
KAN-1107), `canvas` #fcfcfc, and `well` (#f5f5f5) is the grey fill inside a
white surface. `ink-meta` is #465266 (about 7.8:1 on white).

**A surface and an outlined button share one light edge,
`--color-border-surface`** (#d9d9d9, 1.4:1 on white, neutral): the outer
edge of `Card`, every hand-drawn page-level surface (the calendar frame, the
company table, the auth and onboarding step cards), the split view's panel
and its rules, the seeker top bar's rule and the rail's edge; and a
`secondary` Button, an `outline` IconButton, an unpressed choice Chip, the
signup tiles, the match pill, the Auto Apply queue's resume pills and the
segmented track, so a toolbar reads as one set with the cards. A dark edge
on every box left nothing to tell a box from a button. A labelled button
needs no 3:1 edge (WCAG 1.4.11): its words say what it is. Only the outer
edge: a rule inside a card and a box nested in one (the match rail's
divider, Key Requirements) keep `border-subtle` (#e8e8e8), since a dark rule
token made every card a heavy box. Home's tiles (`tone="tile"`) keep their
shadow and no outline (KAN-173). A link card's and a choice Chip's hover
darkens the edge to `ink-meta`; a Button's hover keeps its `hover` fill. The
company shell keeps its lavender `rail-border`, since its docked panel is
lavender; the phone's menu sheet keeps its light rule.

**A control's edge is `--color-border-control`; a rule is decoration only**
(KAN-556). A field's edge (the search pill included) and any edge, ring or dash
that alone marks a state (an empty checkbox or radio, the timeline's step
still ahead, the upload dropzone) takes `border-control`: #929292, neutral, the lightest grey that holds
WCAG 1.4.11's 3:1 on white (3.11:1) and on the ground (3.03:1), not on
`well` (2.85:1), so a field never sits on a `bg-well` fill. A 2px light edge
does not pass: 1.4.11 measures colour, not width. The searchable picker
(`SearchPicker`, `components/filter-controls.tsx`: Role, Location and
Start Date on the Jobs page's filters, Settings and onboarding) draws
`FIELD_CONTROL`'s edge, hover and focus, or it looks dead beside the other
fields, keeps the I-beam over its
text (typing searches the list), and its chevron takes the hand and opens
or closes the list. **In a dialog of its own it is `inline`**: the list is
open from the start, in the flow under the field, and fills the room left
(onboarding's Find Your Role), with no chevron and no pills under
it; a dropdown that unfolded into an empty dialog read as odd. It has no
lift (lifting under onboarding's footer scrolled the page), so onboarding's
lists are in dialogs (`onboarding/applicant/search-dialog.tsx`).
`--color-border`, `--color-border-subtle` and `--color-border-strong` are
1.2:1 to 1.5:1, so they draw only what nothing depends on: a rule inside a
card, a box nested in one, a score ring's empty track. A card's outline is
`border-surface` (above). shadcn's `--input` maps to `border-control`
too, so its checkboxes, fields and the switch's off track follow.

**A separator dot is "·"** (U+00B7, round in Inter): never a dot drawn with
markup or "•", which is about three times the size.

**The match score pill takes the button edge** (`border-surface`): it opens
a modal that explains the score, so `MatchBadge` is edged as a button is.
Its ring is `MatchGlyph` (same file).

**Rules meet in a T, never a "+"**. Where a column's edge meets a
row's rule, one of them stops at the other. The rail's logo header has no
rule, so the rail's edge runs the window's height and the top bar's rule stops
at it; the company bar rules only its second cell from md, so the panel's edge
runs up through the lavender corner; the split view's list heading and the
job's action bar share one rule across the panel, and the list's edge starts
under it. A rule that crossed a column's edge in a "+" read as busy. **Two
rules that meet are drawn the same way, as borders**: at a browser zoom under
100% Chrome draws
a 1px border as one device pixel but a 1px box (an `after:h-px` rule) as two,
so the job bar's box rule read twice as thick as the list heading's border it
runs on from. Two rules that run on as one line also share a set height
(`h-15` on the heading, `min-h-15` on the bar, which wraps on a narrow
window): a bar summed from its padding and a button came out 1px short at 80%
zoom, its rule a step above the heading's. A box rule is kept only where it stands alone, for the fade a
border cannot do (a bar's rule that shows once the page scrolls). A table's grid (the calendar's week)
is the exception.

**A purple edge is solid brand, and only on what is on or selected**. A
selected card, a pressed chip or tile, a filter in use, a suggestion Chip
are edged in `border-brand`, and an on state fills with `bg-brand-tint`, as
the open job in the split view and a pressed Chip are: a lighter purple for
one of them read as a weaker second look for one meaning. A hover is never
purple: a card or a dropzone that answers the pointer darkens its edge to
`ink-meta`, as a link `Card` and a Chip do. Tints that are not a state (a
stage's panel, the phone editor's bars, a dashed note) keep their pale edge.

**An icon's colour says its job**, never which component drew it:
black (`ink`) if it can be clicked, purple (`brand`) if it is on or selected, grey
(`ink-meta`) if it only gives information (a job's facts, a field's magnifier, a
dropdown's arrow), `ink-subtle` if it cannot be used now, and the status colour
for a status. `IconButton` is black at rest and its `quiet` variant turns purple
on hover, and an icon beside a label takes the label's colour. **A bare glyph
among a card's or a panel's own actions (Save, Not Interested, Ask Scout, the
job's ⋮) is the `glyph` variant**: purple on a 28px `hover` disc, which an open
menu keeps on its trigger (`GLYPH_BUTTON`). Purple alone on a 16px
glyph read as no hover at all.

**Every control states what it does before the click**. Under the pointer, a button or glyph changes its fill or
colour, a whole-target card lifts or tints its edge, a row that opens turns
its title purple (Experiences' rows, the editor's sections, Tailor's
changes), a fold turns its chevron black, a field darkens its edge to
`ink-meta`, and a swatch not picked takes a grey ring. A keyboard sees the
brand focus ring. On a touch screen, where there is no hover, a control that
only navigates (the phone editor's back arrow) fills on the press. **A card
with a click layer over it lifts every control inside it above the layer**
(`relative z-2`, `components/job-posting-card.tsx`), or a control under the
layer shows no hover and its click opens the card (Save once opened the job).
One exception: a segmented control's unpicked option stays grey, since black against
grey is what says which option is on. A dialog's or sheet's close X is black too,
set by its `data-slot` in `globals.css`: Button's `ghost` look is muted ink.
There is no other exception: a brand mark beside a label only informs, so it
is `ink-meta` (Settled choices).

**A target is 24px or more, and 44px on a touch screen** (KAN-557, WCAG 2.5.8).
The `ui/` parts set it, never a call site: Button, IconButton, Chip, SectionLink,
RemovableChip's cross and SegmentedControl take the `hit-area` utility in
`globals.css`, an invisible `::after` centred on the control that is 24px or the
control's size with a mouse and 44px under `pointer: coarse`. So the look from
KAN-251 (sm 36px, the chips, the 36px segmented track) does not move a pixel;
only the area that takes a press grows. `quiet` IconButtons reach 8px past their
box as well, and an `inline` Button and SectionLink 6px. Rows that touch each
other cannot share a wider area, so on touch they grow instead: menu, select and
combobox rows (by `data-slot` in `globals.css`), the check rows and the
sidebar's sheet rows are 44px. The vendored checkbox and switch get 44px by
`data-slot` too. Two controls closer than 44px have overlapping hit areas on
touch, and the later one takes the overlap.

**Contrast holds on white and on `well`** (KAN-555): a word 4.5:1, a
live glyph or a chart mark 3:1, measured on `--color-well` (#f5f5f5, the
darkest surface words sit on) as well as on white.
So words and live arrows (a sort chevron, a dropdown's arrow, "Optional") are
`ink-meta` or darker; `ink-faint` (2.85:1 on grey) and `ink-subtle` (2.95:1 on
white) are for disabled or decorative glyphs only. `--color-positive` (2.80:1)
never sits under a word or a white glyph: the green button, done discs and the
match rail's tick take `positive-ink`. Glyphs on the bright amber
(`warning-fill`) are `ink`; a white glyph needs `warning-strong` (3.19:1) or
deeper. The
chart slots clear 3:1 on both grounds; `globals.css` has the numbers.

**A form's buttons sit by what kind of form it is**. Three
rules, each with its own reason, and every form follows one of them:

- **A page or Settings form: left, the primary first** (Save, then Discard).
  The eye runs down a single-column form's left edge, so a button there is
  found first (Luke Wroblewski's form studies; the GOV.UK Design System).
  Settings' sections pin this row to the foot of what scrolls. A multi-step
  form is a page form too: the company job composer leads with its step's
  primary (Continue, Publish or Update Job), then Save Draft, Back and
  Cancel (KAN-582).
- **A dialog, or a card edited in place: right, the primary last** (Cancel,
  then Save). The last button is where the task goes on, as on macOS and in
  Material, and shadcn's `DialogFooter` already sets it. Settings' Contact
  & Links, Application Info's cards and the Experiences entry editor are
  this kind.
- **A wizard: Back on the left, the one forward button on the right**,
  pinned to the foot (KAN-565). Each step moves on, so the forward button
  sits where the next step comes from, and Back stays apart from it.
  Onboarding's footer is this kind. A skip is `variant="ghost"` beside
  the forward button. The footer holds buttons only: an error, a hint or
  why Next is off goes above it, full width, as the sign-in pages' error
  banner.

**A question before a delete answers with one pair, `ConfirmButtons`**
(`components/ui/confirm-buttons.tsx`, KAN-817): **Keep It** first, the red
button last, in every shape the question takes. A dialog (`DeleteDialog`,
the Tracker's Remove), a popover (`DeleteResumeConfirm`), a bar across a
dialog's foot (`ConfirmBar`, Settings' `DiscardBar`) and Settings' Delete
Account step all draw their
buttons with it; Delete Account keeps it left, as a Settings form, but in
this order, not the primary first. The way out always says Keep It, never
Cancel, OK or a name of its own ("Keep My Account"); only Discard Your
Changes? says Keep Editing, since nothing is deleted yet and "Keep It"
would not say what is kept (the prop's type allows nothing else). The red
button names what it does to what ("Delete Resume", "Remove 3"), and while
the delete runs both buttons hold and the red one says "Deleting…". So a
dialog's first focus lands on Keep It, never on the delete. One pair keeps
the red button on one side in every shape; when each shape drew its own,
deleting one resume and several put Delete on opposite sides. A new
delete question draws its buttons with the pair, never two Buttons of its
own; the design kit's Buttons page shows it ("Before a Delete").

Nielsen Norman Group's finding is that either order works and mixing them on
like screens costs the user, so a new form takes its kind's rule. **A
disabled Save is grey** (`ui/button.tsx`, DISABLED_FILL): a faded brand fill
read as lavender, a picked state. **A lesser action beside a button is muted
ink** (`variant="ghost"`), never brand text: Settings' Remove Photo was
brand-coloured beside Change Photo and drew the eye from Save.

**A control that is not built yet says so** (KAN-569): `soon` on
`ui/icon-button.tsx` fades it to `ink-subtle`, drops its hover and press, and
ignores its click, while it still takes the pointer and focus, so its tooltip
and its name say "Coming Soon". A disabled button shows no tooltip, so a
faded Ask Scout said nothing about why, and Not Interested, which stores
nothing, kept live hover and press states. **A link inside text is
underlined** (KAN-569): brand against ink is about 2.8:1, so colour alone
is no cue (the Company tab's Source links, About the Role's full-posting
link).

**One scrollbar** (`globals.css`): a 4px thumb on no track, shown while the
pointer is over what it scrolls. Style it there, never per element.

`components/save-button.tsx` is the one Save control on every job surface.

**Every short "this happened" message is a toast** (`components/ui/toast.tsx`):
`useToast().show({ message, action? })` from any page, or `actions` for two
side by side (Save's View and Undo), since one
`<ToastProvider>` sits in the root layout beside the tooltips'. A toast is the
inverted surface (`bg-inverse`, `text-on-inverse`, `--shadow-lift`, the card
radius, KAN-217) in the window's bottom right corner: dark on the light app,
so it stands out from every white card (a white toast was missed). Body text, its actions as `inverse` buttons (light, with a
light edge), and an `inverse` cross. Read the two tokens, never ink and
panel, so a dark theme turns it light by setting them. It stays 5 seconds,
8 with an action (`TOAST_ACTION_DURATION`: at 5 an Undo was missed), paused while the pointer or focus is on it, so an Undo is never lost
mid-reach; at most three show, newest nearest the corner. An action that
goes somewhere (View) is a button beside the others, never a link in the
message: a link beside a button read as two kinds of thing. The provider holds them, so a toast
outlives the part that raised it (a row that a refresh removes). Use one for
a result the page does not show by itself, never for an error a form can
show beside its field. **A write the student can't take back offers Undo in
its toast, or asks first** (KAN-562). Where Undo can write the old value
back, the write goes at once (a writing sample is added again). Where it
can't (a deleted file), the write waits for the toast's `onClose`, which
runs once it is gone without its action, so Undo is the write never sent.
Application Info's Transcript, Settings' Remove Photo and Written
Answers' Remove hold theirs (KAN-818); a held write is sent at once when
the page unmounts, or before a new upload that it would remove. **Copy
says so in a toast** ("Link copied.") wherever it
is, never in a tooltip or a status line beside the button (KAN-818).
The toasts stand over every other layer (`z-60`, over the dialogs' and
menus' `z-50`), so one raised from a dialog is not dimmed by its backdrop.
`lib/format-count.ts` prints a headline figure ("1,234", "12.3K") in en-US so
the server and the browser print the same.

**Tabs or a switcher** (KAN-766): a **switcher** changes how the same
content looks, or one setting; **tabs** (`ui/tabs.tsx`, `TabLinks`) move
between different content on one subject. Material Design and Nielsen
Norman Group draw the line the same way. Tabs: a job's Overview and
Company, an application's Overview, Company and What You Sent, and
Documents' Resumes and Cover Letters, each a link kept in the URL. **They
are drawn as the small switcher** (`shared-ui/tabs.tsx`, the user's call):
the 36px track, as tall as the job bar's buttons, and a white thumb that
slides to the open tab, over a hairline where the row stands between a
header and the pane it switches (a job's page, an application's, the resume
editor's side panel), and with none at a page's top (Documents). They keep
a tab's roles, so a screen reader still hears tabs. A job's tabs sit on the
job panel's rule under its header (KAN-1029), over the pane they switch:
beside Back in the action bar, Back and the two tabs read as one row of
three choices, though Back leaves the page. An application's tabs sit under
its header card, over the view they switch, and open on What You Sent once
something was sent, since the page is about the application. A tab is the
switch's 12px medium, the open one in ink on the thumb, the others in
`ink-meta`.

**A table's cells are plain text** (the Tracker, Documents and Auto Apply): the column's heading names a value, so a cell has no glyph of
its own; a value a row does not have is a faint dash (`text-ink-faint`,
its word for a screen reader), never "Not listed" in grey; a cell's
control is a pill or a text button, never a bordered field or button that
makes the row taller than its text; and a table wider than its card fades
at the edge it runs on past. The cards keep their glyphs, where nothing
else names a fact. **Alignment**: a column of text (a job, a status, a
place, a date) is left-aligned with its heading; a column whose every cell
is one control or one score (View, a match pill, ⋯) is centred, heading
too. Centring every column floated each value far from its job on a wide
window; left-aligning every one left View and the match pills hanging off
their headings' left edges.

**No scroll bounces, anywhere**: the
document and the page's scroller stop dead on y, and every scroll box
inside a page (a table, a dialog's list) on both axes, by the classes that
make a box scroll (`globals.css`), so a new one needs nothing.

**A page's search is one width** (`PAGE_SEARCH` in
`components/ui/search-field.tsx`): the Jobs page, Documents, the
Tracker and Experiences fill their row below 512px of page and stop at
320px from there.

**A posting in several places shows them all** (`PlacesValue`,
`components/places-value.tsx`): its location fact is the first
place, then "+N more", which opens every place in a popover on hover, a
press or a tap, above a card's click layer, on the job cards and a job's
own page. The split
list's compact card says "N locations", and the open job beside it lists
them.

**Every choice of one among a few looks of the same content is
`ui/segmented-control.tsx`**: the Calendar's Month, Week and Agenda, Home's
range, the Tracker's and Jobs page's layouts, the streak's 2D or 3D, pay
per hour or per year, the sign-in card's Applicant or Company, and the
company chart's range. A pill-shaped track (a 5% ink wash edged in
`--color-border-surface` as an inset ring; with no edge it vanished on a
grey ground) with a white thumb that slides
to the chosen option on the 300ms glide (`docs/motion.md`), and jumps under
reduced motion. The options are equal width, so the thumb is placed with CSS
alone and the server renders it in place. `SegmentedLinks` is for a choice
kept in the URL: the thumb moves on the click, before anything else answers.
Every caller but one passes `shallow`, which moves the query in place
(`components/shallow-routing.tsx`) for content the page already holds, so
the content redraws with the thumb; without it, the page goes back to the
server and the content follows a round trip later. A choice between two
routes is tabs, not this. `SegmentedToggle` is for component state, on Base UI's
ToggleGroup for its arrow keys and single tab stop; a null value hides the
thumb. An icon option is a rendered element, not a component, since a server
page passes the options. Build a new segmented choice from it rather than
styling a ToggleGroup by hand.

**No field opens the browser's own picker** (KAN-429). A native
`<input type="date">` or `type="time"` opens the OS's chrome (a blue grid of
hours, a system calendar) in none of WorkIt's type or colours. A date is
`components/date-field.tsx`, WorkIt's Calendar in a Popover, with Clear in
the popover for an optional one; a time is a `<SelectField>` of quarter
hours, as Google Calendar offers (Create Event's Start and End, the End
list naming each choice's length); a month is `components/month-field.tsx`,
the DateField pattern with a year and its twelve months (KAN-559: the
Experiences editor's `type="month"` opened Chrome's own picker); a
multi-line box is `components/text-area-field.tsx`. **A pick that has a glyph wears it**: a
`<SelectField>` option takes the filter dropdowns' `Icon` and
`iconClassName`, and draws them
with `OptionLabel` in the list and on the closed field, so a stage or an
event kind looks the same in a form as in the Tracker's Status filter and
the Calendar's Type filter. A list with glyphs stays its field's width and
cuts a long name with an ellipsis. No native date or time input is left in
`src`, so a search for `type="date"`, `type="time"` or `type="month"`
finds a regression.

**Every field, radio and answer tile comes from `ui/`** (KAN-559), never a
screen's own `<input>`, `<textarea>` or `FIELD_CONTROL` string:

- A text field is `<TextField>`: `size="lg"` (16px type, 44px, a 14px
  label) on onboarding's one-question screens, `labelIcon` for a glyph before
  the label (onboarding's links). A field a section heading names
  (onboarding's Location) is the bare box,
  `<TextInput>`, under its heading.
- A multi-line box is `<TextAreaField>`, with `grow` for one that grows with
  its text (a written answer). A box a question names (Written Answers' fact
  box) is the bare `<TextArea>`.
- A list the student writes (a school's coursework, a project's tools, a
  minor) is `SearchPicker` with `typed` and `field`
  (`components/filter-controls.tsx`, KAN-894): a field label over a
  `TextField`'s box, the picks as removable chips under it, any typed name
  added. Never a box typed with commas. `typed` and `create` (the Role
  filter's own-role row) are two add rows for two jobs, and the picker
  shows one at most: with `typed` set, `create` is ignored.
- A one-pick list is `ui/radio-row.tsx`: `<RadioRow>` for a bordered answer
  row (the uninstall survey, Written Answers), `OPTION_ROW` for the same row
  holding a checkbox, and `<Radio>` inside a richer card (the resume
  pickers). It is still the native radio in the brand accent: drawing a 20px
  one is open.
- One answer on a one-question screen is `ui/choice-tile.tsx`
  (onboarding's steps); a pill in a row is the Chip.
- A filter over a table is `SearchField` and `FieldFacet` (above), the
  company tables' toolbar included.
- **Every page table has one toolbar**: the Tracker, Auto
  Apply's Up Next and Documents' resumes, in two rows. Row one: the search
  (`PAGE_SEARCH`) with the page's actions at its right, the main one filled
  (Add Jobs, Generate Resume), then the view switch (Auto Apply's second
  view is still open, so it has none yet). Row two: **Sort first**
  (`SortMenu`, KAN-827), then a `FieldFacet` dropdown per
  filter, and at the row's right end Clear
  (while anything is searched or picked), All Filters (a soft round icon
  button, three lines, with a brand count of the picks) and Table
  Settings (sliders), which holds Group By and any other setting of the
  table. The dropdowns step out from the right as the row narrows; Sort
  and All Filters, which holds them all, stay. The page's create actions
  never sit in the filter row. **Sort is in that one place on every page
  toolbar, the Jobs page's included**, and sorts every layout the page
  has (the Tracker's cards too); a table's sortable headings move the
  same order as well, so a student looks for it in one place. Clear never
  resets it: an order is not a filter.
- **A field has one name wherever a student reads it**: its filter, its
  column, its Group By, its All Filters section, its Settings question
  and its Profile fact (KAN-827). **Workplace**, never Work Model;
  **Salary**, never Salary Range or Pay. The code's own names (`workModel`,
  `?work=`, `pay`) stay. A posting page's Pay section is the posting's own
  heading and stays. A page table has no section heading of its own over
  the toolbar.
- **A card's facts read their value first**
  (`(seeker)/field-styles.ts`, Application Info and Home's rail): the name
  small and grey (`FACT_LABEL`), the value in ink under it (`FACT_VALUE`),
  a missing one a faint dash (`components/ui/missing.tsx`, the Tracker's
  too), and no glyph per field where its name already says it. A card's
  own action is `IconButton place="heading"` (next rule) with a tooltip,
  wherever a card has one, never a glyph with a word.
- **Where a bare glyph button sits sets its size** (`IconButton`'s
  `place`, shown on `/design-kit/buttons`): `heading`, a
  card's or section's own action at its heading's end, 32px round with a
  20px glyph (Experiences' look); `row`, everything else (a row's actions,
  a panel's or dialog's Close and Back, Undo, a filter's Clear), 32px round
  with a 16px glyph. Both draw the grey disc on hover. Never a size class
  at the call site: sizes chosen there drifted (Close came in four sizes).
  The dialogs' and sheets' Close is `place="row"` too. Kept
  apart on purpose: the job card's Save and ⋯ (`glyph`, which sit where a
  bare glyph did), a chip's own small glyphs, the top bar's bell, Scout's
  composer, the editor's toolbar (ghost Buttons beside worded ones) and
  the ground's `soft` buttons (Clear Filters, All Filters, Table
  Settings).
- **One glyph, one meaning.** A glyph the sidebar or another screen uses
  for one thing is never drawn for another, and one thing is never drawn
  with two glyphs. **`/design-kit/icons` lists every glyph the app draws
  with its one meaning**: look there before picking a glyph, and add the new
  use to its group in the same change. The page flags a glyph with two
  meanings, or a meaning with two glyphs, by itself (its To Fix group).
  Each sidebar section and each Experiences page group owns its glyph.
  Scout's intake draws the Experiences page's set.
- **A table's column headings draw one rule under them**: the
  heading row has no border (`STICKY_HEAD`), each heading cell its inset
  rule (`STICKY_TH`), and a frozen heading its rule and its edge together
  (`STICKY_TH_FROZEN`), in `components/fill-page.ts`. A movable column's
  heading fills grey under the pointer and drags from anywhere in it, as
  Notion's do, on a track: its raised copy moves left and right along the
  heading row only, never up or down the page.
- **A grouped table draws the shared heading row** (`GroupHeadingRow`): a
  fold, an optional glyph, the name in ink and its count on the row's
  light band.
- **One row speaks for a table's closed postings** (`ClosedPostingsRow`,
  `components/closed-postings-row.tsx`, the user's pick): under the Posting
  Closed heading, what happened, whose postings, then **Review** (shows the
  jobs under it) and **Remove All N**, bordered and beside the words, so the
  action sits by its reason. No blur over the jobs: it hides what is about
  to go and reads as a paywall. **A job hidden this way is never picked**: Select
  All and the selection bar leave it out, or its Remove would take out jobs
  the student cannot see. A search or a filter shows the jobs.
- **A notice over a table is `ui/notice.tsx`**: one amber band with a
  glyph, one sentence and the actions that settle it, for something that
  waits on the student (written questions, closed postings).

**Named exceptions**, each a control drawn for its place, not a form field:
the resume editor's in-place lines, title rename, size stepper, phone sheet
and skill input (`(seeker)/resumes/[resumeId]/`), which wear the page's own
type; Scout's chat composer; the Experiences editor's bullet boxes with their
drawn mark and the dashed Add Bullet Point (`FIELD_CONTROL` with a left
inset); the filters' searchable combobox and pay box
(`components/filter-controls.tsx`), parts of the pickers themselves; the
company composer's compact location search and screening question rows; the
Pricing page's Monthly / 3 months switch, two native radios so the page
ships no script (the marketing pages do not use `ui/`); and the admin pages,
an internal tool.

**An application or a resume is never picked from a dropdown** (KAN-429).
An application is picked in Choose Application
(`(seeker)/applications/pick-application.tsx`): the Tracker's rows (logo,
role and company, the stage's pill, the day it went in) in a modal with a
search, opened from a Choose Application button and shown once picked as
its logo, role, company and Change. A dropdown of "Company · Role" lines
hid where each application stood and cut long titles short.

**Never a dialog over a dialog** (KAN-429). Where a pick belongs to a
dialog already open, that dialog shows the pick as a step of its own: its
body swaps to the picker, its title and line say what the step asks, a
Back arrow beside the title returns once there is something to return
to, and a pick returns by itself. Create Event does this with
`ApplicationTable`, Choose Application's body; from the Calendar it opens
on that step, since every event is on an application. The form stays
mounted, hidden, under the step, so what was typed survives it. A second
dialog reads as a page laid over a page with only its own close as a way
back. A resume is picked in the flat list every resume dialog shares
(`ResumeLists`, `(seeker)/jobs/resume-picker.tsx`).

**A form opened from a dialog is a step of it too** (KAN-563). In the
Settings modal a row's form (Change Email, Change Password, Delete
Account) takes the section's place as a card with Back beside its title
(`(seeker)/settings/settings-step.tsx`); Back, Cancel, Escape or the nav
return to the section, with its scroll and focus as they were, and the
section stays mounted under the step. The form's buttons follow a
Settings form's rule (left, the primary first), except Delete Account's,
which are every delete's (`ConfirmButtons`: Keep It, then Delete Account).
**The one thing that may
sit inside a dialog is a one-line confirm, and it is a bar, not a
dialog**: Settings' "Discard Your Changes?" runs across the modal's foot
with Keep Editing (which takes the focus) and Discard Changes, and Escape
or a click outside answers Keep Editing. Base UI does not dim a nested
dialog, so one would sit over the card behind it with no edge of its own.

**A dialog keeps 16px from the window at every width, and what scrolls in
it keeps its scrollbar's room.** Both are `data-slot` rules in
`globals.css`, so the vendored dialog stays as generated: the width
carries the margin (so a call site's `sm:max-w-*` cannot drop it), and a
`data-slot="dialog-scroller"` box takes `scrollbar-gutter: stable`, so a
scrollbar never changes its width.
The experience bank's dialogs (`experiences/entry-dialog.tsx`, KAN-740) are
the one exception to the margin: below sm they fill the screen, as a page
would, by setting a width of their own (which merges the vendored `w-full`,
and with it the margin rule, away), and keep the 16px from sm up. Their
steps and questions follow the rules above: the entry form opened from a
section's list is a step with Back, and Delete, Clear All, Delete Section
and Discard Your Changes? are bars across the foot (`ConfirmBar`).

**A tour points; it never blocks** (`CoachMark` in
`components/tour.tsx`, used by the resume editor's Getting Started,
`docs/editor-walkthrough.md`). A step dims the screen but for its
control, lit by a 2px brand ring, the dim being the lit box's own shadow, so
every control still works under it; a white card (`shadow-lift`, 320px) sits
beside the control with where the student is as a brand status badge ("Step
3 of 9", never a grey line of text, never a count the title already says), a
title, one or two sentences, an optional small picture and its buttons: End
Tour at its left, then the step's own (Add Another Job, Skip, Done). A step
that asks the student to try something moves on once they have, never on a
Next, since a Next gets clicked through. **A walkthrough is one path down the
screen, top first**, never a list of places to start (a checklist asks a new
student to choose before they know the screen), and assumes no section holds
one entry. **Show, do not tell**: a
card is a line or two, and a pointing hand taps the control to press, a ring
spreading just past its edge at the tap (`beacon`; never a ring far larger
than the control), never "press +" in words, since people do not read long cards. It steps aside while a dialog is open, and is not drawn below
64rem. The screen holds still under it (no wheel or touch scroll), and each
step scrolls its own control into view as it opens, only when it is off
screen and smoothly, the mark faded out until it lands; the lit box and one
card glide between steps, the words fading in; a done task moves on a moment
after, never in the frame the student acted. A control a step points at carries `data-tour`; a hover-only action
it names shows while lit.

**A sticky footer gets a rule only while content runs under it**
(onboarding's): `border-surface` on its top edge, faded in and out,
so a page with room to spare is never cut in two, and a long one (onboarding's
editor step) shows where the page ends and its bar begins.

**A dialog's middle scrolls; its header and its buttons stay** (KAN-820).
The shared `DialogContent` is a column no taller than the window less 16px
at the top and the foot, and `DialogBody` (`components/shadcn/dialog.tsx`)
is what goes between `DialogHeader` and `DialogFooter`: it alone scrolls,
from edge to edge with its scrollbar's room, and its content lines up with
the header and the footer, so a long list never takes Save below the
window. A form wraps its fields in the body and keeps the footer inside the
form, as a column (`create-event.tsx`). All Filters and the bank's dialogs
use the same body; Settings, with its menu at the left, keeps a layout of
its own around `ScrollEdges`. A dialog with no body scrolls whole. A list that scrolls inside
the body at `max-h-scroll-box` (the resume list, Add Jobs) still does.

**A field's error sits under its field and takes the focus** (KAN-563):
the error names itself to the field through `aria-describedby`, an input
is outlined red (`aria-invalid`), and the focus moves to the first field
that needs a fix, in the form's order (Create Event's Application and
Date, Change Email, Change Password's three fields). An error about the
whole form (the API's answer) stays at the form's foot as an alert.
`DateField` takes `error` for this.

`src/components/ui` and `src/components/shadcn` are not interchangeable. The
first is hand-written from the mockups and is what screens should import. The
second is vendored by `npx shadcn@latest add` for the interactive primitives we
have not built — dialogs, selects, popovers — and is regenerated in place, so
hand edits there are a fork. shadcn's colour roles are aliased onto WorkIt's
tokens at the bottom of `globals.css`, which is why a generated component needs
no restyling — fix the mapping there rather than the component.

Its stock text sizes are bound the same way: `text-xs` is `--text-note` and
`text-sm` is `--text-body`, so a menu row or a select option is body type by
construction and moves when the scale does. WorkIt's own code still writes the
token names, never `text-sm`. Where a vendored piece draws something the scale
has no token for, the call site sets the token: a `Calendar` takes
`[&_.rdp-weekday]:text-note` for its 12.8px weekday row. **A `DialogTitle` is
`text-title` by itself, 20px at 600, and a `SheetTitle` `text-subtitle`**:
both files are forked (`docs/shadcn.md`); stock was 16px medium, a pairing
nothing else uses, and 16px was too small to lead a dialog. `leading-tight`
keeps a long title's lines apart. A call site passes no size or weight, only
layout (`truncate`, `pr-8`), so the titles never differ. `text-base` stays
unbound on purpose: it is the 16px that keeps iOS from zooming into the text
and search fields below sm. `/design-kit/type` shows what each stock size
resolves to.

There is exactly one Button, `shared-ui/button.tsx`, which `ui/button.tsx`
re-exports with its Next.js link (KAN-944; many `ui/` and `shadcn/` parts
are re-exports of `src/shared-ui/` now). It answers to shadcn's variant and
size names (`default`, `secondary`, `ghost`, `destructive`), so a component
pasted from the shadcn docs composes and still looks like WorkIt; one that
asks for `outline` or `link` fails the type check and takes `secondary` or
`ghost`.
Every variant at a size is one box (`sm` 36px, `field` 42px, `lg` 48px), a
text-only one included, and the Button sizes its glyphs to keep it so: an
icon with no `size-*` class is 16px (14px at `inline`), so a glyph never
stretches its button (KAN-249); give an icon a size only when it must differ. `shadcn/button.tsx` is a re-export pointing back at it, and an
ESLint rule keeps app code on the canonical path, as it does for `badge`
and `card`, which are not re-exports. **A secondary button never sits on
`--color-surface`**, its own fill: there it shows only as an outline. The
buttons all but vanish there (KAN-258); put secondary buttons on white (a card, a sheet, the editor's slim bar on
`--color-panel`) or on a tint (the phone editor's bars take
`--color-brand-tint`).

**A filter over a page's items is a dropdown** (`components/field-facet.tsx`,
`FieldFacet`): a small secondary button with the field's glyph and name,
tinted while it holds a pick, over checkbox rows, each option in its own
glyph and colour where it has one, and a cross beside the row to clear it.
None picked shows everything. The Jobs page's row (KAN-823: Workplace and
Job Type, with Role as the Tracker's `SearchFacet` and Location's popover on
the same button and rows), the Applications Tracker's filter row, the
Inbox's Status, Live Activity's Status and the Calendar's Type all draw it,
so filtering looks and works the same on every page. Never a row of chips
for this: it breaks the pattern and grows a line with every option. Chips stay for a choice made in place on a
screen built around it (onboarding's steps, the Jobs page's search chips).

**A panel from the right floats, and nothing behind it blurs** (KAN-429,
the forked `components/shadcn/sheet.tsx`): inset 12px from the window's
edges, with `rounded-shell` corners, a full border and `shadow-lift`, over
a light dim of the page that stays sharp: a full-height slab read as a
different app from the rounded cards, and a blur hid what the panel was
about. The application detail panel (the Calendar's) is the modal one; the
resume editor's panels float the same way below xl with no dim, since the
page under them still works (KAN-576).
**No overlay blurs, a dialog's included** (KAN-563): every overlay is a
dim over a sharp page, a dialog's at 32% ink, a panel's lighter, and Your
Resume Is Ready's the strong one (Dialogs, above). The vendored dialog's `backdrop-blur-xs`
is turned off by a `data-slot` rule in `globals.css`; it hid what a dialog
is about too, as All Filters' list under it.

**A button is a rounded rectangle; a pill is a chip** (KAN-251). A button
acts (saves, opens, sends, goes somewhere); a chip is a choice made in
place: a filter, a toggle, or an answer offered. A badge is a pill too, but
a label, and a segmented control's track is a pill because it is a choice as
well. Two pills act on purpose: the Calendar's Today, drawn to match its
round arrows, and Next Up's date, a badge inside a link to that day on the
Calendar. **A button is 36px, wherever it sits** (`sm`, the
default: pass no size; KAN-1138), a dialog's and a form's included, so no
dialog's button outranks the page's own. Two exceptions: `field` (42px, a
text field's height) only on one line with a text field, as a list's Add
beside its field, and `lg` (48px) only on a page that stands alone
(onboarding, sign-in, not found). The chip, the small segmented control and
the icon buttons beside sm buttons are 36px too. **A button's label never wraps** (KAN-572): the base is
`whitespace-nowrap`, as a chip's is, so a button keeps its size's height;
where a row cannot hold its buttons, the row wraps.
There is exactly one Chip, `shared-ui/chip.tsx` (`ui/chip.tsx` re-exports it with its link), at two sizes: `default` (36px, an
sm button's height, so they line up in a row) and `lg` (42px, a text
field's height, 16px type) for a row of short picks on a
screen built around them (onboarding's Salary presets). A fixed answer on
onboarding's steps is a `ChoiceTile` (`ui/choice-tile.tsx`), a full-width
tile with a box or a dot, not a chip. Two or three answers that are
different paths, not a list of picks, are `ChoiceCard`s
(`ui/choice-card.tsx`) side by side: a big glyph on its own
tint, a title, a line, a check badge (onboarding's "Do you have a
resume?"). A text field that suggests as the student types and keeps
whatever is typed (one value, from a list too long to hold) is a
`SuggestField` (`ui/suggest-field.tsx`: the Education form's
School, Degree and Field of Study); several picks from a list it holds,
shown as pills, stay `SearchPicker`. **A caret promises a list to look
through**: a `SuggestField` takes one (`browse`) only when its list is short
enough to browse (Degree's 25); a long one (12,000 schools) is typed into
with no caret, and a select with a caret is for a closed list, where
nothing else may be typed. Its roles: `choice` with `pressed` for filters and
toggles, `suggestion` for an offered answer, `primary` for the one most
people take, and `ChipLink` for a filter kept in the URL. **A call site
never changes a button's or chip's box**: a `no-restricted-syntax` rule in
`eslint.config.mjs` (BOX_CLASS) refuses a height, padding, radius, type
size, line height or border width in its `className` (as a plain string;
it cannot read `cn()` or a template string), which may only place it or
colour a state, so sizes cannot drift screen by screen. `/design-kit/buttons` shows every size and chip with
its role, and every state of each button, chip and icon button.

**Every control's kit row shows its states** (KAN-564): rest, hover,
focus-visible, disabled and, for a button, busy (disabled, its label saying
what is happening, "Saving…", with no spinner); a field shows empty, filled,
focus, invalid and disabled instead, since it has no hover look. A change
that adds or alters a state edits the kit row in the same change.

Tailwind v4 is configured entirely in `src/app/globals.css` via `@theme static`
— there is no `tailwind.config.js`. The design tokens are in
`src/shared-ui/tokens.css`, which `globals.css` imports and the WorkIt app's
window imports too (KAN-944): add design tokens there. The file also
records two open questions for whoever owns the mockups: the login and app
screens disagree about which hex is a page and which is a card, and the board's
grey "Applied" chip may or may not be a second chip token.
