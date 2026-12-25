"""The WorkIt client: the one module in Apply that calls WorkIt (KAN-541).

Apply signs in to WorkIt as the student, with the same Supabase project as
WorkIt's web app and extension, through the student's own browser and no port
(KAN-723 W5, D12). Apply makes a PKCE verifier and opens WorkIt's
`/app-sign-in` page with its challenge in the default browser. The student
signs in there as they always do, and the page gives a one-time code: through
the app's `workit-auto-apply://` link, or pasted by hand (`login`, a Developer
checkout, which macOS can't hand a link). `trade` sends the code and the
verifier to `POST /apply-app/session`, which answers a new Supabase session of
Apply's own (`backend/app/services/app_sign_in.py`). Only Apply has that
session, so Apply can refresh it with no race against the web app (the
extension cannot, see its CLAUDE.md, KAN-465).

The session's refresh token is kept in the system's keychain (`keyring`,
item `apply-workit`, its account the Supabase URL), never in the repo and
never printed; the access token lives only in the process that uses it. The
access token lasts about one hour; `call` refreshes it at Supabase Auth when
it expires, and saves the new refresh token (Supabase rotates it on each
use). A lock file stops two processes from using one refresh token.

The window's web view shows the website's own pages (D36) with a session of
its own, never Apply's: `web_view_link` asks WorkIt for a one-time code with
Apply's session and puts it in the address the web view loads, and the
website's `/app-session` trades it for a new session on its server. WorkIt
keeps which sessions are Apply's own, and only those download the Fill engine
(D28): the web view's traffic is not pinned (`../docs/auth.md`, "WorkIt Auto
Apply's web view").

The API checks the bearer token itself (`backend/app/deps.py`,
`security.py`): the token's signature, audience and issuer, then the
account row.

A call to the live API or to the live Supabase Auth (the session's hourly
refresh) trusts only the certificate authorities Cloudflare uses
(`apply.workit_roots`, D28 and W7; Supabase is behind Cloudflare too), not
the computer's store, so a proxy the computer trusts can't read the session
or the Fill engine's download. Pinning the API alone left the refresh
token readable, and with it the download. A local stack (APPLY_WORKIT_*)
is not pinned, so only a Developer checkout reads those variables: the
Student build is always on LIVE (`site`).

The Applications Tracker's reads and writes (find or add a job by its
link, set a stage and the applied date, keep a Sent resume) are methods
that use `call`. So is the read of the student's tailored resume for a
job (KAN-547).

Apply's writes to the student's Applications Tracker (KAN-544) are `Write`s
sent through `WaitingWrites`: it adds the job by its link, sets the stage, and
for a submit keeps the file sent as the application's Sent resume. A write
that cannot reach WorkIt (no answer, or no live login) waits in
`APPLY_HOME/workit-queue.json` and goes with the next send or `flush`.
"""

import base64
import contextlib
import dataclasses
import email.utils
import hashlib
import http.client
import json
import os
import re
import secrets
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from datetime import time as dtime
from email.message import Message
from enum import StrEnum
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qs, quote, urlencode, urlsplit

from apply import build, locks
from apply.home import HOME
from apply.keychain import WORKIT, Secrets

if TYPE_CHECKING:
    from apply.adapters import Keychain

# The login's lock (`.lock` beside it), and the file the session was kept in before 2026-11-15; the refresh token is
# in the secrets file now (keychain.WORKIT).
LOGIN = HOME / "workit-login.json"
# Writes to the Applications Tracker that could not reach WorkIt yet.
QUEUE = HOME / "workit-queue.json"
# Refresh an access token this many seconds before it expires, so it does not expire on its way.
EARLY = 60
TIMEOUT = 20
REPORT_TIMEOUT = 120  # seconds: a report's screenshots are megabytes on a home connection
# Cloudflare, in front of WorkIt's API, refuses Python-urllib's own user agent (error 1010).
USER_AGENT = "WorkIt-Apply/1"
# The page's link, as `apply login` may get it pasted in place of the code (`frontend/src/app/app-sign-in/`).
APP_LINK = "workit-auto-apply://"
# The website's route that signs the web view in (`frontend/src/app/app-session/`, D36).
WEB_VIEW_PAGE = "/app-session"
WEB_VIEW_CODE = re.compile(r"[A-Za-z0-9_-]{43}")  # the API's one-time code, as the website's /app-session takes it
# This process's access token for each WorkIt (its Supabase URL) and when it expires, shared by every client in
# the process, so a run refreshes once an hour, not once for each of its clients. Never on disk.
_ACCESS: dict[str, tuple[str, float]] = {}


@dataclass(frozen=True)
class Site:
    """Where WorkIt is: its web app, its API, and its Supabase project (URL and public anon key)."""

    web: str
    api: str
    auth: str
    anon_key: str


# The live WorkIt. The same public values as autofiller_extension/src/shared/config.js
# (test_workit_login checks this). The anon key is public by design (root CLAUDE.md).
LIVE = Site(
    web="https://workitjobs.ai",
    api="https://api.workitjobs.ai",
    auth="https://zhdrvdrojipkluhzgsea.supabase.co",
    anon_key="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InpoZHJ2ZHJvamlwa2x1aHpnc2VhIiwicm9sZSI6"
             "ImFub24iLCJpYXQiOjE3ODgyOTU4NDksImV4cCI6MjEwMzg3MTg0OX0.fdYqIGXIXqNQXMsc9cF5_6ZHcx496SGSzheDCncAqnU",
)


