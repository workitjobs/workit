"""
Make the hard made-up resume set (KAN-1007): `data/reading_set_hard/`, one
browser PDF and its answer key per person. By hand, never in CI; its output
is committed, so scoring needs none of its tools.

    uv run python -m app.scripts.make_hard_reading_set
    uv run python -m app.scripts.reading_score --set data/reading_set_hard

The made-up set (`make_reading_set`) prints clean layouts, and every reading
scored over 96% on it while the 75 real resumes scored 72% (KAN-954,
2026-11-30). This set prints the same made-up people with what the real ones
did that the clean set never does, each answer key holding what a careful
reader saves, so the key is right by construction:

- **two pages and more**: every job, club and award a long CV lists, past
  the length a model reads in 10 s (each model's time grows with the text
  since 2026-12-01);
- **a place on the organization's line**: "Acme Robotics, Boston, MA", the
  location its own field in the key;
- **a role and its group on one line**: "Treasurer, Robotics Club", with no
  organization line;
- **a project's subtitle**: "Trailcast | Hiking Forecast App", its Context
  (the organization) in the key, with its stack on a "Tech Stack:" line;
- **spoken languages**: a "Languages:" line under Skills, or a Languages
  heading of its own, a Languages section in the key and never skills;
- **an invisible second copy**: the page's lines again in render mode 3,
  out of order, as an accessibility tool left three real resumes.

Faults that come from how a PDF stores its text (a Word PDF's kerned words,
its glyph codes) are not here: no tool this script runs makes them. The real
set keeps measuring those. Every person is made up, as in the made-up set.
"""

import argparse
import json
import random
import subprocess
import tempfile
from io import BytesIO
from pathlib import Path

from app.scripts.make_reading_set import (
    AWARDS,
    JOBS,
    LEADERSHIP,
    Person,
    find_chrome,
    fmt_date,
    h,
    html_ul,
    key_of,
    make_person,
    span,
    ym,
)

OUT = Path(__file__).resolve().parents[2] / "data" / "reading_set_hard"
SIZE = 10

SUBTITLES = {
    "Budget Buddy": "Roommate Budgeting App",
    "Trailcast": "Hiking Forecast App",
    "Line Following Robot": "Robotics Club Build",
}
SPOKEN = [
    ["English (native)", "Spanish (fluent)"],
    ["English (fluent)", "Mandarin (native)", "French (basic)"],
    ["English (native)", "Korean (conversational)"],
    ["English (fluent)", "Hindi (native)", "Urdu (intermediate)"],
]

CSS = """
body{font-family:Helvetica,Arial,sans-serif;font-size:10.5pt;margin:0;color:#222}
h1{font-size:22pt;margin:0}.contact{color:#555;margin:2px 0 8px}
h2{font-size:11pt;color:#2b4c9b;border-bottom:1px solid #2b4c9b;margin:10px 0 4px;text-transform:uppercase}
.row{display:flex;justify-content:space-between}.sub{font-style:italic}
ul{margin:2px 0 6px 18px;padding:0}li{margin:0}
"""


