"""WorkIt Auto Apply's window has one bar on a Mac (2026-11-29): the page's own header, with the close, minimize and
zoom buttons on its line. macOS's title bar over it said the app's name a second time.

The page fills the whole window (a full-size content view under a clear title bar with no title). An empty toolbar in
macOS's unified style moves the buttons down to a taller bar's line, through a resize too, and the header is as tall as
puts its middle on that line. A window in full screen has no such toolbar: macOS would keep it on screen, over the
header.

The page is told where things are (PAGE, a user script, so it knows before it draws): --bar, the header's height,
--lights, where it may start, and data-lights on <html> while the buttons are on screen, which hides WorkIt's mark in
the rail's top cell, where they sit (full screen and every other OS show the mark). The toolbar's view is hidden, so WKWebView takes every press in the bar, and a press on an
empty part of it calls Bridge.drag_window, and macOS moves the window from there; a double click does what System
Settings says it does.

On a Mac only: any other OS keeps its own title bar, and the page's defaults (window/src/theme.css).
"""

import sys

GAP = 15  # between the zoom button and the header's first word
NO_LIGHTS = "1.25rem"  # the header's start in full screen, which shows no buttons

# What a press in the bar is for itself, never for moving the window.
TAKES_PRESSES = "button, a, input, select, textarea, label, summary, img"
# The scroll bar (past clientWidth) runs through the bar too, and a press on it is its own. A press that moves the window
# selects no text behind it, and macOS takes the rest of it: the page gets no click, so it makes one, or an open menu
# would stay open. Said here, not in the code: the app ships no page code comments, and the build's
# strip_js_comments.py leaves a piece it can't parse, as these placeholders make this one.
PAGE = """(() => {
  document.documentElement.style.setProperty('--bar', '%(bar)spx');
  document.documentElement.style.setProperty('--lights', '%(lights)s');
  document.documentElement.toggleAttribute('data-lights', %(buttons)s);
  if (window.workitBar) return;
  window.workitBar = true;
  addEventListener('mousedown', event => {
    if (event.button || event.clientY >= %(bar)s || event.target.closest('%(takes)s')) return;
    if (event.clientX >= document.documentElement.clientWidth) return;
    event.preventDefault();
    event.target.dispatchEvent(new MouseEvent('click', {bubbles: true, composed: true}));
    window.pywebview?.api?.drag_window?.(event.detail === 2);
  });
})();"""


def page_script(bar: float, lights: str) -> str:
    buttons = "false" if lights == NO_LIGHTS else "true"
    return PAGE % {"bar": f"{bar:g}", "lights": lights, "buttons": buttons, "takes": TAKES_PRESSES}


def join(window, system: str = sys.platform) -> None:
    """`window` (pywebview's, before webview.start) opens with its title bar and the page's header as one bar."""
    if system == "darwin":
        window.events.before_show += lambda: _join(window)  # on the main thread, before its page loads


def drag(window, double: bool = False, system: str = sys.platform) -> None:
    """A press on an empty part of the bar: macOS moves the window with the mouse, or does the double click's action."""
    if system != "darwin" or window is None:
        return
    from PyObjCTools import AppHelper

    AppHelper.callAfter(_double_click if double else _drag, window.native)


def _join(window) -> None:
    import AppKit
    from webview.platforms.cocoa import BrowserView

    native, view = window.native, BrowserView.instances[window.uid].webview
    frame = native.frame()
    native.setStyleMask_(native.styleMask() | AppKit.NSWindowStyleMaskFullSizeContentView)
    native.setTitlebarAppearsTransparent_(True)
    native.setTitleVisibility_(AppKit.NSWindowTitleHidden)  # its title still names it in Mission Control and the menus
    native.setTitlebarSeparatorStyle_(AppKit.NSTitlebarSeparatorStyleNone)
    for part in native.contentView().superview().subviews():
        if part.className() == "NSTitlebarContainerView":  # pywebview painted it the window's gray
            part.setBackgroundColor_(AppKit.NSColor.clearColor())
    toolbar = AppKit.NSToolbar.alloc().initWithIdentifier_("bar")
    _unify(native, toolbar)
    native.setFrame_display_(frame, True)  # the size it was made: the style change took the title bar's height off it
    native.layoutIfNeeded()
    zoom = native.standardWindowButton_(AppKit.NSWindowZoomButton)
    end = zoom.convertRect_toView_(zoom.bounds(), None)
    # The header's middle is the buttons', never the title bar's (contentLayoutRect): in an app built with the macOS 26
    # SDK that is 66 tall, and its buttons are still centered 26 from the top.
    bar = 2 * (native.frame().size.height - end.origin.y - end.size.height / 2)
    lights = f"{end.origin.x + end.size.width + GAP:g}px"

    def tell(start: str) -> None:
        script = page_script(bar, start)
        scripts = view.configuration().userContentController()
        scripts.removeAllUserScripts()  # only these are ours: pywebview adds none
        scripts.addUserScript_(_user_script(script))
        view.evaluateJavaScript_completionHandler_(script, None)  # the page there now

    def entering(_) -> None:
        native.setToolbar_(None)
        tell(NO_LIGHTS)

    def left(_) -> None:
        _unify(native, toolbar)
        tell(lights)

    tell(lights)
    center = AppKit.NSNotificationCenter.defaultCenter()
    for name, does in ((AppKit.NSWindowWillEnterFullScreenNotification, entering),
                       (AppKit.NSWindowDidExitFullScreenNotification, left)):
        center.addObserverForName_object_queue_usingBlock_(name, native, None, does)


def _unify(native, toolbar) -> None:
    """The toolbar first: a style set before there is one is taken, and the buttons stay in the title bar's corner. Its
    view is hidden: in an app built with the macOS 26 SDK it takes every press on the header, and no tab answers."""
    import AppKit

    native.setToolbar_(toolbar)
    native.setToolbarStyle_(AppKit.NSWindowToolbarStyleUnified)
    for view in _toolbar_views(native.contentView().superview()):
        view.setHidden_(True)


def _toolbar_views(view) -> list:
    found = []
    for part in view.subviews():
        found += [part] if part.className() == "NSToolbarView" else _toolbar_views(part)
    return found


def _user_script(source: str):
    import WebKit

    return WebKit.WKUserScript.alloc().initWithSource_injectionTime_forMainFrameOnly_(
        source, WebKit.WKUserScriptInjectionTimeAtDocumentStart, True)


def _full_screen(native) -> bool:
    import AppKit

    return bool(native.styleMask() & AppKit.NSWindowStyleMaskFullScreen)


def _drag(native) -> None:
    import AppKit

    if not AppKit.NSEvent.pressedMouseButtons() & 1 or _full_screen(native):
        return  # let go already: the window would stick to the mouse
    # A press of its own: the app's current event is by now a drag, or a trackpad's pressure, which macOS won't take.
    press = AppKit.NSEvent.mouseEventWithType_location_modifierFlags_timestamp_windowNumber_context_eventNumber_clickCount_pressure_(
        AppKit.NSEventTypeLeftMouseDown, native.mouseLocationOutsideOfEventStream(), 0,
        AppKit.NSProcessInfo.processInfo().systemUptime(), native.windowNumber(), None, 0, 1, 1.0)
    native.performWindowDragWithEvent_(press)


def _double_click(native) -> None:
    import AppKit

    if _full_screen(native):
        return
    does = AppKit.NSUserDefaults.standardUserDefaults().stringForKey_("AppleActionOnDoubleClick")
    if does == "Minimize":
        native.performMiniaturize_(None)
    elif does != "None":
        native.performZoom_(None)