def site() -> Site:
    """LIVE, or in a Developer checkout a local WorkIt that the APPLY_WORKIT_* variables name (for a developer's own
    stack). The Student build is always on LIVE: only LIVE's hosts are pinned (PINNED, D28), so another host named
    at launch would get the session and the Fill engine's download over a connection the computer's store trusts."""
    if build.STUDENT:
        return LIVE
    return Site(
        web=os.environ.get("APPLY_WORKIT_WEB") or LIVE.web,
        api=os.environ.get("APPLY_WORKIT_API") or LIVE.api,
        auth=os.environ.get("APPLY_WORKIT_AUTH") or LIVE.auth,
        anon_key=os.environ.get("APPLY_WORKIT_ANON_KEY") or LIVE.anon_key,
    )


class WorkItError(Exception):
    """WorkIt refused a call. `status` is its HTTP status, when it answered one, and `answer` its JSON answer, so a
    caller can name what to fix (a 422's fields, for `apply upload`)."""

    def __init__(self, message: str = "", status: int | None = None, answer: Any = None):
        super().__init__(message)
        self.status = status
        self.answer = answer


class NotLoggedIn(WorkItError):
    pass


class LoginExpired(WorkItError):
    """The session was signed out, or its refresh token was refused: sign in again."""


class Unreachable(WorkItError):
    """No answer from WorkIt (or Supabase Auth), or a server error, whose `status` it names."""


class CapReached(WorkItError):
    """WorkIt's daily cap refused the call (429; for Apply, the cap of 50 added jobs a day). `until` (epoch
    seconds) is when to try again: the response's Retry-After, else the next UTC day (WorkIt's caps count UTC
    days)."""

    def __init__(self, message: str, until: float):
        super().__init__(message, 429)
        self.until = until


class SignInOver(WorkItError):
    """WorkIt refused the sign-in's code: traded already, expired, or not this sign-in's. Sign in again."""


class Stage(StrEnum):
    """A stage of an application on WorkIt's Applications Tracker, as WorkIt
    names it (backend `dto.application_stage`). The one place Apply spells them."""

    SAVED = "saved"
    QUEUED = "queued"
    NEEDS_YOU = "needs_you"
    SKIPPED = "skipped"
    APPLIED = "applied"
    INTERVIEWING = "interviewing"
    OFFER = "offer"
    REJECTED = "rejected"


# Applied or later: a record of an application sent (backend `dto.APPLIED_STAGES`). Apply never changes one.
APPLIED_STAGES = frozenset({Stage.APPLIED, Stage.INTERVIEWING, Stage.OFFER, Stage.REJECTED})


@dataclass(frozen=True)
class Account:
    """The signed-in account, as `GET /auth/me` returns it."""

    id: str
    email: str
    full_name: str
    account_type: str  # "applicant" (a student) or "company"


