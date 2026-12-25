"""What Apply asks of a Linux desktop (KAN-1096): a notice and showing a folder, through the desktop's own programs, and
no screen lock during a run, over D-Bus.

Each program is a program every distro packages and none is a library to bundle: `notify-send` (libnotify) and `xdg-open`
(xdg-utils). Hyprland and Sway start neither a notification daemon nor a file manager by themselves, so each may fail
on a working computer: that never stops a run, and is said."""

import html
import os
import ssl
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from apply.linux_window import APP_ID  # the desktop names and draws the notice by it

NAME = "WorkIt"  # as the window's title (app_window.TITLE)
NOTICE_WAIT = 5  # s: a notification service that never answers holds a Worker's thread no longer
SCREEN_WAIT = 5  # s: a desktop that never answers holds a run's start no longer
FOLDER_WAIT = 5  # s: xdg-open's failures come sooner; with no desktop environment it stays as long as the file manager

# Each distro's file of the certificate authorities it trusts: Debian, Ubuntu, Arch and NixOS, then Fedora's two.
AUTHORITIES = ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt",
               "/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem")


def trust_the_systems_authorities() -> None:
    """Name the system's certificate authorities to OpenSSL (SSL_CERT_FILE) where the app's Python finds none. It looks
    for /etc/ssl/cert.pem, else for a folder of hashed names, and NixOS has neither: each form failed as Apply read its
    questions (CERTIFICATE_VERIFY_FAILED, 2026-12-22), though sign-in worked, since WorkIt's own calls pin their
    authorities (workit._pinned). A file the student named stays."""
    paths = ssl.get_default_verify_paths()
    if os.environ.get(paths.openssl_cafile_env) or os.environ.get(paths.openssl_capath_env) or paths.cafile:
        return
    if found := next((file for file in AUTHORITIES if os.path.isfile(file)), None):
        os.environ[paths.openssl_cafile_env] = found


def hold_screen(connect: Callable | None = None) -> Callable[[], None]:
    """Ask the desktop not to lock or blank the screen, and return what ends that. GNOME locks in spite of logind's idle
    lock (Ubuntu 24.04, 2026-12-22) and listens to this: org.freedesktop.ScreenSaver, which KDE Plasma has too. The
    desktop drops it once this connection closes, so with Apply however Apply ends. A desktop with no such service, as
    Sway, gives a no-op: its own setting decides (docs/linux_desktop.md, L8)."""
    connection = None
    try:
        from jeepney import DBusAddress, new_method_call
        from jeepney.io.blocking import open_dbus_connection
        from jeepney.wrappers import unwrap_msg

        connection = (connect or open_dbus_connection)()
        service = DBusAddress("/org/freedesktop/ScreenSaver", "org.freedesktop.ScreenSaver", "org.freedesktop.ScreenSaver")
        ask = new_method_call(service, "Inhibit", "ss", (NAME, "Filling application forms"))
        unwrap_msg(connection.send_and_get_reply(ask, timeout=SCREEN_WAIT))
    except Exception:  # no session bus, no service or no answer: a keep-awake never stops a run
        if connection is not None:
            connection.close()
        return lambda: None
    return connection.close


class NoFileManager(OSError):
    """The desktop showed no folder. Its message is for the student and names the folder."""


def notice(title: str, message: str, run: Callable[..., subprocess.CompletedProcess] = subprocess.run) -> bool:
    """A desktop notice; False, with the reason on stderr, when the desktop took none. `notify-send` and not
    Gio.Notification: GNOME drops a Gio notice from a program whose .desktop file isn't installed, which is every
    Developer checkout. The message is escaped, since a notice's body is markup ("AT&T") and holds employers' names."""
    command = ["notify-send", f"--app-name={NAME}", f"--icon={APP_ID}", f"--hint=string:desktop-entry:{APP_ID}",
               "--", title, html.escape(message, quote=False)]
    try:
        run(command, check=True, timeout=NOTICE_WAIT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL)
    except FileNotFoundError:
        why = "notify-send isn't installed (libnotify)"
    except (OSError, subprocess.SubprocessError):
        why = "no notification service answered: Hyprland and Sway need one, such as mako"
    else:
        return True
    print(f"Couldn't show a desktop notice: {why}.", file=sys.stderr)
    return False


def has_file_manager(default: Callable[[str], object] | None = None) -> bool:
    """Whether the app that opens folders here is a file manager. With none installed, `xdg-open` still finds one: kitty
    claims folders and covered the setup with a terminal (Hyprland, 2026-12-22), and Chrome lists the files in a tab
    (Sway). True when GLib can't be asked: `xdg-open` then decides."""
    try:
        if default is None:
            from gi.repository import Gio

            def default(kind: str) -> object:
                return Gio.AppInfo.get_default_for_type(kind, False)
        app = default("inode/directory")
        return app is not None and "FileManager" in (app.get_categories() or "").split(";")
    except (ImportError, AttributeError):
        return True


def open_folder(folder: Path, popen: Callable[..., subprocess.Popen] = subprocess.Popen,
                managed: Callable[[], bool] = has_file_manager) -> None:
    """Show `folder` in the desktop's file manager. NoFileManager when none opens it."""
    unopened = NoFileManager(f"No file manager opened the folder. Open it yourself: {folder}")
    if not managed():
        raise unopened
    try:
        opened = popen(["xdg-open", str(folder)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, start_new_session=True)
        failed = opened.wait(FOLDER_WAIT) != 0
    except subprocess.TimeoutExpired:  # it runs the file manager itself, which is open
        return
    except OSError:
        failed = True
    if failed:
        raise unopened
