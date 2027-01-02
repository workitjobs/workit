"""`apply plain seed`, the guided setup (KAN-677): each detected state, from fixture preference files.

The fixtures are written as Chrome writes them (Secure Preferences, measured on Chrome for Testing): the
wizard reads them and must never change them. The live check is in the PR: Chrome and the Worker are fakes here.
"""

import json
import os
import signal
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import fake_chrome
import pytest

from apply import browsers, linux_desktop
from apply.browsers import ProfileInUse
from apply.plain import extension, launcher, seed_setup
from apply.plain.bridge import Refused
from apply.plain.seed_setup import (
    DETAILS_PAGE,
    EXTENSIONS_PAGE,
    Desk,
    Problem,
    SeedState,
    Wizard,
    first_problem,
    read_state,
)


def write_prefs(seed: Path, developer=False, path=None, scripts=False, disabled=(), name="Secure Preferences") -> None:
    extensions = {"ui": {"developer_mode": developer}, "settings": {"some-other-extension": {"path": "/elsewhere"}}}
    if path:
        extensions["settings"][extension.EXTENSION_ID] = {"path": str(path), "location": 4, "disable_reasons": list(disabled),
                                                          "user_scripts_enabled": scripts}
    (seed / "Default").mkdir(parents=True, exist_ok=True)
    (seed / "Default" / name).write_text(json.dumps({"extensions": extensions}))


FOLDER = Path("/profiles/worker-extension")


@pytest.mark.parametrize("state, step, kind", [
    (SeedState(), seed_setup.DEVELOPER, "developer"),
    (SeedState(developer=True), seed_setup.EXTENSION, "no_extension"),
    (SeedState(developer=True, path="/old/checkout"), seed_setup.EXTENSION, "wrong_folder"),
    (SeedState(developer=True, path=str(FOLDER), disabled=True), seed_setup.EXTENSION, "disabled"),
])
def test_first_problem_names_the_first_step_not_saved(state, step, kind):
    problem = first_problem(state, FOLDER)
    assert (problem.step, problem.kind) == (step, kind)


def test_first_problem_is_none_when_every_step_is_saved():
    assert first_problem(SeedState(developer=True, path=str(FOLDER)), FOLDER) is None  # no user scripts (KAN-839)


def test_each_failure_has_its_own_message():
    kinds = ("developer", "no_extension", "wrong_folder", "disabled")
    said = [seed_setup.instruction(Problem("step", kind, "/old/checkout"), FOLDER) for kind in kinds]
    assert len(set(said)) == len(kinds)
    assert "/old/checkout" in said[2] and "Remove" in said[2] and str(FOLDER) in said[2]


def test_read_state_on_a_fresh_profile_and_on_broken_files(tmp_path):
    assert read_state(tmp_path) == SeedState()
    (tmp_path / "Default").mkdir()
    (tmp_path / "Default" / "Secure Preferences").write_text("{half a file")
    (tmp_path / "Default" / "Preferences").write_text('{"extensions": {"settings": []}}')
    assert read_state(tmp_path) == SeedState()


@pytest.mark.parametrize("name", ["Secure Preferences", "Preferences"])
def test_read_state_reads_each_step_from_either_file(tmp_path, name):
    write_prefs(tmp_path, developer=True, path="/a/folder", scripts=True, disabled=[8], name=name)
    assert read_state(tmp_path) == SeedState(developer=True, path="/a/folder", disabled=True)


def test_read_state_keeps_the_path_of_a_folder_that_is_gone(tmp_path):
    write_prefs(tmp_path, developer=True, path="/gone/checkout")
    assert read_state(tmp_path).path == "/gone/checkout"
    assert extension.loaded_folder(tmp_path) is None  # doctor's view: nothing that loads


class FakeDesk:
    """Chrome and the Mac, with the user's clicks as `clicks`: one runs at each poll."""

    def __init__(self, stubborn: int = 0, on_terminate=None, clipboard: bool = True):
        self.clipboard = clipboard
        self.opened, self.copied, self.revealed, self.terminated = [], [], [], []
        self.pid, self.quitting = None, False
        self.stubborn = stubborn  # polls Chrome stays up after SIGTERM
        self.on_terminate = on_terminate

    def open_chrome(self, url):
        self.opened.append(url)
        self.pid = 4242

    def copy(self, text):
        self.copied.append(text)
        return self.clipboard

    def reveal(self, path):
        self.revealed.append(path)

    def chrome(self):
        if self.quitting and self.stubborn:
            self.stubborn -= 1
        elif self.quitting:
            self.pid, self.quitting = None, False
        return self.pid

    def terminate(self, pid):
        assert pid == self.pid
        self.terminated.append(pid)
        self.quitting = True
        if self.on_terminate:
            self.on_terminate()


