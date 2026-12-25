"""The website's web view (D36, W14; apply/site_view.py): what workitApp takes, where the page may go, and where a
download lands. No window and no browser: in CI. tests/test_site_view_webkit.py runs the same rules in WebKit, against
hostile pages."""

import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from apply import site_view
from apply.site_view import (
    ALLOW,
    BROWSER,
    MAX_MESSAGE,
    REFUSE,
    SIGNED_OUT,
    NotTaken,
    Site,
    decide,
    file_name,
    read,
)

SITE = Site.of("http://localhost:3000")
HOME = ("http", "localhost", 3000)  # the website's origin as WebKit reports it
GOOD = json.dumps({"v": 1, "type": "ready", "path": "/home"})


def test_each_message_type_is_taken_in_its_own_shape():
    """Fault: a check too strict for the website's own messages (each type's fields, the default port)."""
    assert read(GOOD, SITE, HOME, True)["path"] == "/home"
    assert read(json.dumps({"v": 1, "type": "page", "path": "/jobs?sort=match"}), SITE, HOME, True)["type"] == "page"
    assert read(json.dumps({"type": "signed-out", "v": 1}), SITE, HOME, True)["type"] == "signed-out"
    assert read(json.dumps({"v": 1, "type": "queue-changed"}), SITE, HOME, True)["type"] == "queue-changed"
    live = Site.of("https://workitjobs.ai")
    assert read(GOOD, live, ("https", "workitjobs.ai", 0), True)  # WebKit says port 0 for the scheme's own


def test_a_message_from_a_frame_inside_the_page_is_refused():
    """Fault: the main-frame check off. A frame inside the website's page (a same-origin one, a srcdoc, a blob) has
    the website's origin, and only being the page itself tells it apart."""
    with pytest.raises(NotTaken, match="main frame"):
        read(GOOD, SITE, HOME, False)


@pytest.mark.parametrize("origin", [
    ("http", "localhost", 3001),  # another port
    ("https", "localhost", 3000),  # another scheme
    ("http", "evil.example", 3000),  # another host
    ("http", "127.0.0.1", 3000),  # the same machine by another name
    ("data", "", 0),  # a data: page
    ("", "", 0),  # an opaque origin (a sandboxed frame)
    ("file", "", 0),
])
def test_a_message_from_another_origin_is_refused(origin):
    """Fault: the origin check off, or one of its parts (scheme, host, port) skipped."""
    with pytest.raises(NotTaken, match="origin"):
        read(GOOD, SITE, origin, True)


BAD = {
    "not JSON": "{v: 1}",
    "a string": json.dumps("ready"),
    "an array": json.dumps([1, "ready"]),
    "null": "null",
    "no version": json.dumps({"type": "ready", "path": "/x"}),
    "version 2": json.dumps({"v": 2, "type": "ready", "path": "/x"}),
    "version true": json.dumps({"v": True, "type": "ready", "path": "/x"}),
    "version as text": json.dumps({"v": "1", "type": "ready", "path": "/x"}),
    "version 1.5": json.dumps({"v": 1.5, "type": "ready", "path": "/x"}),
    "no such type": json.dumps({"v": 1, "type": "start", "path": "/x"}),
    "type of the object's own": json.dumps({"v": 1, "type": "__proto__", "path": "/x"}),
    "a field too many": json.dumps({"v": 1, "type": "ready", "path": "/x", "run": True}),
    "a field on a type with none": json.dumps({"v": 1, "type": "queue-changed", "links": ["https://x.example"]}),
    "a field missing": json.dumps({"v": 1, "type": "ready"}),
    "path not text": json.dumps({"v": 1, "type": "ready", "path": 5}),
    "path to another host": json.dumps({"v": 1, "type": "ready", "path": "//evil.example/x"}),
    "path a script": json.dumps({"v": 1, "type": "ready", "path": "javascript:alert(1)"}),
    "path with a backslash": json.dumps({"v": 1, "type": "ready", "path": "/\\evil.example"}),
    "path with a control character": json.dumps({"v": 1, "type": "ready", "path": "/x\ny"}),
    "path too long": json.dumps({"v": 1, "type": "ready", "path": "/" + "x" * 3000}),
    "NaN": '{"v": 1, "type": "ready", "path": "/x", "n": NaN}',
    "too long": '{"v": 1, "type": "ready", "path": "/x"' + " " * MAX_MESSAGE + "}",  # good but for its size
}


