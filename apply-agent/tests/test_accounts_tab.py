"""The Apply window's Accounts tab (KAN-591): each Employer account Apply made, with Show password, Copy password
and Open sign-in page, and the password Lisul chooses for every new account (KAN-838). Passwords are in Keychain (a
fake one here); one goes to the window only when he presses Show password or Copy password, and the window writes a
copied one to the clipboard itself (D35). Needs no browser."""

import json
import urllib.error
import urllib.request
from datetime import date
from types import SimpleNamespace

import pytest

from apply.accounts import RULE
from apply.accounts_tab import AccountsTab
from apply.chrome_finder import NO_CHROME
from apply.dashboard import Dashboard, NoFrames
from apply.keychain import CHOSEN, InMemoryKeychain
from apply.tracker import EmployerAccount

ASML = EmployerAccount("ASML", "asml.wd3.myworkdayjobs.com", "lisul@example.com", date(2026, 11, 2))
KLA = EmployerAccount("KLA", "kla.wd5.myworkdayjobs.com", "lisul@example.com", date(2026, 11, 3))
PASSWORD = "Fake-Keychain-Pw-7x!Q"  # a made-up password in a fake Keychain: never a real one


def call(board, path, body=None, token=None, origin=None):
    """(status, JSON reply) of one request to the window's server, as the page sends it."""
    headers = {"X-Apply-Token": board.token if token is None else token}
    if origin:
        headers["Origin"] = origin
    data = None if body is None else json.dumps(body).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(board.url + path, data, headers)) as reply:
            return reply.status, reply.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


def window(tab):
    return Dashboard(0, NoFrames(), accounts=tab)


def test_the_tab_lists_every_employer_account_apply_made():
    tab = AccountsTab(lambda: [ASML, KLA], InMemoryKeychain({ASML.site: PASSWORD}))
    with window(tab) as board:
        status, body = call(board, "/accounts")

    assert status == 200
    assert [(a["company"], a["site"], a["login"], a["created"]) for a in json.loads(body)["accounts"]] == [
        ("KLA", "kla.wd5.myworkdayjobs.com", "lisul@example.com", "2026-11-03"),
        ("ASML", "asml.wd3.myworkdayjobs.com", "lisul@example.com", "2026-11-02"),
    ]  # newest first
    assert PASSWORD not in body


def test_the_view_says_whether_lisul_chose_a_password_and_gives_the_rule_never_the_password():
    for keychain, chosen in ((InMemoryKeychain(), False), (InMemoryKeychain({CHOSEN: "Fake!Chosen7xQ"}), True)):
        with window(AccountsTab(lambda: [ASML], keychain)) as board:
            _, body = call(board, "/accounts")
        view = json.loads(body)
        assert (view["chosen"], view["rule"]) == (chosen, RULE)
        assert "Fake!Chosen7xQ" not in body


def test_only_the_window_may_list_them():
    tab = AccountsTab(lambda: [ASML], InMemoryKeychain())
    with window(tab) as board:
        assert call(board, "/accounts", token="guessed")[0] == 403
        assert call(board, "/accounts", origin="https://evil.example")[0] == 403


def test_copy_password_is_the_windows_own_clipboard_write_of_the_shown_password():
    # D35: no clipboard code in Apply. The page asks for the password as Show password does, and writes it with
    # navigator.clipboard, as the window's other copy buttons do; no route copies, and nothing clears it later.
    tab = AccountsTab(lambda: [ASML], InMemoryKeychain({ASML.site: PASSWORD}))
    with window(tab) as board:
        page = board.page()
        status, body = call(board, "/accounts/copy", {"site": ASML.site})

    assert "navigator.clipboard.write([new ClipboardItem(" in page  # started inside the click, as WebKit needs
    assert "post('/accounts/show', {site: account.site})" in page
    assert status == 404 and PASSWORD not in body


ASML_POSTING = "https://asml.wd3.myworkdayjobs.com/en-US/ASMLExternal/job/US-Wilton/Intern_R12345"
KLA_POSTING = "https://wd5.myworkdaysite.com/recruiting/kla/Search/job/Milpitas/Intern_R1"