def make_hard_person(i: int) -> tuple[Person, dict]:
    """A made-up person from the made-up set's pools, and which faults their
    resume carries."""
    rng = random.Random(9500 + i)
    p = make_person(i, "hard")
    traits = {
        "long": i % 3 == 0,
        "hidden": i % 4 == 1,
        "languages": ["line", "heading", None][i % 3],
    }
    if traits["long"]:
        # Every job the pools hold, newest first, a summer each further back
        held = {e["title"] for e in p.section("experience")}
        year = min(int(e["start"][:4]) for e in p.section("experience")) - 1
        for title, org, place, bullets, _ in JOBS:
            if title in held:
                continue
            entry = {"section": "experience", "title": title, "organization": org,
                     "start": ym(year, 6), "end": ym(year, 8), "bullets": bullets}
            if place:
                entry["location"] = place
            p.entries.append(entry)
            year -= 1
        clubs = {e["title"] for e in p.section("leadership")}
        for title, org, place, bullets in LEADERSHIP:
            if title not in clubs:
                p.entries.append({"section": "leadership", "title": title, "organization": org,
                                  "start": ym(2023, 9), "end": ym(2024, 5), "bullets": bullets})
        given = {e["title"] for e in p.section("awards")}
        for title, giver in AWARDS:
            if title not in given:
                entry = {"section": "awards", "title": title, "date": "2023"}
                if giver:
                    entry["organization"] = giver.format(school=p.section("education")[0]["title"])
                p.entries.append(entry)
    for e in p.section("projects"):
        e["organization"] = SUBTITLES.get(e["title"], "Course Project")
    # Spoken languages are a Languages section, never skills (the user's rule)
    if traits["languages"]:
        p.entries.append({"section": "custom", "title": "Languages", "bullets": rng.choice(SPOKEN)})
    # Leadership and awards in the order the sections print
    order = ["custom", "education", "experience", "projects", "leadership", "awards", "certifications"]
    summary = [e for e in p.entries if e["section"] == "custom" and e["title"] == "Summary"]
    rest = [e for e in p.entries if e not in summary]
    p.entries = summary + sorted(rest, key=lambda e: order.index(e["section"]) if e["section"] != "custom" else 99)
    p.layout = "hard_long" if traits["long"] else "hard_hidden" if traits["hidden"] else "hard"
    return p, traits


def entry_html(p: Person, e: dict) -> str:
    section = e["section"]
    when = h(span(p, e))
    if section == "education":
        coursework = f"<div>Relevant Coursework: {h(', '.join(e['coursework']))}</div>" if e.get("coursework") else ""
        gpa = f"; GPA: {e['gpa']:.2f}/4.00" if "gpa" in e else ""
        return (f"<div class='row'><b>{h(e['title'])}</b><span>{h(e['location'])}</span></div>"
                f"<div class='row sub'><span>{h(e['degree'])} in {h(e['field_of_study'])}{gpa}</span>"
                f"<span>{when}</span></div>{coursework}")
    if section == "experience":
        # The place on the organization's line, after a comma
        place = f", {h(e['location'])}" if e.get("location") else ""
        return (f"<div class='row'><span><b>{h(e['organization'])}</b>{place}</span><span>{when}</span></div>"
                f"<div class='sub'>{h(e['title'])}</div>{html_ul(e['bullets'])}")
    if section == "leadership":
        # The role and its group on one line, with no organization line
        return (f"<div class='row'><span><b>{h(e['title'])}</b>, {h(e['organization'])}</span>"
                f"<span>{when}</span></div>{html_ul(e['bullets'])}")
    if section == "projects":
        stack = f"<div>Tech Stack: {h(', '.join(e['tools']))}</div>" if e.get("tools") else ""
        link = f"<div>{h(e['link'])}</div>" if e.get("link") else ""
        return (f"<div class='row'><span><b>{h(e['title'])}</b> | {h(e['organization'])}</span>"
                f"<span>{when}</span></div>{stack}{link}{html_ul(e['bullets'])}")
    if section == "awards":
        giver = f" – {h(e['organization'])}" if e.get("organization") else ""
        return f"<div class='row'><span>{h(e['title'])}{giver}</span><span>{h(fmt_date(p, e.get('date')))}</span></div>"
    if section == "certifications":
        return f"<div>{h(e['title'])} – {h(e['issuer'])}</div>"
    return ""