@pytest.mark.parametrize("text", BAD.values(), ids=BAD.keys())
def test_only_a_typed_message_of_version_1_is_taken(text):
    """Fault: any one shape check off (the version, the type, the exact fields, each field's kind, the size)."""
    with pytest.raises(NotTaken):
        read(text, SITE, HOME, True)


def test_no_message_asks_the_app_to_act():
    """Fault: a message type that asks the app to do something. The website's origin runs code the app doesn't vet,
    so workitApp only hears: each type is a fact about the website, never a run, a form, a file or this Mac."""
    acting = re.compile(r"start|run|submit|send|press|open|fill|apply|file|drive|guard|engine|download|upload", re.IGNORECASE)
    assert not [kind for kind in site_view.MESSAGES if acting.search(kind)]


@pytest.mark.parametrize(("url", "verdict"), [
    ("http://localhost:3000/home", ALLOW),
    ("http://localhost:3000/jobs?sort=match#top", ALLOW),
    ("http://LOCALHOST:3000/resumes", ALLOW),
    ("http://localhost:3000/loginx", ALLOW),  # only /login itself and below it
    ("http://localhost:3000/login", SIGNED_OUT),
    ("http://localhost:3000/login?next=/app-sign-in", SIGNED_OUT),
    ("http://localhost:3000/login/reset-password", SIGNED_OUT),
    ("http://localhost:3000/signup", SIGNED_OUT),
    ("http://localhost:3000/%6Cogin", SIGNED_OUT),  # /login spelled with an escape
    ("http://localhost:3000//login", SIGNED_OUT),
])
def test_the_page_stays_on_the_website_but_never_its_sign_in(url, verdict):
    """Fault: sign-in not caught (Google refuses its sign-in in an app's web view, and the app hands the web view its
    session), or caught too widely."""
    assert decide(url, SITE, True) == verdict


@pytest.mark.parametrize("url", [
    "https://www.linkedin.com/jobs/view/1",
    "http://localhost:3001/home",  # the website's address on another port is another site
    "https://localhost:3000/home",  # and on another scheme
    "http://127.0.0.1:3000/home",
    "mailto:help@workitjobs.ai",
])
def test_another_site_opens_in_the_browser(url):
    """Fault: the page's origin compared by host alone, so another port or scheme loads as the website."""
    assert decide(url, SITE, True) == BROWSER


@pytest.mark.parametrize("url", [
    "data:text/html,<script>1</script>",
    "blob:http://localhost:3000/5d1f0e0e-0000-4000-8000-000000000000",
    "file:///etc/hosts",
    "about:blank",
    "javascript:alert(1)",
    "workit-auto-apply://signed-in?code=x",  # the app's own scheme
    "ftp://example.com/x",
    "http:///no-host",
    "http://[::1",  # not a URL
])
def test_nothing_else_loads_as_the_page(url):
    """Fault: a scheme let through as the page. A data:, blob: or about: page gets the website's origin or an opaque
    one; either way it is no page of the website's, and the app's own scheme is the app's sign-in."""
    assert decide(url, SITE, True) == REFUSE


@pytest.mark.parametrize(("url", "verdict"), [
    ("https://www.youtube.com/embed/x", ALLOW),
    ("data:text/html,x", ALLOW),
    ("about:srcdoc", ALLOW),
    ("blob:http://localhost:3000/x", ALLOW),
    ("file:///etc/hosts", REFUSE),
    ("workit-auto-apply://signed-in?code=x", REFUSE),
])
def test_a_frame_inside_the_page_loads_only_the_webs_own_schemes(url, verdict):
    """Fault: a frame's navigation judged as the page's (embeds and the website's own blobs would break) or let
    through whatever its scheme (a file, or the app's sign-in link). A frame never reaches workitApp."""
    assert decide(url, SITE, False) == verdict


@pytest.mark.parametrize(("url", "saved"), [
    ("http://localhost:3000/resumes/1/file.pdf", True),
    ("blob:http://localhost:3000/5d1f0e0e-0000-4000-8000-000000000000", True),
    ("blob:http://localhost:3001/5d1f0e0e-0000-4000-8000-000000000000", False),  # another site's blob
    ("data:application/octet-stream,x", False),
    ("https://evil.example/x.dmg", False),
])
def test_only_the_websites_own_files_are_saved(url, saved):
    """Fault: a file a frame of another site inside the page made (a data: or blob: one of its own, or its own
    address) saved into the Downloads folder with no question."""
    assert site_view.may_save(url, SITE) is saved


