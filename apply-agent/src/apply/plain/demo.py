"""The plain Workers' demos: `apply plain ping`, `apply plain fill <form>` and `apply plain tile <form>`."""

import base64
import http.server
import json
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

from apply import fill_engine
from apply.home import SAMPLE
from apply.model import FillError, Posting
from apply.plain.launcher import PlainWorkers
from apply.plain.page import PortPage
from apply.plain.script import evaluate
from apply.profile import ApplicantProfile

BLANK = b"<!doctype html><title>Apply plain Worker</title><p>A page on 127.0.0.1 for the ping."


@contextmanager
def local_page(body: bytes = BLANK):
    """A page served on 127.0.0.1 while the block runs: its URL."""
    class Page(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/"
    finally:
        server.shutdown()


def ping(count: int = 1, kind: str | None = None) -> list[str]:
    """Start `count` plain Workers, report each one's hello and checks, and quit them."""
    workers = PlainWorkers(kind=kind)
    lines = []
    try:
        with local_page() as url:
            for worker in range(count):
                running = workers.launch(worker)
                hello, connection = running.connection.hello, running.connection
                tab = connection.call("tabs.create", url=url)["tab"]
                for _ in range(100):
                    if connection.call("tabs.get", tab=tab)["status"] == "complete":
                        break
                    time.sleep(0.1)
                webdriver = evaluate(connection, tab, "() => navigator.webdriver")
                port_file = (running.profile / "DevToolsActivePort").exists()
                lines.append(f"plain Worker {worker + 1} (pid {running.pid}, {workers.kind}): extension {hello['extension']}, "
                             f"Fill engine {(hello.get('engine') or {}).get('version', 'none')}, "
                             f"navigator.webdriver: {str(webdriver).lower()} (service worker: {str(hello['webdriver']).lower()}), "
                             f"DevToolsActivePort: {'present' if port_file else 'none'}")
    finally:
        workers.stop_all()
    return lines


SAVED_FORMS = fill_engine.ENGINE_DIR / "test" / "fixtures" / "forms"


@contextmanager
def replay(folder: Path):
    """A saved form (the engine's fixtures: a HAR of its page) served on 127.0.0.1, by path, as
    its job system served it. Only GETs of its own host's paths are answered; any POST is refused,
    so nothing can be sent. Yields (local URL, the form's real URL)."""
    har = json.loads((folder / "page.har").read_text(encoding="utf-8"))
    first = har["log"]["entries"][0]["request"]["url"]
    host = urlsplit(first).netloc
    responses = {}
    for entry in har["log"]["entries"]:
        url = urlsplit(entry["request"]["url"])
        if url.netloc != host:
            continue
        content = entry["response"]["content"]
        text = content.get("text", "")
        body = base64.b64decode(text) if content.get("encoding") == "base64" else text.encode()
        responses.setdefault(url.path, (content.get("mimeType") or "text/html", body))

    class Saved(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            kind, body = responses.get(urlsplit(self.path).path, ("text/plain", b""))
            self.send_response(200 if body else 404)
            self.send_header("Content-Type", kind)
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            self.send_response(403)
            self.end_headers()

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Saved)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}{urlsplit(first).path}", first
    finally:
        server.shutdown()


def _saved(target: str) -> Path:
    folder = SAVED_FORMS / target
    if not (folder / "page.har").exists():
        raise SystemExit(f"No saved form {target!r}: pick one of {', '.join(sorted(p.name for p in SAVED_FORMS.iterdir() if (p / 'page.har').exists()))}")
    return folder


def fill(target: str, kind: str | None = None) -> list[str]:
    """Fill a form in a plain Worker as Test Person (the sample's made-up applicant) with the
    engine, and report what the page shows. `target` is a saved form's name (lever-immuta), never a
    live posting. Essays are left blank, and nothing is ever submitted."""
    folder = _saved(target)
    workers = PlainWorkers(kind=kind)
    with replay(folder) as (url, real_url):
        try:
            with workers.open(url) as page:
                return _filled(page, target, url, real_url)
        finally:
            workers.stop_all()


