"""Plain Workers' Chromes: each a Chrome process Apply starts itself and stops by its PID.

A plain Worker's Chrome runs on its own profile, APPLY_PROFILES/plain-<k>, with no CDP, no
`--remote-debugging-port`, no `--enable-automation` and no `--headless`. Its only switches
beyond the profile are first-run, default-browser, crash-bubble, window placement, and
`--disable-backgrounding-occluded-windows` (Lisul, 2026-11-04), so a Worker covered by
Lisul's apps keeps painting, and `--restore-last-session` (KAN-718), so a quit keeps the job
sites' session cookies: their sign-ins. `--no-startup-window`, so it takes no focus at its start, with on
Windows and Linux `--keep-alive-for-test` (KAN-973, KAN-1094), or that Chrome quits at once. `--silent-debugger-extension-api` (KAN-716) hides the bar Chrome
shows while the worker extension types trusted text through chrome.debugger: no CDP client connects to the
Worker, and the extension's debugger sends only text, Backspace/Delete and a click on a radio, checkbox or option. Workers sit on-screen, never minimized.

Two Chromes (policies.yaml `plain_chrome`):
- "chrome": branded Google Chrome. It ignores `--load-extension`, so the worker extension is
  installed once by the user's clicks in the seed profile (APPLY_PROFILES/plain-seed: `apply plain seed`:
  Developer mode and Load unpacked; no user scripts since KAN-839), and each Worker profile starts as a
  copy of the seed.
- "testing": Chrome for Testing (the build Playwright installs), which still takes
  `--load-extension`: dev and tests. A seed is copied if there is one; else a fresh profile.

Each profile gets its own NativeMessagingHosts folder with the host's manifest, naming only
the worker extension, and a wrapper that starts the host, which finds its Worker and channel
from the Chrome that started it (host.py). Lisul's own Chrome folder is never touched. On
Windows, Chrome reads a registry key instead, one for every Worker, which names one manifest
and a .bat wrapper (apply.chrome_host).

Chrome is found by the Chrome finder (apply.chrome_finder), on every OS. It starts in the
background by each OS's own way (`start_in_background`).
"""

import atexit
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import weakref
from collections.abc import Callable
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path

import psutil

from apply import chrome_host
from apply.adapters import SetupError
from apply.browsers import (
    BUSY,
    NOT_COPIED,
    PROFILES,
    ProfileInUse,
    _no_saved_passwords,
    chrome_pid,
    window_system,
)
from apply.chrome_finder import NO_CHROME, chrome_for_testing, find
from apply.focus import KEEPER
from apply.plain import extension, host
from apply.plain.bridge import (
    OUT_OF_DATE,
    PACKAGED,
    SETS_FROM,
    Bridge,
    Connection,
    PortError,
    Refused,
    features,
)
from apply.plain.channel import socket_path
from apply.plain.script import keep_engine
from apply.profile import load_policies

BRANDED = find()  # the student's Google Chrome (the Chrome finder), or None
SEED = "plain-seed"
# A normal, readable Chrome at 100% zoom, at the screen's top-left corner. The extension shrinks it
# to the main screen's visible area (ops/core.js: onScreen), so it is wholly on-screen.
WINDOW = (1280, 900)
# `--restore-last-session` (KAN-718): Chrome drops session cookies on a clean quit (Apply's SIGTERM, Cmd-Q, a macOS
# restart) unless it restores the last session, and a job site's sign-in is a session cookie. With
# `--no-startup-window` no tab of the last session opens again: only the cookies come back
# (docs/restart-recovery.md).
# `--silent-debugger-extension-api` (KAN-716): the worker extension types text trusted through
# chrome.debugger (worker-extension/ops/typing.js); without it, Chrome shows a "started debugging this
# browser" bar on each attach, and the page's viewport jumps by its height.
FLAGS = ("--no-first-run", "--no-default-browser-check", "--disable-backgrounding-occluded-windows",
         "--hide-crash-restore-bubble", "--restore-last-session", "--silent-debugger-extension-api")
