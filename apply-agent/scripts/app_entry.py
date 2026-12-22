"""WorkIt Auto Apply's program (KAN-833, W8): scripts/build_app.py compiles this file into the app.

The app has no Python, so the one program does both jobs. Started by the student, it opens the window
(apply.student.app). Started by Chrome through a plain Worker's wrapper with the host flag first
(apply.plain.launcher), it runs only the plain Workers' relay (apply.plain.host), which imports nothing
of the app: Chrome starts it once per Worker, and it opens no window. Started by the browser for WorkIt's sign-in
link, on Linux and Windows (the package claims the scheme), it hands the link to the open window and exits
(apply.sign_in_link.deliver).
"""

import sys

from apply.plain import host

if sys.platform == "linux" and sys.argv[1:2] == ["--build-check"]:
    # scripts/build_linux.py asks the built program what only it knows: that it holds the modules named after the flag,
    # its own version, and the folder it reads its files from. It opens no window.
    import importlib
    import json

    from apply import engine_download, home

    for name in sys.argv[2:]:
        importlib.import_module(name)
    print(json.dumps({"version": engine_download.app_version(), "code": str(home.CODE)}))
    sys.exit()

if sys.argv[1:2] == [host.APP_FLAG]:
    host.main(sys.argv[2:])
elif sys.argv[1:2] and sys.argv[1].startswith("workit-auto-apply://"):  # sign_in_link.SCHEME
    from apply import sign_in_link

    sign_in_link.deliver(sys.argv[1])
else:
    from apply.student import app

    app()
