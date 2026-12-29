# Auth — design

How sign-up, sign-in and token verification work, and why. The rules every
change must keep are in `../backend/CLAUDE.md`'s Auth section; this note is the
flow and the reasoning behind it. Code is the source of truth:
`backend/app/routers/auth.py`, `backend/app/security.py`, `backend/app/deps.py`.

## Why Supabase Auth (decided 2026-09-24)

Supabase Auth stores the password hash in `auth.users`, issues the
access/refresh token pair, and refreshes it. This API never hashes a password
and never signs a token. It replaced a working FastAPI implementation (Argon2id
hashes on the account tables, HS256 JWTs in a `session_token` cookie); that
code is in git history if it is ever needed again.

Email verification, password reset, magic links and OAuth providers come with
Supabase Auth; each would otherwise be ours to build. The cost is a second
service in the sign-in path (a Supabase Auth outage is a sign-in outage) and
one account per email.

## The flow

```
signup   Next action ──POST /auth/signup──▶ FastAPI ──admin API──▶ Supabase Auth
                                              │ creates auth.users row with
                                              │ app_metadata.account_type,
                                              │ then the profile row, same id
                                              │ (Turnstile verified server-side
                                              │ before creating the user)
         redirect to /signup/check-email  (user clicks email confirm link)
         /auth/confirm ──verifyOtp(signup)──▶ Supabase Auth
         redirect to /login

login    Turnstile verified in Next server action
         Next action ──signInWithPassword──▶ Supabase Auth  (sets sb-* cookies)
         Next action ──GET /auth/me, Bearer──▶ FastAPI  (role check, redirect)

reset    /login/reset-password ──resetPasswordForEmail──▶ Supabase Auth (email)
         /auth/confirm ──verifyOtp(recovery)──▶ Supabase Auth (session set)
         /login/new-password ──updateUser({password})──▶ Supabase Auth

request  Browser ──sb-* cookie──▶ Next (src/proxy.ts refreshes the session)
         Server code ──Authorization: Bearer <access token>──▶ FastAPI
```

- **Signup goes through this API, not `supabase.auth.signUp()`.** The account
  type must land in `app_metadata`, which only the service-role key can write.
  `signUp()` can only set `user_metadata`, which the user can edit; trusting
  it would let anyone make themselves a company account. Going through here
  also creates the profile row in the same request.
- **The auth user comes first, the rows second.** The profile id *is* the
  `auth.users` id and a foreign key to it. Everything from the first
  `db.add()` to the commit sits in one `try` whose `except` deletes that auth
  user. A flush left outside it would fail on a constraint and leave an auth
  user with no profile, whose email then 409s on every retry and signs in to
  nothing.
- **Create Company writes two rows in one transaction**: the
  `company_profiles` row, and a `company_memberships` row for the person
  signing up (role `owner`, status `active`). `SignupRequest`'s model
  validator requires the nested `company` object for a company and rejects it
  for an applicant, so the route never checks.
- **Login** is checked by Supabase Auth; the Next action then calls `/auth/me`
  for the account type and onboarding state.
- **Signup requires email verification** (KAN-293). The API creates the user
  without `email_confirm`, then asks Supabase to send the confirmation email
  (`auth.resend`), since the admin `create_user` sends none. The frontend
  redirects to `/signup/check-email`. The confirm link lands on
  `/auth/confirm`, which signs the user in and redirects to `/login` (and
  from there home).
- **A taken email returns 201 silently** (KAN-293). Signup for an address
  that already has an account returns the same 201 response with a dummy id
  and no profile row. The frontend always redirects to check-email, so an
  attacker cannot tell whether the address is registered. A confirmed
  account gets no email from this, so **the check-email page never
  promises one** (KAN-1175): it says a link was sent "if this email is new
  to WorkIt" and points an account's owner to Sign In, with Google and
  LinkedIn named. It said "We sent a confirmation link", and a student who
  had signed up with Google, then tried the form, waited for an email that
  never came. Emailing that owner was built and dropped: it needed two
  more Supabase calls and a dashboard template, and let anyone make WorkIt
  email an address once a minute.
- **Company signup is gated** (KAN-293). Both `signup()` and
  `complete_oauth_account_type()` reject `AccountType.COMPANY` with 403
  until the business side ships.

## Supabase dashboard settings (live nowhere in code)

The anon key and project URL ship to the browser, so anyone can call Supabase
Auth directly. Set these on any new Supabase project:

- **Minimum password length 8**, matching `SignupRequest.password` and the
  form's `PASSWORD_MIN_LENGTH`, so a signed-in user can't `updateUser()` to a
  shorter one.
