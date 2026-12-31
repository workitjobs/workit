# CLAUDE.md — shared UI

Loaded on top of `frontend/CLAUDE.md` when you work in this folder.

## What this folder is

The one copy of WorkIt's UI that both front ends draw (KAN-944,
`../../../docs/shared_ui.md`): the website (this Next.js app) and WorkIt
Auto Apply's window (`apply-agent/window/`, Vite). A change here changes
both. **A part both apps draw lives here**: the design tokens, the class
helper, the parts that need only React or Base UI, the icons, the filter
controls, and the seeker shell (the rail, the top bar, the bell, the
account menu and Home's greeting, D36: the window draws the website's
frame). The website's `(seeker)/layout.tsx` and the window's `app.tsx`
build the same frame from them.

**A part only the window draws goes in by a prop, never as a branch
inside the shared part**: the rail takes `brand` (its top cell: the Mac's
buttons, or `RailMark`) and `foot` (`RailFootTile`s: the window's Mode and
Usage), which the website never passes. The bar takes the gutter every
website page takes (`PAGE_GUTTER`), so its title and account line up with
the page's edges (KAN-1069).

**The CSS both apps draw is here too**: `tokens.css` (the design kit),
`shadcn-roles.css` (shadcn's role names on the tokens: without them a
ticked shared `Checkbox` has no fill in the window) and `base.css` (the
`dark` variant bound to a class nothing sets, so the window doesn't
follow the Mac's dark mode; the base layer's `* { border-border }`, or
every table rule draws in ink; the hit area; the vendored checkbox, dialog
and slider; no scroll bounce, or a hard scroll bounces the window's rail
and bar). Each app imports the three in that order, after `tailwindcss`,
`tw-animate-css` and `shadcn/tailwind.css`. The website's scrollbars and
the marketing pages' `font-display` stay in `globals.css`.

**A scroll box blocks the bounce only on the axis it scrolls**:
`overscroll-behavior: none` also stops a scroll passing on to the page,
and Chrome holds the wheel in a box that has it even with nothing to
scroll, so a table that scrolls only sideways blocked the page's scroll
under the pointer. Sideways boxes take x alone; a box that scrolls up and
down at some widths only adds `overscroll-none` at that width, as
`TABLE_FILL` does (the reasons are in `base.css`).

**A part with a Next.js link is split**: the part and its look are here,
and its link version (`ButtonLink`, `SegmentedLinks`, `TabLinks`,
`ChipLink`) stays in the website, built from the classes and pieces this
folder exports. So is a part that reads the website's data: the answer
bank's question glyphs (`answerIcon`) stay in `components/icons.tsx`,
which re-exports the shared icons.

It sits inside `frontend/`, not at the repo's top, on purpose. The
website's build reads no file above `frontend/`: Turbopack refused
`../shared-ui/tokens.css` ("leaves the filesystem root"), and with
`turbopack.root` set to the repo's top the Cloudflare build (OpenNext)
failed, since it takes the app's root from the folder of
`package-lock.json`. The window's Vite build reads files anywhere, so the
window reaches in here instead.

## Rules

- **Public by design**: this folder ships in the website, so it never holds
  Apply's code, the Bridge contract or a prompt.
- **`"use client"` stays at the top of each file with hooks or handlers**,
  and only erasable syntax with `import type` for types: the window's
  `tsconfig.json` (`erasableSyntaxOnly`, `verbatimModuleSyntax`) type-checks
  every file here.
- **Nothing here imports Next** (`next/*`, `server-only`, `"use server"`,
  `@/lib/api`), nor anything only the website has. The window bundles
  these files and has no Next. **What is Next's comes in as a prop**:
  `Card` takes `linkAs`, and the website's `components/ui/card.tsx`
  passes next/link's `Link`; the window passes none, for a plain `<a>`.
