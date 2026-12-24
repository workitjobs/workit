"""A command-line program by its full path, so it starts on every OS.

`subprocess` starts a bare name such as `npm` only when it is an `.exe` on Windows: npm itself, and `claude` when npm
installed it, are `npm.cmd` and `claude.cmd` there (`../docs/windows_desktop.md`, P11). `shutil.which` looks for each
of Windows' PATHEXT endings, so the full path it finds starts. On the Mac and Linux it finds the same file a bare name
would."""

import shutil


def program(name: str, path: str | None = None) -> str:
    """`name`'s full path on `path` (the PATH when None), or `name` itself when it isn't there: starting it then
    raises FileNotFoundError, as before, so each caller's "not installed" message still shows."""
    return shutil.which(name, path=path) or name
