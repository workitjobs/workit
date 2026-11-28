"""The Pre-submit check. Every answer read back from the page must be what was
meant (the Fill engine's read-back comparison, fill_engine.readback_problems);
then Claude reviews each question next to the answer on the page, for
answers that are valid but wrong."""

from apply import description, fill_engine, private, verify
from apply.adapters import Claude
from apply.model import Answers, Posting, QuestionSet, Readback, one_line
from apply.records import SECRET

MAX_OPTIONS_SHOWN = 30  # a long list (every school) only costs tokens


def review(claude: Claude, posting: Posting, questions: QuestionSet, readback: Readback, sources: str = "",
           posting_text: str = "", own: set[str] | frozenset[str] = frozenset(),
           self_ids: frozenset[str] = frozenset(), copies: frozenset[str] = frozenset(),
           essays: bool = True) -> list[str]:
    """Claude's review of the filled form: the problems it found, one line each.
    The fixes its answer also gives are never filled: the review runs once, and
    what it finds is the student's (KAN-774). `sources` is
    what essays may draw on (essays.sources, with the Company material) when
    the form has `essays`, else the profile alone (essays.profile_sources);
    `posting_text` is the Posting's own text (apply.description), always
    given, which a form with no essay reads only for its pay (description.head);
    `own` names the questions answered in Lisul's own words (his Answer bank
    answers). A typed field that holds one of `copies` (copied: his contact
    details and links) is never sent, and with no row left there is no call.
    Secrets never leave Apply, nor does an answer that is exactly
    one of his self-ID answers (`self_ids`: private.self_id, D8), and his private details go as placeholders
    (apply.private). The read-back check, which is code, still checks every field the engine typed."""
    rows = _rows(questions, readback, own, self_ids, copies)
    if not rows:
        return []
    shown = description.block(posting, posting_text) if essays else description.head(posting, posting_text)
    # WorkIt's presubmit.review kind (D5, KAN-723): its prompt is on the server.
    given = claude.ask_kind("presubmit.review", {"sources": sources, "posting": shown, "rows": rows})
    return [str(problem).strip() for problem in given.get("problems") or [] if str(problem).strip()]


def copied(profile) -> frozenset[str]:
    """Lisul's contact details and links, as the profile's identity and links sections hold them, and each job's
    description (Workday's Role Description rows), folded: a typed field that holds one as it is goes to no review
    (KAN-774), whose tokens count against his Usage cap, and a review with no essay has no bullets to check a job's
    against. The read-back check, which is code, still checks that the field shows it."""
    found: set[str] = set()

    def walk(value) -> None:
        if isinstance(value, str) and len(value.strip()) > 2:
            found.add(_folded(value))
        elif isinstance(value, dict):
            for inner in value.values():
                walk(inner)
        elif isinstance(value, list):
            for inner in value:
                walk(inner)
    for section in ("identity", "links"):
        walk(profile.get(section))
    for job in profile.get("experience_facts.employment_history") or []:
        walk(job.get("description") if isinstance(job, dict) else None)
    return frozenset(found)


REPLAN_BATCH = 20  # fields one replan call takes (WorkIt's MAX_KEYS); a long Workday step can show more


def _folded(text: str) -> str:
    return " ".join(text.split()).casefold()


def _rows(questions: QuestionSet, readback: Readback, own: set[str] | frozenset[str],
          self_ids: frozenset[str], copies: frozenset[str] = frozenset()) -> list[dict]:
    """Each answered field as the review reads it: never a secret's answer, nor one that is a self-ID answer, nor a
    typed one that is one of `copies` (copied). A field with options is always read: a rule picked it."""
    copy = lambda q: not q.options and isinstance(answer := readback.get(q.name), str) and _folded(answer) in copies
    return [
        # Labelled, so a multi-select's ticked boxes never read as its options (Palantir, live).
        {"question": one_line(q.label),
         # Only typed answers can hold a secret; an option picked ("I agree... trade secrets") is shown.
         "ticked" if q.kind == "multi_select" else "answer":
             "(secret)" if q.kind in ("text", "textarea") and (SECRET.search(q.label) or SECRET.search(q.name))
             else readback[q.name],
         **({"options": list(q.options)} if q.options and len(q.options) <= MAX_OPTIONS_SHOWN else {}),
         **({"his_own_answer": True} if q.name in own else {})}
        for q in questions if readback.get(q.name) not in (None, "", []) and not private.is_self_id(readback[q.name], self_ids)
        and not copy(q)
    ]


def backed_by_policies(found: list[str], questions: QuestionSet, readback: Readback, profile,
                       posting_text: str = "") -> list[str]:
    """`found` without its problems about an answer policies.yaml gives (verify.from_policies: the pay
    the `compensation` policy names). The review is never shown policies.yaml, so it called Relay's "$30/hr", the
    `fallback_hourly` of a Posting that names no pay, "not backed by the profile" and held the form (live,
    2026-11-26). Verifying's own pay check, which is code, still flags a figure off the policy."""
    backed = {one_line(q.label) for q in questions if verify.from_policies(q, readback.get(q.name), profile, posting_text)}
    if not backed:
        return found
    def said(text: str) -> str:
        return " ".join(text.split()).casefold()

    labels = sorted({said(q.label) for q in questions if q.label.strip()}, key=len, reverse=True)
    backed_said = {said(label) for label in backed}

    def about_backed(problem: str) -> bool:
        """Whether the question `problem` names (the longest label in it: "Salary" is not "Salary (explain)") is one
        policies.yaml answers."""
        return next((label for label in labels if label in said(problem)), None) in backed_said

    return [p for p in found if not about_backed(p)]


def replan(claude: Claude, questions: QuestionSet, answers: Answers, readback: Readback,
           accepted: dict[str, tuple[str, ...]] | None = None, posting: Posting | None = None,
           posting_text: str = "") -> Answers:
    """`answers`, with each one the page showed otherwise planned again.
    Files and secrets are left as they are, and so is any new answer that
    isn't one of its question's options. `posting` and its own text
    (apply.description) are given to the call as context."""
    flagged = {
        f"q{n}": q for n, q in enumerate(questions, 1)
        if q.name in answers and q.kind != "file" and not (SECRET.search(q.label) or SECRET.search(q.name))
        and not fill_engine.shows(readback.get(q.name, ""), answers[q.name], (accepted or {}).get(q.name, ()))
    }
    if not flagged:
        return answers
    # WorkIt's presubmit.replan kind (D5, KAN-723): its prompt and schema are on the server.
    fields = {key: {"question": one_line(q.label), "options": list(q.options), "meant": answers[q.name],
                    "shown": readback.get(q.name, ""), "multi_select": q.kind == "multi_select"}
              for key, q in flagged.items()}
    context = description.block(posting, posting_text) if posting else ""
    replanned: dict = {}
    keys = list(fields)
    for start in range(0, len(keys), REPLAN_BATCH):  # the kind takes at most REPLAN_BATCH fields a call
        batch = {key: fields[key] for key in keys[start:start + REPLAN_BATCH]}
        replanned |= claude.ask_kind("presubmit.replan", {"posting": context, "fields": batch}).get("replanned") or {}
    new = dict(answers)
    for key, q in flagged.items():
        answer = (replanned.get(key) or {}).get("answer")
        chosen = answer if isinstance(answer, list) else [answer]
        if answer and all(isinstance(a, str) and a.strip() for a in chosen) and (
                not q.options or all(a in q.options for a in chosen)):
            new[q.name] = answer if isinstance(answer, list) else answer.strip()
    return new
