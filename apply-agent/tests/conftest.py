import atexit
import json
import os
import shutil
import tempfile
import threading
from pathlib import Path

import pytest
import yaml

APPLY = Path(__file__).parents[1]
FIXTURES = Path(__file__).parent / "fixtures"
# The data folder every test runs on: Apply sets its data paths when it is imported, so
# APPLY_HOME points here before that, never at ~/.config/apply. data_folder() fills it.
_REAL_PID = Path(os.environ.get("APPLY_HOME") or Path.home() / ".config" / "apply") / "app.pid"
os.environ["APPLY_HOME"] = tempfile.mkdtemp(prefix="apply-test-home-")
os.environ["APPLY_TEST_TEMP_OK"] = "1"  # that folder is temp on purpose (home.temp_state, KAN-665)
atexit.register(shutil.rmtree, os.environ["APPLY_HOME"], True)

# HTTPServer.server_bind asks socket.getfqdn for the bound host's name, a reverse lookup that
# took 35 s for 127.0.0.1 on GitHub's macOS runners, once in each test process (KAN-780). The
# tests' servers are all on loopback and nothing reads that name: skip the lookup.
import http.server
import socketserver


def _bind_without_lookup(self):
    socketserver.TCPServer.server_bind(self)
    self.server_name, self.server_port = self.server_address[:2]


http.server.HTTPServer.server_bind = _bind_without_lookup

# Before anything else can open a connection: no test reaches past loopback (KAN-662).
import network_block

network_block.install()

# No test reaches the system's keychain (macOS Keychain, Windows Credential Manager): keyring's null
# backend reads nothing and keeps nothing, so a SystemKeychain that a test gave no backend sees an empty
# keychain, and its save fails. test_keychain_contract.py opts in to the real one with APPLY_TEST_KEYCHAIN=1.
import keyring
from keyring.backends import null

keyring.set_keyring(null.Keyring())
# And every process a test starts (`apply doctor` in test_apply_home): keyring reads this as it loads. Without it, a
# Developer checkout's read moved the developer's real `apply-workit` item into a temp folder's secrets file, which
# pytest then deleted (round 2 of KAN-1005's review).
os.environ["PYTHON_KEYRING_BACKEND"] = "keyring.backends.null.Keyring"

# Every Chrome a test starts closes when the test process ends, finished or killed (chrome_reaper): each plain Worker
# (start_in_background, which every launch goes through), and any Chrome started with a profile of its own through
# subprocess (network_block's test of a Chrome command). Its profile is listed before it starts.
import subprocess

import chrome_reaper

from apply.plain import launcher as _launcher

_start_in_background = _launcher.start_in_background


def _started_and_watched(arguments, profile, log, *args, **kwargs):
    chrome_reaper.watch(profile)  # before it starts: killed while it starts, the run still leaves none
    return _start_in_background(arguments, profile, log, *args, **kwargs)


_launcher.start_in_background = _started_and_watched
_popen_init = subprocess.Popen.__init__


def _popen_watched(self, args, *rest, **kwargs):
    if isinstance(args, (list, tuple)) and args and network_block._is_chrome([str(a) for a in args]):
        for arg in map(str, args):
            if arg.startswith("--user-data-dir="):
                chrome_reaper.watch(arg.split("=", 1)[1])
    _popen_init(self, args, *rest, **kwargs)


subprocess.Popen.__init__ = _popen_watched

from fake_lever import FakeLeverServer
from fakes import FakeJobServer

from apply import (
    answering,
    browsers,
    cli,
    cover_letter,
    doctor,
    essays,
    fill_engine,
    gates,
    home,
    profile,
    workit,
)

# Never the student's own data folder: data_folder() deletes HOME before each test. Were
# Apply imported before APPLY_HOME was set above, HOME would be ~/.config/apply (it was,
# 2026-11-04, and the fixture wiped it): stop the whole run instead.
TEST_HOME = Path(os.environ["APPLY_HOME"]).resolve()
if home.HOME.resolve() != TEST_HOME or home.HOME.resolve() == Path("~/.config/apply").expanduser().resolve():
    pytest.exit(f"Apply's data folder is {home.HOME}, not the tests' own {TEST_HOME}: refusing to run, "
                "since each test deletes it. Run pytest from apply-agent/ so tests/conftest.py loads first.", 2)

from apply.fill_engine import ENGINE_DIR
from apply.model import Kind, Posting, Question

