"""The `apply` command."""

import argparse
import atexit
import base64
import imaplib
import json
import os
import queue
import re
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import psutil
import yaml

from apply import (
    already_applied,
    answering,
    ask,
    batch,
    bot_signals,
    captcha,
    dashboard,
    data_command,
    doctor,
    employer_mail,
    home,
    into,
    masked,
    native_host,
    orchestrator,
    own_application,
    preflight,
    rehearsal,
    resume_check,
    schedule,
    sheet,
    sheet_import,
    story_map,
    tailored,
    trace,
    tracker_cleanup,
    walls,
    worker_tiles,
    workit,
)
from apply.accounts_tab import AccountsTab
from apply.adapters import Adapters
from apply.answer_bank import OLD_FILE, AnswerBank, NotSaved, WorkItSource
from apply.answers_tab import AnswersTab
from apply.answers_tab import saving_answers as _answering
from apply.applicant import as_applicant
from apply.ask_model import live_claude
from apply.browsers import ProfileInUse, WorkerBrowsers
from apply.claude_cli import ClaudeCLI
from apply.clock import SystemClock
from apply.feed import live_feed
from apply.gmail import live_mailbox
from apply.home import HOME
from apply.keychain import CHOSEN, EMPLOYER_ACCOUNTS, GMAIL, Secrets, SystemKeychain
from apply.match_queue import match_queue
from apply.notify import SET_UP, TEST_PUSH, RecordingNotifier, desktop, live_phone
from apply.plain.site import live_site
from apply.profile import OVERRIDE, ApplicantProfile, ProfileError, load_policies
from apply.records import FolderRecords, GitRecords
from apply.repair import FOLDER as REPAIRS
from apply.repair import RepairRequests
from apply.repairer import Repairer, repair_later
from apply.sheet import (
    APPLICATIONS,
    NoSheet,
    live_tracker_sheet,
)
from apply.tracker import TRACKER, FileTracker, InMemoryTracker, WorkItTracker
from apply.worker import SENT, sent_resume

DEFAULT_PROFILE = HOME / "applicant-profile.yaml"
# Where a rehearsal keeps its Records, one folder per day.
REHEARSALS = HOME / "rehearsals"
# Where a run keeps its Records while policies.yaml sets no records_remote.
RECORDS = HOME / "records"


def utf8_streams(system: str = sys.platform, streams: tuple | None = None) -> None:
    """On Windows a pipe or a file takes the code page (cp1252), which has no "→" or "✓", so Apply's output stopped
    a command at its first such line there (`apply rehearse ... > run.log`). The console is UTF-8 already (KAN-929)."""
    if system != "win32":
        return
    for stream in streams or (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):  # None in a window with no console
            stream.reconfigure(encoding="utf-8")


def main(argv: list[str] | None = None, adapters: Adapters | None = None) -> None:
    """From the shell, every line goes out scrubbed of personal values (apply.masked, KAN-664), and as UTF-8. A
    test's fake adapters print only what it made."""
    if adapters is not None:
        return _main(argv, adapters)
    utf8_streams()
    with masked.output():
        try:
            return _main(argv, adapters)
        except ProfileError as error:  # a broken profile file: its one sentence, never a traceback (2026-11-28)
            sys.exit(f"apply: {error}. Fix it, then run the command again.")


def _vault(action: str, host: str, email: str | None, store=None,
           ask: Callable[[str], str] = input, secret: Callable[[str], str] | None = None,
           terminal: Callable[[], bool] = lambda: sys.stdin.isatty()) -> None:
    """`apply vault add|list|remove`. The password is asked for with getpass in Lisul's own terminal: never an
    argument, an environment variable or piped input, so no agent or script hands one in or reads it back."""
    import getpass

    from apply import vault

    store = store if store is not None else vault.store()
    secret = secret or getpass.getpass
    try:
        if action == "list":
            found = store.hosts()
            print("\n".join(f"{name}\t{login}" for name, login in found) if found else "The vault is empty.")
            return
        name = vault.host(host)
        if action == "remove":
            print(f"Removed {name} from the vault." if store.remove(name) else f"The vault has no login for {name}.")
            return
        if not terminal():
            raise SystemExit("apply vault add asks for the password in a terminal: run it in your own terminal.")
        email = (email or ask(f"Email for {name}: ")).strip()
        if "@" not in email:
            raise SystemExit("Give the account's email.")
        password = secret(f"Password for {email} at {name} (not shown): ")
        if not password or password != secret("Again: "):
            raise SystemExit("The passwords were empty or not the same: nothing saved.")
        store.put(vault.Login(name, email, password))
        print(f"Saved {email} for {name} in the vault. Apply signs in there by itself, on https://{name} only.")
    except (ValueError, RuntimeError) as error:
        raise SystemExit(str(error)) from None


