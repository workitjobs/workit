# Shared UI: one copy of WorkIt's UI for the website and the app (KAN-944)

**Status (2026-12-28): being built, in this repo.** Built so far: step
1's tokens and class helper, step 2's match tiers, step 3's icons, step
4's leaf parts and the seeker shell, in `frontend/src/shared-ui/`, which
the website and the window both import. The composites (step 6) come
next. On a Mac the window shows the website's own pages since 2026-12-22
(D36); Windows and Linux keep the window's copies. KAN-944 tracks it,
under the Epic KAN-553 "Design system and accessibility".

**The folder's rules are in `frontend/src/shared-ui/CLAUDE.md`**: no
Next imports, links through `linkAs`, relative imports with extensions,
the four places a package must also go in the window, rebuilding the
window's page, and checking both apps. This doc holds the decision, what
is built and what remains.

## Decided 2026-12-01: a folder in this repo, `frontend/src/shared-ui/`

**Why we stopped copying.** By 2026-12-01 the window held hand copies of
the Jobs page, Up Next, the Application Tracker, Application Info and the shell,
made by several sessions at once, each from its own base. The user found
the window plainly unlike the website, page after page. A port of Up
Next's table class for class, checked by measuring both pages, matched; a
redraw by eye never did. **A part both apps draw moves into the folder;
the window stops copying website code by hand.**

