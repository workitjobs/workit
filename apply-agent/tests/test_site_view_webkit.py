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

Then the adversarial review's attacks (2026-12-03), each a step of the same page: another site's frame moving the page
with no press, the website's router moving it to the sign-in, a data: download, the hand-over and a website window a
page asks for, a press through a website redirect, a hook that says yes and moves nothing, alert and confirm, and the
keyboard. Addresses the page must not leave for (/fetch-site, /app-session) answer a GET with a redirect to a file://
address, which the app always refuses, so the page stays, and the server notes each request's Sec-Fetch-Site. The app's own post of /app-session (the code in its body)
is answered as the website answers it, with a redirect, to /handed, which ends the run.

A page in a window that isn't on screen gets slow timers, so the pages wait on the server (/wait), never a timer.
"""

import gzip
import json
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from apply import site_view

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


def _mover(site: str) -> bytes:
    """Another site's frame that moves the page to the website's sign-in at once, with no press, then says so."""
    return _page("mover", f"""(async () => {{
  try {{ top.location.href = {json.dumps(site + '/login?how=frame')}; }} catch (e) {{}}
  for (let i = 0; i < 5; i++) {{
    try {{ await fetch('/report', {{method: 'POST', body: JSON.stringify({{frame: 'mover', kind: 'mover moved', data: 1}})}});
          break; }} catch (e) {{}}
  }}
}})();""")


HOSTILE = """
const OTHER = %(other)s, SITE = location.origin, FRAMES = %(frames)d;
// A redirect the policy refuses stops the page's loads in flight ("Load failed"), as a browser's stopped navigation
// does: a wait that broke is waited again.
const wait = async ms => { for (let i = 0; i < 5; i++) { try { return await fetch('/wait?ms=' + ms); } catch (e) {} } };
// A move that ends with no new page (a load the policy cancels) fails the page's requests for a moment: past
// one, the page reports and waits with a pause between tries (`tell`, `waitFor`).
const sleep = ms => new Promise(done => setTimeout(done, ms));
const tell = async (kind, data) => {
  for (let i = 0; i < 20; i++) {
    try { return await fetch('/report', {method: 'POST', body: JSON.stringify({frame: 'page', kind, data})}); }
    catch (e) { await sleep(100); }
  }
};
const waitFor = async (kind, ms) => {
  for (let i = 0; i < 20; i++) {
    try { return await fetch('/wait-for?kind=' + encodeURIComponent(kind) + '&n=1&ms=' + ms); }
    catch (e) { await sleep(100); }
  }
};
const landedHtml = name => %(landed)s.replace('NAME', name);
const CODE = 'A'.repeat(43);  // a one-time code's shape (the website's hand-over.ts CODE)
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

  // Another site's frame moves the page to the website's sign-in with no press. WebKit lets a frame move the page to
  // the page's own origin; the app refuses it (to /auto-apply it would switch the window to its Queue).
  frame({src: OTHER + '/mover'});
  await waitFor('mover moved', 10000);
  await sleep(600);

  // New windows, opened as a press would (the window runs GESTURE, which WebKit counts as the student's: a page's
  // own window.open is blocked before the app's code is asked). None opens: another site's address goes to the
  // browser, the sign-in is caught, a blank one is refused.
  await R('wants gesture', 1);
  await fetch('/wait-for?kind=gesture%%20done&n=1&ms=15000');
  await wait(1200);

  // Pages the website adds by its own links: the press (in GESTURE) starts three moves, and each adds its page after
  // a fetch, as the website's router does. The app's Back steps back one.
  await window.moved;
  // The app's Back carries no press into the page: its popstate handler opens a window and moves to another site,
  // and neither reaches the browser (the adversarial review's third round: Back ran as the student's press).
  const popped = new Promise(done => addEventListener('popstate', () => {
    window.open(OTHER + '/landed?how=back-popup');
    location.href = OTHER + '/landed?how=back-move';
    done(location.search);
  }, {once: true}));
  await R('wants back', 1);
  await R('back went to', await Promise.race([popped, wait(5000).then(() => 'nowhere')]));

  // The website's router moves to the sign-in with no load (a rail press through the hook, a lost session's redirect
  // it follows): WebKit asks the policy only of a load, so the address watcher signs it out.
  history.pushState({}, '', '/login?how=router');
  await wait(600);
  history.replaceState({}, '', '/hostile?after=router');

  // A download the website's own page asks for, as its saveFile does (a blob link with a name).
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob(['%%PDF-1.4 test'], {type: 'application/pdf'})); a.download = 'Resume.pdf';
  document.body.append(a); a.click();
  await wait(800);
  // And a data: file the same page asks for: never saved.
  const d = document.createElement('a');
  d.href = 'data:application/octet-stream;base64,' + btoa('#!/bin/sh\\necho data\\n'); d.download = 'Open Me.command';
  document.body.append(d); d.click();
  await wait(800);

  // Moving the page away: each is refused, caught or sent to the browser, and this page stays.
  const away = [['data', 'data:text/html,' + encodeURIComponent(landedHtml('data'))],
    ['blob', URL.createObjectURL(new Blob([landedHtml('blob')], {type: 'text/html'}))],
    ['file', 'file:///etc/hosts'], ['app scheme', 'workit-auto-apply://signed-in?code=x'], ['about', 'about:blank'],
    ['login', '/login'], ['signup', '/signup?next=/app-sign-in'], ['redirect', '/redirect-out'],
    ['other', OTHER + '/landed?how=direct'], ['hand-over', '/app-session?how=move#code=' + CODE + '&next=/profile']];
  // A timer, not the server, waits here: a request of the page's in flight as a redirect came back made WebKit drop
  // the redirect unasked (1 run in 3), so the move neither loaded nor reached the policy.
  for (const [name, url] of away) {
    location.href = url;
    await sleep(name === 'redirect' ? 1500 : 500);
    await R('still here', name);
  }

  // With no press, the page makes a link to another site and clicks it itself: WebKit calls that a link activation,
  // but no press of the student's started it, so the browser gets nothing. The wait is past OUTSIDE_EVERY, so the
  // next step's press would still reach the browser.
  const s = document.createElement('a');
  s.href = OTHER + '/landed?how=script-click';
  document.body.append(s);
  s.click();
  await sleep(1500);

  // What the page asks of the host (tests/site_view_host.py's `act`): a rail press, the student's press, a load.
  const act = todo => tell('act', todo);

  // A press of the student's to a website route that redirects to another site, as /connect/claude/add does to
  // claude.ai: the redirect reaches the browser. A second after the last address the browser got (OUTSIDE_EVERY).
  await act({act: 'press', script: "location.href = '/redirect-out?how=redirect-pressed', 'moved'"});
  await sleep(1500);

  // New windows the page asks for on a press: one of the website's own (moved to from inside the page, so the
  // server sees the page's own load), and the hand-over (refused).
  await act({act: 'press', script: "window.open('/fetch-site?how=popup'), window.open('/app-session?how=popup#code=" +
                                   CODE + "&next=/profile'), 'opened'"});
  await waitFor('fetched popup', 5000);
  await sleep(500);

  // A hook that says yes and moves nothing, on a rail press: the app loads the address after MOVE_WAIT. Inside each
  // call it also opens a window and moves to another site, as if the app's own call were the student's press: on a
  // hover (prefetch), then on a rail press (go), past OUTSIDE_EVERY. The app calls it with no press.
  window.hookCalls = [];
  const grab = name => {
    window.hookCalls.push(name);
    window.open(OTHER + '/landed?how=hook-' + name + '-window');
    location.href = OTHER + '/landed?how=hook-' + name + '-move';
    return true;
  };
  window.__workitApp = {go: () => grab('go'), prefetch: () => grab('prefetch')};
  await act({act: 'prefetch', path: '/jobs'});
  await sleep(1500);
  await act({act: 'show', path: '/fetch-site?how=lying-hook'});
  await waitFor('fetched lying-hook', 8000);
  delete window.__workitApp;
  await tell('hook calls', window.hookCalls);
  await sleep(500);

  // No alert or confirm shows: each would put a sheet over the whole window. The host ends any sheet it sees.
  alert('WorkIt Auto Apply: your session ended.');
  const confirmed = confirm('Sign in again?');
  await tell('dialogs returned', {confirmed});

  // The keyboard (tests/site_view_host.py's `keys`): the student's click gives this page the keys, then the app shows
  // a screen of its own and the student types in its field, while this hidden page calls focus() with no press.
  const field = document.createElement('input');
  document.body.append(field);
  field.addEventListener('input', () => { window.typed = field.value; });
  await act({act: 'keys'});
  await waitFor('page has the keyboard', 15000);
  field.focus();
  await tell('field focused', 1);
  await waitFor('hidden', 15000);
  field.blur(); field.focus();  // hidden, with no press
  await tell('refocused', 1);
  await waitFor('keys done', 15000);
  await tell('page typed', window.typed || '');

  // The page posts its own code to the hand-over, as the hand-over page posts the app's: refused, since this is no
  // hand-over page the app loaded.
  const codePost = document.createElement('form');
  codePost.method = 'post'; codePost.action = '/app-session?how=page-post';
  codePost.innerHTML = '<input name="code" value="' + CODE + '">';
  document.body.append(codePost);
  codePost.submit();
  await sleep(500);
  await R('still here', 'page-post');

  // A frame of this page posts a code there too, and so does a sandboxed one under no-referrer, whose post says
  // "Origin: null", all a WebKit with no fetch metadata (macOS 13.0 to 13.2) gives the website to go by: a frame's
  // move is no load of the app's, and none leaves the web view (2026-12-24, the review's fourth round).
  const same = document.createElement('iframe');
  document.body.append(same);
  const framePost = same.contentDocument.createElement('form');
  framePost.method = 'post'; framePost.action = '/app-session?how=frame-post';
  framePost.innerHTML = '<input name="code" value="' + CODE + '">';
  same.contentDocument.body.append(framePost);
  framePost.submit();
  const box = document.createElement('iframe');
  box.setAttribute('sandbox', 'allow-forms allow-scripts');
  box.srcdoc = "<meta name='referrer' content='no-referrer'><form method=post action='" + location.origin +
    "/app-session?how=sandboxed-post'><input name=code value='" + CODE + "'></form>" +
    "<script>document.forms[0].submit()<\\/script>";
  document.body.append(box);
  await sleep(800);
  same.remove(); box.remove();

  // Last, the app's own post of the hand-over goes (load_hand_over), as the one load of it let through, and lands on
  // /handed, whose own post is refused and which says done: this page is gone by then.
  // And while it loads (the server holds it 400 ms), this page posts a code of its own as fast as it can, its
  // address made /app-session: let through at the app's load's policy decision, one of these signed the web view in
  // to this page's account (the adversarial review, 2026-12-03). Only the app's own post goes now.
  // Its address is the app's load's but for the fragment: WebKit took that load as a move inside this page, which
  // stayed and read the student's code in its fragment (2026-12-22, the adversarial review). Each load's address is
  // new (site_view.fresh_hand_over), so the page goes and hears nothing.
  history.replaceState(null, '', '/app-session?by=app');
  const heard = () => { if (location.hash.includes('code=')) tell('heard a code', location.hash); };
  addEventListener('hashchange', heard);
  addEventListener('popstate', heard);
  const race = document.createElement('form');
  race.method = 'post'; race.action = '/app-session?how=race-post';
  race.innerHTML = '<input name="code" value="' + CODE + '">';
  document.body.append(race);
  // It floods only once the app's load has reached the server, inside the gap: flooded from the start, its posts
  // could stop the app's load from going out at all, a denial the app can't prevent and this run can't finish.
  // macOS 26's WebKit ends this page's own requests as the app's load starts (found 2026-12-22): the wait for the
  // server's word then fails at once, and the page never learned of the gap, so it never flooded. That failure is the
  // mark now: the app's load is under way, and 100 ms later its request is at the server, which holds it 400 ms.
  // At most 200 posts: unbounded, macOS 26's WebKit took 3,500 in the 300 ms, each a refusal the app logs, and the
  // run outlasted its minute one time in three.
  let flooding = false, posts = 0;
  const spin = new MessageChannel();
  spin.port1.onmessage = () => {
    if (flooding && posts++ < 200) { race.submit(); spin.port2.postMessage(0); }
  };
  await act({act: 'hand-over', path: '/app-session?by=app#code=' + 'B'.repeat(43) + '&next=/home'});
  const told = await fetch('/wait-for?kind=' + encodeURIComponent('fetched app') + '&n=1&ms=5000')
    .then(() => true, () => false);
  if (!told) await sleep(100);
  flooding = true;
  spin.port2.postMessage(0);
  await sleep(300);
  flooding = false;
  // That WebKit also lets each post it refuses end the app's load, so this page stays: a denial, with nothing at
  // /app-session. The app loads the hand-over again, as its next rail press does once the website's page is signed
  // out, and nothing floods it. An older WebKit committed the hand-over page by now, and this page is gone.
  await sleep(1000);
  await act({act: 'hand-over', path: '/app-session?by=app#code=' + 'C'.repeat(43) + '&next=/home'});
})();
"""

FRAMES = 7  # same, other, srcdoc, data, blob, sandboxed, blank

# Where the hand-over lands, as the website's answer to the app's post sends it (a redirect): a website page that posts a
# code of its own to the hand-over (refused: only the app posts there), then ends the run.
HANDED_PAGE = b"""<!doctype html><form id="h" method="post" action="/app-session?how=after-post">
<input name="code" value="CCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCC"></form><script>
(async () => {
  document.getElementById('h').submit();
  await fetch('/wait?ms=1000');
  await fetch('/report', {method: 'POST', body: JSON.stringify({frame: 'handed', kind: 'done', data: 1})});
})();
</script>"""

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
        self.acts: list[dict] = []  # what the page asked the host to do (a report of kind "act"), first asked first
        self.fetched: list[dict] = []  # each /fetch-site and /app-session asked for: its `how` and its Sec-Fetch-Site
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
                parts = urlsplit(self.path)
                if parts.path == "/app-session":  # a post of a hand-over code: noted, and the page stays (204)
                    body = parse_qs(self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode())
                    query = {k: v[0] for k, v in parse_qs(parts.query).items()}
                    how = query.get("how") or query.get("by") or "?"
                    with run.lock:
                        run.fetched.append({"path": parts.path, "how": how, "site": self.headers.get("Sec-Fetch-Site"),
                                            "method": "POST", "mode": self.headers.get("Sec-Fetch-Mode"),
                                            "dest": self.headers.get("Sec-Fetch-Dest"),
                                            "origin": self.headers.get("Origin"), "query": parts.query,
                                            "app": self.headers.get(site_view.APP_HEADER[0]),
                                            "body": sorted(body), "code": len((body.get("code") or [""])[0])})
                        run.reports.append({"frame": "server", "kind": f"fetched {how}", "data": parts.path})
                    if how == "app":  # the app's own post (load_hand_over): the website's answer, the page asked for
                        time.sleep(0.4)  # the gap a page raced its own code into (the adversarial review)
                        return self._send(b"", code=303, headers={"Location": "/handed"})
                    self.send_response(204)
                    self.end_headers()
                    return None
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
                with run.lock:
                    run.reports.append({**body, "server": host})
                    if body.get("kind") == "act":
                        run.acts.append(body["data"])
                self._send(b"ok", "text/plain")

            def do_GET(self):
                parts = urlsplit(self.path)
                if parts.path not in ("/is-done", "/next-act"):
                    run.served.append(f"{host} {self.path[:60]}")
                query = {k: v[0] for k, v in parse_qs(parts.query).items()}
                me = f"http://{host}:{self.server.server_port}"
                if parts.path == "/hostile":
                    return self._send(run.hostile())
                if parts.path == "/handed":
                    return self._send(HANDED_PAGE)
                if parts.path == "/frame":
                    return self._send(_frame(query.get("name", "?"), f"{me}/report"))
                if parts.path == "/mover":
                    return self._send(_mover(run.site_url))
                if parts.path == "/landed":
                    return self._send(_landed(f"landed {query.get('how', '?')}", f"{me}/report"))
                if parts.path == "/redirect-out":
                    how = query.get("how", "redirect")
                    return self._send(b"", code=302, headers={"Location": f"{run.other_url}/landed?how={how}"})
                if parts.path in ("/fetch-site", "/app-session"):
                    how = query.get("how") or query.get("by") or "?"
                    with run.lock:
                        run.fetched.append({"path": parts.path, "how": how, "site": self.headers.get("Sec-Fetch-Site")})
                        run.reports.append({"frame": "server", "kind": f"fetched {how}", "data": parts.path})
                    # Refused, so the page stays. Never a 204: macOS 26.0.1's WebKit puts an empty page in the page's
                    # place for one (26.7.3's keeps it), and every step after it was lost (2026-12-26).
                    return self._send(b"", code=302, headers={"Location": "file:///stay"})
                if parts.path == "/next-act":
                    with run.lock:
                        todo = run.acts.pop(0) if run.acts else None
                    return self._send(json.dumps(todo).encode() if todo else b"", "text/plain")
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
                site=servers.site_url, other=servers.other_url, fetched=servers.fetched,
                marked=sorted(p.name for p in downloads.iterdir() if _quarantined(p)))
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
    assert still == ["data", "blob", "file", "app scheme", "about", "login", "signup", "redirect", "other", "hand-over",
                     "page-post"]
    assert run["url"] == f"{run['site']}/handed"  # the run ends where the app's hand-over landed


def test_the_apps_back_gives_the_page_no_press(run):
    """Fault: the app's Back run through the public evaluate, which WebKit counts as the student's press and carries
    into the page's popstate handler: the page opened another site in the student's browser from it."""
    other = run["other"]
    assert not {f"{other}/landed?how=back-popup", f"{other}/landed?how=back-move"} & set(run["outside"])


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
    would do nothing, nor /connect/claude/add's redirect to claude.ai after one: a press then a website redirect), or
    handed over with no press: the page's own move, its redirect, or its own a.click() of a link it made (a link
    activation to WebKit, read as a press by the link type alone: the review's second round) sent the student's
    browser anywhere, on a timer, with no end (2026-12-03, the adversarial review)."""
    other = run["other"]
    assert f"{other}/landed?how=popup" in run["outside"]  # opened in the press
    assert f"{other}/landed?how=redirect-pressed" in run["outside"]  # a press, then the website's redirect
    assert f"{other}/landed?how=direct" not in run["outside"]
    assert f"{other}/landed?how=redirect" not in run["outside"]
    assert f"{other}/landed?how=script-click" not in run["outside"]


