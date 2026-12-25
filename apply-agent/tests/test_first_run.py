"""WorkIt Auto Apply's first run (KAN-858, W5 step 3): Chrome, Screen Recording,
then the seed, one step at a time, with fakes for each check. No window and no browser: in CI."""

import json
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from apply import build, first_run, profile
from apply.first_run import (
    CHECK,
    CHROME,
    DEVELOPER,
    EXTENSION,
    OPEN,
    READY,
    SCREEN,
    SEED,
    FirstRun,
)

CHROME_BINARY = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


class Mac:
    """What first run looks at: Chrome, Screen Recording, the seed. Each can be changed as the student acts."""

    def __init__(self):
        self.chrome, self.screen, self.asked = None, False, 0
        self.problem = SimpleNamespace(step="Developer mode")  # the seed's first unsaved step (seed_setup.Problem)

    def first_run(self, state: Path, seeding=None) -> FirstRun:
        return FirstRun(state, chrome=lambda: self.chrome, screen=lambda: self.screen, ask=self._ask,
                        problem=lambda: self.problem, seeding=seeding or (lambda out, again: True))

    def _ask(self):
        self.asked += 1


def test_each_step_comes_in_order_and_what_is_done_stays_done(tmp_path):
    """Fault: a step skipped, or the Screen Recording ask shown again at every launch."""
    mac, state = Mac(), tmp_path / "app.json"
    run = mac.first_run(state)
    assert run.step() == CHROME
    mac.chrome = CHROME_BINARY
    assert run.step() == SCREEN  # the tick settings are Settings' alone
    run.skip_screen()
    assert run.step() == SEED and mac.asked == 0
    mac.problem = None
    assert run.step() == READY
    # The next launch: Chrome and the seed are looked at again; the ask is kept.
    assert mac.first_run(state).step() == READY
    mac.chrome = None
    assert mac.first_run(state).step() == CHROME


def test_allow_asks_macos_once_and_a_granted_or_other_os_skips_the_step(tmp_path):
    """Fault: macOS asked again and again, or a student who already granted it (or isn't on a Mac) asked."""
    mac = Mac()
    run = mac.first_run(tmp_path / "app.json")
    mac.chrome = CHROME_BINARY
    run.allow_screen()
    assert mac.asked == 1 and run.step() == SEED
    for screen in (True, None):  # granted already, or not a Mac: nothing to ask
        mac.screen = screen
        other = mac.first_run(tmp_path / f"{screen}.json")
        assert other.step() == SEED


# Fault: a full disk, or a crash, as the Worker count is kept empties app.json, and a switch the student turned off is
# back on.
def test_a_change_that_cant_be_written_leaves_the_tick_settings_as_they_were(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "STUDENT", True)
    state = tmp_path / "app.json"
    first_run.set_tick("privacy", False, state)
    first_run.set_workers(3, state)
    first_run.set_workers(None, state)
    assert json.loads(state.read_text()) == {"tick": {"privacy": False}}  # Automatic keeps no count

    def full(path, *args, **kwargs):  # what write_text does on a full disk: it empties the file, then fails
        path.open("w").close()
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(Path, "write_text", full)
    with pytest.raises(OSError, match="No space left"):
        first_run.set_workers(2, state)
    assert first_run.tick_choices(state)["tick"]["privacy"] is False


# Fault: Settings' switches kept where they aren't read, one switch's change losing another's, or a switch read
# before one is chosen as another than its default. Auto-submit's wait the same, and one Settings never offers kept.
def test_the_tick_settings_keep_their_defaults_until_settings_changes_them_where_they_are_read(tmp_path, monkeypatch):
    state = tmp_path / "app.json"
    assert first_run.tick_choices(state) == {"tick": profile.load_policies()["tick"], "auto_submit": False,
                                             "auto_submit_wait": 10}
    profile.OVERRIDE.write_text("# mine\nlive_runs: true\n")
    assert first_run.set_tick("marketing", True, state)["marketing"] is True
    assert first_run.set_tick("checks", True, state)["marketing"] is True
    assert first_run.set_auto_submit(True, state) is True
    assert first_run.set_auto_submit_wait(30, state) == 30
    assert profile.OVERRIDE.read_text().startswith("# mine\nlive_runs: true\n")  # comments kept
    rules = profile.load_policies()
    assert (rules["tick"]["marketing"], rules["tick"]["checks"], rules["auto_submit"]) == (True, True, True)
    assert rules["auto_submit_wait"] == 30
    with pytest.raises(ValueError):
        first_run.set_auto_submit_wait(7, state)
    assert not state.exists()  # a Developer checkout's are its policies.yaml's
    with pytest.raises(ValueError):
        first_run.set_tick("everything", True, state)
    mine = profile.OVERRIDE.read_text()
    profile.OVERRIDE.write_text("- not a mapping\n")  # never overwritten
    with pytest.raises(ValueError):
        first_run.set_tick("marketing", False, state)
    assert profile.OVERRIDE.read_text() == "- not a mapping\n"
    profile.OVERRIDE.write_text(mine)
    monkeypatch.setattr(build, "STUDENT", True)  # the Student build reads no policies.yaml: kept in app.json
    assert first_run.tick_choices(state) == {"tick": profile.load_policies()["tick"], "auto_submit": False,
                                             "auto_submit_wait": 10}
    first_run.set_tick("texts", False, state)
    assert first_run.tick_choices(state)["tick"]["texts"] is False and "texts" not in profile.OVERRIDE.read_text()
    assert first_run.set_auto_submit_wait(15, state) == 15  # read back from app.json, the Student build's