class FakeWorkers:
    def __init__(self, root: Path, hellos=None):
        self.profiles, self.seed, self.copy = root, root / "plain-seed", root / "worker-extension"
        self.copy.mkdir(parents=True)
        self.hellos = list(hellos or [{"extension": "1.0"}])
        self.launched, self.stopped = [], []
        self.bridge = SimpleNamespace(stop=lambda: None)
        self.running = False

    def idle(self):
        return not self.running

    def prepare(self):
        pass

    def profile(self, worker):
        return self.profiles / f"plain-{worker + 1}"

    def launch(self, worker):
        self.launched.append(worker)
        self.profile(worker).mkdir()
        hello = self.hellos.pop(0)
        if isinstance(hello, Exception):
            raise hello
        return SimpleNamespace(connection=SimpleNamespace(hello=hello), pid=0)

    def stop(self, worker):
        self.stopped.append(worker)


class Run:
    """A wizard on fake time: each sleep runs the user's next click and moves the clock."""

    def __init__(self, tmp_path, clicks=(), desk=None, hellos=None, again=(), system="darwin"):
        self.workers = FakeWorkers(tmp_path, hellos)
        self.desk = desk or FakeDesk()
        self.said, self.now, self.clicks, self.again = [], 0.0, list(clicks), list(again)
        self.wizard = Wizard(self.workers, self.desk, out=self.said.append, ask_again=lambda: self.again.pop(0),
                             sleep=self.sleep, clock=lambda: self.now, system=system)

    def sleep(self, seconds):
        self.now += seconds
        if self.clicks:
            self.clicks.pop(0)()

    def prefs(self, **fields):
        return lambda: write_prefs(self.workers.seed, **fields)

    @property
    def text(self):
        return "\n".join(self.said)

    def done(self):
        return {"developer": True, "path": self.workers.copy}


def happy(run):
    return [run.prefs(developer=True), run.prefs(**run.done())]


def test_the_setup_goes_on_with_no_file_manager_and_names_the_folder(tmp_path):
    """Fault: Hyprland or Sway with no file manager ends the setup, or leaves the user with no folder to open."""
    run = Run(tmp_path)
    run.clicks = happy(run)

    def none_opens(path):
        raise linux_desktop.NoFileManager(f"Open it yourself: {path.parent}")

    run.desk.reveal = none_opens
    assert run.wizard.run() is True
    assert f"Open it yourself: {run.workers.copy.resolve().parent}" in run.text
    assert seed_setup.REVEALED not in run.text  # the window would offer a drag from no window (KAN-860)


def test_a_fresh_profile_reaches_a_working_worker_with_only_the_users_clicks(tmp_path):
    run = Run(tmp_path)
    run.clicks = happy(run)
    assert run.wizard.run() is True

    assert run.desk.opened == [EXTENSIONS_PAGE]  # opened for the user, nothing clicked
    # Fault: Chrome 157 opens a New Tab for a chrome:// page on its command line, and the user had nothing to paste.
    assert run.desk.copied == [EXTENSIONS_PAGE, str(run.workers.copy.resolve())]
    assert EXTENSIONS_PAGE in run.text and "address bar" in run.text
    assert run.desk.revealed == [run.workers.copy.resolve()] and seed_setup.REVEALED in run.said
    assert run.said.index(seed_setup.OPENING) < next(i for i, line in enumerate(run.said) if line.startswith(seed_setup.NOW))
    assert run.desk.terminated == [4242]
    assert run.workers.launched == [0] and run.workers.stopped == [0]
    for confirmed in ("Done: Developer mode is on.", "Done: The worker extension is registered",
                      "Done: a real Worker said hello"):
        assert confirmed in run.text
    assert run.text.index("Quitting") < run.text.index("real Worker said hello")


def test_the_wizard_never_changes_the_seeds_preference_files(tmp_path):
    run = Run(tmp_path)
    write_prefs(run.workers.seed, **run.done())
    written = run.workers.seed / "Default" / "Secure Preferences"
    before = written.read_bytes(), written.stat().st_mtime_ns
    assert run.wizard.run() is True
    assert (written.read_bytes(), written.stat().st_mtime_ns) == before
    assert [p.name for p in (run.workers.seed / "Default").iterdir()] == ["Secure Preferences"]
    assert run.desk.opened == []  # a finished seed needs no Chrome and no click