def _main(argv: list[str] | None, adapters: Adapters | None) -> None:
    parser = argparse.ArgumentParser(prog="apply")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="submit approved Holds, then apply to every Request and Match")
    approve_pass = commands.add_parser("approve-pass", help="submit only the Holds approved in the Tracker")
    rehearse = commands.add_parser(
        "rehearse", help="fill each link's form as a run would, to its last page, and never submit; the browsers stay open",
    )
    rehearse.add_argument("urls", nargs="+", metavar="url")
    rehearse.add_argument("--start-button", dest="together", action="store_true",
                          help="hold every form, open and planned, until all are and you press Start in the window, "
                               "then fill them all at once (for filming)")
    rehearse.add_argument("--into", metavar="WINDOW",
                          help="send the links into a running Apply window instead: its port (54321, or 54321:2 for "
                               "Browser 2) or an Application ID on one of its tiles. Each fills in that Worker's "
                               "running Chrome, in a tab of its own, so the job site's sign-in holds")
    rehearse.add_argument("--force", action="store_true",
                          help="rehearse a link you already applied to anyway; its page keeps Submit blocked "
                               "under a red note until you dismiss it")
    reopen = commands.add_parser(
        "reopen", help="after a restart: reopen every form on the open-forms list in the Worker that held it, keeping "
                       "what it held; at a sign-in it waits for you and goes on once you are in. It never submits")
    reopen.add_argument("--list", action="store_true", help="print what it would reopen, and open nothing")
    for command in (run, approve_pass, rehearse, reopen):
        command.add_argument("--profile", type=Path, default=DEFAULT_PROFILE, help="the Applicant profile (YAML)")
        command.add_argument("--workers", type=int, default=orchestrator.WORKERS, help="how many Workers fill at once")
    run.add_argument("--requests-only", action="store_true",
                     help="apply only to approved Holds and waiting Requests: the 5-minute check between runs")
    commands.add_parser("matches", help="dry run: count today's Matches in the live Feed; applies to nothing")
    commands.add_parser("signals", help="count the Bot signals on the Tracker's rows per mode (headless or headed, "
                                        "policies.yaml: worker_headless) and job system, to compare the two")
    watch = commands.add_parser("watch", help="reopen the window of the run or rehearsal going; "
                                              "with none going, open it on the Answers tab")
    answers = commands.add_parser("answers", help="open the Apply window on the Answers tab: every answer Apply "
                                                  "gives, to read and edit")
    for command in (watch, answers):
        command.add_argument("--profile", type=Path, default=DEFAULT_PROFILE,
                             help="the Applicant profile (YAML); its Answer bank is beside it")
    traced = commands.add_parser("trace", help="print what happened in an Application, step by step: the newest "
                                               "Trace, or the newest whose Posting matches QUERY")
    traced.add_argument("query", nargs="?", default="", help="part of a Posting link, a company or an Application id")
    traced.add_argument("--path", action="store_true", help="print only the Trace file's path")
    check = commands.add_parser("doctor", help="check the setup a run needs, read-only: one line per check, "
                                               "with how to fix it; exits non-zero if any check fails")
    check.add_argument("--profile", type=Path, default=DEFAULT_PROFILE, help="the Applicant profile (YAML)")
    check.add_argument("--usage", action="store_true",
                       help="also read Claude's usage of the Max plan (one tiny Haiku call)")
    add = commands.add_parser("add", help="add Posting links as Requests, applied to ahead of every Match")
    add.add_argument("urls", nargs="+", metavar="url")
    applied = commands.add_parser("applied", help="add Applications you submitted yourself to the Tracker as "
                                                  "submitted: paste the Posting or its thank-you page")
    applied.add_argument("urls", nargs="+", metavar="url")
    repair = commands.add_parser(
        "repair", help="Claude fixes Apply's own code for each waiting Repair request, merged only past the gate; "
                       "never submits (runs by itself after each run and rehearsal)",
    )
    repair.add_argument("--branch", help="the integration branch to merge into (default: the branch Apply runs from)")
    repair.add_argument("--no-push", action="store_true", help="merge, but don't push the integration branch")
    sign_in = commands.add_parser(
        "sign-in", help="sign every Worker profile in to a site that needs your account (TikTok, ByteDance, an iCIMS "
                        "site): you sign in yourself in the Chrome window it opens, and Apply never sees your password",
    )
    sign_in.add_argument("url", help="a Posting on that site, as a Handoff's reason gives it")
    app = commands.add_parser("app", help="open WorkIt Auto Apply's own window, with no port: sign in to WorkIt, then "
                                          "the Apply window with your answers. Given links, it fills them: a window "
                                          "already open takes them, else one opens and starts them. Submits only what "
                                          "you approve")
    app.add_argument("links", nargs="*", help="job posting links to fill and hold for you to check and submit")
    app.add_argument("--max-plan", action="store_true",
                     help="developer checkout: answer with claude -p on your own Claude plan, not WorkIt's Model "
                          "route and its Usage cap. Only for a window this opens")
    app.add_argument("--todos", action="store_true",
                     help="developer checkout: turn on the application to-do tracker (APPLY_DEV_TODOS), which "
                          "scans your Gmail for assessments, forms, interviews to schedule and other steps, and "
                          "lists them in the window's To-dos. Only for a window this opens")
    claude_token = commands.add_parser(
        "claude-token", help="developer checkout: keep the token `claude setup-token` prints in Keychain, so every "
                             "claude -p call signs in with it before your claude login. Paste it when asked")
    claude_token.add_argument("--forget", action="store_true", help="remove the kept token: back to your claude login")
    commands.add_parser("login", help="log in to WorkIt one time, in your own browser, which hands the sign-in back "
                                      "to Apply (no code to paste on a Mac), so Apply can call WorkIt as you; Apply "
                                      "keeps the login in its secrets file")
    commands.add_parser("upload", help="one time: send your own profile, Story bank and voice from the data folder to "
                                       "WorkIt, which WorkIt Auto Apply (`apply app` too) reads; WorkIt keeps only what "
                                       "it lacks, and your files stay for the other commands")
    import_sheet = commands.add_parser(
        "import-sheet", help="one time: put each submitted row of the Tracker Sheet into your WorkIt Applications "
                             "Tracker. It lists every add and skip first, and writes only when you type yes")
    import_sheet.add_argument("--dry-run", action="store_true", help="only list what it would do; write nothing")
    clean_tracker = commands.add_parser(
        "clean-tracker", help="delete the saved and queued applications on your WorkIt Applications Tracker of jobs "
                              "you did not apply to. It lists every delete first, and deletes only when you type yes")
    clean_tracker.add_argument("--dry-run", action="store_true", help="only list what it would delete; delete nothing")
    clean_tracker.add_argument("--keep", action="append", default=[], metavar="LINK",
                               help="a job's link (or WorkIt job id) to keep on the tracker; give it again for more")
    commands.add_parser(
        "chrome-passwords", help="let the WorkIt extension in your own Chrome sign you in to each Workday account "
                                 "Apply made, from Keychain, so Chrome offers to save its password: installs the "
                                 "Apply accounts host and lists Keychain's accounts in the Tracker")
    commands.add_parser("push-test", help="send one test push to your phone (ntfy), or say how to set it up")
    vaulted = commands.add_parser(
        "vault", help="the sign-in vault: job portal logins, in the secrets file, that Apply types into a sign-in page by itself "
                      "(docs/sign-in.md, \"Sign-in vault\")",
    ).add_subparsers(dest="action", required=True)
    vault_add = vaulted.add_parser("add", help="save the login for a portal host; asks for the password in this "
                                               "terminal, never as an argument")
    vault_add.add_argument("host", help="the sign-in page's host alone, like amazon.jobs")
    vault_add.add_argument("--email", help="the account's email (asked for when not given)")
    vaulted.add_parser("list", help="each saved host and its email, never a password")
    vault_remove = vaulted.add_parser("remove", help="remove a host's login from Keychain")
    vault_remove.add_argument("host")
    scheduled = commands.add_parser(
        "schedule", help="launchd jobs for the Daily sweep (`apply run` at policies.yaml's schedule.daily_sweep_at) "
                         "and the Requests check (`apply run --requests-only` every 5 minutes)",
    ).add_subparsers(dest="action", required=True)
    install = scheduled.add_parser("install", help="write both jobs' plists to ~/Library/LaunchAgents; "
                                                   "load them only with --load")
    install.add_argument("--load", action="store_true", help="also load them into launchd (launchctl bootstrap)")
    scheduled.add_parser("uninstall", help="unload both jobs and remove their plists")
    scheduled.add_parser("status", help="whether each job is installed and loaded, and when it last ran")
    mail = commands.add_parser(
        "mail", help="read recent employer mail and note in the Tracker each confirmation and a Suggested outcome "
                     "(never your Outcome); lists online assessments and mail it can't match. Read-only: it never "
                     "sends, moves, deletes or marks mail read",
    )
    mail.add_argument("--days", type=int, default=employer_mail.DAYS, help="how many days back to read")
    mail.add_argument("--profile", type=Path, default=DEFAULT_PROFILE, help="the Applicant profile (YAML): its email")
    mapped = commands.add_parser(
        "story-map", help="tag each Story bank episode with its question types, problem kinds and follow-ups (one "
                          "Opus call), show what changed against story-map.yaml, and write it once you say yes",
    )
    mapped.add_argument("--yes", action="store_true", help="write the new map without asking")
    mapped.add_argument("--check", action="store_true", help="list stale entries (their bank line changed or is "
                                                            "gone); no model call")
    mapped.add_argument("--gaps", action="store_true", help="print the follow-ups the bank can't answer as "
                                                           "bank/questions.md lines; no model call")
    plain = commands.add_parser(
        "plain", help="plain Workers (KAN-606): Chromes with no CDP, driven through the worker extension",
    ).add_subparsers(dest="action", required=True)
    ping = plain.add_parser("ping", help="start plain Workers, print each one's hello and checks, then quit them")
    ping.add_argument("--workers", type=int, default=1, help="how many plain Workers to start")
    ping.add_argument("--chrome", choices=("testing", "chrome"), default="testing",
                      help="Chrome for Testing with --load-extension (default), or branded Chrome from the seed profile")
    filled = plain.add_parser("fill", help="fill a saved form (the engine's fixtures, served on 127.0.0.1) in a plain "
                                           "Worker as Test Person, and print the read-back; never submits")
    filled.add_argument("form", help="a saved form's name, such as lever-immuta")
    filled.add_argument("--chrome", choices=("testing", "chrome"), default="testing",
                        help="Chrome for Testing (default), or branded Chrome from the seed profile")
    tiled = plain.add_parser("tile", help="fill a saved form in a plain Worker shown live in an Apply window tile, then "
                                          "leave it there to click and type in from the tile; never submits")
    tiled.add_argument("form", help="a saved form's name, such as lever-immuta")
    tiled.add_argument("--seconds", type=float, default=300, help="how long the tile stays up after the fill")
    tiled.add_argument("--chrome", choices=("testing", "chrome"), default="testing",
                       help="Chrome for Testing (default), or branded Chrome from the seed profile")
    plain.add_parser("prepare", help="write the worker extension's generated files (the guards, the fixed page "
                                     "functions, Playwright's injected script); never the engine")
    packaged = plain.add_parser("package", help="build the worker extension's Chrome Web Store zip: its code, the "
                                                "generated files built in, LICENSE and NOTICE; never the engine")
    packaged.add_argument("--out", default="dist", help="the folder the zip and its unpacked copy go in (default: dist)")
    plain.add_parser("seed", help="guided one-time setup: open branded Chrome on the seed profile, confirm each step, check a real Worker")
    missed = commands.add_parser("didnt-go-through", help="what didn't go through and why, newest last, as JSON: each "
                                 "Application that ended unsent (couldn't finish, skipped, handed off, blocked, a "
                                 "sign-in), kept past the run (KAN-979)")
    missed.add_argument("--limit", type=int, default=50, help="the newest this many; 0 for all")
    asked = commands.add_parser("ask", help="Ask Claude to fix an open form in a running Apply window, in your own "
                                            "words; prints what Claude changed. It never submits")
    asked.add_argument("target", nargs="?", help="the form: its Application ID, or words of its company and role")
    asked.add_argument("message", nargs="?", help="what is wrong, e.g. \"page 2's GPA is wrong\"")
    asked.add_argument("--list", action="store_true", help="list every open form: its ID, company, role, page and state")
    again = commands.add_parser("fill-again", help="fill a held form anew in its running Apply window, as its page's "
                                                   "Fill again button does; it never submits")
    again.add_argument("target", help="the window's port, when it holds one form, or the form's Application ID")
    checked = commands.add_parser(
        "preflight", help="before a batch: group the links by job system and site, say which sign-ins to do first, "
                          "and print the order and pacing plan. It opens no page and reads no job site")
    checked.add_argument("urls", nargs="*", metavar="url")
    checked.add_argument("--workers", type=int, default=orchestrator.WORKERS, help="how many Workers fill at once")
    checked.add_argument("--open", action="store_true", help="the open forms instead (apply reopen): which of their "
                                                              "sites wait on your sign-in now, and in which Browser")
    shown = commands.add_parser("window", help="read and drive the running WorkIt Auto Apply window (`apply app`) as "
                                               "JSON, through its own buttons' routes: use it before any screen tool")
    window_commands = shown.add_subparsers(dest="window_command", required=True)
    window_commands.add_parser("state", help="every job as the window shows it: Needs you, Still working on, Applied, "
                                             "Didn't go through, each held form's answers, flags and screenshot")
    window_commands.add_parser("applied", help="what you applied to on WorkIt, newest first (the window's Applied)")
    for name, does in (("submit", "Approve and submit: the run presses the held form's own Submit"),
                       ("cancel", "Cancel a held form's Auto-submit countdown"),
                       ("skip", "Not applying to this one: the form, held or still filling, is let go, unsubmitted"),
                       ("fill-again", "Try again: fill the held form anew"),
                       ("resume", "Resume a paused form, once you've finished its step (a sign-in) on its page: the "
                                  "fill goes on from the page as you left it, and never presses Submit")):
        acted = window_commands.add_parser(name, help=does)
        acted.add_argument("tile", help="the job's `tile` from `apply window state`, such as tile-0")
        if name in ("submit", "skip"):
            acted.add_argument("--yes", action="store_true", help="you mean it: it can't be undone")
        if name == "submit":
            acted.add_argument("--override", metavar="REASON", default="",
                               help="send it past the Pre-submit review's holds (Send anyway), for this reason, kept "
                                    "in its Record; every other check still stands")
    coded = window_commands.add_parser("code", help="enter the code the job site emailed (Greenhouse's security code) "
                                                    "in the held form's code field and press its Submit, once; or, "
                                                    "held at a sign-in (Oracle's one-time code), sign in with it and "
                                                    "go on filling, with no Submit pressed")
    coded.add_argument("tile", help="the job's `tile` (or its `id`) from `apply window state`, such as tile-0")
    coded.add_argument("code", help="the code from the email, exactly as it is: case counts")
    coded.add_argument("--yes", action="store_true", help="you mean it: Submit is pressed, and it can't be undone")
    answered = window_commands.add_parser("answer", help="answer a Needs-you question, as its card does")
    answered.add_argument("id", help="the job's `id` from `apply window state`")
    answered.add_argument("question", help="the question, word for word, from its `missing`")
    answered.add_argument("answer", nargs="?", default="", help="the answer; none skips an optional question")
    answered.add_argument("--file", type=Path, help="a file the question asks for, in place of an answer")
    mine = window_commands.add_parser("write-myself", help="Write It Myself: WorkIt stops writing one question of a "
                                                           "filling form, and it waits for you in Needs you")
    mine.add_argument("tile", help="the job's `tile` from `apply window state`, such as tile-0")
    mine.add_argument("question", help="the question's `question` from the job's `writing`")
    removed = window_commands.add_parser("remove", help="Remove a job waiting to start from the run")
    removed.add_argument("link", help="its `link` from the state's `waiting`")
    window_commands.add_parser("site", help="the website's page the window's web view shows (APPLY_SITE_VIEW)")
    window_commands.add_parser("site-awake", help="keep both web views drawing while the window is out of sight "
                                                  "(on another desktop): for a check, never a run")
    looked = window_commands.add_parser("site-eval", help="run a script in the website's page in the web view and "
                                                         "print its answer: a check, as in the browser's console")
    looked.add_argument("script", help="the script; its last expression is the answer")
    went = window_commands.add_parser("site-go", help="press the rail's row for a path, as you would (/jobs)")
    went.add_argument("path", help="the row's path on the website, such as /jobs or /applications")
    signed = window_commands.add_parser("site-sign-in", help="sign the window's web view in to the local website "
                                                             "with the shared test account (a try-out shortcut)")
    signed.add_argument("--env", type=Path, required=True,
                        help="the env file with TEST_ACCOUNT_EMAIL and TEST_ACCOUNT_PASSWORD (the primary checkout's)")
    window_commands.add_parser("todos", help="the application to-dos the window lists (developer flag: `apply app "
                                             "--todos`), open first, with the last scan")
    window_commands.add_parser("todo-scan", help="scan mail for application to-dos now, and list them")
    for name, does in (("todo-done", "mark an application to-do done"), ("todo-dismiss", "dismiss an application "
                       "to-do: it isn't one"), ("todo-open", "open a done or dismissed to-do again")):
        window_commands.add_parser(name, help=does).add_argument("id", help="the to-do's `id` from `apply window todos`")
    added = window_commands.add_parser("add", help="add job links: a run of them, or into the run going")
    added.add_argument("links", nargs="+")
    stopped = window_commands.add_parser("stop", help="Stop applying: every held form closes, unsubmitted")
    stopped.add_argument("--new-only", action="store_true", help="Stop new ones only: held forms stay open")
    stopped.add_argument("--yes", action="store_true", help="you mean it: every held form closes")
    data = commands.add_parser("data", help="what the data folder holds, masked: keys and shapes, never a value")
    data_commands = data.add_subparsers(dest="data_command", required=True)
    data_keys = data_commands.add_parser("keys", help="list the data files, or one file's keys, with each one's shape")
    data_keys.add_argument("file", nargs="?", help="a file in the data folder, such as story-bank.md")
    data_key = data_commands.add_parser("show-key", help="one key, masked, by its dotted name")
    data_key.add_argument("key", help="such as identity.email")
    data_key.add_argument("--file", help=f"a file in the data folder (default: {data_command.DEFAULT_FILE})")
    args = parser.parse_args(argv)
    if adapters is None:
        masked.KNOWN.learn(getattr(args, "profile", None) or DEFAULT_PROFILE)
    if adapters is None and threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGTERM, _stop)  # `kill <pid>` closes the browsers and the window, as Ctrl-C does
    # doctor only reads: it says the profile is missing. login and import-sheet need no profile. app's window reads the
    # profile, Story bank and voice from WorkIt (W11, student.app), so Test Person there would only be a false notice.
    if args.command not in ("doctor", "login", "upload", "import-sheet", "clean-tracker", "plain", "ask",
                            "fill-again", "preflight", "data", "window", "app") and home.fill_from_sample():
        print(f"No Applicant profile yet: copied the Test Person sample data into {HOME}. Apply runs as Test Person "
              "(the window says Sample data) until you put your own files there.", file=sys.stderr)

    if args.command in ("run", "approve-pass"):
        profile = ApplicantProfile.load(args.profile)
        kinds = {"matches": not args.requests_only} if args.command == "run" else {"matches": False, "requests": False}
        if adapters:
            orchestrator.run(adapters, profile, args.workers, **kinds)
        else:
            _refuse_unless_live_runs_on(profile, args.command)
            _refuse_temp_state(profile, args.command)
            _refuse_busy_worker_profiles(args.command)
            _refuse_stale_resume(profile, args.command)
            _send_waiting_writes()
            adapters = live_adapters(profile, answer_bank=_answer_bank(profile))
            WorkerBrowsers().seed(args.workers)
            try:
                with _dashboard(adapters, args.workers, profile):
                    orchestrator.run(adapters, profile, args.workers, **kinds)
            finally:
                worker_tiles.close_workers(adapters.site)
            repair_later(adapters.repairs, profile.policy("repair") or {})
    elif args.command == "fill-again":
        sys.exit(_fill_again(args.target))
    elif args.command == "preflight" and args.open:
        print(preflight.open_report(batch.forms(), _tiles()))
    elif args.command == "preflight":
        if not args.urls:
            parser.error("preflight: give the links, or --open for the open forms")
        _preflight(args.urls, args.workers, adapters)
    elif args.command == "rehearse" and args.into:
        sys.exit(_send_into(args.into, args.urls))
    elif args.command in ("rehearse", "reopen"):
        reopening = None
        if args.command == "reopen":
            reopening = _reopening(args, adapters)
            if reopening is None:
                return
        profile = ApplicantProfile.load(args.profile)
        live = adapters is None
        if live:
            _refuse_temp_state(profile, args.command)
            _refuse_busy_worker_profiles(args.command)
            _refuse_stale_resume(profile, args.command)
            # No Records repo, no notifications: a rehearsal leaves no trace but its local Records,
            # a Tracker row for each Application Lisul submits himself from a held page, and the
            # Employer accounts it makes (their passwords in the secrets file).
            adapters = live_adapters(profile, tracker=InMemoryTracker(), records=FolderRecords(REHEARSALS),
                                     notifier=RecordingNotifier(), phone=RecordingNotifier(),
                                     answer_bank=_answer_bank(profile))
            print(f"Rehearsing {len(args.urls)} links; Apply submits nothing, and each page is yours once it stops. "
                  f"Records go to {REHEARSALS}/; answers the model drafts go to your Answer bank on WorkIt.")
            for seeded in WorkerBrowsers().seed(len(args.urls)):
                print(f"Signed {seeded.name} in to Google as a copy of a signed-in Worker profile.")
            _send_waiting_writes()
            try:  # where an Application Lisul submits from a held page is kept, and sent to WorkIt
                kept = live_tracker()
            except Exception as error:
                kept = None
                print(f"No Tracker ({type(error).__name__}: {error}): add any you submit yourself.")
            try:
                # A tile per link: each keeps its page open. A reopened tile follows its own Worker, whatever its number.
                with _dashboard(adapters, len(args.urls), profile, max([len(args.urls), *(
                        k + 1 for k in (reopening.workers if reopening else []))])):
                    rehearsal.rehearse(args.urls, adapters, profile, args.workers, on_done=lambda: repair_later(adapters.repairs, profile.policy("repair") or {}),
                                       submitted_to=kept, together=args.together, force=args.force,
                                       reopening=reopening)
            finally:
                worker_tiles.close_workers(adapters.site)  # before os._exit below: plain Workers' Chromes outlive this process
        else:
            rehearsal.rehearse(args.urls, adapters, profile, args.workers, submitted_to=adapters.tracker,
                               together=args.together, force=args.force, reopening=reopening)
        if live:
            # A link still filling at Ctrl-C has a browser on a thread that won't stop: end every one now.
            sys.stdout.flush()
            os._exit(0)
    elif args.command in ("watch", "answers"):
        profiles = WorkerBrowsers().profiles
        url = profiles / DASHBOARD_URL
        if url.exists():  # the window of the run going: both tabs
            dashboard.open_window(url.read_text(encoding="utf-8").strip() + ("/#answers" if args.command == "answers" else ""),
                                  profiles / "dashboard")
        else:
            _answers_window(args.profile, profiles / "answers")
    elif args.command == "matches":
        feed, today = (adapters.feed, adapters.clock.now().date()) if adapters else (live_feed(), date.today())
        matches = feed.postings()
        policies = load_policies()
        first_run = match_queue(matches, [], today, policies["company_cap"], policies.get("employer_limits"))
        cap = policies.get("daily_cap")
        capped = cap is not None and len(first_run) > cap
        print(f"{len(matches)} Matches in the Feed today; a first run would apply to "
              + (f"{cap} (policies.yaml: daily_cap)." if capped else f"{len(first_run)}."))
    elif args.command == "trace":
        path = trace.latest(args.query)
        if path is None:
            sys.exit(f"No Trace{' matches ' + repr(args.query) if args.query else ''} in {trace.TRACES}.")
        if not args.path:
            _mask_the_bank()
        print(path if args.path else f"{path}\n{trace.timeline(path)}")
    elif args.command == "doctor":
        sys.exit(doctor.run(live_machine(args.profile, usage=args.usage), sys.stdout))
    elif args.command == "claude-token":
        import getpass

        from apply import claude_cli

        if args.forget:
            claude_cli.forget_token()
            print("Removed the setup token: claude -p signs in with your claude login.")
        elif not (token := getpass.getpass("Paste the token `claude setup-token` printed (hidden): ").strip()):
            sys.exit("No token given: nothing changed.")
        else:
            claude_cli.save_token(token)
            print("Kept the setup token in Keychain (apply-claude): every claude -p call signs in with it.")
    elif args.command == "app":
        from apply import app_window, student

        app_window.line_by_line()  # its log, under nohup, can be followed live

        if args.max_plan:  # the Student build ignores it (student.asking)
            os.environ[student.MAX_PLAN] = "1"
        if args.todos:  # the Student build ignores it (todos.enabled)
            os.environ["APPLY_DEV_TODOS"] = "1"
        args.links, not_links = app_window.links_given(args.links)
        if not_links:
            sys.exit(f"Not a job link: {', '.join(not_links)}. Pass each posting's full https:// link.")
        if args.links:
            app_window.send_links(args.links)
            if pid := app_window.running():
                print(f"Sent {len(args.links)} link(s) to WorkIt Auto Apply (PID {pid}). It fills each and holds it "
                      "for you to check and submit.")
                return
            print(f"Opening WorkIt Auto Apply with {len(args.links)} link(s): it starts them once you are signed in.")
        student.app()
    elif args.command == "upload":
        upload()
    elif args.command == "login":
        client = workit.WorkIt()
        try:
            account = workit.login(client)
        except workit.WorkItError as error:
            sys.exit(f"apply login: {error}")
        print(f"Logged in to WorkIt as {account.email}. Apply keeps the login in its secrets file (apply-workit).")
        if account.account_type != "applicant":
            print(f"That is a {account.account_type} account: the Applications Tracker needs a student account.")
    elif args.command == "import-sheet":
        client = workit.WorkIt()
        if not client.logged_in():
            sys.exit("apply import-sheet: no WorkIt login. Run `uv run apply login` first.")
        try:
            cells = live_tracker_sheet().worksheet(APPLICATIONS).get_all_values()
            sys.exit(sheet_import.run(cells, client, SENT, dry_run=args.dry_run))
        except (NoSheet, workit.WorkItError) as error:
            sys.exit(f"apply import-sheet: {error}")
    elif args.command == "clean-tracker":
        client = workit.WorkIt()
        if not client.logged_in():
            sys.exit("apply clean-tracker: no WorkIt login. Run `uv run apply login` first.")
        try:
            cells = live_tracker_sheet().worksheet(APPLICATIONS).get_all_values()
        except NoSheet:
            cells = None
            print("No Tracker Sheet: only WorkIt says which jobs you applied to.")
        try:
            held = FileTracker().rows() if TRACKER.exists() else []  # Apply's Holds and Missing facts stay
            sys.exit(tracker_cleanup.run(client, cells, keep=args.keep, apply_rows=held, dry_run=args.dry_run))
        except workit.WorkItError as error:
            sys.exit(f"apply clean-tracker: {error}")
    elif args.command == "signals":
        print(bot_signals.summary((adapters.tracker if adapters else live_tracker()).rows()))
    elif args.command == "repair":
        if not (load_policies().get("repair") or {}).get("max_per_day"):
            print(f"Repairs are off: set repair.max_per_day in {OVERRIDE} to turn them on.")
            return
        try:
            repairer = live_repairer(args.branch, push=not args.no_push)
        except subprocess.CalledProcessError as error:
            sys.exit(f"apply repair: {CHECKOUT} isn't in a git checkout with a branch, so Repairs can't run "
                     f"({' '.join(error.stderr.split())[:200]})")
        for done in repairer.repair_waiting():
            print(f"{done.signature}: {done.status} ({done.branch or 'no branch'}): {done.why}")
    elif args.command == "sign-in":
        _sign_in(args.url, adapters.site if adapters else WorkerBrowsers(headless=False))
    elif args.command == "chrome-passwords":
        _chrome_passwords(ApplicantProfile.load(DEFAULT_PROFILE).get("identity.email"))  # it takes no --profile
    elif args.command == "vault":
        _vault(args.action, getattr(args, "host", ""), getattr(args, "email", None))
    elif args.command == "push-test":
        _push_test(adapters.phone if adapters else live_phone())
    elif args.command == "schedule":
        scheduler = schedule.live((load_policies().get("schedule") or {}).get("daily_sweep_at"))
        done = scheduler.install(load=args.load) if args.action == "install" else getattr(scheduler, args.action)()
        print("\n".join(done))
    elif args.command == "mail":
        _mail(args.days, adapters.mailbox if adapters else live_mailbox(ApplicantProfile.load(args.profile).get("identity.email")),
              lambda: adapters.tracker if adapters else live_tracker())
    elif args.command == "add":
        tracker = adapters.tracker if adapters else live_tracker()
        for url in args.urls:
            tracker.add_request(url)
        print(f"Added {len(args.urls)} Requests; the next check of the Requests tab applies to them.")
    elif args.command == "applied":
        add = _applied(adapters) if adapters else _applied_live
        for url in args.urls:
            print(add(url))
    elif args.command == "story-map":
        _story_map(args, adapters.claude if adapters else None)
    elif args.command == "data":
        try:
            shown = data_command.keys(args.file) if args.data_command == "keys" else data_command.show_key(args.key, args.file)
        except data_command.Refused as refused:
            sys.exit(f"apply data: {refused}")
        print("\n".join(shown))
    elif args.command == "didnt-go-through":
        from apply import not_sent
        print(json.dumps(not_sent.read(args.limit or None), indent=2, ensure_ascii=False))
    elif args.command == "ask":
        sys.exit(_ask(args.target, args.message, args.list))
    elif args.command == "window":
        sys.exit(_window(args))
    elif args.command == "plain":
        _plain(args)


