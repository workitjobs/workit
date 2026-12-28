# CLAUDE.md — frontend

The Next.js app. Loads on top of the root `../CLAUDE.md`, which holds the
repo-wide rules (branches, cross-platform scripts, where docs go).

@AGENTS.md

## Where this folder sits

`frontend/` is the whole Next.js project and nothing above it is part of the
build: Next resolves `src/app` from the directory it runs in, so the project
root and `next.config.ts` must share a folder. The `@/` alias stops at
`frontend/src` on purpose; app code never reaches a path outside this folder,
and `backend/` is not importable from here.

Stack: Next.js 16 (App Router, Turbopack), React 19, TypeScript strict,
Tailwind CSS v4, ESLint 9, Prettier. Node 20.9+, targeting 22 LTS (root
`.nvmrc`).

**Browsers: Safari 16.4 is the floor** (Tailwind v4's and Next 16's own),
and a page the signed-in app shows must hold on the WebKit that came with
the student's Mac: WorkIt for Mac's window shows these pages in a web view
(D36, `../docs/desktop_application_auto_apply.md`), which runs the WebKit of
the installed macOS and never gets a Safari update. So a feature newer than
16.4 needs a fallback, or a reason it can stay broken:
- **A growing text box is a `GrowTextarea`** (`components/grow-textarea.tsx`),
  not a bare `<textarea className="field-sizing-content">`: Safari has
  `field-sizing` only since 26.2, and before that the box stays one row and
  hides the rest of its text. An `<input>` that sizes to its text carries a
  `size` for the same case (the resume title).
- **pdf.js loads through `loadPdfjs`**, which picks its `legacy` build below
  Safari 17.4 (the pdf.js bullet below).
- Cosmetic gaps are left: View Transitions (Safari 18.0),
  `scrollbar-gutter` (18.2) and `text-wrap: pretty` (26.0) do nothing
  before them. The marketing pages (Popover API, Navigation API) are not
  shown in the window.

## Commands

Scripts are in `package.json`; run them from `frontend/` (the root mirrors
them). Notes the scripts don't say:

- **Install with `npm ci`.** Plain `npm install` rewrites `package-lock.json`;
  use `npm install <pkg>` only when adding a dependency, and only here.
  On a Mac it drops the top-level `@emnapi/core` and `@emnapi/runtime`
  entries, and CI's `npm ci` on Linux then fails with "Missing:
  @emnapi/runtime from lock file". Copy them back from `main`'s lockfile,
  and check it with `npm ci` in a `node:22` container before pushing.
- `typecheck` runs `next typegen` first because `LayoutProps`/`PageProps` are
  generated route types that do not exist on a fresh clone; bare `tsc` fails.
- **A class added only in a `.ts` or `.tsx` file can miss the dev server's
  CSS**: Turbopack rebuilds Tailwind's CSS when a CSS file in `globals.css`'s
  imports changes, not when a scanned file does, and its cache keeps the old
  CSS through a restart. If a new class draws nothing, check the served CSS
  for it before blaming the class; a real edit to a CSS file in the graph
  brings it in.
- **`next.config.ts` sets `deprecated.looseRouteMatching`**: without it,
  `next dev` on Next 16.4+ answers 404 for every page outside `(seeker)`
  (a Next bug, vercel/next.js#99830, set off by
  `(seeker)/@modal/[...catchAll]`). Builds and CI stay green, so after a
  Next upgrade open `/login` in `npm run dev` as well as reading CI.
- **Tests are Node's own runner** (`node --test`), for pure modules only:
  `npm test`, or one file with `node --experimental-strip-types --test
  tests/lib/autofill-answers.test.ts` (Node 22 before 22.18 needs the flag).
  There is no component or browser runner; CI runs `npm test` on every PR.
  - **Tests live in `tests/`, in the same folders as `src/`** (KAN-1168):
    `src/lib/degrees.ts` is tested by `tests/lib/degrees.test.ts`. A test
    an older branch adds under `src/` still runs; move it to `tests/`.
  - **A tested module uses relative imports with the `.ts` extension**,
    not `@/` and not a bare path: Node resolves no extension, so the test
    fails with "Cannot find module". A type-only import can use `@/`.
  - **The script's pattern is in double quotes**: `cmd` on Windows keeps
    single quotes as part of the name and runs 0 tests and passes. Read
    the count, not only the exit code.
  - **`node --test` reads its paths as globs**, so a test under a dynamic
    route's folder (`[jobId]`) runs nothing when named as it is: write
    `[[]jobId[]]` in a quoted path, or the run passes with "tests 0". A
    `$(find ...)` list skips those files the same way (44 of 74 tests ran).
- **To test a resume upload**, use a file from `frontend/public/resumes/`.
  The folder is git-ignored because it holds real people's resumes, so put
  your own there once, in the primary checkout: `npm run worktree` and every
  Superset workspace's setup copy it into the new worktree with the env files.
  Delete an upload once the test is done; it lands in the shared database.
- **`npm run env` pulls `../.env` and `.env` from Infisical**
  (`scripts/env.mjs`, `../docs/secrets.md`). It needs the Infisical CLI
  signed in, pulls both folders before it writes either, keeps the lines
  Infisical lacks, prints key names only and writes nothing on a failed
  pull. It names any key that `.env.local` also sets, since Next reads
  `.env.local` over `.env`.

## Deployment

**Cloudflare Workers through OpenNext** (KAN-294, ADR 0004): the Worker
`workit-web` at `workitjobs.ai`, configured in `wrangler.jsonc`, deployed by
CI with `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`. Vercel is retired
(root `CLAUDE.md`).

- **A branch can be shown at https://preview.workitjobs.ai** before it
  merges (`../.github/workflows/deploy-preview.yml`; how to run it:
  `../.github/CLAUDE.md`, "Deploy preview"). It is a second Worker,
  `workit-web-preview`, in `wrangler.preview.jsonc`: keep that file in step
  with `wrangler.jsonc` (the same settings but the name, the self-reference
  and the address). It reads the production API, so it is for the marketing
  pages; to sign in there, its `/auth/callback` must be on Supabase's
  redirect list (below). It has no `GOOGLE_CLIENT_SECRET`, so Google sign-in
  there goes through Supabase.
- **Scripts**: `cf:build` runs `next build` and turns `.next/` into
  `.open-next/`; `cf:preview` serves that output in the local Workers runtime;
  `cf:deploy` uploads it. Each is one binary, so `cf:preview` and `cf:deploy`
  need a fresh `cf:build` first. `npx wrangler deploy --dry-run --outdir
  <dir>` prints the upload size with no Cloudflare login: the Workers Paid cap
  is 10 MiB gzip (the cached pages are assets and do not count). Never run a
  real deploy locally.
- **The Worker's size is its cold start** (KAN-782). Each new copy of the
  Worker parses the whole script before it answers (about 1 s cold against
  0.06 s warm), and no ping keeps copies warm: Cloudflare starts and drops
  them itself. So keep the script small: `"minify": true` in
  `wrangler.jsonc`, and a library only the browser runs stays out of the
  server bundle: a bare `import()` in a client component still puts its
  target there, so guard it with `typeof window === "undefined"`, which the
  bundler folds (`loadPdfjs`). Measure with the dry run above and
  `npx wrangler check startup`. **Phosphor keeps only the weights the app
  draws** (KAN-801): a loader cuts each glyph's table to regular plus the
  weights `components/icon-weights.ts` names for it (Icons, below), or every
  route's server chunk carries all six. **Still open:** copies of shared
  modules that Turbopack puts in each route's server chunk (server actions,
  `custom-icons.tsx`, base-ui), with no setting to share them; and the Node
  proxy brings Next's server and `@vercel/og` with its two WebAssembly files
  (4.6 MB) into the bundle, which only moving the proxy to the Edge runtime
  would drop (`src/proxy.ts`, below).
- **`@opennextjs/cloudflare` is pinned exactly**: each release's peer range
  sets a floor on `next`. Raise them together; a newer adapter on an older
  Next fails to install.
- **`NEXT_PUBLIC_*` are build-time.** Next inlines them into the bundle, so
  they must be set where `cf:build` runs (the CI build step), not as Worker
  vars or secrets. Server-only runtime values (`API_URL`, never
  `NEXT_PUBLIC_`) are `vars` in `wrangler.jsonc`, or Worker secrets if secret.
- **The build bakes `.env*` files into the Worker** as fallbacks under its
  vars (`.open-next/cloudflare/next-env.mjs`). Build for a deploy only where
  no `.env.local` exists (CI), or the local `API_URL` ships as a fallback.
- **`src/proxy.ts` stays a Node proxy.** OpenNext bundles Node middleware as
  "experimental"; a real session refresh under it is untested. If a later
  adapter rejects it, rename it back to `middleware.ts` exporting
  `middleware` on the Edge runtime (ADR 0004).
- **`next/image` is unoptimized on Cloudflare** (`next.config.ts`): logos
  load from their own hosts, since the Cloudflare Images binding bills per
  unique transformation past 5,000 a month, which the feed's logos would
  outrun. The optimizer is on only where `VERCEL` is set, which OpenNext's
  build never does; `remotePatterns` and the SVG settings stay for the day
  it returns.
- **`public/_headers` gives `/_next/static/*` a one-year immutable cache**
  (KAN-368), or every full load pays a 304 round trip per hashed file.
  Never widen it past `/_next/static/*`: HTML and un-hashed `public/` files
  would stop updating for users after a deploy. After a deploy, `curl -sI`
  one chunk, one CSS file and one woff2 and look for `immutable`.
- **Prerendered pages come from the static-assets cache**
  (`open-next.config.ts`, KAN-368): `cf:deploy` copies each prerendered
  page's `.cache` file into the Worker's static assets under `cdn-cgi/`,
  and the Worker answers from it with no render. Its keys carry the build
  ID, so a deploy never serves the last build's HTML. The config drops
  writes and keeps the stock cache's `name`, which `cf:deploy` checks.
  - **It is read-only**: a page given `revalidate` never refreshes, and the
    data cache stays off, so a fetch's `revalidate` keeps nothing (`apiGet`
    takes none). A slow public read is kept by the API (`backend/CLAUDE.md`,
    "The filter row's options are kept per process") or read once per visit
    in a layout. A page that must refresh needs the R2 cache and a bucket.
  - **A prerendered page reads no runtime value** (`API_URL`, a Worker var
    or secret): it is served as CI's build drew it, with none of them, so a
    link built from `API_URL` would point at `localhost`. Link to a route
    handler that builds it per request (`/connect/claude/add`). The clock
    too: the footer's copyright year (`new Date().getFullYear()`) is frozen
    at build time and rolls over with the first deploy after 1 January
    (KAN-368).
  - After a deploy, `curl -sI https://workitjobs.ai/` must show
    `x-nextjs-cache: HIT`, with a first byte well under 0.2 s.
  - **Still open:** a cold isolate still loads the Next server before it
    reads the cache; `enableCacheInterception` (in `dangerous`) would answer
    before that, and is untried.
- **The OpenNext build is not guaranteed on Windows.** Run `cf:*` in WSL, or
  leave them to CI; `dev`, `build` and the rest work natively.
- **OAuth needs each origin allow-listed in Supabase** (Authentication → URL
  Configuration → Redirect URLs): production, a wildcard for previews and
  `http://localhost:3000`, each with `/auth/callback`; Supabase silently
  falls back to its Site URL for any origin not on the list. Settings' links
  and confirm emails add `?next=/settings/...`; if Supabase sends those to
  its Site URL, add a `**` wildcard entry for each origin's callback.
  `lib/request-origin.ts` builds the origin from `Host` (on Cloudflare
  `x-forwarded-host` is whatever the browser sent; it reads that header only
  where `VERCEL` is set), and assumes https for any host but localhost when
  `x-forwarded-proto` is missing.
- **Google sign-in needs each origin's `/auth/google/callback` on the
  Google OAuth client** ("WorkIt web sign-in" in Google Cloud project
  `workit-auth-518218`, `../docs/secrets.md`; Credentials, Authorized
  redirect URIs): production, preview, `http://localhost:3000` and
  Supabase's `https://zhdrvdrojipkluhzgsea.supabase.co/auth/v1/callback`,
  which the fallback uses. Google takes no wildcards, so a new origin signs
  in with Google only once it is added. The Worker needs the
  `GOOGLE_CLIENT_SECRET` secret (`GOOGLE_CLIENT_ID` is a var in
  `wrangler.jsonc`); without it, Google falls back to Supabase's callback
  (`docs/auth.md`).
- **Uploads up to the 5 MB cap reach Next in production**: Cloudflare allows
  100 MB request bodies.

## Architecture