- **A link is `linkAs`, never next/link**: the rail, the bell and the
  account menu render whatever `linkAs` is (an `<a>` by default), and the
  rail takes its `pathname` and a `PendingMark` (Next's `useLinkStatus`)
  as props. The website passes next/link's `Link` from its wrappers at the
  old paths; the window passes an anchor that changes its own page. A new
  part with a link does the same.
- **Each part's old place keeps a one-line re-export** (`@/lib/cn`,
  `@/components/ui/notice` and the rest), so the website's imports never
  change. A part moved here leaves the same.
- **shadcn's files moved here are still vendored**: `sidebar.tsx`,
  `sheet.tsx`, `popover.tsx`, `separator.tsx`, `switch.tsx` and
  `use-mobile.ts` keep shadcn's code, and the lint's vendored rules cover
  them (`eslint.config.mjs`); the forked ones (`table.tsx`, `dialog.tsx`)
  are WorkIt's. **Never `npx shadcn add` one of
  them**: it writes shadcn's copy over the one-line re-export at its old
  path in `components/shadcn/`. For `table` it would also lose the rule
  that takes the right padding off any cell holding a checkbox (its
  comment says why).
- **Imports here are relative, with the file's extension** (`./cn.ts`),
  never `@/`: the window has no `@/`, and Node's test runner resolves no
  extension (`frontend/CLAUDE.md`, Commands).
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
     type check covers every file here, with its own TypeScript 7). A
     `paths` entry is per specifier: `@base-ui/react/*` doesn't cover a
     bare `@base-ui/react`;
  4. once a window page ships it: its license text in
     `apply-agent/legal/licenses/`, its file in the window's
     `licenses.json`, and a `Hand` entry in
     `apply-agent/scripts/third_party_notices.py`. The CSS packages
     (`tw-animate-css`, `shadcn`'s `tailwind.css`) are the window's
     devDependencies, with `Hand` entries by hand, as Tailwind's is.
  **Two checks hold this.** The window's `npm test` runs
  `scripts/shared-check.mjs`, which bundles every file here with the
  window's packages alone and fails on one taken from anywhere else (CI's
  job has no `frontend/node_modules`). The window's build fails when the
  page ships a package `licenses.json` doesn't name, and
  `tests/test_third_party_notices.py` when a file there has no `Hand`
  entry. Before a PR, also type-check and build the window with
  `frontend/node_modules` moved away: the page must come out the same.
- **A change here rebuilds the window's page.** Run `npm run build` in
  `apply-agent/window/` and commit `apply-agent/src/apply/student_page/index.html`
  in the same PR. CI's `apply-window` job runs on a change here
  (`.github/workflows/ci.yml`, the `apply_window` filter) and fails when
  the committed page differs from its build.
- **Check both apps after a change.** The website: `npm run build` and
  `npm run cf:build` in `frontend/`. The window: its page tests
  (`apply-agent/docs/apply-window.md`).

## The window's use

`apply-agent/window/src/ui.tsx`'s `cx` is this `cn`. Its `theme.css`
names this folder's `.ts` and `.tsx` files as a Tailwind `@source`, or a
class only a shared part uses would draw nothing; so the page carries
every shared part's classes, used or not (about 50 KB of its 787 KB).

## `tokens.css`

The design kit's `@theme static` block. `globals.css` and the window's
`theme.css` each `@import` it first, before any other rule.

- Two values come from each app: `--font-inter` and `--font-geist-mono`
  (next/font on the website, `:root` in the window's `theme.css`).
- A token only one app uses stays in that app's CSS: the landing page's
  scale and shadcn's role aliases in `globals.css`, the window's own
  (`--text-detail`, `--bar`, `--lights` and a few more) in its
  `theme.css`.
- A keyframe here takes its name in both apps, so a window keyframe never
  reuses a shared name: the window's card animation is `card-rise`, since
  beside the shared `rise` the build kept only the shared one, which fades
  in, and WebKit pauses a fade in a window in the background (KAN-887).