- **Authentication → "Allow new users to sign up" ON.** Turning it off was the
  original plan, to force account creation through this API. But GoTrue
  applies that switch to every path that creates an `auth.users` row, OAuth
  included: off, a first-time Google/LinkedIn sign-in fails with
  `access_denied` / `signup_disabled` before reaching this API. It guards
  nothing anyway: `/auth/oauth/account-type` lets any type-less identity
  self-report its type, at the same trust as the signup form, and a type-less
  account can do nothing protected (`get_current_account` 401s it).
- **OAuth providers** (Authentication → Providers): Client ID/Secret from
  the team-owned Google client (`docs/secrets.md`, `workit-prod/web`) for
  `google`,
  and from a LinkedIn Developer app with "Sign In with LinkedIn using OpenID
  Connect" for `linkedin_oidc` (the older `linkedin` provider is deprecated).
  Keep each provider's app in a project the team account owns: the first
  Google client sat in a teammate's personal project, nobody else could
  reach it, and its deletion broke every Google sign-in (KAN-1105).
- **Email (KAN-293)**: Providers → Email → "Confirm email" ON; a custom SMTP
  provider (the built-in one sends a handful an hour); Attack Protection's
  CAPTCHA OFF (the app checks Turnstile itself); each origin's
  `/auth/confirm` in URL Configuration's redirect list.
- **Email templates (KAN-293)**, as Supabase's SSR guide gives them, so a
  link works in any browser: "Confirm signup" links to
  `{{ .SiteURL }}/auth/confirm?token_hash={{ .TokenHash }}&type=email` and
  "Reset Password" to
  `{{ .SiteURL }}/auth/confirm?token_hash={{ .TokenHash }}&type=recovery`.
  With the default templates the links still work, through `?code=`
  (`/auth/confirm` takes both), but a reset link then opens only in the
  browser that asked for it, and a signup link lands on the Site URL.

## How a token is verified

`get_current_account` (`app/deps.py`) reads `Authorization: Bearer`, never a
cookie: Supabase's cookies belong to the Next origin, and are chunked and
base64-encoded besides. Then:

1. Verifies the signature against the public JWKS at
   `{SUPABASE_URL}/auth/v1/.well-known/jwks.json`, cached by `PyJWKClient`
   (no network call per request). Only ES256/RS256. The legacy shared-secret
   HS256 scheme is deliberately unsupported: that secret can mint tokens, so
   holding it here would let a leak forge any user. If the project is ever
   switched back to it, sign-in 401s; switch it back to signing keys (Project
   Settings → JWT Keys) rather than adding the secret. `JWT_SECRET` and
   `SUPABASE_JWT_SECRET` are gone for this reason.
2. Checks `aud == "authenticated"`, the issuer, and expiry, allowing 60
   seconds of clock difference between this server and Supabase for `iat`
   and `exp` (KAN-1019): with none, a container whose clock ran behind
   refused every brand-new sign-in token on 2026-12-04. A refused token
   logs its cause, never the token (`backend/CLAUDE.md`, Auth).
