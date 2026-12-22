"""What Apply asks of a Linux desktop through the desktop's own programs (KAN-1096): a notice, and showing a folder.

Each is a program every distro packages and none is a library to bundle: `notify-send` (libnotify) and `xdg-open`
(xdg-utils). Hyprland and Sway start neither a notification daemon nor a file manager by themselves, so each may fail
on a working computer: that never stops a run, and is said."""

import html
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

APP_ID = "workit-auto-apply"  # the .desktop file's name and the icon's: the desktop names and draws the notice by it
NAME = "WorkIt"  # as the window's title (app_window.TITLE)
NOTICE_WAIT = 5  # s: a notification service that never answers holds a Worker's thread no longer
FOLDER_WAIT = 5  # s: xdg-open's failures come sooner; with no desktop environment it stays as long as the file manager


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


def open_folder(folder: Path, popen: Callable[..., subprocess.Popen] = subprocess.Popen) -> None:
    """Show `folder` in the desktop's file manager. NoFileManager when none opens it."""
    try:
        opened = popen(["xdg-open", str(folder)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, start_new_session=True)
        failed = opened.wait(FOLDER_WAIT) != 0
    except subprocess.TimeoutExpired:  # it runs the file manager itself, which is open
        return
    except OSError:
        failed = True
    if failed:
        raise NoFileManager(f"No file manager opened the folder. Open it yourself: {folder}")
