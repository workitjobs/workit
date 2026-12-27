"""The website's web view in WebKit with no window (D36, W14; apply/site_view.py): downloads, the web view's settings and
the frame's layout, through the app's own macOS classes. A Mac only, and nothing shows on it, so it runs on a developer's
Mac (mac-tests.yml's apply job). tests/test_site_view.py checks the rules on any OS; tests/test_site_view_webkit.py opens
windows, on GitHub's Mac."""

import gzip
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from apply import site_view

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="WKWebView: a Mac only")


class _Download:
    """A WKDownload, for the delegate's own methods with no window: one per download, and its cancel."""

    def __init__(self):
        self.cancelled = False

    def cancel_(self, done):
        self.cancelled = True
        done(None)


def _downloads_delegate(downloads: Path):
    """The web view's download delegate, with no window: start(item, name, size) is WebKit's ask for a file (the file
    it is given, or None), finish(item) and fail(item) its two ends."""
    from types import SimpleNamespace

    _, _, delegate_class = site_view._classes()
    view = site_view.SiteView(site_view.Site.of("http://127.0.0.1:3000"), downloads=downloads,
                              on_event=lambda kind, detail: None)
    me = SimpleNamespace(view=view)

    def start(item, name: str, size: int = 9) -> Path | None:
        given = []
        response = SimpleNamespace(expectedContentLength=lambda: size, URL=lambda: None)
        delegate_class.download_decideDestinationUsingResponse_suggestedFilename_completionHandler_.callable(
            me, item, response, name, given.append)
        assert len(given) == 1  # WebKit's handler, once, whatever happened
        return Path(str(given[0].path())) if given[0] is not None else None

    def finish(item) -> None:
        delegate_class.downloadDidFinish_.callable(me, item)

    def fail(item) -> None:
        lost = SimpleNamespace(localizedDescription=lambda: "The network connection was lost.")
        delegate_class.download_didFailWithError_resumeData_.callable(me, item, lost, None)

    return view, start, finish, fail


def _grow(path: Path, size: int) -> None:
    with path.open("wb") as file:
        file.truncate(size)


def test_a_download_of_unknown_size_past_the_largest_is_deleted_once_written(tmp_path):
    """Fault: a download whose size WebKit didn't know as it began (a server's answer with no length) kept at any size:
    only the known size was checked (the review's sixth round). It goes at its finish, with its own folder; a small one
    is kept under its name. WebKit's own delegate methods, with no window."""
    _, start, finish, _ = _downloads_delegate(tmp_path)
    large, small = _Download(), _Download()
    _grow(start(large, "Resume.pdf", -1), site_view.DOWNLOAD_LARGEST + 1)  # -1: WebKit's unknown length
    start(small, "Resume.pdf", -1).write_bytes(b"%PDF-1.4")
    finish(large)
    finish(small)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["Resume.pdf"]
    assert (tmp_path / "Resume.pdf").read_bytes() == b"%PDF-1.4"


def test_two_downloads_of_one_name_under_way_at_once_each_get_their_own_file(tmp_path):
    """Fault: the name chosen only by the files already there: a second download of one name that began before the
    first wrote its file got the same one, and WebKit failed it (CI, 2026-12-25); and a name under way in another case
    got it on the Mac's disk, which ignores case (the review's seventh round). Each writes alone, and is named at its
    finish. WebKit's own delegate methods, with no window."""
    _, start, finish, _ = _downloads_delegate(tmp_path)
    items = [_Download() for _ in range(3)]
    parts = [start(item, name) for item, name in zip(items, ("Resume.pdf", "Resume.pdf", "RESUME.pdf"))]
    assert len({part.parent for part in parts}) == 3  # neither has written a byte, each has a folder of its own
    for n, (item, part) in enumerate(zip(items, parts)):
        part.write_bytes(b"%PDF " + bytes([48 + n]))
        finish(item)
    kept = sorted(p for p in tmp_path.iterdir())
    assert len(kept) == 3 and all(p.is_file() for p in kept), kept  # three files, no folder left
    assert sorted(p.read_bytes() for p in kept) == [b"%PDF 0", b"%PDF 1", b"%PDF 2"]