def test_a_download_never_leaves_the_downloads_folder_or_replaces_a_file(tmp_path):
    """Fault: the page's suggested name used as it came, which can name another folder, a hidden file or a file that
    is already there."""
    assert file_name("../../.zshrc", tmp_path) == tmp_path / "zshrc"
    assert file_name("Resume.pdf", tmp_path) == tmp_path / "Resume.pdf"
    (tmp_path / "Resume.pdf").write_text("kept", encoding="utf-8")
    assert file_name("Resume.pdf", tmp_path) == tmp_path / "Resume (1).pdf"
    assert file_name("", tmp_path) == tmp_path / "download"
    assert file_name("a:b\x00.pdf", tmp_path) == tmp_path / "a_b_.pdf"


def test_a_download_s_name_fits_the_disk_in_any_letters(tmp_path):
    """Fault: the name cut at 200 characters: 130 emoji are 520 bytes, past the disk's 255, and the look for a file of
    that name raised inside WebKit's call (the review's seventh round)."""
    long = file_name("\U0001f600" * 130 + ".pdf", tmp_path)
    assert len(long.name.encode("utf-8")) <= site_view.NAME_BYTES and long.name.endswith(".pdf")
    assert not long.exists()  # the disk takes the name: no OSError
    long.write_bytes(b"%PDF")
    again = file_name("\U0001f600" * 130 + ".pdf", tmp_path)
    assert again != long and len(again.name.encode("utf-8")) <= site_view.NAME_BYTES + len(" (1)")


def test_a_finished_download_goes_into_downloads_under_a_free_name_and_never_over_a_file(tmp_path):
    """Fault: a finished download moved over a file of its name, or two of one name given the same file. Each part is
    alone in a folder of its own (PARTS), and only such a folder is ever deleted."""
    downloads = tmp_path / "Downloads"
    downloads.mkdir()
    (downloads / "Resume.pdf").write_bytes(b"the student's own")
    kept = []
    for text in (b"first", b"second"):
        folder = downloads / f"{site_view.PARTS}{text.decode()}"
        folder.mkdir()
        (folder / "Resume.pdf").write_bytes(text)
        kept.append(site_view._place(folder / "Resume.pdf", "Resume.pdf", downloads))
        site_view._clear(folder)
    assert [p.name for p in kept] == ["Resume (1).pdf", "Resume (2).pdf"]
    assert [p.read_bytes() for p in kept] == [b"first", b"second"]
    assert (downloads / "Resume.pdf").read_bytes() == b"the student's own"
    assert sorted(p.name for p in downloads.iterdir()) == ["Resume (1).pdf", "Resume (2).pdf", "Resume.pdf"]
    other = tmp_path / "Not a part"
    other.mkdir()
    site_view._clear(other)
    assert other.exists()


def test_the_try_out_never_runs_against_the_live_website(tmp_path):
    """Fault: the try-out pointed at workitjobs.ai, where its sign-in would type the test account's password."""
    tool = Path(__file__).parents[1] / "tools" / "site_view_try.py"
    done = subprocess.run([sys.executable, str(tool), "--site", "https://workitjobs.ai"], capture_output=True,
                          text=True, timeout=60)
    assert done.returncode != 0 and "local website only" in done.stderr



def test_the_app_asks_the_page_only_its_two_calls_and_only_for_a_path_of_the_site():
    """Fault: the app's call into the website's page (`hook_call`, HOOK, 2026-12-03) built from a name or a path the
    app didn't check: a quote in either would run as the page's code, and `//host` would move the page to another
    site."""
    script = site_view.hook_call("go", "/jobs?q=\"a'b\"")
    assert 'hook.go("/jobs?q=\\"a\'b\\"") === true' in script  # the path as one JSON string, its quotes escaped
    assert "hook.prefetch(\"/home\")" in site_view.hook_call("prefetch", "/home")
    for name in ("submit", "go(1);alert", ""):
        with pytest.raises(ValueError):
            site_view.hook_call(name, "/home")
    for path in ("//other.test/x", "https://other.test/", "jobs", "/a\\b", "/a\nb", ""):
        with pytest.raises(ValueError):
            site_view.hook_call("go", path)


