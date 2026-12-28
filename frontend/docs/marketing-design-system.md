# Marketing design system (KAN-923)

The rules for every page in `app/(landing)/`: the home page, the feature
pages, Pricing, the Resources pages and the legal pages. Set 2026-11-19,
after the user found the site still looked AI-made (the violet glass
buttons, the bordered sign-up buttons, the lavender gradient on cards).
The app's own
screens follow `design.md`, not this file.

## The makeover narrowed to the hero (2026-11-21)

For a day (2026-11-20) the user lifted four rules for a home page
makeover after Loopsii: colour across the page, scenes that hold the
screen, a brand shape language, and objects that carry between sections.
A hero in that look was built, and in the page, above sections still in
this system, the user found it off. The user then kept everything from
the logo strip down and had only the hero redrawn in this system. **So
every rule below is in force**, and the lifted four were never used.
What it taught: a new
look needs the whole page, and one section in it reads as a mistake.

## Principles

1. **Colour lives in the framed boxes** (`StudioBox`), the pipeline's
   four included, and in the hero city's six towers, which are the four
   feature colours on a city drawn in ink and grey (2026-11-23; the old
   hero had a grainy violet ground under glass tiles, off the page since
   2026-11-21). The page and its cards are white,
   ink and grey, and so are its buttons but the main one, which is solid
   WorkIt violet, flat (the user's pick, 2026-11-20). A violet card, a violet shadow or a violet-tinted white
   anywhere else reads as AI-made. **One exception until 2026-11-21, when their
   section was removed, the four product
   tiles** under "One app for every step of applying" (`FeatureJumps`,
   the user's call, 2026-11-20): each is flat in its feature's pale
   tint, its colour mixed 9% into white (14% on hover), the same share
   for all four so none stands out, and its mark ringed in white with a
   slate shadow so the mark's pastel squircle stands off the tint. Grey,
   the four read as alike. Never a fade to white: a colour washing to
   white was the option the user turned down as AI-made. The logo is
   violet wherever it shows. (What is WorkIt drew it as a 3D app icon
   until that section became the hero's headline, 2026-11-23; git history
   has `AppIcon`.)
2. **One accent, used small.** WorkIt violet marks things: a
   check, Plus's limit pills, the slop word. It
   fills no card, and no button but the main one (principle 1). Two
   exceptions: the closing call to action's violet blend at 22%
   (`ClosingCta` on the home page), and a selected item in a
   set the visitor clicks through, whose fill is the pale `brand-tint`
   (its glyph on solid `brand`, no edge), as a selected row is in the app.
   The problems hub's open card used it for a day and read as off theme
   (the user's call, 2026-11-20); its open row is ink over a line.
3. **A heading stands alone.** No small label above a section heading
   (an "eyebrow"): the violet ones over every heading read as a template,
   and the user had them all removed. `SectionHeading` takes no eyebrow.
4. **Value before hue.** Check a screen in greyscale: the surfaces that
   must separate need distinct lightness, and the main action must be the
   strongest contrast in its area. The home hero once had every surface
   between 94% and 100% lightness (pairs at 1.01 to 1.11 contrast) and read
   as a loading skeleton; a different hue did not fix it, a lightness step
   did. Keep one colour temperature per area: violet-tinted greys with
   violet, never a cool grey beside a violet tint.
5. **Size carries hierarchy, not weight.** Every heading is weight 500;
   the steps of `TYPE` do the work.
6. **Motion stays in its box.** No scene fills the screen; a loop has a
   pause; a reveal plays once. Nothing pins: a product section's rows
   open one after another on their own (`product-accordion.tsx`).
7. **Reuse before drawing.** Every role below is one class or one
   component. A page may not invent a sixth button or a second card.

## Colour roles

| Role | Token | Use |
| --- | --- | --- |
| Ink | `--color-ink` #121a28 | Headings, the featured plan |
| Body | `--color-ink-muted` | Lead lines, body copy |
| Meta | `--color-ink-meta` | Subtitles, captions, secondary rows |
| Page | white | Every page's ground |
| Hairline | `--mk-hairline` (slate at 8%) | A card's edge, drawn as a shadow |
| Accent | `--color-landing-brand-*`, `--color-brand` | Small marks only (principle 2) |
| Feature colours | `features/catalog.ts` (`tint`, `glow`, `onGlow`): blue (Resume Builder), green (Job Matching), warm gold (Auto Apply, `--color-gold`), pink (Application Tracker) | Inside that feature's box and on its mark. No feature is violet: violet is the brand's (2026-11-21). Evenly spread on the colour wheel, and no two boxes share a blend neighbour (2026-11-23: a peach orange for Job Matching drifted into the Tracker's pink) |
| Hero ground | `.hero-ground`: deeper violets in the corners, lighter along the edges, a pale pool behind the headline, grey noise in overlay | The old hero board's panel (`hero-board.tsx`, unmounted); one hue family |
| Empty tile | `.hero-tile`: frosted glass (a faint white, a 14px blur, a white hairline, a brighter top edge) | The old hero board's tiles that are not lit |
| Headline tile | `.hero-copy`: solid white, a slate shadow | The old hero board's brightest surface and its one tile that is not glass; ink text, the Google pair on it |
| Lit tile | `.board-lit`: near-white glass over the tile's frost, a white edge, a slate shadow; ink text, the match in the app's own colours | The old hero board's fits |

Shadows are slate, never violet: `--mk-shadow-card` for a card resting on
the page, `--mk-shadow-float` for UI floating over colour (a mock card in a
box, a chip, a pill, a white button on a fill).

## Type

`TYPE` in `layout-parts.tsx`. Plus Jakarta Sans for headings, Inter for
everything else. A product's heading was Newsreader, the site's only
serif; the user found it fancy and out of place (2026-11-20), so it is
Jakarta too and the face is gone.

| Step | Face | Desktop / phone | Use |
| --- | --- | --- | --- |
| `display` | Jakarta 500 | 72 / 40 | A page's h1 (home, feature, Pricing, Resources) |
| `chapter` | Jakarta 500 | 56 / 34 | `SectionHeading` (hiring systems' too), the closing call to action, the statement |
| `product` | Jakarta 500 | 44 / 30 | A product section's h2 only, two lines at every width (30 to 40 characters, 12em) |
| `card` | Jakarta 500 | 28 / 24 | A card's heading |
| `item` | Jakarta 500 | 18 | A row's title (the product accordion) |
| `lead` | Inter 400 | 19 / 18 | The line under a display or chapter heading |
| `eyebrow` | Inter 600, capitals, 0.08em | 12 | A small grey line (the logo strip's, a journey step's); never a label above a heading |

No gradient text (Pricing's ink-to-violet headline went). No full stop on a
section heading; a hero line may keep one.

## Shape and space

- **Corners nest**: an outer corner is the inner corner plus the padding
  between them, so the curves run parallel. Tiles and framed boxes are
  16px (`rounded-2xl`); a card holding one 12px in is 28px; panels
  (`PANEL`, the footer included) are 24px on a phone and 28px from sm,
  where they held the old hero board's tiles 8px and 12px in. Buttons keep
  `rounded-control`; pills are full. Panels were 48px from lg, which the
  user found too round beside the tiles.
- Width: `CONTAINER`, held to `--page` (globals.css): content up to 90rem
  wide, with 4rem beside it from 76rem of window up. A reading column is
  max-w-2xl, a chapter heading max-w-3xl. The home hero alone fills the
  panel edge to edge. After claude.com/download, whose content is 90rem
  wide with 4rem beside it (the user, 2026-12-24: the 72rem page left the
  pictures no room). The header, the footer and the sign-in frame
  (`components/grid-frame.tsx`) read the same `--page`, so the rails stand
  in one place on every page: never write a width of your own there.
- A picture beside its words takes the wider column from xl: 7 parts to
  the words' 5 (`WORDS_FIRST`, `PICTURE_FIRST` in layout-parts.tsx). The
  words never go under 30.5rem, or a product's headline takes three lines.
- Section rhythm: `py-16 sm:py-24 lg:py-32` for a product section,
  `py-20 sm:py-28 lg:py-32` for a chapter.

## Components

### Buttons (`buttons.tsx`)

| Role | Component | Look |
| --- | --- | --- |
| Primary | `PrimaryButton` (`.primary-btn`) | Solid WorkIt violet, flat, white label, a step deeper on hover; never a gradient, glass or glow. It ends in an arrow on a small flat square tile, the grid's square; on hover the arrow leaves right as a second comes in from the left (2026-11-21) |
| Secondary | `SecondaryButton` | Slate at 6%, ink label, no border |
| On a fill | `OnFillButton` | White, ink label, `--mk-shadow-float`, no border |

Two heights only: `md` 44px, `lg` 48px. The header's Get started and Open
WorkIt are primary; Log in is plain text, as the links are, and secondary
in the phone menu. No glass, no gradient, no outline.

**A hero has one call to action** (`GetStartedButton`, KAN-1126): Get
started for free, `lg`, or Open WorkIt for a signed-in student. Another
offer is a header link, never a second button or a line under it: the
home hero's Also available for Mac went (the user's call, 2026-12-24).
`/download` is the one exception: its two buttons are the two systems the
app is for.

### The header (`header.tsx`, `floating-header.tsx`)

The drafting grid's top row (2026-11-21). It spans the window: clear at
the page's top, white with a blur and a hairline along its foot once the
page scrolls. On a page that draws the grid, from lg up, the hairline
shows at the top too, the grid's rails run through the bar, and an ink
square marks where each meets the foot; the home hero's frame hangs from
that line. A page with no grid gets the bar without the marks. It was a
rounded white panel with a shadow, inset from the window, which read as
another site's bar. Its menu panels are solid white with a
hairline edge and a deep, close shadow, and hang 8px under the foot line:
at 90% white with a blur and a 5% edge, made for a coloured hero, a panel
was white on white over the white page (the user's catch, 2026-11-21).

### The Google sign-up button (`social-sign-up.tsx`)

Google's own neutral theme: #F2F2F2 fill, no stroke, #1F1F1F Google Sans
Medium, the full-colour G. LinkedIn's takes the same treatment, its tile
with a white "in", but no screen draws it since 2026-12-24
(`docs/auth.md`). Always followed by "Or sign up with email". It is the
guidelines' only theme with no border: the light theme (white with a
#747775 stroke) read as a bordered button, and the dark theme was too
heavy. It is on the closing call to action, /login and /signup; the
heroes have one Get started instead (KAN-1126).

### The pipeline (`hero-pipeline.tsx`, under That's why WorkIt exists since 2026-11-23)

The first screen: the headline, its line and its call to action centred on
the white page, in the drafting grid's frame, and under them the whole
pipeline as four cells of that grid, one per product in the order a
search meets them (Resume Builder, Job Matching, Auto Apply, Application
Tracker). A cell is the product's mark and name over one `StudioBox` on
the product's own sky, the same sky its section uses further down, so the
hero reads as the page's contents.

- **One application runs through all four** (`followedJob`): its resume
  reworded, its match, its form with Submit left to the student, its row
  in the tracker.
- **Real words, never grey bars for text** (the user's call, 2026-12-24).
  **A resume page is the exception, in every picture** (also theirs, the
  same day: "using grey pill lines for content from now on"): it is read as
  a shape, so its lines are grey pills under a real name and real headings,
  and the one line a picture is about is a brand pill (`Line`, `LineRow`,
  `LineBullet` and `LineName` in `visuals/resume-page.tsx`). The app's own
  controls and messages stay in words.
  A small picture holds one piece of the app close up, not a whole screen
  shrunk, and shows what it was, then what it became.
- **A glass frame, and one piece that steps out of it** (2026-12-24, the
  user: "they still look kind of boring"). The card sits in a clear band
  with a bright rim (`.pipe-glass`, the demo's bezel below at this size);
  the piece the scene is about (the reworded line, the match ring, Submit,
  the row that moved) is larger, crosses the frame's edge on the scene's
  one strong shadow and rises as it changes. **One focal point a picture.**
  A glint crosses the frame once, as the scene lands.
- **It plays as a wave** (2026-12-08): each cell's scene plays over
  1.6s while a line in the product's colour fills along its top rule (the
  product rows' fill line), each cell 0.25s after the one before, so all
  four payoffs show within about 3s of arriving; they hold, then clear
  and refill in the same wave. One cell at a time, the last payoff came
  14.5s in, after a skimmer had scrolled on: a timed reveal ends in the
  time a skimmer gives it. Overlap alone did not read as faster: with
  2.4s scenes the wave felt the same speed, since the eye follows one
  cell, so a piece moves in 0.2 to 0.4s, as a control does. CSS
  only, opacity and transform, stopped off screen, finished and still
  with reduced motion.
- **The entrance draws the grid, with no fades** (the `load-*` rules in
  landing.css): the header drops down from above as one bar, the words rise from behind their own foot, the
  rails draw, the ink squares pop as lines reach them, each cell is
  dragged out from its corner like a frame in a design tool with an ink
  square as its handle, and each scene starts as its frame closes,
  about 1.7s. A
  clip and a translate, never opacity or a blur: a fade-in reads as
  AI-made. Never a loading screen.
- **The grid is the page's**: the frame is `DraftLines` (`first`: it hangs
  from the header's foot line, which the header draws), and the
  cells' rule and dividers are the same hairline with the same ink
  squares at each crossing.
- **Each cell is a link** to its product's section, and on a phone the
  cells are one row that swipes sideways, so a scene's words stay
  readable.
- **A signed-in student** sees one Open WorkIt in place of the sign-up
  pair, as in the header.
- **Scenes are in em**: drawn at 252 × 201px, scaled by the box's own
  width, so a phone's 165px box holds the same picture. Below lg the
  cells are two by two and the lines are off.

Why it has this shape: it replaced a tile grid that told Job Matching's
story alone, and then a mosaic in another look (above). A hero built
from this system's own parts needed no new rule.

### The hero city (`hero-city.tsx`, `city-model.ts`)

The home hero's picture since 2026-11-23, the old page's skyline redrawn
for this system. Rules:

- **Ink and paper.** Buildings are white with two cool greys and slate
  hairlines (`LOOK`), one temperature, solid, with distance as a white
  wash. No violet, no glow, no streak of light.
- **Colour is a job that fits.** Only the towers are coloured, in the
  four feature colours (`MESH`, at 72% over white), and every one sends
  up a job card. A coloured tower with no card is not drawn.
- **The card is the app's.** White, the float shadow, the posting's
  logo, role and company, and the match as ring, share and band. Its lead
  ends on an ink square, the grid's mark.
- **Motion.** The ground opens from the centre and the layers rise from
  behind the hero's foot line; a tower grows by a scale and its card
  pops by one. No fade. Transforms on HTML boxes only.
- **It stands on the frame's foot line** and runs off the window's sides,
  with no side fade. The hero's frame is drawn behind it: the side lines
  show in the sky and pass behind the buildings.
- **Grey first.** No tower is up while the city arrives; the first grows
  2.2s after.

### The old home hero's grid (`hero-board.tsx`, unmounted)

Off the home page since 2026-11-20: it told Job Matching's story alone.
Kept in the folder; it may go on that product's page.


The first screen and nothing else: a grainy violet panel the screen's
height, filled edge to edge by frosted glass tiles. The headline sits in
one large solid white tile in the middle, the brightest surface.
Postings light up as bright glass cards one at a time, each on a
different tile in a shuffled order (never two neighbours, never the same
posting twice in a row) that starts at a random tile each visit, the
first 1.5 s after load, each a real employer, the
role and the match's strength in the app's bands ("Excellent Match" or
"Good Match", from `lib/match.ts`) behind the app's own 14px match ring
(`MatchGlyph`), over a slim bar in the band's colour that fills, the
percentage at its end, set in the Jobs page job card's weights (role
medium, company regular, band semibold) in ink. A match anywhere on the
marketing pages says its band first: a bare number does not tell a
student whether to apply. Columns follow the screen's shape so the tiles
stay near square. The four features follow below, in their own section.

A lit tile holds **two groups, by proximity**: the job (company, role)
at the top and the verdict (band, bar, percentage) at the foot. The gap
between them is at least 10px and the gap inside the verdict 4px, so the
band reads with its bar. At 6px each way the band read as part of the
role. The role takes two lines, one or none by the tile's height, and
never shrinks into the verdict.

The glass costs little because its blur reads a still ground: only the
lit layer inside each tile changes, and it has no blur of its own (a
tile with a backdrop filter is the backdrop root of its content, so a
second blur would see nothing).

### Cards

- **`.surface-card`**: white, `--mk-shadow-card`. Every solid card: a
  feature page's steps and related cards, Pricing's Pro plan, and the
  unmounted scenes' cards (the old hero's feature card, the journey's
  steps). Carries no `ring-*` or `shadow-*`
  utility.
- **`.glass-card`**: frosted white over colour (a story's scene title,
  Pricing's board). Neutral; never tinted.
- **Mock UI inside a box**: `bg-white rounded-2xl` with
  `--mk-shadow-float`.
- Paper (a resume) stays flat paper.

### `StudioBox` (`layout-parts.tsx`)

The frame for every picture and animation (the problems' visuals stand on
a dusty blue of their own, `BEFORE_WORKIT`: they show the search as it is,
not a WorkIt feature, so they take no feature's sky and no violet; the
user's call, 2026-12-24): 16px corners, a feature's
`studioGround` (a blend of neighbouring colours since 2026-11-21,
after the user's reference: the feature's colour, a neighbour hue pooled
in the lower left, another in the upper right, a pale streak between;
one colour fading to white read as AI-made; at pastel strength, 46% of
each colour over white, the user's pick over full strength, which was
louder than the headline) and no grain (the user had it removed once the
grounds were pastel)
(`.studio-box` is a name only now: its grey noise went, and ruled lines
across it were taken out before, the user found them odd over the
gradients). One picture
per box; the UI inside floats on it.

Before the blend (2026-11-21), the ground was a sky in the feature's one
colour, after Calendly's boxes:

| Where | Ground |
| --- | --- |
| Top | The colour at 24% over white |
| Middle (about 42%) | The colour at 7%, near white, with a bright white band behind the card, like a horizon |
| Lower (72%) | The colour at 38% |
| Foot | The colour at full strength, 10% toward ink |

Why it works where the blobs did not: one hue and one light. Value runs
from light to deep in one direction, so the box has depth and the white
card reads as lit from above; the old ground was four blobs (one in a
second colour) at one lightness, with no source and no direction, which
read as muddy. Nothing writes straight on the lower fifth: no one text
colour holds 4.5:1 on every foot (ink fails on the blue, violet and pink;
white fails on the green). Text there sits on a card or a pill.

### The drafting grid (`draft-lines.tsx`, `.draft` in landing.css)

Faint slate hairlines with a small ink square where they cross, as a
drawing's registration marks, after Loopsii's frames (the user's picks,
2026-11-20: first for the tools collapse, then "grid frame everywhere").
Every section between the hero and the footer is framed: the problems,
That's why WorkIt exists and each product section (`page.tsx`). Each frame is two lines
across the window at the block's top and foot and two down its sides.

- **One rail.** Every frame's sides sit 1.5rem outside the container's
  content, so the side lines run in one line down the page, and they run
  6rem past each frame, so the rail joins across the gap between two
  framed sections (That's why WorkIt exists is a window tall, so its rails
  run to its own edges, `--rail`). At different offsets the sides jumped from section to
  section, and at 2.5rem the rail broke between the product sections.
- **It takes no room.** `DraftLines` is absolutely placed `gap` above
  and below its block, inside a `relative` parent that spans the
  container's width; nothing shifts, and the problems section still fits
  one screen. Content the frame sits behind must be positioned
  (`relative`), or the absolutely placed lines draw over it.
- **From lg up.** Below it the side lines ran along the window's edge.
- **Neutral**, never a feature's colour. The hero's frame is the page's
  first (`DraftLines first`): its side lines start at its top line, where
  every other frame's run 6rem above to join the frame before, since up
  there they crossed the header. The hero's own cell lines (`.pipe-lines`)
  use the same hairline and squares.

### The problems (`problems.tsx`)

The problems of a search, on the white page in the drafting grid's frame:
one list of six rows on the left, one large picture of the open row on the
right in a `StudioBox` on a dusty blue (`BEFORE_WORKIT`), never a feature's
colour and never violet. Only the open row shows its line, and a rule in
ink fills along its foot, as the product sections' rows do. Until
2026-12-24 it was a flat grey band with three cards on each side of a
darker grey stage under a dot grid: three greys a tenth apart read as
washed out, the eye had no one way to go, and the open card's outline read
as a loading spinner (the user's call). **The picture is
the section's one place for colour** (2026-11-21): each of the six is drawn
as the real kind of app it stands for, in that app's own kind of colour
(a spreadsheet's green, a mail app's blue, a file list's selection, red
PDF icons, amber for what has gone stale), never WorkIt's violet and
never a real product's logo or name. In greys alone the section read
as boring. One picture moves for good: the browser's four tabs take turns,
each a company's job board on the hiring system that company is on
(`frontend/CLAUDE.md`, the problems). **Mock UI in a picture follows
four rules** (2026-11-21, after a review of all six): one type system for
the whole set (`T` in problem-scenes.tsx: five roles, two weights, one
case), so things that take turns in one place differ by layout and
never by type; one hairline and one control edge; a semantic colour
means one thing everywhere (amber is "this has sat too long"); and the
story is told with what the real app shows, never with a caption laid
over it. Its sourced figure,
an outlined strip with no fill and its number in ink, is archived
(2026-11-21, `problem-stat.tsx`). **It was dark for a
day** (2026-11-20): the ink with a slate pool and dots read as the stock
dark section of an AI-made site, and a flat near-black then read as out
of nowhere, the one dark block between two white sections (the user's
catches). The footer is light grey for the same reason (`--mk-mist`), so
the page has no dark block. It is the search before WorkIt, the chapter
the product sections answer.

### The product pictures (`features/visuals/scene.tsx`, 2026-12-24)

One picture per product row, the same on the home page and the feature
page: sixteen, four for each product, all built (2026-12-24).

- **Show the tool, not a card about it.** The editor's picture is the
  editor. The still pictures before it were loose cards, and the user saw
  "no tools or editor related assets".
- **Place each thing where the app places it** (2026-12-24, the user:
  "proper placement like in the editor"): the page in the middle of the
  desk, page 2 under page 1, a line's handle in the page's margin, the
  message at the bottom right. Read the screen's code for when a control
  shows, too: Fit to One Page was drawn on a resume that already fit, and
  "Fits on one page" is a message the app never had.
- **Fill the window with the thing it is about** (the user, the same day:
  "too much white space around the resume"). The page is as wide as the
  desk, and shrinks as a panel opens, which is the app's own Fit Width.
- **An automatic change looks like a careful editor's.** Fit to One Page
  first showed two whole lines cut, and the user read it as if it "deleted
  a whole section". It now drops a few words, closes the spacing and takes
  half a point off the text, one at a time, each marked where it happens
  and listed with its own undo.
- **One story, not three tricks.** Each step causes the next, on one line
  the eye can follow.
- **Only what the app has, under the app's own names.** Check the screen's
  code before drawing a control.
- **A square canvas of 30em** whose em comes from the box's height, in a
  wider box (3:2; beside a product's rows from lg, as tall as the rows and
  heading, never taller), so the ground shows either side of it: nothing is
  scaled as a picture, so words stay sharp. A word to be read is 0.66em or
  more (about 12px on a laptop, 7.5px on a phone).
- **One glass frame and one lifted piece**, on the stronger sky
  (`GLASS_SKY`), as in the pipeline.
- **It plays its story, rests on its best frame, and loops** (the
  user, 2026-12-24; `useReplay`). A story is 6 to 16 seconds. While the home page's rows turn on their
  own each plays once. A loop needs a way to pause it (WCAG 2.2.2), which
  these pages do not have yet. The
  scene is drawn finished and each piece says where it came from, so with
  no script or with reduced motion that frame is what shows. The Resume
  Builder's first picture runs two stories, one after the other, about 9 s,
  and its second is one sitting in the editor, about 16 s (each section's
  `turn` keeps its row open for it).
- **Slow enough to follow** (2026-12-24, the user: "a little too quick for
  a user to follow"): a change the app makes by itself takes about 1.7 s,
  in three beats: its name, its mark on the page, the change. Show the
  bigger actions too (a whole section moved, a section added), not only the
  smallest one.
- **Show the process, one thing at a time** (2026-12-24, the user:
  "everything is thrown at you without showing a process"). A scene opens
  on the student's first action, not on the result; the result comes last;
  and a piece that moves from one side to the other is seen the whole way.
- **The cursor is a computer's own, in the right state** (`Cursor`): white
  with a black edge; an arrow, a pointing hand on a button, an open then a
  closed hand on what is dragged, a text cursor over text.
- **A keyword is one solid tag, everywhere** (`Keyword`,
  `visuals/keyword.tsx`; the user, 2026-12-24: keywords "can look a little
  more special"): a blue tag a light runs over as it lands, the one word
  among a resume's grey pills.
- **The page alone, in one window** (the user, 2026-12-24): no app sidebar,
  no title bar, and columns with air between them.
- **A story starts where the student starts, and a dialog opens over the
  page that shows once it closes** (the user, 2026-12-24, on the Tracker's
  first picture).
- **A resume page has a letter page's shape** (8.5 by 11), at any size.
- **A resume is set in Latin Modern** (`RESUME_FACE`), as the app prints
  it, never in a stand-in serif.

### The demo's glass frame (removed 2026-11-23, its look back in the pipeline 2026-12-24)

The product demo's placeholder and its frosted bezel (`.demo-glass`) went:
the page's largest picture was empty. The four pipeline cells stand under
"That's why WorkIt exists" now. **Never a placeholder in a page's largest
picture.**

### Pills and chips

- `HERO_PILL`: frosted white, `--mk-shadow-float`, the pill above a
  feature page's, Pricing's and a Resources page's h1. The home hero has
  none (the user had it removed).
- A feature chip: `FeatureIcon` (the feature's mark, below) plus the
  feature's name, ink text.
- `SoonChip` for anything not built yet.

### Feature marks (`features/feature-marks.tsx`)

Each feature has its own mark, after Calendly's product icons: a small
piece of the feature's real screen on a squircle (a square with
continuous curves) in the feature's colour. The user picked each from
three rounds of sketches:

| Feature | Mark | Why it reads |
| --- | --- | --- |
| Resume Builder | A resume page, its last line in the full blue (the tailored one) | The thing the feature makes |
| Job Matching | The app's match ring, its arc at 91% in the match's green, with a check inside | The match itself, the ring a student sees on every job card (the user's pick, 2026-11-20); 91% is the followed Stripe application's match. A card with the score over two ticked skills held too much to read as matching, and a job card with a ring badge read as off |
| Auto Apply | A grid of four forms, three filled and checked, the last still filling | Several applications filling at once (the user's pick, 2026-11-20); a stack of forms with one check came before, and its faint back forms read as one form |
| Application Tracker | A table: a header row, column lines and a status column of stage pills (applied, interview, offer) | The tracker is a spreadsheet of applications; a list of rows with pills read as off, and a board would show the archived board view |

Rules: one colour family per mark, from the feature's token (the ground
at 24% over white, text-like bars mixed toward ink, white pieces on top);
drawn on a 48 grid; legible at 24px, the smallest size (`FeatureIcon`
`sm`; `md` is 36px). Generic glyphs on solid colour tiles (a file, a
target, a bolt, a kanban) came before, and the user found them generic.
The Resources menu still draws glyph tiles on one neutral colour.

### Tabs

The old hero's feature tabs (`hero-features.tsx`, unmounted): a slate-at-5% track, the open tab a white pill
that slides (`layoutId`), each tab with its feature's mark (softer while
closed). Below sm only the open tab shows its label. The track is
`isolate`, so the pill's `-z-10` stays above the track's grey; without it
the pill painted under the grey and the open tab did not show.

## Motion

**Arrivals use the grid's vocabulary** (2026-11-21): a line grows by a
scale, an ink square pops, and a piece comes out from behind an edge (a
clip paired with a translate). Never an opacity fade or a blur, which read
as AI-made. Every `DraftLines` frame draws itself as it arrives, so each
framed section has a transition; every `SectionHeading` rises from behind its own foot
(`.rise` under an `Arrive`). In time on arrival, never scrubbed by the
scroll.

`frontend/CLAUDE.md` holds the rules (reduced motion, scroll
performance). In short: stories loop only on screen; reveals play once
(`Arrive`); the product sections' rows turn on a timer that a click
stops (a line fills along a row's foot); the problems hub's rows turn
on the same line, which the mouse or keyboard focus on the open row holds
and a click starts again; a panel runs one clock, never two; no shine
sweeps or glows. Nothing pins or follows the scroll frame
by frame but the entrances (`GrowIn`'s scale). A pinned tools collapse into the four product tiles was built and
taken out the same day (2026-11-20): the user found its examples in the
way.
There is no Pause Animations button since the user had it removed, which
leaves WCAG 2.2.2 open (frontend/CLAUDE.md says what).

Motion shows what the product does, in the order it happens: the hero
city's towers rise for a fit and send up its posting, and a product
picture plays its story. Every loop runs on opacity and
transform only (off the main thread) and shares its element's cycle; a
number that counts up or a stroke that
draws would run on the main thread for the whole loop, so a fill is a
translate inside a clipped track.

## What was removed, and why

| Was | Now | Why |
| --- | --- | --- |
| `.glass-btn` violet gradient glass | `.primary-btn` solid ink, then solid flat violet | Read as AI-made; low contrast. Ink went once it was the page's only dark mark |
| Outline button with a violet edge | `SecondaryButton`, soft grey fill | Borders everywhere read as a template |
| Google light theme, grey border | Google neutral theme, no border | Bordered buttons looked AI-made; the dark theme was too heavy |
| Violet, blue and pink mesh gradient hero | A grid of square tiles that light up | Too close to Calendly's, no feel |
| A board of wide grey posting cards | Square tiles that light up | Less satisfying than the sketch of a grid |
| A grid capped at 84rem, features inside the hero | A one-screen hero filled edge to edge; features below | Bare grey margins on a wide screen; the next section showed |
| Glass tiles and a grainy ground, first turned down for solid violet lit tiles with white text on a flat brand-100 panel | Frosted glass tiles over a grainy violet ground (`.hero-ground`), lit tiles as bright glass cards in ink | The user did not like the solid cards and asked again; the cost worry did not hold (the blur reads a still ground: 8.4ms frames, none over 20ms) |
| Product rows that opened on a click, one "Explore" link by the heading | Calendly's rows: an icon and an arrow link per row to its deep dive | The user pointed back to Calendly |
| A sticky heading with the rows scrolling up beneath it | The whole section pinned at the screen's middle, the scroll opening one row at a time, a line filling under the open row | The section went to the top and then the list moved inside it, and a row's title was cut by the heading; the user found it broken |
| Ruled white lines across framed boxes | Grain only, then no texture (2026-11-21) | Looked odd over the gradients; the grain read as dirt on the pastel grounds |
| Generic glyphs on solid colour tiles (a file, a target, a bolt, a kanban) | Each feature's own mark: a piece of its screen on a squircle | Generic; the user pointed to Calendly's product icons |
| The journey ("One application, start to finish"), the statement, the home page's closing section | Applying as it is (`problems.tsx`: six problems in one list beside one large picture; its one sourced figure is archived, `problem-stat.tsx`), You stay in control (`control.tsx`) | The four features three times over and no why; a page should say who it is for and what it fixes before how |
| Blobs of a feature's colour and a second colour over its tint | A sky in one colour, light to deep, with a horizon band | Flat and muddy beside Calendly's boxes: no light, no direction |
| A violet label (eyebrow) above every section heading | The heading alone | Read as a template; the user had them all removed |
| 48px panel corners | Nested corners: 16px tiles, 28px cards and panels | Too round beside the tiles |
| Grey ground, white tiles, a lavender headline tile, pastel lit tiles with violet text | Violet ground, receding tiles, a white headline tile, lit tiles that stand out | Every surface at 94 to 100% lightness: no hierarchy, a loading-skeleton look |
| `.gloss-card`, white shading to lavender, violet shadows | `.surface-card`, white and slate | "The purple gradient on cards" |
| `.glass-card` tinted violet with a violet ring | Neutral frosted white | Same |
| Pricing's violet gradient Plus card and its shine | Solid ink card | Same; the shine was decoration |
| Pricing's gradient headline and violet capital pill | `TYPE.display`, `HERO_PILL` | One h1 and one pill on every page |
| Violet shadows on mock UI | `--mk-shadow-float` | Principle 1 |

Still violet on purpose: the primary button, the closing call to action's blend, checks, Plus's limit pills, the billing toggle's selected tab, the "Save 20%" chip and the slop
word. The unmounted scenes (the old hero board, bridge, pinned tour, 3D
pipeline, applications route) keep their old styles; restyle one before it returns.
