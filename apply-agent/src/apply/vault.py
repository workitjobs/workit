"""The sign-in vault: one saved login (email and password) per job portal host, which Apply types into that
host's sign-in page by itself when a tile pauses there (apply.vault_sign_in, docs/sign-in.md "Sign-in vault").

The logins sit behind `Store`, a small interface, so the place they are kept can change (the secrets file today; a
password manager's CLI or Chrome's own autofill later) without a change to the code that fills them. `FileStore`
keeps them in the secrets file's section SECTION (apply.keychain.SecretsFile, KAN-1005), encrypted, with its key in
the system's keychain: one entry per host, its email and password. A login is never written to disk unencrypted, nor
to a log, a Record, a screenshot or the window's state, and `Login`'s repr never shows its password.

A login is given only for an https page whose host is exactly the stored host (`host_of`): a lookalike domain,
a subdomain, an http page, another port or a URL with a user name in it gets nothing."""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol
from urllib.parse import urlsplit

from keyring.errors import KeyringError

from apply import build
from apply.keychain import LOOKED, SecretsFile, delete_older

SECTION = "sign-in vault"
# Before KAN-1005 each login was a keychain item (service PREFIX + host, account the email), and one more item listed
# the hosts and their emails. A Developer checkout's move into the secrets file at its first vault call (FileStore).
PREFIX = "workit-apply:"
INDEX_SERVICE = "workit-apply"
INDEX_ACCOUNT = "hosts"

_LABEL = r"(?!-)[a-z0-9-]{1,63}(?<!-)"
_HOST = re.compile(rf"^{_LABEL}(?:\.{_LABEL})+$")


@dataclass(frozen=True)
class Login:
    host: str
    email: str
    password: str = field(repr=False)

    def __str__(self) -> str:
        return f"{self.email} at {self.host}"


class Store(Protocol):
    """Where the vault's logins are kept. Every method raises RuntimeError on a failure of the store, with a
    message that never holds a password."""

    def get(self, host: str) -> Login | None: ...

    def put(self, login: Login) -> None: ...

    def remove(self, host: str) -> bool: ...

    def hosts(self) -> list[tuple[str, str]]:
        """Each stored host and its email, sorted by host. Never a password."""
        ...


def host(text: str) -> str:
    """`text` as a vault host: a bare host name, lower case. A ValueError when it is a URL, has a port, a path or
    a user name, or is no host name at all: the vault matches hosts exactly, so it takes nothing looser."""
    name = text.strip().lower().rstrip(".")
    if not _HOST.match(name):
        raise ValueError(f"{text!r} is not a host name: give the sign-in page's host alone, like amazon.jobs "
                         "(no https://, no path, no port)")
    return name


def host_of(url: str) -> str | None:
    """The host a login may be given to on the page at `url`: its host on https with no user name and the default
    port, else None (an http page, a lookalike's URL that hides a host behind `user@`, a port)."""
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return None
    if parts.scheme != "https" or parts.username is not None or parts.password is not None or port not in (None, 443):
        return None
    try:
        return host(parts.hostname or "")
    except ValueError:
        return None


def for_page(store: Store, url: str) -> Login | None:
    """The login for the page at `url`: only one stored for exactly its https host."""
    if not (name := host_of(url)):
        return None
    login = store.get(name)
    return login if login and login.host == name else None


class FileStore:
    """The vault in the secrets file. `file` is another secrets file to use (tests)."""

    def __init__(self, file: SecretsFile | None = None):
        self._file = file or SecretsFile()

    def get(self, name: str) -> Login | None:
        name = host(name)
        entry = self._logins().get(name)
        if not isinstance(entry, dict) or not entry.get("email") or not entry.get("password"):
            return None
        return Login(name, entry["email"], entry["password"])

    def put(self, login: Login) -> None:
        name = host(login.host)
        if not login.email or not login.password:
            raise RuntimeError("a vault login needs an email and a password")
        self._change(lambda logins: logins.update({name: {"email": login.email, "password": login.password}}))

    def remove(self, name: str) -> bool:
        name = host(name)
        if name not in self._logins():
            return False
        self._change(lambda logins: logins.pop(name, None))
        return True

    def hosts(self) -> list[tuple[str, str]]:
        return sorted((name, entry["email"]) for name, entry in self._logins().items()
                      if isinstance(entry, dict) and isinstance(entry.get("email"), str))

    def _logins(self) -> dict:
        self._move_older()
        try:
            found = self._file.read().get(SECTION, {})
        except RuntimeError as error:
            raise RuntimeError(f"the vault would not read: {error}") from None
        return found if isinstance(found, dict) else {}

    def _change(self, edit: Callable[[dict], None]) -> None:
        self._move_older()
        try:
            self._file.change(lambda data: edit(data.setdefault(SECTION, {})))
        except RuntimeError as error:
            raise RuntimeError(f"the vault would not save: {error}") from None

    def _move_older(self) -> None:
        """A Developer checkout's logins from before KAN-1005, each a keychain item: into the file, then deleted
        from the keychain. A login the file already has stays the file's, so writing first undoes no newer save; an
        item that won't go is a RuntimeError that says how to delete it. The Student build had none."""
        looked = (str(self._file.path), INDEX_SERVICE, INDEX_ACCOUNT)
        if build.STUDENT or looked in LOOKED:  # once a launch (keychain.LOOKED)
            return
        ring = self._file.ring()
        try:
            listed = json.loads(ring.get_password(INDEX_SERVICE, INDEX_ACCOUNT) or "null")
            older = {name: {"email": email, "password": ring.get_password(PREFIX + name, email)}
                     for name, email in (listed.items() if isinstance(listed, dict) else ())}
        except (KeyringError, ValueError):
            return  # a locked keychain: the next call tries again
        if listed is None:
            LOOKED.add(looked)
            return
        moved = {name: entry for name, entry in older.items() if entry["password"]}
        if moved:
            try:
                self._file.change(lambda data: data.update({SECTION: {**moved, **data.get(SECTION, {})}}))
            except RuntimeError as error:
                raise RuntimeError(f"the vault would not save: {error}") from None
        for name, entry in older.items():
            delete_older(ring, PREFIX + name, entry["email"])
        delete_older(ring, INDEX_SERVICE, INDEX_ACCOUNT)
        LOOKED.add(looked)


class MemoryStore:
    """A Store for tests."""

    def __init__(self, *logins: Login):
        self._logins = {login.host: login for login in logins}

    def get(self, name: str) -> Login | None:
        return self._logins.get(host(name))

    def put(self, login: Login) -> None:
        self._logins[host(login.host)] = login

    def remove(self, name: str) -> bool:
        return self._logins.pop(host(name), None) is not None

    def hosts(self) -> list[tuple[str, str]]:
        return sorted((login.host, login.email) for login in self._logins.values())


# The store Apply's sign-in pauses read. A test or another backend sets it; None is the secrets file.
STORE: Store | None = None


def store() -> Store:
    return STORE if STORE is not None else FileStore()
