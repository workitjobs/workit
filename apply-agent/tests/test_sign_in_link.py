"""The helper that takes WorkIt's sign-in link for a checkout's window (apply.sign_in_link): its inbox, and where it
isn't made. Making and registering the bundle is macOS's (osacompile, LaunchServices), not run here."""

import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from apply import sign_in_link

LINK = "workit-auto-apply://signed-in?code=abc"


@pytest.fixture
def inbox(tmp_path, monkeypatch):
    monkeypatch.setattr(sign_in_link, "INBOX", tmp_path / "sign-in-link")
    return tmp_path / "sign-in-link"


def test_the_link_is_taken_once(inbox):
    """Fault: a link read again signs a later sign-in in with a spent code, or never leaves the data folder."""
    assert sign_in_link.take() is None
    inbox.write_text("workit-auto-apply://signed-in?code=abc\n")
    assert sign_in_link.take() == "workit-auto-apply://signed-in?code=abc"
    assert sign_in_link.take() is None and not inbox.exists()


def test_only_a_workit_auto_apply_link_is_taken(inbox):
    """Fault: whatever lands in the inbox is traded as a code."""
    inbox.write_text("https://example.com/?code=abc")
    assert sign_in_link.take() is None and not inbox.exists()


def test_clear_forgets_an_earlier_sign_ins_link(inbox):
    inbox.write_text("workit-auto-apply://signed-in?code=old")
    sign_in_link.clear()
    sign_in_link.clear()  # none left: no error
    assert sign_in_link.take() is None


def test_no_helper_is_made_off_a_mac_or_in_a_temp_folder(tmp_path, monkeypatch):
    """Fault: the helper made where LaunchServices won't find it (a temp folder), or osacompile run off a Mac. The
    window then falls back to the pasted code."""
    made = []
    monkeypatch.setattr(sign_in_link.subprocess, "run", lambda *a, **k: made.append(a))
    monkeypatch.setattr(sign_in_link.sys, "platform", "linux")
    assert sign_in_link.ready() is False
    monkeypatch.setattr(sign_in_link.sys, "platform", "darwin")
    monkeypatch.setattr(sign_in_link, "HOME", tmp_path)
    assert sign_in_link.ready() is False and made == []


def test_the_applet_writes_the_link_it_is_handed_to_the_inbox():
    """Fault: the applet's script quotes the inbox's path wrongly, so a data folder with a space ("Application
    Support") gets no link."""
    script = sign_in_link.SCRIPT.format(inbox="/Users/x/Library/Application Support/WorkIt Auto Apply/sign-in-link")
    assert 'quoted form of "/Users/x/Library/Application Support/WorkIt Auto Apply/sign-in-link"' in script
    assert "on open location theURL" in script and "umask 077" in script


def test_the_built_app_takes_the_link_macos_hands_it_once_with_no_helper(inbox, monkeypatch):
    """Fault: the built app makes the checkout's helper (osacompile, a second bundle claiming the scheme), or takes
    a link macOS handed it twice, or keeps one from an earlier sign-in. Its own Info.plist claims the scheme
    (scripts/build_app.py), and the Apple event's link stays in memory (W8)."""
    monkeypatch.setattr(sign_in_link, "BUNDLED", True)
    monkeypatch.setattr(sign_in_link.sys, "platform", "darwin")
    monkeypatch.setattr(sign_in_link.subprocess, "run", lambda *a, **k: pytest.fail("made a helper"))
    assert sign_in_link.ready() is True
    sign_in_link.hand("workit-auto-apply://signed-in?code=old")
    sign_in_link.clear()
    assert sign_in_link.take() is None
    sign_in_link.hand("workit-auto-apply://signed-in?code=abc")
    assert sign_in_link.take() == "workit-auto-apply://signed-in?code=abc"
    assert sign_in_link.take() is None and not inbox.exists()


def test_an_open_url_event_with_no_link_keeps_nothing_and_raises_nothing(monkeypatch):
    """Fault: any program may send the built app an open-URL Apple event with no link; reading it raised inside
    Cocoa's call, which can abort the app (app_window.closing). Mac only: it builds a real event (PyObjC)."""
    foundation = pytest.importorskip("Foundation")
    monkeypatch.setattr(sign_in_link, "BUNDLED", True)
    sign_in_link._handle_links()

    def event(link=None):
        made = foundation.NSAppleEventDescriptor.appleEventWithEventClass_eventID_targetDescriptor_returnID_transactionID_(
            sign_in_link.GURL, sign_in_link.GURL, None, -1, 0)
        if link:
            made.setParamDescriptor_forKeyword_(foundation.NSAppleEventDescriptor.descriptorWithString_(link),
                                                sign_in_link.DIRECT)
        return made

    sign_in_link.clear()
    sign_in_link._listener.handle_withReply_(event(), None)
    assert sign_in_link.take() is None
    sign_in_link._listener.handle_withReply_(event("workit-auto-apply://signed-in?code=abc"), None)
    assert sign_in_link.take() == "workit-auto-apply://signed-in?code=abc"