- **Route groups.** Seekers and companies are different account types, not
  modes. Seeker screens sit at the root inside the `(seeker)` route group;
  company screens sit under a real `/company` prefix. A route group adds no
  URL segment, so two groups cannot both define `/profile`; the prefix also
  makes the auth guard one path check. Auth screens (`login/`, `signup/`),
  the connector's consent page (`connect/claude/`, KAN-377), the desktop
  app's sign-in page (`app-sign-in/`, KAN-723, `../docs/auth.md`),
  `extension-setup/` (KAN-495) and `design-kit/` sit outside both shells.
  - **`app-sign-in/`'s Connect opens the app's link in its own click**: a
    browser opens another app only from a click on the page, so an
    automatic connect after sign-in leaves the app closed. Its "Not you?"
    signs this browser out (local scope) and returns through /login with the
    same challenge, or the app connects to whichever account the browser
    holds. The code to paste shows only when the API says `paste` and the
    app asked with `code=1`.
  - **`/login?next=` and `/signup?next=` go back only to the paths in
    `lib/sign-in-next.ts`** (`/connect/claude`, `/app-sign-in`, onboarding's
    Extension step): never widen it to any path, which would make the
    sign-in page an open redirect. Google's flow cookie carries `next` to
    `auth/google/callback`, and the Supabase fallback's `redirectTo` to
    `auth/callback`, which also follows `/settings/`. The cards' links to
    each other keep it (`withNext`). A first OAuth sign-in still goes to
    onboarding, and email sign-up drops `next` (the confirm link comes from
    Supabase's template).
  - **A finished seeker never sees the Extension step again** (KAN-864):
    `onboarding/applicant/page.tsx` redirects `?step=extension` to
    `/home?installed=1` once `account.onboarding_completed` is true, and
    Home's `InstalledToast` shows a one-time toast and strips the param.
  - **`/extension-setup` prerenders, so it reads no runtime value**: its
    buttons are relative paths, and its Connect your Claude card links to
    `/connect/claude/add`, never `claudeConnectorLink()` (Prerendered pages,
    above).
  - **Every way into the connector is one link**, `lib/claude-connector.ts`
    (KAN-383): Claude's Add Custom Connector dialog filled in with WorkIt's
    name and `<api>/mcp`, or the directory listing once
    `CLAUDE_CONNECTOR_LINK` is set. Read it on the server and pass it down;
    never write the claude.ai URL anywhere else. What can't read it opens
    `/connect/claude/add`, a route handler that redirects to it.
  - **Starting the student's Claude is one link too**: `CLAUDE_START_URL`
    and `CLAUDE_TRIGGER` in the same file, used only by Write with Claude
    (`auto-apply/write-with-claude.tsx`), which also copies the trigger
    since claude.ai's `?q=` is undocumented. Never put the student's data in
    that link: it lands in browser history.
  - **Disconnecting Claude is WorkIt's**, in Settings' Integrations
    (`lib/connector-actions.ts`, `DELETE /applicants/{id}/connector`): it
    revokes every token the student's Claude holds, which removing the
    connector in Claude alone doesn't.
- **The business side is hidden until it ships** (KAN-239). `src/proxy.ts`
  redirects `/company` and `/onboarding/company` (and everything under them)
  to `/coming-soon` before its env check, so a clone with no env file is
  gated too. `components/account-type-switcher.tsx` has its toggle commented
  out and always submits `applicant`. A first Google sign-in skips
  `/signup/choose-account-type`: `/auth/callback` finishes it as an
  applicant and goes to onboarding (KAN-573). **A failure in that step signs
  the new session out, and a session with no account type never reaches a
  seeker page or onboarding** (`lib/account-setup.ts` sends it to
  `/auth/finish`, which tries again): otherwise a student gets in with no
  account, and every page loads and none works (`../docs/auth.md`, OAuth).
  To bring the business side back, delete the proxy block and
  `app/coming-soon/`, uncomment the switcher's toggle, and have the callback
  redirect a new identity to `/signup/choose-account-type`. The API still
  accepts company signups; the gate is the UI only.
- **A link to the site unfurls into one card** (`lib/share-card.ts`,
  `public/og-image.jpg`, KAN-540). The root layout sets the image and
  `metadataBase` and no title or description, so each page's own carry
  over to its preview. Next replaces a parent's `openGraph` whole, so a page
  that sets its own spreads `SHARE_DEFAULTS`, or it loses the image. The
  image is a static file, not an `opengraph-image` route, so a crawler gets
  it with no Worker (`src/proxy.ts` skips `.jpg`). It is the hero recomposed
  at 1200 x 630 (2x). **A change to the hero's headline or look means taking
  it again**, in the same PR: raise `v` in `SHARE_IMAGE.url`, so chat apps
  fetch the new picture, and change its `alt`; otherwise links show the old
  hero for weeks.
  - The home page's tab title is short (`site.tabTitle`, a tab shows about
    30 characters); its description is `homeDescription` in data.ts, in
    other words than the hero's line, which a preview shows beside it.
  - **Every page's description leads with what the reader gains** and uses
    no word of WorkIt's own ("experience bank") or count of forms. A
    signed-out link to an app page such as `/jobs` unfurls as Sign In, so
    that page's description is written for it too. A title that names
    WorkIt takes no " · WorkIt" (`publicPageMetadata`).
  - After a deploy, check a link in a preview debugger: a platform caches
    the old card for days.
- **Search engines read `app/sitemap.ts` and `app/robots.ts`** (KAN-1112),
  both on `SITE_URL` in `lib/share-card.ts`. The sitemap lists the public
  marketing pages only (`featurePages`, and `/pricing` only while
  `PRICING_LIVE`); the coming-soon placeholders ask not to be indexed and
  stay out. robots.txt disallows each top-level app, admin, sign-in,
  onboarding, API and developer route, so a new one joins its list. A rule
  there matches by prefix: the seeker's Help is `/help$` and `/help/`, since
  a bare `/help` would block `/help-center`. A public page's metadata comes
  from `publicPageMetadata` (title, description, canonical address and a
  share card); the home page sets its own. The proxy's matcher leaves both
  files out.

## Marketing site

Read `docs/marketing-design-system.md` before styling anything in `app/(landing)/`.

- **The marketing design system is `docs/marketing-design-system.md`**
  (KAN-923). A style that breaks it goes in the doc first, with the user's
  yes. Judge a section in the page, between its neighbours. A file
  `page.tsx` does not mount is an old scene: restyle it before it returns.
- **WorkIt sells quality, never volume**: no line sells more applications or
  promises replies or offers. **The first screen says what WorkIt is. Say a
  thing once on the page.** **Every claim is tied to its source** (`problems`
  in `data.ts`, each content file's top comment); Auto Apply's copy matches
  `autofiller_extension/CLAUDE.md` and ADR 0006. The testimonial stays hidden
  (`testimonial.show`) until a real quote exists: never invent one.
- **Never a placeholder in the page's biggest picture** (`animation` and each
  `visual` are required in `types.ts`). **A hero has one call to action**
  (`GetStartedButton`); another offer is a header link.
- **A picture shows only what the app has, under its own names**, and changes
  when the screen does; a company stands only on its hiring system in
  `scraper/boards.csv`. **Still open:** the editor's Fit panel and Add
  Section, the Tracker's calendar and "group by company" lines, and
  `updates-visual.tsx`'s replies are ahead of the app.
- **The hero city's height caps fit the hero's text** (`step` in
  `city-model.ts`): a text or size change means measuring again, signed out.
  **Check a new class name against landing.css first**: a reused old name drew
  nothing. A content file imports its animation from
  `features/animations.tsx`, or every page loads all of them; a first render
  never reads reduced motion (hydration fails). Never `dynamicParams = false`
  here: unknown addresses 404 through `(landing)/[...catchAll]`.
- **Scout is off the site** (`HIDDEN`, `features/catalog.ts`) and **Resources
  ▾ is archived** (`RESOURCES_IN_NAV`); a `soon` item renders
  `ComingSoonPage`. The Help Center is `/help-center`: `/help` is the app's.
- **The header's grid marks switch on `data-grid`**
  (`floating-header.tsx`). **`.landing:has()` is banned**: it blocked a slow
  phone for 1.2 s. Its fill is a layer behind the nav, or a menu's blur sees
  nothing. Google's button always has `EmailSignUpLink` under it.
- **The desktop app is offered for Mac and Windows** (KAN-1154):
  `/download` draws a button for each system. The Windows one links to the
  Setup (`WINDOWS_DOWNLOAD_URL` in `lib/auto-apply-desktop.ts`, which each
  run of `publish-app.yml` points at its newest build); null says coming
  soon again. The line under the buttons says Windows 11, the one version
  the team ran the app on. A signed-in or legal page for both systems says
  "the WorkIt app" (Application Info, Settings, the Connect page, Privacy,
  Terms), and the marketing pages say "the desktop app"; no page for both
  says "WorkIt for Mac" (`GLOSSARY.md`, The WorkIt app).
- **The Mac app's offers wait for its build**: `DESKTOP_DOWNLOAD_URL`
  (`lib/auto-apply-desktop.ts`) is set; null takes the app off the site.
  `/download` is the one download page; the site offers the app, never the
  extension, as the download (`docs/screens.md`, "The desktop app on the
  website").
- **Pricing is hidden** (`PRICING_LIVE`, `pricing/live.ts`; the redirect is
  never permanent). Plans and limits live in its `data.ts`; paid buttons lead
  to free sign-up until `PAID_PLANS_ON_SALE`, set only once billing ships.
  Free's Tailor limit is `ai_tailor_cap`: change both together.
  `.glass-card` and `.landing :focus-visible` are unlayered and beat any
  Tailwind utility: a ring on a glass card loses, so use an outline, and a
  focus colour needs `!`.
- **A product section's headline is 30 to 40 characters**, so it takes two
  lines at every width. A row's body opens on what the student gains, never
  on a button's name or a limit, which read as a manual.
- **After icon or import changes, restart the dev server**: Turbopack kept a
  stale copy and every page failed with "module factory is not available".
- **Contrast on tints**: labels 12px and under on a tint or glass are
  `ink-muted` (meta grey fell under 4.5:1). White text on a feature colour
  uses its `onGlow`, never `glow`, and on gold `--color-gold-ink` (5.9:1).
- **Marketing buttons are the three roles in `buttons.tsx`**: a page may
  recolour one for a tier, never its shape or height. **A solid card is
  `.surface-card`**, with no `ring-*` or `shadow-*` utility.
- **A signed-in visitor's header says "Open WorkIt"** (KAN-743):
  `data-signed-in` is set before paint from the `workit-signed-in` hint, which
  every cookie write makes through `sessionCookieWrites`. The hint is for the
  header only, never for access.
- **The marketing pages run Lenis with the wheel native**
  (`smooth-scroll.tsx`): its glide read as lag. **Nothing runs a frame loop at
  rest**: one kept the main thread 96% busy. Script scrolls use
  `scrollPageTo`. **Each page keeps its place under its own key**
  (`workit:landing-scroll`, never `workit:scroll`, or the Jobs feed loses it).
  A scroll area inside a page takes `data-lenis-prevent`; never import
  `lenis/dist/lenis.css` (its `html.lenis { height: auto }` undid `h-full`)
  or set `scroll-behavior: smooth`; Lenis ticks in `frame.setup`.
- **Scroll-driven motion stays cheap, or the page lags**: **animate
  transforms**, never `top`, `left`, `width` or `height` (a bar that fills
  grows by `scaleX` from its left end), and opacity; end a blur on `none`, keep scroll-linked things out of SVG
  and loops in CSS, and measure on a production build at 4x CPU. Motion
  runs a scroll-linked value off the main thread only for `opacity`,
  `filter`, `clipPath`, `transform` and `backgroundColor`, through an
  array-range `useTransform` on an HTML element, so a scale or rise is a
  `transform` string, never `scale`, `x` or `y` (those always run as
  script). One pose per element per frame, `will-change-transform` on one
  script moves; never fade a `preserve-3d` root; never a motion
  `repeat: Infinity`. **Loops stop off screen** (`data-paused`,
  `hold-offscreen.tsx`). A `data-*` mark on `<html>` is written only when
  it changes. Reduced motion: a first render never reads it (`useMounted`
  first), and `FeatureMotion`'s `MotionConfig reducedMotion="user"` covers
  the feature pictures. **Keep every scroll-linked range inside 0 to 1**:
  Motion hands scroll-linked opacity and filters to the browser's own
  animations, which throw on a keyframe offset past 1, and one range
  ending at 1.01 crashed the whole page. An `AnimatePresence` in a scene
  never takes `initial={false}` (it blocks every first animation inside
  it), and a `popLayout` child takes the `ref` it passes.
- **What a shell pulls into the browser, every page under it loads**: after a
  layout, header, footer or content change, `/privacy` stays near 215 KB.
- **Type on the marketing pages**: headlines are Plus Jakarta Sans
  (`font-display`), everything else Inter, sizes from `TYPE` in
  `layout-parts.tsx` (MDS); the app never uses `font-display`.
- **There is no Pause Animations button.** **Still open:** WCAG 2.2.2 on
  the home page (the city, logo strip and hub loop with no pause), and whether "company job boards" becomes "careers
  page" in Job Matching's rows and the FAQ, as on the logo strip.
- **In the Browser pane CSS animations hold at their first frame**: before a
  screenshot run `document.getAnimations().forEach((a) => { try {
  a.finish() } catch { a.currentTime = 15500 } })`, or look in Chrome.
- **The legal pages, `/privacy` and `/terms`**, render signed out with no
  redirect (Google's OAuth check), and say only what the code does. A change
  to what WorkIt collects, shares or sends to a model updates `/privacy` and
  `LEGAL_UPDATED`. **The WorkIt app sections are the exception**
  (KAN-848): they describe the app as it ships, and the `/terms` one pairs
  with `../apply-agent/legal/EULA.txt`.

## The signed-in app

- **The Calendar is built but hidden** (`CALENDAR_LIVE`, false, in
  `(seeker)/calendar/live.ts`): `/calendar` stays, unlinked; what it shows
  is `docs/screens.md`, Calendar. `useWide` in `calendar-view.tsx` reads
  `@3xl/main` off a probe element, so the breakpoint lives in the class
  alone. **A kind's look is one map**: `KIND_STAGE` (colour) and
  `KIND_ICON` (glyph) in `(seeker)/stage-colors.ts`, read by the Calendar,
  Up Next and the timeline; a new kind joins both. Home's Next Up, Up Next
  and Waiting are archived (KAN-261): `docs/screens.md`, Seeker Home.
  While it is off, no line sends a student to it: Create Event adds "and
  your Calendar" only while it is live (KAN-826). Set the flag to bring the
  sidebar row and those words back. **Help has no row in the account
  menu** either (`HELP_LIVE` in `(seeker)/account-status.tsx`): its page
  is a placeholder, so the row waits for guides; /help still answers.
- **The Applications board is archived** (KAN-256): `docs/screens.md`,
  Applications.
- **The seeker shell is flat, and its panel is a rail that is always
  open**: widths, names, sheet and frame are `docs/design.md`, The two
  shells. What the code must keep:
  - **The xl panel (224px) comes from xl classes alone** (`RAIL_WIDTH`,
    `RAIL_BUTTON` in `shared-ui/app-sidebar.tsx`, KAN-1133), so the
    server's HTML is right and nothing flashes on load.
  - **Each section has one name everywhere a student reads it** (panel,
    bar, titles, Back links, breadcrumbs, any line that sends them there),
    at most two lines on its tile. Never "Applications Tracker", "Resumes &
    Experiences", "My Profile" or "Documents" (Resumes & Letters' old name;
    older notes here keep it).
  - **The rail lists the places a student works in**: a page read once (a
    download, a promotion) is a link in its section or a marketing page
    (`/download`).
  - **On hover and press only the fills move; the icon stays still**
    (KAN-426): a nudge on the gliding fill read as the row jumping. **The
    current fill never slides**: it lands at once as its link starts
    navigating (`useLinkStatus`), while `aria-current` stays on the
    committed row. The panel never moves the page: no pin, peek or
    `--panel-gain` on the seeker side. A height worked out from the
    shell's chrome (the job rail's `100svh-4rem`) changes with the shell.
  - **The bar and the page share one gutter constant**: `SEEKER_GUTTER` is
    `shared-ui/gutter.ts`'s `PAGE_GUTTER`, so they cannot drift (KAN-1069).
    The bar keeps the page's scroll bar room (`BAR_SCROLL_ROOM` in
    `(seeker)/layout.tsx`), or the name ends 8px past the page's edge; the
    account pill hangs its padding into the gutter (`lg:-mr-4`).
  - **The job header's facts are their own `@container`**
    (`job-detail-header.tsx`, KAN-917): measured on the header, a narrow
    pane gave them 85px columns that broke words. Page widths and the
    posting's panel: `docs/design.md` and `docs/screens.md`, Jobs.
