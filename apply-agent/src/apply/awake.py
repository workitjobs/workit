"""Keep the computer awake while a run goes (KAN-885), so it never sleeps mid-form.

On the Mac, `caffeinate -dims -w <Apply's PID>`: no display, idle or system sleep (system sleep on AC power only, as
macOS allows) and the disk stays up. `-w` ends it with Apply however Apply ends, a crash or SIGKILL too, and the run's
end stops it at once. On Windows, SetThreadExecutionState (KAN-929's P11): the system and the display stay on while
the thread that asked runs, and Windows clears it when that thread ends, a crash too. It is one call through ctypes,
so no library. On Linux, `systemd-inhibit` holds logind's idle and sleep locks (KAN-1096) while `tail --pid=<Apply's
PID>` runs, which ends with Apply however Apply ends, as `-w` does. The desktop's idle daemon decides whether to read
those locks: hypridle does unless its config says not to, and swayidle reads only Sway's own. GNOME's screen lock
reads neither, so a run also asks the desktop itself (linux_desktop.hold_screen; docs/linux_desktop.md, L8).
"""

import os
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from apply import linux_desktop

CAFFEINATE = "/usr/bin/caffeinate"
# SetThreadExecutionState's flags: keep this state till it changes, and keep the system and the display on.
ES_CONTINUOUS, ES_SYSTEM_REQUIRED, ES_DISPLAY_REQUIRED = 0x80000000, 0x00000001, 0x00000002


def command(system: str = sys.platform, pid: int | None = None) -> list[str] | None:
    """The command that keeps this OS awake while process `pid` (default: this one) runs, or None."""
    if system == "win32":  # a call, not a command: execution_state
        return None
    if system == "darwin":
        return [CAFFEINATE, "-dims", "-w", str(pid or os.getpid())]
    return ["systemd-inhibit", "--what=idle:sleep", "--mode=block", "--who=WorkIt", "--why=Filling application forms",
            "tail", f"--pid={pid or os.getpid()}", "-f", "/dev/null"]


def execution_state(flags: int) -> int:
    """Windows' SetThreadExecutionState for this thread: the state before, or 0 when Windows refused."""
    import ctypes

    call = ctypes.windll.kernel32.SetThreadExecutionState
    call.argtypes, call.restype = [ctypes.c_uint], ctypes.c_uint
    return call(flags)


@contextmanager
def awake(system: str = sys.platform, popen: Callable[..., subprocess.Popen] = subprocess.Popen,
          state: Callable[[int], int] = execution_state,
          screen: Callable[[], Callable[[], None]] = linux_desktop.hold_screen) -> Iterator[None]:
    """The computer stays awake inside this block. A keep-awake that can't start never stops the run."""
    if system == "win32":
        if not state(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED):
            print("Couldn't keep Windows awake: it may sleep during the run.", file=sys.stderr)
        try:
            yield
        finally:
            state(ES_CONTINUOUS)  # sleep as usual again
        return
    release = screen() if system not in ("darwin", "win32") else None
    arguments = command(system)
    process = None
    if arguments:
        try:
            process = popen(arguments, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as error:
            computer = "Mac" if system == "darwin" else "computer"
            print(f"Couldn't keep the {computer} awake ({error}): it may sleep during the run.", file=sys.stderr)
    try:
        yield
    finally:
        if release:
            release()
        if process is not None:
            if system != "darwin" and process.poll() is not None:  # logind refused the locks, or there is no logind
                print("Couldn't keep the computer awake (systemd-inhibit stopped): it may have slept during the run.",
                      file=sys.stderr)
            process.terminate()
            try:
                process.wait(5)
            except subprocess.TimeoutExpired:
                process.kill()
