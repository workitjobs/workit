# CLAUDE.md — shared UI

Loaded on top of `frontend/CLAUDE.md` when you work in this folder.

## What this folder is

The one copy of WorkIt's UI that both front ends draw (KAN-944,
`../../../docs/shared_ui.md`): the website (this Next.js app) and WorkIt
Auto Apply's window (`apply-agent/window/`, Vite). A change here changes
both. It holds the design tokens (`tokens.css`), the class helper
(`cn.ts`), the match tiers (`match.ts`), the text roles and the page
table's classes (`text-roles.ts`, `fill-page.ts`), and the parts that
need only React: `Notice`, `EmptyState`, `Card`, `MatchBadge`, shadcn's
table cells (`table.tsx`) and the group heading (`table-group.tsx`); and
the parts on Base UI: `Button`, `Checkbox`, `Switch` (shadcn's, which
the window's Settings draws for every on/off setting, 2026-12-23), `Tooltip` and
`Tip`, the dropdown menu, the selection bar, `SegmentedToggle` and `TabButtons`; the
icons (`icons.tsx`, `custom-icons.tsx`, `sparkle-icon.tsx`); and the
filter controls: `SearchField`, `SortMenu`, `FieldFacet`, `SearchFacet`,
`AllFiltersButton` and `ClearFiltersButton`, `TableSettingsMenu` with
`GroupByOptions`, All Filters' dialog, its chips and `SearchPicker`, with
`IconButton`, `Chip`, `check-row` and shadcn's dialog, skeleton,
combobox, input group, input and text area. `ScrollEdges`
(`scroll-edges.tsx`, KAN-1138) is the frame around a box that scrolls: a
line at its top or foot only while content runs past that edge
(`docs/design.md`, "Dialogs").

**The seeker shell is here too** (2026-12-02, D36: the app draws the
website's rail and top bar): the rail (`app-sidebar.tsx` on shadcn's
`sidebar.tsx`, with `sheet.tsx`, `separator.tsx`, `use-mobile.ts` and
`hover-sidebar.tsx`), `shell.tsx` (the rail's rows, `seekerRail`; the bar,
`TopBar`, `BAR_TITLE` and `BAR_ICON`; the account chip; `RailCount`; the
frame's classes), the page's gutter (`gutter.ts`, `PAGE_GUTTER`: the bar
takes the gutter every website page takes, so its title and account line
up with the page's edges, KAN-1069; the website reads it as
`SEEKER_GUTTER`), the bell (`notifications-menu.tsx`,
`notifications-bell.tsx`, `notification-items.ts`, `notification-groups.ts`,
on `popover.tsx` and `badge.tsx`), the account menu (`account-menu.tsx`,
with `avatar.tsx` and `logo.tsx`) and Home's title, the greeting
(`greeting.tsx`), which the window's bar draws over the website's Home. The website's `(seeker)/layout.tsx`
and the window's `app.tsx` build the same frame from them. The rail
takes the window's own parts as props, which the website never passes:
`brand`, its top cell (the Mac's buttons, or `RailMark` where they are
not), and `foot`, controls at its foot (`RailFootTile`s: the window's
Mode and Usage, 2026-12-02). A part only the window draws goes in by a
prop like these, never as a branch inside the rail.

**The CSS both apps draw is here too** (2026-12-01): `tokens.css` (the
design kit), `shadcn-roles.css` (shadcn's role names on the tokens:
without them a ticked shared `Checkbox` had no fill in the window) and
`base.css` (the `dark` variant bound to a class nothing sets, so the
window doesn't follow the Mac's dark mode; the base layer, whose
`* { border-border }` the window lacked, so every table rule drew in
ink; the hit area; the vendored checkbox, dialog and slider; no scroll
bounces, which the window lacked until 2026-12-03, so a hard scroll
bounced its rail and bar). **A scroll box blocks the bounce only on the
axis it scrolls** (2026-12-09): `overscroll-behavior: none` also stops a
scroll passing on to the page, and Chrome holds the wheel in a box that has
it even with nothing to scroll, so a table that scrolls only sideways
blocked the page's scroll under the pointer on every admin page and on a
phone's Tracker. Sideways boxes take x alone; a box that scrolls up and
down at some widths only adds `overscroll-none` at that width, as
`TABLE_FILL` does (the reasons are in `base.css`). Each app
imports the three in that order, after `tailwindcss`, `tw-animate-css`
and `shadcn/tailwind.css`. The website's scrollbars and the marketing
pages' `font-display` stay in `globals.css`.

**A part with a Next.js link is split** (2026-12-01): the part and its
look are here, and its link version stays in the website, built from
what this file exports: `ButtonLink` (`components/ui/button.tsx`, from
`buttonClasses`), `SegmentedLinks` (`components/ui/segmented-control.tsx`,
from `TRACK`, `SIZES`, `itemClass` and `Thumb`), `TabLinks`
(`components/ui/tabs.tsx`, from `tabRowClasses`, `tabClasses`, `TabThumb`
and `TabFrame`, which draw tabs as the small `SegmentedToggle`, 2026-12-21) and
`ChipLink` (`components/ui/chip.tsx`). So is a part that reads the
website's data: the answer bank's question glyphs (`answerIcon`) stay in
`components/icons.tsx`, which re-exports the shared icons. Each of
those website files re-exports the rest, so no import changed.

It sits inside `frontend/`, not at the repo's top, on purpose
(2026-12-01). The website's build reads no file above `frontend/`:
Turbopack refused `../shared-ui/tokens.css` ("leaves the filesystem
root"), and with `turbopack.root` set to the repo's top the Cloudflare
build (OpenNext) failed, since it takes the app's root from the folder of
`package-lock.json`. The window's Vite build reads files anywhere, so the
window reaches in here instead.

## Rules

- **Nothing here imports Next** (`next/*`, `server-only`, `"use server"`,
  `@/lib/api`), nor anything only the website has. The window bundles
  these files and has no Next. **What is Next's comes in as a prop**:
  `Card` takes `linkAs`, and the website's `components/ui/card.tsx`
  passes next/link's `Link`; the window passes none, for a plain `<a>`.
- **A link is `linkAs`, never next/link** (2026-12-02): the rail, the
  bell and the account menu render whatever `linkAs` is (an `<a>` by
  default), and the rail takes its `pathname` and a `PendingMark` (Next's
  `useLinkStatus`) as props. The website passes next/link's `Link` from
  its wrappers at the old paths (`components/app-sidebar.tsx`,
  `account-menu.tsx`, `notifications-menu.tsx`); the window passes an
  anchor that changes its own page. A new part with a link does the same.
- **shadcn's files moved here are still vendored**: every file in
  `components/shadcn/` that is a two-line re-export of this folder
  (`sidebar.tsx`, `sheet.tsx`, `dialog.tsx`, `popover.tsx` and the rest;
  and `use-mobile.ts`) keeps shadcn's code here, and the lint's vendored rules cover them
  (`eslint.config.mjs`). Never `npx shadcn add` one of them: it writes
  shadcn's copy over the one-line re-export at its old path.
- **Imports here are relative, with the file's extension** (`./cn.ts`),
  never `@/`: the window has no `@/`, and Node's test runner resolves no
  extension (`frontend/CLAUDE.md`, Commands).
- **Each part's old place keeps a one-line re-export** (`@/lib/cn`,
  `@/components/ui/notice` and the rest), so the website's imports never
  changed. A part moved here leaves the same.
  `components/shadcn/table.tsx` is one: never `npx shadcn add table`,
  which would write shadcn's copy over it, and with it the rule that takes
  the right padding off any cell holding a checkbox (its comment says why
  WorkIt's has none).
- **Icons from `@phosphor-icons/react/ssr`**, as the website's lint rule
  asks: the main entry reads a React context a server component can't.
- **The website imports this folder by a relative path or `@/shared-ui`;
  the window by `../../../frontend/src/shared-ui/...`.** A package a file
  here imports must be in the window too, in four places, or the window
  breaks only in CI, whose `apply-window` job installs the window alone:
  1. the window's `package.json`, **at the version the website's lockfile
     holds** (a shared helper runs the same code in both apps:
     `tailwind-merge` is pinned at 3.6.0 in both);
  2. the window's `shared-packages.json` (`resolve.dedupe` in its
     `vite.config.ts`, so it comes from the window's `node_modules`: from
     here it resolved to `frontend/node_modules`, a second React);
  3. `paths` in the window's `tsconfig.json`, for its types (the window's
     type check covers every file here, with its own TypeScript 7);
  4. once a window page ships it: its license text in
     `apply-agent/legal/licenses/`, its file in the window's
     `licenses.json`, and a `Hand` entry in
     `apply-agent/scripts/third_party_notices.py`.
  **Two checks hold this.** The window's `npm test` runs
  `scripts/shared-check.mjs`, which bundles every file here with the
  window's packages alone and fails on one taken from anywhere else (CI's
  job has no `frontend/node_modules`). The window's build fails when the
  page ships a package `licenses.json` doesn't name, and
  `tests/test_third_party_notices.py` when a file there has no `Hand`
  entry. `date-fns` (the bell's "5 minutes ago") came with the shell
  (2026-12-02), at the website's 4.4.0. Base UI brings eight packages (`@base-ui/utils`, four
  `@floating-ui/*`, `reselect`, `use-sync-external-store`, and
  `class-variance-authority` for Button); the window's Auto Apply page
  ships them, with their texts (2026-12-01). The CSS packages
  (`tw-animate-css`, `shadcn`'s `tailwind.css`) are the window's
  devDependencies, with `Hand` entries by hand, as Tailwind's is. Before a
  PR, also type-check and build the window with `frontend/node_modules`
  moved away: the page must come out the same. A `paths` entry is per
  specifier: `@base-ui/react/*` didn't cover the combobox's bare
  `@base-ui/react`, which only that check showed (2026-12-01).
- **A change here rebuilds the window's page.** Run `npm run build` in
  `apply-agent/window/` and commit `apply-agent/src/apply/student_page/index.html`
  in the same PR. CI's `apply-window` job runs on a change here
  (`.github/workflows/ci.yml`, the `apply_window` filter) and fails when
  the committed page differs from its build.
- **Check both apps after a change.** The website: `npm run build` and
  `npm run cf:build` in `frontend/`. The window: its page tests
  (`apply-agent/docs/apply-window.md`).

## The window's use

`apply-agent/window/src/ui.tsx`'s `cx` is this `cn` (2026-12-01; it only
joined classes before). Its four pages drew pixel for pixel the same
after the swap. Its `theme.css` names this folder's `.ts` and `.tsx`
files as a Tailwind `@source`, or a class only a shared part uses would
draw nothing; so the page carries every shared part's classes, used or
not (about 50 KB of its 787 KB). The Apply tab's AI usage warning is the
shared `Notice`.

## `tokens.css`

The design kit's `@theme static` block, moved whole from
`src/app/globals.css` with its notes (2026-12-01). `globals.css` and the
window's `theme.css` each `@import` it first, before any other rule.

- Two values come from each app: `--font-inter` and `--font-geist-mono`
  (next/font on the website, `:root` in the window's `theme.css`).
- A token only one app uses stays in that app's CSS: the landing page's
  scale and shadcn's role aliases in `globals.css`, the window's own
  (`--text-detail`, `--bar`, `--lights` and a few more) in its
  `theme.css`.
- A keyframe here takes its name in both apps. The window's card
  animation was renamed `card-rise`: with the shared `rise` beside it, the
  build kept only the shared one, which fades in, and WebKit pauses a
  fade in a window in the background (KAN-887).
- Moving the block changed no byte of the website's CSS (its six built
  files, compared before and after) and no value the window used.
