# CLAUDE.md — shared UI

Loaded on top of `frontend/CLAUDE.md` when you work in this folder.

## What this folder is

The one copy of WorkIt's UI that both front ends draw (KAN-944,
`../../../docs/shared_ui.md`): the website (this Next.js app) and WorkIt
Auto Apply's window (`apply-agent/window/`, Vite). A change here changes
both. Today it holds the design tokens (`tokens.css`); the plan's next
steps move the class helper, the pure logic, the icons and the leaf
components here, one at a time.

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
  these files and has no Next.
- **The website imports this folder by a relative path or `@/shared-ui`;
  the window by `../../../frontend/src/shared-ui/...`.** A file here that
  imports a package (React, Base UI, Phosphor) needs that package in the
  window's own `package.json` too, resolved from the window's
  `node_modules` (the window's `vite.config.ts` must alias or dedupe it:
  CI's `apply-window` job installs only the window). Not needed yet: the
  tokens are CSS only.
- **A change here rebuilds the window's page.** Run `npm run build` in
  `apply-agent/window/` and commit `apply-agent/src/apply/student_page/index.html`
  in the same PR. CI's `apply-window` job runs on a change here
  (`.github/workflows/ci.yml`, the `apply_window` filter) and fails when
  the committed page differs from its build.
- **Check both apps after a change.** The website: `npm run build` and
  `npm run cf:build` in `frontend/`. The window: its page tests
  (`apply-agent/docs/apply-window.md`).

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
