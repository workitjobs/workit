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
    dead: the sign-in, first run, and the student page with the queue and the usage line."""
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
        "legal": {"license": "WorkIt Auto Apply: End User License Agreement", "notices": True},
    }
    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE))  # the page's own requests (its state poll) get real answers
        browser = playwright.chromium.launch()
        pages = []
        for html in (app_window.SIGN_IN, app_window.FIRST_RUN, app_window.student_page(board)):
            page = browser.new_page()  # a page each, as the window loads each one anew
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.route("**/*", lambda route: route.abort())
            page.expose_function("__bridge", lambda name, args: bridge.request(*args) if name == "request"
                                 else answers.get(name, {}))
            page.set_content(html, wait_until="domcontentloaded")
            page.evaluate(PYWEBVIEW)
            pages.append(page)
        sign_in, first_run, queue = pages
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
        assert queue.get_by_role("button", name="Account menu").is_visible()
        # An edit from the page, with the token it was served, gets past the route's check to the route itself.
        sent = """token => fetch('/fill-again', {method: 'POST', headers: {'X-Apply-Token': token},
                                                  body: JSON.stringify({id: 'tile-0'})}).then(r => r.status)"""
        assert queue.evaluate(sent, "not the token") == 403
        assert queue.evaluate(f"({sent})(window.APPLY_TOKEN)") != 403
        browser.close()
    assert errors == []


def test_the_header_is_the_windows_bar_with_room_for_its_buttons_and_moves_the_window(monkeypatch):
    """Fault: the header starts under the Mac's close, minimize and zoom buttons or runs past the smallest window, a
    press on a tab moves the window, or one on an empty part of the bar doesn't (on every page: the
    window has no title bar of its own)."""
    from apply import dashboard, title_bar

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    answers = {"queue": [], "applied": [], "matches": {"jobs": [], "more": False, "empty_bank": False},
               "todos": {"enabled": True, "todos": [], "scan": None}}  # the header at its fullest
    moves, errors = [], []
    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE))

        def call(name, args):
            if name == "drag_window":
                moves.append(args)
            return getattr(bridge, name)(*args) if name in ("request", "settings_state") else answers.get(name, {})

        browser = playwright.chromium.launch()

        def opened(html):
            page = browser.new_page(viewport={"width": 900, "height": 600})  # app_window.run's min_size
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.route("**/*", lambda route: route.abort())
            page.expose_function("__bridge", call)
            page.set_content(html, wait_until="domcontentloaded")
            page.evaluate(title_bar.page_script(52, "88px"))  # as macOS measures it; a user script in the app
            page.evaluate(PYWEBVIEW)
            return page

        def moved(page):
            page.evaluate("window.__bridge('status', [])")  # the bridge takes calls in order: every press is in by now
            return moves

        page = opened(app_window.student_page(board))
        page.wait_for_selector("nav >> text=To-dos", timeout=5000)
        box = page.locator("header").bounding_box()
        assert (box["y"], box["height"]) == (0, 52)
        assert page.locator("header button").first.bounding_box()["x"] == 88
        last = page.locator("header button").last.bounding_box()
        assert last["x"] + last["width"] <= 900
        page.mouse.click(40, 26)  # beside the Mac's buttons
        assert moved(page) == [[False]]
        page.mouse.dblclick(40, 26)
        assert moved(page) == [[False], [False], [True]]
        page.get_by_role("button", name="account menu").click()
        page.locator("header").dispatch_event("mousedown", {"button": 0, "clientX": 40, "clientY": 26, "bubbles": True})
        assert not page.get_by_role("menu").count()  # macOS takes the mouse from there: no click follows
        assert moved(page).pop() == [False]
        # The scroll bar runs the window's whole height, through the bar.
        page.locator("header").dispatch_event("mousedown", {"button": 0, "clientX": 900, "clientY": 20, "bubbles": True})
        page.click("nav >> text=Applied")
        page.mouse.click(40, 300)  # below the bar
        assert len(moved(page)) == 3
        sign_in = opened(app_window.SIGN_IN)
        sign_in.mouse.click(450, 20)
        sign_in.click("#start")
        assert len(moved(sign_in)) == 4
        browser.close()
    assert errors == []


def settings(page):
    """Opens Settings, from the profile menu."""
    page.get_by_role("button", name="account menu").click(timeout=5000)
    page.get_by_role("menuitem", name="Settings").click()


def test_the_profile_menu_says_who_is_signed_in_and_holds_settings_and_sign_out(monkeypatch):
    """Fault: the top bar's profile shows no photo or initials, or its menu another account, stays open past a press
    outside or Escape, or a Sign Out that was refused says nothing."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    pixel = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    who, photo = {"name": "Test Ada Person", "email": "test.person@example.com"}, [None]
    answers = {"queue": [], "matches": {"jobs": [], "more": False, "empty_bank": False},
               "sign_out": {"error": "A run is going: close its forms first."}}
    calls, errors = [], []
    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE))

        def call(name, args):
            calls.append(name)
            if name in ("request", "settings_state"):
                return getattr(bridge, name)(*args)
            return who if name == "account" else photo[0] if name == "photo" else answers.get(name, {})

        browser = playwright.chromium.launch()

        def opened():
            page = browser.new_page(viewport={"width": 1280, "height": 820})
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.route("**/*", lambda route: route.abort())
            page.expose_function("__bridge", call)
            page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
            page.evaluate(PYWEBVIEW)
            return page

        page = opened()
        profile = page.get_by_role("button", name="Test Ada Person, account menu")
        profile.wait_for(timeout=5000)
        assert profile.inner_text() == "TA" and not page.is_visible("text=test.person@example.com")
        assert not page.locator("nav").get_by_text("Settings").count()  # the menu's alone
        profile.click()
        assert page.is_visible("text=Test Ada Person") and page.is_visible("text=test.person@example.com")
        assert page.get_by_role("menuitem").all_inner_texts() == ["Settings", "Sign Out"]
        page.keyboard.press("Escape")
        assert not page.get_by_role("menu").count()
        # By keyboard: the arrows reach each row, around the end too.
        page.keyboard.press("Enter")
        for row in ("Settings", "Sign Out", "Settings"):
            page.keyboard.press("ArrowDown")
            assert page.evaluate("document.activeElement.innerText") == row
        page.mouse.click(300, 700)  # a press outside
        assert not page.get_by_role("menu").count()
        profile.click()
        # Below the bar, where a press moves the window; and a link that stops its click closes it too.
        assert page.get_by_role("menu").locator("xpath=..").bounding_box()["y"] >= page.locator("header").bounding_box()["height"]
        page.evaluate("""() => { const link = document.createElement('a'); link.id = 'stops'; link.textContent = 'x';
                                 link.onclick = e => e.stopPropagation(); document.querySelector('main').append(link); }""")
        page.click("#stops")
        assert not page.get_by_role("menu").count()
        profile.click()
        page.get_by_role("menuitem", name="Sign Out").click()
        page.wait_for_selector("text=WorkIt is already applying.", timeout=5000)
        assert calls.count("sign_out") == 1 and not page.get_by_role("menu").count()
        # A photo stands in for the initials.
        photo[0] = f"data:image/png;base64,{pixel}"
        page = opened()
        page.wait_for_function("document.querySelector('header img')?.naturalWidth === 1", timeout=5000)
        # WorkIt not answering: no made-up name, and the way out still there.
        who.clear()
        who["error"] = "WorkIt Auto Apply couldn't read your account."
        page = opened()
        page.get_by_role("button", name="Account menu").click(timeout=5000)
        assert page.get_by_role("menuitem").all_inner_texts() == ["Settings", "Sign Out"]
        browser.close()
    assert errors == []


