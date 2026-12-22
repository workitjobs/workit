"""The workit-auto-apply:// link WorkIt's sign-in page opens, taken by a Mac app that isn't the built bundle (W5, W8).

macOS hands a link's scheme only to an app bundle that claims it, and `uv run apply app` is a Python process, not a
bundle. So, before the sign-in page opens, `ready` makes a small helper bundle of its own in the data folder (an
AppleScript applet, osacompile's), which claims the scheme and writes the link it is handed to INBOX, readable by
this user alone; the window takes it from there (`take`) and trades its code (app_window.Bridge.take_link). The
student presses Open WorkIt Auto Apply and the window signs in, with nothing to paste.

The helper only carries the link: its code is bound to this sign-in's PKCE challenge, so a link another program wrote
to INBOX trades for nothing (workit.trade). Pasting the code still works where the helper can't be made (not a Mac,
a data folder in a temp folder, where LaunchServices won't look for apps).

The built app (W8, KAN-833) needs no helper: its own Info.plist claims the scheme (scripts/build_app.py), so macOS
opens the app itself and hands it the link as an Apple event, which `listen` takes on the main thread and keeps in
memory for `take` (`hand`). No file holds it.

The built app on Linux and Windows is started a second time for the link, as the program's one argument (Linux: the
package's .desktop file claims the scheme, `Exec=workit-auto-apply %u`; KAN-1093, L3 of docs/linux_desktop.md). That
process only `deliver`s the link to INBOX and exits (scripts/app_entry.py): no window, no keychain, no network. The
open window takes it from there, as a checkout's does. INBOX's contract: one link, UTF-8, put there whole by a rename,
readable by this user alone; the newest link wins, and `take` reads it once, only from a plain file of this user's.
"""

import contextlib
import os
import stat
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from apply.home import HOME, in_temp

SCHEME = "workit-auto-apply"
BUNDLED = "__compiled__" in globals()  # the built app, which claims SCHEME itself
GURL = int.from_bytes(b"GURL", "big")  # the Apple event's class and id: open this URL (kInternetEventClass, kAEGetURL)
DIRECT = int.from_bytes(b"----", "big")  # the event's URL (keyDirectObject)
_lock = threading.Lock()
_handed: str | None = None  # the built app's link, from `hand` till `take`
_listener = None  # the built app's event handler, kept: the event manager holds no reference to it
HELPER = HOME / "WorkIt Auto Apply Sign-In.app"
INBOX = HOME / "sign-in-link"
LONGEST = 4096  # bytes of a link: WorkIt's is under 200
LSREGISTER = ("/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/"
              "lsregister")
# The applet: one handler, for the link macOS hands it. umask 077: the link's code is the student's.
SCRIPT = """on open location theURL
\tdo shell script "umask 077; printf %s " & quoted form of theURL & " > " & quoted form of "{inbox}"
end open location
"""
# Info.plist's keys: its own id, no Dock icon, and the scheme it claims.
PLIST = (("CFBundleIdentifier", "-string", "ai.workitjobs.autoapply.signin"),
         ("LSUIElement", "-bool", "true"),
         ("CFBundleURLTypes", "-json", f'[{{"CFBundleURLName": "WorkIt Auto Apply sign-in", "CFBundleURLSchemes": ["{SCHEME}"]}}]'))