def test_the_app_and_the_website_name_the_hook_alike():
    """Fault: the hook renamed on one side only: every rail press then loads the whole page again, 1 to 3 s each."""
    source = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "workit-app.ts").read_text(encoding="utf-8")
    assert f'export const APP_HOOK = "{site_view.HOOK}";' in source


def test_the_website_asks_for_the_header_the_app_sends():
    """Fault: the hand-over's header renamed on one side only: the website refuses every hand-over, and no student's
    web view is ever signed in."""
    source = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "app" / "app-session"
              / "hand-over.ts").read_text(encoding="utf-8")
    name, value = site_view.APP_HEADER
    assert f'export const APP_HEADER = {{ name: "{name}", value: "{value}" }} as const;' in source


def test_the_hand_over_loads_only_as_the_apps_own_load():
    """Fault: a page's move or new window to /app-session allowed: the app loaded it, it said "Sec-Fetch-Site: none",
    and the hand-over signed the web view in to the account an attacker's code named (the adversarial review)."""
    for url in ("http://localhost:3000/app-session#code=x&next=/profile", "http://localhost:3000/app-session/x"):
        assert decide(url, SITE, True) == REFUSE
        assert decide(url, SITE, True, hand_over=True) == ALLOW
        # A frame's post there is no load of the app's, gate or no gate (the review's fourth round): on a WebKit that
        # sends no fetch metadata it reached the website with "Origin: null" and signed the web view in.
        assert decide(url, SITE, False) == REFUSE
        assert decide(url, SITE, False, hand_over=True) == REFUSE
    assert decide("http://localhost:3000/app-sessions", SITE, True) == ALLOW  # only that page and below it
    assert decide("http://localhost:3000/app-sessions", SITE, False) == ALLOW


def test_a_hand_over_after_the_web_view_was_hidden_shows_the_page(monkeypatch):
    """Fault: a rail press after the window's own sign-in, first run or Removed screen (each hides the web view)
    loaded the hand-over in the hidden web view: the page area stayed blank under a lit row (2026-12-24, the user's
    report)."""
    from types import SimpleNamespace

    from apply import site_view

    steps: list = []
    monkeypatch.setattr(site_view, "_main", lambda go: go())
    monkeypatch.setattr(site_view, "_post", lambda web, url, body: steps.append(("post", url, body)) or "a navigation")
    view = site_view.SiteView(site_view.Site.of("http://localhost:3000"))
    view.web = SimpleNamespace(setHidden_=lambda hidden: steps.append(("hidden", hidden)), window=lambda: None)
    view.hide()
    view.load_hand_over("http://localhost:3000/app-session#code=c&next=/jobs")
    assert [step[0] for step in steps] == ["hidden", "hidden", "post"] and steps[1] == ("hidden", False)


def test_the_hand_over_posts_its_code_and_puts_it_in_no_address():
    """Fault: the code in the address the web view loads (its fragment): the page the hand-over replaced read it as it
    unloaded (pageswap), and an error answer kept it in the history for the next page (2026-12-24, the adversarial
    review's third round). It goes in the form body, with the page, and the address has only a fresh LOAD_KEY."""
    url, body = site_view.hand_over_request("http://localhost:3000/app-session#code=" + "C" * 43 + "&next=/jobs?q=a%26b")
    parts = urlsplit(url)
    assert parts.path == "/app-session" and not parts.fragment and "C" * 43 not in url
    assert parse_qs(parts.query).keys() == {site_view.LOAD_KEY}
    assert parse_qs(body.decode()) == {"code": ["C" * 43], "next": ["/jobs?q=a&b"]}
    assert site_view.hand_over_request("http://localhost:3000/app-session")[1] == b""  # no code: an empty form


class _Feature:
    def __init__(self, key: str):
        self._key = key

    def key(self) -> str:
        return self._key


def _prefs(listed: str | None, setter: str | None):
    """WebKit's preferences as one macOS has them: its feature list (`listed`) and the setter it answers to."""
    turned: list = []
    features = [_Feature("SharedWorkerEnabled"), _Feature("ServiceWorkersEnabled")]

    class Prefs:
        def respondsToSelector_(self, selector: str) -> bool:
            return selector == setter

        def _setEnabled_forFeature_(self, on, feature):
            turned.append((on, feature.key()))

        _setEnabled_forExperimentalFeature_ = _setEnabled_forFeature_

    if listed:
        setattr(Prefs, listed, classmethod(lambda cls: features))
    return Prefs(), turned