def opening(rows):
    opened = []
    tab = AccountsTab(lambda: [ASML, KLA], InMemoryKeychain(), rows=lambda: rows, everyday=opened.append)
    return tab, opened


def test_open_sign_in_page_opens_the_accounts_posting_in_lisuls_own_chrome():
    # Workday's job page has Sign In in its header; the tenant alone names no site path. KLA's Posting is on Workday's
    # shared host, which names the tenant in its path (tracker.account_site).
    rows = [SimpleNamespace(posting_url="https://boards.greenhouse.io/stripe/jobs/1"),
            SimpleNamespace(posting_url=KLA_POSTING), SimpleNamespace(posting_url=ASML_POSTING)]
    tab, opened = opening(rows)
    with window(tab) as board:
        status, body = call(board, "/accounts/open", {"site": ASML.site})
        call(board, "/accounts/open", {"site": KLA.site})

    assert status == 200
    assert "your Chrome" in json.loads(body)["message"]
    assert opened == [ASML_POSTING, KLA_POSTING]


def test_an_account_with_no_posting_in_the_tracker_opens_its_site():
    tab, opened = opening([])
    with window(tab) as board:
        call(board, "/accounts/open", {"site": KLA.site})

    assert opened == ["https://kla.wd5.myworkdayjobs.com/"]


def test_only_the_window_may_open_a_sign_in_page_and_only_for_a_listed_account():
    tab, opened = opening([SimpleNamespace(posting_url=ASML_POSTING)])
    with window(tab) as board:
        assert call(board, "/accounts/open", {"site": ASML.site}, token="guessed")[0] == 403
        assert call(board, "/accounts/open", {"site": ASML.site}, origin="https://evil.example")[0] == 403
        assert call(board, "/accounts/open", {"site": "evil.example"})[0] == 404

    assert opened == []


def test_open_sign_in_page_with_no_chrome_says_how_to_get_it():
    def no_chrome(url):
        raise FileNotFoundError(NO_CHROME)

    tab = AccountsTab(lambda: [ASML], InMemoryKeychain(), everyday=no_chrome)
    with window(tab) as board:
        status, body = call(board, "/accounts/open", {"site": ASML.site})

    assert (status, json.loads(body)) == (404, {"error": NO_CHROME})


def showing(passwords=None):
    """A tab over a fake Keychain that holds ASML's password."""
    return AccountsTab(lambda: [ASML], InMemoryKeychain({ASML.site: PASSWORD} if passwords is None else passwords))


def test_show_password_sends_the_listed_accounts_password_to_the_window_and_prints_none(capsys):
    with window(showing()) as board:
        page = board.page()
        status, body = call(board, "/accounts/show", {"site": ASML.site})

    assert (status, json.loads(body)) == (200, {"password": PASSWORD})
    printed = capsys.readouterr()
    for kept in (page, printed.out, printed.err):  # in no page until pressed, and in no printed line
        assert PASSWORD not in kept


@pytest.mark.parametrize("token, origin", [("guessed", None), (None, "https://evil.example")])
def test_only_the_window_may_show_a_password(token, origin):
    with window(showing()) as board:
        status, body = call(board, "/accounts/show", {"site": ASML.site}, token=token, origin=origin)

    assert status == 403 and PASSWORD not in body


def test_a_site_apply_did_not_list_is_never_shown():
    with window(showing({ASML.site: PASSWORD, "evil.wd1.myworkdayjobs.com": PASSWORD, CHOSEN: PASSWORD})) as board:
        for site in ("evil.wd1.myworkdayjobs.com", CHOSEN):
            status, body = call(board, "/accounts/show", {"site": site})
            assert status == 404 and PASSWORD not in body


def test_an_account_keychain_has_no_password_for_says_so():
    with window(showing(passwords={})) as board:
        status, body = call(board, "/accounts/show", {"site": ASML.site})

    assert status == 404
    assert "Apply has no password" in json.loads(body)["error"]


def test_the_password_lisul_chooses_is_saved_for_new_accounts_and_never_printed(capsys):
    keychain = InMemoryKeychain()
    with window(AccountsTab(lambda: [ASML], keychain)) as board:
        status, body = call(board, "/accounts/password", {"password": "Fake!Chosen7xQ"})
        assert json.loads(call(board, "/accounts")[1])["chosen"] is True

    assert status == 200 and "Apply uses this password for each new account" in json.loads(body)["message"]
    assert keychain.password(CHOSEN) == "Fake!Chosen7xQ"
    printed = capsys.readouterr()
    assert "Fake!Chosen7xQ" not in printed.out + printed.err + body


