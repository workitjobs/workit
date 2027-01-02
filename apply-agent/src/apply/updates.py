"""WorkIt Auto Apply's updates and install (W8 steps 3 and 4, KAN-941, KAN-950), in the built app only.

scripts/build_mac.py puts Sparkle.framework in the app and its settings in Info.plist: the feed's address
(SUFeedURL), the update key's public half (SUPublicEDKey), and checks with no question asked
(SUEnableAutomaticChecks) that download a newer build in the background and install it when the student quits
(SUAutomaticallyUpdate). `start` starts Sparkle's own updater with them, which then checks at launch and each day.
A checkout, or an app built before there was a key, has neither, and nothing starts.

On Windows, `start` runs Velopack's UpdateManager in a thread (`check_windows`), on WINDOWS_FEED, with the same
behaviour: a check at launch and each day, a download in the background, and the install when the student quits
(`install_pending`, from windows_setup.on_quit once the window and its Workers have closed). Never at the download:
Velopack's Update.exe waits only 60 s for the app to exit, then stops every program in the app's folder, the open
window too (1.2.161's operation_wait, then force_stop_package), so asked at the download it closed the window a
minute later. A checkout, or a build Velopack's Setup didn't install, has no updater.

`eject_installer` ejects the disk image the student installed the app from, once they have dragged the app to
Applications and opened it there: the disk otherwise stays in Finder's sidebar. The .dmg file stays where it was
downloaded: deleting it there needs the student's leave for the Downloads folder (the user's call, 2026-11-27).
"""

import json
import plistlib
import subprocess
import threading
import time
from pathlib import Path

import psutil

from apply import build

# build.MAC_APP updates with Sparkle (PyObjC, which Windows lacks); build.WINDOWS_APP through Velopack
# (docs/windows_desktop.md, P10).
# Velopack's feed (releases.win.json) and packages, in a folder apart from the Mac's DMGs and appcast.xml.
WINDOWS_FEED = "https://downloads.workitjobs.ai/windows"
# The public half (base64) of the Windows feed's Ed25519 key; its private half is WINDOWS_FEED_SIGNING_KEY, a secret
# of publish-app.yml's environment only. Velopack checks a package only against the feed beside it, which R2 serves
# too, so without this whoever could write the bucket could put code on every Windows student's computer (the Mac's
# Sparkle checks its own EdDSA key). Empty: no feed is trusted, the app downloads nothing, and the publish refuses to
# publish, since it checks its signature against this key. Never change it once a release holds it: every installed
# app keeps it, and refuses a feed signed by another. Made 2026-12-23; its private half belongs in Infisical only (docs/secrets.md).
WINDOWS_FEED_KEY = "pBNQkpMHIr8adilIkPZ2x1fSvjEnCOnlh57DgJwsjSY="
AGENT = "WorkIt"  # the downloads' User-Agent: Cloudflare, in front of R2, refuses Python's own (Python-urllib)
DAY = 24 * 60 * 60  # seconds between checks, as Sparkle's
_updater = None  # Sparkle's controller, kept: it stops checking once nothing holds it
_pending = None  # (Velopack's UpdateManager, the update it downloaded), installed as the app quits


def start() -> None:
    """Start the built app's updater: Velopack's on Windows, in a thread of its own; Sparkle's on the Mac, once the
    run loop runs, since Sparkle asks for the main thread."""
    if build.WINDOWS_APP:
        threading.Thread(target=check_windows, daemon=True, name="updates").start()
        return
    if not build.MAC_APP:
        return
    from PyObjCTools import AppHelper

    AppHelper.callAfter(_start)


def _start() -> None:
    global _updater
    if _updater is not None:
        return
    import Foundation
    import objc

    bundle = Foundation.NSBundle.mainBundle()
    framework = Path(str(bundle.privateFrameworksPath())) / "Sparkle.framework"
    if not framework.is_dir() or not bundle.objectForInfoDictionaryKey_("SUPublicEDKey"):
        return  # built with no key: Sparkle would refuse to start, so the app runs with no updater
    sparkle: dict = {}
    objc.loadBundle("Sparkle", sparkle, bundle_path=str(framework))
    controller = sparkle["SPUStandardUpdaterController"].alloc()
    _updater = controller.initWithStartingUpdater_updaterDelegate_userDriverDelegate_(True, None, None)


