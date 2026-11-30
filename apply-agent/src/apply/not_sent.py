"""The log of what didn't go through and why (KAN-979): each Application that ended unsent (couldn't finish,
skipped, handed off, blocked, a captcha, a sign-in, a question only the student can answer), one JSON line each in
the data folder, so a run's misses outlast the window's History. A sent form and one held for the student's OK
aren't misses. Each line names the job and the reason only: never an answer, a file or a screenshot.
`apply didnt-go-through` prints it. A Developer checkout's only: the Student build keeps no job history on the
Mac (W11), so it writes none."""

import json
from contextlib import suppress

from apply import build
from apply.home import HOME
from apply.model import one_line

LOG = HOME / "didnt-go-through.jsonl"
KEEP = 1000  # entries kept: the oldest go once there are more
FIELDS = ("at", "company", "role", "posting_url", "job_system", "status", "why")
WENT_THROUGH = ("submitted", "held", "ready to submit")  # sent, or filled and waiting for the student's OK


def missed(caption: dict) -> bool:
    """Whether an ending caption is one that didn't go through."""
    return str(caption.get("status") or "") not in ("", "filling", "paused", *WENT_THROUGH)


def write(caption: dict, at: str) -> None:
    """Add one ending to the log, keeping the newest KEEP. A log that can't be written never stops the run."""
    if build.STUDENT:
        return
    entry = {"at": at} | {k: one_line(str(caption[k])) for k in FIELDS[1:] if caption.get(k)}
    with suppress(OSError):
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8", errors="replace") as log:  # a page's words may hold half an emoji
            log.write(json.dumps(entry, ensure_ascii=False) + "\n")
        lines = LOG.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
        if len(lines) > KEEP:
            LOG.write_text("".join(lines[-KEEP:]), encoding="utf-8")


def read(limit: int | None = None) -> list[dict]:
    """The log, oldest first: the newest `limit` entries, or all. A line that isn't JSON is skipped."""
    entries = []
    with suppress(FileNotFoundError):
        for line in LOG.read_text(encoding="utf-8", errors="replace").splitlines():
            with suppress(ValueError):
                if isinstance(entry := json.loads(line), dict):
                    entries.append(entry)
    return entries[-limit:] if limit else entries