def tile(target: str, seconds: float = 300, kind: str | None = None, show: Callable[[str], None] | None = None,
         workers: PlainWorkers | None = None) -> list[str]:
    """A saved form in a plain Worker, live in an Apply window tile (PortFrames) while the engine
    fills it as Test Person, then `seconds` for Lisul to click and type in it from the tile.
    `show(url)` opens the window (default: print its address). Never submits: the saved form's
    server refuses every POST. Given `workers` (a test's), it uses their Worker 1 and leaves it running."""
    from apply.dashboard import Dashboard
    from apply.plain.tile import PortFrames

    folder = _saved(target)
    own = workers is None
    workers = workers or PlainWorkers(kind=kind)
    with replay(folder) as (url, real_url):
        try:
            running = workers.launch(0)
            with PortFrames(1, workers.bridge.connection) as frames, Dashboard(1, frames) as board:
                board.update(0, company=target, role="Saved form", status="filling", posting_url=real_url)
                (show or (lambda u: print(f"Apply window: {u}/#workers (click the tile to take control; Esc gives it back)")))(board.url)
                page = PortPage.first(running.connection)
                page.goto(url)
                lines = _filled(page, target, url, real_url)
                board.update(0, company=target, role="Saved form", status="ready to submit", posting_url=real_url)
                print("\n".join(lines), flush=True)
                time.sleep(seconds)
                return lines
        finally:
            if own:
                workers.stop_all()


def _filled(page, target: str, url: str, real_url: str, profile: ApplicantProfile | None = None,
            step: float = 0) -> list[str]:
    """Fill the saved form on `page` as `profile` (default Test Person), with ESSAYS for a given profile; the
    read-back, as lines. With a `step` (seconds), one field at a time, each scrolled into sight, longer answers
    taking longer, so the room watches it fill."""
    given = profile is not None
    profile = profile or ApplicantProfile.load(SAMPLE / "applicant-profile.yaml")
    site = fill_engine.job_of(real_url)["site"]
    try:
        questions = fill_engine.read_questions(page, site)
    except FillError:  # a job system whose questions come from its served page (Lever)
        questions = fill_engine.parse_questions(site, page.evaluate("() => document.documentElement.outerHTML"))
    posting = Posting(target, "Saved form", "Intern", real_url)
    planned = fill_engine.plan(questions, posting, profile)
    answers = {name: value for name, value in planned.answers.items() if value not in (None, "")}
    if given or step:  # the student's own essays, as Apply drafts them from their story bank before a real run
        answers |= {q.name: text for q in questions for start, text in ESSAYS.get(target, {}).items()
                    if q.label.startswith(start)}
    left = []
    if step:
        readback = {}
        for name in [q.name for q in questions if q.name in answers]:
            page.evaluate("(n) => document.getElementsByName(n)[0]?.scrollIntoView({block: 'center', behavior: 'smooth'})", name)
            try:
                readback |= fill_engine.fill(page, site, questions, {name: answers[name]})
            except FillError as error:  # a field that needs the job system's live API (Lever's location search)
                answers.pop(name)
                left.append(str(error))
            time.sleep(step * (1 + min(len(str(answers.get(name, ""))), 600) / 200))
    for _ in range(0 if step else 5):  # a field that needs the job system's live API (Lever's location search) is left
        try:
            readback = fill_engine.fill(page, site, questions, answers)
            break
        except FillError as error:
            name = str(error).split(":", 1)[0]
            if name not in answers:
                raise
            answers.pop(name)
            left.append(str(error))
    problems = fill_engine.readback_problems(questions, answers, readback, planned.accepted)
    shown = sum(1 for name in answers if readback.get(name) not in (None, "", []))
    lines = [f"{target} ({site}) in plain Worker 1 at {url}: {len(questions)} questions, {len(answers)} answered, "
             f"{shown} shown on the page, {len(problems)} read-back problems. Nothing was sent."]
    lines += [f"  {q.label}: {readback.get(q.name)!r}" for q in questions if q.name in answers][:25]
    lines += [f"  problem: {p}" for p in problems]
    lines += [f"  left: {why}" for why in left]
    return lines


# The class demo (`apply plain showcase`): saved copies of real postings, each with the company and role it was for.
SHOWCASE = [("lever-immuta", "Immuta", "Software Engineer Intern"), ("lever-shieldai", "Shield AI", "Software Engineer Intern"),
            ("lever-belvedere", "Belvedere Trading", "Software Engineer Intern"), ("lever-hermeus", "Hermeus", "Software Engineering Intern")]