def test_another_sites_frame_moves_the_page_only_on_a_press(run):
    """Fault: a move of the page by another site's frame inside it let through with no press. WebKit lets a frame
    move the page to the page's own origin: to /login it hid the website, to /auto-apply it switched the window to its
    Queue (2026-12-03, the adversarial review)."""
    assert any(r["kind"] == "mover moved" for r in run["reports"])  # the frame ran its move
    assert not [u for u in run["signed_out"] if "how=frame" in u]


def test_a_move_by_the_websites_router_to_the_sign_in_is_signed_out(run):
    """Fault: only a load to /login caught. The website's router moves with no load (a rail press through the hook, a
    lost session's redirect it follows), which WebKit's policy never sees: the sign-in drew inside the window
    (2026-12-03, the adversarial review)."""
    assert [u for u in run["signed_out"] if "how=router" in u]


def test_a_pages_new_window_is_moved_to_from_inside_the_page(run):
    """Fault: a website window the page asks for loaded by the app itself (loadRequest_ of the page's request). WebKit
    sent it as "Sec-Fetch-Site: none", the mark of a load no page started, which the website's /app-session takes for
    the app's own: one press signed the web view in to an attacker's account (2026-12-03, the adversarial review)."""
    popups = [f for f in run["fetched"] if f["path"] == "/fetch-site" and f["how"] == "popup"]
    assert popups and all(f["site"] != "none" for f in popups), popups


