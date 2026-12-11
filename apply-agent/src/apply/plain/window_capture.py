"""A plain Worker's own Chrome window, live, through macOS ScreenCaptureKit (KAN-635).

captureVisibleTab gives the tile about 2 frames a second (Chrome's quota per browser), and the
extension's screencast through its debugger (worker-extension/ops/screencast.js) gives 20 at the tab's CSS size. On the Mac
Apply films the Worker's window itself, at the screen's pixel scale, by its window ID: `window_capture.swift`, built once with swiftc into
~/Library/Caches/apply/, streams that window of the Worker's Chrome (found by its PID, and only
while macOS lists it with the shown tab's title: KAN-717) cropped to the tab's viewport, at the
screen's pixel scale, 30 frames a second, only when it changed.
Nothing is focused, raised or moved, and a covered window still streams.

It needs Screen Recording permission for the app Apply runs in (macOS gives it to the app at
the top of the process chain: Terminal, iTerm, Paradev, or Apply.app). Apply never asks for it
or changes it: without it, `allowed()` is False, the tile takes the extension's frames (its screencast), and
`PERMISSION` says where Lisul turns it on. `APPLY_TILE_CAPTURE=extension` forces that path, and off the Mac
the tile always takes it (`mode`).

The built app (W8, KAN-833) builds nothing: a student's Mac has no swiftc, so scripts/build_app.py compiles the
helper and ships it beside the app's program (BUNDLED), signed with the app. As the app's child process it has the
app's own Screen Recording permission, which first run asks for.
"""

import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import threading
from collections.abc import Callable
from functools import cache
from pathlib import Path

from apply.home import CODE
from apply.plain import host

SOURCE = Path(__file__).with_name("window_capture.swift")
BUNDLED_NAME = "window-capture"  # the built app's helper, beside its program (scripts/build_app.py)
BUNDLED = CODE / BUNDLED_NAME if "__compiled__" in globals() else None
CACHE = Path.home() / "Library" / "Caches" / "apply"
FPS = 30
QUALITY = 0.85
SETTINGS = "System Settings > Privacy & Security > Screen & System Audio Recording"
OFF = 3  # the helper's exit code without permission


def mode(system: str = sys.platform) -> str:
    """"native" (ScreenCaptureKit when allowed, the Mac's default) or "extension" ($APPLY_TILE_CAPTURE). Off the Mac
    it is always "extension": the helper is ScreenCaptureKit's, and the permission note names the app through `ps`,
    which Windows lacks, so every plain Worker's tile failed on each watch turn there (KAN-929)."""
    if system != "darwin" or os.environ.get("APPLY_TILE_CAPTURE") == "extension":
        return "extension"
    return "native"


@cache
def helper() -> Path | None:
    """The built helper, built now if its source changed; None without swiftc or if it won't build. The built app's
    is the one it ships (None if that is missing)."""
    if BUNDLED is not None:
        return BUNDLED if BUNDLED.is_file() else None
    built = CACHE / f"window-capture-{hashlib.sha256(SOURCE.read_bytes()).hexdigest()[:12]}"
    if built.exists():
        return built
    swiftc = shutil.which("swiftc")
    if not swiftc:
        return None
    CACHE.mkdir(parents=True, exist_ok=True)
    # Each process builds into its own file: test processes (pytest -n) build at once, and one's rename took the
    # shared .partial from under another's (nightly, 2026-11-14, KAN-841). The last rename wins; each is whole.
    partial = built.with_suffix(f".{os.getpid()}.partial")
    made = subprocess.run([swiftc, "-O", "-o", str(partial), str(SOURCE)], capture_output=True, text=True, encoding="utf-8")
    if made.returncode != 0:
        partial.unlink(missing_ok=True)
        return None
    partial.replace(built)
    return built


def allowed() -> bool:
    """Whether the app Apply runs in has Screen Recording permission (only looks, never asks)."""
    found = helper()
    return bool(found) and subprocess.run([str(found), "--check"], capture_output=True).returncode == 0


def running_app() -> str:
    """The app at the top of Apply's process chain, the one macOS asks permission for: "Terminal"."""
    pid, app = os.getpid(), ""
    for _ in range(30):
        found = subprocess.run(["ps", "-o", "ppid=,comm=", "-p", str(pid)], capture_output=True, text=True, encoding="utf-8").stdout.strip()
        if not found:
            break
        parent, command = found.split(None, 1)
        if ".app/" in command:
            app = command.split(".app/")[0].rsplit("/", 1)[-1]
        pid = int(parent)
        if pid <= 1:
            break
    return app


