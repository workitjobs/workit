"""Request-local evidence for essays.plan v3. Only unnumbered text reaches the writer."""

import json
import os
import re
from dataclasses import dataclass, field

VERSION = 3 if os.environ.get("APPLY_PLAN_VERSION") == "3" else 1
MOST = 20  # parts, and slots, WorkIt's writer takes for one question (its MAX_KEYS)


def source_id(value: object) -> str:
    """Accept either the requested ID or its exact display form, never a partial match."""
    if not isinstance(value, str):
        return ""
    match = re.fullmatch(r"\[(f?[0-9]+)\]", value)
    return match[1] if match else value


def is_employers(slot: str) -> bool:
    """Whether a slot `Evidence.requests` named is for a fact about the employer."""
    return re.match(r"\d+\. Employer: ", slot) is not None


def request_of(slot: str) -> str:
    """The question's own request that a slot `Evidence.requests` named is for."""
    return re.sub(r"^\d+\. (?:Applicant|Employer): ", "", slot)


@dataclass
class Evidence:
    lines: dict[str, str] = field(default_factory=dict)
    stories: set[str] = field(default_factory=set)
    employer: set[str] = field(default_factory=set)

    def number(self, text: str, group: str = "") -> str:
        def line(raw: str) -> str:
            if not raw.strip() or raw.strip() in ("{}", "{", "}") or re.fullmatch(r"<[^<>]+>", raw.strip()):
                return raw
            if group == "story" and re.match(r"^#(?:\s|$)", raw.lstrip()):
                return raw  # the document title is neither a story nor supporting evidence
            key = str(len(self.lines) + 1)
            self.lines[key] = raw
            if group == "story" and len(raw) <= 2000:
                self.stories.add(key)
            elif group == "employer":
                self.employer.add(key)
            return f"[{key}] {raw}"

        return "\n".join(line(raw) for raw in text.split("\n"))

    def prepare(self, data: dict, bank: str, company: str) -> None:
        """Number source blocks separately so embedded tags cannot confer story privileges."""
        sources = data["sources"]
        if company:
            sources = sources.removesuffix("\n" + company)
        before, marker, after = sources.partition("<story_bank>\n" + bank + "</story_bank>")
        if not marker:
            raise ValueError("Story bank does not match the planning snapshot")
        data["sources"] = (self.number(before) + "<story_bank>\n" + self.number(bank, "story")
                           + "</story_bank>" + self.number(after) + ("\n" + self.number(company, "employer") if company else ""))
        data["posting"] = self.number(data["posting"], "employer")
        # Match the server's form block, before masking. Keep each multi-select together.
        for i, (key, value) in enumerate(data["form_answers"].items(), 1):
            self.lines[f"f{i}"] = json.dumps({key: value}, ensure_ascii=False)[1:-1]

    def requests(self, entry: object, label: str, kind: str) -> dict:
        """Keep each request distinct, even when the model repeats a phrase. Never trust IDs as literal text."""
        entry = entry if isinstance(entry, dict) else {}
        story = source_id(entry.get("story"))
        cited_stories = set()
        parts, slots = [], []
        raw = entry.get("parts")
        for part in raw[:MOST] if isinstance(raw, list) else []:
            if not isinstance(part, dict) or not isinstance(part.get("request"), str):
                continue
            request = " ".join(part["request"].split())[:1900]
            if not request:
                continue
            employer = part.get("employer") is True
            refs = part.get("source_ids")
            ids = [k for k in map(source_id, refs if isinstance(refs, list) else ()) if k in self.lines]
            # The numbering knows whose line each ID is. The model's flag only lets an employer line count: read as
            # the line's owner, it threw out every fact of a form whose "mistake at work" it took for the employer's.
            own = [k for k in ids if k not in self.employer]
            theirs = [k for k in ids if k in self.employer and employer]
            cited_stories.update(k for k in own if k in self.stories)
            parts.append(request)
            cited = {who: keys for who, keys in (("Applicant", own), ("Employer", theirs)) if keys}
            for who, keys in (cited or {"Employer" if employer else "Applicant": []}).items():
                slots.append({"slot": f"{len(parts)}. {who}: {request}", "ask": part.get("ask") or request,
                              "quotes": list(dict.fromkeys(self.lines[k] for k in keys))})
        if not parts:
            parts.append(label)
            slots.append({"slot": "1. Applicant: requested information", "quotes": [], "ask": label})
        # A related experience can still support none of the requests (training vs holding a license).
        return {"type": kind, "parts": parts, "slots": slots[:MOST],
                "company_fact": entry.get("company_fact", ""), "link_kind": entry.get("link_kind", ""),
                "story": self.lines[story] if story in cited_stories else ""}