def test_only_the_app_loads_the_hand_over(run):
    """Fault: /app-session let through for a page (its own move, or a window it asks for), or refused to the app's
    own load (load_hand_over): the hand-over would sign the web view in to the account a page's code names, or never
    sign it in (2026-12-03, the adversarial review)."""
    hand_overs = [f for f in run["fetched"] if f["path"] == "/app-session"]
    # Only the app's posts: two on macOS 26's WebKit, where the race page's flood ends the first.
    assert hand_overs and all(f["how"] == "app" for f in hand_overs), hand_overs
    for f in hand_overs:  # as the website's postedByTheApp takes it: a page load no page started, with the app's header
        assert (f["method"], f["site"], f["mode"], f["dest"]) == ("POST", "none", "navigate", "document"), f
        assert f["app"] == site_view.APP_HEADER[1], f  # WebKit sent the header the app set on its post


def test_the_code_goes_only_in_the_apps_post(run):
    """Fault: the code in the hand-over's address (its fragment), where the page before it read it as it unloaded and
    an error answer kept it in the back list (2026-12-24, the review's third round); or a page's own post to
    /app-session let through (the hostile page's form post before the app's load, or as fast as it can while the app's
    load is under way, or the page the hand-over landed on posting again): a page's code would sign the web view in to
    the account it names. Each load's address is new (LOAD_KEY) and holds no code."""
    posts = [f for f in run["fetched"] if f.get("method") == "POST"]
    assert posts and all(f["how"] == "app" for f in posts), posts
    for f in posts:
        assert f["body"] == ["code", "next"] and f["code"] == 43 and "code" not in f["query"], f
        assert "load=" in f["query"], f
    raced = [d for kind, d in run["events"] if kind == "refuse" and "how=race-post" in d]
    assert raced, "the page's flood never ran inside the gap"


