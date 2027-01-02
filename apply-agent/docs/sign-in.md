# Sign-in, Employer accounts and preflight

Reference for Apply, reached from `apply-agent/CLAUDE.md`. Paths are relative to `apply-agent/`. A change in this area updates this file in the same PR.

## Sign-in pages

- Chrome sets `navigator.webdriver` when it listens for DevTools, on a
  port or a pipe. Then Google's sign-in refuses Sign in with Google ("This
  browser or app may not be secure", KLA, 2026-11-03). So each Worker's
  Chrome starts with `--disable-blink-features=AutomationControlled`
  (`browsers.NOT_WEBDRIVER`). The keychain flags already
  match the Chrome that Lisul signs the profile in with.
- On Workday, Apply signs in or makes the account with email and password,
  even where the tenant offers Sign in with Google: Google asked for a
  passkey after the account pick on ASML's and KLA's tenants (2026-11-03).
  `policies.yaml: workday_sign_in` picks `email` (the default) or `google`;
  `orchestrator.by_filler` reads it into `WorkdayFiller(sign_in=...)`. The
  tests of the Google path set `google` (`GOOGLE` in the test files).
- On a tenant that offers Google, Create Account's "already exists" means
  Lisul made the account with Google, and Keychain has no password for it.
  That is Needs sign-in at once (`workday.MADE_WITH_GOOGLE`), and the unused
  new password leaves Keychain (`Accounts.not_made`). Apply never presses
  Forgot your password? there, since that mails Lisul. A tenant without
  Google still resets the password in a real run.