def document(p: Person, traits: dict) -> str:
    head = f"<h1>{h(p.name)}</h1><div class='contact'>{h(p.phone)} | {h(p.email)} | {h(p.link)}</div>"
    parts = []
    for e in p.section("custom"):
        if e["title"] == "Summary":
            parts.append(f"<h2>Summary</h2><p>{h(e['bullets'][0])}</p>")
    for name in ("education", "experience", "projects", "leadership", "awards", "certifications"):
        body = "".join(entry_html(p, e) for e in p.section(name))
        if body:
            parts.append(f"<h2>{h(p.headings[name])}</h2>{body}")
    spoken = next((e["bullets"] for e in p.section("custom") if e["title"] == "Languages"), None)
    # Programming languages under their own name: "Languages" is the spoken ones
    groups = [("Programming" if g == "Languages" else g, ", ".join(v)) for g, v in p.skills.items()]
    if spoken and traits["languages"] == "line":
        groups.append(("Languages", ", ".join(spoken)))
    parts.append(f"<h2>{h(p.headings['skills'])}</h2>"
                 + "".join(f"<div><b>{h(g)}:</b> {h(v)}</div>" for g, v in groups))
    if spoken and traits["languages"] == "heading":
        parts.append("<h2>Languages</h2>" + "".join(f"<div>{h(x)}</div>" for x in spoken))
    for e in p.section("custom"):
        if e["title"] == "Interests":
            parts.append(f"<h2>Interests</h2><p>{h(e['bullets'][0])}</p>")
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>@page{{size:letter;margin:0.5in}}"
            f"{CSS}</style></head><body>{head}{''.join(parts)}</body></html>")


def print_pdf(html_text: str, path: Path, chrome: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "resume.html"
        page.write_text(html_text, encoding="utf-8")
        run = subprocess.run([chrome, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                              f"--print-to-pdf={path}", page.as_uri()], capture_output=True, text=True, check=False)
        if run.returncode or not path.exists():
            raise SystemExit(f"{path.name}: Chrome failed\n{run.stderr[-2000:]}")


def add_hidden_copy(path: Path, seed: int) -> None:
    """Write each page's text again in render mode 3, invisible, its lines
    out of order and each led by "-", as "Recite Me PDF Remediator" left
    three real resumes."""
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    rng = random.Random(seed)
    writer = PdfWriter(clone_from=PdfReader(path))
    for page in writer.pages:
        lines = [line.strip() for line in (page.extract_text() or "").splitlines() if line.strip()]
        rng.shuffle(lines)
        shown = b" ".join(
            b"(%s) Tj 0 -11 Td" % ("-" + line).encode("latin-1", "replace").replace(b"\\", b"\\\\")
            .replace(b"(", b"\\(").replace(b")", b"\\)")
            for line in lines
        )
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        resources = page.setdefault(NameObject("/Resources"), DictionaryObject())
        fonts = resources.setdefault(NameObject("/Font"), DictionaryObject())
        fonts[NameObject("/FHidden")] = writer._add_object(font)
        stream = DecodedStreamObject()
        stream.set_data(b"q BT 3 Tr /FHidden 9 Tf 36 760 Td " + shown + b" ET Q")
        contents = page.get_contents()
        merged = DecodedStreamObject()
        merged.set_data((contents.get_data() if contents is not None else b"") + b"\n" + stream.get_data())
        page[NameObject("/Contents")] = writer._add_object(merged)
    out = BytesIO()
    writer.write(out)
    path.write_bytes(out.getvalue())


def main(chrome: str | None) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.*"):
        if old.suffix in (".pdf", ".json"):
            old.unlink()
    browser = find_chrome(chrome)
    for i in range(SIZE):
        p, traits = make_hard_person(i)
        stem = f"{i + 1:02d}_{p.layout}"
        path = OUT / f"{stem}.pdf"
        print_pdf(document(p, traits), path, browser)
        if traits["hidden"]:
            add_hidden_copy(path, 9500 + i)
        key = key_of(p, path.name)
        (OUT / f"{stem}.json").write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8")
        print(f"{path.name}: {len(p.entries)} entries, {', '.join(k for k, v in traits.items() if v)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--chrome", help="the Chrome or Chromium binary")
    main(parser.parse_args().chrome)