def test_no_extension_says_so_and_nudges_with_the_path_on_the_clipboard_again(tmp_path):
    run = Run(tmp_path)
    run.clicks = [run.prefs(developer=True)] + [lambda: None] * 60 + [run.prefs(developer=True, path=run.workers.copy),
                                                                       run.prefs(**run.done())]
    assert run.wizard.run() is True
    assert "No extension yet" in run.text and "Apply still doesn't see the extension" in run.text
    assert run.desk.copied.count(str(run.workers.copy.resolve())) == 2


def test_wrong_folder_names_both_folders_and_shows_the_step_again(tmp_path):
    run = Run(tmp_path)
    run.clicks = [run.prefs(developer=True, path="/old/checkout"), run.prefs(developer=True, path=run.workers.copy),
                  run.prefs(**run.done())]
    assert run.wizard.run() is True
    assert "Wrong folder" in run.text and "/old/checkout" in run.text
    assert run.desk.revealed == [run.workers.copy.resolve()]


def test_no_allow_user_scripts_step_after_load_unpacked(tmp_path):
    """The extension asks for no user scripts (KAN-839): Developer mode and Load unpacked are the setup."""
    run = Run(tmp_path)
    run.clicks = [run.prefs(developer=True, path=run.workers.copy)]  # user_scripts_enabled stays false
    assert run.wizard.run() is True
    assert "User Scripts" not in run.text and DETAILS_PAGE not in run.desk.opened


def test_a_turned_off_card_says_so(tmp_path):
    run = Run(tmp_path)
    run.clicks = [run.prefs(developer=True, path=run.workers.copy, disabled=[1]), run.prefs(**run.done())]
    assert run.wizard.run() is True
    assert "card is turned off" in run.text


def test_a_step_that_went_back_does_not_stick(tmp_path):
    run = Run(tmp_path)
    run.clicks = [run.prefs(developer=True), run.prefs(developer=False), run.prefs(**run.done())]
    assert run.wizard.run() is True
    assert "Developer mode did not stick" in run.text


def test_a_step_lost_when_chrome_quit_is_named_and_shown_again(tmp_path):
    run = Run(tmp_path)
    lost = [True]

    def lose():
        if lost:
            lost.pop()
            write_prefs(run.workers.seed, developer=True)

    run.desk.on_terminate = lose
    run.clicks = happy(run) + [lambda: None, run.prefs(developer=True, path=run.workers.copy), run.prefs(**run.done())]
    assert run.wizard.run() is True
    assert "Load unpacked did not save when Chrome quit" in run.text
    assert run.desk.opened.count(EXTENSIONS_PAGE) == 2


def test_chrome_not_quit_says_so_and_waits_and_is_never_killed(tmp_path):
    run = Run(tmp_path, desk=FakeDesk(stubborn=30))
    run.clicks = happy(run)
    assert run.wizard.run() is True
    assert "Chrome is not quit yet (PID 4242)" in run.text and "Cmd+Q" in run.text
    assert run.desk.terminated == [4242] and run.workers.launched == [0]
    assert run.text.index("not quit yet") < run.text.index("real Worker said hello")


def test_windows_is_told_its_own_file_manager_and_keys(tmp_path):
    """Fault: a Windows user was told Finder, Cmd+Shift+G, Cmd+V, Return and Cmd+Q, none of which Windows has (P8)."""
    run = Run(tmp_path, desk=FakeDesk(stubborn=30), hellos=[TimeoutError("no hello in 30 s"), {"extension": "0.1.0"}], again=[True],
              system="win32")  # Chrome slow to quit, and a first Worker with no hello: every line the wizard says
    run.clicks = happy(run)
    assert run.wizard.run() is True
    said = [run.text, *(seed_setup.instruction(Problem("step", kind), FOLDER, "win32") for kind in
                        ("developer", "no_extension", "wrong_folder"))]
    assert not [text for text in said for mac in ("Finder", "Cmd", "Return") if mac in text]
    assert "File Explorer" in said[2] and "Ctrl+L, Ctrl+V, Enter, then click Select Folder" in said[2]
    assert "choose Exit in that Chrome's three-dot menu" in run.text and "press Enter here to try again" in run.text