def test_the_web_view_turns_service_workers_off_through_either_list():
    """Fault: a website service worker ran in the web view and answered the hand-over load on the Mac (2026-12-22,
    the adversarial review; tests/test_site_view_webkit.py's worker run). Newer WebKit lists the switch in
    _features, older in _experimentalFeatures; only Service Workers is turned, and only off."""
    from apply import site_view

    for listed, setter in (("_features", "_setEnabled:forFeature:"),
                           ("_experimentalFeatures", "_setEnabled:forExperimentalFeature:")):
        prefs, turned = _prefs(listed, setter)
        assert site_view._no_service_workers(prefs) and turned == [(False, "ServiceWorkersEnabled")], listed


def test_a_webkit_with_no_switch_is_told_apart():
    """Fault: a WebKit without the private switch taken for one with it (2026-12-24, the review's third round): its
    workers stay on, and a worker could answer the hand-over."""
    from apply import site_view

    prefs, turned = _prefs(None, None)
    assert not site_view._no_service_workers(prefs) and turned == []
    prefs, turned = _prefs("_features", None)  # listed, but no setter to call
    assert not site_view._no_service_workers(prefs) and turned == []


def test_downloads_take_a_few_at_once_then_one_a_second_and_a_hundred_in_all():
    """Fault: one download each 3 s with no allowance dropped the website's own second download, the resume editor's
    Word file a second after its PDF, with no word to anyone (the review's fifth round), and three at once still lost
    the sixth of two resumes' PDF, Word and LaTeX (the sixth); or no limit, or a rate with no total, so a website page's
    script saved a file at each click of its own with no end (the fourth and sixth rounds)."""
    from apply import site_view

    downloads = site_view._downloads()
    # Resumes in each kind, one each 1.5 s for half a minute: a menu pick and the server's render, as fast as the
    # website's own Download goes.
    assert all(downloads.take(100.0 + i * 1.5) for i in range(20))
    downloads = site_view._downloads()
    assert sum(downloads.take(100.0) for _ in range(10)) == site_view.DOWNLOADS_AT_ONCE  # a flood stops here
    assert downloads.take(100.0 + site_view.DOWNLOAD_EVERY) and not downloads.take(100.0 + site_view.DOWNLOAD_EVERY)
    kept = sum(downloads.take(200.0 + i * 0.1) for i in range(36_000))  # an hour of a click each 0.1 s
    assert kept == site_view.DOWNLOADS_MOST - site_view.DOWNLOADS_AT_ONCE - 1, kept  # DOWNLOADS_MOST in all, then none


def test_a_download_keeps_only_the_websites_kinds_of_file():
    """Fault: any name kept: a website page's script saved "Open Me.command" with no press, which a double-click ran
    (2026-12-24, the review's third round). The website's resumes and text stay."""
    from apply import site_view

    for name in ("Resume.pdf", "Resume.DOCX", "resume.tex", "notes.txt", "brief.md"):
        assert site_view.may_keep(name), name
    for name in ("Open Me.command", "x.app", "x.pkg", "x.dmg", "x.sh", "x.html", "x.pdf.command", "x.zip", "download",
                 "old.doc"):  # .doc can hold macros, and the website never makes one (the review's fifth round)
        assert not site_view.may_keep(name), name


def test_each_hand_over_load_has_an_address_no_page_knows():
    """Fault: the hand-over loaded at WorkIt's address as it is, which a website page can take as its own address
    first (`history.replaceState`): the load was then a move inside that page, which read the code (2026-12-22)."""
    from urllib.parse import parse_qs, urlsplit

    from apply import site_view

    given = "http://localhost:3000/app-session#code=c&next=/home"
    one, two = site_view.fresh_hand_over(given), site_view.fresh_hand_over(given)
    assert one != two and urlsplit(one).fragment == "code=c&next=/home" and urlsplit(one).path == "/app-session"
    assert len(parse_qs(urlsplit(one).query)[site_view.LOAD_KEY][0]) >= 20
    kept = site_view.fresh_hand_over("http://localhost:3000/app-session?by=app#code=c")
    assert parse_qs(urlsplit(kept).query)["by"] == ["app"]
