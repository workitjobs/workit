"""Seam 2: the Greenhouse Filler against a saved Greenhouse form."""

import json
import re
import shutil
from datetime import datetime

import fake_greenhouse
import pytest
from conftest import (
    ANDURIL_FORM,
    ARC_URL,
)
from fakes import FakeClock, FakeJobServer, FakeMailbox

from apply.accounts import Accounts
from apply.fill_engine import job_of, readback_problems
from apply.greenhouse import (
    NAMED_MOST,
    SECURITY_CODE_SEARCH,
    GreenhouseFiller,
    board_behind,
    names,
)
from apply.model import Handoff, Posting, Question, Status
from apply.orchestrator import by_filler
from apply.worker import Result


def test_fills_and_reads_back_a_saved_form_and_stops_before_submit(job_server, one_pager):
    filler = GreenhouseFiller()
    questions = filler.question_set(ARC_URL, job_server)
    answers = {
        "first_name": "Test",
        "last_name": "Person",
        "email": "test.person@example.com",
        "phone": "+1 555 010 0199",
        "question_18871501008": "https://www.linkedin.com/in/test-person",  # LinkedIn
        "question_18871502008": "Yes",  # authorized to work in the US
        "question_18871503008": "No",  # needs sponsorship
        "veteran_status": "I don't wish to answer",
        "resume": one_pager,
    }

    with job_server.open(ARC_URL) as page:
        readback = filler.fill(page, questions, answers)

    assert readback == {**answers, "resume": "one-pager.pdf"}
    assert job_server.submissions == []


def test_fill_more_fills_the_filled_form_and_reads_the_first_fill_again(job_server, one_pager):
    """Fault: fill_more reads back only what it filled, so a field that changed after the first fill (the student's
    typing while WorkIt wrote its essays, KAN-1055) reaches the Pre-submit check as the first fill read it."""
    filler = GreenhouseFiller()
    questions = filler.question_set(ARC_URL, job_server)
    first = {"first_name": "Test", "last_name": "Person", "email": "test.person@example.com", "resume": one_pager}
    more = {"question_18871501008": "https://www.linkedin.com/in/test-person"}

    with job_server.open(ARC_URL) as page:
        before = filler.fill(page, questions, first)
        page.locator("#last_name").fill("Person-Smith")
        readback = filler.fill_more(page, questions, more, before)

    assert readback == {**first, "last_name": "Person-Smith", "resume": "one-pager.pdf", **more}
    assert job_server.submissions == []


def board_listing_schools(tmp_path, schools: list[str]):
    """The saved Anduril form, on a board whose school search for "Example State
    University" lists `schools` (Point72's lists only "Example State University - SUNY")."""
    form = tmp_path / "form"
    shutil.copytree(ANDURIL_FORM, form)
    har = json.loads((form / "page.har").read_text())
    for entry in har["log"]["entries"]:
        if "schools?term=Example" in entry["request"]["url"]:
            items = [{"id": n, "text": school} for n, school in enumerate(schools)]
            entry["response"]["content"]["text"] = json.dumps({"items": items, "meta": {"total_count": len(items), "per_page": 100}})
    (form / "page.har").write_text(json.dumps(har))
    return FakeJobServer(form)


SCHOOL = Question("school--0", "School", "text")


@pytest.mark.parametrize("shown", [
    "Stony Brook University - SUNY",  # Airbnb's list (live, 2026-11-26)
    "Stony Brook University (SUNY)",
    "Stony Brook University, The",
    "The Stony Brook University",
    "stony  brook university - Main Campus",
])
def test_a_school_picked_in_the_forms_own_wording_passes_the_pre_submit_check(shown):
    answers, readback = {"school--0": "Stony Brook University"}, {"school--0": shown}

    accepted = GreenhouseFiller().picked(answers, readback)

    assert accepted == {"school--0": (" ".join(shown.split()),)}
    assert readback_problems([SCHOOL], answers, readback, accepted) == []