# Lisul's written answers for the demo's saved forms, by the start of each question's label: what Apply drafts from his
# story bank in a real run, written out so the demo never waits on a model.
ESSAYS = {
    "lever-shieldai": {
        "Tell us about your two strongest technical accomplishments": (
            "First, at Hitachi Rail I pitched, led and built a computer-vision depot bus tracker: a YOLOv8 model with "
            "OCR, homography and tracking that follows buses through the depot. I got it approved by the CTO and split "
            "the work across a 13-intern team. Second, I wrote nearly all of "
            "Stony Brook IEEE's 2025-26 Micromouse firmware in C++ on a Raspberry Pi Pico: a 100 Hz control loop with "
            "linear and rotational PID across both cores, encoder-fed turns that keep speed through corners, and a new "
            "A* planner with diagonal paths. Both are autonomy under real constraints, which is what draws me to "
            "Shield AI."),
        "Shield AI's mission is to protect": (
            "Pursuing excellence. On Micromouse, the old robot stopped and spun in place on every turn. Instead of "
            "tuning around it, I rewrote the firmware, gave rotation encoder feedback, and measured every turn until "
            "it landed within about a degree. Leading as a servant shows up too: on a 13-intern team at Hitachi "
            "Rail, I pitched our project, gave each intern a real piece to own, and took the integration and "
            "debugging myself."),
        "If you're interested in software development roles": (
            "I wrote the Micromouse robot's firmware in C++ for the Raspberry Pi Pico (RP2040): dual-core control "
            "loops, linear and rotational PID, sensor drivers with validated IMU packets, and an A* path planner with "
            "diagonal moves. I also write C and assembly in Stony Brook's systems courses."),
    },
    "lever-belvedere": {
        "Why do you want to work for Belvedere Trading": (
            "I like problems where speed and correctness both matter, and trading systems are the sharpest version of "
            "that. My Micromouse firmware runs a 100 Hz control loop where a late or wrong answer crashes the robot, "
            "and the part I enjoyed most was squeezing out latency and errors. Belvedere builds its own trading "
            "technology in-house, and I want to learn how a team builds software that is both that fast and that "
            "reliable."),
        "School Major": "Computer Science",
        "What date are you available to begin employment": "May 2027",
        "Are you able to perform the essential functions": "Yes",
        "Veteran status": "I am not a veteran",
    },
    "lever-immuta": {
        "Immuta has my consent to contact me": "Yes",
    },
    "lever-hermeus": {
        "What is your location": "United States",
        "Gender": "Male",
        "What gender do you identify as": "Male",
        "Select One": "Company Website",
        "Do you have experience in the following": ["JavaScript", "TypeScript", "C", "C++", "Python", "Java",
                                                    "Backend Development"],
        "Have you completed at least one previous internship": (
            "Yes, two. At Hitachi Rail I was a software engineering intern: I pitched and led a computer-vision depot "
            "bus tracker (YOLOv8, OCR, homography and tracking) across a 13-intern team, and built a GTFS-Realtime "
            "adapter that handled more than 500 buses at once on MBTA's live feed. At Clever Devices I built a fuzzer "
            "for the Fleet Manager REST API that found several unhandled exceptions."),
        "What about our mission excites you": (
            "Hermeus builds hypersonic aircraft by flying real hardware early and often, and I like that pace. On "
            "Micromouse I learned the most by putting my firmware on the robot, watching it fail, and fixing the "
            "control loop, not by perfecting it in simulation. A team that iterates that way on aircraft that could "
            "cut travel times by hours is where I want to learn."),
        "What is your experience with human-machine interaction": (
            "My closest work is software that operators read: at Hitachi Rail I built the agency-feed setup in the "
            "DCC Web Console and a GTFS-Realtime adapter behind its dispatch page, where the job is showing people the "
            "right vehicle state at the right time. I haven't built cockpit or ground-control interfaces yet, and "
            "I'd like to."),
    },
    "lever-xcimer": {
        "Veteran status": "I am not a veteran",
        "Please share your previous internship": (
            "Hitachi Rail, software engineering intern: I pitched and led a computer-vision depot bus tracker (YOLOv8, "
            "OCR, homography and tracking) across a 13-intern team, and built a GTFS-Realtime adapter that handled more "
            "than 500 buses at once on MBTA's live feed. Clever Devices, software engineering intern: I built a fuzzer "
            "for the Fleet Manager REST API that found several unhandled exceptions. Stony Brook IEEE Micromouse: I "
            "wrote nearly all of the 2025-26 robot's C++ firmware on a Raspberry Pi Pico, with dual-core PID control "
            "at 100 Hz and an A* planner with diagonal paths."),
    },
}
# Each demo company's own website, where its logo comes from (logo.ts: Brandfetch's icon by domain), as WorkIt's queue gives it.
DOMAINS = {"Immuta": "immuta.com", "Shield AI": "shield.ai", "Belvedere Trading": "belvederetrading.com", "Hermeus": "hermeus.com",
           "Cohere": "cohere.com"}
