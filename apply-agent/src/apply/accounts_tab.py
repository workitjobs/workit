"""The Accounts tab of the Apply window (KAN-591): each Employer account Apply made, so Lisul can sign in to it
himself later, to check an application's status, and his general job-site password, which every new account is
made with (KAN-838; no random one since 2026-12-09). WorkIt Auto Apply shows the accounts in Auto Apply, under
Job-Site Accounts (app_window.Bridge.accounts, KAN-1005; in Settings until 2026-12-09), with no Open sign-in page: its
window's Tracker has no rows, so Open had only the site's front page, blank on Workday. Its general password and the
email for new accounts head that tab, in Job-Site Sign-Up (under Application Info until 2026-12-22, when the Mac app's
web view showed the website's Application Info, which has none), and its Start runs nothing until the password is
set (unready).

A password lives in the secrets file (keychain.Secrets), whose key is in Keychain. Show password sends one account's
password to the window when he presses it. Copy password does the same, and the window writes it to the clipboard
itself, as its other copy buttons do: no clipboard code in Apply, so it works on every OS (W4, D35). The passwords
are his, and keeping one from him is not a requirement: there are no secret marks and no clear after a minute. Change
saves the password he set on the site itself (a reset, say), since Apply keeps no other way to fix one. No button puts
a password in a log, a Trace or a Record, and the tab keeps no copy.

Each account signs in with its own email (accounts.Accounts.login_at). New accounts are made with the profile's email,
or the one Lisul chooses for them (choose_email; in WorkIt Auto Apply, in Job-Site Sign-Up). Add lists an account
he has already, perhaps with another email, so Apply signs in there and never makes a second one; Change email fixes
a listed one's (KAN-1005)."""

import dataclasses
import re
from collections.abc import Callable
from contextlib import suppress
from datetime import date
from urllib.parse import urlsplit

from apply import build, captcha, fill_engine
from apply.accounts import RULE, broken_rule
from apply.adapters import Keychain
from apply.answers_tab import Refused
from apply.chrome_finder import NO_CHROME
from apply.keychain import CHOSEN, NEW_EMAIL
from apply.tracker import EmployerAccount, account_at, account_site

EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
# Start's answer while no general job-site password is set (AccountsTab.unready).
NO_GENERAL_YET = ("Set your general job-site password first, in Auto Apply, under Job-Site Accounts. Auto Apply makes "
                  "each new job-site account with it.")


