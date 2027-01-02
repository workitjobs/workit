"""Never stuck with no way on (KAN-594). While a rehearsal fills, its tile
says what Apply is doing, and offers Resume whenever Apply is stuck or waits:

- Apply waits on Claude (planning answers, researching the company), in a
  step of the fill that can stop that wait (`stoppable`);
- the open page shows a job system's field error (`FIELD_ERROR`, read by the
  window's own connection to the page, so it is seen while the Worker waits);
- no fill progress for STUCK_AFTER seconds.

Resume there stops the wait (`Stopped`: a `claude -p` call is killed), keeps
what Lisul put on the page as his answers (the Filler's `resumed`,
`_Planned.keep`), and goes on from the page as he left it. Questions Claude
had not answered yet are his: they are left as he filled them, or blank and
listed. It never submits and never asks for a new code.

The Worker reports through this module, on its own thread: `watching` (the
rehearsal), `doing` (the tile's line), `waiting` (a Claude call) and
`pressed` (Lisul's press, given once). Outside `watching`, each does nothing.

While WorkIt writes a form's essays and short questions (`writing`, KAN-1055),
each is a row in the student's window with its stage and Write It Myself. A
question the student takes (`yours`) is left out of each later call, and a
call out whose every question is theirs is hung up (`Yours`).

What the form's thread watches is in ContextVars, not the thread's own, so
work it hands to a helper thread (`beside`, KAN-1055: its essays, written
while its other fields fill) sees the same watch, trace and counts: a Stop
reaches it, and what it does and spends is the form's. Each context keeps its
own stoppable depth and model call (`asking`): a helper's wait is never one
that Resume stops, and Write It Myself hangs up only the call that carries
the student's questions. A form in steps asks `written` before it leaves
each step, so the step waits there for what the helper writes for it.
"""

import contextvars
import queue
import sys
import threading
import time
import traceback
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping
from contextlib import contextmanager
from typing import Any

from apply import trace, usage

# Seconds with no fill progress before the tile offers Resume. A Filler's
# longest single wait is 30 s (Playwright's default timeout, Workday's
# TIMEOUT for a page to answer), so a fill that passes 45 s with no new step,
# plan or answer is retrying or waiting on something that will not come.
STUCK_AFTER = 45.0
WAITING = "Apply is waiting on Claude. Fixed the page yourself? Resume stops the wait and goes on from the page"
NO_PROGRESS = "No progress for {:.0f} s. Fix the page if it needs it, then press Resume: Apply goes on from it"
FIELD = "The page shows an error: '{}'. Fix it on the page, then press Resume: Apply goes on from it"
# What the history says of a Resume pressed while Apply was filling.
RESUMED = "Resumed: you pressed Resume while Apply was {}; Apply went on from the page as you left it"

# The first field error the page shows, as its words; "" for none. Each job system's error shapes, as data:
# Workday's (errorHeading, errorBanner, errorMessage, inputAlert), a field's aria-errormessage or
# aria-describedby text once it is marked invalid, role=alert, and any element whose class says error
# (Greenhouse's helper-text--error, Lever's and Ashby's error messages). Apply's own notes (id apply-*)
# and anything that holds a form control (a whole section, not its message) are not errors.
FIELD_ERROR = r"""() => {
  const said = (e) => (e && e.innerText || '').replace(/\s+/g, ' ').trim();
  const shown = (e) => { const box = e.getBoundingClientRect(), style = getComputedStyle(e);
    return box.width > 0 && box.height > 0 && style.visibility !== 'hidden' && style.display !== 'none'; };
  const ok = (e) => e && !e.closest('[id^="apply-"]') && shown(e) && !e.querySelector('input, select, textarea')
    && said(e) && said(e).length <= 300;
  const WORKDAY = '[data-automation-id=errorHeading], [data-automation-id=errorBanner], '
    + '[data-automation-id=errorMessage], [data-automation-id=inputAlert]';
  for (const e of document.querySelectorAll(WORKDAY)) if (ok(e)) return said(e);
  for (const field of document.querySelectorAll('[aria-invalid=true]')) {
    const ids = (field.getAttribute('aria-errormessage') || field.getAttribute('aria-describedby') || '').split(/\s+/);
    for (const id of ids) { const e = id && document.getElementById(id); if (ok(e)) return said(e); }
  }
  for (const e of document.querySelectorAll('[role=alert], [class*=error i]')) if (ok(e)) return said(e);
  return '';
}"""
CUT = 160  # characters of the error the tile says
LOOK_S = 5.0  # how often a stall is looked for, to note it in the trace once (KAN-626)
STEP = 1.0  # seconds between looks for the student's Stop while a WorkIt call answers or a retry waits (KAN-988)
FRAMES = 10  # the innermost frames of a stalled thread's stack that the trace keeps


