# Shared UI: one copy of WorkIt's UI for the website and the app (KAN-944)

**Status (2026-12-28): being built, in this repo.** Built so far (the
rounds below): step 1's tokens and class helper, step 2's match tiers,
step 3's icons, step 4's leaf parts and the seeker shell, in
`frontend/src/shared-ui/`, which the website and the window both import.
The composites (step 6) come next. On a Mac the window shows the
website's own pages since 2026-12-22 (D36); Windows and Linux keep the
window's copies. KAN-944 "Share one copy of WorkIt's UI between the
website and the Auto Apply app" tracks it, under the Epic KAN-553
"Design system and accessibility". The decision below replaces section
4's recommendation; the rest of the plan (what to share, the order of
work) stands.

## Decided 2026-12-01: a folder in this repo, `frontend/src/shared-ui/`

**Why we stopped copying.** The stop point "a fourth website screen
would be copied" passed: by 2026-12-01 the window held hand copies of
the Jobs page, Up Next, the Tracker, Application Info and the shell,
made by several sessions at once, each from its own base (its own
Button and class helper, its own copies of the Tracker's menu and the
Jobs page's filter panel). The user found the window plainly unlike the
website, page after page. A port of Up Next's table class for class,
checked by measuring both pages, matched; a redraw by eye never did.

**Why a folder, not a new repo (section 4's option A).** The user's
call. Section 4 chose a public repo mainly so the shared parts would
still reach the app after W0 moved Apply to a private repo. W0 is on
hold since 2026-11-29 (Apply stays here), and in one repo a change is one
PR, both apps always draw the same files, and an edit shows in both at
once. If W0 starts again, the folder moves to its own repo then, as
section 4 describes.

**Why inside `frontend/`, not at the repo's top.** Tried first at the
top (`shared-ui/`), it failed the website's builds:

1. Turbopack reads no file above its root: `@import
   "../../../shared-ui/tokens.css"` stopped `next build` with "leaves the
   filesystem root".
2. With `turbopack.root` set to the repo's top, `next build` passed, but
   the Cloudflare build (`npm run cf:build`, OpenNext) failed: OpenNext
   takes the app's root from the folder that holds `package-lock.json`
   (`frontend/`), and copied the traced files from where they no longer
   were (`middleware.js.nft.json`, ENOENT). Only a lockfile at the
   repo's top would line the two up, which the root `CLAUDE.md` forbids.

Inside `frontend/` the website builds as before, and the window's Vite
build reads `../../../frontend/src/shared-ui/` with no setting. Section
6.3 rejected importing `frontend/` from the window for four reasons; this
folder answers them: it holds no Next imports (its rule), the window
resolves React and every package from its own `node_modules` (an alias
or `resolve.dedupe` in its `vite.config.ts` once a part imports one), the
root `CLAUDE.md` names this one exception to self-contained halves, and
W0 is on hold.

**What is built.** Step 1's tokens (2026-12-01): the design kit's
`@theme static` block moved whole from `globals.css` into
`frontend/src/shared-ui/tokens.css`; `globals.css` and the window's
`theme.css` import it. The website's built CSS was byte for byte the
same (its six files, before and after), and every value the window used
kept its value. The window's `rise` keyframe became `card-rise`, since
the build kept only one `rise`, the shared one, which fades. CI's
`apply-window` job runs on a change in the folder. The folder's rules:
`frontend/src/shared-ui/CLAUDE.md`.

**Built too (2026-12-01, second round).** Step 1's class helper (`cn.ts`,
now the window's `cx`), step 2's match tiers, and the step 4 parts that
need only React: `Notice`, `EmptyState`, `Card` (its next/link a prop,
`linkAs`), `MatchBadge`, shadcn's table cells and the group heading, with
the text roles and the page table's classes. Each old place in the
website re-exports, so no import changed; the website's CSS stayed byte
for byte the same, its 234 tests and lint pass, and the window's pages
drew pixel for pixel the same. The window resolves every package a
shared file imports from its own `node_modules` (`resolve.dedupe`,
`tsconfig.json` paths) and built the same page with `frontend/node_modules`
moved away, as CI's job installs it.

**Built too (2026-12-01, third round).** The parts on Base UI: `Button`,
`Checkbox`, `Tooltip`, `Tip`, the dropdown menu, the selection bar,
`SegmentedToggle` and `TabButtons`. A part with a Next.js link is split:
`ButtonLink`, `SegmentedLinks` and `TabLinks` stay in the website, built
from the shared part's exports. The window has Base UI and
`class-variance-authority` at the website's versions, and two checks: its
`npm test` bundles every shared file with the window's packages alone,
and its build fails on a shipped package with no license text
(`window/licenses.json`, tied to the notices by a test). No window page
uses a Base UI part yet, so the app ships none of it.

**Built too (2026-12-01, fourth round, on `claude/desktop-auto-apply-80cac4`
with this branch merged in).** Step 3's icons, the filter controls and
their shadcn parts, and the CSS both apps need beside the tokens
(`shadcn-roles.css`, `base.css`). The window's Auto Apply page is the
first screen built from shared parts: its Queue tab's toolbar, filters,
All Filters, table, row menu, picks' bar, tabs, notices and empty states
are the website's own (`apply-agent/window/src/queue-table.tsx` ports only
the composite's layout), and every measured size matches the website's.
The window ships Base UI now, with its license texts. The website's CSS
has the same rules and the same 250 theme values; only their order in
one block moved.

**Built too (2026-12-02, fifth round: the shell).** D36 decided the app
draws the website's rail and top bar, so the seeker shell is shared:
the rail (`app-sidebar.tsx`, with shadcn's `sidebar.tsx`, `sheet.tsx`,
`separator.tsx`, `use-mobile.ts` and `hover-sidebar.tsx`), its rows and
the bar (`shell.tsx`: `seekerRail`, `TopBar`, `AccountChip`, `RailCount`
and the frame's classes), the bell (`notifications-menu.tsx`,
`notifications-bell.tsx`, `notification-items.ts`, `notification-groups.ts`,
with `popover.tsx` and `badge.tsx`) and the account menu
(`account-menu.tsx`, `avatar.tsx`, `logo.tsx`). What is Next's comes in as
props: `linkAs` (next/link's `Link`), the rail's `pathname` and
`PendingMark` (`useLinkStatus`), kept in the website's
`components/app-sidebar.tsx`, `account-menu.tsx` and
`notifications-menu.tsx`. The website did not change: its rail, bar, bell
and account menu were the same markup and the same 28 to 30 measures on
Home, Documents and Auto Apply before and after. The window draws them
(`apply-agent/docs/apply-window.md`, "The window's frame is the
website's own") and ships `date-fns` for the bell's times.

**Next.** The other window screens onto the shared parts (the Tracker,
the Jobs page, Application Info, the to-do page, Settings), then the
composites as shared parts that take their data as props (Up Next's
table first, which the window now ports). The
`redesign/*` branches (2026-11-24: the window on the kit's Button,
`tailwind-merge` and Base UI) never merged, and the window on `main`
diverged since: take what they settled (the 16px root, the kit's Button
with `type="button"` by default) as the shared parts land, not by
merging them.

## Until 2026-12-01: the app copies three screens (decided 2026-11-24, replaced)

Until a stop point below, the window copies the website's Jobs page, Up
Next and the Tracker by hand. The plan in this doc waits.

**Why copying is fine for this phase:**

- The app is not released. W7's first run and W8's DMG are not done, so
  no student has it. A drift bug costs a fix, not a student's trust.
- The window's screens change every day (the rail changed several times
  on 2026-11-24). A shared package would slow that: each change would
  need a PR in `workit-ui` and a pin move.
- The app's future is not decided:
  - **Future A:** the app stays an Auto Apply tool in the website's
    look, as section 1.2 of `docs/desktop_application_auto_apply.md`
    says today. This doc's plan is for future A.
  - **Future B:** the app grows to hold most of the website. Then the
    app shows the website itself, in a window that gets no Bridge, and
    only the app's own screens use shared parts (section 6.1). The
    copied screens give way to the website, so shared composites built
    now would be wasted.
- Before W0, a copy and its source are in one repo, so one `git diff`
  compares them.

**The guard (not built yet).** Each copy's header names each website
file it copies and the website commit it was copied at. A script in
`apply-agent/window/` prints `git diff <commit>..HEAD` for those files,
so a catch-up reads one diff, not 3,160 lines by eye. A catch-up moves
the recorded commit. Without the commit, nobody can tell what changed on
the website since the copy.

**The stop points.** Start step 0 of section 5, or decide on future B,
at the first of these:

1. W0 starts. After W0, the copies are in a private repo, and website
   developers cannot see them.
2. The app ships to students (W8).
3. A fourth website screen would be copied.
4. A drift bug reaches a tester.

Even then, steps 0 to 5 move first: the tokens, logic, icons and base
components, which the app's own screens need in either future. Step 6,
the composites, waits for the choice between future A and future B.

**The recommendation, after this phase.** Move the UI that both apps draw into a new
public repo, `workitjobs/workit-ui`, as the npm package
`@workitjobs/ui`. The package ships TypeScript source and no build. The
website (`frontend/`) and WorkIt for Mac's window (`apply-agent/window/`)
each install it as a git dependency, pinned to one full commit SHA. No
teammate and no CI job needs a token, a submodule step or a new tool.
W0 needs no extra step: the pin is a line in `window/package.json`, and
it moves to the private repo with the window. Do the work in this order:
the design tokens, then the pure logic, then the icons, then the leaf
components, then the composites.

**A scenario.** Before: a designer changes the "Good" match colour in
`frontend/src/app/globals.css`. The website shows the new colour after
the next deploy. The app shows the old colour, because
`apply-agent/window/src/theme.css` holds a copy. Nothing tells anyone.
After: the colour is in `@workitjobs/ui`'s `tokens.css`. One PR in
`workit-ui` changes it, and one PR in each app moves the pin. Both apps
show the same colour from the same line.

## 1. The problem

WorkIt has two React front ends:

- **The website**: Next.js 16 in `frontend/`, React 19.2, Tailwind v4,
  TypeScript 5.9.
- **WorkIt for Mac's window**: React 19.2 and Tailwind v4 in
  `apply-agent/window/`, built by Vite 8 and `vite-plugin-singlefile`
  into one HTML file, TypeScript 7. pywebview shows that file with no
  server and no port (D11 in `docs/desktop_application_auto_apply.md`).

The API, the database and the Supabase account are already shared. Only
the UI is two copies. To give the app the website's Jobs page and Up
Next, a session copied website code by hand into the window (section
3.1). Each copy names its source, but nothing keeps the two in step.
`apply-agent/docs/apply-window.md` says "a change to the website's Jobs
page changes its copy here too". That rule depends on people. It fails
silently.

The window cannot import from `frontend/`:

1. The Jobs page files use `next/navigation`, `next/link` and
   `"use server"` actions over the server-only `@/lib/api`.
2. 9 of the 36 files in `frontend/src/components/ui` import Next
   directly, and 6 more reach Next through one of those 9 (section 3.2).
3. Two copies of React would load. Hooks fail with two copies.
4. The root `CLAUDE.md` keeps each half self-contained, with no root
   tooling. W0 moves Apply to the private repo `workitjobs/apply-agent`.
   After W0, `../frontend` does not exist in the app's checkout.

## 2. What to share, layer by layer

| Layer | In the package | Stays in each app |
|---|---|---|
| Design tokens | `tokens.css`: the design kit's `@theme` (colours, radii, shadows, the type scale, easings, widths) and the base rules both apps need | Page-only tokens and keyframes; the way each app loads the font |
| Pure logic | Match tiers, pay and date formats, filter options, description sections, requirement groups, Up Next's groups and order, logo sources, with their tests | Logic that only one app has (the window's Newest order of the matches) |
| Icons and logo | Custom glyphs, the semantic icon names, the WorkIt logo, the Phosphor outline rule | The map from a question to its glyph (website) |
| Base components | `components/ui` parts and the Jobs page controls, with props in and callbacks out | Nothing: one copy |
| Composites | Later, one at a time: job cards, the job page parts, Up Next's table, the seeker shell | Each app's data wiring around them |
| Pages and data | Nothing | Website: pages, server actions, `lib/api.ts`, the router, cookies. App: `find.tsx`, `queue-table.tsx`'s wiring, `app.tsx`, `bridge.ts`, `localStorage` |

### 2.1 Design tokens

One `tokens.css` replaces the design kit block in
`frontend/src/app/globals.css` and the `@theme` block in
`apply-agent/window/src/theme.css`. Each app imports it at the top of
its own CSS: `@import "@workitjobs/ui/tokens.css";`. The names do not
change, so every class reads the same in both apps.

- **In the package:** the `@theme static` design kit (about 150 tokens),
  the base rules that every shared part needs (the Phosphor glyph
  outline from KAN-365, the focus ring), and the `tailwind-merge` lists
  in `frontend/src/lib/cn.ts`. Those lists name the tokens, and
  `cn.ts` says to keep them in step with the `@theme` block, so they
  move together.
- **Stays on the website:** the landing palette (`--color-landing-*`),
  Scout's and the view transitions' keyframes, the shadcn bindings
  (`@theme inline`) and the page-only rules in `@layer base`.
- **Both apps keep the browser's 16px root font size** (built
  2026-11-24, `ad3d05a9` on `claude/window-find-jobs-f94a51`). Every
  size in the kit is in rem, a unit relative to the root font size. The
  window set 14px on `html`, so it drew all text, gaps and widths at
  87.5% of the website's size. Shared tokens cannot fix that while one
  app changes its root.
- **Stays in the window:** `--container-window`, the `@font-face` that
  inlines Inter, `user-select: none`, and `.rise` and `.sweep`. `.rise`
  moves only and never fades, because WKWebView paused a fade at
  opacity 0 (KAN-887).

### 2.2 Pure logic

Code with no React and no I/O: match tiers (80, 65, 40), pay, post
dates and places, filter options, the description's sections, the
requirements' groups, Up Next's rows, groups and order, and the logo
sources (Brandfetch by domain, then the scraper's logo, then the
initials). This is the cheapest layer to share. It has tests already,
and the website's sources import no Next today (section 3.3).

The logic declares the fields it reads as its own small types. It never
imports an app's types. TypeScript checks the shape, so an API object
or a Bridge object with those fields fits.

### 2.3 Base components

A shared component gets its data as props and sends each action out as
a callback. It never fetches, never calls the Bridge, never reads the
router and never writes storage. For example, the view switch takes
`view` and `onChange`. The website keeps the choice in a cookie, and
the window keeps it in `localStorage`.

Links come from one provider. The package exports `UiProvider`, which
gives a `Link` component to every shared part that draws a link. With
no provider, the part draws a plain `<a>`.

- The website passes `next/link` through a small client file, because a
  server layout cannot pass a function to a client component.
- The window passes a link that opens a WorkIt path through
  `Bridge.browse`, because the window has no router.

With the provider, the website's call sites do not change: 39 files use
`ButtonLink` and 81 use `Card`. One `ButtonLink` call passes a prop that
only Next knows. That call keeps a website wrapper.

### 2.4 Icons and the font

- **Icons.** The package holds `components/icons.tsx` (the semantic
  names over Phosphor), `custom-icons.tsx`, `sparkle-icon.tsx` and
  `components/logo.tsx`. It imports Phosphor from
  `@phosphor-icons/react/ssr`, as the website does. That entry uses no
  React context, so it works the same in both apps. The window's copies
  of the custom glyphs and the logo go.
- **The font.** Both apps use Inter, but each loads it in its own way.
  The website uses `next/font/google`, which also adjusts the fallback
  font to stop layout shift. The window inlines the Latin subset of
  `@fontsource-variable/inter`, because its one HTML file loads nothing
  from the network. The package does not load the font. Its
  `tokens.css` sets `--font-sans: var(--font-inter), system-ui,
  sans-serif` and the weights (400, and 450 for medium). Each app sets
  `--font-inter`: the website through `next/font`'s `variable`, and the
  window in its `@font-face` rule.

### 2.5 What stays in each app

- **The website:** each page, its server actions (`actions.ts`), the
  server-only `lib/api.ts` and `lib/session.ts`, the router (`useRouter`,
  shallow routing), cookies, Scout, view transitions and the landing
  pages.
- **The window:** `find.tsx` and `queue-table.tsx`'s wiring, the shell in
  `app.tsx`, the Bridge contract (`bridge.ts`),
  `view.ts`, `words.ts`, `report.tsx` and the window's own tokens.
- **What differs on purpose** (`apply-window.md`, "What differs from
  the website": Start applying, the Resume column with no PDF viewer)
  becomes a prop or a slot of the shared part. It never
  becomes a second copy.

### 2.6 The package's rules

These rules keep the package usable by both apps. The package's CI
checks the first three.

1. **No import of `next/*`, `server-only`, `@/...` or any app's code.**
   An ESLint `no-restricted-imports` rule fails the build.
2. **Relative imports carry their extension** (`./format.ts`). Node's
   test runner resolves no extension (`frontend/CLAUDE.md`, Commands),
   and the window's `tsconfig.json` has `allowImportingTsExtensions`.
3. **Erasable syntax only, and `import type` for types:** no `enum`, no
   `namespace`, no parameter properties. The window's `tsconfig.json`
   sets `erasableSyntaxOnly` and `verbatimModuleSyntax`, and Node strips
   types only from erasable syntax.
4. **No `prepare` script and no build.** With a `prepare` script, npm
   installs the package's dev dependencies and runs a build on every
   install of a git dependency. That is slow, and it breaks on Windows
   if the script uses a shell.
5. **React, React DOM and Base UI are peer dependencies.** Anything that
   holds React context must load once. Two copies of `@base-ui/react`
   would give the shared `IconButton` a tooltip context that the
   website's `TooltipProvider` does not reach. `clsx`, `tailwind-merge`,
   `class-variance-authority` and Phosphor's `ssr` entry hold no context,
   so they are plain dependencies.
6. **`"use client"` stays at the top of each file with hooks or
   handlers.** The website's server components need it. Vite drops the
   directive. If Vite warns about it, the window's `vite.config.ts`
   filters that one warning.
7. **Classes use tokens only:** no hex, no px and no arbitrary value
   (`frontend/docs/design.md`).
8. **Public by design.** The package holds only what the website
   already ships to every browser. It never holds Apply's code, the
   Bridge contract or a prompt.
9. **Base rules sit inside `@layer base`.** A rule outside Tailwind's
   layers wins over every class. The window's focus outline sat outside
   them, beat each `outline-none`, and focused fields showed two purple
   frames (found 2026-11-24).

## 3. The current state

### 3.1 The window's copies

The copies are on branch `claude/window-find-jobs-f94a51` (a6ca236b,
2026-11-24), not on `main` (fc78baf4) when this was written. They are
3,160 lines in all.

| Window file | Lines | Website source it copies |
|---|---|---|
| `src/theme.css` | 143 | `frontend/src/app/globals.css` (the tokens it uses) |
| `src/find-view.ts` | 170 | `(seeker)/jobs/format.ts`, `listing-card.tsx`, `filter-query.ts`, `filters.tsx`, `all-filters.tsx`, `src/lib/match.ts` |
| `src/posting.ts` | 153 | `(seeker)/jobs/[jobId]/description.tsx`, `key-requirements.tsx` |
| `src/queue-view.ts` | 90 | `(seeker)/auto-apply/queue-table.tsx`, `queue-filters.tsx`, `queue-layout.ts` |
| `src/logo.ts` | 17 | `src/lib/job-logo.ts` |
| `src/workit-logo.tsx` | 39 | `src/components/logo.tsx` |
| `src/jobs-ui.tsx` | 661 | `components/ui/button.tsx`, `badge.tsx`, `check-row.tsx`, `chip.tsx`, `empty-state.tsx`, `search-field.tsx`, `segmented-control.tsx`, `tabs.tsx`; `components/field-facet.tsx`, `filter-controls.tsx`, `filter-actions.tsx`, `all-filters-dialog.tsx`, `sort-menu.tsx`, `custom-icons.tsx`, `icons.tsx`; `(seeker)/jobs/view-switch.tsx`, `filters.tsx`, `still-loading.tsx`; `(seeker)/applications/field-filters.tsx` |
| `src/job-view.tsx` | 780 | `components/job-posting-card.tsx`, `components/job-detail/job-detail-header.tsx`; `(seeker)/jobs/listing-card.tsx`, `compact-job-card.tsx`, `match-rail.tsx`; the action bar, Key Requirements, the description and the Company tab under `(seeker)/jobs/[jobId]/` |
| `src/queue.tsx` | 1,107 | `(seeker)/auto-apply/(queue)/page.tsx`, `up-next.tsx`, `queue-table.tsx`, `queue-filters.tsx`, `row-menu.tsx`, `add-jobs-dialog.tsx`, `setup-strip.tsx` |

Some copies already lag. `jobs-ui.tsx` writes four website tokens by
value (`WELL`, `BORDER_STRONG`, `GLIDE`, `PHOSPHOR_WEIGHT`), because the
window's `theme.css` does not have them yet.

**Since then** (checked 2026-12-28): `src/queue.tsx` and
`src/queue-view.ts` are gone. The Queue tab is `src/queue-table.tsx`,
built from shared parts (the fourth round, above), and the website has
no `setup-strip.tsx`.

### 3.2 The 36 files in `frontend/src/components/ui`

The folder has 36 files on `main` today (`text-roles.ts` came with
KAN-927 on 2026-11-20). The audit follows each file's imports to the
end, not only its first line.

**21 are free of Next and server code all the way down.** They can move
with the files they import:

| Files | They also need |
|---|---|
| `badge.tsx`, `company-tile.tsx`, `fact.tsx`, `no-matches.tsx`, `notice.tsx`, `or-divider.tsx`, `text-field.tsx` | `lib/cn.ts` |
| `missing.tsx`, `radio-row.tsx`, `text-roles.ts`, `check-row.tsx` | Nothing, or Phosphor only |
| `animated-number.tsx` | `lib/format-count.ts` |
| `choice-card.tsx`, `choice-tile.tsx`, `search-field.tsx`, `suggest-field.tsx` | `components/icons.tsx` and the icons it imports (step 3) |
| `icon-button.tsx`, `tip.tsx` | `components/shadcn/tooltip.tsx` (Base UI) |
| `section-heading.tsx`, `section.tsx` | `components/shadcn/skeleton.tsx` |
| `select.tsx` | `components/shadcn/select.tsx` (Base UI), `check-row.tsx` |

**6 reach Next only through another `ui` file.** Each moves once that
file is split (step 5):

| File | Reaches Next through |
|---|---|
| `confirm-buttons.tsx`, `toast.tsx` | `button.tsx` |
| `empty-state.tsx` | `card.tsx` |
| `filter-chip.tsx` | `chip.tsx` |
| `load-failed.tsx` | `try-again.tsx`, `button.tsx`, `card.tsx` |
| `select-field.tsx` | `button.tsx` (through `components/field-facet.tsx`'s `buttonClasses`) |

**9 import Next directly.** What each needs:

| File | What it uses Next for | What it needs |
|---|---|---|
| `button.tsx` | `next/link` in `ButtonLink` only | `ButtonLink` takes its link from `UiProvider`; `Button` and `buttonClasses` move as they are |
| `card.tsx` | `next/link` when `href` is set | The link from `UiProvider` |
| `chip.tsx` | `next/link` in `ChipLink` only | As `button.tsx` |
| `option-row.tsx` | `next/link` for a WorkIt path | The link from `UiProvider` |
| `section-link.tsx` | A `next/link` with an arrow | The link from `UiProvider` |
| `text-link.tsx` | A styled `next/link` | The link from `UiProvider` |
| `segmented-control.tsx` | `next/link` and shallow routing in `SegmentedLinks` | `SegmentedToggle` (buttons, `value` and `onChange`) moves. `SegmentedLinks` stays on the website, drawn with the shared classes |
| `tabs.tsx` | `next/link` and shallow routing in `TabLinks` | The button tabs move. `TabLinks` stays on the website, as `SegmentedLinks` does |
| `try-again.tsx` | `useRouter().refresh()` | An `onRetry` callback. The website passes `router.refresh` |

### 3.3 The Jobs page and Up Next sources

- **Already free of Next:** `src/lib/match.ts`, `jobs/format.ts`,
  `jobs/filter-query.ts`, `auto-apply/queue-layout.ts`,
  `src/lib/job-logo.ts`, `components/logo.tsx`, `components/icons.tsx`,
  `components/custom-icons.tsx`, `jobs/still-loading.tsx` and
  `jobs/[jobId]/description.tsx`.
- **Free once `button.tsx` is split:** `components/field-facet.tsx`,
  `sort-menu.tsx`, `filter-actions.tsx` and `all-filters-dialog.tsx`.
- **Bound to the website's data:** the job cards reach
  `save-job-button.tsx` (`useRouter`, a server action). Up Next's
  `queue-table.tsx`, `queue-filters.tsx`, `row-menu.tsx` and
  `add-jobs-dialog.tsx` reach `auto-apply/actions.ts` (`"use server"`).
  `key-requirements.tsx` is `server-only`. These need the split in
  step 6: the look moves, the data wiring stays.

## 4. How the package reaches both apps

### 4.1 The options

All three options keep one copy of the code. They differ in what each
person and each CI job must do.

| | A. Public repo, git dependency | B. Git submodule (as the Fill engine) | C. Private package on GitHub Packages |
|---|---|---|---|
| **How it works** | `"@workitjobs/ui": "github:workitjobs/workit-ui#<full SHA>"` in each app's `package.json`. The lockfile records the commit. | `workit-ui` checked out inside each app (`frontend/workit-ui/`, `apply-agent/window/workit-ui/`), pinned by a gitlink. | `@workitjobs/ui` published with a version to `npm.pkg.github.com`. Each app names a version. |
| **A teammate on macOS** | Nothing new: `npm ci` fetches it. | `git submodule update --init` once per checkout, and again after any pull that moves the pointer, or `git config submodule.recurse true`. A stale checkout draws the old UI with no error. | A classic personal access token with `read:packages` in `~/.npmrc`, renewed when it expires. Without it, `npm ci` fails with 401. GitHub Packages' npm registry asks for a token for public packages too, and accepts no fine-grained token. |
| **A teammate on Windows** | The same as macOS. npm needs Git on the PATH, which every teammate has. The package's `.gitattributes` keeps LF. | The same as macOS. Without a `.gitattributes` in `workit-ui`, `core.autocrlf=true` checks it out with CRLF, and Prettier fails. | The same token, in `%USERPROFILE%\.npmrc`. |
| **CI** | No change: no token, no submodule step, no new job. npm's cache key is the lockfile, which names the commit. | `submodules: true` on each job that builds an app (the frontend job, `deploy.yml`, `apply-window`). Add the force-pin step that KAN-447 needed: `actions/checkout` was seen on the submodule's branch tip, not the pinned commit. Public, so no token. | Each job that installs sets `permissions: packages: read` and an `.npmrc` with `NODE_AUTH_TOKEN`. The package's settings must give each consuming repo Actions access. `workit-ui` needs a publish workflow with `packages: write`. |
| **Sandcastle, Superset** | No change. | Their setup already runs `git submodule update --init`. | Each sandbox and workspace needs the token. |
| **Money** | $0. | $0. | Private packages use the org's GitHub Packages storage (500 MB) and transfer (1 GB a month outside Actions) on GitHub Free. Public packages are free. |
| **W0** | No step. `window/package.json` moves with its pin. | W0 adds the submodule again in the new repo, as step 3 does for the engine. | The new repo's CI and every developer need the token setup. |
| **A change to a shared part** | A PR in `workit-ui`, then a pin move in each app (one line and the lockfile). | A PR in `workit-ui`, then a pointer move in each app. | A PR in `workit-ui`, a version bump and a publish, then a version bump in each app. |
| **Edit in place** | No. The package is in `node_modules`. A local link is possible (section 4.5). | Yes. The working copy is in the app's folder. | No. |
| **Other cost** | None found. | Next's Turbopack does not build files above `frontend/`, and the `@/` alias stops at `frontend/src` on purpose. So the submodule must sit inside each app: two pointers in one repo before W0, which can disagree. ESLint, Prettier and `tsconfig.json` in each app must handle the folder. | Private gains nothing. The UI holds no secrets, and the website sends the same code to every browser. |

**Also looked at: a public package on npmjs.com.** It installs with no
token, and it has real versions. But publishing needs an npm org, a
token in `workit-ui`'s CI, and a version for each change. It is worth it
only if people outside WorkIt use the package.

### 4.2 The recommendation: A, a public repo as a git dependency (replaced 2026-12-01: a folder in this repo, above)

A costs a teammate nothing on either OS and costs CI nothing. It keeps
each app self-contained, as the root `CLAUDE.md` asks: the package is a
dependency in each app's own manifest and lockfile. It needs no step in
W0. The UI holds no secrets, so a public repo is safe, and a private
consumer (`workitjobs/apply-agent`) can depend on a public repo with no
token.

The one cost is the edit loop: the package is not a working copy inside
the app. Most teammates never edit a shared part. Section 4.5 gives the
loop for those who do.

Two rules make A safe:

- **Pin a full 40-character commit SHA**, never a branch or a tag. A
  branch or a tag can move. A commit cannot.
- **Protect `workit-ui`'s `main`:** PRs only, and no force push. A
  force push can delete a pinned commit, and then `npm ci` fails.

### 4.3 Before W0 and after W0

| | Before W0 | After W0 |
|---|---|---|
| The package | `workitjobs/workit-ui`, public | The same |
| The website | `frontend/package.json` names a commit | The same |
| The app | `apply-agent/window/package.json` names the same commit. A CI step in WorkIt fails if the two pins differ. | `window/package.json` in `workitjobs/apply-agent` names its own commit. The CI step goes with W0's step 6. |
| One change reaches both apps | In one WorkIt PR | In one PR in each repo. The app may lag the website by a pin. |
| Tokens | None | None |

### 4.4 How a change moves

This follows the Fill engine's "Move the engine pointer"
(`autofiller_extension/CLAUDE.md`). Nothing moves the pin for you.

1. Merge the change into `workit-ui`'s `main`. Its CI runs the tests,
   one typecheck and the import rule (section 2.6).
2. Branch in WorkIt from a fresh `main`. In `frontend/` and, before W0,
   in `apply-agent/window/`, run
   `npm install github:workitjobs/workit-ui#<the merge commit's SHA>`.
3. In `apply-agent/window/`, run `npm run build` and commit the rebuilt
   `src/apply/student_page/index.html`. CI's `apply-window` job fails on
   any difference.
4. Each app's typecheck also checks the package's files that it
   imports, with its own TypeScript (5.9 on the website, 7 in the
   window). So a part that only one compiler accepts fails here.

### 4.5 Wiring in each app

- **The website:** add `@workitjobs/ui` to `transpilePackages` in
  `next.config.ts`, because the package ships TypeScript.
- **Both apps:** add `@source "<path>/node_modules/@workitjobs/ui/src";`
  to the app's CSS. Tailwind v4 skips files that `.gitignore` names, and
  `node_modules` is one of them. Without the `@source` line, a class
  that only a shared part uses is not generated, and the part draws
  without its style. Nothing reports an error.
- **One React:** check with `npm ls react` that one copy loads. Peer
  dependencies make npm use the app's copy.
- **A local link, to edit a shared part with an app open:** step 0
  picks one way and writes it in the package's `CLAUDE.md`. The two
  candidates: a Node script that copies `../workit-ui/src` into
  `node_modules/@workitjobs/ui/` on each save (no symlink, so one
  React), or `npm link` with React deduplicated (`resolve.dedupe` in
  Vite, `turbopack.resolveAlias` in Next). To check a branch in an app
  before it merges, pin the branch's commit in a draft PR.

## 5. The order of work

Each step is one PR in `workit-ui`, then one PR in WorkIt (before W0)
that moves the pin in both apps, deletes what the step replaces and
rebuilds the window's page. Each step moves code and does not change
any look. **Each step is done when** both apps build, both apps' tests
pass, CI's `apply-window` check passes, and the Jobs page and the
window's Find jobs and Up Next look the same as before in a side by
side screenshot.

Tokens come first, because every class names a token: a part that moves
before its tokens draws without its style in one app. The pure logic
comes next, because it has no React and has tests: it proves the
pipeline at the lowest risk. The leaf components come before the
composites, because the composites import them.

### Step 0. The repo and the pipeline

- Make `workitjobs/workit-ui`, public, with `package.json` (no
  `prepare`), `.gitattributes` (LF), `CLAUDE.md`, the import rule, and a
  CI that runs on PRs (Node's test runner and one typecheck).
- Prove the pipeline with one token: `npm ci` on a Mac, on a Windows
  PC and in CI fetches the pinned commit with no token; Next builds a
  `.tsx` file from the package; Vite builds it into the one HTML file;
  Tailwind generates a class used only in the package; `npm ls react`
  shows one copy.
- Add WorkIt's CI step that compares the two pins.
- Pick the local link (section 4.5).

### Step 1. Design tokens

- **Package:** `tokens.css` (the design kit's `@theme static` and the
  shared base rules) and `cn.ts` with its `tailwind-merge` lists.
- **Website, replaced:** the design kit block of
  `frontend/src/app/globals.css` (now one `@import`) and
  `frontend/src/lib/cn.ts` (now a re-export or gone).
- **App, replaced:** the `@theme` block of
  `apply-agent/window/src/theme.css`, `cx` in `src/ui.tsx`, and the
  by-value tokens in `src/jobs-ui.tsx` (`WELL`, `BORDER_STRONG`,
  `GLIDE`, `PHOSPHOR_WEIGHT`, `SHADOW_PANEL`).
- **Also:** the `--font-sans` change in section 2.4.

### Step 2. Pure logic

- **Package:** match tiers, formats, filter options, description
  sections, requirement groups, Up Next's groups and order, logo
  sources, and their tests.
- **Website, replaced:** `src/lib/match.ts`, `src/lib/job-logo.ts`,
  `src/app/(seeker)/jobs/format.ts` and `format.test.ts`,
  `jobs/filter-query.ts` and `filter-query.test.ts` (whole: its names
  are `GET /jobs`' own, which `Bridge.matches` passes on too),
  `auto-apply/queue-layout.ts`, and the parse and
  group functions inside `jobs/[jobId]/description.tsx` and
  `key-requirements.tsx`, which move out of the components first.
- **App, replaced:** `src/find-view.ts` (but for the window's Newest
  order), `src/posting.ts`, `src/queue-view.ts`, `src/logo.ts`, and
  their tests `find-view.test.ts`, `queue-view.test.ts`,
  `logo.test.ts`.

### Step 3. Icons and the logo

- **Package:** the semantic icon names, the custom glyphs, the sparkle
  and the WorkIt logo.
- **Website, replaced:** `src/components/icons.tsx` (its `QuestionKey`
  map to glyphs stays on the website), `custom-icons.tsx`,
  `sparkle-icon.tsx`, `src/components/logo.tsx`.
- **App, replaced:** `LightningRoundedIcon`, `RoleIcon`,
  `ClipboardCheckIcon` and `FilterIcon` in `src/jobs-ui.tsx`, and
  `src/workit-logo.tsx`. The window's imports change from
  `@phosphor-icons/react` to `@phosphor-icons/react/ssr`.

### Step 4. Leaf components free of Next

- **Package:** the 21 free files of section 3.2, with
  `lib/format-count.ts` and the shadcn files they import
  (`shadcn/tooltip.tsx`, `skeleton.tsx`, `select.tsx`).
- **Website, replaced:** those files in `src/components/ui/` and
  `src/components/shadcn/`, and `jobs/still-loading.tsx`.
- **App, replaced:** `Check` in `src/ui.tsx`; `SearchField`,
  `GLYPH_BUTTON`, `bone` and `StillLoading` in `src/jobs-ui.tsx`.
- **Also:** the window adds `@base-ui/react`. Measure how much the one
  HTML file grows.

### Step 5. The nine Next-bound files, then what they unblock

- **Package:** `UiProvider`; `button.tsx`, `card.tsx`, `chip.tsx`,
  `option-row.tsx`, `section-link.tsx` and `text-link.tsx` with the link
  from the provider; `SegmentedToggle` and the button tabs; `try-again.tsx`
  with `onRetry`. Then the 6 files of section 3.2 that reached Next
  through these, and `components/field-facet.tsx`, `sort-menu.tsx`,
  `filter-actions.tsx`, `all-filters-dialog.tsx` and
  `shadcn/dropdown-menu.tsx`.
- **Website, replaced:** those files. New: one small client file that
  passes `next/link` to `UiProvider` in the root layout. `SegmentedLinks`,
  `TabLinks` and `shallow-routing.tsx` stay.
- **App, replaced:** the rest of `src/jobs-ui.tsx`: `BUTTON` and
  `button()`, `ViewSwitch`, `Facet`, `SearchFacet`, `LocationFacet`'s
  controls, `SortMenu`, `ClearButton`, `AllFiltersButton`, `Chip`,
  `AllFiltersDialog`, `FilterSection`, `Empty`, and `useAnchoredMenu`
  with `AnchoredMenu`, which the website's dropdown menu replaces.

### Step 6. Composites, one at a time

This step waits for the choice between future A and future B ("For
now"). In future B, the app shows these screens from the website, and
this step never happens. Each part below is its own decision and its own PR. Each becomes a
presentational part: data in, callbacks out (`onQueue`, `onSave`,
`onOpen`), and menu items as data. The website binds the callbacks to
server actions and the router. The app binds them to the Bridge.

| Part | Website files | App file |
|---|---|---|
| Job cards | `components/job-posting-card.tsx`; `jobs/listing-card.tsx`, `compact-job-card.tsx`, `match-rail.tsx` | `src/job-view.tsx` |
| A job's page | `components/job-detail/job-detail-header.tsx`; `jobs/[jobId]/action-bar.tsx`, `key-requirements.tsx`, `description.tsx`, `company-tab.tsx` | `src/job-view.tsx` |
| Up Next | `auto-apply/queue-table.tsx`, `queue-filters.tsx`, `row-menu.tsx`, `add-jobs-dialog.tsx` | `src/queue-table.tsx` |
| The seeker shell | `components/app-sidebar.tsx`, `account-menu.tsx` | Built (2026-12-02, the fifth round, above): the window draws the shared rail and bar |

## 6. The options we rejected

### 6.1 Load the live website in the pywebview window

Rejected for the app as it was then, which is future A. In future B it
comes back in a safer form (below). **Chosen since** (D36, 2026-12-02):
the window shows the website's own pages in a web view that cannot reach
the Bridge (`docs/desktop_application_auto_apply.md`, D36 and W14), and
the Mac's Student build does it since 2026-12-22. The reasons below are
why it took that safer form.

- **The Bridge would be open to the website's scripts.** pywebview gives
  every public method of `Bridge` to the page that the window shows
  (`apply-window.md`). With the website in the window, any script on
  it, a third party's script included, could call `Bridge.start`,
  `Bridge.browse` or `Bridge.send_report`. A cross-site scripting bug
  on the website would become a run on the student's computer.
- **The window would need a network.** With no connection, the window
  shows nothing, not even a screen that says WorkIt cannot be reached.
  Sign-in and first run must work before the student has a session.
- **D11 itself is not the blocker.** D11 forbids a local port, and a
  remote website opens none. What it does not fit is how the window
  works today: one bundled page, with the Bridge given to it.
- **It splits the session.** The website signs in with a cookie; the
  app keeps its session in `keyring` (D12).
- **The app would change with each website deploy,** with no app
  release and no review of what the app does.

**The safer form, for future B.** pywebview gives the Bridge to each
window separately. So the website goes in its own window, which gets no
Bridge, and the app's window keeps only its own screens: sign-in, first
run, the run board, the to-dos and Settings. The two meet through the
WorkIt API, which already holds the queue. pywebview has one web view
per window, so this means two windows; one window with both needs
another shell, such as Electron or Tauri. Two shortcuts do not work: the
app's window moving to the website keeps its Bridge, and the website in
a frame of the bundled page loses its sign-in, because WebKit blocks a
cookie in a frame from another site.

### 6.2 Make the repo a monorepo

One npm workspace at the root, with `packages/ui`, `frontend/` and
`apply-agent/window/` in it.

- **It conflicts with W0.** Apply leaves this repo because this repo is
  public (D29). A private app cannot live in a public monorepo.
- **It breaks the root `CLAUDE.md`'s layout rule:** each half keeps its
  own manifest, lockfile and toolchain, and the root holds no tooling.
  A workspace makes one lockfile at the root.

### 6.3 Import `frontend/` from the window

A Vite alias to `../../frontend/src`. It fails for the four reasons in
section 1, and after W0 the path does not exist.

### 6.4 Keep the copies, with a check for drift

A CI script that compares each copy with its source. It finds drift but
does not stop it. The copies differ on purpose in places (the Newest
order, no PDF viewer), so the check would need a list of allowed
differences. That list is a second copy to keep in step.

## 7. Shared API types

**Yes, with limits.** FastAPI writes an OpenAPI schema
(`app.openapi()`, served at `/openapi.json`). `openapi-typescript` turns
it into one `.d.ts` file: types only, no runtime code and no client.
Both front ends can use it.

- **What it covers today:** 129 of the API's 179 routes give a response
  model: 123 with `response_model`, 6 with a return type. Of the other
  50, 32 return a `Response` or a stream (a file, a redirect, an empty
  answer), which has no JSON shape, and 2 return `None`. 16 send JSON
  with no model: 10 have no return type, and 6 return a plain `dict` or
  a `JSONResponse`. Those 16 need a Pydantic model before their types
  are true.
- **The website gains most.** Its hand-written types, such as
  `JobListing` in `jobs/listings.ts`, become aliases of the schema's
  types. A changed field in a Pydantic model then fails the website's
  typecheck, not a page at run time.
- **The window gains less.** The page never calls the API. The Python
  Bridge calls it and passes on named fields (`MATCH_FACTS`,
  `QUEUE_FACTS` in `app_window.py`). The page's `Match` can become a
  `Pick<>` of the schema's `ScoredJob` with those names. A Bridge test
  can check that each name is in the schema.
- **Shared parts do not import API types.** They declare the fields
  they read (section 2.2). So a schema change does not need a
  `workit-ui` release.

**The plan.** A backend script writes `backend/openapi.json` from
`app.openapi()`. The backend's CI job fails when the committed file is
stale. The website generates `src/lib/api-schema.d.ts` from it with an
npm script, and commits the result. After W0, the app generates its own
from a copy of `openapi.json` that it pins, as it pins `workit-ui`. Its
CI fetches nothing (D32). This is its own ticket, after step 2.

## 8. Open questions

1. **The local link** (section 4.5): the copy script or `npm link` with
   deduplication. Step 0 decides.
2. **Where to see the shared parts:** the website's `/design-kit` page
   already exists. A playground in `workit-ui` is a second place to keep.
   Suggested: `/design-kit` only.
3. **The window's file size** with Base UI (step 4).
4. **After W0, how far the app's pin may lag the website's.** Suggested:
   the app moves its pin at least once for each app release (W8).
5. **Who reviews `workit-ui` PRs.** Suggested: the same people and rules
   as WorkIt's `frontend/`.