class AccountsTab:
    """`accounts` reads the Tracker's Employer accounts list, and `put` lists one in place of the one at its site
    (Tracker.put_employer_account); `keychain` holds their passwords; `rows` reads the Tracker's rows, for each
    account's Posting link. `everyday` opens a link in Lisul's everyday Chrome."""

    def __init__(self, accounts: Callable[[], list[EmployerAccount]], keychain: Keychain,
                 rows: Callable[[], list] = list, everyday: Callable[[str], None] = captcha.to_everyday_chrome,
                 put: Callable[[EmployerAccount], None] | None = None):
        self._accounts = accounts
        self._keychain = keychain
        self._rows = rows
        self._everyday = everyday
        self._put = put

    def view(self) -> dict:
        """Each account, newest first, with no password; whether Lisul chose a password, and its rule; the email he
        chose for new accounts (None: the profile's)."""
        listed = sorted(self._accounts(), key=lambda a: a.created, reverse=True)
        try:
            chosen = self._keychain.password(CHOSEN) is not None
            email = self._keychain.password(NEW_EMAIL)
        except RuntimeError:  # Keychain is locked: the tab offers to choose one, and saving says why it can't
            chosen, email = False, None
        return {"accounts": [{"company": a.company, "site": a.site, "login": a.login, "created": a.created.isoformat()}
                             for a in listed], "chosen": chosen, "rule": RULE, "email": email}

    def choose_email(self, email: object) -> str:
        """Save the email Lisul makes every new account with; "" makes them with the profile's again. Accounts made
        before keep their own email."""
        try:
            if email == "":
                self._keychain.forget(NEW_EMAIL)
                return "Saved. Apply makes each new account with your profile's email. Accounts made before keep their own."
            self._keychain.save(NEW_EMAIL, email := _email(email))
        except RuntimeError:
            raise Refused("Apply did not save the email. Unlock Keychain and try again.", 502) from None
        return f"Saved. Apply makes each new account with {email}. Accounts made before keep their own."

    def add(self, link: object, email: object, password: object) -> str:
        """List an account Lisul has already on the site of `link` (a job there), perhaps made with another email:
        Apply signs in there with `email` and `password` from now on, and never makes a second account, which a site
        allows for an email it doesn't know. Only a site with no listed account: a listed one's email and password
        change on its own row."""
        site, email, put = _site_of(link), _email(email), self._listing()
        if not isinstance(password, str) or not password:
            raise Refused("Type the password you use on that site.", 400)
        if account_at(self._accounts(), site):
            raise Refused(f"Apply has an account at {site} already. Change its email or password there.", 409)
        try:
            self._keychain.save(site, password)  # first: a listed account Apply has no password for would be made anew
        except RuntimeError:
            raise Refused("Apply did not save the account. Unlock Keychain and try again.", 502) from None
        try:
            put(EmployerAccount("", site, email, date.today()))
        except (OSError, RuntimeError):
            with suppress(RuntimeError):  # never a broken call: the words say why (round 10 of KAN-1005's review)
                self._keychain.forget(site)  # unlisted, the password would be typed with the new-account email
            raise Refused("Apply did not save the account. Try again.", 502) from None
        return f"Added. Apply signs in to {site} with {email} from now on."

    def change_email(self, site: object, email: object) -> str:
        """Save the email Lisul signs in with now on the listed account at `site`: one he changed on the site, or
        one Apply had wrong. It clears a failed sign-in there, which may have been the old email's ("Wrong email
        address or password"), so the next sign-in tries the new email with the same password. The email Apply has
        now is refused: saved again, it would clear the failure of the email and password the site refused.

        The password is saved again first, then the row: a row saved with a password that would not save (a locked
        keychain, beside a Developer checkout's Tracker file) left the failure, and the retry was refused as the email
        Apply has now (round 10 of the review). A row that won't save puts the failure back, or the next sign-in would
        type the old email again."""
        account = self._listed(site)
        email = _email(email)
        if email.casefold() == account.login.casefold():
            raise Refused("That is the email Apply has now. Type the one you use on the site.", 400)
        put = self._listing()
        try:
            password = self._keychain.password(account.site)
            failed = self._keychain.failed(account.site)
            if password is not None:
                self._keychain.save(account.site, password)  # the one write of a password clears its failure
        except RuntimeError:
            raise Refused("Apply did not save the email. Unlock Keychain and try again.", 502) from None
        try:
            put(dataclasses.replace(account, login=email))
        except (OSError, RuntimeError):
            if failed:
                with suppress(RuntimeError):
                    self._keychain.mark_failed(account.site, password)
            raise Refused("Apply did not save the email. Try again.", 502) from None
        return f"Saved. Apply signs in to {account.company or account.site} with {email} from now on."

    def unready(self) -> str:
        """Why no run may start yet: no general job-site password, which every new account is made with
        (Accounts.new_password); "" once one is set. A keychain that can't be read stops no run: a sign-in that needs
        it says why."""
        try:
            return "" if self._keychain.password(CHOSEN) is not None else NO_GENERAL_YET
        except RuntimeError:
            return ""

    def choose(self, password: object) -> str:
        """Save Lisul's general job-site password, which every new account is made with. Accounts made before keep
        their own."""
        if not isinstance(password, str) or (why := broken_rule(password)):
            raise Refused(why if isinstance(password, str) else "Not a password.", 400)
        try:
            self._keychain.save(CHOSEN, password)
        except RuntimeError:
            raise Refused("Apply did not save the password. Unlock Keychain and try again.", 502) from None
        return "Saved. Apply uses this password for each new account. Accounts made before keep their own."

    def clear(self) -> str:
        """Unset Lisul's general job-site password (KAN-1172), so Start runs nothing until one is set again. Accounts
        made before keep their own. Its own call, not choose(""): an empty Save must stay a refusal, not a clear."""
        try:
            self._keychain.forget(CHOSEN)
        except RuntimeError:
            raise Refused("Apply did not clear the password. Unlock Keychain and try again.", 502) from None
        return "Cleared. Auto Apply starts no run until you set a new one. Accounts made before keep their own."

    def change(self, site: object, password: object) -> str:
        """Save the password Lisul uses now on the listed account at `site`: one he set on the site itself (a reset,
        a change), so Apply's next sign-in there uses it. Only a site in the Employer accounts list; any password the
        site took, so no RULE. Saving it clears the site's failed sign-in (keychain._put), so the new one is tried,
        in a run already going too. The password Apply has now is refused: saved again, it would clear the failure
        of a password the site refused, and the next sign-in would fail toward a lockout."""
        account = self._listed(site)
        if not isinstance(password, str) or not password:
            raise Refused("Type the password you use on that site.", 400)
        try:
            if password == self._keychain.password(account.site):
                raise Refused("That is the password Apply has now. Type the new one you set on the site.", 400)
            self._keychain.save(account.site, password)
        except RuntimeError:
            raise Refused("Apply did not save the password. Unlock Keychain and try again.", 502) from None
        return f"Saved. Apply signs in to {account.company or account.site} with this password from now on."

    def show(self, site: object) -> str:
        """The password of the listed account at `site`, for the window to show when Lisul presses Show password,
        or to write to the clipboard when he presses Copy password. Only a site in the Employer accounts list is
        read: the page cannot name any other secret."""
        return self._password(self._listed(site))

    def general(self) -> str:
        """Lisul's general job-site password, for the window to show in Job-Site Sign-Up when he
        presses it. Only the window's own page reaches the bridge (D36), as for Show password, and Lisul typed it."""
        try:
            password = self._keychain.password(CHOSEN)
        except RuntimeError:
            raise Refused("Apply could not read the password. Unlock Keychain and try again.", 502) from None
        if not password:
            raise Refused("No general job-site password is set yet.", 404)
        return password

    def open_sign_in(self, site: object) -> str:
        """Open the listed account's sign-in in Lisul's everyday Chrome (never over DevTools): the newest Posting
        of its site in the Tracker, whose page has Sign In in its header, else the site's home."""
        account = self._listed(site)

        def at_site(url: str) -> bool:  # a Posting on the site's own host, or on Workday's shared host for its tenant
            host = urlsplit(url).hostname or ""
            if host == account.site:
                return True
            if not host.endswith(".myworkdaysite.com"):
                return False
            return account_site((fill_engine.job_of(url) or {}).get("tenant") or "") == account.site

        postings = [url for url in map(str, (row.posting_url for row in self._rows())) if at_site(url)]
        try:
            self._everyday(postings[-1] if postings else f"https://{account.site}/")
        except FileNotFoundError:
            raise Refused(NO_CHROME, 404) from None
        return f"Opened {account.company or account.site} in your Chrome: press Sign In there, and paste the password."

    def _password(self, account: EmployerAccount) -> str:
        try:
            password = self._keychain.password(account.site)
        except RuntimeError:  # Keychain is locked, or Lisul denied it the key
            raise Refused("Apply could not read the password. Unlock Keychain and try again.", 502) from None
        if not password:
            raise Refused(f"Apply has no password for {account.site}. Apply made no password for it, "
                          "or it was made with Google.", 404)
        return password

    def _listed(self, site: object) -> EmployerAccount:
        account = account_at(self._accounts(), site)
        if account is None:
            raise Refused("Apply made no account there.", 404)
        return account

    def _listing(self) -> Callable[[EmployerAccount], None]:
        if self._put is None:
            raise Refused("This window can't change accounts.", 404)
        return self._put