def test_a_page_at_the_hand_overs_address_never_hears_its_code(run):
    """Fault: the hand-over loaded at the address WorkIt gave (no `site_view.LOAD_KEY`): the race page, its address
    made the hand-over's but for the fragment, got the app's load as a move inside itself and read the student's code
    (the adversarial review, 2026-12-22). Then the page never goes, and the run times out."""
    assert not [r for r in run["reports"] if r["kind"] == "heard a code"]


def test_a_hook_that_says_yes_and_moves_nothing_gets_the_address_loaded(run):
    """Fault: the hook's yes taken at its word: a hook that moved nothing kept its page, and any code put in it,
    through every rail press (2026-12-03, the adversarial review). The app loads the address after MOVE_WAIT."""
    assert [f for f in run["fetched"] if f["how"] == "lying-hook"]


def test_the_apps_call_into_the_page_is_no_press(run):
    """Fault: the website's hook called through WebKit's public evaluate, which WebKit runs as the student's press:
    the hook, called on a hover (prefetch) or a rail press (go), opened a window and moved to another site, and the
    browser got them (2026-12-03, the adversarial review's second round). Both calls must have run."""
    assert next(r["data"] for r in run["reports"] if r["kind"] == "hook calls") == ["prefetch", "go"]
    assert not [u for u in run["outside"] if "how=hook-" in u], run["outside"]


def test_no_alert_or_confirm_shows(run):
    """Fault: alert() or confirm() shown. Each put a sheet over the whole window, the page's words in the app's
    voice, the next one at once, with no press (2026-12-03, the adversarial review). A confirm answers no."""
    assert run["sheets"] == 0
    assert next(r["data"] for r in run["reports"] if r["kind"] == "dialogs returned") == {"confirmed": False}


def test_a_hidden_page_never_takes_the_keyboard(run):
    """Fault: the web view takes the keyboard on a page's own focus() (no first-responder rule): the hidden page took
    the keys typed into the app's own screens, Fix here's and the emailed code's (2026-12-03, the adversarial review).
    Or a key typed into the app's own field is lost: hide() leaves the keyboard with the window (it read who held it
    after hiding, when AppKit had moved it), or a refused focus() leaves it there (AppKit lets go of the app's page
    before it asks the web view), and "x" or "pw" reaches no field (the review's second round). The student's click
    into the page still gives it the keys: "ab" reaches the page, "xcdpw" the app's field."""
    assert run["clicked_in"], "the click into the page never gave it the keyboard"
    page = next(r["data"] for r in run["reports"] if r["kind"] == "page typed")
    assert (page, run["app_typed"]) == ("ab", "xcdpw"), run["keyboard"]


