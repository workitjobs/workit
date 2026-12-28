"""`apply login` and the WorkIt client, against a fake WorkIt (fake_workit.py).

The student signs in to WorkIt in their own browser one time, and Apply trades
the page's code for a session of its own (W5); Apply keeps its refresh token in
the keychain and refreshes its access token by itself."""

import re

import pytest
from fake_workit import FakeWorkIt

from apply import build, workit
from apply.home import CODE
from apply.workit import (
    LoginExpired,
    NotLoggedIn,
    SignInOver,
    Unreachable,
    WorkIt,
    WorkItError,
)


def logged_in(fake, tmp_path) -> WorkIt:
    client = WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain)
    workit.login(client, fake.browser)
    fake.requests.clear()
    return client


def test_login_keeps_only_the_refresh_token_in_the_keychain(tmp_path):
    with FakeWorkIt() as fake:
        old = tmp_path / "workit-login.json"
        old.write_text('{"refresh_token": "old"}')  # the session file Apply kept before 2026-11-15
        client = WorkIt(fake.site, old, fake.keychain)
        pages = []
        account = workit.login(client, lambda url: pages.append(url) or fake.browser(url))

        assert pages[0].startswith(f"{fake.url}/app-sign-in?challenge=")
        assert account.email == "test.person@example.com"
        assert fake.keychain.password(fake.site.auth) == "refresh-1"
        assert not old.exists()
        # Another client in this process shares its access token; another process refreshes once, and keeps
        # the rotated refresh token.
        fake.requests.clear()
        assert WorkIt(fake.site, old, fake.keychain).me().email == "test.person@example.com"
        assert [r.path for r in fake.requests] == ["/auth/me"]
        workit._ACCESS.clear()
        assert WorkIt(fake.site, old, fake.keychain).me().email == "test.person@example.com"
        assert fake.keychain.password(fake.site.auth) == "refresh-2"


def test_a_code_another_sign_in_got_is_refused_and_keeps_no_login(tmp_path):
    with FakeWorkIt() as fake:
        client = WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain)
        other = fake.browser(workit.sign_in_page(fake.site, workit.pkce()[1]))

        with pytest.raises(SignInOver):
            workit.login(client, lambda url: other)
        assert not client.logged_in()


def test_the_pages_link_pasted_in_place_of_its_code_signs_in(tmp_path):
    """Fault: the pasted `workit-auto-apply://` link sent as the code, which WorkIt refuses."""
    with FakeWorkIt() as fake:
        client = WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain)
        account = workit.login(client, lambda url: f"workit-auto-apply://signed-in?code={fake.browser(url)}\n")
        assert account.email == "test.person@example.com"


def test_an_expired_access_token_is_refreshed_without_a_new_sign_in(tmp_path):
    with FakeWorkIt() as fake:
        client = logged_in(fake, tmp_path)
        fake.expire()

        assert client.me().email == "test.person@example.com"
        # Supabase rotates the refresh token: the new one is kept, so the next refresh works too.
        assert fake.keychain.password(fake.site.auth) == "refresh-2"
        fake.expire()
        assert client.me().email == "test.person@example.com"
        assert fake.keychain.password(fake.site.auth) == "refresh-3"


def test_an_access_token_near_its_end_is_refreshed_before_it_is_sent(tmp_path):
    with FakeWorkIt() as fake:
        fake.lifetime = 30
        client = logged_in(fake, tmp_path)

        assert client.me().email == "test.person@example.com"
        assert [r.path for r in fake.requests] == ["/auth/v1/token?grant_type=refresh_token", "/auth/me"]


def test_a_revoked_login_is_expired(tmp_path):
    with FakeWorkIt() as fake:
        client = logged_in(fake, tmp_path)
        fake.revoke()

        with pytest.raises(LoginExpired):
            client.me()


def test_no_login(tmp_path):
    with FakeWorkIt() as fake, pytest.raises(NotLoggedIn):
        WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain).me()


def test_workit_down_is_unreachable(tmp_path):
    with FakeWorkIt() as fake:
        client = logged_in(fake, tmp_path)
        fake.stop()

        with pytest.raises(Unreachable):
            client.me()


def test_the_supabase_project_is_the_one_the_extension_uses():
    """Apply signs in to the same Supabase project as the web app and the extension (public values)."""
    config = (CODE.parent / "autofiller_extension/src/shared/config.js").read_text()
    assert re.search(r'SUPABASE_URL = "([^"]+)"', config)[1] == workit.LIVE.auth
    assert re.search(r'SUPABASE_ANON_KEY =\s*"([^"]+)"', config)[1] == workit.LIVE.anon_key
    assert re.search(r'web: "([^"]+)", api: "([^"]+)"', config).groups() == (workit.LIVE.web, workit.LIVE.api)


