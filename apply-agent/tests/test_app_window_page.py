"""The window's page shim (app_window.SHIM) in Chromium, with Playwright in pywebview's place: the page's fetch, its
/frames stream and its file links reach the real Bridge (KAN-858). The app runs it in WKWebView. Opens Chromium: run
on a Mac, not in CI."""

import re
import types
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright
from test_app_window import JPEG, OneFrame

from apply import app_window, first_run, workit
from apply.app_window import Bridge
from apply.dashboard import Dashboard
from apply.workit import WorkIt

# pywebview's window.pywebview.api, played by one exposed function, put in once the page has loaded, as pywebview does.
PYWEBVIEW = """window.pywebview = {api: new Proxy({}, {get: (_, name) => (...args) => window.__bridge(name, args)})};
dispatchEvent(new Event('pywebviewready'));"""
# What the app's methods give the page it opens on, Find jobs, with nothing to show.
NOTHING = {"queue": [], "up_next": [], "applied": [], "frames": [], "matches": {"jobs": [], "more": False, "empty_bank": False}}


def up_next(queue):
    """The Queue tab's read of a queue (Bridge.up_next): each job with its WorkIt id, and no score, date or resume."""
    return [dict(job, id=str(k), match=None, added_at=None, open=True, resume=None) for k, job in enumerate(queue)]


def rail(page, name):
    """A page's tile on the window's left rail, the website's own (shared-ui/app-sidebar.tsx, KAN-944): a link, named
    by its label after any count on its icon ("2 waiting on you Auto Apply"), as the website's queue count is."""
    return page.get_by_role("navigation", name="WorkIt").get_by_role(
        "link", name=re.compile(rf"(^|\s){re.escape(name)}$"))


def application_info(page):
    """Auto Apply's Application Info tab (progress.tsx's AutoApply), where the window's answers are."""
    rail(page, "Auto Apply").click(timeout=5000)
    page.get_by_role("tab", name="Application Info").click(timeout=5000)


def in_menu(page, job, item):
    """Press `item` in a job's ⋯ menu on the Queue tab (progress.tsx's More)."""
    page.get_by_role("button", name=f"More actions for {job}").first.click(timeout=5000)
    page.get_by_role("menuitem", name=item).click(timeout=5000)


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
        "first_run": {"step": "seed", "stage": "developer", "lines": ["Now: Turn on Developer mode."], "running": True,
                      "waiting": True, "failed": ""},
        "queue": [{"url": "https://jobs.lever.co/acme/1", "company": "Acme", "title": "Intern"}],
        "up_next": up_next([{"url": "https://jobs.lever.co/acme/1", "company": "Acme", "title": "Intern"}]),
        # Find jobs, where the page opens (KAN-882), as Bridge.matches answers.
        "matches": {"jobs": [], "more": False, "empty_bank": False},
        "usage": {"used": 72000, "cap": 80000, "resets_at": "2026-11-16T00:00:00Z"},
        "status": {"running": False, "said": ""},
        "legal": {"license": "WorkIt for Mac: End User License Agreement", "notices": True},
    }
    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE))  # the page's own requests (its state poll) get real answers
        browser = playwright.chromium.launch()
        pages = []
        for html in (app_window.sign_in_page(), app_window.first_run_page(), app_window.student_page(board)):
            page = browser.new_page()  # a page each, as the window loads each one anew
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.route("**/*", lambda route: route.abort())
            page.expose_function("__bridge", lambda name, args: bridge.request(*args) if name == "request"
                                 else answers.get(name, NOTHING.get(name, {})))
            page.set_content(html, wait_until="domcontentloaded")
            page.evaluate(PYWEBVIEW)
            pages.append(page)
        sign_in, first_run, queue = pages
        # The connect screen (KAN-934): drawn by the student page. What connecting agrees to is one click away, and
        # Back finds the screen as it was left; Create one reaches the bridge.
        sign_in.wait_for_selector("text=Connect your WorkIt account", timeout=5000)
        sign_in.click("text=Terms of Service, License and Privacy Policy")
        sign_in.get_by_role("button", name="Show License").click(timeout=5000)  # from Bridge.legal
        sign_in.wait_for_selector("text=End User License Agreement", timeout=5000)
        assert not sign_in.is_visible("text=Connect your WorkIt account")
        # Fault: Back scrolled off the window with the page, which left no way out in sight.
        sign_in.evaluate("scrollTo(0, document.body.scrollHeight)")
        assert 0 <= sign_in.get_by_role("button", name="Back").bounding_box()["y"] < 100
        sign_in.get_by_role("button", name="Back").click()
        sign_in.click("text=Create one")
        sign_in.wait_for_selector("text=Finish setting up on WorkIt", timeout=5000)
        assert not sign_in.get_by_label("Code from WorkIt").count()  # the code box only where no link can arrive
        # First run (KAN-934): drawn by the student page; a setup waiting on Try Again offers it, not Set Up, and
        # keeps the setup's own lines under "Show details", which shows only when something went wrong.
        first_run.wait_for_selector("text=Make sure the extension is on", timeout=5000)
        assert first_run.is_visible("text=Try Again") and not first_run.is_visible("text=Set Up")
        assert "Now: Turn on Developer mode." in first_run.text_content("details")  # folded, still there
        rail(queue, "Jobs").click(timeout=5000)
        # The queue is Auto Apply's Queue tab (progress.tsx): in Grid View a queued job's card starts it; in List View
        # its box picks it, and the picks' bar starts them. Fault: a Paste a Link button or a how-it-works strip, which
        # the website's page has neither of.
        rail(queue, "Auto Apply").click(timeout=5000)
        queue.get_by_role("button", name="Auto Apply: Acme, Intern").wait_for(timeout=5000)
        assert queue.get_by_role("button", name="Auto Apply: Acme, Intern").is_enabled()
        queue.get_by_label("List View", exact=True).click()
        queue.get_by_label("Select Acme, Intern").check(timeout=5000)
        picks = queue.get_by_role("toolbar", name="1 selected")
        assert picks.get_by_role("button", name="Auto Apply").is_enabled()
        assert not queue.get_by_role("button", name="Paste a Link").count()
        assert not queue.get_by_text("We fill each form").count()
        # The Usage cap in words, never in tokens.
        # The top bar's ring: what is left in words, never the tokens, and the limit's warning from 80%.
        queue.get_by_role("button", name="Usage: a little left").click(timeout=5000)
        queue.get_by_role("progressbar", name="Today's usage").wait_for(timeout=5000)
        queue.wait_for_selector("text=You're close to today's limit.", timeout=5000)
        assert "72" not in queue.get_by_role("dialog").inner_text() and "72" not in queue.inner_text("main")
        queue.keyboard.press("Escape")
        assert queue.get_by_role("button", name="Account menu").is_visible()
        # An edit from the page, with the token it was served, gets past the route's check to the route itself.
        sent = """token => fetch('/fill-again', {method: 'POST', headers: {'X-Apply-Token': token},
                                                  body: JSON.stringify({id: 'tile-0'})}).then(r => r.status)"""
        assert queue.evaluate(sent, "not the token") == 403
        assert queue.evaluate(f"({sent})(window.APPLY_TOKEN)") != 403
        browser.close()
    assert errors == []


def test_an_app_to_update_says_so_on_each_page_with_its_command_and_start_says_why_it_cant(monkeypatch):
    """Faults (KAN-1102): Linux's update notice is missing, or on one page only; its command is hidden, or runs out of
    the smallest window; or Start's refusal reaches the student as "Something went wrong" (words.ts)."""
    from apply import build, dashboard
    from apply.version_check import PACKAGED, VersionCheck

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    monkeypatch.setattr(build, "STUDENT", True)
    job = {"url": "https://jobs.lever.co/acme/1", "company": "Acme", "title": "Intern"}
    old = types.SimpleNamespace(call=lambda *_, **__: {"linux": {"newest": "0.3.0", "minimum": "0.2.0"}})
    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE), start=lambda *_: pytest.fail("a run started"))
        bridge._version = VersionCheck(old, "linux", PACKAGED, lambda: "0.1.0", lambda: {"ID": "fedora"})
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 900, "height": 600})
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", lambda name, args: getattr(bridge, name)(*args) if name in ("request", "update", "start")
                             else {"up_next": up_next([job])}.get(name, NOTHING.get(name, {})))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        command = page.locator("code", has_text="sudo dnf upgrade --refresh workit-auto-apply")
        for name in ("Jobs", "Auto Apply"):
            rail(page, name).click(timeout=5000)
            command.wait_for(timeout=5000)
        box = command.bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= 900
        page.get_by_role("button", name="Auto Apply: Acme, Intern").click(timeout=5000)
        page.get_by_text(bridge._version.refusal(), exact=True).wait_for(timeout=5000)
        browser.close()


def test_the_header_is_the_windows_bar_with_room_for_its_buttons_and_moves_the_window(monkeypatch):
    """Fault: the header (the website's top bar, shared-ui/shell.tsx) starts under the Mac's close, minimize and zoom
    buttons, which sit in the rail's top cell where the website shows its logo, or runs past the smallest window, a
    press on a tab or a bar button moves the window, or one on an empty part of the bar doesn't (on every page: the
    window has no title bar of its own), or WorkIt's mark shows under the buttons or is missing once they go (full
    screen)."""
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
            return getattr(bridge, name)(*args) if name in ("request", "settings_state") else answers.get(name, NOTHING.get(name, {}))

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
        assert (box["x"], box["y"], box["height"]) == (88, 0, 64)  # beside the rail, the website's 64px
        last = page.locator("header button").last.bounding_box()
        assert last["x"] + last["width"] <= 900
        page.mouse.click(40, 26)  # beside the Mac's buttons
        assert moved(page) == [[False]]
        page.mouse.dblclick(40, 26)
        assert moved(page) == [[False], [False], [True]]
        page.get_by_role("button", name="account menu").click()
        page.locator("header").dispatch_event("mousedown", {"button": 0, "clientX": 40, "clientY": 26, "bubbles": True})
        page.get_by_role("menu").wait_for(state="detached", timeout=5000)  # macOS takes the mouse from there: no click follows
        assert moved(page).pop() == [False]
        # The scroll bar runs the window's whole height, through the bar.
        page.locator("header").dispatch_event("mousedown", {"button": 0, "clientX": 900, "clientY": 20, "bubbles": True})
        page.click("nav >> text=Tracker")
        page.locator("header button").first.dispatch_event("mousedown", {"button": 0, "clientX": 300, "clientY": 26,
                                                                          "bubbles": True})
        page.mouse.click(40, 300)  # below the bar
        assert len(moved(page)) == 3
        mark = page.get_by_role("link", name="WorkIt Home")
        assert not mark.is_visible()  # the buttons hold the rail's top cell
        page.evaluate(title_bar.page_script(52, title_bar.NO_LIGHTS))  # full screen: macOS shows no buttons
        box = mark.bounding_box()
        assert box["x"] + box["width"] <= 88 and box["y"] + box["height"] <= 64  # the cell the website shows it in
        sign_in = opened(app_window.sign_in_page())  # the connect screen's top row is the bar too
        sign_in.wait_for_selector("text=Connect in Browser", timeout=5000)
        sign_in.mouse.click(450, 20)
        sign_in.click("text=Connect in Browser")
        assert len(moved(sign_in)) == 4
        browser.close()
    assert errors == []


def settings(page):
    """Opens Settings, from the profile menu."""
    page.get_by_role("button", name="account menu").click(timeout=5000)
    page.get_by_role("menuitem", name="Settings").click()