# Windows and Linux: there a Chrome with no window quits within a second, before the worker extension loads, so no
# Worker said hello. The Mac keeps an app with no window running. What it costs, and why not a window at start:
# P6 of docs/windows_desktop.md (in the repo's root). On Linux it costs no slow stop: SIGTERM still ends that
# Chrome at once, saved (L5 of docs/linux_desktop.md).
# ponytail: a Chrome test switch, which a later Chrome may drop; tests/test_plain_workers.py's hello then fails.
KEEP_ALIVE = "--keep-alive-for-test"
# Never passed to a plain Worker: each would make it an automated browser.
NEVER = ("--remote-debugging-port", "--remote-debugging-pipe", "--enable-automation", "--headless")
HELLO_WAIT = 30.0  # s from launch to the extension's hello
STOP_WAIT = 10.0  # s from the ask to quit (ask_to_quit) to the kill
START_WAIT = 20.0  # s from `open` to the Chrome holding the profile
OPEN = "/usr/bin/open"
WRAPPER = "apply-worker-host"
CREATE_NEW_PROCESS_GROUP = 0x200  # Windows' flag (subprocess has it only on Windows)
CREATE_NO_WINDOW = 0x08000000  # Windows' flag: a console program started from a window opens no console of its own
TASKKILL = ("taskkill",)  # Windows' own, in System32; a test's stand-in records what it was asked
# In each plain Worker profile: the Apply process that started its Chrome, written before the Chrome starts
# (KAN-885). A Worker's Chrome runs on its own, so it outlives an Apply that crashed or was killed; the next run
# reclaims (stops) a Chrome whose owner is gone, never one a live Apply owns.
OWNER = "apply-owner.json"


def host_command(compiled: bool = "__compiled__" in globals()) -> list[str]:
    """How a Worker's wrapper starts the relay (apply.plain.host). A checkout runs host.py with its own Python, isolated.
    The compiled app (W8) has no Python and no .py file: its own program is the relay when host.APP_FLAG comes first
    (scripts/app_entry.py). The OS names that program: a Nuitka program's sys.executable is a `python` beside it,
    which doesn't exist.

    On NixOS that is a store path, which an update replaces and garbage collection deletes. It is still the one to
    name (L6 of docs/linux_desktop.md): the collector keeps a running program's own path, the host is of use only
    while the Apply that wrote it runs, and `launch` writes it again before each Worker's Chrome starts. A link
    such as /run/current-system/sw/bin/workit-auto-apply would start the new version's relay under the old app.
    A checkout's sys.executable is its .venv's own python, a path that stays while the Python behind it moves."""
    if compiled:
        return [psutil.Process().exe(), host.APP_FLAG]
    return [sys.executable, "-I", host.__file__]