class WorkIt:
    def __init__(self, at: Site | None = None, login: Path = LOGIN, keychain: "Keychain | None" = None):
        """`login` names the lock beside it (`.lock`), and the session file Apply kept there before
        2026-11-15, deleted at the next save. `keychain` holds the refresh token (the secrets file by default)."""
        self.site = at or site()
        self.login = login
        self.keychain = keychain or Secrets(WORKIT)
        self._account: Account | None = None  # the signed-in account (`account`)

    def logged_in(self) -> bool:
        """Whether the keychain holds a login. A keychain that won't answer is no login, as a missing one."""
        try:
            return self._refresh_token() is not None
        except NotLoggedIn:
            return False

    def me(self) -> Account:
        return _account(self.call("GET", "/auth/me"))

    def call(self, method: str, path: str, body: Any = None, timeout: float = TIMEOUT,
             line: "Line | None" = None) -> Any:
        """One API call as the signed-in student; its JSON answer. A refused token is refreshed one time.
        Raises NotLoggedIn, LoginExpired, Unreachable, or WorkItError for another refusal. `timeout` is
        longer for a model call (apply.ask_model.WorkItAsk), which waits on WorkIt's whole model chain.
        Another thread can hang the call up through its `line` (KAN-988)."""
        return self._call(method, path, body, timeout, line=line)[0]

    def _call(self, method: str, path: str, body: Any = None, timeout: float = TIMEOUT,
              binary: bool = False, line: "Line | None" = None) -> tuple[Any, Message]:
        """`call`, with the answer's headers. With `binary`, a good answer is its bytes, not JSON."""
        for attempt in range(2):
            status, answer, headers = _send(method, self.site.api + path, body, self._bearer(refresh=attempt > 0),
                                            timeout=timeout, binary=binary, line=line)
            if status == 429:
                raise CapReached(f"{method} {path}: 429 {_detail(answer)}", _retry_at(headers.get("Retry-After")))
            if status == 401 and attempt == 0:
                continue
            if status == 401:
                raise LoginExpired("WorkIt refused the login")
            if status >= 400:
                raise WorkItError(f"{method} {path}: {status} {_detail(answer)}", status, answer)
            return answer, headers

    # The Applications Tracker's reads and writes (KAN-545), as the signed-in student.

    def listed_by_link(self, url: str) -> tuple[str, str | None] | None:
        """The listed job at `url` and the student's stage on it (None: no application), or None when WorkIt
        does not list it. Writes nothing."""
        try:
            answer = self.call("POST", "/jobs/listed-by-link", {"url": url})
        except WorkItError as error:
            if error.status == 404:
                return None
            raise
        return str(answer["job_id"]), answer.get("stage")

    def applications(self, applicant_id: str) -> list[dict]:
        """Every application on the student's Applications Tracker, as WorkIt lists them (job, stage, applied_at)."""
        return self.call("GET", f"/applicants/{applicant_id}/applications")

    def add_by_link(self, url: str, company: str, title: str) -> tuple[str, str]:
        """Put the job at `url` on the student's Applications Tracker (an added job when WorkIt does not list it):
        its job id and the student's stage on it, saved when it is new there. `track_only` is Apply's form of
        the extension's Write with Claude add: any link, a closed job kept as it is, and no stage moved."""
        answer = self.call("POST", "/jobs/added-by-link",
                           {"url": url, "company": company, "title": title, "track_only": True})
        return str(answer["job_id"]), answer["stage"]

    def send_resume(self, applicant_id: str, job_id: str, path: Path) -> str:
        """Keep the file at `path` as a Sent resume to the job: its id."""
        answer = self.call("POST", f"/applicants/{applicant_id}/sent-resumes/file", {
            "job_posting_id": job_id, "file_name": path.name,
            "content": base64.b64encode(path.read_bytes()).decode()})
        return str(answer["id"])

    def set_stage(self, applicant_id: str, job_id: str, stage: str, applied_on: date | None = None) -> None:
        """Move the application to `stage` (applied or later); `applied_on` becomes its applied date."""
        body = {"stage": stage} | ({"applied_on": applied_on.isoformat()} if applied_on else {})
        self.call("PUT", f"/applicants/{applicant_id}/applications/{job_id}/stage", body)

    def link_resume(self, job_id: str, sent_resume_id: str) -> None:
        """Name the Sent resume the application went out with. Its stage and applied date stay."""
        self.call("POST", f"/jobs/{job_id}/applied", {"sent_resume_id": sent_resume_id})

    def unsave(self, job_id: str) -> None:
        """Delete the student's saved application on the job. WorkIt refuses (409) one past saved."""
        self.call("DELETE", f"/jobs/{job_id}/saved")

    def dequeue(self, applicant_id: str, job_id: str) -> None:
        """Delete the student's queued application on the job. WorkIt refuses (409) one past queued."""
        self.call("DELETE", f"/applicants/{applicant_id}/applications/{job_id}")

    def record_applied(self, link: str, company: str, title: str, resume: Path | None = None,
                       stage: Stage = Stage.APPLIED, applied_on: date | None = None, resume_ref: dict | None = None,
                       answers: list[dict] | None = None) -> str | None:
        """Put the job at `link` on the student's Applications Tracker at `stage` (applied or later), with the
        file at `resume` kept as its Sent resume, or the resume WorkIt holds that `resume_ref` names
        ({"uploaded_resume_id"} or {"built_resume_id"}: WorkIt Auto Apply's, which keeps no copy): add by link,
        keep the Sent resume, set the stage and the applied date (`applied_on`, else today), name the Sent resume,
        then keep what the form sent (`answers`, W11, `PUT .../sent`). Apply's submit writes and the Tracker
        Sheet import both use it. An application already applied or later stays as it is, but for what it sent
        (a retried write WorkIt took the stage of before its answers): answers its stage then, else None."""
        job, before = self.add_by_link(link, company, title)
        if before in APPLIED_STAGES:
            self._keep_sent(job, answers)
            return before
        me = self.applicant_id()
        sent = self.send_resume(me, job, resume) if resume else self._named(me, job, resume_ref) if resume_ref else None
        self.set_stage(me, job, stage, applied_on)
        if sent:
            self.link_resume(job, sent)
        self._keep_sent(job, answers)
        return None

    def _named(self, applicant_id: str, job_id: str, ref: dict) -> str | None:
        """`name_resume`, or None when WorkIt no longer has that resume (404: deleted on the website while the form
        was held): the Submit goes on the Tracker all the same, with no Sent resume."""
        try:
            return self.name_resume(applicant_id, job_id, ref)
        except WorkItError as error:
            if error.status != 404:
                raise
            print(f"No Sent resume named: WorkIt no longer has the resume the form was given ({error})", file=sys.stderr)
            return None

    def _keep_sent(self, job_id: str, answers: list[dict] | None) -> None:
        """What an applied application's form sent, on WorkIt (W11). WorkIt keeps one per application, so its 409
        says it has this one already: a write sent again after WorkIt took it, its answer lost on the way."""
        if not answers:
            return
        try:
            self.call("PUT", f"/applicants/{self.applicant_id()}/applications/{job_id}/sent", {"answers": answers})
        except WorkItError as error:
            if error.status != 409:
                raise

    def name_resume(self, applicant_id: str, job_id: str, ref: dict) -> str:
        """Keep the resume WorkIt holds that `ref` names as a Sent resume to the job (WorkIt keeps its file or a
        snapshot itself): its id."""
        return str(self.call("POST", f"/applicants/{applicant_id}/sent-resumes", {"job_posting_id": job_id, **ref})["id"])

    def tailored_resume(self, url: str) -> tuple[bytes, str] | None:
        """The PDF of the student's tailored resume for the listed job at `url` (Tailor, KAN-217), rendered now,
        and its built resume's id; None when WorkIt does not list the job or the student has no tailored resume
        for it (KAN-547). Writes nothing."""
        listed = self.listed_by_link(url)
        if listed is None:
            return None
        me = self.applicant_id()
        resume = next((r for r in self.call("GET", f"/applicants/{me}/built-resumes")
                       if r.get("job_posting_id") == listed[0]), None)
        if resume is None:
            return None
        pdf = base64.b64decode(self.call("GET", f"/applicants/{me}/built-resumes/{resume['id']}/render")["pdf"])
        return pdf, str(resume["id"])

    def send_report(self, report: dict) -> str:
        """Send report (D26, KAN-837): one Application's Record and masked Trace, as apply.report builds it, to
        WorkIt's `POST /apply-app/reports`, which keeps it until the team fixes its problem. Its id on WorkIt."""
        return str(self.call("POST", "/apply-app/reports", report, timeout=REPORT_TIMEOUT)["id"])

    def answer_bank(self) -> tuple[dict[str, dict], int]:
        """The student's whole Answer bank on WorkIt (W11, `GET .../answer-bank`), by each question's folded
        wording: {key: {question, answer, own, none?}}, and its version, from the ETag."""
        answer, headers = self._call("GET", f"/applicants/{self.applicant_id()}/answer-bank")
        version = re.fullmatch(r'\s*(?:W/)?"(\d+)"\s*', headers.get("ETag") or "")
        return answer, int(version.group(1)) if version else 0

    def change_answer_bank(self, entries: list[dict], deleted: list[str]) -> tuple[int, dict[str, str]]:
        """Save `entries` ({question, answer, review, choice, job_id | company}) to the student's Answer bank on
        WorkIt and delete the questions `deleted` (W11, `PATCH .../answer-bank`): the bank's new version, and why
        WorkIt's rule kept each entry it kept out, by question."""
        answer = self.call("PATCH", f"/applicants/{self.applicant_id()}/answer-bank",
                           {"set": entries, "delete": deleted})
        return int(answer["version"]), {str(q): str(why) for q, why in (answer.get("kept_out") or {}).items()}

    def applicant_profile(self) -> dict:
        """The student's Fill engine profile and policies on WorkIt (W11, `GET /apply-app/profile`), built as the
        extension builds them, and where each file it names is read (`files`)."""
        return self.call("GET", "/apply-app/profile")

    def save_answered(self, answered: dict, facts: dict, removed: list | tuple = ()) -> None:
        """What the student answered in Needs you, into their profile on WorkIt (`PATCH /apply-app/profile`): answers
        by question (never an Essay fact's, which stays in memory: essays.TOLD), facts the Fill engine read from an
        answer by dotted key, and the questions whose answers they removed. `remove_answered` goes only when there
        is one, so a save still reaches a server from before it."""
        self.call("PATCH", "/apply-app/profile",
                  {"answered": answered, "facts": facts} | ({"remove_answered": list(removed)} if removed else {}))

    def upload_profile(self, profile: dict, story_bank: str, voice: str) -> dict:
        """A Developer checkout's own files onto WorkIt, once (`apply upload`, `POST /apply-app/profile/upload`):
        WorkIt keeps only what it lacks, and answers how much it took."""
        return self.call("POST", "/apply-app/profile/upload",
                         {"profile": profile, "story_bank": story_bank, "voice": voice})

    def profile_file(self, where: dict) -> bytes:
        """A file the profile names, by its `files` entry: the default resume (an upload's bytes, or a built resume's
        PDF rendered now) or the transcript."""
        me = self.applicant_id()
        if "built_resume_id" in where:
            return base64.b64decode(self.call("GET", f"/applicants/{me}/built-resumes/{where['built_resume_id']}/render")["pdf"])
        path = (f"/applicants/{me}/resumes/{where['uploaded_resume_id']}/bytes" if "uploaded_resume_id" in where
                else f"/applicants/{me}/documents/transcript/bytes")
        return self._call("GET", path, binary=True)[0]

    def account(self) -> Account:
        """The signed-in account, read once (`GET /auth/me`)."""
        if self._account is None:
            self._account = self.me()
        return self._account

    def applicant_id(self) -> str:
        """The signed-in student's id: the writes name it in their paths."""
        return self.account().id

    def photo(self) -> bytes | None:
        """The student's profile photo on WorkIt (always a WebP, docs/avatar.md), or None: they have none, or it
        couldn't be read. Its signed link is on the Supabase host and carries no session."""
        try:
            url = self.call("GET", f"/applicants/{self.applicant_id()}/avatar")["url"]
            status, photo, _ = _send("GET", url, None, None, binary=True) if url else (404, None, None)
        except WorkItError:
            return None
        return photo if status == 200 else None

    def trade(self, code: str, verifier: str) -> Account:
        """The sign-in page's one-time `code` and this sign-in's PKCE `verifier`, traded for a session of
        Apply's own (`POST /apply-app/session`), which is kept; its account. For `login`, and W5's window.
        The page's `workit-auto-apply://` link, pasted in place of its code, is read for the code in it."""
        code = code.strip()
        if code.startswith(APP_LINK):
            code = parse_qs(urlsplit(code).query).get("code", [""])[0]
        status, answer, _ = _send("POST", self.site.api + "/apply-app/session", {"code": code, "verifier": verifier},
                                  None)
        if status in (400, 422):
            raise SignInOver(_detail(answer), status)
        if status >= 400:
            raise WorkItError(f"POST /apply-app/session: {status} {_detail(answer)}", status)
        with self._locked():  # a refresh in another process must not save its older login after this one
            self._save(answer)
        self._account = None
        return self.me()

    def web_view_link(self, page: str = "/home", web: str | None = None) -> str:
        """The address that signs the window's web view in to the website and opens `page`, a path there (D36).
        Its one-time code comes from `POST /apply-app/web-view-code`, asked with Apply's own session over the
        pinned connection, and goes in the address's fragment, which the web view never sends to a server. The
        website's /app-session trades it on its server for a session of the web view's own: never Apply's, which
        Supabase's rotating refresh token would sign out, and never one that downloads the Fill engine (D28).
        The code works once, for 60 seconds, so ask for a new address each time and load it at once with the web
        view's own load: a link or a script on a page gets a refusal from /app-session. A login from before WorkIt
        kept Apply's sessions is refused with a 401, which `call` raises as LoginExpired: sign in again. `web` is the
        website's origin when the web view shows another than this WorkIt's (a Developer checkout's local website)."""
        answer = self.call("POST", "/apply-app/web-view-code")
        code = answer.get("code") if isinstance(answer, dict) else None
        if not isinstance(code, str) or not WEB_VIEW_CODE.fullmatch(code):
            raise WorkItError("POST /apply-app/web-view-code: no code in the answer")
        return f"{web or self.site.web}{WEB_VIEW_PAGE}#{urlencode({'code': code, 'next': page})}"

    def sign_out(self) -> None:
        """End this login: its session at Supabase Auth (this one only, scope=local), then the keychain's item and
        this process's access token. WorkIt not answering still forgets it here. It holds the login's lock throughout,
        as a refresh does: a refresh under way (the window's Usage read, near the hour) saved the rotated login back
        after the forget, and after Remove All My Data made the data folder again for it (2026-12-25, the review's
        seventh round). It waits for that refresh, then ends the session the refresh gave."""
        with self._locked():
            if token := self._fresh():
                try:
                    _send("POST", self.site.auth + "/auth/v1/logout?scope=local", None, token,
                          apikey=self.site.anon_key)
                except Unreachable:
                    pass  # forgotten here all the same; the session ends with its refresh token unused
            try:
                self.keychain.forget(self.site.auth)
            except RuntimeError as error:
                raise WorkItError(str(error)) from None
            finally:  # a keychain that refused (locked, or the student pressed Deny) left this process signed in
                _ACCESS.pop(self.site.auth, None)
                self._account = None

    def _bearer(self, refresh: bool) -> str:
        if not refresh and (fresh := self._fresh()):
            return fresh
        with self._locked():
            if not refresh and (fresh := self._fresh()):
                return fresh  # another thread refreshed while this one waited
            token = self._refresh_token()
            if token is None:
                raise NotLoggedIn("no WorkIt login in the keychain")
            status, answer, _ = _send("POST", self.site.auth + "/auth/v1/token?grant_type=refresh_token",
                                   {"refresh_token": token}, None, apikey=self.site.anon_key)
            if status != 200:
                raise LoginExpired(f"Supabase refused the refresh token: {_detail(answer)}")
            self._save(answer)
            return answer["access_token"]

    def _fresh(self) -> str | None:
        """This process's access token, while it has more than EARLY seconds left."""
        found = _ACCESS.get(self.site.auth)
        if found and found[1] - EARLY > time.time():
            return found[0]
        return None

    def _refresh_token(self) -> str | None:
        """The keychain's refresh token. A keychain that won't answer (a locked one, a Deny on macOS's prompt) is
        NotLoggedIn, never a plain WorkItError: callers keep a write waiting on that, and drop one WorkIt refused."""
        try:
            return self.keychain.password(self.site.auth)  # one item per WorkIt: a local stack's is its own
        except RuntimeError as error:
            raise NotLoggedIn(str(error)) from None

    def _save(self, session: dict) -> None:
        """The refresh token goes into the secrets file, the access token stays in this process: an access token
        kept nowhere can't be read from the disk."""
        try:
            self.keychain.save(self.site.auth, session["refresh_token"])
        except RuntimeError as error:
            # The refresh token just given is lost, and the one before was rotated: the login is over, and the
            # writes wait for the next one (NotLoggedIn's reason, _refresh_token).
            raise LoginExpired(str(error)) from None
        expires_at = session.get("expires_at") or time.time() + int(session.get("expires_in", 3600))
        _ACCESS[self.site.auth] = (session["access_token"], float(expires_at))
        self.login.unlink(missing_ok=True)  # the session file Apply kept before 2026-11-15

    @contextmanager
    def _locked(self):
        with locks.held(self.login.with_suffix(".lock")):
            yield