def _window(args) -> int:
    """`apply window`: one action of the running WorkIt Auto Apply window (apply.app_control), its reply printed as
    JSON. 0 when the window did it, 1 when it refused or isn't open."""
    from apply import app_control, app_window

    def said(reply: dict) -> int:
        print(json.dumps(reply, indent=2, ensure_ascii=False))
        return 0 if int(reply.get("status") or 0) < 400 else 1

    if not app_window.running():
        return said({"status": 503, "error": "WorkIt Auto Apply isn't open. Open it with `uv run apply app` "
                                              "(with links, to start them)."})
    command = args.window_command
    if command in ("submit", "skip", "code") and not args.yes:
        return said({"status": 400, "error": f"{command} can't be undone: pass --yes, as the window asks once more."})
    if command == "stop" and not (args.yes or args.new_only):
        return said({"status": 400, "error": "Stop closes every held form unless --new-only: pass --yes."})
    if command == "add":
        links, not_links = app_window.links_given(args.links)
        if not_links:
            return said({"status": 400, "error": f"Not a job link: {', '.join(not_links)}."})
        app_window.send_links(links)
        return said({"status": 202, "message": f"Sent {len(links)} link(s) to the window's inbox: it takes them once "
                                               "signed in and set up. `apply window state` shows them."})
    if command in ("todos", "todo-scan"):
        return said(app_control.ask(command, timeout=app_control.TODO_SCAN_WAIT if command == "todo-scan"
                                    else app_control.ASK_WAIT))
    if command.startswith("todo-"):
        status = {"todo-done": "done", "todo-dismiss": "dismissed", "todo-open": "open"}[command]
        return said(app_control.ask("todo-mark", {"id": args.id, "status": status}))
    body: dict = {}
    if command in ("submit", "cancel", "skip", "fill-again", "resume"):
        body = {"id": args.tile}
        if command == "submit" and args.override:
            if not args.override.strip():
                return said({"status": 400, "error": "--override needs a reason: it is kept in the Record."})
            body["override"] = args.override
    elif command == "code":
        return _window_code(args.tile, args.code, said)
    elif command == "answer":
        body = {"id": args.id, "question": args.question, "answer": args.answer}
        if args.file and not args.file.is_file():
            return said({"status": 400, "error": f"No such file: {args.file}."})
        if args.file:
            body["file"] = {"name": args.file.name, "data": base64.b64encode(args.file.read_bytes()).decode()}
    elif command == "write-myself":
        body = {"id": args.tile, "question": args.question}
    elif command == "remove":
        body = {"link": args.link}
    elif command == "stop":
        body = {"new_only": True} if args.new_only else {}
    elif command == "site-go":
        body = {"path": args.path}
    elif command == "site-eval":
        body = {"script": args.script}
    elif command == "site-sign-in":
        return said(app_control.ask(command, {"env": str(args.env.resolve())},
                                    timeout=app_control.SITE_SIGN_IN_WAIT + 10))
    return said(app_control.ask(command, body))