# Saved forms live in the Fill engine (the extension's submodule), which is tested on them too.
FORMS = ENGINE_DIR / "test" / "fixtures" / "forms"
ARC_FORM = FORMS / "greenhouse-arc"
ARC_URL = "https://job-boards.greenhouse.io/arcboatcompany/jobs/5442881008"
PURE_STORAGE_FORM = FORMS / "greenhouse-purestorage"
PURE_STORAGE_URL = "https://job-boards.greenhouse.io/purestorage/jobs/8249749"
SKYDIO_FORM = FORMS / "ashby-skydio"
SKYDIO_URL = "https://jobs.ashbyhq.com/skydio/79fdda46-4ff5-42c7-b208-55f2084cdb8c/application?embed=true"
POLICIES = APPLY / "policies.default.yaml"  # the default policies: they hold nothing personal
# The real Question sets saved by the application-questions research (58 forms: 30 Greenhouse,
# 18 Ashby, 10 Lever), kept in the Fill engine, whose planner is tested on them.
RESEARCH_FORMS = {f["company"]: f for f in json.loads(
    (ENGINE_DIR / "test" / "fixtures" / "planner" / "research-forms.json").read_text())}
# Each job system's field types, reduced to the planner's kinds. Ashby's Boolean
# is a Yes/No choice. Education blocks and hidden fields aren't questions.
KINDS: dict[str, Kind] = {
    "input_text": "text", "textarea": "textarea", "input_file": "file",
    "multi_value_single_select": "select", "multi_value_multi_select": "multi_select",
    "String": "text", "Email": "text", "Phone": "text", "Url": "text", "Number": "text", "Date": "text",
    "Location": "text", "LongText": "textarea", "File": "file", "ValueSelect": "select", "Boolean": "select",
    "MultiValueSelect": "multi_select",
    "text": "text", "university": "text", "file-upload": "file",
    "dropdown": "select", "select": "select", "multiple-choice": "select", "multiple-select": "multi_select",
}


def hook_command(command: str) -> list[str]:
    """The argv that runs a Claude Code hook's command as Claude Code does: in sh on macOS and Linux, in Git Bash on
    Windows, which it finds beside git (code.claude.com/docs/en/hooks, "shell"). Not cmd.exe, which shell=True
    starts there, and not the first bash on PATH, which can be WSL's."""
    if os.name == "posix":
        return ["/bin/sh", "-c", command]
    git = shutil.which("git")
    bash = next((folder / "bin" / "bash.exe" for folder in Path(git).resolve().parents
                 if (folder / "bin" / "bash.exe").is_file()), None) if git else None
    if bash is None:
        pytest.skip("no Git Bash: Claude Code on Windows runs hooks in it")
    return [str(bash), "-c", command]


def research_form(company: str) -> tuple[list[Question], Posting]:
    form = RESEARCH_FORMS[company]
    questions = []
    for i, q in enumerate(form["questions"]):
        kind = "file" if q["type"] == "std:resume" else "text" if q["type"].startswith("std:") else KINDS.get(q["type"])
        if kind:
            options = ("Yes", "No") if q["type"] == "Boolean" else tuple(q["options"])
            questions.append(Question(f"q{i}", q["label"], kind, q["required"], options))
    return questions, Posting(id=company, company=company, title=form["title"], url=form["url"])


# Saved with a location search for "Riverton"; asks a location and a date.
HARVEY_FORM = FORMS / "ashby-harvey"
HARVEY_URL = "https://jobs.ashbyhq.com/harvey/3a34578d-d42e-45bb-ac5c-0c3357e8cbb7/application"
COHERE_FORM = FORMS / "ashby-cohere"
COHERE_URL = "https://jobs.ashbyhq.com/cohere/8c035d3d-081d-4c8a-914a-72f4efaad254/application"
# Asks for text-message consent under its Phone field.
PATREON_FORM = FORMS / "ashby-patreon"
PATREON_URL = "https://jobs.ashbyhq.com/patreon/cefe07ab-ba4f-48cc-86b9-a88b1859a95c/application"
# Asks Yes or No whether he can start on one of two days.
SEMGREP_FORM = FORMS / "ashby-semgrep"
SEMGREP_URL = "https://jobs.ashbyhq.com/semgrep/8e64dc7f-e925-4361-86d5-b01ee518c987/application"
# Saved with searches for "Riverton" and "Example State University"; asks an
# Education History, pay and Yes/No questions with conditional follow-ups.
AMPLIFY_FORM = FORMS / "ashby-amplify"
AMPLIFY_URL = "https://jobs.ashbyhq.com/amplify/855d22a3-f15e-49f6-854c-29e505653efa/application?embed=true"
IMMUTA_FORM = FORMS / "lever-immuta"
IMMUTA_URL = "https://jobs.lever.co/immuta/b9b21075-74a4-4b64-8f1b-f0be1fb0b24d/apply"
RHOMBUS_FORM = FORMS / "lever-rhombus"
RHOMBUS_URL = "https://jobs.lever.co/rhombus-systems/59e7a5f3-b457-491d-af08-b629ad35e380/apply"
XCIMER_FORM = FORMS / "lever-xcimer"
XCIMER_URL = "https://jobs.lever.co/xcimer/fee9965c-8040-4614-8fd1-10bddfe3b911/apply"
SHIELD_AI_FORM = FORMS / "lever-shieldai"
SHIELD_AI_URL = "https://jobs.lever.co/shieldai/8c850c75-081d-4d09-bebf-096379a93010/apply"
HERMEUS_FORM = FORMS / "lever-hermeus"
HERMEUS_URL = "https://jobs.lever.co/hermeus/5b08e2df-c9db-4831-aece-67d89e744796/apply"
BELVEDERE_FORM = FORMS / "lever-belvedere"
BELVEDERE_URL = "https://jobs.lever.co/belvederetrading/10746b3d-1760-4573-9b63-b93f5a5e4fc0/apply"