def ready() -> bool:
    """The helper made (once, or again when its inbox moved) and registered with LaunchServices; False where it
    can't be, and then the student pastes the code. The built app claims the scheme itself: on Linux its package does,
    so there this asks the desktop."""
    if BUNDLED:
        return sys.platform != "linux" or _claimed()
    if sys.platform != "darwin" or in_temp(HOME):
        return False
    stamp = HELPER / "Contents" / "inbox"  # which INBOX the applet writes to
    try:
        if not (stamp.is_file() and stamp.read_text(encoding="utf-8") == str(INBOX)):
            HOME.mkdir(parents=True, exist_ok=True)
            subprocess.run(["osacompile", "-o", str(HELPER), "-e", SCRIPT.format(inbox=INBOX)],
                           check=True, capture_output=True, timeout=60)
            plist = HELPER / "Contents" / "Info.plist"
            for key, kind, value in PLIST:
                subprocess.run(["plutil", "-replace", key, kind, value, str(plist)], check=True, capture_output=True)
            # The edit broke osacompile's ad-hoc signature: macOS won't launch it unsigned.
            subprocess.run(["codesign", "--force", "--sign", "-", str(HELPER)], check=True, capture_output=True,
                           timeout=60)
            stamp.write_text(str(INBOX), encoding="utf-8")
        subprocess.run([LSREGISTER, "-f", str(HELPER)], check=True, capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return False
    return True


def _claimed() -> bool:
    """Whether some app opens SCHEME's links on this Linux desktop: none does for a tarball whose .desktop file was never
    installed, and the window would wait for a link that never comes. True when GLib can't be asked."""
    try:
        from gi.repository import Gio
    except ImportError:
        return True
    return Gio.AppInfo.get_default_for_uri_scheme(SCHEME) is not None


def clear() -> None:
    """Forget a link an earlier sign-in left: its code was for another challenge."""
    hand(None)
    INBOX.unlink(missing_ok=True)


def hand(link: str | None) -> None:
    """Keep the link macOS handed the built app, for `take`."""
    global _handed
    with _lock:
        _handed = link


def deliver(link: str) -> None:
    """The built app started for a link (Linux, Windows): leave it in INBOX for the window's process (`take`). Anything
    but a link of SCHEME's is dropped."""
    if not link.startswith(f"{SCHEME}://") or len(link.encode()) > LONGEST:
        return
    INBOX.parent.mkdir(parents=True, exist_ok=True)
    # mkstemp's file is new and this user's alone (0600). The rename puts the whole link in INBOX at once, and replaces
    # a symlink there, never what it points to.
    made, part = tempfile.mkstemp(prefix=f"{INBOX.name}.", dir=INBOX.parent)
    try:
        with open(made, "w", encoding="utf-8") as out:
            out.write(link)
        os.replace(part, INBOX)
    except OSError:
        Path(part).unlink(missing_ok=True)
        raise


def _read_inbox() -> str | None:
    """INBOX's link, INBOX emptied. It is moved aside first, so a link that arrives during the read stays for the
    next `take`. A symlink, a pipe or another user's file gives nothing."""
    aside = INBOX.with_name(f"{INBOX.name}.taken-{os.getpid()}")
    try:
        os.replace(INBOX, aside)
    except OSError:
        return None
    try:
        file = os.open(aside, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
        try:
            found = os.fstat(file)
            if not stat.S_ISREG(found.st_mode) or (hasattr(os, "getuid") and found.st_uid != os.getuid()):
                return None
            return os.read(file, LONGEST).decode("utf-8", "replace").strip()
        finally:
            os.close(file)
    except OSError:
        return None
    finally:
        with contextlib.suppress(OSError):
            aside.unlink(missing_ok=True)


def take() -> str | None:
    """The link the helper (or, in the built app, macOS or a second process of the app) was handed, once; None till
    then."""
    global _handed
    if BUNDLED and sys.platform == "darwin":
        with _lock:
            link, _handed = _handed, None
    else:
        link = _read_inbox()
    return link if link and link.startswith(f"{SCHEME}://") else None


def listen() -> None:
    """In the built app, keep each link macOS opens in it (`hand`). It is set up once the app's run loop runs: an
    Apple event handler set before AppKit finishes launching can be replaced by AppKit's own. A link that starts the
    app is lost, which costs nothing: its sign-in's verifier went with the app that started it. Elsewhere a second
    process hands the link over (`deliver`), and one that came while no window was open is forgotten here."""
    if not BUNDLED:
        return
    if sys.platform != "darwin":
        clear()
        return
    from PyObjCTools import AppHelper

    AppHelper.callAfter(_handle_links)


def _handle_links() -> None:
    global _listener
    if _listener is not None:
        return
    import Foundation
    import objc

    class WorkItSignInLink(Foundation.NSObject):
        @objc.typedSelector(b"v@:@@")
        def handle_withReply_(self, event, reply):  # the handler's form: the event, then its (unused) reply
            # Any program can send this event, with no link too: an error here would rise inside Cocoa's call.
            if (url := event.paramDescriptorForKeyword_(DIRECT)) is not None and url.stringValue():
                hand(str(url.stringValue()))

    _listener = WorkItSignInLink.alloc().init()
    Foundation.NSAppleEventManager.sharedAppleEventManager().setEventHandler_andSelector_forEventClass_andEventID_(
        _listener, b"handle:withReply:", GURL, GURL)
