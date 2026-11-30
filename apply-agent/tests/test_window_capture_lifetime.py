"""The window-capture helper never outlives Apply or the Chrome it films (KAN-1003). Needs the Mac's Screen Recording
permission for the app the tests run in; without it the helper exits at once, so these skip rather than pass."""

import subprocess
import sys
import time

import pytest

from apply.plain import window_capture

pytestmark = pytest.mark.skipif(sys.platform != "darwin" or not window_capture.allowed(),
                                reason="needs macOS Screen Recording permission")


def gone(pid: int, within: float = 5) -> bool:
    end = time.monotonic() + within
    while time.monotonic() < end:
        if subprocess.run(["ps", "-p", str(pid)], capture_output=True).returncode != 0:
            return True
        time.sleep(0.2)
    return False


def test_the_helper_exits_once_the_chrome_it_films_is_gone():
    target = subprocess.Popen(["sleep", "60"])
    helper = subprocess.Popen([str(window_capture.helper()), "--pid", str(target.pid)], stdin=subprocess.PIPE,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(1.5)
        assert helper.poll() is None  # alive while its target is, stdin still open
        target.kill()
        target.wait()
        helper.wait(5)
    finally:
        helper.kill()
        target.kill()


def test_the_helper_exits_once_apply_is_gone_even_with_its_stdin_held_open():
    target = subprocess.Popen(["sleep", "60"])
    # A shell starts the helper with stdin from a pipe another process keeps open, then quits: the helper's parent
    # is gone but readLine never ends, the case that left helpers filming for hours.
    shell = subprocess.run(["sh", "-c", 'sleep 60 2>/dev/null | "$0" --pid "$1" >/dev/null 2>&1 & echo $!',
                            str(window_capture.helper()), str(target.pid)], capture_output=True, text=True)
    helper = int(shell.stdout.strip())
    try:
        assert gone(helper)
    finally:
        subprocess.run(["kill", str(helper)], capture_output=True)
        target.kill()