def _email(value: object) -> str:
    email = value.strip() if isinstance(value, str) else ""
    if not EMAIL.fullmatch(email):
        raise Refused("Type an email address.", 400)
    return email


def _site_of(link: object) -> str:
    """The site an account for a job at `link` is at, as a run names it: a Workday job's tenant, under the one name
    its account is kept under (workday.site_of, tracker.account_site), else, in a Developer checkout, the link's host
    (a Claude fill sign-in page's, account_pages). The Student build signs in only on Workday (its other Fillers take
    no account), so it takes only a Workday job's link: one on a company's careers page that opens Workday was listed
    under the page's host, and the run at the tenant made a second account (round 10 of KAN-1005's review)."""
    parts = urlsplit(link.strip()) if isinstance(link, str) else None
    if parts is None or parts.scheme not in ("http", "https") or not parts.hostname:
        raise Refused("Paste a link to a job on that site.", 400)
    try:
        job = fill_engine.job_of(link.strip()) or {}
    except Exception:
        raise Refused("Apply could not read that link. Try again.", 502) from None
    if job.get("site") == "workday":
        return account_site(job["tenant"])
    if build.STUDENT:
        raise Refused("Auto Apply signs in only to Workday job sites. Open the job on Workday, and paste the link of "
                      "that page.", 400)
    return parts.hostname
