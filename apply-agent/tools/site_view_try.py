"""Try the website's pages in a window like WorkIt Auto Apply's (D36, W14; apply/site_view.py): option (a), the app
draws the rail and the bar and the website fills the page area, in a web view that can't reach the app's bridge.

Developer only. Run it against the local website, never workitjobs.ai:

    uv run python tools/site_view_try.py --site http://localhost:3000 --path /home --control <folder>

The rail and bar are a stand-in, not the app's: the rail's tiles load the website's pages, Auto Apply shows the app's
own screen, and Account opens a menu over the page area (the app's page is raised over the website's while it is
open: SiteView.cover). Every navigation, message and refusal prints as a line.

Driven from a terminal (no screen automation): `--send <folder> <command> [argument]` writes a command into the
folder the window watches and prints its reply. Commands: go <path>, app, back, forward, reload, cover on|off, state,
eval <script> (in the website's page: a check, never a way into the app; WebKit counts it as a press), app-eval
<script> (in the app's page), key cmd+r|cmd+[|cmd+] (a key press as macOS sends it), close-panel (cancels an open file
picker), occlusion on|off (off: WebKit draws as if the window were in front), window min|restore, front (onto the screen in use), sign-in <env file> (fills the website's
/login with TEST_ACCOUNT_EMAIL and TEST_ACCOUNT_PASSWORD from that file and presses Log In; values never print).

Signing in through /login is a test shortcut only. In the real app the web view never shows /login or /signup: a
signed-out app shows its own full-window sign-in screen with no rail (window/src/sign-in.tsx), and a web view whose
session ran out gets a new one from the app without showing a page (W14's web session). `--let-login` and `sign-in`
show the website's sign-in only to test.
"""

import argparse
import json
import sys
import threading
import time
import uuid
from pathlib import Path

from apply import site_view
from apply.site_view import SIGN_IN_PATHS, Site, SiteView

RAIL = [("/home", "Home"), ("/jobs", "Jobs"), ("app", "Auto Apply"), ("/applications", "Tracker"),
        ("/experiences", "Experiences"), ("/resumes", "Documents"), ("/profile", "Profile")]

PAGE = """<!doctype html><meta charset="utf-8"><style>
html, body { margin: 0; height: 100%; background: transparent; font: 13px -apple-system, sans-serif; color: #1a1a1a; }
#bar { position: fixed; inset: 0 0 auto 0; height: 52px; background: #fff; box-shadow: inset 0 -1px #d9d9d9;
  display: flex; align-items: center; padding: 0 16px 0 96px; gap: 12px; }
#bar b { font-size: 15px; } #bar .where { color: #666; flex: 1; }
#rail { position: fixed; left: 0; top: 52px; bottom: 0; width: 88px; background: #fff; box-shadow: inset -1px 0 #d9d9d9;
  display: flex; flex-direction: column; gap: 4px; padding: 8px 0; }
#rail button { margin: 0 8px; height: 56px; border: 0; border-radius: 8px; background: none; font: inherit; }
#rail button[aria-current] { background: #efeafd; color: #5b3fd1; font-weight: 600; }
#page { position: fixed; left: 88px; top: 52px; right: 0; bottom: 0; }
#page.app { background: #fafafa; padding: 32px; }
#menu { position: fixed; top: 48px; right: 12px; width: 240px; background: #fff; border-radius: 10px; padding: 8px;
  box-shadow: 0 8px 30px rgba(0,0,0,.18); display: none; }
#menu.open { display: block; } #menu div { padding: 10px; border-radius: 6px; } #menu div:hover { background: #f2f2f2; }
button.account { border: 1px solid #d9d9d9; background: #fff; border-radius: 8px; height: 32px; padding: 0 12px; }
</style>
<div id="bar"><b>Auto Apply</b><span class="where" id="where"></span>
  <button onclick="api().back()">‹</button><button onclick="api().forward()">›</button>
  <button class="account" onclick="menu(true)">Account ▾</button></div>
<nav id="rail"></nav><main id="page"></main>
<div id="menu"><div>Signed in (stand-in)</div><div>Settings</div><div onclick="menu(false)">Close</div></div>
<script>
const RAIL = RAIL_TILES;
const api = () => window.pywebview.api;
function select(where) {
  document.getElementById('where').textContent = where === 'app' ? 'the app\\'s own screen' : where;
  for (const b of document.querySelectorAll('#rail button'))
    b.toggleAttribute('aria-current', where === b.dataset.to || (b.dataset.to !== 'app' && where.startsWith(b.dataset.to)));
  const page = document.getElementById('page');
  page.className = where === 'app' ? 'app' : '';
  page.textContent = where === 'app' ? 'The app draws this screen (Auto Apply\\'s live view).' : '';
}
function menu(open) {
  document.getElementById('menu').classList.toggle('open', open);
  api().cover(open);
}
addEventListener('mousedown', e => { if (!e.target.closest('#menu, .account')) document.getElementById('menu').classList.contains('open') && menu(false); });
for (const [to, name] of RAIL) {
  const b = document.createElement('button'); b.textContent = name; b.dataset.to = to;
  b.onclick = () => to === 'app' ? api().app() : api().go(to);
  document.getElementById('rail').append(b);
}
</script>"""


