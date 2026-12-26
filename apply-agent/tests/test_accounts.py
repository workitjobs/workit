"""Accounts: a new account's password (Lisul's general job-site password, KAN-838; never a random one), and resetting the
password of an Employer account Lisul made himself, which Keychain has none for. With a fake Keychain and a fake
mailbox."""

from datetime import datetime, timedelta

import pytest
from fakes import FakeClock, FakeMailbox

from apply.accounts import MAIL_WAIT, RULE, Accounts, SignIns, broken_rule
from apply.keychain import CHOSEN, InMemoryKeychain
from apply.model import Handoff

SITE = "caci.wd1.myworkdayjobs.com"
EMAIL = "test.person@example.com"
NOW = datetime(2026, 10, 15, 9, 30)


def test_a_reset_password_is_in_keychain_before_the_site_is_asked_for_the_reset():
    keychain = InMemoryKeychain({CHOSEN: CHOSEN_PASSWORD})
    accounts = Accounts(keychain, FakeMailbox(), FakeClock(NOW), EMAIL, "CACI")

    password = accounts.reset_password(SITE)

    assert keychain.password(SITE) == password == CHOSEN_PASSWORD


def test_without_gmail_a_code_is_never_waited_for_and_the_handoff_needs_sign_in_saying_why():
    mailbox = FakeMailbox(set_up=False)
    accounts = Accounts(InMemoryKeychain(), mailbox, FakeClock(NOW), EMAIL, "CACI")

    with pytest.raises(Handoff) as handoff:
        accounts.code("from:(icims.com)", NOW)
    assert str(handoff.value) == ("Needs sign-in: Gmail isn't set up for Apply: no Gmail app password in Keychain, "
                                  "so the verification code can't be read.")
    assert mailbox.looks == 0


def test_without_gmail_no_password_is_reset_and_the_handoff_says_why():
    """Fault (round 10 of KAN-1005's review): Create Account's new password, which the site never took ("already
    exists"), kept when no reset could follow: the next Posting there typed it, and the site was marked failed."""
    keychain = InMemoryKeychain({CHOSEN: CHOSEN_PASSWORD})
    accounts = Accounts(keychain, FakeMailbox(set_up=False), FakeClock(NOW), EMAIL, "CACI")
    accounts.new_password(SITE)  # saved before Create Account was sent (workday._create_account)

    with pytest.raises(Handoff) as handoff:
        accounts.reset_password(SITE)
    assert str(handoff.value).startswith(
        f"{SITE} already has an account for {EMAIL}, and Keychain has no password for it. "
        "Apply resets its password through Gmail, but Gmail isn't set up"
    )
    assert keychain.password(SITE) is None


def test_a_code_that_never_comes_is_waited_for_about_10_minutes_once_then_needs_lisul():
    # American Express on Oracle (live): Apply asked for a new code after a wait. It never asks again now.
    mailbox = FakeMailbox()
    clock = FakeClock(NOW)
    accounts = Accounts(InMemoryKeychain(), mailbox, clock, EMAIL, "CACI")

    with pytest.raises(Handoff) as handoff:
        accounts.code("from:(icims.com)", NOW)

    assert str(handoff.value).startswith("Needs sign-in: Type the emailed code: no verification code from icims.com")
    assert clock.now() - NOW >= MAIL_WAIT >= timedelta(minutes=10)
    assert "came within about 10 minutes" in str(handoff.value)


def test_a_code_that_comes_after_minutes_is_still_read():
    # JPMorgan on Oracle (live): the mail took about 2.5 minutes, past the old 2-minute wait.
    mailbox = FakeMailbox()

    def mail_comes_late():
        if clock.now() - NOW >= timedelta(minutes=9, seconds=30):
            mailbox.deliver("from:(icims.com)", code="482913")

    clock = FakeClock(NOW, on_sleep=mail_comes_late)
    accounts = Accounts(InMemoryKeychain(), mailbox, clock, EMAIL, "CACI")

    assert accounts.code("from:(icims.com)", NOW) == "482913"


CHOSEN_PASSWORD = "Fake!Chosen7xQ"  # made up, and it keeps the rule


def test_a_new_account_gets_the_password_lisul_chose_saved_for_its_site():
    keychain = InMemoryKeychain({CHOSEN: CHOSEN_PASSWORD})
    accounts = Accounts(keychain, FakeMailbox(), FakeClock(NOW), EMAIL, "CACI")

    assert accounts.new_password(SITE) == CHOSEN_PASSWORD
    assert keychain.password(SITE) == CHOSEN_PASSWORD  # the site keeps its own copy


