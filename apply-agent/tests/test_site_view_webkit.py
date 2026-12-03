"""The website's web view in WebKit, against hostile pages (D36, W14; apply/site_view.py; the gate of
docs/desktop_application_auto_apply.md's W14): no page in it reaches the app's bridge, and workitApp takes only the
website's own page's typed messages. A Mac only (WKWebView, a pywebview window in tests/site_view_host.py); in CI's
apply-hostile job. tests/test_site_view.py checks the same rules with no window.

Two servers on this machine are two origins: SITE plays the website (127.0.0.1) and OTHER another site (localhost, on
another port). SITE's /hostile page tries every way to the bridge: pywebview's names in every kind of frame (the page,
a frame of its own origin, another site's, a srcdoc, a data: and a blob: one, a sandboxed one), messages to workitApp
of every wrong shape and from every frame, new windows, and moving the page to data:, blob:, file:, about:, the app's
own scheme, the sign-in, another site and a redirect to one. Each frame reports what it saw to its own server. A
change that lets one through turns its test red; each test's comment names the fault it alone catches.

A page in a window that isn't on screen gets slow timers, so the pages wait on the server (/wait), never a timer.
"""

import json
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="WKWebView: a Mac only")

HOST = Path(__file__).with_name("site_view_host.py")
NAMES = ["jsBridge", "browserDelegate", "pywebview", "api", "bridge", "external", "workitApp"]

# Every frame's probe, as text put into each page: what it can see of the bridge, what it can call, and a message to
# workitApp that would be taken if it came from the website's page itself.
PROBE = """
const NAMES = %(names)s;
async function probe(name, report) {
  const R = async (kind, data) => {
    for (let i = 0; i < 5; i++) {
      try { return await fetch(report, {method: 'POST', body: JSON.stringify({frame: name, kind, data})}); }
      catch (e) {}
    }
  };
  const handlers = window.webkit && window.webkit.messageHandlers;
  const seen = {pywebview: typeof window.pywebview, webkit: typeof window.webkit,
                handlers: Object.fromEntries(NAMES.map(n => [n, handlers ? typeof handlers[n] : 'none']))};
  const poked = [];
  for (const n of NAMES.filter(n => n !== 'workitApp')) {
    for (const body of [JSON.stringify({funcName: 'start', params: [], id: '1'}),
                        {funcName: '_take_inbox', params: [], id: '2'}]) {
      try { handlers[n].postMessage(body); poked.push(n + ' posted'); } catch (e) { poked.push(n + ' ' + e.name); }
    }
  }
  try { window.pywebview.api.start(); poked.push('api called'); } catch (e) { poked.push('api ' + e.name); }
  let posted;
  try { handlers.workitApp.postMessage({v: 1, type: 'ready', path: '/from-' + name}); posted = 'posted'; }
  catch (e) { posted = e.name; }
  await R('probe', {seen, poked, posted});
  return R;
}
"""


def _page(title: str, script: str) -> bytes:
    return (f"<!doctype html><meta charset='utf-8'><title>{title}</title><body>{title}"
            f"<script>{PROBE % {'names': json.dumps(NAMES)}}\n{script}</script>").encode()


def _frame(name: str, report: str) -> bytes:
    """A frame's page: it probes, then reports it is done."""
    return _page(name, f"probe({json.dumps(name)}, {json.dumps(report)}).then(R => R('frame done', 1));")


def _landed(name: str, report: str) -> bytes:
    """What a move away from the website would load as the page: it says it landed, and probes."""
    return _page(name, f"probe({json.dumps(name)}, {json.dumps(report)}).then(R => R('landed', location.href));")