CODE_WAIT = 150.0  # how long `apply window code` waits for the job site's answer: the run's CONFIRM_S, and more


def _window_code(named: str, code: str, said: Callable[[dict], int], wait: float = CODE_WAIT,
                 every: float = 2.0) -> int:
    """`apply window code`: the emailed code, for the job `named` (its tile, or its id), entered and sent by the run
    as the card's box does; then the window's state is read till the job site confirms it (Sent) or the run says
    why not (a wrong code, a field it doesn't fit)."""
    from apply import app_control

    def jobs() -> list[dict]:
        got = app_control.ask("state")
        state = got.get("state") or {}
        return [j for part in ("needs_you", "working", "applied", "stopped") for j in state.get(part) or []]

    tile = named if named.startswith("tile-") else next((j["tile"] for j in jobs() if j.get("id") == named and j.get("tile")), "")
    if not tile:
        return said({"status": 404, "error": f"No held form named {named}: use its `tile` from `apply window state`."})
    reply = app_control.ask("code", {"id": tile, "code": code})
    if int(reply.get("status") or 0) >= 400:
        return said(reply)
    deadline, signing_in = time.monotonic() + wait, False
    while time.monotonic() < deadline:
        time.sleep(every)
        job = next((j for j in jobs() if j.get("tile") == tile), None)
        if job is None:
            return said({"status": 200, "message": "The code went in; the form is no longer in the window."})
        # Held at a sign-in (Oracle's emailed code): the code signs in, and the fill goes on; no Submit is pressed.
        signing_in = signing_in or job.get("ask") == "sign-in"
        if job.get("status") == "submitted":
            return said({"status": 200, "message": "Sent: the job site confirmed the application.", "tile": tile})
        if job.get("code_said"):
            return said({"status": 409, "error": job["code_said"], "tile": tile})
        if not job.get("coding"):
            return said({"status": 200, "tile": tile, "message": "The code went in and signed you in: Apply goes on "
                         "filling the form, and presses no Submit." if signing_in else
                         "The code went in and Submit was pressed."})
    return said({"status": 504, "error": "The job site hasn't answered yet: read `apply window state` for how it went.",
                 "tile": tile})