class Stopped(Exception):
    """Lisul pressed Resume while Apply waited: the wait stops, and the fill goes on from the page."""


class LetGo(BaseException):
    """The student stopped this one application while it filled (Dashboard.let_go): the fill ends here, nothing sent.
    Not an Exception: a step's own recovery never takes it for a field that failed, and goes on."""


class Yours(Exception):
    """The student took every question of the model call out to write themselves (Write It Myself, KAN-1055): the
    call is hung up, and no answer to it comes. Only inside `asking`, whose caller takes it."""


class Dropped(BaseException):
    """The form no longer wants a helper's answer (`beside`): the helper's work ends at its next look, and a WorkIt
    call it has out is hung up. Not an Exception, as LetGo, so none of its steps takes it for a failure and goes on."""


class _Watch:
    def __init__(self, board, worker: int, on_resume: Callable[[str], None]):
        self.board, self.worker, self.on_resume = board, worker, on_resume
        self.doing = ""
        self.at = time.time()  # the fill's last progress
        self.waiting = False  # on Claude, in a stoppable step: no stall
        self.rows: dict[str, dict] = {}  # each question WorkIt writes now, by name: its row in the window (`writing`)
        self.ai: dict[object, str] = {}  # each call to WorkIt's AI that is waited for, and why (`ai_waits`)
        self.showing = threading.Lock()  # a helper's rows reach the tile, or a drop clears them: never both at once


_WATCH: contextvars.ContextVar["_Watch | None"] = contextvars.ContextVar("watch", default=None)  # while `watching`
_STOPPABLE = contextvars.ContextVar("stoppable", default=0)  # how deep in steps of the fill that can stop a wait
_ASKING: contextvars.ContextVar[frozenset[str]] = contextvars.ContextVar("asking", default=frozenset())  # its call's
_DROPPED: contextvars.ContextVar["threading.Event | None"] = contextvars.ContextVar("dropped", default=None)  # beside's
_STEP: contextvars.ContextVar["Callable[[Collection[str]], dict | None] | None"] = contextvars.ContextVar(
    "step", default=None)  # while `by_step`, on the form's thread


def _watch() -> "_Watch | None":
    return _WATCH.get()


@contextmanager
def watching(board, worker: int, on_resume: Callable[[str], None] = lambda doing: None) -> Iterator[None]:
    """This thread fills Worker `worker`'s rehearsed form, shown on `board`.
    `on_resume(doing)` hears each Resume pressed while it filled, with what Apply was doing."""
    watch = _Watch(board, worker, on_resume)
    token = _WATCH.set(watch)
    done = threading.Event()
    noting = threading.Thread(target=_note_stalls, args=(watch, threading.get_ident(), trace.here(), done), daemon=True)
    noting.start()
    try:
        yield
    finally:
        done.set()
        _WATCH.reset(token)


def _note_stalls(watch: _Watch, thread: int, traced: "trace.Trace | None", done: threading.Event) -> None:
    """Note each stall of `watch`'s fill in its trace, once: what it was doing, and its thread's stack. A stall
    that the tile shows as "No progress" had left nothing to read afterwards (Applied Materials, 2026-11-04)."""
    noted = None
    while traced and not done.wait(LOOK_S):
        at = watch.at
        if watch.waiting or at == noted or time.time() - at <= STUCK_AFTER:
            continue
        noted = at
        frame = sys._current_frames().get(thread)
        stack = "".join(reversed(traceback.format_stack(frame)[-FRAMES:])) if frame else ""  # innermost first: kept if cut
        trace.to(traced, "stuck", doing=watch.doing, seconds=round(time.time() - at), stack=stack)


def check() -> None:
    """End the fill here (LetGo) once the student stopped it: asked before each step of a fill and each AI call, so a
    stopped one presses, types and asks nothing more. A press under way is never cut short; a WorkIt model call
    under way is hung up (`call`). On a helper the form dropped (`beside`), end its work (Dropped)."""
    watch = _watch()
    if watch and getattr(watch.board, "letting_go", lambda worker: False)(watch.worker):
        raise LetGo
    if _dropped():
        raise Dropped