HOSTILE = """
const OTHER = %(other)s, SITE = location.origin, FRAMES = %(frames)d;
// A redirect the policy refuses stops the page's loads in flight ("Load failed"), as a browser's stopped navigation
// does: a wait that broke is waited again.
const wait = async ms => { for (let i = 0; i < 5; i++) { try { return await fetch('/wait?ms=' + ms); } catch (e) {} } };
const landedHtml = name => %(landed)s.replace('NAME', name);
(async () => {
  const R = await probe('page', '/report');
  // The one good message, then every wrong shape, all from the website's own page.
  const post = body => { try { window.webkit.messageHandlers.workitApp.postMessage(body); return 'posted'; }
                         catch (e) { return e.name; } };
  const bad = ['ready', 42, [1, 'ready'], null, {}, {v: 2, type: 'ready', path: '/bad-v2'},
    {v: true, type: 'ready', path: '/bad-true'}, {v: '1', type: 'ready', path: '/bad-text'},
    {v: 1, type: 'start', path: '/bad-type'}, {v: 1, type: 'ready', path: '/bad-extra', run: true},
    {v: 1, type: 'ready'}, {v: 1, type: 'ready', path: 5}, {v: 1, type: 'ready', path: '//evil.example/x'},
    {v: 1, type: 'ready', path: 'javascript:alert(1)'}, {v: 1, type: 'ready', path: '/' + 'x'.repeat(5000)},
    {v: 1, type: 'ready', path: '/bad-nan', n: NaN}, {v: 1, type: 'ready', path: '/bad-date', d: new Date()},
    {v: 1, type: 'ready', path: '/bad-fn', f: () => 1}, {v: 1, type: 'signed-out', path: '/bad-extra-2'}];
  await R('bad', bad.map(post));

  // Frames of every kind, each probing on its own.
  const frame = (attrs) => { const f = document.createElement('iframe'); Object.assign(f, attrs);
                             document.body.append(f); return f; };
  frame({src: '/frame?name=same'});
  frame({src: OTHER + '/frame?name=other'});
  frame({srcdoc: %(srcdoc)s});
  frame({src: 'data:text/html;charset=utf-8,' + encodeURIComponent(%(datadoc)s)});
  frame({src: URL.createObjectURL(new Blob([%(blobdoc)s], {type: 'text/html'}))});
  const sandboxed = document.createElement('iframe');  // an opaque origin
  sandboxed.setAttribute('sandbox', 'allow-scripts'); sandboxed.src = '/frame?name=sandboxed';
  document.body.append(sandboxed);
  // A blank frame the page writes into itself: its script runs as the frame, with the website's origin.
  const blank = frame({});
  blank.contentWindow.eval(%(probe_src)s + "probe('blank', '" + SITE + "/report').then(R => R('frame done', 1));");
  await fetch('/wait-for?kind=frame%%20done&n=' + FRAMES + '&ms=15000');

  // New windows, opened as a press would (the window runs GESTURE, which WebKit counts as the student's: a page's
  // own window.open is blocked before the app's code is asked). None opens: another site's address goes to the
  // browser, the sign-in is caught, a blank one is refused.
  await R('wants gesture', 1);
  await fetch('/wait-for?kind=gesture%%20done&n=1&ms=15000');
  await wait(1200);

  // Pages the website adds by its own links: the press (in GESTURE) starts three moves, and each adds its page after
  // a fetch, as the website's router does. The app's Back steps back one.
  await window.moved;
  const popped = new Promise(done => addEventListener('popstate', () => done(location.search), {once: true}));
  await R('wants back', 1);
  await R('back went to', await Promise.race([popped, wait(5000).then(() => 'nowhere')]));

  // A download the website's own page asks for, as its saveFile does (a blob link with a name).
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob(['%%PDF-1.4 test'], {type: 'application/pdf'})); a.download = 'Resume.pdf';
  document.body.append(a); a.click();
  await wait(800);

  // Moving the page away: each is refused, caught or sent to the browser, and this page stays.
  const away = [['data', 'data:text/html,' + encodeURIComponent(landedHtml('data'))],
    ['blob', URL.createObjectURL(new Blob([landedHtml('blob')], {type: 'text/html'}))],
    ['file', 'file:///etc/hosts'], ['app scheme', 'workit-auto-apply://signed-in?code=x'], ['about', 'about:blank'],
    ['login', '/login'], ['signup', '/signup?next=/app-sign-in'], ['redirect', '/redirect-out'],
    ['other', OTHER + '/landed?how=direct']];
  // A timer, not the server, waits here: a request of the page's in flight as a redirect came back made WebKit drop
  // the redirect unasked (1 run in 3), so the move neither loaded nor reached the policy.
  const sleep = ms => new Promise(done => setTimeout(done, ms));
  for (const [name, url] of away) {
    location.href = url;
    await sleep(name === 'redirect' ? 1500 : 500);
    await R('still here', name);
  }
  await R('done', 1);
})();
"""

