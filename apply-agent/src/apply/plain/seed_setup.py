"""`apply plain seed`: the guided setup of the plain seed profile (KAN-677).

Branded Chrome takes the worker extension only by the user's own clicks: Developer mode and Load
unpacked (the extension asks for no user scripts since KAN-839, so there is no Allow User Scripts
switch to turn on). This wizard opens the page, puts the folder's path on the clipboard,
shows the folder in the OS's file manager, and then watches the seed's preference files until each
step is saved.
It only reads those files, and it never clicks a chrome:// page.

The Chrome Web Store install needs none of this (W6); this guide stays as the fallback. Its calls
work on every OS (W4): the Chrome finder's Chrome, pyperclip for the clipboard and psutil for a
process's arguments. Only showing a folder has an entry for each OS (`Desk.reveal`), and the words for
each OS's file manager and keys (`WORDS`, P8).

Chrome writes a change to disk about 10 s after the click (measured on Chrome for Testing), and only
a clean exit writes the rest: SIGTERM saves, SIGKILL loses it (measured on both Chromes). So Apply
asks the seed's Chrome to quit (`launcher.ask_to_quit`: SIGTERM, or on Windows `taskkill` with no /F),
never kills it, reads the files again, and says "done" only after a real Worker, copied from the seed,
says hello.
"""

import os
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

import pyperclip

from apply import linux_desktop
from apply.adapters import SetupError
from apply.browsers import ProfileInUse, chrome_pid, window_system
from apply.chrome_finder import NO_CHROME
from apply.plain import extension
from apply.plain.bridge import BridgeBusy, Refused
from apply.plain.launcher import (
    BRANDED,
    FLAGS,
    Chrome,
    PlainWorkers,
    ask_to_quit,
    developer_mode,
    start_in_background,
)

# Chrome 157 opens no chrome:// page named on its command line (a New Tab instead, 2026-11-21), so the user opens
# it: its address goes on the clipboard, and the step says to paste it in the address bar.
EXTENSIONS_PAGE = "chrome://extensions"
DETAILS_PAGE = f"{EXTENSIONS_PAGE}/?id={extension.EXTENSION_ID}"
# Two lines the window reads (first_run.FirstRun.stage, window/src/first-run.tsx): Chrome is on its way, and a step
# the user can do now. REVEALED is the third: the folder is there to drag.
OPENING = "Opening Chrome."
NOW = "Now: "
REVEALED = "Your file manager shows the folder."
POLL = 1.0  # s between two reads of the preference files
NUDGE = 45.0  # s on one step before Apply says what may have gone wrong
QUIT_WAIT = 15.0  # s from the ask to quit to telling the user that Chrome is still up
OPEN_WAIT = 20.0  # s from opening Chrome to its holding the seed profile

# Each OS's file manager and keys, as the steps name them (P8; Linux: L7 of docs/linux_desktop.md, where the
# folder picker's button has a name of its own on each desktop). `typed` is `go` with no clipboard, which only a
# Linux with no clipboard tool lacks. Home first: GTK's picker opens on Recent, where it takes a typed path but not
# Enter, and Open stays off (Chrome 159, 2026-12-22).
WORDS = {
    "darwin": {"files": "Finder", "go": "press Cmd+Shift+G, Cmd+V, Return, then click Select", "enter": "Return",
               "quit": "quit that Chrome with Cmd+Q"},
    "win32": {"files": "File Explorer", "go": "press Ctrl+L, Ctrl+V, Enter, then click Select Folder",
              "enter": "Enter", "quit": "choose Exit in that Chrome's three-dot menu"},
    "linux": {"files": "your file manager",
              "go": "click Home at its left, press Ctrl+L, Ctrl+V, Enter, then click Open or Select if it is still up",
              "typed": "click Home at its left, press Ctrl+L, type the path below, press Enter, then click Open or "
                       "Select if it is still up",
              "enter": "Enter", "quit": "choose Exit in that Chrome's three-dot menu"},
}

# The steps, in the order the user does them. Each problem below belongs to one of them.
DEVELOPER, EXTENSION = "Developer mode", "Load unpacked"
ORDER = (DEVELOPER, EXTENSION)
DONE = {DEVELOPER: "Developer mode is on.",
        EXTENSION: "The worker extension is registered from the right folder."}


@dataclass(frozen=True)
class SeedState:
    """What the seed's preference files say now."""

    developer: bool = False
    path: str | None = None  # the folder the worker extension is registered from
    disabled: bool = False  # its card's switch is off, or Chrome turned it off