def test_settings_opens_in_place_like_every_other_page(monkeypatch, tmp_path):
    """Fault: Settings loads a page of its own over the window, with its own Back; a control there shows a value other
    than the one kept, or saves another; or one press of Remove removes."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    notices = tmp_path / "NOTICES.txt"
    notices.write_text("MIT")
    monkeypatch.setattr(app_window, "NOTICES", notices)
    calls, errors = [], []
    said = "Sent. WorkIt keeps your report until its problem is fixed, then deletes it."
    answers = {
        "queue": [], "matches": {"jobs": [], "more": False, "empty_bank": False},
        "review_report": {"parts": ["Your words"]}, "send_report": {"said": said},
        "set_workers": {"workers": 4}, "set_safety_level": {"error": "That level couldn't be kept."},
        "set_best_model": {"best": False}, "sign_out": {"error": "A run is going: close its forms first."},
    }
    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE))
        kept = bridge.settings_state() | {"workers": 3, "automatic": 2, "claude": {
            "best": True, "login": "your setup token in Keychain", "dropped": "Opus paused: near the 5-hour limit."}}

        def call(name, args):
            if name in ("request", "legal"):
                return getattr(bridge, name)(*args)
            if name == "settings_state":
                return kept
            calls.append([name, *args])
            return answers.get(name, {})

        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 820})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", call)
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        settings(page)
        # In place: the window's own header stays, and no Back.
        page.wait_for_selector("h1:text-is('Settings')", timeout=5000)
        assert page.is_visible("nav >> text=Answers") and not page.get_by_role("button", name="Back").count()
        page.wait_for_selector("#workers", timeout=5000)
        assert page.input_value("#workers") == "3"
        assert page.locator("#workers option").all_inner_texts() == ["Automatic (2 for this Mac)", "1", "2", "3", "4"]
        page.select_option("#workers", "4")
        assert page.input_value("#workers") == "4"
        # A level that couldn't be kept goes back to the one that is, and says so.
        page.select_option("#safety", "full_auto")
        page.wait_for_selector("text=That level couldn't be kept.", timeout=5000)
        assert page.input_value("#safety") == "balanced"
        # One that fails late takes back only itself.
        page.evaluate("""() => { const bridge = window.__bridge; window.__bridge = (name, args) => name !== 'set_workers'
            ? bridge(name, args) : new Promise(done => setTimeout(() => done({error: 'Full disk.'}), 300)); }""")
        page.select_option("#workers", "1")
        page.uncheck("#best")
        page.wait_for_selector("text=Full disk.", timeout=5000)
        assert page.input_value("#workers") == "4" and not page.is_checked("#best")
        page.check("#best")
        # The info icon opens what each level does; Escape or a click beside it closes it.
        info = page.locator("main").get_by_role("button", name="What each level does")  # the top bar has one too
        info.click()
        assert page.locator("thead th").all_inner_texts()[1:] == ["Careful", "Balanced", "Full auto"]
        assert "10 minutes" in page.locator("tbody tr:last-child td").last.inner_text()  # a Developer checkout's Auto-submit
        page.mouse.wheel(0, 300)  # its table scrolls under the header, never over it
        page.wait_for_function("scrollY > 0", timeout=5000)
        assert page.evaluate("!!document.elementFromPoint(640, 26).closest('header')")
        page.evaluate("scrollTo(0, 0)")
        page.keyboard.press("Escape")
        assert not page.is_visible("table")
        info.click()
        page.click("h1")
        assert not page.is_visible("table")
        assert page.is_visible("text=Claude signs in with your setup token in Keychain.")
        assert page.is_visible("text=Opus paused: near the 5-hour limit.")
        page.uncheck("#best")
        # Terms and Privacy opens in place too, and the website's pages in the browser.
        page.get_by_role("button", name="Show Privacy Notice").click()
        assert page.is_visible("dt:text-is('Job sites')")
        page.get_by_role("button", name="Show License").click()
        assert "License" in page.inner_text("pre")
        page.get_by_role("button", name="View Third-Party Notices").click()
        # One press of Remove only asks, saying what goes; Cancel removes nothing.
        page.get_by_role("button", name="Remove", exact=True).click()
        assert "Keychain" in page.get_by_role("alertdialog").inner_text()
        page.get_by_role("button", name="Cancel").click()
        assert not page.get_by_role("alertdialog").count()
        page.get_by_role("button", name="Sign Out").click()
        page.wait_for_selector("text=WorkIt is already applying.", timeout=5000)
        # Report a problem, with no Application: shown before Send Report, and a changed answer shown again first.
        page.get_by_role("button", name="Report", exact=True).click()
        page.fill("textarea", "The window froze.")
        page.click("text=Review Report")
        page.wait_for_selector("text=Your words", timeout=5000)
        page.fill("textarea", "The window froze twice.")
        send = page.get_by_role("button", name="Send Report")  # the notice above names it too
        assert not send.count()
        page.click("text=Review Report")
        send.click()
        page.wait_for_selector("text=Sent. WorkIt keeps your report", timeout=5000)
        page.click("nav >> text=Answers")
        page.wait_for_selector("h1:text-is('Settings')", state="detached", timeout=5000)
        browser.close()
    changes = [c for c in calls if c[0] in ("set_workers", "set_safety_level", "set_best_model", "open_legal",
                                            "remove_data", "sign_out", "review_report", "send_report")]
    assert changes == [["set_workers", 4], ["set_safety_level", "full_auto"], ["set_best_model", False],
                       ["set_best_model", True], ["set_best_model", False],
                       ["open_legal", "notices"], ["sign_out"],
                       ["review_report", "app", "The window froze.", False, "", True],
                       ["review_report", "app", "The window froze twice.", False, "", True], ["send_report", ""]]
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
        # A job hidden by mistake comes back.
        page.click("text=Show the job you hid")
        page.wait_for_selector("[data-job=j6]", timeout=5000)
        page.locator("[data-job=j6] >> [aria-label^='Not interested']").click()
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
        # Words typed as the panel opens, which the search box takes meanwhile, are not lost by Show.
        page.fill("[aria-label='Search jobs']", "robots")
        page.click("[aria-label^='All Filters']")
        page.wait_for_function("!document.querySelector('[data-job=j99]')", timeout=5000)
        page.click("dialog >> text=Remote")
        page.wait_for_selector("text=Show 4,321 Jobs", timeout=5000)
        page.click("text=Show 4,321 Jobs")
        page.wait_for_function("!document.querySelector('[data-job=j99]')", timeout=5000)
        page.wait_for_selector("[data-job=j49]", timeout=5000)
        remote = {"auto_apply": ["true"], "location": ["US-NY"], "work_style": ["remote"], "q": ["robots"]}
        assert asked[-1] == (remote, "match", 0)
        page.click("[aria-label='Sort by Best Match']")
        page.click("role=menuitemradio[name='Newest']")
        page.wait_for_selector("[data-job=j49]", timeout=5000)
        assert asked[-1] == (remote, "newest", 0)
        # Clear shows every job Auto Apply fills, under the search still typed.
        page.click("button:has-text('Clear')")
        page.wait_for_selector("[data-job=j49]", timeout=5000)
        assert asked[-1] == ({"auto_apply": ["true"], "q": ["robots"]}, "newest", 0)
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


def test_a_find_jobs_card_follows_its_job_through_the_run_and_leaves_once_sent(monkeypatch):
    """Fault: a card keeps its first words while Apply fills, checks and holds its job; its button opens another job's
    to-do; or a job that was sent stays listed, and can be added again."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    link = "https://jobs.lever.co/acme/{}".format
    feed = [{"id": f"j{n}", "url": link(n), "page": f"https://workitjobs.ai/jobs/j{n}", "company": f"Acme {n}",
             "title": "Intern", "auto_apply": True, "match": 90, "highlights": []} for n in range(5)]
    errors, sent = [], []
    answers = {"queue": [], "applied": [], "stages": {}, "saved_filters": {}, "status": {"running": True, "said": ""},
               "start": {"added": 1, "later": 0}, "matches": {"jobs": feed, "more": False, "empty_bank": False},
               "filter_options": {"locations": [], "roles": [], "start_terms": []}}
    with Dashboard(2, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        board.run(mode="rehearsal", queued=1, waiting=[link(0)])
        bridge = Bridge(board, WorkIt(workit.LIVE))
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 820})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", lambda name, args: bridge.request(*args) if name == "request" else
                             (sent.append([name, *args]), answers.get(name, {}))[1])
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        # Adding takes a moment, in which the student goes on picking.
        page.evaluate("""() => { const call = window.__bridge;
            window.__bridge = (name, args) => new Promise((done) => setTimeout(() => done(call(name, args)),
                                                                               name === 'start' ? 1000 : 0)); }""")
        page.click("text=Find jobs")

        def says(job: int, words: str) -> None:
            page.wait_for_selector(f"[data-job=j{job}] [role=status]:has-text('{words}')", timeout=5000)

        def tile(k: int, job: int, **fields) -> None:
            board.update(k, company=f"Acme {job}", role="Intern", posting_url=link(job), **fields)

        says(0, "Waiting to start")
        assert page.is_visible("[data-job=j1] >> text=Add to Auto Apply")
        assert not page.is_visible("[data-job=j0] >> text=Add to Auto Apply")
        board.run(queued=0, waiting=[])
        tile(0, 0, status="filling")
        says(0, "Filling it out")
        tile(0, 0, status="filling", verifying=True)
        says(0, "Checking the answers")
        tile(0, 0, status="ready to submit", verifying=False)
        tile(1, 1, status="held", why="Asks for your OK")
        says(0, "Filled, ready to submit")
        says(1, "Filled, needs your OK")
        # Each card's button opens its own job's to-do.
        page.click("[data-job=j0] >> text=Review and submit")
        page.wait_for_selector("main .rise:has-text('Acme 0')", timeout=5000)
        page.click("text=Find jobs")
        page.click("[data-job=j1] >> text=See what it needs")
        page.wait_for_selector("main .rise:has-text('Acme 1')", timeout=5000)
        page.click("text=Find jobs")
        # Add to this run stays here: the job says so at once, and one picked meanwhile stays picked.
        page.locator("[data-job=j2] >> text=Add to Auto Apply").click()
        page.click("text=Add to this run")
        says(2, "Starting")
        page.locator("[data-job=j3] >> text=Add to Auto Apply").click()
        page.wait_for_selector("text=Added 1 job to this run.", timeout=5000)
        assert [call for call in sent if call[0] == "start"] == [["start", [link(2)]]]
        assert page.is_visible("[data-job=j3] >> text=Added") and page.is_visible("text=1 job ready")
        assert not page.is_visible("[data-job=j2] >> text=Add to Auto Apply")
        board.run(queued=1, waiting=[link(2)])
        says(2, "Waiting to start")
        # Left while it adds: what was sent is picked no more on the way back.
        page.click("text=Add to this run")
        page.click("text=Answers")
        page.wait_for_function("document.querySelectorAll('[data-job]').length === 0", timeout=5000)
        page.wait_for_timeout(1500)  # the answer to the add, which lands while Find jobs is away
        page.click("text=Find jobs")
        page.wait_for_selector("[data-job=j3] >> text=Add to Auto Apply", timeout=5000)
        assert not page.is_visible("text=job ready")
        page.locator("[data-job=j3] >> text=Add to Auto Apply").click()
        page.wait_for_selector("text=1 job ready", timeout=5000)
        page.wait_for_timeout(300)  # keep_find's call, on its way through the bridge
        # Kept for the page the window loads as a run starts or ends.
        assert [job["url"] for job in [call for call in sent if call[0] == "keep_find"][-1][1]["picked"]] == [link(3)]
        # Home opened at one job stays on it as another comes first.
        page.click("[data-job=j0] >> text=Review and submit")
        page.wait_for_selector("main .rise:has-text('Acme 0')", timeout=5000)
        tile(1, 1, status="needs sign-in", why="Sign in")
        page.wait_for_selector("main >> text=Sign in needed", timeout=5000)
        assert "Acme 0" in page.inner_text("main .rise >> nth=0")
        page.click("text=Find jobs")
        # Sent: it leaves the list by itself. One that failed says so, and is not offered again: the run takes it once.
        says(0, "Filled, ready to submit")
        tile(0, 0, status="submitted")
        page.wait_for_selector("[data-job=j0]", state="detached", timeout=5000)
        tile(1, 1, status="failed", why="TimeoutError: the page")
        says(1, "go through")
        assert not page.is_visible("[data-job=j1] >> text=Add to Auto Apply")
        page.click("[data-job=j1] >> text=See why")
        page.wait_for_selector("h3:has-text(\"Didn't go through\")", timeout=5000)
        browser.close()
    assert errors == []


