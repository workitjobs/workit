"""The Workable Filler: has the Fill engine (apply.fill_engine) read a
Posting's Question set from the form API Workable's own page reads (no login),
fill the form, attach
the résumé and read every field back. Opening the form fresh and submitting stay here.

A repeating section (Education, Experience) is asked the way the planner reads
Workday's: "Education (entries)" is how many entries to add, and "Education 1 /
School" a field of one entry (the engine names them so).
"""

import re

from playwright.sync_api import Page

from apply import fill_engine, refused_submit
from apply.adapters import JobSite
from apply.confirmation import wait_for_confirmation
from apply.model import Answers, QuestionSet, Readback

SUBMIT = "button[data-ui=apply-button]"
# What Workable's page says once the application is sent.
SUBMITTED = re.compile(r"application has been submitted|thank you for applying", re.IGNORECASE)
# The cookie banner, which covers the form until it is answered.
CONSENT = "[data-ui=cookie-consent]"
SHOWN_WAIT = 30_000  # ms for a file to be stored


class WorkableFiller:
    def form_url(self, url: str) -> str:
        """The /apply page, where the form is. A posting link without /apply (the one WorkIt's
        Jobs page and Workable's own widget give) opens the job's overview, which has only a link
        to the form, so the Filler waited for a Submit that never showed (Perry Homes', live,
        2026-11-13: "waiting for button[data-ui=apply-button] to be visible")."""
        return (fill_engine.job_of(url) or {}).get("form") or url

    def question_set(self, url: str, site: JobSite) -> QuestionSet:
        return fill_engine.fetched_question_set(url, site)

    def fill(self, page: Page, questions: QuestionSet, answers: Answers) -> Readback:
        _fresh(page)
        return fill_engine.fill(page, "workable", questions, answers, {"uploadWait": SHOWN_WAIT})

    def fill_more(self, page: Page, questions: QuestionSet, answers: Answers, before: Readback) -> Readback:
        """`answers` more into the form `fill` filled, as it stands (KAN-1055: never fresh, which would lose that
        fill). The engine gets only their questions: given the whole Question set, it blanks each text field it isn't
        given whose value changed since it typed it, so a fix the student typed while WorkIt wrote went. The first
        fill's fields aren't read again, since the engine reads an entry's field only as it fills it: `before`
        stands."""
        return fill_engine.fill_more(page, "workable", questions, answers, before, {"uploadWait": SHOWN_WAIT},
                                     read_again=False, only_given=True)

    def submit(self, page: Page) -> None:
        """Press Submit and wait for Workable's confirmation. Its toast "Something went wrong. We are working on
        this, please try again later." (Digital Control, Infleqtion, live 2026-11-27) is its refusal: nothing went
        in, and it is handed over in its words."""
        before = refused_submit.site_errors(page)
        page.locator(SUBMIT).click()
        wait_for_confirmation(page, page.get_by_text(SUBMITTED).first.is_visible,
                              refused=lambda: refused_submit.new_site_error(page, before))


def _fresh(page: Page) -> None:
    """Open the form again with no draft restored into it: the engine forgets
    the unsent form Workable keeps in local storage, then the page reloads."""
    page.locator(SUBMIT).wait_for()
    fill_engine.forget_drafts(page, "workable")
    page.reload()
    _ready(page)


def _ready(page: Page) -> None:
    """Wait for the form. The cookie banner covers it whenever it shows, so
    its optional cookies are declined before any click it would block (the submit's)."""
    consent = page.locator(CONSENT)
    page.remove_locator_handler(consent)  # one handler, however often the form is filled on this page
    page.add_locator_handler(consent, lambda banner: banner.get_by_role("button", name="Decline all").click())
    page.locator(SUBMIT).wait_for()