def test_changing_the_chosen_password_keeps_each_accounts_own():
    keychain = InMemoryKeychain({CHOSEN: "Fake!Chosen7xQ", ASML.site: "Fake!Chosen7xQ"})
    with window(AccountsTab(lambda: [ASML], keychain)) as board:
        assert call(board, "/accounts/password", {"password": "Fake@Changed9yR"})[0] == 200

    assert keychain.password(CHOSEN) == "Fake@Changed9yR" and keychain.password(ASML.site) == "Fake!Chosen7xQ"


def test_clearing_the_chosen_password_keeps_each_accounts_own_and_stops_the_next_run():
    keychain = InMemoryKeychain({CHOSEN: "Fake!Chosen7xQ", ASML.site: "Fake!Chosen7xQ"})
    tab = AccountsTab(lambda: [ASML], keychain)

    assert "Cleared" in tab.clear()
    assert keychain.password(CHOSEN) is None and keychain.password(ASML.site) == "Fake!Chosen7xQ"
    assert tab.view()["chosen"] is False and tab.unready()


@pytest.mark.parametrize("password", ["short1!A", "no-dash-allowed-1A", 12345678901234, ""])  # "": never a clear
def test_a_chosen_password_that_breaks_the_rule_is_refused_and_not_saved(password):
    keychain = InMemoryKeychain()
    with window(AccountsTab(lambda: [ASML], keychain)) as board:
        status, body = call(board, "/accounts/password", {"password": password})

    assert status == 400 and keychain.password(CHOSEN) is None
    assert json.loads(body)["error"] in (f"Use {RULE}.", "Not a password.")


@pytest.mark.parametrize("token, origin", [("guessed", None), (None, "https://evil.example")])
def test_only_the_window_may_choose_the_password(token, origin):
    keychain = InMemoryKeychain()
    with window(AccountsTab(lambda: [ASML], keychain)) as board:
        status, _ = call(board, "/accounts/password", {"password": "Fake!Chosen7xQ"}, token=token, origin=origin)

    assert status == 403 and keychain.password(CHOSEN) is None


# WorkIt Auto Apply's Job-Site Accounts tab (KAN-1005): the same tab through the window's bridge, since the
# app's page has no port. In the app the passwords are in the secrets file, so this is the student's one way to see
# one, or to put in one they changed on the site.


def bridge(tab):
    from apply.app_window import Bridge

    return Bridge(Dashboard(0, NoFrames(), serve=False), SimpleNamespace(), name=lambda link: {}, accounts=tab)


def test_a_password_lisul_changed_on_the_site_is_saved_for_that_listed_account_only_and_never_printed(capsys):
    """Fault: Change saving under a site the list doesn't name (any secret's name: the chosen one, another service's
    item), saving an empty password, or holding a site's own password to the rule for new accounts."""
    keychain = InMemoryKeychain({ASML.site: PASSWORD})
    app = bridge(AccountsTab(lambda: [ASML], keychain))

    said = app.change_password(ASML.site, "site's own pw")  # the site took it: no rule of Apply's
    assert "from now on" in said["said"] and keychain.password(ASML.site) == "site's own pw"
    for site, password in (("evil.wd1.myworkdayjobs.com", "Fake!Other7xQ"), (CHOSEN, "Fake!Other7xQ"), (ASML.site, ""),
                           (ASML.site, None)):
        assert "error" in app.change_password(site, password)
    assert keychain.password("evil.wd1.myworkdayjobs.com") is None and keychain.password(CHOSEN) is None
    assert keychain.password(ASML.site) == "site's own pw"
    printed = capsys.readouterr()
    assert "site's own pw" not in printed.out + printed.err