@dataclass(frozen=True)
class Problem:
    """The first step that isn't saved yet, and how it is wrong."""

    step: str
    kind: str  # "developer", "no_extension", "wrong_folder" or "disabled"
    path: str | None = None  # wrong_folder: the folder that is registered


def read_state(seed: Path) -> SeedState:
    """Read the seed's preference files. It only reads: nothing here opens a file to write."""
    entry = extension.registration(seed) or {}
    return SeedState(developer=developer_mode(seed), path=entry.get("path"),
                     disabled=bool(entry.get("disable_reasons")))


def first_problem(state: SeedState, folder: Path) -> Problem | None:
    """The first step `state` hasn't saved, with the extension expected from `folder`. None: all done."""
    if not state.developer:
        return Problem(DEVELOPER, "developer")
    if not state.path:
        return Problem(EXTENSION, "no_extension")
    if Path(state.path).resolve() != folder.resolve():
        return Problem(EXTENSION, "wrong_folder", state.path)
    if state.disabled:
        return Problem(EXTENSION, "disabled")
    return None


def words(system: str = sys.platform) -> dict[str, str]:
    return WORDS.get(system, WORDS["linux"])


def no_clipboard(env: Mapping[str, str] = os.environ) -> str:
    """What to say when Linux has no tool that reaches the clipboard: the one this session needs."""
    tool = "wl-clipboard" if env.get("WAYLAND_DISPLAY") else "xclip"
    return f"Apply can't reach the clipboard. Install {tool}, or type the address and the path that each step shows."


def instruction(problem: Problem, folder: Path, system: str = sys.platform, copied: bool = True) -> str:
    """What the user does now, for each problem, in `system`'s words. `copied`: what the step needs is on the
    clipboard. The window reads the folder from the "Folder" line (window/src/first-run.tsx, folderOf)."""
    said = words(system)
    go = said["go"] if copied else said.get("typed", said["go"])
    load = (f"Drag it from {said['files']} onto the Extensions page, and drop it once the page says 'Drop to install'. "
            f"Or click Load unpacked, {go}.\n"
            f"  Folder{' (on your clipboard)' if copied else ''}: {folder.resolve()}")
    page = f"paste {EXTENSIONS_PAGE} (it is on your clipboard)" if copied else f"type {EXTENSIONS_PAGE}"
    return {
        "developer": (f"Open the Extensions page: in the Chrome window that opened, {page} into the address bar and "
                      f"press {said['enter']}. Then turn on Developer "
                      "mode: the switch at the top right of the Extensions page."),
        "no_extension": f"No extension yet. Add the worker extension. {load}",
        "wrong_folder": f"Wrong folder. The Apply Worker card loads from {problem.path}. Click Remove on that card, "
                        f"then add it again from the right folder. {load}",
        "disabled": "The Apply Worker card is turned off. Turn on the switch on that card.",
    }[problem.kind]


def nudge(problem: Problem, copied: bool = True) -> str:
    """What to say when a step stays unsaved for NUDGE s."""
    if problem.kind in ("no_extension", "wrong_folder"):
        return ("Apply still doesn't see the extension. Chrome saves a change in about 10 s. If the folder picker "
                f"closed or Chrome showed an error, do this step again.{' The path is on your clipboard again.' if copied else ''}")
    return f"Apply still doesn't see {problem.step} saved. Chrome saves a change in about 10 s. Check the switch again."


def _press_return() -> bool:
    try:
        input()
    except EOFError:
        return False
    return True


def reveal(path: Path, system: str = sys.platform) -> None:
    """Show `path` in the OS's file manager, selected where the OS can: no library does this on every OS.
    macOS: Finder (`open -R`). Windows: File Explorer (`explorer /select,`). Linux: its parent folder in the
    desktop's file manager, or NoFileManager, which names the folder (linux_desktop.open_folder)."""
    if system == "darwin":
        command: list[str] | str = ["open", "-R", str(path)]
    elif system == "win32":  # one string: Explorer reads /select, only outside the quotes, and Python quotes
        command = f'explorer /select,"{path}"'  # a whole argument that holds a space (C:\Users\Jane Doe\...)
    else:
        linux_desktop.open_folder(path.parent)
        return
    subprocess.run(command, check=system == "darwin")  # explorer's exit code is 1 even when it opens