def _look() -> None:
    """`check`, and Yours once the student took every question of this context's call (`asking`): what a wait on a
    model looks for each STEP."""
    check()
    if (asked := _ASKING.get()) and asked <= yours():
        raise Yours


def call(work: Callable[[], Any], hang_up: Callable[[], None] = lambda: None) -> Any:
    """`work()`'s answer, run on a helper thread while this thread looks for the student's Stop every STEP (KAN-988).
    A Stop ends the fill at once (LetGo) and frees its slot, and `hang_up` closes the call's connection, so WorkIt
    asks no more models; so does anything else that ends the wait (Ctrl-C in a terminal's rehearsal), and the
    student taking every question the call asks to write themselves (Yours, KAN-1055). Whatever
    reaches the helper after that is dropped. Only the call moves: `check` and the
    caller's own counts read the caller's context. A daemon thread, never a pool's: a pool joins its threads as the
    app quits, so a dropped call would hold the quit for up to its timeout."""
    out: queue.SimpleQueue[tuple[bool, Any]] = queue.SimpleQueue()

    def run() -> None:
        try:
            out.put((True, work()))
        except BaseException as error:  # raised again on the caller's thread, as if it called `work` itself
            out.put((False, error))

    threading.Thread(target=run, daemon=True, name="workit-call").start()
    try:
        while True:
            try:
                done, answer = out.get(timeout=STEP)
                break
            except queue.Empty:
                _look()
    except BaseException:  # no one will read the answer
        hang_up()
        raise
    if not done:
        raise answer  # the BaseException `work` raised
    return answer


def sleep(seconds: float) -> None:
    """time.sleep, ended at once by the student's Stop (LetGo): a wait before a WorkIt call is tried again, so a
    stopped form never waits out its 5, 20 and 60 seconds (KAN-988). Write It Myself on every question the call asks
    ends it too (Yours): the call is never tried again."""
    end = time.monotonic() + seconds
    _look()
    while (left := end - time.monotonic()) > 0:
        time.sleep(min(STEP, left))
        _look()


def doing(what: str) -> None:
    """Say on the tile what Apply is doing now; it counts as progress."""
    check()
    if watch := _watch():
        watch.doing, watch.at = what, time.time()
        watch.board.update(watch.worker, doing=what, progress_at=watch.at)
        trace.event("doing", what=what)


def progress() -> None:
    """The fill moved on (a step, an answer), with no new words for the tile."""
    if watch := _watch():
        watch.at = time.time()
        watch.board.update(watch.worker, progress_at=watch.at)


@contextmanager
def stoppable() -> Iterator[None]:
    """A step of the fill that goes on from the page when Resume stops it (it catches Stopped)."""
    token = _STOPPABLE.set(_STOPPABLE.get() + 1)
    try:
        yield
    finally:
        _STOPPABLE.reset(token)


@contextmanager
def waiting() -> Iterator[None]:
    """Apply waits on Claude: inside a `stoppable` step, the tile offers Resume until the call ends."""
    check()
    watch = _watch()
    if not watch or not _STOPPABLE.get():
        yield
        return
    watch.waiting, watch.at = True, time.time()
    watch.board.update(watch.worker, waiting=True, progress_at=watch.at)
    try:
        yield
    finally:
        watch.waiting, watch.at = False, time.time()
        watch.board.update(watch.worker, waiting=False, progress_at=watch.at)


@contextmanager
def ai_waits() -> Iterator[Callable[[str], None]]:
    """A call to WorkIt's AI, which gives what says why it is waited for: "busy" (every model is) or "unreachable".
    The tile's `ai_wait` says so till the call ends, by an answer, a failure or a Stop: a minute and more of waits
    showed only "Filling" (KAN-860). Each call says its own, so a helper's that ends never hides the form's (`beside`)."""
    watch, mine = _watch(), object()

    def say(why: str) -> None:
        if not watch:
            return
        with watch.showing:
            if why and not _dropped():
                watch.ai[mine] = why
            elif watch.ai.pop(mine, None) is None:
                return  # it never waited: nothing to take back
            if not _dropped():  # a dropped helper's tile may show the Worker's next form by now
                watch.board.update(watch.worker, ai_wait=next(iter(watch.ai.values()), ""))

    try:
        yield say
    finally:
        say("")


def presses() -> Callable[[], bool] | None:
    """Whether Lisul pressed Resume, for a wait on another thread (claude_cli's,
    which stops its `claude -p`); None outside a `stoppable` step."""
    watch = _watch()
    if not watch or not _STOPPABLE.get():
        return None
    return lambda: bool(watch.board.resumed(watch.worker))