def test_the_profile_menu_says_who_is_signed_in_and_holds_settings_and_sign_out(monkeypatch):
    """Fault: the top bar's profile shows no photo or initials, or its menu another account, stays open past a press
    outside or Escape, Open WorkIt opens nothing, a Sign Out that was refused says nothing, or Sign Out can be pressed
    while a run goes with no reason given."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    pixel = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    who, photo = {"name": "Test Ada Person", "email": "test.person@example.com"}, [None]
    answers = {"queue": [], "matches": {"jobs": [], "more": False, "empty_bank": False},
               "sign_out": {"error": "A run is going: close its forms first."}}
    calls, errors, browsed = [], [], []
    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE))

        def call(name, args):
            calls.append(name)
            if name == "open_workit":
                browsed.append(args)
            if name in ("request", "settings_state"):
                return getattr(bridge, name)(*args)
            return who if name == "account" else photo[0] if name == "photo" else answers.get(name, NOTHING.get(name, {}))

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
        # The website's chip (shared-ui/shell.tsx): the photo, and below lg the name and email for a screen reader.
        assert profile.inner_text().startswith("TA") and not page.locator("[role=menu]").count()
        assert not page.locator("nav").get_by_text("Settings").count()  # the menu's alone
        profile.click()
        assert page.is_visible("text=Test Ada Person") and page.is_visible("text=test.person@example.com")
        page.get_by_role("menuitem", name="Sign Out").wait_for(timeout=5000)  # the menu opens as it animates
        assert page.get_by_role("menuitem").all_inner_texts() == ["Open WorkIt", "Settings", "Sign Out"]
        page.keyboard.press("Escape")
        page.get_by_role("menu").wait_for(state="detached", timeout=5000)  # the menu shuts as it animates
        # By keyboard: the arrows reach each row.
        page.keyboard.press("Enter")  # opens on its first row, as the website's (Base UI's menu)
        page.get_by_role("menuitem", name="Open WorkIt").wait_for(timeout=5000)
        page.wait_for_function("document.activeElement.innerText === 'Open WorkIt'", timeout=5000)
        for row in ("Settings", "Sign Out", "Sign Out"):  # it stops at the last row, as the website's menu does
            page.keyboard.press("ArrowDown")
            assert page.evaluate("document.activeElement.innerText") == row
        page.mouse.click(300, 700)  # a press outside
        page.get_by_role("menu").wait_for(state="detached", timeout=5000)  # the menu shuts as it animates
        profile.click()
        # Below the bar, where a press moves the window. Open, the menu holds the page behind it, as the website's
        # does (Base UI's modal menu): a press anywhere else shuts it and reaches nothing behind.
        assert page.get_by_role("menu").locator("xpath=..").bounding_box()["y"] >= page.locator("header").bounding_box()["height"]
        page.mouse.click(300, 300)
        page.get_by_role("menu").wait_for(state="detached", timeout=5000)  # the menu shuts as it animates
        profile.click()
        page.get_by_role("menuitem", name="Sign Out").click()
        page.wait_for_selector("text=WorkIt is already applying.", timeout=5000)
        page.get_by_role("menu").wait_for(state="detached", timeout=5000)
        assert calls.count("sign_out") == 1
        profile.click()
        page.get_by_role("menuitem", name="Open WorkIt").click()
        page.get_by_role("menu").wait_for(state="detached", timeout=5000)
        assert browsed == [["home"]]
        # A run going, which Apply knows of before its board: Sign Out is off, and says why.
        answers["status"] = {"running": True, "said": ""}
        profile.click()
        page.get_by_role("menu").get_by_text("WorkIt is applying.", exact=False).wait_for(timeout=5000)
        assert page.get_by_role("menuitem", name="Sign Out").is_disabled()
        page.keyboard.press("Escape")
        answers["status"] = {"running": False, "said": ""}
        # A photo stands in for the initials.
        photo[0] = f"data:image/png;base64,{pixel}"
        page = opened()
        page.wait_for_function("document.querySelector('header img')?.naturalWidth === 1", timeout=5000)
        # WorkIt not answering: no made-up name, and the way out still there.
        who.clear()
        who["error"] = "The app couldn't read your account."
        page = opened()
        page.get_by_role("button", name="Account menu").click(timeout=5000)
        page.get_by_role("menuitem", name="Sign Out").wait_for(timeout=5000)  # the menu opens as it animates
        assert page.get_by_role("menuitem").all_inner_texts() == ["Open WorkIt", "Settings", "Sign Out"]
        browser.close()
    assert errors == []


@pytest.mark.parametrize("platform, computer, keyring", [
    ("MacIntel", "Mac", "Keychain"), ("Linux x86_64", "computer", "keyring")])
def test_settings_opens_in_place_like_every_other_page(monkeypatch, tmp_path, platform, computer, keyring):
    """Fault: Settings loads a page of its own over the window, with its own Back; a control there shows a value other
    than the one kept, or saves another; Write optional cover letters keeps a change WorkIt refused, or takes a second
    change while one saves (two saves at once can reach WorkIt in either order); one press of Remove removes; or Linux
    reads the Mac's words, or the Mac Linux's (KAN-860)."""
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
        "cover_letters": {"on": True}, "set_cover_letters": {"error": "WorkIt couldn't save that setting."},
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
            return answers.get(name, NOTHING.get(name, {}))

        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 820})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", call)
        page.evaluate("(name) => Object.defineProperty(navigator, 'platform', {get: () => name})", platform)
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        settings(page)
        # In place: the window's own header stays, and no Back.
        page.wait_for_selector("h1:text-is('Settings')", timeout=5000)
        assert page.is_visible("nav >> text=Tracker") and not page.get_by_role("button", name="Back").count()
        page.wait_for_selector("#workers", timeout=5000)
        assert page.input_value("#workers") == "3"
        assert page.locator("#workers option").all_inner_texts() == [f"Automatic (2 for this {computer})", "1", "2", "3", "4"]
        page.select_option("#workers", "4")
        assert page.input_value("#workers") == "4"
        # A level that couldn't be kept goes back to the one that is, and says so.
        page.select_option("#safety", "full_auto")
        page.wait_for_selector("text=That level couldn't be kept.", timeout=5000)
        assert page.input_value("#safety") == "balanced"
        # Write optional cover letters shows WorkIt's choice (KAN-1075); one WorkIt refused goes back and says so.
        page.wait_for_selector("#cover-letters:enabled", timeout=5000)
        assert page.is_checked("#cover-letters")
        page.evaluate("""() => { const bridge = window.__bridge; window.__bridge = (name, args) => name !== 'set_cover_letters'
            ? bridge(name, args) : new Promise(done => setTimeout(() => done(bridge(name, args)), 300)); }""")
        page.click("#cover-letters")
        assert page.is_disabled("#cover-letters")  # no second save while this one runs
        page.wait_for_selector("text=WorkIt couldn't save that setting.", timeout=5000)
        page.wait_for_selector("#cover-letters:enabled", timeout=5000)
        assert page.is_checked("#cover-letters")
        # One that fails late takes back only itself.
        page.evaluate("""() => { const bridge = window.__bridge; window.__bridge = (name, args) => name !== 'set_workers'
            ? bridge(name, args) : new Promise(done => setTimeout(() => done({error: 'Full disk.'}), 300)); }""")
        page.select_option("#workers", "1")
        page.uncheck("#best")
        page.wait_for_selector("text=Full disk.", timeout=5000)
        assert page.input_value("#workers") == "4" and not page.is_checked("#best")
        page.check("#best")
        # The info icon opens what each level does; Escape or a click beside it closes it.
        info = page.locator("main").get_by_role("button", name="What each level does")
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
        asks = page.get_by_role("alertdialog").inner_text()
        assert f"from this {computer}?" in asks and f"their key in your {keyring}" in asks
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
        page.click("nav >> text=Tracker")
        page.wait_for_selector("h1:text-is('Settings')", state="detached", timeout=5000)
        browser.close()
    changes = [c for c in calls if c[0] in ("set_workers", "set_safety_level", "set_cover_letters", "set_best_model",
                                            "open_legal", "remove_data", "sign_out", "review_report", "send_report")]
    assert changes == [["set_workers", 4], ["set_safety_level", "full_auto"], ["set_cover_letters", False],
                       ["set_best_model", False],
                       ["set_best_model", True], ["set_best_model", False],
                       ["open_legal", "notices"], ["sign_out"],
                       ["review_report", "app", "The window froze.", False, "", True],
                       ["review_report", "app", "The window froze twice.", False, "", True], ["send_report", ""]]
    assert errors == []


def test_job_site_sign_up_sets_the_email_and_the_general_password_for_new_accounts(monkeypatch):
    """Fault (2026-12-09): in Application Info's Job-Site Sign-Up, the email for new accounts not reaching the
    secrets or not shown in its box once saved, or the general job-site password unmarked while unset, with no info
    icon, out of reach while WorkIt's answers can't be read, kept to no rule, not reaching the secrets, in the page
    before a press, its dots showing nothing when pressed, or its Change opening no form."""
    from apply import dashboard
    from apply.accounts_tab import AccountsTab
    from apply.keychain import CHOSEN, NEW_EMAIL, InMemoryKeychain
    from apply.tracker import InMemoryTracker

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    keychain = InMemoryKeychain()
    listed = InMemoryTracker()
    errors = []
    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        tab = AccountsTab(listed.employer_accounts, keychain, put=listed.put_employer_account)
        bridge = Bridge(board, WorkIt(workit.LIVE), accounts=tab)

        def call(name, args):
            if name in ("request", "accounts", "general_password", "choose_password", "choose_email"):
                return getattr(bridge, name)(*args)
            return NOTHING.get(name, {})

        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 820})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", call)
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        # The general job-site password is in Application Info (2026-12-09), marked required until set, with an info
        # icon, and kept to the rule. Its part shows with no Answer bank from WorkIt: the password is this Mac's.
        application_info(page)
        menu = page.get_by_label("Your answers")
        menu.get_by_role("button", name=re.compile(r"Job-Site Sign-Up.*required")).click(timeout=5000)
        page.wait_for_selector("text=Not set yet. Auto Apply starts no run until you set it.", timeout=5000)
        # The email for new accounts, beside it: the profile's until another is chosen, then that one in its box.
        page.wait_for_selector("text=Your profile's email. Change it", timeout=5000)
        page.get_by_role("button", name="Change").click()  # the email's: the password's is a form while unset
        email = page.get_by_label("Your email for new accounts")
        email.fill("jobs@example.com")
        page.locator("form", has=email).get_by_role("button", name="Save").click()  # the password's form is open too
        expect(page.get_by_label("Email for new accounts", exact=True)).to_have_text("jobs@example.com", timeout=5000)
        page.wait_for_selector("text=Use one you use nowhere else, not your email's", timeout=5000)  # round 13
        page.get_by_label("About the general job-site password").hover()
        page.wait_for_selector("text=The default password Auto Apply uses to create each new account on a job site.",
                               timeout=5000)
        page.get_by_label("General job-site password", exact=True).fill("short1!A")
        page.get_by_role("button", name="Save").click()
        page.wait_for_selector("[role=alert] >> text=Use 12", timeout=5000)
        page.get_by_label("General job-site password", exact=True).fill("Fake!Chosen7xQ")
        page.get_by_role("button", name="Save").click()
        page.wait_for_selector("text=Apply uses this password for each new account", timeout=5000)
        assert menu.get_by_role("button", name="Job-Site Sign-Up", exact=True).count() == 1  # no longer marked
        # Set, it shows in its box as dots, not in the page, until they or the eye are pressed; Change opens its form.
        dots = page.get_by_role("button", name="General job-site password, hidden: show it")
        assert "Fake!Chosen7xQ" not in page.content()
        dots.click()
        page.get_by_text("Fake!Chosen7xQ", exact=True).wait_for(timeout=5000)
        page.get_by_role("button", name="Hide password").click()
        expect(dots).to_have_text("••••••••••••", timeout=5000)
        page.get_by_role("button", name="Show password").click()
        page.get_by_text("Fake!Chosen7xQ", exact=True).wait_for(timeout=5000)
        page.get_by_role("button", name="Change").nth(1).click()
        page.get_by_label("General job-site password", exact=True).fill("Fake!Second8yR")
        page.get_by_role("button", name="Save").click()
        expect(dots).to_have_text("••••••••••••", timeout=5000)  # never the old one it showed before Change
        assert "Fake!Chosen7xQ" not in page.content()
        page.get_by_role("tab", name="Queue").click()  # opened again with a password set: dots, nothing read
        application_info(page)
        menu.get_by_role("button", name="Job-Site Sign-Up", exact=True).click(timeout=5000)
        expect(dots).to_have_text("••••••••••••", timeout=5000)
        assert "Fake!Second8yR" not in page.content()
        browser.close()
    assert keychain.password(CHOSEN) == "Fake!Second8yR" and keychain.password(NEW_EMAIL) == "jobs@example.com"
    assert errors == []



def test_the_job_site_accounts_tab_shows_copies_and_edits_a_password_only_when_pressed(monkeypatch):
    """Fault (2026-12-09): Auto Apply with no Job-Site Accounts tab, a password in the page before a press, the dots or
    the eye showing nothing, Copy that copies nothing or shows what it copied, Edit's email or password not reaching
    the secrets (or a refused one with no word why), a row that still shows the old email, or Add listing nothing."""
    from datetime import date

    from apply import dashboard
    from apply.accounts_tab import AccountsTab
    from apply.keychain import InMemoryKeychain
    from apply.tracker import EmployerAccount, InMemoryTracker

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    asml = EmployerAccount("ASML", "asml.wd3.myworkdayjobs.com", "lisul@example.com", date(2026, 11, 2))
    keychain = InMemoryKeychain({asml.site: "Fake-Made-Pw-7x!Q"})  # a made-up password in a fake keychain
    listed = InMemoryTracker()
    listed.add_employer_account(asml)
    errors = []
    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        tab = AccountsTab(listed.employer_accounts, keychain, put=listed.put_employer_account)
        bridge = Bridge(board, WorkIt(workit.LIVE), accounts=tab)

        def call(name, args):
            if name in ("request", "accounts", "account_password", "change_password", "change_email", "add_account"):
                return getattr(bridge, name)(*args)
            return NOTHING.get(name, {})

        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 820})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", call)
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        rail(page, "Auto Apply").click(timeout=5000)
        page.get_by_role("tab", name="Job-Site Accounts").click(timeout=5000)
        row = page.get_by_role("row", name=re.compile("ASML"))
        row.wait_for(timeout=5000)
        assert page.get_by_label("Email for asml.wd3.myworkdayjobs.com").inner_text() == "lisul@example.com"
        assert "Fake-Made-Pw-7x!Q" not in page.content()
        # No Open sign-in page (2026-12-08): the app's window knows no posting, and a Workday site's front page is blank.
        assert not page.get_by_role("button", name=re.compile("sign-in page")).count()
        # Copy reads the password and copies it, and the page still holds none of it.
        row.get_by_role("button", name="Copy password").click()
        page.wait_for_selector("text=Copied the password for ASML.", timeout=5000)
        assert "Fake-Made-Pw-7x!Q" not in page.content()
        # A press of the dots shows it, as the eye does; the eye then hides it.
        row.get_by_role("button", name="Password for asml.wd3.myworkdayjobs.com, hidden: show it").click()
        page.wait_for_selector("text=Fake-Made-Pw-7x!Q", timeout=5000)
        row.get_by_role("button", name="Hide password").click()
        assert "Fake-Made-Pw-7x!Q" not in page.inner_text("main")
        row.get_by_role("button", name="Show password").click()
        page.wait_for_selector("text=Fake-Made-Pw-7x!Q", timeout=5000)
        # Edit: the password Apply has now is refused, and the form stays open with why (AccountsTab.change).
        row.get_by_role("button", name="Edit").click()
        assert "Fake-Made-Pw-7x!Q" not in page.inner_text("main")
        password = page.get_by_label("Your password for asml.wd3.myworkdayjobs.com")
        password.fill("Fake-Made-Pw-7x!Q")
        page.get_by_role("button", name="Save").click()
        page.wait_for_selector("[role=alert] >> text=That is the password Apply has now", timeout=5000)
        page.get_by_label("Your email for asml.wd3.myworkdayjobs.com").fill("lisul.old@example.com")
        password.fill("site's own pw")
        page.get_by_role("button", name="Save").click()
        page.wait_for_selector("text=with this password from now on", timeout=5000)
        page.wait_for_function("document.querySelector('[aria-label=\"Email for asml.wd3.myworkdayjobs.com\"]')"
                               ".innerText === 'lisul.old@example.com'", timeout=5000)
        # Add Account lists one the student has already, from a link to a job on its site.
        page.get_by_role("button", name="Add Account").click()
        page.get_by_label("Link to a job on the site").fill("https://kla.wd1.myworkdayjobs.com/en-US/Careers/job/X_R1")
        page.get_by_label("Email on the site").fill("kla@example.com")
        page.get_by_label("Password on the site").fill("Fake-Kla-Pw-3x!")
        page.get_by_role("button", name="Add", exact=True).click()
        page.wait_for_selector("text=kla@example.com", timeout=5000)
        assert page.get_by_label("Email for kla.wd1.myworkdayjobs.com").inner_text() == "kla@example.com"
        browser.close()
    assert keychain.password(asml.site) == "site's own pw"
    assert keychain.password("kla.wd1.myworkdayjobs.com") == "Fake-Kla-Pw-3x!"
    assert [(a.site, a.login) for a in listed.employer_accounts()] == [
        (asml.site, "lisul.old@example.com"), ("kla.wd1.myworkdayjobs.com", "kla@example.com")]
    assert errors == []

def test_the_rails_mode_shows_and_changes_the_safety_level_settings_shows(monkeypatch, tmp_path):
    """Fault: the rail's Mode shows another level than the one kept or than Settings' (a change in one left the other
    as it was), a level in its menu has no card that says what it does, or the bar runs past the smallest window."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    monkeypatch.setattr(first_run, "STATE", tmp_path / "app.json")
    answers = {"queue": [], "matches": {"jobs": [], "more": False, "empty_bank": False},
               "todos": {"enabled": True, "todos": [], "scan": None}}  # the developer's To-dos: the rail at its fullest
    errors = []
    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE))

        def call(name, args):
            real = name in ("request", "settings_state", "set_safety_level")
            return getattr(bridge, name)(*args) if real else answers.get(name, NOTHING.get(name, {}))

        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 900, "height": 600})  # app_window.run's min_size
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", call)
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        page.wait_for_selector("nav >> text=To-dos", timeout=5000)
        mode = page.get_by_role("button", name=re.compile(r"^Mode: "))
        mode.wait_for(timeout=5000)
        assert mode.get_attribute("aria-label") == "Mode: Balanced" and first_run.safety_level() == "balanced"
        assert mode.bounding_box()["y"] + mode.bounding_box()["height"] <= 600  # at the rail's foot, on screen
        assert page.evaluate("[...document.querySelectorAll('header button')].at(-1).getBoundingClientRect().right <= innerWidth")
        # The bar's title (the website's, shared-ui/shell.tsx) stays on one line in the bar at the smallest window.
        title = page.locator("header h1, header p").first
        assert title.bounding_box()["height"] <= 40
        mode.click()
        levels = page.get_by_role("menuitemradio")
        levels.first.wait_for(timeout=5000)
        assert levels.all_inner_texts() == ["Careful", "Balanced", "Full auto"]
        levels.first.hover()
        page.get_by_text("You answer every consent").wait_for(timeout=5000)  # its card, beside it
        levels.last.click()
        page.wait_for_function("document.querySelector('[aria-label^=\"Mode: \"]').ariaLabel === 'Mode: Full auto'",
                               timeout=5000)
        page.keyboard.press("Escape")
        page.get_by_role("menu").wait_for(state="detached", timeout=5000)
        settings(page)
        page.wait_for_selector("#safety", timeout=5000)
        assert page.input_value("#safety") == first_run.safety_level() == "full_auto"
        page.select_option("#safety", "careful")
        assert mode.get_attribute("aria-label") == "Mode: Careful"
        browser.close()
    assert first_run.safety_level() == "careful" and errors == []


