"""WorkIt Auto Apply's version on Linux (KAN-1102, docs/linux_desktop.md): is this app old, or replaced under itself?

The package manager updates a Linux app, so nothing here downloads or replaces a file. (On the Mac Sparkle does both:
apply.updates. This does nothing there.) `state` finds, first to last:
- "restart": the package manager replaced or removed the app's files since it opened. The app keeps from its launch its
  version and which file VERSION was (the one-line file the build puts beside the program), since two package releases
  can carry one version. Never in the Nix store: a new version is a new path there, and `nix store optimise` gives
  a file that didn't change a new inode.
- "required": the app is below WorkIt's minimum version.
- "ready": it is below the newest version.
The first two stop Start (Bridge.start asks `refusal`); the window shows all three (Bridge.update). WorkIt answers
both versions (GET /apply-app/versions). When it can't be reached, or its answer can't be read, there is no version to
compare with, and Start goes on: only "restart", which asks no one, still stops it.
"""

import platform
import sys
import time
from collections.abc import Callable
from pathlib import Path

from apply import build, home, workit
from apply.engine_download import app_version

PACKAGED = Path("/opt/workit-auto-apply")  # where the .deb, the .rpm and the AUR package put the app
NIX_STORE = Path("/nix/store")
WAIT = 5.0  # seconds Start waits for WorkIt's versions
KEPT = 60.0  # seconds an answer is used again: links that wait try Start every 2 s (Bridge._take_inbox)

RUN = "To update, run this in a terminal, then quit WorkIt and open it again:"
# Each distro's own command, by an ID or ID_LIKE of /etc/os-release.
COMMANDS = {
    "debian": "sudo apt update && sudo apt install --only-upgrade workit-auto-apply",
    "fedora": "sudo dnf upgrade --refresh workit-auto-apply",
    "arch": "yay -S workit-auto-apply-bin",
}
HINTS = {"arch": "To update, run this in a terminal (or your own AUR helper's command), then quit WorkIt and open it again:"}
# Nix names a profile entry after the flake URL's `dir`, never the package.
NIX = ("To update, run this in a terminal, or update WorkIt's flake input and rebuild if your NixOS configuration "
       "installs it. Then quit WorkIt and open it again:", "nix profile upgrade apply-agent")
TARBALL = ("To update, download WorkIt again from workitjobs.ai, put its folder in place of this one, then quit WorkIt "
           "and open it again.", "")


def how(folder: Path, release: dict[str, str]) -> tuple[str, str]:
    """How this copy, in `folder`, is updated on the distro `release` (os-release's fields): a sentence, and the command
    it names or "". A folder no package uses is the tarball's, which no package manager updates."""
    if folder.is_relative_to(NIX_STORE):
        return NIX
    if folder == PACKAGED:
        for distro in (release.get("ID", ""), *release.get("ID_LIKE", "").split()):
            name = "debian" if distro == "ubuntu" else distro
            if name in COMMANDS:
                return HINTS.get(name, RUN), COMMANDS[name]
    return TARBALL


def number(text: str) -> tuple[int, ...]:
    """'0.2' as (0, 2, 0, 0), so 0.10 is above 0.9. ValueError for any other text."""
    parts = tuple(int(part) for part in text.strip().split("."))
    return parts + (0,) * (4 - len(parts))


def _os_release() -> dict[str, str]:
    try:
        return platform.freedesktop_os_release()
    except OSError:
        return {}


class VersionCheck:
    """Made as the window opens, so `_opened` is the version that runs, whatever is on the disk later."""

    def __init__(self, client: workit.WorkIt, system: str = sys.platform, folder: Path = home.CODE,
                 opened: Callable[[], str] = app_version, release: Callable[[], dict[str, str]] = _os_release,
                 clock: Callable[[], float] = time.monotonic):
        self._on = build.STUDENT and system == "linux"  # a checkout is updated with git
        self._client, self._folder, self._release, self._clock = client, folder, release, clock
        self._opened = opened() if self._on else ""
        self._file = self._identity() if self._on else None  # the VERSION file as the app opened, None with none
        self._answer: tuple[float, dict] | None = None  # WorkIt's last answer, and when it came

    def state(self) -> dict:
        """{} when there is nothing to say, else {kind, words, command}: `command` is "" when there is none to run."""
        if not self._on:
            return {}
        if self._replaced():
            return {"kind": "restart", "command": "",
                    "words": "WorkIt's files changed while it was open. Quit WorkIt and open it again to start applications."}
        try:
            versions = self._versions()
            mine, newest, minimum = (number(v) for v in (self._opened, versions["newest"], versions["minimum"]))
        except Exception as error:  # WorkIt not reached, or an answer of another shape: it never stops a Start
            print(f"Couldn't check the app's version ({type(error).__name__}: {error})", file=sys.stderr)
            return {}
        if mine >= newest and mine >= minimum:
            return {}
        hint, command = how(self._folder, self._release())
        if mine < minimum:
            return {"kind": "required", "words": f"This version of WorkIt is too old to start applications. {hint}",
                    "command": command}
        return {"kind": "ready", "words": f"WorkIt {versions['newest'].strip()} is ready. {hint}", "command": command}

    def refusal(self) -> str:
        """Why Start can't go on, in the same words as the window's, or ""."""
        found = self.state()
        return "" if found.get("kind") in (None, "ready") else f"{found['words']} {found['command']}".strip()

    def _identity(self) -> tuple[int, int] | None:
        """Which file VERSION is: a package manager writes a new one (its inode), whose time can be the old one's."""
        try:
            found = (self._folder / "VERSION").stat()
        except OSError:
            return None
        return found.st_ino, found.st_mtime_ns

    def _replaced(self) -> bool:
        if self._folder.is_relative_to(NIX_STORE):
            return False
        if self._file is not None and self._identity() != self._file:  # another file, or none now
            return True
        try:
            return (self._folder / "VERSION").read_text(encoding="utf-8").strip() != self._opened
        except (OSError, ValueError):  # none as the app opened, and none now
            return False

    def _versions(self) -> dict:
        now = self._clock()
        if self._answer is None or now - self._answer[0] > KEPT:
            self._answer = None
            self._answer = (now, self._client.call("GET", "/apply-app/versions", timeout=WAIT)["linux"])
        return self._answer[1]