def permission_note() -> str:
    """The tile's one line when the permission is missing."""
    app = running_app() or "the app you run Apply from"
    return f"Sharper live tile: turn on {app} in {SETTINGS}, then quit and reopen {app}."


def chrome_of(host_pid: int | None) -> int | None:
    """The Chrome that started a Worker's native messaging host: the Worker's PID. The nearest browser above the host
    (host.browser_of), not its parent: Chrome on Windows starts the host's .bat through cmd.exe, and the tile's
    check that a connection is its Worker's own took cmd.exe for its Chrome on every Worker."""
    found = host.browser_of(host_pid) if host_pid else None
    return found[0] if found else None


# What Chrome may add after a tab's title in its window's title: " - Google Chrome", then " - <profile>". Only at the end,
# so a page that puts " - Google Chrome" in the middle of its own title gains nothing.
CHROME_SUFFIX = re.compile(r" - Google Chrome(?: for Testing)?(?: - [^…]{1,60})?$")
ENDS = 8  # characters an elided title must keep at each end of the tab's (KAN-717)


def title_matches(window: str, tab: str) -> bool:
    """Whether a Chrome window's title (`window`, as macOS lists it) is the title of `tab`, its shown tab
    (KAN-717). macOS may add " - Google Chrome…" and cut a long title in the middle with "…". A page sets its own
    title, so this is no proof on its own: an elided title must keep ENDS characters of each end, and the helper
    films a window only when exactly one of its Chrome's windows matches."""
    window, tab = " ".join((window or "").split()), " ".join((tab or "").split())
    if not window or not tab:
        return False
    if window == tab:
        return True
    window = CHROME_SUFFIX.sub("", window).strip()
    if window == tab:
        return True
    if window.count("…") != 1:
        return False
    head, tail = (part.strip() for part in window.split("…"))
    return len(head) >= ENDS and len(tail) >= ENDS and len(tab) > len(head) + len(tail) \
        and tab.startswith(head) and tab.endswith(tail)


class WindowStream:
    """One Worker's window, streamed: `aim` at its shown window, viewport and tab title, `on_frame(jpeg)` per
    frame. A frame goes on only while the helper says it films a window of `pid` whose title is the tab's
    (`verified`, KAN-717): never another Worker's window, nor this one showing another tab."""

    def __init__(self, pid: int, on_frame: Callable[[bytes], None], fps: int = FPS, quality: float = QUALITY):
        self.pid = pid
        self.status: dict = {}
        self.title = ""  # the title of the tab it was last aimed at
        self._on_frame = on_frame
        self._aimed = ""
        self._process = subprocess.Popen([str(helper()), "--pid", str(pid), "--fps", str(fps), "--quality", str(quality)],
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        threading.Thread(target=self._frames, name=f"window-capture-{pid}", daemon=True).start()
        threading.Thread(target=self._said, name=f"window-capture-{pid}-status", daemon=True).start()

    @property
    def alive(self) -> bool:
        return self._process.poll() is None

    @property
    def verified(self) -> bool:
        """Whether the helper last said it films a window of this Worker's Chrome titled as the tab it was aimed at."""
        status = self.status
        return status.get("pid") == self.pid and bool(status.get("window")) and title_matches(status.get("title", ""),
                                                                                                    self.title)

    def aim(self, window: dict, viewport: dict, title: str = "") -> None:
        """Stream the window at `window` ({left, top, width, height}) whose title is `title` (its shown tab's),
        cropped to `viewport` ({width, height}). Without a title it films nothing: it can't tell the window is this tab's."""
        title = " ".join(str(title or "").split())
        line = " ".join(str(v) for v in (window["left"], window["top"], window["width"], window["height"],
                                         viewport["width"], viewport["height"])) + f" {title}\n"
        if line == self._aimed or not self.alive or not title:
            return
        self._aimed, self.title = line, title
        try:
            self._process.stdin.write(line.encode())
            self._process.stdin.flush()
        except OSError:
            pass

    def close(self) -> None:
        try:
            self._process.stdin.close()
            self._process.wait(2)
        except (OSError, subprocess.TimeoutExpired):
            self._process.kill()  # this helper only: Apply started it
            self._process.wait(2)

    def _frames(self) -> None:
        out = self._process.stdout
        while (head := out.read(4)) and len(head) == 4:
            frame = out.read(struct.unpack(">I", head)[0])
            if frame.startswith(b"\xff\xd8") and self.verified:
                self._on_frame(frame)

    def _said(self) -> None:
        for line in self._process.stderr:
            try:
                self.status = json.loads(line)
            except ValueError:
                pass