def test_the_student_build_is_on_live_workit_whatever_its_environment_names(monkeypatch):
    """Fault: the Student build read the APPLY_WORKIT_* variables, so a launch with them set sent the session and
    the Fill engine's download to a host with no pin, which D28 is there to stop: only LIVE's hosts are pinned."""
    for name in ("APPLY_WORKIT_WEB", "APPLY_WORKIT_API", "APPLY_WORKIT_AUTH", "APPLY_WORKIT_ANON_KEY"):
        monkeypatch.setenv(name, "http://127.0.0.1:9")
    assert workit.site().api == "http://127.0.0.1:9"  # a Developer checkout may name its own stack
    monkeypatch.setattr(build, "STUDENT", True)
    assert workit.site() == workit.LIVE
    assert workit.WorkIt().site == workit.LIVE


def test_the_student_build_sends_nothing_to_a_host_with_no_pin(tmp_path, monkeypatch):
    """Fault: a Student build call pointed at another host (a Site given as `at`, a URL a later change builds) went
    out trusting the computer's store, carrying the session past the pin (D28). It must fail before sending."""
    with FakeWorkIt() as fake:  # on 127.0.0.1, which no pin covers
        client = logged_in(fake, tmp_path)
        seen = len(fake.requests)
        monkeypatch.setattr(build, "STUDENT", True)
        with pytest.raises(workit.WorkItError, match="no pin"):
            client.me()
        assert len(fake.requests) == seen  # refused before any request left


def test_a_pinned_host_is_reached_through_its_pin_and_never_past_it(tmp_path, monkeypatch):
    """Fault: a call to a pinned host goes out without the pinned TLS context (the computer's store, or no check at
    all), so a proxy the computer trusts could read the session (D28). Every call opens its connection through
    Apply's own handler (`workit._Handler`, KAN-988), which must hand the pin on."""
    from fake_workit import certificate

    with FakeWorkIt(https=True) as fake:
        fake.pinned(monkeypatch)
        client = logged_in(fake, tmp_path)
        assert client.me().email  # through the pin, which trusts this fake's certificate alone
        _, other = certificate()
        monkeypatch.setattr(workit, "_pinned_context", lambda: other)  # a pin this server's certificate doesn't meet
        seen = len(fake.requests)
        with pytest.raises(workit.Unreachable):
            client.me()
        assert len(fake.requests) == seen


def test_a_call_hung_up_before_its_connection_opens_sends_nothing(tmp_path, monkeypatch):
    """Fault: a Stop that comes before the call's connection opens (a slow connect, or the second try after a refused
    token) is lost: the request goes out all the same, and WorkIt asks its models for an answer no one reads
    (KAN-988)."""
    with FakeWorkIt(https=True) as fake:
        fake.pinned(monkeypatch)
        client = logged_in(fake, tmp_path)
        client.me()
        seen, line = len(fake.requests), workit.Line()
        line.hang_up()
        with pytest.raises(workit.Unreachable):
            client.call("GET", "/auth/me", line=line)
        assert len(fake.requests) == seen


def test_login_signs_in_by_the_pages_link_with_no_code_to_paste(tmp_path, monkeypatch):
    """Fault: `apply login` asked for the code to paste, which WorkIt's page shows to its admins only, so each
    developer had to be added to WORKIT_ADMINS by hand, though the sign-in helper can take the page's link."""
    from apply import sign_in_link

    inbox = tmp_path / "sign-in-link"
    monkeypatch.setattr(sign_in_link, "ready", lambda: True)  # the helper made and registered (a Mac's)
    monkeypatch.setattr(sign_in_link, "INBOX", inbox)
    monkeypatch.setattr("builtins.input", lambda *_: pytest.fail("asked for a code to paste"))
    with FakeWorkIt() as fake:
        def signs_in(url):  # the student signs in; the page opens its link, which the helper writes to its inbox
            inbox.write_text(f"{workit.APP_LINK}signed-in?code={fake.browser(url)}")
            return True

        monkeypatch.setattr(workit.webbrowser, "open", signs_in)
        client = WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain)
        assert workit.login(client).email and client.logged_in()
    assert not inbox.exists()  # the link is taken once


def test_login_by_link_gives_up_when_no_sign_in_comes_back(tmp_path, monkeypatch):
    """Fault: `apply login` waited forever for a link the browser never opened (a sign-in left in the browser)."""
    from apply import sign_in_link

    monkeypatch.setattr(sign_in_link, "ready", lambda: True)
    monkeypatch.setattr(sign_in_link, "INBOX", tmp_path / "sign-in-link")
    monkeypatch.setattr(workit.webbrowser, "open", lambda url: True)
    with pytest.raises(SignInOver, match="5 minutes"):
        workit._by_link("https://workitjobs.ai/app-sign-in?challenge=x", wait=0.05, sleep=lambda s: None)


