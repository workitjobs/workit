"""WorkIt Auto Apply's first run (KAN-858, W5 step 3; section 3.1 of docs/desktop_application_auto_apply.md): what
the window checks after sign-in and before the Apply window, one step at a time, in this order.

1. Google Chrome (D21): the Chrome finder's. Missing, the window links its download and looks again.
2. Screen Recording, on a Mac only: asked once. Without it, a form's live view in the window (Fix here) is about two
   frames a second (W2), so the student may skip it.
3. The seed: `apply plain seed`'s guided setup (apply.plain.seed_setup.Wizard), its words in the window, until a
   real Worker says hello. It stays the way in until a Chrome Web Store copy can be used (W6). Only Workers on Google
   Chrome need it (plain_chrome: chrome, the default): Chrome for Testing (plain_chrome: testing) loads the worker
   extension itself, so the step is skipped.

Chrome and the seed are looked at again at each launch; the Screen Recording ask is kept as done in the data folder
(STATE), with Settings' Worker count (`workers`). The terms are no step here: signing in agrees to them
(app_window.sign_in_page). Nor are the tick settings and Auto-submit (apply.tick_settings): they keep
policies.default.yaml's defaults until Settings changes them.

`remove_all_data` is Settings' Remove All My Data (D25), in the Student build only: with the data folder, it removes
the secrets file's key from the keychain.
"""

import json
import shutil
import sys
import threading
from collections.abc import Callable
from pathlib import Path

import psutil

from apply import build, chrome_finder, tick_settings
from apply.home import CODE, HOME
from apply.keychain import KEY, SECRETS, SecretsFile
from apply.workit import QUEUE, Stage, WaitingWrites, waiting_writes

STATE = tick_settings.STATE
EULA = CODE / "legal" / "EULA.txt"
# The third-party notices: W8 puts them in the app's bundle; a checkout makes them with scripts/third_party_notices.py.
NOTICES = CODE / "dist" / "THIRD-PARTY-NOTICES.txt"
CHROME_DOWNLOAD = "https://www.google.com/chrome/"
# Workers at once (D24): one to four (four since 2026-11-26). Until the student picks a count in Settings, the count
# follows the computer's memory (automatic_workers), at most AUTOMATIC_MOST; WORKERS is the count when the memory
# can't be read. Four is the student's own choice only.
WORKERS, AUTOMATIC_MOST, MOST_WORKERS = 2, 3, 4
GB = 2**30
CHROME, SCREEN, SEED, READY = "chrome", "screen", "seed", "ready"
# The seed's setup, as the window draws it (FirstRun.stage).
OPEN, DEVELOPER, EXTENSION, CHECK = "open", "developer", "extension", "check"