def test_linux_is_told_its_own_file_manager_and_keys():
    """Fault: a Linux user was told File Explorer and Select Folder, which are Windows' (L7)."""
    said = seed_setup.instruction(Problem("step", "no_extension"), FOLDER, "linux")
    assert "Drag it from your file manager onto" in said and "click Home at its left, press Ctrl+L, Ctrl+V, Enter," in said
    assert not [word for word in ("Explorer", "Select Folder", "Finder", "Cmd", "Return") if word in said]


def test_chrome_closed_too_early_opens_again_on_the_same_step(tmp_path):
    run = Run(tmp_path)

    def closed():
        run.desk.pid = None

    run.clicks = [run.prefs(developer=True), closed, run.prefs(developer=True, path=run.workers.copy),
                  run.prefs(**run.done())]
    assert run.wizard.run() is True
    assert "Chrome closed before Load unpacked was saved" in run.text
    assert run.text.count("No extension yet") == 2


def test_no_hello_is_not_done_and_the_user_can_stop(tmp_path):
    run = Run(tmp_path, hellos=[TimeoutError("no hello from plain Worker 1")], again=[False])
    write_prefs(run.workers.seed, **run.done())
    assert run.wizard.run() is False
    assert "did not say hello: no hello from plain Worker 1" in run.text
    assert "real Worker said hello" not in run.text
    assert run.desk.terminated == [4242]


def test_a_refused_hello_is_not_done(tmp_path):
    run = Run(tmp_path, hellos=[Refused("protocol 0"), {"extension": "1.0"}], again=[True])
    write_prefs(run.workers.seed, **run.done())
    assert run.wizard.run() is True
    assert "did not say hello: protocol 0" in run.text


def test_an_old_worker_profile_cannot_answer_for_the_seed(tmp_path):
    run = Run(tmp_path)
    write_prefs(run.workers.seed, **run.done())
    run.workers.profile(0).mkdir()
    assert run.wizard.run() is True
    assert run.workers.launched == [1]
    assert not run.workers.profile(1).exists()  # the check's own copy goes
    assert run.workers.profile(0).is_dir()
    assert "keep their old setup until you delete them: plain-1" in run.text


def test_a_running_worker_refuses_the_setup_before_anything_opens(tmp_path):
    run = Run(tmp_path)
    run.workers.running = True
    with pytest.raises(ProfileInUse):
        run.wizard.run()
    assert run.desk.opened == [] and not run.workers.seed.exists()


def test_ctrl_c_quits_the_seeds_chrome_so_it_saves(tmp_path):
    run = Run(tmp_path)

    def stop():
        raise KeyboardInterrupt

    run.clicks = [stop]
    assert run.wizard.run() is False
    assert run.desk.terminated == [4242] and "Stopped" in run.text


def test_chrome_that_never_opens_is_a_setup_error(tmp_path):
    run = Run(tmp_path)
    run.desk.open_chrome = lambda url: None
    with pytest.raises(seed_setup.SetupError, match="did not open the seed profile"):
        run.wizard.run()