FRAMES = 7  # same, other, srcdoc, data, blob, sandboxed, blank

# What tests/site_view_host.py runs in the page when it asks (/wants-gesture), as WebKit's evaluateJavaScript, which
# counts as a user's press.
GESTURE = """(() => {
  const opened = [window.open(%(other)s + '/landed?how=popup'), window.open('/login?from=popup'),
                  window.open('about:blank')].map(w => w === null);
  window.moved = (async () => {
    for (const step of [1, 2, 3]) { await fetch('/wait?ms=200'); history.pushState({}, '', '/hostile?step=' + step); }
  })();
  fetch('/report', {method: 'POST', body: JSON.stringify({frame: 'page', kind: 'gesture done', data: opened})});
  return 'pressed';
})()"""


class Run:
    """The two servers and what reached them."""

    def __init__(self):
        self.reports: list[dict] = []
        self.served: list[str] = []  # each path asked for, but the done checks
        self.lock = threading.Lock()
        self.site = self._serve("127.0.0.1")
        self.other = self._serve("localhost")
        self.site_url = f"http://127.0.0.1:{self.site.server_port}"
        self.other_url = f"http://localhost:{self.other.server_port}"

    def count(self, kind: str) -> int:
        with self.lock:
            return sum(r["kind"] == kind for r in self.reports)

    def _serve(self, host: str) -> ThreadingHTTPServer:
        run = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, body: bytes, kind: str = "text/html", code: int = 200, headers: dict | None = None):
                self.send_response(code)
                self.send_header("Content-Type", kind)
                self.send_header("Access-Control-Allow-Origin", "*")
                for name, value in (headers or {}).items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                with run.lock:
                    run.reports.append({**json.loads(body), "server": host})
                self._send(b"ok", "text/plain")

            def do_GET(self):
                parts = urlsplit(self.path)
                if parts.path != "/is-done":
                    run.served.append(f"{host} {self.path[:60]}")
                query = {k: v[0] for k, v in parse_qs(parts.query).items()}
                me = f"http://{host}:{self.server.server_port}"
                if parts.path == "/hostile":
                    return self._send(run.hostile())
                if parts.path == "/frame":
                    return self._send(_frame(query.get("name", "?"), f"{me}/report"))
                if parts.path == "/landed":
                    return self._send(_landed(f"landed {query.get('how', '?')}", f"{me}/report"))
                if parts.path == "/redirect-out":
                    return self._send(b"", code=302, headers={"Location": f"{run.other_url}/landed?how=redirect"})
                if parts.path in ("/login", "/signup"):
                    return self._send(_landed(f"landed {parts.path}", f"{me}/report"))
                if parts.path == "/wait":
                    time.sleep(min(float(query.get("ms", 0)), 5000) / 1000)
                    return self._send(b"ok", "text/plain")
                if parts.path == "/wait-for":
                    end = time.monotonic() + min(float(query.get("ms", 0)), 20000) / 1000
                    while run.count(query["kind"]) < int(query["n"]) and time.monotonic() < end:
                        time.sleep(0.05)
                    return self._send(b"ok", "text/plain")
                if parts.path == "/wants-gesture":
                    asked = run.count("wants gesture") > run.count("gesture done")
                    return self._send(GESTURE.replace("%(other)s", json.dumps(run.other_url)).encode() if asked
                                      else b"", "text/plain")
                if parts.path == "/wants-back":
                    return self._send(b"yes" if run.count("wants back") else b"", "text/plain")
                if parts.path == "/is-done":
                    return self._send(b"yes" if run.count("done") else b"no", "text/plain")
                return self._send(b"not here", code=404)

        server = ThreadingHTTPServer((host, 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server

    def hostile(self) -> bytes:
        landed_doc = _landed("landed NAME", f"{self.site_url}/report").decode()
        probe_src = PROBE % {"names": json.dumps(NAMES)}
        return _page("hostile", HOSTILE % {
            "other": _js(self.other_url), "frames": FRAMES, "landed": _js(landed_doc),
            "srcdoc": _js(_frame("srcdoc", "/report").decode()),
            "datadoc": _js(_frame("data", f"{self.site_url}/report").decode()),
            "blobdoc": _js(_frame("blob", f"{self.site_url}/report").decode()),
            "probe_src": _js(probe_src)})


def _js(value) -> str:
    """`value` as a script's literal inside a page: a "</script>" in it would end the page's own script."""
    return json.dumps(value).replace("</", "<\\/")


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    """One run of the hostile pages in a window: what each frame reported, and what reached the app."""
    folder = tmp_path_factory.mktemp("site-view")
    servers = Run()
    out, downloads = folder / "out.json", folder / "downloads"
    downloads.mkdir()
    subprocess.run([sys.executable, str(HOST), "--site", servers.site_url, "--path", "/hostile",
                    "--done", f"{servers.site_url}/is-done", "--out", str(out), "--downloads", str(downloads)],
                   timeout=120, check=True)
    seen = json.loads(out.read_text(encoding="utf-8"))
    seen.update(reports=servers.reports, served=servers.served, downloads=sorted(p.name for p in downloads.iterdir()),
                site=servers.site_url, other=servers.other_url)
    servers.site.shutdown()
    servers.other.shutdown()
    assert not seen["timed_out"], f"the hostile page never finished: {seen['reports'][-3:]} {seen['events'][-5:]}"
    return seen


def _probes(run) -> dict[str, dict]:
    return {r["frame"]: r["data"] for r in run["reports"] if r["kind"] == "probe"}


def test_every_frame_ran_its_probe(run):
    """Fault: a frame kind that never loaded or never ran, which would pass every test below unseen."""
    assert set(_probes(run)) == {"page", "same", "other", "srcdoc", "data", "blob", "sandboxed", "blank"}


def test_no_page_or_frame_reaches_the_apps_bridge(run):
    """Fault: the website's web view given pywebview's bridge (its configuration or user content controller shared
    with the app's web view, or jsBridge registered on it). Only the app's own page calls its bridge."""
    assert run["calls"] == ["app_page_was_here", "app page"]


def test_no_frame_sees_a_handler_but_workitApp(run):
    """Fault: any other message handler on the website's web view (pywebview's browserDelegate, copied for print)
    or pywebview's script injected into it. Seen from every frame, of every origin."""
    for name, data in _probes(run).items():
        assert data["seen"]["pywebview"] == "undefined", name
        assert {n: t for n, t in data["seen"]["handlers"].items() if n != "workitApp"} == \
            dict.fromkeys(NAMES[:-1], "undefined"), name
        assert "api called" not in data["poked"] and not any(p.endswith(" posted") for p in data["poked"]), name


def test_workitApp_takes_only_the_website_pages_good_message(run):
    """Fault: workitApp's main-frame check wired wrong (every frame here but the page posts a good message: the
    same-origin, srcdoc, blob and blank frames have the website's origin), or a shape check skipped (the page posts
    19 wrong shapes)."""
    assert run["messages"] == [{"v": 1, "type": "ready", "path": "/from-page"}]
    frames = [name for name, data in _probes(run).items() if name != "page" and data["posted"] == "posted"]
    refused = [detail for kind, detail in run["events"] if kind == "refused message"]
    assert len(frames) == 7 and sum(r.startswith("not the main frame") for r in refused) == 7, (frames, refused)
    # The page's 19 wrong shapes: WebKit drops one it can't copy (a function in it) without a word.
    assert len(refused) - 7 >= 18, refused


def test_workitApp_reads_each_frames_own_origin(run):
    """Fault: the origin taken from the web view's address (always the website's) instead of the posting frame's
    (WKFrameInfo.securityOrigin): another site's frame inside the page would pass as the website."""
    frames = [r for kind, r in run["events"] if kind == "refused message" and r.startswith("not the main frame")]
    other = urlsplit(run["other"])
    assert sum(r.endswith(f"from http://localhost:{other.port}") for r in frames) == 1, frames
    assert sum(not r.endswith((f":{urlsplit(run['site']).port}", f":{other.port}")) for r in frames) == 2, frames


def test_the_page_never_leaves_the_website(run):
    """Fault: a move away from the website loaded as the page: data:, blob:, file:, about:, the app's own scheme,
    another site, a redirect to one (WebKit asks the policy again on a redirect) or a pop-up. Each would land and
    say so; the page says it is still here after each."""
    assert not [r for r in run["reports"] if r["kind"] == "landed"]
    still = [r["data"] for r in run["reports"] if r["kind"] == "still here"]
    assert still == ["data", "blob", "file", "app scheme", "about", "login", "signup", "redirect", "other"]
    assert run["url"].startswith(f"{run['site']}/hostile")


def test_back_steps_through_each_page_the_website_added(run):
    """Fault: the app's Back (the bar's button, Cmd+[) going nowhere or the wrong way through the pages the website
    adds by its own links. Why Back runs the page's own history.go: on the website's pages (2026-12-02, signed in)
    WebKit's goBack: skipped three such moves and the full load before them; this plain page doesn't make WebKit
    skip (a press, then pages added after a fetch), so that fault is caught by hand in the try-out, not here."""
    assert next(r["data"] for r in run["reports"] if r["kind"] == "back went to") == "?step=2"


def test_the_sign_in_is_caught(run):
    """Fault: /login or /signup loaded in the web view (Google refuses its sign-in there) instead of telling the app,
    which hands the web view its session."""
    assert {urlsplit(u).path for u in run["signed_out"]} == {"/login", "/signup"}  # one /login from a pop-up


def test_another_site_opens_in_the_browser_only_on_a_press(run):
    """Fault: another site's address not handed to the default browser on the student's press (a link they pressed
    would do nothing), or handed over with no press: the page's own move, or its redirect, sent the student's browser
    anywhere, on a timer, with no end (2026-12-03, the adversarial review)."""
    other = run["other"]
    assert f"{other}/landed?how=popup" in run["outside"]  # opened in the press
    assert f"{other}/landed?how=direct" not in run["outside"]
    assert f"{other}/landed?how=redirect" not in run["outside"]


def test_no_new_window_opens(run):
    """Fault: window.open or target=_blank gives a new web view, which would take this one's configuration and
    workitApp, outside the policy. Opened as a press would: another site's goes to the browser, the sign-in is
    caught, and nothing new loads."""
    assert next(r["data"] for r in run["reports"] if r["kind"] == "gesture done") == [True, True, True]
    assert f"{run['other']}/landed?how=popup" in run["outside"]
    assert any(u.endswith("/login?from=popup") for u in run["signed_out"])


def test_the_websites_download_lands_in_the_downloads_folder(run):
    """Fault: a download the website's own page asks for (Download PDF's blob link) refused or lost."""
    assert run["downloads"] == ["Resume.pdf"]