# The second process Linux and Windows start for the link (KAN-1093).


def test_the_newest_link_a_second_process_delivers_is_taken_once_and_leaves_no_file(inbox):
    """Fault: two links at once mix in one file or the older one wins; other users can read the code; or a part file
    keeps a code after its link went."""
    sign_in_link.deliver("workit-auto-apply://signed-in?code=older-and-longer")
    sign_in_link.deliver(LINK)
    if sys.platform != "win32":
        assert inbox.stat().st_mode & 0o777 == 0o600
    assert sign_in_link.take() == LINK
    assert sign_in_link.take() is None and list(inbox.parent.iterdir()) == []


@pytest.mark.parametrize("argument", ["https://example.com/?code=abc", "--help", "workit-auto-apply:signed-in",
                                      LINK + "x" * sign_in_link.LONGEST])
def test_an_argument_that_is_no_link_of_ours_is_not_delivered(inbox, argument):
    """Fault: whatever the program was started with replaces the link that waits."""
    sign_in_link.deliver(LINK)
    sign_in_link.deliver(argument)
    assert sign_in_link.take() == LINK


@pytest.mark.skipif(sys.platform == "win32", reason="a symlink there needs a right a student may lack")
def test_a_symlink_or_a_pipe_in_the_inboxs_place_is_never_followed(inbox, tmp_path):
    """Fault: a delivery writes the code through a symlink into its target, a take reads the target, or a take waits
    for good on a pipe."""
    target = tmp_path / "target"
    target.write_text("workit-auto-apply://signed-in?code=planted")
    inbox.symlink_to(target)
    assert sign_in_link.take() is None and not inbox.is_symlink()
    inbox.symlink_to(target)
    sign_in_link.deliver(LINK)
    assert target.read_text().endswith("planted") and sign_in_link.take() == LINK
    os.mkfifo(inbox)
    assert sign_in_link.take() is None and not inbox.exists()


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no uid: the folder is the student's own")
def test_another_users_file_is_never_taken(inbox, monkeypatch):
    """Fault: a link another user of the computer left in a folder they can write to is traded."""
    inbox.write_text(LINK)
    monkeypatch.setattr(sign_in_link.os, "getuid", lambda: inbox.stat().st_uid + 1 if inbox.exists() else -1)
    assert sign_in_link.take() is None and not inbox.exists()


@pytest.mark.parametrize("system", ["linux", "win32"])
def test_off_the_mac_the_built_app_takes_what_a_second_process_delivered(inbox, monkeypatch, system):
    """Fault: the built app keeps the link in memory as on a Mac, so a second process's never reaches the window; it
    imports PyObjC, which only a Mac has; or a link that came with no window open waits for the next launch."""
    monkeypatch.setattr(sign_in_link, "BUNDLED", True)
    monkeypatch.setattr(sign_in_link.sys, "platform", system)
    sign_in_link.deliver("workit-auto-apply://signed-in?code=stale")
    sign_in_link.listen()
    assert sign_in_link.take() is None
    sign_in_link.deliver(LINK)
    assert sign_in_link.take() == LINK


@pytest.mark.parametrize("handler, claimed", [(SimpleNamespace(), True), (None, False)])
def test_on_linux_the_built_app_waits_for_a_link_only_when_the_desktop_has_its_handler(monkeypatch, handler, claimed):
    """Fault: a tarball whose .desktop file was never installed waits on a spinner for a link that never comes."""
    asked = []
    repository = ModuleType("gi.repository")
    repository.Gio = SimpleNamespace(AppInfo=SimpleNamespace(
        get_default_for_uri_scheme=lambda scheme: asked.append(scheme) or handler))
    monkeypatch.setitem(sys.modules, "gi", ModuleType("gi"))
    monkeypatch.setitem(sys.modules, "gi.repository", repository)
    monkeypatch.setattr(sign_in_link, "BUNDLED", True)
    monkeypatch.setattr(sign_in_link.sys, "platform", "linux")
    assert sign_in_link.ready() is claimed and asked == ["workit-auto-apply"]


def test_the_program_started_for_a_link_delivers_it_and_exits_with_no_window_or_keychain(tmp_path):
    """Fault: the browser's process opens a second window, or reads the keychain or loads a network client, before it
    exits; or its literal scheme and SCHEME part ways."""
    entry = Path(__file__).parents[1] / "scripts" / "app_entry.py"
    code = ("import runpy, sys; sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__'); "
            "print(sorted({'webview', 'keyring', 'apply.student', 'apply.workit', 'apply.keychain'} & set(sys.modules)))")
    ran = subprocess.run([sys.executable, "-c", code, str(entry), f"{sign_in_link.SCHEME}://signed-in?code=abc"],
                         env={**os.environ, "APPLY_HOME": str(tmp_path / "new folder")}, capture_output=True, text=True,
                         timeout=60)
    assert (ran.returncode, ran.stdout.strip()) == (0, "[]"), ran.stderr
    assert (tmp_path / "new folder" / "sign-in-link").read_text(encoding="utf-8") == LINK