def test_two_quick_switch_changes_in_a_checkout_both_stay(tmp_path, monkeypatch):
    """Fault: a Developer checkout's policies.yaml changed with no lock: the second change reads the file before the
    first writes it, so the first is lost (or its replace finds no .new file, and the window undoes a kept switch).
    The first change waits for the second to start, up to its timeout, which a lock makes it reach."""
    monkeypatch.setattr(build, "STUDENT", False)
    monkeypatch.setattr(profile, "OVERRIDE", tmp_path / "policies.yaml")
    first_in, second_in = threading.Event(), threading.Event()

    def first(kept):
        first_in.set()
        second_in.wait(0.5)
        kept.setdefault("tick", {})["privacy"] = False

    def second(kept):
        second_in.set()
        kept.setdefault("tick", {})["checks"] = True

    one = threading.Thread(target=first_run._choose, args=(first, None))
    one.start()
    first_in.wait(5)
    first_run._choose(second, None)
    one.join()
    kept = profile.load_policies()["tick"]
    assert (kept["privacy"], kept["checks"]) == (False, True)


def test_the_seed_runs_in_its_own_thread_and_try_again_answers_it(tmp_path):
    """Fault: the wizard's lines lost, its ask_again never answered (the setup hangs), or a stop said nothing; or the
    setup's step not reported as data (`stage`, KAN-934), so the window's chip never moves past its first mark."""
    mac, asked, answered = Mac(), threading.Event(), threading.Event()
    mac.chrome, mac.screen = CHROME_BINARY, True

    def seeding(out, again):
        out("Now: Turn on Developer mode.")
        asked.set()
        assert again() is True
        answered.set()
        return False  # stopped before a Worker said hello

    run = mac.first_run(tmp_path / "app.json", seeding)
    assert run.state()["stage"] == OPEN  # before Set Up
    run.start_seed()
    assert asked.wait(5)
    for _ in range(50):
        if run.state()["waiting"]:
            break
        threading.Event().wait(0.02)
    state = run.state()
    assert state["step"] == SEED and state["running"] and state["waiting"]
    assert state["lines"] == ["Now: Turn on Developer mode."]
    assert state["stage"] == DEVELOPER
    mac.problem = SimpleNamespace(step="Load unpacked")
    assert run.state()["stage"] == EXTENSION
    mac.problem = None  # both saved: the wizard checks one Worker
    assert run.state()["stage"] == CHECK
    run.seed_again()
    assert answered.wait(5)
    run._thread.join(5)
    assert not run.seeding() and "stopped" in run.state()["failed"]


def test_workers_on_chrome_for_testing_skip_the_seed_step(tmp_path, monkeypatch):
    """Fault: the seed demanded whatever the Workers' Chrome, so with plain_chrome: testing (whose Workers load the
    worker extension with --load-extension) the window stayed on Set Up the Worker Extension and no link ever ran."""
    from apply.first_run import seed_problem

    monkeypatch.setenv("APPLY_PROFILES", str(tmp_path / "profiles"))  # a fresh folder: no seed in it
    assert seed_problem(kind="chrome") is not None
    monkeypatch.setenv("APPLY_PLAIN_CHROME", "testing")
    assert seed_problem() is None
    run = FirstRun(tmp_path / "app.json", chrome=lambda: CHROME_BINARY, screen=lambda: True)
    assert run.step() == READY


def test_the_worker_count_stays_within_one_to_four_and_is_kept(tmp_path, monkeypatch):
    """Fault: a count past D24's one to four reaching the run, or Settings' choice lost at the next launch."""
    from apply import first_run
    from apply.first_run import MOST_WORKERS, chosen_workers, set_workers, workers

    monkeypatch.setattr(first_run, "memory", lambda: 32 * first_run.GB)
    state = tmp_path / "app.json"
    assert chosen_workers(state) is None and workers(state) == 3  # Automatic until the student picks a count
    assert MOST_WORKERS == 4 and set_workers(9, state) == 4 and set_workers(4, state) == 4
    assert set_workers(0, state) == 1
    assert workers(state) == 1 and chosen_workers(state) == 1  # the student's choice wins over 32 GB's three
    assert set_workers(None, state) == 3 and chosen_workers(state) is None  # back to Automatic