# Each Applications Tracker stage Apply writes, as the tracker names it.
SHOWN = {Stage.APPLIED: "Applied", Stage.NEEDS_YOU: "Needs you"}


@dataclass(frozen=True)
class Write:
    """One change to the student's Applications Tracker: the job (by its link,
    company and title) goes to `stage` (Stage.APPLIED or NEEDS_YOU).
    `resume`, for applied, is the file the form was given, kept as the
    application's Sent resume. `application_id` is Apply's, so a later write
    for the same Application replaces one still waiting. `not_before` keeps
    a write WorkIt's daily cap refused (429) until the cap resets."""

    application_id: str
    link: str
    company: str
    title: str
    stage: str
    resume: str = ""
    not_before: float = 0.0  # epoch seconds: past WorkIt's daily cap, the write waits until then
    # WorkIt Auto Apply's applied write (W11): the Sent resume by its id on WorkIt, and what the form sent, which
    # WorkIt keeps so no Record of it stays on the Mac. A queued one keeps them until it is delivered.
    resume_ref: dict = field(default_factory=dict)
    answers: list = field(default_factory=list)


def waiting_writes(path: Path = QUEUE) -> list[Write]:
    """The Waiting writes in the queue file at `path`, oldest first; none when there is no file."""
    try:
        # A Hold an older Apply kept as queued goes as needs_you (KAN-544).
        return [Write(**{**w, "stage": Stage.NEEDS_YOU if w["stage"] == Stage.QUEUED else w["stage"]})
                for w in json.loads(path.read_text(encoding="utf-8"))]
    except FileNotFoundError:
        return []