def test_change_refuses_the_password_apply_has_now_and_a_new_one_clears_the_failure():
    """Fault: Change taking the password the site refused, which cleared the site's failed sign-in, so the next sign-in
    failed again toward a lockout; or a new password that left the site failed, never tried."""
    keychain = InMemoryKeychain({ASML.site: PASSWORD})
    keychain.mark_failed(ASML.site)
    app = bridge(AccountsTab(lambda: [ASML], keychain))

    assert "the password Apply has now" in app.change_password(ASML.site, PASSWORD)["error"]
    assert keychain.failed(ASML.site)
    assert "said" in app.change_password(ASML.site, "Reset-On-Site-3!")
    assert not keychain.failed(ASML.site) and keychain.password(ASML.site) == "Reset-On-Site-3!"


def test_the_windows_bridge_gives_the_tabs_view_password_and_refusals():
    """Fault: the bridge's calls not reaching the tab (a list with the passwords in it, a password for a site the list
    doesn't name, a rule the chosen password skips, the general password not given or given while unset), or a
    refusal that breaks the call instead of saying why."""
    keychain = InMemoryKeychain({ASML.site: PASSWORD, "evil.wd1.myworkdayjobs.com": PASSWORD})
    app = bridge(AccountsTab(lambda: [ASML], keychain))

    view = app.accounts()
    assert [a["site"] for a in view["accounts"]] == [ASML.site] and PASSWORD not in json.dumps(view)
    assert app.account_password(ASML.site) == {"password": PASSWORD}
    assert PASSWORD not in json.dumps(app.account_password("evil.wd1.myworkdayjobs.com"))
    assert app.choose_password("short1!A") == {"error": f"Use {RULE}."} and keychain.password(CHOSEN) is None
    assert app.general_password() == {"error": "No general job-site password is set yet."}
    assert "said" in app.choose_password("Fake!Chosen7xQ")
    assert app.general_password() == {"password": "Fake!Chosen7xQ"}
    assert "Cleared" in app.clear_password()["said"] and keychain.password(CHOSEN) is None
    assert "error" in bridge(None).accounts()  # a window given no accounts shows none


def test_an_account_lisul_has_is_added_from_a_job_link_and_signed_in_to_with_its_own_email(tmp_path):
    """Fault (KAN-1005): Add keyed by the link's host, not the Workday tenant a run signs in to (a myworkdaysite.com
    link names the tenant in its path), its row kept only in memory (put_employer_account not one of the Tracker
    file's writes), or its password not saved: a run then made a second account there with the profile's email. A
    listed site, by either of its Workday hosts (2026-12-09), a bad link or email, or no password is refused, and saves
    nothing."""
    from apply.accounts import Accounts, SignIns
    from apply.tracker import FileTracker

    keychain = InMemoryKeychain()
    tracker = FileTracker(tmp_path / "tracker.json")
    app = bridge(AccountsTab(tracker.employer_accounts, keychain, put=tracker.put_employer_account))
    link = "https://wd5.myworkdaysite.com/recruiting/kla/KLA_Careers/job/Milpitas/Engineer_R123"

    assert "other@example.com" in app.add_account(link, " other@example.com ", PASSWORD)["said"]

    run = SignIns(FileTracker(tmp_path / "tracker.json").employer_accounts)  # another process's read of the file
    accounts = Accounts(keychain, None, None, "lisul@example.com", run=run)
    assert accounts.login_at(KLA.site) == "other@example.com" and accounts.password(KLA.site) == PASSWORD
    acme = "https://acme.wd1.myworkdayjobs.com/en-US/Careers/job/Austin/Engineer_R1"
    own_host = "https://kla.wd5.myworkdayjobs.com/en-US/KLA_Careers/job/Milpitas/Engineer_R123"  # the same tenant
    for args in ((link, "new@example.com", "Fake-Other-Pw-1!"), (own_host, "new@example.com", "Fake-Other-Pw-1!"),
                 ("acme.wd1.myworkdayjobs.com", "a@b.co", "pw"),
                 (acme, "not an email", "pw"), (acme, "a@b.co", "")):
        assert "error" in app.add_account(*args)
    assert [a.login for a in tracker.employer_accounts()] == ["other@example.com"]
    assert keychain.password(KLA.site) == PASSWORD and keychain.password("acme.wd1.myworkdayjobs.com") is None