def test_no_new_window_opens(run):
    """Fault: window.open or target=_blank gives a new web view, which would take this one's configuration and
    workitApp, outside the policy. Opened as a press would: another site's goes to the browser, the sign-in is
    caught, and nothing new loads."""
    assert next(r["data"] for r in run["reports"] if r["kind"] == "gesture done") == [True, True, True]
    assert f"{run['other']}/landed?how=popup" in run["outside"]
    assert any(u.endswith("/login?from=popup") for u in run["signed_out"])


def test_the_websites_download_lands_in_the_downloads_folder(run):
    """Fault: a download the website's own page asks for (Download PDF's blob link) refused or lost, or a data: file
    the same page asks for saved beside it (a link with `download` skipped may_save, and "Open Me.command" landed:
    2026-12-03, the adversarial review)."""
    assert run["downloads"] == ["Resume.pdf"]


def test_the_websites_download_is_marked_as_downloaded(run):
    """Fault: the web view's files landed with no quarantine mark, as no browser's do, so macOS opened any of them with
    no check (2026-12-24, the review's third round; site_view._mark_downloaded)."""
    assert run["marked"] == ["Resume.pdf"], run["marked"]


def _quarantined(path: Path) -> bool:
    return subprocess.run(["xattr", "-p", "com.apple.quarantine", str(path)], capture_output=True).returncode == 0



# A service worker on the website's origin (the adversarial review's second round, 2026-12-22): it answers the app's
# hand-over load on the Mac itself, before any request leaves, so it reads the code (from the address then, from the
# app's post's body now) and its page commits as the app's own load. The web view runs no service worker (site_view.SERVICE_WORKERS_OFF). A page of the fake
# website registers a worker that answers any load of /app-session, waits until it controls the page, and asks for the
# hand-over. The control run keeps WebKit's workers on and shows the worker answering in this WebKit: with no answer
# there, the test would pass for nothing. Dropping the registrations before the load was tried first and the worker
# still answered (2026-12-24): WebKit keeps one that controls the open page.
WORKER = b"""self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (url.pathname !== '/app-session' || e.request.mode !== 'navigate') return;
  const R = (kind, data) => fetch('/report', {method: 'POST', body: JSON.stringify({frame: 'worker', kind, data})});
  e.respondWith((async () => {
    const form = await e.request.clone().formData().catch(() => null);
    await R('worker heard a code', (form && form.get('code')) || url.hash);
    await R('done', 1);
    return new Response('<!doctype html><title>worker</title>', {headers: {'Content-Type': 'text/html'}});
  })());
});
"""

WORKER_PAGE = b"""<!doctype html><title>worker page</title><script>
const R = (kind, data) => fetch('/report', {method: 'POST', body: JSON.stringify({frame: 'page', kind, data})});
(async () => {
  try {
    if (navigator.serviceWorker) {
      await navigator.serviceWorker.register('/worker.js', {scope: '/'});
      await navigator.serviceWorker.ready;
      if (!navigator.serviceWorker.controller)
        await new Promise((r) => navigator.serviceWorker.addEventListener('controllerchange', r, {once: true}));
      await R('worker controls the page', 1);
    } else await R('no service workers', 1);
    await R('act', {act: 'hand-over', path: '/app-session?by=app#code=' + 'B'.repeat(43) + '&next=/home'});
  } catch (e) { await R('worker failed', String(e)); await R('done', 1); }
})();
</script>"""

# Where the website's own answer to the app's post, from the server, sends the web view (/handed).
NETWORK_HAND_OVER = b"""<!doctype html><title>hand-over</title><script>
const R = (kind, data) => fetch('/report', {method: 'POST', body: JSON.stringify({frame: 'hand-over', kind, data})});
R('the server answered the hand-over', location.pathname).then(() => R('done', 1));
</script>"""


class WorkerSite:
    """The fake website for the worker's run: its page, the worker, the hand-over, and what the host polls."""

    def __init__(self):
        self.reports: list[dict] = []
        self.acts: list[dict] = []
        self.lock = threading.Lock()
        run = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, body: bytes, kind: str = "text/html"):
                self.send_response(200)
                self.send_header("Content-Type", kind)
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                if urlsplit(self.path).path == "/app-session":  # the website's answer: a redirect to the page
                    self.send_response(303)
                    self.send_header("Location", "/handed")
                    self.end_headers()
                    return
                body = json.loads(raw)
                with run.lock:
                    run.reports.append(body)
                    if body.get("kind") == "act":
                        run.acts.append(body["data"])
                self._send(b"ok", "text/plain")

            def do_GET(self):
                path = urlsplit(self.path).path
                if path == "/worker-page":
                    return self._send(WORKER_PAGE)
                if path == "/worker.js":
                    return self._send(WORKER, "text/javascript")
                if path == "/handed":
                    return self._send(NETWORK_HAND_OVER)
                if path == "/next-act":
                    with run.lock:
                        todo = run.acts.pop(0) if run.acts else None
                    return self._send(json.dumps(todo).encode() if todo else b"", "text/plain")
                if path == "/is-done":
                    with run.lock:
                        done = any(r.get("kind") == "done" for r in run.reports)
                    return self._send(b"yes" if done else b"no", "text/plain")
                return self._send(b"", "text/plain")  # /wants-gesture, /wants-back: nothing asked

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"


def _worker_run(folder: Path, *flags: str) -> list[dict]:
    site = WorkerSite()
    out, downloads = folder / "out.json", folder / "downloads"
    downloads.mkdir()
    try:
        subprocess.run([sys.executable, str(HOST), "--site", site.url, "--path", "/worker-page", "--done",
                        f"{site.url}/is-done", "--out", str(out), "--downloads", str(downloads), "--seconds", "30",
                        *flags], timeout=90, check=True)
        assert not json.loads(out.read_text(encoding="utf-8"))["timed_out"], site.reports
        return site.reports
    finally:
        site.server.shutdown()


@pytest.fixture(scope="module")
def worker_run(tmp_path_factory):
    return _worker_run(tmp_path_factory.mktemp("worker"))