def cap_wait(write: Write) -> str:
    """'waits for WorkIt's daily cap ... until <local time>' for a write the cap holds back now, else ''."""
    if write.not_before <= time.time():
        return ""
    when = datetime.fromtimestamp(write.not_before).strftime("%Y-%m-%d %H:%M")
    return f"waits for WorkIt's daily cap of added jobs until {when}"


class WaitingWrites:
    """The Waiting writes (GLOSSARY.md). Sends Writes to the Applications Tracker, and keeps each one that
    cannot reach WorkIt in a queue file until a later send or flush. One
    process at a time sends (a lock file), so a write is never sent twice
    at once."""

    def __init__(self, client: WorkIt | None = None, path: Path = QUEUE,
                 delivered: Callable[[Write], None] | None = None):
        """`delivered(write)` runs once WorkIt has an applied write: WorkIt Auto Apply deletes what its Mac kept
        of that application then (apply.local_data)."""
        self.client = client or WorkIt()
        self.path = path
        self._delivered = delivered

    def send(self, write: Write) -> str:
        """Queue `write` (in place of a waiting one for the same Application), send every waiting write,
        and say in a few words where this one is."""
        with self._locked():
            waiting = [w for w in self._read() if w.application_id != write.application_id] + [write]
            self._keep(waiting)
            said = self._flush()
        return said.get(write.application_id, f"in your Applications Tracker as {SHOWN[write.stage]}")

    def flush(self) -> list[str]:
        """Send every waiting write, oldest first; what went wrong, a line each (nothing when all went or
        WorkIt still cannot be reached: those stay queued)."""
        with self._locked():
            return [said for said in self._flush().values() if said.startswith("not in")]

    def waiting(self) -> list[Write]:
        return self._read()

    def _flush(self) -> dict[str, str]:
        """Send the queue in order, until WorkIt cannot be reached. A write the daily cap holds back stays and
        is not sent before its `not_before`. What happened to each, by Application."""
        said, waiting, kept = {}, self._read(), []
        for at, write in enumerate(waiting):
            if cap_wait(write):
                said[write.application_id] = f"kept to send to your Applications Tracker: it {cap_wait(write)}"
                kept.append(write)
                continue
            try:
                said[write.application_id] = self._deliver(write)
                if self._delivered and write.stage == Stage.APPLIED:
                    try:
                        self._delivered(write)
                    except Exception as error:  # WorkIt has it all the same; the next launch's sweep cleans up
                        print(f"{write.company}: what the Mac kept stays till the next launch "
                              f"({type(error).__name__}: {error})", file=sys.stderr)
            except (NotLoggedIn, LoginExpired) as error:
                for w in waiting[at:]:
                    said[w.application_id] = f"kept to send to your Applications Tracker later ({error}): " \
                                             "run `apply login`"
                break
            except Unreachable as error:
                for w in waiting[at:]:
                    said[w.application_id] = f"kept to send to your Applications Tracker later ({error})"
                break
            except CapReached as error:
                kept.append(dataclasses.replace(write, not_before=error.until))
                said[write.application_id] = f"kept to send to your Applications Tracker: it {cap_wait(kept[-1])}"
            except WorkItError as error:  # refused for good: sending it again would fail again
                said[write.application_id] = f"not in your Applications Tracker: WorkIt refused it ({error})"
            self._keep(kept + waiting[at + 1:])
        return said

    def _deliver(self, write: Write) -> str:
        if write.stage == Stage.APPLIED:
            resume = Path(write.resume) if write.resume else None
            before = self.client.record_applied(write.link, write.company, write.title,
                                                resume if resume and resume.is_file() else None,
                                                resume_ref=write.resume_ref or None, answers=write.answers or None)
            if before:
                return f"already {SHOWN.get(before, before)} in your Applications Tracker"
        else:
            job, _ = self.client.add_by_link(write.link, write.company, write.title)
            try:
                self.client.set_stage(self.client.applicant_id(), job, write.stage)
            except WorkItError as refused:
                if refused.status != 409:
                    raise
                return "already Applied in your Applications Tracker"
        return f"in your Applications Tracker as {SHOWN[write.stage]}"

    def _read(self) -> list[Write]:
        return waiting_writes(self.path)

    def _keep(self, waiting: list[Write]) -> None:
        if not waiting:
            self.path.unlink(missing_ok=True)
            return
        part = self.path.with_suffix(".part")
        part.write_text(json.dumps([dataclasses.asdict(w) for w in waiting], indent=1), encoding="utf-8")
        part.replace(self.path)

    @contextmanager
    def _locked(self):
        with locks.held(self.path.with_suffix(".lock")):
            yield


