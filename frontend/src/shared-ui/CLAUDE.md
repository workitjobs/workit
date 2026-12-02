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
table cells (`table.tsx`) and the group heading (`table-group.tsx`).
Next: the parts on Base UI (Button, Checkbox, the segmented control,
tooltips and menus), then icons, then the larger parts.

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
- **Imports here are relative, with the file's extension** (`./cn.ts`),
  never `@/`: the window has no `@/`, and Node's test runner resolves no
  extension (`frontend/CLAUDE.md`, Commands).
- **Each part's old place keeps a one-line re-export** (`@/lib/cn`,
  `@/components/ui/notice` and the rest), so the website's imports never
  changed: 333 files import `@/lib/cn`. A part moved here leaves the same.
  `components/shadcn/table.tsx` is one: never `npx shadcn add table`,
  which would write shadcn's copy over it.
- **Icons from `@phosphor-icons/react/ssr`**, as the website's lint rule
  asks: the main entry reads a React context a server component can't.
- **The website imports this folder by a relative path or `@/shared-ui`;
  the window by `../../../frontend/src/shared-ui/...`.** A package a file
  here imports must be in the window too, in four places, or the window
  breaks only in CI, whose `apply-window` job installs the window alone:
  1. the window's `package.json`, **at the version the website's lockfile
     holds** (a shared helper runs the same code in both apps:
     `tailwind-merge` is pinned at 3.6.0 in both);
  2. `SHARED_PACKAGES` in the window's `vite.config.ts` (`resolve.dedupe`,
     so it comes from the window's `node_modules`: from here it resolved to
     `frontend/node_modules`, a second React);
  3. `paths` in the window's `tsconfig.json`, for its types;
  4. a `Hand` entry in `apply-agent/scripts/third_party_notices.py` and its
     license text in `apply-agent/legal/licenses/`, since the app ships it.
  Then build the window with `frontend/node_modules` moved away: the page
  must come out the same (checked 2026-12-01).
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
draw nothing. The Apply tab's AI usage warning is the shared `Notice`.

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