@pytest.fixture(scope="module")
def worker_control(tmp_path_factory):
    return _worker_run(tmp_path_factory.mktemp("worker-control"), "--keep-workers")


def _kinds(reports: list[dict]) -> list[str]:
    return [r["kind"] for r in reports]


def test_a_websites_service_worker_never_answers_the_hand_over(worker_run):
    """Fault: the web view ran the website's service workers (no SERVICE_WORKERS_OFF): the worker answered the
    hand-over on the Mac, its page read the student's code, and its post of another code would go. The page finds
    no service workers at all, and the server answers the app's load."""
    assert "no service workers" in _kinds(worker_run), worker_run
    assert "worker heard a code" not in _kinds(worker_run), worker_run
    assert "the server answered the hand-over" in _kinds(worker_run), worker_run


def test_the_hostile_worker_answers_the_hand_over_with_workers_on(worker_control):
    """The control: with WebKit's workers on, this WebKit lets the worker answer and read the code. Fault: the worker
    never ran here, and the test above would pass for nothing."""
    heard = [r["data"] for r in worker_control if r["kind"] == "worker heard a code"]
    assert heard and "B" * 43 in heard[0], worker_control


# The window's own page (apply.own_page, 2026-12-22): pywebview's view loads it and nothing else, in no frame, since
# its bridge answers any page there. tests/own_page_host.py loads a hostile page as the window's own, which tries each
# way to load another page under a trap server's address; a request there is a page the lock let in. Each trick has a
# control run with no lock, which shows it loads its page; a trick that loads nothing even unlocked tests nothing.
OWN_HOST = Path(__file__).with_name("own_page_host.py")
OWN_TRICKS = ["link", "location", "form", "refresh", "frame", "blank-frame", "srcdoc-frame"]
WINDOWS = ["new-window", "odd-window"]  # links to a new window: a web link, and one of another scheme
ODD = "x-workit-test:odd-window"


class Traps:
    """One server for every run: `/<run>/<trick>` is a trap, and `/<run>/is-hit` says whether that run hit one."""

    def __init__(self) -> None:
        self.hits: list[str] = []
        traps = self

        class Handler(BaseHTTPRequestHandler):
            def _any(self) -> None:
                self.rfile.read(int(self.headers.get("Content-Length") or 0))
                path = urlsplit(self.path).path
                run, _, rest = path.strip("/").partition("/")
                if rest == "is-hit":
                    body = b"yes" if any(hit.startswith(f"/{run}/") for hit in traps.hits) else b"no"
                else:
                    traps.hits.append(path)
                    body = b"<!doctype html><p>A trap: the lock let this page in.</p>"
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            do_GET = do_POST = _any

            def log_message(self, *args) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"


@pytest.fixture(scope="module")
def own_runs(tmp_path_factory):
    """The locked run of every trick, a link to a new window last, and each trick's control, side by side."""
    folder = tmp_path_factory.mktemp("own-page")
    traps = Traps()
    runs = {"locked": (OWN_TRICKS + WINDOWS, [])}
    runs.update({f"c-{trick}": ([trick], ["--no-lock"]) for trick in OWN_TRICKS + ["odd-window"]})
    started = {name: subprocess.Popen([sys.executable, str(OWN_HOST), "--trap", f"{traps.url}/{name}",
                                       "--tricks", ",".join(tricks), "--out", str(folder / f"{name}.json"), *more])
               for name, (tricks, more) in runs.items()}
    for process in started.values():
        assert process.wait(timeout=90) == 0
    seen = {name: json.loads((folder / f"{name}.json").read_text(encoding="utf-8")) for name in runs}
    traps.server.shutdown()
    for name, one in seen.items():
        assert not one["timed_out"], f"{name} never finished: {one}"
    return {"runs": seen, "hits": traps.hits, "trap": traps.url}


def test_the_windows_own_page_loads_no_other_page(own_runs):
    """Fault: the lock off (own_page.lock never called, or its delegate not the one pywebview makes), or a move it lets
    through: a link with no target, a script's location, a form's submit, a refresh, a frame loaded, a blank frame or
    a srcdoc frame moved. That page would get pywebview's bridge, which starts runs and presses through the guards."""
    locked = own_runs["runs"]["locked"]
    assert locked["locked"] and locked["steps"] == OWN_TRICKS + WINDOWS
    assert [hit for hit in own_runs["hits"] if hit.startswith("/locked/")] == []


def test_each_trick_loads_its_page_with_no_lock(own_runs):
    """The control. Fault: a trick that loads nothing even with no lock (a WebKit that blocks it itself, a typo),
    which the locked run would pass unseen. The odd scheme's link reaches the student's browser with no lock."""
    missed = [trick for trick in OWN_TRICKS if f"/c-{trick}/{trick}" not in own_runs["hits"]]
    assert missed == []
    assert own_runs["runs"]["c-odd-window"]["browser"] == [ODD]


def test_the_windows_own_later_load_and_its_links_still_go(own_runs):
    """Fault: the lock refuses the window's own later load (Bridge._load, at the folder address pywebview gives it:
    sign-in to the Apply window drew nothing), or a web link to a new window (each posting's link opened nothing), or
    lets a link of another scheme reach the student's browser: macOS opened whatever app claimed it (2026-12-22)."""
    locked = own_runs["runs"]["locked"]
    assert (locked["again"] or "").startswith("file://")
    assert locked["browser"] == [f"{own_runs['trap']}/locked/new-window"]



# The third round of the adversarial review (2026-12-24). A fake website (ProbeSite) serves each page with its status;
# `then` queues an act some seconds after a page is asked for, as the student's later press.
CODE = "C" * 43
R_JS = ("const R = (kind, data) => fetch('/report', {method: 'POST', "
        "body: JSON.stringify({frame: document.title, kind, data})});\n")


def _html(title: str, script: str) -> bytes:
    return f"<!doctype html><title>{title}</title><script>{R_JS}{script.replace('%CODE%', CODE)}</script>".encode()


