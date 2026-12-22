"""Contract tests every Keychain must pass: the in-memory one tests use, the secrets file (keychain.Secrets, KAN-1005)
with its key in a fake keyring backend, and a developer's own items (SystemKeychain) over that fake backend. The
secrets file's own faults follow. With APPLY_TEST_KEYCHAIN=1 the secrets file's key also goes in the real keychain
(macOS Keychain, Windows Credential Manager, Linux's Secret Service), under a file in the test's temp folder, and the test removes it: never
the data folder's key. keyring's macOS backend ignores a keychain file, so this is the login keychain."""

import os
import subprocess
import sys
import threading
from datetime import date, datetime
from types import SimpleNamespace

import keyring
import pytest
from keyring.backend import get_all_keyring
from keyring.backends import chainer, fail, null
from keyring.errors import KeyringLocked, PasswordDeleteError, PasswordSetError

from apply import build
from apply.keychain import (
    CHOSEN,
    EMPLOYER_ACCOUNTS,
    FAILED_SIGN_INS,
    KEY,
    InMemoryKeychain,
    LinuxKeyring,
    Secrets,
    SecretsFile,
    SystemKeychain,
)
from apply.tracker import ACCOUNT_LIST, EmployerAccount, KeychainTracker

SITES = ["acme.wd5.myworkdayjobs.com", "other.wd1.myworkdayjobs.com", "never.wd1.myworkdayjobs.com"]


class FakeBackend:
    """A keyring backend in a dict that acts as macOS's and Windows' do: removing no item raises. `limit` refuses an
    item longer than Credential Manager's 2,560 bytes; `locked` refuses everything, as a locked keychain does."""

    def __init__(self, limit: int | None = None):
        self.items = {}
        self.limit = limit
        self.locked = False

    def _check(self):
        if self.locked:
            raise KeyringLocked("Can't get password from keychain: (-25308, 'User interaction is not allowed.')")

    def get_password(self, service, username):
        self._check()
        return self.items.get((service, username))

    def set_password(self, service, username, password):
        self._check()
        if self.limit is not None and len(password.encode("utf-16-le")) > self.limit:
            raise PasswordSetError("the credential is too large")
        self.items[(service, username)] = password

    def delete_password(self, service, username):
        self._check()
        if self.items.pop((service, username), None) is None:
            raise PasswordDeleteError(service)


def _system_backend():
    """The system's own keyring backend: the best one keyring finds, never a chain, the null or the fail one; on
    Linux the one the app uses."""
    if sys.platform == "linux":
        return LinuxKeyring()
    found = [k for k in get_all_keyring() if not isinstance(k, chainer.ChainerBackend | null.Keyring | fail.Keyring)]
    return max(found, key=lambda k: k.priority) if found else pytest.skip("no system keychain here")


@pytest.fixture(params=["memory", "keyring", "file", "system"])
def keychain(request, tmp_path):
    if request.param == "memory":
        yield InMemoryKeychain()
        return
    if request.param == "keyring":
        yield SystemKeychain("apply-ats-test", backend=FakeBackend())
        return
    if request.param == "file":
        yield Secrets("apply-ats-test", SecretsFile(tmp_path / "secrets.bin", FakeBackend()))
        return
    if not os.environ.get("APPLY_TEST_KEYCHAIN"):
        pytest.skip("set APPLY_TEST_KEYCHAIN=1 to keep the secrets file's key in the system's keychain")
    file = SecretsFile(tmp_path / "secrets.bin", _system_backend())
    try:
        yield Secrets("apply-ats-test", file)
    finally:
        file.remove()


def test_a_site_with_no_password_has_none(keychain):
    assert keychain.password("acme.wd5.myworkdayjobs.com") is None


def test_a_saved_password_is_read_back_by_site(keychain):
    keychain.save("acme.wd5.myworkdayjobs.com", "Pa55-word!")
    keychain.save("other.wd1.myworkdayjobs.com", "Different#9")

    assert keychain.password("acme.wd5.myworkdayjobs.com") == "Pa55-word!"
    assert keychain.password("other.wd1.myworkdayjobs.com") == "Different#9"