class TryBridge:
    """The stand-in page's bridge (the real app's is app_window.Bridge)."""

    def __init__(self):
        self._view: SiteView | None = None
        self._window = None

    def go(self, path: str) -> None:
        self._view.show(path)

    def app(self) -> None:
        self._view.hide()
        self._window.evaluate_js("select('app')")

    def cover(self, on: bool) -> None:
        self._view.cover(bool(on))

    def back(self) -> None:
        self._view.back()

    def forward(self) -> None:
        self._view.forward()


def _evaluate(view: SiteView, script: str, timeout: float = 10) -> object:
    from PyObjCTools import AppHelper

    done, out = threading.Event(), {}

    def run():
        def answered(value, error):
            out["value"] = str(error.localizedDescription()) if error else (
                value if isinstance(value, (str, int, float, bool, type(None))) else str(value))
            done.set()

        view.web.evaluateJavaScript_completionHandler_(script, answered)

    AppHelper.callAfter(run)
    done.wait(timeout)
    return out.get("value", "no answer")


def _key(view: SiteView, combo: str) -> str:
    """Press `combo` (cmd+r, cmd+[, cmd+]) in the website's web view as macOS would: a key event through the app,
    to the window's key equivalents, with the web view as first responder."""
    import AppKit
    from PyObjCTools import AppHelper

    *mods, key = combo.split("+")
    flags = AppKit.NSEventModifierFlagCommand if "cmd" in mods else 0

    def press():
        window = view.web.window()
        window.makeFirstResponder_(view.web)
        event = AppKit.NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(
            AppKit.NSEventTypeKeyDown, AppKit.NSMakePoint(0, 0), flags, 0, window.windowNumber(), None, key, key, False, 0)
        AppKit.NSApp.sendEvent_(event)

    AppHelper.callAfter(press)
    return f"pressed {combo}"


def _account(env: Path) -> tuple[str, str]:
    values = dict(line.split("=", 1) for line in env.read_text(encoding="utf-8").splitlines()
                  if "=" in line and not line.lstrip().startswith("#"))
    return values["TEST_ACCOUNT_EMAIL"].strip().strip('"'), values["TEST_ACCOUNT_PASSWORD"].strip().strip('"')


SIGN_IN = """(() => {
  const box = document.querySelector('form [name="password"]'); if (!box) return 'no form';
  const form = box.closest('form');
  const set = (name, value) => { const box = form.querySelector('[name="' + name + '"]');
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(box, value);
    box.dispatchEvent(new Event('input', {bubbles: true})); };
  set('email', %s); set('password', %s); form.requestSubmit(); return 'sent';
})()"""


def _answer(view: SiteView, bridge: TryBridge, do: str, arg: str) -> object:
    if do == "go":
        view.show(arg)
        return "loading"
    if do == "app":
        bridge.app()
        return "app screen"
    if do in ("back", "forward", "reload"):
        getattr(view, do)()
        return do
    if do == "cover":
        view.cover(arg == "on")
        return f"cover {arg}"
    if do == "state":
        native = view.web.window()
        return {"url": view.url(), "hidden": bool(view.web.isHidden()),
                "on_top": view.frame.subviews()[-1] is view.web, "minimized": bool(native.isMiniaturized()),
                "window_visible": bool(native.isVisible()), "on_this_screen": bool(native.isOnActiveSpace()),
                "not_covered": bool(native.occlusionState() & 2)}  # NSWindowOcclusionStateVisible
    if do == "eval":
        return _evaluate(view, arg)
    if do == "app-eval":  # in the app's own page (the stand-in rail and bar)
        return str(bridge._window.evaluate_js(arg))
    if do == "key":
        return _key(view, arg)
    if do == "occlusion":  # off: WebKit draws the page as if the window were in front (WKWebView's own switch)
        from PyObjCTools import AppHelper

        on = arg != "off"
        AppHelper.callAfter(lambda: [w._setWindowOcclusionDetectionEnabled_(on) for w in (view.web, view.app)])
        return f"occlusion detection {'on' if on else 'off'}"
    if do == "front":  # onto the screen in use, in front, without taking the keyboard: a hidden window draws nothing
        import AppKit
        from PyObjCTools import AppHelper

        native = view.web.window()

        def front():
            native.setCollectionBehavior_(AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces
                                          | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary)
            native.orderFrontRegardless()

        AppHelper.callAfter(front)
        return "in front"
    if do == "window":  # min: minimize the window (its pages are then hidden), restore: back
        from PyObjCTools import AppHelper

        native = view.web.window()
        AppHelper.callAfter(native.miniaturize_ if arg == "min" else native.deminiaturize_, None)
        return f"window {arg}"
    if do == "close-panel":
        from PyObjCTools import AppHelper

        AppHelper.callAfter(lambda: view.panel and view.panel.cancel_(None))
        return "closed" if view.panel else "no panel"
    if do == "sign-in":
        email, password = _account(Path(arg))
        view.catch = ()  # the one time the try-out lets /login show: to sign the stand-in in
        view.show("/login")
        for _ in range(60):
            if _evaluate(view, "document.querySelector('form [name=password]') ? 'ready' : 'not yet'") == "ready":
                break
            time.sleep(1)
        result = _evaluate(view, SIGN_IN % (json.dumps(email), json.dumps(password)))
        threading.Timer(20, lambda: setattr(view, "catch", SIGN_IN_PATHS)).start()
        return result
    return f"unknown command {do!r}"


