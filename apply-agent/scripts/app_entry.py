"""WorkIt Auto Apply's program (KAN-833, W8): scripts/build_mac.py compiles this file into the app.

The app has no Python, so the one program does both jobs. Started by the student, it opens the window
(apply.student.app). Started by Chrome through a plain Worker's wrapper with the host flag first
(apply.plain.launcher), it runs only the plain Workers' relay (apply.plain.host), which imports nothing
of the app: Chrome starts it once per Worker, and it opens no window.

On Windows, Velopack's installer and updater start it too, with a --veloapp-* argument, to run a hook:
velopack.App().run() runs the hook and exits there, before the window (../docs/windows_desktop.md, P10).
It comes after the host check, so the relay that Chrome starts loads no Velopack.
"""

import sys

from apply.plain import host

if sys.argv[1:2] == [host.APP_FLAG]:
    host.main(sys.argv[2:])
else:
    if sys.platform == "win32":
        import velopack

        from apply import windows_setup

        (velopack.App().on_after_install_fast_callback(windows_setup.installed)
         .on_before_uninstall_fast_callback(windows_setup.uninstalling).run())
    from apply.student import app

    app()