@dataclass
class Desk:
    """What the wizard does outside its own files. Tests give fakes."""

    seed: Path
    binary: Path | None = BRANDED

    def open_chrome(self, url: str, system: str = sys.platform) -> None:
        """The seed's Chrome, in front: the user works in it. A running one takes a new tab. Started by each OS's own
        way (launcher.start_in_background): on the Mac never as this process's child. `url` is a chrome:// page,
        which Chrome 157 doesn't open from its command line: the steps have the user paste it."""
        try:
            start_in_background([str(self.binary), f"--user-data-dir={self.seed}", *FLAGS, url], self.seed,
                                self.seed.with_suffix(".log"), system, front=True)
        except TimeoutError:  # its wait for the profile's lock: the setup's own error, which the CLI and window say
            raise SetupError(f"Chrome did not open the seed profile within {OPEN_WAIT:.0f} s: {self.seed}") from None

    def copy(self, text: str) -> bool:
        """Put `text` on the clipboard (pyperclip: every OS). False on a Linux with no clipboard tool: the wizard
        then says so, and to type it."""
        try:
            pyperclip.copy(text)
        except pyperclip.PyperclipException:
            return False
        return True

    reveal = staticmethod(reveal)

    def chrome(self) -> int | None:
        """The PID of the Chrome that runs this seed. chrome_pid takes the lock's PID only while its arguments
        prove that it is this Chrome, not another program with a reused PID or a dead process that nothing has
        reaped."""
        return chrome_pid(self.seed)

    def terminate(self, pid: int, system: str = sys.platform) -> None:
        """Ask the seed's Chrome to quit, so that it saves: never a kill."""
        ask_to_quit(Chrome(pid), system)