def _watch(folder: Path, view: SiteView, bridge: TryBridge) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    while True:
        for asked in sorted(folder.glob("*.cmd")):
            try:
                command = json.loads(asked.read_text(encoding="utf-8"))
                asked.unlink()
                reply = _answer(view, bridge, command["do"], command.get("arg", ""))
            except Exception as error:  # a tool: say what broke and keep watching
                reply = f"error: {error!r}"
            (folder / f"{asked.stem}.tmp").write_text(json.dumps({"reply": reply}), encoding="utf-8")
            (folder / f"{asked.stem}.tmp").rename(folder / f"{asked.stem}.reply")
        time.sleep(0.2)


def send(folder: Path, do: str, arg: str) -> int:
    name = uuid.uuid4().hex
    (folder / f"{name}.tmp").write_text(json.dumps({"do": do, "arg": arg}), encoding="utf-8")
    (folder / f"{name}.tmp").rename(folder / f"{name}.cmd")
    reply = folder / f"{name}.reply"
    for _ in range(1200):  # up to 2 minutes: sign-in waits for the page
        if reply.exists():
            print(json.loads(reply.read_text(encoding="utf-8"))["reply"])
            reply.unlink()
            return 0
        time.sleep(0.1)
    print("no reply: is the window open?")
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--site", default="http://localhost:3000")
    parser.add_argument("--path", default="/home")
    parser.add_argument("--control", type=Path, help="the folder the window takes commands from")
    parser.add_argument("--downloads", type=Path, help="where downloads go (default: the Downloads folder)")
    parser.add_argument("--no-browser", action="store_true", help="print another site's link instead of opening it")
    parser.add_argument("--let-login", action="store_true",
                        help="let /login and /signup show (a test shortcut: the app's web view never shows them)")
    parser.add_argument("--send", nargs="+", metavar=("FOLDER", "COMMAND"), help="send a command to a window")
    args = parser.parse_args()
    if args.send:
        folder, do, *rest = args.send
        return send(Path(folder), do, " ".join(rest))
    site = Site.of(args.site)
    if site.host not in ("localhost", "127.0.0.1"):
        parser.error("the try-out runs against the local website only")

    import webview

    bridge = TryBridge()
    window = webview.create_window("Site view try-out", html=PAGE.replace("RAIL_TILES", json.dumps(RAIL)), js_api=bridge,
                                   width=1280, height=820, min_size=(900, 600))
    bridge._window = window
    view = SiteView(site, on_page=lambda path: window.evaluate_js(f"select({json.dumps(path)})"),
                    downloads=args.downloads,
                    open_outside=(lambda url: print(f"try-out: would open {url} in the browser", flush=True))
                    if args.no_browser else None)
    if args.let_login:
        view.catch = ()
    bridge._view = view
    started = threading.Event()

    def loaded():
        if started.is_set():
            return
        started.set()
        try:
            site_view.attach(window, view, args.path)
            print(f"try-out: the website's web view is in, at {args.path}", flush=True)
            if args.control:
                threading.Thread(target=_watch, args=(args.control, view, bridge), daemon=True).start()
            window.evaluate_js(f"select({json.dumps(args.path)})")
        except Exception:  # pywebview's event thread hides a raise
            import traceback

            traceback.print_exc()

    window.events.loaded += loaded
    webview.start()
    return 0


if __name__ == "__main__":
    sys.exit(main())