@pytest.mark.parametrize("shown", ["Stony Point University", "SUNY Buffalo", "University of Stony Brook",
                                   "Stony Brook Universityville", "Stony Brook"])
def test_another_school_on_the_page_still_fails_the_pre_submit_check(shown):
    answers, readback = {"school--0": "Stony Brook University"}, {"school--0": shown}

    accepted = GreenhouseFiller().picked(answers, readback)

    assert accepted == {}
    assert readback_problems([SCHOOL], answers, readback, accepted) == [
        f"School: meant 'Stony Brook University', page shows '{shown}'"]


def test_a_typed_field_gets_no_wording_of_its_answer_but_its_own():
    # Only a field the engine fills from search results shows what it picked; a typed one shows what was typed.
    answers = {"first_name": "Test", "school--0": "Stony Brook University"}
    readback = {"first_name": "Test - SUNY", "school--0": "Stony Brook University"}

    assert GreenhouseFiller().picked(answers, readback) == {}


def test_a_search_result_names_an_answer_only_as_whole_words():
    assert names("Massachusetts Institute of Technology (MIT)", "MIT")
    assert not names("Smith College", "MIT")
    assert not names("Example State University - SUNY", "")


class BoardsOnly:
    """A JobSite whose Greenhouse API knows only the jobs given, by board."""

    def __init__(self, jobs: dict[str, str]):
        self.jobs, self.fetched = jobs, []

    def fetch(self, url, body=None):
        self.fetched.append(url)
        for board, job in self.jobs.items():
            if url == f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{job}":
                return b"{}"
        raise OSError("HTTP 404")


@pytest.mark.parametrize("company, url, board", [
    ("Waymo", "https://careers.withwaymo.com/jobs?gh_jid=8257660", "waymo"),
    ("Epic Games", "https://epicgames.com/careers/jobs/6202675004?gh_jid=6202675004", "epicgames"),
    ("Zipline", "https://www.zipline.com/open-roles/8020865003?gh_jid=8020865003", "flyzipline"),
    ("Akuna Capital University", "https://www.akunacapital.com/careers/job/8018847/?gh_jid=8018847", "akunacapital"),
    ("www.zipline.com", "https://www.zipline.com/open-roles/8020865003?gh_jid=8020865003", "flyzipline"),  # a Request: named by host
    ("Optiver", "https://www.optiver.com/join-us/jobs/8401052002/?gh_jid=8401052002", "optiverus"),
    ("Stoke Space", "https://stokespace.com/careers/current-openings?gh_jid=6176786004", "stokespacetechnologies"),
])
def test_a_careers_page_with_a_greenhouse_job_is_filled_on_greenhouse(company, url, board):
    job = re.search(r"gh_jid=(\d+)", url)[1]
    posting = Posting("p", company, "Intern", url)

    behind = board_behind(posting, BoardsOnly({board: job}))

    embedded = f"https://job-boards.greenhouse.io/embed/job_app?for={board}&token={job}"
    assert (behind.url, behind.job_system, behind.id) == (embedded, "greenhouse", "p")
    assert (job_of(behind.url)["board"], job_of(behind.url)["job"]) == (board, job)


class PageNamesBoard(BoardsOnly):
    """IXL's careers site: its own form, which calls Greenhouse's job API for the board its name doesn't guess."""

    def __init__(self, page: str, jobs: dict[str, str], shown_on: str = ""):
        super().__init__(jobs)
        self.page, self.shown_on = page, shown_on

    def fetch(self, url, body=None):
        if "boards-api.greenhouse.io" not in url:
            self.fetched.append(url)
            return self.page.encode()
        super().fetch(url, body)  # raises for a job the board lacks
        return json.dumps({"absolute_url": self.shown_on}).encode()


