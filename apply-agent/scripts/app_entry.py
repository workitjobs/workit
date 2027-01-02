"""WorkIt Auto Apply's program (KAN-833, W8): scripts/build_mac.py compiles this file into the app.

The app has no Python, so the one program does both jobs. Started by the student, it opens the window
(apply.student.app). Started by Chrome through a plain Worker's wrapper with the host flag first
(apply.plain.launcher), it runs only the plain Workers' relay (apply.plain.host), which imports nothing
of the app: Chrome starts it once per Worker, and it opens no window.

On Windows, Velopack's installer and updater start it too, with a --veloapp-* argument, to run a hook:
velopack.App().run() runs the hook and exits there, before the window (../docs/windows_desktop.md, P10).
It comes after the host check, so the relay that Chrome starts loads no Velopack. Started by Windows with WorkIt's
sign-in link (apply.windows_setup claims it), it hands the link to the open window and quits (sign_in_link.deliver),
before Velopack, which could apply a downloaded update on a start. The scheme is read in any capitals, as Windows
reads it: a link typed in capitals elsewhere would otherwise open a second window.

A second window on Windows quits at once (windows_setup.only_copy), before Velopack: macOS keeps one copy of an
app, Windows starts one from each shortcut. Once the window and its Workers have closed, windows_setup.on_quit
starts the uninstall Settings asked for, or installs the update the app downloaded.
"""

import sys

from apply.plain import host

if sys.argv[1:2] == [host.APP_FLAG]:
    host.main(sys.argv[2:])
else:
    from apply import sign_in_link

    if sys.platform == "win32" and sys.argv[1:2] and sys.argv[1].lower().startswith(f"{sign_in_link.SCHEME}://"):
        sign_in_link.deliver(sys.argv[1])
    elif sys.platform == "win32":
        import velopack

        from apply import windows_setup

        hook = sys.argv[1:2] and sys.argv[1].startswith("--veloapp-")
        if hook or windows_setup.only_copy():
            (velopack.App().on_after_install_fast_callback(windows_setup.installed)
             .on_before_uninstall_fast_callback(windows_setup.uninstalling).run())
            from apply.student import app

            app()
            windows_setup.on_quit()
    else:
        from apply.student import app

        app()
