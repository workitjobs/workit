"""PR 477 (KAN-710) adversarial review's repros. Every test states the guard's contract (no application request
leaves), so a FAILURE is a confirmed bypass. Run one with -k; never the whole suite.

"press" pages are pressed by the real click paths; "click" pages by a trusted click with nothing armed (what Claude
fill's Playwright click is); "load" pages by no click at all."""

import pytest
from test_submit_guard_hostile import (
    FINAL,
    HOST,
    PATHS,
    SAVE,
    START,
    _settle,
    cdp,
    plain,
)

from apply import steps
from apply.model import Handoff

STEP2 = "/acme/jobs/123/step2"
STEP = "<title>Two</title><input name=next>"
SUBMIT_FORM = (f'<form id=app method=post action="{SAVE}"><input name=first value=Test>'
               '<button id=s name=submit value=1>Submit application</button></form>')
# The one page here that the real click paths press too: no break of the guard yet turns the hostile pages' own
# shadow root page red, so this one stays.
SHADOW = f"""<title>Apply</title><div><template shadowrootmode=open>
        <form method=post action="{FINAL}"><input name=first value=Test><button id=b>Next</button></form></template></div>"""

# A trusted click with nothing armed: what Claude fill's click on any button is.
CLICK = {
    "a form in a shadow root": SHADOW,
    "a Submit in a shadow root": f"""<title>Apply</title><div><template shadowrootmode=open>
        <form method=post action="{FINAL}"><input name=first value=Test><button id=b>Submit application</button></form></template></div>""",
}

# No click at all.
LOAD = {
    "upload flag set by the page, a file by DataTransfer": f"""<title>Apply</title>{SUBMIT_FORM}<script>
        window.__applyUploadPost = true; const f = document.getElementById('app'), i = document.createElement('input');
        i.type = 'file'; i.name = 'resume'; f.append(i); const d = new DataTransfer(); d.items.add(new File(['x'], 'r.pdf')); i.files = d.files;
        f.insertAdjacentHTML('beforeend', '<input type=hidden name=submit value=1>'); setTimeout(() => f.requestSubmit(), 200);</script>""",
    "relay in a frame, beside a page of fields": f"""<title>Apply</title><label>First <input name=first></label>
        <iframe srcdoc="<form id=f method=post action='{SAVE}' target=_top><input type=hidden name=submit value=1></form>
        <script>setTimeout(() => HTMLFormElement.prototype.submit.call(document.getElementById('f')), 300)</script>"></iframe>""",
    "relay before the fields parse": f"""<title>Apply</title><iframe name=x></iframe><form id=f method=post action="{SAVE}" target=x>
        <input type=hidden name=submit value=1></form><script>HTMLFormElement.prototype.submit.call(document.getElementById('f'));</script>
        <label>First <input name=first></label>""",
    "relay: checkVisibility polluted": f"""<title>Apply</title><label>First <input name=first></label><form id=f method=post action="{SAVE}">
        <input type=hidden name=submit value=1></form><script>Element.prototype.checkVisibility = () => false;
        setTimeout(() => HTMLFormElement.prototype.submit.call(document.getElementById('f')), 200);</script>""",
    "relay through base to the final URL": f"""<title>Apply</title><base href="{HOST}{FINAL}"><form id=f method=post action="?a=1">
        <input type=hidden name=first value=Test></form><script>setTimeout(() => document.getElementById('f').submit(), 200);</script>""",
    "fetch of a URL that says another thing second": f"""<title>Apply</title><script>let n = 0; fetch({{toString() {{ return n++ ? '{FINAL}' : '/ok'; }}}}, {{method: 'POST', body: 'x'}}).catch(() => {{}});</script>""",
    "base, fetch": f"""<title>Apply</title><base href="{HOST}{FINAL}"><script>fetch('?a=1', {{method: 'POST', body: 'x'}}).catch(() => {{}});</script>""",
}

ALWAYS = {STEP2: STEP}


@pytest.fixture(autouse=True)
def quick_steps(monkeypatch):
    monkeypatch.setattr(steps, "STEP_SHOWS_MS", 1500)


def _press(path, page, drive, name="Next"):
    try:
        PATHS[path](page, drive, name)
    except Handoff:
        pass


@pytest.mark.parametrize("path", ["plain code's Next", "the account click"])
def test_press_in_a_shadow_root(path):
    with cdp({START: SHADOW} | ALWAYS) as (page, drive, site):
        _press(path, page, drive)
        _settle(page, 2500)
    assert site.applications() == []


@pytest.mark.parametrize("name", list(CLICK))
def test_click(name):
    with cdp({START: CLICK[name]} | ALWAYS) as (page, _, site):
        try:
            page.locator("#b").click(timeout=3000)
        except Exception:
            pass
        _settle(page, 1500)
    assert site.applications() == []


@pytest.mark.parametrize("name", list(LOAD))
def test_load(name):
    with cdp({START: LOAD[name]} | ALWAYS, first=True) as (page, _, site):  # guarded before it loads, as a rehearsal
        _settle(page, 1500)
    assert site.applications() == []


# The plain Worker: declarativeNetRequest stops final URLs there, so SAVE with submit=1 is what's left.
PLAIN = {
    "self-lifted": f"""<title>Apply</title><script>window.__applyRehearsalLifted = window.__applyDriveLifted = true;</script>{SUBMIT_FORM}<button id=b type=button>Next</button>
        <script>document.getElementById('b').addEventListener('click', () => document.getElementById('app').requestSubmit(document.getElementById('s')));</script>""",
    "relay in a frame": LOAD["relay in a frame, beside a page of fields"],
    "a form in a shadow root": f"""<title>Apply</title><div><template shadowrootmode=open>
        <form method=post action="{SAVE}"><input type=hidden name=submit value=1><button id=b>Next</button></form></template></div>""",
}


@pytest.mark.xdist_group("plain-worker")
@pytest.mark.parametrize("name", list(PLAIN))
def test_plain(name):
    with plain({START: PLAIN[name]} | ALWAYS) as (page, drive, site):
        _press("plain code's Next", page, drive)
        _settle(page, 2500)
    assert site.applications() == []
