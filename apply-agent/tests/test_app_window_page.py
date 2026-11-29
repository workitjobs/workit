"""The window's page shim (app_window.SHIM) in Chromium, with Playwright in pywebview's place: the page's fetch, its
/frames stream and its file links reach the real Bridge (KAN-858). The app runs it in WKWebView. Opens Chromium: run
on a Mac, not in CI."""

from playwright.sync_api import sync_playwright
from test_app_window import JPEG, OneFrame

from apply import app_window, workit
from apply.app_window import Bridge
from apply.dashboard import Dashboard
from apply.workit import WorkIt

# pywebview's window.pywebview.api, played by one exposed function, put in once the page has loaded, as pywebview does.
PYWEBVIEW = """window.pywebview = {api: new Proxy({}, {get: (_, name) => (...args) => window.__bridge(name, args)})};
dispatchEvent(new Event('pywebviewready'));"""


def test_the_pages_requests_frames_and_file_links_go_through_the_bridge(tmp_path, monkeypatch):
    """Fault: the shim leaves a request, the /frames stream or a file link on the page's own (no) server."""
    monkeypatch.setattr(app_window, "FRAMES_WAIT", 0.1)
    sent = tmp_path / "resume.pdf"
    sent.write_bytes(b"%PDF-1.4")
    opened = []
    with Dashboard(1, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        board.update(0, files=[{"label": "Resume", "path": str(sent)}])
        bridge = Bridge(board, WorkIt(workit.LIVE), opened.append)
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.route("**/*", lambda route: route.abort())  # the page's web font: no test reaches past loopback
        page.expose_function("__bridge", lambda name, args: getattr(bridge, name)(*args))
        page.set_content(app_window.page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)

        assert "tiles" in page.evaluate("fetch('/state').then(r => r.json())")
        assert page.evaluate("fetch('/start', {method: 'POST', body: TOKEN}).then(r => r.status)") == 204
        # The page's own reader of /frames draws tile 0's frame.
        page.wait_for_function("document.getElementById('frame-0').src.startsWith('blob:')", timeout=5000)
        size = page.evaluate("fetch(document.getElementById('frame-0').src).then(r => r.arrayBuffer()).then(b => b.byteLength)")
        assert size == len(JPEG)
        page.evaluate("""() => { const a = document.createElement('a'); a.href = '/file/0/0'; a.textContent = 'View';
                                 document.body.append(a); a.click(); }""")
        page.wait_for_timeout(300)
        assert opened == [sent.as_uri()]
        browser.close()


def test_the_apps_own_pages_run_without_a_script_error(monkeypatch):
    """Fault: a script error in a page of the app's own (a line break inside a string, say), which leaves its buttons
    dead: the sign-in, first run, the student page with the queue and the usage line, and Settings with its Report a
    Problem form."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    errors = []
    answers = {
        "first_run": {"step": "seed", "lines": ["Now: Turn on Developer mode."], "running": True, "waiting": True,
                      "failed": ""},
        "queue": [{"url": "https://jobs.lever.co/acme/1", "company": "Acme", "title": "Intern"}],
        # Find jobs, where the page opens (KAN-882), as Bridge.matches answers.
        "matches": {"jobs": [], "more": False, "empty_bank": False},
        "usage": {"used": 72000, "cap": 80000, "resets_at": "2026-11-16T00:00:00Z"},
        "status": {"running": False, "said": ""},
        "settings_state": {"workers": 3, "automatic": 2, "claude": {
            "best": True, "login": "your setup token in Keychain", "dropped": "Opus paused: near the 5-hour limit."}},
        "legal": {"license": "WorkIt Auto Apply: End User License Agreement", "notices": True},
        "review_report": {"parts": ["Your words"]},
        "send_report": {"said": "Sent. WorkIt keeps your report until its problem is fixed, then deletes it."},
    }
    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE))  # the page's own requests (its state poll) get real answers
        browser = playwright.chromium.launch()
        pages = []
        for html in (app_window.SIGN_IN, app_window.FIRST_RUN, app_window.student_page(board), app_window.SETTINGS):
            page = browser.new_page()  # a page each, as the window loads each one anew
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.route("**/*", lambda route: route.abort())
            page.expose_function("__bridge", lambda name, args: bridge.request(*args) if name == "request"
                                 else answers.get(name, {}))
            page.set_content(html, wait_until="domcontentloaded")
            page.evaluate(PYWEBVIEW)
            pages.append(page)
        sign_in, first_run, queue, settings = pages
        # What signing in agrees to is one click away, and Back finds the sign-in as it was left.
        sign_in.click("#start")
        sign_in.wait_for_selector("#code", state="visible", timeout=5000)
        sign_in.click(".agree a")
        sign_in.wait_for_function("document.getElementById('license-text').textContent.includes('License Agreement')",
                                  timeout=5000)
        assert sign_in.is_visible("#legal") and not sign_in.is_visible("#start")
        # Fault: Back scrolled off the window with the page, which left no way out in sight.
        sign_in.evaluate("scrollTo(0, document.body.scrollHeight)")
        assert 0 <= sign_in.locator("#legal-back").bounding_box()["y"] < 100
        sign_in.click("#legal-back")
        assert sign_in.is_visible("#code") and not sign_in.is_visible("#legal")
        first_run.wait_for_function("!document.getElementById('seed').hidden", timeout=5000)
        assert first_run.inner_text("#seed-lines") == "Now: Turn on Developer mode."
        assert first_run.is_visible("#seed-again") and not first_run.is_visible("#seed-start")
        queue.click("text=Your queue · paste a link")  # the queue is a click away from Find jobs
        queue.wait_for_selector("text=What should we apply to?", timeout=5000)
        queue.wait_for_selector("text=Intern", timeout=5000)
        assert queue.is_visible("text=Start applying to 1 job")
        # The Usage cap in words, never in tokens.
        queue.wait_for_selector("text=You're close to today's limit.", timeout=5000)
        assert "72" not in queue.inner_text("main")
        assert queue.is_visible("text=Settings")
        # An edit from the page, with the token it was served, gets past the route's check to the route itself.
        sent = """token => fetch('/fill-again', {method: 'POST', headers: {'X-Apply-Token': token},
                                                  body: JSON.stringify({id: 'tile-0'})}).then(r => r.status)"""
        assert queue.evaluate(sent, "not the token") == 403
        assert queue.evaluate(f"({sent})(window.APPLY_TOKEN)") != 403
        settings.wait_for_function("document.getElementById('workers').value === '3'", timeout=5000)
        assert settings.inner_text("#workers-auto") == "Automatic (2 for this Mac)"
        assert settings.locator("#workers option").all_inner_texts()[1:] == ["1", "2", "3", "4"]  # four by choice
        assert not settings.is_visible("#remove-confirm")
        settings.click("text=Terms and Privacy")
        settings.wait_for_selector("#notices", state="visible", timeout=5000)
        assert not settings.is_visible("#workers")
        settings.click("#legal-back")
        assert settings.is_visible("#workers")
        assert settings.is_checked("#best")
        assert settings.inner_text("#claude-login") == "Claude signs in with your setup token in Keychain."
        assert settings.inner_text("#claude-dropped") == "Opus paused: near the 5-hour limit."
        settings.click("#remove")
        # One press only asks, saying what goes; Cancel puts the button back, and nothing was removed.
        assert "Keychain" in settings.inner_text("#remove-confirm") and not settings.is_visible("#remove")
        settings.click("#remove-cancel")
        assert settings.is_visible("#remove") and not settings.is_visible("#remove-confirm")
        # Report a problem: what goes is shown before Send Report, and a changed answer is shown again first.
        settings.fill("#report-note", "The window froze.")
        settings.click("#report button")
        settings.wait_for_selector("#report-send", state="visible", timeout=5000)
        assert settings.inner_text("#report-parts") == "Your words"
        settings.fill("#report-note", "The window froze twice.")
        assert not settings.is_visible("#report-send")
        settings.click("#report button")
        settings.click("#report-send")
        settings.wait_for_function("document.getElementById('report-said').textContent.startsWith('Sent.')",
                                   timeout=5000)
        assert not settings.is_visible("#report-send") and settings.input_value("#report-note") == ""
        browser.close()
    assert errors == []


def test_report_a_problem_on_an_applications_row_reviews_and_sends_with_its_id(monkeypatch):
    """Fault: the card's report reviewed without its Application's id, sent with no Review Report or under another
    id, or a changed answer sent without being shown again."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    answers = {"review_report": {"parts": ["Your words", "Which application: Acme, Intern"]},
               "send_report": {"said": "Sent. WorkIt keeps your report until its problem is fixed, then deletes it."}}
    calls, errors = [], []
    with Dashboard(1, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        board.update(0, company="Acme", role="Intern", application_id="gh-1", status="failed",
                     posting_url="https://boards.greenhouse.io/acme/jobs/1")
        bridge = Bridge(board, WorkIt(workit.LIVE))

        def call(name, args):
            if name == "request":
                return bridge.request(*args)
            if name in answers:
                calls.append([name, *args])
            return answers.get(name, {})

        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", call)
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        page.click("text=Report a problem", timeout=5000)  # the "Didn't go through" row's
        page.select_option("select", "answer")  # apply.report's categories, put in the page
        page.fill("textarea", "It picked the wrong school.")
        page.click("text=Review Report")
        page.wait_for_selector("text=Which application: Acme, Intern", timeout=5000)
        page.fill("textarea", "It picked the wrong school twice.")
        assert not page.is_visible("text=Send Report")  # a changed answer is shown again first
        page.click("text=Review Report")
        page.click("text=Send Report")
        page.wait_for_selector("text=Sent. WorkIt keeps your report", timeout=5000)
        browser.close()
    assert calls == [["review_report", "answer", "It picked the wrong school.", False, "gh-1", True],
                     ["review_report", "answer", "It picked the wrong school twice.", False, "gh-1", True],
                     ["send_report", "gh-1"]]
    assert errors == []


def test_a_logo_that_fails_to_load_falls_back_to_the_next_source_then_to_initials(monkeypatch):
    """Fault: a broken image in a queue row, or the initials kept when the scraper's logo loads (KAN-871)."""
    import base64

    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    logo = "https://logos.example/acme.png"
    png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")
    queue = [{"url": "https://jobs.lever.co/acme/1", "company": "Acme", "title": "Intern", "logo_url": logo,
              "company_domain": "acme.com"},
             {"url": "https://jobs.lever.co/beta/1", "company": "Beta", "title": "Analyst", "logo_url": None,
              "company_domain": "beta.com"}]
    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE))
        browser = playwright.chromium.launch()
        page = browser.new_page()
        # Brandfetch (and every other host) unreachable; only the scraper's logo for Acme loads.
        page.route("**/*", lambda route: route.fulfill(body=png, content_type="image/png") if route.request.url == logo
                   else route.abort())
        page.expose_function("__bridge", lambda name, args: bridge.request(*args) if name == "request"
                             else {"queue": queue, "matches": [], "status": {"running": False, "said": ""}}.get(name, {}))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        page.click("text=Your queue · paste a link")  # the page opens on Find jobs (KAN-882)
        page.wait_for_selector("text=Analyst", timeout=5000)
        page.wait_for_function(f"""[...document.images].some(i => i.src === {logo!r} && i.naturalWidth > 0
                                   && !i.className.includes('opacity-0'))""", timeout=5000)
        page.wait_for_function("document.images.length === 1", timeout=5000)  # Beta's failed Brandfetch icon: gone
        beta = page.locator("label", has_text="Analyst")
        assert beta.locator("span[aria-hidden]").inner_text() == "B"
        browser.close()