@dataclass
class Wizard:
    workers: PlainWorkers
    desk: Desk | None = None
    out: Callable[[str], None] = print
    ask_again: Callable[[], bool] = _press_return  # False: the user stops
    sleep: Callable[[float], None] = time.sleep
    clock: Callable[[], float] = time.monotonic
    system: str = sys.platform  # whose words the steps say

    def __post_init__(self) -> None:
        self.desk = self.desk or Desk(self.seed)
        self._told_no_clipboard = False

    @property
    def seed(self) -> Path:
        return self.workers.seed

    @property
    def folder(self) -> Path:
        return self.workers.copy

    def problem(self) -> Problem | None:
        return first_problem(read_state(self.seed), self.folder)

    def run(self) -> bool:
        """The whole setup. True only after a real Worker, copied from the seed, said hello."""
        if not self.workers.idle():
            raise ProfileInUse(f"a plain Worker of {self.workers.profiles} is running: seed once none runs")
        self.seed.mkdir(parents=True, exist_ok=True)
        self.workers.prepare()  # this profiles folder's own copy of the extension, to load (KAN-645)
        try:
            return self._steps()
        except KeyboardInterrupt:
            self.out("Stopped. Apply quits the seed's Chrome so that what you did is saved. Run this again to go on.")
            self._quit(wait=False)
            return False

    def _steps(self) -> bool:
        self.out(f"Setting up the seed profile: {self.seed}")
        self.out("Apply only watches. The clicks are yours. Chrome saves each one in about 10 s, and Apply shows it here.")
        while True:
            self._guide()
            self._quit()
            if problem := self.problem():  # what a clean exit really saved
                self.out(f"{problem.step} did not save when Chrome quit. Do that step again.")
                continue
            self.out("Saved. Starting one real Worker to check.")
            if not (failed := self._worker_says()):
                self._tell_old_workers()
                return True
            self.out(f"Not done yet. {failed}")
            self.desk.open_chrome(DETAILS_PAGE)
            page = "paste the address on your clipboard" if self._copy(DETAILS_PAGE) else f"type {DETAILS_PAGE}"
            enter = words(self.system)["enter"]
            self.out(f"Check the Apply Worker card and its switch: in the Chrome that opened, {page} "
                     f"into the address bar and press {enter}. "
                     f"Then press {enter} here to try again, or Ctrl-C to stop.")
            if not self.ask_again():
                self._quit(wait=False)
                return False
            self._quit()

    def _guide(self) -> None:
        """Show one step at a time until the files show all of them, with Chrome open for as long as one is left."""
        shown, since, nudged, was_open = None, self.clock(), False, False
        while True:
            problem = self.problem()
            if problem is None:
                if shown:
                    self.out(f"Done: {DONE[shown.step]}")
                return
            if self.desk.chrome() is None:
                if was_open:
                    self.out(f"Chrome closed before {problem.step} was saved. Apply opens it again.")
                    shown = None  # show the step again
                self._open(problem)
            was_open = True
            if problem != shown:
                self._show(problem, shown)
                shown, since, nudged = problem, self.clock(), False
            elif not nudged and self.clock() - since > NUDGE:
                nudged = True
                loads = problem.kind in ("no_extension", "wrong_folder")
                self.out(nudge(problem, copied=loads and self._copy(str(self.folder.resolve()))))
            self.sleep(POLL)

    def _open(self, problem: Problem) -> None:
        self.out(OPENING)
        self.desk.open_chrome(EXTENSIONS_PAGE)
        deadline = self.clock() + OPEN_WAIT
        while self.desk.chrome() is None:
            if self.clock() > deadline:
                raise SetupError(f"Chrome did not open the seed profile within {OPEN_WAIT:.0f} s: {self.seed}")
            self.sleep(POLL)

    def _show(self, problem: Problem, last: Problem | None) -> None:
        if last and ORDER.index(problem.step) < ORDER.index(last.step):
            self.out(f"{problem.step} did not stick. Do that step again.")
        elif last and problem.step != last.step:
            self.out(f"Done: {DONE[last.step]}")
        loads = problem.kind in ("no_extension", "wrong_folder")
        copied = True  # a step with nothing to copy
        if problem.kind == "developer":
            copied = self._copy(EXTENSIONS_PAGE)
        elif loads:
            copied = self._copy(str(self.folder.resolve()))
        self.out(f"{NOW}{instruction(problem, self.folder, self.system, copied)}")
        if loads:
            try:
                self.desk.reveal(self.folder.resolve())
            except linux_desktop.NoFileManager as error:  # the user opens it by hand: the setup goes on
                self.out(str(error))
            else:
                self.out(REVEALED)

    def _copy(self, text: str) -> bool:
        """Put `text` on the clipboard. The first time it can't, say how to fix that."""
        copied = self.desk.copy(text)
        if not copied and not self._told_no_clipboard:
            self._told_no_clipboard = True
            self.out(no_clipboard())
        return copied

    def _quit(self, wait: bool = True) -> None:
        """Ask the seed's Chrome to quit, so that it saves. Never a kill: that loses unsaved changes."""
        if (pid := self.desk.chrome()) is None:
            return
        self.out("Quitting the seed's Chrome.")
        self.desk.terminate(pid)
        deadline, told = self.clock() + QUIT_WAIT, False
        while wait and self.desk.chrome() is not None:
            if not told and self.clock() > deadline:
                told = True
                self.out(f"Chrome is not quit yet (PID {pid}). A dialog or the folder picker may be open. Close it, "
                         f"then {words(self.system)['quit']}. Apply waits.")
            self.sleep(POLL)

    def _worker_says(self) -> str | None:
        """Start one real Worker from the seed, on a new profile, so that an old Worker profile can't answer for
        it. It goes after the check. Returns what is wrong, or None when it said hello."""
        worker = 0
        while self.workers.profile(worker).exists():
            worker += 1
        try:
            running = self.workers.launch(worker)
            hello, ran = running.connection.hello, window_system(running.pid)
        except (TimeoutError, Refused, BridgeBusy, SetupError, OSError) as error:
            return f"The Worker did not say hello: {error}"
        finally:
            self.workers.stop(worker)
            self.workers.bridge.stop()
            shutil.rmtree(self.workers.profile(worker), ignore_errors=True)
            (self.workers.profiles / f"plain-{worker + 1}.log").unlink(missing_ok=True)
        self.out(f"Done: a real Worker said hello with extension {hello.get('extension')}"
                 f"{f' (Chrome on {ran})' if ran else ''}.")
        return None

    def _tell_old_workers(self) -> None:
        old = sorted(p.name for p in self.workers.profiles.glob("plain-[0-9]*") if p.is_dir())
        if old:
            self.out(f"These Worker profiles keep their old setup until you delete them: {', '.join(old)}. "
                     "New Worker profiles copy this seed.")


def run(profiles: Path | None = None, out: Callable[[str], None] = print) -> bool:
    """`apply plain seed`, with branded Chrome."""
    workers = PlainWorkers(profiles, kind="chrome")
    if BRANDED is None or not BRANDED.exists():
        raise SetupError(f"{NO_CHROME}, then run this again")
    return Wizard(workers, out=out).run()
