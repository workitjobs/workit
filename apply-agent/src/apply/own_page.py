"""The lock on the window's own page (D36; the user's call, 2026-12-22): pywebview's web view loads the window's own
page and nothing else, in no frame.

pywebview's bridge answers every frame of its web view, from any origin, `_private` names too, and it can start runs
and press through the submit guards (`docs/apply-window.md`, "The website's pages"). The website's pages load only in
`apply.site_view`'s web view for that reason. But pywebview's own view moved wherever its page went: a link with no
target, a form's submit, a script's `location`, a frame. A posting's link, a WorkIt answer or a job site's text drawn
in the page as a link, or a frame it took in, would have handed that site the bridge. So every move of the view's main
frame or of a frame in it is refused unless it goes to the window's own page: `about:blank` (pywebview's first load,
and a frame's own blank or srcdoc document) or the folder address pywebview gives each later load (`Bridge._load`,
`webview.util.base_uri`). A move to a new window goes on to pywebview's own answer, which opens a link in the
student's browser and loads nothing here (`OPEN_EXTERNAL_LINKS_IN_BROWSER`, on by default; were it off, the view's
own load of that link would meet this lock), and only a web link (`OUTSIDE`): pywebview handed macOS any address,
and a posting's link of another kind opened whatever app claims it (2026-12-22, the adversarial review). A refusal
says only the address's scheme: the address can hold a job's id or a search's words.

On the Mac only, where pywebview's Cocoa view is a WKWebView whose navigation delegate this subclasses; Windows and
Linux (F4) have their own pywebview views, still unlocked, and no web view of the website's either.
`tests/test_site_view_webkit.py` loads a hostile page as the window's own and checks that nothing it tries reaches
another page. A change here gets an adversarial review before it merges (root CLAUDE.md, KAN-666).
"""

from __future__ import annotations

import sys
from collections.abc import Iterable
from urllib.parse import urlsplit

# A frame's own documents: a blank one, and one written from its srcdoc. Neither loads anything from anywhere.
BLANK = ("about:blank", "about:srcdoc")
OUTSIDE = ("http", "https")  # what a link to a new window may hand the student's browser


def goes(url: str, *, new_window: bool, own: Iterable[str]) -> bool:
    """Whether a move of the view to `url` goes: a web link to a new window (pywebview's createWebView opens it in
    the student's browser, never in this view), or a move to one of the window's `own` addresses or a blank frame.
    Anything else, and anything unreadable, is refused."""
    if not isinstance(url, str):
        return False
    if new_window:
        return urlsplit(url).scheme.lower() in OUTSIDE
    return url in BLANK or url in set(own)


def own_addresses() -> tuple[str, ...]:
    """The addresses the window's own page loads at: pywebview's first load, at a blank one, and each later one
    (`Window.load_html`), at the folder `base_uri()` names, as WebKit spells it."""
    from Foundation import NSURL
    from webview.platforms import cocoa
    from webview.util import base_uri

    folder = NSURL.URLWithString_(cocoa.BrowserView.quote(base_uri()))
    return ("about:blank",) + ((str(folder.absoluteString()),) if folder is not None else ())


def lock(system: str = sys.platform) -> bool:
    """Lock pywebview's view to the window's own page, before `webview.start`: pywebview makes each window's
    navigation delegate from `BrowserView.BrowserDelegate` when it shows the window, so a subclass put there decides
    every move first. True when the lock is on (the Mac); False where there is no lock yet."""
    if system != "darwin":
        return False
    import objc
    import WebKit
    from webview.platforms import cocoa

    if getattr(cocoa.BrowserView.BrowserDelegate, "workit_locked", False):
        return True
    own = own_addresses()
    cancel = getattr(WebKit, "WKNavigationActionPolicyCancel", 0)

    class WorkItLockedBrowserDelegate(cocoa.BrowserView.BrowserDelegate):  # an Objective-C class: a name of its own
        workit_locked = True

        def webView_decidePolicyForNavigationAction_decisionHandler_(self, webview, action, handler):
            try:
                url = str(action.request().URL().absoluteString() or "")
                go = goes(url, new_window=action.targetFrame() is None, own=own)
            except Exception:  # fail closed: a move the lock couldn't read loads nothing
                url, go = "", False
            if not go:
                handler(cancel)
                scheme = urlsplit(url).scheme if isinstance(url, str) else ""
                print(f"The window refused a load other than its own page or a web link ({scheme or 'unread'}:).",
                      file=sys.stderr, flush=True)
                return
            objc.super(WorkItLockedBrowserDelegate, self).webView_decidePolicyForNavigationAction_decisionHandler_(
                webview, action, handler)

    cocoa.BrowserView.BrowserDelegate = WorkItLockedBrowserDelegate
    return True
