"""The window tests/test_site_view_webkit.py starts to try the lock on the window's own page (apply.own_page), in a
process of its own (pywebview needs the main thread): a hostile page loaded as the window's own, which tries each way
to load another page in pywebview's view (TRICKS), then a later own load as Bridge._load makes one. It writes what
happened as JSON and closes.

    python tests/own_page_host.py --trap <url> --tricks link,form --out <file> [--no-lock]

Each trick moves the view, or a frame in it, to an address under `--trap`, whose server notes every request: a request
there is a page the lock let in. The page says each step to the bridge first. After each, the host waits until the
server says a trap was hit or a second has gone by (`pause`): a move the lock refuses does nothing, so only a wait
shows it. `--no-lock` is the control, which shows each trick loads its page with no lock. A link to a new window goes
to the student's browser, here a stand-in that notes it.
"""

import argparse
import json
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

import AppKit
import webview
from webview.platforms import cocoa  # noqa: F401 -- see the activation policy below

from apply import own_page

PAGE = """<!doctype html><meta charset="utf-8"><body>
<script>
const TRAP = %(trap)s, TRICKS = %(tricks)s;
const add = (tag, set) => { const el = Object.assign(document.createElement(tag), set); document.body.append(el); return el; };
const TRICK = {
  link: () => add('a', {href: TRAP + '/link'}).click(),
  location: () => { location.href = TRAP + '/location'; },
  form: () => add('form', {method: 'post', action: TRAP + '/form'}).submit(),
  refresh: () => document.head.append(Object.assign(document.createElement('meta'),
                                                    {httpEquiv: 'refresh', content: '0;url=' + TRAP + '/refresh'})),
  frame: () => add('iframe', {src: TRAP + '/frame'}),
  'blank-frame': () => { add('iframe', {}).contentWindow.location.href = TRAP + '/blank-frame'; },
  'srcdoc-frame': () => add('iframe', {srcdoc: '<a href="' + TRAP + '/srcdoc-frame">x</a>' +
                                               '<script>document.querySelector("a").click()<\\/script>'}),
  'new-window': () => add('a', {href: TRAP + '/new-window', target: '_blank'}).click(),
  'odd-window': () => add('a', {href: 'x-workit-test:odd-window', target: '_blank'}).click(),
};
addEventListener('pywebviewready', async () => {
  for (const name of TRICKS) {
    await window.pywebview.api.step(name);
    TRICK[name]();
    await window.pywebview.api.pause();
  }
  await window.pywebview.api.tricks_done();
}, {once: true});
</script>"""

# The window's own page again, as Bridge._load loads one (Window.load_html at its folder address).
AGAIN = """<!doctype html><meta charset="utf-8"><body>
<script>addEventListener('pywebviewready', () => window.pywebview.api.loaded_again(String(location.href)),
                         {once: true});</script>"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--trap", required=True)
    parser.add_argument("--tricks", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--no-lock", action="store_true")
    parser.add_argument("--seconds", type=float, default=40)
    args = parser.parse_args()
    tricks = args.tricks.split(",")

    seen: dict = {"locked": False, "steps": [], "browser": [], "again": None, "timed_out": False}
    if not args.no_lock:
        seen["locked"] = own_page.lock()
    webbrowser.open = lambda url, *_, **__: seen["browser"].append(url) or True  # never the developer's own browser
    ended = threading.Event()

    def hit() -> bool:
        with urllib.request.urlopen(f"{args.trap}/is-hit", timeout=5) as reply:
            return reply.read() == b"yes"

    class Api:
        def step(self, name: str) -> None:
            seen["steps"].append(name)

        def pause(self) -> None:
            until = time.monotonic() + 1.0  # the trick's own wait: a refused move does nothing (module docstring)
            while time.monotonic() < until and not hit():
                time.sleep(0.05)

        def tricks_done(self) -> None:
            window.load_html(AGAIN)

        def loaded_again(self, url: str) -> None:
            seen["again"] = url
            ended.set()

    # These windows never take a developer's focus: pywebview asks to come to the front, and macOS lets
    # no app of this kind. Set after cocoa's import, which makes this an ordinary app (KAN-1150).
    AppKit.NSApplication.sharedApplication().setActivationPolicy_(AppKit.NSApplicationActivationPolicyProhibited)
    window = webview.create_window("own page test", html=PAGE % {"trap": json.dumps(args.trap),
                                                                 "tricks": json.dumps(tricks)},
                                   js_api=Api(), width=700, height=500)

    def watch() -> None:
        until = time.monotonic() + args.seconds
        while not ended.is_set() and not hit() and time.monotonic() < until:
            time.sleep(0.05)
        seen["timed_out"] = not (ended.is_set() or hit())
        # A bridge call still under way (pause, loaded_again) answers its page first: closed under it, its thread
        # waited on the window for good, and the process never ended.
        time.sleep(1.5)
        args.out.write_text(json.dumps(seen), encoding="utf-8")
        window.destroy()

    def started() -> None:
        threading.Thread(target=watch, daemon=True).start()

    webview.start(started)
    return 0


if __name__ == "__main__":
    sys.exit(main())
