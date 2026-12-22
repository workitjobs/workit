"""A Worker never runs older worker extension code without Apply saying so (KAN-764). On 2026-11-10 a seed copied
from another profiles folder registered that folder's copy, 5 days old, and every new Worker loaded it at the same
feature level as current code. With fakes: a fake process list (psutil), Chrome preference files and a fake hello. No browser."""

import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_plain_bridge import (  # noqa: F401 (a fixture)
    ENGINE,
    bridge,
    fake_worker,
    read,
)

from apply.plain import extension, host
from apply.plain.bridge import FEATURES, OUT_OF_DATE
from apply.plain.extension import CODE_FILES, EXTENSION_DIR, EXTENSION_ID, STAMP
from apply.plain.launcher import PlainWorkers

FILES = {"engine.js": b"engine", "guards/lifted.js": b"x"}


def registered(profile: Path, folder: Path) -> Path:
    """A Chrome profile whose Load unpacked registered the worker extension from `folder`."""
    (profile / "Default").mkdir(parents=True, exist_ok=True)
    (profile / "Default" / "Preferences").write_text(json.dumps(
        {"extensions": {"settings": {EXTENSION_ID: {"path": str(folder)}}}}))
    return profile


def old_copy(folder: Path) -> Path:
    """A copy `install` made of older extension code (KAN-645's tile.js), stamped with that code's hash."""
    folder.mkdir(parents=True, exist_ok=True)
    for part in CODE_FILES:
        (shutil.copytree if (EXTENSION_DIR / part).is_dir() else shutil.copy2)(EXTENSION_DIR / part, folder / part)
    (folder / "ops" / "tile.js").write_text("// KAN-645's tile.js: no title in tile.shown\n")
    (folder / STAMP).write_text(extension.code_hash(folder) + "\n")
    return folder


@pytest.fixture
def ps(monkeypatch):
    """psutil's process list, faked: `ps.lines` are the processes it lists, each (pid, its arguments)."""

    def process_iter(attrs):
        assert attrs == ["pid", "cmdline"]
        return [SimpleNamespace(info={"pid": pid, "cmdline": arguments}) for pid, arguments in process_iter.lines]
    process_iter.lines = []
    monkeypatch.setattr(extension.psutil, "process_iter", process_iter)
    return process_iter


def chrome(pid: int, profile: Path, *more: str) -> tuple[int, list[str]]:
    return pid, ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", f"--user-data-dir={profile}",
                 "--no-first-run", *more]


def test_loaders_are_the_running_chromes_that_load_the_folder(tmp_path, ps):
    shared = old_copy(tmp_path / "default" / "worker-extension")
    other = tmp_path / "testing-copy"
    jpm = registered(tmp_path / "profiles-jpm" / "plain-1", shared)
    msft = registered(tmp_path / "profiles-msft" / "plain-1", tmp_path / "profiles-msft" / "worker-extension")
    app = registered(tmp_path / "Application Support" / "WorkIt Auto Apply" / "plain-1", shared)  # D25's folder
    ps.lines = [chrome(12302, jpm), chrome(12310, jpm, "--type=renderer"), chrome(13000, msft), chrome(13100, app),
                (14000, ["/x/Google Chrome for Testing", f"--user-data-dir={tmp_path / 't'}", f"--load-extension={other}"]),
                (15000, ["/bin/zsh", "-l"]), (16000, None)]  # None: another user's process, whose arguments are hidden

    assert extension.loaders(shared) == [12302, 13100]  # each browser process only, not its renderer
    assert extension.loaders(other) == [14000]
    assert extension.loaders(tmp_path / "nowhere") == []


def test_a_stale_copy_no_chrome_loads_is_brought_up_to_date(tmp_path, ps):
    shared = old_copy(tmp_path / "worker-extension")

    assert extension.refresh(shared, FILES)
    assert extension.code_hash(shared) == extension.code_hash(EXTENSION_DIR)
    assert not extension.refresh(shared, FILES)  # current already


def test_a_stale_copy_a_running_chrome_loads_is_never_changed_under_it(tmp_path, ps):
    shared = old_copy(tmp_path / "worker-extension")
    before = extension.code_hash(shared)
    ps.lines = [chrome(12302, registered(tmp_path / "plain-1", shared))]

    assert not extension.refresh(shared, FILES)
    assert extension.code_hash(shared) == before


