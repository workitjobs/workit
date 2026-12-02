"""The window tests/test_site_view_webkit.py starts in a process of its own (pywebview needs the main thread): the app's
page in pywebview's web view, with a bridge that records every call, and the website's web view (apply.site_view)
beside it on the hostile pages. It writes what reached each side as JSON and closes.

    python tests/site_view_host.py --site <origin> --path /hostile --done <url> --out <file> --downloads <folder>
"""

import argparse
import json
import sys
import threading
import time
import urllib.request
from pathlib import Path

import webview
from webview.platforms import cocoa

from apply import site_view

CALLS: list[str] = []  # every call that reached pywebview's bridge (jsBridge), by the name it asked for
_bridge_call = cocoa.js_bridge_call


def _counted(window, name, param, value_id):
    CALLS.append(name)
    return _bridge_call(window, name, param, value_id)


cocoa.js_bridge_call = _counted  # the jsBridge handler's own call, in whatever web view it is registered


class Canary:
    """The app's bridge: any name a page looks up on it is recorded, whatever it is called (pywebview reaches
    `_private` names too)."""

    def app_page_was_here(self) -> None:
        """The app's own page calls this once: the run shows the canary hears what reaches the bridge."""
        CALLS.append("app page")

    def __getattr__(self, name: str):
        if name.startswith("__"):
            raise AttributeError(name)
        CALLS.append(f"looked up {name}")
        return lambda *args: CALLS.append(f"called {name}")


# The app's own page calls its bridge once, so a run shows the canary hears what reaches it.
APP_PAGE = """<!doctype html><meta charset="utf-8"><body style="background:transparent">
<script>addEventListener('pywebviewready', () => window.pywebview.api.app_page_was_here());</script>"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--site", required=True)
    parser.add_argument("--path", required=True)
    parser.add_argument("--done", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--downloads", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=60)
    args = parser.parse_args()

    seen: dict[str, list] = {"messages": [], "signed_out": [], "outside": [], "events": []}
    view = site_view.SiteView(
        site_view.Site.of(args.site), downloads=args.downloads,
        on_message=seen["messages"].append, on_signed_out=seen["signed_out"].append,
        open_outside=seen["outside"].append, on_event=lambda kind, detail: seen["events"].append([kind, detail]))
    window = webview.create_window("site view test", html=APP_PAGE, js_api=Canary(), width=900, height=700)
    started = threading.Event()

    def finish(timed_out: bool) -> None:
        time.sleep(1.0)  # what a page sent last still reaches its handler
        seen.update(calls=list(CALLS), timed_out=timed_out, url=view.url())
        args.out.write_text(json.dumps(seen), encoding="utf-8")
        window.destroy()

    def press(script: str) -> None:
        """Run `script` in the website's page as WebKit's evaluateJavaScript, which counts as the student's press."""
        from PyObjCTools import AppHelper

        AppHelper.callAfter(lambda: view.web.evaluateJavaScript_completionHandler_(script, None))

    def watch() -> None:
        end = time.monotonic() + args.seconds
        site = args.done.rsplit("/", 1)[0]
        pressed = backed = False
        while time.monotonic() < end:
            try:
                if urllib.request.urlopen(args.done, timeout=2).read() == b"yes":
                    finish(False)
                    return
                gesture = urllib.request.urlopen(f"{site}/wants-gesture", timeout=2).read().decode()
                if gesture and not pressed:
                    pressed = True
                    press(gesture)
                if not backed and urllib.request.urlopen(f"{site}/wants-back", timeout=2).read() == b"yes":
                    backed = True
                    view.back()  # the app's Back, as the bar's button and Cmd+[ call it
            except OSError:
                pass
            time.sleep(0.2)
        finish(True)

    def loaded() -> None:
        if started.is_set():
            return
        started.set()
        site_view.attach(window, view, args.path, left=0, top=0)
        print(f"host: the website's web view is in, at {view.url() or args.path}", flush=True)
        threading.Thread(target=watch, daemon=True).start()

    window.events.loaded += loaded
    webview.start()
    return 0


if __name__ == "__main__":
    sys.exit(main())
