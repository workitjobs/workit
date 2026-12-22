"""Velopack's install and uninstall hooks for WorkIt Auto Apply on Windows (KAN-859, P10 of
../docs/windows_desktop.md). scripts/app_entry.py hands them to velopack.App(), which runs one when Velopack starts
the program with --veloapp-install or --veloapp-uninstall, and then exits. A hook shows no window, can't stop the
install or uninstall, and must end within 30 s.

- `installed`: the app claims WorkIt's sign-in link (sign_in_link.SCHEME) under HKEY_CURRENT_USER, so Windows
  starts the program with the link. On the Mac, the app's Info.plist claims it.
- `uninstalling`: the registry keys go (the link's, and the plain Workers' native host key that chrome_host
  wrote), every Worker's Chrome on a profile in the data folder stops, and the data folder goes but for KEEP. A
  WorkIt server never holds the job-site passwords, so a deletion the student didn't choose would lock them out of
  each account Apply made: a reinstall finds the secrets file, its key (the keychain item, which no hook touches)
  and the writes still waiting for WorkIt. Settings' Uninstall, with its tick box, deletes those too (step 4).
- `uninstall`: Settings' Uninstall starts Velopack's uninstall, which then runs `uninstalling`.

Only the Student build: a Developer checkout's data folder is the developer's.
"""

import shutil
import subprocess
from contextlib import suppress
from pathlib import Path

import psutil

from apply import build, chrome_host
from apply.home import HOME
from apply.keychain import SECRETS
from apply.plain import extension, host
from apply.sign_in_link import SCHEME
from apply.workit import QUEUE

LINK_KEY = rf"Software\Classes\{SCHEME}"  # under HKEY_CURRENT_USER
# The link key's subkeys, the deepest first: winreg deletes only a key with none.
LINK_KEYS = (rf"{LINK_KEY}\shell\open\command", rf"{LINK_KEY}\shell\open", rf"{LINK_KEY}\shell", LINK_KEY)
HOST_KEY = rf"{chrome_host.KEY}\{extension.HOST_NAME}"
KEEP = (SECRETS.name, QUEUE.name)
UPDATER = "Update.exe"  # Velopack's updater and uninstaller, in the install folder above current\


def installed(_version: str, program: str | None = None, registry=None) -> None:
    """After Velopack installs the app: claim the sign-in link for `program` (this one), whose path stays the same
    across updates (Velopack's current\\ folder)."""
    winreg = _winreg(registry)
    program = program or psutil.Process().exe()  # never sys.executable: a Nuitka program's names no real file
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, LINK_KEY, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "URL:WorkIt Auto Apply")
        winreg.SetValueEx(key, "URL Protocol", 0, winreg.REG_SZ, "")  # this key is a link scheme
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, LINK_KEYS[0], 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, _command(program))


def claimed(program: str | None = None, registry=None) -> bool:
    """Whether the sign-in link's key starts `program` (this one): only an app Velopack installed has it."""
    winreg = _winreg(registry)
    try:
        command = winreg.QueryValue(winreg.HKEY_CURRENT_USER, LINK_KEYS[0])
    except OSError:  # no key
        return False
    return command == _command(program or psutil.Process().exe())


def uninstall(program: str | None = None, start=subprocess.Popen) -> None:
    """Start Velopack's uninstall of `program` (this one), with no window of its own: Settings already asked. It
    outlives the app, which it stops with every other program in the install folder before it deletes it."""
    start([Path(program or psutil.Process().exe()).parents[1] / UPDATER, "--uninstall", "--silent"])


def _command(program: str) -> str:
    return f'"{program}" "%1"'


def uninstalling(_version: str, home: Path = HOME, registry=None) -> None:
    """Before Velopack uninstalls the app: the registry keys, the Workers, and the data folder but for KEEP."""
    winreg = _winreg(registry)
    for path in (*LINK_KEYS, HOST_KEY):
        with suppress(OSError):  # not there
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
    if not build.STUDENT:
        return
    _stop_workers(home)
    for item in home.iterdir() if home.is_dir() else ():
        if item.name in KEEP:
            continue
        if item.is_dir() and not item.is_symlink():
            shutil.rmtree(item, ignore_errors=True)  # a file still open stays: the uninstall can't wait for it
        else:
            with suppress(OSError):
                item.unlink()


def _stop_workers(home: Path) -> None:
    """Stop every Chrome on a profile in `home`: their profiles are open while they run, and Windows deletes no
    open file. The app's own Workers stop when it quits, but one it left running would keep its profile."""
    home = home.resolve()
    stopped = []
    for process in psutil.process_iter(["cmdline"], ad_value=None):
        profile = host.profile_of(process.info["cmdline"])
        if profile is not None and home in profile.resolve().parents:
            with suppress(psutil.Error):
                process.kill()
                stopped.append(process)
    psutil.wait_procs(stopped, timeout=5)


def _winreg(given):
    if given is not None:
        return given
    import winreg  # Windows only

    return winreg
