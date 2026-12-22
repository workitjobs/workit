"""WorkIt Auto Apply's version on Linux (apply.version_check, KAN-1102): the window's message, and what stops Start.
WorkIt's answer, the program's folder and the distro are played, so it runs on any OS and needs no window. In CI."""

import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from apply import build, version_check
from apply.app_window import Bridge
from apply.dashboard import Dashboard, NoFrames
from apply.first_run import READY
from apply.version_check import KEPT, PACKAGED, TARBALL, VersionCheck, how
from apply.workit import NotLoggedIn, Unreachable, WorkItError

UBUNTU = {"ID": "ubuntu", "ID_LIKE": "debian"}
LINK = "https://jobs.lever.co/acme/1"


class WorkIt:
    """WorkIt's API: `versions` is its answer, or what it raises."""

    def __init__(self, newest="0.2.0", minimum="0.1.0"):
        self.versions, self.calls = {"linux": {"newest": newest, "minimum": minimum}}, []

    def call(self, method, path, body=None, timeout=None):
        self.calls.append((method, path, body))
        if isinstance(self.versions, Exception):
            raise self.versions
        return self.versions


@pytest.fixture(autouse=True)
def student_build(monkeypatch):
    monkeypatch.setattr(build, "STUDENT", True)


def check(client, folder: Path = PACKAGED, opened="0.1.0", system="linux", clock=lambda: 0.0) -> VersionCheck:
    return VersionCheck(client, system, folder, lambda: opened, lambda: UBUNTU, clock)


@pytest.mark.parametrize("folder, release, named", [
    (PACKAGED, UBUNTU, "apt install --only-upgrade workit-auto-apply"),
    (PACKAGED, {"ID": "linuxmint", "ID_LIKE": "ubuntu debian"}, "apt install"),
    (PACKAGED, {"ID": "debian"}, "apt install"),
    (PACKAGED, {"ID": "fedora"}, "dnf upgrade --refresh workit-auto-apply"),
    (PACKAGED, {"ID": "arch"}, "yay -S workit-auto-apply-bin"),
    (Path("/nix/store/abc-workit-auto-apply-0.1.0/opt"), {"ID": "nixos"}, "nix profile upgrade apply-agent"),
])
def test_each_distro_gets_its_own_command(folder, release, named):
    """Fault: a student is told another distro's command."""
    assert named in how(folder, release)[1]


@pytest.mark.parametrize("folder, release", [
    (Path("/home/sam/workit-auto-apply"), UBUNTU),  # apt knows no such package there
    (PACKAGED, {"ID": "opensuse-tumbleweed", "ID_LIKE": "opensuse suse"}),
    (PACKAGED, {}),  # no os-release
])
def test_the_tarballs_copy_and_an_unknown_distro_get_words_with_no_command(folder, release):
    """Fault: a tarball's user is told a command that can't update their copy."""
    assert how(folder, release) == TARBALL


def test_below_the_newest_the_window_says_so_and_start_goes_on():
    """Faults: an update that is only ready stops Start; or versions compare as text, where 0.10.0 is below 0.9.0."""
    checked = check(WorkIt(newest="0.10.0"), opened="0.9.0")
    said = checked.state()
    assert said["kind"] == "ready" and "0.10.0" in said["words"] and "apt" in said["command"]
    assert checked.refusal() == ""
    assert check(WorkIt(newest="0.9"), opened="0.9.0").state() == {}
    assert check(WorkIt(newest="0.0.0", minimum="0.0.0")).state() == {}  # WorkIt's defaults


def test_below_the_minimum_start_is_refused_with_the_windows_own_message():
    checked = check(WorkIt(minimum="0.2.0"))
    said = checked.state()
    assert said["kind"] == "required"
    assert checked.refusal() == f"{said['words']} {said['command']}"


@pytest.mark.parametrize("answer", [
    Unreachable("api.workitjobs.ai: timed out"), WorkItError("404", 404), NotLoggedIn("no login"),
    RuntimeError("a broken read"), {}, "a captive portal's page", {"linux": {"newest": "soon", "minimum": ""}},
])
def test_workit_out_of_reach_or_unreadable_never_stops_start(answer):
    """Fault: a WorkIt that is down, older than this route or set wrong stops every student's Start."""
    client = WorkIt()
    client.versions = answer
    checked = check(client)
    assert checked.state() == {} and checked.refusal() == ""