def test_a_changed_email_is_listed_and_clears_the_failed_sign_in_it_may_have_caused():
    """Fault (KAN-1005): Change email not kept where the Student build lists its accounts (KeychainTracker, in the
    secrets file), the site's failed sign-in left in place (the site said "Wrong email address or password" to the old
    email, and every Posting there handed off), or the email Apply has now taken again, which cleared the failure of
    the email and password the site refused."""
    from apply.tracker import KeychainTracker

    keychain = InMemoryKeychain({ASML.site: PASSWORD})
    listed = KeychainTracker(keychain)
    listed.add_employer_account(ASML)
    keychain.mark_failed(ASML.site)
    app = bridge(AccountsTab(listed.employer_accounts, keychain, put=listed.put_employer_account))

    assert "the email Apply has now" in app.change_email(ASML.site, " Lisul@Example.com")["error"]
    assert keychain.failed(ASML.site)
    assert "said" in app.change_email(ASML.site, "lisul.old@example.com")
    assert [a.login for a in listed.employer_accounts()] == ["lisul.old@example.com"]
    assert not keychain.failed(ASML.site) and keychain.password(ASML.site) == PASSWORD


def test_new_accounts_are_made_with_the_email_lisul_chose_and_listed_with_it():
    """Fault (KAN-1005): a new account made with the profile's email whatever Settings says, or the chosen email read
    again after it was typed, so a change in Settings during a sign-up listed the account under an email it was not
    made with. "" goes back to the profile's email; a bad one is refused."""
    from datetime import datetime

    from apply.accounts import Accounts
    from apply.keychain import NEW_EMAIL

    keychain, made = InMemoryKeychain(), []
    app = bridge(AccountsTab(list, keychain))
    clock = SimpleNamespace(now=lambda: datetime(2026, 12, 8))

    assert "error" in app.choose_email("jobs at example.com")
    assert "jobs@example.com" in app.choose_email("jobs@example.com")["said"]
    assert app.accounts()["email"] == "jobs@example.com"
    accounts = Accounts(keychain, None, clock, "lisul@example.com", "Acme", made.append)
    assert accounts.login == "jobs@example.com"  # what Create Account types (workday._create_account)
    app.choose_email("other@example.com")
    accounts.created("acme.wd1.myworkdayjobs.com")
    assert made[0].login == "jobs@example.com"
    assert "profile's email" in app.choose_email("")["said"] and keychain.password(NEW_EMAIL) is None
    assert Accounts(keychain, None, clock, "lisul@example.com").login == "lisul@example.com"


def test_a_late_wrong_password_answer_to_the_old_email_never_marks_the_email_changed_since():
    """Fault (round 10 of KAN-1005's review): a sign-in typed the old email, Settings' Change email saved the right one
    while it was on its way, and the site's "Wrong email address or password" then marked the site failed under the
    new email. Change email and Change password both refused the right values, so nothing in the app could fix it."""
    from apply.accounts import Accounts, SignIns
    from apply.tracker import InMemoryTracker

    keychain, listed = InMemoryKeychain({ASML.site: PASSWORD}), InMemoryTracker()
    listed.add_employer_account(ASML)
    app = bridge(AccountsTab(listed.employer_accounts, keychain, put=listed.put_employer_account))
    run = SignIns(listed.employer_accounts)
    posting = Accounts(keychain, None, None, "lisul@example.com", run=run)

    assert posting.password(ASML.site) == PASSWORD and posting.login_at(ASML.site) == "lisul@example.com"
    assert "said" in app.change_email(ASML.site, "lisul.old@example.com")  # while that sign-in is on its way
    posting.sign_in_refused(ASML.site, "Wrong email address or password.", by="Workday")

    assert not keychain.failed(ASML.site)
    after = Accounts(keychain, None, None, "lisul@example.com", run=run)
    assert after.password(ASML.site) == PASSWORD and after.login_at(ASML.site) == "lisul.old@example.com"


