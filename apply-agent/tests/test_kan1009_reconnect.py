"""KAN-1009: CDP reconnection after a WebSocket drop on Windows.

When the CDP WebSocket drops but Chrome's window stays open, `reconnect_cdp`
attaches a fresh Playwright instance so the hold loop can observe the page
again. These tests cover the reconnect function and the hold loop's fallback.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

from apply.browsers import reconnect_cdp

# -- helpers ------------------------------------------------------------------

def _profile_dir(tmp_path: Path, port: int = 9222) -> Path:
    """A fake worker profile with a DevToolsActivePort file."""
    profile = tmp_path / "worker-1"
    profile.mkdir()
    (profile / "DevToolsActivePort").write_text(str(port), encoding="utf-8")
    return profile


def _mock_playwright(pages=None):
    """A mock sync_playwright().start() that returns a browser with pages."""
    if pages is None:
        page = MagicMock()
        page.url = "https://boards.greenhouse.io/acme/jobs/1234"
        pages = [page]
    pw = MagicMock()
    context = MagicMock()
    context.pages = pages
    browser = MagicMock()
    browser.contexts = [context]
    pw.chromium.connect_over_cdp.return_value = browser
    return pw, browser, pages


# -- tests: reconnect_cdp ----------------------------------------------------

def test_reconnect_returns_page_when_chrome_is_alive(tmp_path):
    """Happy path: Chrome is alive, DevToolsActivePort has a port, Playwright connects."""
    profile = _profile_dir(tmp_path, port=9222)
    pw, _browser, pages = _mock_playwright()

    with patch("apply.browsers.urllib.request.urlopen"), \
         patch("apply.browsers.sync_playwright") as mock_sp:
        mock_sp.return_value.start.return_value = pw
        page, cleanup = reconnect_cdp(profile)

    assert page is pages[0]
    pw.chromium.connect_over_cdp.assert_called_once_with("http://127.0.0.1:9222")
    # Cleanup should be callable without error.
    cleanup()


def test_reconnect_raises_when_port_file_missing(tmp_path):
    """No DevToolsActivePort file: Chrome is gone."""
    profile = tmp_path / "worker-1"
    profile.mkdir()
    # No DevToolsActivePort written.

    try:
        reconnect_cdp(profile)
        assert False, "should have raised"
    except RuntimeError as e:
        assert "missing" in str(e).lower() or "DevToolsActivePort" in str(e)


def test_reconnect_raises_when_port_file_empty(tmp_path):
    """DevToolsActivePort is empty: Chrome wrote it but quit before filling it."""
    profile = _profile_dir(tmp_path, port=9222)
    (profile / "DevToolsActivePort").write_text("", encoding="utf-8")

    try:
        reconnect_cdp(profile)
        assert False, "should have raised"
    except RuntimeError as e:
        assert "empty" in str(e).lower() or "DevToolsActivePort" in str(e)


def test_reconnect_raises_when_chrome_http_check_fails(tmp_path):
    """Chrome is gone even though the port file exists: the HTTP check fails."""
    profile = _profile_dir(tmp_path, port=9222)

    with patch("apply.browsers.urllib.request.urlopen", side_effect=OSError("refused")):
        try:
            reconnect_cdp(profile)
            assert False, "should have raised"
        except OSError:
            pass


def test_reconnect_raises_when_no_pages(tmp_path):
    """Chrome is alive but has no open page (all tabs closed)."""
    profile = _profile_dir(tmp_path, port=9222)
    pw, browser, _ = _mock_playwright(pages=[])
    # Empty context
    browser.contexts = [MagicMock(pages=[])]

    with patch("apply.browsers.urllib.request.urlopen"), \
         patch("apply.browsers.sync_playwright") as mock_sp:
        mock_sp.return_value.start.return_value = pw
        try:
            reconnect_cdp(profile)
            assert False, "should have raised"
        except RuntimeError as e:
            assert "no open page" in str(e).lower()
    # Playwright should be stopped on failure.
    pw.stop.assert_called_once()


def test_reconnect_stops_playwright_on_connect_failure(tmp_path):
    """When connect_over_cdp fails, Playwright is stopped (no leaked subprocess)."""
    profile = _profile_dir(tmp_path, port=9222)
    pw = MagicMock()
    pw.chromium.connect_over_cdp.side_effect = Exception("connection refused")

    with patch("apply.browsers.urllib.request.urlopen"), \
         patch("apply.browsers.sync_playwright") as mock_sp:
        mock_sp.return_value.start.return_value = pw
        try:
            reconnect_cdp(profile)
            assert False, "should have raised"
        except Exception:
            pass
    pw.stop.assert_called_once()


# -- test: hold loop source-level check --------------------------------------

def test_hold_loop_attempts_reconnect_before_sleep():
    """The hold loop tries `reconnect_cdp` before falling back to the idle sleep loop.
    Source-level check: the reconnect call must appear before the idle sleep."""
    import inspect

    from apply.rehearsal import _Kept
    source = inspect.getsource(_Kept.hold)
    reconnect_pos = source.find("reconnect_cdp")
    sleep_pos = source.find("time.sleep(1)")
    assert reconnect_pos != -1, "hold loop must call reconnect_cdp"
    assert sleep_pos != -1, "hold loop must have the idle sleep fallback"
    assert reconnect_pos < sleep_pos, "reconnect_cdp must come before the idle sleep fallback"


def test_reconnect_does_not_reload_the_page():
    """After reconnect, guard(new_page) must NOT be called — it reloads the page and
    destroys whatever the student typed.  The in-page JS guards persist in Chrome."""
    import inspect

    from apply.rehearsal import _Kept
    source = inspect.getsource(_Kept.hold)
    # Find the reconnect block (between reconnect_cdp and "continue")
    reconnect_start = source.find("reconnect_cdp")
    reconnect_end = source.find("continue", reconnect_start)
    reconnect_block = source[reconnect_start:reconnect_end]
    assert "guard(new_page)" not in reconnect_block, \
        "guard(new_page) after reconnect reloads the student's page — must not be called"
    assert "on_open(new_page)" not in reconnect_block, \
        "submit_guard.on_open after reconnect is a no-op outside guarding_on_open — remove it"


# -- tests: headed state preservation ----------------------------------------

def test_reconnect_carries_headed_state(tmp_path):
    """When headed=True, the new page is registered in _HEADED so Show still works."""
    from apply.browsers import _HEADED

    profile = _profile_dir(tmp_path, port=9222)
    pw, _browser, _pages = _mock_playwright()

    with patch("apply.browsers.urllib.request.urlopen"), \
         patch("apply.browsers.sync_playwright") as mock_sp:
        mock_sp.return_value.start.return_value = pw
        page, cleanup = reconnect_cdp(profile, headed=True)

    assert id(page) in _HEADED
    cleanup()
    assert id(page) not in _HEADED


def test_reconnect_not_headed_by_default(tmp_path):
    """By default (headed=False), the new page is not in _HEADED."""
    from apply.browsers import _HEADED

    profile = _profile_dir(tmp_path, port=9222)
    pw, _browser, _pages = _mock_playwright()

    with patch("apply.browsers.urllib.request.urlopen"), \
         patch("apply.browsers.sync_playwright") as mock_sp:
        mock_sp.return_value.start.return_value = pw
        page, cleanup = reconnect_cdp(profile)

    assert id(page) not in _HEADED
    cleanup()
