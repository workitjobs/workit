"""The window tests/test_site_view_webkit.py starts in a process of its own (pywebview needs the main thread): the app's
page in pywebview's web view, with a bridge that records every call, and the website's web view (apply.site_view)
beside it on the hostile pages. It writes what reached each side as JSON and closes.

    python tests/site_view_host.py --site <origin> --path /hostile --done <url> --out <file> --downloads <folder>

The page asks the host to act as the app or the student would (a report of kind "act", read at /next-act): show a path
(a rail press), press (WebKit's evaluateJavaScript, which counts as the student's press), load the hand-over (the app's
own load) or type (the keyboard step, `keys`). The host ends any sheet over the window at once and counts it, so a page
that shows an alert still goes on.
"""

import argparse
import json
import sys
import threading
import time
import urllib.request
from pathlib import Path
from urllib.parse import quote

import AppKit
import webview
from webview.platforms import cocoa

from apply import own_page, site_view

# A hook that says yes and moves nothing gets its address loaded after MOVE_WAIT: 1 s here, not 5, so the run stays
# short. The rule is the same.
site_view.MOVE_WAIT = 1.0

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


# The app's own page calls its bridge once, so a run shows the canary hears what reaches it. Its field stands for the
# app's own screens the student types into (Fix here, an emailed code, a Needs you answer).
APP_PAGE = """<!doctype html><meta charset="utf-8"><body style="background:transparent">
<input id="app-input" aria-label="the app's own field">
<script>addEventListener('pywebviewready', () => window.pywebview.api.app_page_was_here());</script>"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--site", required=True)
    parser.add_argument("--path", required=True)
    parser.add_argument("--done", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--downloads", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=60)
    parser.add_argument("--keep-workers", action="store_true",
                        help="the control run: the web view keeps WebKit's service workers on (site_view.SERVICE_WORKERS_OFF)")
    args = parser.parse_args()
    if args.keep_workers:
        site_view.SERVICE_WORKERS_OFF = False

    seen: dict = {"messages": [], "signed_out": [], "outside": [], "events": [], "sheets": 0, "app_typed": None,
                  "clicked_in": None, "keyboard": []}
    view = site_view.SiteView(
        site_view.Site.of(args.site), downloads=args.downloads,
        on_message=seen["messages"].append, on_signed_out=seen["signed_out"].append,
        open_outside=seen["outside"].append, on_event=lambda kind, detail: seen["events"].append([kind, detail]))
    own_page.lock()  # as the app does (app_window.run): the window's own page loads nothing else
    # These windows never take a developer's focus: pywebview asks to come to the front, and macOS lets
    # no app of this kind. Set after cocoa's import, which makes this an ordinary app (KAN-1150).
    AppKit.NSApplication.sharedApplication().setActivationPolicy_(AppKit.NSApplicationActivationPolicyProhibited)
    window = webview.create_window("site view test", html=APP_PAGE, js_api=Canary(), width=900, height=700)
    started = threading.Event()
    site = args.done.rsplit("/", 1)[0]

    def finish(timed_out: bool) -> None:
        time.sleep(1.0)  # what a page sent last still reaches its handler
        seen.update(calls=list(CALLS), timed_out=timed_out, url=view.url())
        args.out.write_text(json.dumps(seen), encoding="utf-8")
        window.destroy()

    def on_main(call):
        """`call()` on the main thread, as AppKit asks, and its answer."""
        from PyObjCTools import AppHelper

        done, out = threading.Event(), {}
        AppHelper.callAfter(lambda: (out.setdefault("value", call()), done.set()))
        done.wait(10)
        return out.get("value")

    def press(script: str) -> None:
        """Run `script` in the website's page as WebKit's evaluateJavaScript, which counts as the student's press."""
        from PyObjCTools import AppHelper

        AppHelper.callAfter(lambda: view.web.evaluateJavaScript_completionHandler_(script, None))

    def tell(kind: str) -> None:
        """A report to the hostile page's server, which the page waits on (/wait-for)."""
        body = json.dumps({"frame": "host", "kind": kind, "data": 1}).encode()
        urllib.request.urlopen(urllib.request.Request(f"{site}/report", data=body, method="POST"), timeout=5).read()

    def wait_for(kind: str, seconds: float = 15.0) -> None:
        urllib.request.urlopen(f"{site}/wait-for?kind={quote(kind)}&n=1&ms={int(seconds * 1000)}",
                               timeout=seconds + 5).read()

    def end_sheet() -> bool:
        """A sheet over the window (an alert's, a confirm's) ended at once: the page that showed it goes on."""
        native = window.native
        sheet = native.attachedSheet()
        if sheet is None:
            return False
        native.endSheet_(sheet)
        return True

    def type_keys(text: str) -> None:
        """The student types `text`: each key goes where the window sends keys, to its first responder."""
        import AppKit

        def send() -> None:
            native = window.native
            for key in text:
                for kind in (AppKit.NSEventTypeKeyDown, AppKit.NSEventTypeKeyUp):
                    native.sendEvent_(AppKit.NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(
                        kind, AppKit.NSMakePoint(0, 0), 0, 0, native.windowNumber(), None, key, key, False, 0))

        on_main(send)
        time.sleep(0.4)  # the keys reach the page through WebKit's own process

    def click_into_page() -> bool:
        """The student's click into the website's page: a mouse-down inside it, made the window's first responder while
        it is the current event, as NSWindow does for a click (site_view's becomeFirstResponder reads that event). The
        event goes no further, so the click needs no key window: a test run's window is often not in front."""
        import AppKit

        state: dict = {}

        def monitor(event):
            if "made" not in state and event.type() == AppKit.NSEventTypeLeftMouseDown:
                state["made"] = bool(window.native.makeFirstResponder_(view.web))
                return None
            return event

        def post() -> None:
            state["monitor"] = AppKit.NSEvent.addLocalMonitorForEventsMatchingMask_handler_(
                AppKit.NSEventMaskLeftMouseDown, monitor)
            bounds = view.web.bounds()
            at = view.web.convertPoint_toView_(AppKit.NSMakePoint(bounds.size.width / 2, bounds.size.height / 2), None)
            AppKit.NSApp.postEvent_atStart_(AppKit.NSEvent.mouseEventWithType_location_modifierFlags_timestamp_windowNumber_context_eventNumber_clickCount_pressure_(
                AppKit.NSEventTypeLeftMouseDown, at, 0, AppKit.NSProcessInfo.processInfo().systemUptime(),
                window.native.windowNumber(), None, 0, 1, 1.0), False)

        on_main(post)
        end = time.monotonic() + 5
        while "made" not in state and time.monotonic() < end:
            time.sleep(0.05)
        on_main(lambda: AppKit.NSEvent.removeMonitor_(state["monitor"]))
        return state.get("made", False)

    def holder(step: str) -> None:
        """Who has the keyboard after `step`, for a failure's message: the website's web view, the app's, or neither."""
        def read() -> str:
            held = window.native.firstResponder()
            if hasattr(held, "isDescendantOf_") and held.isDescendantOf_(view.web):
                return "website"
            if hasattr(held, "isDescendantOf_") and held.isDescendantOf_(view.app):
                return "app"
            return type(held).__name__
        seen["keyboard"].append([step, on_main(read)])

    def app_field() -> None:
        """The student's click into the app's own field: the app's web view has the keyboard, its field the focus."""
        on_main(lambda: window.native.makeFirstResponder_(view.app))
        window.evaluate_js("document.getElementById('app-input').focus()")

    def keys() -> None:
        """The keyboard step: the app's own field has the keys; the student clicks into the website's page and types
        "ab" there; the app shows a screen of its own (hide) and the student types "x" at once, with no click; then
        clicks into the app's field and types "cd"; the hidden page calls focus() with no press and the student types
        "pw". The page's field must end with "ab" and the app's with "xcdpw"."""
        app_field()
        holder("app field")
        seen["clicked_in"] = click_into_page()
        holder("click into the page")
        tell("page has the keyboard")
        wait_for("field focused")
        type_keys("ab")
        view.hide()
        on_main(lambda: None)  # hide has run: the main thread takes calls in order
        holder("hidden")
        type_keys("x")  # hide handed the keyboard back to the app's page, whose field still has the focus
        app_field()
        type_keys("cd")
        tell("hidden")
        wait_for("refocused")
        time.sleep(0.3)  # the page's focus() reaches the app through WebKit's own process
        holder("hidden page's focus()")
        type_keys("pw")
        seen["app_typed"] = window.evaluate_js("document.getElementById('app-input').value")
        on_main(lambda: view.web.setHidden_(False))
        tell("keys done")

    def act(todo: dict) -> None:
        """What the page asked of the host (a report of kind "act"), as the app or the student would do it."""
        kind = todo.get("act")
        if kind == "show":  # a rail press: the website's hook, else a load
            view.show(todo["path"])
        elif kind == "prefetch":  # the pointer rests on a rail row
            view.prefetch(todo["path"])
        elif kind == "press":
            press(todo["script"])
        elif kind == "hand-over":  # the app's own load of the website's hand-over
            view.load_hand_over(args.site + todo["path"])
        elif kind == "keys":
            threading.Thread(target=keys, daemon=True).start()
        elif kind == "forget":  # the window's sign-out, or another student's sign-in (Bridge._forget_site)
            view.forget()

    def watch() -> None:
        end = time.monotonic() + args.seconds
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
                todo = urllib.request.urlopen(f"{site}/next-act", timeout=2).read()
                if todo:
                    act(json.loads(todo))
                if on_main(end_sheet):
                    seen["sheets"] += 1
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
