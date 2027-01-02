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
the student's Mac. WorkIt Auto Apply's window shows these pages in a web
view (D36, `../docs/desktop_application_auto_apply.md`), and a web view
never gets a Safari update: it runs the WebKit macOS itself brings, so a Mac
on macOS 14 or 15 shows the engine of Safari 17 or 18, and one on macOS 26.0
or 26.1 predates Safari 26.2 (measured on macOS 26 only). So a feature newer
than 16.4 needs a fallback, or a reason it can stay broken:
- **A growing text box is a `GrowTextarea`** (`components/grow-textarea.tsx`),
  not a bare `<textarea className="field-sizing-content">`. Safari has had
  `field-sizing` only since 26.2; before that the box stays one row and, with
  `overflow-hidden` (the resume editor's lines), hides the rest of its text.
  `GrowTextarea` does nothing where the CSS works, and fits the box by script
  where it does not (`lib/field-sizing.ts`). `TextArea grow`, Experiences'
  bullets and the editor's wrapping lines use it. An `<input>` that sizes to
  its text carries a `size` for the same case (the resume title).
- **pdf.js loads through `loadPdfjs`**, which picks its `legacy` build below
  Safari 17.4 (the pdf.js bullet below).
- A scan of the built client chunks (2026-12-01) for `Promise.withResolvers`,
  `Promise.try`, `Object.groupBy`, `Array.fromAsync`, `AbortSignal.any`,
  `toSorted` and `structuredClone` found `withResolvers` and `AbortSignal.any`
  only in pdf.js. Cosmetic gaps are left: View Transitions (Safari 18.0),
  `scrollbar-gutter` (18.2) and `text-wrap: pretty` (26.0) simply do nothing
  before them. The marketing pages (Popover API, Navigation API) are not
  shown in the window.

## Commands

Scripts are in `package.json`; run them from `frontend/` (the root mirrors
them). Notes the scripts don't say:

- **Install with `npm ci`.** Plain `npm install` rewrites `package-lock.json`;
  use `npm install <pkg>` only when adding a dependency, and only here.
  On a Mac it drops the top-level `@emnapi/core` and `@emnapi/runtime`
  entries (optional, for wasm32), and CI's `npm ci` on Linux then fails
  with "Missing: @emnapi/runtime from lock file" (KAN-169, and pdf.js
  before it). Copy them back from `main`'s lockfile, and check it with
  `npm ci` in a `node:22` container before pushing.
- `typecheck` runs `next typegen` first because `LayoutProps`/`PageProps` are
  generated route types that do not exist on a fresh clone; bare `tsc` fails.
- CI's build sets `TYPES_CHECKED`, which skips the build's own type check,
  so the job's `typecheck` step must stay and run before it (KAN-1168).
- **A class added only in a `.ts` or `.tsx` file can miss the dev server's
  CSS** (2026-12-09): Turbopack builds Tailwind's CSS again when a CSS file
  in `globals.css`'s imports changes, not when a file Tailwind scans does,
  and its cache keeps the old CSS through a restart. `@2xl/main:overscroll-none`,
  added to `fill-page.ts` a moment after an edit to `base.css`, drew
  nothing until `base.css` changed again. If a new class draws nothing,
  check the served CSS for it (`fetch` the stylesheet and search) before
  blaming the class; a real edit to a CSS file in the graph brings it in.
- **`next.config.ts` sets `deprecated.looseRouteMatching`** (2026-12-22):
  without it, `next dev` on Next 16.4 and later answered 404 for every page
  outside `(seeker)`, `/login` and `/signup` among them, with "The following
  page files do not match any complete route" in its log. It is a Next bug
  (vercel/next.js#99830) set off by `(seeker)/@modal/[...catchAll]`; builds
  and CI stayed green, so nothing but a dev server shows it. After a Next
  upgrade, open `/login` in `npm run dev` as well as reading CI.
- **Tests are Node's own runner** (`node --test`), for pure modules only:
  `npm test`, or one file with `node --experimental-strip-types --test
  tests/lib/autofill-answers.test.ts`. `npm test` passes the flag itself:
  Node 24 strips the types anyway, but Node 22 before 22.18 does not, and
  every test failed with "Unknown file extension .ts". **Tests live in
  `tests/`, in the same folders as `src/`** (KAN-1168): `src/lib/degrees.ts`
  is tested by `tests/lib/degrees.test.ts`. The script reads
  `src/` too, so a test an older branch adds there still runs; move it to
  `tests/`. A test imports its module by a relative
  path with the `.ts` extension
  (`allowImportingTsExtensions` in tsconfig), so the module under test must
  use relative imports with the `.ts` extension too, not `@/` and not a
  bare path: Node resolves no extension, and `model.ts`'s bare import of
  `holdings` failed `cuts.test.ts` with "Cannot find module" (2026-11-01).
  A type-only import can use `@/`, since it is erased. There is no
  component or browser runner. CI runs `npm test` on every PR (since
  2026-12-24; before, nothing did). **The script's pattern is in double
  quotes**: `cmd` on Windows passes single quotes on as part of the name,
  so `npm test` there ran 0 tests and passed. Read the count, not only the
  exit code. **`node --test` reads its paths as globs**,
  so a test under a dynamic route's folder (`[jobId]`, `[resumeId]`) runs
  nothing when named as it is: write the brackets as `[[]jobId[]]` in a
  quoted path (unquoted, the shell globs it back to `[jobId]`), or the run
  passes with "tests 0". A `$(find ...)` list skips those files the same
  way: 44 of 74 tests ran on 2026-11-03 (KAN-577).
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
CI with `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`. This is production.
The Vercel project (Root Directory `frontend`) is retired: it still builds each
PR until KAN-296 deletes it, and nothing is set or checked there (root
`CLAUDE.md`).

- **A branch can be shown at https://preview.workitjobs.ai** before it
  merges (`../.github/workflows/deploy-preview.yml`; how to run it is in
  `../.github/CLAUDE.md`, "Deploy preview"). It is a second Worker,
  `workit-web-preview`, configured in `wrangler.preview.jsonc`: keep that
  file in step with `wrangler.jsonc` (the same settings but the name, the
  self-reference and the address). It reads the production API, so it is
  for the marketing pages; to sign in there, its `/auth/callback` must
  first be on Supabase's redirect list (below). It has no
  `GOOGLE_CLIENT_SECRET`, so Google sign-in there goes through Supabase.
- **Scripts**: `cf:build` runs `next build` and turns `.next/` into
  `.open-next/`; `cf:preview` serves that output in the local Workers runtime;
  `cf:deploy` uploads it. Each is one binary, so `cf:preview` and `cf:deploy`
  need a fresh `cf:build` first. `npx wrangler deploy --dry-run --outdir
  <dir>` prints the upload size with no Cloudflare login: the Workers Paid cap
  is 10 MiB gzip (4.8 MiB on 2026-11-02, 4.5 MiB on 2026-11-10; the cached
  pages are assets and do not count). Never run a real deploy locally.
- **The Worker's size is its cold start** (KAN-782, 2026-11-10). Each new copy of
  the Worker loads and parses the whole script before it answers. Static
  files are served before the Worker runs. On workitjobs.ai, about half of
  the requests one second apart met a new copy: 0.75 to 1.35 s, against
  0.06 s once warm, even for a prerendered page or `/api/session`. A ping
  cannot keep it warm, as the API's cron keeps the API's containers
  (`backend/CLAUDE.md`, Deployment): Cloudflare starts and drops Worker
  copies itself. So keep the script small. `"minify": true` in
  `wrangler.jsonc` (wrangler bundles OpenNext's output again and wrote it
  unminified, 22.5 MB, now 15.1 MB), and a library only the browser runs
  stays out of the server bundle: a bare `import()` in a client component
  still puts its target there, so guard it with `typeof window ===
  "undefined"`, which the bundler folds (`loadPdfjs` in
  `resumes/[resumeId]/pdf-pages.tsx`, pdf.js, about 0.4 MB). To measure:
  `npx wrangler deploy --dry-run --outdir <dir>` prints the size;
  `npx wrangler check startup` profiles startup (about 18 ms of CPU: the
  cost is the parse and the first request, not startup code); and a loop of
  `curl -so /dev/null -w '%{time_starttransfer}\n'
  https://workitjobs.ai/api/session`, a second apart, counts the cold
  answers after a deploy. **Phosphor keeps only the weights the app draws**
  (KAN-801, 2026-12-05; first built as KAN-782 and never merged): each
  glyph's table held all six weights, in the browser's bundle and copied
  into every route's server chunk that draws it. A loader cuts each table
  to regular plus the weights `components/icon-weights.ts` names for it
  (Icons, below). Measured on a local `next build`: the glyph tables in
  the browser's chunks went from 1,223 KB to 249 KB, in the server chunks
  from about 2,950 KB to 612 KB, and Home's JavaScript from 1,331 KB to
  1,110 KB. **Still open:** copies of shared modules that Turbopack puts in
  each route's server chunk (server actions, `custom-icons.tsx`, base-ui),
  with no setting to share them; and the Node proxy brings Next's server and `@vercel/og` with its
  two WebAssembly files (3.2 MB and 1.4 MB) into the bundle, which only
  moving the proxy to the Edge runtime would drop (`src/proxy.ts`, below).
- **`@opennextjs/cloudflare` is pinned exactly**: each release's peer range
  sets a floor on `next` (1.21.2 needs `next` 16.5.2 or newer).
  Raise them together; a newer adapter on an older Next fails to install.
- **`NEXT_PUBLIC_*` are build-time.** Next inlines them into the bundle, so
  they must be set where `cf:build` runs (the CI build step), not as Worker
  vars or secrets. Server-only runtime values (`API_URL`, never
  `NEXT_PUBLIC_`) are `vars` in `wrangler.jsonc`, or Worker secrets if secret.
- **The build bakes `.env*` files into the Worker** as fallbacks under its
  vars (`.open-next/cloudflare/next-env.mjs`). Build for a deploy only where
  no `.env.local` exists (CI), or the local `API_URL` ships as a fallback.
- **`src/proxy.ts` stays a Node proxy.** OpenNext 1.21 bundles Node
  middleware with a warning ("experimental, not officially maintained"); the
  redirects and the sign-in redirect worked under `wrangler dev` on
  2026-10-20, with dummy Supabase vars; a real session refresh is untested.
  If a later adapter rejects it, rename it back to `middleware.ts`
  exporting `middleware` on the Edge runtime (ADR 0004).
- **`next/image` is unoptimized on Cloudflare** (`next.config.ts`): logos
  load from their own hosts. The optimizer is on only where `VERCEL` is set,
  which only the retired Vercel builds do and OpenNext's never does. The Cloudflare Images binding bills per unique transformation
  past 5,000 a month, which the feed's logos would outrun. Where it is off,
  `remotePatterns` and the SVG settings do nothing; they stay for the day the
  optimizer returns.
- **`public/_headers` gives `/_next/static/*` a one-year immutable cache**
  (KAN-368). OpenNext copies `public/` into `.open-next/assets`, and wrangler
  reads `_headers` there without uploading it as an asset. Without it, hashed
  chunks, CSS and fonts went out with `max-age=0, must-revalidate` and every
  full load paid a 304 round trip per file (28 to 53 ms on workitjobs.ai).
  Never widen it past `/_next/static/*`: HTML and un-hashed `public/` files
  would stop updating for users after a deploy. After a
  deploy, `curl -sI` one chunk, one CSS file and one woff2 and look for
  `immutable`.
- **Prerendered pages come from the static-assets cache**
  (`open-next.config.ts`, KAN-368). `cf:deploy` copies each prerendered
  page's `.cache` file (`/`, `/pricing`, `/features/*`, `/privacy`,
  `/terms`) into the Worker's static assets under `cdn-cgi/`, which only
  the Worker can read, and the Worker answers from it with no render.
  Under OpenNext's default "dummy" cache every request rendered the page:
  `x-nextjs-cache: MISS` and a first byte of 0.17 to 1.4 s on 2026-11-02.
  It needs no bucket, tag cache or queue (none to create on Cloudflare),
  and its keys carry the build ID, so a deploy never serves the last
  build's HTML. **It is read-only**: a page given `revalidate` would never
  refresh, and the data cache stays off, as under "dummy", so a fetch's
  `revalidate` keeps nothing: the Jobs page's facets, places and jobs
  passed one and reached the API on every filter change (KAN-916), and
  `apiGet` no longer takes one. A slow public read is kept by the API
  (`backend/CLAUDE.md`, "The filter row's options are kept per process")
  or read once per visit in a layout. **A
  prerendered page reads no runtime value** (`API_URL`, a Worker var or
  secret): it is served as the build drew it, and CI builds with none of
  them. `/docs/mcp`'s Add WorkIt to Claude link read `API_URL` and would
  have pointed at `localhost:8000/mcp`; it links to `/connect/claude/add`,
  which builds the link per request. The config
  drops writes, which the stock cache logs as an error each, and keeps
  the stock cache's `name`, which `cf:deploy` checks before it copies the
  pages. A page that must refresh, or a working data cache, needs the R2
  cache and a bucket instead. After a deploy, `curl -sI
  https://workitjobs.ai/` must show `x-nextjs-cache: HIT`, and `curl -so
  /dev/null -w '%{time_starttransfer}\n' https://workitjobs.ai/` run a few
  times should stay well under 0.2 s. **Still open:** a cold isolate still
  loads the Next server before it reads the cache; `enableCacheInterception`
  (in `dangerous`) would answer before that, and is untried.
- **The OpenNext build is not guaranteed on Windows.** Run `cf:*` in WSL, or
  leave them to CI; `dev`, `build` and the rest work natively.
- **OAuth needs each origin allow-listed in Supabase** (Authentication → URL
  Configuration → Redirect URLs): production, a wildcard for previews and
  `http://localhost:3000`, each with `/auth/callback`. Settings' links and
  confirm emails add `?next=/settings/...` to it; if Supabase sends those to
  its Site URL instead (untested on 2026-10-23), add a `**` wildcard entry
  for each origin's callback. `lib/request-origin.ts` (OAuth sign-in, linking, Change Email)
  builds the origin from `x-forwarded-host` on Vercel (retired), whose proxy sets it,
  and from `Host` elsewhere: on Cloudflare `x-forwarded-host` is whatever the
  browser sent. It assumes https for any host
  but localhost when `x-forwarded-proto` is missing; Supabase silently falls
  back to its Site URL for any origin not on the list.
- **Google sign-in needs each origin's `/auth/google/callback` on the
  Google OAuth client** ("WorkIt web sign-in" in Google Cloud project
  `workit-auth-518218`, docs/secrets.md; Credentials, Authorized redirect
  URIs): `https://workitjobs.ai/auth/google/callback`,
  `https://preview.workitjobs.ai/auth/google/callback`,
  `http://localhost:3000/auth/google/callback` and Supabase's
  `https://zhdrvdrojipkluhzgsea.supabase.co/auth/v1/callback`, which the
  fallback uses. Google takes no wildcards, so any new origin signs in with
  Google only once it is added. The
  Worker needs the `GOOGLE_CLIENT_SECRET` secret (`GOOGLE_CLIENT_ID` is a
  var in `wrangler.jsonc`); without it, Google falls back to Supabase's
  callback (docs/auth.md).
- **Uploads up to the 5 MB cap reach Next in production**: Cloudflare allows
  100 MB request bodies. Vercel, now retired, refused bodies over 4.5 MB
  before Next ran, so a 4.5–5 MB upload failed there with a bare 413.

## Architecture

- **Route groups.** Seekers and companies are different account types, not
  modes. Seeker screens sit at the root inside the `(seeker)` route group;
  company screens sit under a real `/company` prefix. A route group adds no URL
  segment, so two groups cannot both define `/profile` and both audiences need
  one; the prefix also makes the auth guard one path check. Auth screens
  (`login/`, `signup/`), the connector's consent page (`connect/claude/`,
  KAN-377), the desktop app's sign-in page (`app-sign-in/`, KAN-723: it
  gives WorkIt Auto Apply a one-time code for its PKCE challenge through
  the app's link, and shows the code to paste only when the API says
  `paste`, for WorkIt's admins, and the app asked for one with `code=1`
  where no link can reach it. Connect gets the code and opens the app's
  link in its own click: a browser opens another app only from a click on
  the page, so an automatic connect after sign-in (tried in KAN-934) left
  the app closed and a second button to press. Its "Not you? Use another
  account" signs this browser out (local scope) and returns through /login
  with the same challenge, since a browser signed in to one account would
  connect the app to it; `../docs/auth.md`), `extension-setup/` (what
  a fresh Chrome Web Store install
  opens, and the popup's "Set Up WorkIt" button, KAN-495) and
  `design-kit/` sit outside both shells. `/login?next=` (and `/signup?next=`,
  which WorkIt Auto Apply's Create one opens, KAN-934) goes back only to
  `/connect/claude`, `/app-sign-in` and to onboarding's Extension step
  (`/onboarding/applicant?step=extension`, which leads to Practice --
  `/extension-setup`'s "I Already Have One" button sends a signed-out
  visitor through this, not plain `/login`, so a student who already
  finished onboarding keeps a route (not plain `/home` with no way there,
  KAN-495; `login/actions.ts`): never widen it to any path, which would
  make the sign-in page an open redirect. **A finished seeker never
  actually sees the Extension step again** (KAN-864,
  `onboarding/applicant/page.tsx`): that page redirects `?step=extension`
  straight to `/home?installed=1` once `account.onboarding_completed` is
  true, before `./steps.ts`'s `startStep` ever runs, and Home's
  `InstalledToast` (`(seeker)/home/installed-toast.tsx`) shows a one-time
  "extension installed" toast there and strips the param. Only a seeker
  still finishing onboarding reaches the wizard's Extension step through
  this `next` value. The extension-setup page's own buttons (Create Your
  Account, I Already Have One) are plain relative paths, so they always
  resolve against whatever origin served that page, never a hardcoded or
  build-time host; its optional "Connect your Claude" card links to
  `/connect/claude/add` rather than calling `claudeConnectorLink()`
  directly, since `/extension-setup` prerenders (confirmed in `npm run
  build`'s route table, `○`) and a build-time read of `API_URL` would bake
  in whatever host built the page -- the same class of bug KAN-368 fixed
  on `/docs/mcp`. The list is `lib/sign-in-next.ts`, which
  the Google and LinkedIn sign-ins started on `/login` use too: Google's
  flow cookie carries `next` to `auth/google/callback`, and LinkedIn's
  `redirectTo` carries it to `auth/callback`, which follows it besides
  `/settings/` (KAN-723). A first OAuth sign-in still goes to onboarding.
  The two cards' links to each other keep an allowed `next` (`withNext`),
  and `/signup` with one, opened signed in, goes straight to it. Email
  sign-up drops it: the confirm link comes from Supabase's email template,
  so a new account from the app finishes onboarding and signs in from the
  app again (KAN-934).
  **Every way into the connector is one link**, `lib/claude-connector.ts`
  (KAN-383): Claude's Add Custom Connector dialog filled in with WorkIt's
  name and `<api>/mcp`, or the directory listing once
  `CLAUDE_CONNECTOR_LINK` is set. Read it on the server and pass it down;
  never write the claude.ai URL anywhere else. What can't read it (the
  extension's add-Claude step, KAN-387, and the prerendered `/docs/mcp`,
  Deployment) opens `/connect/claude/add`, a route handler that redirects
  to it.
  **Starting the student's Claude is one link too**: `CLAUDE_START_URL`
  and `CLAUDE_TRIGGER` in the same file (a new claude.ai chat with "Write
  my WorkIt answers", the connector prompt's title, in its box, not sent),
  used only by Write with Claude (`auto-apply/write-with-claude.tsx`),
  which also copies the trigger since claude.ai's `?q=` is undocumented.
  Never put the student's data in that link: it lands in browser history.
  Disconnecting is WorkIt's, in Settings' Integrations, on Claude's row
  (`lib/connector-actions.ts`, `DELETE /applicants/{id}/connector`):
  it revokes every token the student's Claude holds, which removing the
  connector in Claude alone doesn't.
- **The business side is hidden until it ships** (KAN-239). `src/proxy.ts`
  redirects `/company` and `/onboarding/company` (and everything under them)
  to `/coming-soon`, "Waiting for Deployment", before its env check, so a
  clone with no env file is gated too. `components/account-type-switcher.tsx`
  has its toggle commented out and always submits `applicant`, so login,
  signup and choose-account-type show no Company option. A first Google or
  LinkedIn sign-in skips `/signup/choose-account-type`: `/auth/callback`
  finishes it as an applicant itself and goes to onboarding (KAN-573),
  since the page asked a question it offered no answer to. **A failure in
  that step signs the new session out, and a session with no account type
  never reaches a seeker page or onboarding** (`lib/account-setup.ts`
  sends it to `/auth/finish`, which tries the step again): on 2026-12-04 a
  left-over session let a new student in with no account, and every page
  loaded and none worked (`../docs/auth.md`, OAuth). The company code
  stays in place. To bring it back, delete the proxy block and
  `app/coming-soon/`, uncomment the switcher's toggle, and have the callback
  redirect a new identity to `/signup/choose-account-type` again. The API
  still accepts company signups; the gate is the UI only.
- **A link to the site unfurls into one card** (`lib/share-card.ts`,
  `public/og-image.jpg`, KAN-540). The fallback description was "CSE 416 final
  project" and no page had preview tags, so a shared link showed that and no
  image. The root layout sets the image, `metadataBase` and no title or
  description for it, so each page's own carry over to its preview. Next
  replaces a parent's `openGraph` whole, so a page that sets its own spreads
  `SHARE_DEFAULTS`, or it loses the image. The image is a static file, not an
  `opengraph-image` route: a crawler gets it from the assets with no Worker or
  proxy (`src/proxy.ts` skips `.jpg`), and it needs no image rendering on
  Cloudflare. It is the hero recomposed at 1200 x 630 (2x): the logo, the
  headline on two lines at 88px and the city at one moment of its loop: two
  towers up, one on each side, each under its job card at 1.25 times its
  size (Pfizer and Disney, both Excellent Match), with no subtitle or
  buttons. Every tower up and no cards was tried first; the user wanted the
  hero as the page shows it (2026-12-21). **A change to the
  hero's headline or look means taking it again**, in the same PR: raise
  `v` in `SHARE_IMAGE.url`, so chat apps fetch the new picture, and change
  its `alt`. The redesign shipped on 2026-12-02 without it, and links
  showed the old violet city and "Stop filling out applications by hand."
  until 2026-12-21. The home page's tab title is short (`site.tabTitle`,
  a tab shows about 30 characters). Its description, in search results and
  the preview, is `homeDescription` in data.ts, in other words than the
  hero's line, which a preview showed beside the hero's own (the web review,
  2026-11-20). **Every page's description leads with what the reader gains**
  and uses no word of WorkIt's own ("experience bank") or count of forms
  (the copy review, 2026-12-21). A signed-out link to an app page such as
  `/jobs` unfurls as Sign In, so that page's description is written for it
  too. A title that names WorkIt takes no " · WorkIt" (`publicPageMetadata`).
  After a deploy, check a link in a preview debugger: a platform caches the
  old card for days.
- **Search engines read `app/sitemap.ts` and `app/robots.ts`** (KAN-1112),
  both on `SITE_URL` in `lib/share-card.ts`, the root layout's
  `metadataBase` too. The sitemap lists the public marketing pages only,
  `featurePages` for the feature pages and `/pricing` only while
  `PRICING_LIVE`; the coming-soon placeholders ask not to be indexed and stay
  out. robots.txt disallows each top-level app, admin, sign-in, onboarding,
  API and developer route, so a new one joins its list. A rule there
  matches by prefix: the seeker's Help is `/help$` and `/help/`, since a
  bare `/help` would block `/help-center`. A public page's metadata comes
  from `publicPageMetadata` (title, description, canonical address and a
  share card that carries both); the home page sets its own. The proxy's
  matcher leaves both files out.
- **The redesign is the home page** (2026-12-02, KAN-933). The team
  reverted it on 2026-11-23 (KAN-937) and showed it at `/new` beside the
  old page from 2026-11-30; then it moved over `(landing)` in one PR, so
  `/new` and `/new/download` redirect to `/` and `/download`
  (`next.config.ts`). The old page's scenes (the bridge, the pinned tour,
  hiring systems, the statement, the applications route, the FAQ, Pause
  Animations and the footer wordmark) are in git's history before that PR.
  **Why it scrolls better** (measured in Chrome on a 120 Hz MacBook,
  scrolling top to bottom at one speed): the old page let 8 to 10 frames
  in 100 take over 20 ms and averaged 81 to 85 fps; the redesign lets 3
  to 4 in 100 and averages 95. The old page drew `filter: blur()` on many
  moving cards on each scroll frame (the bridge, the tour's stops) and
  pinned the tour for several screens; the redesign has no scroll-linked
  motion (no `useScroll`), pins nothing, and holds its loops off screen
  (`hold-offscreen.tsx`). **Still open:** it has a few single pauses of
  50 to 130 ms while scrolling, spent in Lenis's scroll handler.
- **The home page since KAN-923** (2026-11-19, after Calendly's home page;
  the review and the agreed direction are in `docs/home-page-review.md`).
  The user found the old page AI-made: a rolling gradient headline, one
  heading size, and scenes that pinned whole screens. The order, each
  section leading into the next, is `page.tsx`: the hero (a fixed
  headline, `hero.title`, "Your whole job search, in one place.", and a
  line that names the steps and ends on why: the time saved goes into
  making each application better; **one Get started for free**, with
  nothing under it), the logo strip
  (`logo-strip.tsx`, real employers from `logoStrip` in data.ts), where
  applications get lost (`problems.tsx`, **a light grey band, the page's
  one panel between the hero and the footer**, which zooms in as it
  rises: from lg up it grows from 80% to full size over its way up the
  screen, `GrowIn` with `from`, a scroll-linked transform the browser runs
  off the main thread; a blur was left out, since it would stay half on
  wherever the reader stopped; the user's ask, 2026-11-20, which merged a
  separate band of a job seeker's thoughts as pills, Loopsii's own layout,
  into the problems), and That's why WorkIt exists
  (`why-exists.tsx`, the four pipeline cells, below), then one product section each
  for Resume Builder, Job Matching, Auto Apply and the Application Tracker
  (`product-sections.tsx`) and get started (`closing-cta.tsx`, below),
  which runs into the footer.
  **The team cut two repeats on 2026-11-23**, after the redesign went to
  the preview for review:
  - **What is WorkIt became the hero.** The section after the logo strip
    (`what-is.tsx`, WorkIt's app icon as a floating slab of glass in 3D,
    `app-icon.tsx`, beside "Your resume, your job matches and every
    application, finally in one place.") said what the hero's line said,
    and both ended on the time saved going into better applications. The
    team found its line the better opening: the old headline, "Your job
    search, without the busywork." (`site.tagline`), was a feeling that
    left a new visitor asking whether WorkIt is an app, a job board or a
    service. The user picked the short headline from three options (the
    team's line whole took three lines on a laptop and pushed the
    pipeline below the first screen). Both files, their CSS and `whatIs`
    are deleted; git history has them. **The first screen says what
    WorkIt is**: a new headline names the thing, never only a feeling.
  - **The hiring systems section went** (`hiring-grid.tsx`,
    `#hiring-systems`, "Straight from the hiring systems companies use"):
    the logo strip under the hero says where the jobs come from, with
    names a student knows (Stripe, Nike), where Greenhouse and Workday are
    recruiters' tools. Its one other point, that each job links to the
    company's own application, moved into Job Matching's "Every job, in
    one place" row, and the Features menu's "Works with Greenhouse, Lever,
    Ashby" foot row, which linked to it, went too. `hiringSystems` and
    `hiringSystemsSection` stay in data.ts for the unmounted pipeline
    scenes and the Matching scene's logos. **Say a thing once on the
    page**: a second section on the same point is cut, not reworded.
  **"Busywork" is the tagline's word**: it is in the hero's line once,
  and in the footer's tagline, the tab title and the share title, which
  read `site.tagline`; nowhere else, since it was on four lines of the
  page (the user's catch, 2026-11-20).
  **The FAQ is off the home page** (the user's call, 2026-11-19): its
  questions (`faqs` in data.ts) are on the Help Center's coming-soon page
  (`soon.questions` in `resources/catalog.ts`, under the panel, its button
  `#questions`), and the footer's FAQ link went. **The user took two
  sections out on 2026-11-19**: the statement
  ("Slop applications get skipped", archived: `statement.tsx` stays,
  unmounted) and the home page's closing call to action with its drifting
  status chips (deleted, with its `closing` copy; `ClosingCta` stays for
  the feature pages).
  **The rules it set:**
  - **WorkIt sells quality, never volume** (the user's call, 2026-11-20):
    it takes the busywork of applying off the student, so their time goes
    into making each application better, since applying to more jobs gets
    no one hired. Competitors sell mass applying; no line on the site
    sells "apply to more jobs" or a count of applications sent, and none
    promises replies, interviews or offers. "Five at a time" is a fact
    about Auto Apply, never a pitch for volume. "Apply to more jobs, with a
    better resume for each." was the hero for a day and went for this.
  - **The drafting grid frames every section** between the hero and the
    footer (`DraftLines` in `draft-lines.tsx`, the user's call,
    2026-11-20, after Loopsii): hairlines across the window at each
    block's top and foot, side lines on one rail 1.5rem outside the
    container's content that run 6rem past each frame and so join between
    sections, and ink squares where they cross. It takes no room (absolute,
    in a `relative` parent at the container's width) and shows from lg
    up. The rules: `docs/marketing-design-system.md`, "The drafting grid".
  - **Every picture sits in a `StudioBox`** (`layout-parts.tsx`): a
    rounded box on a feature's ground with a fine grain (`.studio-box` in
    landing.css; faint ruled lines across it went, the user found them odd
    over the gradients). **The ground is a blend of neighbouring colours**
    (`studioGround`, 2026-11-21, after a reference image the user gave):
    the feature's colour fills the box, one neighbour hue pools in the
    lower left and another in the upper right, and a pale streak of light
    crosses between them (`MESH` in layout-parts.tsx: blue with cyan and
    periwinkle, green with lime and teal, gold with yellow and amber,
    pink with coral and plum, and the brand's violet with blue and
    magenta). It
    replaced a sky in one colour, pale to half strength, which the user
    found AI-made and odd ("just blue and white"), that sky at full
    strength, too strong with four boxes side by side, and first blobs of
    the colour over a tint, flat and muddy: one colour and white is not a
    gradient worth looking at. **At pastel strength** (`STRENGTH`, 46% of each colour
    over white; the user's pick over full strength, compared side by side
    in the page, 2026-11-21): the site is paper and ink, and four boxes at
    full strength in the hero were louder than the headline. **No grain**:
    the boxes had one until the same day, and on the pastel grounds the
    user could still see it and had it removed. **Nothing writes straight on a box's
    ground**: a line outside a card sits on a white pill; after a change to a scene, check what
    sits on the bare ground. **No scene fills the screen**, as on
    Calendly, whose animations sit in boxes of 290 to 424px. A new
    picture goes in a
    `StudioBox`, never a full-width panel of its own. Nothing on the home
    page pins: the product sections did, until 2026-11-20 (below), and so
    did the tools collapse for a day (below).
  - **The hero is the city again, redrawn for this page** (2026-11-23,
    `hero-city.tsx`, `city-model.ts`; the user's pick of four ideas). A
    teammate found the redesign less impressive than the old page, and
    what the old page had was one large thing on its first screen, the
    skyline. It is back in this page's look: buildings in white and cool
    grey with slate hairlines, the drafting grid's own line (`LOOK`), on
    the grid's ground plane, standing on the hero frame's foot line and
    running off both sides of the window. **The hero's frame is drawn
    behind the city** (the user's pick, 2026-11-23): its two side lines
    run down from the header's squares in the open sky beside the
    headline, pass behind the buildings and end on the foot line's
    squares (the city's clip is z-1, the text z-2, the lines unset; the
    foot squares are lifted over the city). Two versions went the same
    day: the lines drawn over the city crossed its buildings, and with no
    side lines the squares marked no crossing and the first screen showed
    none of the grid the rest of the page is built on. A grid mark needs
    its lines: an ink square stands only where two lines cross. **No
    tower is up while the city comes in**: the loops start with the
    city's arrival (`data-ready`), the first tower 2.2s after it, 0.3s
    after the front row lands, and its card at 3s. **Its only colour is six
    towers in the four feature colours** (`MESH`'s blends, at 72%, each
    by its turn in the loop, `TURN_HUES`, so towers standing together
    differ): each grows out of a low building for a job that fits, sends
    up the posting as a white card (logo, role, company, the app's match
    ring, share and band), and sinks back, one 16s loop, two or three up
    at a time. Every tower is a job: two that stood for good with no card
    went, since a card beside one read as its own. Every score is
    Excellent or Good, and every employer is on the logo strip. **What
    the old city had and this one has not**: violet, glows, streaks of
    light, see-through buildings (the haze is a white wash over a solid
    building now, or towers tinted the buildings in front) and fades.
    **It arrives with no fade**: the ground opens from the centre and
    the layers rise from behind the foot line, back rows first
    (`--layer`). **The towers show**: a tower stops 110px under its
    column's cap, its card's room, and a building in front of one stays
    under its middle (`underTowers`), or the front rows hid all but its
    roof. **Each tower is its own small SVG**, so its rise is a transform
    on an HTML box, off the main thread (120 frames a second in Chrome
    with none over 10ms, 2026-11-23); as a group inside one strip-sized
    SVG it repainted that SVG for the whole loop. **The height caps are
    set for this hero's text** (`step` in city-model.ts): a one-line
    headline sized by the window's width (4.6vw, 68px at most, so it
    stays inside the rails and its own box: at 72px in a 64rem box its
    last words ran past the box and were cut off until the entrance
    ended, the user's catch; `load-rise`'s clip is open 2em each side
    now), three lines of subtitle, Get started and the Mac link,
    96px below the header. A change to that text, its sizes or its
    padding means measuring them again, signed out, where the text is
    tallest. From lg up the section is the first screen (45rem to 54rem)
    and the strip is never under 1400px wide, or a 1024px window cropped
    it at the towers. Checked at 1024 × 768, 1440 × 800, 1920 × 1080,
    768 × 1024 and 375 × 812, with no sideways scroll. With reduced
    motion every tower stands and one card shows on each side. The
    older notes on the city below describe the violet one.
  - **The pipeline stands under That's why WorkIt exists**
    (2026-11-23, the team's call). That
    section held a placeholder for the product demo, a white screen with
    a play mark and "Product demo, coming soon": the largest picture on
    the page was empty, and a teammate found the new page less impressive
    than the old one. So the placeholder went (with `.demo-glass`), and
    the four cells moved from the hero to that section, between the
    problems they answer and the product sections they link to, which
    start right below. **Never put a placeholder in the page's largest
    picture**: a page is judged by its biggest thing. The hero keeps its
    frame (`DraftLines first`, which now draws its own two foot squares),
    the headline, its line and its call to action, as tall as its words,
    for a day, until the city came back (above). In why-exists.tsx the frame holds the heading and the
    cells, as the hero's held its words and the cells, with the 1.5rem
    gap the cells' own lines expect, and the cells are drawn as the
    section arrives (`Arrive`, `.pipe-arrive[data-arrived]` in
    landing.css), no longer on load, when they would play below the
    screen. The notes below describe the cells as they were in the hero;
    all hold where they stand now but the first screen's height and the
    entrance on load. **The section is a whole screen tall, with no cap**
    (it was the screen less the header, 54rem at most, which on a tall
    screen left its neighbours in view), its heading, a second line and the cells centred in
    it (the user's asks, 2026-11-23): at half a screen the problems'
    foot showed above it and Resume Builder below, and nothing held the
    eye on the page's turn. The line, "Tell WorkIt about yourself once.
    Every step after that uses it, so nothing gets typed twice.", is the
    user's pick of three: why one app and not four.
  - **Get started closes the page, and "You stay in control" is
    archived** (the user's calls, 2026-11-23). Above the footer stands
    `ClosingCta` (closing-cta.tsx), the feature pages' own, with nothing
    added: "Make your next application your best one", one line ("Free
    to start. Set up once, then spend your time on the applications that
    matter.", the user's pick of three) and the
    sign-up pair, on WorkIt's violet blend at 22% (`studioGround`'s
    `strength`; a box's own 46% was too dark under words written
    straight on it, the user's catch), now the page's one violet box
    (`getStarted` in data.ts, with its claims). A signed-in student sees
    one Open WorkIt there, on every page that draws it. `control.tsx`
    and `control` in data.ts stay, unmounted. The page's first closing
    call to action, over drifting status chips, was deleted on
    2026-11-19; this one is short on purpose.
  - **The pipeline in the drafting grid** (2026-11-21, the hero then,
    `hero-pipeline.tsx`; the user's ask: "a new hero that matches the grid
    feel of our website and captures the whole pipeline"). On the white
    page, in the page's first `DraftLines` frame (`first`: its side lines
    start at its top line, or they crossed the header), the headline, its
    line and the sign-up pair were centred, and under them stood four cells
    of the grid, one per product in the order a search meets them: the
    product's mark and name over one `StudioBox` on its own sky, as its
    section uses further down. **One application runs through all four**
    (`followedJob`): a bullet reworded under the editor's own toolbar, with
    its drag handle and an Undo, the posting's match filling and saying why, the company's
    form filled with the tailored resume attached and the student's
    pointer pressing Submit, and the application moving from Saved to
    Applied in the tracker. **Every line of text in them is real words**
    (the user's call, 2026-12-24: the resume and the form were grey bars,
    which "don't resemble the real app and look like AI"). At this size a
    picture holds one piece of the app close up, never a whole screen
    shrunk, with no text under about 10px at 1440; and each shows a
    before and an after, laid over each other in one place (`Swap`), so a
    cell is never empty while it waits its turn. **Each card stands in a
    glass frame and the piece the scene is about steps out over its edge**
    (`Glass` and `LIFTED`, `.pipe-glass` in landing.css; the user, the same
    day: "they still look kind of boring"): four white cards centred on
    four pastels had one depth and no focal point. The reworded line, the
    ring, the Submit button and the Stripe row rise as they change, and a
    glint crosses the frame as the scene lands. The skies are stronger here
    (`GLASS_SKY`, 62 against 46), or the glass has no colour to show. **A lifted
    piece rises, it never scales**: the browser drew it small and enlarged
    the picture, so its words were blurred. Names, stages and reasons
    are the app's own (`STAGE_COLOR`, `matchTier`, the backend's
    `highlights.py`). WorkIt for Mac's connect screen keeps a copy
    (`apply-agent/window/src/pipeline.tsx`) that still has the bars.
    **It plays as a wave**
    (`.pipe-anim` in landing.css, 2026-12-08): each cell plays its scene
    over 1.6 s, starting 0.25 s after the cell before, as its frame
    finishes drawing, while a line in the product's colour fills along
    its top rule (the product rows' `.row-fill` idea); all four payoffs
    are on screen about 3 s after the cells arrive, hold about 5 s, then
    clear and play again in the same wave, in an 8 s loop. **A timed
    reveal ends in the time a skimmer gives it** (the user's catch: the
    section is easy to scroll past): it played one cell at a time, five
    slots of 3.2 s with a fifth of rest, so the last payoff came 14.5 s
    after the cells arrived, and until its turn a cell showed only its
    before picture; a reader who scrolled on saw the resume play and
    three cells with nothing in them. **Overlap alone does not read as
    faster** (the user's catch, the same day): the first wave kept 2.4 s
    scenes, and the user found it "about the same speed", since the eye
    follows one cell and its bars still took 0.7 s to grow; halved, a
    piece moves in 0.2 to 0.4 s, as a control in the app does (1.6 s
    since the words are real, so a before can be read). The cells
    clear in the wave they fill in, 0.25 s apart, never one empty for a
    whole turn beside three
    full ones (the user's catch, 2026-11-21, when each cell ran the loop
    from its own 3.2 s slot). A scene has five moments (`.pipe-a` to
    `.pipe-e`), and a piece takes one and a way in (`.pipe-pop`,
    `.pipe-rise`, `.pipe-type`), so a new piece needs no keyframes; the
    cell's place delays it (`--i` times `--pipe-stagger`);
    the stops are worked out for the 8 s loop and the 1.6 s scene, so
    change them together. On the home page the loop starts when the
    cells arrive (`.pipe-arrive`), not on load, when it ran below the
    screen. All CSS on the server's HTML, opacity and transform only but
    for the match ring's stroke, paused off screen (`HoldOffscreen`,
    `data-paused`), finished and still
    with reduced motion. **Scenes are in em**: drawn at 252 × 201px with
    every size in em and the box setting the em from its own width
    (`.pipe-stage`), so a 165px box on a phone holds the same picture; a
    px size in a scene breaks that. From lg up the cells run rail to rail
    (`lg:-mx-6`) with the grid's own rule, dividers and ink squares
    (`.pipe-lines`); from sm to lg they are two by two with no lines, and
    **below sm they are one row that swipes sideways**, a cell at 78% of
    the row so the next shows at the edge (two by two on a phone, a box
    was 165px wide and its scene's words 6 to 8px tall; now 268px and 9.5
    to 12.6px). **Each cell is a link to its product's section**
    (`/#resumes` and so on, as `FeatureJumps` links them): a visitor who
    sees a product in the hero tries to click it. **A signed-in student
    sees Open WorkIt in place of Get started** (`SessionSwap`,
    as the header: the hero offered "Sign up" under a header that said
    Open WorkIt). The
    section fills the screen's height under the header (58rem at most),
    with no padding above: the frame hangs from the header's foot line,
    the headline is centred in the room above the pipeline, and the logo
    strip starts below the first screen. Checked at 1440 × 900 (the
    frame's foot at 884px), 1024 × 768 (752px) and 375 × 812 (the swipe row ends at 772px), signed in and
    signed out, with no sideways scroll of the page. **The page's entrance draws the grid, and nothing in it
    fades** (2026-11-21, the user's asks: only the hero's words came in on
    load; then the first version's fades read as AI-made). The header
    drops down from above the window as one bar (a plain move, the user's
    call: a wipe from the centre was more than the bar needed); the
    headline, its line and the call to action rise from behind their
    own foot, as from a slot (`.hero-reveal`); the rails draw and the ink
    squares pop as lines reach them; **the four cells are drawn, left to
    right**: each is dragged out from its top left corner like a frame in
    a design tool, with an ink square riding the corner as its handle,
    which then rests as the grid's mark (`.pipe-handle`; the user's pick
    over cells that fed down out of the top rule, the two compared in the
    page); the first scene starts as the first frame closes, and the
    wave follows: on the home page the cells' part runs from the
    section's arrival, frames from 0.2 s and the first scene at 0.6 s
    (at the load timings the section stood still for 0.55 s), and on
    the sign-in screens from load, the first scene at 1 s (the `load-*` rules
    at the foot of landing.css, with the timeline in their comment). A
    piece is hidden by a clip, never by opacity or a blur; each rule fills
    backwards only, so no clip or transform stays on an element (a clip
    left on the nav would cut its menus). Never a loading screen. The
    lines and the handles from lg up; nothing with reduced motion. The foot's five squares are the pipeline's
    (`.pipe-lines`), so `DraftLines first` draws none. **The Browser pane holds CSS
    animations at their first frame**, so there the hero shows no words
    and unfilled scenes: before a screenshot run
    `document.getAnimations().forEach((a) => { try { a.finish() } catch {
    a.currentTime = 15500 } })`, or look in Chrome.
  - **The hero before that** (`hero-board.tsx`, unmounted since
    2026-11-20; it told Job Matching's story alone and may go on that
    product's page; its CSS stays): **the first screen and nothing else**
    (the user's call,
    2026-11-19): a grainy violet panel (`.hero-ground`) the screen's height under
    the header (`min-h-[calc(100svh-5rem)]`, 6.25rem from sm: the 72/76px
    header and the 8/24px inset; a minimum, so a screen too short for the
    headline grows the hero rather than clipping it), filled edge to edge
    by a grid of glass tiles (`HeroGrid` in `hero-board.tsx`, `.hero-grid`
    in landing.css). The headline, line and sign-up pair sit in one large
    tile in the middle (`.hero-copy`): solid white, the one tile that is not
    glass and the brightest surface, so it leads by lightness. **The ground
    and the glass are the user's ask** (2026-11-19, after a flat brand-100
    panel with solid violet lit tiles, which the user did not like): the
    ground is deeper violets in the corners, lighter ones along the edges
    and a pale pool behind the headline, all one hue family (never
    Calendly's blue to pink), under grey noise in overlay (`::after`), so
    the grain lightens and darkens without greying the violet. Every small
    tile is frosted glass (`.hero-tile`: a faint white, `backdrop-filter:
    blur(14px) saturate(1.2)` that smooths the grain, a white hairline and
    a brighter top edge). Postings light up as bright glass cards
    (`.board-lit`: near-white over the tile's frost, a white edge and a
    slate shadow), each a real employer, **one card at a time, anywhere on
    the grid**: every tile the screen shows takes one 3.4 s turn (0.45 s
    in, a hold, out by 3.35 s, its match bar filling in its first second)
    in a shuffled order per layout (`ORDERS` in hero-board.tsx, by the 8,
    12, 20, 24 or 28 tiles a layout shows), never two neighbouring tiles
    and never the same posting twice in a row (`POSTING_OF`), so the next
    card appears somewhere else as the last one goes. A tile's turn in
    each order is `--s<n>` on it, and landing.css picks the layout's
    `--slot`, `--n` and keyframes (`board-lit-<n>`, `board-bar-<n>`, made
    by a script from the turn's times). **No card shows until the page has
    settled**: the first fades in 1.5 s after load (`--lead`; one lit at
    the first paint looked pre-loaded, the user's catch). **Each visit
    starts somewhere else**: the page is prerendered, so an inline script
    in `HeroGrid` (`SHUFFLE`, before the grid, never inside it, since the
    grid's nth-child rules count its children) sets `--hero-start` and
    `--hero-dir` on `<html>` before the first paint, and landing.css turns
    each tile's turn round that start and direction with `mod()` (in an
    `@supports` rule; without it, or without script, the fixed order
    plays). It writes only to `<html>`, whose attributes hydration does
    not check (`suppressHydrationWarning`, the root layout rule), so no
    mismatch. Each order's rules hold from any start and either way.
    Measured at five layouts, 375 × 812 to 2560 × 1080: never more than
    one card shown, the grid empty about 5% of the time (the crossfade's
    edge); over four loads, no card before 1.45 s and four different first
    tiles. Before, every posting
    looped on its own (two to six lit at once, which the user found
    overlapping), and before that seven fixed tiles on one 14 s loop (too
    orderly). With reduced motion one tile per
    posting is lit and still (`STILL`, `data-still`). Each card has ink
    text in the Jobs page job card's weights (`compact-job-card.tsx`: role medium, company
    regular, match semibold) and the match in the app's own colours, as on
    the Jobs page. **The lit layer carries no blur of its own**: a tile
    with a backdrop filter is the backdrop root of what is inside it, so a
    second blur there sees nothing; the tile's blur reads a still ground
    and the light costs only its opacity and transform. Glass was turned
    down once on cost; measured with it: about 8.4ms frames, none over
    20ms, at 1728 wide. **A lit tile's role never runs into the match**
    (`.tile-role`, the user's catch: "Software Engineer Intern" was cut
    through its second line): two lines on a tile from 122px tall, one with
    an ellipsis from 108px, none below, by container queries on the tile,
    and it never shrinks (a flex child with its overflow hidden could
    shrink below its lines). **A lit tile is two groups, by proximity**:
    the job (company, role) and the verdict (band, bar, percentage) at the
    foot, at least 10px apart, with 4px from the band to its bar; at 6px
    each way the band read as part of the role (the user's catch). Checked
    at nine sizes, 375 × 812 to 2560 × 1080. The match's strength is in the app's own bands (`matchTier` from
    `lib/match.ts`): the app's match ring (`MatchGlyph` from
    `components/match-badge.tsx`, the match badge's 14px ring), then
    "Excellent Match" or "Good Match", the short name on a tile under
    8.5rem wide, no ring under 6rem. The user picked the ring over signal
    bars, a badge icon per band and the Matching target, and over a plain
    dot. Under it a slim bar in the band's colour with the percentage at its
    end (`MatchBar`; the band leads because a bare number does not tell a
    student whether to apply, the user's call; a ring took too much
    height), at their cell's size (lifted 4% they stood out of line).
    **Why the steps** (the user's "something feels off", measured): before
    them every surface sat between 94% and 100% lightness in three
    temperatures (a cool grey ground, white tiles, a lavender headline
    tile, Google's neutral buttons), the pairs that had to separate
    measured 1.01 to 1.11 contrast, and the blank white boxes on grey read
    as a loading skeleton. Keep them: the ground mid violet, the empty
    glass a little lighter, the lit cards and the headline tile the
    lightest. Every match on the page says its band, never a bare number:
    the journey's Match step too.
    Below lg the tiles are square, one row above the headline's tile and
    one below; from lg up the grid is 5 rows sharing the panel's height,
    the headline's tile spans the middle 3 and all but the outer columns,
    and the column count follows the screen's shape so tiles stay near
    square: 7 below 8:5, 9 from 8:5, 11 from 21:10. Each layout shows only
    the tiles it has cells for (`nth-child` rules in landing.css; a spare
    tile opens a new row). From lg up the headline is
    `clamp(2.75rem,6.4svh,4.5rem)`, so it fits three rows at 1024 × 768.
    Each lit tile's match bar fills from empty as the tile comes up
    (`.board-bar`: a translate inside the clipped track, from 0.45 s to
    1.45 s into the tile's turn, reading its tile's `--n`, `--turn` and
    `--slot`, full with reduced motion), the user's first ask for
    more motion. After any change to the hero, check 1024 × 768, 1366 × 768, 1440 ×
    900, 1920 × 1080, 768 × 1024 and 375 × 812: no bare ground beside the
    grid, the headline inside its tile, and the next section starting
    below the screen. The lights are `.board-lit` (opacity and transform,
    one per posting lit and still with reduced motion); the
    grid is a server component with no script. It replaced a violet mesh
    gradient (too close to Calendly's), then a board of wide grey posting
    cards, then a grid capped at 84rem, which left bare grey margins on a
    wide screen; the "For internships and new-grad roles" pill was taken
    out. Data: `heroFits` in data.ts.
  - **The four product tiles are gone** (the user's call, 2026-11-21):
    the section "One app for every step of applying", with a tile per
    product, stood between That's why WorkIt exists and the product
    sections. The hero now shows the four products and links each to its
    section, so the tiles said it twice. `FeatureJumps` and
    `featuresIntro` are deleted (git history has them). **Three of its
    details moved into the product sections**, which the feature pages
    share: the tracker's headline is "The spreadsheet that fills itself
    in" (the tiles' best line; it was "Every application, in one place",
    which repeated What is WorkIt); Auto Apply's profile row is "The
    basics, from your profile" (it was "Every field", more than Auto
    Apply does); and Resume Builder's first row ends "No resume yet? Add
    your experience piece by piece, and WorkIt builds your first one."
    (the intro's own point, said nowhere else). Dropped as said below
    already, or as unprovable: "Making a resume has never been easier",
    "Tailor in a click", "Spend your time on the jobs your experience
    fits best" and "five applications at a time". The next bullet
    describes the removed section, kept for its reasons.
  - **WorkIt's answer, after the problems (removed 2026-11-21)**: a short section, "One app
    for every step of applying", then one line on where to start ("Start
    wherever you are, even if you don't have a resume yet."), then the four
    products as a row of flat tiles, each in its feature's pale tint with
    its mark ringed in white (`FeatureJumps`; grey, the four read as alike,
    the user's call, 2026-11-20), in the drafting grid's frame. **The point
    is one platform for every step, wherever the student stands** (the
    user's words, 2026-11-20): a student with no resume starts on
    Experiences, whose intake asks about their experience one thing at a
    time, and Generate builds the first resume from it. The line was "Set
    up your profile once. Every tool below uses it, so you stop typing the
    same things over and over.", which the user found meant nothing to a
    student here. **No examples before the tiles** (the user's call,
    2026-11-20): for a day eight tool cards (Google Docs and Overleaf,
    careers pages and job sites, a notes app and copy and paste, Google
    Sheets and a calendar), each a piece of the tool's screen, leaned on
    the four products' empty slots and flew into them while the section
    pinned and the scroll drove the collapse, after Loopsii's "your whole
    stack, in one app". The user found them in the way, serving no
    purpose next to the four products; the code is in git history
    (`tools-collapse.tsx`, up to f430254f). Each tile has its mark, its name, **a
selling line that says what the product does** and "See how", a
    `Link` to its section (`/#resumes`, `/#matching`, `/#auto-apply`,
    `/#tracker`, the product sections' ids). The heading, the line and the
    four selling lines are `featuresIntro` in data.ts, each claim tied to
    its source in the comment there (the editor types on the page and
    typesets in LaTeX, Tailor in one click, Best Match first, five forms at
    a time, the tracker filling itself in), and none promises replies or
    interviews. **Sell on facts the student feels** (the user's ask,
    2026-11-20): each line sells what the product saves the student, with
    their time going into quality ("Spend your time on the jobs your
    experience fits best"), never a feature name or a count of
    applications. **The four lines stay even**: close in length (54 to 57
    characters) and short, so the tiles take the same two lines; lines from 36
    to 120 characters, each in its own pattern, read as uneven (the
    user's catch, 2026-11-20). **The tracker "fills itself in", never
    "updates itself"**: a saved job lands on its own, Auto Apply marks a
    job applied when the student submits in its tab and Apply Now asks
    "Did you apply?", but stages past Applied are set by hand, since
    WorkIt reads no email. **What it replaced**: the
    heading "WorkIt is one place for your whole job search", which the
    user found off, over tiles that read "Fixes" and the problem above it
    (`FIXES`), which named the problem but not what the product does;
    before that, "Every step of the search, in one place", which listed
    the features but did not answer the problems. **The turn from the
    problems to the product** is the user's ask (2026-11-20). **Never the
    hero's line again**: the first version listed the hero subtitle's four
    steps nearly word for word (the user's catch). **The links are `Link`s to
    "/#slug"**, as the hero's pipeline cells are: as plain
    anchors, "#slug" and "/#slug" jumped to the page's top. **It replaced
    the four features' tabs** (`hero-features.tsx`, unmounted, kept: a tab
    row over one large card telling the open feature's story), which told
    the same four products' stories that the product sections told again
    right below, the same resume text in both (the web review, 2026-11-20).
  - **Why before how** (the user's plan, 2026-11-19, after Calendly's
    "Built for people whose work runs on meetings"): the page named the
    four features three times (the features card, the journey, the product
    sections) and never who WorkIt is for or what problem it fixes. So the
    journey is archived and two sections replace it. **The problems**
    (`problems.tsx`, after What is WorkIt): "Applying for a job shouldn't
    feel like a full-time job" (the user's words, 2026-11-20; it was
    "Applying for jobs has become a full-time job"), what a job seeker goes
    through day to day across the
    whole job application process (never internships and new-grad roles
    alone: the user's call). **A hub** (`problem-hub.tsx`):
    six problems in the order a search meets them (Jobs scattered
    everywhere, The resume you keep rewriting, Forms that ask it all
    again, The questions you dread, The spreadsheet you gave up on,
    Silence, or an instant no) in one list beside one large picture of the
    open one (the user's call, 2026-12-24, below), each problem's words and
    icon the user's pick from four options (2026-11-20: the forms are the
    basic details typed again, the written answers are their own problem,
    and the last names both likely ends). **The section's one figure is archived** (the user's
    call, 2026-11-21: `ProblemStat` in `problem-stat.tsx`, unmounted, with
    `problems.stat` in data.ts): 81%, Greenhouse's 2026 candidate report,
    linked, shown as a fact with its source. It was the hub's last row, an
    outlined strip with no fill and the number large in ink, and read as
    hiding at the foot; it waits for a better place. Its look came from
    the user's calls of 2026-11-20: filled like the cards it blended in;
    an outlined box with quote marks on its corners read as tacked on;
    plain text under a hairline did not read as a sourced fact; its number
    in light red read as a template's stat callout.
    **The first card sells the pain, not the list of places** (the
    user's picks, 2026-11-21, of nine icons and seven lines): two browser
    windows (Phosphor's `BrowsersIcon`; the folded map read as tidy where
    the card is about a mess) over "Jobs are posted all over. Some you
    never even see." The user first picked "Every company posts somewhere
    different. Some jobs you never even see.", which at 70 characters took
    three lines in the card where the other five took two, then this
    shorter one. It was "Greenhouse, Lever, Workday, a careers page: every
    company keeps its jobs somewhere new."
    **The second card** (the user's picks the same day, of seven icons,
    five titles and six lines): the Files icon stays, over "The resume you
    keep rewriting" and "You know you should tailor it. You rarely have the
    time." The title was "A folder of almost-the-same resumes", two lines
    in the card.
    **The third card** (the user's picks the same day, of seven icons,
    five titles and six lines): Phosphor's `RepeatIcon` over "Forms that
    ask it all again" and "The same details, typed into a new form for
    every company." It was the copy glyph over "Copy, paste, repeat".
    **The fourth card** (the user's picks the same day, of seven icons,
    five titles and six lines): Phosphor's `PencilSimpleLineIcon` over
    "The questions you dread" and "Good answers take time. Rushed ones
    sound like everyone else's." It was an hourglass over "Short answers
    that take forever".
    **The fifth card** (the user's picks the same day, of seven icons,
    five titles and six lines): the Table icon stays, over "The
    spreadsheet you gave up on" and "Keeping it current is one more job
    on top of the search.", which echoes the heading. It was "The
    spreadsheet you stopped updating" over "Week one, it's up to date. By
    week three, it's untouched, and you can't tell which resume went
    where."
    **The sixth card** (the user's picks the same day, of seven icons,
    five titles and six lines): Phosphor's `ChatSlashIcon` over "Silence,
    or an instant no" and "You put in the work. Too often, nothing comes
    back." It was Phosphor's envelope with its cross set on the corner by
    hand (`EnvelopeXIcon`, deleted) over "Ghosted or rejected". **All six
    icons are single Phosphor glyphs.**
    **Offer choices before changing a card's icon or words**: a trial put
    in the page before the pick was taken back out. An icon comes from
    Phosphor first; a hand-drawn glyph is a choice to offer, never the
    default.
    **One list, one picture, one colour** (the user's call, 2026-12-24:
    "something about this section still looks really ugly"). The list
    stands on the left on the white page, in the drafting grid's frame as
    every section, and the picture on the right in a `StudioBox` on a
    dusty blue (`BEFORE_WORKIT` in layout-parts.tsx): **never a feature's
    colour or WorkIt's violet, since these pictures show the search before
    WorkIt**, and muted, so the four features' colours arrive just below.
    Only the open row shows its line, and a rule in ink fills along its
    foot over its turn, as the product sections' rows do (`.row-fill`), so
    a visitor learns it once. **What it replaced**: three cards on each
    side of the picture (the user's layout of 2026-11-20) on a grey band,
    the picture on a darker grey stage under a dot grid. Three greys a
    tenth apart read as washed out; the eye went left, centre and right,
    and the open card jumped across the section at the fourth; and the
    open card had a fill, a shadow, an ink tile, a track and a hairline
    round it, which read as a loading spinner. Earlier grounds that went:
    a near-black band, out of nowhere between two white sections, and a
    violet tint on the open card, off theme.
    **The rows take turns** from lg up (the user's idea, 2026-11-21, since
    nothing told a reader they could be clicked), each for as long as its
    picture needs (`TURNS`, 6.5 to 12 s), round again after the sixth.
    The timer plays only while the hub is well on screen, the tab is shown
    and neither the mouse nor the keyboard's focus is on the open row
    (**only that row holds it**, the user's catch, 2026-12-24: held by the
    whole list, a mouse on another row stopped a timer it was nowhere
    near). **A click opens a row and the turns go on from it**, its line
    filled again from empty (the user's catch, 2026-11-21: stopped for good,
    the timer vanished and read as broken). Never on a hover: the picture
    changed under a passing pointer. Only focus the keyboard put there
    holds a turn (`:focus-visible`): a clicked button keeps focus after the
    pointer has gone. **The mouse holds the line, never the picture**
    (`data-held` is only for a hub nobody sees): held with it, the
    browser's pages stopped half way through a slide, and the reader saw a
    cut-off page. A looping picture makes one pass a turn
    (`--board-loop`). **Below lg nothing turns**: the picture stands over
    the list, and a row that opened by itself would move the rest under
    the reader's thumb; the open row's line is simply full there, and with
    reduced motion. With it every section from the hero to the footer
    moves by itself; if that is too much, still the logo strip before
    adding a pause button.
    **The list and the picture are one height** from lg up: the rows share
    the spare room, so the list's first and last rules stand level with
    the box's edges, and every line keeps two lines of room, so nothing
    shifts as the rows turn. **Write a problem to one line of title (about
    30 characters) and a line of about 60.** The picture is the section's
    main piece (the user's asks, 2026-11-21 and 2026-11-23): 896px wide at
    1440 (672px until the page grew wider, 2026-12-24), a window up to
    30rem wide drawn up to 1.5 times its size (`.problem-window` in
    landing.css).
    **A picture's motion says what its card says, or it has none**
    (2026-11-23, the user's asks: "proper animations if it helps
    reinforce the points", then each picture's own fault). All run the
    hub's one speed (`--board-loop`), and each
    card's turn is as long as its picture needs (`TURNS` in
    problem-hub.tsx, 6.5 to 12 s; all six were 8 s):
    - **Jobs scattered everywhere**: a browser with four tabs, two
      companies' careers pages (Stripe, Nike) and two job sites
      (LinkedIn, Indeed), since a search is spread over job sites too.
      **The two job sites are the only products a picture names**, by a
      tab's favicon and name; this is the search before WorkIt, which
      reads neither site, and no line says it does. The tabs slide: the
      pages are one strip that steps left, and one white tab slides
      under the names (`.board-strip`, `.tab-lit`; they crossfaded).
    - **The resume you keep rewriting**: one resume in a word processor
      beside the job posting, and for each of three jobs its skills line
      and a project's bullet are typed again in that posting's words,
      under a file name that changes with the job. It was a folder of
      six saved copies, which is about files; the card is about
      rewriting one resume for every job's keywords (the user's catch).
    - **Forms that ask it all again**: three companies' forms (Stripe,
      Nike, Spotify, each in its own layout), and on each the resume is
      uploaded again, the name, email, school and GPA are typed in, and
      the questions every form asks are answered again (may you work
      here, will you need a visa, will you move). It was one still form
      with the email half typed ("alex.m"), which read as broken.
    - **The questions you dread**: a whole stock answer comes into the
      box a word at a time, as a chatbot writes one, its stock phrases
      in the slop gradient (`.stream-word`, `.slop-word`), "sounds like
      everyone else's" made visible. It was an empty box.
    - **Silence, or an instant no**: the letters arrive one at a time,
      oldest first, each opening at the top and pushing the rest down
      (`.mail-in`), so the story plays in order. They came in together
      but the newest, which left the list with its first row missing.
    Typing is a cover that steps aside a letter at a time, a transform,
    so it runs off the main thread (`.form-type`, `.resume-type`).
    **A turn's first frame is shown, never empty**: a card opened with
    the pointer still on it is held at that frame, and while a turn
    began with a fade-in the picture stood empty until the pointer left.
    **Check a new class name against landing.css first**: the lit tab was
    `.board-lit`, the old hero board's class, and drew as nothing.
    Where a window has the room (`@[25rem]`) the sheet gains a Notes
    column ("follow up!!", "call when??").
    **The visuals are moments everybody has**
    (`problem-scenes.tsx`): a browser of careers pages and job sites
    with roles posted months ago, one resume retyped for each job,
    three companies' forms asking for the same things over a stack of
    the forms before them (`Window`'s `stacked`), a "Why do you want to
    work at Notion?" box filling with a stock answer, the student's
    spreadsheet with "??" in it, and an
    inbox where a rejection lands "minutes after you applied" above an
    application with "No reply in weeks". **Each is the real kind of app
    it stands for** (the user's ask, 2026-11-21, "Google Sheets or Excel
    is green at the header"): a green spreadsheet with a formula bar,
    column letters, a dropdown pill in each status cell, a selected cell
    and its one sheet tab (a second tab, "Copy of Sheet1", was taken out
    at the user's ask); a mail inbox with the
    senders' logos, unread dots and a count (its tray icon an outline:
    filled, it drew as a solid blue block, the user's catch); a file
    window with a sidebar, red PDF icons and a blue selected row; a
    browser with real window dots, four tabs and a lock (below); two
    application forms with the company's logo, a blue focus ring and a
    main button. All six were one
    white window with three grey dots and a bold title, in greys alone,
    and the user found the section boring: the whole band was one grey
    family with the open card its only dark shape, so the eye went to the
    side, and no picture read as a real app. **The rule below bans WorkIt's
    violet, never colour**: it had been drawn as "no colour". The colours
    are each app's own kind (the constants in problem-scenes.tsx) and the
    hub's only colour, so the open picture leads; the cards and the band
    stay white, ink and grey. **No product's logo or name** on a picture:
    a green sheet reads as a spreadsheet without Google's or Microsoft's
    mark (employers' logos stay, as everywhere on the page). **One detail
    in each tells its card's story**: "Last edit 3 weeks ago" on the
    sheet, postings months old in amber, the resume uploaded above the
    fields that ask for it again, and in the inbox the same sender twice
    a quarter of an hour apart (received at 11:32 PM, turned down at
    11:47 PM) over the student's own follow-up with a mail app's nudge,
    "Sent 24 days ago. Follow up?". **The story is told with what the
    real app shows, never with a caption laid over it**: the inbox had
    two pills, "Minutes after you applied" and "No reply in weeks", and
    no mail app has such labels, so they read as notes stuck on the
    picture. The question picture has none beyond
    its empty box: a "Session expires in 12:48" line under it was taken
    out at the user's ask (2026-11-21). **The browser's tabs take turns**
    (`BoardsScene`, the user's ask, 2026-11-21: "switching through tabs
    like a company website or a job board"): four company job boards,
    3.2 s each, round and round, the lit tab, the address and the page
    changing together. Each company is on the hiring system it is on in
    `scraper/boards.csv`, with that board's own address, and each page is
    laid out as that system lays one out: Stripe on Greenhouse (a
    department's roles), Nike on Workday (a search, a count, results),
    Spotify on Lever (filters over a team's postings), Goldman Sachs on
    Oracle (a grid of tiles). **Only show a company on a system it is
    on**; a change to the four checks the file. Three or four postings a
    page, each a job card with a title, a place and an age: six bare text
    rows read as a table, not a job page (the user's catch). It has its
    own list of four and does not read the logo strip. **Its loop** is
    CSS on opacity alone, the three parts on one clock
    set apart by whole turns (`.board-turn` in landing.css: 12.8 s on its
    own, the row's turn while they turn, above), held while
    the stage waits to arrive and while none of it is on screen
    (`HoldOffscreen`), and still on the first board with reduced motion.
    **The six pictures share one type system** (`T` in problem-scenes.tsx;
    the user's catch, 2026-11-21, "a clash of fonts"): five roles (title,
    text, meta, label, button), two weights (regular and semibold, never
    medium between them), sentence case but for the one label role, and
    sizes of 10 to 12px, with the question's own line at 13px. Each job
    board was first drawn in "its own" type: a title was medium, then
    blue, then bold, then a size smaller; the line under it sentence
    case, then Title Case, then tracked capitals. The tabs turn every
    3.2 s, so the type changed under the same words again and again.
    **Things that take turns in one place are set apart by layout, never
    by type**: each board keeps its own structure (a department's list,
    a search over result cards, filters over postings with Apply, a grid
    of tiles) and one rhythm (12px of room, a 24px head, a body that ends
    about 20px above the window's foot; two pages once ended 40px short
    and read as unfinished). One hairline and one control edge too
    (`RULE`, `FIELD`): six border greys and four corner sizes had crept
    in. **Amber means one thing in all six**: this has sat too long (an
    old posting, a letter nobody answered). Smaller truths to each app:
    a tab shows a bare favicon, not one on a white tile; a sheet tints
    the letter and the number beside its selected cell; a file window
    keeps its count of items in the bar at its foot, and loses its
    sidebar on a window narrower than 19.5rem so the file names show
    whole. **Review a picture in Chrome, zoomed, before calling it
    done** (`zoom` on the stage): the faults above showed at twice the
    size and not in the page. **A picture is up to
    30rem wide and at most 319px tall as drawn**
    (the six are 254 to 295px), and fluid down to a phone's 19rem: the stage's height and the picture's
    sizes are worked out from that, so measure after a change. Each is
    centred on the stage, with its stack of windows behind counted in
    (`STACK_STEP`), with no feature's
    sky: this is the search before WorkIt, so nothing in it is violet;
    safely centred so a tall one keeps
    its top in view on a short screen, and plays once as it shows (the
    stage's `data-arrived`, "false" for two frames after a switch; a caret
    blinks four times, `.caret-blink`, then stays). **The section fits the
    screen with room to spare** from lg up (the user's catch, 2026-11-21:
    at 794px on an 800px screen the reader had to scroll it into place
    exactly, or it was cut): the stage is
    `clamp(24rem, 100svh - 20rem, 36rem)` tall, or the list's height (about
    388px) if that is more. Measured from the heading to the box's foot,
    2026-12-24: 576px of stage at 1440 × 900, 448px at 1024 × 768, 400px
    at 1280 × 720 and 388px at 1366 × 650, with at least 16px round every
    picture. The visual's
    four sizes follow the stage's height rule: change the two together
    (`.problem-window` in landing.css). **Why
    this shape, the user's calls**: the heading covers the whole search,
    not one problem ("Many applications stop before a person reads them"
    sold screening alone); no numbers in the heading ("Forty tabs, nine
    forms, and not one reply" confused them); a fact looks like a fact,
    with its source. **What
    it replaced**: a screening machine, a scan line reading one document
    at a time onto a "Not moved forward" pile, which the user found AI-made
    (a process nobody sees); before it, one wide frame of three clickable
    screens with WorkIt's answer in a foot bar; before that, a bento of
    three cards, each a small scene centred in a coloured box (ugly and
    AI-made: three equal problems at two sizes, small pieces on coloured
    panels, boxes three deep); and first, three pains as plain text. **Its
    claims follow the research** in the comment on `problems` in data.ts:
    hedged ("some", "often") where a survey measures a fear, not a fact,
    the one figure checked against its source, and never "75% of resumes
    are rejected by an ATS", "40% of jobs are fake" or "recruiters read a
    resume in 6 seconds", which no sound study backs. **Control** (`control.tsx`, after the
    product sections): "You stay in control", designed the same way, its
    scenes on WorkIt's violet sky where the problems' are slate (the
    search as it is, then WorkIt's answer). Two promises side by side:
    Nothing invented (Tailor's marked rewording of the student's own line,
    with Undo) and Your words win (the student's answer typed over the
    draft, kept for next time). It led with "You click Submit, every time"
    and ended on "Five at a time, never a flood"; both went with the web
    review (2026-11-20), since Auto Apply's product section says them just
    above. It replaced four cards of an icon and two lines, which the user
    found undesigned. Both sections draw with `scene-parts.tsx` (`Panel`,
    `delay`). The worry any auto apply tool raises, answered as what
    WorkIt does, where the archived statement said it as a warning. Both are claims, each tied to
    its source in `problems` and `control` in data.ts: never a number
    WorkIt cannot back, and no customer results until real ones exist.
  - **The journey (archived 2026-11-19)** follows the one application (`followedJob`) through
    four `.surface-card`s joined by a rail; each picture plays once as its
    box arrives (`Arrive` in `arrive.tsx` sets `data-arrived`;
    `.journey-in`, `.journey-ring`, `.journey-grow` in landing.css), never
    loops, so needs no pause. The trigger is on the box, not the card: on
    a phone the card is a screen tall and the picture played before it
    showed. Its server HTML has no `data-arrived`, so it shows finished
    without script and with reduced motion. Its lines are claims, tied to
    the feature pages' content files in the comment on `journey`.
  - **The product sections read the feature pages' own content**
    (`features/content/`), **four products with four rows each** (the
    user's call: Job Matching had three, so it gained "Why each job fits",
    the reasons a job card's match rail shows; the Application Tracker took
    the place hiring systems had, which in a product section's heading and
    halves read as a fifth product and is now a centred chapter). **Each
    headline wraps to two lines at every width**: written at about 30 to
    40 characters, held to 12em and balanced (a tablet's full-width line
    ran on one), so a new product's headline is written to that length.
    The feature's label above it is the 36px mark and its name at 18px
    (at 24px and 14px it read as a caption). **The headline is Plus
    Jakarta Sans** (`TYPE.product`, 44px from lg), as every other heading:
    it was Newsreader, the site's only serif, after Calendly's split, and
    the user found it fancy and out of place (2026-11-20); the face is gone
    from the site. **The rows open one after another on their own**, as
    Calendly's do (the user's ask, 2026-11-20): the open row shows its body
    and its own arrow link to that deep dive on the feature page
    (`deepDiveAnchor` in `features/catalog.ts`, which the feature page sets
    as the deep dive's id), centred on the body beside it (at its foot it
    sat apart, the user's catch); a line in the feature's colour fills
    along its foot over six seconds (`.row-fill`, `TURN`), and when it is
    full the next row opens, the first again after the last; the box shows
    the open row's picture, swapping with a fade. **A row's body sells
    first** (the copy review, 2026-11-20): it opens on what the student
    gains, then how, and never on a button's name ("Press Generate
    Resume…", "press Change in the WorkIt panel" read as a manual) or on a
    limit ("Each form gets your default resume." led the Auto Apply row).
    The rows are the feature pages' deep dives, so the same words show
    there. **No two products' rows say the same thing or share a scene**:
    the Resume Builder's last row was the sent resume, which the Tracker's
    last row says with the same scene, so it became Fit to One Page (the
    copy review, 2026-11-20); the sent resume stays in the Resume Builder
    page's How it works. **The Resume Builder's heading and four rows were
    reviewed with the user, one choice at a time** (2026-11-21; each pick
    and its reason is in `features/content/resumes.ts`): the heading is
    "The easiest way to make a resume for every job"; the rows are Start
    from scratch, or from your resume (a page with a plus), Edit freely.
    The layout keeps up. (the text cursor: typing, drag handles, Add
    Experiences, the Format tab, Fit to One Page and Undo, which the
    editor gained with KAN-920 on main), Reworded for the job, never
    invented (the app's Tailor mark) and Every version, labelled by job
    (folders: the Documents page). Bodies are short beats. **Read the
    app's screen notes on `origin/main` before writing a product's
    rows**: this branch is behind main, and the first options left out
    the editor's newest abilities. **Every product's four
    pictures fill the box, play and loop** (2026-12-24, the user: the still
    ones "look too generic", with no "tools or editor related assets"; it
    ends the wait for real recordings, their call of 2026-11-21). They are
    one file each in `features/visuals/`, on the kit in
    `scene.tsx`: a 30em square canvas whose em comes from the box's
    height (`.tool-stage` in landing.css), so words stay sharp at every
    size, in a box wider than it is tall, so the picture has room either
    side (2026-12-24). **From lg the words set a product section's
    height** and the box stretches to them: with a shape of its own the box
    was 150px taller, and the spare room opened a hole between the heading
    and the rows (the user: "too tall now").
    **A scene is drawn finished, and each piece (`Act`) says where it comes
    from**, so the server's HTML and reduced motion show the last frame
    with no work. The box says `data-play`: "wait" until it is on screen,
    "on" to play. **A scene is 6 to 16 seconds and loops** (the user,
    2026-12-24: "I don't like how the animations don't loop"): it rests
    2.5 s on its last frame, fades and starts again (`useReplay`,
    hooks.ts), on the feature page and in a row the reader opened or holds;
    while the rows turn on their own each plays once and gives way. Until
    then a scene played once, so that it needed no pause control. **The Resume
    Builder's first** (`resumes.tsx`) tells both ways to start, one
    after the other (the user, 2026-12-24: "either upload or make one from
    scratch that makes use of the experiences panel"), about 9 s, so its
    row stays open longer (`turn` on the section, 10.5 s). Everything on
    screen at once had shown no process. Its page is a letter page
    (`.tool-page`, 8.5 by 11), its lines grey pills, since the list beside
    it says the words; stretched to the list's height it was thin and did
    not read as a resume (the user's catch). **The second is one sitting in the
    editor** (`resume-editor.tsx`, 2026-12-24): a section dragged above
    another, a bullet dragged up, a section added and typed, the skills
    pushed to page 2, the app's own message, then Fit to One Page, about
    16 s (`turn`, 18.5 s). The fit makes three small edits (fewer words in
    a line, Section Spacing, Body Text) and lists them in a panel that
    slides in; no bullet goes, since two cut lines read as "deleted a whole
    section" (the user). **Each edit takes 1.7 s**: its card, its mark on
    the page, then the change; at 0.6 s apart they were "too quick for a
    user to follow" (the user). **Two things there are ahead of the app**:
    that panel (the user: "this will be the actual UI in the resume editor
    later"), since the app's fit still hides whole bullets and calls no
    model (`docs/cut_to_one_page.md`), and the Add Section button in the
    gap between two sections, since the editor's + by a heading adds an
    entry and Add Section is on the Experiences page only. The picture went
    live ahead of both (the user's word, 2026-12-24): build them, or bring
    it back to what the editor does. **The third is one Tailor run**
    (`resume-tailor.tsx`): the student picks four skills, clicks Tailor
    Resume, and each then leaves its row in the Suggestions panel for its
    own line, one at a time; they undo one. The user's calls: no step bar, a
    mix of skills and never languages alone, never a soft skill (the app's
    keyword reader leaves them out), and only a line that takes a skill is
    tinted. The app makes every change at once and also lists each skill
    under Skills. **The fourth is the Documents page's table**
    (`resume-shelf.tsx`): the resume the third one tailored arrives under
    the primary one, its job beside it, a search finds it and Download PDF
    takes it, the file coming out into the room the search left. Name,
    Target Job and ⋮, with Date Modified in a wide box (`.tool-shelf`,
    landing.css); Type is left out for room. It drew the Grid View until
    the app archived that (2026-12-25): **a picture shows a view the app
    still has**. **What a resume says is
    grey pills in every picture, on a letter page, placed as
    the app places it** (the user; `Line` and its rows in
    `resume-page.tsx`). **A keyword is the exception**: one solid tag, the
    same in every picture (`keyword.tsx`). **The cursor is a computer's own**
    (`Cursor`, `components/cursor.tsx`; the user: "white with a black border
    while changing to proper states"): an arrow on its way, a pointing hand
    on a button, which dips as it presses, an open hand on the six dots, a
    closed one while it drags, a text cursor over lines being typed. Each
    `Pointer` stop says what it is over; every marketing picture draws this
    one, never a cursor of its own. A picture shows
    only controls the app has, under their own names (Add Experiences,
    Fit to One Page, Section Spacing), but for those two. A section's `fills: true` picks this path,
    and all sixteen have it; Scout's page keeps the still scenes.
    **Job Matching's four** are `matching-score`, `matching-reasons`,
    `matching-filters` and `matching-sources`, with their rules in
    `matching.css`. In `matching-sources` each logo's own place is its row
    in the list and it starts from its place on the wall, so the last frame
    needs no script. The logos are in a layer above the cards and move with
    the same steps as their rows, because a logo inside its card would fly
    behind the next card.
    **Auto Apply's four** share `auto-apply.css`: `auto-apply-fill` (one
    form a detail at a time, then two quicker), `auto-apply-parallel` (three
    forms fill side by side), `auto-apply-once` (one answer goes to the
    Answer Bank and out to later forms) and `auto-apply-submit` (the student
    presses one form's Submit, then approves WorkIt's card and WorkIt
    presses the other). Each company stands on the hiring system it is on in
    `scraper/boards.csv`. **A picture follows the app's screen when it
    changes**: the queue drew an Application Info tab, and two pictures the
    old underlined tabs, on the day the app dropped both, so tabs are one
    drawing now (`switch-tabs.tsx`). **WorkIt never submits in a picture before the
    student approves**, and Auto-submit is not drawn until its build is
    published. **A word that travels never crosses other words**: what is in
    its way clears first; and a new window slides in solid, never faded, or
    two forms' words stand on each other. WorkIt's cards lie over the forms,
    where the app has them in its own window.
    **The Tracker's four** (`tracker-parts.tsx`, `tracker.css`) show the
    page alone in one browser window, with four columns and no more: with
    Resume as well the user found it cramped. `tracker-asked` follows one
    job from saved to applied, and leaves out the saved job's own page.
    `tracker-list` sorts, groups and moves a column; the rows slide so the
    eye can follow one, where the app's jump. `tracker-interview` adds an
    interview, and draws a beat apart the three things the app does at once
    (the row, the stage, the timeline). `tracker-sent` goes on from it and
    opens the sent resume in a window drawn to the page, where the app's is
    92% of the screen. The last two share one drawing of the application's
    page (`tracker-page.tsx`): given its second, a part shows how it got
    there; without one it is still. **A story starts where the student
    starts, and a dialog opens over the page that shows once it closes**
    (the user, on `tracker-asked`). **Two lines beside them are ahead of the
    app** and wait for the user: "It shows on your calendar" (the Calendar
    is off, `CALENDAR_LIVE`) and "group by stage or company" (Group By has
    no Company). The page's top animation (`updates-visual.tsx`) shows a
    Viewed status, a recruiter's reply and an offer that arrive by
    themselves, which WorkIt does not do either.
    **Job Matching was reviewed the same
    way** (`features/content/matching.ts`): the heading is "Know your fit
    before you apply"; the rows are Every job, scored on your experience
    (a score ring; the score and the ranking in one), See why a job fits,
    or why it does not (ticked lines), Your best match, every time (a
    target: the default saved filter, new) and Every job, in one place
    (buildings: the answer to the problems' scattered jobs). **A body
    starts from the student, not from how the feature works**: the user
    turned down every description that explained bands and reasons, and
    took "Before you spend an evening on an application…". **Auto Apply's**
    heading is "Type your details once. Apply
    in parallel." (the user's words; no count of forms on the site, since
    "five at a time" read as a limit). Its last row says "Submit it
    yourself, or let WorkIt": the desktop app presses Submit on a form the
    student approves (ADR 0006), and the extension never does. Its rows: Skip the retyping (a text box), Applications that
    run side by side (browser windows), Answer a question only once (a
    pencil on a line) and Submit it yourself, or let WorkIt (a click).
    **The Tracker** (`features/content/tracker.ts`), under "The
    spreadsheet that fills itself in": No more updating a spreadsheet
    (arrows in a circle), Sort it, group it, make it yours (a table),
    Never miss an interview (a calendar with a check; WorkIt shows the
    dates and sends no reminder) and See exactly what you sent (a paper
    plane). **Within one section, each row title has its own shape, no
    two end on one word, no two icons share a silhouette, and a verb is
    not repeated across the rows** (the user's catches on Auto Apply:
    two titles ran "noun, past verb ... time" over two box-behind-a-box
    icons, and "filled" stood in three places). **After a run of icon or
    import changes, restart the dev server**: Turbopack kept a compiled
    copy that asked for a removed icon and every page failed with "module
    factory is not available" (2026-11-21). **It plays only while
    someone can watch**: with the section well on screen, the tab shown, and
    no pointer or keyboard focus on the rows. **A click on a row opens it
    and stops the turns** for good, its line full: the reader has taken
    over, and it is the way to stop the motion WCAG 2.2.2 asks for. With
    reduced motion nothing turns and every line is full. **Nothing pins**:
    each section is about 0.9 of a laptop screen. It was a pinned block at
    the screen's middle whose rows the scroll opened, 45svh and then 25svh
    of scroll a row; each product took two to three screens, and the page
    about 18 (the web review, 2026-11-20); it is now about 9.4. **The rows
    keep room for the longest open body** (measured), bottom-aligned, so
    the column keeps one height whichever row is open: grown with each row,
    it shifted by up to 10px. Each row has the deep dive's icon (`icon` in
    `features/types.ts`, required). Below lg the order is heading, box, rows
    (one tree, `display: contents`). A closed row's picture is
    `content-visibility: hidden` once its fade is over, so the browser lays
    out and paints four pictures and not sixteen (2026-12-24).
    `product-accordion.tsx`.
  - **Drifting rows** (`.drift-row`: the logo strip)
    draw their items twice and move by half their width, still with
    reduced motion.
  - **Unmounted, kept** (the user's choice, 2026-11-19): the old hero's
    rolling headline (`hero-title.tsx`; its city is back, redrawn,
    above), "You stay in control" (`control.tsx`, 2026-11-23), the bridge, the pinned tour
    (`product-tour.tsx`), the 3D hiring pipeline (`hiring-pipeline.tsx`),
    the applications route (`applications.tsx`) and the statement
    (`statement.tsx`, archived the same day). Their notes below stay for
    when one returns; to bring one back, mount it through a `hydrateNear`
    line in a client module (`deferred-sections.tsx`, deleted once it held
    none; git history has it) and give it a box, not a screen.
  - **Checking it in the Browser pane**: a hidden pane freezes CSS
    transitions at their start, so the journey's pictures read as empty
    there; check them in a visible browser (Chrome showed them end to end).
- **The page at `/` is the landing page, `app/(landing)/`**, ported from (its layout notes, to the Pricing bullet, describe the home page before
  KAN-923; the scenes they name are unmounted, above)
  the team's Astro marketing site (`WorkIt-Website`, kept outside this repo)
  in place of the old Job Seeker / Hiring chooser. Its components keep the
  site's markup, classes and copy, with two deliberate changes, and read in
  the app's own face (`--font-sans`, Inter, as the site had it), with Plus
  Jakarta Sans on the headlines (below, "Type on the marketing pages");
  Google Sans loads only for the Google sign-in button.
  **Colour and logo:** the site's numbered blue scale became
  `landing-brand-50` to `950` in `globals.css`, the same steps in WorkIt
  violet, so a component copied from the site needs only `brand-N` renamed
  to `landing-brand-N`. Restyling a component during that recolour was
  reverted once: the team wants the site's look unless it asks. **Layout,
  after Calendly's homepage:** every full-width band (hero, grey bands,
  footer) is a rounded panel inset from the window (`PANEL` and
  `PANEL_INSET` in `layout-parts.tsx`, the frame every marketing page
  shares with `CONTAINER` and `SectionHeading`; the group's `layout.tsx`
  renders a Skip to Content link, the header and the footer, and each page
  renders its own `<main id="main">`, the link's target, KAN-580); **the header is the drafting grid's top row**
  (2026-11-21, the user's ask: a floating rounded bar matched none of the
  grid): it spans the window, 4.5rem tall and 4.75rem from sm, clear at
  the page's top and white with a blur and a foot hairline once the page
  scrolls (`floating-header.tsx`); on a page that draws the grid, from lg
  up, the hairline shows at the top too and the grid's rails run through
  the bar with an ink square at each crossing (`.header-line`,
  `.header-marks` in landing.css, switched on by `data-grid`, which
  `floating-header.tsx` sets on the home page's address; **never by
  `.landing:has(...)`**: a `:has()` on the page's root styled the whole
  page again for each piece of HTML that arrived, and blocked a slow phone
  for about 1.2 s, 0.4 s without it, 2026-12-24),
  and the home hero's frame hangs from it (`DraftLines first` draws no
  top line of its own); its menu panels are solid white with a hairline edge
  and a deep shadow, 8px under the foot line (`MENU_PANEL`: translucent
  with a blur, a panel was white on white over the white hero, the
  user's catch, 2026-11-21); a panel's hover fill is one fill that glides
  from item to item (`GlideList` in `menu-glide.tsx`, the user's ask,
  2026-11-21: transform only, placed on the first item with no slide,
  and it follows keyboard focus too); it **slides up out of the
  way while the reader scrolls down and comes back on a scroll up**
  (KAN-923, the user's ask, 2026-11-20: `data-hidden`, `.site-header` in
  landing.css; it always shows in the top 96px, a move must pass 6px
  either way so a trackpad's jitter does not flicker it, and it stays
  while keyboard focus is in it or a menu is open; `:focus-within` kept
  it after any mouse click, so the rule reads `:focus-visible`). And the site's feature
  carousel and grey product placeholder became one pinned product tour
  (`product-tour.tsx`): from lg up it pins to the screen and scrolling steps
  through the four features, each with its own app colour, in the
  pipeline's order (Resumes, Matching, Auto Apply, Updates), set by
  `features` in `feature-data.ts`.
  The Resumes and Matching stops are each one story told a scene at a
  time, not every step at once, on the shared `Story` (`story.tsx`: the
  scene timer, the scene title and the stage). The title is a glass pill
  with the scene's number and its caption; it is not a switcher: the team
  had the step bar of buttons removed (KAN-316), the caption had floated
  as small grey text under it, and a progress line along the pill's foot
  was removed too. A story plays only
  in view, from the start each time (its stage remounts on each return,
  so a scene that plays on mount starts when it is seen), and holds one
  finished scene for reduced motion. All four stops are on it (KAN-316).
  A story is `aria-hidden` and draws no heading (KAN-560): the copy beside it
  says what it shows, and the Auto Apply mock's real h4 broke the page's
  heading order.
  Auto Apply (`auto-apply-visual.tsx`, the stop the team renamed from
  Autofill as the bigger claim): one Greenhouse-style application fills
  field by field (typed, picked, the tailored resume attached, an answer
  drafted from the bank) while the page scrolls to Submit, and the
  student's pointer clicks Submit; then the camera pulls back to 3 × 3,
  5 × 5 and 7 × 7 windows of the queue, filled for the student. The first
  window has no green ring in the grid, and the browser bar's chip carries
  WorkIt's mark in white, not a sparkle (KAN-540). Each far
  window shows its match (`scoreTone`), and the queue leaves out the weak
  fits (under 70), so it reads as the best fits, not as the mass
  copy-paste the statement warns about. **Its copy
  must match what auto apply does** (`autofiller_extension/CLAUDE.md`):
  batch apply fills up to five
  applications at once in background tabs, and never submits: the student
  presses each employer's Submit, so the page never says WorkIt sends or
  applies, and never more than five filling at a time. The team first
  asked for "49 in parallel"; that was reworded to a queue when the run
  was checked (then one tab at a time). Change it if the run changes. Every window is drawn at the
  stage's size and one transform scales the grid; the far windows are big
  type and bars, filled by CSS transitions, and a ring mounts only one
  step before the camera reaches it. A restart fades the old grid out
  before the blank form comes in (`mode="wait"`): together they showed
  through each other. The camera is clipped at the stage,
  which is the close-up window's own size and corners, and the window's
  shadow is drawn on the clip, outside it: a clip 24px wider, to leave the
  shadow room, showed as a pale band over the gradient and under the
  scene title. Updates (`updates-visual.tsx`): the same application
  hears back. Each update drops in as a notification, then lands: the
  card's track moves on (the board's stage colours, Viewed in the stop's
  pink) and the update opens below it. The notification drops into that
  room under the card, and the update comes in once it has risen away:
  dropped over the card, its glass blurred the card's title into a grey
  smear. The Viewed update says only what its notification says ("Stripe
  viewed your application"): "Your resume was opened … by the recruiting
  team, just now" claimed WorkIt sees a recruiter open a file. It replaced a live feed with a
  green "Live" dot, which the team found generic. **One application
  runs through the whole tour** (after Twain's way of carrying one object
  down the page): `followedJob` in `feature-data.ts`, Stripe's Software
  Engineer Intern posting, is the hero's Stripe card, the job Resumes
  tailors to, Matching's top match, the form Auto Apply fills and the
  application Updates follows; change it there and every stop follows. A card
  that flew from the hero's Stripe card into the tour and docked above
  each stop's copy as a tracker of that application (`JobFlight` and
  `TourBaton` in `tour-baton.tsx`) was built and taken out for now: the
  team found it out of place beside the copy. The file stays, not
  mounted; to bring it back, render `JobFlight` in `PinnedTour` with the
  pin's entry progress and a ref on a dock above the copy, and
  `TourBaton` in that dock. Measure both ends of the flight every frame,
  since both move, and leave the copy room on short screens. **The bridge**
  (`bridge.tsx`, between the hero and the tour) is the segue the team
  asked for: from lg up the scroll cues its phases and each plays to its
  end in time (`useSceneTime`, "Scroll cues, time plays", below), from the
  moment it comes up under the hero (so the postings seem to rise out of
  the city) through a pinned stretch, 260vh in all; every posting floats
  while the scene rests (`.bridge-float`), the six that fit until they
  sort (`data-sorted`), so they do not stand out by standing still. Real
  employers' postings flood the screen ("Thousands of internships open
  every season"): the line comes up with the section, and the flood rises
  on a cue of its own once the stage is on screen (played with the line,
  the rise ran below the fold). The six that fit, the six highest scores,
  sort into a grid with their scores while the rest go ("WorkIt finds the
  ones that fit you"); their cards are wider (`FIT_W`), so each title
  shows whole beside its score (at the others' width it read "Software
  Engin…"). One line shows at a time, and only the line on screen takes a
  click or a selection: the three sit in one place, and a drag over the
  visible one selected a hidden one. The six then stack into one under
  the four steps, which light in turn ("And it helps with every step of
  the search": "every step after that" put Matching after the match), and as the
  tour comes up the tour's own tabs take off from those four pills and
  fly into its tab bar (`useTabFlight`, used by `PinnedTour` with the
  pin's entry progress; KAN-368): once the tour has risen to `TAKE_OFF`
  each tab jumps to its pill's place, looking as the pill does (white,
  with its colour ring), and flies to the bar in time, one after another,
  shedding the ring and, but for the first, the white fill; below
  `FLY_BACK` they fly back. The tabs live in the tour's panel, so they
  move with the page as the browser scrolls it (the panel is not clipped,
  its backdrops are, so the tabs can start above it). Two earlier
  versions placed copies on a fixed layer by script on every scroll:
  between the two ends through an ease, they sank past the rising bar and
  came back up with it; held still and then carried by the bar, they
  bunched with their rings touching over the panel's edge. Both trailed
  the page by a frame once the wheel went native, which read as a glitch.
  A flight runs once each way, and only the latest one settles: started
  again on each scroll step, an older run's end settled the tabs mid
  flight. The flight marks `<html>` with `data-tab-flight` (idle, flying,
  landed); landing.css hides the bar until the tabs take off and the
  bridge's pills once they have, so each pill is drawn once, and keeps
  the bar bare (no fill, no ring) while they fly; with no flight the
  attribute is absent and the tabs show. With reduced motion it is a still block, no pin.
  **Below lg it is its own scene, `ScrolledBridge`** (KAN-368): the same
  three lines, one at a time, over a 330px stage on a short pin (150svh),
  the scroll cueing each phase through `useScrollCue` (`scene-time.ts`):
  eight postings strewn two to a band, tilted and a touch smaller or
  larger (`SCATTER`), the three that fit sorting into a centred column
  with their scores by the company, then the four steps lighting. Every
  card is one size and placed so none covers another's text at 320 to
  430px: twelve cards in three columns, the fit ones wider, buried each
  other, and two even columns read as a table. Unpinned, the 520px section
  left the screen before its last phase; a timed loop played whether or
  not the reader scrolled, which the team rejected. The scene's pin needs
  538px of height under the header, so a phone on its side gets the still
  block (`SHORT_QUERY`, KAN-540): pinned, its line sat behind the header.
  The four steps run two and two, then one row from 35rem (`STEP_PILLS`):
  in the 384px stage they wrapped three and one. The four tabs' labels, icons and colours are one list,
  `TOUR_TABS` in `tour-tabs.ts`, a plain module that both the tour and the
  bridge import: a server page cannot pass icon components to a client
  one as props. **Keep every scroll-linked range inside 0 to 1**: motion
  hands scroll-linked opacity and filters to the browser's own animations,
  which throw on a keyframe offset past 1 ("Offsets must be null or in the
  range [0,1]"), and a bridge caption's range ending at 1.01 crashed the
  whole page. The Browser pane's console keeps messages across reloads and
  merges repeats, so an old error looks current: before chasing one,
  check that the chunk in its stack is in this build's
  `.next/static/chunks`. Resumes (`resume-visual.tsx`): loose
  experience-bank entries gather into
  one pile, the resume writes itself in Jake's look,
  then a job posting arrives and the same page is tailored to it: mock AI
  suggestions (Keep, Cut, Rewrite, Add) appear in the gutters beside the
  lines they change, each marked with `SparkleIcon`, and apply on the page
  as a highlight, a red strike or a green insertion while the match
  climbs. While the page writes itself, the status above it is a loader
  card the shape of the job card that replaces it (the team found a
  pulsing dot and a line of text too plain): a spinning ring round the
  page icon, the section being written and a percentage, then a green
  "Resume ready"; a bar along its foot said the percentage twice, so the
  team had it taken out (KAN-540). It keeps time from the page's own
  line count (`FIRST_LINE`, `LINE_STEP`, `LINE_FOR`), so it ends as the
  last line lands; a line added to the page needs no change there. The
  page sizes to its content; fixed to the stage's height it
  squeezed its last lines. A step where the student picked one of three
  templates went on 2026-12-24: the app has one layout. **A resume drawn on
  the site is set in the app's own Latin Modern** (`RESUME_FACE` in
  `resume-face.ts`, from the editor's font files): the stack that named it
  loaded nothing, so visitors saw Georgia. Matching
  (`matching-visual.tsx`) follows the real score
  (`backend/app/services/matching/scoring.py`): the same student's bank is
  read into a profile, five postings are scanned for the student's skills,
  each is scored, and the top one shows its four factors (Meaning, Skills,
  Title, Experience) as bars with no numbers, since the weights are still
  guesses in the code; then the cards sort into Best Match order, the
  Jobs page's own name for it. The weak fits keep full strength once
  ranked (faded to 0.55, their 10px lines fell to 2.2:1; their scores and
  the order say they fit less), and the profile's first scene plays again
  on each loop (a `key` per reading: the board stays mounted, and from the
  second loop that scene held still). Each reading appears in the middle
  of the stage, in place: with no starting pose the card flew in from the
  stage's top left corner each time, which the team found odd. The card
  lists the bank's experiences (`profile.experiences`, the Resumes stop's
  entries), each with an icon for the job, not bare "Past titles", and its
  "Read from your experience bank" pill stays on one line (wrapped, it
  broke into two pills). Its postings name real employers, like the
  hero's cards; so do the Autofill and Updates stops, which take their
  companies from the applications board
  (`board-data.ts`), each logo a favicon tile (`favicon-logo.tsx`). Scores
  on the hero, the board and both stories are green, amber or red through
  `scoreTone` (`score-tone.ts`). Below lg the
  stops are one row that swipes sideways, a stop at a time, with a 44px
  dot per stop under it (`StackedTour`, KAN-368), because a pinned card
  with the resume animation does not fit a phone: stacked, they took
  3,290px of a 390px phone. Each stop fills the row, with no next stop
  peeking in, which the team found a distraction (KAN-540); the gap stays
  at least the row's padding, or a sliver shows. A story's root is
  `shrink-0`: as `Fit`'s flex child it shrank to its title's 380px, so
  `Fit` scaled it too little and its 520px scenes were cut at the panel
  (the Auto Apply window, the Matching card). Where `Fit` draws a story
  smaller, its scene title grows back by as much, up to the stage's width
  (`FitScale`, story.tsx), so the line that tells the scene reads at about
  12px on a phone; the scene's own details stay small. The site's placeholder benefit grid and three steps became the
  hiring-systems section (below). A "How it works" deck of four step
  cards (Find, Apply, Track, Hear back) that flipped in turn after the
  applications section was removed on 2026-10-22, at the user's ask: it
  told the tour's four steps a third time, after the reader had seen
  each one, and made the page about 15% longer. It had carried the page's
  only "Coming soon" mark for employer replies, so the tour's Updates stop
  and the tracker's Interview and Job Offers steps now carry their own
  (`SoonChip` in `layout-parts.tsx`, from `soon` on the feature or the
  stage): the tracker stores no employer replies. **The statement**
  (`statement.tsx`, between the hiring-systems section and the applications
  section) is the real words as art (KAN-540, "slop to specific"): one white
  card for one posting (`followedJob`) shows three things a student sends
  blind, one at a time, in large type. A generic line writes itself, the
  phrases that sink it are marked and say why (red chips under it), then it
  rewrites itself word by word into a specific line, whose facts are marked in
  violet, with where it came from under it. The three are a resume line (its
  rewrite is the Tailor scene's own), a written answer and a cover letter, each
  a thing WorkIt's tailoring or the extension's drafted answers really produce.
  Beside the card, one caption shows at a time, its words coming into focus as
  they are read: the problem under its gate's red chip while the generic line is
  up, then, as the line is rewritten, why the fix helps under WorkIt's chip (`fix`
  on the beat). The problem left beside the fixed line read as a complaint about
  the fix, which the team found confusing. Then the same place holds `<FollowedCard />` with
  three green checks, beside WorkIt's closing line. It replaced a screening
  panel that crumpled each page into a paper ball thrown into a metal
  wastebasket, the page's only realistic illustration, whose art style the team
  disliked. An earlier scene's gates, glass bin and rubber stamps were found
  "AI slop"; a bar per beat over the caption read as the scroll's progress; and
  four captions at once were too much text. It plays on its own like a carousel
  that loops (`useStoryLoop`): once on screen the beats follow one another in
  time, the finale holds, then it fades, resets and starts again, pausing off
  screen and in a hidden tab. The scroll plays no part, the section is a
  screen-high panel, not pinned: cued by the scroll, it stopped whenever the
  reader did, which the team found broken. **Pace** (`RATE`, about eleven
  seconds a beat): each phase ends before the next begins and the line holds
  once it is done, since at six seconds the marks, the caption and the new line
  were still arriving as the beat moved on and the team could not read them.
  The whole story is about 45 seconds. **"Slop" is one flowing gradient**
  (`.slop-word`): the headline's word and the marked phrases share it, so the
  word and what it means read as one thing. They are real text, so they sit
  flush with the words beside them; the headline's word was an SVG drawing with
  goo, a glow and sparkles (KAN-368), which had its own weight and box. The
  tile is in em and ends on the colour it starts with, so a short word shows the
  same stretch as a long one and the loop has no seam. Each word starts the
  flow a little later, so the colour runs along a phrase. A marked word
  crossfades from its grey copy to the gradient copy, since a gradient's
  clipped text shows anything under it. The headline runs one line across the
  top from lg up; it was "Stop sending slop applications.", a second "Stop"
  right after the hero's tagline. All three lines sit in one grid cell, so the
  card stands still and takes the tallest line's room; the same goes for the
  captions. It needs no `Fit`, so a phone gets the type at full size, in one
  column, where the old scene was a 58% miniature. The moving card is hidden
  from screen readers, and the caption column reads its lines. With reduced
  motion it is a still list, each generic line struck through over its
  replacement. The chips are label-sized, each gate's mark on a white disc,
  and the marks move (`GateIcon`, `.gate-*` in landing.css), since the team found
  small chips with still icons hard to notice; the finale's chip is "With" and
  WorkIt's own logo, its figure's head hopping now and then (`.workit-hop`). They
  rest while the section is off screen (`data-paused`) and with reduced motion.
  The lines, reasons and captions are product copy: the gates' are hedged
  ("often", "look like"), since they describe the market, and the last one's
  claims follow the rules above, never a promise to pass an ATS. The site's closing "Be first in line" banner is
  removed for now. **The applications section** ("Every application, from
  saved to signed.", KAN-316, KAN-540) is one card, four states
  (`applications.tsx`, "The home page's lower half", below): one large
  application moves through Saved, Applied, Interview and Job Offers beside a
  slim rail, each stage's line from `stages` in `board-data.ts`. Its copy
  says what the tracker keeps today: one list, each job's match score and the
  resume each application went out with. A board, a next step and a deadline
  per card, and a follow-up day are not built, so no line or card promises
  them, and Interview and Job Offers say "Coming soon". Its heading is centred
  over the card, and the FAQ after it holds its heading on the left while the
  questions pass on the right (lg up), so neighbouring sections open
  differently (KAN-368). Its eyebrow is the
  feature's name, "Application tracker": "For applicants" said nothing
  once the whole site was for applicants. A tilted board of glass cards over
  blobs in the four stages' colours, with a stage list whose glass
  highlight slid from row to row, was here first: the team found the
  board, the card laid over its tilt and the gradient ugly, and had the
  section redrawn on 2026-10-22.
  **The hiring-system list in
  `data.ts` is a claim that WorkIt reads those systems**: it must match
  `scraper/workit_scraper/providers/`'s `PROVIDERS`. Its logos are
  files in `public/hiring-systems/`, each from the company's own site or
  its GitHub organization, square and at least 48px: the Google favicon
  host had only 16-32px copies of BambooHR's and Workday's, which looked
  blurry. A hiring system added to the list needs its file there too.
  **The hiring-systems section** draws the job pipeline
  (`docs/job-pipeline.md`). From lg up it is a ring of logo coins after
  Twain's that lands on an isometric sorting line (`hiring-pipeline.tsx`,
  `sorting-line.tsx`, "The home page's lower half",
  below); the flat stream (`hiring-systems.tsx`) is its still version,
  below lg and with reduced motion, and lends it `JobCard`. In the stream, from lg up, one lane per
  hiring system carries job postings from real employers on that system
  in `scraper/boards.csv` (`streams` in `data.ts`) into WorkIt's mark: a
  senior role is struck through and falls away, an internship or new-grad
  role goes in and comes out as a glossy card on the Jobs page side,
  the newest on top. Below lg it runs top to bottom in two or three
  columns. The lines under the mark are pipeline steps, so each is a
  claim. The team dropped the two cards that sat under it (Autofill for
  Chrome, Scout): their feature pages cover them. On the sorting line the
  Jobs page cards keep at least 316px, which shows every title whole
  (KAN-540). One clock (a motion
  value, in seconds) drives every chip and moves only in view and in a
  visible tab; with reduced motion it stays at `STILL_AT`, the one still
  frame. A lane's chips are evenly spaced slots, and each takes the lane's
  next posting every lap; a lane too short for two (below about 1200px)
  carries one, since two overlapped at 1024px. Below lg the columns run at
  one speed and their chips take turns across the columns, three a column,
  two columns below a 640px stream and three from it: at different speeds,
  five chips a column drifted into each other and overlapped in most
  frames on a phone, and three narrower columns met where they converge.
  A chip scales about its leading point (`origin-top-left`), so a kept one
  shrinks into the mark. `STILL_AT` was picked by simulating every width
  below lg: no chip is mid-fall or overlapping, a role is struck, and the
  first card comes out within two seconds; re-check it after changing
  lanes, speeds or postings. When a kept posting's card is already shown, the next one not
  shown comes out instead: with the same few postings going round, the
  list once sat unchanged for 15 seconds. A chip keeps its lap in a ref as
  well as state: `useTransform` sets its value again while the chip
  renders, and a listener that set state from the old lap looped ("Too
  many re-renders"). While the Browser pane is hidden it draws no frames,
  so neither `requestAnimationFrame` nor `ResizeObserver` runs and the
  stream stands still; each screenshot draws one frame (about 40ms of the
  clock), so check it with screenshots and script reads, not by waiting.
  **The hero's tagline** is "Stop ___ by hand." (`hero` in `data.ts`,
  `hero-title.tsx`), after Twain's swapping word. The team wanted one hard
  line that names the pain and the whole pipeline with matching and auto
  apply first; earlier taglines ("Tailored. Matched. Applied. Tracked.",
  "Applying to jobs shouldn't feel like a second job") each missed part of
  that. The blank loops through the pipeline in the tour's order
  (rewriting resumes, searching for jobs, filling out applications,
  tracking applications), starting on filling out applications, each
  phrase held 3.2 s (`HOLD`), and pauses off screen and in a hidden tab.
  It walked the pipeline once and rested on filling out applications, so
  that phrase showed twice and the headline then stood still, which the
  team disliked; at 2.3 s a phrase read for about a second. It starts on
  the widest phrase, so the job cards, placed against the text a second
  after load, clear every later one. A swap rolls the old
  phrase out letter by letter (tipping back in 3D and lifting, each word
  blurring as one) as the new one rolls up, the two crossing (`AnimatePresence`
  `mode="popLayout"`); "Stop" and the phrase are `layout="position"`, so
  "Stop" glides as the line changes width; a brush stroke redraws under
  each phrase. The first phrase is server-rendered and rises by CSS
  (`.hero-char`), so the headline shows before the script; screen readers
  get the whole sentence once in a hidden line, and the moving copy, which
  carries `data-hero-text` for the job cards' placement, is hidden from
  them. From lg up "Stop filling out applications" must fit one line (the
  h1's clamp size and `--page`). Below lg a phrase wraps between words,
  each line gets its own stroke, placed from the words' measured lines
  (`linesOf`, KAN-540): under the whole box it ran past the text, and under
  the last word alone it left most of the phrase bare. The h1 keeps the
  room of the most lines any phrase takes at that width, centred, so the
  subtitle does not jump on each swap, and "by hand." glides with the
  phrase. Those widths are in rem so they sort with `sm`: in px, a
  `min-[720px]` lost to it and did nothing. A change to the h1's size or the
  phrases means measuring the widths again. `Phrase` shares its ref with
  `useImperativeHandle` and empty deps: rebuilt on each render, the ref was
  empty as `popLayout` read it, so the old phrase stayed in the flow and
  pushed the subtitle down on every swap. The swaps
  pause in a hidden tab, and the hidden sentence for screen readers is not
  selectable (a drag over the headline copied it as well). With reduced
  motion it rests and never swaps.
  The rise and stroke are `animation: none` there: paused at their first
  frame, as an older rule did, the subtitle and buttons stayed invisible.
  The subtitle names the steps and says the student clicks Submit.
  The hero's backdrop is an animated SVG city (`city-model.ts` draws it,
  `hero-city.tsx` renders it after hydration, since server-rendered its path
  data would add hundreds of KB to the page): New York-style towers, six of
  which rise as violet towers with a job tag. Its layers are built in the
  browser's idle time (`requestIdleCallback`, at most 800 ms late; a timer
  on Safari, which has none), never in the hydration task: built there,
  its 5,700 paths made the page's first freeze longer (KAN-540). **The violet towers are solid**
  (KAN-540): faces lit like the buildings' (`gl`, `gr`, `gt`, darker on the
  left), white floor lines and deep violet edges, drawing only the edges and
  floor lines a viewer can see. Drawn as see-through wireframes, 7% filled with
  every edge and floor ring, the buildings behind showed through and their lines
  crossed the towers', which read as an X-ray and looked off to the team. The
  city around them is calmer since: window grids and cross-hatching are a hint
  (`--floor`, `--pier`), the faces a step lighter and the spires softer, so the
  towers stand out from it; the dense grid on every face made the buildings run
  together. A change to the hero's look means retaking `public/og-image.jpg`.
  **It is drawn as layers**
  (`getLayers`, KAN-368): each run of still buildings is one image (an SVG
  document as a blob URL, made once per build), and the pieces that move
  (the six towers and the two pulsing towers) are small inline SVGs
  between them, split where they fall in the draw order, so every building
  in front of a tower stays in front; the ground, streaks and pools are
  one inline SVG under them all. One inline SVG of some 5,700 paths made
  Chrome's per-frame re-layering of the page take 12 to 20ms on an M1
  wherever the city was within reach of the screen (the hero, the bridge,
  the tour), so the main thread was 69 to 99% busy at rest and frames fell
  to 25 to 40 a second; an image is one item to it, and re-layering is now
  0.6ms, the main thread 12 to 24% busy at rest, and a trackpad scroll
  down the page holds 60 frames a second. The buildings' colours and line
  weights are `LOOK` in hero-city.tsx, written into each image (which
  landing.css cannot reach) and into the page for the live layers; keep
  them there. The city shows once its images have loaded
  (`data-ready`), so the towers never stand alone on bare ground. The
  images snap to whole device pixels and inline SVG does not, so a still
  building can sit up to one device pixel from where one inline SVG drew
  it; the towers and ground match exactly. The strip's viewBox starts
  100px above the ground's origin (`STRIP_TOP`): the tallest side towers
  reach there and were once cut flat at the top. The ground grid runs ten
  rows behind the back row of buildings and fades out towards the text, so
  it reads as a plane behind the low centre. Its heights are capped per
  column so nothing reaches the text at its 1600px design scale. The cap
  slopes between the text's steps (`SLOPE`) and towers ease into it
  (`soft`): cut flat at four stepped caps, the skyline stood in terraces
  with sharp corners near the middle; it keeps
  that scale from lg up (cropped at the sides) and shrinks to the panel's
  width below lg, under the text. **Below sm a phone gets its own build**
  (`buildCity({ phone: true })`, KAN-368): twice the panel's width with
  only the middle half shown, about 1.7 times the scale, so it builds that
  half alone, with the skyline's shape across it, no text caps (on a phone
  the city sits under the buttons) and the wireframes moved in from the
  cropped sides, of which only the left side's send up a job card: with
  both sides' cards, one from each side showed at once and they overlapped
  in the middle in half of all frames. page.tsx's spacer grows to match
  (`h-[70cqw]`). Shrunk
  whole to a 390px phone, the city was a 150px strip at 23% scale with
  bare ground in the middle, which read as too small. A change to the hero's text size or the
  buttons' width means re-checking those caps (`ceiling` in
  `city-model.ts`): the buttons once ran wider than the caps assumed and
  towers rose behind them. Its job cards show only where they fit:
  `placeCards` in `hero-city.tsx` measures each one against the panel's
  sides and the text's line boxes (`data-hero-text`, `data-hero-box` in
  `page.tsx`) on every resize, nudging a card inward or skipping it; a
  fixed breakpoint once hid them on every laptop-width window. Measure text
  runs, not elements: a block line's box spans the full width. The cards are
  frosted glass (`.glass-card` in `landing.css`, a `backdrop-filter` over
  the towers; the page's one glass look, shared with the tour's scene
  titles). Their fade runs on the tag's children, never the tag itself:
  an ancestor below full opacity is a backdrop root, so the blur would see
  nothing behind it and snap on only when the fade ended. Two cards on one
  side of the city once stacked on each other: a card now shows for less
  time than the gap between two tags on its side (`city-model.ts`'s
  delays, `hero-city-tag-fade`), so change both together. The cards name
  real employers from `scraper/boards.csv` with intern or new-grad titles,
  the only roles the scraper keeps, and their logos come from the favicon
  host. Their score chips are green, amber or red (`scoreTone` in
  `score-tone.ts`, from the positive, warning and danger tokens): the team
  wanted the hero to show a spread of fits at a glance. In the
  pinned product tour, `Fit` (`fit.tsx`, shared with the feature pages'
  stage) scales a visual to the visual area's height
  and width, up to 1.5x on the feature pages and 1.15x in the tour
  (`TOUR_FIT`: at about 1.3x on a laptop the team found its type too big
  beside the copy; KAN-540), and, in the stacked stops, down to their width
  only, so the 520px-wide stories fit a short laptop screen and fill a
  big one: at 1x they sat small in an area of empty colour, which the team
  flagged. Each story's stage is the height of its tallest scene, no more,
  since spare stage height is what shrinks the scale. `Fit` is a motion
  element, so motion knows its scale: a `layout` move inside a plain
  scaled div (Matching's Best Match sort) started each card from its old
  place times the scale. Under 50rem of window height the tour's padding
  tightens, so the stories keep their design size on a laptop. The visual
  area has more padding over the story than under it, since a story's stage
  keeps its tallest scene's height and at an even 16px each stop read as
  sitting high (KAN-540). The visual area's colour crossfades with the
  panel's, one layer per stop, siblings of the story so its glass still
  blurs them: as one gradient it changed in a single frame. It is the
  feature's flat tint, never the panel's gradient: the same gradient inside
  and out made the white card look hollow (KAN-540). The title pill is
  400px, the width of the longest caption at either size. The scene count
  in each title pill swaps with the
  number and caption. The pinned card
  takes the height left inside the panel's padding (flex, not a height
  worked out from the window's): sized as 100dvh minus the chrome it left
  8px to spare, and the switcher sat on the panel's top edge and the card
  ran into its bottom one. Each
  stop's blur-in ends with `filter: none` (`transitionEnd`): a leftover
  `blur(0px)` drew the stop on a surface of its own, which washed out the
  Auto Apply camera's big layer, and made it a backdrop root, which stops
  the glass blurring. Its
  `AnimatePresence` must not get `initial={false}`, which blocks the first
  animation of every motion element inside it: the old Matching stop's
  rows once sat still at their end value until a tab switch remounted
  them. Violet is
  the towers' alone; keep roofs and spires neutral. It does not use
  `ui/` components, Title Case or the type tokens; those rules are for app
  screens. Rules in `landing.css` that set `display` or a size sit in
  `@layer components`, or they beat a `hidden` or `h-12` utility on the
  same element. Its animations use `motion`
  (`motion/react`), which only this route imports; the feature animations
  expect the tour's `MotionConfig reducedMotion="user"` around them. What
  differs from the site, and why: the Applicant / Company switcher is left
  out while the business side is hidden; the nav and footer link to the
  marketing pages (next bullet), not to this page's sections; the
  waitlist form became a sign-up link, since its email went through the
  site's own server; every call to action goes to `/signup`, `/login` or
  `signInWithOAuth`. The testimonial still holds the site's placeholder
  copy, so it is hidden (`testimonial.show` in `data.ts`) until a real,
  approved quote exists: shown, it read as an unfinished site on
  production. Never fill it with an invented quote. The FAQ answers (now on
  the Help Center's page) are product claims, each tied to its source in a
  comment in `data.ts`.
- **The marketing site is the home page, a page per feature, Pricing and
  the Resources pages**, all in `app/(landing)/`, after Linear, Notion and
  Calendly. The home page is the overview. The header reads Features ▾,
  Resources ▾, Pricing (hidden for now, below), Download (once the Mac app has a build, below), Log
  in and Get started (the team renamed Product to Features); its old anchor links (Features, Applications, FAQ) are gone.
  The team first kept two links and turned down a third, Help Center among
  them; on 2026-10-21 it reversed that and added Resources ▾ (MCP docs,
  Help Center, Blog). **Resources ▾ is archived from the header** (the
  user's call, 2026-11-20: `RESOURCES_IN_NAV` in `resources/catalog.ts`,
  false), in the bar and the phone menu, since none of its pages exists;
  the routes stay (the footer's Resources column went on 2026-11-23). Still turned down:
  Integrations (too small for a page), a public job list (no postings
  shown signed out), What's New and For Career Centers.
  **The Resources list is `resources/catalog.ts`**: each item's name, link,
  icon and menu line, in menu order. The Resources menu and the phone menu
  read it. Help Center and Blog have no page yet,
  so each carries `soon`: the menus mark it Soon, and its route
  (`help-center/`, `blog/`) renders `ComingSoonPage`
  (`resources/coming-soon.tsx`) with the item's copy, kept out of search
  results. MCP docs has its page (`docs/mcp/`, KAN-383); each line of it is
  a claim about the connector (`backend/CLAUDE.md`, "The connector"). A
  real page replaces the route file and the item drops `soon`.
  The Help Center is `/help-center` because `/help` is the signed-in app's
  Help page (`app/(seeker)/help/`): a second `/help` in this group stops
  every page with "two parallel pages that resolve to the same path".
  **The feature list is `features/catalog.ts`**: each feature page's slug,
  name, icon, mark and colour, in menu order. **A feature's mark is its
  own** (`features/feature-marks.tsx`, KAN-923): a small piece of its real
  screen on a squircle in its colour, after Calendly's product icons, in
  place of a generic glyph on a solid tile, which the user found generic.
  `FeatureIcon` draws the mark where a feature has one (24px or 36px) and
  the glyph tile otherwise (the Resources menu; Scout). A new mark stays
  one colour family from the feature's token and legible at 24px; the
  marks and why each reads are in `docs/marketing-design-system.md`. The Features menu, the phone menu,
  the footer's Features column, each page's related-feature cards and the
  tour's "Learn more" links (each stop's only link: the team dropped the
  "Try it free" beside it, since the header and hero already ask for the
  sign-up) all read it, and the tour's stops take their
  colours from it, so a feature wears one colour and one mark
  (`FeatureIcon`) everywhere. Tracker shows the tour's Updates animation
  in its pink; Scout had no stop, so it took amber, the one app colour
  left free. **One template, one content file per feature**:
  `features/[slug]/page.tsx` is the route (`generateStaticParams` lists
  the slugs the site shows, `featurePages`, and the page's `notFound()` makes any other a 404; the
  metadata comes from each content file). **Never set `dynamicParams = false`
  on a prerendered dynamic segment here** (KAN-368): an unlisted value then
  matches no route and falls through to a catch-all. **Every address no page
  has is the 404 through `(landing)/[...catchAll]/page.tsx`** (2026-12-24),
  signed in or not, between the marketing header and footer: without it the
  seeker `@modal/[...catchAll]` took them all, and `/features` or a mistyped
  address sent a signed-out visitor to `/login`; and `features/feature-page.tsx`
  draws every one: hero, the animation shown large, three or four deep
  dives, How it works, the other features, an FAQ and a closing call to
  action. Auto Apply's page alone adds `onDesktop` after the deep dives
  (KAN-1126, 2026-12-21): the Mac app's Queue scene under a heading and
  a line that name the desktop app, whose claims are the app's, not the
  extension's, and a link to `/download` that says Coming soon while
  `DESKTOP_DOWNLOAD_URL` is null. Each page's copy and visuals live in its own
  `features/content/<slug>.ts` (the shape is `features/types.ts`), so
  writing one page never touches another's file; all five exist, and
  `content/index.ts`, which maps them, is never edited per page. A content
  file's `line` is also the Features menu's line under the name. Its copy
  is a product claim like the FAQ's, checked against the app and tied to
  its sources in the file's top comment (KAN-579): auto apply fills up to
  five applications at once, each in its own tab, attaches the default
  resume and writes no answer to a new written question, and the student
  clicks Submit on each, so no page says WorkIt submits, sends or
  applies. **Scout is off the site** (the user's call, 2026-11-19,
  KAN-923, reversing the 2026-11-07 choice to keep it): Ask Scout is
  hidden and Fill With Scout is off in the app (`FILL_WITH_SCOUT_LIVE`,
  KAN-732), so the site showed a feature that does not work. `HIDDEN` in
  `features/catalog.ts` drops it from `featurePages`: no menu item, footer
  link or related card, `/features/scout` is a 404, and the pricing table
  and the Resumes page's FAQ no longer name it. Its content file and
  animations stay, unmounted; to bring it back, take its slug out of
  `HIDDEN` and restore the pricing row (its limits were 3, 50 and 150 a
  day, Free's being `ai_scout_cap`). Its page is about Fill With Scout;
  bring the job questions back to it when `ASK_SCOUT_LIVE` turns on.
  **A content file imports its animation from
  `features/animations.tsx`, never the animation itself**: each there is
  a `next/dynamic` wrapper, server-rendered as before, whose chunk only
  the page that shows it loads. A client component a server file imports
  joins the browser bundle of every route that imports that file, and the
  header reads every content file for its menu lines: imported directly,
  all four tour visuals and motion loaded on every marketing page
  (`/privacy` loaded 340 KB compressed of JavaScript, the same as a
  feature page), and each feature page carried the ones it does not show.
  A new animation joins `animations.tsx` the same way. **Its
  first render never reads reduced motion**: the server cannot know it, so
  the heroes that drew their rest scene at once failed hydration for every
  visitor with that setting (fixed 2026-12-24); `useMounted` first, or an
  effect. The template wraps
  it in `FeatureMotion` (`MotionConfig reducedMotion="user"`) and `Fit`.
  **A page never ships a placeholder** (KAN-579, design audit marketing
  H1: empty icon tiles read as an unfinished site): `animation` and every
  deep dive's `visual` are required in `types.ts`. A deep dive's visual is
  a scene that fills its panel, plays as it arrives and loops
  (`fills: true`, `PlayedStage`; the home page's product sections above);
  or, on Scout's page alone, a still scene, one piece of the real
  app drawn with the tour's student and employers (`feature-data.ts`) at
  400 × 300 (`Vignette` in `visuals/parts.tsx`), which `DeepDiveStage`
  scales to its 4:3 panel with `Fit`. The scenes are server components,
  so they ship no script; one that needs the browser goes through
  `animations.tsx` too. Each is `aria-hidden` and draws no
  heading, button or link. A scene is `shrink-0`: as a flex item it
  otherwise shrank to its content's width on a phone before `Fit` scaled
  it, and its text was cut off. Scout's hero (`visuals/scout-animation.tsx`)
  plays its exchange once and holds, so it needs no pause control. **A
  hero has one call to action** (KAN-1126, the user's pick, 2026-12-24):
  `GetStartedButton` (`get-started-button.tsx`, shared with the home hero),
  Get started for free to /signup, or Open WorkIt for a signed-in student.
  The heroes held the Google and LinkedIn pair and its email link; when the
  Mac app launched, its button joined the home hero's row, so with the
  header's two a visitor met four ways to sign up and two to download, all
  in one grey, and none read as the main one. Of ten consumer sites looked
  at, none had more than two hero buttons and none put a download beside a
  sign-up. **Never add a second button to a hero, or a line under it**:
  another offer is a header link, as Download is (the home hero's quiet
  Also available for Mac went the same day, the user's call). The closing call to action is `ClosingCta` (`closing-cta.tsx`,
  shared with the home page; its own file so the client scenes that import
  `layout-parts.tsx` do not pull the sign-up's server action in), which
  keeps Google's button: `SocialSignUpButton` (`social-sign-up.tsx`; its form is
  `oauth-form.tsx`, disabled and "Opening Google…" while the action runs,
  so a second click cannot post again, and a failure lands on `/login`,
  which says so in words: KAN-581). The
  FAQ is `FaqList` (`faq-list.tsx`), a native `<details>` whose answer
  unrolls and fades in CSS alone (`.faq-item`, landing.css). **An answer
  that differs between the desktop app and the browser is a `SplitAnswer`**,
  a named line for each (the user's copy review, 2026-12-24), and who
  presses Submit is answered once, `WHO_SUBMITS`
  (`lib/auto-apply-desktop.ts`). **Google's sign-up button always has
  "Or sign up with email" under it** (`EmailSignUpLink`, to /signup), and
  below sm the header shows a short "Get started" beside the menu button
  (KAN-368): with only Google and LinkedIn then, a student with neither found
  the way in only inside the phone menu. **Tap targets reach 32 to 48px
  without changing the look**: an FAQ row's padding is its summary's, so
  the whole row opens it (on the `<details>` only a 28px strip did), and
  the footer links, the tour's "Learn more" and the email link widen
  their tap with an `::after` (18 to 23px boxes before). Below sm the
  header's logo link, Get started, the menu's open and close buttons and
  the social sign-up buttons are 44px tall (KAN-580; 32 to 40px before);
  from sm up the social pair keeps 40px.
  **The header menus** (`NavMenu` in `nav-menu.tsx`, both Features and
  Resources) are disclosures with `aria-expanded`, not ARIA menus, since
  their items are links: a mouse hover opens one, a click pins it, Esc
  closes it and returns focus, and tabbing out, a click outside, a link
  inside or a route change closes it. `NavMenuGroup` holds which one is
  open, so only one shows: a hover on the other trigger moves to it, and
  with a state per menu a pinned panel stayed open under the other's.
  `header.tsx` draws both panels on the server and passes them in, so the
  content files never reach the browser; both draw their items with
  `MenuLink` (`FeatureIcon`, name, line), and the Resources tile is one
  neutral colour, never a feature's. Features, Resources and Pricing
  share one box, `NAV_ITEM` in `layout-parts.tsx`: Pricing as a bare
  inline link sat 1px lower, its 14px text on the list item's 16px
  baseline. The Features panel has no foot row since 2026-11-23: it
  linked to the home page's hiring-systems section, which went. **The bar's white fill
  is a layer behind the nav, not the nav's parent**: with `backdrop-blur`
  on an ancestor, that ancestor is the panel's backdrop root, and the
  panel's own blur would see nothing behind it. The phone menu is the
  native popover in `mobile-menu.tsx`, which also closes when one of its
  links is followed: the header stays mounted from page to page, so an
  open popover would sit over the next page. Each header menu is one
  expandable group in it (`MobileGroup`, a native `<details>`). The
  footer has three link columns (the user's call, 2026-11-23): Features,
  from the catalog, then `site.footer`'s Product (Pricing while it is
  shown, Download) and
  Legal. Resources went (no page exists), and so did Account (Log in and
  Sign up are in the header and the get started section) and Product's
  Overview, a second link home beside the logo. A footer link is a page
  the visitor cannot reach from where they stand, never a repeat.
- **The desktop app is offered for Mac and Windows** (KAN-1154,
  2026-12-23): `/download` draws a button for each system. The Windows
  one links to the Setup since its first publish (2026-12-25,
  `WINDOWS_DOWNLOAD_URL` in `lib/auto-apply-desktop.ts`, which each run of
  `publish-app.yml` points at its newest build); set it to null to say
  coming soon again. The line under the buttons says Windows 11, the one
  version the team ran the app on. A signed-in page
  or a legal page for both systems says "the WorkIt app" (Application
  Info, Settings, the Connect page, Privacy, Terms), and the marketing
  pages say "the desktop app"; no page for both says "WorkIt for Mac".
  `docs/screens.md`, "The desktop app on the website", has the rest; the
  next bullet is the Mac's history.
- **The Mac app's offers wait for its build** (KAN-922).
  `DESKTOP_DOWNLOAD_URL` in `lib/auto-apply-desktop.ts` is the DMG's
  address, null until W8 of `../docs/desktop_application_auto_apply.md`
  published one; setting it was the launch, and the only change it
  needed. **It is set since 2026-12-22** (KAN-1045), after the first
  notarized build, to `https://downloads.workitjobs.ai/WorkIt-Auto-Apply.dmg`,
  which each run of `publish-app.yml` points at its newest build: a
  release needs no change here. Set it back to null only to take the app
  off the site. While it is null, nothing offers a file that does not exist: /login's
  download button is hidden. **`/download` and the header's Download link
  are public before the build** (the user's call, 2026-11-19; the page
  was a 404), and read as the launch page before the build too (the
  user's call, 2026-12-21): the headline is Download WorkIt and the hero's
  two buttons are the Mac's and Windows'. A system with no build has a grey
  button that says it is coming soon, with no link (Windows until
  2026-12-25). Once set, the Mac's is a link to the file, so
  the app is easy to find: a header link,
  /login's Download desktop app button and a public `/download` page.
  A page gives no limit on who may download: a public link reaches
  anyone, so a tester list for the beta, if one is needed, belongs at the
  app's sign-in. **The marketing site offers the desktop app, never the
  Chrome extension, as the download** (the user's call, 2026-12-24): Add to
  Chrome beside it read as a third version of WorkIt, and WorkIt would
  rather a student use the app. The browser is the other column of a
  comparison, and under it the extension has one section of its own
  (`/download#browser`, the user's ask the same day), whose Add to Chrome
  opens the Chrome Web Store; what it claims must hold for the version the
  store serves. The extension is also offered in onboarding and on the
  signed-in Auto Apply page. **`/download` is the one download page,
  and it sells the app** (KAN-1126, the user's calls, 2026-12-21):
  the signed-in Desktop App tab, a second download page, is deleted and
  its addresses forward here, and how Auto Apply works is the feature
  page's (its `onDesktop` Queue scene). It is laid out as claude.com/download,
  with no drawings: its one picture is a screenshot of the app's real
  window, and Apple's and Windows' marks are on their buttons; its layout,
  its rules and what it replaced are in `docs/screens.md`, "The desktop app
  on the website". It follows the
  marketing design system (`TYPE`, no label above a heading,
  a `.surface-card`, a download in `.primary-btn`'s solid violet); it is a page of its own, not a
  sixth feature page, since it sells a download, not a feature. To see
  it before launch, set the constant to any address locally and put it
  back.
- **The Pricing page, `app/(landing)/pricing/`, shows the team's plans.**
  **It is hidden for now** (KAN-1044, the user's call, 2026-12-08):
  `PRICING_LIVE` in `pricing/live.ts` is false, so no header, phone menu
  or footer link leads to it, and `next.config.ts` sends `/pricing` to the
  home page. The redirect is not permanent, since a browser keeps a
  permanent one and would skip the page once it is back. The page and its
  data stay as they are; set the constant to true to bring all of it back.
  The notes below describe the page as it draws. Every plan, price, daily limit, feature row and billing answer lives in
  its `data.ts`; the page holds layout only. The team picked Free, Plus
  ($15) and Pro ($29) a month, or 20% less on a 3-month term (a job search
  lasts one recruiting season, so there is no yearly term), on 2026-10-21,
  at about half of Simplify+'s and Jobright Turbo's price, and had the page
  show them plainly: no "Prices are not final" or "Not on sale yet" note,
  which an earlier version had. WorkIt has no billing yet, so every account
  is on Free; while `PAID_PLANS_ON_SALE` is false each paid plan's button
  leads to the free sign-up and says so ("Start free, then Plus"; "Get Plus"
  would sell a plan nobody can buy, and one "Get started for free" on every
  plan read as the same plan three times). Set it to true only once billing
  ships and the API enforces the paid limits. Every limit is a claim: Free's
  Tailor limit is the API's cap today (`ai_tailor_cap` in
  `backend/app/config.py`), so change both together (Scout has no row while
  it is off the site); a Tailor use is one Tailor run or the first keyword
  check against a job posting WorkIt has not read; no answer says Auto Apply
  attaches a resume, since the extension's upload is unverified live;
  employer replies stay "Coming soon" until they are built, whatever the
  home page's tour shows. **Layout, after Jobright's pricing page:** one
  board (`PlanBoard`). From xl up a glass panel holds the intro, the switch
  and the paid plans heading their columns, Free has its own grey panel on
  the right, and each feature runs across as a row, a CSS subgrid so its
  cells line up under the plans. The panels and Plus's column strip are
  absolutely placed grid children: with no row set they span the grid's full
  height, and they take no cell from auto-placement, which would push the
  rows below the grid. Below xl the same markup stacks, the plans as a row
  of three from md, then a box per plan under each feature; the 14rem plan
  columns need xl's width. The board replaced three cards with lists and a
  separate comparison table, which the team found boring. Colour follows the
  tiers: Plus, the recommended plan, is filled violet with a straight
  "Popular" pill centred on its top edge, so no plan may take
  `overflow-hidden`. The team had a tilted "Recommended" badge made
  straight and renamed on 2026-10-22; "Popular" is a claim no sale backs
  yet (every account is on Free), so revisit it if it must be literal. Pro is white with violet pills; Free, the basic tier,
  is grey (`canvas`, grey checks, a plain white button), since violet on
  Free read as a paid plan. The hero's blobs are violet only and the same on
  both sides: a magenta blob once showed through the glass as pink. The team
  turned down soft circles on Plus (they read as a sun), silk ribbons,
  patterned card tops (dots, tiles, crosses), and a tile grid with rings
  behind the heading; keep the plans plain. Two cascade traps: `.glass-card`
  and `.landing :focus-visible` are unlayered, so they beat any Tailwind
  utility; a ring on a glass card loses to its box-shadow (use an outline),
  and a focus colour needs `!`. The Monthly / 3 months switch is two native
  radios, and the prices read the checked one with `group-has-[...]`, so the
  page ships no script for it. **It opens with motion** (`.price-*` in
  landing.css), all CSS animations of `opacity` and `transform` from the
  server's HTML, so they play before the script loads and end on the page
  as drawn: the hero rises in (`.hero-rise`), the board's panels settle,
  Plus's strip grows down, the plan cards rise one after another (`--d`),
  the Popular pill pops on and a light sweeps once across Plus (clipped by
  its own layer, since the card may not clip). A switched price rolls in
  and the old price's strike draws, with no script: a CSS animation starts
  again each time its element is shown, so each price is an inline block
  (a transform does nothing to an inline box). Each feature row rises in,
  its feature and then each plan's cell, with its check popping; on load
  the rows follow the cards, and from lg up a row still below the screen
  waits and rises as it arrives (`RowArrival`, `data-row`). Nothing above
  the glass fades: the panels fade on themselves. The FAQ is the shared
  `FaqList` in a `FocusIn`, as on the home page, and the closing band's
  headline, line and button rise in a `FocusIn`. Still with reduced
  motion.
- **The home page's lower half before KAN-923** (after the tour: hiring systems, the
  statement, the applications section, the FAQ, the closing call to
  action and the footer; the testimonial is hidden) reads as one story, like the hero, bridge and tour
  above it. **One object is carried down the page**: the application the
  tour followed (`followedJob`), drawn as a tracker card by `FollowedCard`
  (`thread.tsx`). The statement's finale reads it, and the applications
  section takes it from there, drawn large, to the offer, where its trip
  ends. It shows only what the tracker keeps: a next step and a deadline were
  drawn on it, and neither is built. A `Flight` once carried it from the
  statement's last frame on down the page: it went when the statement came to
  loop on its own, since its finale was rarely on screen as the reader moved
  on, and the card flew out of nowhere. **The applications section**
  (`applications.tsx`, KAN-540) is one card, four states, picked over a depth
  stack, a bento board and an isometric tower. It replaced a route where a small
  card rode a line through four stops over piles of logos that flew from one
  stop to the next, with a caption beside the card and dashed slots ahead: the
  team wanted something more premium, and the parts all pulled at the eye at
  once. Showing less is the point, so **no logo piles, no counts, no second
  card**. From lg up it pins for 280vh; the scroll cues each move (`CUES`) and
  the move plays in time (`useSceneTime`, about 1.25 s a stage), so the card
  never rests between two states. `stageAt` in `stage-timeline.tsx` glides
  between whole stages, and the card's lift and the rail's fill both read it,
  so they arrive together as the stage lights. The card is one record that
  grows (`FACTS`): a dash until the application reaches a fact, then its value,
  so at the offer it is full, and the status chip and the coloured glow behind
  it change with the stage, one glow layer per stage so the colour crossfades.
  `Burst` keeps its 0.55s delay for the Updates stop; the card passes its own.
  New words come in as the old ones finish going (a delay on the swap):
  `popLayout` ran both at once, and two lines showed through each other. Every
  rail step keeps one height, its line only fading in, so the rail's fill meets
  each node and nothing moves. Under 40rem of window height the subtitle goes
  and the padding tightens, or the eyebrow went under the header. Below lg it
  is not pinned: the states follow one another in time while the card is on
  screen (`LoopingApplications`), the card over the rail on a phone and beside
  it from md. With reduced motion, and before the screen's size is known, it
  is the card at its last state over the full rail.
  **Headings come into
  focus** through `FocusIn` (`focus-in.tsx`): an observer marks the
  wrapper and a CSS transition ends at the element's own `filter: none`.
  A scroll-driven `view()` animation was tried first: under a pin, Chrome
  placed the heading's view timeline hundreds of pixels off and it stayed
  blurred for most of the pinned stretch. The FAQ's list sits in a
  `FocusIn` too, so its rows rise in one after another, in time (`--i`
  on each row); on `view()` each row was scrubbed over its own few pixels
  at the screen's foot and stopped half faded there. Its answers are in
  the body colour (`ink-muted`), its questions `text-lg`: in the meta grey
  at body size the list read faint. The page ends, as every feature page
  does, on a closing call to action (`ClosingCta` on the brand's
  backdrop; its copy is `closing` in `data.ts`, the FAQ's "How do I get
  started?" claim): without it the FAQ ran into the footer and the only
  sign-up buttons were in the hero and the header. **Hiring systems**
  (`hiring-pipeline.tsx`), at the user's request after Twain's ring of
  logo coins, comes right after the tour, before the statement: it is
  where the postings come from, the proof behind the bridge's flood and
  Matching, and it names the systems whose filter is the statement's
  first beat. At the page's end it read as an afterthought, just above
  the FAQ's "Where do the jobs come from?". **It comes in on the
  tour's own panel** (KAN-540): one panel, new content. The tour keeps its
  last stop pinned for `TOUR_COVER_VH` more (`layout-parts.tsx`), and this
  section starts pinned twice that far up the page, unseen, with the tour's
  size and place (`pt-24 pb-6`, or the panels would not line up). Over the
  stretch the tour's tabs and card fade out, this panel fades in over the
  tour's, so the one panel seems to change colour, and the heading and coins
  rise in. It replaced a grey panel sliding up over a tour shrunk to 0.94
  under a dark shade, which the team found muddy, with a hard edge. The
  section lies over the last stop, so it takes no pointer events itself and
  its panel takes them back only once it shows: it swallowed the tour's tab
  clicks. The tour fades as the cover ends: once unpinned it scrolled away
  in the strip above this panel. `#hiring-systems` is a span past the cover,
  since the section's top is still the tour's last stop. The tour reads the
  cover's progress from a box the cover's height at the foot of its pin: a
  box of no height gave the browser's view timeline nothing to measure, it
  stood at its end, and the tour vanished at once. Both read the one
  constant; with reduced motion neither moves. It pins for 120vh past the
  cover in a grey panel: the seven hiring systems come in as thick coins (CSS
  3D: a face, three stacked discs for the edge, a back, under the stage's
  `perspective`; seven discs read the same at every angle but edge-on) and
  keep tumbling in a slowly turning ring beside the heading, on their own
  clock (`useLoopClock`), for as long as the reader rests there: scrubbed by
  the scroll, the ring froze whenever the reader stopped. The clock alone
  turns them, at one steady pace (`ORBIT`, `TUMBLE`), whether or not the page
  moves. The scroll's cue, a third past the cover, sends each coin down onto
  its dock on **the sorting line** (`sorting-line.tsx`, KAN-540, which
  replaced a glass pipe the team found boring): a raised belt on the hero
  city's own axes (`AXES` in `city-model.ts`), so the section reads as part
  of that city, running up to the right from seven docks through WorkIt's
  solid violet gate (see-through, the belt and posts showed through each
  other) to the Jobs page cards. The
  ring's clock stops while the coins fly, so their landing turns, reckoned
  from the ring, hold still. Each coin carries its logo on both faces and
  stands near upright, a few degrees askew: turned with its place on the
  ring, a logo stood on its side or upside down. The paragraph fades as the
  line forms, since the belt climbs into its room, and under 44rem of window
  height the whole heading goes. The line is two SVGs, `LineBack` under the
  parcels and `LineFront` over them, so a parcel rides between the gate's
  posts; the pills sit over both on a layer of their own (a portal), or the
  near post crossed each title. Everything is placed from the stage's size in
  `lineFor`, in (u, d, z): along the belt, across it and up. The docks' pitch,
  the coins' size and the chute's length shrink with the belt, and the first
  dock starts 64px in, or it was cut by the panel's edge. The parcels ride a conveyor of
  evenly spaced places (`SPACING`), each given to the hiring systems in turn
  and shown from that system's dock on, so they never overlap. At the gate a
  parcel's lid takes the verdict: a senior role turns red, is struck through
  and is pushed off down the chute into the bin; a kept one turns violet, rides
  on, and comes out as a `JobCard` at the belt's end, always at the top of the
  list, with the oldest leaving at the foot (KAN-540; sorted by score, a new
  card landed anywhere): sent at the end of its lap, a card came some six
  seconds after its parcel and read as unrelated to it. The belt fills from the docks when the flow first runs (`fresh`): shown
  at once, three postings popped in mid-belt; a return to a running flow fades
  it in. So the fill is quick, the conveyor starts with a place at the last
  dock, and on the first lap each place takes the dock just ahead of it
  (KAN-368). Where a place is compared with the dock it starts on, the test
  allows a pixel (`EPS`): rounding put the first place a hair past on some
  frames and not on others, so it flickered. The flow's clock runs as soon as
  the line has formed (`LINE_IN`'s end), in view and in a visible tab, and
  drives the belt's ribs too. WorkIt's mark is plain glass, with no violet glow
  behind it (the team found it decorative). The steps run on an LED sign by the
  belt (`StatusSign`): a dark board on two posts, skewed to the belt's line,
  the words rolling over with a lamp per step, since a line of small grey text
  under the belt was easy to miss. A card comes at most every
  `CARD_GAP` (2.8 s), so each settles before the next; `JobCard` takes the
  `ref` that `AnimatePresence`'s `popLayout` passes (dropped, a leaving card
  could not pop out and the rest jumped) and animates its position only. The
  copy says "freshest", never the scraper's 3-hour schedule, at the team's ask,
  and the sorting line labels only its end, "Your Jobs page" (the team had
  "Company job boards" taken off it; the flat stream keeps both), in one
  annotation style (`DiagramLabel`: small capitals set wide, in
  the body grey, since the meta grey spaced 0.14em read faint on the tinted
  panels); the team found a bold label with "Always fresh" beside it and a
  "Sorted by Best Match" note cluttered. A pill's level (Intern, New Grad,
  Co-op) stays whole while the role before it is cut short: it is why WorkIt
  keeps the posting, as "Senior" is why it drops one. The testimonial's panel grows into place (`GrowIn`, a
  scale only: a fade or filter on a panel would make it the backdrop root
  of the glass inside; a `transform` string over an offset the browser
  can express, so it runs as a scroll animation, below). The testimonial reads word by word, in
  time, once it is well on screen (`useArrived` in `hooks.ts`), and keeps
  its placeholder copy, hidden for now. The footer,
  on every marketing page, closes on "workit" (the logo's own outline,
  `LOGO_WORD` from `components/logo.tsx`) as a still signature: one SVG
  path in slate at 6% on a light grey panel (`--mk-mist`, as the problems
  band; it was the ink, a blue-black, then a near-black, and stood alone
  as the page's one black block once the rest went light, the user's
  pick, 2026-11-20), its lower letters cut by the
  panel's foot (`WORD_SHOWN` in `footer.tsx`), with nothing moving and no
  script (KAN-923, the user's pick of four directions). It was the word
  filled with rows of job titles that slid in and drifted, which the user
  found an eyesore; that component (`footer-wordmark.tsx`) and its CSS are
  deleted. The tagline above the columns is weight 500, as every heading
  is (it was 600). Its copyright year is `new Date().getFullYear()` read
  on the server, so on a prerendered page it is frozen at build time and
  rolls over with the first deploy after 1 January (KAN-368). It opens on
  `site.tagline`, which is also the home page's title, so it speaks to
  students ("Your job search, without the busywork."): the site's
  two-sided pitch to recruiters went while the business side is hidden.
  **Below lg
  and with reduced motion every one of these is still**: no pin, no
  flight, no heading blur, the finished frame. Exceptions below lg: the
  bridge plays on a short pin, cued by the scroll; the statement loops in
  one column; the tour swipes; and hiring systems falls back to the flat
  stream, which keeps flowing. **Checking these scenes in
  the Browser pane**: a script's `scrollTo` jumps, but a Lenis glide still
  under way (an in-page link's) overrides it, so start from a still page; the pane draws
  frames lazily, so a screenshot after a script scroll often shows an older
  frame and motion values and rects read by script are stale. A real
  wheel scroll (the computer tool's scroll) draws fresh frames; scroll by
  script, then wheel one notch, then look. IntersectionObservers and CSS
  transitions wait for frames too: take a screenshot before reading
  `data-paused` or a transitioned colour. Each screenshot draws one frame,
  so a scene on a clock (the sorting line's flow, the statement's loop, a held
  scroll) moves about 40ms per screenshot: take a batch of small ones to
  move it on.
- **Scroll cues, time plays.** The home page's scenes move on their own
  (since 2026-11-20 nothing on the home page pins, and the product
  sections' rows turn on a timer; the rule holds for any scene that
  returns); the scroll only takes the reader to the next phase. A pinned,
  scrubbed tools collapse, the user's ask, was the one exception for a day
  (2026-11-20), and went with its section's examples. The team disliked
  scenes scrubbed by the scroll, which froze half way through a move
  whenever the reader stopped (a ball in mid-air, the card between two
  stops, the coin ring standing still). So:
  - A scene that tells a short story the reader should see whole (the
    statement) plays it on its own and loops, like a carousel, and is not
    pinned: the scroll plays no part in it.
  - A pinned scene's poses read a timeline from `useSceneTime`
    (`scene-time.ts`): once the scroll reaches a phase's cue, the scene
    plays the whole phase in time and rests at its end; scrolling back
    plays it back. A cue holds until the scroll is 0.02 short of it, so a
    reader resting on its line does not set it going to and fro. Pick a
    cue's `to` where nothing is half done: a scene resting half way
    through a move is the bug this fixes. A label that changes at a
    phase's boundary swaps just after it, never before: the statement's
    beats rest on their boundary, and with the swap before it a resting
    beat showed no caption, title or verdict (`fadeWindow`).
  - A phase that should keep moving while it rests runs its own loop on
    `useLoopClock`, stopped off screen and in a hidden tab
    (`useLoopsHeld`): the coin ring, the sorting line's flow,
    the bridge's floating postings (CSS).
  - A reveal on arrival (the testimonial's words, the headings' and
    Pricing's FAQ's `FocusIn`, the home page's scenes' `Arrive`) plays in time once the
    element is well on screen (`useArrived`), and resets only once it is
    wholly below the screen, with a second observer: one observer that
    reset at the arrival line undid reveals in full view whenever the
    reader scrolled back a little.
  - Still scroll-linked, by design: entrances and exits that track their
    section's position (the tour panel's and `GrowIn`'s scale, the tour
    turning into the hiring-systems panel). The bridge's hand-off to the tour's
    tabs is cued by the scroll and plays in time.
  - Timeline values from `useSceneTime` are animated by script, so their
    transforms run on the main thread while a phase plays and cost
    nothing at rest; the array-range rule below matters for what is
    still scroll-linked.
- **There is no Pause Animations button** (removed at the user's ask,
  KAN-923, 2026-11-19). KAN-580 had put one in the footer and the phone
  menu for WCAG 2.2.2 (a way to pause anything that moves on its own for
  more than five seconds), with its choice kept in localStorage
  (`workit:motion`) as `data-motion="paused"` on `<html>`. The button,
  its state (`motion-toggle.tsx`, `motion-pause.ts`) and landing.css's
  rule that held each CSS loop are deleted, and nothing reads the key, so
  a visitor who had paused is not left paused with no way back. **This
  leaves WCAG 2.2.2 open on the home page**: the hero city's towers, the
  logo strip's drift and the problems hub's browser tabs loop with no
  pause on the page (the product rows turn too, but a click stops those;
  the hub's cards turn and are held only by a pointer or keyboard focus
  on a card, which a touch screen from lg up cannot do; the product
  pictures loop, on the home page while a reader's row is open and
  on the feature pages, since the user asked for it on 2026-12-24); only the operating
  system's reduced motion stills them. Bringing a pause back means
  restoring those two files and the CSS rule from git history.
  - Timed loops still read `useLoopsHeld` (hooks.ts), now a hidden tab
    alone: the tagline, each `Story`, the statement, the coin ring, the
    sorting line's flow, the applications section's loop below lg, and
    the two long scene steps (Resumes' tailoring beats, Auto Apply's
    form, one field at a time). A story holds on its scene while the tab
    is hidden and its hold starts again when it shows. A short move
    already under way, under about 2.5 s, still ends.
  - CSS loops run on, opacity and transform only, and stop with reduced
    motion.
- **The marketing pages run Lenis with the wheel left native**
  (`smooth-scroll.tsx`, mounted by the `(landing)` layout;
  `smoothWheel: false`, as twain.ai runs it, KAN-368): Lenis glides
  in-page links and script scrolls only. Its wheel glide, on until then,
  moved a 300px notch 70 to 100px in the first 50ms, took about 250ms to
  get 90% of the way and drifted on for over half a second after a fast
  scroll, and the team felt it as lag; the native wheel lands at once.
  Do not turn it back on to smooth a scene: a pinned scene that looks
  steppy under a notched mouse wheel is a scene to fix. Touch stays
  native and reduced motion turns Lenis off. It ticks in motion's
  `frame.setup`, before motion reads the scroll; in `frame.update`, as
  Lenis's docs show, every scroll-linked value ran a frame behind and the
  flying card and pills trailed their ends. **It ticks only while it
  glides** (`GlideLenis`: every glide starts in `scrollTo`, and the tick
  stops once `isSmooth` is false). Ticked on every frame, it kept the
  browser drawing a main-thread frame at rest on every marketing page, and
  each of those frames updated every running CSS animation: at the footer,
  with the old wordmark's 29 drifting rows (since removed), the main thread was 96% busy at
  rest on a 4x slower CPU, and under 1% with no frame loop. So nothing on
  these pages runs a frame loop at rest (a `keepAlive` frame, an endless
  `requestAnimationFrame`): a composited CSS animation is free only while
  nothing else asks for frames. A script scroll goes through
  `scrollPageTo` (a native smooth scroll fought the glide), which
  measures the page again first, since Lenis clamps a scroll to the
  height it measured up to 250 ms before; a scroll area inside a page
  needs `data-lenis-prevent` (the phone menu has it). Its CSS is in
  landing.css, not `lenis/dist/lenis.css`, whose `html.lenis { height:
  auto }` undid `h-full` on `<html>`. The pages set no `scroll-behavior:
  smooth`: Lenis glides in-page links, and on `<html>` it animated every
  jump a script made.
- **Each marketing page keeps its place across navigations**
  (`smooth-scroll.tsx`): a link to another page opens it at its top, a
  link with a #section lands on that section under the header, and Back
  and Forward return to where the reader was on that history entry (the
  Navigation API's entry key, or the URL where the API is missing), kept
  in sessionStorage (`workit:landing-scroll`) so a return from another
  site does too. A reload starts at the top, or at the URL's #section,
  where the hero's intro and the pinned scenes start: restoring the
  reader's place on a reload was tried first, and the team found it
  wrong for these pages. The key is not the seeker shell's
  `workit:scroll` ((seeker)/scroll-memory.tsx, which keeps its places in
  another shape): one shared key left each side reading the other's
  data, and the Jobs feed lost its place after a visit here. While these
  pages show,
  `history.scrollRestoration` is "manual", and it is set back on leaving
  them. A place is saved on each scroll, and also as a click lands and as
  the page is left: a scroll's own event waits for the next frame, so a
  link clicked right after a scroll could leave before its place was
  kept. A return is held each frame until the page can reach it and its
  height stands still (a second and a half at most; the reader's own
  scroll ends it), since the home page grows after it mounts: held only
  until the height stood still, a return to its foot stopped 280px short.
  Before this, `scroll-behavior: smooth` animated Next's move to a new
  page's top, so a page showed its foot and scrolled up; Next skips that
  move when the new page's start is already on screen, so a short page
  opened from the footer stayed at its foot; and the browser restored a
  place before the home page had grown, so Back stopped short.
- **On the marketing site, a company job board may be called a "careers
  page"** (2026-11-21). The logo strip's line is "Jobs straight from the
  careers pages of thousands of companies": to a student a "job board"
  is Indeed or LinkedIn, so the repo's term (root `CLAUDE.md`,
  Conventions) could read there as the opposite of what it means.
  **Still open:** the hiring-systems section, the Job Matching rows and
  the FAQ still say "company job boards"; the user has not said whether
  they change too.
- **Sections arrive in the hero's vocabulary: drawn lines and pieces that
  come out from behind an edge, never a fade** (2026-11-21, the user's
  ask for transitions between the sections). **Every drafting frame draws
  itself as it arrives** (`DraftLines`, now a client component for one
  observer: `.draft[data-arrived]` in landing.css): the top line grows
  from the centre, the side lines draw down, the foot line grows, and
  each corner's ink square pops as its lines reach it; so every framed
  section has a transition with no code of its own. **What is WorkIt**
  then brings its content in the same way: the app icon pops as the ink
  squares do, its name rises from behind its own foot, and the answer
  rises word by word (`.word-rise`: each word its own box, a clip and a
  translate; it came up from a faint grey before, a fade). In time, once
  the section is well on screen (`useArrived`), never scrubbed; no
  `data-arrived` in the server's HTML, so nothing is hidden without
  script; nothing moves with reduced motion. **Every section heading
  rises the same way** (`SectionHeading` is an `Arrive` whose title and
  subtitle are `.rise`; each product section's label and headline too):
  from behind its own foot, as the hero's headline. On the home page
  these headings had no entrance before. So a new section gets its
  transition by using `SectionHeading` and `DraftLines`; a piece of its
  own takes `.rise` as a direct child of an `Arrive`. `FocusIn`, which
  brought a heading out of a blur, now rises its pieces too and is left
  on Pricing's FAQ rows and closing band. **Still open:** the pieces
  inside the scenes (`.journey-in`: Control's cards, the problems'
  pictures) still come in on a short fade; the problems section's own
  heading is the Problem session's.
- **No feature wears violet, and the four feature colours are blue,
  green, gold and pink** (the user's calls, 2026-11-21 and 2026-11-23):
  blue for Resume Builder, green for Job Matching, warm gold for Auto
  Apply (`--color-gold` with its `-tint` and `-ink` in globals.css) and
  pink for the Application Tracker. `features/catalog.ts` sets them, and
  the marks, the boxes, the fill lines and the hero city's towers read it.
  **Job Matching was a peach orange for two days**, with Auto Apply in
  green, and the user found the orange off: in a box it blended toward
  coral, as the Tracker's pink does, so the two boxes read alike; the
  four sat in two close pairs on the colour wheel (blue with green,
  orange with pink); and violet and green on orange was the page's
  busiest picture. So Matching took the green, the app's own colour for
  a fit, and Auto Apply took a gold in the orange's place, deep enough
  to hold on white and blended with yellow and amber, never coral.
  **Two boxes never share a blend neighbour** (`MESH` in
  layout-parts.tsx). Before the peach, Job Matching was the brand
  violet, which read as WorkIt and not as one of four products. Violet
  stays the brand's: the main button and the get started panel. White
  text goes on `--color-gold-ink` (5.9:1), never on `--color-gold`
  (2.2:1). The mock app screens inside Job Matching's scenes keep the
  app's own violet, since that is how the app looks, and Auto Apply's
  keep the app's green for a filled field and its amber for "Needs You".
- **A makeover of the home page narrowed to its hero** (2026-11-20 to
  21; `docs/home-page-makeover-brief.md`). After Loopsii the user lifted
  four of these rules for a day and picked, from five live directions, a
  look of flat pastel tiles. Its hero was built, and in the page, above
  sections still in this system, the user found it off; everything from
  the logo strip down then stayed as it was and only the hero was redrawn,
  in this system. So the rules here are all in force. **What it taught: a
  new look needs the whole page, and a section is judged in the page,
  between its real neighbours, never on a sheet of its own.**
- **The marketing design system is `docs/marketing-design-system.md`**
  (KAN-923, 2026-11-19): read it before styling anything in
  `app/(landing)/`. The user found the site still AI-made after the home
  page's redesign and named the violet glass buttons, the bordered sign-up
  buttons and the lavender gradient on cards, so: **colour lives only in
  the home hero's grainy ground and inside a `StudioBox`; cards and the page are
  white, ink and grey; violet marks small things only** (the main
  button, solid and flat, `.primary-btn`, since 2026-11-20; checks,
  feature tiles, Plus's limit pills, and the pale tint of a selected item
  the visitor clicked on a light ground; on the problems' grey band the
  open card is the one white, lifted card instead; one exception to grey cards: the four
  product tiles, each flat in its own feature's pale tint, 2026-11-20);
  **shadows are slate, never violet**
  (`--mk-shadow-card`, `--mk-shadow-float` on `.landing` in landing.css).
  A new style that breaks one of these goes in the doc first, with the
  user's yes.
- **A solid card on the marketing pages is `.surface-card`** (landing.css,
  KAN-923): white and `--mk-shadow-card`, a hairline drawn as a shadow. It
  replaced `.gloss-card` (KAN-368), a white that shaded to lavender under a
  sheen with violet shadows, which the user named as AI-made; that had
  itself replaced `bg-white` with a 5% ring, which the team found flat, so
  keep the soft shadow. Glass (`.glass-card`, neutral frosted white since
  KAN-923, no violet tint or ring) is for a card over colour, where its
  blur has something to show. An element with either carries no `ring-*`
  or `shadow-*` utility, which would replace its shadows, and paper (a
  resume page, the statement's pages) stays flat paper. The feature pages'
  steps and "More from WorkIt" cards are `.surface-card` too; a related
  card's hover lifts it by translate alone.
- **A marketing button is one of three roles in `buttons.tsx`** (KAN-581;
  colours KAN-923): `PrimaryButton` (solid WorkIt violet, flat, a step
  deeper on hover, `.primary-btn`: it was solid ink until the page's dark
  blocks went and ink buttons were its only dark marks, the user's pick,
  2026-11-20),
  `SecondaryButton` (slate at 6%, no border) and `OnFillButton` (white with
  `--mk-shadow-float`, on a coloured or grey panel, the plan cards), all
  in one shape (`rounded-control`, the app's) and two heights, `md` 44px
  and `lg` 48px. The header's Get started and Open WorkIt are primary;
  Log in is plain text there, as the links are (`NAV_ITEM`, KAN-1126), and
  secondary in the phone menu. **A primary button ends in an arrow on a small square
  tile** (2026-11-21, the user found the plain button boring beside the
  grid): the grid's square, flat white at 16%; on hover the arrow leaves
  to the right as a second comes in from the left (`.primary-btn-arrow`,
  transform only, still with reduced motion). A caller that sets the
  padding sets the left side only (`pl-*`); `arrow={false}` where there
  is no room (the phone header). A page may change a role's colours for a tier, never
  its shape or height. The site had five recipes, three corner shapes and
  four heights, three of them in Pricing's one row; then a violet glass
  primary and a violet outline, which the user found AI-made. **The social
  sign-up pair is Google's neutral theme** (#F2F2F2, no stroke, #1F1F1F
  text; LinkedIn matched, its tile with a white "in"), the guidelines'
  only theme with no border: the light theme's grey border read as a
  bordered AI-made button, and the dark theme, tried first, was too heavy
  for the user. It matches `SecondaryButton`'s soft grey. It takes the same shape and `md` height
  (`BUTTON_SHAPE`, `BUTTON_SIZES`).
- **A signed-in visitor's header says "Open WorkIt"** (KAN-581), to
  `/go-home`, in place of Log in and Get started, in the bar and the phone
  menu. The pages stay prerendered, so the header draws both pairs and
  landing.css shows one by `<html data-signed-in>` (`session-swap.tsx`).
  **The mark is set before the first paint** (KAN-743): the session
  cookies are httpOnly, so every write of them also writes a readable
  hint, `workit-signed-in=1` (`sessionCookieWrites` in
  `lib/supabase/cookies.ts`, set with the session's idle age, cleared on
  sign-out), and an inline script in the root layout's `<head>` reads it.
  **`<html>` carries `suppressHydrationWarning`**: the script adds
  `data-signed-in` before React hydrates, and the server's HTML never has
  it, so without the flag every page in `next dev` showed React's
  hydration-mismatch error and a "1 Issue" badge (2026-11-10). The flag
  covers `<html>`'s own attributes only, not its children. A new script
  that writes before hydration puts its flag on the element it writes,
  and never fixes the mismatch by reading a cookie on the server (the
  root layout rule, below). A new place that writes session cookies goes through
  `sessionCookieWrites`, or the hint drifts. Then `SessionProbe` asks
  `GET /api/session` (whether an `sb-*-auth-token` cookie exists, never
  its value), corrects the mark, and the route writes the hint to match,
  which heals a session from before the hint. Until KAN-743 the header
  waited for that answer, and a signed-in visitor saw Log in first. The
  script runs on a full load only: after a sign-out inside the app, a
  client navigation to a marketing page shows "Open WorkIt" until the
  probe answers. The hint is a guess for the header alone; nothing
  decides access by it.
- **Type on the marketing pages.** **Headlines are Plus Jakarta Sans and
  everything else is Inter** (2026-11-10, Jobright's split: a display face
  on marketing headlines, Inter in the product); a product's own heading
  was Newsreader, a serif (KAN-923, Calendly's split), until the user found
  it fancy and out of place (2026-11-20), and the face is gone. **Sizes come from `TYPE` in
  `layout-parts.tsx`**, one step per job: `display` (the hero, 72px from
  lg, 40px on a phone), `chapter` (`SectionHeading` and the closing call
  to action, 56px and 34px), `product` (a product section's h2, 44px
  and 30px), `card` (28px), `item`, `lead` and `eyebrow` (a small grey
  line in capitals, never a label above a heading: `SectionHeading` takes
  none since the user had every violet eyebrow removed, KAN-923; capitals set
  wide). Every heading is weight 500: the size steps carry the hierarchy,
  as on Calendly, where before every h2 was 600 at 30 to 36px and nothing
  read as a chapter or a detail. `SectionHeading` changed with it, so the
  feature pages and Pricing take the new chapter size too. One rule in landing.css
  gives every `h1` to `h3` under `.landing` the face, so a new section's
  heading cannot miss it; a display line that is no heading (the bridge's
  lines, the footer's tagline, the quote, a plan's price) takes the
  `font-display` utility, and a heading that is a small label (the
  footer's column titles) takes `font-sans` back. Mock app screens on the
  page draw no `h1` to `h3`, so they stay Inter, as the app is. The face
  loads from `app/fonts.ts`, only in this layout and the design kit's, so
  an app page never downloads it. Plus Jakarta Sans is 1.26em tall
  (ascent 1.038, descent 0.222), taller than any display line, so a
  wrapped heading's lines overlap by a few pixels. The selection
  (`.landing ::selection`) is see-through, 14% of the brand violet, so a
  line's highlight tints the letters of the line above where they reach
  into it: the opaque brand-100 cut off their descenders (g, p, y).
  Headings take the leading of their `TYPE` step (1.05 to 1.1 for the
  big ones, `leading-tight` for a card), and rely on the see-through
  selection where lines overlap. A decoration that hangs below the line is drawn as a layer
  of its own (`.slop-wave`), since a selection repaints decorations only
  inside its highlight. Labels at 12px and under on a tinted panel or on
  glass use `ink-muted`: there the meta grey fell under 4.5:1 (the
  pipeline's labels and step captions, the tracker card's lines, company
  lines, Soon chips, the tour's scene count); on plain white `ink-meta`
  holds 5.6:1. White text
  sits only on a fill that holds 4.5:1: `positive-ink`, not `positive`
  (2.8:1), and ink, not white, on the amber fill. So a feature's marks
  (a glyph tile from `FeatureIcon`, a How it works step's number, a deep dive's check) take
  its `onGlow` pair in `features/catalog.ts`, never its `glow`, which is
  for the blobs only (KAN-580): on `glow` white read 2.8:1 on Auto Apply's
  green and 3.19:1 on Scout's amber. The header's links tint
  their box on hover (`NAV_ITEM`), as the menus' items do: slate-800
  darkening to ink was too slight to see.
- **Scroll-driven motion stays cheap, or the page lags.** A team member
  found the home page laggy; an audit traced it to these, now rules:
  - Motion hands a scroll-linked value to the browser (it runs off the
    main thread) only for the keys `opacity`, `filter`, `clipPath`,
    `transform` and `backgroundColor`, from `useTransform` with array
    ranges, not chained, on an HTML element, over a `useScroll` offset the
    browser can express. So a scale or a rise is a `transform` string
    (`["scale(0.9)", "scale(1)"]`), never `scale`, `x` or `y`, which
    always run as script; `["start end", "start 0.3"]` cannot be
    expressed, `["start end", "start start"]` with a `[0, 0.7]` range can.
    An array range is fixed at first render, so a value that switches
    after mount goes in the style (`moving ? grow : "none"`).
  - A function transform runs every scroll frame, so derive one pose per
    element per frame (`useTransform(p, v => poseAt(v))`, then each part
    from it), not one call per part.
  - An element moved by script gets `will-change-transform`, so the move
    is composited instead of repainting what is under it.
  - No filter left on at rest: end a blur on `"none"`, never
    `blur(0px)`. Never animate a blur per letter, nor per word in a
    scroll-driven scene; the hero tagline blurs its two or three words as
    a swap plays, while its letters only roll.
  - Animate transforms, never `top`, `left`, `width` or `height`: a bar
    that fills is drawn at its full length and grows by `scaleX` from
    its left end (the tracker's rail, by `scaleY`, Matching's factor bars, Auto
    Apply's upload bar, the hiring-systems strike), and a sweep moves by
    `x` on a layer the size of the card it crosses.
  - Nothing scroll-linked is SVG: the browser never moves SVG content on
    its own layer, so the old footer wordmark's 29 rows of titles (some
    12,000 glyphs, once SVG text under a clip path) repainted the whole
    word on every frame. A still SVG, as the footer's word is now, costs
    nothing.
  - Never fade a `preserve-3d` root: below full opacity it flattens. The
    hiring-systems coins fade their faces, and each coin's pose is one
    `transform` string a frame.
  - An endless loop is a CSS animation of a transform (`.tour-*` in
    landing.css: the Resumes loader's ring and sheen, the Updates scan
    and typing dots), never a motion `repeat: Infinity`, which runs
    script on every frame it shows.
  - Keep big vector art out of the DOM when it does not move: Chrome
    re-layers the whole page's paint on every frame anything repaints, and
    each element within reach of the screen adds to it, so thousands of
    SVG paths slowed every frame of the hero, the bridge and the tour, even
    paused (the hero city, above). Draw the still part as an image.
  - Loops stop off screen: the hero city's 67 SVG animations pause through
    `data-paused` (an IntersectionObserver, with `!important` over each
    piece's `animation` shorthand). The city's wireframe glow stays an SVG
    blur filter: a wide faint stroke in its place was tried and read as a
    hard band, not a glow.
  - Logos from the Google favicon host load `unoptimized`: they are
    small PNGs already, and some 60 each went through `/_next/image`.
  - Write a `data-*` mark on `<html>` only when it changes.
- **What a shell pulls into the browser, every page under it loads**
  (2026-11-02). The root layout's and the `(landing)` layout's client
  components, and every client component that a server file in their
  import graph reaches (the header reads the feature content files), go
  into one bundle that every marketing page loads, `/privacy` included.
  So a client component only some pages draw is lazy
  (`features/animations.tsx`), and data a client component in the shell
  needs is read on the server and passed in (the old footer wordmark's
  titles were). Check after changing a layout, the header, the footer or a
  content file: on `next build` and `next start`, `/privacy` loads about
  215 KB compressed of JavaScript up to its load event (340 KB before this
  rule; 2026-11-03); Next then prefetches the linked pages' chunks, 80 to
  130 KB more, which is expected. A jump means a client import leaked in.
  Measure speed on a production build, never `next dev`.
- **The home page hydrates in pieces** (KAN-540, `hydrateNear` in
  `near.tsx`, used by `deferred-sections.tsx` until it held none). Since
  the statement was archived (2026-11-19) nothing is deferred: the hero's
  tabs hydrate with the page, and the
  journey, product sections and hiring grid are server components with
  small client parts. A deferred section (then the bridge, the tour,
  hiring systems, the statement, the applications section) is in the
  server's HTML from the start, with its
  text, links, anchors and height, but its script loads and React
  hydrates it only once it comes within a screen of view. Hydrated at
  once, the page was one long task: at a 4x CPU slowdown it froze for
  1.6 s and the city came at 4.4 s. In pieces the longest task is about
  0.25 s and the city is ready at about 2.5 s (production before this
  branch: 0.5 s and 2.3 s). So:
  - A deferred section takes no props, and its parent never renders it
    again before it hydrates: React would drop the server's HTML and draw
    it afresh.
  - The `import()` lives in a client module: a server component's
    `import()` of a client component is not split, so the code still
    came with the page.
  - On the server the gate opens at once: waiting there for a scroll
    that never comes hung `next build` ("took more than 60 seconds").
  - After a change, load `/#matching` and `/help-center#questions`
    fresh: each must land on its section.
  - Measure on a production build (`npm run build`, then `npm run
    start`) with the CPU slowed 4x: `next dev` ships unminified code and
    hides or invents the cost.
- **The legal pages, `/privacy` and `/terms`**, are in `app/(landing)/`
  on the shared `legal-page.tsx` shell (one readable column of text; the group's layout draws the header and footer
  around it, so the shell draws neither) and linked from the footer's Legal
  column. Google's OAuth brand verification
  needs both public on the site's own domain, so they render signed out and
  no redirect may catch them. Each sentence describes what the code does
  today; a business or legal decision is the team's (recorded on KAN-462),
  never a guess. A change to what WorkIt collects, shares or sends to a
  model updates `/privacy` in the same change, with `LEGAL_UPDATED`.
  **The WorkIt Auto Apply sections are the exception** (KAN-848): they
  describe the desktop app as it ships (section 3.4 of
  `../docs/desktop_application_auto_apply.md`), not as Apply runs today,
  and W10 there lists what the app must do before it ships for them to be
  true. The `/terms` one sums up the app's license,
  `../apply-agent/legal/EULA.txt`: change the two together.
- **The Calendar is back** (KAN-413): events added on an application's
  page give it something to show, so `src/proxy.ts` no longer sends
  `/calendar` to Home and its sidebar row is restored. KAN-429 redid it
  after Google Calendar (Week as a time grid with a folding all-day row,
  Month and Agenda, a Type filter dropdown, the full page width, and a
  page that fits the screen and never scrolls: Month's weeks share the
  height and the other views scroll inside) and its
  dates, with an event's end time (`ends_at`): a student's own Apply By and the posting's
  closing date for a job not applied to, and assessments as their own
  kind; saved dates stay off it, and so do emails that only confirm or
  update (`onCalendar`). Its toolbar's Create Event puts an event on an
  application the student picks. An entry opens its own card, one layout for
  every kind, beside it and inside the window (`calendar/event-card.tsx`),
  and the application's timeline only from the card's View Application
  (`docs/screens.md`, Calendar). Below `@3xl/main` it narrows (KAN-578):
  Week shows three days, a Month day opens a sheet of its entries with a
  key under the grid, and the toolbar is two rows; `useWide` in
  `calendar-view.tsx` reads that breakpoint off a probe element, so it
  lives in the class alone. **A kind's
  look is one map**: `KIND_STAGE` for its colour and `KIND_ICON` for its
  glyph, in `(seeker)/stage-colors.ts`, read by the Calendar, Up Next and
  an application's timeline alike; a new kind joins both. **The
  Home's Next Up, Up Next and Waiting are still archived** (KAN-261),
  their code kept; `docs/screens.md`, Seeker Home, says how to bring
  them back, which the email tracker's build order lists next
  (`../docs/email_tracker.md`).
- **The Applications board is archived** (KAN-256): the list is the
  default view, and `?view=board` opens it. `applications/board.tsx` stays;
  `docs/screens.md`, Applications, says how to bring it back.
- **The seeker shell is flat, and its panel is a rail that is always
  open** (2026-10-27, `docs/design.md`, The two shells): the 88px rail, the
  bar, the page and Scout's panel ruled apart by hairlines, with no lavender
  frame, gaps, rounded corners or shadows. **The rail, the bar and the page are
  all white** (KAN-1107, 2026-12-19): the page was `--color-app` grey from
  2026-11-02 (after Simplify and Jobright), then near white, which beside
  the white rail and cards read as a dirty grey; a card stands on its
  `border-surface` edge. `--color-app` stays the page's token: a sticky
  bar on the page takes `bg-app`, and a control on the page takes
  `bg-panel`, never `bg-well`. Each
  rail tile is an icon over its name, and below md the rail is a sheet of
  rows with the same names. **From xl (1280px windows) the rail is a 224px
  panel** (KAN-1133, 2026-12-21; from xl, not 2xl, since 2026-12-24, the
  user's call): each section a 40px row, its 20px icon beside its whole
  name on one line, the full logo in the top cell and the Auto Apply count
  at its row's end, all by xl classes (`RAIL_WIDTH`, `RAIL_BUTTON` in
  `shared-ui/app-sidebar.tsx`), so the server's HTML is already right and
  nothing flashes on load. The panel is the sidebar on every laptop at its
  full width; the 88px rail is only for a window made narrower than 1280px.
  From 2xl no 13" or 14" MacBook (1470px, 1512px) ever showed the panel.
  The cost, accepted: the panel takes 136px more from the page, so under
  about 1500px a Card View job card falls under the 1190px where its facts
  keep one row (241px tall, 295px with two). It never opens over the page. WorkIt Auto
  Apply's window draws the same panel, its Mode and Usage tiles as rows. **Each section has one name in the panel**
  (Application Tracker, Experiences, Resumes & Letters), short enough for a tile: a
  `short` for the tile beside a longer name in the sheet ("Applications
  Tracker") read as two sets of names for one app (2026-11-05). A name may
  take two lines on its tile, no more (`RAIL_BUTTON` wraps one where shadcn
  cut it): "Application Tracker" (KAN-1113) and "Resumes & Letters" take two, and the bar's title
  is cut short with an ellipsis on a 375px phone. **The
  rail lists the places a student works in** (2026-11-23): a page read one
  time (a download, a promotion) is a link inside the section it belongs
  to, or a marketing page, as the desktop app's download is `/download`
  (it was Auto Apply's Desktop App tab until 2026-12-21, KAN-1126).
  **The same names are used
  everywhere a student reads them**: the bar's title, page titles, Back
  links, breadcrumbs and any line that sends them there ("in Personal
  Details", "on Experiences"). Never "Applications Tracker", "Resumes & Experiences" or
  "My Profile" again, nor "Documents" for Resumes & Letters (its name until
  2026-12-25; older notes here keep it). Its tabs, Resumes and Cover Letters
  (KAN-766), name its two pages and their Back links ("Back to
  Resumes"). On hover
  and press only the fills move; the icon stays still (KAN-426), since a
  2px icon nudge on top of the gliding fill read as the row jumping. The panel
  never moves the page, so there is no pin, no peek and no `--panel-gain`
  on the seeker side. **Every seeker page fills the width beside the rail**
  inside `SEEKER_GUTTER`, and the top bar takes the same gutter, so the
  title starts where the page starts and the account's name ends where it
  ends (KAN-1069, 2026-12-14, after Jobright's): `max-w-dashboard` is
  `none` (`shared-ui/tokens.css`), and `SEEKER_GUTTER` is
  `shared-ui/gutter.ts`'s `PAGE_GUTTER`, which the bar reads too, so the two
  cannot drift. Until then pages stopped at 1440px and centred under a bar
  that ran the full width: on a wide screen, or a laptop zoomed out to 80%,
  grey grew beside the page and the title and the photo sat far outside its
  edges. The bar keeps the page's scroll bar room too (`BAR_SCROLL_ROOM` in
  `(seeker)/layout.tsx`), or the name ended 8px past the page's edge; and the
  account's pill hangs its padding into the gutter (`lg:-mr-4`), so at rest
  its words end on the page's edge. **A block of text keeps a readable
  width of its own** (Experiences' rows, a job's description), never the
  page's: `--measure-prose` and `--measure-form` are settled but not tokens
  yet (`docs/design.md`). At
  `max-w-app` (1024px), before 2026-10-27, pages sat centred between wide
  empty margins beside the rail. **The Jobs page follows the same edges**
  (the user's picks, 2026-12-14): the Split View fills the width too (it
  stopped at 86rem, centred), a posting's own page keeps its 1008px column
  (`max-w-feed`) but starts it at the page's left edge, under the title,
  with the spare room on the right, and the Cards view fills the width
  since 2026-12-16 until a right column fits beside it (KAN-1132,
  below). **A job's page is the
  exception: it takes the 1008px column the Cards view had until 2026-12-16, and its card's shape**
  (`max-w-feed`, `JOB_PAGE_WIDTH` in `jobs/[jobId]/job-view.tsx`,
  2026-11-10), shared with the application's own page: the action bar and
  the job's panel take the whole 944px. **The posting is one white panel**
  (`JobPanel`, 2026-11-10, after Jobright's): the header (company line with
  Save and ⋮ at its end, title, facts) beside the match tile the card
  shows (`GET /jobs/{id}/match`, the card's grey tile at its 240px,
  stretched to the header's height), then under a rule across the panel
  the open tab's pane: Key Requirements and About the Role as sections
  with a rule between them, or the Company tab. It was three cards, and
  the two under the header stopped 17.25rem short (`JOB_BODY`) where the
  rail started, so an empty column ran down the right and a 150px hole sat
  under the facts beside the taller rail; the user found the page not
  thought out. It was one 800px column (`max-w-job`, 2026-11-09) before,
  208px narrower than the card the student had just clicked. In the split
  view's pane the panel is flat, the bar takes the pane, the panel fills
  the pane and only the description stops at 736px, about 90 characters
  (`description.tsx`, KAN-1069: the whole job stopped there, `JOB_COLUMN`,
  until the split view filled the width and left empty space beside it),
  and the tile shows there too
  (2026-11-10; it was hidden, since the list card beside it has a score,
  but that small tile has no reasons and the open job read as unscored).
  **The facts beside the tile are their own `@container`**
  (`job-detail-header.tsx`, KAN-917): measured on the header, they took
  three columns beside the 240px tile, about 85px each in a narrow pane, and
  "Berkeley" broke inside the word. Every page outside the Jobs page and a
  posting's own page (Home, Tracker, Auto Apply, Documents, Experiences,
  Profile, Tailor) is a workspace of tables, grids or columns and keeps
  `max-w-dashboard`, which since KAN-1069 is no cap.
  The user found the floating panels wasted room, and the 256px panel that
  opened over the page on hover a flaw. A height worked out from the
  shell's chrome (the job rail's `100svh-4rem`) changes with it. A sidebar
  row eases its current fill to the clicked row the moment its link starts
  navigating (`useLinkStatus`), while `aria-current` stays on the committed
  row.
- **WorkIt Auto Apply's window shows the seeker pages in an "in the app"
  mode** (D36, W14 of `../docs/desktop_application_auto_apply.md`;
  `lib/workit-app.ts`, tested). The app's web view adds
  `WorkItAutoApply/<version>` to its user agent (`WorkItAutoApply/1`,
  `apply-agent/src/apply/site_view.py`). The app draws the rail and the bar,
  so the seeker shell then draws the page alone, keeping the bar's title
  for screen readers; `WorkItFrame/full` beside the token brings back the
  website's own. The shell reads it per request (`getAppMode`,
  `lib/workit-app-server.ts`) and hands it to the rail, the page and the
  modal (`AppModeProvider`, `useAppMode` in `components/workit-app.tsx`).
  **The mode only hides and reroutes; it never grants anything.** A user
  agent can be faked, so no read, write or access check may depend on it;
  the API authorizes as everywhere. In the mode: the Chrome
  extension's parts go (the ask for the extension, the Written Answers and
  Workday Sign-Up cards, through `OutsideApp`); `/auto-apply` reads nothing, since
  the app draws its own queue over it; Auto Apply's tabs gain Job-Site
  Accounts (`/auto-apply/accounts`, 2026-12-22), the one tab beside the
  Queue there, a stand-in the app covers with its own tab, where it keeps
  each job site's password on the Mac and the general job-site password a
  run needs (not found outside the app); and an Auto Apply button, Top
  Matches' Add to Queue and a removal or an Undo change the queue through
  the API as ever, then tell the app (`queue-changed`) where they would ask
  the extension to open tabs. **The messages only tell the app what
  happened; none asks it to act** (the user's call, 2026-12-02): the
  website's code comes from the network, which the app does not vet, so no
  message may start a fill, open a screen or touch the Mac. The app decides
  what to do: it shows its queue when the page is `/auto-apply`, and starts
  jobs by its own rule. `AppPageReport` in the shell sends `ready` with the
  pathname on a full load and `page` on each later move (never the query,
  which can hold a search's words). **Every message goes through
  `sendToApp`**: `{ v: 1, type, ...fields }` with exactly that type's
  fields, at most 4,096 characters as JSON, checked by `checkAppMessage`
  before it leaves, posted as a plain object to
  `window.webkit.messageHandlers.workitApp` and never waited on. The app's
  handler (`read` in `site_view.py`) takes only the main frame on WorkIt's
  origin and checks the same shapes in the same words, so a new type or
  field changes both sides and their tests together, and a changed meaning
  raises `v`. With no handler (a faked user agent) a caller does what it
  does outside the app. A new part that makes no sense in the app goes in
  `OutsideApp`. Pages outside the seeker shell never read the mode: the
  app does not show `/login`, `/signup`, onboarding or the marketing pages.
  **To try it**, open `/dev/app-host` under `npm run dev` (a 404 in any
  build): a fake app that frames the site, stands in for the token with
  the `workit-dev-app` cookie, logs each message with the check's verdict,
  covers the page with a stand-in queue on `/auto-apply`, and switches the
  frame. While the cookie is set the shell writes a stand-in handler before
  the page's scripts (`getFakeAppShim`), as WebKit adds the real one before
  any script runs: one added on the frame's load missed `ready`. Both read
  the cookie in development only. While it is open, every tab of the site
  on that port is in the mode. **The app moves the page as a link does,
  through `window.__workitApp`** (`AppNavigation` in
  `components/workit-app.tsx`, `APP_HOOK` and `AppHook` in
  `lib/workit-app.ts`, 2026-12-03): in the mode, `go(path)` is
  `router.push` and `prefetch(path)` Next's own `router.prefetch` (never a
  full one: "No copy of a page", below), each for a path `isAppPath`
  takes, answering whether it took it. The app's rail calls them
  (`site_view.py`'s `HOOK`, the same name, which a test of the app's
  holds), so a press no longer loads the whole page: before, each press
  drew the shell and its scripts again with a skeleton, 0.8 to 3.2 s. It
  is the app's way in and never out: nothing in it tells the app
  anything, and the website's messages stay `sendToApp`'s.
- **The company sidebar is pinned or opens on hover** (KAN-300,
  `components/hover-sidebar.tsx`). A hover opens shadcn's provider over the
  page, so anything sized by the panel's width reads `useSidebarPin().pinned`,
  never shadcn's `state`, or it moves on every hover (`docs/design.md`); in
  CSS, key on the `data-pinned` that `HoverSidebarProvider` writes, never on
  `data-state`, which a peek flips to expanded.
- **The seeker's home is Home, at `/home`** (2026-10-27; it was the
  Dashboard at `/dashboard`, and the company side keeps its Dashboard).
  `src/proxy.ts` moves `/dashboard` on to `/home` with its query, for old
  links and bookmarks. The route handler that sends each account to its
  own home moved from `/home` to `/go-home` to make room.
- **The seeker layout has a `@modal` slot** (KAN-364): a route opened as a
  modal over the current page through an intercepting route, Settings
  for now (`(seeker)/@modal/(.)settings`). A soft navigation to its address
  opens the modal there; a hard load reaches the route's own layout, which
  for Settings draws the same modal over Home, so Settings is a
  modal on every way in (`docs/screens.md`, Settings). **Nothing opens
  over the modal** (KAN-563): a row's form is a step in the section's
  place (`settings/settings-step.tsx`, `useSettingsStep`), and the
  unsaved-changes question a bar across its foot; a new Settings form
  opens the same way, never as a `Dialog` (`docs/design.md`, "Never a
  dialog over a dialog"). The slot's
  `default.tsx` and `[...catchAll]/page.tsx` both render nothing: without
  the catch-all, a link out of the modal to another seeker page would leave
  the modal open over it, since a slot keeps what it last matched. (Hiding
  the modal by address in its place was tried in a small app, 2026-12-24:
  Settings then opened a second time with the first time's data.) The
  catch-all makes every path a page to the lint's
  `@next/next/no-html-link-for-pages`, so it flags every internal
  `<a href>`: use `<Link>`, or, where a full reload is the point (the
  Experiences view's Try Again), disable the rule on that line with the
  reason.
- **The seeker layout wraps the page slot, and only the page slot, in
  `<Suspense fallback={null}>` inside `ShallowRouting`, with a
  `display: contents` div inside the boundary** (KAN-368). Without the
  boundary a hard load sent no byte of the shell until the page's slowest
  read answered (on Home, a whole scoring pass). Never wrap
  `{modal}`, and never add a `loading.tsx` beside the layout: it would wrap
  `@modal` too. The div must stay: React plays a `<ViewTransition>` enter on
  a Suspense reveal only when no DOM node sits between the two
  (`docs/motion.md`). **Still open, two costs.** On a hard load a page's
  `redirect()` or `notFound()` now answers 200 (a meta refresh plus a client
  redirect, or a client-drawn not-found with `noindex`): bare `/settings`,
  `/applications?app=x`, a bad `/jobs/{id}`, a bad `/applications/{jobId}`
  and a bad `/resumes/uploaded/{id}`. A page that must answer a real 3xx or
  404 cannot rely on the status. And React reveals a streamed boundary no
  sooner than 300 ms after the shell's first frame, so a fast page can land
  up to about 300 ms later on a hard load; only slow pages gain. The real
  signed-in spread is unmeasured.
- **The seeker pages stand on a near-white ground** (`bg-app` on `<main>`,
  #fcfcfc, 2026-11-03, as Simplify's is). The ground was white until
  2026-11-02, and white cards blended into it; then grey (#f5f5f5), and the
  user found every white card and light edge muted on it. **A card's outer
  edge is `border-surface` (#d9d9d9), lighter than a button's**
  (2026-11-09): `Card` draws it, and a hand-drawn page-level surface (a
  calendar frame, a table box, an auth card) and the shell's top bar and
  rail use it too. From 2026-11-03 they took the dark `border-control`,
  and the user found every box ringed in near black too strong and
  confusing; the darker `border-control` is for a field or a state. Rules inside a card and boxes nested in one stay
  `border-subtle` (#e8e8e8): darkening that token darkened them as well,
  and every card read as a heavy box. The top bar and sidebar stay white. The company
  shell took the same ground, the same page frame and gutter (no cap since
  KAN-1069)
  (`company/frame.ts`) and the title in its bar (`company/bar-title.tsx`) in
  KAN-582 (`docs/design.md`, The two shells); its docked, pinned panel
  still differs. A sticky bar on the ground is `bg-app`, not `bg-panel`,
  or a white band shows when it sticks. **Anything on the ground, or at a
  card's edge, is `bg-panel`** (2026-11-03).
  A field on the ground is white with a `border-control` edge (#929292,
  3:1), as `TextField` and `SearchField` are, and a panel at a card's edge (the match
  rail) is white with an #e8e8e8 rule. A grey fill goes only inside a white surface, away from its
  edge, and is `bg-well` (#f5f5f5, the old ground) or `bg-ink/5`, never
  `bg-app` or `bg-canvas`: those are the near-white ground, and an uploaded-
  file row or a calendar day outside the month in `bg-app` lost its fill
  when the ground went near white. The search bar's 5% wash and the match
  rail's `bg-well` were each one shade off the old grey ground, and both
  blended into the Jobs page. A see-through ink wash stays for a track inside
  a control (the Segmented Control's, under its white thumb). A control has
  an edge, never a fill alone (KAN-556: a fill was a 1.1:1 edge on the old
  grey). Since 2026-11-09 buttons, chips and the segmented track take
  `border-surface`, as the cards do: the user found the dark edge on every
  control too strong, and their words say what they are. Fields, an empty
  checkbox or radio, the timeline's step ahead and the upload dropzone keep
  `border-control`, now #929292, the lightest neutral that holds 3:1
  (`docs/design.md`, Components). A hand-drawn button uses
  `border-surface`, never `border-subtle`. A
  selected or in-use edge is solid `border-brand` over `bg-brand-tint`, never
  `brand/50` or `brand-pale`, and a hover edge is `ink-meta`, never purple
  (`docs/design.md`, Components): a filter in use in light purple beside the
  open job's solid brand edge read as inconsistent. Rules meet in a T, never a
  "+": a column's edge and a row's rule never both run through the point
  where they meet (`docs/design.md`, Components); the rail's logo header, the
  company bar's corner and the split view's list heading each crossed one
  until 2026-11-03. The list heading has its rule again since 2026-12-14,
  with the list's edge starting under it. The seeker top bar's rule and the rail's edge are
  `border-surface`, as the cards are (2026-11-09); the company shell keeps its lavender
  `rail-border`. A "·" between facts is round: Inter's own is (the "Round
  Dot" face that borrowed Georgia's for Jakarta's square one went with the
  switch, 2026-11-10); keep typing "·" and never draw a dot in markup
  (`docs/design.md`, Components).
  Skeletons are `bg-ink/6`, so they show on white and on the ground.
- **The sidebar's current fill never slides** (`components/app-sidebar.tsx`,
  2026-11-02): it lands on the row at once, because the slide read as
  confusing. Only the hover fill glides.
- **Every signed-in link prefetches on intent only, never in view**
  (`components/intent-link.tsx`, 2026-12-02). Seeker pages and the shared
  components import `Link` from `@/components/intent-link`, never from
  `next/link`: it sets Next's `prefetch={false}` and calls `router.prefetch`
  once the pointer moves over the link, the focus reaches it or a finger
  touches it, at most once in 30 seconds per link. **Why:** on the live site
  an idle Applications or Home tab re-prefetched every link in view, the
  sidebar's and each row's, about 20 requests a second without end. On
  2026-12-01 two such tabs sent 134,217 requests in an hour, 42,108 of them
  API reads, and the database (then Nano) ran out of memory and stalled for
  16 hours. A link that is not set to prefetch never enters Next's queue of
  links in view, so it cannot loop. Only the live site showed it at first:
  `next dev` never prefetches, and `next build` with `next start` of main
  did not loop. A `next start` of a branch without this fix did (2026-12-03:
  210 requests in 4 s from an idle Home), so a production build on a laptop
  can check it; what starts the loop is still open. **Check a link change on
  the live site or a production build**: an idle page sends 0 `?_rsc=`
  requests in 5 seconds (DevTools' Network, or
  `performance.getEntriesByType('resource')`). KAN-916 started this for the
  job cards (`HoverPrefetchLink`, now `IntentLink`): a job page has a
  `loading.tsx`, so a link in view prefetches down to it, and that prefetch
  runs the page's `generateMetadata`, which reads `GET /jobs/{id}`, about 100
  API calls for a Jobs page of 50 cards (the data cache is off, Deployment).
  A hover leads a click by a quarter of a second, enough for the skeleton; a
  touch prefetches on touch start. A pointer that has not moved does not
  count: a list redrawn under a resting pointer sent four prefetches per
  filter change. An explicit `prefetch` is passed through: `false` for a link
  that only moves the current page's query. The marketing pages
  (`app/(landing)/`) and the admin pages still use `next/link`.
- **No copy of a page: a signed-in page is never drawn again from the
  browser's copy** (no `staleTimes` in `next.config.ts`, Next's `dynamic`
  0). A 30 s copy was tried on 2026-12-03 and taken out the same day: most
  saves clear no page cache (Experiences' bank, the profile, the queue; only
  the resume actions call `revalidatePath`), so a return within 30 s drew the
  page from before the save, and the next save there sent its old fields back
  over the edit, with no error (a review traced it through Next 16.3.3's
  router). Never put a copy back before every save clears it. Nor a full
  `router.prefetch`: it keeps the whole page 5 minutes (`staleTimes.static`)
  and serves it the same way; prefetch Next's own kind, as `IntentLink` does.
  Nor a background `router.refresh()` on a return: it empties Next's whole
  prefetch cache.
- **A slow seeker page gets a `loading.tsx` drawn in its own frame**
  (KAN-368). Every seeker route is dynamic, and Next prefetches a dynamic
  route only down to a loading boundary, so a click changed nothing on screen
  until the page's reads were done. Give a page one only if it is slow:
  React holds a shown fallback for 300 ms, so a fast page gets slower. A
  skeleton stands at the height of what replaces it, so nothing below jumps.
  **A skeleton shows no heading or line of text the page replaces**: a real
  About the Role among the bars stood out as the one finished thing on the
  page. Draw the title as `SectionHeadingSkeleton` (`ui/section-heading.tsx`)
  and name the section with `aria-label`. What stays real is what works or
  stays the same while it waits: the top bar's title, Back, the tabs that head
  a page (Documents'), filters, the Tailor steps, and a sentence that says
  what a long wait is doing. **Tabs inside a panel that is loading are bars
  with it** (2026-12-14, the user's catch): the job's Overview and Company,
  live under a header of bars, read as the one finished thing on the page,
  as About the Role had.
  **Every match tile loads as one bar of the tile's size** (the job header's,
  the split view's list rows', the Cards view's), never a ring and lines
  drawn inside it. **A skeleton follows its card in the same change**: the
  Cards view's still drew six buttons and the white match rail of early
  November a month after Save moved up and the rail became a grey tile, and
  the list rows had no score tile, so the right column popped in as it
  landed. Check a skeleton by holding the read (a short delay in the page's
  loader, taken out after) and measuring each bar against what replaces it:
  on 2026-12-14 the rows and the cards moved 0px, and the job's tile and
  tabs 0px on a job with two match reasons (a tile with three is 24px
  taller).
  **A page with child routes keeps its page and `loading.tsx` in a route
  group** (`resumes/(list)`, `auto-apply/(queue)`, the company's
  `jobs/(list)` and `jobs/[jobId]/(detail)`; KAN-561): a `loading.tsx` wraps
  every route under its folder, and the prefetch stops at the first one, so
  Up Next's skeleton showed on the way to Application Info. The company side
  follows the same rules, with its own `error.tsx` and `not-found.tsx`. A
  client-side read draws a skeleton line in its place too (Transcript, the
  resume pickers' `ResumeListsSkeleton`), never a "Loading…" line. **Every
  failed read is `LoadFailed`** (`components/ui/load-failed.tsx`, KAN-819):
  `EmptyState` with Try Again, `compact` inside a card, tile or dialog.
  Without `onRetry`, Try Again is `router.refresh()`, not a full reload:
  in Settings' modal a reload of `/settings/<section>` would draw the modal
  over Home (a hard load does) and drop the page behind it; the refresh
  keeps the modal and the page as they are. A part that reads in the browser
  passes its read as `onRetry`; one that mounts a canvas once (Home's
  Activity) draws its failed state as a separate part (`StreakFailed`), so
  a read that works on Try Again mounts it fresh. Where every other error
  goes is `docs/design.md`, "An error shows where the student acted". **A
  part that draws only once it hydrates (a canvas) keeps a skeleton in its
  own place until its first frame** (Home's Activity map, `drawn` in
  `home/streak.tsx`): the section's Suspense fallback ends when the
  server's HTML lands, and the map's room stood blank white until the
  page's script loaded, which read as a section with no loader.
  A page with two long reads streams each in its own `<Suspense>` over a
  skeleton of its shape, and starts every read before its first `await` (the
  Home: only the account is awaited). **Settings' modal has no
  `loading.tsx`**: one under `@modal` drew a second modal and backdrop over
  the first; each section streams in its own boundary instead. A clickable
  table row holds its hover tint while its navigation is pending
  (`data-pending`), and the profile photo loads `lazy`, or React holds a
  navigation's commit inside the page's `<ViewTransition>` until the
  never-cached photo downloads.
- **Nothing in the root layout or the root `not-found` may read cookies,
  headers or the session** (no `getCurrentAccount`, `getSessionUser`,
  `cookies()`, `headers()`; KAN-368; the signed-in hint's inline script
  reads `document.cookie` in the browser, which the server never sees,
  KAN-743). Next renders the root not-found into
  every page's tree, so one session read there made all 63 routes dynamic on
  2026-10-24. Check a build's route table with `NEXT_PUBLIC_SUPABASE_*` set
  (the deploy's `cf:build` log, or `npm run build` with `.env.local`): `/`
  must be `○`, `/features/*` `●`, and `.next/prerender-manifest.json` must
  list `/`. CI's build has no env, so it shows `○` even with a `cookies()`
  read (`createSupabaseServerClient` throws first): CI cannot catch this. The
  404's button goes to `/go-home` (`app/go-home/route.ts`), which reads the session
  on click and redirects with `homePath()`; the label is always "Back to
  Home".
- **A fresh visit to `/jobs` draws in one round trip** (KAN-368). The page
  draws Best Match with the default saved filter (KAN-1104,
  `getDefaultFilters` in `jobs/listings.ts`) in the same response, and
  `jobs/canonical-url.tsx` then writes that address in place (a shallow
  replace). The address it writes must equal `sortHref('match', saved)`
  exactly, and the page must read its sort and filters from that address
  (`paramsOf`), not from the saved filter: `RememberFeed`, `ScrollMemory`
  and Load More's kept pages key on the address, so a drifted one loses the
  list on Back or a reload, and a saved `pay_per` of `hour` with no range
  reads back as `year`. For the same reason the no-results state's Clear
  Filters (`ClearFeedFilters` in `jobs/filters.tsx`, KAN-823) replaces the
  address with `sortHref(sort, NO_FILTERS)`, exactly what the row's Clear
  builds on /jobs (`?sort=` and nothing else). Never bring `redirect()` back: the Jobs link paid two
  round trips with a blank panel between. **Still open:** the bar shows bare
  `/jobs` for about 0.4 s (until page-enter ends, `docs/motion.md`), and a
  filter pick in that window builds its URL from the bare address.
- **Pages render a `<div>`**, not a `<main>`: shadcn's `SidebarInset` already is
  the `<main>`. Seeker pages size off `@container/main`, never the window
  (`docs/design.md`).
- **A screen's fixture data lives in a sibling `data.ts`**, so `page.tsx` is
- **Every read from the API gives up after 10 seconds** (`lib/api-timeout.ts`,
  `withReadTimeout`, used by `apiGet` and by `apiFetch` for a GET;
  2026-11-24). On that day the shared database, on Supabase's Nano compute,
  was overloaded and each read took 10 to 30 seconds or never answered;
  with no limit, Open WorkIt and the Jobs page showed nothing for over 30
  seconds, with no error. Now the read fails, its caller's `catch` gives
  the page's failed state (`LoadFailed`) or leaves the part out. **A write
  is never limited**: Tailor, Generate, Scout and uploads run longer, and a
  write the app gave up on could still finish on the server. The limit
  does not cover Supabase Auth: the proxy's session refresh
  (`getClaims`) waits on Auth, which shares the database, so a hung
  database still holds a signed-in page there.
  layout and the swap to real data touches one file. A live fetch that a
  client component's `data.ts` cannot hold gets its own sibling marked
  `import "server-only"` (`(seeker)/jobs/listings.ts` is the first). A live
  fetch in a page calls `await connection()` so `next build` does not prerender
  it with no API running.
- **The application tracker is live and has no fixture** (KAN-261), and
  its page shows as the Applications Tracker (KAN-342: in the sidebar,
  the tab and its heading) while its URL and code keep
  `applications` (`docs/screens.md`, Applications). Saved
  and applied jobs come from the API (`(seeker)/applications/tracked.ts`,
  cached per request by `getTracker` in `data.ts`), each with the Jobs
  page's own match score (`?scored=true`, KAN-256) and the sent resume the
  application names (`sent_resume`, KAN-267: "Did You Apply?" sends it
  through `markApplied`, auto apply links its own), which View Resume opens in a dialog (`applications/view-resume.tsx`,
  KAN-267: `openSentResume`, nothing downloaded). A button inside a
  clickable row or card must not open the application on a near miss: the
  list's cell prevents its clicks and the card's strip sits over the
  stretched link, and a click from a menu or dialog the row opened is
  never the row's, since React passes it up through the portal:
  `ClickableRow` leaves a click from outside the row alone, and one on a
  link, button or menu item (`lib/row-click.ts`, KAN-566: Up Next's ⋯
  items each opened the job posting too). A card's dialog still stops its
  own clicks. A row or card opens the application's own page,
  `/applications/[jobId]` (KAN-256), not a side panel. **Interviewing, Offer
  and Rejected, and dated events, are stored** (KAN-413,
  `../docs/email_tracker.md`): the application's page has the stage menu
  (`applications/[jobId]/tracker-controls.tsx`) and one timeline with Create Event
  (`applications/[jobId]/application-timeline.tsx`,
  the dialog in `applications/create-event.tsx`, which the Calendar's toolbar opens too,
  over `applications/actions.ts`), and the tracker's read joins the events
  from `GET .../events` (`applications/tracked.ts`); a failed read of
  either shows an error, never stand-in cards. **The application's page
  is the job's page with the application beside it** (KAN-1162, the user's
  call, 2026-12-25; `docs/screens.md`): the large column is the job page's
  own header card and tabs (`jobs/[jobId]/job-view.tsx`, never a copy of
  them), **Overview, Company and What You Sent**
  (`applications/[jobId]/views.tsx`), and the small one has the status card
  (the stage menu, the one headline that says what is next, and what to do
  about it), the timeline and More Jobs as the Jobs page's cards. **Two
  columns, never three**: three at once was too much. **What You Sent opens
  first** once something was sent. **It keeps the documents apart from the
  questions**: the resume and the cover letter in one card, each a press
  from open, then every question the form asked with its answer under it.
  Which answer is a cover letter is the API's to say
  (`GET /applicants/{id}/cover-letters`), never the page's. What the headline says and
  the timeline's order are pure rules in `applications/[jobId]/steps.ts`,
  tested; change them there, never in a component. **Each tracker write offers
  Undo or asks first** (KAN-577): a stage pick and an event's Delete say so
  in a toast whose Undo writes the reverse (`applications/[jobId]/undo.ts`,
  tested), and a saved job's stage pick asks in a dialog, since the API
  never moves a job back to Saved and so has no Undo for it. Apply By
  saves on its pick, and its toast's Undo writes the day before back
  (`applications/[jobId]/apply-by.tsx`, KAN-818). **A stage past applied is
  still applied**: every "did they apply?" check is `hasApplied` in
  `(seeker)/applied.ts`, never `stage === "applied"` (the job cards' Applied
  button, Save's toast, Auto Apply's button, Top Matches' rows). The
  Home's Interviewing number counts the interviewing stage. **The Inbox
  is archived** (KAN-428): `INBOX_LIVE` in `(seeker)/inbox/live.ts` hides
  its sidebar row, `/inbox` (which goes to the Applications Tracker), the
  Emails tab, the Tracker's notice and Gmail's Settings row, and those
  pages read no emails, until WorkIt has a source of emails
  (`docs/email_tracker.md`, "Archived"). Turned on, **emails
  live on their own page, the Inbox** (`(seeker)/inbox/`, KAN-413): a
  list beside a reading pane over `GET .../emails` (`getEmailsOnce`), with
  each application's Emails tab drawing the same rows. The page is the
  screen under the bar (`100svh-4rem`, KAN-427), so the heading and filters
  stay put and the list and the open email each scroll in their own
  column; it grew with its longest column until then, and scrolling took
  the filters away. Its one filter is a Status dropdown (the email
  kinds), as on the Tracker, over Gmail's toolbar (select, Refresh, Mark as Read or Unread,
  Add to Tracker, Set Aside), and read state is the API's `read_at`, drawn
  as Gmail does: unread white and bold, read grey (`rowFill`), the row
  under the pointer raised by `--shadow-row` (`docs/screens.md`, Inbox). The Applications
  Tracker keeps one line counting the emails that need review
  (`getUpdatesOnce`); an email table there was removed as a second copy
  of the list (`docs/screens.md`, Inbox). One pill per email kind
  (`applications/email-kinds.tsx`). No sidebar badge: one was removed; Settings > Integrations is the
  design only until the Google sign-in is built (`docs/screens.md`). Home's four numbers are all live and all links
  (KAN-342), each the app's one stat tile (`components/stat-tile.tsx`,
  KAN-828: Home's numbers, Activity's and an application's Open and Days
  Since were three looks until then; `on` picks only the fill, by what
  the tile stands on) with its glyph in a small chip of its own
  colour (KAN-423): Excellent Matches green, Saved grey, Applied violet,
  Interviewing yellow, from the matched `--color-kpi-*` set (2026-11-09:
  the tiles were tinted with the stage tints, which read as four families
  with no shared shade; white tiles with chips were chosen over a matched
  set of tinted tiles, `globals.css`); a filled
  Activity day opens a table of that day's applications. Its
  Excellent Matches reads the Best Match scores
  (`getMatches`, one read with Top Matches), and Top Matches under them lists the twelve
  best-scoring jobs as flat rows, five and then See More (KAN-828: the list
  scrolled inside its tile and took the mouse wheel from the page), with no
  score floor, each with the job card's own Save and Apply (the Auto Apply
  split button where auto apply can fill the form); its Auto Apply button picks jobs for the queue
  from the best matches auto apply can fill, each one chosen by the seeker. A job's application
  stage (`saved`, `queued`...) reaches its Save and Auto Apply buttons from
  one read per page. Auto Apply never picks a saved job for a batch; only
  the job's own Auto Apply click queues it, or the Auto Apply page's Add
  Jobs, where the seeker picks each one (`auto-apply/add-jobs-dialog.tsx`).
  That dialog is the one place several jobs are queued at once. **A row that
  picks on a click skips its checkbox by role**, never by `button`: Base UI
  draws a Checkbox as a `<span role="checkbox">` beside a hidden `<input>`,
  so a guard on `"a, button"` toggled each pick twice and only Select All
  could pick (found 2026-12-21). Its title link is no wider than its words, or
  the row's blank half opens the job. Up Next's
  resume picker stores a job's resume as the sent resume its application
  names; the extension does not read it yet (`docs/screens.md`, Auto
  Apply). **Up Next groups its rows by whether WorkIt has started each job**
  (`auto-apply/queue-table.tsx`, `groupOf`): In Progress (open in a tab,
  with the extension's live tab state, `useBrowserTabs`, or closed)
  and Queued; never a group per tab state, or a job jumps groups as its
  tab opens and closes. The header's count line (`QueueSummary`) uses the
  same rule, so change them together. **A row's
  status is one item, never a second line or an action beside it**: the
  most urgent of Posting Closed, its written questions, its tab's state,
  Tab Closed, Not Submitted (its batch tab closed before WorkIt saw its
  submit: `useClosedTabs`, KAN-512; such a row is In Progress) or Needs You, and a click on it goes where the job is finished (its
  tab, opened again if closed). A missing resume shows in the Resume
  cell, never as a status. Layers of text there (a state, an action link,
  a questions line) read as clutter. Never a column of its own for the action,
  and its rarer actions go in its ⋯ menu (`auto-apply/row-menu.tsx`),
  worded, the same three on every row (Change Resume, I Already Applied,
  Remove From Queue), never as bare icon buttons beside each other.
  **I Already Applied opens Did You Apply?** (`ApplyDialog`, KAN-818), as
  a job's own ⋯ does (`jobs/job-more-menu.tsx`), so it asks which resume
  went and marks the job applied through `POST /jobs/{id}/applied`; it
  finished the run as submitted at once, with no resume and no Undo,
  until then. **Remove From Queue is the action's one name** (KAN-818,
  `REMOVE_FROM_QUEUE` in `auto-apply/auto-apply-button.tsx`): Up Next's ⋯
  and pick bar, the Queued toggle's hover and the combined Apply button's
  menu, and each toast says "removed from the queue".
  Remove works on every row (`remove` in `up-next.tsx`: closes its tab,
  dequeues a queued job, skips a started one whose tab is closed). **The
  ⋯ column stays at the table's right edge at every width** (KAN-567),
  with an edge shadow while columns are hidden past it (`useClipped`),
  and below `@3xl/main` Match and Date Added fold into the Role cell's
  second line, and Role, then unfrozen, takes their width: the 960px
  table scrolls sideways, and until then at 1024px and below the scroll
  hid the only Remove with no cue. A role title wraps, never truncates:
  a `title` tooltip is not there for touch or keyboard. A folded column
  closes to no width rather than leaving the DOM, since the group
  heading's `colSpan` counts every column. **Several rows at once
  go through Up Next's select boxes**: while any row is picked, the
  heading's right end shows the count, Remove and Auto Apply in place of
  Add Jobs, and Select All unpicks them, as the Inbox's does; keep the
  bar to those two actions. Auto Apply sends the
  picked ids with no tab open with `run/open`, so the extension
  opens them first and nothing else in a new batch. A select box's click
  stops in its cell, or the row opens the job posting. **Auto Apply is the
  queue alone, with no tabs** (2026-12-21, the user's call: the page had
  too much on it). It had three tabs from 2026-11-23, Queue, Application
  Info and Desktop App: Application Info moved into Settings (below) and
  Desktop App's page went for the marketing site's `/download`, the one
  download page (KAN-1126), so a row of one tab said nothing and
  `AutoApplyTabs` draws none (`auto-apply-tabs.tsx`, which draws them again
  when a second page joins its `TABS`). The layout draws the frame, so a
  page under `auto-apply/` draws none; a second tab also needs the bar title
  "Auto Apply" (`bar-title.tsx`). A new page of the section is a
  tab, never a card or a button over the queue: three link cards there
  (the setup row, 2026-11-10) read as three required steps. **The queue is where a student
  manages each job**, so work a job asks for is a row's status or a notice
  over the queue, never a tab: Written Answers was a tab with a count for
  a few hours and the user took it out. It is a page under the queue, with
  its own bar title and Back, and the tabs are not drawn on it. **Application
  Info is in Settings** (2026-12-21, the user's call; `settings/application-info/`,
  `sections.ts` says why): its five parts are Settings sections under an
  "Application Info" heading in Settings' menu, each at `/settings/<part>`
  (`settings/[part]/page.tsx`, which a section's own folder wins over),
  each card an open form with Settings' Save row (`save-row.tsx`: Save off
  until a change, then Discard beside it) and Settings' own unsaved-changes
  guard, which asks before the modal closes or a link in it leaves
  Settings (`useLinkGuard` in `settings-modal.tsx`: following one unmounts
  the modal with every edit in it). Its old addresses forward:
  `/auto-apply/info/<part>` on the server, and the bare `/auto-apply/info`
  by its hash in the browser (`hashHref`), since the Chrome extension still
  opens `/auto-apply/info#writing-samples`. It worked as Settings does
  since 2026-11-24, as a tab of Auto Apply with its own menu and guard.
  **The form and
  the page go together**: a card that reads first is short and fits one
  page with the others (2026-11-23, for a day); a card that is an open
  form is tall and gets a page. Application Info sets WorkIt up, so its
  cards are forms; My Profile was what an employer sees, so its cards read
  first with a pencil (it went into Home, 2026-12-19). Never mix them: six open forms down one page is the
  long form of 2026-11-11. **Save is a button, never each pick**: these
  answers go into real applications, and an open picker can change on a
  stray click. Self-Identification alone stays closed until Show
  (KAN-550). **A screener fact's `note` is a claim about the Fill
  engine** (`SCREENERS` in `lib/autofill-answers.ts`, KAN-1037): the
  Non-Compete note says a No ticks a required box that certifies it,
  which the engine's tick rule does (fill-engine `src/tick.ts`, FACTS).
  Change the note with that rule. **Settings draws every part in one block, and a part shows
  by the column's `data-part` in CSS** (`application-info.tsx`,
  `info-part.tsx`): the three answer parts share one copy of the answer
  bank, so the block is not three sections; the parts stay mounted, so
  the menu switches them with `history.replaceState` and an unsaved edit
  survives; a part that worked out its own `hidden` from the address
  hydrated wrong when it streamed in after the address had moved, and the
  page was empty. The part's `page.tsx` draws nothing. Three short cards
  (Transcript, Writing Samples, Workday Sign-Up) share the Files & Sign-Up
  part, since a page each was a card over an empty screen. **Every card
  there has one head** (`application-info/card-head.tsx`):
  the card's glyph on the option row's grey tile, the title over its
  description, the card's actions at the right, and the body starting
  where the title does (`INFO_CARD`). A card keeps that head in every
  state: an empty one puts a bordered button in its body, never a centred
  empty state in the card's place, which made two looks in one stack.
  **The Chrome extension is asked for when a student presses Auto Apply
  without it** (`auto-apply/extension-dialog.tsx`, 2026-12-21, the user's
  call): a dialog with Add to Chrome, once a tab for a job's own Auto
  Apply and Add Jobs (the job is queued either way) and every time for Up
  Next's Auto Apply. It was a yellow notice over the queue while the
  extension was missing (`ExtensionNotice`, 2026-11-23), which the user
  found cluttered the page. An optional
  step (a default resume, the Claude MCP) shows on the rows it helps,
  never as a banner step or a header button that stays. A table row that opens
  nothing carries no `group/row`, or its frozen cell tints alone on hover.
  **Written Answers (`/auto-apply/answers`, KAN-385) saves through the
  connector's own save** (`PUT .../written-answers`, which runs WorkIt's
  answer checks): never give pasted text a save of its own, since it may
  come from any AI, and never send it to the extension; the open tab fills
  it on its own poll. A failed check is the warning amber under its box,
  never the danger red (the student fixes it; nothing broke).
  **Its one way in is Up Next's questions notice**, while questions wait
  (2026-11-23, the user's call; the setup row's cell from KAN-822, then a
  tab, were its lasting way in until then). A row's questions chip goes to the
  tab, and for a while no link reached the page, so a student without
  Claude could not answer (KAN-566); then only the notice did, so with
  nothing waiting the saved answers and their Delete were out of reach.
  **Application Info's Written Answers card closes that gap** (2026-11-27,
  `settings/application-info/written-answers-link.tsx`, in the Answer Bank part): it
  always links here, so the saved answers and their Remove are reachable
  with no question waiting. **The page says it is the Chrome extension's**
  (a quiet line under Back, with the extension's puzzle-piece glyph, as the
  card has): WorkIt Auto Apply keeps its answers on each application's page.
  never the danger red (the student fixes it; nothing broke). Each box's
  save is `secondary` until the box has text (KAN-568): a card holds
  several questions, and a brand Save under each put five on one screen.
  A question whose answer waits on an Essay fact (KAN-369: a fact the
  student's Claude asked for rather than invent) shows the question above
  its box (`answers/fact-box.tsx`), saved with `PUT .../essay-facts` into
  the experience entry it names; never into the answer box, since the
  fact is for their Claude to quote, not the answer itself.
  Every resume dialog (Did You Apply?, Tailor's Pick a Resume, Up Next's
  Choose a Resume) picks through one list, `ResumeLists` in
  `jobs/resume-picker.tsx` (KAN-360): change it there, never per dialog
  (`docs/screens.md`, Job posting page). It is flat with a type badge on
  each card, as the Resumes table is (2026-11-10; grouped by type with a
  PDF mark on every card from KAN-406 until then).
  `docs/screens.md`, Applications, has the rest.
- **Tailor is one step per view** (`(seeker)/jobs/[jobId]/tailor`,
  2026-10-26): every step opens with the same top row (`TailorBar`: Back,
  the step, its way on). Pick a Resume's Back is `BackLink`, the job's
  page on a direct visit; Choose Keywords' is `TailorStepBack`, drawn as
  `TailorBack` but changing the step in place (KAN-822). `TailorHeader` (each step's own title and the job as one line,
  `TailorJobLine`) follows it on the pick steps, and
  the review names the job the same way under the resume's name; the tailored resume's page has the slim
  `TailorReviewBar` instead (Back to Choose Keywords, `TailorBack`, the
  step, and Finish; the job in an sr-only h1), so the resume starts near the top, under its own name
  renamed in place (`ResumeTitle`). **Finish opens Your Resume Is Ready**
  (`tailor/ready-to-apply.tsx`, KAN-217): the Tracker status line, then
  Apply Yourself as two numbered steps, Download PDF and Open <Company>'s
  Application (the employer's form in a new tab, then "Did You Apply?",
  `DidYouApply` from `jobs/apply-button.tsx`, on the tailored resume),
  **whose primary button is always the next step** and takes focus
  (`useResumeDownload().pick` resolves true once the file is saved), and
  Auto Apply in a block of its own where the form can be filled. It sets
  `data-backdrop="strong"` on its `DialogContent` for the darker backdrop
  (`globals.css`). Closing it goes to the page that
  opened Tailor's route (`useBack`). Finish linked to the job posting's page
  until then, which showed nothing new and left the student with no file.
  `TailorScreen` holds the step in state, so Back keeps the pick, the
  match and the picked keywords; `?step=keywords&source=<picker key>`
  opens it at Choose Keywords (the review's Back), and a run then
  replaces the posting's tailored resume. A new step joins `TAILOR_STEPS` in
  `tailor-steps.tsx` (`docs/screens.md`, Tailor). **A pick never moves Choose Keywords' score, and nothing there picks in
  bulk**: a score that rose with each pick, and Select All, paid the student to
  claim skills the truth rule then lets a rewording name. A wait is never a
  step: the run is a loader over Choose Keywords (`TailorRunning`), since a
  Tailor step that only waited read as padding to the user.
- **A saved or applied job is off the Jobs page; the tracker holds it**
  (KAN-217). `GET /jobs` leaves out every tracked stage (saved, applied and
  after; `JobFilters.tracked_by`), and a Tailor run saves its job. In the
  browser one rule says which jobs a list shows, `jobs/feed-stages.ts`
  (tested): every list (the feed, /search, its fallback snapshot, the rail
  beside a job) lays the seeker's stage changes made after its render
  (`rememberStage` in `jobs/shown-list.ts`, kept for the tab with their
  time) over the stages it was drawn with (`drawnAt` from the page). So a
  Save takes the card off at once, its toast's Undo puts it back, a Back to
  a page Next kept shows it gone, and an unsave on the tracker brings it back
  on the next render. **Every button that changes a stage calls
  `rememberStage`**: Save and its Undo, Did You Apply?'s Yes, Auto Apply and
  its dequeue, and the dequeue's Undo. One that skips it leaves the job on the rail and its other
  buttons stale. Save says where the job went: "Saved to your Tracker."
  with View and Undo, two buttons side by side (the toast's
  `actions`). **A toast is the inverted surface** (`bg-inverse` and
  `text-on-inverse`, its buttons and cross the `inverse` variants) and stays
  8 seconds when it has an action, 5 without (`docs/design.md`, toasts). Home's Top Matches leaves saved jobs out on
  its next read, but a row saved there stays until then; its rows lay the
  changes since `drawnAt` over their stages as the feed does (KAN-828), so
  a row queued or saved keeps that stage when the list draws again.
- **A seeker page's title is in the top bar, and it has no description**
  (2026-11-02, `(seeker)/bar-title.tsx`). The bar reads the title from the
  address, so it shows before the page streams in; a new section joins `TITLES`
  there. It is the page's h1 on a section's own page, and a plain line on a page
  under it (a job, a resume, an application), which has its own h1.
  Auto Apply's tabs are one section's pages, so "Auto Apply" is the h1 on
  each (`isAutoApplyTab`, 2026-11-23), their headings h2s. Home's title
  is the greeting, which the layout reads with the account. **One h1 per view**
  (KAN-560): a job drawn beside the list on /jobs (the split view) titles itself
  h2 (`JobDetailHeader`'s `titleAs`), and a 404 under a section is the h1
  (`EmptyState`'s `titleAs`). **A modal never changes the bar title**: with
  Settings open the bar keeps the page behind's title and h1, and the dialog
  names itself; the bar said "Settings" over Jobs, and Jobs' h1 was gone. **Job search is on
  is the greeting, which the layout reads with the account; below sm it is
  "Hi, Alex" with the full line as its `title` (KAN-570), since the full line
  cut the name off in a phone's bar. **The bell shows at every width in both
  shells** (KAN-570): the phone bar dropped its logo mark (the sheet's header
  has it) to make room. **Job search is on
  the Jobs page and /search only** (`search/job-search.tsx`): in the bar it
  showed on every page, and it took the phone's magnifier and sheet with it.
  Each page's own heading and line under the bar went, about 60px a page: the
  line under Written Answers too, so that page no longer says how answers
  reach the tab. It has one short line back since 2026-11-27, naming the
  Chrome extension as its answers' source, at the user's ask: a student
  with WorkIt Auto Apply too read the page as every answer. Auto Apply keeps its queue line, which is a count, not a
  description. **The company bar does the same** (KAN-582,
  `company/bar-title.tsx`, its own `TITLES`): a new company section joins
  that list, and a company page draws no heading of its own unless it is a
  page under a section.
- **/search keeps the filter row, and shows what its words filter by**
  (KAN-308). A new search from the top bar sends only ?q, so it starts
  with no filters; the row stays on /search to narrow the results. The
  words "remote", "intern", "new grad" or "summer 2027" also narrow them,
  as the API reads them (`docs/search.md`, the facts), so each shows as a
  chip above the results (`search/search-facts.tsx`, from GET
  /jobs/search-facts) whose cross searches again without its words. A
  fact the API learns to read needs a label in `factLabel` there, or its
  chip shows the raw key. A PR removed the row on 2026-10-24 to "clear the
  filters" a search already cleared; the chips were the missing part.
- **A "Back" link to a dynamic page goes back in history when it can.** Next
  keeps no dynamic page for a link visit (`staleTimes.dynamic` is 0), but
  reuses the one it holds on a history Back. A job page's Back that followed
  its link re-ran the whole feed fetch and Best Match scoring, so the list
  seemed slow to load; `BackToJobs` now calls `router.back()` when
  `cameFrom()` is its target (`docs/screens.md`, Job posting page).
  **`staleTimes.dynamic` stays 0** (weighed for Home, KAN-425): it is one
  setting for every page, and in Next 16 `router.refresh()`, which nearly
  every save here calls after it writes, clears the client cache for the
  current page only (Next's own `use-router.md`). With 30 s set, a job
  saved or marked applied on its page would leave Home, the Applications
  Tracker and the Jobs page showing the old state for up to 30 s on a
  return. A slow page is made fast where its data comes from instead: Home's
  matches are one API call the API keeps (`docs/screens.md`, Seeker Home).
  Turning it on needs every write to call `revalidatePath` in its server
  action first, which Next's `revalidatePath.md` says clears every visited
  page from the client cache.
- **An entry's section is `EntrySection`: a fixed `Section` or "custom"**
  (KAN-498, `../docs/custom_sections.md`): a custom entry names its section
  in `custom_section_id`, and the bank sends its `sections`. `EntryFields`,
  `BankEntry` and `EntryDraft` take the section as a type parameter; intake
  works on `<Section>`, the fixed ones, and the Experiences view hands it
  only those (`isFixed`), since Scout asks about the fixed sections only.
  The editor groups and orders custom entries with `model.ts`'s `groupOf`,
  `groupsOf` and `printedOrder`, which repeat the backend's `custom_key`
  and `printed_order`: change both together. Every `ResumeCopy` carries
  `sections`, or its render prints no custom entry. **An entry's draft
  holds its fields and bullets only** (`draftOf`): it copied `resume_ids`
  and `copy_group` too, the edit's PATCH sent them, and the API, which
  refuses any other key, answered 422 to every edit of a saved entry
  (2026-11-05).
- **Every resume write clears the router's copies, but the editor's saves
  never do** (KAN-443). A Back to the Resumes page showed the list from
  before an edit, rename or delete. Each write action in
  `lib/built-resume-actions.ts` and `lib/resume-actions.ts` calls
  `resumesChanged` or `revalidatingResumes` (`lib/resume-revalidate.ts`)
  once it worked. **In Next 16.3 any `revalidatePath` in an action also
  renders the current page again in its answer, whatever path it names**
  (`revalidate.js`: "TODO: only revalidate if the path matches"), so:
  the editor's per-edit saves (`saveLine`, `updateChoices`) and Fit never
  call it, or every edit would compile the PDF again and hold the save
  queue behind it; they, the Tailor run and Generate (route handlers, whose
  revalidation never reaches the browser), call `markResumesStale`
  (`lib/resumes-stale.ts`), and the Resumes list reads itself again on
  mount when it is set. A screen whose write already revalidates calls no
  `router.refresh()` after it (the editor's title, the upload's page),
  which would render the page twice. A resume page's Delete (the ⋯ of the
  editor and of an upload's page) passes `leaving`: rendered again, the
  upload's page is a 404 and the editor's reads a resume that is gone
  before the push. So the editor's Make Primary and Rename compile the PDF
  once on the server, as its rename always did.
- **A resume looks and acts the same on every page that shows it**
  (KAN-825), through three shared pieces; a new place that shows a resume
  uses them, never its own:
  - **One Primary mark, `PrimaryBadge`** (`components/resume-row.tsx`): the
    table row, a grid card's page corner, the resume pickers and
    Experiences' resume filter. A resume's own page has the star instead
    (`PrimaryStar` in its title, 2026-11-19), filled on the primary and a
    Make Primary button on any other, as a Google Doc's star.
    `wordClassName` says where the word folds. There were five: the badge,
    a black disc, a star with the word, a bare purple star and nothing.
  - **One rename in the lists, `RenameField`**: the name's field in its
    own place with Cancel and Save (a card edited in place), Enter and
    Escape, in the table row and the grid card. There were four. **A
    resume's own page renames in its title** (`ResumeTitle`'s
    `TitleField`, 2026-11-19): the name itself becomes the field, in its
    own words and size, as a Google Doc's title does, with no buttons;
    Enter or a click away saves, Esc puts the name back. KAN-825 gave the
    title `RenameField` too, and the user found it a different editor
    opening in the title's place.
  - **One title row on both resume pages, with no ⋯** (2026-11-19, after
    Google Docs and Drive: the editor is the document, Resumes the drive):
    `ResumeTitle` (the name, an h1 at `text-heading`, renamed in place, and
    the star), then an upload's date, the filled Download, and on an
    upload's page alone its trash (`ResumeDelete` in
    `resumes/[resumeId]/resume-menu.tsx`, which asks first): an upload's
    page is a file's preview, and a built resume is deleted from Resumes,
    never mid edit. The editor's toolbar has a ? for Take the Tour (the Getting
    Started walkthrough, `docs/editor-walkthrough.md`), before the panel's
    button. KAN-825 put Rename, Make Primary, Take the Tour and Delete in a
    ⋯ after Download (the list's `RowMoreMenu`); the title and the star do
    the first two, and onboarding's review lost its ⋯ the same way.
    `TitleRowProvider` keeps the line under the title, where a failed
    rename, Make Primary or Delete shows. **`RowMoreMenu` hands no focus
    back to ⋯ after Rename** (`finalFocus`): a list's row keeps the
    button, and its focus return took the focus from the new field.
- **Every other seeker Back goes to the page that opened it**
  (`(seeker)/back-link.tsx`, KAN-363): `BackLink`, or `useBack` for a
  control drawn its own way (the editor's phone arrow), given the page's
  parent for a direct visit. A page whose parts are pages passes
  `within`: its Back goes to what opened the page, never a part.
  Application Info used it until it became a tab of Auto Apply
  (2026-11-23), which has no Back; nothing passes it now. The scroll memory records each page's opener
  (`openerOf`, sessionStorage, the last 50 pages) on every forward arrival
  and never on a return, so a detour and the browser's Back keep it. A
  new Back control uses them, never a fixed `href`; a new seeker page a
  Back can name joins `PAGES` there. Each Back named its parent until
  then: an application opened from the Calendar went to the tracker, a
  resume opened from Experiences to Resumes. Not the job page
  (`BackToJobs` skips the rail's job-to-job clicks to the list), a 404's
  or placeholder's way out (no page to go back to), or a step form's
  Back (the step before): Tailor's review passes its step before to the
  phone arrow (`phoneBack`, `useTailorBack`; KAN-574), and Choose
  Keywords' Back is Pick a Resume. Tailor's first Back is `BackLink`, not
  `BackToJobs`: Tailor opens from the job's page (KAN-822).
- **A job posting's page has a rail of jobs beside it** (KAN-297), drawn by
  `(seeker)/jobs/layout.tsx` so it survives job-to-job navigation. It reads
  the list `FeedList` last showed (`jobs/shown-list.ts`); a new list screen
  whose cards open job pages writes it the same way, or the rail shows the
  last /jobs or /search list (`docs/screens.md`, Job posting page). Its rows are
  `CompactJobCard`, which a new compact list reuses. Every
  reader that pages a list of roles goes through `nextPage`
  (`jobs/list-pages.ts`), which picks the action for the list's order and
  counts the offset; the feed and the rail each had a copy until the
  KAN-297 review. A list kept for the session builds on `sessionStore`
  (`jobs/session-store.ts`), as the feed's Load More pages and the rail's
  list do, and ages by `LIST_FRESH_FOR`. The rail checks its list's age on
  every job opened and whenever it goes stale, not once: checked on mount
  only, it sat on its skeleton for good once the list passed its age,
  since it stays mounted. On /jobs it fetches nothing, so a stale list stays
  shown there. **The rail's Load More keeps its pages in `feed-pages`**, which
  `RememberShownList` adds to the first page: written alone, the first page
  cut the list short on Back. It scrolls to the open job only when the job
  changes or the list lands, never on Load More.
- **The Card View is archived; the split view is the only view**
  (`CARD_VIEW_LIVE` in `jobs/view.ts`, false; the user's call,
  2026-12-21). The large cards never got a width that held across
  screens: they ran to 1,700px on a wide window, and a column beside
  them (KAN-1132, built and not merged) or the 224px sidebar (KAN-1133)
  only moved the stretch to another band of widths. Off, `readJobsView`
  returns the split view whatever the cookie says, so an old `cards`
  cookie opens the split view, and `ViewSwitch` draws nothing on /jobs
  and /search. Below `@4xl/main` the split view is the list of compact
  cards, as it was. The Card View's code, its frames
  (`JobsListFrame`'s cards branch, `search/search-list-frame.tsx`), its
  fallback and the cookie stay, and the notes below on the Cards view
  describe it as it draws when shown. Set the constant to true to bring
  it all back at once.
- **The Jobs page's Split view is the job page's frame** (KAN-519,
  `docs/screens.md`, Jobs page): the layout draws the header and rail, /jobs
  draws only the first job, and a click opens that job's page, so Best Match
  is never scored again per click. Never draw the open job with a query on
  /jobs. The choice is a cookie (`jobs/view.ts`), since `?view=` belongs to old
  links. **The switch changes the view in the browser, with no request**
  (`jobs/view-store.ts`, KAN-916): it writes the cookie with
  `document.cookie`, and every part that differs between the views reads
  `useJobsView(drawn)`, starting from the view the server drew. It set the
  cookie in a server action, and an action that sets a cookie draws the
  whole page again: the shell, the layouts and the list, Best Match scored
  again (0.6 to 3 s and 8 to 15 API calls per switch, 2026-11-18). **/jobs
  draws both views from one list** (`jobs/list-views.tsx`): the page reads
  the list once and hands it to `ListViews` with what only the server draws
  (the empty and error states, and in the split view the open job, which
  `fromList` gives the list row's score: `jobs/[jobId]/job-view.tsx` skips
  `/match`, the built resumes and `/applied`, 5 reads where there were 8).
  A switch to the split view from a Card View the server drew reads the
  open job alone through the server action `openJob` (`jobs/open-job.tsx`,
  which returns the job's page). Never set the cookie on the server again,
  and never make a view read the list itself. **Still open:** on a hard load
  of the split view the rail is a skeleton until the page's script runs
  (it reads the list from sessionStorage, written by `RememberShownList`);
  drawing it on the server needs the rail inside the page on /jobs, which
  waits on KAN-917's rail rewrite. A height set with `flex-1` on the same element does nothing: the frame
  needs `flex-none` at its fixed height, or the rail grows with its list and
  never scrolls. It is one panel in the page's gutters, after Simplify's,
  rounded at the top and open at the foot of the window, with the job's card flat inside it and no rule under the filters.
  In the panel each job in the list is a card of its own in `border-surface`,
  the open one in brand (`SPLIT_ROW` in `jobs/jobs-rail.tsx`, 2026-11-03).
  The panel's edge, the list's edge and the rule under the job's action bar
  are all `border-surface` (2026-11-09); rules inside the job's own content stay light.
  **The split view fills the width beside the rail** (KAN-1069; at most
  86rem, centred, from 2026-11-09), **and its list takes what the job's
  768px pane leaves**, 320px to 544px, the pane the rest: the job's panel
  fills it, its description held to 736px; each list card shows its score
  as a small tile (`MatchScoreTile`), as the large card does, without the
  reasons, and names the band alone ("Excellent", `matchBand`: the whole
  tier ran past the 88px tile, 2026-12-13), with the pay as a neutral tag
  (`docs/screens.md`, the compact card); a card under 26rem shows the ring alone under Save and lets its
  title take three lines (`MatchScoreRing`, KAN-917), since at the 320px list
  (a 1180px window) the tile left the title about 64px ("Business Develop…").
  The card is its own `@container/card` with the grid inside it: a container's
  own classes cannot ask its width. **The split view's job pane is `relative`** (2026-11-09): a screen-reader
  label in the description, absolutely placed, was placed against `<main>`,
  past the frame's `overflow-hidden`, and the whole page scrolled into
  blank space under the split view. Anything absolutely placed in a frame
  that clips must have a positioned ancestor inside that frame.
  **Only the split view has a rail** (2026-11-09, `JobsRailFrame`): a job
  opened from the Cards view or Home is its page alone, with Back.
  From KAN-297 it drew the rail of jobs on its left too, and the user saw
  Cards open into what looked like the split view, the two views mixed.
  **/search's split view is the same frame** (KAN-917): `search/layout.tsx`
  draws `JobsRailFrame` as the jobs layout does, /search draws only the first
  result and hands the list to the rail with the search's count and fact
  chips (`count` and `facts` on the shown list), and the frame draws the
  search's own header (`SearchTopRow`: the field with its words, the count,
  the switch; the filters with no Sort; the chips under them, FeedHeader's
  `below`) on /search and beside any job opened from it, where it reads them
  from the shown list. A pick there goes to /search (`list` on `JobFilters`).
  Keep `search/layout.tsx` the same as `jobs/layout.tsx` (`FilterOptionsProvider`,
  the cookie's `view`): the first result opened mounts the jobs layout's
  frame in its place (they are different segments), so the two must draw
  the same, and the rail takes back its scroll on the remount
  (`railScroll`). It also makes `jobs/(list)/layout.tsx`'s per-visit reads
  (`ListDataProvider`, no bank prompt), so **/search draws both views from
  one read too**, through `ListViews` (`count`, `facts`, `above`, `heading`
  are its search's props) and its own Card View frame
  (`search/search-list-frame.tsx`): its switch is instant as /jobs's is.
  The split view waits for the count, which lands in the frame's header
  with the list; the Card View streams it in its own row. The open result
  passes `fromList` as /jobs's does: its row's score, not scored again, the
  same as a switch's `openJob`. Until KAN-917 /search's split view
  was a list alone named List View (`listOnly`), half a 1440px window empty,
  and a job opened from it dropped the list; the switch now says Split View
  on both pages.
- **The split view's list after a trial of two looks** (2026-12-13 to
  2026-12-14, after the user set it beside Glassdoor's): a switch drawn
  under `next dev` showed a "new" look beside the current one, and the
  user kept one change from each. **The list's cards stay edged and
  rounded** (`SPLIT_LIST`, `SPLIT_ROW`): flat rows under hairlines lost,
  since the edged cards are the Cards view's own. **The list card's title
  is 600**, the weight `text-subtitle` and `docs/design.md` give a title;
  at `font-medium` (450) it read as barely heavier than the company under
  it. **The list heading has a rule** (the user's ask, 2026-12-14): it
  runs on as the job bar's rule, so the two read as one band across the
  panel, and the cards scroll under an edge, where they were cut off with
  no line. The list's edge is the scroller's, so it starts under that
  rule and the rules meet in a T, never a "+" (`docs/design.md`). **The
  job's buttons stay in the pinned bar** (the user's call, 2026-12-13):
  the trial first moved them under the job's title and facts, Auto Apply
  first, and showed the bar's copy only once those scrolled away; the
  user wanted them fixed at the top, where they were. The switch, its
  cookie and the `new-look` variant are gone.
- **The Cards view fills the page's column** (`max-w-dashboard`,
  2026-12-16, as /search's does), and a wide card is shorter, not
  emptier. **From 102rem of page it stops at 80rem beside a right
  column** (KAN-1132, 2026-12-21, `jobs/feed-columns.tsx`, on /jobs and
  /search alike): 1632px of page, a 1728px window less the 88px rail and
  the page's 8px scroll bar. The column is 21rem, Home's, sticky level
  with the search row, and holds the student's search
  (`jobs/feed-aside.tsx`): the Auto Apply queue (how many wait, how many
  need the student, the newest three, read once a request with the
  sidebar's count through React's `cache`, `getQueuePreview`, and again
  on a stage change, as the badge is) and Recently Viewed (KAN-1070's
  five, from this browser). The breakpoint is where the cards keep one
  row of facts beside it (1208px, 241px tall); narrower, the column
  would squeeze them to two rows (295px), which took out the 2026-11-09
  column (below), so below it there is no column and the cards fill the
  page. With it, a 1920px window's card was 1760px wide, its title and
  match tile about 1,500px apart; with the cap it is 1280px, and the
  room past both columns stays on the right (KAN-1069). The feed's
  sticky header bleeds only into the 24px gap on its right
  (`BESIDE_ASIDE`), or its white band and rule crossed the column. The
  split view has no column. Measured 2026-12-21: 1280 x 241 at 1800 and
  1920, 1208 x 241 at 1728, the column hidden and cards full width
  (241px) from 1366 to 1720. From 2026-11-09 it stopped at 1008px (`max-w-feed`), since a
  card 1376px wide set its two rows of facts about 1,000px apart; that
  left 448px of bare ground on the right of a 1512px window, which the
  user disliked. Now, on a card wider than about 1190px, the six facts
  stand in one row (`ONE_ROW_FACTS`, from 800px of facts): Location 2
  shares and the five after it 1 each, so their columns start at even
  steps (266px, then 145px at a 1512px window; 2026-12-19). Salary had
  1.6 shares of its own until then, to fit "$105.4K - $155K/yr", and its
  columns started 131px and then 196px apart, so it looked pushed left
  (the user's catch): **a wide column goes at a row's start or end, never
  its middle; shorten the value before widening its column.** So
  `formatSalary` writes a range short ("$105K–$155K/yr", 108px at most),
  on every screen. Equal columns for all six cut nine places at 1512px.
  From 1024px of card the match tile is a
  320px row, the 88px ring beside the tier and the reasons (`MatchRail
  rowWhenWide`, the Jobs page's cards only): stacked, a tile with three
  reasons needs 224px, and the one-row body is 199px, so it made its card
  taller than the rest. The tile turns before the facts do, so a stacked
  tile never stands beside one row. Measured: 241px a card at 1366, 1440,
  1512 and 1920px windows, 295px at 1024 and 1280px, with only a street
  address cut at 1440px and up; at 1366px six of the longer salary
  ranges are cut by a few pixels too (measured 2026-12-19).
  Below 448px of facts (two columns, a phone's or a tablet's card) a
  value wraps again, since those cards differ in height anyway by their
  titles and buttons. **A Cards view card is the job's own
  header card** (`components/job-posting-card.tsx`, 2026-12-16): the
  40px logo, the company at 16px with the posting's age as quiet text
  after it, Save and "⋯" at the top right, the title, the buttons with
  the way to apply first and Tailor second, then the header's six named
  facts under a rule (`JobFacts`), with the match tile beside all of
  them (`MatchRail` with `p-0`, as in the header). At 944px (the old
  column) the logo, the buttons, the facts and the tile stood at the
  header's places, and the card was 4px shorter: its title is `text-title`, since a list of
  `text-heading` titles would be a page of h1s. Before, the card had a
  look of its own (an 80px logo tile, a green age badge, bare values
  beside glyphs, the buttons at its foot), so a student who opened a job
  met a second layout for the same facts. **Every card in a list is one
  height** from three columns of facts up (295px with two rows, 241px
  with one): each fact is one line, cut short (`JobFacts oneLine`), and
  "+N more" is never cut. Wrapped, "Huntington
  Beach, CA +1 more" made its card 24px taller than its neighbours. A cut
  fact shows no hover text, since the click layer sits over the facts;
  the job's own page shows it whole. Below a 768px window the buttons
  wrap and heights vary a little, as the header's do. **A card's height
  is its body's, never its rail's**: each reason is a short label from
  the API (`text`, its sentence in `detail`, the tooltip; matching's
  CLAUDE.md), cut at two lines in case, and the tile stretches to the
  body. **The card follows four rules**, taken
  from Jobright's card without its look (2026-11-09): one main fact per
  area (the score is an 88px ring over its tier on an inset `bg-well` tile,
  not a 64px ring behind a rule; the ring, the tier in 14px ink and the
  13px reasons sit centred as one block down and across the tile, the
  reasons' rows left-aligned inside it, with no rule); labels, not sentences; one strong action
  (Apply Now), two labelled ones (Auto Apply, Tailor) and quiet verdicts
  (Save in IconButton's round `soft`; Not Interested and Ask Scout are not
  drawn while `NOT_INTERESTED_LIVE` and `ASK_SCOUT_LIVE` are off, since a
  dead button in every card's row is one more thing to look past). **A card carries no "Auto Apply" chip** (removed 2026-12-05,
  KAN-1028): the chip marked the jobs Auto Apply can fill, which was worth
  scanning for when it filled few hiring systems (2026-11-09), but by the
  Dec 5 scrape it filled 89% of job postings, so it sat on nearly every
  card and said nothing the Auto Apply button doesn't. Bring a mark back
  only for the exception (a job it can't fill), never for the common case.
  **An icon button has a circle only on the page ground**
  (2026-11-09, the user's rule; the ground is white since KAN-1107, and
  the circle's edge still marks it): there it is IconButton's `soft`, round
  with a secondary Button's white fill and `border-surface` edge (the Jobs
  page's and the Tracker's Clear Filters and All Filters). On a white card,
  header or panel it is a bare glyph, `quiet` (a card's Save and "⋯",
  Tailor's Undo All): a white circle on white only repeated the surface.
  **A card's quick verdicts sit at its top right** (Save, then "⋯", with
  Ask Scout and Not Interested there while their flags are on), apart from
  the action row's steps toward applying (Tailor, Apply). **One Apply on a
  job Auto Apply can fill** (`jobs/apply-split-button.tsx`, after
  Simplify's): a split button whose main part is always Auto Apply, the
  user's choice, and whose arrow opens Auto Apply and Apply Manually, each
  with a line on what it does; it shares AutoApplyButton's hook
  (`useAutoApply`) and Apply Now's "Did You Apply?" (`ApplyDialog`), and
  `Button`'s `segment` draws its two parts. Any other job keeps Apply Now.
  **"⋯" holds I Already Applied and Share** (`jobs/job-more-menu.tsx`),
  drawn with the menu's own rows as Up Next's ⋯ is (KAN-818);
  Report This Job Posting waits on a table to keep reports in, and Hide
  This Job on Not Interested being stored. Not taken: a dark
  tile, capitals, a green action. Compact cards keep `ui/fact.tsx`'s
  small glyph and value facts; the Cards view's `size="md"` ones
  (`JobFactGrid`) went with the header's look. At 208px the rail's
  reasons ran to four lines, the rail stood taller than the body, and the
  spare room fell under the buttons. A right column of the Auto Apply queue beside the
  cards was tried the same day and taken out: it took no width from a card
  on a wide window and squeezed one to two button rows on a 1280px one,
  and the split view had no room for it. The queue's status is the count on
  the sidebar's Auto Apply row instead (`(seeker)/queue-badge.tsx`). A
  right column came back on 2026-12-21 (KAN-1132, above) only from the
  page width where it takes no row of facts from a card.
- **The feed's loading state is its last first page** (KAN-287,
  `jobs/feed-fallback.tsx`): `FeedList` keeps the first page it drew as a
  snapshot (`jobs/feed-pages.ts`), and the Suspense fallback draws it while
  the server fetches the fresh one, so any visit to /jobs paints cards at
  once; the skeleton shows only without a snapshot for the query. A return
  adds the kept Load More pages; a fresh arrival still drops those and shows
  the first page alone (asked for 2026-10-10). The snapshot lives apart from
  the kept pages so that dropping one never drops the other, and only a
  fetched page dates either: a rewrite on every mount would restart
  `LIST_FRESH_FOR` and keep stale pages alive for good. **A wait past five
  seconds says it is still working** (`jobs/still-loading.tsx`, KAN-916),
  in the Card View's fallback and the split view's rail: a skeleton alone
  once held 49 seconds and never said so. Best Match says it is scoring.
- **Saved Filters is a menu in the Jobs page's filter row, after Sort**
  (KAN-1104, 2026-12-19, `jobs/saved-filters.tsx`). It replaced Job
  Preferences, the one saved set Settings and My Profile showed: a student
  keeps up to five named saved filters (`MAX_SAVED_FILTERS`), one the
  default, and picks one, saves the row's picks as new (named in a
  dialog), updates the one in use when the row has changed, renames,
  deletes and makes one the default, all from the menu. It is the app's
  `DropdownMenu` with a radio group, `facetClasses` on its trigger, the
  `RowMoreMenu` pattern for opening a dialog after the menu closes and the
  resumes' `DeleteDialog`: no look of its own. **The list is read once per
  visit** (`getSavedFilters` in `jobs/layout.tsx`, `SavedFiltersProvider`),
  and each write's answer is the whole list again, kept until the layout
  reads it anew. **Which saved filter is in use is worked out from the
  row**, never stored: the one whose picks equal the row's
  (`sameSavedFilters`, which skips Date Posted and Auto Apply Supported,
  never saved), else the last one picked, which then offers Update.
  Picking one keeps the row's Date Posted and Auto Apply Supported
  (`withSavedPicks`). Save as New wants a pick a saved filter keeps
  (`holdsSavedPicks`). **It took a facet's room**: below 29.75rem of the
  row it is an icon, and every facet past Sort shows 12.5rem later (one
  192px facet and its gap), so on most laptops Job Type moves into All
  Filters, whose count shows its picks. Settings' `/settings/preferences`
  redirects to `/jobs` (`next.config.ts`).
- **A filter or sort change on /jobs asks the API for its list alone**
  (KAN-916, `jobs/list-data.tsx`). What no filter changes is read once per
  visit in a layout, which Next draws again only on a hard load, a
  refresh or an arrival from another page, never when the address's query
  changes: the filter row's options in `jobs/layout.tsx` (in either view,
  since the split view's header stays beside a job's page), and the stages,
  tailored resumes, account type and bank prompt in `jobs/(list)/layout.tsx`,
  a route group so a job's page reads none of them. The page read all of
  them on every change: 8 API calls in the Card View, about 14 in the split
  view. A new read the list needs goes in a layout's context, never the
  page, unless the filters change it. Within a visit they go stale on
  purpose: a stage set in the tab is laid over them (`drawnAt`), and
  `router.refresh()` reads them again. **A filter and a sort both replace
  the address** (`jobs/filters.tsx`), so Back leaves the list whatever was
  picked on it: the sort pushed until then, and Back stepped through the
  orders but skipped the filters.
- **Promote to `src/components` on the second consumer**, not in anticipation;
  anything used by one route stays beside it (the per-route `icons.tsx`).
- **`src/components/ui` is hand-written and is what screens import.**
  `src/components/shadcn` (and its `hooks/`) is vendored by `shadcn add` and
  regenerated in place, so a hand edit there is a fork. shadcn's colour roles
  and stock text sizes are aliased onto WorkIt's tokens at the bottom of
  `globals.css`; fix the mapping there, not the component.
  **The dialog is a fork** (KAN-820, `docs/shadcn.md`): its title is
  `text-title` by itself, so a call site passes no size or weight, and
  what sits between a dialog's header and footer goes in `DialogBody`, the
  one part that scrolls, so the buttons stay on screen. A dialog that
  scrolled whole took its Save below a 700px window. **It is one clean
  sheet** (KAN-1138, `docs/design.md`, "Dialogs"): a call site adds no
  border, fill or padding of its own to a dialog's header, foot or list;
  rows come from `components/dialog-rows.ts` and scroll lines from
  `ScrollEdges`. **Read
  `docs/shadcn.md` before running any `shadcn` command**, and run it from this
  folder: `components.json` differs from a stock install and re-running `init`
  silently undoes it.
- **One Button, `ui/button.tsx`**, the only place button classes are written;
  it answers to shadcn's variant names so pasted shadcn code composes.
  `shadcn/button.tsx` re-exports it and an ESLint rule keeps app code on the
  canonical path (likewise `badge` and `card`). A control's styling belongs in
  its component, not at the call site. **Four looks, three heights**
  (KAN-1138, `docs/design.md`, "A button has four looks"): `default` for the
  one main action, `secondary` for any other, `ghost` (grey text) for a small
  one, `destructive` for a delete; and no size (36px), but `field` (42px) on
  one line with a text field and `lg` (48px) on a page that stands alone.
  Never add a look or a height for one screen: ten of each left one job
  wearing several, and a dialog's 42px button read as more important than
  the page's own 36px one. **A button's label never wraps**
  (`whitespace-nowrap` in its base, KAN-572): a row too narrow for its
  buttons wraps the row (onboarding's footer), never a label, which made a
  48px button 68px tall.
- **Icons are Phosphor's, from `@phosphor-icons/react/ssr`** (KAN-350),
  through the wrappers in `components/icons.tsx` or a route's own
  `icons.tsx`. Lucide is gone (it read as every AI app's default) and the
  lint refuses `lucide-react`, and Phosphor's main entry too: its icons read
  a React context, so a server component that imported one would fail.
  Phosphor adds no `aria-hidden` and fills by `weight`, never by a `fill`
  class, which paints the whole glyph. Every glyph draws about a 2px line
  at `size-4`, not Phosphor's 1px: one rule in `globals.css` thickens them
  (KAN-365), and `custom-icons.tsx`'s `STROKE` matches it. A glyph
  Phosphor lacks goes in `components/custom-icons.tsx` with all its
  weights (`docs/design.md`, Brand and icons). **A Phosphor glyph ships
  regular and only the weights `components/icon-weights.ts` names for it**
  (KAN-801): `scripts/phosphor-weights-loader.cjs`, a Turbopack loader set
  in `next.config.ts`, cuts the rest from Phosphor's table on the server
  and in the browser, and light and thin are never kept. A glyph drawn at
  a weight not listed draws nothing, so a new `weight=` (bold, fill or
  duotone) adds its glyph there. `icon-weights.test.ts` reads every
  `weight=` in `src/` (imports from `@phosphor-icons/react` and its
  `/ssr`) and fails until it is listed, or when a listed one is no longer
  drawn; a weight set on a variable (`const Caret = up ? CaretUpIcon :
  CaretDownIcon`, or `weight={look.weight}`) joins the test's `INDIRECT`
  with the glyphs it can be, and the weights too when they come from a
  variable. The loader stops the build if a new Phosphor release changes
  the table's layout, so a Phosphor update means checking the loader.
  WorkIt Auto Apply's window builds its own bundle without the loader, so
  it keeps every weight. **The bundler takes
  `icons.tsx` whole**, every glyph in it, however few a file
  imports, since its wrappers are one module. So a client component the
  root layout mounts, or one a marketing page draws, never imports from
  it: it draws Phosphor's glyph itself (`ui/toast.tsx`'s close button,
  Scout's animation's), or the sparkle from `sparkle-icon.tsx`. The
  toast's one `CloseIcon` loaded it on every page, and the Resumes and
  Auto Apply animations' sparkle on their feature pages.
- **An icon's colour says its job** (`docs/design.md`, Components): black to
  click, purple when on, grey for information. Never set a clickable icon to
  `text-ink-meta`.
- **A bare glyph button takes `place`, never a size class** (2026-11-12,
  `docs/design.md`, Components): `heading` at a card's heading (20px
  glyph), `row` everywhere else (16px), both 32px round, Experiences' look.
  Each call site picked its own size, and Close ran from 24 to 36px.
- **A tooltip only where the glyph could mean two things, after 600ms**
  (2026-11-12, `docs/design.md`, Components, has both lists). Close, Back,
  ⋯, Undo, arrows, a drag handle and a job card's Save take
  `tooltip={false}` on `IconButton` and no `Tip`; the aria-label stays.
  With a tooltip on every icon and no delay (`TooltipProvider` had
  `delay = 0`), a pass over close icons opened each in turn, and a scroll
  on the Jobs page opened one under the pointer that rode up over the
  sticky filter bar. Never set the delay back to 0.
- **Contrast is measured on white and on `well`** (KAN-555,
  `docs/design.md`, Components): a word 4.5:1, a live glyph or chart mark
  3:1. `ink-faint` and `ink-subtle` never colour a word or a live arrow (a
  resting sort chevron, a dropdown's arrow are `ink-meta`), and
  `--color-positive` never sits under a word or a white glyph: the green
  button and done discs fill with `positive-ink`. A new grey or green is
  checked against `--color-well` (#f5f5f5, the old ground and the darkest
  surface words sit on) too, where `ink-faint` is 2.85:1.
- **A form's buttons sit by its kind** (`docs/design.md`, Components): a
  page or Settings form left, Save first; a dialog or a card edited in place
  right, Save last; a wizard Back on the left and the forward button on the
  right (KAN-565). A disabled filled button is grey (`ui/button.tsx`,
  DISABLED_FILL), never a faded brand fill, and a lesser action beside a
  button is `variant="ghost"`, never brand text.
- **A delete's question answers with `ConfirmButtons`**
  (`components/ui/confirm-buttons.tsx`, KAN-817; `docs/design.md`, "A
  question before a delete"): Keep It first, the red act last, in a dialog,
  a popover, a bar across a dialog's foot, a line or a Settings step. The
  way out always says Keep It; Discard Your Changes? alone says Keep
  Editing. The red button sat first in some shapes and last in others, so
  on Resumes it changed sides between deleting one resume and several.
  Never draw a delete's two buttons by hand.
- **Anything clicked or picked is medium (450, `--font-weight-medium`; 500
  until 2026-11-10, which read thick beside Jobright's)**: buttons, chips,
  segmented controls, filter options, and shadcn's menu, select and
  combobox rows, which `globals.css` sets by `data-slot` since they set no
  weight of their own (KAN-365). One exception: a filter or sort trigger
  (the row over the Jobs page, the Tracker's and the Resumes tab's) is
  regular, 400, as Jobright's are (2026-11-10). `text-title` is 600; 700
  names a page only. Regular text is 400
  (`--font-weight-normal`, Inter's own, as Jobright's), and the page keeps
  the Mac's own smoothing: no `antialiased`, which drew every word thinner
  (2026-11-10). The four weights and their jobs are in
  `docs/design.md`, Type weights, and on `/design-kit/type`.
- **Reading text is 12px or more** (KAN-554, `docs/design.md`, Type sizes):
  a sentence, hint, error, status or group name is `text-note` or larger;
  `text-meta` (11px) is for dates, counts, file facts and captions. The lint
  fails `text-meta` on a `<p>` and on an element with an `id` or
  `role="alert"`/`"status"`, so meta on its own line is a `div` or `span`.
- **One mark for Scout and AI, `SparkleIcon`**
  (`components/sparkle-icon.tsx`, which `icons.tsx` re-exports; KAN-257):
  every Scout or AI control, and Scout's mark in the chat and
  the panel header, draws it. An ESLint rule refuses Phosphor's sparkle
  imported anywhere else; a hand-drawn sparkle beside Lucide's had given
  the assistant two marks (`docs/design.md`, Brand and icons). Tailor My
  Resume on a job's card and page is the one exception (`TailorIcon`,
  KAN-518): beside Ask Scout, a second sparkle read as a second assistant.
- **A match score is red, orange, yellow or green, only through `matchColor()`**
  (`lib/match.ts`, KAN-518; `docs/design.md`, Colour): a magenta ramp said
  nothing about the fit, so the score now shares hues with the stages. The
  ramp's pink lives on as the marketing pages' `--color-updates`: a landing
  scene takes that, never a `--color-match-*` token, which turned amber
  there when the bands changed. **Weak is red** (`--color-match-weak` is
  `--color-danger`): KAN-569 drew it in neutral ink while the cut-offs are
  placeholders, and the user brought the bands back on 2026-11-03, since a
  black ring read as a fault. Since 2026-11-10 there are four bands: Weak
  (under 40) red, Fair (40 to 64) orange, Good (65 to 79) yellow,
  Excellent (80 up) one green; Strong merged into Excellent, and with Weak
  at 0 to 64 every card in the feed drew red. Keep all four coloured.
- **A button is a rounded rectangle; a pill is a chip** (`ui/chip.tsx`, KAN-251).
  Pick a button's size by where it sits (`docs/design.md`, Components). A
  `className` on a Button or Chip may place it or colour a state, never change
  its height, padding, radius, type size, line height or border width: the
  `no-restricted-syntax` rule in `eslint.config.mjs` fails the lint on a plain
  string class. It cannot read a class built in `cn()`, a template string or a
  variable, so keep overrides out of those too. A new box is a new size in the
  component.
- **A target is 24px or more, and 44px under `pointer: coarse`, set in the
  part** (KAN-557, `docs/design.md`, Components): the `hit-area` utility in
  `globals.css` on Button, IconButton, Chip, SectionLink and
  SegmentedControl, rows that touch growing to 44px on touch, and the
  vendored checkbox, switch and menu rows by `data-slot`. A call site never pads or widens a target by hand. The part
  writes `relative` beside `hit-area`, so a call site's `absolute` still wins
  through `cn()`. Never put `hit-area` on an element with a control inside
  it: its `::after` paints over the inner control and takes its presses
  (RemovableChip's pill, whose cross is the control).
- **A field, a radio or an answer tile comes from `ui/`** (KAN-559,
  `docs/design.md`, Components): `TextField` (`size="lg"`, `labelIcon`) or
  its bare `TextInput` under a heading, `TextAreaField` (`grow`) or `TextArea`,
  `ui/radio-row.tsx`, `ui/choice-tile.tsx`, `DateField`, `MonthField`. A
  screen never writes its own `<input>`, `<textarea>` or `FIELD_CONTROL`
  string; the few that must are named there, and a new one joins that list.
- **Nothing bounces at a scroll's end** (2026-11-02, `globals.css`): the
  document and each shell's `<main>` take `overscroll-y-none`, Y only so the
  trackpad's swipe back works, and a scroll box inside a page takes
  `overscroll-none`, never `overscroll-contain`, which still bounces inside
  itself. The resume editor's `data-no-bounce` was the first of these; the
  rule now holds for every page.
- **There is one scrollbar, in `globals.css`**: a 4px thumb on no track, shown
  while the pointer is over what it scrolls. macOS's own bar drew a grey rail
  over the job list's rows. Never set `scrollbar-width` or `scrollbar-color` on
  an element, but for `none`: Chrome then drops these rules there.
- **Every white block on a seeker page is `ui/card.tsx`** (KAN-558): Home's
  tiles are `tone="tile"`, a whole-card link is `href`, a pill in a card is
  `<Badge variant="tag" pill>`, and the title is `SectionHeading` (16px at
  600, company pages included). Three hand-built card kinds drifted apart in
  corner, edge, shadow, title and gap before; never build one from raw
  classes (`docs/design.md`, The two shells). **No section heading copies
  `SectionHeading`'s classes or is bold, and its glyph is `ink-meta`**
  (KAN-821, `docs/design.md`, Hierarchy): about a dozen copies, the job
  page's 700 headings and their purple glyphs drifted apart. Page spacing
  is one rule too: `py-6` under the bar, `gap-6` between groups, `gap-4`
  between cards, and a `loading.tsx` at its page's width.
- **Build class strings with `cn()` from `@/lib/cn`** (a re-export of
  `src/shared-ui/cn.ts`, which WorkIt Auto Apply's window uses too). Plain interpolation
  leaves both conflicting utilities in the attribute and the stylesheet's
  emit order picks the winner. `cn()` cannot merge across groups (`border` and
  `border-t-*` both survive), which is why `ui/card.tsx` sets its accent edge
  one side at a time.
- **Tailwind v4 is configured in `src/app/globals.css` via `@theme static`**;
  there is no `tailwind.config.js`. The design kit's tokens are in
  `src/shared-ui/tokens.css`, which `globals.css` imports and WorkIt Auto
  Apply's window imports too (KAN-944, `src/shared-ui/CLAUDE.md`): add or
  change a token there, and rebuild the window's page in the same change. Write the token names (`text-body`), never
  stock sizes like `text-sm`. A new token or shared component gets its row in
  `/design-kit` (titles in `design-kit/data.ts`) in the same change, and a
  control its States row (`docs/design.md`, Components). **A States row forces
  hover and focus from the live stylesheet** (`design-kit/states.tsx`,
  KAN-564): `<StateCell state="hover">` wears what the component's own
  `hover:` and `focus-visible:` rules draw, copied once by `ForcedStates` in
  the kit's layout. Never type a variant's hover or focus classes into the
  kit: Tailwind builds only the classes it finds in the source, so a class cut
  from `hover:bg-brand-hover` at run time has no rule, and a typed copy
  drifts. **A kit row that reads the URL** (`useShallowParams`,
  `useSearchParams`) sits in `<Suspense>` with `<ShallowRouting>` around
  it, as the motion page's ShallowRouting row and the forms page's
  TabLinks row do: the kit's pages are static, and without the boundary
  `npm run build` fails on that page ("useSearchParams() should be wrapped
  in a suspense boundary", KAN-766's CI, 2026-11-10). `npm run dev` never
  shows it, so run the build after adding one.
- **Never key a Tailwind `group-*` variant on the shell wrapper, or on any
  large ancestor whose attribute changes often** (KAN-368). Tailwind v4
  compiles it to `.cls:is(:where(.group)[attr] *)`, and Chrome then restyles
  that ancestor's whole subtree; the cost comes from the rule sitting in the
  stylesheet, whether or not an element carries the class. Use `in-data-*`
  (`:where([attr]) .cls`) or an arbitrary `[sel_&]` variant, and make the
  class string leave every source file: grep the built CSS for
  `sidebar-wrapper)[data-peek`. A peek open and close restyled 4,265
  elements (77 to 84 ms at 4x CPU) against 245 without the rule.
- **Name a variant for its role, never its look**: `primary`, `positive`,
  `quiet`, not `blue`, `green`, `plain`.
- **`components/company-logo.tsx` hosts are allow-listed** in `next.config.ts`
  and must match `scraper/workit_scraper/logos.py`. With the optimizer on, an
  unlisted host throws and fails the whole page (wherever the optimizer is on); where
  `images.unoptimized` holds (Cloudflare, Deployment), the list is not checked, so keep it current anyway. It
  measures each logo on load: a square mark
  fills the tile edge to edge, a wide wordmark sits on white with padding.
  Framed with padding, square marks on their own colour (Figma, Cloudflare)
  looked shrunk. The image is hidden until measured, with the initials under
  it until then (KAN-569: a slow or refused image left an empty white
  box), and next/image only
  reports the load once the browser has decoded it, which a hidden browser
  tab (the Browser pane when it is not shown) can hold back, so check it
  with the page visible.
- **A job's logo is a list of sources, best first** (KAN-442,
  `lib/job-logo.ts`'s `jobLogo`): Brandfetch's icon by the employer's own
  website (`company_domain`), then what the scraper found (the logo uploaded
  to the job board, or the website's Google favicon, often 16 to 32px), then
  the initials. `CompanyLogo` shows the first source that loads; Brandfetch
  answers 404 for a company it lacks (`fallback/404`), never its made-up
  lettermark. Every job tile takes `jobLogo(job)`, never `job.logo_url`
  alone, or it keeps the favicon. **Brandfetch loads straight from the
  browser** (`unoptimized`): its terms allow hotlinking only, with the page's
  Referer, and refuse a server fetching the image, which the `next/image`
  optimizer does wherever it is on; so its host is not in `remotePatterns`.
  The client ID is `NEXT_PUBLIC_BRANDFETCH_CLIENT_ID` (public by design; free
  plan, about 1M logo loads a month), set in `.env.local` and in the repo's
  variables, which the Cloudflare build reads (`../.github/CLAUDE.md`);
  without it every tile falls back to the scraper's logo. `jobLogo` is in `lib/`, not beside
  `CompanyLogo`, because server modules build a job's sources too and cannot
  call a function a `"use client"` file exports.
- **`src/react-canary.d.ts`** loads React's canary types (`<ViewTransition>`,
  `addTransitionType`): the App Router runs React canary and `@types/react`'s
  stable entry lacks them.
- **A page can take Scout's panel over** with `components/scout/
  scout-takeover.tsx`: its children portal into the panel in place of
  Scout's chat while the page is mounted, so the bar's Scout button opens
  the page's assistant. The Experience Bank puts intake there, and the
  resume editor its assistant (KAN-411), which is why the editor's
  toolbar has no Ask Scout. The editor passes `float`, so below xl the
  panel floats over the page instead of taking room (KAN-576): docked at
  1024 it left the resume a 416px column. Open it only
  on a click (the panel's rule), never on page load; a link a student
  clicked to get here may open it once, then drop its query param.
  **The bar's Scout button is archived** (`SCOUT_LAUNCHER_LIVE` in
  `(seeker)/layout.tsx`, 2026-11-01). **Fill With Scout is off too**
  (`FILL_WITH_SCOUT_LIVE` in `components/scout/live.ts`, KAN-732) until it
  gets a new place, which is still open; the landing site keeps describing
  Scout meanwhile, on purpose. Off,
  Experiences shows no Fill With Scout and takes no panel, and the Jobs
  page's Import Your Resume imports in place (`jobs/import-resume-button.tsx`).
  Both flags live in `live.ts`, not in a "use client" file such as
  `scout-buttons.tsx`, because server components read them (the AI Usage
  admin page reads both): a value a server component imports from a
  "use client" file arrives as a client reference, which is never false.
  `ASK_SCOUT_LIVE` sat in `scout-buttons.tsx` until 2026-12-09.
  **Ask Scout is hidden** (`ASK_SCOUT_LIVE` in
  `components/scout/live.ts`, 2026-11-02, it does not work): no
  Scout button is drawn, neither a job's nor the phone editor's two, and the
  panel's hint is hidden; the flag brings them all back. They were greyed out
  in place until 2026-11-11, which the user found read as broken: **a Scout
  control that does not work is not drawn, never greyed**. Not Interested,
  which stores nothing yet, is `soon` on `IconButton` (KAN-569): faded and
  inert, but still hovered and focused, so the tooltip says "Coming Soon". A
  disabled button shows no tooltip, so nothing said why. **While it
  is off, Scout's chat and the editor's assistant cannot be reached at
  all** (2026-11-06): the panel shows only while a page holds it
  (`scout-panel.tsx` reads `open` as open and taken over), and the editor
  takes the panel only for its toolbar's views (Experiences, Cut, Format,
  Sections), never the assistant's. Hiding the buttons alone was not
  enough: the panel's open state outlives the page, so Fill With Scout on
  Experiences, then the Jobs page, showed Scout's chat, and then the editor
  showed its assistant, both working; the editor's toolbar views can still
  leave the panel open. **The
  Calendar has no sidebar row** (`CALENDAR_LIVE` in `(seeker)/calendar/live.ts`,
  2026-11-09; greyed out with `disabled` from 2026-11-02): /calendar still
  answers, and Home's Up Next links to it. Off, no line sends a student to
  it either: Create Event says an event shows on the
  timeline, and adds "and your Calendar" only while it is live (KAN-826).
  Set the flag to bring the row and those words back. The landing page
  still describes it. **Help has no row in the account menu** either
  (`HELP_LIVE` in `(seeker)/account-status.tsx`, KAN-826): its page is a
  placeholder, so the row waits for guides; /help still answers.
- **The company table (`app/company/table.tsx`) and the Applications list
  (`(seeker)/applications/list.tsx`, KAN-282) are TanStack Table v9**, and
  every shadcn data-table example in circulation is v8. Read the guides in
  `node_modules/@tanstack/react-table/skills`, not a blog post. Auto
  Apply's two tables (KAN-285) are plain shadcn `Table`s with sort headings:
  a short table with no column moves gains nothing from TanStack. They
  share the Applications list's frame and its promoted pieces
  (`components/clickable-row.tsx`, `match-badge.tsx`, `reflow.tsx`,
  `field-facet.tsx`); a new seeker table starts from those, not a copy.
  **The Jobs page's filters are built from the same parts** (KAN-823):
  `FieldFacet` for Workplace and Job Type, the Tracker's `SearchFacet`
  (`applications/field-filters.tsx`, with `labelOf` for the roles' slugs)
  for Role, `facetClasses`, `FacetLabel` and `ui/check-row.tsx` for
  Location's two-panel popover, and `components/all-filters-dialog.tsx`
  for All Filters, with `AllFiltersSkeleton` while its places and roles
  load. Until then `jobs/` drew its own copies of the button, the rows and
  the panel's frame, which drifted from the Tracker's. Change a filter's
  look in the shared part, never in `jobs/`.
- **How many rows a table or list shows depends on where it sits.** A
  full-page table (the Applications list, Up Next) shows every row and the
  page scrolls. A list or table inside a dialog scrolls inside
  itself at one height, the `--spacing-scroll-box` token (`max-h-scroll-box`
  or `h-scroll-box`, 320px): Add Jobs. Each picked its
  own height before, and Add Jobs grew to 90% of the window. **A list in a
  tile on a page never scrolls inside it** (KAN-828): it shows a fixed
  number of rows and See More, which shows the rest in place (Home's Top
  Matches, `SHOWN` in `home/top-matches-frame.ts`). Top Matches scrolled at
  `h-scroll-box`, and with the pointer over it the mouse wheel moved the
  list and not the page. The grouped
  resume list is the one exception: five cards under a group heading in
  every resume picker (`ResumeScroll`, `components/resume-list.tsx`),
  since 320px showed three and a half, and on a page (the Resumes page,
  KAN-434, and Tailor's Pick a Resume, KAN-576) it scrolls inside itself
  down to the foot of the page (`fill`), so the search and buttons above
  it stay in view: on Tailor, the dialog's five cards left 230px empty and
  cut the last card in half. Five cards are for a dialog.
- **A filter whose rows the page already holds moves the URL in place**
  (`useShallowPush`, `docs/motion.md`): Live Activity's Status and sort
  (KAN-285). A tick passes `{ replace: true }`, so ticks are not steps of
  Back, as the Applications page's server-side picks replace the URL.
- **pdf.js (`pdfjs-dist`, pinned exactly) loads on the resume pages
  only**: the editor (KAN-209), an upload's page (KAN-366,
  `(seeker)/resumes/uploaded/[id]`, which draws through the same
  `PdfPages`) and Tailor's page (`(seeker)/jobs/[jobId]/tailor`: the
  editor and a resume card's Preview dialog, `resume-preview.tsx`, which
  the review's View Original sets beside the page, `OriginalResume`), and
  the Resumes page, whose duplicate modal draws the matching resume's first
  page from the same preview (`ResumeFirstPage`, KAN-444), through `import("pdfjs-dist")` inside an effect in
  `(seeker)/resumes/[resumeId]/pdf-pages.tsx`: about 110 KB gzip plus a
  290 KB worker, which every other page would otherwise pay for, and its
  module touches browser globals, so a top-level import breaks the server
  render. The worker comes from `new URL("pdfjs-dist/build/pdf.worker.min.mjs",
  import.meta.url)`, which Turbopack emits as a static file. After a build,
  only those routes' client manifests name the pdf.js chunk.
  **A WebKit older than Safari 17.4 gets pdf.js's `legacy` build**
  (`loadPdfjs` picks it when `Promise.withResolvers` is missing; its worker
  is `pdfjs-dist/legacy/build/pdf.worker.min.mjs`). The modern build calls
  `Promise.withResolvers` 30 times in the page and 12 in its worker with no
  fallback, so it drew no page at all (tried with the function deleted in
  both: "Promise.withResolvers is not a function"; the legacy build, with
  its own core-js, drew the page). pdf.js's own FAQ lists only the legacy
  build for Safari. The reason is a web view: WorkIt Auto Apply's window
  runs the WebKit that came with macOS, which a Safari update never
  changes (macOS 14.0 to 14.3, and very likely macOS 13, are below 17.4). Each build is a chunk
  of its own, so the modern one stays the smaller download for everyone
  else. A new use of pdf.js goes through `loadPdfjs`, never its own
  `import("pdfjs-dist")`. Not yet seen in a build: that Turbopack emits the
  legacy chunk and worker file (check the first `npm run build`).
  **A page draws on a hidden canvas, then copies onto the shown one**
  (`PageCanvas`, KAN-391): setting a canvas's size blanks it, and drawing
  the new PDF straight onto the shown canvas left it blank for the whole
  pdf.js draw, a dark flash after every edit's render. Never size or
  render into the shown canvas before the draw is done.
  `npm install` on a Mac dropped two optional `@emnapi/*` entries from the
  lockfile when pdf.js was added; they were put back by hand. Check the
  lockfile diff for removals after adding any dependency. Adding Lenis
  only cleared `"dev": true` on `sharp`'s `@img/*` packages (`next`
  depends on `sharp` too), which is correct and removes no entry.
- **The editor sends a typed line as typed, and the API reads it**
  (KAN-391, `saveLine`, `PUT .../built-resumes/{rid}/lines`). The field
  opens on the box's own printed text (`RenderBox.text`), and a line is
  sent only when the student leaves it (a click away, on the paper off
  every line too, Enter, Escape, another line) and the typed text differs
  from it. The page keeps the selection for its lines, so a press on it
  that lands on no line box, field or button closes the line itself:
  without it only Enter or Escape left a line. Nothing goes while
  they type: a 700 ms pause saved half a line, then the line again once
  it was done. Never put a rule for typed text (GPA parsing, a label typed
  back, `https://` on a link) back in the browser: `model.ts` held them
  until KAN-391 and dropped a GPA it could not read without a word.
- **The editor's page moves and adds itself** (KAN-920,
  `docs/screens.md`, Resume editor): a hover shows a + and a drag handle in
  the margin, a drag moves a section, entry or bullet among its siblings,
  a click on the handle opens the block's menu there (Edit and Add, the
  moves, Remove From Resume), and a breadcrumb in the toolbar with Esc
  climbs from a line to its entry and section. A new bullet is typed in on
  the page, under the bullet it follows, never in a form (`newBullets`,
  `inserts` on `PdfPages`), set from the page alone: its anchor's marker
  copied from the canvas, the page's own spacing and its font's measured
  metrics, so every Format setting holds. **To check where something sits
  on the page, measure against the page canvas's own rect (or a box's
  `style` percentages), never the page frame's**: the frame's 1px border
  put every reading off by up to 0.9pt, which once set the new line's dot
  0.6pt low and passed a check that compared it in the same wrong frame. A form a page's + opens
  puts the cursor in the row it added (`focusBullet`, read by the entry
  dialog as `data-initial-focus`), not the form's first field. Where each block sits is read from the boxes
  (`page-outline.ts`): a new kind of box, or a template that indents
  differently, changes it there, never in the handles.
- **Each edit is a render and a save, side by side, and neither waits for
  the other** (KAN-391): typed lines, moves, hides, put-backs and wording
  switches render through `renderEdit` (`POST .../render`, from the
  editor's copy, no database read) and save through `saveLine` or
  `updateChoices` (writes only; `?read_back=false`). **The render goes through a route
  handler, `app/api/resume-edit`**, never a server action: Next runs one
  client's actions one at a time, and as two actions the render waited
  behind the save. It passes the API's `Server-Timing` (the compile's
  time, KAN-1061) on as its own header, so the Network panel shows an
  edit's compile beside its whole wait. **The page's first PDF and a
  reload ask `renderResumePdf(id, { bookmarks: false })`**, one TeX pass
  as an edit's (KAN-1061; Tailor's review too): its second pass ran the
  first load past the 10 s read limit on production. Download and any PDF
  a student keeps leave it out. Renders run one at a time (`enqueue`); a page setting
  or a choice change with another of its kind next in the queue skips its
  compile (KAN-919, `../docs/live_page.md`), and each carries
  the editor's copy of the bank, choices, printed header, template and
  file name (`ResumeCopy`, built from the `held` ref; the last three from
  the last render, `printedBy`), so the API renders with no database
  read; the render's answer (the choices, the entry,
  the header it printed) goes into `held`, even when a newer request owns
  the page, so the next copy holds every edit before it. Saves run one at
  a time in their own queue (`queueSave`); a typed bullet's save answers
  its local variant, kept in `wordings` and laid over every later answer
  (`withWording`), since the render could not know its id. Fit reads the
  saved resume, so it waits for the saves sent before it. **A save that
  fails puts the saved resume back** (`reload`): once the saves before it
  answer, the bank, the choices and a PDF read from the database replace
  the copy, and the bar says the change was not saved. A render that
  fails for any reason but a refusal (a timeout, a 503 compile, the
  network) is sent once more after 500 ms (`renderEdit`): it writes
  nothing and reads no database, so a retry costs one compile and keeps
  the Undo steps a reload clears. If it fails again it reloads too,
  saying the change was not shown: its save went
  beside it and may have landed, and taking the change off the page left
  a hidden bullet showing that the download left out. A save's 422
  needs no reload (`unsaved`): the render reads the line as the save
  does, so it refuses it too, takes it off the page and says why. A
  save's 404 reloads: the render reads the editor's copy and the save
  the database, so an entry deleted in another tab still rendered here,
  and the page kept a change no refusal was shown for. A choice
  change's plain fields (shown, position, the toggles) go into the
  choices at once (`mergeChoices`) and are merged again over each answer
  until their own lands, so a second quick move computes from the first.
  Any reorder within one entry or one section shows at once as strips of
  the page trading places (`swapsOf`, `swapsOn`, `Strip` in
  `pdf-pages.tsx`): `swapsOf` splits it into neighbour swaps, each against
  the order the ones before it leave (tested in `swaps.test.ts`). It took
  only a swap of two neighbours until KAN-584, so a Tailor reorder's
  revert, which moves several bullets, waited for the compile. A
  swap is kept by item, not by position, so a PDF that lands before its
  own still shows it, and one the page already shows draws nothing.
  The round trip from the send to the paint is a performance measure,
  "resume edit round trip" (`drawn`), read in the browser's developer
  tools (Safari's on an iPhone) for the open production check; a phone's
  bar showed it as "Saved, N ms" until KAN-799, noise to a student.
- **Undo and Redo live in the tab's memory, never in browser storage**
  (KAN-391, `(seeker)/resumes/[resumeId]/history.ts`, tested with
  `node --test`). Each edit records a step: the edit and its reverse,
  read from the editor's copy before it (a move's old positions, an old
  `shown`, an old wording, a typed line's printed text, or a header
  link's stored URL, since the page prints it without "https://"), and
  the state and PDF on each side once its render lands. Undo or Redo
  waits for the renders before it, then, with both sides kept, puts the
  page back at once and only saves; otherwise it sends the edit as any
  other. A refused edit's step is dropped, and a failed save's reload
  clears them all. **`HISTORY_STEPS` (25) and `PDF_STEPS` (7, the newest
  steps that keep their PDFs, about 110 KB each) are first guesses: tune
  them in `history.ts` once students use it.** In storage a step would
  outlive the database it describes (another tab's edit, a reload).
  Cmd+Z and Shift+Cmd+Z (Ctrl+Y) act off a field; inside one the field's
  own text undo runs. An open line is saved first, so Undo takes back
  what was just typed. **Fit to One Page is one step like any edit**:
  Undo shows what it hid, Redo hides it again. **It plans from the page on
  screen** (KAN-584, `fit` in the editor, `../docs/live_page.md`): the copy
  and the PDF's measure (`measureOf`) go to `/api/resume-fit`, a route
  handler for `planFit` (`POST .../fit/plan`, no compile), and each cycle's
  cuts go through `apply` as a hide, so they close up on the page at once
  (`gapsOn`, `Gap` in `pdf-pages.tsx`) while the render and the save go
  behind. While the new PDF is over one page it asks again; a later cycle
  joins the first's step (`apply`'s `into`), so one Undo takes it all back.
  **Only the final PDF paints** (`apply`'s `hold`): a cycle's PDF still over
  one page is kept for the next plan but not drawn, and the page keeps its
  cuts closed up, since painting it showed a second render when a
  prediction ran a line short. A fit that ends on a held PDF (nothing left
  to cut, a failed plan) paints it then. **Its buttons stay dim from the click to the
  last cycle** (`fittingNow`): `saving` alone is false between two cycles,
  and the button lit up for a moment between each. The button reads
  "Fitting…" with a spinner (the phone's "Fit" keeps its word) and the
  status "Fitting to One Page…". **Undo, Redo and opening a line wait for
  it too** (`fitting` in `travel` and `select`, `canUndo`): a later cycle
  joins the first cycle's step, so an Undo between two cycles put that
  step on the Redo stack, left the later hides with no Undo, and planned
  the next cycle from a page with the first cuts shown again. No modal:
  the page stays in view, where the cuts close up as they come, the
  progress a modal would cover.
  An API with no measure fits on the server (`fitOnServer`, `hideAgain`).
  Every hide closes up at once the same way, not only Fit's, skills too: a
  hidden skill is a cut along its line (`skillCut`, `Gap`'s `x0`/`x1`), so
  every Tailor revert (a wording, an order, an added skill) shows before
  its compile. It has no
  Undo Fit button of its own (gone 2026-11-01, a second way to do what
  Undo does); the phone's bar shows the same Undo and Redo. **Cut From
  Resume** lists what every fit in the tab cut, entries, bullets and
  skills (`cutRows`, `cutSkills`; `cutLeft` says whether its button
  shows), read from each fit's `undo` body (`addCuts` in `model.ts`,
  tested in `cuts.test.ts`), kept in
  sessionStorage per resume (`fit-cuts.ts`), so a reload in the same tab
  keeps it, and puts each item back as an ordinary pick. Unlike Undo's
  steps it may outlive the page: it is read against the resume's choices
  each time, so an item already back only shows ticked
  (`docs/screens.md`, Cut From Resume). **A skill name shows once in both
  of the editor's lists and on the Experiences page** (KAN-504): every one
  groups copies through `skillCopies` (`experiences/holdings.ts`, the name
  ignoring case and the spaces around it, which the API's `bank.skill_key`
  matches), never a grouping of its own. A tick shows one copy and an
  untick hides every copy that prints (`pickSkill`), so a name never
  prints twice through them; Cut From Resume's tick shows the first copy
  Fit cut. Two uploads each holding "Python" (ADR 0005) put both copies on
  a generated resume until then, so the page printed it twice, Fit cut
  both and Cut From Resume listed it twice. It is on Tailor's page too, in the
  column beside the page (`Side`), since Fit is. **A revert never waits for a
  compile** (KAN-524): `apply` drops a change's card and marks at the click,
  draws a reworded line's old words over the page (`wordsBack`) and puts the
  card back if the render refuses, and Suggestions' Undo buttons stay on while
  `saving`, or each Undo locked the rest for a compile, which takes seconds
  on the deployed API (`docs/live_page.md`). **A page setting never queues a
  compile a newer one replaced** (`applyPage`, `pageJobs`), or a few clicks on
  a size stacked a compile each; a skipped step undoes through a render, and
  so does any step while a page's render is queued (`travel`), or that render
  landed after the instant Undo and printed the wrong settings. **A rename in the title is a step too**
  (KAN-443, `TitleHistoryContext` in `resume-title.tsx`, provided by the
  editor round its title row): it shows at once, saves behind it, and a
  failed save puts the name before it back and drops the step. Its step
  keeps no state or PDF, since no PDF prints the name, so Undo and Redo
  only save. Undo skipped the title until then.
- **An editor tab reads the resume again when it changed elsewhere**
  (KAN-391), quietly, through `reload` with no notice, which also clears
  Undo. Each save that lands is announced on a `BroadcastChannel`
  (`RESUME_CHANNEL`, `{ resumeId, shared }`; `shared` for an entry's field
  or the header, which every resume prints), and only a signal goes: each
  tab's copy stays in its memory. A tab that hears one marks its copy
  `stale` and reads it again only while it shows and is idle (no line
  open, nothing on its way; `refresh`, called again on leaving a line and
  in `drawn`), so ten hidden tabs cost one reload, the one looked at. A
  tab hidden for `CHECK_AFTER_MS` (5 minutes) asks on its return when the
  page last changed (`resumeChangedAt`, `GET .../changed-at`: the resume,
  the bank and the profile, one read) and reloads only if that is after
  it hid, read against the database's clock; a quicker switch reads
  nothing. The time away is measured from timestamps, never timers, which
  Chrome throttles in a hidden tab. **Still open:** the Experiences page
  and Tailor do not announce their writes, so an editor tab learns of
  them only after 5 minutes away; and two tabs editing within the same few seconds still
  need a version check on each save.
- **The live page, step 1** (KAN-391, `../docs/live_page.md`): typed
  text is kept per line (`drafts`, by box key) and drawn over the line
  until the PDF that prints it has painted: the selected line as its
  field, a line already left as read-only text in the same type. A draft
  goes when every page of a new PDF has painted (`drawn`) and its save is
  no longer on its way, or at once when its save is refused and the
  student has left the line. Until then, leaving a line showed its old
  text for the whole save and compile. For each drawn line `PdfPages`
  clears the line's glyphs and moves everything below it on its page,
  click targets too, by the lines its text gained or lost (`shiftOf`,
  measured by a `ResizeObserver`); several such moves add up down the
  page. The canvas is composed from the last pdf.js drawing (`compose`),
  so a move never draws the PDF again, and only onto the drawing of the
  PDF whose boxes are on screen: `PdfPages` keeps the boxes that came
  with the PDF it shows, so a new PDF's boxes never clear lines of the
  old drawing. **A line left is still editable while its PDF is on its
  way**: its typed text carries the line's `data-box` and reopens the
  line on a click, with what was typed; until then the text took the
  click and the press closed the line. While it is on its way, a line
  left again is compared with what was last sent (`lastSent`), never with
  the PDF on screen: left as it was, it sends nothing again, and typed
  back to the old text, it sends that. Compared with the PDF, which still
  printed the old text, the typed-back line sent nothing and the first
  edit came back when its PDF landed. Desktop only: the phone types in a
  sheet.
- **A click on a line Tailor changed opens Suggestions on its card** (the
  editor's `onLine`, 2026-11-01), which reverses the rule that a click leaves
  the panel alone. **The small card beside the line is archived**
  (`POPUP_LIVE` in `tailor-suggestions.tsx`, which says how to bring it back):
  it said what the panel says, so a student had two places to look.
- **Bold and italic are markers in a bullet's own wording, and the field never
  shows them** (KAN-435, `(seeker)/resumes/[resumeId]/text-marks.ts`, the API's
  `resume_view.runs`: change the pattern in both). A bullet's open field is
  `contentEditable`, so the weights show as they are set; `showMarked` writes
  the wording into it and `readMarked` reads it back from each piece's computed
  style, so it does not matter which tags the browser wrote. Bold and italic
  are the browser's own (`document.execCommand`, deprecated with no
  replacement, in every browser), set by Ctrl or Cmd+B and I, which
  `richLine` catches itself (KAN-586): with the bar's Bold and Italic gone,
  the keys are the only way, and the browser's own shortcut did nothing for
  a key the Browser pane sent. Text undo is the browser's. A textarea showing
  `**` until the line was left came first, and the user wanted the look to
  change directly. Other lines stay plain fields, and anything that lists a
  bullet as text (Sections, the Experiences picker) goes through
  `unmarked`. The phone's line sheet uses the same rich field (KAN-799).
- **A rich field needs its own React `key`** (`richLine`): its words are the
  browser's, so a plain div drawn in its place took the same element and
  printed them twice. Found on Add Bullet on the page (KAN-435), which drew a
  new bullet's field in place under the open line; it was removed in KAN-586
  once its toolbar button went, and a bullet is added in the entry's form.
  It is in git history (`add-bullet.ts`, `newLine`, `extra` on `PdfPages`)
  if an in-place add is wanted again.
- **The toolbar holds the line's arrows, the Format tab what acts on the whole
  resume** (`page-format.tsx`): font size beside bold, unnamed, read as acting
  on the selection and changed the whole page; the toolbar's size then named
  its kind of text (`RoleTools`), and since KAN-586 a size is the Format tab's
  alone. `TEXT_ROLES` is the one list of kinds, `sizeOf` what each prints at,
  read by the panel and the open line's type (`typeOf`, `textRoleOf`), so the
  two cannot disagree. A size is typed
  or stepped (`SizeStepper`), and a typed one applies on Enter or on leaving the
  field, never per key, since each change compiles the PDF. Each role's `min`
  and `max` repeat `resume_render`'s scales. The bar's `onMouseDown` keeps the
  focus in the open line for buttons only, so the field takes it and the line
  stays open behind it. `FONTS` is the
  list of families, whose `css` puts the open line in the system font the
  PDF's matches letter for letter: with Tinos a line sat 2px off the print over
  714px. **Format Options is grouped as Jobright's Style panel** (2026-11-11,
  `docs/screens.md`) in WorkIt's own style: flat groups (`Group`) for Font,
  Content Style, Layout and Spacing & Margin, each a 13px semibold name over
  its settings, a hairline between groups (`divide-y`, as the Sections tab's
  rows), all open, then Reset Formatting, always there and off while
  nothing is set. Each group was a white card with a 20px title ruled off
  under it for a day: no other card in the app rules off its heading, and
  boxed cards beside the flat Sections list read as two designs. A new page setting joins the card it belongs to, and only
  if a student expects it from a resume builder. **No Accent Color**
  (KAN-586): the user found a coloured name and headings unprofessional and
  took the swatches out. The API still prints `accent`, so a resume set to
  a colour before keeps it until Reset Formatting sets black.
  **A glyph button that stays pressed on the bar takes `PRESSED_GLYPH`**
  (`slim-bar.ts`: the side panel's button, the phone's zoom): a ghost
  button's 2px corner, meant for a ring around inline text, drew the
  pressed tint as a square block against the bar's round end. **Every page setting
  compiles the PDF, so a control commits once per decision**: each spacing
  and margin is its own slider (`StopSlider`) that stops only at the API's
  values (`PageSettings`' Literals in `backend/app/schemas/built_resume.py`;
  change both together) and commits on release or per arrow key, never per
  stop crossed (`onValueCommitted`, not `onValueChange`, which only moves the
  value shown). The slider is shadcn's, vendored as `shadcn add` wrote it and
  set from `globals.css` by `data-slot` as the checkbox and switch are: Base
  UI focuses a range input inside the thumb, so shadcn's own
  `focus-visible` ring on the thumb never showed, and its well-grey track
  vanished on a white card. Pass the vendored `Slider` an array `value`: given
  a number, it draws two thumbs. Spacing and Margins were one three-way
  choice each over several settings until then, and a resume set any other
  way showed none picked. A choice that is a picture (the bullet, the
  education order) is a tile that draws it (`Tiles`, on Base UI's
  ToggleGroup), named on hover. Degree First moves the school to the degree's row, so
  `degreeLeads` swaps that line's type too (`textRoleOf`, `typeOf`) and must
  agree with the API's `degree_leads`. The bar mutes every
  button's words (`BAR_BUTTONS` in `slim-bar.ts`, on the phone's row and line
  sheet too), so a real action there (`FitButton`, Download) carries
  `data-bar-action`, or a filled button reads grey on purple.
  **An open bullet or entry moves from the bar** (`lineTools`' Move Up and
  Move Down, the only tools an open line has, KAN-586, and in the phone's
  line sheet): a bullet within
  its entry, an entry within its section, through `move` and `apply`, so it
  trades places with its neighbour on the page at once (`swapsOf`; an entry
  takes its bullets with it, and only when both sit on one page) while the
  save and the render go behind it, and the line stays open on it. The
  Sections panel reorders at once too, since it reads the same choices. It
  sends the line's typed text first (`flush`), so the move's render prints
  it. A section, a skill group or a skill moves only in the Sections panel
  (KAN-586, `docs/screens.md`). **A skill's move to another
  group is this resume's** (its choice's `group`), and its Undo names the
  bank's group rather than null (`reverseChoices`): a null field keeps its
  value in a save, so a reverse of null undid nothing.
  **One bar, one height** (KAN-576): every button on it is 36px, text
  buttons `sm` and icon buttons `icon-lg` (the kit's `icon-sm` is 28px);
  `xs` and `icon-sm` there stood 26 and 28px beside 36px ones. **One bar
  shape** (KAN-799): the editor's own page, Tailor's review and an upload's
  page draw the same box (`DESK_BAR`, `[resumeId]/slim-bar.ts`); Tailor's
  was a pill of its own (`DOCS_BAR`) with zoom at its left, and the
  review's icons in the title row were 40px. **The bar and the pages are
  one surface, the desk** (`DESK`, 2026-11-23, the user's pick of three):
  the bar is the desk's top row with a hairline under it, sticking at the
  very top, and the pages lie as paper on its grey (`--color-well`),
  centred at every zoom. It was a rounded white card 8px over a
  square-cornered page on the near-white ground, which read as two
  objects with a seam: the corners differed, the gap neither joined nor
  parted them, the edges met only at 125%, and a strip of the page showed
  over the bar once it stuck. The desk clips its corners with
  `overflow-clip`, never `overflow-hidden`, which would make it a scroll
  box and stop the bar sticking. The phone keeps `SLIM_BAR`. **From @4xl
  the desk is a window of its own**, as a Google Doc's is (2026-11-23):
  it ends at the window's foot, level with the review's panel
  (`DESK_FIT`, its height from `useFitToWindow` in
  `[resumeId]/fit-to-window.ts`), and the pages scroll inside it
  (`DESK_SCROLL`, marked `data-page-scroll`) under a bar that stays. So a
  zoom or a pinch scrolls the pages alone and never the website (the
  title, Tailor's step bar): keeping the line being read in place
  scrolled the whole website on every zoom, and the user saw it as the
  website's scroll changing. What measures room on screen reads that box
  where it scrolls, never `main` alone: an open line's card
  (`LinePopup`) and a drag's scroll at the edges (`page-handles.tsx`).
  Below @4xl the website scrolls the pages, as before.
  **The bar holds editing tools only; the title row holds the file**
  (KAN-799, `[resumeId]/toolbar.tsx`). The title row is the name with the
  Primary badge and Download (a "Saving…" and "Saved" status stood
  before it until 2026-11-19, which the user found a developer's watch on
  how long a save took; a failed save says so under the bar), the page's one filled button (secondary on Tailor's review,
  whose fill is Finish), with the review's Original and Suggestions before
  it, then on the editor's own page the resume's ⋯ (`more`, KAN-825). The bar is three groups
  that keep their places: Undo and Redo; the middle; the zoom and **the side
  panel's one button** (KAN-586), at the row's end above where the panel
  opens, never folded away. **Sections and Format are tabs of one side
  panel** (`PanelTabs`, `ui/tabs.tsx`'s `TabButtons`), not toolbar buttons:
  they are views, not tools. The panel opens with the editor where it docks
  beside the page (xl up) and waits for the button below that, where it
  floats over the page; its ✕ and the button close it, and the button opens
  it on the tab shown last. On the editor's page it is Scout's panel with no
  header of its own (`ScoutTakeover`'s `bare`); on Tailor's review it is the
  column beside the page. Sections and Format Options were two toolbar
  buttons, each opening its own panel, until then. Only the middle changes when a line opens: idle, the
  page's tools (Add Experiences, Fit to One Page, Cut From Resume); open,
  **the line's two arrows and nothing else** (`lineTools`, KAN-586, the
  user's call; `docs/screens.md` says where each dropped tool lives). A
  line with no moves (a header field, a skill, a lone entry) keeps the bar
  idle (`openLineOf` returns null). Until KAN-586 an open line also had its
  size, bold, italic, Add Bullet, Hide, Original, the GPA and Coursework
  switches, Edit Header and Done; until KAN-799 the panels, the zoom,
  Download and More left the bar when a line opened. **The phone's line
  sheet draws the same `lineTools`**, under the desktop's rich field
  (`richLine`). **Add Bullet on the page is removed** (the user's call):
  a bullet is added in the entry's form (Add Bullet Point), which places it
  on this resume where the form lists it.
  **The phone editor has the desktop's two rows** (`phone.tsx`, KAN-586):
  the title row (the editor's `heading`, so the name renames in place, the
  save status, Download and the editor's ⋯) over the toolbar in `SLIM_BAR`, with the shared
  `FitButton`, `ReviewButtons` and `PanelToggle`; the side panel is a sheet
  whose title is the Sections and Format tabs (`TabButtons`), and a tap on
  the header line no longer opens anything but its field. It kept a
  lavender bar, a bottom bar and its own Format and Header sheets until
  then.
  **Show and Hide Suggestions is the Suggestions panel's own** (its eye
  icon, `marks` on `SuggestionsApi`): the toolbar's toggle beside the title
  row's Suggestions was two controls for one thing.
  **One row, never two** (`[resumeId]/bar-fold.tsx`), idle and with any
  line open: the bar folds by measure (`useFoldToFit`), one step at a time
  until the row is no wider than the bar, whenever what it holds or its
  width changes, before paint. Words go first, least needed first, each
  button keeping its glyph, its `aria-label` and a tooltip (`FoldButton`);
  then controls leave the row for More (⋯) at its end, which lists only what
  the bar hides (each piece in a `data-fold` box, read on open). The steps
  are `FOLD.idle` and `FOLD.line`; a new control joins by naming its step on
  its box (`data-word-at`, `data-away-at`), with no width to measure.
  Undo, Redo, Fit and the panel's button never leave. Fixed container-query
  widths came first (KAN-576),
  measured on the editor's own page: they folded Tailor's bar early,
  needed measuring again for each button or word, and could not cover a
  line's tools, which differ by kind, so the bar wrapped with a line open
  until KAN-799. The idle bar's real buttons wait for the first render,
  which only the browser runs, so measuring costs the server's first paint
  nothing. Swept by script on 2026-11-11 from 300px to 1300px, idle (with
  and without Fit and Cut From Resume) and with a bullet, an entry, the
  header, a skill and a new bullet open: no overflow from 424px up, and the
  narrowest desktop bar (a 641px window) is 596px. The phone editor's rows
  fold their words with fixed steps (`PHONE_FOLD`): Add Experiences' and
  Fit's in the toolbar, Download's in the title row.
- **A bullet's one wording button was Original** (`lineTools`, until
  KAN-586 cut the open line's tools to its arrows), on the desktop bar and
  the phone's sheet, shown
  only while the bullet showed another wording (Tailor's, or one typed on
  this resume): it put the bank's text back, and Undo took that back. With
  it gone, Undo and Tailor's panel take a wording back; KAN-800 ("Resume
  edits stay on that resume") decides where a resume's own wording is
  reset.
  The resume's own wording and Tailor's stay in `bank_bullet_variants`.
  A "Tailored N" button per Tailor wording came first, then This Resume's
  Wording beside Original; the user wanted Original alone (2026-10-29).
  The API still accepts a switch to any wording the resume can show.
- **The editor's page has a zoom** (`Zoom` in `[resumeId]/zoom.tsx`, on
  the slim bar of both pages; an upload's page has the same control and the
  same kept step for a PDF, `useZoom`, so both resume pages open at one zoom:
  it opened at 100% and kept nothing until KAN-825):
  steps of the page's printed size, 100% being 816px (8.5in at 96px an
  inch), capped by its column, kept per browser through
  `lib/local-drafts.ts` (`EDITOR_ZOOM_KEY`, whose name stays so a kept step
  survives). **It opens on Fit Width** (`FIT`, 2026-11-23): the page as
  wide as the desk, up to 200%, flush with the desk's sides and toolbar,
  with no grey round it (the desk's margin read as the gaps Fit was meant
  to close); every other zoom keeps the margin. **Fit Width is the biggest
  the page can be, by every route** (`room` in `zoom.tsx`, the desk's
  width read as it changes): Zoom In ends on it, the menu turns off the
  steps at or past it, a pinch stops at it, and a pick at or past it
  draws as Fit Width, flush (`fitted`). The pick is kept, so a 150% drawn
  as Fit Width while the side panel is open is 150% again once it closes.
  Until then each route had its own ceiling (the user, 2026-11-23): Fit
  stopped at 150%, a pinch from Fit reached the whole desk (169% with the
  panel closed) and one from a step the desk less its margin (163%), and
  a step past the desk drew a few percent short of Fit. `useZoomView`
  holds all of it for both resume pages; the desk's scroll box keeps its
  scroll bar's room (`scrollbar-gutter`), or a bar that takes room
  (Windows) would move Fit's percent as the pages' height changed.
  **Every zoom change keeps the line being read where it is**
  (`useZoomTo`), by scrolling the desk's own box (the desk, above), so
  the website stays where it is. From the bar or its menu: while the page's top shows,
  the window does not move at all; once scrolled into the page, the first
  line in view stays first, placed by its page and its share of that
  page's height (each frame carries `data-page-frame`), so the fixed gaps
  between pages add no drift. From a pinch: the line under the fingers.
  The page jumped on every change until then, since the scroll stayed at
  its pixel while the pages' height changed. Keeping the middle of what
  showed came first, and from a page shown whole at 50% it scrolled the
  window half a page at 150% (the user). Near the page's foot a zoom out
  can still move the line, since the scroll cannot pass its new end. A
  fixed 125% left about 350px of grey
  either side of the page on a wide screen with the panel closed, and
  filling 1730px would print the text at about 21pt. The bar shows what a
  zoom comes to (`usePageZoom`), and Zoom In and Out go to the next step
  from there; Zoom In is off on Fit Width, where it once stayed pressable
  and did nothing. **A pinch zooms the pages** (`usePinchZoom`): a trackpad's
  pinch (Ctrl and the wheel; Safari's gesture events), Ctrl or Cmd with a
  mouse wheel (each event held to a tenth, or one notch jumped 60%), two
  fingers on a touch screen, any percent from 50 to Fit Width's, over the desk
  round the pages (a pinch begun on its grey zoomed the whole browser).
  While it moves the pages are only stretched, and the bar's percent
  follows the fingers (a store of its own in `zoom.tsx`, so only the
  label draws again, never the editor; it stood still until the pinch
  ended). Once it ends they draw again at their new width and the line
  under the fingers stays there. **A zoom lands in one frame**:
  `useZoomTo` sets it inside `flushSync`, then lets go of the stretch and
  scrolls before the browser paints. It did both two frames later at
  first, so a pinch's end showed the page at its new width still
  stretched (half size for two frames after a pinch out), then moved it:
  the user saw the editor flash. The canvases keep their old drawing,
  stretched, until pdf.js draws them sharp (`PageCanvas`), so nothing
  blanks.
  **The first version jumped** (the user, 2026-11-23), for four reasons
  the hook's comment lists: it drew again at any short pause mid-pinch, it
  stretched about the pointer while the centred page grows about its
  middle, it stretched past the column, and the browser's scroll
  anchoring moved the page too. A Ctrl and wheel gesture now ends after
  400ms with no step, the stretch is about the page's middle across, it
  stops at Fit Width's, and the pages are out of scroll anchoring
  (`overflow-anchor: none`). Measured: the line under the pointer stayed
  within a pixel from 65% to 90%; at the page's top a zoom out cannot
  keep it, since there is nothing above to scroll to. A browser that kept a step before this keeps it until Fit Width
  is picked. The page filled its column
  until then, and KAN-421's 1440px pages made it take most of the screen.
  Its steps are a `DropdownMenu`: a native `<select>` dropped the browser's own
  list, in the system's blue, in the middle of the app's menus.
  The overlay and click targets are in `cqw` of each page, so they follow
  any width.
- **Tailor's review is the resume editor with props, not a fork**
  (`(seeker)/resumes/[resumeId]/editor.tsx`), and both pages draw one
  editor design (KAN-411): the title row (`heading`, `ResumeTitle`
  renamed in place) and the slim toolbar (`Bar`, `toolbar.tsx`). Only the
  editor's own page passes `more` (the resume's ⋯, KAN-825). Only the
  review passes `suggestions` (the panel, and with it the margin dots and
  tints, Original and Suggestions in the title row (`ReviewButtons`), a
  secondary Download, no Experiences picker, and Scout's
  panel left to the job chat), `original`, `phoneBar` and `phoneBack`
  (the phone layer covers the step's row, so its header carries the job,
  the step and Finish, KAN-574). A change for the review goes behind
  one of these props, and a change to the bar or the title row changes
  both pages, so the two never drift into two editors again: until
  KAN-411 the editor's own page kept a full toolbar of its own, and a
  student saw two designs.
- **A saved timestamp becomes a calendar day in the browser, never on the
  server.** The server runs in UTC, so a day computed there is a day off for
  the Americas. Swap the local day in after hydration (`useSyncExternalStore`);
  `LocalDate` and `When` in `(seeker)/local-time.tsx` do it for a seeker
  screen. `formatDate` in `lib/format-date.ts` formats in UTC and suits
  date-only strings only. A `"use client"` component is no exception: the
  server renders it first. The Resumes view's "Uploaded Oct 21" (server)
  against "Oct 20" (a browser in the Americas) broke hydration with React
  error #418 (2026-10-22). `toLocaleDateString()` in render is safe only for
  data fetched in an effect.
- **A value read from browser storage in a `useState` initializer is
  false while hydrating** (`useHydrated` in `(seeker)/local-time.tsx`,
  read in the same render): the server has no storage, so a client that
  reads it during hydration draws other classes and React warns. The Jobs
  feed's `fromSnapshot` did, on every hard load with a kept snapshot
  (2026-11-10).
- **A page drawn under a modal on a hard load comes hidden from the
  server.** The Settings modal hides everything outside itself but live
  regions (`[aria-live]`), and walks into each live region's ancestors to
  hide their other children, so on a hard load it set `aria-hidden` inside
  Home's streamed sections before they hydrated, and React warned of a
  mismatch (2026-11-10). `settings/layout.tsx` wraps Home in
  `aria-live="off" aria-hidden inert`: one kept region the modal never
  walks into. **A live region in a Home section takes `aria-live` only
  once hydrated** (KAN-829): React holds a streamed section in a hidden div
  at the end of `<body>`, outside that wrapper, until it reveals it, and
  the modal opening in that time walked in from Activity's live region and
  hid its heading row and map, so `next dev` showed "1 Issue" for two divs'
  `aria-hidden` (`home/streak.tsx`, `local`).
- **A control inside a card with a click layer sits above the layer**
  (`relative z-2`; the layer is `absolute inset-0 z-1`,
  `components/job-posting-card.tsx`). `relative` alone is not enough: Save
  on the job card had no z-index, sat under the layer, showed no hover and
  opened the job when clicked (2026-11-10). Check a new control with
  `document.elementFromPoint` at its centre.
- **A relative time ("Posted 5 minutes ago") rendered in a client component
  sits in an element with `suppressHydrationWarning`**, as the job card's
  badge does. The clock moves between the server render and hydration, so
  the text can differ by one unit; the flag covers that element's own text
  only, so keep it on the innermost one.

## Auth and the API

**This app does not talk to the database.** No ORM, pool, schema or
migrations; a query belongs in an API endpoint, reached through
`lib/api.ts` / `lib/auth.ts` (server-only, using `API_URL`). Supabase Auth
issues the session; the Python API verifies the token and authorizes.
`backend/CLAUDE.md`'s Auth section owns the flow — **read it before touching
auth or adding an API call.** The login, signup and OAuth flows on this side
are in `docs/auth.md`.

- **Every sign-out here is local scope** (`signOut({ scope: "local" })`):
  it ends this browser's session at Supabase and no other. Sign Out's
  default global scope ended every session of the account, so a Sign Out
  in WorkIt for Mac's web view signed the app itself out (2026-12-24, the
  adversarial review). `/app-session` takes only the app's own POST of its
  code and serves no page (`docs/auth.md`, "WorkIt Auto Apply's web view").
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
  authorizes every call. **Still open:** `isApplicant()` is now true for an
  applicant while the API is down, so Apply Now asks "Did You Apply?" and
  marking fails with its own error.
- **Cookies are httpOnly, 7 days idle** (`lib/supabase/cookies.ts`, used by
  both writers, `supabase/server.ts` and `src/proxy.ts`). Set `maxAge` in that
  helper's `setAll` path, never through `createServerClient`'s
  `cookieOptions`: @supabase/ssr 0.12 overwrites it. httpOnly holds only while
  no `createBrowserClient()` exists.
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
  `/go-home`, which reads the session, and `/api/session`, which the
  marketing header asks after each load (KAN-581): through it the proxy
  refreshes the session, so time spent only on marketing pages extends the
  7-day idle cookie again, and clears a dead one, so the header then reads
  signed out. It is a convenience, not security: the
  API is reachable without Next and checks every token. Its session step
  no-ops when the Supabase env vars are unset, so a clone with no env file
  boots; the business-side redirect above runs first, either way.
- **`/login` and `/signup` send a signed-in visitor to their home**
  (`redirectIfSignedIn` in `lib/session.ts`); the landing page at `/` never
  does, so a signed-in student can still read it. Every sign-in path picks
  the destination with `homePath` (`lib/auth.ts`): company, onboarding, or
  Home. Before this, a saved session went unnoticed: the landing
  page's Log In always opened the form, and Google's account chooser
  (`prompt: "select_account"` in `oauth-actions.ts`) made it look like a
  fresh sign-in every visit. `/signup/choose-account-type` is not redirected:
  a new OAuth identity is signed in there before it has an account (the
  callback skips it while the business side is hidden, above).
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
  renders a PDF on each resume opened, and as an action it would hold Next's keyword match behind every render. Shell components start reads that do not
  depend on `/auth/me` together with `getCurrentAccount`
  (`account-status.tsx`), or the chip waits on two
  API calls in a row on every hard load and `router.refresh()`.
- **The feed's reads send the viewer's token when there is one**
  (`viewerToken` in `(seeker)/jobs/listings.ts`), so the API can leave out a
  signed-in applicant's applied jobs. It answers null with no Supabase env
  vars, so a fresh clone's feed still loads. Those reads never take
  `revalidate`: Next would cache one applicant's list and serve it to all.
- **Signup goes through `POST /auth/signup`**, not `supabase.auth.signUp()`,
  which can only write user-editable `user_metadata` and so cannot be trusted
  with the account type. **Signup does not sign in** (KAN-293): it redirects
  to `/signup/check-email`, and the user signs in after clicking the email
  confirmation link that lands on `/auth/confirm`.
- **Turnstile** (`components/turnstile.tsx`, KAN-293) is on the signup and
  sign-in forms. It renders nothing when `NEXT_PUBLIC_TURNSTILE_SITE_KEY` is
  unset (local dev). Signup sends the token to the API as `captchaToken`;
  sign-in verifies it server-side in the Next action via `TURNSTILE_SECRET_KEY`.
  **A form passes its action state as `resetKey`**: a token passes one check
  only, and the form's reset after an action empties its input, so without a
  widget reset every retry after a wrong password failed the CAPTCHA.
- **`/auth/confirm`** (KAN-293) handles email links from Supabase in both
  shapes: `token_hash` + `type` (the templates in `docs/auth.md`, through
  `verifyOtp`) and `code` (the default templates, through
  `exchangeCodeForSession`, whose `redirectType` marks a reset). A reset goes
  to `/login/new-password` with a session active; anything else to `/login`.
  A bad or used link goes to `/login?error=…`, which says so above the form.
- **Password reset** (KAN-293): `/login/reset-password` sends a reset email
  (always shows "Check your email"); the reset link lands on `/auth/confirm`,
  which sets a session and redirects to `/login/new-password`;
  `updateUser({ password })` sets the new password.
- **Secure cookie flag** (KAN-293): `sessionCookieOptions` sets
  `secure: process.env.NODE_ENV === "production"`.
- **Signup asks the minimum** (KAN-372): first and last name, email and
  password, or Google. Middle Name and Confirm Password were
  removed: Settings adds a middle name, and a mistyped password is reset
  through Forgot Password (`/login/reset-password`). A fact a later step needs
  (location, links, work authorization) is asked in onboarding, never here.
- **A key the API's Pydantic schema doesn't declare is dropped silently,
  unless the schema forbids extra keys** (`extra="forbid"`, as the entry
  PATCH's `EntryUpdate` does; grep `backend/app/schemas/` for the rest):
  there one stray key fails the whole request with a 422. So a request body
  names the fields it sends, never spreads an object the API sent: the
  Experiences editor copied a bank entry whole, and every edit, its new
  bullets included, sent `resume_ids` and `copy_group` and saved nothing
  (KAN-505, `fieldsOf` in `(seeker)/experiences/sections.ts`). A field added
  to a request body here does nothing until `backend/app/schemas/` declares
  it too.
- **The service-role key never appears in this folder**: one `NEXT_PUBLIC_`
  prefix puts it in every browser. Env lives in `.env.local` (template
  `.env.example`); the anon key is meant to be public.
- **The upload limit lives in three places that must agree**: the API's
  `MAX_UPLOAD_BYTES`, `MAX_AVATAR_BYTES` in `lib/avatar-rules.ts`, and
  `serverActions.bodySizeLimit` in `next.config.ts`, which must stay above
  5 MB plus multipart overhead (`6mb`) or Next rejects the request before the
  action runs.
- **A profile link becomes an href only through `safeHref`**
  (`lib/profile-links.ts`, KAN-262), which allows http(s) alone. The API
  refuses anything else since KAN-262, but a link saved before then may be
  any text, a `javascript:` one included. The same file holds `webLink`, the
  browser's copy of the API's check, and `linkText`, the resume header's way
  of printing a link.
- **There is no My Profile page** (2026-12-19, when Home and Profile
  merged): Home's right rail shows the student (`home/rail.tsx`: the
  photo, the name, the headline, the home location, the school and
  Contact & Links' values), and Settings' Personal Details is the one
  editor of all of it, in two cards with a Save each
  (`settings/personal/`): Personal Details (the photo, the name, the
  headline) and Contact & Links (the contact email, the phone, the home
  location and the four links). Contact & Links had been edited only on
  My Profile, and Auto Apply, the extension and the resume header read
  it, so it moved before the page went. `/profile` is a client page that
  forwards to Home, and `/profile#writing-samples` to Writing Samples in
  Settings' Files & Sign-Up (below): a hash never reaches the server, so
  `next.config.ts` cannot do it. The page's cache (`profile-cache.tsx`)
  and its one server action (`getProfilePage`) went with it. **No account
  data in a module variable**: it outlives a sign-out and shows one
  account's data to the next person in the tab; state that must outlive
  a page lives in the seeker layout, which signing out unmounts.
- **Application Info is what the autofiller reads** (KAN-550,
  `docs/screens.md`, Auto Apply): the work authorization and
  self-identification answers, Application Answers, the Answer Bank
  (W11), the Transcript and Writing Samples (`/settings/<part>`,
  `(seeker)/settings/application-info/`), one white card each: on My
  Profile they made a long form the student scrolled past to find their
  own name, and under Auto Apply (2026-11-24 to 2026-12-21) they were a
  tab beside the queue. In Settings since, beside Personal Details, which
  holds the contact details the extension fills too. A new fact that only forms ask
  goes in Application Info. **The self-identification card is closed
  while reading** (`concealed`): it says how many are answered, and Show
  Answers opens it, since race and disability in plain view showed on
  any shared screen. Application Info's cards and Home's rail share
  `(seeker)/field-styles.ts` (`SECTION_CARD`); Application Info's cards'
  heading actions are `(seeker)/section-action.tsx`.
- **Resume facts are edited in the experience bank only** (KAN-211). An
  upload writes its reading into the bank itself (ADR 0003); no screen holds
  a second copy of an upload's facts to edit. Two editors of the same facts
  drift apart, and built resumes read the bank. Every screen that reports an
  import says it with `lib/import-summary.ts`, from the `bank` of an upload
  or a replace (the resume picker's, at the limit), or Import Again's
  response. A newer version of an upload is a delete and an upload: the
  Resumes view's row offered Import Updated Resume until KAN-362, and never
  a re-read of the stored file, which only ever read the same text. **The
  API reads every upload with AI first, the parser behind it** (KAN-732,
  ADR 0007), so no screen offers an AI reading: Read It With AI (KAN-222)
  sat beside the upload note and in the import card until KAN-353, and
  `read_with_ai` and `readWithAi` are gone. A reading takes a few seconds,
  so every upload screen says so while it waits: "Reading your resume…" on
  the dropzone (`components/resume-upload.tsx`) and the Resumes view's
  pending card, "Reading Resume…" or "Reading…" on a button (intake, the
  resume picker, the Resumes view, onboarding's Read Resume), and only
  while the file is read (`useReadingReview`'s `reading`): once the review
  is up it says the rest. The summary
  line adds "read with AI" when `read_by` is "model". **Every upload screen
  reads first and saves what the student checked** (KAN-372 for
  onboarding, KAN-895 for the rest): `previewResume` saves nothing but the
  day's AI reading, the student checks the reading in one shared review,
  and the save sends it back (`uploadResume`'s or `replaceResume`'s
  `reading`, the API's `reading` form field), so it asks AI for nothing
  more. **The review is one component, `components/resume-reading/`**:
  `ReadingCards` (the cards, which every screen shows and any part the
  review gains joins), `preview-entry.ts` (a preview entry in the row's and
  the editor's shapes), `reading-state.ts` (pure, tested: what the preview
  and the save answered, the edits), and `reading-review.tsx`
  (`useReadingReview`, whose `start(file, replacing?)` reads, opens the
  review and answers once it ends: saved, a duplicate, an error or
  cancelled). Onboarding keeps its own state and draws `ReadingCards` in
  its step with its own `EntryDialog`; every other screen draws the
  review in the bank's dialog: a dialog of its own on a page
  (`ReadingDialog`: the Resumes page, Tailor's Pick a Resume) and a step
  of the dialog it opens in (`ReadingStep`, Did You Apply?), whose head
  replaces the dialog's own and whose close hides the dialog's
  (`dialog-step` in `globals.css`). A dialog that holds the step routes
  Escape, its × and a press outside through the step's `guard`, which
  asks "Discard This Reading?" (ApplyDialog and Tailor's Your Resume Is
  Ready do); without it they would drop the reading unasked. An entry's
  pencil opens the entry form as a step with Back, never a dialog over the
  review. Only onboarding marks Replaces Earlier Copy, since only its save
  sends `replaceMatching`. Import Updated Resume warns twice before it
  saves (the picker's replace panel, the review's foot) that the new
  reading replaces the old upload's entries with the student's edits
  (ADR 0005). Import Again has no review (`backend/CLAUDE.md`, Import
  Again, says why).
  **The review looks and works as Experiences does** (KAN-732): a card per
  section with the bank's heading (`SectionMark`, the name) and rows
  (`EntryRow`, `(seeker)/experiences/entry-row.tsx`, which takes an entry's
  fields and bullets, saved or not), each entry's pencil in view, which
  opens the bank's entry form (`EntryDialog`, `experiences/entry-dialog.tsx`,
  KAN-740: Save, Cancel, and Delete, which asks across the form's foot, to
  leave the entry out), the bank's
  warning badges for what an entry lacks (`warn`, KAN-740), and
  the bank's skills (`SkillGroups`, `skill-groups.tsx`: Profile's skill
  pills, one row per group), whose × shows only in the preview's own Skills edit mode
  (Experiences' card only reads since KAN-816). **Every entry is
  open, with no chevron** (`EntryRow`'s `open`), and **every card shows all
  its entries**, with no Show All and no section's list, unlike
  Experiences: the student checks all of a reading here, so none of it
  waits behind a press. No intro line:
  the headline says what to do. Edits change only the reading in the
  browser (`components/resume-reading/preview-entry.ts` turns preview entries
  into the row's and editor's shapes), and Save Resume waits while an entry
  is open in the form, since saving then dropped the typing. Never give
  the preview a row, editor, chips or controls of its own: its own row hid
  the location, degree, GPA, coursework, issuer and link the student was
  asked to check, its own grey chips dropped the groups, and a pencil and a
  × on every row brought back the controls side by side that KAN-363 took
  off the bank's rows. Add Entry stays on Experiences, to keep onboarding
  short.
- **The Resumes view is one list of every resume** (KAN-362, KAN-404,
  `(seeker)/resumes/built-resumes.tsx`): uploaded, generated and tailored,
  newest first, as a List or a Grid (KAN-766). **The List is a table
  after the Tracker's** (`applications/list.tsx`; `ResumeList` in
  `resumes/resume-list.tsx`, rows by `ResumeCard`, 2026-11-10): one white
  card, grey headings Name, Target Job, Type and Date Modified, rules
  between rows, a row that opens the resume on a click anywhere
  (`ClickableRow`), and the actions at the right (Make Primary, Rename,
  Download and Delete in ⋮, and for picked rows in the bar over the table; Delete asks in a popover under the
  trash, `DeleteResumeConfirm`, KAN-347). After Jobright's resume table,
  the name stands alone with a Primary badge on the primary, and a
  tailored resume's job has its own column, drawn as the Tracker's Role
  cell (logo, then the role over the company), empty for the rest; no
  tile leads a row, since Type says what each resume is. The headings name each column once: as cards, each resume
  labeled its own date "Modified" or "Created", which the user found
  repetitive. Its columns do not move, resize or hide as the Tracker's
  do. **Name is two fifths of the table and Target Job takes the rest**
  (`RESUME_NAME_COL`, 2026-11-11): Name took all the room the fixed
  columns left, so a short name stood far from its job, which was cut at
  256px. **Rows are picked with select boxes, and a bar acts on them**
  (2026-11-11, after Notion's; `components/selection-bar.tsx`): a box
  starts each row's Name cell and Select All the Name heading, as Up
  Next's Role cell and heading do (the same `PickBox`); while any row is
  picked, `SelectionBar` floats over the filter row, whose other controls
  hide meanwhile (`SELECTION_ROW`), with the count, Make Primary and
  Rename (one pick only), Download, then Delete as a glyph alone (asks
  first, in `DeleteDialog`). **No close button**: a × beside the actions
  confused the user; Escape, or Select All while any row is picked,
  clears the pick. Up Next uses the same bar (Auto Apply, then Remove From
  Queue as a trash glyph), and Add Jobs stays in its place; so does the
  Tracker's list (`applications/pick.tsx`: Status, then Remove while
  every pick is a saved job). **Every page table picks the same way**: a
  new one takes `PickBox` in its first cell, Select All in that heading,
  and `SelectionBar` over its filter row. **Every page table fills its
  rows with `rowFill` and its frozen cells with `frozenFill`**
  (`components/fill-page.ts`, 2026-11-11): the shadcn row's own grey hover
  turned a picked row grey under the pointer while its frozen Job cell
  stayed purple, and an open group heading grey while a folded one stayed
  white; the base row now has only the app's hover grey, and a group
  heading draws its own light band (`table-group.tsx`), open or folded. A frozen column
  ends in `FROZEN_EDGE`, darker than the row rules, so it reads as
  apart (after Notion's). **Draw that edge as a 1px `after:` line inside
  the sticky cell, never a `box-shadow` outside it**: the shadow showed
  only as a short tick mid-row, and the user saw no line. Each row keeps its current
  actions with the page (`RowPick.register`), so the bar runs the very
  handlers ⋮ runs. Each row keeps ⋮ alone in a 48px column
  (`RESUME_ACTIONS_COL`) for one resume at a time. Hover icons came
  first: over Date Modified, which they hid and ran past into Type, then
  in a 144px column of their own, empty at rest, with ⋮ beside them
  holding the same four; the user found both wrong. The grid has no
  boxes. The bar's words fold to icons below `@lg` of the filter row (a
  phone's). Cover Letters' table (`cover-letters/cover-letters.tsx`) uses
  the same column constants, so a width change here changes both tabs.
  **Both layouts scroll with the page**, as the Tracker's table does
  (2026-11-10): the list, then the grid, scrolled inside their own box
  down to the page's foot from KAN-434 (`ResumeScroll`'s `fill`, which
  Tailor's Pick a Resume keeps), and once the table scrolled with the page
  a switch of layout also switched how the page scrolled. The loading
  frame draws the layout the cookie names ((list)/loading.tsx), or the
  page jumped from a table to the grid as it loaded. **The grid is
  archived** (`GRID_VIEW_LIVE` in `resumes/view.ts`, false; the user's
  call, 2026-12-25): the table is the only layout and there is no switch,
  as with the Jobs page's Card View. Its code and cookie stay. **It is laid
  out as the Applications Tracker is**, so keep the two alike: the search
  on its own row, then the Sort dropdown first (Date Modified, the
  default, and the rest in `?sort=`, KAN-366; first in the row since
  KAN-827, as on every page toolbar) and the Type filter (`FieldFacet`,
  the Applications list's dropdown, in `?type=`) with Upload
  Resume and Generate Resume at the right, both above the list, and `EmptyState` in the list's place
  when no card shows. Upload Resume and Generate Resume never sit in the
  shared header. Two table versions came first in KAN-362, one with Type
  and Last Edited columns and sort headings, one with each row's icons in
  a `⋯` menu; the user found the columns useless beside cards that each
  said what they were, and the menu hid the actions students use. The
  table came back on 2026-11-10 with the icons kept on hover. Three views behind pills, then
  tabs, came before that: each split one list though every card acts
  alike, and a student had to look in three places for their latest
  resume. **The list is flat, as the grid is** (2026-11-10): every card
  the search, Type and Sort leave, in the sort's order, the starred resume
  first. It was grouped by type from KAN-404 (Uploaded, Generated, then
  Tailored, each under a sticky heading with a pill and a count that
  folded it, `?collapsed=`), so the uploads, capped at 5, did not sink
  under the tailored resumes, which have no cap. The user dropped the
  groups once the grid came without them: the headings looked ugly beside
  it, and the Type filter finds one type. Do not group one view and not
  the other. **Keep one scroll for the list, never a scroll box per type
  and no Show N More**: nested, the wheel and a finger get caught in the
  inner box, and a per-group limit with Show N More (Notion's) was built
  and turned down by the user, who wants the list to scroll on.
  **Below a 42rem row the filters are two even rows** (Type and Sort,
  then the two buttons), and below 24rem the buttons say only Upload and
  Generate (`ShortLabel`, "Resume" kept for screen readers): wrapped as
  one row the buttons sat alone at the right, and "Generate Resume"
  broke onto two lines on a phone. **Every resume picker dialog draws
  the same list** (KAN-406): `components/resume-list.tsx` holds the
  scroll (`ResumeScroll`: five cards in a picker, the page's foot with
  `fill`) and the pickers' group heading (`ResumeGroup`), and each screen
  draws its own cards in it, the Resumes page's with their actions, a
  picker's with a radio. The pickers still group by type; the Resumes
  page stopped on 2026-11-10 (above). A change to how the list scrolls
  goes there, so the page and the dialogs never drift apart again. The picker's row is the page's row
  cut down: the search, the Type filter and, where the dialog takes a
  file (Did You Apply?, Tailor), Upload Resume, which at the 5-upload
  limit asks which upload the file replaces, under the row. No Sort and
  no Generate Resume: a dialog holds a few resumes with the likely pick
  first, and a resume generated mid-dialog is not the file a student
  sent. The dialogs' dropzone sections went with KAN-406, as the
  Resumes page's had in KAN-362. A picker given `onPreview` (Tailor's
  step 1) adds a Preview eye to each card, which opens the resume and
  never moves the pick; the other dialogs pass none.
- **Every resume opens a page of WorkIt's own** (KAN-366): a built resume
  the editor (`(seeker)/resumes/[resumeId]`), an upload its view page
  (`(seeker)/resumes/uploaded/[id]`, the static segment winning over
  `[resumeId]`). The upload's page reads the PDF on the server
  (`readUploadedResume` in `lib/resume-queries.ts`, server-only: it starts the resume list and the file link together, then downloads the PDF, base64, only for a listed PDF; the list still decides the 404; KAN-368) and draws it with
  the editor's `PdfPages` and no click targets; a DOCX gets a Download
  card, since pdf.js cannot draw one. Its bar (the editor's look) holds
  Make Primary, Rename, Delete and Download, calling what the upload's
  card calls, and reads the name and star back with `router.refresh()`
  rather than guessing them. A built resume's card had an eye (KAN-358)
  that showed it in Tailor's Preview dialog until 2026-11-10, when it came
  off so every card has the same four icons (`docs/screens.md`, Resumes);
  the duplicate modal's first page still passes the resume's `edited_at`
  as `version`, because the preview keeps each answer for the app's life
  and would show a PDF from before an edit. An upload's card opened its Storage link in
  a new tab until then (`lib/preview-resume.ts`, now gone), so an upload
  left the app and a DOCX simply downloaded.
- **The Experiences view shows All Experiences, with no resume filter**
  (KAN-1129, 2026-12-21, the user's call): the page is fixed to `ALL`, Add
  sends no resume, a `?resume=` is ignored and the Jobs page's Import Your
  Resume opens plain `/experiences`. The rest of this bullet is the filter
  as it was (KAN-343, KAN-440, ADR 0005, `../docs/bank_by_resume.md`);
  `resume-filter.tsx` stays, unmounted, to bring it back. The
  toolbar's **resume filter** (`(seeker)/experiences/resume-filter.tsx`,
  the design review of 2026-12-03) is a dropdown in the filter row, drawn
  as the Tracker's Company dropdown with its search (`facetClasses`), that
  names what the page shows and takes the brand tint while a resume is
  picked; All Experiences first, then the uploads, the generated and the
  tailored resumes (`filterChoices` in `holdings.ts`), each with its kind
  or posting under its whole name and the shared `PrimaryBadge`. A pick
  applies at once; Clear, at the row's end, goes back to All Experiences
  and empties the search. It replaced the Showing card (KAN-361), a
  full-width card that opened Choose a Resume to Show (`ChooseResume`,
  `resume-bar.tsx`, which the resume editor's Experiences picker still
  opens): a filter that looked like content, three presses to a pick. The
  page opens on `?resume=`, else All Experiences. The rules (which items a pick shows, the opening pick, the "Also
  used in" line) live in `(seeker)/experiences/holdings.ts` and read only the
  API's `resume_ids`; never work out a resume's items in a component.
  Intake always gets the whole bank. Add sends the pick (`createEntry`,
  `addSkill`), so the new item belongs to that upload or shows on that
  built resume and stays in view. `resume_ids` names at most one upload,
  so the note in an entry's editor (KAN-363, "Saving also changes this
  entry on …") names built resumes only, each name a link that switches
  the pick to that resume. The entry's view names none. Open Resume, beside the filter while a resume is picked, opens it as a Resumes row does (the
  editor, or the upload's own page, `/resumes/uploaded/[id]`); Rename,
  Download, Make Primary and Delete stay on the Resumes view, so the page
  never shows a resume deleted from under it. All Experiences was removed
  (2026-10-23) and came back (KAN-440): copies group by the API's
  `copy_group` (`rowsOf`), never by a rule in the browser. **Every item must show under All Experiences**: a copy no resume holds, with
  bullets its row does not show, stays a row of its own (`rowsOf`). Not From
  an Upload did this job until KAN-440; removed once too early, it
  left 96 entries and 242 skills of 8 students that every reader used but
  no student could see, edit or delete, so it came back (2026-10-24).
  Clear All (KAN-352) deletes what a card shows, from the whole bank, as
  Delete Entry does (`docs/screens.md`, Resumes & Experiences).
  **Editing is two levels, after LinkedIn's profile** (KAN-740): a card
  shows its first three entries (`SHOWN` in `bank-screen.tsx`) and "Show
  All 17 Projects"; its heading holds a + (Add Project) and a pencil
  (Edit Projects), which opens, as Show All does, the section's whole list
  (`SectionDialog`, `section-dialog.tsx`) with a + and a ⋯ (Clear All under
  one resume; a custom section's Rename and Delete Section). The card's
  rows have no pencil (the user's call, 2026-11-09: the heading's pencil
  is the card's one way to edit, and a pencil on every row beside it read
  as two ways to do one thing); an entry's pencil, in the list, opens its
  form ("Edit Project",
  `EntryDialog`, `entry-dialog.tsx`): every field the inline editor had
  (`EntryEditor`'s `framed`), a body that scrolls and a foot that stays,
  Delete left, Cancel and Save right. Opened from the list, the form is a
  step of the list's dialog with a Back arrow, never a dialog over it, and
  its questions (Delete's, Clear All's, Delete Section's, "Discard Your
  Changes?") are a bar across the dialog's foot (`ConfirmBar`), never a
  modal over it (`docs/design.md`, Dialogs). A search shows every match on
  its card, and so does Scout's card, so a found entry is never behind Show
  All. On Experiences, 14 to 17 entries a card ran the page very long, and
  each edit opened inline in it. **Skills edit in a dialog of the same
  frame** (KAN-816, `SkillsDialog`, `skills-dialog.tsx`; `docs/screens.md`,
  Edit Skills): the card's + opens it on its add form and its pencil opens
  it, so the card only reads. They kept an edit mode of the card's own
  until then, a pencil and × on every chip with Done in the pencil's place:
  the one section that edited in place. Every card had that mode until
  KAN-732 (KAN-363), and only in it did entries show their pencil: a press
  before every edit. **The dialog's groups, moves, renames and merges are
  pure** (`skill-order.ts`, tested), and its drag parts are the editor's
  Sections panel's (`components/sortable-list.tsx`): a new list the student
  orders by drag uses them, never a third copy. **A chip under All
  Experiences is every copy of its name** (`skillCopies`): a move, rename,
  × or Delete Group sends every copy's id, or the next copy came back as
  the chip, in its old group. Never put Clear All back in a heading as a word: there
  it sat one slip from Add. **One editor at a time** (KAN-732) now holds by
  itself: the form is modal. **Typing is never dropped without a
  question**: Escape, the × and a press outside ask "Discard Your
  Changes?" while the form holds typing; Cancel discards at once, and
  nothing closes while a save runs. **Each focus move in a dialog happens in
  the render that makes it** (a layout effect: a step's first field, the
  list's pencil, a bar's Keep It), since Base UI puts a lost focus on the
  dialog itself in a microtask, and a move one frame late lost to it; only
  the dialog's close gives the focus back a frame late (`BankDialog`'s
  `finalFocus`), since the same render can draw what it changed (a new
  card's +, a deleted row's neighbour). A dialog's ids differ from the
  page's (`section-list-<id>-edit`), since the page stays in the document
  under it. A Lines section's Delete Section still asks in a modal
  (`DeleteDialog`), since it sits on the page; Skills' Clear All asked
  there too until it moved into their dialog's ⋯ (KAN-816).
- **A skill's × and a resume's Delete Resume are optimistic** (KAN-388):
  the item leaves the screen at once and the delete runs behind it. The
  screen that holds the list owns the delete: a resume's through
  `useOptimistic` in a transition (`remove` in `resumes/built-resumes.tsx`),
  where a failed delete ends the transition with the item still in state,
  so React puts it back, and the error shows where the list's own errors
  show, since the row's error line left with the row. **The Skills dialog
  shows every change at once and saves behind it** (KAN-816,
  `skills-dialog.tsx`): its groups as changed (`draft`) stand in for the
  bank's, and its saves run one at a time, in the order made (`enqueue`):
  a × deletes, + adds, and a move, rename or merge waits in line once and
  sends the whole order as the dialog then has it, so six arrow presses
  are two saves, never six that could land out of order. Once nothing is
  left in line the bank is read back and the draft goes; a failed save
  shows its message, and the read-back puts the list back. A field stays
  read-only, never disabled, while its add saves: a disabled field drops
  the focus, and the next skill is typed straight after. In a hidden
  Browser pane a save can stand at "Saving…" for a minute (the page's
  timers are throttled): check with the pane in view. A delete that worked drops the item from state itself before
  any read-back: a failed reload would otherwise bring back an item the
  API had deleted. Anything else a delete can change still reads back (a
  resume's delete can move the star). Clear All, Delete Entry and the
  upload page's Delete still wait for the API behind a busy button: they
  confirm a count or leave the page.
- **Every section always has its card on Experiences** (KAN-814, which
  reverses KAN-440's quiet line, `../docs/bank_by_resume.md`): Education,
  Work Experience, Projects, Leadership & Activities, Awards,
  Certifications, Skills, then the student's own. An empty one is a short
  card with its usual + and pencil and one line from `emptyLine` and
  `WHAT_GOES_HERE` (`(seeker)/experiences/sections.ts`); only a search hides
  a card. Never move empty sections back to one line under the page: at
  the foot, in small grey type, students missed that the sections existed.
  Add a Section is the last row of Add Experience's menu, which the held
  toolbar keeps in reach. It is not under the side menu (the user's call,
  2026-12-21): under a long menu it was hard to find and reach.
  The section is **"Work Experience" on every screen** (`SECTIONS`'
  label), since "Experience 14" beside the page's name read as a count for
  the whole page; a printed resume and the editor's Sections outline of it
  keep "Experience" (`SECTION_LABELS` in `resumes/[resumeId]/model.ts`,
  mirroring the API's `fields.py`), and its entries stay a "Job". Its mark
  is Phosphor `Buildings` and Projects' is `Cube` (KAN-1164) in
  `section-icons.tsx` and `intake-steps.tsx`, which change together, with
  WorkIt for Mac's own copy of the marks it draws (`HEADS`,
  `../apply-agent/window/src/profile.tsx`). A custom section's mark comes
  from its name (`customMark` in `sections.ts`, `docs/screens.md`): a name
  added to `SUGGESTED_SECTIONS` needs one there too.
- **The Experiences view has one toolbar, held, and a side menu** (the
  design review of 2026-12-03, `(seeker)/experiences/bank-screen.tsx`). The
  toolbar is every page table's (`../docs/design.md`): the search with Add
  Experience at its right (`add-menu.tsx`: a menu of the sections and Add a
  Section, each opening what that card's + opens), on one row, with Clear
  beside the search while it narrows the page; it has no filter row since
  the resume filter went (KAN-1129), and `FeedHeader` draws no room for one
  when it gets no children. It is the Jobs page's `FeedHeader`, so it
  stays at the top while the cards scroll under it, with the hairline once
  they do. **The menu and the cards stand 16px under that hairline** (the
  grid's `@4xl/main:pt-4`, the menu's sticky top `--bank-bar` plus 1rem),
  as far as the search stands above it: with none, the stuck menu sat on
  the line itself (the user's catch, 2026-12-21), while a jumped-to card
  landed 16px below it. Beside the cards, the shared side menu
  (`components/side-nav.tsx`, Settings', whose Application Info items sit
  under a group name from `sm` up (`group`, 2026-12-21), with each
  section's count under the pick) stands under the toolbar, lights the
  section in view and glides to a card on a click (`useSectionSpy` in
  `section-nav.tsx`); only the cards move. Its column is 15rem, for
  "Leadership & Activities" and a count. **Experiences draws it as a
  track** (`variant="track"`, KAN-1129, `docs/screens.md`): a grey line
  with a brand mark that glides to the lit section, a hover fill that
  glides under the pointer, no tint on the lit item; Settings and
  Application Info keep the default `fill` look. The sliding layers are
  measured on each item's `li`, never its link: the items' entrance
  (`animate-rise`, filled forwards) leaves a transform on the `li`, which
  made it the link's offset parent, and every link measured 0px, so the
  mark never left the first item. The line stops `MARK_INSET` short of
  the list's ends, as the mark does of its item, and the list drops its
  phone-row `pb-1` in the track, so the two meet flush on the first and
  last items (8px and 12px of grey showed past the mark, the user's catch,
  2026-12-21). **`experiences/loading.tsx` draws this layout as bars**
  (the toolbar's one row, the track, two timeline cards): change it with
  the page, as it kept the old layout for a day. Under `@4xl/main` the toolbar
  scrolls away (`@max-4xl/main:static`) and the section nav (KAN-349) takes
  the menu's place: one sticky row of links, each with its count (an
  empty section's 0 muted to `ink-meta`, KAN-814), the one in view lit,
  one row at every width, scrolling sideways where it does not fit. On a
  phone Add Experience wraps under the search, whole. The toolbar's
  height is measured into `--bank-bar`, which places the menu and every
  card's scroll margin (`CARD_SCROLL`: under the section nav's 64px, or the
  toolbar's height and 16px): a card added to the page takes `CARD_SCROLL`
  and an `id` of `section-<id>`, or a jump to it (and Scout's scroll) lands
  under the toolbar. A click keeps its link lit until the student scrolls
  on: lit by the scroll alone, a click on Certifications ended with Skills
  lit, since a short last card never reaches the top.
- **A card's heading and rows share one left edge** (the design review of
  2026-12-03): the section's glyph, grey (`SectionGlyph`), sits in the
  column the timeline's dots take (KAN-1129), so the heading's words, every
  title, the empty line and the skills start where the heading's words do
  (`CARD_BODY`, 24px). In a section's list the rows' chevrons take that
  column (`EntryRow`'s `keepRoom`), and row rules run the dialog's full
  width.
- **Dated sections are a timeline on the page; the rest of the app keeps
  `EntryRow`** (KAN-1129, `(seeker)/experiences/timeline-entry.tsx`,
  `docs/screens.md`, Experiences). Education, Work Experience, Projects,
  Leadership & Activities and custom sections of entries draw
  `TimelineEntry` down one line (`TimelineRail` with `ENTRY_RAIL`: the
  18px dot column under the heading's glyph); Awards and Certifications
  draw `EntryTile`s in a grid (`TILED`, `SHOWN_TILES` in `bank-screen.tsx`).
  A section's list, the resume editor's panel and onboarding's preview keep
  the compact `EntryRow`, so a change to what a row says goes into both. **The
  line and the dots are one part** (`components/ui/timeline-rail.tsx`),
  which an application's timeline draws too: a new vertical timeline takes
  it, never a copy of its classes. **An entry folds nothing** (the user's
  call, 2026-12-21): every bullet and detail shows whole, with no Show More
  or Show Less, since the bank is where a student reads what they wrote and
  a fold hid most of it a press per row; the side menu keeps a long page one
  click from end to end. A card still lists its first rows and then Show All
  (`SHOWN`, `SHOWN_TILES`), and a tile still cuts its first bullet to two
  lines. **A `line-clamp` goes on a span inside an `li`**, never the item:
  on the item it replaced the `list-item` display and took the bullet's dot
  away (the row's old clamp). **A row's dates stand at its title line's
  right end** from `@xl/main` up, as `EntryRow`'s do and a printed
  resume's: under the title, with the row's text held to 68ch, a wide card
  was bare on its right side (the user's catch, 2026-12-21). Below that
  they drop under the title, where beside it they would squeeze a long
  title, and `experiences/loading.tsx` draws them the same two ways.
  **A new page on made-up data goes in
  `app/(mock)/`**, which needs no sign-in: under `(seeker)` its layout sends
  a signed-out reviewer to /login (2026-12-25). Never put a page there that
  reads or saves real data. **`/experiences/mock` is the page on a fake
  bank** (`(seeker)/experiences/mock/`, a 404 in any build but `next dev`,
  as `/dev/app-host` is): every section filled and each state a row takes,
  to review the look without real data. `BankScreen`'s `demo` stops every
  editor, the Skills dialog and the section forms at one guard
  (`mockOnly`), which says so in a toast, and skips `reload`: a save there
  would write the fake rows into the signed-in student's real bank. A new
  way to open an editor goes through `openFrom` or `openSkills`, or it
  needs the guard too. A new state a row can show joins `fake-bank.ts`. It
  sits under `/experiences`, not `/dev`, so the sidebar lights Experiences,
  and `experiences/loading.tsx` is the right skeleton for it.
  **An entry's dot is one small grey dot, whatever its dates** (KAN-1164,
  the user's pick, 2026-12-25): it marks where the entry starts and carries
  no state, and the words say when (the dates, "Expected", the green Present
  badge). A grey ring for the past, a brand ring for Expected and a filled
  green dot for Present read as steps of a progress bar, so a finished job
  looked unfinished. **Colour on a card is a badge's**: green Present
  (`positive`) and the amber badge for a missing fact. The marks, dots,
  chevrons and bullet dots are grey and the skill chips are Profile's pill
  (`Badge` `tag` `pill`): purple on all of them read as a page of links,
  and the settled rule (`../docs/design.md`) gives Experiences no
  exception. `SectionMark`, the tile beside a dialog's title, is grey too,
  in the editor's Experiences picker and onboarding's preview as well.
- **Applicant server actions call the API through `applicantCall`**
  (`lib/applicant-call.ts`, server-only): the session, the Bearer token,
  GET/DELETE/fetch, and a `Result<T>` (`data`, `error`, `status`) that never
  throws. A new action file under `/applicants/{id}` wraps it with its own
  base path rather than copying the fetch.
- **An API error's message comes from `extractErrorMessage`** (or
  `errorMessage` for a body already read), which reads all three shapes of
  `detail`: a string, Pydantic's list, and an object with `message` plus
  the row it names (the duplicate resume 409s, KAN-267). Reading
  `detail` as a string alone showed "Something went wrong" for those.
  A duplicate upload (`uploadResume`'s `duplicateOf`) is no failure for
  onboarding: the file is already there.
- **Onboarding shows a resume's reading before saving it** (KAN-372, ADR
  0006): `previewResume` (saves nothing), then `uploadResume(fd, {
  replaceMatching: true, reading })` on the student's Save Resume, which
  replaces the other uploads' copies of the same entries. Every other
  upload screen reads first too (KAN-895, `useReadingReview`), saves with
  `reading` but never `replaceMatching`, and keeps ADR 0005's one-owner
  rule. Its
  Contact page then saves the home `location` and the links through
  `updateProfile`, checked with `webLink` first, the same fields Settings'
  Contact & Links edits. Screen: `docs/screens.md`, Applicant onboarding.
- **Onboarding never asks the self-identification** (KAN-387): its
  Authorization page asks only work authorization and sponsorship, never
  `SELF_ID_KEYS` (gender, Hispanic or Latino, race, veteran,
  disability). The extension asks them on the first form that does and saves
  them through the same PATCH; Application Info's Voluntary
  Self-Identification card edits all of them (KAN-550). A new
  self-identification question goes into `SELF_ID_KEYS` too, and into the
  extension's copy of the options (`autofiller_extension/src/background/self-id.js`).
- **Onboarding is one question per page, and Find Jobs opens /jobs** for
  every student. **Build makes the resume at once, from scratch**
  (`make-resume.ts`, Generate's `blank`: the header alone, whatever the bank
  holds) **and the editor's Getting Started walkthrough teaches the rest**
  (2026-11-18, `docs/editor-walkthrough.md`: one path down the page, header
  first, cards of a line or two with a pointing hand tapping the control to
  press, each section's step open while the student adds as many as they
  have, practice examples in Add Experiences for a student with nothing
  saved; from 64rem only). An upload opens as an editable copy with the same
  walkthrough. It replaced a fixed one-action-per-
  section tour, and before that three builder pages and a sketch of the
  student's typed words, which read as the real resume.
  **Once the resume step's resume exists, the step is that resume**
  (`made-review.tsx`): the real editor for one built there, with Scout's
  panel beside it for Sections and Format, the file for an upload, full width
  under onboarding's logo and footer, whose Continue goes on to
  Authorization; the editor's data is read with the same server actions its
  page reads. Opening the editor's own page in the app's shell instead read
  as if onboarding were over. **The Sections panel lists Education,
  Experience, Projects and Skills even when empty**, for their Add
  (`printedSections`' `withEmpty`): an empty resume listed nothing to add to.
  A tour step's control carries `data-tour`. **No onboarding page
  scrolls** at 1440 x 800 or 1366 x 680: one question a page, a tight
  chrome, and the `short` variant (`globals.css`) under 760px of height;
  measure a new page at both before it ships.
  (2026-11-16, after Figma's sign-up; `docs/screens.md`, Applicant
  onboarding). The white left half asks; the right half
  shows one graphic a stage (2026-11-17): for the feed's questions
  (`onboarding/applicant/preview-panel.tsx`) the student's Jobs page
  building from the answers, its cards from `preview-jobs.ts`: three real
  employers per role slug, shaped by every answer. A role added to the Role
  filter gets a row there. The pages are `WIZARD_PAGES` in `steps.ts`, in
  two tracks: setup (Role to Links; Start Date only with an internship),
  whose last page saves everything and
  opens /jobs, and the extension track (Extension, Add Claude, Practice),
  opened only by `EXTENSION_STEP_PATH`. Each page's address is
  `?step=<slug>` (`PAGE_SLUGS`), written with `history.replaceState` as
  the student moves; a new page needs a slug there. A new question is a new page with
  one question, or two that belong together, never a third on an existing
  page: the old first page held seven and the student scrolled a form. Its
  controls come from `role-step.tsx`'s pieces (`JobTypeChoices`,
  `WorkplaceChoices`...). Settings drew them too, as Job Preferences,
  until KAN-1104 (2026-12-19) made the answers the student's first saved
  filter, the default, kept and changed on the Jobs page from then on
  (the Saved Filters menu, below). Role: onboarding shows eight hand-picked roles as tiles
  (`POPULAR_ROLES`, by slug; not the eight with the most postings, which
  put Sales Representative and Nurse first) over the search
  (`PopularRoleChoices`, with the rest behind Search All Roles, a
  dialog with its list already open, `SearchDialog`, as Location's other
  places are: on the page each list scrolled the page). **A role WorkIt doesn't list can be
  typed** (2026-11-16): `FeedFilters.customRoles`, `?custom_role=` and the
  saved filters' `custom_role`, which the API finds in job titles, one
  Role filter with the picked roles. Every Role picker holds both in one
  list of values, a typed role as `custom:<text>` (`roleValues`,
  `roleOptions`, `splitRoleValues` in `jobs/filter-query.ts`);
  `SearchPicker`'s `create` adds one ("Add “UX Researcher” as your own
  role", `addCustomRole`) in onboarding and All Filters, and the
  Jobs page's Role dropdown lists them first, to untick. Anything that
  checks for a role counts both. The preview's chips show only the answered ones and the
  current page's, and its score rings only once a resume is saved.
- **Onboarding's Add Claude page is optional and before Practice** (KAN-507,
  `onboarding/applicant/claude-step.tsx`): the install link from
  `claudeConnectorLink()`, read in `page.tsx` and passed down, and
  `getClaudeConnected` asked every 3 seconds while the page shows, so the
  line turns done without a reload. Its main button is Skip for Now,
  which goes on to the practice batch, until Claude is added; then Next
  (KAN-572).
  The extension's add-Claude moment (KAN-387) already skips a student whose
  connector is added: keep that check there, not a flag set here.
- **The Answer bank is edited in Application Info's Answer Bank only** on
  the website (`(seeker)/auto-apply/info/answer-bank.tsx`,
  `lib/answer-bank-actions.ts`; `docs/screens.md`, Answer Bank). WorkIt's
  rule decides what enters, so a save can come back kept out with its
  reason; the part shows it and keeps the text. Each change is one PATCH
  and the list changes from its reply: never read the bank again after a
  save. WorkIt Auto Apply's window has the same design
  (`apply-agent/window/src/answers.tsx`), so a change to this one goes
  there too.
- **Writing samples are edited in Application Info only**
  (`(seeker)/auto-apply/info/writing-samples.tsx`,
  `lib/writing-samples-actions.ts`, KAN-387, KAN-550): the extension's ask
  after a first written batch links to `/auto-apply/info#writing-samples`,
  which opens Add. Keep that anchor. Versions before KAN-550 link to
  `/profile#writing-samples`; `(seeker)/profile/page.tsx` forwards that
  hash with a full load (`window.location.replace`), since a hash never reaches the server
  and Writing Samples reads it only as it mounts. Keep the forward while
  those versions are installed. The samples go to the student's own
  Claude only: never send them to a WorkIt AI route. Remove's Undo adds
  the text again as a new sample (KAN-562).
- **The transcript is edited in Application Info only** (`(seeker)/auto-apply/info/transcript.tsx`,
  `lib/transcript-actions.ts`, KAN-369): one file, uploaded, replaced or
  removed there, with the resume's file checks (`resumeFileError`). The
  autofiller attaches it to a form's transcript upload. **Remove's DELETE
  waits for its toast to close** (the toast's `onClose`, KAN-562): the page
  can't upload a deleted file again, so Undo is the DELETE never sent. An
  upload in that time sends the DELETE first, or it would remove the new
  file; leaving the page sends it at once. **Settings' Remove Photo and
  Written Answers' Remove hold their DELETE the same way** (KAN-818,
  `settings/personal/personal-details.tsx`,
  `auto-apply/answers/remove-answer.tsx`): a photo can't be put back, and
  saving an answer again would run the checks again and make it the
  student's own. Written Answers said Delete and asked on the line under
  the answer until then.
- **The uninstall survey is `/uninstalled`** (KAN-471): the page Chrome
  opens when a student removes the extension (`?v=` the version removed).
  Public, outside both shells, and it asks no sign-in: the answer goes to
  `POST /uninstall-answers` with no session and names no one. Its reasons'
  values (`uninstalled/answer.ts`) are the API's schema and the table's
  CHECK: change all three together. The action forwards the student's
  address (`cf-connecting-ip`) as `x-workit-client-ip` for the API's
  per-sender cap only; a 429 still thanks the student.
- **The practice forms (`lib/practice-form.ts`) import nothing** (KAN-378):
  they are whole HTML pages, served by a route handler, and the extension's
  end-to-end test imports the module to serve the same bytes, so it can't
  reach `@/` or React. Their Submit must never send anything; keep it the
  page script's `/thanks` navigation. They copy WorkIt's tokens by name:
  change them with `globals.css`.
- **A built resume's download keeps nothing** (KAN-267): the PDF through
  `renderResumePdf` (base64 and its `file_name`), the Word file and the
  PDF's LaTeX source through `downloadResumeFile(id, "docx" | "tex")`
  (`lib/built-resume-actions.ts`), saved by the
  browser from a Blob (`resumes/download-menu.tsx`). Until KAN-267 every
  download went through `sendBuiltResume` and kept a sent resume in
  Storage, so the bucket filled with files no employer saw; that action is
  gone. The missing-character warning still holds a PDF until Download
  Anyway. Pick a Resume is hidden for now (`frontend/docs/screens.md`, Job
  posting page): Apply Now opens the employer's page and asks "Did You
  Apply?", whose Yes keeps the pick through `applyWithResume`. It went through
  `applyWithResume` (KAN-220) at Apply wherever it
  sits: the job posting page and the feed cards on /jobs and /search
  (KAN-290). It keeps its sent resume: the student
  is told WorkIt kept a copy, so it is never deleted behind their back.
  **Resume files download on Resumes & Experiences only** (KAN-267): the
  editor's Download and an upload's row (`lib/save-file.ts`). The Apply
  dialog links there (Open in Resumes) and downloads nothing, though the
  API still answers a send's file (a Storage `url`, or for a snapshot the
  PDF as `data`) for auto apply. No
  screen lists sent resumes since the Resumes view's Sent card went
  (2026-10-18); a job posting's page says which one went there.
- **Unsaved drafts kept across a reload go through `lib/local-drafts.ts`**
  (intake's draft entry, KAN-213, and its skipped sections, KAN-214), and
  so does a per-browser view preference that should leave with the student
  (the Applications list's column layout, KAN-282): one key prefix, cleared by Sign Out in
  `account-menu.tsx` and in Settings, by Delete Account, and on the login
  page, which an expired session also reaches. A draft stored under any other key outlives sign-out.
- **The Last Used badge on /login's Google button** (KAN-1114,
  `lib/last-sign-in.ts`; `markLastUsed`, which only /login passes since
  KAN-1126: beside "Sign up" it contradicted the button) is the one per-browser value kept outside that
  prefix on purpose: it helps the next sign-in, so Sign Out must not clear
  it. It holds only the method's name (`google`, `linkedin_oidc` or
  `email`), written when the button or the email form's Sign In is pressed.
  `OAuthSubmit` reads it after hydration with `useSyncExternalStore`, so
  the server draws no badge.
- **To test a page behind sign-in, use the shared test account**:
  `TEST_ACCOUNT_EMAIL` / `TEST_ACCOUNT_PASSWORD` in the root `.env`. It is a
  normal applicant with test data only, on the one shared Supabase project, so
  it signs in to the live site too. Never create an account for testing, never
  give this one admin or company rights, and never put real personal data on
  it. If the variables are missing, run `npm run env` (or `npm run worktree
  -- --env-only`); if they are still missing, ask the user. Never write the values into a
  committed file, PR or comment: the repo is public.

## Admin pages

`/admin/fill-reports` (fix reports, KAN-369; `../docs/fill-reports.md`) is the
team's tool, outside both shells: the reports students sent from the
extension, a report's fields and fix brief, Copy / Download Fix Brief,
Download Form Fixture, and its status and note. **The API decides who is an
admin** (`WORKIT_ADMINS`) and answers 403 to anyone else, which the pages
turn into the 404, so a student never learns the page exists; nothing on
this side checks a role. The fixture and the brief are route handlers that
forward the token and answer a download (text/plain for the fixture, never
rendered: it is an employer page's markup). `lib/fill-reports.ts` is the
pure half (shapes, the list's query, `node --test`), `fill-report-queries.ts`
the server-only reads, `fill-report-actions.ts` the triage.

**Every admin page counts its days and prints its times in Eastern Time**
(2026-12-11, the user's call, in place of UTC): `lib/admin-time.ts` holds
the zone, `America/New_York`, written "ET" (never "EST", which is wrong
half the year), and the API counts the same days
(`backend/app/queries/admin_days.py`). A page's last day is the Eastern day
of the API's `read_at` (`easternDay`), never `read_at.slice(0, 10)`, which is
the UTC day and is a day ahead after 7 PM. `when` prints a time with no
zone; a table puts "(ET)" in its column's heading, a time on its own uses
`whenET`, and a chart's note says "Days in ET". **The students' daily
limits still count UTC days** (`backend/app/services/usage.py`), so a page
that says when one resets says it with `limitReset` ("7 PM ET", 8 PM in
summer), and a limit's count ("AI Readings Today") is the limit's own UTC
day, not the page's Eastern one.

`/admin/fill-health` (fill numbers, KAN-476) is the same kind of page: per
job system per Eastern day, the extension's fills, the share with no failed
field, the needs-you rate and the top error names, filtered by days and
engine version, from `GET /admin/fill-health` under the same
`WORKIT_ADMINS` gate (403 → the 404). A job system that breaks shows as its
No Failed Field share dropping. `lib/fill-health.ts` is its pure half (the
query, the percent; `node --test`); its read is `getFillHealth` in
`fill-report-queries.ts`.

`/admin/resume-reading` (who read each uploaded resume, KAN-953) is the
same kind of page, from `GET /admin/resume-reading` under the same
`WORKIT_ADMINS` gate (403 → the 404): the model or the rule-based parser,
from the API's reading log. `lib/resume-reading.ts` is its pure half (the
shapes, each reason's name and whether it is a model's failure, the
status rule `statusOf`, the sums; `node --test`), its read is
`getResumeReading` in `fill-report-queries.ts`, and `resume-reading/`
holds the page (the read), `view.tsx` (the page drawn from one answer),
`parts.tsx` and the client table. It shows counts and an account id only,
never resume text. Each period is one read of the API (a median cannot be
cut from a longer period's answer, as Scrape Health cuts its days).

`/admin/ai-usage` (every call WorkIt made to a model, KAN-439) is the
same kind of page, from `GET /admin/ai-usage` under the same
`WORKIT_ADMINS` gate (403 → the 404), which reads the API's AI call log
(`backend/CLAUDE.md`, "AI use for admins"). Its question is whether there
is AI left today: red when Resume Upload's AI readings are used up (every
upload then gets the rule-based parser alone), amber when they are at 80%
(`NEAR`), a model has a fifth or less of a day's limit left (`isLow`) or a
provider refused a call today, green otherwise (`statusOf` in
`lib/ai-usage.ts`, its pure half with the feature and provider names, the
sums and the limit wording; `node --test`). Its read is `getAiUsage` in
`fill-report-queries.ts`, and `ai-usage/` holds the page, `view.tsx` (the
page drawn from one answer), `parts.tsx` (the summary, Features and Models
cards), `calls-chart.tsx` and the client accounts table. Five blocks, each
the page's width, in the order the user picked from a preview on made-up
numbers (2026-12-09): the summary (AI Calls, Tokens, Paid Cost, Resume
Upload Today "of" its pool), AI Calls per Day by feature, Features, Models
and Accounts. **A paid cost is "Paid Cost" everywhere** (2026-12-11, the
user's pick; it was "Cost on a Paid Plan", a header three times wider than
its values), written by `paidCost`: "<$0.01" for a cost that rounds to
nothing, where Resume Reading's `dollars` writes "$0.0040". **A call is a try**: a model that refuses and the
next model that answers are two calls, and the Calls help says so.
- **Features always lists the four a student can meet**
  (`KNOWN`: Resume Upload, Tailor, Job Posting Keywords, Desktop App AI), with
  a zero row for one no one called; a feature hidden on the website
  (Scout, Intake, Editor Assistant) shows only when the period called it,
  and a call with no feature is Other, last. `featureOf` in
  `ai-usage/features.ts` gives any key a name, help, icon and colour, a
  grey sparkle for a key it does not know, so a new backend feature shows
  before the page learns its name. **The feature names are the user's
  picks** (2026-12-09), since "AI Reading", "Keyword Match" and "Model
  Route Tokens" told an admin nothing: Resume Upload, Job Posting Keywords
  (one AI read of a posting serves every student; "keyword match" stays
  the glossary's name for the 12-of-18 count) and Desktop App AI (never "Auto
  Apply", which also means the Chrome extension, and that uses no AI; it
  was Mac App AI until KAN-1154, 2026-12-24, when the app's Windows build
  came under the same cap).
  Each card is named in `features.ts` and `lib/ai-usage.ts`'s `NAMES`
  together. A row is the feature's tile (its icon on its own tint), its
  name over one line (`line` in `features.ts`), Calls, Tokens with a bar,
  Paid Cost and Limit a Student; the tile says the feature in full
  (`help`) on hover.
- **Models lists each model the period called**: the provider's logo
  (`providerSite`, through Brandfetch as job logos are) and the model's
  name as people say it (`modelName`, the id on hover) over its provider
  (`providerName`: Groq, Google Gemini, Ollama on This Computer), the
  features that called it as tiles named on hover, its calls and tokens,
  Requests a Day and Tokens a Minute ("967 of 1K left" over a bar of what
  is left, green, amber at a fifth or less of a day's and red at none, and
  "Full again" a day's limit's reset) and Refused Today with the last
  refusal's time. The card's action says when the limits were read
  (`limitsReadAt`). A model with no day's limit shows Not known: Gemini's
  come only from the API's `MODEL_LIMITS`. A Groq limit is as of that
  model's last call, so a quiet model's numbers are old, and the card's
  help says so. A new model gets its name in `MODEL_NAMES`, or shows its
  id.
- **The Features and Models tables are grids** (2026-12-11, the user's
  pick of two directions drawn in the page; the rules are in `parts.tsx`'s
  comment): every column hugs its content and the spare width is shared
  equally between them (a table gave it all to the names' column, then to
  a bar), each row a subgrid with table roles, every bar 128px in both
  tables at every width, every cell's first line on one 18px line, numbers
  right-aligned and only a column of icons alone centred. A narrow window
  scrolls the table inside its card.
- **Every hover on an admin page is one white card** (`HoverNote` in
  `admin/help-tip.tsx`, which `HelpTip`'s "?" draws too): it opens after
  120ms and a click pins it. A `Tip` waits 600ms, and the Models card's
  feature tiles showed nothing to a passing pointer (the user's catch,
  2026-12-11). **Still open:** the Accounts table keeps the first tables'
  look (bare icons in Most Used), and Resume Reading's Models card has no
  logos or display names.
- **Only the cards and the summary's numbers have a "?"** (the user's
  call, 2026-12-09): a column's name says what it holds, and a help line
  that restates a title ("the AI calls per day") is cut. Each card's `?`
  is `Panel`'s `help`; the chart's, `DayColumns`' `help`.
- The account id cell is `admin/account-id.tsx`, shared with Resume
  Reading; a developer gets a grey Developer label. A server page cannot
  pass icon components to a client one, so `CallsChart` takes the feature
  keys and looks each up with `featureOf` itself.
- **The local preview** (`ai-usage/preview/`, kept out of git by
  `.git/info/exclude`) draws the real `AiUsageView` from a made-up answer,
  `?state=green|amber|red|empty`, so the page can be checked before the
  migration is on the local database.

**Resume Reading is the admin pages' newer look, from a design review
(2026-11-27, the user's call), and the rules it left hold for any new admin
card.** The first build stood seven equal white cards 16px apart, and the
user found it dense and "AI-ish". What was wrong, measured, and what to do:

- **The page's answer comes first, in one card** (`Summary` in
  `admin/summary.tsx`, since KAN-1010). KAN-953 stood the answer and four
  numbers on the ground with no box, the lead at `text-hero` (40px) beside
  three at `text-heading` (26px); on 2026-12-01 the user found that loose
  text in no consistent size, and every number is now 26px, the first
  leading by its place (below).
- **One format for one kind of value.** A day is "Nov 27" on every admin
  page (`dayLabel`), and a time "Nov 27 19:42" (`when` in
  `admin/format.ts`): the chart, the accuracy card and the tables each
  wrote a date their own way, and Scrape Health's and Fill Reports' tables
  wrote "2026-11-27" until KAN-1010.
- **The space between groups is larger than the space inside one.** A
  card had 20px of padding and 16px to its neighbour, so the page read as
  one slab. Groups are 32px apart (`gap-8`), and cards in a group 16px.
- **One fact, one place.** About a third of the first screen's 45 values
  were repeats (the AI share in a sentence and again as two counts, a
  reason's count again as a fact under the status).
- **No pill for a count.** Six tinted pills in one list read as a
  generated page. A reason is a glyph, its name, a plain count and a thin
  bar for its share, which a pill never showed.
- **A glyph where it lets the eye find a thing by its shape**: one per
  reason, per reader, and per number and fact in a summary card (KAN-1010:
  the facts were grey words beside black words, which the user found hard
  to scan). Never a glyph as decoration beside a title.
- **Red is a model's failure; grey is by design** (the daily limit, a file
  with no text), and the grey is the light one (`ink-subtle`): a dark
  grey bar on the longest reason took the eye from the red failures under
  it. The rule-based parser's series in the chart is amber: a weaker
  reading, not a failure.
- **A chart that is not the page's main thing passes `DayColumns` a
  shorter `plotClassName`.** Beside a list, the list's rows still set the
  row's height (six reasons are 376px), so the chart cannot be shorter
  than the card beside it.
- **Numbers that are compared share a baseline**: two side by side, one
  under a label that wrapped, did not line up, so they are rows.
- **A table's rows are one line, and it fits its card at a 1440px
  window**: who read a resume and why share a cell, with no pill.
- **Vary the split**: two thirds beside one third three times down the
  page reads as a template, so the second row is mirrored.

**Every admin page has this look since KAN-1010** (2026-12-01, the user's
ask: "critique everything as a design engineer"):

- **Each page opens with one summary card** (`Summary` in
  `admin/summary.tsx`): a glyph, a title and a reason in one line, then
  four numbers in cells ruled apart, each with a glyph before its label,
  then, where a page has them, its facts in two columns filled down (a
  glyph, the label, the value at the column's end; the second column starts
  under the third number). **Every number is `text-heading`, 26px**, the
  page title's size: the first leads by its place, never by its size. **The
  first number answers the page's question with a good or a bad of its
  own** (Scrape Health's failure rate, Resume Reading's share read by AI).
  **One kind of number per cell**: Fill Health's two largest job systems
  under their names ("Greenhouse 426") made a label a value. **The title
  never repeats a cell**: "9 New Reports" over "New 9" said one fact twice,
  so Fill Reports' title is "Reports to Triage". The grey glyph is an
  outline dashed ring, or the page's own (`icon`: a pause): a filled
  minus-circle read as a bullet, or as "remove". A unit never breaks
  inside; on a phone it moves whole under the figure. A page with no rule
  for its state draws no glyph (`level` left out: Fill Health and Fill
  Reports). Fill Reports opened with none until then; its card counts New,
  Triaged and Fixed (`countQuery` in `lib/fill-reports.ts`: one row of each,
  for its `total`) and its groups, which its Groups panel no longer
  repeats.
- **A white ground and flat cards** (2026-12-01, the user's pick): the
  admin ground is `bg-panel`, and every card is WorkIt's default card on
  its `border-surface` hairline with a 10px corner and no shadow
  (`elevated={false}`; `Panel` sets it). The near-white `bg-app` ground
  under white shadowed tiles read as a dirty grey, 1% from the sidebar's
  white. A grey ground with Home's `StatTile`s (36px figures, glyph chips)
  was drawn beside it on the real page, and the user picked white. Only a
  box that acts lifts, under the pointer (a hiring system's row).
- **Red is a failure; grey is by design, on the status line too.** The
  scrape worker is not scheduled, so Scrape Health was a red "Not Running"
  on every visit. While `WORKER_SCHEDULED` (`lib/scrape-status.ts`) is
  false, a worker that has not read is grey "Not Scheduled"; the change
  that schedules it sets it to true, and red comes back.
- **No pill for a count, anywhere**: Needs Attention's boards and failed
  reads, Board Reads' Failed column and the error names in Fills and
  Groups are plain text, the count in `text-danger`. A report's status
  stays a pill, since it is a word.
- **One expand control** (`admin/show-more.tsx`): `ExpandButton`, quiet
  text with a caret that turns, for Show All and See More; `ShowMore` for
  a list's first rows. The browser's own `<details>` triangles went.
- **An empty state is one line, said once.** A period with no readings is
  Resume Reading's line and its last accuracy run; with no fills, Fill
  Health draws no table under its line. The stale "Move the period back"
  (the arrows went on 2026-11-27) is "Pick a longer one."
- **Filters sit in the title row and act on their pick.** Fill Reports'
  card of text boxes ("greenhouse", "0.3.2"), a native select and a Filter
  button became three `SelectField`s that open the address
  (`fill-reports/filters.tsx`), with options from the rows the page holds.
  A table's filters are two equal columns on a phone.
- **No line under a page's title** but Scrape Health's read time:
  "Counts only, never resume text." and "Open one for its fix brief." told
  admins what the page is on every visit.
- **Every page is a page and a view** (`view.tsx`: `ScrapeView`,
  `FillView`, `ReadingView`, `ReportsView`): the page reads and refuses,
  the view draws one answer. Review a design with a local page that passes
  the view made-up data, under a `preview/` folder listed in
  `.git/info/exclude`, never committed.

**The admin pages share one shell** (KAN-879, redrawn in KAN-1010:
`app/admin/admin-shell.tsx`): shadcn's sidebar, white with a
`border-surface` edge as the seeker rail is, beside the page on the
white ground. Its head is the WorkIt lockup (the mark and the
wordmark), a hairline and "Admin" in `ink-meta`, 8px apart, with the
collapse icon at the head's right end; its current page is the brand tint
with `brand-ink`; Back to WorkIt sits at its foot. It collapses to its
icons (the head's icon, Cmd or Ctrl+B, or a click on its edge,
`SidebarRail`), each icon then naming itself in a tooltip, and
below md it is shadcn's sheet, opened from a white top bar. The open or
collapsed state is shadcn's `sidebar_state` cookie, which the layout reads
so the server draws the sidebar as it was left. A new admin page joins
`ADMIN_PAGES` in `admin/pages.ts`, or nothing links to it.

- **The collapse glides.** The sidebar's width and the page beside it move
  over 300ms on `--ease-glide` (`MOTION` restates shadcn's 200ms linear on
  its gap and container), and each row's words fade as the panel narrows,
  so the icons never move. The first shell had no transition at all: it
  snapped from 240px to 64px and the page jumped 176px in one frame.
- **Collapse is an icon in the head, never a row** (2026-12-01, the
  user's ask): a full "Collapse ⌘B" row at the foot was too heavy for a
  control used now and then. Collapsed, the head has room for the mark
  alone, so the expand icon sits over the mark, unseen until the head is
  under the pointer or the icon has the keyboard's focus, and the mark
  fades as it shows: the mark never moves and no second icon crowds it.
  Its tooltip names the shortcut by platform (`useIsMac`: ⌘B or Ctrl+B).
  The lockup's gaps are 8px so the icon fits in the 240px panel: at 10px,
  "Admin" was cut to "Admi". The phone's sheet draws no icon.
- **The current row restates every state** (`CURRENT`: `data-active:`,
  `hover:` and `active:`): shadcn's button paints its own hover and press
  fills, which beat a `data-active:` class, so the current row turned grey
  under the pointer (`components/app-sidebar.tsx`, `CURRENT_ITEM`).
- **Why white**: the first shell wore the company shell's lavender rail
  tokens with a white pill for the current page, and a mark with a plain
  "Admin" for a logo; the user found it "AI-ish" and unfinished
  (2026-12-01). White, dark and inset shells were drawn on the real page
  and the user picked white, so the admin pages read as part of WorkIt.
  Before that it was dark ink, then a violet gradient (2026-11-19).
- **The phone's sheet is painted white inside**: shadcn's sheet takes no
  class from the sidebar and keeps its lavender, so the shell's children sit
  in a `bg-panel` box.
- The window scrolls the page, as on any page; the old shell scrolled its
  own box beside the sidebar.

The shell reads no session: a page's `notFound()` draws the root 404 in
place of the shell (checked with a bad report id), so a student still never
sees it. Never add a `not-found.tsx` under `app/admin/`: it would draw the
404 inside the sidebar and show a student that the admin pages exist.

**An admin page follows `docs/design.md` as a seeker page does**: the
page's frame (`ADMIN_FRAME` in `admin/panel.tsx`: `max-w-dashboard`, which
fills the width since KAN-1069, the seeker's gutter, 24px under the top), flat white cards 16px apart on the white
ground, type tokens only, and WorkIt's own parts (`SectionHeading` through
`Panel`, `SegmentedLinks`, `SelectField`, `Tip`). Colour marks
a state or what acts, never rank: red is a failure only, and violet is a
pick, a link or a chart's one series. The first builds (2026-11-19) drew
four filled tiles, hand-made headings and buttons, raw sizes and a
gradient sidebar; the review above replaced them.

**A number has no line of words under it**, the user's rule (2026-11-22).
Scrape Health's four numbers each had one ("56% of all reads", "43 open
now", "of 5,043, ever"); the user had them removed, since they did not
help and read as written by a machine. A stat is a label and a number. A
second fact that matters is a second labelled number, and secondary text
earns its place only when the reader cannot get it from the label and the
number (a date, a unit, an error).

**No box on an admin page has a shadow at rest** (KAN-1010, 2026-12-01,
reversing the user's rule of 2026-11-19 that every box had one, the `tile`
tone's `--shadow-tile`): a card stands on its hairline. A page's state is
its summary card's glyph and title, never a card's edge. A box inside a
card that is a button (a hiring system's row) is flat on its edge and lifts
onto `--shadow-lift` under the pointer.

**`admin/pages.ts` is the one list** of the admin pages and each page's
sections (`ADMIN_PAGES`, `SCRAPE_SECTIONS`, `REPORT_SECTIONS`...). A section
is an id and a label; `Panel` takes its `section` from there, never a title
of its own, so an address with the fragment (`#board-reads`) always lands on
its card. A card stops 24px under the top (`SECTION_TARGET`), a page's
first card 192px (`FIRST_SECTION_TARGET`), more than the title row. The
file is not a client file: the pages and the sidebar both read it (the
rule on `HISTORY`, below). **The sidebar no longer lists the sections**
(KAN-1010): from 2026-11-19 each page's sections sat under it behind an
arrow, a second menu that repeated the cards' titles, and the redrawn shell
dropped it.

Admin page parts:

- **A read with no data goes through `refuse`** (`admin/refuse.ts`):
  signed out to the sign-in page, a 403 or 404 to the 404 page, and any
  other answer thrown to `admin/error.tsx` (This Page Isn't Loading Right
  Now, with Try Again, inside the shell). Every failed read went to the
  404 page until 2026-11-23, so a broken scraper query told an admin the
  page did not exist. A new admin page calls `refuse(status)`, never
  `notFound()` itself.
- **Shared admin parts, each used by more than one page**:
  `admin/format.ts` (`count`, `when`: seven files had their own
  `count`), `admin/summary.tsx` (`Summary`, `StateGlyph`), `admin/show-more.tsx`
  (`ExpandButton`, `ShowMore`), `admin/sort-heads.tsx` (`SortHeads` and `bySort`, the
  sortable header both tables draw, so their `aria-sort` cannot drift),
  and `admin/day-columns.tsx` (`DayColumns`, the stacked columns per day
  that Scrape Health's reads and Resume Reading's readings both draw, and
  `Key`, a chart key's swatch). A new admin table takes `SortHeads` and a
  new chart per day takes `DayColumns`; neither is copied.
- **A table's pick can outlive its option** (`fills-table.tsx`, `held`):
  the Job System and Errors options come from the window's rows, and the
  window moves under the table. A pick the rows no longer hold counts as
  no pick, or the table says nothing matches while rows exist. Board
  Reads lists every hiring system whatever the window, so it needs none.
- **A control that can switch off keeps one element type.** The time
  arrows (removed 2026-11-27, below) were a plain `<a>` when off and a
  `Link` otherwise, so React removed the node as an arrow reached its
  limit and a keyboard lost its focus (WCAG 2.4.3).
- **A grid of cards gives each card `min-w-0`** (`*:min-w-0` on the grid,
  KAN-953): a grid item is at least as wide as its content, so a table
  whose headers do not wrap pushed its card past a phone's edge, and the
  card beside it in the row went with it.
- **A chart column has a 2px floor** (`min-h-0.5`, `day-columns.tsx`): 3
  failed reads on a 5,000 axis drew 0.13px, so a day with failures showed
  no red.

`/admin/fill-reports` gives its two sections ids (Groups, Reports) and
now always draws the Groups heading, with "No groups for these filters."
when none match, so its link has a target.

`/admin/scrape-health` (the scraper's health, KAN-879) answers one
question first, whether the scrape is running, then gives the detail in
one scroll, read from `GET /admin/scrape-health` under the same
`WORKIT_ADMINS` gate (403 → the 404). Top to bottom, each part its own
file in `admin/scrape-health/`:

- **The title row and the one time control** (`window-controls.tsx`, on
  every admin page): the period (7, 14, 30 or 90 days), ending today
  (Eastern Time). Each period is a link, so **the address holds the window**
  (`?days=`, read by `lib/scrape-status.ts`'s `windowOf`): a reload, Back
  and a shared link keep it, and the numbers, the chart and the table all
  show the same days. **One setting, one control: the period, and no
  arrows** (KAN-953, 2026-11-27, the user's call). Two arrows around the
  days in view ("Nov 9 to Nov 22") moved those days one period earlier or
  later (`?back=`). They reached no new day, since the 90-day period
  already shows every day the pages read; the forward arrow was off on
  every first visit and both at 90 Days; and with them the control was a
  fixed 520px that left the title row below a 1223px window and broke
  into two unequal rows on a phone. Without them it is 288px, stays on
  the title row down to 768px, and takes the page's width below sm. The
  days in view are written once, on the chart's axis (its header says only
  "Days in ET" (UTC until 2026-12-11) since KAN-1010: it also wrote the range, the axis's dates
  again); a day's own numbers are its column's tooltip. An old address's `back` is ignored.
  Never bring a second time control back: before the arrows went, their
  own switch, Move By (Week or Month), went for the same reason
  (2026-11-22), and before that the chart's own zoom beside the page's
  day pills.
- **The summary card** (`status-line.tsx`, on `Summary`): Not Scheduled (a pause
  glyph), Not Running, Needs Attention or Healthy, the reason in a
  sentence, then the period's failure rate leading, with the failed reads
  as its unit, the reads done, new jobs and failing boards of all boards,
  and the facts in columns (last import, stale and resting boards, tasks
  pending and claimed, the oldest pending task). **The failure rate leads**
  (a review on 2026-12-01): the page asks whether the scrape is healthy,
  and a share says good or bad on its own, where 31,915 reads done said
  nothing. The rule is
  `statusOf` in `lib/scrape-status.ts` (tested): red when no board was read
  in 24 hours and the worker is scheduled (grey "Not Scheduled" while it is
  not), amber when more than 5% of boards are failing. Boards ever read is
  the hiring systems card's, so it is not here too.
- **Board Reads per Day beside Failed Reads per Day** (`reads-chart.tsx`):
  the reads done in brand, and the failed reads in red on an axis of their
  own, each axis's top following the tallest day in view, both short
  (`min-h-40`). Stacked on one axis until KAN-1010, 25 failed reads on a
  2,000 axis were a 2px cap on a column of violet: the failures, what an
  admin looks for, were the hardest thing to see, and the violet the
  heaviest. A chart of one series draws no key; its title names it. A day with no reads is a gap. A day with reads is a button, so
  its numbers show in a `Tip` on hover and on keyboard focus; a `title`
  never reaches a keyboard.
- **The charts take the page's width, and Needs Attention under them
  splits it** (KAN-1010): beside each other, the short chart stood by
  900px of lists over an empty hole.
- **Needs Attention** (`needs-attention.tsx`): Failed Reads by Reason
  beside the failing boards with their last error, one over the other
  below 896px of page. A reason line (the API's `errors`) shows its
  newest day and board, its boards over its reads at the row's end (as a
  failing board's one count is), and the newest read's error under them.
  **An error is machine text** (`admin/error-text.tsx`): monospace, one
  line, the whole of it on a click. Wrapped in the body face it broke
  mid-URL and read as a broken page; it hid behind a `<details>` before. It comes
  first because it holds boards the second list lacks (a failed publish
  is no board failure: 2 failing boards beside 90 failed reads on
  2026-11-15). **It covers the page's period, as everything on the page
  does** (below). The failing boards' total is the summary card's Failing Boards; the
  list stops at 25 and says "Worst 25" when it is cut. Each list shows 5
  rows, then See More (`ShowMore`): a list in a tile never scrolls inside
  it (KAN-828). A scroll box was built first
  and a review caught it. Tabs in this box (Needs Attention,
  Runs) were planned and dropped in review (2026-11-22): they hide a list
  behind a click, and no admin page uses tabs. It was a card in a rail the
  admin could close, beside counts the page already showed; the rail is
  gone.
- **Fill Health is built from the same parts** (`fill-health/`,
  2026-11-23): `WindowControls` with its own `path` and the engine version
  in `keep`, so it reads all `HISTORY` days once and cuts them to the
  window; its summary card (`opening.tsx`, on `Summary`), the newest
  fill's day and system, then the period's fills, job systems, the system
  with most fills and the days with any; and Fills (`fills-table.tsx`), the table with sortable columns.
  **Job System, Needs You Rate and Errors filter the rows in the browser**
  (`matchesFilters` in `lib/fill-health.ts`, tested); **Engine Version is
  the API's filter**, so its pick opens the address and every window link
  keeps it. **The card shows sums and counts only, never a rate for the window**: a
  true rate needs the pages and fields behind each row, which the API does
  not answer, and a mean of the rows' rates is another number. A new admin
  page takes its time control from `WindowControls`, never a form of its
  own: Fill Health had a Days select with a Filter button until then.
- **Fill Reports and a report's page use the same parts** (`fill-reports/`,
  2026-11-23): the filters in the title row (KAN-1010, above), then Groups
  and Reports as a `Panel` each, a status as `StatusPill`, and on a
  report's page the summary, the triage, Fields and Fix Brief as a card
  each (`fill-reports/parts.tsx` holds the pill and the field classes).
  **The triage form stays native** (a server action), so it works with no
  script. **A report's page is not seen with data**: the shared database
  held no report when it was restyled, so it was checked by types and
  lint only. The list was reviewed with made-up reports (KAN-1010).
- **Boards by Hiring System and Board Reads** (`reads-explorer.tsx`, one
  client component, since they share a pick): a bar per system, the five
  largest until Show All, each row a button that filters the table to its
  system. **A row lifts under the pointer only because it acts**: the rows
  lifted before they did anything, which promised a click that did
  nothing. Bars, never a donut: 13 systems are compared. The table also
  filters by result and sorts by any column (`aria-sort`). Its rows are
  the page's own, so nothing here asks the API.

**The page asks the API for the period's days** (`?days=7` to `90`), so
every part of it covers the period the control shows. It asked for all 90
days and cut them itself until KAN-1010, so the API kept one answer
whatever the period, but Failed Reads by Reason, which cannot be cut by
day, said "Last 90 Days" under a control that said 14: one page, two
scopes. The API keeps each period's answer for 10 minutes; the page says
"Updated" with the time it was read and has no Refresh ("kept for 10
minutes" described the cache, not the page). Fill Health still reads 90
days and cuts them, since it has no part that cannot be cut. Its Last
Import fact (the scheduled scrape's trace) goes when the worker takes over
(`backend/CLAUDE.md`). A hiring system's name comes from `systemName`
(`iCIMS`, `SmartRecruiters`), never CSS `capitalize`: a system the
scraper reads whose id cannot be capitalised joins its `NAMES`. **A value a server file reads
never lives in a `"use client"` file**: the page read `HISTORY` from a
client file, got Next's client stub (a function) in its place, sent that
as `?days=`, and the API's 422 drew the 404, with typecheck and lint both
passing. Shared constants go in `lib/`. `ScrapeHealth` is in
`lib/fill-health.ts`; the read is `getScrapeHealth` in
`fill-report-queries.ts`.

## Screens, design and motion

- **Screens**: before changing how a screen behaves (Jobs page and filters, job
  posting page and card, seeker Home, Applications, Calendar,
  Resumes & Experiences, Scout's panel, applicant onboarding, Settings,
  company screens), read its section in `docs/screens.md`.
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
- **Reuse before drawing** (2026-11-11, the user's rule, after the
  Tracker's closed-postings notice drew a look of its own beside Auto
  Apply's notice for the same job, and Documents lacked the table toolbar
  the Tracker and Auto Apply had): before drawing a banner, a toolbar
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