def test_the_automatic_worker_count_follows_the_memory():
    """Fault: a Mac with little memory given more Chromes than it can hold (D24), or a boundary on the wrong side."""
    from apply.first_run import GB, WORKERS, automatic_workers

    assert [automatic_workers(size * GB) for size in (4, 7, 8, 12, 16, 17, 32)] == [1, 1, 2, 2, 2, 3, 3]
    assert automatic_workers(64 * GB) == 3  # four only by the student's choice
    assert automatic_workers(int(7.8 * GB)) == 2  # an 8 GB laptop that reports a little less
    assert automatic_workers(0) == WORKERS == 2  # memory reported as nothing


def test_the_automatic_worker_count_is_two_when_the_memory_cannot_be_read(monkeypatch):
    """Fault: a computer whose memory can't be read failing the run instead of taking the default."""
    from apply import first_run

    def broken():
        raise OSError("no memory figure")

    monkeypatch.setattr(first_run.psutil, "virtual_memory", broken)
    assert first_run.memory() is None and first_run.automatic_workers() == first_run.WORKERS == 2


def test_remove_all_my_data_removes_the_secrets_file_and_its_key_and_names_a_key_it_could_not(tmp_path, monkeypatch):
    """Fault: the secrets file's key left in the keychain after Remove All My Data, or a key the keychain kept left
    unsaid (KAN-1005: the file holds every job-site password, their list and the WorkIt sign-in)."""
    from datetime import date

    from keyring.errors import KeyringLocked, PasswordDeleteError

    from apply import build
    from apply.first_run import remove_all_data
    from apply.keychain import KEY, Secrets, SecretsFile
    from apply.tracker import EmployerAccount, KeychainTracker

    class Backend:
        def __init__(self):
            self.items, self.locked = {}, False

        def get_password(self, service, username):
            return self.items.get((service, username))

        def set_password(self, service, username, password):
            self.items[(service, username)] = password

        def delete_password(self, service, username):
            if self.locked:
                raise KeyringLocked("the keychain is locked")
            if self.items.pop((service, username), None) is None:
                raise PasswordDeleteError(service)

    monkeypatch.setattr(build, "STUDENT", True)
    home = tmp_path / "WorkIt Auto Apply"
    for locked in (False, True):
        backend = Backend()
        backend.locked = locked
        file = SecretsFile(home / "secrets.bin", backend)
        Secrets(file=file).save("acme.wd1.myworkdayjobs.com", "Pass-1-word!")
        KeychainTracker(Secrets(file=file)).add_employer_account(
            EmployerAccount("Acme", "acme.wd1.myworkdayjobs.com", "t@example.com", date(2026, 11, 27)))

        said = remove_all_data(lambda: None, home, file)

        assert said.startswith("Removed.") and not home.exists()
        assert (f"still holds the item {KEY}" in said) is locked and (backend.items == {}) is not locked


def test_remove_all_my_data_sends_a_waiting_submit_first_and_names_one_workit_still_cant_take(tmp_path, monkeypatch):
    """Fault: Remove All My Data deleted a submit still waiting for WorkIt with the data folder, and said nothing: it
    never reached the Applications Tracker, and once signed in again the next Start could fill the job again."""
    from apply import build
    from apply.first_run import UNSENT, remove_all_data
    from apply.workit import QUEUE, Stage, Unreachable, WaitingWrites, Write

    class WorkIt:
        def __init__(self, up):
            self.up, self.sent = up, []

        def record_applied(self, link, company, title, resume=None, resume_ref=None, answers=None):
            if not self.up:
                raise Unreachable("api.workitjobs.ai: 503")
            self.sent.append(link)

    monkeypatch.setattr(build, "STUDENT", True)
    home, down, up = tmp_path / "WorkIt Auto Apply", WorkIt(False), WorkIt(True)
    home.mkdir()
    WaitingWrites(down, home / QUEUE.name).send(Write("app-7", "https://acme.example/7", "Acme", "Intern", Stage.APPLIED))

    said = remove_all_data(lambda: None, home, client=down)

    assert UNSENT in said and "Acme, Intern" in said and not home.exists()
    home.mkdir()
    WaitingWrites(down, home / QUEUE.name).send(Write("app-8", "https://beta.example/8", "Beta", "Intern", Stage.APPLIED))
    assert UNSENT not in remove_all_data(lambda: None, home, client=up)
    assert up.sent == ["https://beta.example/8"] and not home.exists()
