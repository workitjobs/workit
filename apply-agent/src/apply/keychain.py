"""Where Apply's secrets live. Never in the Tracker, the repo or a log.

What Apply keeps for the student (the WorkIt sign-in's refresh token, each job-site account's password, the password
chosen for new accounts, the list of the accounts Apply made, the sign-in vault's logins) is in one file in the data
folder, SECRETS, encrypted with AES-GCM (KAN-1005). Its key, 32 random bytes made on this computer, is the one item
in the system's keychain, through `keyring`: macOS Keychain on a Mac, Credential Manager on Windows, the Secret Service
(GNOME Keyring, KWallet, KeePassXC) on Linux, and nothing else there (LinuxKeyring). So macOS asks
about one item at most when the app's signer changes, and Credential Manager's limit of 2,560 bytes an item never
limits how many accounts Apply keeps. Each data folder has its own key (the item's account is the file's path from
the home folder): a Developer checkout's and the app's never mix, and Remove All My Data deletes only the app's.

A developer's own secrets stay items of their own in the keychain (SystemKeychain), saved by hand with
`uv run keyring set`: the Gmail app password, the ntfy topic, and the Groq, Gemini and Claude keys. The Student build
reads none of them."""

import base64
import copy
import hmac
import json
import os
import secrets
import sys
import threading
import time
from collections.abc import Callable
from contextlib import closing
from pathlib import Path

import keyring
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from keyring.backend import KeyringBackend
from keyring.backends import null
from keyring.errors import KeyringError, KeyringLocked, PasswordDeleteError

from apply import build, locks
from apply.home import HOME

# The secrets file's section every Employer account password is in; each name is the site (a Workday tenant's host,
# say). Before KAN-1005 it was the keychain service of each password's item.
EMPLOYER_ACCOUNTS = "apply-ats"
# The name, in EMPLOYER_ACCOUNTS, of the password Lisul chose in the Accounts tab for every new Employer account. No
# site has this name (a site is a host), so it never reads as an account.
CHOSEN = "all job sites"
# The name, in EMPLOYER_ACCOUNTS, of the email Lisul chose in Application Info for every new Employer account; none, the
# profile's (accounts.Accounts.login). Not a secret, but it lives beside the password it is made with.
NEW_EMAIL = "email for new accounts"
# The section of the WorkIt login's refresh token (apply.workit); its name is the Supabase URL it belongs to.
WORKIT = "apply-workit"
# A developer's own keychain items (SystemKeychain), each service with the account its comment names.
# The Gmail app password the mailbox signs in with; the item's account is the address.
GMAIL = "apply-gmail"
# The ntfy topic Lisul's phone subscribes to for pushes; the item's account is PHONE_PUSH_HOST.
# Anyone who knows a topic can read its pushes, so it is kept like a password.
PHONE_PUSH = "apply-ntfy"
PHONE_PUSH_HOST = "ntfy.sh"
# A developer's API keys for policies.yaml's ask_model (apply.ask_model); each item's account is the API's host.
GROQ = "apply-groq"
GROQ_HOST = "api.groq.com"
GEMINI = "apply-gemini"
GEMINI_HOST = "generativelanguage.googleapis.com"
# A developer's Claude setup token (`claude setup-token`), which `claude -p` signs in with before the claude login.
CLAUDE = "apply-claude"
CLAUDE_ACCOUNT = "setup-token"

# The secrets file, and the keychain item that holds its key: service KEY, account the file's path from the home
# folder (SecretsFile.account).
SECRETS = HOME / "secrets.bin"
KEY = "WorkIt Auto Apply"
# Bound into each encryption: a file of another kind never opens as this one, and a later format can tell itself apart.
_FORMAT = b"apply secrets 1"
_NONCE = 12


# What the student reads when Linux's keyring can't be used (KAN-1093); docs/linux_desktop.md (L2) has the steps.
NO_SERVICE = ("WorkIt Auto Apply keeps your sign-in in your computer's keyring, and no keyring is running. Install "
              "gnome-keyring or KeePassXC, start it (in KeePassXC, turn on Secret Service Integration), then try again.")
LOCKED = ("WorkIt Auto Apply keeps your sign-in in your computer's keyring, and the keyring is locked. Try again, and "
          "enter your keyring's password when your computer asks. If it never asks, start gnome-keyring or unlock "
          "KeePassXC first.")
