"""Chrome's side of a native messaging host, played for tests that need no browser.

- `command(profile, *rest)`: a plain Worker's Chrome, for tests of how a host finds its Chrome (host.browser_of).
  A process with `--user-data-dir=<profile>` that runs `rest` through a process between them, as Chrome on Windows
  starts a .bat host through cmd.exe. Both pass on their stdin and stdout, and end when `rest` ends.
- FakeRegistry: the Windows registry, where Chrome there finds a host (chrome_host), as winreg. NoRegistry fails
  a test that touches a registry off Windows.
- `taskkill(record)`: Windows' taskkill (launcher.TASKKILL), which writes what it was asked into `record`.
- PYTHON: the interpreter for a stand-in found by its arguments, as one process."""

import contextlib
import sys

import pytest

# One process, as a Chrome is: on Windows a venv's python.exe is a launcher, which starts the interpreter as a second
# process with the same arguments, so a stand-in found by them (browsers.chrome_pid) would be found twice.
PYTHON = getattr(sys, "_base_executable", sys.executable)
SHELL = "import subprocess, sys; sys.exit(subprocess.call(sys.argv[1:]))"  # cmd.exe: no --user-data-dir
CHROME = f"import subprocess, sys; sys.exit(subprocess.call([sys.executable, '-c', {SHELL!r}, *sys.argv[2:]]))"


def command(profile, *rest: str) -> list[str]:
    return [PYTHON, "-c", CHROME, f"--user-data-dir={profile}", *rest]  # one process holds the profile: see PYTHON


def taskkill(record) -> tuple[str, ...]:
    return sys.executable, "-c", f"import sys; open({str(record)!r}, 'w').write(' '.join(sys.argv[1:]))"


class FakeRegistry:
    """winreg, as chrome_host uses it: the default values set, by key."""
    HKEY_CURRENT_USER, KEY_SET_VALUE, REG_SZ = "HKEY_CURRENT_USER", 2, 1

    def __init__(self):
        self.values = {}

    def CreateKeyEx(self, root, path, reserved, access):
        return contextlib.nullcontext((root, path))

    def SetValueEx(self, key, name, reserved, kind, value):
        self.values[(*key, name)] = (kind, value)

    def QueryValue(self, root, path):
        if (root, path, "") not in self.values:
            raise FileNotFoundError(path)
        return self.values[(root, path, "")][1]

    def DeleteKey(self, root, path):
        """As winreg's: only a key that is there and has no subkey."""
        if any(k[1].startswith(path + "\\") for k in self.values):
            raise PermissionError(f"{path} has subkeys")
        if not any(k[:2] == (root, path) for k in self.values):
            raise FileNotFoundError(path)
        self.values = {k: v for k, v in self.values.items() if k[:2] != (root, path)}


class NoRegistry:
    def __getattr__(self, name):
        pytest.fail("a registry call off Windows")