def test_a_password_chosen_later_is_only_for_later_accounts():
    keychain = InMemoryKeychain({CHOSEN: CHOSEN_PASSWORD})
    accounts = Accounts(keychain, FakeMailbox(), FakeClock(NOW), EMAIL, "CACI")
    accounts.new_password(SITE)

    keychain.save(CHOSEN, "Fake@Changed9yR")

    assert keychain.password(SITE) == CHOSEN_PASSWORD
    assert accounts.new_password("xcel.wd1.myworkdayjobs.com") == "Fake@Changed9yR"


def test_with_no_general_password_no_account_is_made_and_the_handoff_says_where_to_set_it():
    """Fault (2026-12-09, the user's call): with no general job-site password, each new account got a random one that
    only Apply knew."""
    keychain = InMemoryKeychain()
    accounts = Accounts(keychain, FakeMailbox(), FakeClock(NOW), EMAIL, "CACI")

    with pytest.raises(Handoff, match="no general job-site password to make it with. Set one in Auto Apply, under "
                                      "Job-Site Accounts"):  # Job-Site Sign-Up's place since 2026-12-22
        accounts.new_password(SITE)

    assert keychain.password(SITE) is None and keychain.password(CHOSEN) is None  # Apply never chooses for Lisul


@pytest.mark.parametrize("password", [
    "Short-1!a",               # under 12
    "Far-Too-Long-Password-1!",  # over 16
    "no-upper-case-1!",
    "NO-LOWER-CASE-1!",
    "No-Digits-Here!!",
    "NoSymbolAtAll123",
    "Has a space 1!Aa",
    "Bad-Symbol-1&Aaa",        # & is not one of ! @ # $ % *
    "Ünïcode-Letter1!",
])
def test_a_password_that_breaks_the_rule_says_the_rule(password):
    assert broken_rule(password) == f"Use {RULE}."


def test_a_password_that_keeps_the_rule_is_taken():
    assert broken_rule(CHOSEN_PASSWORD) is None
    assert broken_rule("Aa1!Aa1!Aa1!") is None  # 12, the shortest
    assert broken_rule("Aa1@Bb2#Cc3$Dd4%") is None  # 16, the longest


def test_a_refused_account_forgets_its_password_and_needs_lisul():
    keychain = InMemoryKeychain({CHOSEN: CHOSEN_PASSWORD})
    accounts = Accounts(keychain, FakeMailbox(), FakeClock(NOW), EMAIL, "CACI")
    accounts.new_password(SITE)

    handoff = accounts.refused(SITE, "Workday said: 'Password must not contain your email.'")

    assert keychain.password(SITE) is None and keychain.password(CHOSEN) == CHOSEN_PASSWORD
    assert str(handoff) == (f"{SITE} refused the new account (Workday said: 'Password must not contain your email.'). "
                            "If it refused the password, make the account on the page yourself with a password it "
                            "takes, then finish the form.")


def test_a_workday_tenants_own_host_and_its_shared_host_name_one_account():
    """Fault (2026-12-09): Workday serves a tenant at its own host and at the shared myworkdaysite.com. A run
    (workday.site_of) or `apply preflight` that named the two apart made a second account at a tenant that had one
    through the other host, or said it had no password there; or a run on the shared host that took no link Workday
    mailed to the tenant's own host, where the account was made, or a run on the own host that took a link to the
    shared host, which every tenant shares. The engine keeps its own name for its own state."""
    from apply import fill_engine, preflight, workday

    own = "https://kla.wd5.myworkdayjobs.com/en-US/Search/job/Milpitas/Intern_R1"
    shared = "https://wd5.myworkdaysite.com/recruiting/kla/Search/job/Milpitas/Intern_R1"

    assert {workday.site_of(own), workday.site_of(shared), preflight.site_of(shared)} == {"kla.wd5.myworkdayjobs.com"}
    assert fill_engine.job_of(shared)["tenant"] == "wd5.myworkdaysite.com/kla"  # the name its dropdown trees are under
    filler = workday.WorkdayFiller(Accounts(InMemoryKeychain(), FakeMailbox(), FakeClock(NOW), EMAIL, "KLA"))
    filler._url = shared
    assert filler._link_hosts() == ("wd5.myworkdaysite.com", "kla.wd5.myworkdayjobs.com", workday.WORKDAY)
    filler._url = own  # never the shared host, any tenant's: another company's newer link would win (round 16)
    assert filler._link_hosts() == ("kla.wd5.myworkdayjobs.com", workday.WORKDAY)