def test_find_jobs_opens_on_what_it_kept_before_the_window_loaded_its_page_again(monkeypatch):
    """Fault: a run that starts or ends sends a student back to the first filters, with their picks and hidden jobs gone."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    feed = [{"id": f"j{n}", "url": f"https://jobs.lever.co/acme/{n}", "page": "https://workitjobs.ai/jobs/x", "company": "Acme",
             "title": f"Intern {n}", "auto_apply": True, "match": 90, "highlights": []} for n in range(3)]
    asked, errors = [], []
    answers = {"queue": [], "applied": [], "stages": {}, "status": {"running": False, "said": ""},
               "saved_filters": {"location": ["US-CA"]}, "filter_options": {"locations": [], "roles": [], "start_terms": []},
               "find_kept": {"filters": {"auto_apply": ["true"], "q": ["robots"]}, "sort": "newest", "picked": [feed[1]],
                             "hidden": ["j2"]}}

    def matches(filters, sort, offset, size):
        asked.append((filters, sort))
        return {"jobs": feed, "more": False, "empty_bank": False}

    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE))
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 820})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", lambda name, args: bridge.request(*args) if name == "request" else
                             matches(*args) if name == "matches" else answers.get(name, {}))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        page.wait_for_selector("[data-job=j1] >> text=Added", timeout=5000)
        assert asked == [({"auto_apply": ["true"], "q": ["robots"]}, "newest")]
        assert page.input_value("[aria-label='Search jobs']") == "robots"
        assert page.is_visible("text=1 job ready") and not page.is_visible("[data-job=j2]")
        page.close()
        # With nothing kept it opens on the saved preferences, and words typed while those are read wait for them.
        answers["find_kept"] = {}
        asked.clear()
        page = browser.new_page(viewport={"width": 1280, "height": 820})
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", lambda name, args: bridge.request(*args) if name == "request" else
                             matches(*args) if name == "matches" else answers.get(name, {}))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate("""() => { const call = window.__bridge; const landed = new Promise((d) => (window.land = d));
            window.__bridge = async (name, args) => { if (name === 'saved_filters') await landed; return call(name, args); }; }""")
        page.evaluate(PYWEBVIEW)
        page.fill("[aria-label='Search jobs']", "drones")
        page.wait_for_timeout(700)  # past the half second the box waits
        page.evaluate("land()")
        page.wait_for_selector("[data-job=j0]", timeout=5000)
        page.wait_for_timeout(900)
        assert asked[-1] == ({"auto_apply": ["true"], "location": ["US-CA"], "q": ["drones"]}, "match")
        browser.close()
    assert errors == []


def test_find_jobs_scores_jobs_once_the_student_has_experiences_and_waits_for_workits_lists(monkeypatch):
    """Fault: told to add their experiences on WorkIt, a student who did still sees the notice and the newest jobs, for an
    hour; a page of scored jobs is put under the newest ones; or All Filters says there is nothing while it loads."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    feed = [{"id": f"j{n}", "url": f"https://jobs.lever.co/acme/{n}", "page": "https://workitjobs.ai/jobs/x", "company": "Acme",
             "title": f"Intern {n}", "auto_apply": True, "highlights": []} for n in range(120)]
    bank, asked, errors = {"empty": True}, [], []
    answers = {"queue": [], "applied": [], "stages": {}, "status": {"running": False, "said": ""}, "saved_filters": {},
               "find_kept": {}, "count_matches": {"jobs": 9},
               "filter_options": {"locations": [{"code": "US", "label": "United States"}], "roles": [],
                                  "start_terms": [{"value": "summer-2027"}]}}

    def matches(filters, sort, offset, size):
        asked.append(offset)
        return {"jobs": feed[offset:offset + size], "more": offset + size < len(feed), "empty_bank": bank["empty"]}

    notice = "text=You have no experiences on WorkIt yet"
    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE))
        browser = playwright.chromium.launch()
        for back in ("focus", "page", "more"):
            bank["empty"] = True
            page = browser.new_page(viewport={"width": 1280, "height": 820})
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.route("**/*", lambda route: route.abort())
            page.expose_function("__bridge", lambda name, args: bridge.request(*args) if name == "request" else
                                 matches(*args) if name == "matches" else answers.get(name, {}))
            page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
            # WorkIt's lists never land on the first page, till it is let go.
            page.evaluate("""() => { const call = window.__bridge; let land; const landed = new Promise((d) => (land = d));
                window.land = land; window.__bridge = async (name, args) => {
                    if (name === 'filter_options') await landed;
                    return call(name, args); }; }""")
            page.evaluate(PYWEBVIEW)
            page.wait_for_selector(notice, timeout=5000)
            if back == "focus":
                page.click("[aria-label^='All Filters']")
                page.wait_for_selector("dialog >> text=Loading…", timeout=5000)
                assert not page.is_visible("text=No start dates in the feed yet.")
                page.evaluate("land()")
                page.wait_for_selector("dialog >> text=Search a season", timeout=5000)
                page.keyboard.press("Escape")
                bank["empty"] = False
                page.evaluate("dispatchEvent(new Event('focus'))")
            elif back == "page":
                bank["empty"] = False
                page.click("text=Answers")
                page.click("text=Find jobs")
            else:
                bank["empty"] = False
                asked.clear()
                page.click("text=Load More Jobs")
                page.wait_for_selector(notice, state="detached", timeout=5000)
                page.wait_for_selector("[data-job=j49]", timeout=5000)
                assert asked == [40, 0] and page.locator("[data-job]").count() == 50
            page.wait_for_selector(notice, state="detached", timeout=5000)
            page.wait_for_selector("[data-job=j0]", timeout=5000)
            assert not page.is_visible(notice), back
            # Clear, with no search ever typed, once took the whole page down.
            page.click("button[aria-label^=Workplace]")
            page.click("label:has-text('Remote')")
            page.keyboard.press("Escape")
            page.click("button:has-text('Clear')")
            page.wait_for_selector("button:has-text('Clear')", state="detached", timeout=5000)
            page.wait_for_selector("[data-job=j0]", timeout=5000)
            page.close()
        browser.close()
    assert errors == []