def developer_mode(profile: Path) -> bool:
    """Whether a Worker profile's Chrome has Developer mode on (the seed's first step). Only then
    does chrome.runtime.reload() bring an unpacked extension back; without it Chrome disables it
    (`unsupportedDeveloperExtension`, Chrome for Testing 156)."""
    for name in ("Secure Preferences", "Preferences"):
        try:
            prefs = json.loads((profile / "Default" / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if prefs.get("extensions", {}).get("ui", {}).get("developer_mode") is True:
            return True
    return False


def chrome_kind() -> str:
    """"testing" or "chrome": $APPLY_PLAIN_CHROME, else policies.yaml's plain_chrome."""
    kind = os.environ.get("APPLY_PLAIN_CHROME") or load_policies().get("plain_chrome") or "chrome"
    if kind not in ("testing", "chrome"):
        raise ValueError(f"plain_chrome must be testing or chrome, not {kind!r}")
    return kind


class OutOfDate(SetupError):
    """A Worker's extension Apply can't guard pages with: the rehearsal says how to fix it, never a crash."""


@dataclass
class PlainWorker:
    """One running plain Worker: its Chrome process and its port."""

    worker: int  # 0-based, as WorkerBrowsers.open's
    profile: Path
    process: "Chrome | subprocess.Popen"
    connection: Connection
    folder: Path | None = None  # the folder its extension is loaded from
    code: str = ""  # extension.code_hash(folder) when its extension last started

    @property
    def pid(self) -> int:
        return self.process.pid


class PlainWorkers:
    def __init__(self, profiles: Path | None = None, kind: str | None = None, extension_dir: Path | None = None,
                 test_flags: tuple[str, ...] = ()):
        """`profiles` defaults to $APPLY_PROFILES, else APPLY_HOME/profiles. `kind` is
        "testing" or "chrome" (default: chrome_kind()). `test_flags`: tests' own switches for
        Chrome for Testing only, such as pointing the fakes' hosts at 127.0.0.1 (never Workers').
        `extension_dir`: a folder Chrome for Testing loads as it is (tests); by default every Worker
        loads the profiles folder's own copy of this checkout's extension (`copy`, KAN-645)."""
        self.profiles = Path(profiles or os.environ.get("APPLY_PROFILES") or PROFILES)
        self.kind = kind or chrome_kind()
        # One channel per profiles folder: a held rehearsal keeps its process up, and another
        # process on other profiles (APPLY_PROFILES) still drives its own Workers (KAN-634). Only
        # there: each Worker's host finds it from its Chrome's profile (host.py).
        self.bridge = Bridge(socket_path(self.profiles))
        self.bridge.reloadable = lambda worker: developer_mode(self.profile(worker))
        self.extension_dir = extension_dir or extension.EXTENSION_DIR  # the code the copy is made from
        self.direct = extension_dir is not None
        if not self.direct:  # a Worker whose folder holds other code is welcomed as out of date (KAN-764)
            self.bridge.code = extension.code_hash(self.extension_dir)
            self.bridge.loaded = self.loaded_folder
        self._told_shared = False
        if test_flags and self.kind != "testing":
            raise ValueError("test_flags are for Chrome for Testing in tests only")
        self.test_flags = tuple(test_flags)
        self.running: dict[int, PlainWorker] = {}
        # Chromes started but not yet saying hello: stop_all stops these too, so a quit mid-launch leaves none (KAN-885)
        self._starting: dict[int, Chrome | subprocess.Popen] = {}
        # A branded Worker that sent no hello, and the seed it was made from (seed_stamp): the next launches from
        # that seed fail at once with its fix, not each after HELLO_WAIT (16 links took 8 minutes to fail, run7).
        self._no_hello: tuple[tuple, int] | None = None
        _ALIVE.add(self)  # stopped when this process exits (stop_everyone)

    @property
    def seed(self) -> Path:
        return self.profiles / SEED

    @property
    def copy(self) -> Path:
        """This profiles folder's own copy of the worker extension, which its Workers load."""
        return self.profiles / extension.COPY

    def idle(self) -> bool:
        """Whether no Worker of this profiles folder runs: only then may its copy of the extension change."""
        return not self.running and not any(chrome_pid(p) for p in self.profiles.glob("plain-[0-9]*") if p.is_dir())

    def profile(self, worker: int) -> Path:
        return self.profiles / f"plain-{worker + 1}"

    def seed_stamp(self) -> tuple:
        """The seed as it is now: its preferences' change times. A seed made again (`apply plain seed`) changes it."""
        stamp = []
        for name in ("Secure Preferences", "Preferences"):
            with suppress(OSError):
                stamp.append((name, (self.seed / "Default" / name).stat().st_mtime_ns))
        return tuple(stamp)

    def no_hello(self, worker: int) -> str:
        """Why Worker `worker` sent no hello, with its fix."""
        return (f"no hello from plain Worker {worker + 1} in {HELLO_WAIT:.0f} s: is the worker extension installed "
                f"in {self.seed}? (`uv run apply plain seed`)")

    def binary(self) -> Path:
        if self.kind == "testing":
            return chrome_for_testing()
        if BRANDED is None:
            raise FileNotFoundError(NO_CHROME)
        return BRANDED

    @staticmethod
    def position(worker: int) -> tuple[int, int]:
        """The top-left corner, staggered: never minimized or off-screen."""
        return 20 * worker, 25 + 20 * worker

    def arguments(self, worker: int, system: str = sys.platform) -> list[str]:
        """Worker `worker`'s Chrome command line, on `system`."""
        x, y = self.position(worker)
        arguments = [str(self.binary()), f"--user-data-dir={self.profile(worker)}", *FLAGS,
                     f"--window-position={x},{y}", f"--window-size={WINDOW[0]},{WINDOW[1]}"]
        if self.kind == "testing":
            arguments.append(f"--load-extension={self.loaded_folder(worker)}")
            arguments += self.test_flags
        # No window at start: Chrome activates itself when it shows its first window, even under
        # `open -g`. The extension opens the Worker's window unfocused once it says hello.
        arguments.append("--no-startup-window")
        if system != "darwin":
            arguments.append(KEEP_ALIVE)
        assert not any(a.startswith(NEVER) for a in arguments)
        return arguments

    def loaded_folder(self, worker: int | None = None) -> Path:
        """The folder Worker `worker`'s Chrome loads the worker extension from: for Chrome for Testing,
        the copy (or the tests' `extension_dir`); else the one Load unpacked registered in its profile (a
        copy of the seed's), the copy too once the seed is made by `apply plain seed`."""
        if self.kind == "testing":
            return self.extension_dir if self.direct else self.copy
        for profile in ([self.profile(worker)] if worker is not None else []) + [self.seed]:
            if folder := extension.loaded_folder(profile):
                return folder
        return self.copy

    def prepare(self, worker: int | None = None) -> dict:
        """Write the worker extension's generated files (the guards, the fixed page functions, Playwright's
        injected script; never the engine, KAN-839) into this checkout's extension folder, and the same files
        as a write-once vendor set into the folder Worker `worker` loads, which the bridge names in each
        welcome (KAN-645). A store copy's folder is Chrome's and is never written: its own packaged files
        are used when they are this Apply's (bridge.Bridge.packaged)."""
        identity = extension.engine_identity()
        files = extension.generated(identity)
        if self.direct:
            extension.prepare(self.extension_dir / "vendor")
        else:  # replaced only while no Worker loads it, of this folder or another: a running one's code never changes
            extension.install(self.copy, files, replace=self.idle() and not extension.loaders(self.copy),
                              source=self.extension_dir)
        loaded = self.loaded_folder(worker).resolve()
        if not self.direct and loaded != self.copy.resolve() and extension.refresh(loaded, files, self.extension_dir):
            print(f"Updated the worker extension in {loaded} to this Apply's code: no running Chrome loads it.",
                  file=sys.stderr)  # a seed that registered another folder's copy (KAN-764)
        roots = {extension.vendor_set(loaded, files)}  # write-once: safe beside any Worker on that folder
        if loaded != self.copy.resolve() and not self.direct and not self._told_shared:
            self._told_shared = True
            print(f"Plain Workers load the worker extension from {loaded}, which changes under running Workers "
                  f"when it is updated. Run `uv run apply plain seed` again once no Worker runs: new Workers then "
                  f"load this folder's own copy ({self.copy}).", file=sys.stderr)
        self.bridge.folder = loaded
        self.bridge.vendor = roots.pop()  # one id: the same files
        self.bridge.packaged = extension.set_id(extension.packaged_files(files))  # a package with these built in
        self.bridge._engine = identity
        return identity

    def refresh(self, worker: int, others: bool = False) -> list[str]:
        """Before a new posting on running Worker `worker`: a new vendor set if the Fill engine on disk
        changed (vendor.use), and a reload of its extension if its code on disk changed since it started,
        unless `others` (another posting is open in it: a reload would drop its guards). Says what it did."""
        running = self.running.get(worker)
        if not running or running.connection.closed.is_set():
            return []
        said, before = [], self.bridge.vendor
        self.prepare(worker)
        alone = not others and set(self.running) == {worker}  # no other form or Worker loads its copy now
        folder = running.folder
        if folder and folder.resolve() == self.copy.resolve() and not self.direct:
            code = extension.code_hash(self.extension_dir)  # this Apply's own code, which the copy is made from
            if code != running.code and alone:
                extension.install(self.copy, extension.generated(self.bridge.engine), replace=True,
                                  source=self.extension_dir)
        elif folder:
            code = extension.code_hash(folder)  # a shared folder: what its code on disk is now
        if folder and code != running.code:
            if not alone:
                said.append("its worker extension's code changed on disk; it reloads once no other form is open in it")
            else:
                try:
                    running.connection, running.code = self.bridge.reload(worker), code  # extension.reload (KAN-643)
                    said.append("reloaded its worker extension: its code changed on disk")
                except (PortError, Refused, TimeoutError) as error:  # one that can't reload itself, or no hello
                    running.code = code
                    said.append(f"its worker extension's code changed on disk but didn't reload ({error})")
                return said
        if running.connection.vendor == PACKAGED:  # a store copy has no vendor sets: its built-in files stay
            held = getattr(running.connection, "engine_kept", None)
            keep_engine(running.connection)  # the engine is handed over again when the bundle on disk changed
            if getattr(running.connection, "engine_kept", None) != held:
                said.append(f"the Fill engine changed on disk: its pages load {self.bridge.engine['version']} now")
        elif self.bridge.vendor != before and running.connection.vendor:
            running.connection.call("vendor.use", root=self.bridge.vendor)
            running.connection.vendor = self.bridge.vendor
            said.append(f"the Fill engine changed on disk: its pages load {self.bridge.engine['version']} now")
        return said

    def install_host(self, worker: int, system: str = sys.platform, registry=None) -> Path:
        """Write the host's wrapper and manifest where Worker `worker`'s Chrome finds them (chrome_host: its profile's
        NativeMessagingHosts folder, or on Windows the one folder that the registry key names). Returns the manifest.
        The wrapper names no Worker and no channel: the host finds both from the Chrome that started it (host.py)."""
        hosts = chrome_host.folder(self.profile(worker), system)
        return chrome_host.install(extension.HOST_NAME,
                                   "Relays Apply's plain Worker extension to the Apply process on this computer",
                                   extension.EXTENSION_ORIGINS, host_command(), hosts, hosts / WRAPPER, system,
                                   registry)

    def launch(self, worker: int = 0) -> PlainWorker:
        """Start Worker `worker`'s Chrome and wait for its hello."""
        if worker in self.running:
            return self.running[worker]
        if self._no_hello and self._no_hello[0] == self.seed_stamp():  # the same seed: it would wait in vain
            raise TimeoutError(f"{self.no_hello(self._no_hello[1])}. Apply started no more Workers from that seed")
        profile = self.profile(worker)
        reclaim(profile)
        if chrome_pid(profile):
            raise ProfileInUse(f"{profile.name} {BUSY}")
        if self.kind == "chrome" and not self.seed.exists():
            raise FileNotFoundError(f"no seed profile at {self.seed}: run `uv run apply plain seed` once")
        if not profile.exists() and self.seed.exists():
            _copy(self.seed, profile)
        profile.mkdir(parents=True, exist_ok=True)
        _no_saved_passwords(profile)
        (profile / "DevToolsActivePort").unlink(missing_ok=True)
        # Chrome keeps an extension's service worker script across restarts, so an updated worker
        # extension would run its old code: drop the stored service workers (sites' re-register).
        shutil.rmtree(profile / "Default" / "Service Worker", ignore_errors=True)
        self.prepare(worker)  # into the folder its extension loads from too: its own vendor set
        self.bridge.forget(worker)  # no Chrome holds the profile now: a connection left is a stopped Chrome's
        self.bridge.start()
        self.install_host(worker)
        own(profile)
        with KEEPER.launching():
            process = start_in_background(self.arguments(worker), profile, self.profiles / f"plain-{worker + 1}.log")
        KEEPER.watch(process.pid)
        self._starting[worker] = process
        stamp, connection = self.seed_stamp(), None
        try:
            connection = self.bridge.wait_for(worker, HELLO_WAIT)
            self._no_hello = None  # a Worker said hello: a later one that doesn't waits its own HELLO_WAIT
            folder = self.loaded_folder(worker)
            if features(connection.hello) < SETS_FROM and not extension.guards_match(folder):
                # Code from before vendor sets, in a folder whose guards are another Apply's: guarding a page
                # would fail. The bridge reloaded it already if it could (KAN-643); it can't fill safely.
                raise OutOfDate(f"Browser {worker + 1}: {OUT_OF_DATE}. Its worker extension, in {folder}, is from "
                                f"before vendor sets and its guard files are another Apply's. Run `uv run apply "
                                f"plain seed` once no Worker runs, so Workers load this folder's own copy ({self.copy})")
            x, y = self.position(worker)
            try:
                connection.call("windows.create", left=x, top=y, width=WINDOW[0], height=WINDOW[1])
            except PortError:  # a seed's extension from before windows.create: a window all the same
                connection.call("tabs.create")
        except BaseException as error:
            _stop(process)
            KEEPER.forget(process.pid)
            if isinstance(error, TimeoutError) and self.kind == "chrome" and connection is None:
                self._no_hello = (stamp, worker)
                raise TimeoutError(self.no_hello(worker)) from None
            raise
        finally:
            self._starting.pop(worker, None)
        self._note_window_system(worker, process.pid)
        code = extension.code_hash(folder)
        self.running[worker] = PlainWorker(worker, profile, process, connection, folder, code)
        return self.running[worker]

    def _note_window_system(self, worker: int, pid: int) -> None:
        """On Linux, write into the Worker's log (plain-<k>.log) whether its Chrome runs on Wayland or X11: Apply
        accepts both and picks neither, and a report from a student's desktop needs to say which one ran."""
        if ran := window_system(pid):
            with (self.profiles / f"plain-{worker + 1}.log").open("a", encoding="utf-8") as log:
                log.write(f"Apply: this Worker's Chrome runs on {ran}\n")

    def stop(self, worker: int) -> None:
        """Stop Worker `worker`'s Chrome by its PID: the one this process started, no other."""
        running = self.running.pop(worker, None)
        if running:
            KEEPER.forget(running.pid)
            running.connection.close()
            _stop(running.process)

    def stop_all(self) -> None:
        """Stop every Worker's Chrome this process started, those still starting too (an app quit mid-launch). Each
        is asked to quit first (ask_to_quit), then each is waited for: a quit with many Chromes up waits STOP_WAIT
        once, not each."""
        processes = []
        for worker in list(self.running):
            if running := self.running.pop(worker, None):
                KEEPER.forget(running.pid)
                running.connection.close()
                processes.append(running.process)
        for worker, process in list(self._starting.items()):
            self._starting.pop(worker, None)
            KEEPER.forget(process.pid)
            processes.append(process)
        _stop_many(processes)
        self.bridge.stop()

    def show(self, worker: int) -> bool:
        """Bring Worker `worker`'s Chrome window to the front, as Lisul asked in the Apply window. On the Mac
        FocusKeeper brings it, so it stays in front as his app. On Windows and Linux there is no FocusKeeper,
        and the worker extension brings it (`windows.focus`), as it does on the Mac when FocusKeeper can't."""
        running = self.running.get(worker)
        if not running:
            return False
        if KEEPER.bring(running.pid):
            return True
        try:
            running.connection.call("windows.focus")
        except (PortError, OSError):  # an extension from before windows.focus, or a Worker gone (WorkerGone)
            return False
        return True

    def in_front(self, worker: int) -> bool:
        """Whether Worker `worker`'s Chrome window is the front app: Lisul is in it (KAN-855)."""
        running = self.running.get(worker)
        return bool(running) and KEEPER.front() == running.pid

    @contextmanager
    def open(self, url: str, worker: int = 0):
        """Worker `worker`'s page at `url`, as WorkerBrowsers.open gives one; the Worker stops after."""
        from apply.plain.page import PortPage

        running = self.launch(worker)
        try:
            page = PortPage.first(running.connection)
            page.goto(url)
            yield page
        finally:
            self.stop(worker)


class Chrome:
    """A Chrome that `open` started (the Mac), or one `reclaim` stops: its own PID (from chrome_pid), not open's.
    It keeps the process as psutil saw it then, with its start time. A Chrome that has ended may have its PID given
    to another program, and a bare PID would then be polled as running and sent SIGTERM, then SIGKILL (found in
    review, 2026-11-24). psutil refuses a reused PID: is_running() is False, and each signal raises."""

    def __init__(self, pid: int):
        self.pid = pid
        try:
            self._process: psutil.Process | None = psutil.Process(pid)
        except psutil.Error:  # gone already
            self._process = None

    def poll(self) -> int | None:
        return None if self._process is not None and self._process.is_running() else 0

    def send_signal(self, number: int) -> None:
        with suppress(psutil.Error):  # gone, or its PID went to another program
            if self._process is not None:
                self._process.send_signal(number)

    def kill(self) -> None:
        with suppress(psutil.Error):
            if self._process is not None:
                self._process.kill()  # psutil's: SIGKILL, or TerminateProcess on Windows, which has no SIGKILL

    def wait(self, timeout: float | None = None) -> int:
        deadline = time.monotonic() + (timeout if timeout is not None else 1e9)
        while self.poll() is None:
            if time.monotonic() > deadline:
                raise subprocess.TimeoutExpired(f"chrome {self.pid}", timeout)
            time.sleep(0.1)
        return 0


def start_in_background(arguments: list[str], profile: Path, log: Path, system: str = sys.platform,
                        popen: Callable[..., subprocess.Popen] = subprocess.Popen,
                        front: bool = False) -> "Chrome | subprocess.Popen":
    """Start Chrome (`arguments`, the binary first) so that it takes no one's focus, by each OS's own way.
    `front`: the seed's Chrome, which the user works in, comes forward instead.

    - macOS: through `open -g -n`, a new instance that is never activated: running the binary itself
      brings it forward. Its PID is then read from the profile's SingletonLock (a `Chrome`). Through
      `open`, Chrome is never this process's child: as the built app's child, macOS blamed WorkIt Auto
      Apply when Chrome's updater changed Google Chrome.app ("prevented from modifying apps", 2026-11-21).
    - Windows and Linux: the binary itself, as a plain background process, in a session (a process
      group on Windows) of its own, so a Ctrl-C in Apply's terminal never reaches it, as with `open`.
      The OS keeps it behind. The Popen is the process: it is stopped and reaped through it."""
    if system != "darwin":
        detached = {"creationflags": CREATE_NEW_PROCESS_GROUP} if system == "win32" else {"start_new_session": True}
        with log.open("ab") as out:
            return popen(arguments, stdin=subprocess.DEVNULL, stdout=out, stderr=out, **detached)
    app = Path(arguments[0]).parents[2]  # …/X.app/Contents/MacOS/X
    subprocess.run([OPEN, *([] if front else ["-g"]), "-n", "-a", str(app), "--stdout", str(log), "--stderr", str(log),
                    "--args", *arguments[1:]], check=True, stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.monotonic() + START_WAIT
    while (pid := chrome_pid(profile)) is None:
        if time.monotonic() > deadline:
            raise TimeoutError(f"no Chrome took {profile.name} within {START_WAIT:.0f} s of `open`")
        time.sleep(0.1)
    return Chrome(pid)


def own(profile: Path) -> None:
    """Note in `profile` that this Apply process starts its Chrome: its PID and when it started, so a later PID
    that the OS hands to another process is never taken for it."""
    me = psutil.Process()
    (profile / OWNER).write_text(json.dumps({"pid": me.pid, "started": me.create_time()}) + "\n", encoding="utf-8")


def _owner_alive(profile: Path) -> bool | None:
    """Whether the Apply that started `profile`'s Chrome still runs; None when no Apply noted it (a Chrome from
    before KAN-885, or one started some other way): not Apply's to judge."""
    try:
        owner = json.loads((profile / OWNER).read_text(encoding="utf-8"))
        pid, started = int(owner["pid"]), float(owner["started"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    try:
        return abs(psutil.Process(pid).create_time() - started) < 1.0
    except psutil.Error:
        return False


def orphan(profile: Path) -> int | None:
    """The PID of the Chrome holding `profile` if its Apply is gone. chrome_pid counts only a browser whose
    `--user-data-dir` is this very profile, so a stale lock's PID reused by another process (the student's own
    Chrome) never counts."""
    pid = chrome_pid(profile)
    return pid if pid is not None and _owner_alive(profile) is False else None


def reclaim(profile: Path) -> bool:
    """Stop the orphan Chrome holding `profile` (orphan), as Apply stops its own: ask it to quit, then kill it.
    Says whether it stopped one."""
    pid = orphan(profile)
    if pid is None:
        return False
    print(f"Closed {profile.name}'s Chrome: the Apply that opened it is gone.", file=sys.stderr)
    _stop(Chrome(pid))
    return True


def _copy(source: Path, profile: Path) -> None:
    shutil.rmtree(profile, ignore_errors=True)
    shutil.copytree(source, profile, symlinks=True, ignore=NOT_COPIED)


def ask_to_quit(process: "Chrome | subprocess.Popen", system: str = sys.platform) -> None:
    """Ask a Chrome to quit as a person would, so that it saves its settings and session cookies (P7). macOS and
    Linux: SIGTERM. On Windows every signal, Popen.terminate and psutil's terminate end a process at once, with
    no save, so `taskkill` with no /F asks its window to close, as a click on X does. That quits the seed's Chrome,
    which saves (measured, P7). It never quits a Worker's: kept alive (KEEP_ALIVE), it stays up with its
    window closed, so a Worker's stop on Windows (`_stop`) always waits STOP_WAIT and ends in the kill (P7 of
    docs/windows_desktop.md)."""
    if process.poll() is not None:
        return
    if system != "win32":
        process.send_signal(signal.SIGTERM)
        return
    # Still this process: a Popen holds its handle, so Windows gives its PID to no other; a Chrome checks its start
    # time (poll above), and the PID can't go to another process in the moment between.
    # taskkill is a console program: from the app, which has no console, it would flash one at each stop. The flag
    # goes by the OS this runs on, not `system`: macOS refuses creationflags, and the tests run this entry there.
    quiet = {"creationflags": CREATE_NO_WINDOW} if sys.platform == "win32" else {}
    subprocess.run([*TASKKILL, "/PID", str(process.pid)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, check=False, **quiet)


def _stop(process: "Chrome | subprocess.Popen", system: str = sys.platform) -> None:
    _stop_many([process], system)


def _stop_many(processes: list, system: str = sys.platform) -> None:
    """Ask each that still runs to quit (ask_to_quit), then kill each still running STOP_WAIT later."""
    running = [p for p in processes if p.poll() is None]
    for process in running:
        ask_to_quit(process, system)
    deadline = time.monotonic() + STOP_WAIT
    for process in running:
        try:
            process.wait(max(0.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            process.kill()
            with suppress(subprocess.TimeoutExpired):
                process.wait(5)


# Every PlainWorkers of this process: their Chromes run on their own (start_in_background), so an Apply that exits
# without its own stop (an exception, a signal the app turns into a quit, a crash in a run's thread) left them up.
_ALIVE: "weakref.WeakSet[PlainWorkers]" = weakref.WeakSet()


@atexit.register
def stop_everyone() -> None:
    """At this process's exit, stop every plain Worker's Chrome it started and still runs. A SIGKILL skips this: the
    next start reclaims those Chromes (reclaim_all)."""
    for workers in list(_ALIVE):
        try:
            workers.stop_all()
        except Exception as error:  # the next one still stops
            print(f"Couldn't stop the plain Workers in {workers.profiles}: {type(error).__name__}: {error}",
                  file=sys.stderr)


def reclaim_all(profiles: Path) -> list[Path]:
    """Stop each orphan Chrome on a plain Worker profile in `profiles` (reclaim): those a gone Apply left up. The
    profiles of a live Apply's are never touched. Returns the profiles whose Chrome it stopped."""
    return [p for p in sorted(profiles.glob("plain-[0-9]*")) if p.is_dir() and reclaim(p)]