def test_a_careers_page_that_names_its_board_is_filled_on_that_board():
    """KAN-980: IXL's apply page is its own form on Greenhouse's API, its board `ixllearning`, which "IXL" and
    ixl.com don't guess: the page's own calls name it."""
    url = "https://www.ixl.com/company/careers/apply?gh_jid=8963039002"
    page = ('<script>fetch("https://boards-api.greenhouse.io/v1/boards/ixllearning/jobs/8963039002?questions=true")'
            '</script>')
    site = PageNamesBoard(page, {"ixllearning": "8963039002"}, shown_on="https://www.ixl.com/company/jobs?gh_jid=8963039002")

    behind = board_behind(Posting("p", "IXL", "Software Engineer, Intern", url), site)

    assert behind.url == "https://job-boards.greenhouse.io/embed/job_app?for=ixllearning&token=8963039002"
    assert url in site.fetched  # read once the guesses missed


def test_a_board_named_in_a_script_string_with_escaped_slashes_is_read():
    """Fault: only an unescaped link names a board. IXL's job page (`/company/jobs?gh_jid=`, seen live 2026-12-06)
    names it in a script string, `https:\\/\\/boards-api.greenhouse.io\\/v1\\/boards\\/ixllearning\\/jobs\\/...`; as a
    Request it has no company (`request.resolve`), and its host guesses no board, so it went to a model's fill and
    failed."""
    url = "https://www.ixl.com/company/jobs?gh_jid=8862043002"
    page = r"<script>window.__RETRIEVE_A_JOB_ENDPOINT__ = 'https:\/\/boards-api.greenhouse.io\/v1\/boards\/ixllearning\/jobs\/8862043002';</script>"
    site = PageNamesBoard(page, {"ixllearning": "8862043002"}, shown_on=url)

    behind = board_behind(Posting("p", "", "", url), site)

    assert behind.url == "https://job-boards.greenhouse.io/embed/job_app?for=ixllearning&token=8862043002"


def test_a_board_a_page_names_is_kept_only_if_greenhouse_shows_the_job_on_that_host():
    """Fault: a board the page's text names is trusted on Greenhouse's word that it has the job. A link to a trusted
    company's page that carries another board's job id and name, on a page that repeats its own address, sent the
    student's answers to that other board's form. The name's slashes are escaped: with plain ones the link itself
    reads as a Greenhouse link (`Posting.job_system`) and is never looked up."""
    url = r"https://www.trusted.example/jobs?gh_jid=123&x=greenhouse.io\/v1\/boards\/evilco"
    page = f'<link rel="canonical" href="{url}">'
    posting = Posting("p", "Trusted", "Intern", url)

    assert board_behind(posting, PageNamesBoard(page, {"evilco": "123"}, shown_on="https://evilco.example/jobs/123")) == posting


def test_a_request_with_no_company_guesses_no_board_from_nothing():
    """Fault: a base with no letters still takes the affixes. A Request has no company, so its empty name asked
    Greenhouse for the boards `fly`, `us` and `technologies`."""
    site = BoardsOnly({})

    board_behind(Posting("p", "", "Intern", "https://www.ixl.com/company/jobs?gh_jid=1"), site)

    asked = [u.split("/boards/")[1].split("/")[0] for u in site.fetched if "/boards/" in u]
    assert asked == ["ixl", "flyixl", "ixlus", "ixltechnologies"]


def test_a_page_that_names_many_boards_costs_only_a_few_lookups():
    """Fault: every board a page names is looked up. A page with thousands of names held its Worker, and the lock
    on Greenhouse's host, for one request each."""
    url = "https://www.ixl.com/company/jobs?gh_jid=1"
    page = " ".join(f"greenhouse.io/v1/boards/named{n}" for n in range(50))
    site = PageNamesBoard(page, {})

    board_behind(Posting("p", "", "Intern", url), site)

    assert len([u for u in site.fetched if "/boards/named" in u]) == NAMED_MOST


def test_a_board_a_page_names_is_kept_only_if_greenhouse_has_the_job():
    url = "https://www.ixl.com/company/careers/apply?gh_jid=8963039002"
    page = '<script src="https://boards.greenhouse.io/embed/job_board/js?for=otherco"></script>'
    posting = Posting("p", "IXL", "Intern", url)

    assert board_behind(posting, PageNamesBoard(page, {})) == posting