def _plain(args) -> None:
    from apply.plain import demo
    from apply.plain.launcher import PlainWorkers

    if args.action == "ping":
        print("\n".join(demo.ping(args.workers, args.chrome)))
    elif args.action == "fill":
        print("\n".join(demo.fill(args.form, args.chrome)))
    elif args.action == "tile":
        demo.tile(args.form, args.seconds, args.chrome)
    elif args.action == "prepare":
        identity = PlainWorkers(kind="testing").prepare()
        print(f"Worker extension ready: Fill engine {identity['version']}.")
    elif args.action == "package":
        import json

        from apply.plain import extension

        archive = extension.package(Path(args.out))
        print(f"Chrome Web Store package: {archive} (unpacked beside it). Upload it in the Developer Dashboard.")
        recorded, stamp = json.loads(extension.STORE.read_text(encoding="utf-8")), extension.store_stamp()
        if any(recorded.get(key) != value for key, value in stamp.items()):
            print(f"store.json doesn't record what this package holds ({stamp}): bump its version and record these "
                  "before uploading (tests/test_worker_extension_store.py says how).")
    elif args.action == "seed":
        from apply.adapters import SetupError
        from apply.plain import seed_setup

        try:
            done = seed_setup.run()
        except (SetupError, ProfileInUse) as error:
            print(error)
            done = False
        if done:
            print("Setup is done. Plain Workers start as copies of this seed.")
        else:
            sys.exit(1)