def pkce() -> tuple[str, str]:
    """A new sign-in's PKCE verifier and its S256 challenge (RFC 7636): the page gets the challenge, and
    only this verifier trades the code the page gives."""
    verifier = secrets.token_urlsafe(64)
    return verifier, base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()


def sign_in_page(at: Site, challenge: str, code: bool = False) -> str:
    """WorkIt's sign-in page for the app (`frontend/src/app/app-sign-in/`). `code`: ask it for the code to paste,
    where no workit-auto-apply:// link can reach the app (a terminal's `apply login`, a window with no link helper);
    the page shows one only then, and only to WorkIt's admins (KAN-934)."""
    return f"{at.web}/app-sign-in?challenge={challenge}" + ("&code=1" if code else "")


def sign_up_page(at: Site, challenge: str) -> str:
    """WorkIt's Create Account page, which goes back to the app's sign-in page with `challenge` once the account
    signs in (KAN-934): `/signup`'s `next`, one of the pages `frontend/src/lib/sign-in-next.ts` allows."""
    return f"{at.web}/signup?next={quote(f'/app-sign-in?challenge={challenge}', safe='')}"


def _paste(url: str) -> str:
    """A Developer checkout's sign-in: the page in the default browser, and the code it shows, pasted here.
    macOS hands the page's `workit-auto-apply://` link only to the built app (W8)."""
    # Straight to the terminal: the shell's masked output (apply.masked) hides the challenge, a long opaque value,
    # and a developer whose browser doesn't open needs the link. The challenge is no secret; its verifier is.
    print(f"Sign in to WorkIt in your browser ({url}), press Connect, then copy the code here.",
          file=sys.__stdout__ or sys.stdout)
    webbrowser.open(url)
    return input("Code: ")