3. Reads `sub` (the `auth.users` id, which is the profile's primary key) and
   `app_metadata.account_type`, then loads the profile row. `company_id` and
   onboarding state come from that row, never from the token.

## OAuth (Google, LinkedIn)

No screen has offered LinkedIn since 2026-12-24; it stays on in Supabase for
the accounts that have it (`frontend/docs/auth.md`).

Supabase's native `google` and `linkedin_oidc` providers, plus a "Choose
Account Type" step. `signInWithOAuth()` lets Supabase create the `auth.users`
row itself, never through this API, so `app_metadata.account_type` and the
profile row are both missing afterward.

`GET /auth/oauth/status` and `POST /auth/oauth/account-type` close that gap.
Both sit behind `get_verified_identity` (`app/deps.py`), which verifies the
token without requiring a profile row. `/oauth/account-type` sets
`app_metadata.account_type` through the same admin API signup uses, then
creates the profile row; on failure it resets `account_type` to `None` rather
than deleting the auth user, since that user's Google/LinkedIn session is real
and did not originate here.

While the business side is hidden (KAN-239) there is no type to choose, so
`/auth/callback` posts `applicant` to `/oauth/account-type` itself, refreshes
the session so the token carries the claim, and sends the new account to
onboarding; the "Choose Account Type" page is skipped (KAN-573). A failure
bounces to `/login?error=oauth&reason=account_type_failed`.

**A failure after Supabase made the session signs that session out**
(`frontend/src/lib/oauth-finish.ts`: `status_failed`,
`account_type_failed`, `refresh_failed` when the refresh that adds the
claim fails, and `status_unreachable` or `account_type_unreachable` when
the API gives no answer at all). A call with no answer (the API down, or
past the 10-second read limit of `lib/api-timeout.ts`) makes `fetch`
throw; uncaught, the callback answered 500 with the session already made,
which a local test with the API off showed on 2026-12-04. On 2026-12-04 a new student's Google sign-in got its session,
the account step failed, and the session stayed: the seeker pages checked
only that a session existed, so the student was let in with no account and
no onboarding, and every API call answered 401. **The seeker pages and
onboarding send a session with no account type to `/auth/finish`**
(`frontend/src/lib/account-setup.ts`), which runs the same last step with
the session's token: a new account goes to onboarding, a failure signs out
and lands on `/login` with its reason. The check reads the token's claim,
so it costs no API call.

## Claude's sign-in to WorkIt (the connector, KAN-377)

Here WorkIt is the OAuth **server**: a student's Claude signs in to WorkIt
to reach the connector at `<api>/mcp`. The API serves the OAuth endpoints
(`backend/app/connector/oauth.py`; `backend/CLAUDE.md`, "The connector"), and
the student approves on the webapp's `/connect/claude` with their normal
Supabase session. Signed out, the page sends them to `/login?next=...`,
and a password sign-in comes back to it; `next` is honoured for that page
only, so the link can't send anyone elsewhere. A Google or LinkedIn
sign-in started there comes back too (KAN-723, `lib/sign-in-next.ts`):
Google's flow cookie and LinkedIn's `redirectTo` carry `next`. A first
sign-in, a new account, goes to onboarding instead.

The student disconnects from WorkIt, not only from Claude: Settings'
Integrations' Disconnect calls `DELETE /applicants/{id}/connector`, which deletes every
access and refresh token given for them (every client) and any sign-in
they allowed whose code wasn't traded, so the next `/mcp` call is a 401
and a refresh fails. Removing the connector in Claude alone leaves
WorkIt's tokens alive until they expire.

**Why not Supabase Auth's OAuth 2.1 server** (decided 2026-10-25,
KAN-377): its docs call it beta and free "during the beta period", with
no price after it (WorkIt's Supabase is on the Free plan); dynamic client
registration is off until a dashboard setting turns it on on the shared
project; its tokens are Supabase session JWTs, which every other route
would also accept, where a connector token should reach the connector
only; and no test could run it, since the tests' throwaway database has
no Supabase Auth. API keys pasted into Claude were also dropped:
Anthropic's connector directory takes OAuth only.

## WorkIt Auto Apply's sign-in (the desktop app, KAN-723)

The desktop app gets a Supabase session of its own through the student's
own browser, with no port (D12 of `desktop_application_auto_apply.md`,
W5). The code is `backend/app/services/app_sign_in.py`, the page
`frontend/src/app/app-sign-in/`, the app's side `apply-agent`'s
`workit.login` and `WorkIt.trade`.

```
app      makes a PKCE verifier; opens /app-sign-in?challenge=<S256> in the default browser
page     signed out: /login?next=... and back.  Connect (its click also opens the app's link: a browser
         opens another app only from a click on the page):
         Next action ──POST /apply-app/sign-in {challenge}, Bearer──▶ FastAPI
                                    one-time code, its sha256 kept 5 minutes (app_sign_ins)
         opens workit-auto-apply://signed-in?code=...; shows the code only to an admin (paste), and only
         when the app asked with code=1 (no link can reach it: not a Mac, `apply login`)
app      ──POST /apply-app/session {code, verifier}──▶ FastAPI
                                    the code goes at the first try; S256(verifier) must match
         FastAPI ──admin get_user_by_id, generate_link(magiclink)──▶ Supabase Auth (no email sent)
         FastAPI ──POST /auth/v1/verify {token_hash}──▶ Supabase Auth: a new session
         ◀── {access_token, refresh_token, expires_at}; the app refreshes it at Supabase itself
                                    its session_id kept as the app's (app_sessions, kind app)
```

- **A new session, never the website's.** Supabase rotates a refresh
  token at each use, so the website and the app holding one session
  would sign each other out, and a reused token can end the session.
- **WorkIt keeps the new session's id as the app's** (`app_sessions`,
  kind `app`), read from the access token's `session_id`. Only such a
  session downloads the Fill engine: "WorkIt Auto Apply's web view",
  below, says why.
- **PKCE makes a code useless to anyone but the app that asked.** A
  program that catches the `workit-auto-apply://` link, or a code pasted
  anywhere else, has no verifier. A code works once for 5 minutes, and a
  wrong verifier spends it.
- **A student's page shows no code** (found in review, 2026-11-15). PKCE
  can't stop a phisher who starts the sign-in with their own challenge,
  sends a signed-in student the page's link and asks for "the code to
  verify your account": the phisher holds the verifier. So the page opens
  the app's link by itself, and its Open the WorkIt App button opens
  it again with no `href`: nothing on screen to copy or send. Only for
  WorkIt's admins (`WORKIT_ADMINS`; the API answers `paste`) the page
  shows the code with Copy Code, for a Developer checkout where the
  sign-in helper can't be made (not a Mac, a data folder in a temp
  folder). Everywhere else a Developer checkout takes the link as the app
  does: `uv run apply app`'s window and, since 2026-11-28, `uv run apply
  login` (`apply-agent/docs/workit.md`). So no teammate needs to be on that
  list to sign Apply in: it opens the admin pages (every student's fix
  reports) and sends the reports' alert emails, so it is for admins only.
  Locally it is the root `.env`; for the live API, `WORKIT_ADMINS` in
  Infisical's `workit-prod/api` (`secrets.md`), which reaches the API at the
  next deploy.
- **Not the shared client's `verify_otp`**: it would keep the student's
  session on the service-role client that every route uses. `/verify`
  is a plain HTTP call, and no log holds its body.
- **Limits:** 10 sign-ins an hour per student (429 with `Retry-After`).
  Supabase limits `/verify` by IP address, and every student's comes
  from the API's own; check the project's Auth rate limits before the
  beta grows.
- **What ends the app's session:** its own sign-out, a "sign out
  everywhere", deleting the account, and **a password change**: Supabase
  then ends every other session of the account (`UpdatePassword` calls
  `LogoutAllExceptMe`, read in supabase/auth's source 2026-11-15), and the
  app asks the student to sign in again. A normal sign-out on the website
  does not.
- **An app sign-in cancels a password-reset link asked for just before.**
  A magic link for a confirmed account is a recovery token, and Supabase
  deletes the account's old one as it makes a new one
  (`CreateOneTimeToken`, read 2026-11-15). The student asks for the reset
  email again.
- **The app keeps only the refresh token, in the system's keychain**
  (`keyring`, item `apply-workit`), and the access token in memory:
  Windows' Credential Manager takes at most 2,560 bytes an item, less than
  an access token can be.

### Testing it

- **In CI, with no Supabase:** `backend/tests/test_app_sign_in.py` (real
  Postgres, a fake Supabase: a code trades once, another verifier spends
  it, 5 minutes, no company account, 10 an hour, a refusal is a 503);
  `apply-agent/tests/test_workit_login.py` and every file that signs in
  through `fake_workit.py`, whose `/app-sign-in` binds its code to the
  challenge and whose trade checks the verifier; `frontend/tests/lib/
  sign-in-next.test.ts` (no open redirect).
- **Live, once the migration is applied and the API deployed:**
  1. `uv run apply login` in `apply-agent/`. The browser opens
     `/app-sign-in`; sign in, press Connect, Copy Code (an
     admin's page only), paste.
     It prints "Logged in to WorkIt as ...". `uv run apply doctor` says
     "WorkIt: logged in as", and Keychain Access shows `apply-workit`.
  2. Paste the same code again: "That sign-in is over". Wait 5 minutes
     with a new code: the same.
  3. Signed out, open the page's link: `/login` comes back to it after a
     password and a Google sign-in. (If LinkedIn is offered again and lands
     on Home, add a `**` entry for the origin's `/auth/callback` in
     Supabase's redirect list.)
  4. Change the password in Settings: the next `apply doctor` says the
     login expired.
  5. Signed in as an account not on `WORKIT_ADMINS`, the page shows no
     code after Connect, only Open the WorkIt App.
- Against a local stack, set `APPLY_WORKIT_WEB` and `APPLY_WORKIT_API`
  (`apply-agent/docs/workit.md`) in a Developer checkout; the built app
  ignores them and is always on the live WorkIt. The local API's database
  needs the migration too.

## WorkIt Auto Apply's web view (D36, W14)

The app's window shows the website's own signed-in pages in a web view
(D36 of `desktop_application_auto_apply.md`). The web view needs a
WorkIt session, and it can have neither of the two the student already
has:

- **Not a sign-in of its own.** Google refuses its OAuth inside an
  embedded web view (`disallowed_useragent`), so the web view never
  shows `/login` or `/signup`. The app catches a move to `/login`.
- **Not the app's session.** Supabase rotates a refresh token at each
  use: the app and the web view holding one session would sign each
  other out.

So WorkIt makes the web view a session of its own from the app's
sign-in. The code is `backend/app/services/app_sign_in.py` (the web
view's half beside the app's), the routes in
`backend/app/routers/apply_app.py`, the website's route
`frontend/src/app/app-session/` (`route.ts`, and `hand-over.ts` for its
checks), and the app's side `apply.workit`'s `web_view_link` and
`apply.site_view`'s `load_hand_over`.

```
app      ──POST /apply-app/web-view-code, Bearer (the app's own session)──▶ FastAPI
                     refused (401) unless the token's session is the app's (app_sessions, kind app)
                     a one-time code, its sha256 kept 60 seconds (web_view_codes); 30 an hour
app      posts code=<code>&next=<page> to https://workitjobs.ai/app-session?load=<random>
         as the web view's own load (never a link, a form or a script on a page)
POST     /app-session: taken only from a load no page started, with the app's header
         (X-WorkIt-App: web-view; Sec-Fetch-Site none, mode navigate, dest document; a browser
         with no Sec-Fetch headers: no Origin, or null)
         Next server ──POST /apply-app/web-view-session {code}──▶ FastAPI
                     the code goes at the first try; generate_link(magiclink) and /verify as for
                     the app: a new session, its session_id kept as the web view's (kind web_view)
         ◀── {access_token, refresh_token, expires_at}
         signs out the session the web view held, if any (scope local);
         setSession writes the sb-* cookies (httpOnly, sessionCookieWrites)
         303 to <page>, a path on the site (/home when none, or one refused);
         a failure goes to /login?error=app_session, which the app catches;
         any answer that is no redirect (a 403, an error page) the app never shows
GET      /app-session: 405, no page
web view the website's pages, signed in; src/proxy.ts refreshes its session as in any browser
```

### How Supabase makes a session on the server

Supabase Auth has **no admin call that makes a session** for a user.
The API can't sign a token itself either: the project signs with
asymmetric keys, the API holds only the public half (How a token is
verified, above), and a token it signed would have no refresh token
behind it. Dashboard impersonation is not an API. The one way a server
gets a real session, with a refresh token Supabase rotates, is a
one-time token: the admin API's `generate_link` makes a magic link's
token and sends no email, and Auth's `/verify` trades it as a click on
the link would. The app's sign-in already does this (`_new_session`),
so the web view's session takes the same code path.

**The API does `/verify` itself and hands the Next server the tokens**,
rather than handing it the magic link's token for `verifyOtp` (as
`/auth/confirm` does with an email's). Then the API sees the new
session's `session_id` and keeps it as the web view's, and the Next
server only writes cookies (`setSession`, which checks the token with
Supabase's `/user` first). The tokens go server to server only, never
to the browser except as the httpOnly cookies.

### The code

- **One-time, 60 seconds, bound to the account.** It is
  `secrets.token_urlsafe(32)`; only its sha256 is kept
  (`web_view_codes`), with the account that asked, and the first trade
  spends it (`traded_at`). No PKCE: a verifier would travel the same way
  as the code, in the address the app loads, so it would prove nothing.
- **It travels only in the body of the app's own POST, never in an
  address** (2026-12-24). The website's Worker logs each request's URL
  (`observability` in `frontend/wrangler.jsonc`), and so would any proxy
  log or `Referer`. Until 2026-12-24 the app loaded the code in the
  address's fragment, which no browser sends, and a page this route
  served posted it on; the adversarial review's third round found two
  ways a page read it there. The page the hand-over replaced read the new
  address as it unloaded (`pageswap`'s activation entry), and an error
  answer to the load (a cookie set on `Path=/app-session` made it "too
  large") committed with the code in its address, so the next website
  page read it, unspent, from `navigation.entries()`. Nothing in WorkIt
  logs the code: the route logs only why a hand-over failed, and the API
  only the account. **The app adds a random query to each load**
  (`site_view.fresh_hand_over`): a website page that set its own address
  to `/app-session` got the app's load as a move inside itself, stayed,
  and read the code (2026-12-22, the adversarial review).
- **The hand-over's own answer never shows.** The website answers with a
  redirect, to the page or to `/login`; the app cancels any other answer
  from `/app-session` (a 403, an error page) and takes it as signed out,
  so it is never a page that runs, nor an entry in the web view's
  history.
- **A copy is worth little.** The code is spent by the request that
  carries it, within a second of being made. One read off the web view's
  traffic (which is not pinned: a proxy on the Mac can read it) trades
  for a web view session at most, which downloads nothing (below).

### Login CSRF: someone else's code in your browser

The route signs a browser in to whichever account its code names. A
student who has the app can make codes for their own account, so they
could try to sign another person's browser in to their account and read
what that person then saves (login CSRF). Three checks stop it:

- **Only a load no page started posts a code** (`postedByTheApp`): the
  app's POST is its web view's own load, which WebKit sends as
  `Sec-Fetch-Site: none`, `Sec-Fetch-Mode: navigate`, `Sec-Fetch-Dest:
  document` and `Origin: null`, with the app's own header
  `X-WorkIt-App: web-view` (`APP_HEADER`; all checked in WebKit by
  `apply-agent/tests/test_site_view_webkit.py`). No form or move of a
  page can send a header, and another site's `fetch()` that adds one is
  asked first (CORS), which the route never answers. A form on another site,
  or on one of WorkIt's own pages, sends `cross-site`, `same-site` or
  `same-origin`, a script's `fetch()` another mode, and a frame another
  destination: all get a 403. A script's `fetch()` on one of WorkIt's own
  pages, and a form a page in the web view posted, each once signed the
  web view in to the account its code named (2026-12-22 and 2026-12-24,
  the adversarial review). No link can carry a code: a link is a GET,
  and GET answers 405.
- **The app lets no page reach `/app-session`**: it cancels every move
  of a page there, a post included, in the page or in any frame of it,
  and lets through only the one POST it started (`site_view`'s action
  policy). A page's post once went through a gate the app opened for the
  hand-over page's own post, and an error page could open it too
  (2026-12-24, the adversarial review); a frame's post went, the gate
  aside, and only the website's fetch-metadata check refused it (the
  review's fourth round).
- **A code lives 60 seconds** and is spent by its first trade.

**Fixed** (2026-12-24; found by the adversarial review, 2026-12-22): a
service worker on WorkIt's own origin answered the app's load of
`/app-session` before any request reached the server, so it read the
code, and the post from its page looked like the hand-over page's. The
app's web view now runs no service worker (WebKit's Service Workers
switch, off), and a hostile WebKit test with a control run shows it;
`apply-agent/docs/apply-window.md` has the details and the residual.

**Fixed** (2026-12-24, the review's fourth round): a browser that sends
no fetch metadata (Safari before 16.4, and the app's own WebKit on
macOS 13.0 to 13.2, which D18 supports) leaves the route only the
Origin, and a page makes `Origin: null` at will (a form under
`no-referrer`, or in a sandboxed frame): such a form signed the visitor
in to the account its code named. The route now asks every post for
the app's header too. **Residual:** a script on WorkIt's own origin
can send that header with a `fetch()` of its own, and in a browser with
no fetch metadata nothing else tells it from the app; a script there
already acts as the student, so it gains nothing it lacked.

**The website's Sign Out ends only its own browser's session**
(`signOut({ scope: "local" })` in `frontend/src/app/actions.ts`,
2026-12-24). Supabase's default scope is global: it ended every session
of the account, so a Sign Out in the app's web view signed the app itself
out, and one on a phone signed out the laptop.

### D28: only the app's own session downloads the Fill engine

The app pins its traffic to WorkIt (D28) so that a proxy on the Mac
can't read the engine's download. The web view's traffic is not pinned,
so its session must open nothing the app's opens. That gap was accepted
on 2026-12-22 (the user's call), when the Student build turned the web
view on: WKWebView takes the system's trust and offers no pin, and what a
proxy the Mac trusts reads there is the website, as any browser on that
Mac would show it.

- **WorkIt keeps every session it makes**, by the `session_id` every
  access token of it carries, which stays the same across refreshes
  (`app_sessions`, with the account and the kind: `app` or `web_view`).
  `GET /apply-app/engine`, `POST /apply-app/engine-key` and `POST
  /apply-app/web-view-code` take only a token whose session is the
  account's and of kind `app` (`_app_session`); any other answers 401.
- **It also closes an older gap:** until this change, any session of the
  student downloaded the engine, the website's in any browser included.
- **A web view session can't become an app session through WorkIt:**
  `POST /apply-app/sign-in` refuses it (403; the web view never shows
  `/app-sign-in`, since the app signs in in the default browser, D12),
  and it gets no web view code.
- **Why a list of sessions, and not:**
  - the token's `amr` claim: both sessions are magic-link sessions, and
    anyone can make one with the public anon key, so it tells nothing;
  - a custom access token hook that adds a claim: a Postgres function in
    Supabase's `auth` schema and a dashboard setting, outside Alembic and
    review, run on every token Supabase issues;
  - a second secret the app keeps and sends: the same guarantee, one
    more secret in the keychain, and no way to tell the web view's
    session apart on other routes.
- **401, not 403.** For the app the cure is a new sign-in, and the app
  reads a 401 as a login to redo (`LoginExpired`). Every app signed in
  before `app_sessions` existed is on no row, so each asks its student to
  sign in once more after the deploy.
- **What it does not cover:** any website session can start an app
  sign-in, by D12's design, so whoever holds the student's account or
  browser can get an app session and the engine. D28 keeps the app's own
  traffic from a proxy; it was never a defense against the account's
  owner.

### Limits and lifetime

- **30 web view codes an hour per student** (429 with `Retry-After`).
  Each code traded is a Supabase session and a `/verify` call from the
  API's own address, which Supabase limits by IP address: the app's
  sign-ins and the web view's share that limit now. Check the project's
  Auth rate limits before the beta grows.
- **Each hand-over makes a new session and ends the one the web view
  still holds.** Ask for a hand-over when the web view has no session
  (the window opens, or the web view lands on `/login`), not for each
  page.
- **The web view keeps its cookies in memory only** (the gate's
  `apply-agent/src/apply/site_view.py`: a non-persistent
  `WKWebsiteDataStore`, 2026-12-02), so it hands over at every launch,
  and nothing of the session is written to disk. **So each quit leaves
  that launch's session alive at Supabase with no holder**: its refresh
  token was only in the web view's memory, and the next launch's route
  finds no cookie to sign out.
- **What ends a web view session:** the website's own sign-out in the
  web view (its own session only, since 2026-12-24), a password change,
  account deletion, and a hand-over in the same web view. **The app's sign-out and its
  quit do not**: the app must sign its web view out first (load the
  website's sign-out in it). The API can't end one Supabase session by
  its id.
- **Still open:** end each launch's session as the app quits (the
  website's sign-out, best effort), or set Supabase's session inactivity
  timeout; and decide whether `web_view` rows of `app_sessions` get a
  retention period, since a launch adds one and none is ever reused.
- **A hand-over cancels a password-reset link asked for just before**,
  as an app sign-in does (`generate_link` replaces the account's
  recovery token).
- **Rows:** `web_view_codes` go after an hour (and the daily purge after
  a day); `app_sessions` stay until the account goes, since a session
  has no end date (`services/retention.py` says why).

### Testing it

- **In CI:** `backend/tests/test_web_view_session.py` (real Postgres, a
  fake Supabase whose every session has its own id: the hand-over makes
  a session that is not the app's, once, for 60 seconds, 30 an hour;
  only the app's own session gets a code or the engine, and only for its
  own account; a web view session can't start an app sign-in; a 503
  keeps nothing), `backend/tests/test_app_sign_in.py` (the trade keeps
  the app's session), and `frontend/tests/app/app-session/hand-over.test.ts`
  (where `next` may go, the fetch-metadata and Origin checks).
- **In WebKit, on a Mac:** `apply-agent/tests/test_site_view_webkit.py`
  posts the hand-over as the app does and pins the headers WebKit sends,
  with the attacks of three adversarial reviews (a page's post, a race,
  a page at the hand-over's address, a service worker, `pageswap`, an
  error answer, a page left running after a sign-out).
- **In a browser, on this computer** (2026-12-02, Chromium, `next dev`
  with no API behind it, before the code moved into the app's POST): the
  page ran under its policy, took the fragment off the address and
  posted; the route passed the Origin check and, with no API, sent the
  browser to `/login?error=app_session`, logging only "the API did not
  answer". A script on a WorkIt page
  moving to `/app-session`, a link from another site, and another site's
  form post were each refused (403). Not yet checked: the trade with a
  real Supabase session and the cookies it writes. Supabase Auth did not
  answer that day (the live API's database reads were failing too).
- **Live, once the migration is applied and the API and website
  deployed:** sign the app in again (an older login gets 401), open the
  window, and check that its web view lands on Home signed in, that a
  reload keeps it signed in, that the app's next run still downloads the
  engine, and that `/app-session` opened in Safari or Chrome shows "Open
  WorkIt from WorkIt for Mac." (405).

### What an adversarial review should try

1. Download the engine (`/engine`, `/engine-key`) with the web view's
   cookies, and with a website session from any browser: both must 401.
2. Turn a web view session into an app session: `/apply-app/sign-in`,
   `/apply-app/web-view-code`, Supabase's own endpoints with the anon key
   (a refresh keeps the same `session_id`).
3. Use a code twice, after 60 seconds, from two requests at once, or as
   another account's (the `UPDATE ... RETURNING` spends it once).
4. Sign someone else's browser in (login CSRF): a link or form from
   another site, a frame, a same-origin link, form or script, a page in
   the web view posting while the app's own POST is under way, a browser
   with no fetch metadata.
5. Leave the site through `next`: `//host`, `/\host`, encoded dots,
   tabs and newlines, a full URL, a very long one.
6. Get the app's POST answered by anything but the website's server (a
   service worker, a cache), or shown when it is no redirect.
7. Find the code in a log or a page: the Worker's request log, Next's,
   the API's, a `Referer`, the web view's history, the page the
   hand-over replaces (`pageswap`, the Navigation API).
8. Read the allow-list wrong: a token of another account's app session,
   a token with no `session_id`, a malformed one, a company account.
9. Leave two live sessions where one should be: a hand-over over a
   session of another account, the app's sign-out.

## Identity

- **One email, one account.** A person cannot have both an applicant and a
  company account on one email. Signup for a taken address is a 409 whichever
  type is asked for; login for the wrong type is rejected by the frontend
  after `/me`.
- **The profile id is the `auth.users` id**, with `ON DELETE CASCADE` and no
  default: deleting a user in the dashboard deletes their profile, and a
  profile cannot exist without an auth user.
- **`email` on the profile tables is a copy** for display and queries.
  Supabase's is the real one. Settings' Change Email changes Supabase's,
  and the API copies it onto the row on the account's next request
  (`get_current_account` in `backend/app/deps.py`).

## Settings: sign-in, password and account deletion (KAN-326)

Every action is in `frontend/src/lib/account-actions.ts`.

- **Change Password checks the current password first**, by signing in with
  it, then calls `updateUser()`. A session left open on a shared computer
  then cannot change the password and lock its owner out. The fresh sign-in
  also meets Supabase's "recent sign-in" rule for a password change if that
  setting is turned on. The server decides whether to ask, from the
  account's identities (`getSignInProviders`, Supabase's identity list),
  never from what the form sends.