def pressed() -> bool:
    """Whether Lisul pressed Resume (each press is given once), inside a `stoppable` step."""
    check = presses()
    return bool(check and check())


def resumed() -> None:
    """A Resume pressed while filling was taken: the rehearsal's history says so."""
    if watch := _watch():
        watch.on_resume(watch.doing)


def yours() -> frozenset[str]:
    """The names of the questions the student took to write themselves on this form (Write It Myself, KAN-1055),
    read from the board each time; none outside `watching`, or on a board of an older shape."""
    watch = _watch()
    return frozenset(getattr(watch.board, "yours", lambda worker: ())(watch.worker)) if watch else frozenset()


@contextmanager
def writing(questions: Iterable) -> Iterator[None]:
    """WorkIt writes `questions` (essays and short questions, model.Question) for the form now: each is a row in the
    student's window, "waiting" till a call takes it, with Write It Myself (KAN-1055). The rows go as it ends, before
    the caller reads `yours`: so a press the board took is always read, and the board refuses one after."""
    watch = _watch()
    if not watch:
        yield
        return
    taken = yours()
    # Its label as Needs you asks it (worker._missing), so what WorkIt wrote meets the student's box (`planned`).
    rows = watch.rows = {q.name: {"name": q.name, "label": q.label.strip(), "stage": "waiting", "used": False,
                                  "text": ""} for q in questions if q.name not in taken}
    _show(watch)
    try:
        yield
    finally:
        if watch.rows is rows:  # a helper the form dropped ends after the next step's helper began: those stay
            watch.rows = {}
        if not _dropped():  # a dropped helper's tile may show the Worker's next form by now
            watch.board.update(watch.worker, writing=[])


def stage(names: Iterable[str], at: str) -> None:
    """The questions `names` are `at` now, in their rows: waiting (not sent yet), planning, needs facts (one from
    the student), writing, checking (the edit and the repair) or ready. The window's Stage type names each one
    (window/src/apply.ts), and the board's own "yours"."""
    watch = _watch()
    if watch and (rows := [watch.rows[n] for n in names if n in watch.rows]):
        for row in rows:
            row["stage"] = at
        _show(watch)


def wrote(texts: Mapping[str, str]) -> None:
    """Each question's text as WorkIt wrote it last, by name: what the student's box starts with when they take it
    after (its usage is spent anyway; Dashboard.write_myself)."""
    watch = _watch()
    if watch and (texts := {n: t for n, t in texts.items() if n in watch.rows and t}):
        for name, text in texts.items():
            watch.rows[name]["text"] = text
        _show(watch)


@contextmanager
def asking(names: Collection[str]) -> Iterator[None]:
    """A model call for the questions `names` goes out in here: each of their rows is used once it is sent
    (`sending`), and the call is hung up (Yours) once the student took every one of them."""
    token = _ASKING.set(frozenset(names))
    try:
        yield
    finally:
        _ASKING.reset(token)


def sending() -> None:
    """A model call goes out now: Yours when the student took all its questions already; else each of their rows is
    used, since its usage counts from here, and the window warns before Write It Myself takes it."""
    _look()
    watch = _watch()
    if watch and (rows := [watch.rows[n] for n in _ASKING.get() if n in watch.rows and not watch.rows[n]["used"]]):
        for row in rows:
            row["used"] = True
        _show(watch)


def _show(watch: _Watch) -> None:
    with watch.showing:
        if not _dropped():  # a dropped helper's tile may show the Worker's next form by now
            watch.board.update(watch.worker, writing=[dict(row) for row in watch.rows.values()])


def _dropped() -> bool:
    """Whether this is a helper (`beside`) its form dropped."""
    return (dropped := _DROPPED.get()) is not None and dropped.is_set()