def test_a_download_past_the_largest_is_cancelled_while_it_writes(tmp_path):
    """Fault: the size checked only at a download's end: a gzip answer (whose length is the packed one) or a stream
    with no length grew on the disk to any size, and one with no end was never checked (the review's seventh round).
    The watch cancels it past DOWNLOAD_LARGEST and deletes what it wrote; one within it runs on."""
    view, start, _, _ = _downloads_delegate(tmp_path)
    large, small = _Download(), _Download()
    big = start(large, "Resume.pdf", 30_604)  # what WebKit gave for a 30 MB gzip answer
    start(small, "Cover Letter.pdf").write_bytes(b"%PDF")
    _grow(big, site_view.DOWNLOAD_LARGEST + 1)
    view._watch()
    assert large.cancelled and not small.cancelled and list(view._saving) == [small]
    assert not big.parent.exists() and len(list(tmp_path.iterdir())) == 1


def test_a_failed_download_leaves_nothing(tmp_path):
    """Fault: a download that failed (its server dropped the connection) kept its part, of any size, marked as
    downloaded: a server with no length sent 50 MB, then cut it, a hundred times (the review's seventh round)."""
    _, start, _, fail = _downloads_delegate(tmp_path)
    item = _Download()
    _grow(start(item, "Resume.pdf", -1), 5 * site_view.DOWNLOAD_LARGEST)
    fail(item)
    assert list(tmp_path.iterdir()) == []


def test_a_sign_out_cancels_the_downloads_under_way(tmp_path):
    """Fault: forget() closed the web view and its downloads ran on: 6 MB more after the sign-out, then kept in the
    next student's Downloads (the review's seventh round)."""
    view, start, finish, _ = _downloads_delegate(tmp_path)
    item = _Download()
    start(item, "Resume.pdf").write_bytes(b"%PDF")
    view.forget()
    finish(item)  # WebKit's end, after the cancel
    assert item.cancelled and list(tmp_path.iterdir()) == []


def test_a_name_or_a_folder_the_disk_refuses_is_a_refused_download_never_an_error_in_webkit(tmp_path):
    """Fault: a name of 130 emoji was past the disk's 255 bytes, and the look for a file of that name raised inside
    WebKit's call on the main thread (the review's seventh round). A name is cut to fit; a Downloads folder that is
    gone refuses the download, with WebKit's handler answered once."""
    _, start, finish, _ = _downloads_delegate(tmp_path)
    item = _Download()
    part = start(item, "\U0001f600" * 130 + ".pdf")
    assert part is not None and len(part.name.encode("utf-8")) <= site_view.NAME_BYTES
    part.write_bytes(b"%PDF")
    finish(item)
    assert [p.suffix for p in tmp_path.iterdir()] == [".pdf"]
    _, start, _, _ = _downloads_delegate(tmp_path / "gone")
    assert start(_Download(), "Resume.pdf") is None


# WebKit's own downloads, in a WKWebView that is in no window and a process that shows nothing (no Dock icon, never in
# front), wired to the app's delegate: what a server on the website's origin can send (the review's seventh round).

MB = 1024 * 1024