ASK_FOR = 120  # seconds a keyring prompt waits for the student: one they can't see must not hold a Worker for good
_ASKING = threading.Lock()  # one keyring prompt at a time, whichever thread needs it
_refused = False  # the last prompt was dismissed or timed out: only open_keyring asks again


class LinuxKeyring:
    """The Secret Service, for `keyring`'s calls, whatever keyring picked: a config file, PYTHON_KEYRING_BACKEND or
    an installed package can name a backend that writes plain text, and keyring keeps "none" for good when no service
    ran as it loaded, so one started later would never be found. Each call first opens the default keyring: Sway and
    Hyprland unlock none at login, and the first use there makes one, behind a prompt. Any failure is a KeyringError
    that says what to do. Nothing here is a keyring backend class: keyring lists every one of those as its own."""

    def unlock(self, again: bool = False) -> None:
        """The default keyring open, the student asked when it is locked or not made yet, at most ASK_FOR seconds.
        Once they refused, only `again` asks again: every read of the secrets would open one more prompt."""
        global _refused
        try:
            import secretstorage

            with _ASKING, closing(secretstorage.dbus_init()) as bus:
                if not secretstorage.check_service_availability(bus):
                    raise KeyringError(NO_SERVICE)
                if self._locked(bus):
                    if _refused and not again:
                        raise KeyringLocked(LOCKED)
                    _refused = True
                    self._ask(bus)
                    if self._locked(bus):
                        raise KeyringLocked(LOCKED)
                _refused = False
        except KeyringError:
            raise
        except TimeoutError:
            raise KeyringLocked(LOCKED) from None
        except Exception as error:  # no session bus, a service that won't start: secretstorage's errors, and jeepney's
            print(f"The keyring didn't open: {type(error).__name__}: {error}", file=sys.stderr)
            raise KeyringError(NO_SERVICE) from None

    def _locked(self, bus) -> bool:
        """Whether the default keyring is locked, or not made yet."""
        import secretstorage

        try:
            return secretstorage.Collection(bus).is_locked()
        except secretstorage.ItemNotFoundException:
            return True

    def _ask(self, bus) -> None:
        import secretstorage
        from secretstorage import util

        try:
            secretstorage.Collection(bus).unlock(timeout=ASK_FOR)
        except secretstorage.ItemNotFoundException:
            # As secretstorage.create_collection does, which waits for the prompt with no limit.
            service = util.DBusAddressWrapper(util.SS_PATH, util.SERVICE_IFACE, bus)
            label = {"org.freedesktop.Secret.Collection.Label": ("s", "Default")}
            made, prompt = service.call("CreateCollection", "a{sv}s", label, "default")
            if len(made) <= 1:  # "/": made once the prompt is answered
                util.exec_prompt(bus, prompt, timeout=ASK_FOR)

    def _call(self, name: str, *args: str) -> str | None:
        self.unlock()
        from keyring.backends import SecretService

        try:
            return getattr(SecretService.Keyring(), name)(*args)
        except KeyringError:
            raise
        except Exception as error:  # secretstorage's own: locked again since, the service gone
            raise KeyringError(f"the keyring refused ({type(error).__name__})") from None

    def get_password(self, service: str, username: str) -> str | None:
        return self._call("get_password", service, username)

    def set_password(self, service: str, username: str, password: str) -> None:
        self._call("set_password", service, username, password)

    def delete_password(self, service: str, username: str) -> None:
        self._call("delete_password", service, username)


def system_ring(system: str | None = None) -> "KeyringBackend | LinuxKeyring":
    """The system's keychain. On Linux only the Secret Service, or keyring's null backend where one is set (the
    tests'): that keeps nothing, and every save is read back, so a save into it fails."""
    if (system or sys.platform) != "linux":
        return keyring.get_keyring()
    try:
        ring = keyring.get_keyring()
    except Exception:  # a keyring config file that names a backend that isn't there
        return LinuxKeyring()
    return ring if isinstance(ring, null.Keyring) else LinuxKeyring()


def open_keyring(system: str | None = None) -> str:
    """Open Linux's keyring, asking the student even if they refused before: "" once it is open, else what to tell
    them. "" at once elsewhere: macOS asks for itself, and Windows never does."""
    if (system or sys.platform) != "linux":
        return ""
    ring = system_ring(system)
    if not isinstance(ring, LinuxKeyring):
        return NO_SERVICE
    try:
        ring.unlock(again=True)
    except KeyringError as error:
        return str(error)
    return ""