def test_the_rails_website_rows_show_the_websites_page_beside_the_rail(monkeypatch):
    """Fault: a window with a web view opens on its own copy of Jobs, not the website's; the website's Home is named
    "Home" in the bar where the website greets the student; a website row (Documents,
    Tracker) or Auto Apply's Application Info tab opens the browser or the window's own copy while the window has a web
    view, or shows the website with the rail and bar naming another page; the window's own page stays drawn under it
    (the website can't show through where a menu raises the window's page); a menu of the window's opens under the
    website (no cover) or leaves it covered once shut; the website's sign-in leaves its blank page over the page area
    with no word of why; the rail doesn't follow the website's own moves, or keeps the website over the window's own
    Queue; or a window with no web view opens nothing, or not its own Tracker."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    calls, errors = [], []
    has_site = [True]
    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE))

        def call(name, args):
            if name in ("show_site", "hide_site", "cover_site", "open_workit"):
                calls.append([name, *args])
                return has_site[0] if name == "show_site" else True
            if name in ("request", "settings_state"):
                return getattr(bridge, name)(*args)
            return {"name": "Test Ada Person", "email": "test.person@example.com"} if name == "account" else NOTHING.get(name, {})

        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 820})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", call)
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        def until(check):  # the bridge's calls come in as the page makes them
            page.wait_for_function("new Promise(done => setTimeout(() => done(true), 20))")
            for _ in range(100):
                if check():
                    return
                page.wait_for_timeout(20)
            assert check()

        def covers():
            return [c for c in calls if c[0] == "cover_site"]

        page.wait_for_function("document.documentElement.hasAttribute('data-site')", timeout=5000)
        assert next(c for c in calls if c[0] == "show_site") == ["show_site", "/jobs"]  # the window opens on it
        assert page.locator("header").inner_text().startswith("Jobs")
        assert rail(page, "Jobs").get_attribute("aria-current") == "page"
        rail(page, "Documents").click(timeout=5000)
        until(lambda: ["show_site", "/resumes"] in calls)
        page.wait_for_function("document.querySelector('header').innerText.startsWith('Documents')", timeout=5000)
        assert not [c for c in calls if c[0] == "open_workit"]
        assert rail(page, "Documents").get_attribute("aria-current") == "page"
        assert page.locator("header").inner_text().startswith("Documents")
        assert page.locator("main").inner_text() == ""  # nothing of the window's own under the website
        assert page.evaluate("getComputedStyle(document.body).backgroundColor") == "rgba(0, 0, 0, 0)"
        page.get_by_role("button", name=re.compile("account menu")).click()
        page.get_by_role("menu").wait_for(timeout=5000)
        until(lambda: covers() == [["cover_site", True]])
        page.keyboard.press("Escape")
        page.get_by_role("menu").wait_for(state="detached", timeout=5000)
        until(lambda: covers() == [["cover_site", True], ["cover_site", False]])
        page.evaluate("window.workitSiteSignedOut()")  # the website went to its sign-in, which the window never shows
        page.get_by_text("WorkIt's pages aren't signed in").wait_for(timeout=5000)
        assert calls[-1] == ["hide_site"] and not page.evaluate("document.documentElement.hasAttribute('data-site')")
        rail(page, "Documents").click()  # a press shows the website's page again
        page.get_by_text("WorkIt's pages aren't signed in").wait_for(state="detached", timeout=5000)
        page.wait_for_function("document.documentElement.hasAttribute('data-site')", timeout=5000)
        page.evaluate("window.workitSitePage('/experiences/12')")  # a link on the website's page
        page.wait_for_function("document.querySelector('header').innerText.startsWith('Experiences')", timeout=5000)
        assert rail(page, "Experiences").get_attribute("aria-current") == "page"
        page.evaluate("window.workitSitePage('/home')")  # Home's bar greets, as the website's does
        page.wait_for_function("/^Good (Morning|Afternoon|Evening), Test$/.test(document.querySelector('header p').innerText)",
                               timeout=5000)
        page.evaluate("window.workitSitePage('/jobs/12')")  # a job's page, from a link on the website's: still its own
        page.wait_for_function("document.querySelector('header').innerText.startsWith('Jobs')", timeout=5000)
        page.evaluate("window.workitSitePage('/resumes')")
        page.wait_for_function("document.querySelector('header').innerText.startsWith('Documents')", timeout=5000)
        page.evaluate("window.workitSitePage('/jobs?sort=match&job_type=internship')")  # the filters in the address
        page.wait_for_function("document.querySelector('header').innerText.startsWith('Jobs')", timeout=5000)
        assert rail(page, "Jobs").get_attribute("aria-current") == "page"
        page.evaluate("window.workitSitePage('/auto-apply')")  # the website's Queue tab: the window's own Queue
        page.wait_for_function("!document.documentElement.hasAttribute('data-site')", timeout=5000)
        assert page.locator("header").inner_text().startswith("Auto Apply") and calls[-1] == ["hide_site"]
        page.get_by_role("tab", name="Application Info").click()
        until(lambda: ["show_site", "/auto-apply/info"] in calls)
        page.wait_for_function("document.documentElement.hasAttribute('data-site')", timeout=5000)
        assert rail(page, "Auto Apply").get_attribute("aria-current") == "page"
        rail(page, "Tracker").click()
        until(lambda: ["show_site", "/applications"] in calls)
        page.wait_for_function("document.querySelector('header').innerText.startsWith('Tracker')", timeout=5000)
        has_site[0] = False  # a window with no web view: the window's own Tracker, and the browser for the rest
        rail(page, "Auto Apply").click()
        page.wait_for_function("!document.documentElement.hasAttribute('data-site')", timeout=5000)
        rail(page, "Tracker").click()
        page.wait_for_function("document.querySelector('header').innerText.startsWith('Tracker')", timeout=5000)
        assert not page.evaluate("document.documentElement.hasAttribute('data-site')")
        rail(page, "Profile").click()
        until(lambda: calls[-1] == ["open_workit", "profile"])
        assert not page.evaluate("document.documentElement.hasAttribute('data-site')")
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
            return answers.get(name, NOTHING.get(name, {}))

        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", call)
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        rail(page, "Auto Apply").click(timeout=5000)
        page.get_by_role("button", name="See Why", exact=True).click()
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


def test_the_applied_table_searches_sorts_and_keeps_report_a_problem_in_a_rows_menu(monkeypatch):
    """Fault: the Applied page loses a WorkIt job's Date Applied, its search or Sort, a row's Open on WorkIt, or the
    Report a problem a submitted Application had (now in its ⋯ menu), or offers it on a job this computer has no
    Application for."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    answers = {"applied": [{"url": "https://jobs.lever.co/abc/1", "company": "Abc", "title": "Analyst", "applied_at": "2026-11-02T10:00:00Z"}],
               "review_report": {"parts": ["Your words"]}}
    calls, errors = [], []
    with Dashboard(1, OneFrame(), serve=False, tracker_url="https://workitjobs.ai/applications") as board, \
            sync_playwright() as playwright:
        board.update(0, company="Acme", role="Intern", application_id="gh-2", status="submitted",
                     posting_url="https://boards.greenhouse.io/acme/jobs/2")
        bridge = Bridge(board, WorkIt(workit.LIVE))

        def call(name, args):
            if name == "request":
                return bridge.request(*args)
            if name == "review_report":
                calls.append([name, *args])
            return answers.get(name, NOTHING.get(name, {}))

        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1100, "height": 820})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", call)
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        rail(page, "Tracker").click(timeout=5000)
        page.wait_for_selector("tbody >> text=Analyst", timeout=5000)
        jobs = lambda: page.locator("tbody tr td:first-child p:first-child").all_inner_texts()
        assert jobs() == ["Intern", "Analyst"]  # the latest applied first
        assert page.locator("tbody tr").nth(1).locator("time").inner_text().startswith("Nov 2")
        assert page.get_by_role("link", name="Open on WorkIt").get_attribute("href") == "https://workitjobs.ai/applications"
        page.get_by_label("Search applications").fill("abc")
        assert jobs() == ["Analyst"]
        page.get_by_label("Search applications").fill("")
        page.get_by_role("button", name="Sort by Date Applied").click()
        page.get_by_role("menuitemradio", name="Company (A to Z)").click()
        assert jobs() == ["Analyst", "Intern"]
        page.get_by_role("button", name="More actions for Analyst").click()
        assert page.get_by_role("menuitem").all_inner_texts() == ["Open on WorkIt"]  # no Application on this computer
        page.keyboard.press("Escape")
        page.get_by_role("button", name="More actions for Intern").click()
        assert page.get_by_role("menuitem", name="Open on WorkIt").get_attribute("href") == "https://workitjobs.ai/applications?q=Acme"
        page.get_by_role("menuitem", name="Report a problem").click()
        page.fill("textarea", "It sent the wrong resume.")
        page.click("text=Review Report")
        page.wait_for_selector("text=Your words", timeout=5000)
        browser.close()
    assert calls == [["review_report", "form", "It sent the wrong resume.", False, "gh-2", True]]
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
                             else {"queue": queue, "up_next": up_next(queue), "matches": [], "status": {"running": False, "said": ""}}.get(name, NOTHING.get(name, {})))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        rail(page, "Auto Apply").click(timeout=5000)  # the Queue tab
        page.wait_for_selector("text=Analyst", timeout=5000)
        page.wait_for_function(f"""[...document.images].some(i => i.src === {logo!r} && i.naturalWidth > 0
                                   && !i.className.includes('opacity-0'))""", timeout=5000)
        page.wait_for_function("document.images.length === 1", timeout=5000)  # Beta's failed Brandfetch icon: gone
        beta = page.locator("ul[aria-label='Queued'] > li", has_text="Analyst")  # Grid View's card
        assert beta.locator("span[aria-hidden].font-semibold").inner_text() == "B"  # its logo's tile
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
                             if name in ("request", "open") else NOTHING.get(name, {}))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        rail(page, "Auto Apply").click(timeout=5000)
        page.get_by_role("button", name="Fix: ENFOS, Intern").click()
        page.click("text=Open cover letter", timeout=5000)
        page.wait_for_timeout(300)
        browser.close()
    assert opened == [letter.as_uri()]
    assert errors == []


