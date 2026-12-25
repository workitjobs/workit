"""The helper that takes WorkIt's sign-in link for a checkout's window (apply.sign_in_link): its inbox, and where it
isn't made. Making and registering the bundle is macOS's (osacompile, LaunchServices), not run here."""

import pytest

from apply import sign_in_link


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
    (scripts/build_mac.py), and the Apple event's link stays in memory (W8)."""
    monkeypatch.setattr(sign_in_link.build, "MAC_APP", True)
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
    monkeypatch.setattr(sign_in_link.build, "MAC_APP", True)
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


def test_a_link_the_windows_app_was_started_with_reaches_the_open_window(inbox, monkeypatch):
    """Fault: the copy Windows starts with the link writes it where the open window never looks, or leaves a part
    file the window reads as half a link."""
    monkeypatch.setattr(sign_in_link, "HOME", inbox.parent)
    sign_in_link.deliver("workit-auto-apply://signed-in?code=abc")
    assert sign_in_link.take() == "workit-auto-apply://signed-in?code=abc"
    assert list(inbox.parent.iterdir()) == []


def test_the_windows_app_takes_the_link_only_when_its_installer_claimed_it(monkeypatch):
    """Fault: a test build Velopack never installed waits for a link Windows can't send it, with nothing to paste."""
    from apply import windows_setup

    monkeypatch.setattr(sign_in_link.build, "MAC_APP", False)
    monkeypatch.setattr(sign_in_link.build, "WINDOWS_APP", True)
    for claimed in (True, False):
        monkeypatch.setattr(windows_setup, "claimed", lambda claimed=claimed: claimed)
        assert sign_in_link.ready() is claimed


def test_a_link_delivered_while_the_window_holds_the_inbox_open_still_arrives(inbox, monkeypatch):
    """Fault: Windows replaces no file another program has open, so a link delivered while the window read the last
    one raised PermissionError and was lost, its part file left behind."""
    monkeypatch.setattr(sign_in_link, "HOME", inbox.parent)
    monkeypatch.setattr(sign_in_link, "REPLACE_PAUSE", 0)
    real, refused = sign_in_link.os.replace, [2]

    def replace(source, target):
        if refused[0]:
            refused[0] -= 1
            raise PermissionError("in use")
        real(source, target)

    monkeypatch.setattr(sign_in_link.os, "replace", replace)
    sign_in_link.deliver("workit-auto-apply://signed-in?code=abc")
    monkeypatch.setattr(sign_in_link.os, "replace", real)
    assert sign_in_link.take() == "workit-auto-apply://signed-in?code=abc"
    assert list(inbox.parent.iterdir()) == []
