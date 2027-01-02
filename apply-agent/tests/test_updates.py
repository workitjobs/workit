"""The built app's install (apply.updates): it ejects the disk image it was installed from, and only that one. Needs
no Mac and no disk image: hdiutil's answer is faked. In CI."""

import plistlib
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from apply import updates

OURS = "ai.workitjobs.autoapply"
BUILT = "202611271200"


def app_in(folder: Path, bundle_id: str, build: str = BUILT) -> Path:
    app = folder / "WorkIt Auto Apply.app"
    (app / "Contents").mkdir(parents=True)
    plist = {"CFBundleIdentifier": bundle_id, "CFBundleVersion": build}
    (app / "Contents" / "Info.plist").write_bytes(plistlib.dumps(plist))
    return app


@pytest.mark.skipif(sys.platform == "win32", reason="the DMG eject is the Mac's: Windows installs through Setup, with no disk")
def test_the_app_ejects_its_installer_and_never_a_disk_it_runs_from_another_apps_or_a_newer_download(tmp_path,
                                                                                                    monkeypatch):
    # The faults: a disk ejected from under the running app, which runs from it or from macOS's moved-aside copy of
    # it (App Translocation); another app's installer ejected because it holds an app too; and a newer download the
    # student hasn't dragged in yet ejected because it holds this app.
    installer, other, newer, running = (tmp_path / name for name in ("installer", "other", "newer", "running"))
    installed = app_in(tmp_path / "Applications", OURS)
    app_in(installer, OURS)
    app_in(other, "com.example.other")
    app_in(newer, OURS, "202612011200")
    from_disk = app_in(running, OURS)
    moved_aside = app_in(tmp_path / "AppTranslocation" / "A1B2", OURS)
    info = {"images": [{"system-entities": [{"dev-entry": "/dev/disk9"}, {"mount-point": str(mount)}]}
                       for mount in (installer, other, newer, running)]}
    detached = []

    def hdiutil(command, **kwargs):
        if command[1] != "info":
            detached.append(command[2])
        return SimpleNamespace(stdout=plistlib.dumps(info) if command[1] == "info" else b"")

    monkeypatch.setattr(updates.subprocess, "run", hdiutil)
    updates._eject(installed)
    assert sorted(detached) == sorted([str(installer), str(running)])
    detached.clear()
    updates._eject(from_disk)
    assert str(running) not in detached
    detached.clear()
    updates._eject(moved_aside)
    assert detached == []


def test_the_windows_updater_retries_daily_downloads_in_the_background_and_installs_only_as_the_app_quits(
        monkeypatch):
    # The faults: one failed check (offline) stopping the updater for the session; the install asked for at the
    # download, where Velopack's Update.exe waits only 60 s for the app and then stops it, so the window closed a
    # minute after each download; an install with a window or a restart; checks that go on after a download; an
    # install at quit with nothing downloaded.
    class Manager:
        def __init__(self):
            self.answers, self.calls = [OSError("offline"), None, "1.0.1"], []

        def check_for_updates(self):
            answer = self.answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        def download_updates(self, update):
            self.calls.append(("download", update))

        def wait_exit_then_apply_updates(self, update, silent, restart):
            self.calls.append(("on quit", update, silent, restart))

    monkeypatch.setattr(updates, "_pending", None)
    monkeypatch.setattr(updates, "signed", lambda update: update == "1.0.1")
    updates.install_pending()  # nothing downloaded yet: nothing to install
    manager, waits = Manager(), []
    updates.check_windows(manager, wait=waits.append)
    assert waits == [updates.DAY, updates.DAY] and manager.answers == []
    assert manager.calls == [("download", "1.0.1")]
    updates.install_pending()
    assert manager.calls == [("download", "1.0.1"), ("on quit", "1.0.1", True, False)]


def test_only_an_update_the_signed_feed_names_is_downloaded():
    # The faults: a feed nobody signed, one changed after it was signed, or a package other than the one it names
    # downloaded and installed (whoever could write R2 could put code on every Windows student's computer); an app
    # with no key in it trusting any feed.
    import base64
    import json
    from types import SimpleNamespace

    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    private = Ed25519PrivateKey.generate()
    key = base64.b64encode(private.public_key().public_bytes_raw()).decode()
    feed = json.dumps({"Assets": [{"Type": "Full", "Version": "0.1.0-b202612230300", "SHA256": "AB12"}]}).encode()
    served = {"releases.win.json": feed, "releases.win.json.sig": base64.b64encode(private.sign(feed))}

    def fetch(url):
        return served[url.rsplit("/", 1)[1]]

    update = SimpleNamespace(TargetFullRelease=SimpleNamespace(Version="0.1.0-b202612230300", SHA256="ab12"))
    assert updates.signed(update, fetch, key)
    assert not updates.signed(update, fetch, "")
    other = SimpleNamespace(TargetFullRelease=SimpleNamespace(Version="0.1.0-b202612230300", SHA256="CD34"))
    assert not updates.signed(other, fetch, key)
    served["releases.win.json"] = feed.replace(b"AB12", b"CD34")
    assert not updates.signed(other, fetch, key)