# The one the demo asks about: its form waits on this question until it is answered in the window.
ASKED = "What is the earliest date you could start this internship?"
ASKS = "lever-hermeus"  # the saved form that asks it
# A saved form whose job site refused applications that day: it ends as one that didn't go through.
REFUSED = ("ashby-cohere", "Cohere", "Software Engineer Intern")


def showcase(show: Callable[[str], None] | None = None, pace: float = 2.0, kind: str | None = None,
             workers: PlainWorkers | None = None) -> None:
    """The class demo: one window, a tile per saved form, every form filled at once by the engine as Test Person.
    The last form stops on a question only the applicant can answer (Needs you) and goes on once it's answered
    in the window; the Ashby one fails as its site failed that day (Didn't go through). Nothing leaves the Mac:
    each form is served on 127.0.0.1 and its server refuses every POST, so each ends verified, filled and not
    sent. `show(url)` opens the window (default: a Chrome app window). `pace` slows each step so a room can follow it. Runs till Ctrl-C."""
    from apply.dashboard import Dashboard
    from apply.plain.tile import PortFrames

    _no_record()
    forms = [*SHOWCASE, REFUSED]
    own = workers is None
    workers = workers or PlainWorkers(kind=kind)
    try:
        running = [workers.launch(k) for k in range(len(forms))]
        with PortFrames(len(forms), workers.bridge.connection) as frames, Dashboard(len(forms), frames) as board:
            board.run(mode="rehearsal")
            for k, (form, company, role) in enumerate(forms):
                board.update(k, company=company, role=role, status="filling", job_system=form.split("-")[0],
                             doing="Opening the application")
            (show or _app_window)(f"{board.url}/#workers")
            threads = [threading.Thread(target=_show_one, args=(board, running[k], k, *forms[k], pace,
                                                                k == len(SHOWCASE) - 1), daemon=True)
                       for k in range(len(forms))]
            for t in threads:
                t.start()
                time.sleep(pace / 2)
            while True:
                time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        if own:
            workers.stop_all()


def _no_record() -> None:
    """The demo's ends go in a log of their own, never the checkout's record of what didn't go through (not_sent)."""
    import tempfile

    from apply import not_sent

    not_sent.LOG = Path(tempfile.mkdtemp(prefix="apply-demo-")) / not_sent.LOG.name


def links() -> list[str]:
    """The real posting link of each form the class demo fills, in its order: what `apply app --demo` queues."""
    return [json.loads((_saved(form) / "page.har").read_text(encoding="utf-8"))["log"]["entries"][0]["request"]["url"]
            for form, _, _ in [*SHOWCASE, REFUSED]]


def queued() -> dict[str, dict]:
    """What WorkIt's queue would say of each demo link (dashboard.QUEUED_JOB): its company, title and logo's domain."""
    return {link: {"company": company, "title": role, "company_domain": DOMAINS[company]}
            for link, (_, company, role) in zip(links(), [*SHOWCASE, REFUSED], strict=True)}


def named(link: str) -> dict:
    """A demo link's name and logo, for the queue's rows while it waits to start (Bridge's `name`)."""
    return queued().get(link, {})


def matches() -> list[dict]:
    """The demo's jobs as Find jobs' first cards (app_window.Bridge's `pinned`), so a pick of them starts the demo:
    the showcase's, never the one whose site refused it."""
    posted = [time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - hours * 3600)) for hours in (5, 9, 14, 20)]
    return [{"url": link, **job, "logo_url": None, "id": f"demo-{k}", "page": link, "auto_apply": True,
             "applied": False, "match": 97 - 3 * k, "job_type": "internship", "experience_level": "student",
             "start_term": "Summer 2027", "min_years_experience": 0, "posted_at": posted[k], "salary": None,
             "salary_currency": "USD", "salary_period": "hour", **CARDS[job["company"]]}
            for k, (link, job) in enumerate(list(queued().items())[:len(SHOWCASE)])]