def check_windows(manager=None, wait=time.sleep) -> None:
    """Check Velopack's feed now and each day, and download a newer build in the background for `install_pending`.
    One update a session: the next start checks again."""
    global _pending
    if manager is None:
        import velopack

        try:
            manager = velopack.UpdateManager(WINDOWS_FEED)
        except Exception:  # not installed by Velopack's Setup (a build run from build/): nothing to update
            return
    while True:
        try:
            if (update := manager.check_for_updates()) and signed(update):
                manager.download_updates(update)
                _pending = (manager, update)
                return
        except Exception:  # offline, or the feed is down: no harm, the next day's check tries again
            pass
        wait(DAY)


def signed(update, fetch=None, key: str | None = None) -> bool:
    """Whether the update Velopack picked is the one the signed feed names: releases.win.json's own bytes carry the
    publish's Ed25519 signature (releases.win.json.sig, against WINDOWS_FEED_KEY), and its full release of that
    version has the SHA256 that Velopack then checks the download against. Any doubt (no key, no signature, another
    file, a fetch that failed) is no."""
    import base64

    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    key = WINDOWS_FEED_KEY if key is None else key
    if not key:
        return False
    fetch = fetch or _fetch
    try:
        feed = fetch(f"{WINDOWS_FEED}/releases.win.json")
        Ed25519PublicKey.from_public_bytes(base64.b64decode(key)).verify(
            base64.b64decode(fetch(f"{WINDOWS_FEED}/releases.win.json.sig")), feed)
        target = update.TargetFullRelease
        return any(asset.get("Type") == "Full" and asset.get("Version") == target.Version
                   and str(asset.get("SHA256", "")).upper() == target.SHA256.upper()
                   for asset in json.loads(feed)["Assets"])
    except Exception:  # InvalidSignature, a fetch that failed, a feed of another shape: no update this time
        return False


def _fetch(url: str) -> bytes:
    import urllib.request

    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=60) as answer:
        return answer.read()


def install_pending() -> None:
    """As the app quits, after the window and its Workers have closed: Velopack's Update.exe installs the downloaded
    update once this program exits, with no window and no restart (as Sparkle's SUAutomaticallyUpdate). It stops
    the programs still running from the app's folder (the Workers' relays) first: Windows replaces no exe that runs."""
    if _pending:
        manager, update = _pending
        manager.wait_exit_then_apply_updates(update, silent=True, restart=False)


def eject_installer() -> None:
    """In the built app on a Mac, eject its installer's disk image in a thread of its own: `hdiutil` takes a moment."""
    if not build.MAC_APP:
        return
    app = Path(psutil.Process().exe()).parents[2]  # .app/Contents/MacOS/<program>; never sys.executable in Nuitka
    threading.Thread(target=_eject, args=(app,), daemon=True, name="eject-installer").start()


def _eject(app: Path) -> None:
    info = subprocess.run(["/usr/bin/hdiutil", "info", "-plist"], capture_output=True, check=False).stdout
    for mount in installer_disks(plistlib.loads(info) if info else {}, app):
        # Never --force: a disk the student has a file open on stays, and is no harm.
        subprocess.run(["/usr/bin/hdiutil", "detach", mount], capture_output=True, check=False)


def installer_disks(info: dict, app: Path) -> list[str]:
    """The mounted disks (`hdiutil info -plist`) that hold this very build of `app` (its bundle ID and build number),
    while `app` runs from elsewhere. A newer download the student hasn't installed yet stays: they may open the old
    app before they drag the new one in. None while `app` runs from a disk image: from the disk itself, or from the
    copy macOS runs a downloaded app from where it lies (App Translocation). Ejecting would pull the app from under
    itself."""
    ours = _build(app)
    if ours is None or "/AppTranslocation/" in str(app):
        return []
    mounts = [entity["mount-point"] for image in info.get("images", []) for entity in image.get("system-entities", [])
              if "mount-point" in entity]
    return [mount for mount in mounts if not app.is_relative_to(mount)
            and any(_build(copy) == ours for copy in Path(mount).glob("*.app"))]


def _build(app: Path) -> tuple[str, str] | None:
    """An app's bundle ID and build number (CFBundleVersion), or None when it has no Info.plist to read."""
    try:
        plist = plistlib.loads((app / "Contents" / "Info.plist").read_bytes())
    except (OSError, plistlib.InvalidFileException):
        return None
    return plist.get("CFBundleIdentifier"), plist.get("CFBundleVersion")
