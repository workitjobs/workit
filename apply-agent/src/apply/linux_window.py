"""WorkIt Auto Apply's window on Linux (KAN-1092, ../../docs/linux_desktop.md, L1): pywebview's GTK backend, which draws
the page with the system's WebKitGTK 4.1, under the desktop's own title bar. app_window calls each part here; on any
other OS each does nothing.

- `prepare` names the program APP_ID before GTK starts. Wayland's app_id and X11's WM_CLASS are both the program's name,
  and the desktop finds the app's icon and name by it: the .desktop file has the same one. It also picks GTK by name:
  on KDE Plasma pywebview tries Qt first.
- `ask_before_close` asks in place of pywebview's `confirm_close`, whose GTK question takes Escape as a yes, and which
  asks `kill` and Remove All My Data too.
- `height` keeps the window's first size within the screen, `smallest_width` lets it be half of one, and `come_forward` shows the open window when the app is
  started a second time (app_window.only_one).
- `keep_wakeup` gives app_window.closing its signals back: PyGObject's main loop takes Python's one wakeup descriptor
  as it starts, and `kill` and Ctrl-C then did nothing at all.
"""

import signal
import sys
from collections.abc import Callable
from pathlib import Path

from apply import linux_setup

APP_ID = "workit-auto-apply"  # also the .desktop file's name, its StartupWMClass and the icon's name
GTK = "gtk"  # pywebview's name for the backend
NARROWEST = 320  # pixels: a third of a 1280 px screen, less the desktop's gaps, with room to spare
BARS = 96  # pixels of a screen's height kept for the desktop's panel and the window's title bar


def prepare(title: str, icon: Path, system: str = sys.platform) -> str | None:
    """GTK started under the app's own name, before pywebview makes a window: the backend for webview.start (None
    off Linux: pywebview's own choice). `icon` is
    a checkout's picture for the window; the installed app's comes from its icon theme, by APP_ID. Ends the program,
    in one line, where there is no GTK, no WebKitGTK or no display."""
    if system != "linux":
        return None
    try:
        from gi.repository import GLib

        GLib.set_prgname(APP_ID)  # before GTK is imported, which starts it
        GLib.set_application_name(title)
        linux_setup.window_libraries()
    except (ImportError, linux_setup.Missing) as missing:
        sys.exit(f"WorkIt can't open its window: {missing}. To fix it, {linux_setup.window_fix()}.")
    from gi.repository import Gdk, Gtk

    if Gdk.Display.get_default() is None:
        sys.exit("WorkIt can't open its window: there is no desktop here (no WAYLAND_DISPLAY or DISPLAY).")
    Gdk.set_program_class(APP_ID)  # X11's WM_CLASS: GTK made it "Workit-auto-apply"
    if icon.is_file():
        Gtk.Window.set_default_icon_from_file(str(icon))
    else:
        Gtk.Window.set_default_icon_name(APP_ID)
    return GTK


def height(wanted: int, smallest: int, system: str = sys.platform) -> int:
    """`wanted`, or less where the screen is short: on KDE Plasma at 1280 by 800 the window's foot was off the screen.
    Wayland tells no app how high the desktop's panel is, so BARS is left for it and the title bar."""
    if system != "linux":
        return wanted
    from gi.repository import Gdk

    display = Gdk.Display.get_default()
    screen = display and (display.get_primary_monitor() or display.get_monitor(0))
    return max(smallest, min(wanted, screen.get_workarea().height - BARS)) if screen else wanted


def smallest_width(elsewhere: int, system: str = sys.platform) -> int:
    """The narrowest the window can be. A tiling desktop gives it a half or a third of a screen whatever it asks for
    (640 or 425 px on Sway at 1280), and GTK then draws the page as wide as it asked and cuts off its right side, the
    setup's Copy and the Queue's buttons with it, with no scroll (KAN-860). The page works from NARROWEST: below 768
    the rail is behind the bar's menu button, and below 34rem of page a row stacks what it held side by side."""
    return NARROWEST if system == "linux" else elsewhere


def come_forward(window, system: str = sys.platform) -> None:
    """Show `window`, from any thread. Wayland lets no app take the focus: there the desktop marks the window as
    asking for it, or says it is ready."""
    if system != "linux":
        return
    from gi.repository import GLib

    def show() -> bool:
        window.native.deiconify()
        window.native.present()
        return False  # once

    GLib.idle_add(show)


def _question(window, words: str) -> bool:
    from gi.repository import Gtk

    dialog = Gtk.MessageDialog(transient_for=window.native, modal=True, destroy_with_parent=True,
                               message_type=Gtk.MessageType.QUESTION, text=words)
    dialog.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Quit", Gtk.ResponseType.OK)
    dialog.set_default_response(Gtk.ResponseType.CANCEL)
    answer = dialog.run()
    dialog.destroy()
    return answer == Gtk.ResponseType.OK  # Escape, the question's own close and a window gone under it are all a no


def ask_before_close(window, held: Callable[[], int], words: Callable[[int], str],
                     question: Callable[[object, str], bool] = _question) -> None:
    """The student's close of `window` asks first while `held()` forms wait for them, and only Quit closes it.
    `window.destroy` (kill, Remove All My Data) asks nothing, as on a Mac."""
    unasked = False
    destroy = window.destroy

    def destroying() -> None:
        nonlocal unasked
        unasked = True
        destroy()

    def closing() -> bool:
        """False keeps the window open (pywebview's `closing` event, on GTK's thread)."""
        return unasked or not (count := held()) or question(window, words(count))

    window.destroy = destroying
    window.events.closing += closing


def keep_wakeup(descriptor: int | None, system: str = sys.platform) -> None:
    """Signals reach `descriptor` (app_window.closing's) again once GTK's main loop runs."""
    if system != "linux" or descriptor is None:
        return
    from gi.repository import GLib

    def again() -> bool:
        signal.set_wakeup_fd(descriptor)
        return False  # once

    GLib.idle_add(again)