- **Set Password** is the same action for an account with no `email`
  identity (Google or LinkedIn only): there is no current password to
  check. Setting one does not add an `email` identity, so the row keeps
  reading "Not set" and the form keeps not asking for a current password.
  That is the gap: an open Google-only session can set a password. **Still
  open:** tell a set password apart (Supabase exposes no flag for it).
- **Change Email** calls `updateUser({ email })` with a redirect back to
  Settings. Supabase emails a confirm link (`mailer_autoconfirm` is off on
  the project), and with "Secure email change" on a second link goes to the
  old address; the change applies once the links are opened. The callback
  turns the first of the two (it carries a `message` and no `code`) into a
  notice that the other is still to open.
- **Connect and Disconnect Google or LinkedIn** are `linkIdentity()` and
  `unlinkIdentity()`. **Linking needs "Manual linking" on in the Supabase
  dashboard** (Authentication, Sign In / Up); off, Supabase refuses with
  `manual_linking_disabled` and the row says linking is turned off.
  Disconnect is refused for the account's last identity, so nobody unlinks
  their only way back in.
- **The callback's `?next=`** (`frontend/src/app/auth/callback/route.ts`)
  brings a link or a confirm email back to Settings instead of the
  account's home. Only a path under `/settings/` is followed, so the
  parameter cannot send anyone off the site.