@pytest.mark.parametrize("student", [False, True])
def test_a_sign_in_handoff_tells_each_build_where_its_passwords_are(monkeypatch, student):
    """Fault: WorkIt Auto Apply telling a student to run `uv run keyring set`, or to fix a password in a Keychain item
    the app no longer keeps (KAN-1005), or a Developer checkout losing that command."""
    from apply import build

    monkeypatch.setattr(build, "STUDENT", student)
    keychain = InMemoryKeychain({SITE: "Fake!Pw7xQ-long"})
    accounts = Accounts(keychain, FakeMailbox(set_up=False), FakeClock(NOW), EMAIL, "CACI")

    failed = str(accounts.sign_in_failed(SITE, "the site said: wrong password"))
    with pytest.raises(Handoff) as reset:
        accounts.reset_password("other." + SITE)
    for said in (failed, str(reset.value)):
        assert ("keyring" in said or "Keychain (service" in said) is not student
    assert ("under Job-Site Accounts" in failed) is student


@pytest.mark.parametrize("error, tries, outcome", [
    ("Wrong email address or password. Please try again.", 1, "failed"),  # Workday's
    ("Incorrect email or password.", 1, "failed"),
    ("Invalid username or password", 1, "failed"),
    ("The email and password you entered didn't match our records.", 1, "failed"),
    ("Invalid credentials", 1, "failed"),
    ("Invalid password. Your account will be locked after 2 more attempts.", 1, "failed"),  # a warning, no lock
    # Round 4 of KAN-1005's review: each was read as a lock, so the wrong password was tried at every Posting.
    ("Incorrect password. Too many failed attempts will lock your account.", 1, "failed"),
    ("Invalid email or password. You have 2 attempts left before your account is locked.", 1, "failed"),
    ("The password you entered is incorrect. Please try again later.", 1, "failed"),
    ("Incorrect password. Your account will be locked out after 3 attempts.", 1, "failed"),
    ("Your account has been locked. Try again in 15 minutes.", 1, "kept"),
    ("Account locked: too many invalid password attempts.", 1, "kept"),  # maybe the student's own tries
    ("Your account has been locked after 5 incorrect password attempts.", 1, "kept"),
    ("Your account is locked. It will unlock in 30 minutes.", 1, "kept"),  # the warning words are in another sentence
    # Round 5 of KAN-1005's review: each was read as a warning, so a locked account was tried 3 times a run.
    ("Your account is locked and will unlock in 30 minutes", 1, "kept"),
    ("Your account is locked until 10:45 AM.", 1, "kept"),
    ("Your account has been locked until you reset your password.", 1, "kept"),
    ("Your account is locked. You have 0 attempts remaining.", 1, "kept"),
    ("You have 2 tries remaining before your account is locked.", 1, "again"),  # a warning, with no wrong password
    # Round 6 of KAN-1005's review: a warning's words after the lock's, or none left, read as a warning.
    ("Your account has been locked; 0 attempts remaining.", 1, "kept"),
    ("Account locked - 0 tries left", 1, "kept"),
    ("Your account is locked, please wait 15 minutes before your account unlocks", 1, "kept"),
    ("You have no attempts left; your account is locked.", 1, "kept"),
    ("Too many sign-in attempts. Please try again later.", 1, "kept"),
    ("", 1, "again"),  # its sign-in page came back: a slow page, a bot check
    ("", 2, "again"),
    ("", 3, "kept"),
    ("Something went wrong. Please try again.", 2, "again"),
    ("Something went wrong. Please try again.", 3, "kept"),
    ("Mot de passe incorrect", 3, "kept"),  # a language Apply doesn't read
])
def test_a_sign_in_page_that_came_back_is_read_by_its_words(error, tries, outcome):
    """Fault (round 3 of KAN-1005's review): every sign-in page that came back marked the site failed, a slow page or
    a lock too, so the right password was never tried again and the student had to sign in by hand for good."""
    keychain = InMemoryKeychain({SITE: "Right-Pw-1!q"})
    accounts = Accounts(keychain, FakeMailbox(), FakeClock(NOW), EMAIL, "CACI")
    for _ in range(tries - 1):  # the run's earlier refusals there
        assert accounts.sign_in_refused(SITE, error) is None
    refused = accounts.sign_in_refused(SITE, error)

    assert ("again" if refused is None else "failed" if keychain.failed(SITE) else "kept") == outcome
    if outcome == "kept":
        assert "Apply keeps it and tries it again in the next run" in str(refused)
    if outcome != "failed":  # the next run
        assert Accounts(keychain, FakeMailbox(), FakeClock(NOW), EMAIL, "CACI").password(SITE) == "Right-Pw-1!q"


