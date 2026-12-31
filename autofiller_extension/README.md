# WorkIt Autofiller

A Chrome extension that fills job applications from your WorkIt profile and
resume. `CLAUDE.md` says how it's built and what's still open.

## Load it

0. Fetch the Fill engine once: `git submodule update --init` (from the repo
   root).
1. Have the backend running (`uv run uvicorn app.main:app --reload`, from
   `backend/`). The extension tries `http://localhost:8000` first and
   falls back to the deployed API.
2. Chrome → `chrome://extensions` → enable **Developer mode** (top right).
3. **Load unpacked** → select this `autofiller_extension/` folder.
4. Sign in to WorkIt itself (`localhost:3000` or the deployed site) in a
   regular tab. The extension has no sign-in of its own; it reads that
   session's cookie.
5. Click the extension's icon. It shows your name and email; if it says to
   sign in, check you're signed in on the same site (`localhost:3000` or
   the deployed one).
6. Open a job application form on a hiring system the extension fills.
   Open the WorkIt tab at the page's right edge (the toolbar icon or
   Alt+W), then **Autofill This Page**. On Workday, sign in and start the
   application, then press Save and Continue yourself after each step. On
   TikTok or ByteDance, sign in to the careers site yourself first.

It never submits anything: review the filled form and click the site's
own Submit button yourself.

## Reload after an edit

Chrome doesn't pick up changes to an unpacked extension automatically:
`chrome://extensions` → the extension's reload icon. A content-script edit
also needs the page reloaded.

## Test

```sh
npm --prefix autofiller_extension/test ci
npx --prefix autofiller_extension/test playwright install chromium   # once
npm --prefix autofiller_extension/test test
```