class _Files(BaseHTTPRequestHandler):
    """The website's origin, as a server that answers what it likes: every round's threat (the website's origin runs
    code the app doesn't vet)."""

    protocol_version = "HTTP/1.1"
    stop = threading.Event()

    def log_message(self, *_):
        pass

    def _head(self, extra: dict):
        self.send_response(200)
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Content-Disposition", 'attachment; filename="Resume.pdf"')
        for name, value in extra.items():
            self.send_header(name, value)
        self.end_headers()

    def _chunk(self, data: bytes):
        self.wfile.write(f"{len(data):x}\r\n".encode() + data + b"\r\n")
        self.wfile.flush()

    def do_GET(self):
        if self.path == "/cut.pdf":  # no length, 3x the largest, then the connection drops before its last chunk
            self._head({"Transfer-Encoding": "chunked"})
            for _ in range(3 * site_view.DOWNLOAD_LARGEST // MB):
                self._chunk(b"\0" * MB)
            self.connection.shutdown(socket.SHUT_RDWR)
            self.connection.close()
        elif self.path == "/gzip.pdf":  # a small length, as WebKit reads it; 3x the largest once unpacked
            body = gzip.compress(b"\0" * (3 * site_view.DOWNLOAD_LARGEST))
            self._head({"Content-Encoding": "gzip", "Content-Length": str(len(body))})
            self.wfile.write(body)
        elif self.path == "/small.pdf":
            body = b"%PDF-1.4"
            self._head({"Content-Length": str(len(body))})
            self.wfile.write(body)
        elif self.path == "/slow.pdf":  # no length, a MB each 50 ms till 4x the largest or told to stop
            self._head({"Transfer-Encoding": "chunked"})
            for _ in range(4 * site_view.DOWNLOAD_LARGEST // MB):
                if self.stop.is_set():
                    break
                self._chunk(b"\0" * MB)
                time.sleep(0.05)
            self._chunk(b"")
        else:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()


@pytest.fixture
def files():
    _Files.stop.clear()
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Files)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    _Files.stop.set()
    server.shutdown()
    server.server_close()


@pytest.fixture
def webkit(tmp_path, files):
    """A WKWebView in no window, with the app's configuration and delegate, for the `files` site."""
    import AppKit

    AppKit.NSApplication.sharedApplication().setActivationPolicy_(AppKit.NSApplicationActivationPolicyProhibited)
    _, web_class, delegate_class = site_view._classes()
    events = []
    downloads = tmp_path / "Downloads"
    downloads.mkdir()
    view = site_view.SiteView(site_view.Site.of(files), downloads=downloads,
                              on_event=lambda kind, detail: events.append((kind, detail)))
    delegate = delegate_class.alloc().init()
    delegate.view = view
    web = web_class.alloc().initWithFrame_configuration_(AppKit.NSMakeRect(0, 0, 800, 600),
                                                          site_view._configuration(view))
    web.setNavigationDelegate_(delegate)
    kit = {"view": view, "web": web, "delegate": delegate, "events": events, "downloads": downloads, "site": files}
    yield kit
    web.stopLoading()


def _spin(until, seconds: float) -> None:
    """Run this thread's run loop, as the app's does, till `until()` or `seconds`."""
    import Foundation

    end = time.monotonic() + seconds
    while time.monotonic() < end and not until():
        Foundation.NSRunLoop.currentRunLoop().runUntilDate_(Foundation.NSDate.dateWithTimeIntervalSinceNow_(0.05))


def _download(kit, path: str) -> None:
    import Foundation

    def begun(item) -> None:  # a block of WebKit's: it returns nothing, or the process aborts
        item.setDelegate_(kit["delegate"])

    kit["web"].startDownloadUsingRequest_completionHandler_(
        Foundation.NSURLRequest.requestWithURL_(Foundation.NSURL.URLWithString_(kit["site"] + path)), begun)


def _ended(kit):
    return lambda: any(kind in ("downloaded", "download failed", "refused download") for kind, _ in kit["events"])


def _biggest(folder: Path) -> int:
    return max((p.stat().st_size for p in folder.rglob("*") if p.is_file()), default=0)


def _left(folder: Path) -> list[str]:
    return sorted(str(p.relative_to(folder)) for p in folder.rglob("*"))


def test_a_few_downloads_at_once_go_and_a_flood_stops(webkit):
    """Fault: one each 3 s dropped the website's own second download (the review's fifth round), and with no allowance
    a page saved a file at each click, with no end (the fourth). Real WebKit: twelve downloads begun at once, as no
    click can be, so the count is the allowance's, not the machine's. Each kept one has a name of its own."""
    for _ in range(12):
        _download(webkit, "/small.pdf")
    _spin(lambda: sum(kind in ("downloaded", "refused download", "download failed")
                      for kind, _ in webkit["events"]) >= 12, 30)
    kept = _left(webkit["downloads"])
    assert site_view.DOWNLOADS_AT_ONCE <= len(kept) < 12, webkit["events"]
    assert any(kind == "refused download" and detail.startswith("too many") for kind, detail in webkit["events"])
    assert kept[0] == "Resume (1).pdf" and "Resume.pdf" in kept and all(name.endswith(".pdf") for name in kept)


def test_a_download_cut_off_past_the_largest_leaves_nothing(webkit):
    """Fault: a download of no length whose connection dropped kept its part, of any size, marked as downloaded (the
    review's seventh round). Real WebKit: 30 MB with no length, cut before its last chunk."""
    _download(webkit, "/cut.pdf")
    _spin(_ended(webkit), 30)
    _spin(lambda: False, 1)
    assert _left(webkit["downloads"]) == [], webkit["events"]


def test_a_gzip_download_past_the_largest_is_not_kept(webkit):
    """Fault: the size checked by WebKit's expectedContentLength, the packed length of a gzip answer: a 30 MB file
    began as a 30 KB one (the review's seventh round). Real WebKit."""
    _download(webkit, "/gzip.pdf")
    _spin(_ended(webkit), 30)
    _spin(lambda: False, 1)
    assert _left(webkit["downloads"]) == [], webkit["events"]
    assert any(kind == "refused download" and "too large" in detail for kind, detail in webkit["events"])


def test_a_download_is_cancelled_while_it_grows_past_the_largest(webkit):
    """Fault: nothing looked at a download while it ran: a stream with no length passed 10, 20, 30 MB on the disk, and
    one with no end was never checked (the review's seventh round). Real WebKit, a MB each 50 ms: the watch cancels it
    within DOWNLOAD_WATCH of passing DOWNLOAD_LARGEST and deletes it."""
    biggest = [0]

    def grown() -> bool:
        biggest[0] = max(biggest[0], _biggest(webkit["downloads"]))
        return _ended(webkit)() or biggest[0] > 2 * site_view.DOWNLOAD_LARGEST

    _download(webkit, "/slow.pdf")
    _spin(grown, 30)
    _Files.stop.set()
    _spin(lambda: False, 1)
    assert biggest[0] <= site_view.DOWNLOAD_LARGEST + 8 * MB, f"{biggest[0]} bytes on the disk as it ran"
    assert _left(webkit["downloads"]) == [], webkit["events"]
    assert ("refused download", "too large while written: Resume.pdf") in webkit["events"]


def test_a_sign_out_stops_a_download_under_way(webkit):
    """Fault: forget() closed the web view and the download ran on, 6 MB more, then kept in the next student's
    Downloads (the review's seventh round). Real WebKit."""
    _download(webkit, "/slow.pdf")
    _spin(lambda: _biggest(webkit["downloads"]) > MB, 15)
    webkit["view"].forget()
    at_forget = _biggest(webkit["downloads"])
    _spin(lambda: _biggest(webkit["downloads"]) > at_forget + 5 * MB, 3)
    _Files.stop.set()
    _spin(lambda: False, 1)
    assert _left(webkit["downloads"]) == [], webkit["events"]


def test_a_sign_out_gives_the_next_student_their_own_downloads():
    """Fault: the downloads' total (DOWNLOADS_MOST) kept across a sign-out, so the last student's page used up the
    next one's (the review's sixth round). forget() starts it again; with no web view built, nothing else runs."""
    view, now = site_view.SiteView(site_view.Site.of("http://127.0.0.1:3000")), 0.0
    for _ in range(2 * site_view.DOWNLOADS_MOST):  # one each DOWNLOAD_EVERY, past the total
        now += site_view.DOWNLOAD_EVERY
        view._downloads.take(now)
    assert not view._downloads.take(now + site_view.DOWNLOAD_EVERY)  # used up
    view.forget()
    assert view._downloads.take(now + 2 * site_view.DOWNLOAD_EVERY)


def test_a_webkit_with_no_switch_gets_no_web_view(monkeypatch):
    """Fault: a web view built all the same on a WebKit with no service-worker switch, with a warning, its workers on
    (2026-12-24, the review's third round): the web view must not be built (NotBuilt), and the window's rail then opens
    the browser (Bridge.show_site). WebKit's own configuration, with no window: tests/test_site_view.py's
    test_a_webkit_with_no_switch_is_told_apart checks the switch's read on any OS."""
    site = site_view.Site.of("http://127.0.0.1:3000")
    monkeypatch.setattr(site_view, "_no_service_workers", lambda prefs: False)
    with pytest.raises(site_view.NotBuilt):
        site_view._configuration(site_view.SiteView(site))
    monkeypatch.setattr(site_view, "SERVICE_WORKERS_OFF", False)  # the control run's (--keep-workers)
    assert site_view._configuration(site_view.SiteView(site)) is not None


def test_the_frame_keeps_the_website_right_of_the_rail_on_each_resize():
    """Fault: the frame's resize override read a wrong ivar or raised, which only a live resize of the window showed,
    or the website's web view kept an autoresizing mask that fought it (KAN-1133, the adversarial review of
    2026-12-24). Plain views in the real frame class, with no window: the frame moves the website to the rail's edge,
    88px and 224px from 1280px, on each resize, and a resize before the web view is set raises nothing."""
    import AppKit

    from apply import app_window, site_view

    frame = site_view._classes()[0].alloc().initWithFrame_(AppKit.NSMakeRect(0, 0, 1280, 820))
    frame.setFrameSize_((1300, 820))
    site = AppKit.NSView.alloc().initWithFrame_(
        AppKit.NSMakeRect(*site_view.page_area(1300, 820, app_window.site_left, app_window.SITE_TOP))
    )
    site.setAutoresizingMask_(AppKit.NSViewNotSizable)
    frame.addSubview_(site)
    frame.site, frame.site_left, frame.site_top = site, app_window.site_left, app_window.SITE_TOP
    for width, height in [(1279, 820), (1280, 820), (900, 600), (60, 40), (1512, 949)]:
        frame.setFrameSize_((width, height))
        r = site.frame()
        place = (r.origin.x, r.origin.y, r.size.width, r.size.height)
        assert place == site_view.page_area(width, height, app_window.site_left, app_window.SITE_TOP), (width, place)