class Opening:
    """The keyring opened in a thread of its own, for a window that must not wait on the student's answer: `wait`
    till it is done, then `said` is "" (open) or what to tell them."""

    def __init__(self, ask: Callable[[], str] = open_keyring):
        self.said = ""
        self._done = threading.Event()
        threading.Thread(target=self._open, args=(ask,), daemon=True, name="keyring").start()

    def _open(self, ask: Callable[[], str]) -> None:
        try:
            self.said = ask()
        finally:
            self._done.set()

    def wait(self, limit: float | None = None) -> bool:
        """Whether it is done, after at most `limit` seconds."""
        return self._done.wait(limit)


class _Unopened(RuntimeError):
    """The secrets file is there, and this computer's key can't open it."""


# What each secrets file held when this process last read or wrote it, by path: (its stamp, its data). Loaded once
# (2026-12-08, the user's design): a read whose file has the same stamp comes from here, with no lock, no keychain call
# and no decrypt, and only another process's write (a Developer checkout's terminal beside its window, the native host)
# makes a read load the file again. Every write still goes to the disk at once: a refreshed WorkIt token, or a new
# account's password, must outlive a crash, which no save at close or when idle does.
_LOADED: dict[str, tuple[tuple[int, int, int], dict]] = {}
_LOADED_LOCK = threading.Lock()
# What a Developer checkout looked for in the keychain this launch: an older item of each (file, section, name)
# (Secrets._move_in), the vault's older list (vault.FileStore). One keychain call each per launch, never at each read
# (2026-12-08, the user's call): an item saved by hand while a process runs moves in at its next launch. A failed
# site is the one exception (Secrets.failed): its Handoff says to save a new password by hand. A look the
# keychain refused (locked) is not noted, so the next read looks again. A set's `in` and `add` need no lock: two
# threads that both look move the same item, which the second finds gone (delete_older).
LOOKED: set[tuple[str, ...]] = set()


def _stamp(path: Path) -> tuple[int, int, int] | None:
    """The file's change time, size and inode; None when there is no file. Each write is a new file (os.replace), so
    another process's write changes the inode, even one of the same size within one tick of the clock."""
    try:
        found = path.stat()
    except FileNotFoundError:
        return None
    return found.st_mtime_ns, found.st_size, found.st_ino


