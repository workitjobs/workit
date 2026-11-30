"""The company's own website for a job WorkIt gave no logo source (`company_domain`, `logo_url`), read from its job
board as the scraper reads it (scraper/docs/logos.md), so the window draws its logo, not its initials (KAN-871).

WorkIt keeps no domain for a job it no longer lists, or one Apply sent in by link: 56 of one student's 196 applied
jobs on 2026-11-30 (Strava, Etched, Lockheed Martin). Their boards still name the site:

- Ashby's board page names `publicWebsite`; a Lever board's footer links its home page; a Workday careers site's
  settings name its "Home" link (`homePageURL`).
- A Greenhouse board's logo links the site, else its uploaded logo is the logo itself (`logo_url`); else its job
  descriptions link it.
- Any other page (an Eightfold job, a Workday job's own JSON, a Greenhouse board with nothing above) counts a link
  it holds only when the domain's name is in the board's name or the company's (`stated_site`): never a domain
  guessed from a name.
- An Oracle careers site lists its sites, which link the company's own (`recruitingCESites`).
- A company careers page (`careers.withwaymo.com?gh_jid=`) is the employer's own site.

A board in the scraper's `checked_websites.csv` (a person checked its site: scraper/docs/logos.md) takes that site
first, unread, keyed as the scraper keys boards: one titled "CarGurus Early Careers", an Ashby board that 404s, a
Workday site that refuses plain reads (Sonos).

Each board is read once a session (`_found`), with plain reads only, a few at a time (`fill`), and a list waits PATIENCE
for them, no more."""

import csv
import html
import re
import threading
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from apply.browsers import USER_AGENT
from apply.queued_names import registered_domain

TIMEOUT = 8  # seconds for each read; a board that doesn't answer leaves its row on its initials
READERS = 8  # boards read at once
RETRY = 1.0  # seconds before a board that failed is read once more
PATIENCE = 4.0  # seconds a list waits for its boards: the logo of one that answers later shows at the next look

ASHBY = re.compile(r'"publicWebsite":"(https?://[^"]+)"')
LEVER = re.compile(r'class="main-footer-text"><p><a href="(https?://[^"]+)"')
WORKDAY = re.compile(r'"homePageURL":"(https?://[^"]+)"')
GREENHOUSE_LOGO = re.compile(r'"logo":\{"href":(null|"https?://[^"]+"),"url":(null|"https?://[^"]+")')
# Hiring systems' and vendors' hosts: their icon is not the company's (the scraper's VENDOR_DOMAINS).
VENDORS = ("ashbyhq.com", "lever.co", "greenhouse.io", "myworkdayjobs.com", "myworkdaysite.com", "myworkday.com",
           "workday.com", "eightfold.ai", "oraclecloud.com", "icims.com", "smartrecruiters.com", "workable.com",
           "jibeapply.com", "successfactors.com", "taleo.net", "linkedin.com", "indeed.com", "google.com")

# The scraper's checked sites, by board (`greenhouse/ecjobb`, `workday/sonos.wd1/sonos`), in lower case. Empty in a
# checkout without the scraper beside apply-agent.
CHECKED_CSV = Path(__file__).resolve().parents[3] / "scraper" / "checked_websites.csv"