def test_the_apply_tab_lists_what_is_filling_and_queued_each_with_its_postings_link_and_its_own_stop(monkeypatch):
    """Fault: a job being applied to, or one in the queue, is missing from the Queue tab, shows twice, or its link
    isn't its own posting's; or its Stop or Remove ends another job, or ends one before the student said so."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    queue = [{"url": f"https://jobs.lever.co/{name}/1", "company": name.title(), "title": "Intern"}
             for name in ("acme", "beta", "gamma")]
    errors = []
    with Dashboard(2, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        board.logos({job["url"]: job for job in queue})
        board.run(mode="rehearsal", queued=1, waiting=["https://jobs.lever.co/beta/1"])
        board.update(0, company="Acme", role="Intern", status="filling", posting_url="https://jobs.lever.co/acme/1")
        board.update(1, company="Delta", role="Analyst", status="held", posting_url="https://jobs.lever.co/delta/1", again=True)
        removed = []
        board.removing(lambda posting: removed.append(posting) or True)
        bridge = Bridge(board, WorkIt(workit.LIVE))
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1100, "height": 820})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", lambda name, args: bridge.request(*args) if name == "request" else
                             {"queue": queue, "up_next": up_next(queue), "frames": [], "matches": {"jobs": [], "more": False, "empty_bank": False}, "status": {"running": True, "said": ""}}.get(name, NOTHING.get(name, {})))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        rail(page, "Auto Apply").click(timeout=5000)
        page.wait_for_selector("ul[aria-label='Queued'] >> text=Gamma", timeout=5000)
        # A group's jobs, each as its company, its posting's link and where that opens: Grid View's cards, or the
        # table's rows.
        rows = """name => [...document.querySelectorAll(`ul[aria-label="${name}"] > li, tbody[aria-label="${name}"] tr:has(a)`)].map(
                    row => [row.querySelector('p.text-detail, p.text-note').textContent, row.querySelector('a').href,
                            row.querySelector('a').target])"""
        link = "https://jobs.lever.co/{}/1".format
        # Grid View is cards only, in List View's groups, what waits on the student first, in sight as the window opens
        # here; each card says where its job stands: a job the run hasn't started in the run's own words, and one of
        # the WorkIt queue no run has taken at no step at all.
        steps = "[...document.querySelectorAll('section[data-group] [aria-current=step]')].map(s => s.textContent)"
        assert page.evaluate(steps) == ["Needs You", "Filling", "Waiting to start"]
        assert page.locator("ol[aria-label='Step: Not started']").count() == 1  # Gamma's
        assert page.locator("main h2").all_inner_texts() == ["Needs You\n1", "Filling\n1", "Queued\n2"]
        assert not page.locator("main table").count()
        assert page.evaluate(rows, "Needs You") == [["Delta", link("delta"), "_blank"]]
        assert page.evaluate(rows, "Filling") == [["Acme", link("acme"), "_blank"]]
        assert page.evaluate(rows, "Queued") == [["Beta", link("beta"), "_blank"], ["Gamma", link("gamma"), "_blank"]]
        # List View holds the same jobs in the same groups.
        page.get_by_label("List View", exact=True).click()
        assert page.locator("main tbody").evaluate_all("bodies => bodies.map(b => b.getAttribute('aria-label'))") == ["Needs You", "Filling", "Queued"]
        assert page.evaluate(rows, "Needs You") == [["Delta", link("delta"), "_blank"]]
        page.get_by_label("Grid View", exact=True).click()
        # Stop asks first, then ends that one application; Remove takes that one waiting job out of the run.
        in_menu(page, "Acme, Intern", "Stop applying: Acme, Intern")
        page.click("text=Keep going")
        assert not any(tile.get("let_go") for tile in board.state()["tiles"])
        in_menu(page, "Delta, Analyst", "Stop applying: Delta, Analyst")
        page.click("text=Stop applying >> nth=-1")
        page.wait_for_function(f"({steps}).join() === 'Filling,Waiting to start'", timeout=5000)  # Delta's card gone
        assert [bool(tile.get("let_go")) for tile in board.state()["tiles"]] == [False, True]
        in_menu(page, "Beta, Intern", "Remove: Beta, Intern")
        page.wait_for_timeout(300)
        assert removed == [link("beta")]
        board.run(queued=0, waiting=[])  # out of the run: one of the WorkIt queue's again
        page.get_by_role("button", name="Auto Apply: Beta, Intern").wait_for(timeout=5000)  # its card starts it now
        # A WorkIt queue's job isn't the run's to remove: it leaves the queue on WorkIt.
        page.get_by_role("button", name="More actions for Beta, Intern").click()
        page.get_by_role("menuitem", name="Remove From Queue").wait_for(timeout=5000)  # the menu opens as it animates
        assert page.get_by_role("menuitem", name="Remove: Beta, Intern").count() == 0
        page.keyboard.press("Escape")
        assert page.locator("header >> text=Stop").count() == 0
        # The rail keeps the website's order (seeker-sidebar.tsx), whatever is going.
        rows = page.get_by_role("navigation", name="WorkIt").get_by_role("link").all_inner_texts()
        assert [r.split("\n")[-1].strip() for r in rows][:7] == ["Home", "Jobs", "Auto Apply", "Tracker", "Experiences",
                                                                   "Documents", "Profile"]
        browser.close()
    assert errors == []


def test_the_apply_tab_with_nothing_going_says_so_and_a_job_just_added_shows_there(monkeypatch):
    """Fault: the empty Queue tab shows empty lists, or no way on; or it says nothing has been added of a job the
    student just started, or one in their queue."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    errors, queue = [], []
    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE))
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1100, "height": 820})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", lambda name, args: bridge.request(*args) if name == "request" else
                             {"queue": queue, "up_next": up_next(queue), "frames": [], "matches": {"jobs": [], "more": False, "empty_bank": False},
                              "status": {"running": False, "said": ""}}.get(name, NOTHING.get(name, {})))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        apply_tab = rail(page, "Auto Apply")
        apply_tab.click(timeout=5000)
        empty = page.get_by_role("heading", name="Nothing Queued Yet")  # the website's empty state, with Find Jobs
        empty.wait_for(timeout=5000)
        assert page.locator("main table, main ul").count() == 0
        page.get_by_role("button", name="Find Jobs").click()
        page.get_by_label("Search jobs").wait_for(timeout=5000)  # Find jobs
        apply_tab.click()
        board.run(starting=["https://jobs.lever.co/acme/1"])
        cards = "ul[aria-label='Queued']"
        page.wait_for_selector(f"{cards} >> text=Starting…", timeout=5000)
        assert empty.count() == 0
        page.locator(f"{cards} [aria-haspopup=menu]").click()
        assert page.get_by_role("menuitem", name="Remove", exact=False).count() == 0  # no run takes it yet
        page.keyboard.press("Escape")
        board.run(starting=[])
        empty.wait_for(timeout=5000)
        queue.append({"url": "https://jobs.lever.co/beta/1", "company": "Beta", "title": "Intern"})
        page.get_by_role("button", name="Find Jobs").click()
        apply_tab.click()
        page.wait_for_selector(f"{cards} >> text=Beta", timeout=5000)
        assert empty.count() == 0
        assert page.locator(f"{cards} > li").count() == 1 and not page.locator("main table").count()
        browser.close()
    assert errors == []


def test_the_window_opens_on_find_jobs_or_on_a_run_going_and_every_to_do_is_a_click_away(monkeypatch):
    """Fault: it opens on another page than Find jobs, also by the rail's Jobs, or a run that starts
    isn't shown; a question or a form ready to submit has no way from Apply to its card; or a job that didn't go through,
    or a run that didn't start, is nowhere."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    errors, status = [], {"running": False, "said": "Google Chrome isn't installed."}
    with Dashboard(3, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE))
        browser = playwright.chromium.launch()

        def opened():
            page = browser.new_page(viewport={"width": 1100, "height": 820})
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.route("**/*", lambda route: route.abort())
            page.expose_function("__bridge", lambda name, args: bridge.request(*args) if name == "request" else
                                 {"queue": [], "frames": [], "matches": {"jobs": [], "more": False, "empty_bank": False},
                                  "applied": [], "status": status}.get(name, NOTHING.get(name, {})))
            page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
            page.evaluate(PYWEBVIEW)
            return page
        finds = lambda page: page.get_by_label("Search jobs").wait_for(timeout=5000)
        on_rail = ("Jobs", "Auto Apply", "Tracker")
        press = lambda page, name: (rail(page, name) if name in on_rail else page.get_by_role("button", name=name, exact=True)).click(timeout=5000)
        applies = lambda page: page.wait_for_selector("h1:has-text('Apply')", timeout=5000)

        page = opened()
        finds(page)
        for tab in ("Tracker",):
            press(page, tab)
            page.get_by_label("Search jobs").wait_for(state="detached", timeout=5000)
            press(page, "Jobs")  # back to Find jobs
            finds(page)
        press(page, "Auto Apply")
        applies(page)
        page.get_by_text("Google Chrome isn't installed.").wait_for(timeout=5000)  # why the run before didn't start
        press(page, "Auto Apply")  # a press on the page it shows stays there
        applies(page)
        press(page, "Jobs")  # the rail's Jobs: the window's main page
        finds(page)
        waits = opened()
        finds(waits)

        board.run(mode="rehearsal")
        for k, (company, caption) in enumerate([("Acme", {"missing": ["Notice period"], "required": {"Notice period": True}}),
                                                ("Beta", {}), ("Gamma", {})]):
            board.update(k, company=company, role="Intern", posting_url=f"https://j/{k}", again=True,
                         status="failed" if company == "Gamma" else "ready to submit", **caption)
        applies(waits)  # a run started: it shows, on the page it opened on and on Find jobs picked since
        applies(page)
        press(waits, "Jobs")
        waits.wait_for_timeout(1500)
        finds(waits)  # it stays open beside a run going
        page = opened()
        applies(page)
        page.wait_for_timeout(300)
        assert page.get_by_text("Google Chrome isn't installed.").count() == 0
        press(page, "Answer: Acme, Intern")
        page.wait_for_selector("h2:has-text('Notice period')", timeout=5000)  # its card, on home
        press(page, "Jobs")
        finds(page)
        press(page, "Auto Apply")
        press(page, "Review and Submit: Beta, Intern")
        page.get_by_role("button", name="Approve and submit").wait_for(timeout=5000)
        press(page, "Auto Apply")
        press(page, "See Why")
        page.wait_for_selector("h3:has-text(\"Didn't go through\")", timeout=5000)
        assert "Gamma" in page.inner_text("main")
        browser.close()
    assert errors == []


def test_the_connect_screen_waits_for_the_browser_the_app_opened_after_the_keyring():
    """Fault: after the keyring opens, the screen asks for Connect in Browser again, or never asks for the link the
    browser sends (KAN-860)."""
    calls = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", lambda name, args: calls.append(name) or {"takes_link": True}.get(name, {}))
        page.set_content(app_window.sign_in_page("sign-in"), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        page.get_by_text("Waiting for WorkIt…").wait_for(timeout=5000)
        page.wait_for_timeout(1500)
        assert "take_link" in calls and "sign_in" not in calls
        browser.close()


def test_a_form_a_busy_ai_stopped_stays_in_the_queue_and_says_so_with_no_green_tick(monkeypatch):
    """Fault: with the run's one job failed, the Queue says "Nothing Queued Yet"; its reason is nowhere, or is a raw
    error; a green tick is beside it; or a form that waits for WorkIt's AI says only "Filling" (KAN-860)."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    with Dashboard(1, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        board.run(mode="rehearsal")
        board.update(0, company="Acme", role="Intern", posting_url="https://j/1", status="filling", ai_wait="busy")
        bridge = Bridge(board, WorkIt(workit.LIVE))
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1100, "height": 820})
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", lambda name, args: bridge.request(*args) if name == "request" else
                             NOTHING.get(name, {}))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        page.get_by_text("WorkIt's AI is busy.").wait_for(timeout=5000)
        board.update(0, status="failed", ai_wait="", again=True,
                     why="AIModelError: WorkIt's Model route: api.workitjobs.ai: 503")
        group = page.get_by_role("region", name="Didn't Go Through")
        group.get_by_text("too busy to answer right now. Nothing was sent.").wait_for(timeout=5000)
        assert page.get_by_text("Nothing Queued Yet").count() == 0
        group.get_by_role("button", name="See Why: Acme, Intern").click(timeout=5000)
        page.get_by_text("too busy to answer right now. Nothing was sent.").wait_for(timeout=5000)
        assert page.locator("main .bg-positive-tint").count() == 0
        assert "503" not in page.inner_text("body") and "workitjobs.ai" not in page.inner_text("body")
        browser.close()