def test_a_checkout_is_never_replaced(tmp_path, ps):
    checkout = old_copy(tmp_path / "wt" / "worker-extension")
    (checkout / STAMP).unlink()  # Load unpacked of a checkout: not a copy Apply made
    before = extension.code_hash(checkout)

    assert not extension.refresh(checkout, FILES)
    assert extension.code_hash(checkout) == before


@pytest.fixture
def workers(tmp_path, monkeypatch, ps):
    """A profiles folder (profiles-jpm) whose seed registered another folder's copy (the default one's), of old code."""
    monkeypatch.setattr(extension, "engine_identity", lambda engine=None: ENGINE)
    monkeypatch.setattr(extension, "generated", lambda identity=None: FILES)
    shared = old_copy(tmp_path / "default" / "worker-extension")
    profiles = tmp_path / "profiles-jpm"
    registered(profiles / "plain-seed", shared)
    return PlainWorkers(profiles, kind="chrome"), shared


def test_a_worker_about_to_start_gets_its_seeds_folder_brought_up_to_date(workers, capsys):
    plain, shared = workers

    plain.prepare(0)

    assert extension.code_hash(shared) == extension.code_hash(EXTENSION_DIR)
    assert f"Updated the worker extension in {shared.resolve()}" in capsys.readouterr().err


def test_the_seeds_folder_stays_while_another_folders_worker_loads_it(workers, tmp_path, ps):
    plain, shared = workers
    before = extension.code_hash(shared)
    ps.lines = [chrome(13000, registered(tmp_path / "profiles-msft" / "plain-1", shared))]  # a running Worker

    plain.prepare(0)

    assert extension.code_hash(shared) == before
    assert plain.bridge.other_code(0) == shared  # welcomed as out of date, with where


def test_a_worker_whose_folder_holds_other_code_is_welcomed_as_out_of_date_with_one_line(bridge, tmp_path, capsys):
    shared = old_copy(tmp_path / "worker-extension")
    bridge.code, bridge.loaded = extension.code_hash(EXTENSION_DIR), lambda worker: shared
    sock = fake_worker(bridge, worker=0, features=FEATURES)  # its feature level is current: only the code differs
    assert read(sock)["type"] == "welcome"  # never refused: the run goes on

    connection = bridge.wait_for(0, timeout=5)
    said = capsys.readouterr().err

    assert connection.stale
    assert said.count(OUT_OF_DATE) == 1 and str(shared) in said and "start Apply again" in said


def test_a_worker_whose_folder_holds_this_applys_code_is_not_out_of_date(bridge, capsys):
    bridge.code, bridge.loaded = extension.code_hash(EXTENSION_DIR), lambda worker: EXTENSION_DIR
    sock = fake_worker(bridge, worker=0, features=FEATURES)
    assert read(sock)["type"] == "welcome"

    assert not bridge.wait_for(0, timeout=5).stale and OUT_OF_DATE not in capsys.readouterr().err


def test_a_chrome_on_linux_is_found_by_a_profile_with_spaces_in_its_path(tmp_path):
    """Fault: no Student build's Chrome was ever found on Linux (Fedora and Ubuntu, 2026-12-22): its data folder, WorkIt
    Auto Apply, came in three pieces, so the extension's setup stopped after 20 s and the native host refused a Worker."""
    (tmp_path / "7").mkdir()

    def read_back(separator: str, *arguments: str) -> list[str]:
        """`arguments` from a process whose command line has this separator: psutil cuts at each one."""
        (tmp_path / "7" / "cmdline").write_text(separator.join(arguments) + "\0")
        return host.whole(separator.join(arguments).split(separator), 7, "linux", tmp_path)

    chrome = "/opt/google/chrome/chrome"
    profile = Path("/home/sam/.local/share/WorkIt Auto Apply/profiles/plain-1")
    switch, copy = f"--user-data-dir={profile}", "--load-extension=/home/sam/a  b/copy"  # two spaces in a row, too
    for more in ((), ("--no-first-run",), ("about:blank",), ("https://example.com/a",), (copy, "--no-first-run")):
        for separator in (" ", "\0"):
            assert read_back(separator, chrome, switch, *more) == [chrome, switch, *more]
        assert host.profile_of(read_back(" ", chrome, switch, *more)) == profile
    assert read_back("\0", chrome, switch, "a page") == [chrome, switch, "a page"]  # its separators are there: as it is
    assert host.whole([chrome, switch, "x"], 8, "linux", tmp_path) == [chrome, switch, "x"]  # gone meanwhile