LINK_WAIT = 300  # seconds `apply login` waits for the page's link: its code works for 5 minutes


def _by_link(url: str, wait: float = LINK_WAIT, sleep: Callable[[float], None] = time.sleep) -> str:
    """`apply login` with nothing to paste (2026-11-28): the page in the default browser, and the workit-auto-apply://
    link it opens, which the sign-in helper (apply.sign_in_link) catches, as `uv run apply app`'s window takes it.
    Pasting needed WORKIT_ADMINS, since the page shows its code to WorkIt's admins only (docs/auth.md), so each
    developer had to be added to that list by hand, which also opened the admin pages to them. Where the helper can't
    be made (not a Mac, a data folder in a temp folder) the code is still pasted (_paste)."""
    from apply import sign_in_link

    if not sign_in_link.ready():
        return _paste(url)
    sign_in_link.clear()  # a link an earlier sign-in left is for another challenge
    print(f"Sign in to WorkIt in your browser ({url}). When the browser asks to open the sign-in link, allow it.",
          file=sys.__stdout__ or sys.stdout)
    webbrowser.open(url)
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        if link := sign_in_link.take():
            return link
        sleep(1)
    raise SignInOver("No sign-in came back from the browser in 5 minutes. If WorkIt Auto Apply (the built app) "
                     "opened instead, it took the link: `lsregister -dump URLSchemeBinding | grep workit-auto-apply` "
                     "names the app that gets it (docs/app-build.md, Sign-in). Then run `uv run apply login` again.")


def login(client: WorkIt, browser: Callable[[str], str] = _by_link) -> Account:
    """Sign in to WorkIt in the student's own browser and keep the session: `apply login`. `browser(url)`
    opens WorkIt's sign-in page and returns the code it gave, or its link (`_by_link` by default)."""
    verifier, challenge = pkce()
    return client.trade(browser(sign_in_page(client.site, challenge, code=True)), verifier)


def _send(method: str, url: str, body: Any, token: str | None, apikey: str | None = None,
          timeout: float = TIMEOUT, binary: bool = False, line: "Line | None" = None) -> tuple[int, Any, Message]:
    """The status, JSON answer (with `binary`, a good answer's bytes) and headers. No answer, or a 5xx, is
    Unreachable. `line` gets the connection as it opens, so another thread can hang it up."""
    headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if apikey:
        headers["apikey"] = apikey
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        # urlopen's own handlers and the same TLS context, with connections that give their socket to `line`.
        with urllib.request.build_opener(_Handler(_pinned(url), line)).open(request, timeout=timeout) as response:
            status, raw, headers = response.status, response.read(), response.headers
    except urllib.error.HTTPError as error:
        status, raw, headers = error.code, error.read(), error.headers
    except (OSError, urllib.error.URLError) as error:
        raise Unreachable(f"{urlsplit(url).netloc}: {getattr(error, 'reason', error)}") from None
    if status >= 500:
        raise Unreachable(f"{urlsplit(url).netloc}: {status}", status)
    if binary and status < 400:
        return status, raw, headers
    try:
        return status, json.loads(raw) if raw else None, headers
    except ValueError:
        return status, raw.decode(errors="replace")[:200], headers


