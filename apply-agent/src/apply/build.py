"""Which build of Apply this is (KAN-723, W3): a Developer checkout, or the Student build, which is WorkIt Auto
Apply (D14 in docs/desktop_application_auto_apply.md).

The Student build's script writes `STUDENT = True` here before it compiles, and compiles from `apply.student`
with every module in DEVELOPER left out (Nuitka's --nofollow-import-to, W8). Nothing at run time sets it: no
policy, no setting, no environment variable, no key. Code reads it as `build.STUDENT` when it runs, never copies it
at import, so a test can set it.

A module in DEVELOPER is never imported at the top of a module on the Student path, only inside a function that
the Student build never reaches (`tests/test_student_build.py`).
"""

import sys

STUDENT = False

# The built app, on one OS (KAN-859): code that takes one OS's path in a built app (PyObjC, Sparkle, Velopack, the
# registry) checks these, never "__compiled__" alone, which the Windows app has too: with it, the Windows app loaded
# PyObjC and stopped at its start (2026-12-17). Nuitka sets __compiled__ in each module it compiles. Read as
# `build.MAC_APP` when the code runs, so a test can set them.
MAC_APP = "__compiled__" in globals() and sys.platform == "darwin"
WINDOWS_APP = "__compiled__" in globals() and sys.platform == "win32"

# Left out of the Student build. Each one is a developer part: `claude -p` and every path that drives a page with
# it, Repairs, reading Gmail, the phone push and the Mac's notifications, the Daily sweep, the Dock keeper, the
# retired Tracker Sheet, and the commands that only run from a terminal.
DEVELOPER = frozenset({
    "apply.claude_cli",  # `claude -p`: ask_model: claude, research, drive, Claude Code's usage
    "apply.claude_fill",  # drive: Claude fill
    "apply.rescue",  # drive: Rescue
    "apply.ask",  # drive: Ask Claude, and `apply ask`
    "apply.repair",  # Repairs
    "apply.repairer",
    "apply.gmail",  # mail (D9: an emailed code is the student's to type)
    "apply.email_code",
    "apply.employer_mail",
    "apply.todos",  # the application to-do tracker (developer only, behind todos.FLAG)
    "apply.todo_scan",
    "apply.notify",  # the Mac's notifications and the ntfy phone push (D10)
    "apply.schedule",  # the Daily sweep
    "apply.dock_app",  # the Dock keeper (W5's window replaces it)
    "apply.sheet",  # the retired Tracker Sheet
    "apply.sheet_import",
    "apply.tracker_cleanup",  # `apply clean-tracker`
    "apply.doctor",
    "apply.cli",  # every command that runs from a terminal
    "apply.app_control",  # `apply window`: the window read and driven from a terminal
})

# The Student build's policies, laid over policies.default.yaml. It reads no policies.yaml, so every key is the
# default's; these stay so even if a default changes. Only keys the Student path reads: live_runs, repair,
# records_remote and resume_source are read only by modules in DEVELOPER.
STUDENT_POLICIES = {
    "ask_model": "workit",  # WorkIt's Model route (W1, D5): the app holds no model key
    "fill_engine": "workit",  # WorkIt's signed download (W7, D3): the app ships no engine
    "ask_models": {},
    "phone_push": False,
}