def test_saving_again_replaces_the_password(keychain):
    keychain.save("acme.wd5.myworkdayjobs.com", "first-One1!")
    keychain.save("acme.wd5.myworkdayjobs.com", "second-Two2!")

    assert keychain.password("acme.wd5.myworkdayjobs.com") == "second-Two2!"


def test_a_forgotten_password_is_gone_and_others_stay(keychain):
    keychain.save("acme.wd5.myworkdayjobs.com", "Pa55-word!")
    keychain.save("other.wd1.myworkdayjobs.com", "Different#9")

    keychain.forget("acme.wd5.myworkdayjobs.com")
    keychain.forget("never.wd1.myworkdayjobs.com")  # no password there: nothing to remove

    assert keychain.password("acme.wd5.myworkdayjobs.com") is None
    assert keychain.password("other.wd1.myworkdayjobs.com") == "Different#9"


def test_passwords_with_shell_characters_survive(keychain):
    password = "a'b\"c $d `e` \\f;g|h&i"
    keychain.save("acme.wd5.myworkdayjobs.com", password)

    assert keychain.password("acme.wd5.myworkdayjobs.com") == password


@pytest.mark.parametrize("make", [lambda tmp_path: SystemKeychain(EMPLOYER_ACCOUNTS, backend=null.Keyring()),
                                  lambda tmp_path: Secrets(file=SecretsFile(tmp_path / "secrets.bin", null.Keyring()))])
def test_a_save_that_a_backend_does_not_keep_fails(make, tmp_path):
    # A new account's password must be kept before its form is sent; keyring's null backend drops a save silently,
    # and a secrets file whose key was dropped would never open again.
    with pytest.raises(RuntimeError, match="did not keep"):
        make(tmp_path).save("acme.wd5.myworkdayjobs.com", "Fake-Pw-1!q")


@pytest.mark.parametrize("use", [lambda k: k.password("acme.wd5.myworkdayjobs.com"),
                                 lambda k: k.save("acme.wd5.myworkdayjobs.com", "Fake-Pw-1!q"),
                                 lambda k: k.forget("acme.wd5.myworkdayjobs.com")])
@pytest.mark.parametrize("kind", ["keyring", "file"])
def test_a_locked_keychain_is_a_runtime_error_with_no_password_in_it(use, kind, tmp_path):
    # Callers (the Accounts tab's Copy password, say) catch RuntimeError, never keyring's own errors.
    from apply import keychain as kept

    backend = FakeBackend()
    keychain = (SystemKeychain(EMPLOYER_ACCOUNTS, backend=backend) if kind == "keyring"
                else Secrets(file=SecretsFile(tmp_path / "secrets.bin", backend)))
    keychain.save("acme.wd5.myworkdayjobs.com", "Kept-Pw-2!q")
    kept._LOADED.clear()  # a new launch: the file loads again, so it needs the key
    backend.locked = True

    with pytest.raises(RuntimeError) as refused:
        use(keychain)

    assert "acme.wd5.myworkdayjobs.com" in str(refused.value)
    assert "Fake-Pw-1!q" not in str(refused.value) and "Kept-Pw-2!q" not in str(refused.value)


def test_the_keychain_holds_one_key_whatever_the_file_holds(tmp_path):
    """Fault: a secret saved as a keychain item of its own. macOS asked about each item once the app's signer changed,
    and Credential Manager (2,560 bytes an item) refused the 18th account's list (windows_desktop.md, P11)."""
    backend = FakeBackend(limit=2_560)
    file = SecretsFile(tmp_path / "secrets.bin", backend)
    secrets = Secrets(file=file)
    tracker = KeychainTracker(secrets)
    sites = [f"tenant{n}.wd5.myworkdayjobs.com" for n in range(100)]
    for n, site in enumerate(sites):
        secrets.save(site, f"Pass-{n}-word!")
        tracker.add_employer_account(EmployerAccount("Acme", site, "test.person@example.com", date(2026, 12, 7)))
    Secrets("apply-workit", file).save("https://auth.example", "refresh-token-1")

    assert list(backend.items) == [(KEY, str(tmp_path / "secrets.bin"))]
    assert [secrets.password(site) for site in sites] == [f"Pass-{n}-word!" for n in range(100)]
    assert [a.site for a in tracker.employer_accounts()] == sites and secrets.password(ACCOUNT_LIST)
    assert Secrets("apply-workit", file).password("https://auth.example") == "refresh-token-1"
    assert b"Pass-7-word!" not in (tmp_path / "secrets.bin").read_bytes()  # encrypted on disk