def _kept(state: Path) -> dict:
    try:
        kept = json.loads(state.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return kept if isinstance(kept, dict) else {}


_writing = threading.Lock()  # one change of app.json at a time: the window's calls each come in a thread of their own


def _keep(state: Path, change: Callable[[dict], None] | None = None, **values: object) -> None:
    """`values` over what `state` keeps (None: no longer kept), then `change` made to it, written whole or not at all:
    a file emptied by a full disk would turn a student's tick setting that was off back to its default."""
    with _writing:
        kept = {key: value for key, value in (_kept(state) | values).items() if value is not None}
        if change:
            change(kept)
        state.parent.mkdir(parents=True, exist_ok=True)
        part = state.with_name(state.name + ".new")
        part.write_text(json.dumps(kept, indent=1) + "\n", encoding="utf-8")
        part.replace(state)


def memory() -> int | None:
    """The computer's total memory in bytes, or None when it can't be read."""
    try:
        return int(psutil.virtual_memory().total) or None
    except Exception:  # any failure falls back to WORKERS
        return None


def automatic_workers(total: int | None = None) -> int:
    """The Worker count for this computer's memory (D24): under 8 GB one, 8 to 16 GB two, over 16 GB three.
    The memory is rounded to whole GB first, as a laptop sold with 8 GB can report a little less."""
    total = memory() if total is None else total
    if not total:
        return WORKERS
    size = round(total / GB)
    return 1 if size < 8 else 2 if size <= 16 else AUTOMATIC_MOST


def chosen_workers(state: Path | None = None) -> int | None:
    """The Worker count the student set in Settings, within one to MOST_WORKERS, or None for Automatic."""
    try:
        count = int(_kept(state or STATE)["workers"])
    except (KeyError, TypeError, ValueError):
        return None
    return min(max(count, 1), MOST_WORKERS)


def workers(state: Path | None = None) -> int:
    """The Worker count a run uses: the student's choice in Settings, else the automatic count."""
    chosen = chosen_workers(state)
    return automatic_workers() if chosen is None else chosen


def set_workers(count: int | None, state: Path | None = None) -> int:
    """Keep Settings' Worker count; None goes back to Automatic."""
    _keep(state or STATE, workers=None if count is None else min(max(int(count), 1), MOST_WORKERS))
    return workers(state)


def best_model(state: Path | None = None) -> bool:
    """Whether a Developer checkout's large calls run on the Best model (GLOSSARY): on unless Settings turned it off."""
    return _kept(state or STATE).get("best_model", True) is not False


def set_best_model(on: bool, state: Path | None = None) -> bool:
    _keep(state or STATE, best_model=bool(on))
    return best_model(state)


def tick_choices(state: Path | None = None) -> dict:
    """The tick settings and Auto-submit in use (apply.tick_settings): {tick: {category: on}, auto_submit: on,
    auto_submit_wait: minutes}."""
    import yaml

    from apply import profile

    defaults = yaml.safe_load(profile.POLICIES.read_text(encoding="utf-8")) or {}
    chosen = tick_settings.resolve(defaults, {} if build.STUDENT else _own_policies(), state or STATE)
    return {"tick": chosen[tick_settings.TICK], "auto_submit": chosen.get(tick_settings.AUTO_SUBMIT) is True,
            "auto_submit_wait": tick_settings.minutes(chosen.get(tick_settings.AUTO_SUBMIT_WAIT))}


def set_tick(name: str, on: bool, state: Path | None = None) -> dict:
    """Keep one category's switch (apply.tick_settings) where policies are read, and return the tick settings in use."""
    if name not in tick_settings.NAMES:
        raise ValueError(f"no tick setting {name!r}: {', '.join(tick_settings.NAMES)}")
    _choose(lambda kept: kept.update({tick_settings.TICK: {**(kept.get(tick_settings.TICK) or {}), name: bool(on)}}),
            state)
    return tick_choices(state)[tick_settings.TICK]


def set_auto_submit(on: bool, state: Path | None = None) -> bool:
    """Keep Auto-submit's switch (apply.auto_submit) where policies are read, and return it as it is now in use."""
    _choose(lambda kept: kept.update({tick_settings.AUTO_SUBMIT: bool(on)}), state)
    return tick_choices(state)[tick_settings.AUTO_SUBMIT]


def set_auto_submit_wait(minutes: int, state: Path | None = None) -> int:
    """Keep how many minutes Auto-submit waits (apply.auto_submit.wait_s) where policies are read, and return the wait
    now in use. Only a wait Settings offers (tick_settings.WAITS)."""
    if minutes not in tick_settings.WAITS:
        raise ValueError(f"Auto-submit can wait {', '.join(map(str, tick_settings.WAITS))} minutes, not {minutes}.")
    _choose(lambda kept: kept.update({tick_settings.AUTO_SUBMIT_WAIT: int(minutes)}), state)
    return tick_choices(state)[tick_settings.AUTO_SUBMIT_WAIT]


def _choose(change: Callable[[dict], None], state: Path | None) -> None:
    """Make `change` where policies are read: the Student build's app.json, or a Developer checkout's policies.yaml
    (round trip, its comments kept), whose own keys win over app.json's."""
    if build.STUDENT:
        _keep(state or STATE, change)
        return
    import io

    from apply import profile

    y = profile._yaml()
    with _writing:  # two quick switch changes: each reads what the other wrote, and neither loses its .new file
        try:
            kept = (y.load(profile.OVERRIDE.read_text(encoding="utf-8")) if profile.OVERRIDE.is_file() else None) or {}
        except Exception as e:  # ruamel's errors share no base class
            raise ValueError(f"{profile.OVERRIDE} isn't YAML Apply can read: {e}") from e
        if not isinstance(kept, dict):  # a ValueError, as every refusal the window's Settings shows (app_window.Bridge)
            raise ValueError(f"{profile.OVERRIDE} isn't a mapping of policies")  # noqa: TRY004
        change(kept)
        out = io.StringIO()
        y.dump(kept, out)
        profile.OVERRIDE.parent.mkdir(parents=True, exist_ok=True)
        written = profile.OVERRIDE.with_name(profile.OVERRIDE.name + ".new")
        written.write_text(out.getvalue(), encoding="utf-8")
        written.replace(profile.OVERRIDE)  # whole or not at all: a Worker never reads half a file


def _own_policies() -> dict:
    import yaml

    from apply import profile

    try:
        return (yaml.safe_load(profile.OVERRIDE.read_text(encoding="utf-8")) or {}) if profile.OVERRIDE.is_file() else {}
    except (OSError, yaml.YAMLError):
        return {}


# What Remove All My Data says of a submit that never reached WorkIt: the window stays open on it (apply.app_window).
UNSENT = "These applications you submitted never reached your Applications Tracker"


def remove_all_data(forget: Callable[[], None], home: Path = HOME, secrets: SecretsFile | None = None,
                    client=None) -> str:
    """Settings' Remove All My Data (D25): the app's login (`forget`: its session ends at WorkIt), the secrets file and
    its key in the keychain (KAN-1005: the WorkIt sign-in, each job-site account's password and their list, the
    password chosen for new accounts), and its whole data folder, which holds the Worker profiles, the seed, any open
    form's working files and the writes waiting for WorkIt. Those are sent first, while the student is signed in
    (`client`); a submit WorkIt still can't take is named, since nothing else would remember it was sent.
    Only the Student build, whose data folder is its own (home.APP_FOLDER): a Developer checkout's is the developer's."""
    if not build.STUDENT:
        return f"Only WorkIt Auto Apply removes its data. This checkout's data folder is yours: {home}"
    unsent = _send_waiting(home / QUEUE.name, client)
    forget()
    try:
        (secrets or SecretsFile(home / SECRETS.name)).remove()
        stay = ""
    except RuntimeError:  # a locked keychain, access denied: the file goes with the folder, so the key opens nothing
        stay = f" Your computer's keychain still holds the item {KEY}, which opens nothing now: you may delete it."
    shutil.rmtree(home, ignore_errors=True)
    if unsent:
        return (f"Removed.{stay} {UNSENT}: {'; '.join(unsent)}. Mark each one applied on WorkIt, then quit WorkIt "
                "Auto Apply. Your WorkIt account stays.")
    return f"Removed.{stay} WorkIt Auto Apply closes now; your WorkIt account stays."


def _send_waiting(queue: Path, client=None) -> list[str]:
    """The writes waiting for WorkIt, sent before the queue goes with the data folder: each submit WorkIt still
    couldn't take, as "Company, Role"."""
    try:
        if not waiting_writes(queue):
            return []
    except Exception:
        return ["any (the queue of writes for WorkIt would not read)"]
    try:
        WaitingWrites(client, queue).flush()
    except Exception:  # WorkIt down, or signed out: what still waits is said below
        pass
    try:
        return [f"{w.company}, {w.title}" for w in waiting_writes(queue) if w.stage == Stage.APPLIED]
    except Exception:
        return ["any (the queue of writes for WorkIt would not read)"]


def screen_allowed() -> bool | None:
    """Whether macOS lets this app record the screen, only looking; None off a Mac, where nothing asks."""
    if sys.platform != "darwin":
        return None
    import Quartz  # pyobjc, which pywebview brings on a Mac

    return bool(Quartz.CGPreflightScreenCaptureAccess())


def ask_screen() -> None:
    """macOS's own Screen Recording question, once; after that, System Settings holds the switch."""
    import Quartz

    Quartz.CGRequestScreenCaptureAccess()


def seed_problem(kind: str | None = None) -> object | None:
    """The seed's first step that isn't saved yet (seed_setup.Problem), or None when it is set up. `kind` is the
    Workers' Chrome (default: launcher.chrome_kind()); only Google Chrome's Workers start from the seed, so with
    Chrome for Testing, which loads the worker extension itself, nothing is missing."""
    from apply.plain import seed_setup
    from apply.plain.launcher import PlainWorkers, chrome_kind

    if (kind or chrome_kind()) != "chrome":
        return None
    workers = PlainWorkers(kind="chrome")
    return seed_setup.first_problem(seed_setup.read_state(workers.seed), workers.copy)


def seed(out: Callable[[str], None], ask_again: Callable[[], bool]) -> bool:
    """`apply plain seed`'s wizard, saying each line through `out`. True once a real Worker said hello."""
    from apply.plain import seed_setup
    from apply.plain.launcher import PlainWorkers

    return seed_setup.Wizard(PlainWorkers(kind="chrome"), out=out, ask_again=ask_again).run()


class FirstRun:
    """The first run's steps and what the window's buttons do to them. Each check is a callable, so tests give
    fakes: `chrome` finds Chrome, `screen` and `ask_screen` look at and ask for Screen Recording, `problem` is the
    seed's first unsaved step, and `seeding(out, ask_again)` runs the seed's wizard."""

    def __init__(self, state: Path = STATE, chrome: Callable[[], Path | None] = chrome_finder.find,
                 screen: Callable[[], bool | None] = screen_allowed, ask: Callable[[], None] = ask_screen,
                 problem: Callable[[], object | None] = seed_problem,
                 seeding: Callable[[Callable[[str], None], Callable[[], bool]], bool] = seed):
        self._state, self._chrome, self._screen, self._ask = state, chrome, screen, ask
        self._problem, self._seeding = problem, seeding
        self._said: list[str] = []  # the seed's wizard's lines, for the window
        self._thread: threading.Thread | None = None
        self._again = threading.Event()  # the window's Try Again, for the wizard's ask_again
        self._waiting = False  # the wizard waits on Try Again
        self._failed = ""  # why the last seed setup stopped

    def step(self) -> str:
        """The first step not done: CHROME, SCREEN, SEED, or READY."""
        if self._chrome() is None:
            return CHROME
        if self._screen() is False and not self._kept().get("screen_asked"):
            return SCREEN
        if self.seeding() or self._problem() is not None:
            return SEED
        return READY

    def state(self) -> dict:
        """The step, and the seed's setup as the window shows it: its wizard's lines, and `stage`, the setup's step
        as data, for the window's picture of it (KAN-934)."""
        step = self.step()
        return {"step": step, "stage": self.stage() if step == SEED else "", "lines": list(self._said),
                "running": self.seeding(), "waiting": self._waiting, "failed": self._failed}

    def stage(self) -> str:
        """Where the seed's setup is: OPEN before it runs (Chrome opens on its own profile once the student presses
        Set Up), then the first unsaved step the seed's preference files show, DEVELOPER or EXTENSION, then CHECK
        once both are saved and the wizard starts one real Worker to see it say hello."""
        if not self.seeding():
            return OPEN
        problem = self._problem()
        if problem is None:
            return CHECK
        from apply.plain import seed_setup

        return DEVELOPER if getattr(problem, "step", "") == seed_setup.DEVELOPER else EXTENSION

    def allow_screen(self) -> None:
        self._ask()
        self._keep(screen_asked=True)

    def skip_screen(self) -> None:
        self._keep(screen_asked=True)

    def seeding(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start_seed(self) -> None:
        """Run the seed's wizard in its own thread, once at a time."""
        if self.seeding():
            return
        self._said.clear()
        self._failed = ""
        self._thread = threading.Thread(target=self._seed, daemon=True)
        self._thread.start()

    def seed_again(self) -> None:
        """The window's Try Again, after the wizard said what to check."""
        self._again.set()

    def _seed(self) -> None:
        try:
            if not self._seeding(self._said.append, self._ask_again):
                self._failed = "The setup stopped before a Worker said hello. Press Set Up to start again."
        except Exception as error:  # a Chrome that wouldn't start, a profile in use: say it, and let the student retry
            self._failed = f"The setup stopped: {error}"

    def _ask_again(self) -> bool:
        self._waiting = True
        self._again.wait()
        self._again.clear()
        self._waiting = False
        return True

    def _kept(self) -> dict:
        return _kept(self._state)

    def _keep(self, **values: object) -> None:
        _keep(self._state, **values)