- **Delete Account is `DELETE /auth/me`**: Storage files first, then the auth
  user through the admin API, whose cascade removes every row. Both steps
  can run again, so a retry finishes a failed delete. The route depends on
  `get_verified_identity`, so a retry whose first try did delete the
  account gets a 204, not a 401. Supabase ends the user's sessions with the
  user; the Next action then clears the cookies with a local sign-out (a
  global one would fail on the revoked session).

## Turnstile bot protection (KAN-293)

Cloudflare Turnstile (Managed mode) on password signup and password sign-in.
Not on OAuth, which has its own challenge.

- **Signup**: the frontend sends `captchaToken` in the request body. The API
  verifies it server-side against `TURNSTILE_SECRET_KEY` before creating the
  user. When the secret is unset (local dev), verification is skipped.
- **Sign-in**: the Next server action verifies the token server-side (POST to
  Turnstile `/siteverify`) before calling `signInWithPassword`. The secret
  is `TURNSTILE_SECRET_KEY` in the frontend's env.
- **The widget** (`frontend/src/components/turnstile.tsx`) loads the Turnstile
  script via `next/script` with `render=explicit`, renders a `<div>`, and
  Turnstile fills its hidden `cf-turnstile-response` input. When
  `NEXT_PUBLIC_TURNSTILE_SITE_KEY` is unset, the component renders nothing.

## Password reset (KAN-293)

- `/login/reset-password`: email input, calls `resetPasswordForEmail` with a
  redirect to `/auth/confirm`. Always shows "Check your email" — never
  reveals whether the address is registered.
- `/auth/confirm?type=recovery`: verifies the OTP, sets a session, redirects
  to `/login/new-password`.
- `/login/new-password`: new password form, calls `updateUser({ password })`,
  redirects to Home (`/home`).

## Secure cookie flag (KAN-293)

`sessionCookieOptions` in `frontend/src/lib/supabase/cookies.ts` sets
`secure: process.env.NODE_ENV === "production"`, so sb-* cookies are
Secure in production and plain HTTP in local dev.

## Accepted risks (KAN-293)

- **Per-IP rate limiting**: not implemented. Turnstile is the bot protection
  for now. Per-IP limiting is a follow-up after the Cloudflare cutover, where
  Cloudflare's own rate limiting can be used.
- **OAuth account linking with email identity**: Supabase's "Automatic linking"
  is on. A password signup for an email that later uses Google sign-in links
  both. With email verification on, an attacker cannot register someone
  else's email first, because the real owner's address is never confirmed
  for the attacker.