**Why a folder, not a new repo.** The user's call. A separate public
repo (`workitjobs/workit-ui`, a git dependency pinned by commit) was
planned mainly so the shared parts would still reach the app after W0
moved Apply to a private repo. W0 is on hold since 2026-11-29, and in one
repo a change is one PR and both apps always draw the same files. **If
W0 starts again, the folder moves to its own repo then** (the plan is in
this file's git history before 2026-12-28).

**Why inside `frontend/`, not at the repo's top.** At the top the
website's builds failed: Turbopack reads no file above its root, and with
`turbopack.root` moved, the Cloudflare build (OpenNext) failed, since it
takes the app's root from the folder of `package-lock.json`
(the folder's `CLAUDE.md` has the detail). The window's Vite
build reads `../../../frontend/src/shared-ui/` with no setting, and
resolves React and every package from its own `node_modules`.

## What is built

- **Step 1** (2026-12-01): `tokens.css` (the design kit's `@theme
  static` block, moved whole from `globals.css`; the website's built CSS
  stayed byte for byte the same), `shadcn-roles.css`, `base.css`, and
  `cn.ts` (the window's `cx`). CI's `apply-window` job runs on a change
  in the folder.
- **Step 2:** the match tiers.
- **Step 3:** the icons and the filter controls with their shadcn parts.
- **Step 4:** the parts that need only React (`Notice`, `EmptyState`,
  `Card`, `MatchBadge`, table cells, the group heading, the text roles)
  and the parts on Base UI (`Button`, `Checkbox`, `Tooltip`, `Tip`, the
  dropdown menu, the selection bar, `SegmentedToggle`, `TabButtons`). A
  part with a Next.js link is split: `ButtonLink`, `SegmentedLinks`,
  `TabLinks` and `ChipLink` stay in the website, built from the shared
  part's exports. Each old place in the website re-exports, so no import
  changed. The window's Auto Apply page's Queue tab is built from shared
  parts (`apply-agent/window/src/queue-table.tsx` ports only the
  composite's layout).
- **The seeker shell** (2026-12-02, D36): the rail, the top bar, the
  bell and the account menu. What is Next's comes in as props (`linkAs`,
  the rail's `pathname`, `PendingMark`). The window draws them
  (`apply-agent/docs/apply-window.md`, "The window's frame is the
  website's own").

**Next.** The other window screens onto the shared parts (the Application Tracker,
the Jobs page, Application Info, the to-do page, Settings), then the
composites as shared parts that take their data as props (Up Next's
table first, which the window now ports). The `redesign/*` branches
(2026-11-24) never merged: take what they settled (the 16px root, the
kit's Button with `type="button"` by default) as the shared parts land,
not by merging them.

## 1. Why the window cannot import `frontend/` as it is

1. The Jobs page files use `next/navigation`, `next/link` and
   `"use server"` actions over the server-only `@/lib/api`.
2. Many files in `frontend/src/components/ui` import Next directly, or
   through another `ui` file (section 3).
3. Two copies of React would load. Hooks fail with two copies.
4. The root `CLAUDE.md` keeps each half self-contained. The folder is
   its one named exception.

So a part moves into the folder only once it holds no Next import, and
the window resolves every package from its own `node_modules`.

## 2. What to share, layer by layer

| Layer | Shared | Stays in each app |
|---|---|---|
| Design tokens | `tokens.css`: the design kit's `@theme` (colours, radii, shadows, the type scale, easings, widths) and the base rules both apps need | Page-only tokens and keyframes; the way each app loads the font |
| Pure logic | Match tiers, pay and date formats, filter options, description sections, requirement groups, Up Next's groups and order, logo sources, with their tests | Logic that only one app has (the window's Newest order of the matches) |
| Icons and logo | Custom glyphs, the semantic icon names, the WorkIt logo, the Phosphor outline rule | The map from a question to its glyph (website) |
| Base components | `components/ui` parts and the Jobs page controls, with props in and callbacks out | Nothing: one copy |
| Composites | Later, one at a time: job cards, the job page parts, Up Next's table | Each app's data wiring around them |
| Pages and data | Nothing | Website: pages, server actions, `lib/api.ts`, the router, cookies. App: `find.tsx`, `queue-table.tsx`'s wiring, `app.tsx`, `bridge.ts`, `localStorage` |

### 2.1 Design tokens

- **Shared:** the `@theme static` design kit, the base rules every
  shared part needs (the Phosphor glyph outline from KAN-365, the focus
  ring), and the `tailwind-merge` lists in `cn.ts`, which name the tokens.
- **Stays on the website:** the landing palette (`--color-landing-*`),
  Scout's and the view transitions' keyframes, the shadcn bindings
  (`@theme inline`) and the page-only rules in `@layer base`.
- **Both apps keep the browser's 16px root font size.** Every size in
  the kit is in rem. The window set 14px on `html`, so it drew everything
  at 87.5% of the website's size.
- **Stays in the window:** `--container-window`, the `@font-face` that
  inlines Inter, `user-select: none`, and `.rise` and `.sweep`. `.rise`
  moves only and never fades, because WKWebView paused a fade at
  opacity 0 (KAN-887).
- **Base rules sit inside `@layer base`.** A rule outside Tailwind's
  layers wins over every class: the window's focus outline beat each
  `outline-none`, and focused fields showed two purple frames.

### 2.2 Pure logic

Code with no React and no I/O: match tiers (80, 65, 40), pay, post
dates and places, filter options, the description's sections, the
requirements' groups, Up Next's rows, groups and order, and the logo
sources (Brandfetch by domain, then the scraper's logo, then the
initials). The logic declares the fields it reads as its own small types
and never imports an app's types, so an API object or a Bridge object
with those fields fits.

### 2.3 Base components

A shared component gets its data as props and sends each action out as
a callback. It never fetches, never calls the Bridge, never reads the
router and never writes storage. For example, the view switch takes
`view` and `onChange`: the website keeps the choice in a cookie, the
window in `localStorage`. A link is the `linkAs` prop (the folder's
`CLAUDE.md`): the website passes next/link's `Link`, the window a plain
anchor.

### 2.4 Icons and the font

- **Icons** come from `@phosphor-icons/react/ssr`, which uses no React
  context, so it works the same in both apps.
- **The font.** Both apps use Inter, each loaded its own way: the
  website through `next/font/google`, the window by inlining the Latin
  subset of `@fontsource-variable/inter` (its one HTML file loads nothing
  from the network). The shared CSS does not load the font: it sets
  `--font-sans: var(--font-inter), system-ui, sans-serif`, and each app
  sets `--font-inter`.

### 2.5 What stays in each app

- **The website:** each page, its server actions (`actions.ts`), the
  server-only `lib/api.ts` and `lib/session.ts`, the router (`useRouter`,
  shallow routing), cookies, Scout, view transitions and the landing
  pages, and anything that reads the website's data (the answer bank's
  question glyphs, `answerIcon`).
- **The window:** `find.tsx` and `queue-table.tsx`'s wiring, the shell's
  wiring in `app.tsx`, the Bridge contract (`bridge.ts`), `view.ts`,
  `words.ts`, `report.tsx` and the window's own tokens.
- **What differs on purpose** (`apply-window.md`, "What differs from
  the website": Start applying, the Resume column with no PDF viewer)
  becomes a prop or a slot of the shared part. It never becomes a second
  copy.

## 3. What is left to move (audit of 2026-11-24)

The audit followed each file's imports to the end. Some files below have
moved since (Button, Card, Chip, the segmented control and the tabs,
split as section 2.3 says); the rest wait.

**Files in `frontend/src/components/ui` that import Next directly:**

| File | What it uses Next for | What it needs |
|---|---|---|
| `button.tsx` | `next/link` in `ButtonLink` only | `Button` and `buttonClasses` shared; `ButtonLink` stays |
| `card.tsx` | `next/link` when `href` is set | `linkAs` |
| `chip.tsx` | `next/link` in `ChipLink` only | As `button.tsx` |
| `option-row.tsx` | `next/link` for a WorkIt path | `linkAs` |
| `section-link.tsx` | A `next/link` with an arrow | `linkAs` |
| `text-link.tsx` | A styled `next/link` | `linkAs` |
| `segmented-control.tsx` | `next/link` and shallow routing in `SegmentedLinks` | `SegmentedToggle` shared; `SegmentedLinks` stays |
| `tabs.tsx` | `next/link` and shallow routing in `TabLinks` | Button tabs shared; `TabLinks` stays |
| `try-again.tsx` | `useRouter().refresh()` | An `onRetry` callback; the website passes `router.refresh` |

**Files that reach Next only through another `ui` file** move once that
file is split: `confirm-buttons.tsx` and `toast.tsx` (through
`button.tsx`), `empty-state.tsx` (`card.tsx`), `filter-chip.tsx`
(`chip.tsx`), `load-failed.tsx` (`try-again.tsx`, `button.tsx`,
`card.tsx`), `select-field.tsx` (`button.tsx`, through `field-facet.tsx`).

**The Jobs page and Up Next sources:**

- **Free of Next:** `src/lib/match.ts`, `jobs/format.ts`,
  `jobs/filter-query.ts`, `auto-apply/queue-layout.ts`,
  `src/lib/job-logo.ts`, `components/logo.tsx`, `jobs/still-loading.tsx`
  and `jobs/[jobId]/description.tsx`.
- **Bound to the website's data:** the job cards reach
  `save-job-button.tsx` (`useRouter`, a server action). Up Next's
  `queue-table.tsx`, `queue-filters.tsx`, `row-menu.tsx` and
  `add-jobs-dialog.tsx` reach `auto-apply/actions.ts` (`"use server"`).
  `key-requirements.tsx` is `server-only`. These need step 6's split: the
  look moves, the data wiring stays.

## 4. The order of work

Each step moves code and does not change any look. **Each step is done
when** both apps build, both apps' tests pass, CI's `apply-window` check
passes, and the Jobs page and the window's Find jobs and Up Next look the
same as before in a side by side screenshot. Tokens come first (every
class names a token), then the pure logic, then the leaf components,
then the composites, which import them. Steps 1 to 4 are built (above).

### Step 5. The Next-bound files, then what they unblock

- **Shared:** `option-row.tsx`, `section-link.tsx` and `text-link.tsx`
  with `linkAs`; `try-again.tsx` with `onRetry`; then the files that
  reached Next through the split ones, and `components/field-facet.tsx`,
  `sort-menu.tsx`, `filter-actions.tsx` and `all-filters-dialog.tsx`
  where not yet moved.
- **Website:** each old file keeps a one-line re-export.
  `SegmentedLinks`, `TabLinks` and `shallow-routing.tsx` stay.
- **App, replaced:** what remains of the window's hand copies of these
  (`src/jobs-ui.tsx`'s controls, `useAnchoredMenu` with `AnchoredMenu`,
  which the shared dropdown menu replaces).

### Step 6. Composites, one at a time

Each part below is its own decision and its own PR. Each becomes a
presentational part: data in, callbacks out (`onQueue`, `onSave`,
`onOpen`), and menu items as data. The website binds the callbacks to
server actions and the router; the app binds them to the Bridge. On a
Mac, where the window shows the website's pages (D36), a composite the
window no longer draws needs no shared copy.

| Part | Website files | App file |
|---|---|---|
| Job cards | `components/job-posting-card.tsx`; `jobs/listing-card.tsx`, `compact-job-card.tsx`, `match-rail.tsx` | `src/job-view.tsx` |
| A job's page | `components/job-detail/job-detail-header.tsx`; `jobs/[jobId]/action-bar.tsx`, `key-requirements.tsx`, `description.tsx`, `company-tab.tsx` | `src/job-view.tsx` |
| Up Next | `auto-apply/queue-table.tsx`, `queue-filters.tsx`, `row-menu.tsx`, `add-jobs-dialog.tsx` | `src/queue-table.tsx` |

## 5. The options we rejected

### 5.1 Load the live website in the app's own window

Rejected for the window that holds the Bridge. **Chosen since in a safer
form** (D36, 2026-12-02): the website's own pages show in a web view
that cannot reach the Bridge (`docs/desktop_application_auto_apply.md`,
D36 and W14), on the Mac's Student build since 2026-12-22. The reasons
for that form:

- **The Bridge would be open to the website's scripts.** pywebview gives
  every public method of `Bridge` to the page the window shows. Any
  script on the website, a third party's included, could call
  `Bridge.start`, `Bridge.browse` or `Bridge.send_report`, so a
  cross-site scripting bug would become a run on the student's computer.
- **The window would need a network.** Sign-in and first run must work
  before the student has a session, and with no connection.
- **It splits the session.** The website signs in with a cookie; the
  app keeps its session in `keyring` (D12).
- **The app would change with each website deploy,** with no app
  release and no review.

Two shortcuts do not work: the app's window navigating to the website
keeps its Bridge, and the website in a frame of the bundled page loses
its sign-in, because WebKit blocks a cookie in a frame from another site.

### 5.2 Keep the copies, with a check for drift

A CI script that compares each copy with its source finds drift but does
not stop it. The copies differ on purpose in places (the Newest order,
no PDF viewer), so the check would need a list of allowed differences,
which is a second copy to keep in step.

## 6. Shared API types (a plan, its own ticket)

**Yes, with limits.** FastAPI writes an OpenAPI schema
(`app.openapi()`, served at `/openapi.json`). `openapi-typescript` turns
it into one `.d.ts` file: types only, no runtime code and no client.

- **What it covers (counted 2026-11-24):** 129 of the API's 179 routes
  give a response model. Of the other 50, 32 return a `Response` or a
  stream, 2 return `None`, and 16 send JSON with no model; those 16 need
  a Pydantic model before their types are true.
- **The website gains most.** Its hand-written types, such as
  `JobListing` in `jobs/listings.ts`, become aliases of the schema's
  types, so a changed Pydantic field fails the website's typecheck, not a
  page at run time.
- **The window gains less.** The page never calls the API; the Python
  Bridge passes on named fields (`MATCH_FACTS`, `QUEUE_FACTS` in
  `app_window.py`). A Bridge test can check each name is in the schema.
- **Shared parts do not import API types.** They declare the fields
  they read (section 2.2).

**The plan.** A backend script writes `backend/openapi.json` from
`app.openapi()`, and the backend's CI job fails when the committed file
is stale. The website generates `src/lib/api-schema.d.ts` from it with an
npm script and commits the result.

## 7. Open questions

1. **Where to see the shared parts:** the website's `/design-kit` page
   already exists. Suggested: `/design-kit` only.
2. **The window's file size** with Base UI: the page carries every
   shared part's classes, used or not (the folder's `CLAUDE.md`, "The
   window's use").