def pytest_configure(config):
    """No test run while the Apply window is open: its held forms are a browser each, and the tests' own browsers
    beside them once slowed the computer to a halt (live, 2026-11-26). APPLY_TESTS_WITH_APP=1 runs them anyway."""
    try:
        pid = int(_REAL_PID.read_text())
        os.kill(pid, 0)
    except (OSError, ValueError):
        return
    if not os.environ.get("APPLY_TESTS_WITH_APP"):
        pytest.exit(f"WorkIt Auto Apply is open (PID {pid}): quit it before running the tests, or set "
                    "APPLY_TESTS_WITH_APP=1.", 2)


@pytest.fixture
def browser_on():
    """Starts a stand-in for a browser that has a profile open, and gives its PID for the profile's SingletonLock:
    a process whose command line names the profile, as Chrome's does. browsers.chrome_pid counts a lock's PID only
    for such a process, so a lock that names the test's own process counts as no browser (KAN-929)."""
    import sys

    started: list[subprocess.Popen] = []

    def start(profile: Path) -> int:
        started.append(subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)",
                                         f"--user-data-dir={profile}"]))
        return started[-1].pid

    yield start
    for process in started:
        process.kill()
        process.wait()


@pytest.fixture(autouse=True)
def no_network(request):
    """Fails a test that tried to reach past loopback, even if it swallowed the error, or a server's thread did.
    A test that goes live on purpose names its hosts: @pytest.mark.live_network("example.com")."""
    marked = request.node.get_closest_marker("live_network")
    if marked and not marked.args:
        pytest.fail("live_network needs the hosts this test may reach, by name.")
    network_block.begin(marked.args if marked else ())
    yield
    tried = network_block.end()
    if tried:
        pytest.fail("Reached past loopback:\n" + "\n".join(tried), pytrace=False)


# The longest wait on a helper an earlier test left running: a test's stand-in model waits 5 s at most.
HELPER_WAIT = 10


@pytest.fixture(autouse=True)
def data_folder() -> Path:
    """Each test runs on a fresh copy of the Test Person sample data in APPLY_HOME, with the
    tests' Story bank (the episodes they quote): whatever a test writes there (Traces, sent
    files, briefs, the ledger, Story bank answers) is gone by the next test."""
    if home.HOME.resolve() != TEST_HOME:  # never anything but the folder this run made
        pytest.exit(f"Refusing to delete {home.HOME}: it is not the tests' own data folder.", 2)
    # An earlier test's dropped helper (stuck.beside) runs on after its test and reads the Story bank: on Windows,
    # which deletes no open file, the rmtree below then failed the next test (test_fill_while_writing, 2026-12-24).
    for helper in [t for t in threading.enumerate() if t.name == "beside"]:
        helper.join(HELPER_WAIT)
    if home.HOME.exists():  # an error names the file: Windows deletes no file a process still holds open
        shutil.rmtree(home.HOME)
    shutil.copytree(home.SAMPLE, home.HOME)
    shutil.copy(FIXTURES / "story-bank.md", home.STORY_BANK)
    home.WORKIT = None  # a Developer command's files, unless the test makes them WorkIt Auto Apply's
    essays.TOLD.clear()  # the Essay facts' answers a test gave, kept in memory only
    # WorkIt's Question types, as a run fetches them (GET /apply-app/types), saved from the server's own copy.
    shutil.copy(FIXTURES / "question-types.json", answering.CACHE)
    answering._served.cache_clear()
    answering._patterns.cache_clear()
    gates.companies.cache_clear()  # read again from this test's briefs
    return home.HOME


