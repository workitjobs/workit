"""What Apply needs from a Linux system, and how to install it (KAN-1091, ../../docs/linux_desktop.md): the libraries
the window loads through PyGObject (GTK 3, WebKitGTK 4.1), and a Secret Service, which keeps the secrets file's key.
pip installs none of them. `apply doctor` checks both, and README.md ("On Linux") gives the same commands
(tests/test_doctor.py compares them).

PyGObject itself is built by `uv sync`, from source, so the lists hold its headers too. It stays under 3.52: from
there on it builds only on girepository-2.0, which Ubuntu 22.04 lacks.
"""

import os
import platform
from contextlib import closing

from apply import build

APT, DNF, PACMAN = "apt", "dnf", "pacman"
# Each package manager's command: a compiler and PyGObject's headers, then what the window loads as it runs.
# glib-networking is WebKitGTK's TLS: without it no https picture loads. python3-dev is Ubuntu 24.04's: uv takes that
# system's own Python 3.12, which has no headers without it. Elsewhere uv downloads a Python, headers included.
INSTALL = {
    APT: "sudo apt install build-essential pkg-config python3-dev libcairo2-dev libgirepository1.0-dev "
         "gir1.2-gtk-3.0 gir1.2-webkit2-4.1 glib-networking",
    DNF: "sudo dnf install gcc pkgconf-pkg-config cairo-gobject-devel gobject-introspection-devel libffi-devel gtk3 "
         "webkit2gtk4.1 glib-networking",
    PACMAN: "sudo pacman -S --needed base-devel cairo gobject-introspection gtk3 webkit2gtk-4.1 glib-networking",
}
# What the built app needs of them: it brings its own Python and PyGObject, so no compiler and no headers.
RUNS = {
    APT: "sudo apt install libgirepository-1.0-1 gir1.2-gtk-3.0 gir1.2-webkit2-4.1 glib-networking",
    DNF: "sudo dnf install gobject-introspection gtk3 webkit2gtk4.1 glib-networking",
    PACMAN: "sudo pacman -S --needed gobject-introspection-runtime gtk3 webkit2gtk-4.1 glib-networking",
}
# A Secret Service for a desktop that starts none (Hyprland, Sway); GNOME and KDE Plasma bring their own.
KEYRING = {APT: "sudo apt install gnome-keyring", DNF: "sudo dnf install gnome-keyring",
           PACMAN: "sudo pacman -S --needed gnome-keyring"}
NIXOS_WINDOW = "run Apply inside `nix develop` (from apply-agent/)"
NIXOS_KEYRING = "set `services.gnome.gnome-keyring.enable = true;` in your NixOS configuration"
# os-release's ID, or one of its ID_LIKE, to the package manager.
MANAGERS = {"ubuntu": APT, "debian": APT, "fedora": DNF, "arch": PACMAN}


class Missing(RuntimeError):
    """What this system lacks, in one line."""


class NeedsUnlock(RuntimeError):
    """There is a Secret Service, and its first use asks the person for a password, in one line."""


def os_release() -> dict[str, str]:
    try:
        return platform.freedesktop_os_release()
    except OSError:
        return {}


def _fix(commands: dict[str, str], nixos: str, release: dict[str, str] | None) -> str:
    release = os_release() if release is None else release
    names = [release.get("ID", ""), *release.get("ID_LIKE", "").split()]
    if "nixos" in names:
        return nixos
    manager = next((MANAGERS[name] for name in names if name in MANAGERS), None)
    return f"run `{commands[manager]}`" if manager else "install your distro's packages for it (README.md, On Linux)"


def window_fix(release: dict[str, str] | None = None) -> str:
    return _fix(RUNS if build.STUDENT else INSTALL, NIXOS_WINDOW, release)


def keyring_fix(release: dict[str, str] | None = None) -> str:
    return _fix(KEYRING, NIXOS_KEYRING, release) + ", then log in again"


def window_libraries() -> str:
    """The versions of the libraries the window loads, loaded as pywebview's GTK backend loads them; Missing names
    the one that isn't there. It opens no window."""
    try:
        import gi

        for name, version in (("Gtk", "3.0"), ("WebKit2", "4.1"), ("Soup", "3.0")):
            gi.require_version(name, version)
        from gi.repository import Gio, Gtk, WebKit2
    except (ImportError, ValueError) as error:
        raise Missing(" ".join(str(error).split())) from None
    if not Gio.TlsBackend.get_default().supports_tls():
        raise Missing("glib-networking isn't installed, so WebKitGTK loads no https address")
    return (f"GTK {Gtk.get_major_version()}.{Gtk.get_minor_version()}, WebKitGTK {WebKit2.get_major_version()}."
            f"{WebKit2.get_minor_version()}.{WebKit2.get_micro_version()}")


def secret_service() -> str:
    """The Secret Service, asked only whether it is there and unlocked: this reads no secret and opens no prompt.
    Missing when there is none; NeedsUnlock when its first use will ask for a password."""
    if named := os.environ.get("PYTHON_KEYRING_BACKEND"):  # keyring uses this one, whatever the desktop has
        return f"not used: PYTHON_KEYRING_BACKEND names {named}"
    import secretstorage
    from secretstorage.collection import Collection

    try:
        with closing(secretstorage.dbus_init()) as bus:
            if not secretstorage.check_service_availability(bus):
                raise Missing("no Secret Service on the session bus")
            try:
                locked = Collection(bus).is_locked()  # never get_default_collection, which would make one
            except secretstorage.ItemNotFoundException:
                raise NeedsUnlock("it has no keyring yet: its first use opens a prompt to make one") from None
    except secretstorage.SecretServiceNotAvailableException as error:
        raise Missing(f"no session bus to find one on ({error})") from None
    if locked:
        raise NeedsUnlock("its keyring is locked: its first use opens a prompt to unlock it")
    return "running and unlocked"