class Line:
    """One WorkIt call's connection, which another thread can hang up (KAN-988). The student's Stop hangs up a
    model call's (`stuck.call`): WorkIt hears the app go and asks no more models for an answer no one will read."""

    def __init__(self) -> None:
        self._sock: socket.socket | None = None
        self._down = False

    def opened(self, sock: socket.socket) -> None:
        # Each side writes its own field before it reads the other's, so a hang-up as the connection opens shuts it
        # once or twice, never zero times; a second shutdown's error is nothing.
        self._sock = sock
        if self._down:
            _shut(sock)

    def hang_up(self) -> None:
        self._down = True
        if self._sock is not None:
            _shut(self._sock)


def _shut(sock: socket.socket) -> None:
    """End the connection both ways: WorkIt sees it close, and the thread reading it reads its end. The plain socket's
    shutdown, never SSLSocket's: that one drops the TLS state first, so a send at that moment went out unencrypted,
    the session's token with it (the adversarial review of KAN-988)."""
    with contextlib.suppress(OSError):
        socket.socket.shutdown(sock, socket.SHUT_RDWR)


class _Kept:
    """An http.client connection that gives its socket to its Line as it opens."""

    def __init__(self, host: str, line: Line | None = None, **kwargs: Any):
        super().__init__(host, **kwargs)
        self._line = line

    def connect(self) -> None:
        super().connect()
        if self._line is not None:
            self._line.opened(self.sock)


class _KeptHTTP(_Kept, http.client.HTTPConnection):
    pass


class _KeptHTTPS(_Kept, http.client.HTTPSConnection):
    pass


class _Handler(urllib.request.HTTPHandler, urllib.request.HTTPSHandler):
    """urlopen's HTTP and HTTPS handlers, with `_Kept` connections. It takes the place of both of
    build_opener's defaults, which it is an instance of."""

    def __init__(self, context: ssl.SSLContext | None, line: Line | None):
        urllib.request.HTTPSHandler.__init__(self, context=context)
        self._line = line

    def http_open(self, req: urllib.request.Request) -> http.client.HTTPResponse:
        return self.do_open(_KeptHTTP, req, line=self._line)

    def https_open(self, req: urllib.request.Request) -> http.client.HTTPResponse:
        return self.do_open(_KeptHTTPS, req, context=self._context, line=self._line)


# The hosts whose TLS trusts only Cloudflare's CAs: the live API, and the live Supabase Auth, which sees the session.
PINNED = frozenset(urlsplit(url).hostname for url in (LIVE.api, LIVE.auth))


def _pinned(url: str) -> ssl.SSLContext | None:
    """The TLS context of a PINNED host, which trusts only Cloudflare's CAs; for any other, None (the computer's
    store) in a Developer checkout. The Student build sends nothing to a host with no pin: it raises before the
    request, so a call a later change points elsewhere (a Site given as `at`, a URL built from an answer) fails closed
    instead of carrying the session over a connection the pin doesn't cover (D28). `site` keeps it on LIVE."""
    if urlsplit(url).hostname in PINNED:
        return _pinned_context()
    if build.STUDENT:
        raise WorkItError(f"{urlsplit(url).netloc} is not WorkIt's live host, and the app sends nothing to a host "
                          "with no pin")
    return None


@cache
def _pinned_context() -> ssl.SSLContext:
    from apply.workit_roots import ROOTS

    return ssl.create_default_context(cadata=ROOTS)


def _retry_at(retry_after: str | None) -> float:
    """When to try a capped call again: Retry-After (seconds or an HTTP date), else the next UTC midnight."""
    if retry_after:
        if retry_after.strip().isdigit():
            return time.time() + int(retry_after)
        try:
            return email.utils.parsedate_to_datetime(retry_after).timestamp()
        except (TypeError, ValueError):
            pass
    tomorrow = datetime.now(UTC).date() + timedelta(days=1)
    return datetime.combine(tomorrow, dtime(), UTC).timestamp()


def _detail(answer: Any) -> str:
    if isinstance(answer, dict):
        return str(answer.get("error_description") or answer.get("detail") or answer.get("error") or answer)[:200]
    return str(answer)[:200]


def _account(answer: dict) -> Account:
    return Account(id=str(answer["id"]), email=answer["email"], full_name=answer.get("full_name", ""),
                   account_type=answer.get("account_type", ""))


def job_key(url: str) -> str:
    """One job's key, as WorkIt matches links (KAN-542): the Greenhouse job ID, else the link without its
    scheme, www., query, fragment and trailing slash, lower case."""
    parts = urlsplit(url)
    query = parse_qs(parts.query)
    if (parts.hostname or "").lower().endswith("greenhouse.io"):
        if m := re.match(r"/[\w-]+/jobs/(\d+)(?:/|$)", parts.path):
            return f"greenhouse:{m[1]}"
        if parts.path.startswith("/embed/job_app") and query.get("token", [""])[0].isdigit():
            return f"greenhouse:{query['token'][0]}"
    if query.get("gh_jid", [""])[0].isdigit():
        return f"greenhouse:{query['gh_jid'][0]}"
    return re.sub(r"^[a-z][a-z0-9+.-]*://(www\.)?", "", url, flags=re.IGNORECASE).split("#")[0].split("?")[0].rstrip("/").lower()