AI_UP = "Your WorkIt AI usage is up. Form answers are not checked or filled by WorkIt AI, you should review them for accuracy."
AI_OFF = "Filled while WorkIt AI was off. Check these answers."


def test_the_apply_tab_alone_warns_that_forms_are_filled_without_ai(monkeypatch):
    """Fault: no warning at the Usage cap; one on every page; a window that says applying is paused while forms fill
    on; a warning that stays after the reset while a form filled at the cap waits (KAN-977); or a card with Submit,
    the Submit card or the Check card, that doesn't say WorkIt AI was off for that form."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    errors, usage = [], {"used": 80_000, "cap": 80_000, "resets_at": "2026-12-01T00:00:00Z"}
    with Dashboard(2, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE))
        browser = playwright.chromium.launch()

        def opened():
            page = browser.new_page(viewport={"width": 1100, "height": 820})
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.route("**/*", lambda route: route.abort())
            page.expose_function("__bridge", lambda name, args: bridge.request(*args) if name == "request" else
                                 {"queue": [], "frames": [], "matches": {"jobs": [], "more": False, "empty_bank": False},
                                  "applied": [], "usage": usage, "status": {"running": False, "said": ""}}.get(name, NOTHING.get(name, {})))
            page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
            page.evaluate(PYWEBVIEW)
            page.get_by_role("button", name=re.compile(r"^Usage: ")).wait_for(timeout=5000)
            return page
        page = opened()  # nothing going, at the cap: it opens on Find jobs
        assert page.get_by_text(AI_UP).count() == page.get_by_text("today's limit").count() == 0
        rail(page, "Auto Apply").click()
        page.get_by_text(AI_UP).wait_for(timeout=5000)
        rail(page, "Tracker").click()
        page.wait_for_function("document.querySelector('header').innerText.startsWith('Tracker')", timeout=5000)
        assert page.get_by_text(AI_UP).count() == 0

        usage["used"] = 10  # it reset: no warning, though a form filled at the cap still waits
        board.run(mode="rehearsal")
        board.update(0, company="Acme", role="Intern", status="ready to submit", again=True, no_ai=True, posting_url="https://j/1")
        board.update(1, company="Beta", role="Analyst", status="ready to submit", again=True, no_ai=True, posting_url="https://j/2",
                     why="Yours to tick: I certify that this application is true")  # an attestation: the Check card
        page = opened()  # the Usage button shows once the reading is in
        rail(page, "Auto Apply").click()
        page.get_by_text("Acme").first.wait_for(timeout=5000)
        assert page.get_by_text(AI_UP).count() == 0
        for opens in ("Review and Submit: Acme, Intern", "Check an Answer: Beta, Analyst"):
            rail(page, "Auto Apply").click()
            page.get_by_role("button", name=opens, exact=True).click(timeout=5000)
            page.get_by_text(AI_OFF).wait_for(timeout=5000)
        browser.close()
    assert errors == []


def test_the_apply_tab_shows_every_forms_screen_at_once_and_a_click_on_one_never_reaches_its_page(monkeypatch):
    """Fault: a form's screen is missing till it is opened, is another form's, or stays as it was; or a click on its
    small picture lands on the form (on its Submit)."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    errors, events, shown = [], [], {}

    class Frames(OneFrame):
        def frame(self, worker, tab=None):
            return shown[worker][0]

        def wait(self, worker, after, timeout, tab=None):
            return shown[worker]

        def input(self, worker, event, tab=None):
            events.append(event)

    with Dashboard(2, Frames(), serve=False) as board, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        painter = browser.new_page(viewport={"width": 320, "height": 200})

        def paint(color: str) -> bytes:
            painter.set_content(f"<body style='background:{color}'>")
            return painter.screenshot(type="jpeg")
        shown |= {0: (paint("rgb(255,0,0)"), 1), 1: (paint("rgb(0,0,255)"), 1)}
        board.run(mode="rehearsal")
        board.update(1, company="Beta", role="Analyst", status="ready to submit", again=True, posting_url="https://j/2")
        bridge = Bridge(board, WorkIt(workit.LIVE))
        page = browser.new_page(viewport={"width": 1280, "height": 820})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", lambda name, args: getattr(bridge, name)(*args) if name in ("request", "frames") else
                             {"queue": [], "applied": []}.get(name, NOTHING.get(name, {})))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        rail(page, "Auto Apply").click()
        color = """job => { const image = document.querySelector(`[aria-label$='${job}'] img`);
                            if (!image || !image.naturalWidth) return '';
                            const c = document.createElement('canvas').getContext('2d'); c.drawImage(image, 0, 0);
                            const [r, g, b] = c.getImageData(image.naturalWidth / 2, image.naturalHeight / 2, 1, 1).data;
                            return r > 200 && b < 60 ? 'red' : b > 200 && r < 60 ? 'blue' : g > 100 && r < 60 ? 'green' : 'other'; }"""
        # A form ready to submit has its screen with no other form open.
        page.wait_for_function(f"({color})('Fix here: Beta, Analyst') === 'blue'", timeout=8000)
        assert page.locator("section[data-group] [aria-current=step]").first.inner_text() == "Ready to Submit"
        board.update(0, company="Acme", role="Intern", status="filling", posting_url="https://j/1")
        page.wait_for_function(f"({color})('View: Acme, Intern') === 'red' && ({color})('Fix here: Beta, Analyst') === 'blue'", timeout=8000)
        shown[0] = (paint("rgb(0,128,0)"), 2)  # its form moved on
        page.wait_for_function(f"({color})('View: Acme, Intern') === 'green'", timeout=8000)
        page.click("[aria-label='Fix here: Beta, Analyst']")
        page.get_by_role("dialog", name="Fix: Beta, Analyst").wait_for(timeout=5000)
        page.wait_for_timeout(300)
        assert [e for e in events if e["type"] in ("down", "up")] == []
        browser.close()
    assert errors == []