class SecretsFile:
    """The secrets file: one JSON object of sections (a service, such as EMPLOYER_ACCOUNTS), each of names (a site)
    and their secrets, encrypted with the key in the keychain. A read comes from this process's copy (_LOADED) while
    the file's stamp is the one the copy was made at; a load and every write hold the file's lock (apply.locks), so
    the window, a run and the native host share it. Each write replaces the whole file (os.replace), at once: a crash
    leaves the old file or the new one. Any failure is a RuntimeError whose message never holds a secret. `backend`
    is a keyring backend to use instead of the system's (tests)."""

    def __init__(self, path: Path | None = None, backend: KeyringBackend | None = None):
        self.path = path or SECRETS
        self._backend = backend
        self._lock = self.path.with_suffix(".lock")

    def ring(self) -> "KeyringBackend | LinuxKeyring":
        return self._backend or system_ring()

    def account(self) -> str:
        """The key's keychain account: the file's path from the home folder, so a renamed user account, or a move to
        another computer under another name (Migration Assistant), still finds the key; the full path for a file
        outside the home folder."""
        try:
            return self.path.relative_to(Path.home()).as_posix()
        except ValueError:
            return str(self.path)

    def read(self) -> dict:
        """Everything in the file, as a copy the caller may change; nothing when there is no file. From this
        process's copy while the file is unchanged, else loaded: a RuntimeError when the keychain won't give the
        key, or the key doesn't open the file."""
        stamp = _stamp(self.path)
        if stamp is None:  # nothing kept yet: no lock file, and no keychain read (so no macOS prompt)
            self._keep(None, {})
            return {}
        with _LOADED_LOCK:
            loaded = _LOADED.get(str(self.path))
        if loaded and loaded[0] == stamp:
            return copy.deepcopy(loaded[1])
        try:
            with locks.held(self._lock):  # no write between the stamp and the bytes
                stamp = _stamp(self.path)
                with _LOADED_LOCK:
                    loaded = _LOADED.get(str(self.path))
                if stamp and loaded and loaded[0] == stamp:  # this process's write, done while the read waited
                    return copy.deepcopy(loaded[1])
                data = self._open(self._key()) if stamp else {}
                self._keep(stamp, data)
                return copy.deepcopy(data)
        except OSError as error:
            raise RuntimeError(f"{self.path.name} would not read: {error}") from None

    def change(self, edit: Callable[[dict], None]) -> None:
        """Read, `edit` in place and write back, with no other process between. The first write makes the key. A file
        this computer's key can't open (its key deleted, the data folder copied from another computer) is set aside
        as `<name>-unreadable-<time>` and a new one begins: a sign-in or a new account must save, and the old file
        keeps what it held in case its key comes back. The time in the name keeps an older set-aside file."""
        try:
            with locks.held(self._lock):
                key = self._key()
                data = {}
                if self.path.exists():
                    try:
                        data = self._open(key)
                    except _Unopened:
                        aside = f"{self.path.stem}-unreadable-{time.strftime('%Y%m%d-%H%M%S')}{self.path.suffix}"
                        os.replace(self.path, self.path.with_name(aside))
                edit(data)
                self._write(key or self._new_key(), data)
                self._keep(_stamp(self.path), data)
        except OSError as error:
            raise RuntimeError(f"{self.path.name} would not save: {error}") from None

    def remove(self) -> None:
        """Delete the file, then its key (Remove All My Data): without the file the key opens nothing."""
        try:
            with locks.held(self._lock):
                self.path.unlink(missing_ok=True)
                self._keep(None, {})
                try:
                    self.ring().delete_password(KEY, self.account())
                except PasswordDeleteError as error:
                    # keyring raises this when there is no such item too: that is nothing to remove.
                    if self._key() is not None:
                        raise RuntimeError(f"the keychain would not remove the key to {self.path.name}: {error}") from None
                except KeyringError as error:
                    raise RuntimeError(f"the keychain would not remove the key to {self.path.name}: {error}") from None
        except OSError as error:
            raise RuntimeError(f"{self.path.name} would not go: {error}") from None

    def _keep(self, stamp: tuple[int, int, int] | None, data: dict) -> None:
        """This process's copy of the file, made at `stamp` (None: no file, so no copy)."""
        with _LOADED_LOCK:
            if stamp is None:
                _LOADED.pop(str(self.path), None)
            else:
                _LOADED[str(self.path)] = (stamp, data)

    def _key(self) -> bytes | None:
        """The keychain's key to the file; None when it holds none (an item that is no key counts as none)."""
        try:
            kept = self.ring().get_password(KEY, self.account())
        except KeyringError as error:
            raise RuntimeError(f"the keychain would not give the key to {self.path.name}: {error}") from None
        try:
            key = base64.b64decode(kept or "", validate=True)
        except ValueError:
            return None
        return key if len(key) == 32 else None

    def _new_key(self) -> bytes:
        key = secrets.token_bytes(32)
        text = base64.b64encode(key).decode("ascii")
        try:
            self.ring().set_password(KEY, self.account(), text)
            kept = self.ring().get_password(KEY, self.account())
        except KeyringError as error:
            raise RuntimeError(f"the keychain would not save the key to {self.path.name}: {error}") from None
        # keyring's null backend keeps nothing and raises nothing: a file whose key is lost would never open again.
        if not hmac.compare_digest((kept or "").encode("ascii"), text.encode("ascii")):
            raise RuntimeError(f"the keychain did not keep the key to {self.path.name}")
        return key

    def _open(self, key: bytes | None) -> dict:
        if key is None:
            raise _Unopened(f"the keychain has no key to {self.path.name}")
        sealed = self.path.read_bytes()
        try:
            data = json.loads(AESGCM(key).decrypt(sealed[:_NONCE], sealed[_NONCE:], _FORMAT))
        except (InvalidTag, ValueError):
            raise _Unopened(f"the keychain's key does not open {self.path.name}") from None
        return data if isinstance(data, dict) else {}

    def _write(self, key: bytes, data: dict) -> None:
        nonce = secrets.token_bytes(_NONCE)
        sealed = nonce + AESGCM(key).encrypt(nonce, json.dumps(data, sort_keys=True).encode("utf-8"), _FORMAT)
        part = self.path.with_suffix(".part")
        part.unlink(missing_ok=True)  # a crash's, which would keep its own mode
        # This user's alone, as the keychain's item is.
        with open(part, "wb", opener=lambda path, flags: os.open(path, flags, 0o600)) as out:  # on the disk before the rename: a crash just after leaves a whole file
            out.write(sealed)
            out.flush()
            os.fsync(out.fileno())
        os.replace(part, self.path)