- A Create Account view may say "a verification email will be sent" before
  it is sent (Xcel's). `WorkdayFiller._create_account` counts only a notice
  that shows after the click.
- If Google still refuses (its `/signin/rejected` page), the Workday Filler
  stops at once as Needs sign-in (`workday.GOOGLE_REJECTED`), never a 30 s
  timeout. It never clicks Try again. The fake Workday's
  `google="rejected"` plays this page.
- A Google challenge page (`/signin/challenge/`, for example a passkey,
  which has no box to type in) is a Handoff at once too: "Google asked for
  more than an account pick (a passkey)". Apply never answers a challenge.
  The fake's `google="passkey"` plays it.
- A provider sign-in in the way of a Claude fill form (KAN-763, `provider_sign_in.py`): Microsoft
  Careers (apply.careers.microsoft.com, an Eightfold site) opens a window on Apply now that offers
  "Sign in using Google", Microsoft, LinkedIn and Facebook. When Claude fill says it is blocked and the
  page shows such a button (by its name, or Eightfold's `candidateAuth<Provider>LoginButton` class),
  Apply signs in with Google where it is offered and `policies.yaml: provider_sign_in` is `google`
  (the default, KAN-878): plain code presses the one Google button, through the guards as its account
  click, then picks Lisul's account (`identity.email`) in Google's chooser, in the page or the window
  the button opened, once, and only where that window's own URL asks for a sign-in alone
  (`provider_sign_in.with_google`, sharing `google_sign_in.py` with Workday's Google sign-in). It
  never presses Google's consent: a site's first Google sign-in shows one ("Google will share your
  name and email ... Continue"), and that is Lisul's, once per site, after which the pause goes on by
  itself. Round 2 of the review reached a Drive consent whose scopes no URL showed (a `login_hint`
  straight to consent, a second hop after an honest pick, a basic scope seen in another window), so
  only the chooser's own URL counts, and `include_granted_scopes` makes it unknown. Claude
  fill then drives again from the signed-in page, once per form. It never types into Google's pages
  and never sees a password: a page that asks for a password, a code or a passkey, Google's refusal of
  the browser, a site that doesn't come back signed in within 60 s, no or two Google buttons, and a
  Google button that is, holds or labels a form's submit button are each a Needs sign-in Handoff. So
  is a sign-in whose Google URLs ask for more than `openid`, `email` and `profile`, or say nothing of
  what they ask (`provider_sign_in.BASIC_SCOPES`): the review of KAN-878 opened another app's request
  for Drive from a page's Google button, and Apply picked the account and pressed Continue on it.
- Claude never presses Forgot password (its rules), and a mailed link that resets a password is never
  opened (`account_pages.RESETS`): a reopened form now drives account pages, and a reset can end the
  password Lisul uses. Gmail takes a link by its words as well as its URL, so a rehearsal's `Accounts`
  asks for none from a mail that mentions a password or a reset at all (`find_link(resets=False)`,
  `gmail.speaks_of_reset`: entities decoded, tags taken out two ways and kept (alt, title), Unicode
  folded, the subject decoded and read too). Not caught: a reset spelled with lookalike letters, or one
  that never says password, reset, forgot or recover; DMARC and the host check keep other senders out,
  and an honest site's mail says one of them. Rounds 3
  and 4 of the review got reset links past a word list ("Reset your password" on a bare URL, the word
  split by tags or entities, "Set" or "Update your password"). A verification mail that mentions a
  password makes the sign-in Lisul's, the safe way to be wrong. A run's own reset (Workday's
  `_reset_password`) still reads the reset link. So is a sign-in that
  offers no Google, and every sign-in when the policy is anything else: Lisul signs in on the page.
  Signed in means no provider button shows and the account menu does (Eightfold's "Account manager
  for <name>", or a Sign out); Microsoft's header shows a "Sign in" button until then. The pause then
  goes on by itself (`docs/held-forms.md`). A site whose account menu has another name waits for
  Resume, as before. The Worker's Chrome must be signed in to Google once by hand (the seed), as for
  Workday's `google`. The Google press is a click path in `tests/test_submit_guard_hostile.py`.
- Oracle's cookie banner covers the email step's Next button.
  `oracle.sign_in` declines the optional cookies first (`_decline_cookies`).
- Oracle may show its email step in phone mode, to a candidate it last
  reached by phone: a phone box and a "communicate by email instead"
  switch. `oracle.sign_in` presses the switch (`_by_email`). A draft an
  earlier attempt held can open as the application form at
  `.../apply/email`: its `.apply-flow-block`s mean signed in
  (`_signed_in`), so nothing is typed (Emerson's, live 2026-11-27).
- Workday's Create Account is a `POST <site>/register` that answers JSON
  (Workday's cx-jobs code, 2026.44). A refusal is `{"type": "ERROR",
  "message": ...}`. A made account is a root (or redirect) widget. Then
  Workday's own code loads `<site>/login`, its bare Sign In view, when the
  tenant verifies email or the answer says `isLoginRedirect` (Visa's,
  Northrop's, ASML's, live, 2026-11-03: no reCAPTCHA or Arkose loaded, and
  no error status). Its `infoText` waits in sessionStorage for that page.
  So the bare Sign In view means the account was made, never "not made".
  `WorkdayFiller._create_account` reads the answer (`_register_answer`)
  and puts its shape in the Trace (`create_account`). A refusal that only
  the answer has is handled as a shown one.
- After that Sign In view, Apply signs in once with the new password
  (`_password(made_since=...)`). Signed in, the account is listed. A
  refusal because the account is not verified waits for the mailed link.
  Any other refusal means an account was there already: Workday answers
  that email as it answers a new account (ASML's, live). Then a run resets
  the password once (`WorkdayFiller._may_exist`): the new password goes to
  Keychain first, then one Forgot your password?, and the link from Gmail;
  a reset that does not finish forgets the password. This holds on a
  tenant that offers Google too (Lisul, 2026-11-03). A rehearsal resets
  nothing: it forgets the new password and stops with `workday.MAY_EXIST`
  (`Accounts.rehearsal`), and Create Account's "already exists" stops it too
  (`accounts.NO_RESET_IN_REHEARSAL`, in `Accounts.reset_password`, which
  every reset goes through: KAN-878's review found it reset there). No answer at all after the form was sent
  (`_send(unanswered=...)`) goes to `_may_exist` too.
- A tenant that mails a link goes to Sign In by way of `/login/warning`
  (Zillow's, Sonos's), so `_create_account` watches the requests for that
  page and then waits for the link. A sign-in that Workday refuses because
  the account is not verified is a Needs sign-in Handoff, not a failed
  password. First, Apply looks once in Gmail for the link Workday mailed
  (to the tenant's own host, within a day) when an earlier run made the
  account (Zillow's, live). It opens that link once and never asks for a
  new one. The fake Workday's `to_sign_in`, `exists_quietly` and
  `hides_errors` play these flows (`tests/test_employer_accounts.py`).
- In its Sign in with email view, Workday names the auth button "Submit"
  (Sonos's, live). A rehearsal's guard blocks a button that says submit,
  so `workday._send` arms the account click for its own click
  (`submit_guard.let_account_click`, the guards' own control: KAN-710).
  The guard then lets a click or submit in a form with a password box go
  through. No application's final button is in such a form.
- Claude fill's account pages (`account_pages.AccountPages._click`) keep
  the account click allowed until the page answers the click, not only for
  the click itself, so a page whose script posts the form after the click
  goes through (KAN-640). A page that carries a captcha never gets this
  click: it is a Handoff first (KAN-703). Apply never clicks a button whose
  own text or value says submit, send, apply, finish, complete or confirm,
  whatever name Claude gave it.
- **Lisul's own press on a sign-in step is never the application's Submit
  (KAN-688, KAN-781).** On a held page, the guard script tells Apply of each
  press whose words send. A sign-in, account or code step's press is marked
  as such (`submit_guard`'s `signInStep`), and Resume still goes on after it.
  JPMorgan's Oracle, live (2026-11-10): Oracle's code step is a form of six
  one-digit boxes with `autocomplete=off`, and its "Send New Code" says send,
  so his sign-in there was taken for his Submit, and Resume was refused. The
  check reads the button's own form, never the words alone. A sign-in step's
  form holds nothing an application asks: a login is password boxes and at
  most one other box (the email or username); a code step is a
  one-time-code box (by its autocomplete) or a row of four or more one-digit
  boxes (Oracle's are numeric and named a digit, with no maxlength), and no
  other box. The page must also show no answer field (a file, a long answer,
  a list, a choice). A box named for a code is an application's box on its
  own: an access code, a security code, or a PIN code (an Indian address's
  postal code; the adversarial review of #545). One exception: a button
  whose words name the code ("Send New Code", "Verify") and nothing that
  sends the application, in a form with a code box or a row of digit boxes,
  is a sign-in press beside answers too (Oracle's inline code step). Words
  that name the application, and a button on no form, are always his
  Submit. A confirmation page after any press of his still ends Resume.
  Hostile pages (`test_submit_guard_hostile.py`, `HIS_SUBMITS`) dress a
  final Submit as a sign-in; each must stay his Submit.
- Apply asks a site for a verification code or link once per sign-in and
  never clicks Resend or Send New Code (`accounts.Accounts._wait`): a mail
  that hasn't come in about 2 minutes goes to Needs you ("Type the emailed
  code"), and Lisul retries himself.
- A Gmail search goes to IMAP as one quoted string (`gmail._quoted`). A
  phrase in quotes in the search stays escaped. Gmail can send a mail's
  INTERNALDATE before or after its body; `gmail._arrived` reads both.

## Where the passwords live: one key in the keychain (KAN-1005)

What Apply keeps for the student is in one file in the data folder,
`secrets.bin` (`keychain.SECRETS`), encrypted with AES-GCM: the WorkIt
sign-in's refresh token (section `apply-workit`), each Employer account's
password, the general job-site password and the list of accounts
the app made (section `apply-ats`), and the sign-in vault's logins
(section `sign-in vault`). The file holds one JSON object: a section, then
each site, address or host, then its secret. Its key, 32 random bytes that
this computer made, is the one item Apply keeps in the system's keychain,
through `keyring`: macOS Keychain on a Mac, Credential Manager on Windows,
the Secret Service on Linux (below).
The item's service is `WorkIt Auto Apply` (`keychain.KEY`) and its account
is the file's path from the home folder (`SecretsFile.account`), so each
data folder has its own key: a Developer checkout's never opens the app's
file, and Remove All My Data deletes only the app's. From the home folder,
not the full path: a renamed user account, or a move to another computer
under another name (Migration Assistant moves the keychain), found no key
by the full path, and the next save began an empty file.

Why one key (decided 2026-12-07, KAN-1005): an item per password made
macOS ask about each item once the app's signer changed (a new Team ID),
and Credential Manager keeps at most 2,560 bytes an item, so the list of
accounts failed on Windows at the 18th account (P11 of
`../../docs/windows_desktop.md`). With one key, macOS asks once at most,
and the file has no size limit. Never put a shared key in the app: each
computer makes its own.

- **`keychain.Secrets(service)` is the Keychain the code uses** (the
  `adapters.Keychain` protocol: `password`, `save`, `forget`, `failed`,
  `mark_failed` by site). Each write reads and changes the whole file
  under its lock (`secrets.lock`, `apply.locks`) and replaces it
  (`os.replace`) once the new one is on the disk (`os.fsync`): the window, a
  run and the native host share it, two Workers' saves at once both stay,
  and a crash just after a save leaves a whole file, never an empty one. With no file yet, a read takes no lock
  and reads no keychain, so nothing asks.
- **The file loads once; every write goes to the disk at once** (the
  user's design, 2026-12-08). Each process keeps one copy of the file in
  memory (`keychain._LOADED`, by path), with the file's stamp: its change
  time, size and inode. A read checks the stamp (one `stat`) and, while
  it is the same, answers from the copy: no lock, no keychain call, no
  decrypt (13 microseconds against 92 and a keychain call, measured that
  day with a fake keychain). Each write is a new file, so another
  process's write changes the inode, and the next read loads the file
  again; this holds in both builds, since a Developer checkout's terminal
  (`apply login`, `apply rehearse`) and the native host write beside its
  window. A write updates the copy. Writes are never kept for later (at
  close, or when idle): a refreshed WorkIt token replaces the one before
  (`workit.WorkIt._save`), and a new account's password is saved before
  the sign-up is sent, so a crash, a force quit or a power loss before a
  later save would sign the student out or lose a password nobody knows.
  Writes wait in line at the file's lock, in the thread that asked: a
  Worker's, or the window's call, which pywebview runs in a thread of its
  own, off the window's thread, so the window never freezes. Reads take
  no lock, so they go on while a write holds the file or waits its turn,
  and so does every call that reads no secret. One write took 0.28 ms,
  and 100 from 5 threads at once 30 ms in all. A Developer checkout looks
  for an older keychain item of each name (`Secrets._move_in`) and for the
  vault's older list (`vault.FileStore`) once a launch
  (`keychain.LOOKED`), never at each read; the app never does.
- **The first save makes the key and reads it back.** keyring's null
  backend drops a save and raises no error, and a file whose key is lost
  never opens again: a key that did not stay raises.
- **A file the key can't open** (its key deleted, the data folder copied
  from another computer) is a `RuntimeError` on a read that loads it: a
  process that loaded the file before the key went keeps its copy. The next save sets
  it aside as `secrets-unreadable-<time>.bin` and begins a new file, so a
  sign-in or a new account still saves. The time in the name keeps each
  older set-aside file, which a key brought back could still open.
- **Every failure is a `RuntimeError`** (a locked keychain, access denied,
  no keychain at all, a file that won't write). Its message names the
  section and the site, never the secret. Callers catch `RuntimeError`,
  never keyring's own errors.
- **A Developer checkout's keychain items move into its file.** In a
  Developer checkout, an item the keychain holds under the same service
  and site is newer than the file's: one an older Apply saved, or one saved
  by hand. A read deletes the item, then puts it into the file: an item
  that won't delete is a `RuntimeError` that says to delete it with `uv run
  keyring del <service> <site>` (`keychain.delete_older`), never a pass, or
  it would move in again over every newer save. Each name is looked for
  once a launch (`keychain.LOOKED`): an item saved by hand while a process
  runs (the window, say) moves in at that process's next launch, and a
  new `apply rehearse` reads it at once. A failed site is looked for at
  each sign-in there (`Secrets.failed`), since its Handoff says to save
  a new password by hand: a window open since the failure took it only
  after a restart (round 3 of KAN-1005's review). `Accounts.password`
  checks the failed list before it reads the password, so the one that
  look moved in is the one typed (round 8: read first, the refused one
  was typed once more). When the
  file then won't take the secret (the keychain refused the file's key,
  a full disk), the item goes back into the keychain and the read is a
  `RuntimeError`: a password Apply made is known nowhere else. Only when
  it won't go back either does the error say the secret is lost. So a
  password saved by hand still works, from `apply-agent/`, with `uv run
  keyring set apply-ats <site>` (it asks for the value, so the value never
  lands in shell history or argv); each Handoff that gives a save command
  gives this one. The vault's older items move at its first call
  (`vault.FileStore`). The Student build reads no such item: no student
  had the app before the file, and on a developer's Mac the item is the
  checkout's. **Update every checkout once one has the file:** every
  checkout shares `~/.config/apply`, so once a checkout with this change
  moves the `apply-workit` and vault items, a checkout on an older branch
  finds none: it is signed out of WorkIt and its vault is empty.
- **A developer's own secrets stay items of their own** (`SystemKeychain`):
  the Gmail app password (`apply-gmail`), the ntfy topic (`apply-ntfy`),
  and the Groq, Gemini and Claude keys. Save them with `uv run keyring set
  <service> <account>`. The Student build reads none of them.
- **The sites with an Employer account password come from the Tracker's
  Employer accounts list** (or, in the app, the file's list), which lists
  each account whose password Apply keeps (`Accounts.created`, also after a
  reset). A password saved by hand, with no Tracker row, is still read
  when its site asks for one, but `apply preflight` does not count it.
- **On Linux the key goes in the Secret Service and nowhere else**
  (`keychain.LinuxKeyring`, KAN-1093): GNOME Keyring, KWallet or KeePassXC.
  Apply doesn't take the backend `keyring` picks: a config file or an
  installed package can name one that writes plain text, and `keyring`
  keeps its "none" for good when no service ran as it loaded. A null
  backend someone set is used, as the tests need, and its save fails (the
  key is read back). A locked keyring, or none made yet (Sway's first
  use), opens a prompt: one at a time, 120 s at most
  (`keychain.ASK_FOR`), and after a refusal only `open_keyring` asks
  again, or each read of the secrets would open one more.
- **The window never waits on that prompt** (`keychain.Opening`, a thread).
  At launch with a secrets file, and at Connect in Browser before the
  browser opens (the page's code works once, and a session that can't be
  kept would spend it), the window gives the keyring 1.5 s
  (`app_window.KEYRING_GRACE`), then shows the keyring's page
  (`app_window.KEYRING`): answer the prompt, or why the keyring can't be
  used, with its fix and Try Again. The prompt names no app and covers that
  page, so the connect screen says before the press, on Linux only, that the
  computer may ask for a keyring password, why, and that it may be a new one
  (KAN-860). The window goes on by itself once the keyring
  opens: after Connect in Browser or Create one, the browser opens with no
  second press, and the connect screen comes back at its wait for it
  (`Bridge._go_on_opened`, `sign_in_page(waiting)`; KAN-860). A keyring
  nobody pressed for, at launch, opens no browser. The clean-up at launch (`student.clean_up`) reads the
  secrets, so it waits for the keyring too. `docs/linux_desktop.md` (L2)
  has the steps for Hyprland and Sway.
- **No test reaches the system's keychain.** `tests/conftest.py` puts
  keyring's null backend in place, so a `Secrets` that a test gave no file
  reads nothing, and its save fails. It also sets `PYTHON_KEYRING_BACKEND`
  to the null backend for every process a test starts: `apply doctor` in
  `test_apply_home.py` got the real keychain, and its read moved a
  developer's real `apply-workit` item into a temp folder's file, which
  pytest deleted (round 2 of KAN-1005's review). `tests/test_keychain_contract.py` runs
  the contract on the in-memory keychain, on `SystemKeychain` and on
  `Secrets` with a fake backend; with `APPLY_TEST_KEYCHAIN=1` it also keeps
  a test file's key in the real keychain and removes it. keyring's macOS
  backend ignores a keychain file, so that is the login keychain. On Linux
  it runs the app's own `LinuxKeyring`: run it in a guest.

## Sign-in vault

The sign-in vault keeps one login (email and password) per job portal host,
so Apply signs in to amazon.jobs, lifeattiktok.com, a Workday tenant, iCIMS or
SuccessFactors by itself. No model sees the password: plain code reads it
from the secrets file and types it into the page's password box
(`vault.py`, `vault_sign_in.py`).

Add a login in your own terminal, from `apply-agent/`:

```
uv run apply vault add amazon.jobs
uv run apply vault list
uv run apply vault remove amazon.jobs
```

`add` asks for the email (or takes `--email`) and asks for the password
twice with getpass. It never takes the password as an argument, an
environment variable or piped input: with no terminal it refuses. `list`
shows hosts and emails only. Give the host that the sign-in page's own
address bar shows (for a Workday tenant, `acme.wd5.myworkdayjobs.com`).

- **Storage.** The secrets file's section `sign-in vault` (above): one
  entry per host, its email and password, encrypted. `list` reads only the
  hosts and emails. The store is behind `vault.Store`, so another backend
  can replace it. Before KAN-1005 each login was a keychain item (service
  `workit-apply:<host>`, account the email) with one more item listing the
  hosts; a Developer checkout's move into the file at its first vault call.
- **When it fills.** Only at a tile's sign-in pause ("needs sign-in",
  `rehearsal._from_vault`), while Apply still holds the page, before the
  tile shows the pause. The host
  comes from the page's own URL at fill time, never from the tile's data:
  only https, the default port, no user name in the URL, and exactly the
  stored host. A lookalike (`amazon.jobs.evil.com`), a subdomain
  (`www.amazon.jobs`) or an http page gets nothing. The host is checked
  again just before the password goes in, so an email step that moves the
  page to another host gets no password.
- **Only in a Chrome with no DevTools port.** A CDP Worker's Chrome starts
  with `--remote-debugging-port=0` (`browsers.launch_options`), and any
  program on the Mac can attach to that TCP port and read a filled password
  box. So the vault signs in only on a plain Worker's page, which has no
  port (`plain.launcher.NEVER`); on a CDP Worker's page the pause says why
  and the sign-in is the student's (`vault_sign_in.debug_port`). The port
  can't move to `--remote-debugging-pipe` yet: a pipe has one client, and
  three others attach to the port from outside the Worker's Playwright
  connection. Claude fill's Playwright MCP (`browsers.cdp_endpoint`,
  `claude_cli.py`) runs in the `claude` process. The tile's screencast
  (`dashboard.py`, `connect_over_cdp`) runs on the window's thread, and
  Playwright's sync objects belong to the thread that made them. Show
  (`browsers.activate`) uses `/json/activate`. The window's own Chrome
  (`dashboard.open_window`) keeps its port for `dock_app.keep`, and it never
  holds a job site's password.
- **What it fills.** One email box and one password box (or an email step,
  then its password step), pressed with Enter as a sign-in step's press
  through the guards (`submit_guard.let_account_click`). Two password
  boxes (a password change), a new account's box (`new-password`, a
  name, a confirm box), a captcha, or no sign-in boxes: the pause stays
  the student's. It never makes an account and never touches a captcha.
- **After the press.** Every password box is emptied, hidden ones too. A CDP Worker's
  screenshots mask password boxes too, so no Record holds one.
  Signed in means no password box for 2 s (`SETTLED_S`) and no captcha;
  then the fill goes on by itself ("Went on by itself: Apply signed in
  from the vault"). A code step (2FA, OTP) or a new account is the next sign-in
  pause, which stays the student's: each host is tried once per fill.
- **A refused password.** The page still asks for the password after the
  press, or asks again at the fill's next sign-in pause on that host: the
  tile says "Sign-in failed at <host>" once, and no tile types that
  password again in this run. A password saved anew with `apply vault add`
  is tried. A secrets file that won't give the login is said in the pause.
- **What it never does.** No password in a log, a Trace, a Record, the
  window's state (`apply window state`) or a printed line. `Login`'s repr
  hides the password.
- **Cookies come first.** Each Worker's profile keeps its sign-ins, so the
  vault is needed only when a session has ended.
- **Tests.** `tests/test_vault.py` (the store over a secrets file with a fake keyring backend,
  host matching, the command) and `tests/test_vault_sign_in.py` (a stand-in
  page: lookalike and http pages, a refused password, no password in the
  state or the output). No test reaches the system's keychain.

## Employer account passwords in Chrome (KAN-592)

Lisul's Employer account passwords reach Chrome's password manager only
through the WorkIt extension in his own Chrome. Never through a Worker.

- **Why not the Worker:** Playwright starts every Worker's Chrome with
  `--use-mock-keychain --password-store=basic --disable-sync`. With the mock
  keychain, Chrome encrypts saved passwords with the public constant
  `mock_password` (Chromium's `crypto/apple/fake_keychain_v2.mm`), and
  `--disable-sync` keeps them off Google's account. Chrome also saves a new
  password only when the user presses Save in its bubble: a typed and sent
  form gives "Decision: ASK the user", and `navigator.credentials.store`
  calls `PromptUserToSaveOrUpdatePassword` (`credential_manager_impl.cc`).
  No policy saves without that press (`PasswordManagerEnabled` only allows
  the offer). So Worker profiles keep `_no_saved_passwords`, and a copy of a
  profile leaves `Login Data*` out. Do not change that. Never write a
  `Login Data` database.
- **The Apply accounts host** (`native_host.py`, `apply chrome-passwords`):
  a native messaging host (`com.workit.apply_accounts`) in everyday
  Chrome's `NativeMessagingHosts` (`native_host.chrome_hosts`: the folder
  for macOS and Linux; on Windows, the one folder that a registry key
  names, with a `.bat` wrapper: `chrome_host`). Its manifest names only the WorkIt
  extension's ID (`EXTENSION_ID`, pinned to manifest.json's `key` by a
  test in CI's fast list; it kept the dev key's ID from 2026-11-03 to
  2026-11-26, and Chrome refused the extension), and the host checks the
  caller's origin again. One request names
  one tenant. It answers only for a tenant in the Tracker's Employer
  accounts list, with a Keychain password, whose sign-in has not failed.
  `want: "known"` gives the company and login, `want: "login"` adds the
  password. The password goes only to stdout, to Chrome. Its log
  (`apply-accounts-host.log`) names the tenant and the time.
- A rehearsal lists each account it makes in the kept Tracker (the one that
  keeps what Lisul submits), not its throwaway one. `apply
  chrome-passwords` lists the Keychain items that the Tracker lacks
  (`native_host.adopt`): the accounts that rehearsals made before KAN-592.
  `keyring` can't list items, so `cli._mac_keychain_sites` reads them from
  `security dump-keychain` without `-d`: attributes only, never a password,
  and never the chosen password's item. It is Apply's last `security` call, it runs on macOS only, and it goes
  with this backfill. It finds only the items no read has moved into the
  secrets file yet (KAN-1005).
- `apply doctor` warns when the host is missing or its wrapper is gone,
  never a fail.

## The Accounts tab: your password, Show, Copy and Open sign-in page (KAN-591, KAN-838)

`src/apply/accounts_tab.py`. The tab lists each Employer account in the
Tracker (`employer_accounts()`), newest first: company, site, login and the
date Apply made it. Lisul uses it to sign in himself later, for example to
check an application's status. It is step 1 of the plan for Apply's
passwords in Lisul's own Chrome (KAN-236). Above the list, he sets the
general job-site password.

- **The general job-site password** (KAN-838; named so on 2026-12-09).
  Lisul types one password and presses Save (`POST /accounts/password
  {password}`, `AccountsTab.choose`). It is saved in the secrets file
  under the name `keychain.CHOSEN` ("all job sites"), a name that no site
  has. In WorkIt Auto Apply it is in Auto Apply, under Application Info,
  Job-Site Sign-Up (`window/src/sign-up.tsx`), not in Settings, under the
  email for new accounts: the two are what each new account is made with.
  - It must keep `accounts.RULE`: 12 to 16 characters, with an upper-case
    letter, a lower-case letter, a digit and one of `! @ # $ % *`, and
    nothing else. The rule is meant to suit almost every job site: some
    sites take no more than 16 characters or refuse other symbols. A
    password that breaks it is refused (400) and not saved.
  - `Accounts.new_password(site)` uses it for each new account, and saves a
    copy for that site before the sign-up form is sent.
  - **It is mandatory, and it starts unset** (2026-12-09, the user's
    call). Apply never makes up a password: until then, with none chosen,
    each new account got a random one of 16 characters that only Apply
    knew. With none set, a new account is a Handoff that says where to set
    it (`accounts.NO_GENERAL`), and nothing is saved. The app's Start runs
    nothing until it is set (`AccountsTab.unready`, `Bridge.start`; links
    sent in wait, and the window says why, round 13 of the review), and
    Application Info marks its part "Required". The student learns it
    before the first start (KAN-860): the setup's last screen and the Queue
    say it (`Bridge.status`'s `unready`), each with a Set Password button
    that opens the field, as the refusal has. A keychain that can't be
    read at Start stops no run: a sign-in that needs it says why. The
    same password then goes to every new account, so a site that leaks
    one leaks it for each site made with it; Job-Site Accounts changes
    one account's own (Edit). So its form says to use it nowhere
    else, not the email's own (`NOT_REUSED`, round 13 of the review).
  - He can change it at any time, with the same field. Only accounts made
    after that use the new one: each site keeps its own copy, which is what
    Apply signs in with.
  - A site that refuses the new account is a Handoff, which waits in Needs
    you (`Accounts.refused`). Its saved password is forgotten, since no
    account has it. Lisul makes the account on the page himself with a
    password that the site takes.
  - The reply and the line printed never hold the password.
- **Show password** (`POST /accounts/show {site}`, `AccountsTab.show`)
  sends that account's password to the window, which shows it in the card
  until he presses Hide password. Until he presses it, no password is in
  the page or its HTML. A password is never in a printed line, a Trace or
  a Record. The rule that kept every password out of the page (KAN-591)
  is gone: the page is the window's own, behind its token, and the
  desktop app's window opens no port (D11).
- A password never goes in argv, which `ps` shows. `Secrets`
  (`keychain.py`) reads the file and gets its key through `keyring`, in
  Apply's own process: no command runs. Neither read nor save prints the
  password or puts it in an error.
- `GET /accounts` and every `POST /accounts/...` route check the window's
  token and Origin (`_Handler._from_window`), as the window's other routes
  do. Show (and Copy, through it) and Open read only a site in the Employer accounts list, so
  the page cannot name any other secret, the chosen password included.
- **Copy password** (D35 of `../../docs/desktop_application_auto_apply.md`,
  2026-11-14): the page asks for the password as Show password does
  (`POST /accounts/show`), and writes it to the clipboard itself with
  `navigator.clipboard`, as the window's other copy buttons do. The write
  starts inside the click, as a `ClipboardItem` that waits for the reply:
  WebKit (the desktop app's window on the Mac, W5) lets a page write the
  clipboard only while the click lasts, and refuses a write made after an
  awaited reply.
  Apply has no clipboard code, so it works on every OS. The passwords are
  Lisul's own, and keeping one from him is not a requirement, so there are
  no secret marks for clipboard managers and no clear after a minute: the
  password stays on the clipboard as anything he copies does. This
  replaced `MacClipboard` (`osascript` and NSPasteboard, with Concealed and
  Transient marks and a clear after 60 s), which ran on the Mac only
  (KAN-850). When the window can't write the clipboard, the card says to
  use Show password; when the server refuses (no password), it says why, and
  the clipboard does not change. W5 checks that pywebview's window lets the
  page write it on each OS.
- Open sign-in page: the newest Posting of that site in the Tracker, opened
  in Lisul's everyday Chrome (`captcha.to_everyday_chrome`), never over
  DevTools: the Chrome finder's Chrome (`chrome_finder.find`) gets the
  link with no profile flag. On the Mac it goes through `open -a` and that
  Chrome's app, so Launch Services starts it as its own app: started from
  its binary, a Chrome that wasn't running would be Apply's child process,
  with Apply's privacy permissions (a site's camera request would name
  Apply's app) and Apply's environment. On Windows and Linux the binary
  itself starts, in a session of its own. A Chrome that runs takes the
  link as a new tab in his own profile and comes to the front; one that
  doesn't run starts on it. Workday's job
  page has Sign In in its header. With no Posting, the site's home page.
  With no Chrome installed, the card says how to get it (404).
- With no saved password (an account made with Google), Show password
  and Copy password say so (404).

### In WorkIt Auto Apply: the Job-Site Accounts tab (KAN-1005)

The app's window has no port, so the tab reaches its page through the
bridge (`app_window.Bridge.accounts`, `account_password`,
`change_password`, `general_password`, `choose_password`, `change_email`,
`choose_email`, `add_account`), as Auto Apply's Job-Site Accounts tab
(`window/src/job-site-accounts.tsx`; a section of Settings until
2026-12-09), but for `general_password`, `choose_password` and
`choose_email`: what each new account is made with, the general job-site
password and the email for new accounts, is set in Application Info
(`window/src/sign-up.tsx`, 2026-12-09). Each shows there in a box with
Change beside it: the email in use (the profile's, read from WorkIt's
answers, until another is chosen), and the password as dots until the
student presses them or the eye (`general_password`,
`AccountsTab.general`), as a row of the tab does. Only the window's own
page reaches the bridge (D36), as for Show password, and the student
typed the password. No account need hold a copy of it: a student may set
it before any account is made, or change it after. The part
shows once WorkIt's answers come or fail, so a WorkIt that can't be
read never keeps the student from setting it. Not before: this Mac
answers first, and a part shown alone then gave way to the first part,
with what the student had typed (round 13 of the review).
`student.app()` builds the `AccountsTab` over `Secrets()`, with the list
from `KeychainTracker` in the Student build and from `tracker.json` in a
Developer checkout, and its `put` (`Tracker.put_employer_account`) to
change it. Each call gives the tab's reply or `{error}` with its words,
never a broken call.

- **Why it is needed.** The passwords are in the secrets file, which
  Keychain Access can't open. Before this section the student had no way
  to see a password Apply made, to fix one, or to choose the password for
  new accounts, so every account got a random one. That password is the
  general job-site password now, in Application Info (above), and
  mandatory.
- **No Open sign-in page** (2026-12-08, the user's call). The app's
  window keeps no Tracker rows, so Open knew no posting and opened the
  site's front page, which is blank on Workday (`caci.wd1.myworkdayjobs.com/`
  and the shared `wd5.myworkdaysite.com/`, checked that day). The section
  only shows and saves passwords. The developer's Apply window keeps Open.
- **The Job-Site Accounts tab** (2026-12-09, the user's call;
  `window/src/job-site-accounts.tsx`): Auto Apply's third tab, the
  accounts as a table of key and value: the site (its company over the
  tenant), the email, the password as dots. A press of the dots shows
  it, as the eye does. Copy reads the password and copies it without
  showing it, and shows it only when the copy is refused, so the student
  can copy it by hand: the page holds a password only after a press.
  Edit opens the email and a new password under the row; it sends only
  what changed (`change_email`, then `change_password`), and an email
  saved before a refused password is not sent again on the next Save,
  since the bridge refuses the email Apply has now. Add Account is the
  Add form below.
- **Copy** copies through `copyText`: the page is no secure page, so it
  has no `navigator.clipboard`. The email always shows beside its
  password, in its own column (2026-12-08, the user's call): the two go
  together on the site's sign-in page. The developer's Apply window
  shows them together too, and its Copy password names the email.
- **Change** (`AccountsTab.change`): the password the student set on the
  site itself (a reset, say), for a listed account only. It needs no
  `RULE`, since the site took it; an empty one is refused, and so is the
  password Apply has now: saved again, it would clear the site's failed
  sign-in (below) for a password the site refused. The form stays open
  and says why. Apply's next sign-in there uses the new one, in a run
  already going too. A Developer checkout does the same with `uv run
  keyring set apply-ats <site>`, which the next read moves into the file.
- **Each account has its own email** (2026-12-08, the user's call: an
  email is fixed in a way a password is not, so the email is a setting,
  never a made-up address per site).
  - **Your email for new accounts** (`AccountsTab.choose_email`,
    `keychain.NEW_EMAIL` in the Employer accounts section): Apply makes
    each new account with it. In WorkIt Auto Apply it is in Application
    Info's Job-Site Sign-Up, above the general job-site password
    (2026-12-09, moved from Settings). With none, it uses the profile's email.
    `Accounts.login` reads it once for each Application, so the account
    it makes and the row that lists it name the same email. Use profile
    email takes it away. A Developer checkout's Gmail reads only its own
    mailbox: a code or link mailed to another email is a Handoff once the
    mail wait ends (`MAIL_WAIT`, 10 minutes).
  - **A site with a password and no row signs in with the email for new
    accounts** (`Accounts.login_at`). Such a password is a new account's
    between its save and its row (another Worker at the same tenant signs
    in with it), or one a developer saved by hand after `NO_PASSWORD`,
    which names that email. Round 10 of the review asked for the
    profile's email there, for passwords saved by hand before an email
    for new accounts was chosen; that would type the wrong email in both
    cases above, so it stays. A developer with such a password adds the
    account in Job-Site Accounts with its email (`uv run apply app`), as
    `SAVE_PASSWORD` now says.
  - **Change email** (`AccountsTab.change_email`): the email the student
    signs in to a listed account with, if they changed it on the site,
    or if Apply had it wrong. It also clears the site's failed sign-in,
    which may have been the old email's ("Wrong email address or
    password"), so the next sign-in tries the new email with the same
    password. The email Apply has now is refused, as Change refuses the
    password: saved again, it would clear the failure of the email and
    password the site refused. A sign-in's refusal marks nothing when the
    account's email changed since its password was read (`Accounts._as`,
    round 10 of the review): the late "Wrong email address or password"
    to the old email marked the new one, and the window then refused both
    fixes, as round 7 found for the password. The password is saved again
    before the row: the other order, with a locked keychain beside a
    Developer checkout's Tracker file, saved the row and kept the failure,
    and the retry was refused. A row that won't save puts the failure back.
  - **Add an account you have** (`AccountsTab.add`): a link to any job on
    the site, the email and the password. The site is named as a run
    names it: the Workday tenant from the engine's `jobOf`, else, in a
    Developer checkout, the link's host. The Student build signs in only
    on Workday, so it refuses any other link (round 10 of the review: a
    company careers page that opens Workday was listed under its own
    host, and the run at the tenant made a second account). The password
    is saved first and then the row; a row that won't save takes the
    password back, or a run would type it with the email for new
    accounts. A failed undo still gives the words, never a broken call. A site with a listed account is refused: its
    own row changes. Without Add, a student who had an account under
    another email got a second account there, since a site makes one for
    any email it doesn't know.
  - The tab and each run have their own `KeychainTracker`, so the
    list's read-and-write holds one lock for the process
    (`tracker._LIST`), never one a tracker: the window once wrote back a
    list without the run's new row (round 10 of the review).
- **One Workday tenant, one account name, on both of its hosts**
  (2026-12-09, the user's call; `tracker.account_site`). Workday serves a
  tenant at its own host, `kla.wd5.myworkdayjobs.com`, and at the shared
  `wd5.myworkdaysite.com/recruiting/kla`, which the Fill engine names
  `wd5.myworkdaysite.com/kla`. Apply keeps the account under the first
  name for both, so an account made through one host is found through
  the other, and the existing checks stop a second one: a run signs in
  with it (`account_at`), the per-site lock holds (`making`), and Add
  refuses it. Every place that names an account's site from a link maps
  the engine's name: a run (`workday.site_of`), Add (`accounts_tab`), the
  native host (the extension sends the engine's name) and `apply
  preflight`. A link Workday mailed is taken from the Posting's host or
  the tenant's own (`WorkdayFiller._tenant_hosts`), so a run on the
  shared host verifies an account made on the tenant's own host. One way
  only (round 16 of the review): a run on the own host takes no link to
  the shared host, which every tenant at that data center shares, so
  another company's newer link would win there (Gmail takes the newest).
  Such an account is the student's to verify, as before. Developer
  checkouts only: the Student build reads no Gmail. The engine keeps its
  own name for its own state: its dropdown trees are saved under it. Not
  checked live that one account signs in at both hosts, and nothing
  moves accounts saved under the old name: there were none (the user,
  2026-12-09).
- **A failed sign-in is kept beside its password** (round 2 of
  KAN-1005's review, the user's design). The site is the name the
  password is saved under: a Workday tenant from the posting's link
  (`workday.site_of`, as `caci.wd1.myworkdayjobs.com`, for both of its
  hosts), else the sign-in page's host (`account_pages`). When the site refuses the password,
  `Accounts.sign_in_failed` adds the site to the section's failed list
  (`keychain.FAILED_SIGN_INS`, `Keychain.mark_failed`), and
  `Accounts.password` hands off while the site is on it. The mark names
  the password the sign-in tried (`Accounts._gave`, `mark_failed(site,
  tried)`): a password saved since, by a Change while that sign-in was on
  its way, is never marked by the old one's answer (round 7 of the
  review: Change then refused the right password again). The one write of
  a site's password (`keychain._put`) takes it off: Change, Apply's reset
  or new account, one saved by hand (moved in at the next read), and a
  forget. Every write goes through there, so no path can leave a fixed
  password unused. A run keeps a site in its own list only when the file
  won't save the failure. Tracker rows no longer decide: the Student
  build's last one run, so each Start tried a failed password once more
  toward a lockout, and a Developer checkout's kept the site failed after
  its password was fixed. A Developer checkout's failure from before this
  change is in no list, so it may get one more try.
- **Only words that the password is wrong mark a site failed** (round 3
  of KAN-1005's review, the user's design). A sign-in page that comes
  back after the password was sent, on Workday or through Claude fill,
  goes to `Accounts.sign_in_refused`, which reads the page's words, in
  this order:
  - a sentence that says the account is locked (`accounts.LOCKED`:
    "account locked", "has been locked", "locked out") is a Handoff with
    the password kept. A lock may follow the student's own tries with
    the right password, so it is read before a wrong password. A sentence
    that warns of a lock (`accounts.WARNING`, a phrase: "will be
    locked", "before your account", "2 tries left") is no lock. Read as
    one, a wrong password was tried at every Posting (round 4 of the
    review). One word of a warning is not enough: "locked until 10:45"
    and "locked and will unlock in 30 minutes" are locks (round 5). A
    warning counts only before the lock's words, and "0" or "no" tries
    left is a lock: "locked; 0 attempts remaining" (round 6);
  - words that the password is wrong (`accounts.WRONG` with "password" or
    "credentials": "Wrong email address or password", "Invalid
    credentials") are a failed sign-in, as above;
  - a wait the site asks for (`accounts.WAIT`: "too many attempts",
    "try again later") is a Handoff with the password kept;
  - anything else, or no words (a slow page, a bot check, "Something went
    wrong", a language Apply doesn't read), is tried again after 2 s:
    Workday from the posting again, since its form still shows the
    error, and Claude fill after a new look at the page. After
    `SIGN_IN_TRIES` (3) it is a Handoff with the password kept. In Claude
    fill, a look right after the click that sees no words counts
    nothing: the site may still be answering (some clear their error as
    the form goes), so the look after it judges that same sign-in
    (`AccountPages._waited`). Words are judged once, at the first look
    that shows them: the next look types again even if old words are
    still on the page. Round 5 of the review found that a late "Incorrect
    password" was never read, so each wrong password cost two sign-ins.

  The tries are counted for the whole run, not each Posting
  (`accounts.SignIns`, one for each run or Rehearsal, shared by every
  Worker, with the sites whose failure the file would not keep). A kept
  password is tried no more in that run: its later Postings there hand
  off at once, and the next run tries it again, so nothing needs fixing.
  The tries and the kept state are each password's, never the site's: a
  new password saved in the window during the run is tried at once, with
  3 tries of its own, as Change promises (round 7).
  Round 4 of the review found that 4 Postings at one site sent 12
  sign-ins when each counted its own. Before round 3, every refusal
  marked the site failed, and Change refuses the password Apply has now:
  after one slow page the student signed in by hand at that site for
  good. Unknown words are tried again rather than marked (the user's
  call): a wrong-password message in words Apply doesn't know costs up
  to 3 tries a run.
- **A listed account signs in with the email it was made with**
  (`Accounts.login_at`, round 4 of the review, the user's call). Apply
  made it with the profile's email at the time. If the student changes
  that email, the site would answer the right password with "Wrong
  email address or password", which marks it failed, and Change can't
  clear it. With two rows for one site (a Developer checkout's list can
  keep an old email's row after its password was set aside), the newest
  row wins: the secrets file keeps one password a site, the newest
  account's. Every reader of the account at a site goes through
  `tracker.account_at`: the run, the window's tab and the native host, which
  took the oldest row until round 7. Workday types the account's email, and right after Create
  Account it types the email that Create Account just used (round 5 of
  the review). Claude fill is told the
  email for new accounts (`told()`), so before it clicks, Apply puts the
  account's email in each box that holds that one
  (`AccountPages._type_login`), on a sign-in page only. No such box is
  a Handoff, and nothing is marked. A new account takes the email for
  new accounts (above), the profile's unless the student chose another.
- **One Worker at a time makes a site's account** (`Accounts.making`,
  round 11 of the review). Workday's sign-in holds the run's lock for the
  tenant (`SignIns.making`, re-entered by the same Worker) while it reads
  the password and, finding none, makes the account; another Worker of
  the run at that tenant waits, then signs in with the account made.
  Tenants with an account still sign in side by side, and the lock is
  held only while there is none. Two Workers both made one before: the
  site took the second's and told the first "already exists", whose reset
  then forgot the only password the site took; or one read the other's
  new password before the site had made the account, and its refusal
  marked the site failed. Claude fill (a Developer checkout's) spreads a
  sign-up over several looks, so it has no such lock.
- **A refused create-account page keeps a password Apply already had**
  (`AccountPages._check`, round 5 of the review). Claude may read a
  listed site's page as a create-account page (an apply button that
  opens Create Account first), and Apply types the password it has
  there. A refusal then is a Handoff that keeps that password. Only a
  refused new account forgets its password (`Accounts.refused`): no
  account has it. Before, any refusal forgot it, and with it the only
  copy of a random password no one else knew (no password is random
  since 2026-12-09, but it may be one the student changed on the site). A new account the site
  says exists already forgets its new password too: the account there
  has another one, so the next run's sign-in with it would fail and mark
  the site (round 6).
- **The Handoffs say where to look** (`accounts.said`): in the Student
  build a sign-in that failed points to Auto Apply's Job-Site Accounts, and
  no message names `uv run keyring` or a Keychain item. A Developer
  checkout's words are as before.

**Tests.** `tests/test_accounts_tab.py` (in CI, no browser) uses
`InMemoryKeychain`, and runs Change, Change email, Add, the email for
new accounts and the bridge's calls too. `tests/test_app_window_page.py`
presses each of them in the window's page.
`tests/test_accounts.py` checks each build's Handoff words. Never read a
real Keychain password in a test.
`tests/test_accounts.py` checks the rule and the chosen password.
`tests/test_dashboard.py -k accounts_tab` clicks the tab in Chromium: no
password in the page before Show, then Show, Hide, Copy (read back from
headless Chromium's own clipboard, never this computer's), Open and Save.

## `apply preflight`: the sign-ins and the plan for a batch (KAN-668)

`uv run apply preflight <links...> [--workers N]` (`src/apply/preflight.py`) says what a batch will
need before any form opens. **It opens no page and reads no job site.** The job system comes from the
link and the engine's `jobOf` (Node, with no fetch); `test_preflight.py` fails on any socket.

- A site is what one sign-in covers: a Workday tenant, a wall's domain (`walls.site`), or the host.
- Each site says Sign-in (`preflight.NEEDS`: yes, maybe, no, can't tell), Keychain (the Tracker lists an
  Employer account there, so Apply keeps its password; no password is read) and Profile (`WorkerBrowsers.signed_in`, with Worker profiles on disk). The Gmail line reads the
  Gmail app password, as `apply doctor` does, and never prints it.
- "Sign-ins to do first" lists only what Lisul must do. A site with a Keychain password, or an account
  Apply can make with Gmail, goes under "Apply does these itself".
- The plan puts sites that may need Lisul first, while he is there. Its pacing is turns, one site to a
  Worker, and later links `--into` the same Worker. It has no timed waits: a delay only imitates a person.