@pytest.fixture(autouse=True)
def a_new_process_for_workit():
    """Each test starts as a new process does: no WorkIt access token kept from an earlier test (workit._ACCESS),
    whose fake WorkIt may have had the same port."""
    workit._ACCESS.clear()


# The checkout's engine, read once: what the Student build gets in tests as WorkIt's download.
CHECKOUT_ENGINE = fill_engine.ENGINE.read_text() if fill_engine.ENGINE.is_file() else None


@pytest.fixture(autouse=True)
def engine_as_downloaded(monkeypatch):
    """The Student build runs WorkIt's downloaded engine (KAN-836, fill_engine.source). In a test it is the
    checkout's engine, as if downloaded and checked, so no test reaches WorkIt or needs the engine key. The
    download's own tests set fill_engine._download themselves (tests/test_engine_download.py)."""
    if CHECKOUT_ENGINE is not None:
        monkeypatch.setattr(fill_engine, "_download", {"text": CHECKOUT_ENGINE})


@pytest.fixture(autouse=True)
def cover_letters_printed_as_their_text(monkeypatch):
    """A cover letter's PDF holds just its text, so a run needs no Chrome (test_cover_letter prints real ones)."""
    monkeypatch.setattr(cover_letter, "pdf", lambda text, posting, profile, path, today=None: path.write_text(text))


# Lisul's switches in the real policies.yaml (live runs, phone pushes, headed Workers) are his to
# flip; tests run with them at their defaults, so flipping one never breaks a test. worker_mode too:
# a test that needs a plain Worker sets it itself, so policies.default.yaml's protected (KAN-723)
# starts no plain Worker in a test that didn't ask for one. ask_model too: policies.default.yaml's
# [groq, gemini] (KAN-723) never sends a test's prompt to a provider; a test runs on claude, its fake.
SWITCHES = ("live_runs", "phone_push", "worker_headless", "worker_mode", "ask_model")


@pytest.fixture(autouse=True)
def switches_at_their_defaults(monkeypatch):
    load = profile.load_policies

    def without_switches(path: Path = profile.POLICIES, beside: Path | None = None) -> dict:
        rules = load(path, beside)
        if Path(path).resolve() == profile.POLICIES.resolve():
            # A test's own policies.yaml beside its profile keeps the switches it sets (live_runs: true).
            own = (yaml.safe_load(beside.read_text()) or {}) if beside is not None else {}
            for switch in SWITCHES:
                if switch in own:
                    rules[switch] = own[switch]
                else:
                    rules.pop(switch, None)
        return rules

    for module in (profile, cli, browsers, doctor):  # doctor reads the policies itself with no profile
        monkeypatch.setattr(module, "load_policies", without_switches)


@pytest.fixture
def one_pager() -> Path:
    return FIXTURES / "one-pager.pdf"


@pytest.fixture
def job_server():
    with FakeJobServer(ARC_FORM) as server:
        yield server


@pytest.fixture
def ashby_server():
    with FakeJobServer(SKYDIO_FORM) as server:
        yield server


@pytest.fixture
def lever_server():
    with FakeLeverServer(IMMUTA_FORM) as server:
        yield server
# Saved with education lists and a school search for "Example State University".
ANDURIL_FORM = FORMS / "greenhouse-anduril"
ANDURIL_URL = "https://job-boards.greenhouse.io/andurilindustries/jobs/5265158007"
COINBASE_FORM = FORMS / "greenhouse-coinbase"
COINBASE_URL = "https://job-boards.greenhouse.io/embed/job_app?for=coinbase&token=8175510"
PERRY_FORM = FORMS / "workable-perryhomes"
PERRY_URL = "https://apply.workable.com/perryhomes/j/D309E69A5B/apply"
SCOUT_FORM = FORMS / "workable-scout"
SCOUT_URL = "https://apply.workable.com/scout-clean-energy/j/7BF0CEDF9F/apply"
# Asks a date of its own: "What is your earliest available start date?"
ENFOS_FORM = FORMS / "workable-enfos"
ENFOS_URL = "https://apply.workable.com/enfos-inc/j/CA15908E0A/apply"




@pytest.fixture(autouse=True)
def _no_board_reads(monkeypatch):
    """A job with no logo source reads its job board for one (apply.company_site); in a test, that board never
    answers, unless the test gives it a page."""
    from apply import company_site

    def unreachable(url):
        raise OSError(f"no job board in tests: {url}")

    monkeypatch.setattr(company_site, "read", unreachable)
    monkeypatch.setattr(company_site, "_found", {})
    monkeypatch.setattr(company_site, "RETRY", 0)