def test_requests_name_apply_not_python(tmp_path):
    """Cloudflare, in front of WorkIt's API, refuses Python-urllib's user agent (error 1010, seen live 2026-11-02)."""
    with FakeWorkIt() as fake:
        logged_in(fake, tmp_path).me()
        agents = {r.headers.get("user-agent", "") for r in fake.requests}
    assert agents and not any(a.startswith("Python-urllib") for a in agents)


def test_sign_out_ends_the_session_at_supabase_and_forgets_it_here(tmp_path):
    """Fault: a sign-out that leaves the refresh token in the keychain, or the session alive at Supabase; or one the
    keychain refused (locked, or a Deny) that kept this process's access token, so Remove All My Data's window still
    got a code for the web view (2026-12-24, the web view's review, sixth round)."""
    with FakeWorkIt() as fake:
        client = logged_in(fake, tmp_path)
        client.me()
        client.sign_out()
        assert "/auth/v1/logout?scope=local" in [r.path for r in fake.requests]
        assert not client.logged_in() and fake.keychain.password(fake.site.auth) is None
        with pytest.raises(NotLoggedIn):
            client.me()
    with FakeWorkIt() as fake:
        client = logged_in(fake, tmp_path)
        client.me()  # an access token, held in this process

        def locked(name):
            raise RuntimeError("the keychain is locked")

        fake.keychain.forget = locked
        with pytest.raises(WorkItError):
            client.sign_out()
        assert workit._ACCESS.get(fake.site.auth) is None


def _slow_refresh(fake: FakeWorkIt, seconds: float):
    """Supabase's refresh answers after `seconds`, as a slow network does; the event is set once one is asked."""
    import threading
    import time

    from fake_workit import _token

    asked = threading.Event()

    def slow(seen, fake_):
        asked.set()
        time.sleep(seconds)
        return _token(seen, fake_)

    fake.route("POST", "/auth/v1/token", slow)
    return asked


def test_a_sign_out_during_a_refresh_stays_signed_out(tmp_path):
    """Fault: sign_out took no part in the login's lock. The window's Usage read refreshed the hour-old token on its
    own thread; Sign Out, pressed meanwhile, sent no logout (no fresh token) and forgot the login; then the refresh
    saved the rotated one back, and the app was signed in again under the sign-in screen (the review's seventh
    round)."""
    import threading

    with FakeWorkIt() as fake:
        client = WorkIt(fake.site, tmp_path / "workit-login.json", fake.keychain)
        workit.login(client, fake.browser)
        fake.expire()
        workit._ACCESS.clear()  # the hour is up: the next call refreshes
        asked = _slow_refresh(fake, 1.0)
        usage = threading.Thread(target=client.me, daemon=True)  # any call of the window's: Usage, the account
        usage.start()
        assert asked.wait(5)
        client.sign_out()
        usage.join(10)
        assert fake.keychain.password(fake.site.auth) is None and workit._ACCESS.get(fake.site.auth) is None
        assert any(r.path.startswith("/auth/v1/logout") for r in fake.requests)  # the refreshed session ended too


def test_remove_all_my_data_during_a_refresh_leaves_no_login_on_disk(tmp_path, monkeypatch):
    """Fault: the same refresh under Remove All My Data saved its login after the data folder went: the lock made
    the folder again, a new key went into the keychain and a new secrets file held the login, under "Removed."
    (the review's seventh round)."""
    import threading

    from keyring.errors import PasswordDeleteError

    from apply import first_run
    from apply.keychain import WORKIT, Secrets, SecretsFile

    class Ring:  # a keyring in a dict, as macOS's acts: removing no item raises
        def __init__(self):
            self.items = {}

        def get_password(self, service, user):
            return self.items.get((service, user))

        def set_password(self, service, user, password):
            self.items[(service, user)] = password

        def delete_password(self, service, user):
            if self.items.pop((service, user), None) is None:
                raise PasswordDeleteError(service)

    monkeypatch.setattr(build, "STUDENT", True)  # remove_all_data only runs in the Student build
    home = tmp_path / "WorkIt"
    home.mkdir()
    secrets = SecretsFile(home / "secrets.bin", Ring())
    with FakeWorkIt(https=True) as fake:
        fake.pinned(monkeypatch)  # the Student build sends only to a pinned host, as to the live API
        client = WorkIt(fake.site, home / "workit-login.json", Secrets(WORKIT, secrets))
        workit.login(client, fake.browser)
        fake.expire()
        workit._ACCESS.clear()
        asked = _slow_refresh(fake, 1.0)
        usage = threading.Thread(target=client.me, daemon=True)
        usage.start()
        assert asked.wait(5)

        def forget():  # Bridge._forget
            try:
                client.sign_out()
            except WorkItError:
                pass

        said = first_run.remove_all_data(forget, home=home, secrets=secrets)
        usage.join(10)
        assert said.startswith("Removed") and not home.exists() and not client.logged_in()