def test_the_answers_page_keeps_an_open_edit_hides_self_identification_and_undoes_a_remove(monkeypatch, tmp_path):
    """Fault: a look at another part of the Answers page drops the answer being edited, self-identification shows
    without Show, or a removed answer's Undo doesn't put it back."""
    from apply import dashboard
    from apply.answer_bank import AnswerBank
    from apply.answers_tab import AnswersTab
    from apply.profile import ApplicantProfile

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    bank, errors = AnswerBank(), []
    bank.answer("Notice period", "Two weeks")
    profile = ApplicantProfile({"voluntary_self_id": {"gender": "Female"}, "identity": {"email": "test@example.com"}},
                               tmp_path, path=tmp_path / "applicant-profile.yaml")
    answers = {"queue": [], "applied": [], "matches": {"jobs": [], "more": False, "empty_bank": False}}
    with Dashboard(0, OneFrame(), AnswersTab(bank, profile), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE))
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 900, "height": 600})  # app_window.run's min_size
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", lambda name, args: bridge.request(*args) if name == "request"
                             else answers.get(name, {}))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        page.click("header >> text=Answers")
        menu = page.get_by_label("Your answers")
        page.get_by_role("button", name="Edit: Notice period").click()
        page.locator("textarea").fill("Three weeks")
        menu.get_by_role("button", name="Self-Identification").click()
        page.wait_for_selector("text=Hidden so they stay private", timeout=5000)
        assert not page.is_visible("text=Female") and not page.is_visible("textarea")
        page.get_by_role("button", name="Show Self-Identification Answers").click()
        page.wait_for_selector("text=Female", timeout=5000)
        menu.get_by_role("button", name="Answer Bank").click()
        assert page.locator("textarea").input_value() == "Three weeks"
        page.get_by_role("button", name="Save").click()
        page.wait_for_selector("p:has-text('Three weeks')", timeout=5000)
        page.get_by_role("button", name="Remove: Notice period").click()
        page.get_by_role("button", name="Undo").click(timeout=5000)
        page.wait_for_selector("p:has-text('Three weeks')", timeout=5000)
        assert [(e.question, e.answer) for e in bank.entries()] == [("Notice period", "Three weeks")]
        # Nothing runs past the smallest window.
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        browser.close()
    assert errors == []