def test_the_student_build_adds_only_a_workday_account(monkeypatch):
    """Fault (round 10 of KAN-1005's review): the Student build signs in only on Workday, yet Add took any link and
    said "Apply signs in to" its host: a careers page that opens Workday was listed under the page's host, and the
    run at the Workday tenant made a second account. A Developer checkout keeps the host (Claude fill's sign-ins)."""
    from apply import build

    greenhouse, keychain = "https://job-boards.greenhouse.io/acme/jobs/4001", InMemoryKeychain()
    app = bridge(AccountsTab(list, keychain, put=lambda account: None))
    monkeypatch.setattr(build, "STUDENT", True)

    assert "only to Workday" in app.add_account(greenhouse, "me@example.com", PASSWORD)["error"]
    assert keychain.password("job-boards.greenhouse.io") is None
    assert "said" in app.add_account("https://acme.wd1.myworkdayjobs.com/en-US/Careers/job/X_R1", "me@example.com",
                                     PASSWORD)
    monkeypatch.setattr(build, "STUDENT", False)
    assert "job-boards.greenhouse.io" in app.add_account(greenhouse, "me@example.com", PASSWORD)["said"]


def test_settings_and_a_run_never_lose_each_others_account_rows():
    """Fault (round 10 of KAN-1005's review): each KeychainTracker locked only itself, and Settings and each run have
    their own. Settings' Change email read the list to write its row, a Worker listed its new account, and Settings
    wrote back the list it had read: the new account was gone, and its password could no longer be shown."""
    import threading

    from apply.tracker import ACCOUNT_LIST, KeychainTracker

    keychain = InMemoryKeychain({ASML.site: PASSWORD})
    settings, run = KeychainTracker(keychain), KeychainTracker(keychain)
    settings.add_employer_account(ASML)
    reading, listed = threading.Event(), threading.Event()
    read = keychain.password

    def password(name):  # Settings' read of the list waits a little for the run's new account
        found = read(name)
        if name == ACCOUNT_LIST and threading.current_thread().name == "settings":
            reading.set()
            listed.wait(0.5)  # a fixed time: with one lock, the run's add waits for this write instead
        return found

    keychain.password = password
    changed = EmployerAccount(ASML.company, ASML.site, "lisul.old@example.com", ASML.created)  # Change email's write
    change = threading.Thread(target=settings.put_employer_account, args=(changed,), name="settings")
    change.start()
    reading.wait(2)
    run.add_employer_account(KLA)
    listed.set()
    change.join()

    assert [(a.site, a.login) for a in run.employer_accounts()] == [(ASML.site, "lisul.old@example.com"),
                                                                    (KLA.site, KLA.login)]


def test_a_settings_write_that_fails_leaves_the_account_as_it_was():
    """Fault (round 10 of KAN-1005's review): Change email saved the row, then the password save that clears the
    failure failed (a locked keychain beside a Developer checkout's Tracker file): the failure stayed, and the retry
    was refused as the email Apply has now. A row that won't save after the password did must put the failure back,
    or the next sign-in types the old email again. And Add whose undo fails too broke the bridge's call."""
    from apply.tracker import InMemoryTracker

    class Locked(InMemoryKeychain):
        locked = False

        def save(self, site, password):
            if self.locked:
                raise RuntimeError("Keychain is locked")
            super().save(site, password)

        def forget(self, site):  # only Add's undo forgets here
            raise RuntimeError("Keychain is locked")

    def unsaved(account):
        raise OSError("disk full")

    keychain, listed = Locked({ASML.site: PASSWORD}), InMemoryTracker()
    listed.add_employer_account(ASML)
    keychain.mark_failed(ASML.site)
    app = bridge(AccountsTab(listed.employer_accounts, keychain, put=listed.put_employer_account))
    keychain.locked = True
    assert "Unlock Keychain" in app.change_email(ASML.site, "lisul.old@example.com")["error"]
    assert listed.employer_accounts() == [ASML] and keychain.failed(ASML.site)
    keychain.locked = False
    assert "said" in app.change_email(ASML.site, "lisul.old@example.com")  # the retry goes through

    keychain.mark_failed(ASML.site)
    stuck = bridge(AccountsTab(listed.employer_accounts, keychain, put=unsaved))
    assert "error" in stuck.change_email(ASML.site, "lisul@example.com")
    assert keychain.failed(ASML.site) and keychain.password(ASML.site) == PASSWORD
    assert "error" in stuck.add_account("https://acme.wd1.myworkdayjobs.com/en-US/Careers/job/X_R1", "a@b.co", "pw")