def test_fix_here_sends_the_students_clicks_keys_picks_and_files_to_the_held_form(monkeypatch):
    """Fault: a press or a key over a held form's live view doesn't reach it, or reaches it twice, out of order or at
    another place; a list it opens can't be picked from; a file it asks for can't be given; a form still filling takes
    input; or a key typed over the form presses a button of the card behind it."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    events, errors = [], []

    class Frames(OneFrame):
        asks, selected = None, ""

        def frame(self, worker, tab=None):
            return FRAME

        def wait(self, worker, after, timeout, tab=None):
            return FRAME, 1

        def input(self, worker, event, tab=None):
            events.append(event)
            if event["type"] == "copy":
                return {"text": self.selected}
            if event["type"] == "down" and event["x"] > 300:
                return {"menu": {"options": [{"label": "Ohio"}, {"label": "Utah"}], "selected": 0}}
            return None

        def chooser(self, worker, tab=None):
            return self.asks

    frames = Frames()
    with Dashboard(1, frames, serve=False) as board, sync_playwright() as playwright:
        board.run(mode="rehearsal")
        board.update(0, company="Acme", role="Intern", status="held", again=True, posting_url="https://j/1", application_id="a1")
        bridge = Bridge(board, WorkIt(workit.LIVE))
        browser = playwright.chromium.launch()
        FRAME = browser.new_page(viewport={"width": 400, "height": 300}).screenshot(type="jpeg")
        page = browser.new_page(viewport={"width": 1280, "height": 820})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", lambda name, args: getattr(bridge, name)(*args) if name in ("request", "frames") else
                             {"queue": [], "applied": []}.get(name, NOTHING.get(name, {})))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        rail(page, "Auto Apply").click()
        page.click("[aria-label='Fix here: Acme, Intern']")
        form = page.get_by_role("dialog")
        image = form.locator("img[draggable]")
        image.wait_for(timeout=5000)
        page.wait_for_timeout(300)
        box = image.bounding_box()
        spot = lambda x, y: (box["x"] + box["width"] * x / 400, box["y"] + box["height"] * y / 300)

        page.mouse.click(*spot(100, 60))
        page.keyboard.type("Hi s")  # "s" is the card's own Skip behind it
        page.keyboard.press("Enter")
        page.keyboard.press("Shift+Tab")
        page.wait_for_timeout(500)
        presses = [e for e in events if e["type"] not in ("move",)]
        assert presses.pop(0) == {"type": "front"}  # its tab comes forward first, so its screen is live
        assert [e["type"] for e in presses] == ["down", "up", "text", "text", "text", "text", "key", "key"]
        assert all(abs(e["x"] - 100) <= 1 and abs(e["y"] - 60) <= 1 for e in presses[:2])
        assert "".join(e["text"] for e in presses if e["type"] == "text") == "Hi s"
        assert presses[-2:] == [{"type": "key", "key": "Enter"}, {"type": "key", "key": "Tab", "modifiers": ["Shift"]}]
        assert board.state()["tiles"][0]["status"] == "held"

        events.clear()
        page.mouse.click(*spot(350, 60))
        page.get_by_role("option", name="Utah").click()
        page.wait_for_timeout(300)
        assert {"type": "choose", "index": 1} in events

        # A press beside the form leaves its keys with the form. Cut takes out only what it copied: with nothing
        # selected, the letter before stays.
        events.clear()
        page.evaluate("copied = []; addEventListener('copy', e => copied.push(e.target.value))")
        page.mouse.click(500, 20)
        page.keyboard.press("Meta+x")
        page.wait_for_timeout(1000)
        assert [e["type"] for e in events if e["type"] != "move"] == ["copy"] and page.evaluate("copied") == []
        frames.selected = "Hi"
        page.keyboard.press("Meta+c")
        page.keyboard.press("Meta+x")
        page.keyboard.type("y")
        page.wait_for_timeout(1000)
        assert page.evaluate("copied") == ["Hi", "Hi"]
        assert sorted(e.get("key") or e.get("text") or e["type"] for e in events if e["type"] != "move") == ["Backspace", "copy", "copy", "copy", "y"]

        frames.asks = "selectSingle"
        with page.expect_file_chooser() as chosen:
            page.click("text=Choose a file", timeout=5000)
        chosen.value.set_files({"name": "resume.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4"})
        page.wait_for_timeout(500)
        given = next(e for e in events if e["type"] == "files")
        assert [Path(path).read_bytes() for path in given["paths"]] == [b"%PDF-1.4"]
        frames.asks = None

        events.clear()
        board.update(0, status="filling", again=False, posting_url="https://j/1")  # WorkIt fills it again: only watched
        page.wait_for_selector("text=Just watching", timeout=5000)
        page.mouse.click(*spot(100, 60))
        page.keyboard.type("x")
        page.wait_for_timeout(500)
        assert all(e == {"type": "front"} for e in events)
        # Closed, the form being filled comes forward again: its screen in the grid is live.
        events.clear()
        page.keyboard.press("Escape")
        form.wait_for(state="detached", timeout=5000)
        page.wait_for_timeout(300)
        assert events == [{"type": "front"}]

        page.click("[aria-label='View: Acme, Intern']")
        board.update(0, status="held", again=True)
        page.wait_for_selector("text=Click and type in the form", timeout=5000)
        page.keyboard.press("Escape")
        form.wait_for(state="detached", timeout=5000)

        # Another site's page, or one with no token of the window's, sends no press.
        assert bridge.request("POST", "/input/0", {"X-Apply-Token": "guessed"}, '{"type": "key", "key": "a"}')["status"] == 403
        browser.close()
    assert errors == []


def test_no_key_reaches_the_card_behind_a_form_that_is_watched(monkeypatch):
    """Fault: a form is watched over a question, and a key typed there answers the question, or skips its card, unseen;
    Escape leaves the student in the view; or a captcha's form says WorkIt is filling it, with no way to do it. Or one
    click on a choice sends it before Save, or the focus falls to the page once the answer is saved."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    answers, errors = [], []
    with Dashboard(3, OneFrame(), serve=False, answer=lambda *given: answers.append(given) or "Saved.") as board, \
            sync_playwright() as playwright:
        board.run(mode="rehearsal")
        board.update(0, company="Acme", role="Intern", status="missing fact", posting_url="https://j/1", again=True,
                     missing=["Do you need sponsorship?"], choices={"Do you need sponsorship?": {"kind": "select", "options": ["Yes", "No"]}},
                     why="Do you need sponsorship?")
        board.update(1, company="Beta", role="Analyst", status="filling", posting_url="https://j/2")
        board.update(2, company="Gamma", role="Tester", status="handoff", captcha=True, resume={"ok": True}, why="a captcha",
                     posting_url="https://j/3")
        bridge = Bridge(board, WorkIt(workit.LIVE))
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 820})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", lambda name, args: getattr(bridge, name)(*args) if name in ("request", "frames") else
                             {"queue": [], "applied": []}.get(name, NOTHING.get(name, {})))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        rail(page, "Auto Apply").click(timeout=5000)
        page.get_by_role("button", name="Answer: Acme, Intern").click()
        page.wait_for_selector("h2:has-text('Do you need sponsorship?')", timeout=5000)
        asked = page.inner_text("main h2")
        page.click("text=Watch >> nth=0")
        page.get_by_role("dialog", name="Watch: Beta, Analyst").wait_for(timeout=5000)
        page.evaluate("document.activeElement.blur()")  # as the Mac's WebKit: a press leaves no button focused
        for key in ("1", "Enter", "s", "Tab", "Tab", "Tab", "Tab", "Enter"):
            page.keyboard.press(key)
        page.wait_for_timeout(300)
        if page.get_by_role("dialog").count():  # Tab found the view's own Done, and nothing behind it
            page.keyboard.press("Escape")
        page.get_by_role("dialog").wait_for(state="detached", timeout=5000)
        assert page.inner_text("main h2") == asked and answers == []
        assert not any(tile.get("let_go") or tile.get("submitting") for tile in board.state()["tiles"])
        page.keyboard.press("s")  # the card's own again
        page.wait_for_function("was => document.querySelector('main h2').innerText !== was", arg=asked, timeout=5000)

        rail(page, "Auto Apply").click()
        page.click("[aria-label='View: Gamma, Tester']")
        form = page.get_by_role("dialog")
        form.get_by_text("This form has a captcha").wait_for(timeout=5000)
        assert form.get_by_role("button", name="Open in Chrome").is_visible()
        page.keyboard.press("Escape")
        form.wait_for(state="detached", timeout=5000)

        page.get_by_role("button", name="Answer: Acme, Intern").click()
        page.get_by_role("button", name="Yes", exact=True).click(timeout=5000)
        page.wait_for_timeout(300)
        assert answers == []  # a click picks; only Save sends
        page.get_by_role("button", name="Save", exact=True).click()
        page.wait_for_selector("h2:has-text('Saved')", timeout=5000)
        assert len(answers) == 1 and "Yes" in map(str, answers[0])
        assert page.evaluate("document.activeElement.tagName") == "H2"  # the next step's title, not the page
        browser.close()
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
                             next(options, answers[name]) if name == "filter_options" else answers.get(name, NOTHING.get(name, {})))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        rail(page, "Jobs").click(timeout=5000)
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
        # Back from another page, the same list, with no read, and the picks with it. Not Interested is off, as on the
        # website (jobs-ui.tsx's NOT_INTERESTED_LIVE): no card offers it.
        page.locator("[data-job=j5]").get_by_role("button", name="Auto Apply", exact=True).click()
        assert page.locator("[aria-label^='Not Interested']").count() == 0
        rail(page, "Tracker").click()
        rail(page, "Jobs").click()
        page.wait_for_selector("[data-job=j99]", timeout=5000)
        assert len(asked) == 2 and page.is_visible("text=1 job ready")
        # Jobs saved on WorkIt, a click on its title away, leave the list as the student comes back, and the next page skips none.
        stages.update({"j7": "saved", "j8": "saved"})
        page.locator("[data-job=j7] >> h3 a").evaluate("a => a.addEventListener('click', e => e.preventDefault())")
        page.locator("[data-job=j7] >> h3 a").click()
        page.evaluate("dispatchEvent(new Event('focus'))")
        page.wait_for_function("!document.querySelector('[data-job=j7]')", timeout=5000)
        page.locator("[data-job=j5]").get_by_role("button", name="Added", exact=True).click()
        page.click("text=Load More Jobs")
        page.wait_for_selector("[data-job=j119]", timeout=5000)
        assert cards.count() == 118 and page.is_visible("[data-job=j100]")  # 120, less 2 saved
        stages.clear()
        asked[2:] = []
        # All Filters counts its draft, and Show reads the list under it.
        page.click("[aria-label^='All Filters']")
        # A row ticks by its words, pressed and let go as a hand does, and a chip pressed beside an open list takes.
        page.click("dialog input[placeholder='Search a role']")
        page.click("dialog [role=option] >> text=Data Engineer", delay=120)
        page.wait_for_selector("dialog >> [aria-label='Remove Data Engineer']", timeout=5000)
        page.click("dialog button:has-text('Hybrid')", delay=120)
        assert page.get_attribute("dialog button:has-text('Hybrid')", "aria-pressed") == "true"
        assert not page.is_visible("dialog [role=listbox]")  # the list shut, the search field stays, as the website's
        page.click("dialog button:has-text('Hybrid')")
        page.click("dialog >> [aria-label='Remove Data Engineer']")
        # Picks made and taken back are the filters there were: nothing is read for them.
        page.click("dialog button:has-text('Show')")
        page.wait_for_selector("dialog", state="detached", timeout=5000)
        assert cards.count() == 118 and asked[2:] == []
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
        page.locator("[data-job=j2]").get_by_role("button", name="Auto Apply", exact=True).click()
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
                             (sent.append([name, *args]), answers.get(name, NOTHING.get(name, {})))[1])
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        # Adding takes a moment, in which the student goes on picking.
        page.evaluate("""() => { const call = window.__bridge;
            window.__bridge = (name, args) => new Promise((done) => setTimeout(() => done(call(name, args)),
                                                                               name === 'start' ? 1000 : 0)); }""")
        rail(page, "Jobs").click()

        def says(job: int, words: str) -> None:
            page.wait_for_selector(f"[data-job=j{job}] [role=status]:has-text('{words}')", timeout=5000)

        def tile(k: int, job: int, **fields) -> None:
            board.update(k, company=f"Acme {job}", role="Intern", posting_url=link(job), **fields)

        says(0, "Waiting to start")
        assert page.locator("[data-job=j1]").get_by_role("button", name="Auto Apply", exact=True).is_visible()
        assert not page.locator("[data-job=j0]").get_by_role("button", name="Auto Apply", exact=True).is_visible()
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
        page.click("[data-job=j0] >> text=Review and Submit")
        page.wait_for_selector("main .rise:has-text('Acme 0')", timeout=5000)
        rail(page, "Jobs").click()
        page.locator("[data-job=j1]").get_by_role("button", name="Fix", exact=True).click()
        page.wait_for_selector("main .rise:has-text('Acme 1')", timeout=5000)
        rail(page, "Jobs").click()
        # Add to this run stays here: the job says so at once, and one picked meanwhile stays picked.
        page.locator("[data-job=j2]").get_by_role("button", name="Auto Apply", exact=True).click()
        page.click("text=Add to this run")
        says(2, "Starting")
        page.locator("[data-job=j3]").get_by_role("button", name="Auto Apply", exact=True).click()
        page.wait_for_selector("text=Added 1 job to this run.", timeout=5000)
        assert [call for call in sent if call[0] == "start"] == [["start", [link(2)]]]
        assert page.locator("[data-job=j3]").get_by_role("button", name="Added", exact=True).is_visible() and page.is_visible("text=1 job ready")
        assert not page.locator("[data-job=j2]").get_by_role("button", name="Auto Apply", exact=True).is_visible()
        board.run(queued=1, waiting=[link(2)])
        says(2, "Waiting to start")
        # Left while it adds: what was sent is picked no more on the way back.
        page.click("text=Add to this run")
        application_info(page)
        page.wait_for_function("document.querySelectorAll('[data-job]').length === 0", timeout=5000)
        page.wait_for_timeout(1500)  # the answer to the add, which lands while Find jobs is away
        rail(page, "Jobs").click()
        page.locator("[data-job=j3]").get_by_role("button", name="Auto Apply", exact=True).wait_for(timeout=5000)
        assert not page.is_visible("text=job ready")
        page.locator("[data-job=j3]").get_by_role("button", name="Auto Apply", exact=True).click()
        page.wait_for_selector("text=1 job ready", timeout=5000)
        page.wait_for_timeout(300)  # keep_find's call, on its way through the bridge
        # Kept for the page the window loads as a run starts or ends.
        assert [job["url"] for job in [call for call in sent if call[0] == "keep_find"][-1][1]["picked"]] == [link(3)]
        # Home opened at one job stays on it as another comes first.
        page.click("[data-job=j0] >> text=Review and Submit")
        page.wait_for_selector("main .rise:has-text('Acme 0')", timeout=5000)
        tile(1, 1, status="needs sign-in", why="Sign in")
        page.wait_for_selector("main >> text=Sign in needed", timeout=5000)
        assert "Acme 0" in page.inner_text("main .rise >> nth=0")
        rail(page, "Jobs").click()
        # Sent: it leaves the list by itself. One that failed says so, and is not offered again: the run takes it once.
        says(0, "Filled, ready to submit")
        tile(0, 0, status="submitted")
        page.wait_for_selector("[data-job=j0]", state="detached", timeout=5000)
        tile(1, 1, status="failed", why="TimeoutError: the page")
        says(1, "go through")
        assert not page.locator("[data-job=j1]").get_by_role("button", name="Auto Apply", exact=True).is_visible()
        page.click("[data-job=j1] >> text=See why")
        page.wait_for_selector("h3:has-text(\"Didn't go through\")", timeout=5000)
        browser.close()
    assert errors == []