@pytest.mark.skipif(os.name == "nt", reason="Windows has no such modes")
def test_the_secrets_file_is_this_users_alone(tmp_path):
    """Fault (found on the Linux guests, 2026-12-22): the file was readable by every user of the computer."""
    path = tmp_path / "secrets.bin"
    (tmp_path / "secrets.part").touch(mode=0o644)  # a crash's
    Secrets(file=SecretsFile(path, FakeBackend())).save("acme.com", "one")
    assert path.stat().st_mode & 0o777 == 0o600


def test_two_workers_saving_at_once_lose_no_password(tmp_path):
    """Fault: a read-modify-write of the file with no lock: a Worker's save wrote over another's, and an account's
    password was lost after its site made the account."""
    secrets = Secrets(file=SecretsFile(tmp_path / "secrets.bin", FakeBackend()))
    sites = [f"t{w}-{n}.wd1.myworkdayjobs.com" for w in range(6) for n in range(5)]

    def save(worker):
        for site in sites[worker * 5:worker * 5 + 5]:
            secrets.save(site, site.upper())

    workers = [threading.Thread(target=save, args=(w,)) for w in range(6)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()

    assert [secrets.password(site) for site in sites] == [site.upper() for site in sites]


def test_a_file_its_key_cannot_open_is_set_aside_and_the_next_save_begins_again(tmp_path, monkeypatch):
    """Fault: with its key deleted (or the data folder copied from another computer), the file stopped every later
    sign-in from saving, or a save destroyed the old file, or a second set-aside replaced the first, which a key
    brought back could still open."""
    from apply import keychain

    times = iter(["20261207-100000", "20261207-100001"])
    monkeypatch.setattr(keychain.time, "strftime", lambda form: next(times))
    backend = FakeBackend()
    secrets = Secrets(file=SecretsFile(tmp_path / "secrets.bin", backend))
    secrets.save("acme.wd5.myworkdayjobs.com", "Old-Pass-1!")
    backend.items.clear()
    keychain._LOADED.clear()  # a new launch: the file loads again

    with pytest.raises(RuntimeError, match="no key"):
        secrets.password("acme.wd5.myworkdayjobs.com")
    secrets.save("other.wd1.myworkdayjobs.com", "New-Pass-2!")

    assert secrets.password("other.wd1.myworkdayjobs.com") == "New-Pass-2!"
    assert secrets.password("acme.wd5.myworkdayjobs.com") is None
    backend.items.clear()
    secrets.save("third.wd1.myworkdayjobs.com", "New-Pass-3!")
    assert sorted(p.name for p in tmp_path.glob("secrets-unreadable-*.bin")) == [
        "secrets-unreadable-20261207-100000.bin", "secrets-unreadable-20261207-100001.bin"]


def test_the_key_is_found_after_the_home_folder_is_renamed(tmp_path, monkeypatch):
    """Fault: the key was found by the file's full path, so a renamed user account, or a move to another computer
    under another name, found no key: the next save set the file aside and every password was gone."""
    from apply import keychain

    backend = FakeBackend()
    monkeypatch.setattr(keychain.Path, "home", lambda: tmp_path / "old-name")
    folder = tmp_path / "old-name" / "Library" / "Application Support" / "WorkIt Auto Apply"
    folder.mkdir(parents=True)
    Secrets(file=SecretsFile(folder / "secrets.bin", backend)).save("acme.wd5.myworkdayjobs.com", "Kept-Pass-1!")

    (tmp_path / "old-name").rename(tmp_path / "new-name")
    monkeypatch.setattr(keychain.Path, "home", lambda: tmp_path / "new-name")
    moved = tmp_path / "new-name" / "Library" / "Application Support" / "WorkIt Auto Apply" / "secrets.bin"

    assert Secrets(file=SecretsFile(moved, backend)).password("acme.wd5.myworkdayjobs.com") == "Kept-Pass-1!"
    assert list(backend.items) == [(KEY, "Library/Application Support/WorkIt Auto Apply/secrets.bin")]


class StuckBackend(FakeBackend):
    """A keychain that refuses to delete any item: one with a different owner, or a locked one."""

    def delete_password(self, service, username):
        raise PasswordDeleteError("Can't delete password in keychain")


def test_an_older_item_that_wont_go_is_an_error_and_never_undoes_a_newer_save(tmp_path, monkeypatch):
    """Fault: in a Developer checkout, an older keychain item that would not delete moved in again at each read, over
    a newer save, with no error: a new account's password went back to an old one, and the sign-in failed."""
    monkeypatch.setattr(build, "STUDENT", False)
    backend = StuckBackend()
    secrets = Secrets(file=SecretsFile(tmp_path / "secrets.bin", backend))
    secrets.save(CHOSEN, "New-Chosen-2!")
    backend.items[(EMPLOYER_ACCOUNTS, CHOSEN)] = "Old-Chosen-1!"

    with pytest.raises(RuntimeError, match=f"uv run keyring del {EMPLOYER_ACCOUNTS} {CHOSEN}"):
        secrets.password(CHOSEN)

    del backend.items[(EMPLOYER_ACCOUNTS, CHOSEN)]  # deleted by hand, as the error says
    assert secrets.password(CHOSEN) == "New-Chosen-2!"


class DenyingBackend(FakeBackend):
    """A keychain that refuses the secrets file's key (a Deny on macOS's prompt), and with `everything` every save."""

    def __init__(self, everything: bool):
        super().__init__()
        self.everything = everything

    def set_password(self, service, username, password):
        if service == KEY or self.everything:
            raise KeyringLocked("User denied access")
        super().set_password(service, username, password)


@pytest.mark.parametrize("goes_back", [True, False])
def test_an_older_item_the_file_would_not_take_goes_back_to_the_keychain(goes_back, tmp_path, monkeypatch):
    """Fault (round 2 of KAN-1005's review): an item deleted to move it in, and the file's write then failed, so a
    password Apply made, known nowhere else, was lost; or the error said it stayed when it was lost."""
    monkeypatch.setattr(build, "STUDENT", False)
    backend = DenyingBackend(everything=not goes_back)
    backend.items[(EMPLOYER_ACCOUNTS, "acme.wd5.myworkdayjobs.com")] = "Apply-Made-9x!"
    secrets = Secrets(file=SecretsFile(tmp_path / "secrets.bin", backend))

    with pytest.raises(RuntimeError, match="stays where it was" if goes_back else "this secret is lost"):
        secrets.password("acme.wd5.myworkdayjobs.com")
    kept = backend.items.get((EMPLOYER_ACCOUNTS, "acme.wd5.myworkdayjobs.com"))
    assert kept == ("Apply-Made-9x!" if goes_back else None) and not (tmp_path / "secrets.bin").exists()


@pytest.mark.parametrize("student", [False, True])
def test_only_a_developer_checkout_moves_a_keychain_item_into_the_file(student, tmp_path, monkeypatch):
    """Fault: a Developer checkout lost its job-site passwords and WorkIt sign-in from before the file, and a password
    saved by hand (`uv run keyring set apply-ats <site>`, as Apply's messages say) was never read; or the app took a
    checkout's item out of the keychain."""
    from apply import keychain

    monkeypatch.setattr(build, "STUDENT", student)
    backend = FakeBackend()
    backend.items[(EMPLOYER_ACCOUNTS, "acme.wd5.myworkdayjobs.com")] = "By-Hand-1!"
    secrets = Secrets(file=SecretsFile(tmp_path / "secrets.bin", backend))

    if student:
        assert secrets.password("acme.wd5.myworkdayjobs.com") is None
        assert (EMPLOYER_ACCOUNTS, "acme.wd5.myworkdayjobs.com") in backend.items
        return
    assert secrets.password("acme.wd5.myworkdayjobs.com") == "By-Hand-1!"
    assert list(backend.items) == [(KEY, str(tmp_path / "secrets.bin"))]  # moved, not copied
    backend.items[(EMPLOYER_ACCOUNTS, "acme.wd5.myworkdayjobs.com")] = "Fixed-By-Hand-2!"  # a fix by hand wins,
    keychain.LOOKED.clear()  # at the next launch: one look a launch (keychain.LOOKED)
    assert secrets.password("acme.wd5.myworkdayjobs.com") == "Fixed-By-Hand-2!"


@pytest.mark.parametrize("kind", ["memory", "file"])
def test_a_failure_marks_only_the_password_the_sign_in_tried(kind, tmp_path):
    """Fault (round 7 of KAN-1005's review): the old password's refusal arrived after Settings' Change and marked the
    new one failed, which Change then refused to save again."""
    keychain = Secrets(file=SecretsFile(tmp_path / "secrets.bin", FakeBackend())) if kind == "file" else InMemoryKeychain()
    keychain.save("acme.wd5.myworkdayjobs.com", "Old-Pw-1!q")
    keychain.save("other.wd1.myworkdayjobs.com", "Other-Pw-1!q")
    keychain.save("acme.wd5.myworkdayjobs.com", "New-Pw-2!q")  # Change, while the old one's sign-in is on its way

    keychain.mark_failed("acme.wd5.myworkdayjobs.com", "Old-Pw-1!q")
    assert not keychain.failed("acme.wd5.myworkdayjobs.com")
    keychain.mark_failed("acme.wd5.myworkdayjobs.com", "New-Pw-2!q")
    keychain.mark_failed("other.wd1.myworkdayjobs.com")  # no password named: whatever is saved
    assert keychain.failed("acme.wd5.myworkdayjobs.com") and keychain.failed("other.wd1.myworkdayjobs.com")


@pytest.mark.parametrize("kind", ["memory", "file"])
def test_a_failed_sign_in_stays_until_the_sites_password_is_saved_or_forgotten(kind, tmp_path):
    """Fault (round 2 of KAN-1005's review): a failed sign-in kept only for the run, or a new password's save that
    left its site failed (Settings' Change never tried), or a failure that cleared another site's, or the failed list
    read as a password."""
    backend = FakeBackend()
    open_ = (lambda: Secrets(file=SecretsFile(tmp_path / "secrets.bin", backend))) if kind == "file" else None
    keychain = open_() if open_ else InMemoryKeychain()
    keychain.save("acme.wd5.myworkdayjobs.com", "Old-Pw-1!q")
    keychain.save("other.wd1.myworkdayjobs.com", "Other-Pw-1!q")
    keychain.mark_failed("acme.wd5.myworkdayjobs.com")
    keychain.mark_failed("other.wd1.myworkdayjobs.com")

    again = open_() if open_ else keychain  # the next Start reads the same file
    assert again.failed("acme.wd5.myworkdayjobs.com") and again.password(FAILED_SIGN_INS) is None
    again.save("acme.wd5.myworkdayjobs.com", "New-Pw-2!q")
    assert not again.failed("acme.wd5.myworkdayjobs.com") and again.failed("other.wd1.myworkdayjobs.com")
    again.forget("other.wd1.myworkdayjobs.com")
    assert not again.failed("other.wd1.myworkdayjobs.com")


def test_a_password_saved_by_hand_clears_its_sites_failure(tmp_path, monkeypatch):
    """Fault: a Developer checkout's `uv run keyring set apply-ats <site>`, as the Handoff says, moved in with the site
    still failed, so the fixed password was never tried."""
    monkeypatch.setattr(build, "STUDENT", False)
    backend = FakeBackend()
    secrets = Secrets(file=SecretsFile(tmp_path / "secrets.bin", backend))
    secrets.save("acme.wd5.myworkdayjobs.com", "Old-Pw-1!q")
    secrets.mark_failed("acme.wd5.myworkdayjobs.com")
    backend.items[(EMPLOYER_ACCOUNTS, "acme.wd5.myworkdayjobs.com")] = "Fixed-By-Hand-2!"

    assert not secrets.failed("acme.wd5.myworkdayjobs.com")
    assert secrets.password("acme.wd5.myworkdayjobs.com") == "Fixed-By-Hand-2!"


def test_a_window_open_since_a_failed_sign_in_takes_the_password_saved_by_hand_then(tmp_path, monkeypatch):
    """Fault (round 3 of KAN-1005's review): the failed sign-in's own read put the site in LOOKED, so the password the
    Handoff said to save (`uv run keyring set apply-ats <site>`) stayed in the keychain until the window quit, and each
    Start handed off again. Only a failed site is looked for again: any other name stays once a launch."""
    monkeypatch.setattr(build, "STUDENT", False)
    backend = FakeBackend()
    secrets = Secrets(file=SecretsFile(tmp_path / "secrets.bin", backend))
    secrets.save("acme.wd5.myworkdayjobs.com", "Old-Wrong-1!")
    secrets.save("other.wd1.myworkdayjobs.com", "Other-Pw-1!")
    assert secrets.password("acme.wd5.myworkdayjobs.com") == "Old-Wrong-1!"  # the sign-in that fails
    assert not secrets.failed("other.wd1.myworkdayjobs.com")
    secrets.mark_failed("acme.wd5.myworkdayjobs.com")
    assert secrets.failed("acme.wd5.myworkdayjobs.com")
    backend.items[(EMPLOYER_ACCOUNTS, "acme.wd5.myworkdayjobs.com")] = "New-Right-2!"  # saved by hand, window open
    backend.items[(EMPLOYER_ACCOUNTS, "other.wd1.myworkdayjobs.com")] = "Other-Pw-2!"

    assert not secrets.failed("acme.wd5.myworkdayjobs.com")  # the next Start, same process
    assert secrets.password("acme.wd5.myworkdayjobs.com") == "New-Right-2!"
    assert (EMPLOYER_ACCOUNTS, "acme.wd5.myworkdayjobs.com") not in backend.items
    assert not secrets.failed("other.wd1.myworkdayjobs.com")
    assert secrets.password("other.wd1.myworkdayjobs.com") == "Other-Pw-1!"  # not failed: its next launch


def test_the_next_posting_types_the_password_saved_by_hand_after_a_failed_sign_in(tmp_path, monkeypatch):
    """Fault (round 8 of KAN-1005's review): Accounts.password read the password before the failed list, whose look
    then moved the hand-saved one in; the refused one, read first, was typed again toward a lockout."""
    from fakes import FakeClock, FakeMailbox

    from apply.accounts import Accounts, SignIns

    monkeypatch.setattr(build, "STUDENT", False)
    backend = FakeBackend()
    secrets = Secrets(file=SecretsFile(tmp_path / "secrets.bin", backend))
    secrets.save("acme.wd5.myworkdayjobs.com", "Old-Wrong-1!")
    run = SignIns()
    posting = lambda: Accounts(secrets, FakeMailbox(), FakeClock(datetime(2026, 12, 8)), "a@b.c", "Acme", run=run)
    first = posting()
    assert first.password("acme.wd5.myworkdayjobs.com") == "Old-Wrong-1!"
    assert first.sign_in_refused("acme.wd5.myworkdayjobs.com", "Wrong email address or password.") is not None
    backend.items[(EMPLOYER_ACCOUNTS, "acme.wd5.myworkdayjobs.com")] = "New-Right-2!"  # as the Handoff says

    assert posting().password("acme.wd5.myworkdayjobs.com") == "New-Right-2!"  # the same run's next Posting


@pytest.mark.parametrize("student", [True, False])
def test_reads_come_from_memory_until_another_process_writes_the_file(student, tmp_path, monkeypatch):
    """Fault (2026-12-08): each read locked the file, asked the keychain for the key and decrypted, at every sign-in
    and on every Mac however slow; a Developer checkout looked for an item saved by hand (Secrets._move_in) at every
    read, not once a launch; or a process's copy hid another process's save (a Developer checkout's `apply login` in
    a terminal, the window's next refresh then using the rotated token)."""
    from apply import keychain

    monkeypatch.setattr(build, "STUDENT", student)
    backend = FakeBackend()
    secrets = Secrets(file=SecretsFile(tmp_path / "secrets.bin", backend))
    secrets.save("acme.wd5.myworkdayjobs.com", "First-Pw-1!")
    asked = []
    backend.get_password = lambda service, name: asked.append(name) or FakeBackend.get_password(backend, service, name)

    for _ in range(100):
        assert secrets.password("acme.wd5.myworkdayjobs.com") == "First-Pw-1!"
    # Loaded once: no key read, so no decrypt. A Developer checkout looks for an item saved by hand, once.
    assert asked == ([] if student else ["acme.wd5.myworkdayjobs.com"])

    before = dict(keychain._LOADED)
    secrets.save("acme.wd5.myworkdayjobs.com", "Second-Pw-2!")  # as another process would
    keychain._LOADED.clear()
    keychain._LOADED.update(before)  # this process still holds the copy from before
    assert secrets.password("acme.wd5.myworkdayjobs.com") == "Second-Pw-2!"


def test_reads_go_on_while_a_write_holds_the_file(tmp_path):
    """Fault (2026-12-08): a read waited for a write going on, or for one waiting its turn, so the window's calls and
    the other Workers stalled behind one Worker's save. Writes wait in line at the file's lock; reads take no lock."""
    from apply import locks

    file = SecretsFile(tmp_path / "secrets.bin", FakeBackend())
    secrets = Secrets(file=file)
    secrets.save("acme.wd5.myworkdayjobs.com", "Kept-Pw-1!")
    holding, done = threading.Event(), threading.Event()

    def slow_write():  # a write that holds the lock: another process's, or a slow disk's fsync
        with locks.held(file._lock):
            holding.set()
            done.wait(10)

    threading.Thread(target=slow_write, daemon=True).start()
    holding.wait(5)
    waiting = threading.Thread(target=secrets.save, args=("other.wd1.myworkdayjobs.com", "Other-Pw-2!"), daemon=True)
    waiting.start()  # a second write: it waits its turn
    read = threading.Thread(target=lambda: secrets.password("acme.wd5.myworkdayjobs.com"), daemon=True)
    read.start()
    read.join(5)
    stalled = read.is_alive()
    done.set()
    waiting.join(5)

    assert not stalled
    assert not waiting.is_alive() and secrets.password("other.wd1.myworkdayjobs.com") == "Other-Pw-2!"


def test_tests_never_reach_the_system_keychain():
    # conftest.py puts keyring's null backend in place: a Secrets or SystemKeychain no test gave a backend reads
    # nothing, and a save fails. Fault: a process a test starts (`apply doctor`) got the system's keychain, and a
    # Developer checkout's read moved the developer's real items into a temp folder that pytest deleted.
    assert isinstance(keyring.get_keyring(), null.Keyring)
    started = subprocess.run([sys.executable, "-c", "import keyring; print(type(keyring.get_keyring()).__module__)"],
                             capture_output=True, text=True, check=True)
    assert started.stdout.strip() == "keyring.backends.null"
    assert SystemKeychain(EMPLOYER_ACCOUNTS).password("acme.wd5.myworkdayjobs.com") is None
    assert Secrets().password("acme.wd5.myworkdayjobs.com") is None
    with pytest.raises(RuntimeError, match="did not keep"):
        Secrets().save("acme.wd5.myworkdayjobs.com", "Fake-Pw-1!q")


# Linux's keyring (KAN-1093), on a stand-in for the Secret Service: no D-Bus. The real one is APPLY_TEST_KEYCHAIN's.


class Service:
    """The Secret Service as secretstorage shows it: running or not, its default keyring made or not, locked or not,
    and what the student does at its prompt (None: nothing, till the time limit)."""

    def __init__(self, running=True, made=True, locked=True, answer=True):
        self.running, self.made, self.locked, self.answer = running, made, locked, answer
        self.prompts = 0

    def prompt(self, timeout):
        assert timeout, "a prompt with no limit holds its thread for good"
        self.prompts += 1
        if self.answer is None:
            raise TimeoutError
        if self.answer:
            self.made, self.locked = True, False


@pytest.fixture
def service(monkeypatch):
    storage = pytest.importorskip("secretstorage", reason="Linux's own")
    from secretstorage import util

    from apply import keychain

    service = Service()

    class Collection:
        def __init__(self, bus):
            if not service.made:
                raise storage.ItemNotFoundException("none")

        def is_locked(self):
            return service.locked

        def unlock(self, timeout=None):
            service.prompt(timeout)

    class Address:
        def __init__(self, *_):
            pass

        def call(self, method, signature, properties, alias):
            assert (method, alias) == ("CreateCollection", "default")
            return "/", "/prompt"

    monkeypatch.setattr(storage, "dbus_init", lambda: SimpleNamespace(close=lambda: None))
    monkeypatch.setattr(storage, "check_service_availability", lambda bus: service.running)
    monkeypatch.setattr(storage, "Collection", Collection)
    monkeypatch.setattr(util, "DBusAddressWrapper", Address)
    monkeypatch.setattr(util, "exec_prompt", lambda bus, prompt, timeout=None: service.prompt(timeout))
    monkeypatch.setattr(keychain, "_refused", False)
    monkeypatch.setattr(keychain.keyring, "get_keyring", fail.Keyring)  # as keyring picks where no service ran at start
    return service


def test_the_first_use_on_linux_makes_the_keyring_behind_one_prompt(service):
    """Fault: with no default keyring (Sway's first use), Apply says there is none, or waits for good on the prompt."""
    from apply import keychain

    service.made = False
    assert keychain.open_keyring("linux") == "" and service.prompts == 1
    assert keychain.open_keyring("linux") == "" and service.prompts == 1  # open: nothing asked


@pytest.mark.parametrize("answer", [False, None])
def test_a_refused_prompt_is_asked_again_only_by_the_student(service, answer):
    """Fault: each read of the secrets opens one more prompt after the student dismissed one or never saw it."""
    from apply import keychain

    service.answer = answer
    assert keychain.open_keyring("linux") == keychain.LOCKED
    with pytest.raises(KeyringLocked, match="keyring is locked"):
        LinuxKeyring().get_password(KEY, "secrets.bin")
    assert service.prompts == 1
    service.answer = True
    assert keychain.open_keyring("linux") == "" and service.prompts == 2


def test_with_no_secret_service_the_save_names_the_fix_and_writes_no_file(service, tmp_path):
    """Fault: a file saved with a key no keyring kept, or keyring's own error, which names no fix; or a service
    started after the app is never found, since keyring picked its fail backend as it loaded."""
    from apply import keychain

    service.running = False
    assert keychain.open_keyring("linux") == keychain.NO_SERVICE
    secrets = Secrets(file=SecretsFile(tmp_path / "secrets.bin", keychain.system_ring("linux")))
    with pytest.raises(RuntimeError, match="gnome-keyring or KeePassXC"):
        secrets.save("acme.wd5.myworkdayjobs.com", "Pa55-word!")
    assert not (tmp_path / "secrets.bin").exists()
    service.running = True
    assert keychain.open_keyring("linux") == ""