- **WorkIt for Mac's window shows the seeker pages in an "in the app"
  mode** (D36, W14 of `../docs/desktop_application_auto_apply.md`;
  `lib/workit-app.ts`, tested). Its web view adds `WorkItAutoApply/<v>` to
  the user agent (`apply-agent/src/apply/site_view.py`); the shell then
  draws the page alone (the app draws rail and bar), keeping the bar's
  title for screen readers, and `WorkItFrame/full` restores the website's
  own. The mode is read per request (`getAppMode`,
  `lib/workit-app-server.ts`) and handed down (`AppModeProvider`,
  `useAppMode` in `components/workit-app.tsx`).
  - **The mode only hides and reroutes; it never grants anything**: a user
    agent can be faked, so no read, write or access check depends on it.
  - In the mode the extension's parts go through `OutsideApp` (a new part
    that makes no sense in the app goes there), `/auto-apply` reads
    nothing (the app draws its queue over it), Auto Apply gains Job-Site
    Accounts (`/auto-apply/accounts`), and a queue change goes through the
    API, then tells the app (`queue-changed`). Pages outside the seeker
    shell never read the mode.
  - **The messages only tell the app what happened; none asks it to act**
    (the user's call): the site's code comes from the network, so no
    message may start a fill, open a screen or touch the Mac.
    `AppPageReport` sends `ready` (pathname) on a full load and `page` on
    each move, never the query, which can hold a search's words.
  - **Every message goes through `sendToApp`**: `{ v: 1, type, ...fields }`
    with exactly that type's fields, at most 4,096 characters, checked by
    `checkAppMessage`, posted to `window.webkit.messageHandlers.workitApp`
    and never awaited. The app's `read` in `site_view.py` checks the same
    shapes (main frame, WorkIt's origin only), so a new type or field
    changes both sides and their tests, and a changed meaning raises `v`.
    With no handler, a caller does what it does outside the app.
  - **The app moves the page through `window.__workitApp`**
    (`AppNavigation`, `APP_HOOK`, `AppHook`): `go(path)` is `router.push`,
    `prefetch(path)` Next's own `router.prefetch` ("No copy of a page",
    below), each for a path `isAppPath` takes. `site_view.py`'s `HOOK`
    holds the name in a test. It is the app's way in only.
  - **To try it**, open `/dev/app-host` under `npm run dev` (a 404 in any
    build): a fake app (the `workit-dev-app` cookie) that logs each message
    with its verdict. Both read the cookie in development only
    (`lib/workit-app-server.ts`): loosened, a cookie would make the shell
    write a stand-in handler before the page's scripts in production.
    In development the shell writes that handler before the page's scripts
    (`getFakeAppShim`), as WebKit does; one added on load missed `ready`.
- **The company sidebar is pinned or opens on hover** (KAN-300,
  `components/hover-sidebar.tsx`): size by `useSidebarPin().pinned` and
  key CSS on `data-pinned`, never shadcn's `state` or `data-state`, which a
  peek flips (`docs/design.md`).
- **The seeker's home is `/home`.** `src/proxy.ts` moves `/dashboard` there
  with its query; the route that sends each account to its own home is
  `/go-home`. The company side keeps its Dashboard.
- **The seeker layout has a `@modal` slot** (KAN-364): Settings opens
  through `(seeker)/@modal/(.)settings`, and a hard load draws the same
  modal over Home (`docs/screens.md`, Settings). **Nothing opens over the
  modal** (KAN-563): a form is a step in the section's place
  (`settings/settings-step.tsx`, `useSettingsStep`), never a `Dialog`.
  The slot's `default.tsx` and `[...catchAll]/page.tsx` render nothing:
  without the catch-all a slot keeps what it last matched, so a link out
  left the modal open over the next page. The catch-all makes
  `@next/next/no-html-link-for-pages` flag every internal `<a href>`: use
  `<Link>`, or disable the rule on that line with the reason where a full
  reload is the point.
- **The seeker layout wraps the page slot, and only the page slot, in
  `<Suspense fallback={null}>` inside `ShallowRouting`, with a
  `display: contents` div inside the boundary** (KAN-368). Without it a
  hard load sent no byte of the shell until the slowest read answered.
  Never wrap `{modal}` or add a `loading.tsx` beside the layout (it would
  wrap `@modal`). The div lets React play a `<ViewTransition>` enter on
  the reveal (`docs/motion.md`). **Still open, two costs.** On a hard load
  `redirect()` and `notFound()` answer 200 (meta refresh, or a client
  not-found with `noindex`), so no page can rely on a real 3xx or 404. And
  a streamed boundary shows no sooner than 300 ms after the first frame,
  so a fast page lands up to 300 ms later; the real spread is unmeasured.
- **The seeker pages stand on a white ground**: ground, edges, fills,
  joins and skeleton colour are `docs/design.md`, "White ground, white
  cards, soft edges, dark field edges" and Components. One rule it lacks: a
  hand-drawn button uses `border-surface`, never `border-subtle`.
- **Every signed-in link prefetches on intent only, never in view**
  (`components/intent-link.tsx`). Seeker pages and shared components
  import `Link` from `@/components/intent-link`, never `next/link`: it sets
  `prefetch={false}` and prefetches on a pointer move, focus or touch
  start, at most once in 30 s per link. **Why:** idle tabs on the live
  site re-prefetched every link in view without end (2026-12-01: 134,217
  requests in an hour, the database stalled 16 hours); a link not set to
  prefetch never enters Next's in-view queue. What starts the loop is
  still open. A pointer that has not moved does not count. An explicit
  `prefetch={false}` passes through for a link that only moves the query.
  **Check a link change on the live site or a production build** (`next
  dev` never prefetches): an idle page sends 0 `?_rsc=` requests in 5 s.
  The marketing (`app/(landing)/`) and admin pages still use `next/link`.
- **No copy of a page: a signed-in page is never drawn again from the
  browser's copy** (no `staleTimes` in `next.config.ts`). Most saves clear
  no page cache (only the resume actions call `revalidatePath`), so a copy
  drew the page from before a save, and the next save sent its old fields
  back over the edit, with no error. Never add a copy until every save
  clears it. Nor a full `router.prefetch` (it keeps the page 5 minutes,
  `staleTimes.static`); use Next's own kind, as `IntentLink` does. Nor a
  background `router.refresh()` on a return: it empties the prefetch cache.
- **A slow seeker page gets a `loading.tsx` drawn in its own frame**
  (KAN-368): Next prefetches a dynamic route only down to a loading
  boundary, so without one a click changes nothing until the reads end.
  Only a slow page gets one: React holds a shown fallback 300 ms.
  - **A skeleton stands at the height of what replaces it, and follows its
    card in the same change**, or the part pops in at another size. Check
    by holding the read (a short delay, taken out after) and measuring.
  - **A skeleton shows no text the page replaces**: draw titles as
    `SectionHeadingSkeleton` (`ui/section-heading.tsx`) with `aria-label`.
    Only what works or stays the same stays real (bar title, Back, a page's
    top tabs, filters, Tailor steps, a line on a long wait). Tabs inside a
    loading panel, and every match tile, are bars of their size.
  - **A page with child routes keeps its page and `loading.tsx` in a route
    group** (`resumes/(list)`, `auto-apply/(queue)`, the company's
    `jobs/(list)` and `jobs/[jobId]/(detail)`; KAN-561): a `loading.tsx`
    wraps every route under its folder. The company side has its own
    `error.tsx` and `not-found.tsx`.
  - **A client-side read draws a skeleton too** (`ResumeListsSkeleton`),
    never a "Loading…" line.
  - **Every failed read is `LoadFailed`** (`components/ui/load-failed.tsx`,
    KAN-819), `compact` inside a card, tile or dialog. Without `onRetry`,
    Try Again is `router.refresh()`: a full reload in Settings' modal draws
    it over Home. A part that mounts a canvas once draws its failure apart
    (`StreakFailed`), so a retry mounts it fresh. Other errors:
    `docs/design.md`, "An error shows where the student acted".
  - **A part that draws only once it hydrates keeps a skeleton until its
    first frame** (`drawn` in `home/streak.tsx`), or its room stands blank.
  - **Two long reads stream in two `<Suspense>`**, and every read starts
    before the first `await` (Home awaits only the account).
  - **Settings' modal has no `loading.tsx`**: one under `@modal` drew a
    second modal; each section streams in its own boundary.
  - **A clickable row holds its hover tint while pending** (`data-pending`),
    and **the profile photo loads `lazy`**, or the page's `<ViewTransition>`
    holds the commit until the uncached photo downloads.
- **Nothing in the root layout or the root `not-found` may read cookies,
  headers or the session** (no `getCurrentAccount`, `getSessionUser`,
  `cookies()`, `headers()`; KAN-368): Next renders the root not-found into
  every page, so one read makes every route dynamic. The signed-in hint's
  inline script reads `document.cookie` in the browser (KAN-743). Check
  with `NEXT_PUBLIC_SUPABASE_*` set (the deploy's `cf:build` log, or
  `npm run build` with `.env.local`): `/` is `○`, `/features/*` `●`, and
  `.next/prerender-manifest.json` lists `/`. CI cannot catch it: with no
  env, `createSupabaseServerClient` throws first and `/` shows `○`. The
  404's "Back to Home" goes to `/go-home` (`app/go-home/route.ts`), which
  reads the session on click and redirects with `homePath()`.
- **A fresh visit to `/jobs` draws in one round trip** (KAN-368): the page
  draws Best Match with the default saved filter (`getDefaultFilters` in
  `jobs/listings.ts`, KAN-1104), then `jobs/canonical-url.tsx` writes that
  address in place. It must equal `sortHref('match', saved)` exactly, and
  the page reads sort and filters from the address: `RememberFeed`,
  `ScrollMemory` and Load More key on it, so a drifted one loses the list
  on Back (and `pay_per` `hour` with no range reads back as `year`). The
  no-results Clear Filters (`ClearFeedFilters`, KAN-823) replaces it with
  `sortHref(sort, NO_FILTERS)` for the same reason. Never bring
  `redirect()` back: two round trips, a blank panel between. **Still
  open:** the bar shows bare `/jobs` for about 0.4 s (until page-enter
  ends), and a filter pick then builds its URL from the bare address.
- **Pages render a `<div>`**, not a `<main>`: shadcn's `SidebarInset` is
  the `<main>`. Pages size off `@container/main` (`docs/design.md`).
- **A screen's fixture data lives in a sibling `data.ts`**, so the swap to
  real data touches one file. A live fetch a client `data.ts` cannot hold
  gets a sibling marked `import "server-only"` (`jobs/listings.ts`). A
  live fetch in a page calls `await connection()`, or `next build`
  prerenders it with no API running.
- **Every read from the API gives up after 10 seconds**
  (`withReadTimeout` in `lib/api-timeout.ts`, in `apiGet` and `apiFetch`'s
  GET): with no limit a hung database left pages blank for 30 s with no
  error; now the caller's `catch` shows `LoadFailed` or drops the part.
  **A write is never limited**: Tailor, Generate, Scout and uploads run
  longer, and a write given up on could still finish. Supabase Auth is not
  covered: the proxy's `getClaims` waits on Auth, which shares the
  database, so a hung database still holds a signed-in page there.

- **The application tracker is live and has no fixture** (KAN-261): its
  URL and code keep `applications` (`docs/screens.md`, Applications, has
  the screens). Saved and applied jobs come from the API
  (`applications/tracked.ts`, cached per request by `getTracker` in
  `data.ts`), with the Jobs page's score (`?scored=true`) and the sent
  resume (KAN-267). A failed read of it or its events shows an error,
  never stand-in cards. The application's page reuses
  `jobs/[jobId]/job-view.tsx`, never a copy (KAN-1162). The API says
  which answer is a cover letter (`GET /applicants/{id}/cover-letters`),
  never the page. The headline and the timeline's order are tested rules
  in `applications/[jobId]/steps.ts`; change them there, never in a
  component. Each tracker write offers Undo (`undo.ts`) or asks first.
- **A button inside a clickable row or card never opens the row on a near
  miss** (`lib/row-click.ts`, KAN-566): `ClickableRow` ignores a click
  from outside the row (React passes a portal's clicks up) and one on a
  link, button or menu item.
- **A stage past applied is still applied**: every "did they apply?"
  check is `hasApplied` in `(seeker)/applied.ts`, never
  `stage === "applied"`.
- **The Inbox is archived** (KAN-428): `INBOX_LIVE` in
  `(seeker)/inbox/live.ts` hides every screen that shows or promises
  emails (`../docs/email_tracker.md`, "Archived").
- **Auto Apply never picks a saved job for a batch**: only the job's own
  Auto Apply click queues it, or Add Jobs, where the seeker picks each one
  (`auto-apply/add-jobs-dialog.tsx`, the one place several jobs queue).
- **A row that picks on a click skips its checkbox by role**, never by
  `button`: Base UI draws a Checkbox as `<span role="checkbox">` beside a
  hidden `<input>`, so a guard on `"a, button"` toggles each pick twice.
  A select box's click stops in its cell, or the row opens the job.
- **Up Next's rules live in code names** (`docs/screens.md`, Auto Apply,
  has the screen): rows group by whether WorkIt started the job (`groupOf`
  in `auto-apply/queue-table.tsx`), never per tab state, or a job jumps
  groups as its tab opens and closes; a row's status is one item, never a
  second line; rarer actions go in `auto-apply/row-menu.tsx`, worded;
  Remove From Queue is `REMOVE_FROM_QUEUE` everywhere. The ⋯ column stays
  at the right edge (`useClipped`). A role title wraps, never truncates
  (a `title` is not there for touch or keyboard). A folded column closes
  to no width rather than leaving the DOM, since the group heading's
  `colSpan` counts every column.
- **Auto Apply is the queue alone**: `AutoApplyTabs` draws no tabs while
  `TABS` holds one page; a second page brings them back and needs the bar
  title "Auto Apply" (`bar-title.tsx`). The layout draws the frame. A new
  page of the section is a tab; work a job asks for is a row's status or
  a notice over the queue, never a tab or a banner.
- **A table row that opens nothing carries no `group/row`**, or its frozen
  cell tints alone on hover.
- **Application Info is in Settings** (`settings/application-info/`,
  `sections.ts` says why; `docs/screens.md`, Application Info). Each part
  is `/settings/<part>` (`settings/[part]/page.tsx`, which a section's own
  folder wins over), with Settings' `save-row.tsx` and its guard
  (`useLinkGuard` in `settings-modal.tsx`: a followed link unmounts the
  modal with every edit). Old addresses forward: `/auto-apply/info/<part>`
  on the server, bare `/auto-apply/info` by its hash in the browser
  (`hashHref`), since the extension still opens
  `/auto-apply/info#writing-samples`. **Every part draws in one block and
  shows by `data-part` in CSS** (`application-info.tsx`, `info-part.tsx`):
  the answer parts share one answer bank, the parts stay mounted so an
  unsaved edit survives a switch, and a part that works out its own
  `hidden` from the address hydrates wrong and leaves the page empty.
  Every card has one head in every state (`card-head.tsx`).
- **A screener fact's `note` is a claim about the Fill engine**
  (`SCREENERS` in `lib/autofill-answers.ts`, KAN-1037): change it with
  the engine's rule (fill-engine `src/rules.ts`).
- **Written Answers saves through the connector's own save**
  (`PUT .../written-answers`, KAN-385, which runs WorkIt's answer checks):
  never give pasted text a save of its own, since it may come from any
  AI, and never send it to the extension; the open tab fills it on its
  own poll. An Essay fact saves into the entry it names
  (`answers/fact-box.tsx`, `PUT .../essay-facts`), never the answer box.
- **Every resume dialog picks through `ResumeLists`**
  (`jobs/resume-picker.tsx`, KAN-360): change it there, never per dialog.
- **Tailor is one step per view** (`jobs/[jobId]/tailor`;
  `docs/screens.md`, Tailor). `TailorScreen` holds the step in state, so
  Back keeps the picks; `?step=keywords&source=<picker key>` opens Choose
  Keywords. A new step joins `TAILOR_STEPS` in `tailor-steps.tsx`. A wait
  is never a step (`TailorRunning`). **A pick never moves Choose
  Keywords' score, and nothing there picks in bulk**: that paid the
  student to claim skills.
- **A saved or applied job is off the Jobs page; the tracker holds it**
  (KAN-217): `GET /jobs` leaves out tracked stages
  (`JobFilters.tracked_by`). In the browser one tested rule,
  `jobs/feed-stages.ts`, says which jobs a list shows: every list (the
  feed, /search, its fallback, the rail, Top Matches) lays the stage
  changes since its render (`rememberStage` in `jobs/shown-list.ts`) over
  the stages it drew with (`drawnAt`). **Every button that changes a
  stage calls `rememberStage`**, Undos included, or the rail and other
  buttons go stale.
- **A toast is the inverted surface, 8 seconds with an action, 5 without**
  (`ui/toast.tsx`; `docs/design.md`).
- **A seeker page's title is in the top bar, and it has no description**
  (`(seeker)/bar-title.tsx`; the company bar is `company/bar-title.tsx`).
  The bar reads the title from the address, so it shows before the page
  streams; a new section joins `TITLES`. **One h1 per view** (KAN-560):
  the bar's title is the h1 on a section's own page; a job beside the list
  is h2 (`JobDetailHeader`'s `titleAs`), a 404 under a section the h1
  (`EmptyState`'s `titleAs`). **A modal never changes the bar title.**
- **/search keeps the filter row, and shows what its words filter by**
  (KAN-308, `search/search-facts.tsx`, `../docs/search.md`). A new fact
  the API reads needs a label in `factLabel`, or its chip shows the raw
  key.
- **A "Back" link to a dynamic page goes back in history when it can**:
  Next reuses a dynamic page only on a history Back, so `BackToJobs` calls
  `router.back()` when `cameFrom()` is its target; a link re-runs the feed
  and Best Match.
- **`staleTimes.dynamic` stays 0** (KAN-425): `router.refresh()`, which
  nearly every save calls, clears the client cache for the current page
  only, so other pages would show the old state on a return. Turning it on
  needs every write to call `revalidatePath` first. Make a slow page fast
  where its data comes from.
- **Every other seeker Back goes to the page that opened it**
  (`(seeker)/back-link.tsx`, KAN-363): `BackLink`, or `useBack` for a
  control drawn its own way. `openerOf` (sessionStorage, 50 pages) records
  the opener on each forward arrival, never on a return. A new Back uses
  them, never a fixed `href`; a page a Back can name joins `PAGES`. Not
  the job page (`BackToJobs`), a 404, or a step form's Back (`phoneBack`,
  `useTailorBack`).
- **An entry's section is `EntrySection`: a fixed `Section` or "custom"**
  (KAN-498, `../docs/custom_sections.md`). `EntryFields`, `BankEntry` and
  `EntryDraft` take it as a type parameter; intake works on fixed ones
  only (`isFixed`). `model.ts`'s `groupOf`, `groupsOf` and `printedOrder`
  repeat the backend's `custom_key` and `printed_order`: change both
  together. Every `ResumeCopy` carries `sections`, or no custom entry
  prints. **A draft holds fields and bullets only** (`draftOf`): the API
  refuses any other key with a 422.
- **Every resume write clears the router's copies, but the editor's saves
  never do** (KAN-443). Write actions in `lib/built-resume-actions.ts`
  and `lib/resume-actions.ts` call `resumesChanged` or
  `revalidatingResumes` (`lib/resume-revalidate.ts`). **In Next 16.3 any
  `revalidatePath` in an action renders the current page again, whatever
  path it names**, so the editor's per-edit saves and Fit never call it
  (each edit would recompile the PDF); they, the Tailor run and Generate
  call `markResumesStale` (`lib/resumes-stale.ts`), and the Resumes list
  rereads on mount when it is set. A write that revalidates calls no
  `router.refresh()` too. A resume page's Delete passes `leaving`, or the
  page renders again as a 404 before the push.
- **A resume looks and acts the same on every page that shows it**
  (KAN-825; `docs/screens.md`, Resumes): one Primary mark (`PrimaryBadge`
  in `components/resume-row.tsx`, `PrimaryStar` on a resume's own page),
  one list rename (`RenameField`; a resume's page renames in its title,
  `TitleField`), and one title row with no ⋯ (`ResumeTitle`,
  `TitleRowProvider` for its error line). A new place uses them.
  **`RowMoreMenu` hands no focus back to ⋯ after Rename** (`finalFocus`),
  or the new field loses it.
- **A job posting's page has a rail of jobs beside it** (KAN-297), drawn
  by `(seeker)/jobs/layout.tsx` so it survives job-to-job navigation. It
  reads the list `FeedList` last showed (`jobs/shown-list.ts`); a new list
  whose cards open job pages writes it too. Its rows are `CompactJobCard`.
  Every reader that pages roles goes through `nextPage`
  (`jobs/list-pages.ts`); a session list builds on `sessionStore`
  (`jobs/session-store.ts`) and ages by `LIST_FRESH_FOR`. The rail checks
  its age on every job opened and when it goes stale, never on mount
  only: it stays mounted and would sit on its skeleton for good. Its Load
  More keeps pages in `feed-pages` beside the first page, or Back cuts the
  list short.
- **The Card View is archived; the split view is the only view**
  (`CARD_VIEW_LIVE` in `jobs/view.ts`); set it true to bring the view
  back. Its column rules and why the column starts at 102rem are in
  `jobs/feed-columns.tsx`'s header comment.
- **The Jobs page's Split view is the job page's frame** (KAN-519,
  `docs/screens.md`): the layout draws the header and rail, /jobs draws
  only the first job, and a click opens that job's page, so Best Match is
  never scored per click. Never draw the open job with a query. **The
  view switch writes `document.cookie` in the browser** (`jobs/
  view-store.ts`, `useJobsView(drawn)`, KAN-916): never set the cookie in
  a server action, which redraws the whole page and rescores. **/jobs and
  /search draw both views from one list** (`ListViews` in
  `jobs/list-views.tsx`): the open job takes its row's score
  (`fromList`), a switch reads it through `openJob`, and a view never
  reads the list itself.
- **Still open:** on a hard load of the split view the rail is a skeleton
  until the script reads sessionStorage (`RememberShownList`); drawing it
  on the server waits on KAN-917's rail rewrite.
- **Split-frame layout traps**: `flex-1` beside a fixed height does
  nothing, so the frame takes `flex-none` or the rail never scrolls; the
  job pane is `relative`, since an absolute element in a clipping frame
  needs a positioned ancestor inside it or the page scrolls into blank
  space; a list card is its own `@container/card`, since a container's
  own classes cannot ask its width.
- **Keep `search/layout.tsx` the same as `jobs/layout.tsx`** (KAN-917):
  the first result opened mounts the jobs layout's `JobsRailFrame` in its
  place, so both must draw the same, and the rail restores its scroll on
  the remount (`railScroll`). Only the split view has a rail.
- **The split view's list keeps its settled look**: edged, rounded cards
  (`SPLIT_LIST`, `SPLIT_ROW`), a 600 title, a heading rule that meets the
  list's edge in a T, and the job's buttons in the pinned bar.
- **A wide column goes at a row's start or end, never its middle; shorten
  the value before widening it** (`ONE_ROW_FACTS`, so `formatSalary`
  writes a range short). **A card's height is its body's, never its match
  rail's**: reasons are short API labels (`text`, with `detail` as the
  tooltip).
- **An icon button has a circle only on the page ground** (IconButton's
  `soft`); on a white card, header or panel it is a bare `quiet` glyph.
- **A card marks the exception, never the common case**: no "Auto Apply"
  chip (KAN-1028), since Auto Apply fills nearly every posting.
- **One Apply on a job Auto Apply can fill**
  (`jobs/apply-split-button.tsx`): Auto Apply first, sharing
  `useAutoApply` and `ApplyDialog`; `Button`'s `segment` draws the parts.
- **The feed's loading state is its last first page** (KAN-287,
  `jobs/feed-fallback.tsx`, `jobs/feed-pages.ts`). The snapshot lives
  apart from the kept Load More pages, so dropping one never drops the
  other, and only a fetched page dates either: a rewrite on every mount
  would restart `LIST_FRESH_FOR` and keep stale pages alive. A wait past
  five seconds says so (`jobs/still-loading.tsx`).
- **Saved Filters is a menu after Sort** (KAN-1104,
  `jobs/saved-filters.tsx`), built from the app's `DropdownMenu`,
  `RowMoreMenu`'s dialog pattern and `DeleteDialog`, with no look of its
  own. It is read once per visit (`getSavedFilters`,
  `SavedFiltersProvider`), and each write answers with the whole list.
  **The one in use is worked out from the row, never stored**
  (`sameSavedFilters`, `withSavedPicks`, `holdsSavedPicks`).
- **A filter or sort change on /jobs asks the API for its list alone**
  (KAN-916, `jobs/list-data.tsx`). What no filter changes is read once per
  visit in a layout: the filter options in `jobs/layout.tsx`, the stages,
  tailored resumes, account type and bank prompt in
  `jobs/(list)/layout.tsx`, a route group so a job's page reads none. A
  new read goes in a layout's context, never the page, unless the filters
  change it. **A filter and a sort both replace the address**
  (`jobs/filters.tsx`), so Back leaves the list.
- **Promote to `src/components` on the second consumer**, not in anticipation;
  anything used by one route stays beside it (the per-route `icons.tsx`).
- **`src/components/ui` is hand-written and is what screens import**;
  `src/components/shadcn` is vendored (`docs/shadcn.md`). **Read
  `docs/shadcn.md` before running any `shadcn` command**, from this
  folder: re-running `init` silently undoes `components.json`.
- **One Button, `ui/button.tsx`**, the only place button classes are
  written; ESLint keeps app code off `shadcn/button.tsx` (and `badge`,
  `card`). Never add a look or a height for one screen
  (`docs/design.md`, "A button has four looks").
- **Icons are Phosphor's, from `@phosphor-icons/react/ssr`** (KAN-350;
  `docs/design.md`, Brand and icons). **A glyph ships only the weights
  `components/icon-weights.ts` names** (KAN-801): the Turbopack loader
  `scripts/phosphor-weights-loader.cjs` cuts the rest, so an unlisted
  weight draws nothing. `icon-weights.test.ts` fails on an unlisted or
  unused `weight=`; a weight set through a variable joins its
  `INDIRECT`. The loader stops the build if Phosphor's table changes, so
  check it on a Phosphor update. The WorkIt app's window keeps every
  weight. **The bundler takes `icons.tsx` whole**, so a client component
  the root layout or a marketing page mounts draws Phosphor's glyph
  itself or `sparkle-icon.tsx`.
- **Design rules in `docs/design.md`, Components and Type**: an icon's
  colour says its job; a bare glyph button takes `place`, never a size;
  a tooltip only for an unclear glyph, after 600ms (never set
  `TooltipProvider`'s delay back to 0); contrast on white and `well`;
  form buttons by form kind; a delete answers with `ConfirmButtons`
  (`components/ui/confirm-buttons.tsx`), never two buttons by hand;
  clicked things are 450, with no `antialiased`; reading text is 12px or
  more, and the lint fails `text-meta` on a `<p>`, an `id` or a
  `role="alert"`/`"status"`; one AI mark, `SparkleIcon`
  (`shared-ui/sparkle-icon.tsx`), Tailor's `TailorIcon` excepted.
- **A match score is red, orange, yellow or green, only through
  `matchColor()`** (`lib/match.ts`; `docs/design.md`, Colour): keep all
  four bands coloured; a landing scene takes `--color-updates`, never a
  `--color-match-*` token.
- **A button is a rounded rectangle; a pill is a chip** (`ui/chip.tsx`):
  a `className` may place it or colour a state, never change its box. The
  `no-restricted-syntax` rule in `eslint.config.mjs` cannot read `cn()`,
  a template or a variable, so keep overrides out of those.
- **A target is 24px, 44px under `pointer: coarse`, set in the part**
  (`hit-area`, KAN-557). Never put `hit-area` on an element with a control
  inside it: its `::after` takes the inner control's presses.
- **A field, a radio or an answer tile comes from `ui/`** (KAN-559): a
  screen never writes its own `<input>`, `<textarea>` or `FIELD_CONTROL`;
  a named exception joins `docs/design.md`'s list.
- **Nothing bounces at a scroll's end** (`globals.css`): the document and
  each `<main>` take `overscroll-y-none` (Y only, so swipe back works), a
  scroll box `overscroll-none`, never `overscroll-contain`, which still
  bounces.
- **One scrollbar, in `globals.css`**: never set `scrollbar-width` or
  `scrollbar-color` on an element but for `none`, or Chrome drops the
  rules there.
- **Every white block on a seeker page is `ui/card.tsx`**, titled by
  `SectionHeading`, never raw classes (`docs/design.md`). Page spacing:
  `py-6` under the bar, `gap-6` between groups, `gap-4` between cards,
  a `loading.tsx` at its page's width.
- **Build class strings with `cn()` from `@/lib/cn`**: plain
  interpolation leaves both conflicting utilities. `cn()` cannot merge
  across groups (`border` and `border-t-*`), so `ui/card.tsx` sets its
  accent edge one side at a time.
- **Tailwind v4 is configured in `src/app/globals.css` via `@theme
  static`**; tokens live in `src/shared-ui/tokens.css`
  (`src/shared-ui/CLAUDE.md`): change one and rebuild the window's page
  in the same change. Write token names (`text-body`), never `text-sm`. A
  new token or shared component gets its `/design-kit` row
  (`design-kit/data.ts`), and a control its States row, in the same
  change. **A States row forces hover and focus from the live
  stylesheet** (`StateCell`, `ForcedStates`): never type a variant's
  classes into the kit, since Tailwind builds only classes in the source.
  **A kit row that reads the URL sits in `<Suspense>` with
  `<ShallowRouting>`**: without it `npm run build` fails, which `npm run
  dev` never shows.
- **Never key a Tailwind `group-*` variant on the shell wrapper, or on any
  large ancestor whose attribute changes often** (KAN-368): Chrome then
  restyles that ancestor's whole subtree while the rule is in the
  stylesheet. Use `in-data-*` or `[sel_&]`, and check the built CSS has no
  `sidebar-wrapper)[data-peek`.
- **Name a variant for its role, never its look**: `primary`, `positive`,
  `quiet`, not `blue`, `green`, `plain`.
- **`components/company-logo.tsx` hosts are allow-listed** in
  `next.config.ts` and must match `scraper/workit_scraper/logos.py`: with
  the optimizer on, an unlisted host fails the whole page. Where
  `images.unoptimized` holds (Cloudflare) nothing checks the list, so keep
  it current anyway. The logo stays
  hidden until measured; next/image reports a load only once decoded,
  which a hidden tab holds back, so test with the page visible.
- **A job's logo is a list of sources, best first** (KAN-442,
  `lib/job-logo.ts`'s `jobLogo`; `../docs/job-pipeline.md`): every job
  tile takes `jobLogo(job)`, never `job.logo_url`. **Brandfetch loads
  straight from the browser** (`unoptimized`, not in `remotePatterns`):
  its terms refuse a server fetch. Its client ID is
  `NEXT_PUBLIC_BRANDFETCH_CLIENT_ID` (`../docs/secrets.md`). `jobLogo`
  is in `lib/` because server modules cannot call a `"use client"` export.
- **`src/react-canary.d.ts`** loads React's canary types (`<ViewTransition>`,
  `addTransitionType`): the App Router runs React canary and `@types/react`'s
  stable entry lacks them.
- **A page can take Scout's panel over** with
  `components/scout/scout-takeover.tsx` (the editor passes `float`). Open
  it only on a click, never on page load; a link may open it once, then
  drop its query param.
- **Scout's entry points are archived**: `SCOUT_LAUNCHER_LIVE` in
  `(seeker)/layout.tsx`, and `FILL_WITH_SCOUT_LIVE` (its new place is
  **still open**) and `ASK_SCOUT_LIVE` in `components/scout/live.ts`,
  never a "use client" file: a server import from one is a client
  reference, which is never false. **A Scout control that does not work
  is not drawn, never greyed.** While off, the panel shows only while a
  page holds it (`scout-panel.tsx`), since its open state outlives the
  page.

- **The company table (`app/company/table.tsx`) and the Applications list
  (`(seeker)/applications/list.tsx`, KAN-282) are TanStack Table v9**, and
  every shadcn data-table example in circulation is v8. Read the guides in
  `node_modules/@tanstack/react-table/skills`, not a blog post. Auto
  Apply's two tables (KAN-285) are plain shadcn `Table`s with sort
  headings: a short table with no column moves gains nothing from
  TanStack. A new seeker table starts from the Applications list's
  promoted pieces (`components/clickable-row.tsx`, `match-badge.tsx`,
  `reflow.tsx`, and `field-facet.tsx`, now in `shared-ui/`), never a copy.
  **The Jobs page's filters are built from the same parts** (KAN-823):
  `FieldFacet`, the Tracker's `SearchFacet`
  (`applications/field-filters.tsx`, `labelOf` for role slugs),
  `facetClasses`, `FacetLabel`, `check-row.tsx` and
  `all-filters-dialog.tsx` (with `AllFiltersSkeleton`), all in
  `shared-ui/`. Change a filter's look in the shared part, never in
  `jobs/`: copies there drifted from the Tracker's.
- **How many rows a table or list shows depends on where it sits.** A
  full-page table (the Applications list, Up Next) shows every row and the
  page scrolls. A list inside a dialog scrolls inside itself at one
  height, `--spacing-scroll-box` (`max-h-scroll-box` or `h-scroll-box`,
  320px), as Add Jobs does. **A list in a tile on a page never scrolls
  inside it** (KAN-828): it shows a fixed number of rows and See More
  (Home's Top Matches, `SHOWN` in `home/top-matches-frame.ts`), or the
  mouse wheel moves the list and not the page. The one exception is the
  grouped resume list (`ResumeScroll`, `components/resume-list.tsx`): five
  cards in a dialog, and on a page (Resumes, Tailor's Pick a Resume) it
  scrolls inside itself down to the page's foot (`fill`), so the search
  and buttons above it stay in view.
- **A filter whose rows the page already holds moves the URL in place**
  (`useShallowPush`, `docs/motion.md`): Live Activity's Status and sort
  (KAN-285). A tick passes `{ replace: true }`, so ticks are not steps of
  Back.
- **pdf.js (`pdfjs-dist`, pinned exactly) loads on the resume pages
  only** (the editor, an upload's page, Tailor's page and the Resumes
  page's duplicate modal), through `loadPdfjs` in
  `(seeker)/resumes/[resumeId]/pdf-pages.tsx`, an `import()` inside an
  effect: it is about 110 KB gzip plus a 290 KB worker that every other
  page would pay for, and its module touches browser globals, so a
  top-level import breaks the server render. The worker comes from
  `new URL("pdfjs-dist/build/pdf.worker.min.mjs", import.meta.url)`, which
  Turbopack emits as a static file. **A WebKit older than Safari 17.4 gets
  pdf.js's `legacy` build** (`loadPdfjs` picks it when
  `Promise.withResolvers` is missing): the modern build calls it with no
  fallback and draws no page, and WorkIt for Mac's web view runs the
  WebKit macOS shipped with (macOS 14.0 to 14.3 are below 17.4). A new use
  of pdf.js goes through `loadPdfjs`, never its own `import("pdfjs-dist")`.
  **Still open:** check that the first `npm run build` emits the legacy
  chunk and worker. **A page draws on a hidden canvas, then copies onto
  the shown one** (`PageCanvas`, KAN-391): sizing a canvas blanks it, so
  never size or render into the shown canvas before the draw is done, or
  every edit flashes dark. A lockfile check after adding a dependency:
  Commands, "Install with `npm ci`".

## The resume editor

`(seeker)/resumes/[resumeId]/`. What the student sees is
`docs/screens.md`, Resume editor; the live page's design is
`../docs/live_page.md`; the tour is `docs/editor-walkthrough.md`. The
rules below are the code's invariants.

- **The editor sends a typed line as typed, and the API reads it**
  (KAN-391, `saveLine`, `PUT .../built-resumes/{rid}/lines`). The field
  opens on the box's printed text (`RenderBox.text`), and a line is sent
  only when the student leaves it and the text differs. Nothing goes
  while they type: a timed save sent half a line. A press on the page that
  lands on no line box, field or button closes the line. Never put a rule
  for typed text (GPA parsing, a label typed back, `https://` on a link)
  in the browser: `model.ts` once held them and dropped an unreadable GPA
  silently.
- **The page moves and adds itself** (KAN-920; behaviour in
  `docs/screens.md`, Resume editor). A new bullet is typed in on the page
  (`newBullets`, `inserts` on `PdfPages`), set from the page alone: the
  anchor's marker copied from the canvas, the page's own spacing and the
  font's measured metrics, so every Format setting holds. **Measure the
  page against its canvas's own rect, or a box's `style` percentages,
  never the page frame's**: the frame's 1px border put readings off by up
  to 0.9pt, and a check in the same wrong frame passed. A form a page's +
  opens focuses the row it added (`focusBullet`, `data-initial-focus`).
  Where each block sits is read from the boxes (`page-outline.ts`): a new
  kind of box or a template that indents differently changes it there,
  never in the handles.
- **Each edit is a render and a save, side by side, and neither waits for
  the other** (KAN-391, `../docs/live_page.md`). Typed lines, moves,
  hides, put-backs and wording switches render through `renderEdit`
  (`POST .../render`, from the editor's copy, no database read) and save
  through `saveLine` or `updateChoices` (`?read_back=false`).
  - **The render goes through a route handler, `app/api/resume-edit`**,
    never a server action: Next runs one client's actions one at a time,
    so the render waited behind the save. It passes the API's
    `Server-Timing` on, so the Network panel shows the compile.
  - **The first PDF and a reload ask `renderResumePdf(id, { bookmarks:
    false })`** (KAN-1061; Tailor's review too): the second TeX pass ran
    the first load past the 10 s read limit. Download and any kept PDF
    leave it out.
  - **Renders run one at a time** (`enqueue`). Each carries the editor's
    copy (`ResumeCopy`, from the `held` ref; header, template and file name
    from the last render, `printedBy`). Its answer goes into `held` even
    when a newer request owns the page, so the next copy holds every edit
    before it. Skipped compiles for queued page settings and choice
    changes: `../docs/live_page.md` (KAN-919). **A page setting never
    queues a compile a newer one replaced** (`applyPage`, `pageJobs`).
  - **Saves run one at a time in their own queue** (`queueSave`). A typed
    bullet's save answers its local variant, kept in `wordings` and laid
    over every later answer (`withWording`), since the render cannot know
    its id. Fit reads the saved resume, so it waits for earlier saves.
  - **A failed save puts the saved resume back** (`reload`) once the saves
    before it answer, and the bar says the change was not saved. A save's
    422 needs no reload (`unsaved`): the render refuses it too. A save's
    404 reloads: the render reads the copy, so an entry deleted in another
    tab still rendered here.
  - **A render that fails for any reason but a refusal is sent once more
    after 500 ms** (`renderEdit`): it writes nothing, so a retry costs one
    compile and keeps Undo. If it fails again it reloads: its save may
    have landed, and taking the change off the page could show what the
    download leaves out.
  - **A choice change's plain fields go into the choices at once**
    (`mergeChoices`) and are merged over each answer until their own
    lands, so a second quick move computes from the first.
  - **Any reorder within one entry or section shows at once as strips
    trading places** (`swapsOf`, `swapsOn`, `Strip` in `pdf-pages.tsx`;
    tested in `swaps.test.ts`). A swap is kept by item, not by position,
    so a PDF that lands before its own still shows it.
  - **A revert never waits for a compile** (KAN-524): `apply` drops a
    change's card and marks at the click, draws a reworded line's old
    words over the page (`wordsBack`) and puts the card back if the render
    refuses; Suggestions' Undo buttons stay on while `saving`.
  - The round trip is the "resume edit round trip" performance measure
    (`drawn`), read in the browser's developer tools.
- **Undo and Redo live in the tab's memory, never in browser storage**
  (KAN-391, `history.ts`, tested with `node --test`): in storage a step
  would outlive the database it describes. Each step records the edit and
  its reverse, read from the copy before it (old positions, `shown`,
  wording, a typed line's printed text, or a header link's stored URL,
  since the page prints it without "https://"), and the state and PDF on
  each side once its render lands. With both sides kept, Undo puts the
  page back at once and only saves; otherwise it sends the edit. A refused
  edit's step is dropped; a failed save's reload clears all. A skipped
  step undoes through a render, and so does any step while a page's
  render is queued (`travel`), or that render prints over the instant
  Undo. **`HISTORY_STEPS` (25) and `PDF_STEPS` (7) are first guesses: tune
  them in `history.ts` once students use it.** Cmd+Z and Shift+Cmd+Z
  (Ctrl+Y) act off a field; inside one the field's own undo runs. An open
  line is saved first. **A skill's Undo after a move to another group
  names the bank's group, never null** (`reverseChoices`): a null field
  keeps its value in a save. **A title rename is a step too**
  (`TitleHistoryContext` in `resume-title.tsx`): it keeps no state or PDF,
  so Undo and Redo only save; a failed save restores the old name.
- **Fit to One Page is one step and plans from the page on screen**
  (KAN-584, `fit` in the editor; cycles in `../docs/cut_to_one_page.md`).
  The copy and the PDF's measure (`measureOf`) go to `/api/resume-fit`
  (`planFit`, no compile); each cycle's cuts go through `apply` as hides,
  and a later cycle joins the first's step (`into`). **Only the final PDF
  paints** (`hold`): painting a cycle still over a page showed a second
  render. **Its buttons, Undo, Redo and opening a line wait for the last
  cycle** (`fittingNow`; `fitting` in `travel` and `select`, `canUndo`):
  `saving` is false between cycles, and an Undo there split the step and
  planned the next cycle from a page with the cuts shown again. No modal:
  the cuts closing up are the progress. An API with no measure fits on
  the server (`fitOnServer`, `hideAgain`). **Every hide closes up at
  once** (`gapsOn`, `Gap`), a skill as a cut along its line (`skillCut`).
  **Cut From Resume** reads each fit's `undo` body (`addCuts` in
  `model.ts`, `cuts.test.ts`) into sessionStorage per resume
  (`fit-cuts.ts`): unlike Undo it may outlive the page, since it is read
  against the choices each time.
- **A skill name shows once in both of the editor's lists and on the
  Experiences page** (KAN-504): every one groups copies through
  `skillCopies` (`experiences/holdings.ts`, matching the API's
  `bank.skill_key`), never a grouping of its own. A tick shows one copy
  and an untick hides every copy that prints (`pickSkill`), or two uploads'
  "Python" prints twice.
- **An editor tab reads the resume again when it changed elsewhere**
  (KAN-391), through `reload`, which also clears Undo. Each save that
  lands is announced on a `BroadcastChannel` (`RESUME_CHANNEL`,
  `{ resumeId, shared }`; `shared` for an entry's field or the header);
  only a signal goes. A tab that hears one marks its copy `stale` and
  reloads only while shown and idle (`refresh`, also called on leaving a
  line and in `drawn`), so ten hidden tabs cost one reload. A tab hidden
  for `CHECK_AFTER_MS` (5 minutes) asks `resumeChangedAt`
  (`GET .../changed-at`) on return and reloads only if it changed after it
  hid, by the database's clock. Time away is measured from timestamps,
  never timers, which Chrome throttles in a hidden tab. **Still open:**
  the Experiences page and Tailor do not announce their writes; and two
  tabs editing within seconds need a version check on each save.
- **The live page, step 1** (`../docs/live_page.md`). Typed text is kept
  per line (`drafts`, by box key) and drawn over the line until the PDF
  that prints it has painted; it goes when every page of a new PDF has
  painted (`drawn`) and its save is done, or at once when its save is
  refused and the line is left. `PdfPages` clears the line's glyphs and
  shifts everything below on its page, click targets too (`shiftOf`, by
  `ResizeObserver`). The canvas is composed from the last pdf.js drawing
  (`compose`), and only onto the drawing whose boxes are on screen, so a
  new PDF's boxes never clear lines of the old one. **A line left is still
  editable while its PDF is on its way**: its text carries `data-box`. It
  is compared with what was last sent (`lastSent`), never with the PDF on
  screen, or a line typed back to the old text sends nothing. Desktop
  only.
- **A click on a line Tailor changed opens Suggestions on its card**
  (`onLine`). The small card beside the line is archived (`POPUP_LIVE` in
  `tailor-suggestions.tsx`, which says how to bring it back).
- **Bold and italic are markers in a bullet's own wording, and the field
  never shows them** (KAN-435, `text-marks.ts`, the API's
  `resume_view.runs`: change the pattern in both). A bullet's field is
  `contentEditable`; `showMarked` writes the wording in and `readMarked`
  reads it back from each piece's computed style, so the browser's tags do
  not matter. Bold and italic use `document.execCommand` (deprecated, no
  replacement), set by Ctrl or Cmd+B and I, which `richLine` catches
  itself: the browser's shortcut did nothing for a key the Browser pane
  sent. Anything that lists a bullet as text goes through `unmarked`.
- **A rich field needs its own React `key`** (`richLine`): its words are
  the browser's, so a plain div drawn in its place took the same element
  and printed them twice.
- **The toolbar holds the line's arrows, the Format tab what acts on the
  whole resume** (`page-format.tsx`; layout in `docs/screens.md`).
  `TEXT_ROLES` is the one list of text kinds and `sizeOf` what each prints
  at, read by the panel and the open line (`typeOf`, `textRoleOf`), so the
  two cannot disagree; each role's `min` and `max` repeat
  `resume_render`'s scales. Each `FONTS` entry's `css` is the system font
  that matches the PDF's letter for letter. `degreeLeads` must agree with
  the API's `degree_leads`. **Every page setting compiles the PDF, so a
  control commits once per decision**: a typed size on Enter or blur
  (`SizeStepper`); a slider (`StopSlider`) stops only at the API's values
  (`PageSettings` in `backend/app/schemas/built_resume.py`; change both)
  and commits on `onValueCommitted`, never `onValueChange`. The vendored
  slider is styled from `globals.css` by `data-slot` (Base UI focuses an
  input inside the thumb, so shadcn's ring never showed); **pass it an
  array `value`**, or it draws two thumbs. The bar's `onMouseDown` keeps
  focus in the open line for buttons only. **No Accent Color** (KAN-586);
  the API still prints `accent` until Reset Formatting. A new setting
  joins its group only if a student expects it from a resume builder.
- **The bar's shared looks are `slim-bar.ts`**: `DESK_BAR` on the
  editor, Tailor's review and an upload's page; `SLIM_BAR` on the phone.
  **Every button on the bar is 36px** (KAN-576): text `sm`, icons
  `icon-lg`. **A pressed glyph button takes `PRESSED_GLYPH`**: a ghost
  button's 2px corner drew a square block on the round bar. **The bar
  mutes every button's words** (`BAR_BUTTONS`), so a real action there
  (`FitButton`, Download) carries `data-bar-action`, or a filled button
  reads grey on purple.
- **The bar and the pages are one surface, the desk** (`DESK`). The desk
  clips its corners with `overflow-clip`, never `overflow-hidden`, which
  makes it a scroll box and stops the bar sticking. **From @4xl the desk
  ends at the window's foot** (`DESK_FIT`, `useFitToWindow` in
  `fit-to-window.ts`) and the pages scroll inside it (`DESK_SCROLL`,
  `data-page-scroll`), so a zoom scrolls the pages and never the website.
  What measures room on screen reads that box where it scrolls, never
  `main` alone (`LinePopup`, a drag's edge scroll in `page-handles.tsx`).
- **An open line moves from the bar** (`lineTools`' Move Up and Down,
  KAN-586): through `move` and `apply`, so it trades places at once
  (`swapsOf`; an entry with its bullets only when both sit on one page).
  It sends the line's typed text first (`flush`), so the move's render
  prints it. A line with no moves keeps the bar idle (`openLineOf` returns
  null). The phone's line sheet draws the same `lineTools`.
- **One row, never two** (`bar-fold.tsx`), idle and with any line open:
  the bar folds by measure (`useFoldToFit`), one step at a time before
  paint, words first, each button keeping its glyph, `aria-label` and
  tooltip (`FoldButton`); then controls go into More (⋯), which lists only
  what the bar hides (`data-fold` boxes). Steps are `FOLD.idle` and
  `FOLD.line`; a new control names its step on its box (`data-word-at`,
  `data-away-at`), with no width to measure: fixed container-query widths
  needed measuring again for each button. Undo, Redo, Fit and the panel's
  button never leave. The phone folds with fixed steps (`PHONE_FOLD`).
- **The zoom** (`zoom.tsx`, `useZoomView` for both resume pages;
  behaviour in `docs/screens.md`). The kept step's key is
  `EDITOR_ZOOM_KEY` (`lib/local-drafts.ts`): keep the name, so kept steps
  survive. **Fit Width is the biggest the page can be, by every route**
  (`room`, `fitted`). The desk's scroll box keeps `scrollbar-gutter`, or a
  Windows scroll bar moves Fit's percent. **Every zoom keeps the line
  being read in place** (`useZoomTo`, by `data-page-frame`). A pinch
  (`usePinchZoom`) only stretches the pages while it moves, with the
  percent in its own store so only the label redraws; the pages are out
  of scroll anchoring (`overflow-anchor: none`). **A zoom lands in one
  frame** (`flushSync`, then the stretch drops and the scroll moves before
  paint), or the page flashes. Overlay and click targets are in `cqw`.
- **Tailor's review is the resume editor with props, not a fork**
  (`editor.tsx`, KAN-411). Only the editor's own page passes `more`. Only
  the review passes `suggestions`, `original`, `phoneBar` and
  `phoneBack`. A change for the review goes behind one of these props,
  and a change to the bar or the title row changes both pages, so they
  never drift into two editors again.

## Hydration and layering

- **A saved timestamp becomes a calendar day in the browser, never on the
  server.** The server runs in UTC, so a day computed there is a day off
  for the Americas and breaks hydration (React #418). Swap the local day
  in after hydration (`useSyncExternalStore`); `LocalDate` and `When` in
  `(seeker)/local-time.tsx` do it. `formatDate` in `lib/format-date.ts`
  formats in UTC and suits date-only strings only. A `"use client"`
  component is no exception: the server renders it first.
  `toLocaleDateString()` in render is safe only for data fetched in an
  effect.
- **A value read from browser storage in a `useState` initializer is
  false while hydrating** (`useHydrated` in `(seeker)/local-time.tsx`,
  read in the same render): the server has no storage, so a client that
  reads it during hydration draws other classes and React warns.
- **A page drawn under a modal on a hard load comes hidden from the
  server.** The Settings modal hides everything outside itself but live
  regions, and walks into each live region's ancestors, so it set
  `aria-hidden` inside streamed sections before they hydrated.
  `settings/layout.tsx` wraps Home in `aria-live="off" aria-hidden
  inert`: one kept region the modal never walks into. **A live region in
  a Home section takes `aria-live` only once hydrated** (KAN-829,
  `home/streak.tsx`, `local`): React holds a streamed section in a hidden
  div outside that wrapper until it reveals it.
- **A control inside a card with a click layer sits above the layer**
  (`relative z-2`; the layer is `absolute inset-0 z-1`,
  `components/job-posting-card.tsx`). `relative` alone leaves it under the
  layer: no hover, and a click opens the job. Check a new control with
  `document.elementFromPoint` at its centre.
- **A relative time ("Posted 5 minutes ago") in a client component sits
  in an element with `suppressHydrationWarning`**, as the job card's badge
  does: the clock moves between the server render and hydration. The flag
  covers that element's own text only, so keep it on the innermost one.

## Auth and the API

**This app does not talk to the database.** No ORM, pool, schema or
migrations; a query belongs in an API endpoint, reached through
`lib/api.ts` / `lib/auth.ts` (server-only, using `API_URL`). Supabase Auth
issues the session; the Python API verifies the token and authorizes.
`backend/CLAUDE.md`'s Auth section owns the flow — **read it before touching
auth or adding an API call.** The login, signup and OAuth flows on this side
are in `docs/auth.md`.

- **Every sign-out here is local scope** (`signOut({ scope: "local" })`):
  it ends this browser's session at Supabase and no other. The default
  global scope ends every session of the account, so a Sign Out in WorkIt
  for Mac's web view signed the app itself out. `/app-session` takes only
  the app's own POST of its code and serves no page (`../docs/auth.md`,
  "WorkIt for Mac's web view").
- **The token travels server-side.** The browser holds only Supabase's `sb-*`
  cookies; server code reads the access token and forwards it to `apiFetch()`
  as a Bearer header, so the API never sees cookies and needs no CORS. Use
  `getClaims()`, not `getSession()`, for any decision made here; `getSession()`
  is fine for fetching a token to forward. `getSessionUser()` also returns
  `accountType` from the verified claims (`app_metadata.account_type`,
  written only by the API's service-role key). Use it for "applicant or
  company" on the Next side, not `getCurrentAccount()`: `/auth/me` costs an
  API call on every soft navigation, since the layout that shares it through
  `cache()` does not render again then (KAN-368). The claim keeps its old
  value until the token refreshes (at most an hour), and the API still
  authorizes every call. **Still open:** `isApplicant()` is true for an
  applicant while the API is down, so Apply Now asks "Did You Apply?" and
  marking fails with its own error.
- **Cookies are httpOnly, 7 days idle** (`lib/supabase/cookies.ts`, used by
  both writers, `supabase/server.ts` and `src/proxy.ts`). Set `maxAge` in that
  helper's `setAll` path, never through `createServerClient`'s
  `cookieOptions`: @supabase/ssr 0.12 overwrites it. httpOnly holds only while
  no `createBrowserClient()` exists. `sessionCookieOptions` sets
  `secure: process.env.NODE_ENV === "production"` (KAN-293).
- **`src/proxy.ts` (Next 16's middleware) refreshes the session on every
  request that renders session-dependent content**, because Server Components
  cannot write cookies and sessions would die with the hour-long access token.
  Its matcher leaves out the static marketing pages (`/`, `/pricing`,
  `/terms`, `/privacy`, `/features/*`, `/blog`, `/help-center`, `/docs/*`,
  `/coming-soon`), so they prerender and a visit there runs no proxy
  (KAN-368). A new marketing page adds its name to the matcher's lookahead;
  one left out still works, with one proxy call more. Every session-reading
  path and every path with a proxy redirect (`/company*`,
  `/onboarding/company`, `/dashboard`) must stay matched, and so must
  `/go-home`, which reads the session, and `/api/session` (it answers
  whether an `sb-*-auth-token` cookie exists, never its value), which the
  marketing header asks after each load (KAN-581): through it the proxy
  extends the 7-day idle cookie for time spent only on marketing pages, and
  clears a dead one, so the header then reads signed out. It is a
  convenience, not security: the API is reachable without Next and checks
  every token. Its session step no-ops when the Supabase env vars are
  unset, so a clone with no env file boots; the business-side redirect
  above runs first, either way.
- **`/login` and `/signup` send a signed-in visitor to their home**
  (`redirectIfSignedIn` in `lib/session.ts`); the landing page at `/` never
  does, so a signed-in student can still read it. Every sign-in path picks
  the destination with `homePath` (`lib/auth.ts`): company, onboarding, or
  Home. `/signup/choose-account-type` is not redirected: a new OAuth
  identity is signed in there before it has an account.
- **Never export a token-returning helper from a `"use server"` file.** Every
  export there is a browser-callable endpoint. Token helpers (`session.ts`)
  and Server-Component-only reads (`job-queries.ts`) live in `server-only`
  modules that action files import. **Likewise never export from a
  `"use server"` file a function that fetches a URL or path it is handed**:
  any page script could call it with any argument, an open fetch proxy
  (SSRF; KAN-368). Keep such helpers unexported (`readPdf` in
  `lib/resume-queries.ts`) or in a `server-only` module
  (`lib/job-queries.ts`, `lib/resume-queries.ts`).
- **A client screen never loads through several server actions**: Next runs
  them one at a time per client, so a page that looks parallel pays N round
  trips in a row (KAN-368). Use one action that runs `Promise.all` on the
  server, or a server component. A slow read the student can repeat while
  they work goes through a route handler instead, which `fetch` runs
  beside the actions: Tailor's Preview dialog (`app/api/resume-preview`)
  renders a PDF per resume opened, and as an action it would hold Next's
  keyword match behind every render. Shell components start reads that do
  not depend on `/auth/me` together with `getCurrentAccount`
  (`account-status.tsx`), or the chip waits on two API calls in a row on
  every hard load and `router.refresh()`.
- **The feed's reads send the viewer's token when there is one**
  (`viewerToken` in `(seeker)/jobs/listings.ts`), so the API can leave out a
  signed-in applicant's applied jobs. It answers null with no Supabase env
  vars, so a fresh clone's feed still loads. Those reads never take
  `revalidate`: Next would cache one applicant's list and serve it to all.
- **Signup goes through `POST /auth/signup`**, not `supabase.auth.signUp()`
  (`docs/auth.md` says why). **Signup does not sign in** (KAN-293): it
  redirects to `/signup/check-email`, and the user signs in after the
  email's confirmation link lands on `/auth/confirm`. **Signup asks the
  minimum** (KAN-372): first and last name, email and password, or Google.
  A fact a later step needs (location, links, work authorization) is asked
  in onboarding, never here; Settings adds a middle name.
- **Turnstile** (`components/turnstile.tsx`, KAN-293) is on the signup and
  sign-in forms. It renders nothing when `NEXT_PUBLIC_TURNSTILE_SITE_KEY` is
  unset (local dev). Signup sends the token to the API as `captchaToken`;
  sign-in verifies it server-side in the Next action via `TURNSTILE_SECRET_KEY`.
  **A form passes its action state as `resetKey`**: a token passes one check
  only, and the form's reset after an action empties its input, so without a
  widget reset every retry after a wrong password failed the CAPTCHA.
- **`/auth/confirm`** (KAN-293) handles email links from Supabase in both
  shapes: `token_hash` + `type` (the templates in `../docs/auth.md`, through
  `verifyOtp`) and `code` (the default templates, through
  `exchangeCodeForSession`, whose `redirectType` marks a reset). A reset goes
  to `/login/new-password` with a session active; anything else to `/login`.
  A bad or used link goes to `/login?error=…`, which says so above the form.
  **Password reset:** `/login/reset-password` sends the email (always
  "Check your email"), and `/login/new-password` calls
  `updateUser({ password })`.
- **A key the API's Pydantic schema doesn't declare is dropped silently,
  unless the schema forbids extra keys** (`extra="forbid"`, as the entry
  PATCH's `EntryUpdate` does; grep `backend/app/schemas/` for the rest):
  there one stray key fails the whole request with a 422. So a request body
  names the fields it sends, never spreads an object the API sent: a
  spread bank entry sent `resume_ids` and `copy_group`, and every edit
  saved nothing (KAN-505, `fieldsOf` in `(seeker)/experiences/sections.ts`).
  A field added to a request body here does nothing until
  `backend/app/schemas/` declares it too.
- **The service-role key never appears in this folder**: one `NEXT_PUBLIC_`
  prefix puts it in every browser. Env lives in `.env.local` (template
  `.env.example`); the anon key is meant to be public.
- **The upload limit lives in three places that must agree**: the API's
  `MAX_UPLOAD_BYTES`, `MAX_AVATAR_BYTES` in `lib/avatar-rules.ts`, and
  `serverActions.bodySizeLimit` in `next.config.ts`, which must stay above
  5 MB plus multipart overhead (`6mb`) or Next rejects the request before the
  action runs.
- **A profile link becomes an href only through `safeHref`**
  (`lib/profile-links.ts`, KAN-262), which allows http(s) alone: a link
  saved before the API checked them may be any text, a `javascript:` one
  included. The same file holds `webLink`, the browser's copy of the API's
  check, and `linkText`, the resume header's way of printing a link.
- **Applicant server actions call the API through `applicantCall`**
  (`lib/applicant-call.ts`, server-only): the session, the Bearer token,
  GET/DELETE/fetch, and a `Result<T>` (`data`, `error`, `status`) that never
  throws. A new action file under `/applicants/{id}` wraps it with its own
  base path rather than copying the fetch.
- **An API error's message comes from `extractErrorMessage`** (or
  `errorMessage` for a body already read), which reads all three shapes of
  `detail`: a string, Pydantic's list, and an object with `message` plus
  the row it names (the duplicate resume 409s, KAN-267). Reading `detail`
  as a string alone shows "Something went wrong" for those. A duplicate
  upload (`uploadResume`'s `duplicateOf`) is no failure for onboarding: the
  file is already there.
- **No account data in a module variable**: it outlives a sign-out and
  shows one account's data to the next person in the tab. State that must
  outlive a page lives in the seeker layout, which signing out unmounts.
- **Unsaved drafts kept across a reload go through `lib/local-drafts.ts`**
  (intake's draft entry, KAN-213, and its skipped sections, KAN-214), and
  so does a per-browser view preference that should leave with the student
  (the Applications list's column layout, KAN-282): one key prefix, cleared
  by Sign Out in `account-menu.tsx` and in Settings, by Delete Account, and
  on the login page, which an expired session also reaches. A draft stored
  under any other key outlives sign-out.
- **The Last Used badge on /login's Google button** (KAN-1114,
  `lib/last-sign-in.ts`; `markLastUsed`, which only /login passes: beside
  "Sign up" it contradicted the button) is the one per-browser value kept
  outside that prefix on purpose: it helps the next sign-in, so Sign Out
  must not clear it. It holds only the method's name (`google`,
  `linkedin_oidc` or `email`), written when the button or the email form's
  Sign In is pressed. `OAuthSubmit` reads it after hydration with
  `useSyncExternalStore`, so the server draws no badge.

- **To test a page behind sign-in, use the shared test account**:
  `TEST_ACCOUNT_EMAIL` / `TEST_ACCOUNT_PASSWORD` in the root `.env`. It is a
  normal applicant with test data only, on the one shared Supabase project, so
  it signs in to the live site too. Never create an account for testing, never
  give this one admin or company rights, and never put real personal data on
  it. If the variables are missing, run `npm run env` (or `npm run worktree
  -- --env-only`); if they are still missing, ask the user. Never write the values into a
  committed file, PR or comment: the repo is public.

## Seeker screens: code rules

What each screen shows and why is in `docs/screens.md`; these are the rules
code must keep.

- **There is no My Profile page** (`docs/screens.md`, My Profile): Home's
  rail shows the student, and Settings' Personal Details
  (`settings/personal/`) is the one editor of the name, photo, headline and
  Contact & Links, which Auto Apply, the extension and the resume header
  read. `/profile` is a client page that forwards to Home, and
  `/profile#writing-samples` to Writing Samples: a hash never reaches the
  server, so `next.config.ts` cannot do it.
- **Application Info is what the autofiller reads** (KAN-550,
  `(seeker)/settings/application-info/`): a new fact that only forms ask
  goes there. **The self-identification card is closed while reading**
  (`concealed`), since race and disability in plain view show on any
  shared screen. Its cards and Home's rail share `SECTION_CARD`
  (`(seeker)/field-styles.ts`); heading actions are
  `(seeker)/section-action.tsx`.
- **Resume facts are edited in the experience bank only** (KAN-211, ADR
  0003): an upload writes its reading into the bank, and no screen holds a
  second copy to edit, since two editors drift apart and built resumes
  read the bank. A newer version of an upload is a delete and an upload,
  never a re-read of the stored file. Every import report comes from
  `lib/import-summary.ts`.
- **Every upload screen reads first and saves what the student checked**
  (KAN-372, KAN-895, ADR 0007): `previewResume` saves nothing but the AI
  reading, and the save sends it back as `reading`, so it asks AI for
  nothing more. While the file is read the screen says "Reading…"
  (`useReadingReview`'s `reading`). Only onboarding sends `replaceMatching`
  (ADR 0006); every other screen keeps ADR 0005's one-owner rule. Import
  Again has no review (`backend/CLAUDE.md`, Import Again).
- **The review is one component, `components/resume-reading/`**
  (`ReadingCards`, `reading-state.ts`, pure and tested, and
  `useReadingReview`), drawn as `ReadingDialog` on a page or `ReadingStep`
  in a dialog (`dialog-step` in `globals.css`). **A dialog that holds the
  step routes Escape, its × and a press outside through the step's
  `guard`**, or they drop the reading unasked. It draws the bank's own
  parts (`EntryRow`, `EntryDialog`, `SkillGroups`): never give it a row,
  editor or chips of its own, which hid fields the student must check and
  dropped the skill groups. Save Resume waits while an entry is open in the
  form, or the typing is lost.

### Resumes view

Behaviour: `docs/screens.md`, Resumes.

- **One flat list with one scroll** (`resumes/built-resumes.tsx`,
  `ResumeList`): never a scroll box per type, which catches the wheel, and
  no Show N More. The grid is archived (`GRID_VIEW_LIVE` in
  `resumes/view.ts`); its code and cookie stay. Column widths are
  constants (`RESUME_NAME_COL`, `RESUME_ACTIONS_COL`) that Cover Letters'
  table shares, so a change there changes both tabs.
- **Every page table picks the same way** (`docs/design.md`): `PickBox`,
  Select All and `SelectionBar` over the filter row (`SELECTION_ROW`). Each
  row registers its actions (`RowPick.register`), so the bar runs the very
  handlers ⋮ runs. Rows fill with `rowFill` and frozen cells with
  `frozenFill`, or a picked row greys under the pointer. **Draw
  `FROZEN_EDGE` as a 1px `after:` line inside the sticky cell, never a
  `box-shadow`**: the shadow showed only as a tick mid-row.
- **Every resume picker draws the same list** (KAN-406,
  `components/resume-list.tsx`, `ResumeScroll`, `ResumeGroup`): a change
  to how the list scrolls goes there, so the page and dialogs never drift.
- **Every resume opens a page of WorkIt's own** (KAN-366): a built one the
  editor, an upload `(seeker)/resumes/uploaded/[id]` (the static segment
  wins over `[resumeId]`), read on the server by `readUploadedResume`
  (server-only; the list decides the 404) and drawn with `PdfPages`. Its
  bar reads the name and star back with `router.refresh()`, never a guess.
  Tailor's preview takes `edited_at` as `version`, since it caches each
  answer for the app's life.
- **A built resume's download keeps nothing** (KAN-267):
  `renderResumePdf` and `downloadResumeFile(id, "docx" | "tex")`
  (`lib/built-resume-actions.ts`), saved from a Blob, so Storage holds no
  file an employer never saw. Files download on Resumes & Letters only
  (`lib/save-file.ts`). `applyWithResume` keeps its sent resume, since the
  student is told WorkIt kept a copy.

### Experiences view

Behaviour: `docs/screens.md`, Experiences.

- **The page shows All Experiences, with no resume filter** (KAN-1129):
  `?resume=` is ignored, and `resume-filter.tsx` stays unmounted to bring
  it back (`../docs/bank_by_resume.md`). Which items a resume holds lives
  in `holdings.ts` and reads only the API's `resume_ids`; never work it
  out in a component.
- **Every item must show under All Experiences**: copies group by the
  API's `copy_group` (`rowsOf`), and a copy no resume holds stays a row of
  its own; hidden once, 242 skills and 96 entries were read by everyone
  but no student could delete them. **A chip is every copy of its name**
  (`skillCopies`): an edit sends every copy's id, or the next copy comes
  back.
- **Editing is two levels** (KAN-740): a card shows its first rows
  (`SHOWN`, `SHOWN_TILES`) and opens the section's list
  (`SectionDialog`); an entry's form is a step of that dialog, and its
  questions a `ConfirmBar` (`docs/design.md`, Dialogs). A search shows
  every match, so a found entry is never behind Show All. Never put Clear
  All in a heading as a word: it sat one slip from Add.
- **Skills edit in `SkillsDialog`** (KAN-816). Its moves, renames and
  merges are pure (`skill-order.ts`, tested), and its drag parts are
  `components/sortable-list.tsx`: a new drag-ordered list uses them. It
  shows each change at once (`draft`) and saves one at a time, in order
  (`enqueue`), then reads the bank back. A field stays read-only, never
  disabled, while it saves: disabled drops the focus. In a hidden Browser
  pane a save can sit at "Saving…" for a minute (throttled timers).
- **Typing is never dropped without a question**: Escape, × and a press
  outside ask "Discard Your Changes?"; nothing closes while a save runs.
  **Each focus move in a dialog happens in the render that makes it** (a
  layout effect): Base UI moves a lost focus to the dialog in a microtask.
  Only the close returns focus a frame late (`BankDialog`'s `finalFocus`).
  A dialog's ids differ from the page's (`section-list-<id>-edit`).
- **A skill's × and Delete Resume are optimistic** (KAN-388): the screen
  that holds the list owns the delete (`useOptimistic` in `remove`,
  `resumes/built-resumes.tsx`), so a failure puts the item back. A delete
  that worked drops the item before any read-back, or a failed reload
  brings it back. Clear All, Delete Entry and the upload page's Delete
  wait for the API: they confirm a count or leave the page.
- **Every section always has its card** (KAN-814; `emptyLine`,
  `WHAT_GOES_HERE` in `sections.ts`): never move empty sections back to one
  line at the foot, where students missed them. "Work Experience" on every
  screen (`SECTIONS`); a printed resume keeps "Experience"
  (`SECTION_LABELS`, mirroring the API's `fields.py`). Section marks change
  together in `section-icons.tsx`, `intake-steps.tsx` and the WorkIt app's
  `HEADS` (`../apply-agent/window/src/profile.tsx`); a name added to
  `SUGGESTED_SECTIONS` needs a `customMark`.
- **The toolbar's height is `--bank-bar`**, which places the side menu and
  each card's scroll margin: a new card takes `CARD_SCROLL` and an `id` of
  `section-<id>`, or a jump lands under the toolbar. The side menu's track
  (`side-nav.tsx`, `variant="track"`) measures on each `li`, never the
  link: `animate-rise` leaves a transform that makes the `li` the offset
  parent, and every link measured 0px. `experiences/loading.tsx` changes
  with the page.
- **Dated sections are a timeline; elsewhere an entry is `EntryRow`**
  (`timeline-entry.tsx`): a change to what a row says goes into both. **A
  new vertical timeline takes `components/ui/timeline-rail.tsx`**, never a
  copy of its classes. Headings and rows share one left edge
  (`CARD_BODY`, `EntryRow`'s `keepRoom`). **A `line-clamp` goes on a span
  inside an `li`**, never the item, or the bullet's dot goes.
- **A new page on made-up data goes in `app/(mock)/`**, which needs no
  sign-in; never one that reads or saves real data. `/experiences/mock`
  (`next dev` only) runs `BankScreen` with `demo`, which stops every
  editor at `mockOnly` and skips `reload`, or a save writes fake rows into
  the real bank. A new way to open an editor goes through `openFrom` or
  `openSkills`; a new row state joins `fake-bank.ts`.

### Onboarding

Screen: `docs/screens.md`, Applicant onboarding.

- **Save Resume calls `uploadResume(fd, { replaceMatching: true,
  reading })`** (ADR 0006). The Contact page saves `location` and links
  through `updateProfile`, checked with `webLink` first.
- **Onboarding never asks the self-identification** (KAN-387): the
  extension asks it on the first form that does. A new question goes into
  `SELF_ID_KEYS` and the extension's
  `autofiller_extension/src/background/self-id.js`.
- **One question per page** (`WIZARD_PAGES` in `steps.ts`), never a third
  on a page. A new page needs a slug in `PAGE_SLUGS` (`?step=`, written by
  `history.replaceState`). **No page scrolls** at 1440 x 800 or 1366 x 680
  (`short` in `globals.css`): measure a new page at both.
- **Build starts the resume blank** (`make-resume.ts`) and the editor's
  walkthrough teaches the rest (`docs/editor-walkthrough.md`; a step's
  control carries `data-tour`). `made-review.tsx` draws the real editor
  with its page's server actions.
- **A role added to the Role filter gets a row in `preview-jobs.ts`.** A
  typed role is `custom:<text>` (`splitRoleValues` in
  `jobs/filter-query.ts`); a role check counts both kinds.
- **Add Claude** (`claude-step.tsx`) polls `getClaudeConnected` every 3
  seconds. The extension skips its add-Claude moment for a connected
  student: keep that check there, not a flag set here.

### Application Info's parts

- **The Answer bank is edited in Application Info only** on the website
  (`answer-bank.tsx`). WorkIt's rule decides what enters, so a save can
  come back kept out with a reason; show it and keep the text. The list
  changes from each PATCH's reply: never read the bank again after a save.
  The WorkIt app's `answers.tsx` has the same design: change both.
- **Writing samples are edited in Application Info only**: keep the
  `/auto-apply/info#writing-samples` anchor the extension links to (every
  `/auto-apply` address an installed extension opens keeps forwarding), and
  `(seeker)/profile/page.tsx`'s full-load forward while older versions
  link `/profile#writing-samples`. The samples go to the student's own
  Claude only, never to a WorkIt AI route.
- **The transcript's Remove sends its DELETE when its toast closes**
  (`transcript.tsx`, KAN-562), so Undo is the DELETE never sent; an upload
  meanwhile sends it first, and leaving the page sends it at once.
  **Remove Photo and Written Answers' Remove hold their DELETE the same
  way** (KAN-818): a photo can't be put back, and a re-saved answer would
  rerun the checks.

### Pages outside the shells

- **`/uninstalled` is public and names no one** (KAN-471): its answer goes
  to `POST /uninstall-answers` with no session. Its reasons
  (`uninstalled/answer.ts`), the API's schema and the table's CHECK change
  together. It forwards `cf-connecting-ip` as `x-workit-client-ip` for
  the per-sender cap only; a 429 still thanks the student.
- **The practice forms (`lib/practice-form.ts`) import nothing** (KAN-378):
  the extension's end-to-end test imports the module to serve the same
  bytes, so it can't reach `@/` or React. Submit never sends anything
  (the page script's `/thanks` navigation). They copy WorkIt's tokens by
  name: change them with `globals.css`.

## Admin pages

The admin pages (`/admin/...`: fill reports, fill health, resume reading,
AI usage, scrape health) are the team's tool, outside both shells. Fix
reports, their brief and fixture: `../docs/fill-reports.md`. The fixture
and the brief are route handlers that forward the token and answer a
download; the fixture is `text/plain`, never rendered: it is an employer
page's markup.

- **The API decides who is an admin** (`WORKIT_ADMINS`). It answers 403 to
  anyone else, and the page turns that into the root 404, so a student
  never learns the page exists. Nothing on this side checks a role.
- **Never add a `not-found.tsx` under `app/admin/`.** The shell reads no
  session, so a page's `notFound()` draws the root 404 in place of the
  shell; a `not-found.tsx` here would draw it inside the sidebar and show a
  student that the admin pages exist.
- **A read with no data goes through `refuse(status)`** (`admin/refuse.ts`),
  never `notFound()` itself: signed out goes to sign-in, a 403 or 404 to the
  404 page, any other answer to `admin/error.tsx` (This Page Isn't Loading
  Right Now, inside the shell). Else a broken query tells an admin the page
  does not exist.
- **Every admin page counts its days and prints its times in Eastern
  Time.** `lib/admin-time.ts` holds the zone (`America/New_York`), written
  "ET", never "EST" (wrong half the year); the API counts the same days
  (`backend/app/queries/admin_days.py`). A page's last day is
  `easternDay(read_at)`, never `read_at.slice(0, 10)`, the UTC day, a day
  ahead after 7 PM. `when` prints a time with no zone: a table puts "(ET)"
  in its heading, a lone time uses `whenET`, a chart's note says "Days in
  ET". **The students' daily limits still count UTC days**
  (`backend/app/services/usage.py`): say a reset with `limitReset`, and a
  limit's count is the limit's own UTC day.
- **A value a server file reads never lives in a `"use client"` file.** A
  page read `HISTORY` from a client file, got Next's client stub (a
  function), sent it as `?days=`, and the API's 422 drew the 404, with
  typecheck and lint both passing. Shared constants go in `lib/`.
- **`admin/pages.ts` is the one list** of the admin pages and each page's
  sections (`ADMIN_PAGES`, `SCRAPE_SECTIONS`, ...). A new page joins
  `ADMIN_PAGES`, or nothing links to it. `Panel` takes its `section` id from
  there, never a title of its own, so a `#fragment` always lands on its
  card. The file is not a client file: the pages and the sidebar both read
  it (rule above).
- **Every page is a page and a view** (`view.tsx`): the page reads and
  refuses, the view draws one answer. Review a design with a local page
  that passes the view made-up data, under a `preview/` folder listed in
  `.git/info/exclude`, never committed.
- **The address holds the window** (`?days=`, `windowOf` in
  `lib/scrape-status.ts`), so reload, Back and a shared link keep it. A new
  page takes its time control from `WindowControls`. **One setting, one
  control**: the period only, never arrows or a second time switch (they
  reached no new day and broke the title row).
- **Every part of a page covers the period the control shows.** A part
  that cannot be cut by day (Failed Reads by Reason, a median) needs the API
  asked for that period, or the page shows two scopes.
- **Shared parts are used, never copied**: `admin/format.ts` (`count`,
  `when`, `dayLabel`), `Summary`, `ExpandButton` / `ShowMore`, `SortHeads`
  (so `aria-sort` cannot drift), `DayColumns`, `HoverNote` / `HelpTip`, the
  account id cell. A hiring system's name comes from `systemName`, never
  CSS `capitalize`.

**The look.** An admin page follows `docs/design.md` as a seeker page does
(`ADMIN_FRAME` in `admin/panel.tsx`, type tokens, WorkIt's own parts).
These rules hold for any new admin card:

- **Each page opens with one summary card** (`Summary`): a glyph, a title
  and a reason, then numbers in ruled cells. Every number is
  `text-heading`; the first leads by its place, never its size, and answers
  the page's question with a good or a bad of its own. One kind of number
  per cell; the title never repeats a cell.
- **A white ground and flat cards**: the ground is `bg-panel`; a card
  stands on its `border-surface` hairline with no shadow at rest
  (`elevated={false}`, set by `Panel`). Only a box that acts lifts, under
  the pointer, onto `--shadow-lift`; a row that lifts and does nothing
  promises a click.
- **Red is a failure; grey is by design**, the light `ink-subtle` (a daily
  limit, a file with no text, a worker not scheduled: `WORKER_SCHEDULED` in
  `lib/scrape-status.ts` shows grey "Not Scheduled" until the change that
  schedules it sets it true). Colour marks a state or what acts, never rank.
- **No pill for a count**: a plain count, in `text-danger` when it is a
  failure, with a thin bar for a share. A status that is a word stays a pill.
- **A number has no line of words under it** (the user's rule). A stat is a
  label and a number; a second fact is a second labelled number. Secondary
  text earns its place only for a date, a unit or an error.
- **One format for one kind of value**: a day "Nov 27" (`dayLabel`), a time
  "Nov 27 19:42" (`when`), a paid cost "Paid Cost" by `paidCost`.
- **An empty state is one line, said once.** No line under a page's title
  but a read time. Only cards and summary numbers get a "?".
- **An error is machine text** (`admin/error-text.tsx`): monospace, one
  line, the whole on a click.
- **A list in a card never scrolls inside it**: it shows its first rows,
  then `ShowMore` (KAN-828).

Other invariants:

- **A grid of cards gives each card `min-w-0`** (`*:min-w-0`): a grid item
  is at least its content's width, so a table with unwrapped headers pushed
  its card, and its row-mate, past a phone's edge.
- **A chart column has a 2px floor** (`min-h-0.5`, `day-columns.tsx`): 3
  failures on a 5,000 axis drew 0.13px, so a failing day showed no red.
- **A control that can switch off keeps one element type.** An `<a>` when
  off and a `Link` when on made React replace the node, and a keyboard lost
  its focus (WCAG 2.4.3).
- **A table's pick can outlive its option** (`held` in
  `fill-health/fills-table.tsx`): options come from the window's rows, so a
  pick the rows no longer hold counts as no pick, or the table says nothing
  matches while rows exist.
- **A chart day with data is a button** with its numbers in a `Tip`: a
  `title` never reaches a keyboard.
- **A server page cannot pass icon components to a client one**: pass keys
  and look them up client-side (`CallsChart` with `featureOf`).
- **The triage form stays native** (a server action), so it works with no
  script.
- **Still open:** the AI Usage Accounts table keeps the old table look, and
  Resume Reading's Models card has no logos or display names. A report's
  page has not been seen with data (checked by types and lint only).

## Screens, design and motion

- **Screens**: before changing how a screen behaves (Jobs page and filters, job
  posting page and card, seeker Home, the Application Tracker, Auto Apply,
  Calendar, Application Info, Resumes & Letters, Experiences, the resume
  editor, Tailor, Scout's panel, applicant onboarding, Settings, company
  screens), read its section in `docs/screens.md`.
- **Design**: before changing a shell, a page's layout or widths, a colour
  (stage or match), a segmented control or a `ui/` component, read
  `docs/design.md`.
- **Design principles**: every new or changed app screen is checked against
  `docs/design.md`'s Design principles (legibility and contrast, hierarchy,
  component roles and states, tokens, layout, accessibility, dialogs,
  copy). A break found and not fixed goes in its Still open list. Its
  Settled choices (16px card gap, the 68ch `--measure-prose` and 48rem
  `--measure-form`, the wizard footer, no Experiences exception to the
  icon rule) change only with the user.
- **Reuse before drawing** (the user's rule, so one job never shows two
  looks for the same notice): before drawing a banner, a toolbar
  control, a group heading or a panel, find the one the app already has
  and use it, moving it to `components/` when it lives in one page. A
  change to one page table is checked on the others (the Tracker, Up
  Next, Documents' resumes). The shared parts are listed in
  `docs/design.md`, "Reuse before drawing".
- **Motion**: before adding or changing an animation, transition, hover or
  press state, `<ViewTransition>` or shallow routing, read `docs/motion.md`.

## Conventions

**Copy is Title Case, with named exceptions.** Title Case for page titles;
section, card and dialog headings; empty-state titles; buttons and links that
act as actions; menu items; tabs and segments; filter and field labels and
their options; column headers; badges, pills and stage names; and an
accessible name with no visible text. A tooltip that only pairs a name with
its status is two labels, so Title Case too: intake's step chips say
"Projects · Not Started" (KAN-257). Sentence case only for helper text,
descriptions and subtitles, other tooltips (so an icon button's label too),
placeholders, empty-state body copy, error and validation messages, and a
measured value or annotation outside a badge ("Over 7 days", "vs last week").
An answer quoted from a self-identification form keeps the form's words and
case: the veteran and disability answers ("I am not a protected
veteran", Form CC-305's "I do not want to answer"), so a student recognises
the answer the employer's form will show.
Fixture data stays as written. A label that doubles as a value, like the
composer's "Full-Time", changes together with every comparison against it.