@pytest.mark.parametrize("error, sent", [
    ("Correo electrónico o contraseña incorrectos.", 3),  # words Apply can't read
    ("Your account is locked. Try again in 15 minutes.", 1),
])
def test_a_runs_postings_share_its_tries_at_a_site_and_its_next_run_tries_again(error, sent):
    """Fault (round 4 of KAN-1005's review): each Application counted its own tries, so 4 Postings at a site whose
    words Apply can't read sent 12 sign-ins in one run, and a lock let the next Posting try at once."""
    keychain = InMemoryKeychain({SITE: "Old-Pw-1!q"})
    run = SignIns()
    tried = 0
    for _ in range(4):  # 4 Postings at the site, each its own Application
        accounts = Accounts(keychain, FakeMailbox(), FakeClock(NOW), EMAIL, "CACI", run=run)
        with pytest.raises(Handoff, match="Apply keeps it and tries it again in the next run"):
            while True:
                accounts.password(SITE)
                tried += 1
                if refused := accounts.sign_in_refused(SITE, error, by="Workday"):
                    raise refused

    assert tried == sent
    assert not keychain.failed(SITE)
    next_run = Accounts(keychain, FakeMailbox(), FakeClock(NOW), EMAIL, "CACI", run=SignIns())
    assert next_run.password(SITE) == "Old-Pw-1!q"


def test_a_change_made_while_the_old_password_is_on_its_way_is_never_marked_failed_by_its_answer():
    """Fault (round 7 of KAN-1005's review): Settings' Change cleared the mark, then the old password's "Wrong email
    address or password" marked the site with the new one saved, and Change refused that right password again."""
    keychain = InMemoryKeychain({SITE: "Old-Pw-1!q"})
    worker = Accounts(keychain, FakeMailbox(), FakeClock(NOW), EMAIL, "CACI")
    assert worker.password(SITE) == "Old-Pw-1!q"  # read, typed and sent
    keychain.save(SITE, "New-Pw-2!q")  # Settings' Change

    with pytest.raises(Handoff):
        raise worker.sign_in_refused(SITE, "Wrong email address or password.", by="Workday")
    assert not keychain.failed(SITE)
    assert Accounts(keychain, FakeMailbox(), FakeClock(NOW), EMAIL, "CACI").password(SITE) == "New-Pw-2!q"


def test_a_new_password_saved_during_a_run_is_tried_at_once_where_the_run_kept_the_old_one():
    """Fault (round 7 of KAN-1005's review): a run that kept a site (a lock) handed off there for the rest of the run,
    though the student had reset the password and saved the new one in Settings, as the Change promised."""
    keychain, run = InMemoryKeychain({SITE: "Old-Pw-1!q"}), SignIns()
    posting = lambda: Accounts(keychain, FakeMailbox(), FakeClock(NOW), EMAIL, "CACI", run=run)
    first = posting()
    first.password(SITE)
    assert first.sign_in_refused(SITE, "Your account has been locked.", by="Workday") is not None
    with pytest.raises(Handoff, match="tries it again in the next run"):
        posting().password(SITE)

    keychain.save(SITE, "New-Pw-2!q")  # Settings' Change, the run still going
    later = posting()
    assert later.password(SITE) == "New-Pw-2!q"
    assert later.sign_in_refused(SITE, "Something went wrong.") is None  # tries of its own, not the old one's
    assert later.sign_in_refused(SITE, "Something went wrong.") is None


def test_a_listed_account_is_signed_in_to_with_the_email_it_was_made_with():
    """Fault (round 4 of KAN-1005's review): Apply signed in with the profile's email, so after the student changed
    it the site said "Wrong email address or password" to the right password, which marked it failed for good."""
    from datetime import date

    from apply.tracker import EmployerAccount

    listed = [EmployerAccount("CACI", SITE, "old@school.edu", date(2026, 9, 1))]
    accounts = Accounts(InMemoryKeychain(), FakeMailbox(), FakeClock(NOW), EMAIL, "CACI", run=SignIns(lambda: listed))

    assert accounts.login_at(SITE) == "old@school.edu"
    assert accounts.login_at("acme.wd5.myworkdayjobs.com") == EMAIL  # no account there yet: a new one takes this
    # Round 5 of KAN-1005's review: a new account beside an old row. Its password is the one kept, so its email wins.
    listed.append(EmployerAccount("CACI", SITE, EMAIL, date(2026, 12, 1)))
    assert accounts.login_at(SITE) == EMAIL


def test_a_failed_password_is_never_tried_again_until_a_new_one_is_saved():
    """Fault (round 2 of KAN-1005's review): the Student build's next Start tried a failed password again, since its
    Tracker rows last one run, and a few Starts lock a Workday account; or a new password (Settings' Change, a reset,
    one saved by hand) was never tried."""
    keychain = InMemoryKeychain({SITE: "Old-Pw-1!q"})
    next_start = lambda: Accounts(keychain, FakeMailbox(), FakeClock(NOW), EMAIL, "CACI")  # a run's own list: empty
    next_start().sign_in_failed(SITE, "wrong password")

    with pytest.raises(Handoff, match="earlier sign-in with its saved password failed"):
        next_start().password(SITE)
    keychain.save(SITE, "New-Pw-2!q")  # changed in Settings
    assert next_start().password(SITE) == "New-Pw-2!q"
