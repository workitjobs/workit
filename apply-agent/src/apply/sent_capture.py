"""What a held form shows when it is sent (W11): the values WorkIt keeps as what the application sent.

The Record holds each answer as the fill read it back, and the student can change a field on the held form before
they send it. So on each turn of the held page (rehearsal's `tend`) a listener goes into each frame's document that
lacks one. On a press of a button there (Submit, Next, Save and Continue), before the page's own handlers run, it reads
every question's field as Needs you on the page reads one (`on_page.FIELD`, which reads a custom list's picked option
too) and hands the values to Apply. Each press keeps what that page shows then, so a form of many steps keeps each step
as the student left it, and its Submit the last page's. Approve and submit reads the form the same way just before
Apply presses (`read_now`): a plain Worker's press is the worker extension's, which a page listener may not hear.

It only reads: it never prevents, delays or changes a press, needs no guard and no Worker extension change, and a
read that fails sends nothing (the Record's value stands). A page's own script could call its binding with values of
its own: that changes only the student's record of what was sent, never what is submitted."""

import json

from apply.model import Question
from apply.on_page import FIELD
from apply.records import SECRET
from apply.verify import PLACEHOLDER

BINDING = "__applySentFields"
MOST = 1_000_000  # characters a press may hand over: far past 300 answers of a page; a page's own call past it is dropped

# Each question's field as it shows now, [[name, value]]: Approve and submit's read, and the listener's.
READ = """(questions) => {
  const field = @FIELD@;
  const seen = [];
  for (const [name, label] of questions) {
    try { const got = field([name, label, 'read', 0]); if (got && got.found) seen.push([name, got.value || '']); }
    catch (e) {}
  }
  return seen;
}""".replace("@FIELD@", FIELD)

# Put into each frame on each turn: the listener is made once a window and added again each time (the same function
# twice is one listener), so one a document.open() erased comes back, and the questions are renewed.
LISTEN = """(questions) => {
  window.__applySentQuestions = questions;
  if (!window.__applySentListener) {
    const read = @READ@;
    window.__applySentListener = (event) => {
      try {
        const at = event.target && event.target.closest
          && event.target.closest('button, input[type=submit], input[type=button], [role=button], a');
        const tell = window.@BINDING@;
        if (!at || typeof tell !== 'function') return;
        const seen = read(window.__applySentQuestions || []);
        if (seen.length) tell(JSON.stringify(seen));
      } catch (e) {}
    };
  }
  addEventListener('click', window.__applySentListener, true);
}""".replace("@READ@", READ).replace("@BINDING@", BINDING)


# READ, of only the fields the page holds under their own id or name: one found by its label's words alone may be
# another question's, which is no proof that this one holds a value.
READ_NAMED = """(questions) => (@READ@)(questions.filter(([name]) => name
  && (document.getElementById(name) || document.getElementsByName(name).length)))""".replace("@READ@", READ)


def not_ours(page, questions: list[Question], answers: dict) -> dict[str, str]:
    """What the form shows in each field Apply gave no answer (`answers`), by name: a value the job system put there
    itself, as Lever does from the resume it reads, or the student typed during the fill. The engine reads back only
    what it filled, so nothing else sees one. Never a secret, a blank or a list's placeholder."""
    asked = [q for q in questions if q.name not in answers and not (SECRET.search(q.label) or SECRET.search(q.name))]
    names, seen = {q.name for q in asked}, {}
    for frame in _frames(page) if asked else []:
        try:
            got = frame.evaluate(READ_NAMED, [[q.name, q.label] for q in asked])
        except Exception:
            continue
        for pair in got if isinstance(got, list) else []:
            if isinstance(pair, list) and len(pair) == 2 and pair[0] in names and isinstance(pair[1], str) \
                    and pair[1].strip() and not PLACEHOLDER.match(pair[1]):
                seen[pair[0]] = pair[1].strip().replace("C:\\fakepath\\", "")[:20000]
    return seen


class Capture:
    """One held form's values as its pages last showed them on a press, by question name (`values`)."""

    def __init__(self):
        self.values: dict[str, str] = {}
        self._bound: set[int] = set()
        self._questions: list[list[str]] = []

    def watch(self, page, questions: list[Question]) -> None:
        """Put the listener into each frame of `page` that lacks it: on each turn of the held page, so a document the
        form loads (its next step) gets one too. A secret's field (a password, a PIN) is never read: it never goes
        to WorkIt (rehearsal.sent_answers), so it never comes into Apply's memory either."""
        self._questions = [[q.name, q.label] for q in questions if not (SECRET.search(q.label) or SECRET.search(q.name))]
        if id(page) not in self._bound:
            try:
                page.expose_binding(BINDING, lambda source, said: self._take(said))
            except Exception:
                pass  # exposed already (a page held before, resumed): its binding still names this Capture's
            self._bound.add(id(page))
        for frame in _frames(page):
            try:
                frame.evaluate(LISTEN, self._questions)
            except Exception:
                continue  # a frame navigating, or one of another site that is gone

    def read_now(self, page) -> None:
        """Read the form as it is now (Approve and submit, just before Apply presses)."""
        self.values |= self.read(page)

    def read(self, page) -> dict[str, str]:
        """Each question's field as the form shows it now, by name, kept nowhere: as Apply hands the form over,
        and before Fill again, so the new fill knows what the student typed (worker.FormMemory, KAN-774)."""
        seen: dict[str, str] = {}
        for frame in _frames(page):
            try:
                seen |= self._asked(frame.evaluate(READ, self._questions))
            except Exception:
                continue
        return seen

    def clear(self) -> None:
        """A new fill (Fill again): its values come anew."""
        self.values.clear()

    def _take(self, said: str) -> None:
        if not isinstance(said, str) or len(said) > MOST:
            return  # not the listener's own words: any script on the page may call the binding
        try:
            self.values |= self._asked(json.loads(said))
        except (TypeError, ValueError):
            pass

    def _asked(self, seen) -> dict[str, str]:
        """Only this form's questions are kept, so a page's own calls can't grow Apply's memory past them."""
        asked = {name for name, _ in self._questions}
        return {pair[0]: pair[1][:20000] for pair in (seen if isinstance(seen, list) else [])
                if isinstance(pair, list) and len(pair) == 2 and pair[0] in asked and isinstance(pair[1], str)}


def _frames(page) -> list:
    try:
        return list(page.frames)
    except Exception:
        return []