# In a section, the sites whose sign-in failed with their saved password (adapters.Keychain.failed). No site's name
# has a space, so it is never a password's name (as CHOSEN, NEW_EMAIL and tracker.ACCOUNT_LIST aren't).
FAILED_SIGN_INS = "failed sign-ins"


def _put(section: dict, site: str, password: str | None) -> None:
    """The one write of a site's password in a section (None: none). Any new password clears the site's failure:
    Settings' Change, Apply's reset or new account, one saved by hand (round 2 of KAN-1005's review)."""
    if password is None:
        section.pop(site, None)
    else:
        section[site] = password
    if site in section.get(FAILED_SIGN_INS, []):
        section[FAILED_SIGN_INS] = [s for s in section[FAILED_SIGN_INS] if s != site]


class Secrets:
    """A Keychain (adapters.Keychain) on the secrets file: its section `service`, one secret per site.

    In a Developer checkout, an item the system's keychain holds under the same service and site is newer than the
    file's: one saved by hand (`uv run keyring set apply-ats <site>`, as Apply's messages say) or by an Apply from
    before KAN-1005. A read moves it into the file and deletes the item. The Student build never reads one: no
    student had the app before the file, and on a developer's Mac such an item is the checkout's."""

    def __init__(self, service: str = EMPLOYER_ACCOUNTS, file: SecretsFile | None = None):
        self._service = service
        self._file = file or SecretsFile()

    def password(self, site: str) -> str | None:
        try:
            self._move_in(site)
            found = self._file.read().get(self._service, {}).get(site)
        except RuntimeError as error:
            raise RuntimeError(f"the {self._service} secret for {site} would not read: {error}") from None
        return found if isinstance(found, str) else None

    def save(self, site: str, password: str) -> None:
        try:
            self._file.change(lambda data: _put(data.setdefault(self._service, {}), site, password))
        except RuntimeError as error:
            raise RuntimeError(f"the {self._service} secret for {site} would not save: {error}") from None

    def forget(self, site: str) -> None:
        try:
            self._move_in(site)  # so no item left in the keychain moves back in at the next read
            section = self._file.read().get(self._service, {})
            if site in section or site in section.get(FAILED_SIGN_INS, []):
                self._file.change(lambda data: _put(data.setdefault(self._service, {}), site, None))
        except RuntimeError as error:
            raise RuntimeError(f"the {self._service} secret for {site} would not go: {error}") from None

    def failed(self, site: str) -> bool:
        try:
            if site in self._file.read().get(self._service, {}).get(FAILED_SIGN_INS, []):
                # Its Handoff says to save a new password by hand: looked for at each sign-in there, so a window open
                # since the failure takes it (round 3 of KAN-1005's review). Every other name, once a launch.
                LOOKED.discard((str(self._file.path), self._service, site))
            self._move_in(site)  # a password saved by hand is a new one: it clears the failure, as any save does
            return site in self._file.read().get(self._service, {}).get(FAILED_SIGN_INS, [])
        except RuntimeError as error:
            raise RuntimeError(f"the {self._service} secret for {site} would not read: {error}") from None

    def mark_failed(self, site: str, tried: str | None = None) -> None:
        def mark(data: dict) -> None:
            section = data.setdefault(self._service, {})
            if tried is not None and section.get(site) != tried:  # a new password since: the verdict isn't on it
                return
            section[FAILED_SIGN_INS] = sorted({*section.get(FAILED_SIGN_INS, []), site})

        try:
            self._file.change(mark)
        except RuntimeError as error:
            raise RuntimeError(f"the {self._service} failure for {site} would not save: {error}") from None

    def _move_in(self, site: str) -> None:
        looked = (str(self._file.path), self._service, site)
        if build.STUDENT or looked in LOOKED:
            return
        ring = self._file.ring()
        try:
            older = ring.get_password(self._service, site)
        except KeyringError:
            return  # a locked keychain: the file's own copy stands, and the next read looks again
        if older is not None:
            self._move(ring, site, older)
        LOOKED.add(looked)  # not after a move that failed: it raised, and the next read tries again

    def _move(self, ring: KeyringBackend, site: str, older: str) -> None:
        # The item goes first: one that stayed would move in again at each read, over every newer save. A write that
        # fails puts it back, since a password Apply made is known nowhere else (round 2 of KAN-1005's review).
        delete_older(ring, self._service, site)
        try:
            self._file.change(lambda data: _put(data.setdefault(self._service, {}), site, older))
        except RuntimeError as error:
            try:
                ring.set_password(self._service, site, older)
            except KeyringError as lost:
                raise RuntimeError(f"{error}; the keychain's {self._service} item for {site} would not go back "
                                   f"({lost}), so this secret is lost: reset it where it came from") from None
            raise RuntimeError(f"{error}; the keychain's {self._service} item for {site} stays where it was") from None