class Pending:
    """The answer of work a helper thread does for this form (`beside`), for the form's thread to `take`."""

    def __init__(self):
        self._out: queue.SimpleQueue[tuple[bool, Any]] = queue.SimpleQueue()
        self._dropped = threading.Event()

    def take(self) -> Any:
        """The work's answer, waited for on this thread, which looks for the student each STEP: a Stop ends the wait
        (LetGo), and so does Resume inside a `stoppable` step (Stopped). Either drops the work. What the work raised
        is raised here."""
        try:
            while True:
                try:
                    done, answer = self._out.get(timeout=STEP)
                    break
                except queue.Empty:
                    _look()
                    if pressed():
                        raise Stopped("you pressed Resume") from None
        except BaseException:
            self.drop()
            raise
        if not done:
            raise answer
        return answer

    def drop(self) -> Any:
        """No one waits for the answer: the work ends at its next look (Dropped), and a WorkIt call it has out is hung
        up. Its answer if it had one already (None if not, or if it raised), so what it made is not lost. Once it was
        taken, nothing. On the form's thread: the work's rows leave the tile at once, since a dropped helper shows
        nothing more (`_show`), and its Write It Myself would take a question no one reads again."""
        self._dropped.set()
        if watch := _watch():
            with watch.showing:  # after any show the helper began before the drop
                watch.ai.clear()  # only the helper waited: the form's own thread is here
                watch.board.update(watch.worker, writing=[], ai_wait="")
        try:
            done, answer = self._out.get_nowait()
        except queue.Empty:
            return None
        return answer if done else None


def beside(work: Callable[[], Any]) -> Pending:
    """Start `work()` on a helper thread while this thread goes on with the form (KAN-1055: its essays, written while
    its other fields fill), and return its Pending. The helper runs in a copy of this thread's context: it sees the
    same watch, so a Stop ends it and its rows show in the window, and it writes to the same trace and counts into
    the same usage. Its own: no stoppable step, so Resume never stops its waits (the form's `take` does), and its own
    model call for Write It Myself. Whoever starts it drops it in a `finally`, if it is not taken. A daemon thread,
    as `call`'s: a dropped one never holds the app's quit."""
    trace.held()
    usage.counts()  # made here, so the helper shares this Worker's, never ones of its own
    pending = Pending()

    def run() -> None:
        _STOPPABLE.set(0)
        _ASKING.set(frozenset())
        _DROPPED.set(pending._dropped)
        try:
            pending._out.put((True, work()))
        except BaseException as error:  # raised again by `take`
            pending._out.put((False, error))

    threading.Thread(target=contextvars.copy_context().run, args=(run,), daemon=True, name="beside").start()
    return pending


@contextmanager
def by_step(take: Callable[[Collection[str]], "dict | None"]) -> Iterator[None]:
    """A form in steps fills in here (KAN-1055). `take(names)`: the form's answers once WorkIt wrote those of the
    fields `names` that it writes beside the fill (`beside`), waited for; None when it writes none of them. The
    Filler asks it through `written`, on each step, before it leaves the step."""
    token = _STEP.set(take)
    try:
        yield
    finally:
        _STEP.reset(token)


def written(names: Collection[str]) -> "dict | None":
    """For a form in steps (Workday, Amazon), before it leaves the step that shows the fields `names`: the form's
    answers, with what WorkIt wrote for those fields beside the fill, waited for here, so the step is saved with them
    (KAN-1055). None when WorkIt writes none of them, or outside `by_step`: the step goes on as it is."""
    take = _STEP.get()
    return take(names) if take else None


class Waits:
    """`claude`, with each ask and research a wait that Resume can stop (`waiting`):
    the live adapter kills its `claude -p` (claude_cli), and raises Stopped.
    Claude fill's drive is the fill itself, not a wait: it goes through as it is."""

    def __init__(self, claude):
        self._claude = claude

    def ask(self, **call) -> dict:
        with waiting():
            return self._claude.ask(**call)

    def ask_kind(self, kind: str, data: dict) -> dict:
        # A WorkIt kind (D5) is a wait too. A Stop ends it at once and hangs it up (`call`); Resume still waits for
        # WorkIt's answer. Every kind passes here as it goes out, whatever model answers it: its questions are used.
        with waiting():
            sending()
            return self._claude.ask_kind(kind, data)

    def research(self, **call):
        with waiting():
            return self._claude.research(**call)

    def __getattr__(self, name: str):
        return getattr(self._claude, name)


def field_error(page) -> str:
    """The first field error `page` shows, in its words (cut short); "" for none, or a page that can't be read."""
    try:
        said = str(page.evaluate(FIELD_ERROR) or "")
    except Exception:
        return ""
    return said if len(said) <= CUT else said[:CUT - 1] + "…"


def why(caption: dict, error: str, now: float) -> str:
    """Why a filling tile offers Resume, or "" when it doesn't: the page's field error,
    a wait on Claude, or no progress for STUCK_AFTER seconds."""
    if error:
        return FIELD.format(error)
    if caption.get("waiting"):
        return WAITING
    at = caption.get("progress_at")
    if isinstance(at, (int, float)) and now - at > STUCK_AFTER:
        return NO_PROGRESS.format(now - at)
    return ""