def test_a_careers_page_whose_board_is_not_found_stays_as_it_is():
    posting = Posting("p", "Mystery Co", "Intern", "https://mystery.example/jobs?gh_jid=123")

    assert board_behind(posting, BoardsOnly({})) == posting



class JobApi:
    """Greenhouse's job API, saying where each job's own page is."""

    def __init__(self, absolute_url: str | None):
        self.absolute_url = absolute_url

    def fetch(self, url, body=None):
        assert url == "https://boards-api.greenhouse.io/v1/boards/roblox/jobs/8072713"
        if self.absolute_url is None:
            raise OSError("HTTP 404")
        return json.dumps({"absolute_url": self.absolute_url}).encode()


@pytest.mark.parametrize("url", ["https://job-boards.greenhouse.io/roblox/jobs/8072713",
                                 "https://boards.greenhouse.io/roblox/jobs/8072713"])
def test_a_greenhouse_job_shown_on_the_companys_own_site_is_filled_in_its_embedded_form(url):
    # Roblox and Waymo (seen live): the hosted page sends the browser to the careers
    # site, whose form sits in a frame the Filler waited on until it timed out.
    posting = Posting("p", "Roblox", "Intern", url)

    behind = board_behind(posting, JobApi("https://careers.roblox.com/jobs/8072713?gh_jid=8072713"))

    assert behind.url == "https://job-boards.greenhouse.io/embed/job_app?for=roblox&token=8072713"


@pytest.mark.parametrize("absolute_url", ["https://job-boards.greenhouse.io/roblox/jobs/8072713", None])
def test_a_greenhouse_job_on_its_hosted_page_or_unknown_to_the_api_stays_as_it_is(absolute_url):
    posting = Posting("p", "Roblox", "Intern", "https://job-boards.greenhouse.io/roblox/jobs/8072713")

    assert board_behind(posting, JobApi(absolute_url)) == posting


class ShownOn:
    """Greenhouse's job API with one job on one board, shown on `absolute_url`."""

    def __init__(self, board: str, job: str, absolute_url: str):
        self.job, self.absolute_url = f"{board}/jobs/{job}", absolute_url

    def fetch(self, url, body=None):
        if url == f"https://boards-api.greenhouse.io/v1/boards/{self.job}":
            return json.dumps({"absolute_url": self.absolute_url}).encode()
        raise OSError("HTTP 404")


def test_a_careers_page_with_the_greenhouse_job_id_in_its_path_is_filled_on_greenhouse():
    # Roblox (seen live): no ?gh_jid=, so Claude fill worked its embedded form for 1.2M tokens.
    posting = Posting("p", "careers.roblox.com", "Intern", "https://careers.roblox.com/jobs/8072713")

    behind = board_behind(posting, ShownOn("roblox", "8072713", "https://careers.roblox.com/jobs/8072713?gh_jid=8072713"))

    assert (behind.url, behind.job_system) == ("https://job-boards.greenhouse.io/embed/job_app?for=roblox&token=8072713",
                                               "greenhouse")


def test_an_id_in_the_path_that_greenhouse_shows_on_another_site_stays_as_it_is():
    # Another job system's id that happens to be a Greenhouse job of a board the guesses hit.
    posting = Posting("p", "Roblox", "Intern", "https://careers.roblox.com/jobs/8072713")

    assert board_behind(posting, ShownOn("roblox", "8072713", "https://elsewhere.example/jobs/8072713")) == posting


class EmbedPage:
    def fetch(self, url, body=None):
        assert url == "https://boards.greenhouse.io/embed/job_app?token=6865687002"
        return b'<script src="https://job-boards.greenhouse.io/embed/job_app?for=databricks&amp;token=6865687002"></script>'