# What each demo job's Find jobs card says: where and how it is worked (its saved page's own), a typical intern pay, and
# why it fits the student (`highlights`, as WorkIt's match explains a score).
def _fit(*met: str, weigh: str = "") -> list[dict]:
    return [{"text": text, "met": True} for text in met] + ([{"text": weigh, "met": False}] if weigh else [])


CARDS = {
    "Immuta": {"location": "Columbus, OH", "location_label": "Columbus, OH", "work_style": "hybrid",
               "salary_min": 35, "salary_max": 45, "highlights": _fit("Python and SQL", "Backend APIs", "Cloud data work")},
    "Shield AI": {"location": "San Diego, CA", "location_label": "San Diego, CA", "work_style": "onsite",
                  "salary_min": 40, "salary_max": 50, "highlights": _fit("C++ on embedded systems", "Autonomy and robotics",
                                                                          weigh="On-site in San Diego")},
    "Belvedere Trading": {"location": "Chicago, IL", "location_label": "Chicago, IL", "work_style": "onsite",
                          "salary_min": 50, "salary_max": 60, "highlights": _fit("C++ and Python", "Low-latency systems",
                                                                                 "Strong CS coursework")},
    "Hermeus": {"location": "Atlanta, GA", "location_label": "Atlanta, GA", "work_style": "onsite",
                "salary_min": 30, "salary_max": 40, "highlights": _fit("Flight-adjacent firmware (C++)", "Robotics teams",
                                                                       weigh="Relocation to Atlanta")},
}


# Names the room knows: Find jobs shows WorkIt's internships at these alone in the demo (`shows`).
KNOWN = {"Google", "Meta", "Apple", "Amazon", "Microsoft", "NVIDIA", "Nvidia", "Netflix", "Stripe", "Databricks", "Rivian",
         "Rivian and Volkswagen Group Technologies", "Epic Games", "DocuSign", "Honeywell", "Nokia", "Keysight Technologies",
         "Johns Hopkins Applied Physics Laboratory", "Applied Intuition", "Palantir", "Tesla", "SpaceX", "Anduril",
         "Ramp", "Figma", "Datadog", "Snowflake", "Salesforce", "Adobe", "IBM", "Intel", "AMD", "Qualcomm", "Cisco",
         "Uber", "Lyft", "Airbnb", "Coinbase", "Robinhood", "Two Sigma", "Jane Street", "Citadel", "Bloomberg",
         "Capital One", "JPMorgan Chase", "Goldman Sachs", "Lockheed Martin", "Northrop Grumman", "Boeing", "Disney",
         "Spotify", "Pinterest", "Snap", "LinkedIn", "Oracle", "Twilio", "Shopify", "Duolingo", "Scale AI", "OpenAI",
         "Anthropic", "Visa", "Mastercard", "PayPal", "McDonald's", "Sezzle", "Plaid", "Notion", "Cloudflare", "MongoDB",
         "Atlassian", "Dropbox", "Reddit", "Roblox", "Zoom", "Okta", "Palo Alto Networks", "CrowdStrike", "Workday"}


def shows(job: dict) -> bool:
    """Whether Find jobs shows one of WorkIt's jobs in the demo: an internship, not a PhD's, at a name in KNOWN."""
    title = str(job.get("title") or "").lower()
    return job.get("company") in KNOWN and ("intern" in title or "co-op" in title) and "phd" not in title