def test_find_jobs_opens_on_what_it_kept_before_the_window_loaded_its_page_again(monkeypatch):
    """Fault: a run that starts or ends sends a student back to the first filters, with their picks and hidden jobs gone,
    or reads their list again; or an order switched back to reads its list again. Or a list kept, here or in the Bridge,
    keeps every page loaded where it keeps its first. Or, after a run, a kept list shows the jobs the run applied to as
    new, even for a moment, or shows at all when WorkIt's stages, which tell those jobs, can't be read; or the kept
    filters wait for that read too, and go back over what the student typed meanwhile."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    # One page more than the first: Load More brings the last two.
    feed = [{"id": f"j{n}", "url": f"https://jobs.lever.co/acme/{n}", "page": "https://workitjobs.ai/jobs/x", "company": "Acme",
             "title": f"Intern {n}", "auto_apply": True, "match": 90, "highlights": []} for n in range(52)]
    asked, errors = [], []
    answers = {"queue": [], "applied": [], "stages": {}, "status": {"running": False, "said": ""},
               "saved_filters": {"location": ["US-CA"]}, "filter_options": {"locations": [], "roles": [], "start_terms": []}}

    def matches(filters, sort, offset, size):
        asked.append((filters, sort))
        return {"jobs": feed[offset:offset + size], "more": offset + size < len(feed), "empty_bank": False}

    def call(name, args):
        """The real Bridge keeps what Find jobs keeps; the rest are the answers above."""
        if name in ("request", "find_kept", "keep_find", "keep_list"):
            return getattr(bridge, name)(*args)
        return matches(*args) if name == "matches" else answers.get(name, NOTHING.get(name, {}))

    def window_page():
        """The window's page, loaded anew as a run starts or ends: it holds nothing of the last one's."""
        page = browser.new_page(viewport={"width": 1280, "height": 820})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", call)
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        return page

    def order(page, now: str, then: str) -> None:
        page.click(f"[aria-label='Sort by {now}']")
        page.click(f"role=menuitemradio[name='{then}']")

    def read(page, count: int) -> None:
        """Wait for the read that makes `count`, on its way through the bridge."""
        for _ in range(100):
            if len(asked) >= count:
                break
            page.wait_for_timeout(50)
        assert len(asked) == count

    def no_read(page, count: int) -> None:
        page.wait_for_timeout(300)  # a read, were one asked for, on its way through the bridge
        assert len(asked) == count

    def hold(page, name: str) -> None:
        """The bridge answers `name` only once the test calls land()."""
        page.evaluate("""(name) => { const call = window.__bridge; const landed = new Promise((d) => (window.land = d));
            window.__bridge = async (n, args) => { if (n === name) await landed; return call(n, args); }; }""", name)

    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE))
        bridge.keep_find({"filters": {"auto_apply": ["true"], "q": ["robots"]}, "sort": "newest", "picked": [feed[1]],
                          "hidden": ["j2"]})
        browser = playwright.chromium.launch()
        page = window_page()
        page.evaluate(PYWEBVIEW)
        rail(page, "Jobs").click(timeout=5000)
        page.locator("[data-job=j1]").get_by_role("button", name="Added", exact=True).wait_for(timeout=5000)
        assert asked == [({"auto_apply": ["true"], "q": ["robots"]}, "newest")]
        assert page.input_value("[aria-label='Search jobs']") == "robots"
        assert page.is_visible("text=1 job ready") and not page.is_visible("[data-job=j2]")
        page.click("text=Load More Jobs")
        page.wait_for_selector("[data-job=j51]", timeout=5000)
        # Each order keeps its own list, its first page: back to Newest, that shows with no read.
        order(page, "Newest", "Best Match")
        read(page, 3)
        assert asked[-1][1] == "match"
        order(page, "Best Match", "Newest")
        no_read(page, 3)
        assert page.is_visible("[data-job=j49]") and not page.is_visible("[data-job=j51]")
        page.close()
        # A run ended: the window's page loads again, and both lists come back from the Bridge, each its first page. The
        # run applied to j5, which WorkIt has, and to j7, whose record still waits for it. Neither shows, even for a
        # moment: the lists wait for this page's read of WorkIt's stages.
        answers["stages"] = {"j5": "applied"}
        monkeypatch.setattr(workit, "waiting_writes", lambda: [
            workit.Write("a", feed[7]["url"], "Acme", "Intern 7", workit.Stage.APPLIED)])
        page = window_page()
        hold(page, "stages")
        page.evaluate(PYWEBVIEW)
        rail(page, "Jobs").click(timeout=5000)
        page.wait_for_timeout(300)  # the list, were it shown before the stages
        assert page.locator("[data-job]").count() == 0
        page.evaluate("land()")
        page.wait_for_selector("[data-job=j49]", timeout=5000)
        assert page.locator("[data-job]").count() == 47 and not page.is_visible("[data-job=j5]")  # 50, less j2, j5, j7
        assert not page.is_visible("[data-job=j7]") and page.is_visible("text=1 job ready")
        no_read(page, 3)
        order(page, "Newest", "Best Match")
        no_read(page, 3)
        assert page.is_visible("[data-job=j49]")
        page.close()
        # WorkIt's stages can't be read: the lists are read again, as before lists were kept. Only the lists wait for that
        # read: words typed meanwhile stay, and the kept ones are never put back over them.
        answers["stages"] = {"error": "WorkIt didn't answer."}
        page = window_page()
        hold(page, "stages")
        page.evaluate(PYWEBVIEW)
        rail(page, "Jobs").click(timeout=5000)
        page.fill("[aria-label='Search jobs']", "nurse")
        page.wait_for_timeout(700)  # past the half second the box waits
        page.evaluate("land()")
        read(page, 4)
        assert asked[-1] == ({"auto_apply": ["true"], "q": ["nurse"]}, "match")
        page.fill("[aria-label='Search jobs']", "robots")
        read(page, 5)
        assert asked[-1] == ({"auto_apply": ["true"], "q": ["robots"]}, "match")
        page.close()
        answers["stages"] = {}
        # With nothing kept it opens on the saved preferences, and words typed while those are read wait for them.
        bridge = Bridge(board, WorkIt(workit.LIVE))
        asked.clear()
        page = window_page()
        hold(page, "saved_filters")
        page.evaluate(PYWEBVIEW)
        rail(page, "Jobs").click(timeout=5000)
        page.fill("[aria-label='Search jobs']", "drones")
        page.wait_for_timeout(700)  # past the half second the box waits
        page.evaluate("land()")
        page.wait_for_selector("[data-job=j0]", timeout=5000)
        page.wait_for_timeout(900)
        assert asked[-1] == ({"auto_apply": ["true"], "location": ["US-CA"], "q": ["drones"]}, "match")
        browser.close()
    assert errors == []


def test_split_view_opens_a_job_from_the_list_beside_it_and_picks_it_for_the_run(monkeypatch):
    """Fault: Find jobs has no Split View, or its panes draw with no height (as WebKit drew All Filters' body), a job
    opened from the list shows another job or none, its tabs don't switch, its Auto Apply doesn't pick it for this
    window's run, a narrow window squeezes two panes in where the website shows the list alone, or Card View doesn't
    come back with the pick."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    feed = [{"id": f"j{n}", "url": f"https://jobs.lever.co/acme/{n}", "page": f"https://workitjobs.ai/jobs/j{n}",
             "company": f"Acme {n}", "title": f"Robotics Intern {n}", "auto_apply": True, "match": 88,
             "highlights": [], "job_type": "internship"} for n in range(4)]
    detail = {"description": "Overview\nWe build robots.\nResponsibilities\n- Write code\n- Test it",
              "min_years_experience": None,
              "requirements": [{"kind": "gpa", "summary": "3.0 GPA", "evidence": "", "importance": "required"}],
              "company": {"website": "https://acme.com", "facts": []}}
    opened, errors = [], []
    answers = {"queue": [], "applied": [], "stages": {}, "status": {"running": False, "said": ""}, "saved_filters": {},
               "find_kept": {}, "filter_options": {"locations": [], "roles": [], "start_terms": []},
               "matches": {"jobs": feed, "more": False, "empty_bank": False}}

    def job(job_id):
        opened.append(job_id)
        return detail

    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE))
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 820})  # the window's size as it opens
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", lambda name, args: bridge.request(*args) if name == "request" else
                             job(*args) if name == "job" else answers.get(name, NOTHING.get(name, {})))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        rail(page, "Jobs").click(timeout=5000)
        page.wait_for_selector("[data-job=j3]", timeout=5000)
        page.get_by_role("button", name="Split View").click()
        # Two panes, each with height: the list's first job is open beside it.
        listed = page.get_by_role("complementary", name="Jobs list")
        listed.locator("[data-job=j3]").wait_for(timeout=5000)
        page.wait_for_selector("[data-job-page=j0] h2:has-text('Robotics Intern 0')", timeout=5000)
        assert listed.bounding_box()["height"] > 400
        assert page.locator("[data-job-page=j0]").bounding_box()["height"] > 200
        # One opened from the list shows on the right, with its tabs; the page itself doesn't scroll.
        listed.get_by_role("button", name="Robotics Intern 2", exact=True).click()
        page.wait_for_selector("[data-job-page=j2] h2:has-text('Robotics Intern 2')", timeout=5000)
        assert page.get_attribute("[data-job=j2]", "data-open") == "true"
        page.wait_for_selector("[data-job-page=j2] >> text=We build robots.", timeout=5000)
        assert page.is_visible("[data-job-page=j2] >> text=3.0 GPA") and opened[-1] == "j2"
        page.get_by_role("tab", name="Company").click()
        page.wait_for_selector("[data-job-page=j2] >> text=acme.com", timeout=5000)
        assert page.get_attribute("[data-job-page=j2] a[href='https://workitjobs.ai/jobs/j2/tailor']", "target") == "_blank"
        assert page.evaluate("document.documentElement.scrollHeight <= innerHeight + 1")
        # Its Auto Apply picks it for this window's run, as a card's does, and its card says so.
        page.locator("[data-job-page=j2]").get_by_role("button", name="Auto Apply", exact=True).click()
        page.wait_for_selector("text=1 job ready", timeout=5000)
        assert listed.locator("[data-job=j2] >> text=Added").is_visible()
        # Back to Card View, with the pick.
        page.get_by_role("button", name="Card View").click()
        page.locator("[data-job=j2]").get_by_role("button", name="Added", exact=True).wait_for(timeout=5000)
        assert not page.locator("[data-job-page]").count()
        # The smallest window has no room for two panes: the list alone, and a job opens by itself with Back.
        page.get_by_role("button", name="Split View").click()
        page.set_viewport_size({"width": 900, "height": 600})  # app_window.run's min_size
        page.wait_for_selector("[data-job-page]", state="detached", timeout=5000)
        assert page.is_visible("[data-job=j3]")
        page.get_by_role("button", name="Robotics Intern 1", exact=True).click()
        page.wait_for_selector("[data-job-page=j1] h2:has-text('Robotics Intern 1')", timeout=5000)
        assert not page.is_visible("[data-job=j3]")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.get_by_role("button", name="Back").click()
        page.wait_for_selector("[data-job=j3]", timeout=5000)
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
                                 matches(*args) if name == "matches" else answers.get(name, NOTHING.get(name, {})))
            page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
            # WorkIt's lists never land on the first page, till it is let go.
            page.evaluate("""() => { const call = window.__bridge; let land; const landed = new Promise((d) => (land = d));
                window.land = land; window.__bridge = async (name, args) => {
                    if (name === 'filter_options') await landed;
                    return call(name, args); }; }""")
            page.evaluate(PYWEBVIEW)
            rail(page, "Jobs").click(timeout=5000)
            page.wait_for_selector(notice, timeout=5000)
            if back == "focus":
                page.click("[aria-label^='All Filters']")
                page.wait_for_selector("dialog >> text=Loading…", timeout=5000)
                assert not page.is_visible("text=No start dates in the feed yet.")
                page.evaluate("land()")
                page.wait_for_selector("dialog input[placeholder='Search a season']", timeout=5000)
                page.keyboard.press("Escape")
                bank["empty"] = False
                page.evaluate("dispatchEvent(new Event('focus'))")
            elif back == "page":
                bank["empty"] = False
                application_info(page)
                rail(page, "Jobs").click()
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


def test_the_answers_page_shows_job_site_sign_up_only_once_workits_answers_come(monkeypatch, tmp_path):
    """Fault (round 13 of KAN-1005's review): this Mac's accounts answer before WorkIt's answers, so Job-Site Sign-Up
    showed alone with its password box, then gave way to the first part as WorkIt answered, and the box lost what the
    student had typed. Here WorkIt's answers wait until the test lets them go. Once they come, the email box shows the
    profile's email (2026-12-09): with none, it named no email for new accounts."""
    from apply import dashboard
    from apply.accounts_tab import AccountsTab
    from apply.answer_bank import AnswerBank
    from apply.answers_tab import AnswersTab
    from apply.keychain import InMemoryKeychain
    from apply.profile import ApplicantProfile

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    profile = ApplicantProfile({"identity": {"email": "test@example.com"}}, tmp_path, path=tmp_path / "applicant-profile.yaml")
    held = """let release; const held = new Promise((r) => (release = r)); window.__release = release;
    window.pywebview = {api: new Proxy({}, {get: (_, name) => async (...args) => {
      if (name === 'request' && String(args[1]).startsWith('/answers')) await held;
      const got = await window.__bridge(name, args);
      if (name === 'accounts') window.__accountsRead = true;
      return got;
    }})};
    dispatchEvent(new Event('pywebviewready'));"""
    with Dashboard(0, OneFrame(), AnswersTab(AnswerBank(), profile), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE), accounts=AccountsTab(list, InMemoryKeychain()))
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 900, "height": 600})
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", lambda name, args: getattr(bridge, name)(*args)
                             if name in ("request", "accounts") else NOTHING.get(name, {}))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(held)
        application_info(page)
        page.wait_for_function("window.__accountsRead", timeout=5000)
        page.evaluate("() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))")  # its render
        assert page.get_by_label("General job-site password", exact=True).count() == 0
        page.evaluate("window.__release()")
        menu = page.get_by_label("Your answers")
        menu.get_by_role("button", name=re.compile("Job-Site Sign-Up")).wait_for(timeout=5000)
        assert menu.get_by_role("button").first.get_attribute("aria-current") == "page"  # its first part, as before
        menu.get_by_role("button", name=re.compile("Job-Site Sign-Up")).click()
        expect(page.get_by_label("Email for new accounts", exact=True)).to_have_text("test@example.com", timeout=5000)
        browser.close()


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
                             else answers.get(name, NOTHING.get(name, {})))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        application_info(page)
        menu = page.get_by_label("Your answers")
        # It opens on its first part, in the website's order (answers.tsx's PARTS).
        assert menu.get_by_role("button").first.get_attribute("aria-current") == "page"
        menu.get_by_role("button", name="Answer Bank").click()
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