def test_an_answer_is_kept_a_minute_and_a_failure_never():
    """Faults: links that wait ask WorkIt every 2 s; or a lowered minimum, or WorkIt out of reach, never lifts the
    block while the window is open."""
    now = [0.0]
    client = WorkIt(minimum="0.2.0")
    checked = check(client, clock=lambda: now[0])
    assert checked.refusal() and checked.refusal() and len(client.calls) == 1
    now[0] = KEPT + 1
    client.versions = Unreachable("down")
    assert checked.refusal() == ""
    client.versions = WorkIt(minimum="0.2.0").versions
    assert checked.refusal()


def test_files_replaced_under_the_open_app_ask_for_a_restart_with_no_call_to_workit(tmp_path):
    """Faults: the version is read again at Start, from the new files, so it always matches; WorkIt out of reach hides
    the restart; a folder with no VERSION asks for one."""
    installed, client = ["0.1.0"], WorkIt()
    checked = VersionCheck(client, "linux", tmp_path, lambda: installed[0], lambda: UBUNTU)
    client.versions = Unreachable("down")
    assert checked.refusal() == ""  # no VERSION
    (tmp_path / "VERSION").write_text("0.1.0\n")
    assert checked.refusal() == ""
    client.calls.clear()
    installed[0] = "0.2.0"
    (tmp_path / "VERSION").write_text("0.2.0\n")
    assert checked.state()["kind"] == "restart" and "open it again" in checked.refusal()
    assert client.calls == []


def replace(version: Path) -> None:
    """VERSION as a package manager replaces it: a new file with the package's own time and, here, the same text."""
    was = version.stat()
    new = version.with_name("VERSION.dpkg-new")
    new.write_text(version.read_text())
    os.utime(new, ns=(was.st_atime_ns, was.st_mtime_ns))
    new.replace(version)


@pytest.mark.parametrize("change", [replace, Path.unlink, lambda version: os.utime(version, ns=(1, 1))])
def test_a_package_of_the_same_version_or_a_removed_app_asks_for_a_restart(tmp_path, change):
    """Fault: only VERSION's text is compared, so a rebuilt package with the same version (0.1.0-2 over 0.1.0-1), or
    the app's removal, goes unseen, and Start runs the old program against the new files, or none."""
    version = tmp_path / "VERSION"
    version.write_text("0.1.0\n")
    checked = check(WorkIt(newest="0.1.0"), tmp_path)
    assert checked.state() == {}
    change(version)
    assert checked.state()["kind"] == "restart" and checked.refusal()


def test_in_the_nix_store_a_file_with_a_new_inode_asks_for_no_restart(tmp_path, monkeypatch):
    """Fault: `nix store optimise` puts a hard link to an equal file in VERSION's place while the app is open, and
    Start asks for a restart for nothing."""
    monkeypatch.setattr(version_check, "NIX_STORE", tmp_path)
    version = tmp_path / "abc-workit-auto-apply-0.1.0" / "VERSION"
    version.parent.mkdir()
    version.write_text("0.1.0\n")
    checked, was = check(WorkIt(newest="0.1.0"), version.parent), version.stat().st_ino
    replace(version)
    assert version.stat().st_ino != was and checked.state() == {}


@pytest.mark.parametrize("system, student", [("darwin", True), ("win32", True), ("linux", False)])
def test_the_mac_windows_and_a_checkout_check_nothing(monkeypatch, tmp_path, system, student):
    """Fault: the Mac, which Sparkle updates, or a checkout, which git does, is told to run apt or can't Start."""
    monkeypatch.setattr(build, "STUDENT", student)
    (tmp_path / "VERSION").write_text("9.9.9")
    client = WorkIt(minimum="9.9.9")
    checked = check(client, tmp_path, system=system)
    assert checked.state() == {} and checked.refusal() == "" and client.calls == []


def test_start_itself_refuses_and_links_that_wait_stay(monkeypatch, tmp_path):
    """Faults: only the page checks, so a Start past it runs; or links that wait for the next run are lost to it."""
    ran = []
    with Dashboard(0, NoFrames(), serve=False) as board:
        client = WorkIt(minimum="0.2.0")
        bridge = Bridge(board, client, start=lambda links, show, jobs: ran.append(links), name=lambda link: {},
                        first_run=SimpleNamespace(step=lambda: READY))
        bridge._version = check(client)
        bridge.signed_in = lambda: True
        assert bridge.update()["kind"] == "required"
        assert bridge.start([LINK]) == {"error": bridge._version.refusal()}
        bridge._waiting.append(LINK)
        bridge._take_inbox(tmp_path)
        assert bridge._waiting == [LINK] and "too old" in bridge.status()["said"]
        assert not bridge._running.is_set() and ran == []
        # The app sends nothing about itself or the computer.
        assert client.calls == [("GET", "/apply-app/versions", None)]
