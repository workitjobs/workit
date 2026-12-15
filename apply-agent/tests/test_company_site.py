"""The company's website for a job WorkIt gave no logo source (apply.company_site, KAN-871): read from its job board,
so the window draws its logo, not its initials. No network: each board is a fake page."""

import threading
import time

import pytest

from apply import company_site

STRAVA = "https://jobs.ashbyhq.com/Strava/96968b02-dde9-4e0d-b6a8-d2363f550126"
SCOUT = "https://job-boards.greenhouse.io/scoutspace/jobs/5489232008"
LOCKHEED = "https://lockheedmartin.eightfold.ai/careers/job/996477235549"
SCOUT_LOGO = "https://s8-recruiting.cdn.greenhouse.io/external_greenhouse_job_boards/logos/400/232/900/original/Scout.png"
PAGES = {
    "https://jobs.ashbyhq.com/Strava": '{"publicWebsite":"https://www.strava.com/","name":"Strava"}',
    "https://jobs.lever.co/BestEgg": '<div class="main-footer-text"><p><a href="http://www.bestegg.com">Home</a>',
    "https://job-boards.greenhouse.io/scoutspace": f'"logo":{{"href":null,"url":"{SCOUT_LOGO}"}}',
    "https://job-boards.greenhouse.io/workshop": '"logo":{"href":"https://useworkshop.com/hiring/","url":null}',
    "https://job-boards.greenhouse.io/arc": '"logo":{"href":null,"url":null}',
    "https://boards-api.greenhouse.io/v1/boards/arc/jobs?content=true": "See https://www.eeoc.gov/ and apply.",
    "https://icfcjb.fa.ocs.oraclecloud.com/hcmRestApi/resources/latest/recruitingCESites?onlyData=true":
        '{"items":[{"SiteName":"Careers","Link":"https://careers.honeywell.com/us/en"}]}',
    LOCKHEED: '<a href="https://jobs.lever.co/x">x</a> <a href="https://www.lockheedmartin.com/en-us/">LM</a>',
}


def board(url):
    if url not in PAGES:
        raise OSError("HTTP 404")
    return PAGES[url]


@pytest.mark.parametrize(("link", "company", "found"), [
    (STRAVA, "Strava", {"company_domain": "strava.com"}),
    ("https://jobs.lever.co/BestEgg/c29a9c21/apply", "Best Egg", {"company_domain": "bestegg.com"}),
    (SCOUT, "Scout Space", {"logo_url": SCOUT_LOGO}),
    ("https://job-boards.greenhouse.io/workshop/jobs/1", "Workshop", {"company_domain": "useworkshop.com"}),
    (LOCKHEED, "Lockheed Martin", {"company_domain": "lockheedmartin.com"}),
    ("https://icfcjb.fa.ocs.oraclecloud.com/hcmUI/CandidateExperience/en/sites/Aerospace/job/119718",
     "Honeywell Aerospace", {"company_domain": "honeywell.com"}),
    ("https://careers.withwaymo.com/jobs?gh_jid=8221198", "Waymo", {"company_domain": "withwaymo.com"}),
    ("https://job-boards.greenhouse.io/arc/jobs/2", "Arc", {}),
    ("https://www.linkedin.com/jobs/view/1", "Acme", {}),
])
def test_a_job_with_no_logo_source_takes_the_one_its_board_names(link, company, found):
    """Fault: a job WorkIt keeps no domain for (no longer listed, or sent in by link) shows its initials though its
    board names the company's site or logo; or a site the board names that isn't the company's (eeoc.gov, a hiring
    system) becomes its logo."""
    assert company_site.logo(link, company, board) == found


def test_each_board_is_read_once_and_a_failed_read_again():
    """Fault: every look at Applied reads each board again, or a board that didn't answer keeps no logo all session."""
    read, down = [], {"on": True}

    def fetch(url):
        read.append(url)
        if down["on"]:
            raise OSError("timed out")
        return board(url)

    jobs = [{"url": STRAVA, "company": "Strava"}, {"url": STRAVA + "x", "company": "Strava"}]
    assert company_site.fill([dict(job) for job in jobs], fetch) == jobs  # unread: as they were
    down["on"] = False
    read.clear()
    filled = company_site.fill([dict(job) for job in jobs] + [{"url": SCOUT, "company_domain": "scout.space"}], fetch)
    assert [job.get("company_domain") for job in filled] == ["strava.com", "strava.com", "scout.space"]
    company_site.fill([{"url": STRAVA, "company": "Strava"}], fetch)
    assert read.count("https://jobs.ashbyhq.com/Strava") == 1  # one read for both jobs of the board, then kept


def test_a_board_that_answers_slowly_never_holds_up_the_list_and_its_logo_shows_at_the_next_look(monkeypatch):
    """Fault: Find jobs, Apply and Applied wait for every board of their jobs, so a few that don't answer keep the whole
    list off the screen, at each look."""
    monkeypatch.setattr(company_site, "PATIENCE", 0.2)
    answers = threading.Event()

    def fetch(url):
        if url.endswith("/Strava"):
            answers.wait(5)
        return board(url)

    began = time.monotonic()
    jobs = company_site.fill([{"url": STRAVA, "company": "Strava"}, {"url": SCOUT, "company": "Scout Space"}], fetch)
    assert time.monotonic() - began < 2
    assert jobs[0].get("company_domain") is None and jobs[1]["logo_url"] == SCOUT_LOGO
    answers.set()
    assert company_site.fill([{"url": STRAVA, "company": "Strava"}], fetch)[0]["company_domain"] == "strava.com"


def refused(url):
    raise OSError("HTTP 403")


@pytest.mark.parametrize(("link", "company", "domain"), [
    ("https://job-boards.greenhouse.io/ecjobb/jobs/8230777", "CarGurus Early Careers", "cargurus.com"),
    ("https://job-boards.greenhouse.io/studentprogram/jobs/5286753007", "Student Program Job Board", "esri.com"),
    ("https://jobs.ashbyhq.com/saronic/60afb634-5515-4347-824a-3816735541c2/application", "Saronic", "saronic.com"),
    ("https://sonos.wd1.myworkdayjobs.com/sonos/job/Boston-MA/Intern_R1", "Sonos", "sonos.com"),
    ("https://asml.wd3.myworkdayjobs.com/en-US/asmlext1/job/San-Jose-CA-USA/Intern_J1", "ASML", "asml.com"),
])
def test_a_board_in_the_scrapers_checked_list_takes_its_checked_site(link, company, domain):
    """Fault: a board that names no site (a board titled "CarGurus Early Careers", an Ashby board that 404s, a Workday
    site that refuses plain reads) keeps its initials though the scraper's checked_websites.csv has its site, keyed by
    the board as the scraper keys it."""
    assert company_site.logo(link, company, refused) == {"company_domain": domain}