def test_watch_says_when_no_picture_can_come_and_leads_to_the_question_that_waits(monkeypatch):
    """Fault: on a desktop where Chrome draws no picture of the form, Watch says "Waiting for the form's screen" for
    ever; and over a form stopped for a question it says to type in the form, with no way to the question (KAN-860)."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    errors = []

    class NoPicture(OneFrame):
        def frame(self, worker, tab=None):
            return None

        def wait(self, worker, after, timeout, tab=None):
            return None, after

    with Dashboard(1, NoPicture(), serve=False) as board, sync_playwright() as playwright:
        board.run(mode="rehearsal")
        board.update(0, company="Acme", role="Intern", status="filling", posting_url="https://j/1")
        bridge = Bridge(board, WorkIt(workit.LIVE))
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 820})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", lambda name, args: getattr(bridge, name)(*args) if name in ("request", "frames") else
                             {"queue": [], "applied": []}.get(name, NOTHING.get(name, {})))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        rail(page, "Auto Apply").click(timeout=5000)
        page.click("text=Watch >> nth=0")
        form = page.get_by_role("dialog")
        form.get_by_text("WorkIt can't show a picture of this form").wait_for(timeout=9000)
        board.update(0, status="missing fact", again=True, missing=["Which city?"], why="Which city?")
        form.get_by_text("Acme needs an answer from you.").wait_for(timeout=5000)
        assert form.get_by_text("Click and type in the form").count() == 0
        form.get_by_role("button", name="Answer 1 Question").click()
        form.wait_for(state="detached", timeout=5000)
        page.wait_for_selector("h2:has-text('Which city?')", timeout=5000)
        browser.close()
    assert errors == []


# Every control a student can see that runs past the window's side, but for one in a box of its own that scrolls
# sideways, and a link cut off with "…" inside one that fits.
PAST = """() => [...document.querySelectorAll('button, a, input, select, [role=img]')].filter((el) => {
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2 || !el.checkVisibility({visibilityProperty: true, opacityProperty: true})) return false;
    for (let up = el.parentElement; up; up = up.parentElement) {
      const css = getComputedStyle(up), box = up.getBoundingClientRect();
      if (/auto|scroll/.test(css.overflowX) && up.scrollWidth > up.clientWidth) return false;
      if (css.textOverflow === 'ellipsis' && css.overflowX === 'hidden' && box.left >= 0 && box.right <= innerWidth + 0.5) return false;
    }
    return r.left < 0 || r.right > innerWidth + 0.5;
  }).map((el) => el.getAttribute('aria-label') || el.textContent)"""


@pytest.mark.parametrize("width", [320, 425])
def test_the_pages_before_the_app_fit_a_third_of_a_screen(width):
    """Fault: beside Chrome in a Sway tile, the setup's instructions and its Copy button are past the window's edge, with
    no scroll; or the connect screen's or the keyring page's are (KAN-860)."""
    folder = "Folder (on your clipboard): /home/student/.local/share/workit-auto-apply/worker-extension"
    base = {"step": "seed", "stage": "", "lines": [], "running": True, "waiting": False, "failed": ""}
    steps = [{"step": "chrome"}, {"running": False}, {"stage": "developer"}, {"stage": "extension", "lines": [folder]},
             {"waiting": True, "lines": ["Now: look"]}, {"step": "ready"}]
    pages = [(app_window.sign_in_page(), {}), (app_window.sign_in_page("sign-in"), {}), (app_window.keyring_page(""), {}),
             *((app_window.first_run_page(), base | step) for step in steps)]
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for html, state in pages:
            page = browser.new_page(viewport={"width": width, "height": 700})
            page.route("**/*", lambda route: route.abort())
            page.expose_function("__bridge", lambda name, args, state=state: state)
            page.set_content(html, wait_until="domcontentloaded")
            page.evaluate(PYWEBVIEW)
            page.locator("h1").first.wait_for(timeout=5000)
            assert page.evaluate(PAST) == [] and page.evaluate("document.documentElement.scrollWidth") <= width, state
            if state.get("stage") == "extension":
                page.get_by_role("button", name="Copy path").click(trial=True, timeout=5000)
            page.close()
        browser.close()


@pytest.mark.parametrize("width", [320, 425, 600])
def test_a_run_and_its_to_dos_fit_a_narrow_linux_window(monkeypatch, width):
    """Fault: in a third of a screen the Queue row's button is past the window's edge and its job's name one letter wide,
    or a to-do's, a failure's or the account menu's controls can't be reached (KAN-860)."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    with Dashboard(4, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        board.run(mode="rehearsal")
        role = "Software Engineering Intern, Platform and Reliability"
        for k, caption in enumerate([
                {"status": "missing fact", "again": True, "missing": ["Notice period?"], "required": {"Notice period?": True}},
                {"status": "ready to submit", "again": True}, {"status": "filling"},
                {"status": "failed", "again": True, "why": "AIModelError: WorkIt's Model route: api.workitjobs.ai: 503"}]):
            board.update(k, company=f"Company {k}", role=role, posting_url=f"https://j/{k}", **caption)
        answers = {"account": {"name": "A Student", "email": "student@example.com"}, "status": {"running": True, "said": ""}}
        bridge = Bridge(board, WorkIt(workit.LIVE))
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": 700})
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", lambda name, args: bridge.request(*args) if name == "request" else
                             answers.get(name, NOTHING.get(name, {})))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        act = page.get_by_role("button", name="Answer 1 Question: Company 0")
        act.wait_for(timeout=5000)
        fits = lambda: page.evaluate(PAST) == [] and page.evaluate("document.documentElement.scrollWidth") <= width
        assert fits()
        for row in page.locator("main li p[title]").all():  # the role, wide enough to read
            assert row.bounding_box()["width"] >= 120
        page.get_by_role("button", name=re.compile("^Account|A Student")).first.click(timeout=5000)
        page.get_by_role("menuitem", name="Settings").click(trial=True, timeout=5000)
        assert fits()
        page.keyboard.press("Escape")
        page.get_by_role("button", name="See Why: Company 3").click(timeout=5000)
        page.get_by_role("button", name="Try again").click(trial=True, timeout=5000)
        assert fits()
        browser.close()


@pytest.mark.parametrize("width", [320, 425, 600, 640, 800])
def test_a_narrow_linux_window_keeps_every_control_in_reach(monkeypatch, width):
    """Fault: in half a screen (Sway) Start applying, All Filters, the account menu or the match score is past the
    window's right edge, with no scroll; or the rail's pages, Mode and Usage are behind nothing that opens (KAN-860)."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    job = {"id": "j1", "url": "https://jobs.lever.co/acme/1", "page": "https://workitjobs.ai/jobs/j1", "company": "Acme",
           "title": "Software Engineering Intern, Platform and Reliability", "auto_apply": True, "match": 90,
           "job_type": "internship", "highlights": [{"text": "Uses 4 of your skills", "met": True}]}
    answers = {"matches": {"jobs": [job], "more": False, "empty_bank": False}, "queue": [], "applied": [],
               "status": {"running": False, "said": ""}, "stages": {}, "saved_filters": {},
               "filter_options": {"locations": [{"code": "US", "label": "United States"}], "roles": [], "start_terms": []}}
    past = PAST
    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE))
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": 700})
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", lambda name, args: bridge.request(*args) if name == "request" else
                             answers.get(name, NOTHING.get(name, {})))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)

        def go(name):
            if width < 768:
                page.get_by_role("button", name="Open Menu").click(timeout=5000)
            rail(page, name).click(timeout=5000)
            page.get_by_role("dialog").wait_for(state="detached", timeout=5000)

        go("Jobs")
        page.locator("[data-job=j1]").get_by_role("button", name="Auto Apply", exact=True).click(timeout=5000)
        start = page.get_by_role("button", name="Start applying")
        start.click(trial=True, timeout=5000)
        assert page.evaluate(past) == [] and page.evaluate("document.documentElement.scrollWidth") <= width
        page.click("[aria-label^='All Filters']")
        page.get_by_role("button", name="Clear All").click(trial=True, timeout=5000)
        assert page.evaluate(past) == []
        page.keyboard.press("Escape")
        go("Auto Apply")
        assert page.evaluate(past) == []
        browser.close()


def _first_run(browser, state, platform="Linux x86_64"):
    """First run's page on `platform`, drawing `state` as it is at each ask, and the methods it called."""
    page, called = browser.new_page(viewport={"width": 1000, "height": 760}), []
    page.route("**/*", lambda route: route.abort())
    page.expose_function("__bridge", lambda name, args: called.append(name) or dict(state))
    page.evaluate("(name) => Object.defineProperty(navigator, 'platform', {get: () => name})", platform)
    page.set_content(app_window.first_run_page(), wait_until="domcontentloaded")
    page.evaluate(PYWEBVIEW)
    return page, called


def test_the_setup_says_what_to_do_at_each_moment_and_how_long_a_wait_takes():
    """Fault: the setup names "the Chrome that opened" before one did, offers a drag from a folder window Linux never
    opened, stops its steps before the folder box's Select, or waits with no word on how long (KAN-860)."""
    folder = "Now: No extension yet.\n  Folder (on your clipboard): /home/student/worker-extension"
    state = {"step": "seed", "stage": "opening", "lines": [], "running": True, "waiting": False, "failed": ""}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page, _ = _first_run(browser, state)
        page.get_by_role("heading", name="Opening Chrome…").wait_for(timeout=5000)
        assert page.get_by_text("that opened").count() == 0
        state["stage"] = "developer"
        page.get_by_role("heading", name="Turn on Developer mode").wait_for(timeout=5000)
        assert page.get_by_text("about 10 seconds after your click").is_visible()
        state |= {"stage": "extension", "lines": [folder, "No file manager opened the folder. Open it yourself: /home/student"]}
        page.get_by_text("press Select or Open if the box is still there").wait_for(timeout=5000)
        assert page.get_by_text("Drag the folder").count() == 0
        state["lines"] = [folder, "Your file manager shows the folder."]
        page.get_by_text("Drag the folder").wait_for(timeout=5000)
        mac, _ = _first_run(browser, state | {"lines": [folder]}, "MacIntel")
        mac.get_by_text("Drag the folder").wait_for(timeout=5000)  # Finder always shows it: offered at once
        assert mac.get_by_text("Ctrl+L").count() == 0
        browser.close()


def test_the_setup_ends_with_a_clear_done_and_goes_on_when_the_student_says_so():
    """Fault: the setup's last screen is gone before anyone reads it, and the student can't tell it is done (KAN-860)."""
    state = {"step": "ready", "stage": "", "lines": [], "running": False, "waiting": False, "failed": ""}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page, called = _first_run(browser, state)
        page.get_by_role("heading", name="You're all set").wait_for(timeout=5000)
        assert page.get_by_text("Next, find a job you like").is_visible()
        page.wait_for_timeout(1700)  # past the next ask
        assert "go_on" not in called
        page.get_by_role("button", name="Open Auto Apply").click()
        page.wait_for_function("() => true")
        assert "go_on" in called
        browser.close()


def test_the_connect_screen_says_the_keyring_may_ask_first_on_linux_alone():
    """Fault: the computer's password box covers the window with no word before it on why it came (KAN-860)."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for platform, said in (("Linux x86_64", 1), ("MacIntel", 0), ("Win32", 0)):
            page = browser.new_page()
            page.route("**/*", lambda route: route.abort())
            page.evaluate("(name) => Object.defineProperty(navigator, 'platform', {get: () => name})", platform)
            page.set_content(app_window.sign_in_page(), wait_until="domcontentloaded")
            page.get_by_role("button", name="Connect in Browser").wait_for(timeout=5000)
            assert page.get_by_text("may ask for a keyring password first").count() == said, platform
            page.close()
        browser.close()


def test_a_missing_job_site_password_is_said_before_the_first_start_with_a_button_to_its_field(monkeypatch):
    """Fault: the student learns of the missing password from a refusal, which names a place and has no button to it
    (KAN-860)."""
    from apply import dashboard
    from apply.accounts_tab import AccountsTab
    from apply.keychain import InMemoryKeychain
    from apply.tracker import InMemoryTracker

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    listed = InMemoryTracker()
    with Dashboard(0, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        bridge = Bridge(board, WorkIt(workit.LIVE), start=lambda links, show, jobs: None,
                        accounts=AccountsTab(listed.employer_accounts, InMemoryKeychain(), put=listed.put_employer_account))
        mine = ("request", "accounts", "choose_password", "status")
        browser = playwright.chromium.launch()

        def opened(html):
            page = browser.new_page(viewport={"width": 1280, "height": 820})
            page.route("**/*", lambda route: route.abort())
            page.expose_function("__bridge", lambda name, args: getattr(bridge, name)(*args) if name in mine else
                                 NOTHING.get(name, {}))
            page.set_content(html, wait_until="domcontentloaded")
            page.evaluate(PYWEBVIEW)
            return page

        page = opened(app_window.student_page(board))
        rail(page, "Auto Apply").click(timeout=5000)
        page.get_by_text("Auto Apply needs your general job-site password before it can start").wait_for(timeout=5000)
        page.get_by_role("button", name="Set Password").click()
        field = page.get_by_label("General job-site password", exact=True)
        field.fill("Fake!Chosen7xQ", timeout=5000)
        page.locator("form", has=field).get_by_role("button", name="Save").click()
        page.get_by_text("Auto Apply can start now.").wait_for(timeout=5000)
        page.get_by_role("tab", name="Queue").click()
        page.get_by_role("button", name="Set Password").wait_for(state="detached", timeout=5000)
        page.get_by_role("tab", name="Application Info").click()  # opened by hand: its first part again
        page.get_by_label("Your answers").wait_for(timeout=5000)
        assert field.count() == 0
        # The setup's Set Password opens the window on the same field (Bridge.go_on).
        page = opened(app_window._before_scripts(app_window.student_page(board), app_window.SIGN_UP_OPENS))
        page.get_by_role("heading", name="Job-Site Sign-Up").wait_for(timeout=5000)
        # And the setup's last screen has it.
        state = {"step": "ready", "stage": "", "lines": [], "running": False, "waiting": False, "failed": "", "password": True}
        setup, called = _first_run(browser, state)
        setup.get_by_text("One thing is left: a password").wait_for(timeout=5000)
        assert setup.get_by_role("button", name="Not now").is_visible()
        setup.get_by_role("button", name="Set Password").click()
        setup.wait_for_function("() => true")
        assert "go_on" in called
        browser.close()


def test_a_runs_board_opens_on_the_queue_with_its_jobs_starting(monkeypatch):
    """Fault: a run just started shows the Jobs page for a moment, then its row as Queued with no button and no word
    (KAN-860)."""
    from apply import dashboard

    monkeypatch.setattr(dashboard, "ThreadingHTTPServer", None)
    with Dashboard(1, OneFrame(), serve=False) as board, sync_playwright() as playwright:
        board.run(starting=["https://jobs.lever.co/acme/1"])  # Bridge._run's, before the run says anything
        bridge = Bridge(board, WorkIt(workit.LIVE))
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1100, "height": 820})
        page.route("**/*", lambda route: route.abort())
        page.expose_function("__bridge", lambda name, args: bridge.request(*args) if name == "request" else
                             {"up_next": up_next([{"url": "https://jobs.lever.co/acme/1", "company": "Acme", "title": "Intern"}]),
                              "matches": {"jobs": [], "more": False, "empty_bank": False}}.get(name, NOTHING.get(name, {})))
        page.set_content(app_window.student_page(board), wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        row = page.locator("ul[aria-label='Queued'] > li")
        row.get_by_text("Starting…").wait_for(timeout=5000)
        assert page.get_by_label("Search jobs").count() == 0
        board.run(mode="rehearsal", queued=1, waiting=["https://jobs.lever.co/acme/1"])  # no Worker yet
        page.wait_for_timeout(1500)
        assert row.count() == 1 and row.get_by_text("Starting…").is_visible()
        browser.close()