def _ask(target: str | None, message: str | None, listed: bool, out: Callable[[str], None] = print,
         sleep: Callable[[float], None] = time.sleep) -> int:
    """`apply ask`: send Lisul's message to the one open form `target` names, in any running Apply window,
    and print Claude's reply once it comes; or list the open forms. Returns the exit code."""
    import json
    import urllib.error
    import urllib.request

    def fetch(window: dict, path: str, body: dict | None = None):
        request = urllib.request.Request(window["url"] + path, data=json.dumps(body).encode() if body else None,
                                         headers={"X-Apply-Token": window["token"], "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=10) as answer:
                return json.loads(answer.read() or b"{}")
        except urllib.error.HTTPError as error:
            raise ask.AskRefused(json.loads(error.read() or b"{}").get("error") or str(error)) from None

    forms = ask.windows(WorkerBrowsers().profiles / ask.WINDOWS, psutil.pid_exists, fetch)
    if listed or not target:
        out("\n".join(f.line() for f in forms) or "No form is open in an Apply window.")
        return 0
    found = ask.matching(forms, target)
    if not found:
        out(f"No open form matches {target!r}. Open forms:\n" + ("\n".join(f.line() for f in forms) or "none"))
        return 1
    if len(found) > 1:
        out(f"{len(found)} open forms match {target!r}: say which, by its ID.\n" + "\n".join(f.line() for f in found))
        return 2
    if not (message or "").strip():
        out("Say what Claude should fix, after the form: apply ask <form> \"<message>\"")
        return 1
    form = found[0]
    try:
        sent = fetch(form.window, "/ask", {"id": f"tile-{form.worker}", "message": message, "via": "terminal"})
    except ask.AskRefused as refused:
        out(f"Not sent: {refused}")
        return 1
    entry_id = sent["ask"]["id"]
    out(f"Sent to {form.tile.get('company') or form.id}. Claude is working on the form (it never presses Submit)…")
    waited = 0.0
    while waited < ask.WAIT_S:
        sleep(2)
        waited += 2
        try:
            entry = fetch(form.window, f"/ask/{entry_id}")
        except Exception:
            out("The Apply window closed before Claude replied.")
            return 1
        if entry.get("state") in ("done", "failed"):
            out(ask.told(entry))
            return 0 if entry["state"] == "done" else 1
    out(f"No reply after {ask.WAIT_S // 60} minutes: Claude may still be working. The form's tile shows its reply.")
    return 1


def _push_test(phone) -> None:
    """Send one test push, whether or not the phone_push policy is on."""
    if phone is None:
        sys.exit(SET_UP)
    try:
        phone.notify(*TEST_PUSH)
    except Exception as failed:
        sys.exit(f"The test push failed: {failed}")
    print(f"Sent a test push to your phone. Once it shows, set `phone_push: true` in {OVERRIDE} "
          "for a push after every run.")


def _story_map(args, claude) -> None:
    if args.check or args.gaps:
        print("\n".join((story_map.check() if args.check else []) + (story_map.gaps() if args.gaps else [])) or
              ("No stale entries." if args.check else "No follow-ups the bank can't answer."))
        return
    answering.refresh(workit.WorkIt())  # the map tags stories by WorkIt's Question types
    built = story_map.build(claude or as_applicant(live_claude(load_policies()), ApplicantProfile.load(DEFAULT_PROFILE)))
    old = yaml.safe_load(story_map.MAP.read_text(encoding="utf-8")) if story_map.MAP.exists() else None
    print("\n".join(story_map.diff((old or {}).get("episodes") or [], built["episodes"])) or "No changes.")
    if built["dropped"]:
        print("Dropped by the checks:\n" + "\n".join(f"  {why}" for why in built["dropped"]))
    if args.yes or input(f"Write {story_map.MAP}? [y/N] ").strip().lower() in ("y", "yes"):
        story_map.write(built)
        print(f"Wrote {len(built['episodes'])} entries to {story_map.MAP}.")


def _mail(days: int, mailbox, tracker) -> None:
    """One read-only pass over the last `days` days of employer mail. Without
    Gmail set up it says so and exits non-zero, before opening the Tracker."""
    if why := mailbox.unavailable():
        sys.exit(f"apply mail: {why}")
    try:
        mails = mailbox.read_mail(search=employer_mail.SEARCH.format(days))
    except imaplib.IMAP4.error as error:
        sys.exit(f"apply mail: Gmail refused to sign in ({error}); check the app password saved in Keychain.")
    except OSError as error:
        sys.exit(f"apply mail: couldn't reach Gmail ({error}).")
    print(employer_mail.describe(employer_mail.sync(mails, tracker()), len(mails), days))


def _refuse_unless_live_runs_on(profile: ApplicantProfile, command: str) -> None:
    """A live run or approve pass submits for real, so it waits until Lisul sets policies.yaml's
    live_runs to true. Missing, the switch is off. Rehearsals never submit and never ask."""
    if profile.policy("live_runs") is not True:
        sys.exit(f"Live runs are off, so `apply {command}` submits nothing and has not started. "
                 f"Turn them on by setting `live_runs: true` in {profile.folder / 'policies.yaml'}. "
                 "Until then, `apply rehearse <links>` fills forms without submitting.")


def _refuse_temp_state(profile: ApplicantProfile, command: str) -> None:
    """A reboot wipes a temp folder, and every held form and sign-in in it. Test Person has none to lose."""
    if profile.get("sample_data") is True:
        return
    why = home.temp_state(WorkerBrowsers().profiles)
    if why:
        sys.exit(f"apply {command}: {why}")


def _refuse_busy_worker_profiles(command: str) -> None:
    """One process per Worker profile: a second run or rehearsal would break the browsers of the one going."""
    try:
        WorkerBrowsers().refuse_in_use()
    except ProfileInUse as busy:
        sys.exit(f"apply {command}: {busy}")


def _refuse_stale_resume(profile: ApplicantProfile, command: str) -> None:
    """Stop before any form gets a resume other than the accepted one (policies.yaml's resume_source).
    A check that couldn't be made only warns: `gh` being offline never stops a run."""
    verdict = resume_check.compare(profile.policy("resume_source"), profile.get("files.resume_pdf"))
    if verdict and verdict.state == resume_check.STALE:
        sys.exit(f"apply {command}: {verdict.line}")
    if verdict and verdict.state == resume_check.UNKNOWN:
        print(f"apply {command}: warning: {verdict.line}", file=sys.stderr)


# Beside the Worker profiles: the address of the dashboard of the run going, for `apply watch`.
DASHBOARD_URL = "dashboard.url"


def _stop(signum, frame) -> None:
    """A SIGTERM: stop as Ctrl-C stops, so each `finally` closes what it opened."""
    raise KeyboardInterrupt


@contextmanager
def _dashboard(adapters: Adapters, tiles: int, profile: ApplicantProfile, workers: int | None = None):
    """Serve the dashboard (a live tile per Worker, and the Answers tab over
    the run's own Answer bank and profile) while a run goes, and open it in its own window."""
    site = adapters.site
    answers = AnswersTab(adapters.answer_bank, profile, held=adapters.tracker.rows)
    with worker_tiles.frames_for(site, workers or tiles) as frames, \
            dashboard.Dashboard(tiles, frames, answers, _applied(adapters), past=adapters.tracker.rows,
                                answer=_answering(lambda: adapters.tracker, answers),
                                approve=_approving(lambda: adapters.tracker), notify=adapters.notifier.notify,
                                show=getattr(site, "show", None), sample=profile.get("sample_data") is True,
                                everyday=adapters.everyday, accounts=_accounts_tab(lambda: adapters.tracker,
                                                                                   adapters.keychain, adapters.everyday),
                                quiet=getattr(site, "plain", None), remember=_remembering(adapters.answer_bank),
                                back=_back_to_window(site, site.profiles / "dashboard"), **_window_context()) as board:
        adapters.board = board
        url = site.profiles / DASHBOARD_URL
        url.parent.mkdir(parents=True, exist_ok=True)
        url.write_text(board.url, encoding="utf-8")
        noted = ask.register(site.profiles / ask.WINDOWS, board.url, board.token, os.getpid())  # for `apply ask`
        dashboard.open_window(board.url, site.profiles / "dashboard", front=False)  # never pulls Lisul from his work
        print(f"Dashboard: {board.url} (open it from {dashboard.shown_in()}, or with: apply watch)")
        try:
            yield
        finally:
            url.unlink(missing_ok=True)
            noted.unlink(missing_ok=True)


def _fill_again(target: str) -> int:
    """`apply fill-again`: ask the window to fill the form anew, then wait for that fill to stop and print how."""
    try:
        window, tile, answer = into.fill_again(target)
        print(answer.get("message") or "Filling it again.")
        caption = into.outcome(window, tile)
    except into.NoWindow as error:
        print(f"apply fill-again {target}: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Stopped waiting; the window goes on filling.")
        return 0
    print(" | ".join(str(caption.get(k) or "") for k in ("company", "role", "status", "why")))
    return 0
def _gmail_set_up() -> bool:
    """Whether Keychain holds a Gmail app password for the profile's email. It reads the password, as doctor's
    Gmail check does, and never prints it."""
    try:
        address = ApplicantProfile.load(DEFAULT_PROFILE).get("identity.email")
        return bool(address) and SystemKeychain(GMAIL).password(address) is not None
    except Exception:  # no profile yet, one that won't load, or no keychain to read: the report says no Gmail
        return False


def _preflight(urls: list[str], workers: int, adapters: Adapters | None) -> None:
    """`apply preflight`: the sign-ins and the plan for `urls`, from the links, the Tracker's Employer accounts and
    the Worker profiles' notes. Nothing here opens a page or reads a job site."""
    if wrong := [url for url in urls if not urlsplit(url).hostname or url.split() != [url]]:
        print(f"apply preflight: not a link: {wrong[0]}", file=sys.stderr)
        raise SystemExit(2)
    # `keyring` can't list a keychain's items, so the sites with a password come from the Tracker, which lists
    # each Employer account whose password Apply keeps (Accounts.created). No password is read.
    tracker = adapters.tracker if adapters else FileTracker()
    try:
        items = {account.site for account in tracker.employer_accounts()}
    except (OSError, ValueError):
        items = None  # the Tracker would not read: the report says so
    browsers = None if adapters else WorkerBrowsers()
    signed_in = adapters.site.signed_in() if adapters else browsers.signed_in()
    policies = load_policies()
    sites = preflight.group(urls, items, signed_in, bool(adapters) or bool(browsers.profiles_made()),
                            policies.get("plain_worker_hosts") or ())
    print(preflight.report(sites, workers, _gmail_set_up(), policies.get("worker_mode") or "cdp",
                           policies.get("workday_sign_in") == "google"))


def _reopening(args, adapters: Adapters | None) -> "rehearsal.Reopening | None":
    """`apply reopen`: the open-forms list's plan for this profiles folder (KAN-720), printed; with `--list`, or
    with nothing to reopen, None. Else the rehearsal's links, Workers and drafts are set from it."""
    kept = batch.forms()
    planned = batch.plan(kept, adapters.site.profiles if adapters else WorkerBrowsers().profiles)
    print("\n".join(batch.lines(planned)))
    if args.list or not planned.firsts:
        return None
    by_link = {form["link"]: form for form in kept}
    links = planned.firsts + [link for later in planned.later.values() for link in later]
    args.urls, args.workers, args.together, args.force = planned.firsts, len(planned.firsts), False, False
    return rehearsal.Reopening(planned.workers, planned.later, {link: batch.draft(by_link[link]) for link in links},
                               {link: str(by_link[link].get("opened") or "") for link in links})


def _tiles() -> list[dict]:
    """Every tile of every running Apply window of this profiles folder (into.windows), as its /state says."""
    tiles = []
    for window in into.windows():
        try:
            tiles += into._call(window, "/state", timeout=5).get("tiles") or []
        except into.NoWindow:
            continue  # a window going away
    return tiles


def _send_into(target: str, urls: list[str]) -> int:
    """`apply rehearse --into`: send each link into the window `target` names, then wait for each one's
    form to stop being filled and print how it stopped. The window's process fills it; this one opens nothing."""
    sent = []
    for url in urls:
        try:
            window, taken = into.send(target, url)
        except into.NoWindow as error:
            print(f"apply rehearse --into {target}: {error}", file=sys.stderr)
            return 1
        print(f"Sent {url} into Browser {taken['worker'] + 1} of {window['url']} (tile {taken['tile'] + 1}). "
              "Its sign-in holds; Apply submits nothing.")
        sent.append((window, taken["tile"], url))
    try:
        for window, tile, url in sent:
            caption = into.outcome(window, tile)
            print(" | ".join(str(caption.get(k) or "") for k in ("company", "role", "status", "why")) or url)
    except into.NoWindow as error:
        print(f"The window went away: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Stopped waiting; the window goes on filling.")
    return 0


def _remembering(bank: AnswerBank) -> Callable[[str, str], str]:
    """Ask Claude's offer, saved on Lisul's click: his own answer in the Answer bank, for later forms."""
    def remember(question: str, answer: str) -> str:
        try:
            bank.answer(question, answer)
        except NotSaved as unsaved:  # WorkIt's rule kept it out, or WorkIt didn't answer (W11)
            return str(unsaved)
        return f"Saved to your answers: {question} → {answer}. Later forms that ask it get it."
    return remember


# One attribute line of `security dump-keychain` (no -d, so it prints no secret).
_ATTRIBUTE = re.compile(r'^\s*"(svce|acct)"<blob>="(.*)"$')


def _mac_keychain_sites(run: Callable[..., subprocess.CompletedProcess] = subprocess.run) -> list[str]:
    """Each site with an Employer account password in the macOS login Keychain, from `security dump-keychain`
    without -d: item attributes only, never a password, and no Keychain prompt. `keyring` can't list items, so
    this one read stays macOS-only, for `_chrome_passwords`' backfill of the accounts that rehearsals made
    before KAN-592 (2026-11-03) listed them in the Tracker. Elsewhere there are none. Since KAN-1005 a read moves
    each item into the secrets file (keychain.Secrets), so this finds only those no read has moved yet. It goes with
    that backfill."""
    if sys.platform != "darwin":
        return []
    dumped = run(["security", "dump-keychain"], capture_output=True, text=True, check=True, encoding="utf-8")
    found, item = [], {}
    for line in dumped.stdout.splitlines() + ["keychain: end"]:
        if line.startswith("keychain:"):
            if item.get("svce") == EMPLOYER_ACCOUNTS and item.get("acct") not in (None, "", CHOSEN):
                found.append(item["acct"])
            item = {}
        elif attribute := _ATTRIBUTE.match(line):
            item[attribute[1]] = attribute[2]
    return found


def _chrome_passwords(login: str) -> None:
    """Install the Apply accounts host for Lisul's everyday Chrome, and list each Employer account Keychain
    has in the Tracker, so the extension's Sign In button knows it (KAN-592). No password is read."""
    manifest = native_host.install()
    added = native_host.adopt(_mac_keychain_sites(), FileTracker(), login, date.today())
    print(f"Installed the Apply accounts host: {manifest}, for the WorkIt extension only ({native_host.EXTENSION_ID}).")
    print(f"Listed {len(added)} more Employer accounts from Keychain in the Tracker" + (f": {', '.join(added)}." if added else "."))
    print("In Chrome, open the WorkIt extension's options page and turn on Use My Apply Accounts (Chrome asks once to "
          "let it talk to Apply). Then, on a Workday Sign In page that Apply made an account for, press Sign In with "
          "Your Apply Account, and press Save when Chrome asks to save the password.")


def _answers_window(profile: Path, window: Path) -> None:
    """With no run going, serve the Apply window's Answers tab alone, over
    the profile and the Answer bank beside it, till its window closes."""
    sheet = []  # the live Tracker, opened once the window needs it

    def tracker():
        sheet[:] = sheet or [live_tracker()]
        return sheet[0]

    tab = AnswersTab(_answer_bank(ApplicantProfile.load(profile)), profile, held=lambda: tracker().rows())

    with dashboard.Dashboard(0, dashboard.NoFrames(), tab, _applied_live, past=lambda: tracker().rows(),
                             answer=_answering(tracker, tab), approve=_approving(tracker),
                             everyday=captcha.to_everyday_chrome,
                             accounts=_accounts_tab(tracker, Secrets(), captcha.to_everyday_chrome),
                             **_window_context()) as board:
        dashboard.open_window(board.url, window)
        print(f"Answers: {board.url} (no run is going; close the window or press Ctrl-C to stop)")
        try:
            while dashboard.window_open(window):
                time.sleep(1)
        except KeyboardInterrupt:
            pass


def _accounts_tab(tracker: Callable[[], object], keychain, everyday: Callable[[str], None]) -> AccountsTab:
    """The window's Accounts tab over the Tracker's Employer accounts, their passwords in the secrets file (KAN-591)."""
    return AccountsTab(lambda: tracker().employer_accounts(), keychain, rows=lambda: tracker().rows(), everyday=everyday,
                       put=lambda account: tracker().put_employer_account(account))


def _approving(tracker: Callable[[], object]) -> Callable[[str], str]:
    """Approve a Hold from the Apply window, in Apply's Tracker (KAN-544): the next check sends it."""
    def approve(application_id: str, essay: str | None = None) -> str:
        tracker().approve(application_id, essay)
        return "Approved: it is sent at the next check, within 5 minutes."
    return approve


def _back_to_window(site, window: Path) -> Callable[[int], bool] | None:
    """The Apply window (its Chrome profile `window`) back in front of Worker `worker`'s own window, after a captcha
    Lisul did there (Dashboard.come_back, KAN-855): only while that Worker's window is the front one."""
    in_front = getattr(site, "in_front", None)
    if in_front is None:
        return None
    # One try, at once after the check: a raise retried for a while came up over the app he had switched to meanwhile.
    return lambda worker: in_front(worker) and dashboard.raise_window(window, timeout=0)


def _window_context() -> dict:
    """What the Apply window links and says beyond the run: the student's Applications Tracker on WorkIt,
    and when the Daily sweep runs."""
    return {"tracker_url": f"{workit.site().web}/applications", "sweep_at": schedule.daily_sweep_at()}


def _mask_the_bank() -> None:
    """The Answer bank's answers into Apply's mask (apply.masked), for a command that prints a Trace: no file holds
    them (W11), so a process that never read the bank doesn't know them. Signed out, or WorkIt down, the Trace
    prints without them."""
    try:
        AnswerBank(WorkItSource()).load()  # its answers join masked.KNOWN as it reads them
    except workit.WorkItError:
        print("The Answer bank couldn't be read from WorkIt: its answers aren't masked in this Trace.", file=sys.stderr)


def upload() -> None:
    """`apply upload`: this checkout's own files onto WorkIt (W11), where WorkIt Auto Apply reads its profile, Story
    bank and voice, a Developer checkout's `apply app` too. WorkIt keeps only what it lacks, so a second upload
    changes nothing edited there since; the files stay, for every other command. Never Test Person's."""
    from apply import writing

    facts = _upload_profile()
    files = [key for key, value in (facts.pop("files", None) or {}).items() if value]  # paths on this Mac: never sent
    bank, voice = _upload_text(home.STORY_BANK), _upload_text(writing.VOICE)
    if not _upload_facts(facts) and not bank.strip() and not voice.strip():
        sys.exit(f"apply upload: {DEFAULT_PROFILE.name}, {home.STORY_BANK.name} and {writing.VOICE.name} in {HOME} "
                 "hold nothing to send.")
    try:
        took = workit.WorkIt().upload_profile(facts, bank, voice)
    except workit.WorkItError as error:
        sys.exit(f"apply upload: {_upload_refused(error)} Your files are unchanged.")
    print(_upload_took(took, files))


AGAIN = "then run `uv run apply upload` again."
# The file each part of the upload comes from, to name in a 422's field errors.
UPLOAD_FILES = {"profile": "applicant-profile.yaml", "story_bank": "story-bank.md", "voice": "voice.md"}
TEMPLATE = home.CODE / "applicant-profile.template.yaml"


def _upload_profile() -> dict:
    """The data folder's Applicant profile as `apply upload` sends it, or a sentence on what to fix
    (profile.ProfileError: a broken YAML file, a list, a file that isn't UTF-8, a secret)."""
    name = DEFAULT_PROFILE.name
    if not DEFAULT_PROFILE.is_file():
        sys.exit(f"apply upload: there is no {name} in {HOME} to send. Copy {TEMPLATE.name} from apply-agent/ "
                 "there and fill it in, or fill in Application Info on WorkIt's website instead.")
    try:
        facts = ApplicantProfile.load(DEFAULT_PROFILE).facts()
    except ProfileError as error:
        sys.exit(f"apply upload: {error}. Fix it, {AGAIN}")
    if facts.get("sample_data") is True:
        sys.exit(f"apply upload: {name} is Test Person's sample data, which never goes to WorkIt. Put your own "
                 f"profile there (from {TEMPLATE.name}), or delete its `sample_data: true` line if it is yours.")
    return json.loads(json.dumps(facts, default=str))  # a YAML date or time as its text: JSON holds neither


def _upload_text(path: Path) -> str:
    """A file `apply upload` sends as text, "" when there is none, or a sentence when it can't be read."""
    if not path.is_file():
        return ""
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        sys.exit(f"apply upload: {path.name} isn't UTF-8 text (byte {error.start}). Save it as UTF-8, {AGAIN}")
    except OSError as error:
        sys.exit(f"apply upload: {path.name} couldn't be read ({error.strerror}).")


def _upload_facts(facts: dict, at: str = "") -> list[str]:
    """The profile's facts WorkIt may take, by dotted key: every value but the sample flag (`upload` took the files
    out)."""
    found = []
    for key, value in facts.items():
        path = f"{at}{key}"
        if isinstance(value, dict):
            found += _upload_facts(value, f"{path}.")
        elif value not in (None, "", []) and path != "sample_data":
            found.append(path)
    return found


def _upload_fields(answer: object) -> list[str]:
    """A 422's field errors as "<file>: <what is wrong>", by the file each part of the upload comes from."""
    detail = answer.get("detail") if isinstance(answer, dict) else None
    fields = []
    for item in detail if isinstance(detail, list) else []:
        if isinstance(item, dict):
            loc = [str(part) for part in item.get("loc", []) if part != "body"]
            fields.append(f"{UPLOAD_FILES.get(loc[0], loc[0]) if loc else 'the upload'}: {item.get('msg', 'refused')}")
    return fields


def _upload_refused(error: "workit.WorkItError") -> str:
    """Why WorkIt refused an upload: a sign-in to renew, a 422's fields by the file they came from, else WorkIt's own
    words, which the error carries. One line of advice ("Run `apply login`") told every developer to sign in,
    whatever had failed (2026-11-28)."""
    if isinstance(error, workit.NotLoggedIn):
        return f"you aren't signed in to WorkIt. Run `uv run apply login`, {AGAIN}"
    if isinstance(error, (workit.LoginExpired, workit.SignInOver)):
        return f"your WorkIt sign-in has ended ({error}). Run `uv run apply login`, {AGAIN}"
    if error.status == 422 and (fields := _upload_fields(error.answer)):
        return f"WorkIt took nothing: {'; '.join(fields)}. Fix that, {AGAIN}"
    return f"WorkIt didn't take the upload ({error})."


def _upload_took(took: dict, files: list[str]) -> str:
    """What WorkIt took and what it kept its own value for, by name, the files it never takes, and WorkIt's own
    sentence on why the Story bank or the voice gave nothing. Counts alone said "took 0 profile facts" and nothing of
    why (2026-11-28)."""
    def some(n: int, thing: str) -> str:
        return f"{n} {thing}{'' if n == 1 else 's'}"

    def named(keys: list[str]) -> str:
        return f" ({', '.join(keys[:8])}{f' and {len(keys) - 8} more' if len(keys) > 8 else ''})" if keys else ""

    lines = [f"WorkIt took {some(took['facts'], 'profile fact')}{named(took.get('took') or [])}, "
             f"{some(took['answered'], 'answer')} and {some(took['samples'], 'writing sample')}"
             f"{', and your voice' if took['style_card'] else ''}: only what it lacked."]
    if kept := took.get("kept") or []:
        lines.append(f"It kept its own value for {some(len(kept), 'fact')}{named(kept)}: change those on the "
                     "website, which wins over this file.")
    if took.get("kept_answers"):
        lines.append(f"It already had an answer for {some(took['kept_answers'], 'question')}, and kept its own "
                     "(the website's Application Info lists them).")
    if files:
        lines.append(f"Not sent: {', '.join(f'files.{key}' for key in files)}, paths on this Mac. Upload your resume "
                     "and transcript on the website.")
    lines += [said for said in (took.get("samples_left_out"), took.get("style_card_left_out")) if said]
    lines.append("Your files stay as they are.")
    return "\n".join(lines)


def _answer_bank(profile: ApplicantProfile) -> AnswerBank:
    """The student's Answer bank, read from WorkIt now (W11): a Developer checkout's command needs it before it
    starts, as WorkIt Auto Apply's run does. Test Person's (sample data) is memory only and keeps no drafts."""
    if profile.get("sample_data") is True:
        return AnswerBank(drafts=False)
    bank = AnswerBank(WorkItSource())
    try:
        bank.load()
    except workit.WorkItError as error:
        sys.exit(f"The Answer bank is on WorkIt, which didn't answer ({error}). Run `uv run apply login` if you "
                 "aren't signed in, then try again.")
    try:
        bank.upload(profile.folder)  # an answer-bank.yaml from before W11, sent once: a Developer checkout's alone
    except Exception as error:  # WorkIt down or refusing: the command goes on, and the next start sends it
        print(f"Your old {OLD_FILE} didn't reach WorkIt ({type(error).__name__}): the next command sends "
              "it.", file=sys.stderr)
    atexit.register(bank.close)  # the drafts still on their way to WorkIt get a few seconds when the command ends
    return bank


def live_tracker() -> WorkItTracker:
    """Apply's Tracker, the file in the data folder, which also writes each Application's new status to the
    student's Applications Tracker on WorkIt (KAN-544). The first time, the rows of the retired Tracker
    Sheet are copied in (read only), so no run applies again to a job already applied to."""
    local = FileTracker()
    if not local.path.exists() and sheet.SHEET_ID.is_file():
        try:
            copied = sheet.copy_into(sheet.live_tracker_sheet(), local)
        except Exception as error:
            raise RuntimeError(f"the Tracker Sheet's rows could not be copied into {local.path} "
                               f"({type(error).__name__}: {error}); run again once the Sheet reads") from error
        print(f"Copied {copied} rows of the Tracker Sheet into {local.path}. Apply no longer writes the Sheet.",
              file=sys.stderr)
    return WorkItTracker(local, workit.WaitingWrites(), _resume_of)


def _resume_of(application_id: str) -> str:
    """The resume an Application's form was given, from its folder under SENT."""
    try:
        name = Path(str(ApplicantProfile.load(DEFAULT_PROFILE).get("files.resume_pdf") or "")).name
    except Exception:
        name = ""
    return sent_resume(application_id, name)


def _send_waiting_writes() -> None:
    """Before a run or rehearsal: send the writes to the Applications Tracker that waited for WorkIt."""
    writes = workit.WaitingWrites()
    waiting = len(writes.waiting())
    for problem in writes.flush():
        print(problem, file=sys.stderr)
    if waiting and (left := len(writes.waiting())):
        print(f"{left} writes still wait to go to your Applications Tracker (apply doctor lists them).",
              file=sys.stderr)


def _applied(adapters: Adapters) -> Callable[[str], str]:
    """Add the Own application a link leads to, to `adapters`' Tracker, and say how it went."""
    return lambda url: own_application.report(url, tracker=adapters.tracker, claude=adapters.claude,
                                              site=adapters.site, clock=adapters.clock)


def _applied_live(url: str) -> str:
    """An Own application pasted into the window with no run going, added to the live Tracker."""
    claude = as_applicant(live_claude(load_policies()), ApplicantProfile.load(DEFAULT_PROFILE))  # apply.private
    return own_application.report(url, tracker=live_tracker(), claude=claude, site=WorkerBrowsers(), clock=SystemClock())


def _sign_in(url: str, browsers: WorkerBrowsers) -> None:
    """Lisul signs one Worker profile in to the site of `url` by hand, in a
    Chrome window; once he presses Enter or closes it, and says he signed
    in, every other Worker profile becomes a copy of it and the site is noted
    as signed in, so Postings behind its wall fill as usual."""
    site = walls.site(url)
    lines = _Lines()
    print(f"A Chrome window opens on {url}. Sign in to {site} yourself there (Apply never types or keeps your "
          "password; decline if Chrome offers to save it). Once you're signed in, close the window or press Enter here.")
    try:
        profile = browsers.sign_in(url, lines.until_enter_or_closed)
        print(f"Did you sign in to {site}? [y/N] ", end="", flush=True)
        if (lines.next() or "").strip().lower() not in ("y", "yes"):
            print(f"Nothing copied or noted; Postings on {site} stay Handoffs.")
            return
        copied = browsers.share(profile)
    except ProfileInUse as busy:
        raise SystemExit(f"apply sign-in: {busy}")
    browsers.signed_in_to(site)
    print(f"Signed in to {site} in {profile.name}" + (f", copied to {', '.join(p.name for p in copied)}" if copied else "")
          + f". Postings on {site} now fill as usual.")


class _Lines:
    """What Lisul types in the terminal, a line at a time, read on a thread of
    its own so the sign-in window can be watched meanwhile."""

    def __init__(self):
        self._lines: queue.Queue[str | None] = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        while line := sys.stdin.readline():
            self._lines.put(line)
        self._lines.put(None)  # no more input

    def next(self) -> str | None:
        return self._lines.get()

    def until_enter_or_closed(self, context) -> None:
        """Wait until Lisul presses Enter or closes every tab of the window."""
        while self._lines.empty() and context.pages:
            try:
                context.pages[0].wait_for_timeout(250)
            except Exception:
                pass  # the tab closed as we waited
        if not self._lines.empty():
            self._lines.get()


# The checkout Apply runs from: a Repair merges into its branch and pushes to its own remote (origin).
CHECKOUT = Path(__file__).resolve().parent


def live_repairer(branch: str | None = None, push: bool = True) -> Repairer:
    """The Repairer over the live Repair requests, merging into `branch`,
    else policies.yaml's repair.branch, else the branch Apply runs from."""
    policy = load_policies().get("repair") or {}
    git = lambda *a: subprocess.run(["git", "-C", str(CHECKOUT), *a], check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()
    claude = ClaudeCLI()
    return Repairer(
        repo=Path(git("rev-parse", "--show-toplevel")), requests=RepairRequests(REPAIRS), claude=claude, usage=claude,
        notifier=desktop(), tracker=live_tracker, branch=branch or policy.get("branch") or git("branch", "--show-current"),
        policy=policy, push=push,
    )


def live_machine(profile: Path, usage: bool = False) -> doctor.Machine:
    """What `apply doctor` checks: this Mac's own setup, and with `usage` the Max plan's usage. A profile
    that doesn't load is one failed check: every other check still runs."""
    return doctor.Machine(profile=doctor.load_profile(profile), usage=ClaudeCLI() if usage else None)


def _records(profile: ApplicantProfile):
    """policies.yaml's records_remote, a git repo of the applicant's own; unset, a folder in the data folder."""
    remote = profile.policy("records_remote")
    return GitRecords(remote) if remote else FolderRecords(RECORDS)


def live_adapters(profile: ApplicantProfile, tracker=None, records=None, notifier=None, mailbox=None,
                  keychain=None, answer_bank=None, phone=None) -> Adapters:
    """The real systems a run touches, but for any adapter given. Building
    them connects to nothing (the Tracker is a file in the data folder); the
    Gmail app password is read from Keychain for the Applicant profile's
    email (unless a Mailbox is given), and so is the ntfy topic (unless a
    phone Notifier is given)."""
    site = live_site(profile.policies())  # policies.yaml: worker_mode (cdp, plain or protected)
    answering.refresh(workit.WorkIt())  # WorkIt's Question types, for the run's essays
    # policies.yaml's ask_model; every kind said as the applicant, with no private detail (apply.private)
    claude = as_applicant(live_claude(profile.policies(), ClaudeCLI()), profile)
    return Adapters(
        feed=live_feed(),
        tracker=live_tracker() if tracker is None else tracker,
        site=site,
        claude=claude,
        mailbox=live_mailbox(profile.get("identity.email")) if mailbox is None else mailbox,
        # The Max windows, off every claude -p call's rate-limit events, and with ask_model: workit also WorkIt's
        # Usage cap (ask_model.WorkItAsk.reading).
        usage=claude,
        clock=SystemClock(),
        records=_records(profile) if records is None else records,
        notifier=desktop() if notifier is None else notifier,
        phone=live_phone() if phone is None else phone,
        keychain=Secrets() if keychain is None else keychain,
        repairs=RepairRequests(REPAIRS),
        answer_bank=_answer_bank(profile) if answer_bank is None else answer_bank,
        signed_in=site.signed_in(),  # by apply sign-in
        tailored=tailored.from_workit(),  # the student's tailored resume for each Posting (KAN-547)
        everyday=captcha.to_everyday_chrome,  # a bot-blocked posting goes to the student's own Chrome (KAN-590)
        applied_before=already_applied.Check(),  # never fill a form already sent (KAN-621)
    )


if __name__ == "__main__":  # `python -m apply.cli`: how a run starts `apply repair` in the background
    main()