def test_the_desk_copies_reveals_and_opens_with_no_click(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(seed_setup.pyperclip, "copy", lambda text: calls.append((["copy"], text)))
    monkeypatch.setattr(subprocess, "run", lambda argv, **kw: calls.append((argv, kw.get("input"))))
    monkeypatch.setattr(seed_setup, "start_in_background", lambda argv, *a, **kw: calls.append((argv, kw)))
    seed = tmp_path / "plain-seed"
    desk = Desk(seed, Path("/Chrome"))
    desk.copy("/a/folder")
    desk.reveal(Path("/a/folder"), "darwin")  # each OS's own way: test_each_os.py
    desk.open_chrome(EXTENSIONS_PAGE)  # each OS's start, in front: test_each_os.py
    assert calls[0] == (["copy"], "/a/folder")  # pyperclip: the clipboard on every OS
    assert calls[1] == (["open", "-R", "/a/folder"], None)
    assert calls[2][0][:2] == ["/Chrome", f"--user-data-dir={seed}"] and calls[2][0][-1] == EXTENSIONS_PAGE
    assert calls[2][1] == {"front": True}
    assert not any(a.startswith(("--remote-debugging", "--enable-automation", "--headless", "--load-extension"))
                   for a in calls[2][0])


def test_a_chrome_too_slow_to_take_the_seed_is_a_setup_error(tmp_path, monkeypatch):
    """Fault: start_in_background's TimeoutError left the desk as it was, so `apply plain seed`, which says only a
    SetupError, printed a traceback when Chrome took the seed profile late (a first launch after an update)."""
    def late(*args, **kwargs):
        raise TimeoutError("no Chrome took plain-seed within 20 s of `open`")

    monkeypatch.setattr(seed_setup, "start_in_background", late)
    with pytest.raises(seed_setup.SetupError, match="did not open the seed profile"):
        Desk(tmp_path / "plain-seed", Path("/Chrome")).open_chrome(EXTENSIONS_PAGE)


def test_the_desk_asks_the_seeds_chrome_to_quit_and_never_kills_it(tmp_path, monkeypatch):
    """Fault: a kill loses the clicks that Chrome hasn't saved yet. On Windows os.kill's SIGTERM is a kill, so the
    seed's Chrome lost Developer mode and Load unpacked there (P7): taskkill with no /F asks its windows to close."""
    asked = tmp_path / "asked"
    monkeypatch.setattr(launcher, "TASKKILL", fake_chrome.taskkill(asked))
    chrome = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        Desk(tmp_path).terminate(chrome.pid, "win32")
        assert asked.read_text() == f"/PID {chrome.pid}" and chrome.poll() is None  # asked, with no /F, not killed
        Desk(tmp_path).terminate(chrome.pid, "darwin")
        if os.name == "posix":  # on Windows every signal kills: the code says no more there
            assert chrome.wait(5) == -signal.SIGTERM
    finally:
        chrome.kill()
        chrome.wait()


def test_the_desk_does_not_trust_a_lock_whose_pid_is_another_program(tmp_path):
    """Fault: chrome_pid trusts any live PID that the lock names. A Chrome that crashed left its lock, and the
    PID went to another program: then the seed's Chrome looks open, and every Worker profile in use."""
    (tmp_path / "SingletonLock").symlink_to(f"this-mac-{os.getpid()}")  # this test's own process: not that Chrome
    assert Desk(tmp_path).chrome() is None
    assert Desk(tmp_path / "none").chrome() is None


def test_the_desk_knows_the_seeds_own_chrome(tmp_path, monkeypatch):
    seed = tmp_path / "plain-seed"
    seed.mkdir()
    (seed / "SingletonLock").symlink_to(f"this-mac-{os.getpid()}")  # a live PID
    asked = []

    def process(pid):
        asked.append(pid)
        return SimpleNamespace(cmdline=lambda: ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                                                f"--user-data-dir={seed}", "--no-first-run"])

    monkeypatch.setattr(browsers.psutil, "Process", process)  # a process's arguments, on every OS
    assert Desk(seed).chrome() == os.getpid()
    assert asked == [os.getpid()]


def test_with_no_clipboard_tool_the_guide_says_so_and_to_type(tmp_path, monkeypatch):
    """Fault: on a Linux with no wl-clipboard or xclip every step said "on your clipboard", which held nothing (L7)."""
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-1")
    run = Run(tmp_path, desk=FakeDesk(clipboard=False), hellos=[TimeoutError("no hello in 30 s"), {"extension": "0.1.0"}],
              again=[True], system="linux")
    run.clicks = [run.prefs(developer=True)] + [lambda: None] * 60 + [run.prefs(developer=True, path=run.workers.copy)]
    assert run.wizard.run() is True
    assert run.text.count("Install wl-clipboard, or type") == 1
    assert "on your clipboard" not in run.text and "Ctrl+V" not in run.text
    assert f"type {EXTENSIONS_PAGE} into" in run.text and f"type {DETAILS_PAGE} into" in run.text
    assert f"  Folder: {run.workers.copy.resolve()}" in run.text  # the window finds the folder by this line
    assert "Install xclip, or type" in seed_setup.no_clipboard({"DISPLAY": ":0"})


def test_a_clipboard_the_os_cant_reach_leaves_the_printed_path(tmp_path, monkeypatch):
    def no_clipboard(text):
        raise seed_setup.pyperclip.PyperclipException("no xclip, xsel or wl-copy")  # a bare Linux

    monkeypatch.setattr(seed_setup.pyperclip, "copy", no_clipboard)
    assert Desk(tmp_path).copy("/a/folder") is False  # no crash: the step's words print the path too


@pytest.mark.parametrize("found", ["missing", None])
def test_setup_needs_branded_chrome(tmp_path, monkeypatch, found):
    monkeypatch.setattr(seed_setup, "BRANDED", tmp_path / "no-chrome" if found else None)  # None: the finder found none
    with pytest.raises(seed_setup.SetupError, match="Google Chrome isn't installed"):
        seed_setup.run(tmp_path)