def in_app(links: list[str], show: Callable[..., None], jobs: dict[str, str] | None = None,
           pace: float = 2.0, kind: str = "testing") -> None:
    """The class demo inside WorkIt Auto Apply's own window (`apply app --demo`): Start runs the showcase's saved
    forms of the demo links picked (`jobs` goes unused), every one when none was, on a board the window shows like
    any run's. It stays till Stop, so the room can look at every form once all have ended."""
    from apply import app_window
    from apply.dashboard import Dashboard
    from apply.plain.tile import PortFrames

    _no_record()
    profile = _student_profile()
    forms = picked(links)
    workers = PlainWorkers(kind=kind)
    stopped = threading.Event()
    try:
        running = [workers.launch(k) for k in range(len(forms))]
        with PortFrames(len(forms), workers.bridge.connection) as frames, \
                Dashboard(len(forms), frames, notify=app_window.notify, badge=app_window.badge, serve=False,
                          answer=lambda item, question, answer: f"Saved for this demo: {answer}") as board:
            board.stopping(lambda **_: stopped.set())
            board.run(mode="rehearsal")
            for k, (form, company, role) in enumerate(forms):
                board.update(k, company=company, role=role, status="filling", job_system=form.split("-")[0],
                             doing="Opening the application")
            show(board)
            board.logos(queued())  # after show, which hands the board the queue's own (none for the demo's links)
            for k in range(len(forms)):
                threading.Thread(target=_show_one, args=(board, running[k], k, *forms[k], pace,
                                                         forms[k][0] == ASKS, profile), daemon=True).start()
                time.sleep(pace / 2)
            stopped.wait()
    finally:
        workers.stop_all()


def picked(chosen: list[str]) -> list[tuple[str, str, str]]:
    """The demo's saved forms of the `chosen` links, in the order picked; the showcase's when none is the demo's."""
    by_link = dict(zip(links(), [*SHOWCASE, REFUSED], strict=True))
    return [by_link[link] for link in dict.fromkeys(chosen) if link in by_link] or list(SHOWCASE)


def _student_profile() -> ApplicantProfile | None:
    """The signed-in student's own profile from WorkIt, as a Start reads it; None (Test Person) when WorkIt doesn't
    answer, so the demo fills all the same."""
    from apply.home import HOME
    from apply.profile import load_policies
    from apply.student import profile_from_workit

    profile = ApplicantProfile({}, HOME, load_policies())
    try:
        profile_from_workit(profile)
    except Exception as error:
        print(f"Demo fills as Test Person: your WorkIt profile didn't come ({error})", flush=True)
        return None
    return profile


def _app_window(url: str) -> None:
    """Open `url` in a window of its own (Chrome's app mode, no tabs or address bar), and say where it is."""
    import subprocess

    print(f"Apply window: {url}", flush=True)
    subprocess.run(["open", "-na", "Google Chrome", "--args", f"--app={url}", "--window-size=1400,900"], check=False)


def _show_one(board, running, k: int, form: str, company: str, role: str, pace: float, asks: bool,
              profile: ApplicantProfile | None = None) -> None:
    """Worker `k`'s part of the showcase: open, fill, then end as the demo says (see showcase)."""
    system = form.split("-")[0]
    caption = {"company": company, "role": role, "job_system": system}
    with replay(_saved(form)) as (url, real_url):
        caption["posting_url"] = real_url
        try:
            page = PortPage.first(running.connection)
            page.goto(url)
            board.update(k, **caption, status="filling", doing="Reading the form's questions")
            time.sleep(pace)
            board.update(k, **caption, status="filling", doing="Filling every answer from your profile")
            _filled(page, form, url, real_url, profile, step=0.3)
            time.sleep(pace)
        except Exception as e:  # the job site's own failure, as it happened: shown on the tile and noted
            board.update(k, **caption, status="failed", why=f"{company}'s job site said: {e}")
            return
        if asks:
            board.update(k, **caption, status="ready to submit", again=True, missing=[ASKED], required={ASKED: True},
                         resume={"ok": True, "why": "Answer the question, and Apply goes on"})
            while True:  # the window's answer goes to this Worker (answered), then Resume goes on (resumed)
                board.answered(k)
                if board.resumed(k):
                    break
                time.sleep(0.5)
            board.update(k, **caption, status="filling", doing="Putting your answer in, then checking every field")
            time.sleep(pace)
        board.update(k, **caption, status="filling", verifying=True)
        time.sleep(pace)
        board.update(k, **caption, status="ready to submit", why="", again=True,
                     verification={"state": "verified", "flags": []})
        while not board.submit_asked(k):  # Submit in the window: the demo's form is a local copy, so nothing leaves
            time.sleep(0.5)
        board.update(k, **caption, status="submitted", why="Sent to the demo's copy of the form on this Mac",
                     verification={"state": "verified", "flags": []})