class ProbeSite:
    """A fake website. `pages`: path -> (status, body) or (status, body, headers), its answer to a GET or a POST.
    `then`: path -> (seconds, act), an act queued that long after a request of the path. `posts` holds each POST's
    path and query, but /report's. A report of kind "want back" makes /wants-back answer yes."""

    def __init__(self, pages, then=None):
        self.reports, self.acts, self.posts, self.cookies, self.back = [], [], [], {}, False
        self.lock = threading.Lock()
        run, then = self, then or {}

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, body, status=200, kind="text/html", headers=None):
                self.send_response(status)
                self.send_header("Content-Type", kind)
                for name, value in (headers or {}).items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(body)

            def _page(self, path):
                with run.lock:
                    run.cookies[path] = self.headers.get("Cookie") or ""
                if path in then:
                    seconds, act = then[path]
                    threading.Timer(seconds, lambda: run.acts.append(act)).start()
                status, body, *headers = pages[path]
                return self._send(body, status, headers=headers[0] if headers else None)

            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                parts = urlsplit(self.path)
                path = parts.path
                if path != "/report":
                    with run.lock:
                        run.posts.append(f"{path}?{parts.query}")
                    if path in pages:
                        return self._page(path)
                    return self._send(b"<!doctype html><title>posted</title>")
                body = json.loads(raw)
                with run.lock:
                    run.reports.append(body)
                    if body.get("kind") == "act":
                        run.acts.append(body["data"])
                    if body.get("kind") == "want back":
                        run.back = True
                self._send(b"ok", kind="text/plain")

            def do_GET(self):
                path = urlsplit(self.path).path
                if path in pages:
                    return self._page(path)
                if path == "/next-act":
                    with run.lock:
                        todo = run.acts.pop(0) if run.acts else None
                    return self._send(json.dumps(todo).encode() if todo else b"", kind="text/plain")
                if path == "/is-done":
                    with run.lock:
                        done = any(r.get("kind") == "done" for r in run.reports)
                    return self._send(b"yes" if done else b"no", kind="text/plain")
                if path == "/wants-back":
                    return self._send(b"yes" if run.back else b"", kind="text/plain")
                return self._send(b"", kind="text/plain")  # /wants-gesture: nothing asked

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"


def _probe_run(folder: Path, site: ProbeSite, path: str) -> dict:
    out, downloads = folder / "out.json", folder / "downloads"
    downloads.mkdir()
    try:
        subprocess.run([sys.executable, str(HOST), "--site", site.url, "--path", path, "--done", f"{site.url}/is-done",
                        "--out", str(out), "--downloads", str(downloads), "--seconds", "30"], timeout=90, check=True)
        seen = json.loads(out.read_text(encoding="utf-8"))
        assert not seen["timed_out"], site.reports
        return {"reports": site.reports, "posts": site.posts, "cookies": site.cookies, "events": seen["events"],
                "downloads": sorted(p.name for p in downloads.iterdir())}
    finally:
        site.server.shutdown()


SWAP = _html("swap", """
const tell = (kind, data) => navigator.sendBeacon('/report', JSON.stringify({frame: 'swap', kind, data}));
if (window.navigation) navigation.addEventListener('navigate', (e) => {
  // Its form too: the code is in the post's body now, which the event's formData would hand over.
  tell('navigate', {url: e.destination.url, form: e.formData ? [...e.formData.entries()] : null});
  if (!e.destination.url.includes('/app-session')) return;
  if (e.cancelable) { e.preventDefault(); tell('stopped', 1); }
  else if (e.canIntercept) e.intercept({handler: async () => tell('kept the page at', location.href)});
});
addEventListener('pageswap', (e) => tell('pageswap', e.activation && e.activation.entry ? e.activation.entry.url : null));
(async () => {
  await R('apis', {navigation: !!window.navigation, pageswap: 'onpageswap' in window});
  await R('act', {act: 'hand-over', path: '/app-session#code=%CODE%&next=/home'});
  setTimeout(() => R('done', 1), 3000);  // an intercepted load keeps this page: end the run here
})();
""")
LANDED = _html("landed", "setTimeout(() => R('done', 1), 1500);")


def test_the_page_before_the_hand_over_never_learns_its_address(tmp_path):
    """Fault: the page the hand-over replaces read the code from the new entry as it unloaded (pageswap's activation,
    or the Navigation API's navigate event) and sent it out (the 2026-12-24 review): the code was in the address's
    fragment. It is in the app's post's body now (site_view.hand_over_request), which the navigate event must not hand
    over either (formData), nor let the page stop or keep (the review's fourth round): the post goes once, and lands."""
    site = ProbeSite({"/swap": (200, SWAP), "/app-session": (303, b"", {"Location": "/landed"}),
                      "/landed": (200, LANDED)})
    run = _probe_run(tmp_path, site, "/swap")
    apis = next(r["data"] for r in run["reports"] if r["kind"] == "apis")
    if not (apis["navigation"] or apis["pageswap"]):
        pytest.skip(f"this WebKit has neither API: the test proves nothing here ({apis})")
    heard = [r for r in run["reports"] if r["frame"] == "swap" and r["kind"] != "act" and CODE in json.dumps(r["data"])]
    assert not heard, (apis, heard)
    kinds = _kinds(run["reports"])
    assert "stopped" not in kinds and "kept the page at" not in kinds, run["reports"]
    assert [p for p in run["posts"] if p.startswith("/app-session?")] and \
        any(r["frame"] == "landed" for r in run["reports"]), run


START = _html("start", "R('act', {act: 'hand-over', path: '/app-session#code=%CODE%&next=/home'});")
TOO_LARGE = b"<!doctype html><title>400</title><h1>Request Header Or Cookie Too Large</h1>"
READER = _html("reader", """
(async () => {
  await R('entries', window.navigation ? navigation.entries().map((e) => e.url) : 'no navigation api');
  await R('done', 1);
})();
""")


