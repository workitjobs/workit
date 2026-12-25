"""Velopack's install and uninstall hooks for WorkIt Auto Apply on Windows (KAN-859, P10 of
../docs/windows_desktop.md). scripts/app_entry.py hands them to velopack.App(), which runs one when Velopack starts
the program with --veloapp-install or --veloapp-uninstall, and then exits. A hook shows no window, can't stop the
install or uninstall, and must end within Velopack's limit: 30 s to install, 60 s to uninstall (1.2.161).

- `installed`: the app claims WorkIt's sign-in link (sign_in_link.SCHEME) under HKEY_CURRENT_USER, so Windows
  starts the program with the link. On the Mac, the app's Info.plist claims it.
- `uninstalling`: the registry keys go (the link's, and the plain Workers' native host key that chrome_host
  wrote), every Worker's Chrome on a profile in the data folder stops, and the data folder goes but for KEEP. A
  WorkIt server never holds the job-site passwords, so a deletion the student didn't choose would lock them out of
  each account Apply made: a reinstall finds the secrets file (and any copy Secrets set aside as unreadable), its
  key (the keychain item, which no hook touches) and the writes still waiting for WorkIt. Settings' Uninstall, with
  its tick box, deletes those too (step 4). It clears the app's own data folder (APP_FOLDER), never the folder
  APPLY_HOME names: a developer's APPLY_HOME set for their whole account would go with it.
- `can_uninstall`, `request_uninstall` and `on_quit`: Settings' Uninstall asks for it, and once the window and its
  Workers have closed (scripts/app_entry.py), `on_quit` starts Velopack's uninstall, which runs `uninstalling`; or,
  with no uninstall asked, it installs the update the app downloaded (updates.install_pending).
- `only_copy`: one window at a time. macOS keeps one copy of an app; Windows starts another from each shortcut, and
  a second window's start would sweep the open forms' files (local_data.sweep), and Velopack's start would install a
  downloaded update under the first one, stopping it.

Only the Student build: a Developer checkout's data folder is the developer's.
"""

import shutil
import subprocess
from contextlib import suppress
from pathlib import Path

import psutil

from apply import build, chrome_host
from apply.home import APP_FOLDER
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
# The one window's mutex, per Windows session; Windows frees it when the process ends, however it ends.
MUTEX = "Local\\WorkItAutoApply"
ERROR_ALREADY_EXISTS = 183  # what GetLastError says after CreateMutexW opened a mutex another program made
_uninstall_asked = False
_mutex = None  # held while this program runs


def installed(_version: str, program: str | None = None, registry=None) -> None:
    """After Velopack installs the app: claim the sign-in link for `program` (this one), whose path stays the same
    across updates (Velopack's current\\ folder)."""
    winreg = _winreg(registry)
    program = program or psutil.Process().exe()  # never sys.executable: a Nuitka program's names no real file
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, LINK_KEY, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "URL:WorkIt")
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


def can_uninstall(program: str | None = None) -> bool:
    """Whether Velopack installed `program` (this one): its Update.exe is one folder up. A build run from build\\ has
    none, so Settings never offers an Uninstall that would remove the data and then fail."""
    return _updater(program).is_file()


def request_uninstall() -> None:
    """Settings' Uninstall: `on_quit` starts it once the window and its Workers have closed, so their own shutdown
    (the Answer bank's last changes to WorkIt, the Workers' files) comes first."""
    global _uninstall_asked
    _uninstall_asked = True


def on_quit(program: str | None = None, start=subprocess.Popen) -> None:
    """As the app quits: Velopack's uninstall, with no window of its own (Settings already asked), if Settings asked
    for it; else the update the app downloaded. Update.exe outlives the app, and stops every other program in the
    install folder before it changes it."""
    if _uninstall_asked:
        start([_updater(program), "--uninstall", "--silent"])
    else:
        from apply import updates

        updates.install_pending()


def only_copy(create=None) -> bool:
    """Whether this program is the one window: it takes MUTEX, and a second copy finds it taken (`create` makes the
    mutex and answers whether it was new; the real one is Windows')."""
    return (create or _create_mutex)(MUTEX)


def _create_mutex(name: str) -> bool:
    import ctypes

    global _mutex
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _mutex = kernel32.CreateMutexW(None, False, name)
    return bool(_mutex) and ctypes.get_last_error() != ERROR_ALREADY_EXISTS


def _updater(program: str | None) -> Path:
    return Path(program or psutil.Process().exe()).parents[1] / UPDATER


def _command(program: str) -> str:
    return f'"{program}" "%1"'


def uninstalling(_version: str, home: Path = APP_FOLDER, registry=None) -> None:
    """Before Velopack uninstalls the app: the registry keys, the Workers, and the data folder but for KEEP."""
    winreg = _winreg(registry)
    for path in (*LINK_KEYS, HOST_KEY):
        with suppress(OSError):  # not there
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
    if not build.STUDENT:
        return
    _stop_workers(home)
    for item in home.iterdir() if home.is_dir() else ():
        if _kept(item.name):
            continue
        if item.is_dir() and not item.is_symlink():
            shutil.rmtree(item, ignore_errors=True)  # a file still open stays: the uninstall can't wait for it
        else:
            with suppress(OSError):
                item.unlink()


def _kept(name: str) -> bool:
    """KEEP, and the secrets files Secrets set aside as unreadable ("secrets-unreadable-<time>.bin"), kept for when
    their key comes back: they hold the same job-site passwords."""
    return name in KEEP or (name.startswith(f"{SECRETS.stem}-unreadable-") and name.endswith(SECRETS.suffix))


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