def _checked(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    with path.open(newline="", encoding="utf-8") as handle:
        rows = csv.DictReader(line for line in handle if not line.startswith("#"))
        return {row["board"].lower(): row["website"] for row in rows}


CHECKED = _checked(CHECKED_CSV)

_found: dict[str, dict] = {}  # each board's answer, by its key (`board`)
_lock = threading.Lock()


def read(url: str) -> str:
    """The page at `url` as text."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/json"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
        return answer.read().decode("utf-8", "replace")


def fill(jobs: list[dict], fetch: Callable[[str], str] | None = None) -> list[dict]:
    """Each of `jobs` (with `url` and `company`) that has neither logo source gets the one its board names, in place;
    `jobs` back. A board that can't be read, or isn't by PATIENCE, leaves its jobs as they were: 20 that never answered
    kept a list off the screen for 15 s or more, at each look."""
    bare = [job for job in jobs if not job.get("company_domain") and not job.get("logo_url")]
    # One job of each board: two reads of one board at once are what its rate limit refuses (Workday's 429).
    first = {board(job["url"])[0]: job for job in reversed(bare)}
    left, found = list(first.items()), {}

    def reading() -> None:
        while True:
            try:
                key, job = left.pop()
            except IndexError:
                return
            found[key] = logo(job["url"], job.get("company") or "", fetch or read)

    readers = [threading.Thread(target=reading, daemon=True) for _ in left[:READERS]]
    for reader in readers:
        reader.start()
    until = time.monotonic() + PATIENCE
    for reader in readers:
        reader.join(max(0, until - time.monotonic()))
    for job in bare:
        job.update(found.get(board(job["url"])[0], {}))
    return jobs


def logo(link: str, company: str, fetch: Callable[[str], str]) -> dict:
    """{company_domain} or {logo_url} for the job at `link`, as its board names it; {} when it names none."""
    key, pages, name = board(link)
    if not key:
        return {}
    if site := CHECKED.get(key.lower()):
        return {"company_domain": registered_domain(site)}
    with _lock:
        if key in _found:
            return _found[key]
    for attempt in range(2):  # once more after a moment: a board's rate limit, a slow answer
        try:
            found = _read(pages, name, company, fetch)
            break
        except Exception:
            if attempt:
                return {}  # not kept: the next look reads it again
            time.sleep(RETRY)
    with _lock:
        _found[key] = found
    return found


def board(link: str) -> tuple[str, list[str], str]:
    """(the board's key, the pages that name its site, its name) for the job at `link`; ("", [], "") for a link
    whose board names nothing."""
    parts = urlsplit(link)
    host, path = (parts.hostname or "").lower(), [p for p in parts.path.split("/") if p]
    if host == "jobs.ashbyhq.com" and path:
        return f"ashby/{path[0]}", [f"https://jobs.ashbyhq.com/{path[0]}"], path[0]
    if host in ("jobs.lever.co", "jobs.eu.lever.co") and path:
        return f"lever/{path[0]}", [f"https://{host}/{path[0]}"], path[0]
    if host.endswith("greenhouse.io"):
        token = (parse_qs(parts.query).get("for") or [""])[0] if path[:1] == ["embed"] else (path or [""])[0]
        if token:
            return f"greenhouse/{token}", [f"https://job-boards.greenhouse.io/{token}",
                                           f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"], token
    if host.endswith((".myworkdayjobs.com", ".myworkdaysite.com")) and path:
        tenant = host.split(".")[0]
        instance = host.split(".myworkday")[0]  # sonos.wd1: the scraper's key holds the instance
        at = 1 if re.fullmatch(r"[a-z]{2}-[A-Z]{2}", path[0]) and len(path) > 1 else 0
        cxs = f"https://{host}/wday/cxs/{tenant}/{path[at]}"
        job = [f"{cxs}/{'/'.join(path[at + 1:])}"] if path[at + 1:at + 2] == ["job"] else []
        return f"workday/{instance}/{path[at]}", [f"{cxs}/approot", *job], tenant
    if host.endswith(".oraclecloud.com") and "CandidateExperience" in path:
        return f"oracle/{host}", [f"https://{host}/hcmRestApi/resources/latest/recruitingCESites?onlyData=true"], ""
    if host.endswith(".eightfold.ai"):
        return f"eightfold/{host}", [link], host.split(".")[0]
    if host and not _vendor(host):
        return f"site/{host}", [], host  # the employer's own careers page
    return "", [], ""


def _read(pages: list[str], name: str, company: str, fetch: Callable[[str], str]) -> dict:
    if not pages:  # a careers page on the employer's own site
        return {"company_domain": registered_domain(name)}
    first = fetch(pages[0])
    for pattern in (ASHBY, LEVER, WORKDAY):
        if (site := pattern.search(first)) and (domain := _domain(site.group(1))):
            return {"company_domain": domain}
    if found := GREENHOUSE_LOGO.search(first):
        href, url = (json_string(group) for group in found.groups())
        if href and (domain := _domain(href)):
            return {"company_domain": domain}
        if url:
            return {"logo_url": url}
    for page in [first, *(fetch(page) for page in pages[1:])]:
        if domain := stated_site(page, name, company):
            return {"company_domain": domain}
    return {}


def json_string(group: str) -> str | None:
    return None if group == "null" else group.strip('"')


def _domain(url: str) -> str | None:
    """The registered domain of `url`'s host, None for a hiring system's or vendor's."""
    host = (urlsplit(url).hostname or "").lower()
    return None if not host or _vendor(host) else registered_domain(host)


def _vendor(host: str) -> bool:
    return any(host == vendor or host.endswith(f".{vendor}") for vendor in VENDORS)


def stated_site(text: str, *names: str) -> str | None:
    """The first site linked in `text` whose domain's name is in one of `names` (the board's, the company's), as the
    scraper's logos.stated_site: descriptions also link eeoc.gov and benefits vendors."""
    who = re.sub(r"[^a-z0-9]", "", "".join(names).lower())
    for url in re.findall(r'https?://[^\s"<>)\\]+', html.unescape(text)):
        host = (urlsplit(url).hostname or "").lower()
        labels = host.split(".")
        i = len(labels) - (3 if len(labels) > 2 and labels[-2] in ("co", "com") else 2)
        label = re.sub(r"[^a-z0-9]", "", labels[i]) if i >= 0 else ""
        if len(label) >= 3 and label in who and not _vendor(host):
            return ".".join(labels[i:])
    return None