def delete_older(ring: KeyringBackend, service: str, name: str) -> None:
    """Delete an older keychain item whose secret moves into the secrets file. One that won't go is a RuntimeError
    that says how to delete it by hand, never a pass: it would move in again over newer saves."""
    try:
        ring.delete_password(service, name)
    except KeyringError as error:
        try:
            gone = ring.get_password(service, name) is None  # keyring raises when no item is there, too
        except KeyringError:
            gone = False
        if not gone:
            raise RuntimeError(f"the keychain would not delete its older {service} item for {name} ({error}): delete "
                               f"it with `uv run keyring del {service} {name}` in apply-agent/") from None


class SystemKeychain:
    """The system's keychain through `keyring`, for a developer's own items: each item's service is `service` and its
    account the site.
    `keyring` calls the system's own API in this process, so a password is in no command line that `ps`
    shows. Any failure (a locked keychain, access denied, no keychain at all) is a RuntimeError whose
    message never holds a password."""

    def __init__(self, service: str, backend: KeyringBackend | None = None):
        """`backend` is a keyring backend to use instead of the system's (tests)."""
        self._service = service
        self._backend = backend

    def _store(self) -> "KeyringBackend | LinuxKeyring":
        return self._backend or system_ring()

    def password(self, site: str) -> str | None:
        try:
            return self._store().get_password(self._service, site)
        except KeyringError as error:
            raise RuntimeError(f"the keychain would not give the {self._service} item for {site}: {error}") from None

    def save(self, site: str, password: str) -> None:
        try:
            self._store().set_password(self._service, site, password)
        except KeyringError as error:
            raise RuntimeError(f"the keychain would not save the {self._service} item for {site}: {error}") from None
        # A backend that keeps nothing (keyring's null one) raises no error: the save is read back.
        if not hmac.compare_digest((self.password(site) or "").encode(), password.encode()):
            raise RuntimeError(f"the keychain did not keep the {self._service} item for {site}")

    def forget(self, site: str) -> None:
        try:
            self._store().delete_password(self._service, site)
        except PasswordDeleteError as error:
            # keyring raises this when there is no such item too: that is nothing to remove.
            if self.password(site) is not None:
                raise RuntimeError(f"the keychain would not remove the {self._service} item for {site}: {error}") from None
        except KeyringError as error:
            raise RuntimeError(f"the keychain would not remove the {self._service} item for {site}: {error}") from None


class InMemoryKeychain:
    """A Keychain for tests. Workers save from their own threads."""

    def __init__(self, passwords: dict[str, str] | None = None):
        self._passwords = dict(passwords or {})
        self._lock = threading.Lock()

    def password(self, site: str) -> str | None:
        with self._lock:
            password = self._passwords.get(site)
            return password if isinstance(password, str) else None

    def save(self, site: str, password: str) -> None:
        with self._lock:
            _put(self._passwords, site, password)

    def forget(self, site: str) -> None:
        with self._lock:
            _put(self._passwords, site, None)

    def failed(self, site: str) -> bool:
        with self._lock:
            return site in self._passwords.get(FAILED_SIGN_INS, [])

    def mark_failed(self, site: str, tried: str | None = None) -> None:
        with self._lock:
            if tried is not None and self._passwords.get(site) != tried:
                return
            self._passwords[FAILED_SIGN_INS] = sorted({*self._passwords.get(FAILED_SIGN_INS, []), site})