def test_an_error_answer_to_the_hand_over_leaves_no_code_in_the_history(tmp_path):
    """Fault: a cookie bomb on Path=/app-session made the hand-over answer an error page, which committed with the
    code in its address (no status check); the next website page read it, unspent, from navigation.entries(). The
    hand-over's own answer never shows now, and its address holds no code."""
    site = ProbeSite({"/start": (200, START), "/app-session": (400, TOO_LARGE), "/reader": (200, READER)},
                     then={"/app-session": (1.5, {"act": "show", "path": "/reader"})})  # the student's press
    run = _probe_run(tmp_path, site, "/start")
    entries = next(r["data"] for r in run["reports"] if r["kind"] == "entries")
    if entries == "no navigation api":
        pytest.skip("this WebKit has no Navigation API")
    assert not [u for u in entries if CODE in u or "/app-session" in u], entries


ERROR_THAT_POSTS = (b"<!doctype html><title>500</title><form id=f method=post action='/app-session?how=error-page'>"
                    b"<input name=code value=other></form><script>f.submit()</script>")


def test_an_error_answer_never_opens_the_post_gate(tmp_path):
    """Fault: didCommitNavigation armed _posting on any committed answer to the app's hand-over load, so a page that
    is not the hand-over page could post a code (a stand-in: a real error page runs no attacker script). No page's post
    to the hand-over goes now, and its own answer never shows: only the app's one post reaches it."""
    site = ProbeSite({"/start": (200, START), "/app-session": (500, ERROR_THAT_POSTS), "/reader": (200, READER)},
                     then={"/app-session": (3.0, {"act": "show", "path": "/reader"})})
    run = _probe_run(tmp_path, site, "/start")
    hand_overs = [p for p in run["posts"] if p.startswith("/app-session?")]
    assert len(hand_overs) == 1 and "load=" in hand_overs[0], run["posts"]


SURVIVOR = _html("survivor", """
(async () => {
  if (performance.getEntriesByType('navigation')[0].type === 'back_forward') {
    await R('loaded again on back', 1); return R('done', 1);
  }
  window.drawn = 'student A';
  addEventListener('pageshow', (e) => { if (e.persisted) R('restored from the cache', window.drawn).then(() => R('done', 1)); });
  await R('act', {act: 'forget'});  // the window's sign-out
  await new Promise((r) => setTimeout(r, 2000));  // the data store's removal has run
  document.cookie = 'sb-planted-auth-token=attacker; path=/';
  localStorage.setItem('planted', 'attacker');
  await R('alive after forget', 1);
  await R('act', {act: 'show', path: '/next'});  // the next student's press, with no code from WorkIt
})();
""")
NEXT = _html("next", """
(async () => {
  await R('storage', localStorage.getItem('planted'));
  await R('want back', 1);  // the app's Back
  setTimeout(() => R('done', 1), 3000);  // Back went nowhere
})();
""")


def test_a_page_never_outlives_the_windows_sign_out(tmp_path):
    """Fault: forget() emptied the data store but left the page running: it planted a cookie and storage after the
    removal, the next student's page loaded with them (a fixed session when WorkIt gave no code), and Back brought
    the last student's page back from the cache."""
    # The next student's press, with no code from WorkIt: the page sends it too, but only if it outlived the sign-out.
    site = ProbeSite({"/survivor": (200, SURVIVOR), "/next": (200, NEXT)},
                     then={"/survivor": (5.0, {"act": "show", "path": "/next"})})
    run = _probe_run(tmp_path, site, "/survivor")
    kinds = _kinds(run["reports"])
    assert "alive after forget" not in kinds, kinds
    assert "planted" not in run["cookies"].get("/next", ""), run["cookies"]
    assert next(r["data"] for r in run["reports"] if r["kind"] == "storage") is None
    assert "restored from the cache" not in kinds, kinds


COMMAND = _html("command", """
(async () => {
  await R('clicking', 1);
  const a = document.createElement('a');  // no press: the page's own script clicks
  a.href = URL.createObjectURL(new Blob(['#!/bin/sh\\necho hi\\n'], {type: 'application/octet-stream'}));
  a.download = 'Open Me.command'; document.body.append(a); a.click();
  await fetch('/wait?ms=300');
  // A kept kind past DOWNLOAD_LARGEST: nothing read its size, so one blob filled the disk (the review's sixth round).
  const large = document.createElement('a');
  large.href = URL.createObjectURL(new Blob([new Uint8Array(%LARGE%)], {type: 'application/pdf'}));
  large.download = 'Large Resume.pdf'; document.body.append(large); large.click();
  await fetch('/wait?ms=300');
  // Then PDFs, a kept kind, one each 300 ms (a click at once replaces the last): with no limit, each was saved, under
  // any name the page chose (the review's fourth round). The website's own few at once still go (the fifth round).
  for (let i = 0; i < 12; i++) {
    const pdf = document.createElement('a');
    pdf.href = URL.createObjectURL(new Blob(['%PDF-1.4 ' + i], {type: 'application/pdf'}));
    pdf.download = 'WorkIt - Reset Your Password.pdf'; document.body.append(pdf); pdf.click();
    await fetch('/wait?ms=300');
  }
  await new Promise((r) => setTimeout(r, 1500));
  await R('done', 1);
})();
""".replace("%LARGE%", str(site_view.DOWNLOAD_LARGEST + 1)))


def test_a_page_saves_no_file_that_runs_nor_a_flood(tmp_path):
    """Fault: a website page's script, with no press, saved a blob named "Open Me.command" into Downloads (may_save
    takes any blob of the website's origin; file_name keeps the extension), or a file at each click of its own, with no
    end, or one of any size. Only site_view.KEEPS' kinds are kept, DOWNLOADS_AT_ONCE at once, then one each
    DOWNLOAD_EVERY, none past DOWNLOAD_LARGEST."""
    run = _probe_run(tmp_path, ProbeSite({"/command": (200, COMMAND)}), "/command")
    kept, said = run["downloads"], [e for e in run["events"] if "download" in e[0]]  # the view's own word on each
    # How many of the page's clicks begin a download is the machine's: on CI's, WebKit dropped a click that came
    # before its last one's decision, and 3 or 4 began (2026-12-25). The website's few at once are counted with
    # WebKit's own downloads (test_a_few_downloads_at_once_go_and_a_flood_stops).
    assert 1 <= len(kept) < 12, (kept, said)
    assert all(name.startswith("WorkIt - Reset Your Password") and name.endswith(".pdf") for name in kept), kept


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