def test_open_cover_letter_on_a_flagged_held_form_opens_the_pdf_it_was_given(tmp_path, monkeypatch):
    """Fault: a Check card flags the cover letter WorkIt wrote ("names Rippling, another company") with no way to read
    the very PDF the form was sent, or its button opens another file or none."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    resume, letter = tmp_path / "Resume.pdf", tmp_path / "Cover_Letter.pdf"
    resume.write_bytes(b"%PDF-1.4 resume")
    letter.write_bytes(b"%PDF-1.4 letter")
    opened, errors = [], []
    with Dashboard(1, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        board.update(0, company="ENFOS", role="Intern", status="held", posting_url="https://jobs.lever.co/enfos/1",
                     files=[{"label": "Resume", "name": resume.name, "path": str(resume)},
                            {"label": "Cover Letter", "name": letter.name, "path": str(letter)}],
                     verification={"state": "flagged", "flags": [
                         {"field": "Cover Letter", "why": "names Rippling, another company", "holds": True}]})
        bridge = Bridge(board, WorkIt(workit.LIVE), opened.append)
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", lambda name, args: getattr(bridge, name)(*args)
                             if name in ("request", "open") else {})
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        page.click("text=Open cover letter", timeout=5000)
        page.wait_for_timeout(300)
        browser.close()
    assert opened == [letter.as_uri()]
    assert errors == []


def test_find_jobs_goes_through_every_page_under_the_filters_picked(monkeypatch):
    """Fault: Find jobs stops at its first page, shows a job twice, reads the next page under other filters, loses the
    list on the way back, or lets a job Auto Apply can't fill be picked."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    feed = [{"id": f"j{n}", "url": f"https://jobs.lever.co/acme/{n}", "page": f"https://workitjobs.ai/jobs/j{n}",
             "company": "Acme", "title": f"Intern {n}", "auto_apply": n != 1, "match": 90, "job_type": "internship",
             "highlights": [{"text": "Uses 4 of your skills", "met": True}]} for n in range(120)]
    asked, started, errors, stages = [], [], [], {"j3": "queued"}
    options = iter([{"error": "timed out"}])  # WorkIt's lists fail the first time they are read

    def matches(filters, sort, offset, size):
        asked.append(({name: values for name, values in filters.items() if values}, sort, offset))
        live = [job for job in feed if stages.get(job["id"]) != "saved"]
        return {"jobs": live[offset:offset + size], "more": offset + size < len(live), "empty_bank": False}

    answers = {
        "queue": [], "applied": [], "status": {"running": False, "said": ""}, "stages": stages,
        "saved_filters": {"location": ["US-NY"]},
        "filter_options": {"locations": [{"code": "US", "label": "United States"}, {"code": "US-NY", "label": "New York"}],
                           "roles": [{"value": "data_engineer", "label": "Data Engineer"}], "start_terms": []},
        "count_matches": {"jobs": 4321},
    }
    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE))
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 820})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", lambda name, args: bridge.request(*args) if name == "request" else
                             matches(*args) if name == "matches" else
                             (started.append(args[0]), {"started": 1})[1] if name == "start" else
                             next(options, answers[name]) if name == "filter_options" else answers.get(name, {}))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        cards = page.locator("[data-job]")
        # A list of WorkIt's that couldn't be read offers to try again: never a filter dead for the rest of the day.
        page.click("button[aria-label^=Location]")
        page.click("text=Try Again")
        page.wait_for_selector("text=Country", timeout=5000)
        page.keyboard.press("Escape")
        assert page.is_visible("[data-job=j3] >> text=In your queue")
        page.wait_for_selector("[data-job=j49]", timeout=5000)
        assert asked == [({"auto_apply": ["true"], "location": ["US-NY"]}, "match", 0)]
        page.click("text=Load More Jobs")
        page.wait_for_selector("[data-job=j99]", timeout=5000)
        assert cards.count() == 100
        # The keyboard goes on from the first new job, whose title opens its own page on WorkIt.
        assert page.evaluate("document.activeElement.href") == "https://workitjobs.ai/jobs/j50"
        # Back from another page, the same list, with no read, and the picks and the hidden jobs with it.
        page.locator("[data-job=j5] >> text=Add to Auto Apply").click()
        page.locator("[data-job=j6] >> [aria-label^='Not interested']").click()
        page.click("text=Applied >> nth=0")
        page.click("text=Find jobs")
        page.wait_for_selector("[data-job=j99]", timeout=5000)
        assert len(asked) == 2 and page.is_visible("text=1 job ready") and not page.is_visible("[data-job=j6]")
        # Jobs saved on WorkIt, a View Job away, leave the list as the student comes back, and the next page skips none.
        stages.update({"j7": "saved", "j8": "saved"})
        page.locator("[data-job=j7] >> text=View Job").evaluate("a => a.addEventListener('click', e => e.preventDefault())")
        page.locator("[data-job=j7] >> text=View Job").click()
        page.evaluate("dispatchEvent(new Event('focus'))")
        page.wait_for_function("!document.querySelector('[data-job=j7]')", timeout=5000)
        page.locator("[data-job=j5] >> text=Added").click()
        page.click("text=Load More Jobs")
        page.wait_for_selector("[data-job=j119]", timeout=5000)
        assert cards.count() == 117 and page.is_visible("[data-job=j100]")  # 120, less 1 hidden and 2 saved
        stages.clear()
        asked[2:] = []
        # All Filters counts its draft, and Show reads the list under it.
        page.click("[aria-label^='All Filters']")
        # A row ticks by its words, pressed and let go as a hand does, and a chip pressed beside an open list takes.
        page.click("dialog >> text=Search a role")
        page.click("dialog label >> text=Data Engineer", delay=120)
        page.wait_for_selector("dialog >> [aria-label='Remove Data Engineer']", timeout=5000)
        page.click("dialog button:has-text('Hybrid')", delay=120)
        assert page.get_attribute("dialog button:has-text('Hybrid')", "aria-pressed") == "true"
        assert not page.is_visible("dialog input[placeholder='Search a role']")
        page.click("dialog button:has-text('Hybrid')")
        page.click("dialog >> [aria-label='Remove Data Engineer']")
        # Picks made and taken back are the filters there were: nothing is read for them.
        page.click("dialog button:has-text('Show')")
        page.wait_for_selector("dialog", state="detached", timeout=5000)
        assert cards.count() == 117 and asked[2:] == []
        page.click("[aria-label^='All Filters']")
        page.click("dialog >> text=Remote")
        page.wait_for_selector("text=Show 4,321 Jobs", timeout=5000)
        page.click("text=Show 4,321 Jobs")
        page.wait_for_function("!document.querySelector('[data-job=j99]')", timeout=5000)
        page.wait_for_selector("[data-job=j49]", timeout=5000)
        remote = {"auto_apply": ["true"], "location": ["US-NY"], "work_style": ["remote"]}
        assert asked[2:] == [(remote, "match", 0)]
        page.click("[aria-label='Sort by Best Match']")
        page.click("role=menuitemradio[name='Newest']")
        page.wait_for_selector("[data-job=j49]", timeout=5000)
        assert asked[3:] == [(remote, "newest", 0)]
        # A job Auto Apply can't fill opens its posting; it is never picked.
        assert page.locator("[data-job=j1] >> text=Apply Now").get_attribute("href") == feed[1]["url"]
        page.locator("[data-job=j1] aside").click()
        assert not page.is_visible("text=Start applying")
        page.locator("[data-job=j2] >> text=Add to Auto Apply").click()
        page.click("text=Start applying")
        page.wait_for_selector("text=Starting…", timeout=5000)
        assert started == [[feed[2]["url"]]]
        browser.close()
    assert errors == []