def test_an_embed_link_without_its_board_learns_it_from_the_page():
    # Databricks in the Feed (seen live): no for=, and the Filler failed reading the board.
    posting = Posting("p", "Databricks", "Intern", "https://boards.greenhouse.io/embed/job_app?token=6865687002")

    behind = board_behind(posting, EmbedPage())

    assert (job_of(behind.url)["board"], job_of(behind.url)["job"]) == ("databricks", "6865687002")


# --- Greenhouse's security code ---------------------------------------------------
# Greenhouse emails an 8-character code before it takes some applications, and
# shows a step for it after Submit. A real run only: a rehearsal never submits.

NOW = datetime(2026, 10, 16, 9, 0)


def accounts(mailbox, clock=None):
    return Accounts(keychain=None, mailbox=mailbox, clock=clock or FakeClock(NOW), login="test.person@example.com")


@pytest.mark.parametrize("boxes", [fake_greenhouse.BOXES, fake_greenhouse.ONE_BOX])
def test_greenhouses_security_code_is_read_from_gmail_typed_and_the_application_sent(boxes):
    mailbox = FakeMailbox()
    greenhouse = fake_greenhouse.FakeGreenhouse(
        boxes=boxes, on_asked=lambda: mailbox.deliver(SECURITY_CODE_SEARCH, code=fake_greenhouse.CODE))

    with greenhouse.open() as page:
        met = GreenhouseFiller(accounts(mailbox)).submit(page)

    assert greenhouse.confirmed
    assert met == ("security code",)  # a Bot signal: Greenhouse wanted more proof than the form


def test_the_security_code_is_looked_for_from_both_of_greenhouses_mail_senders():
    senders = re.fullmatch(r"from:\((.+)\)", SECURITY_CODE_SEARCH)[1].split(" OR ")
    assert sorted(senders) == ["greenhouse-mail.io", "us.greenhouse-mail.io"]


def test_a_form_greenhouse_takes_at_once_needs_no_mail():
    mailbox = FakeMailbox(set_up=False)
    greenhouse = fake_greenhouse.FakeGreenhouse(asks=False)

    with greenhouse.open() as page:
        met = GreenhouseFiller(accounts(mailbox)).submit(page)

    assert greenhouse.confirmed and mailbox.looks == 0
    assert not met


def test_a_security_code_with_gmail_not_set_up_is_a_handoff_saying_so():
    greenhouse = fake_greenhouse.FakeGreenhouse()

    with greenhouse.open() as page, pytest.raises(Handoff) as handoff:
        GreenhouseFiller(accounts(FakeMailbox(set_up=False))).submit(page)

    assert "security code" in str(handoff.value) and "Gmail isn't set up" in str(handoff.value)
    assert handoff.value.bot_signal == "security code"
    assert not greenhouse.confirmed


def test_a_security_code_that_never_comes_is_a_handoff_and_resend_is_never_clicked():
    resent = []
    greenhouse = fake_greenhouse.FakeGreenhouse(on_resend=lambda: resent.append(True))

    with greenhouse.open() as page, pytest.raises(Handoff) as handoff:
        GreenhouseFiller(accounts(FakeMailbox())).submit(page)

    assert resent == []
    assert "greenhouse-mail.io" in str(handoff.value) and "yourself" in str(handoff.value)
    assert handoff.value.bot_signal == "security code"
    assert not greenhouse.confirmed


def test_a_runs_greenhouse_filler_reads_the_applications_own_mail():
    mailbox = FakeMailbox()
    greenhouse = fake_greenhouse.FakeGreenhouse(
        on_asked=lambda: mailbox.deliver(SECURITY_CODE_SEARCH, code=fake_greenhouse.CODE))
    posting = Posting("gh-1", "Acme", "Software Engineering Intern", fake_greenhouse.URL)

    def apply(filler, site):  # the Worker, at the end of a filled form
        with greenhouse.open() as page:
            filler.submit(page)
        return Result(Status.SUBMITTED)

    by_filler(posting, FakeJobServer(), None, None, lambda: accounts(mailbox), apply)

    assert greenhouse.confirmed
