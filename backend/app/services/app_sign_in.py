"""
WorkIt Auto Apply's sign-in (KAN-723, W5 of docs/desktop_application_auto_apply.md,
D12): the app signs in through the student's own browser and gets a Supabase
session of its own, with no port and no shared cookie.

1. The app makes a PKCE verifier and its S256 challenge (RFC 7636) and opens
   the website's /app-sign-in?challenge=... in the default browser.
2. The page, signed in as the student, asks `start` for a one-time code bound
   to that challenge, and gives it to the app: through the app's
   workit-auto-apply:// link, or the student pastes it (a Developer checkout,
   which macOS can't hand a link).
3. The app sends the code and the verifier to `trade`, which makes a new
   Supabase session for the account and answers it once.

A new session, not the website's: Supabase rotates a refresh token at each
use, so two holders of one session sign each other out. The service-role key
makes it: generate_link makes a magic link's token for the account's email and
sends no email, and Auth's /verify trades that token for a session, as a click
on the link would. PKCE makes a code useless to anyone but the app that asked
for it: a program that catches the link, or a code pasted anywhere else, has
no verifier.

The app's web view (D36): the window shows the website's own pages in a web
view, which needs a session of its own too, never the app's (the same
rotation). The app asks `start_web_view` for a one-time code with its own
session; the website's /app-session route trades it (`trade_web_view`) for a
new session and writes it into the web view's cookies. No PKCE here: the code
and anything bound to it would travel the same way, in the URL the app loads.

Every session made here is kept by its session_id with its kind (`app` or
`web_view`, App_Session), and only an `app` session downloads the Fill engine
(D28: the web view's traffic is not pinned, so its session must open nothing
a proxy on the Mac could read). docs/auth.md has the flow and the reasons.
"""

import asyncio
import base64
import datetime
import hashlib
import hmac
import logging
import secrets
import uuid

import httpx
import jwt
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from supabase_auth.errors import AuthError

from app.config import get_settings
from app.db import get_supabase
from app.models.app_sign_in import App_Session, App_Sign_In, Web_View_Code

logger = logging.getLogger(__name__)

# The app has this long to trade a code.
CODE_TTL = datetime.timedelta(minutes=5)
# A student's sign-ins an hour. Each trade makes a Supabase session, and Auth
# limits /verify by IP address, which is the API's own for every student.
PER_HOUR = 10
HOUR = datetime.timedelta(hours=1)
# The web view's code: the app loads it at once, and the route trades it in the same second.
WEB_VIEW_CODE_TTL = datetime.timedelta(seconds=60)
# A student's web view hand-overs an hour: one each time the window opens or its web view lost the session. Each is
# a Supabase session and a /verify call from the API's own address, as an app sign-in is.
WEB_VIEW_PER_HOUR = 30

# Who holds a session made here (App_Session.kind).
APP = "app"
WEB_VIEW = "web_view"


class TooMany(Exception):
    """The student's sign-ins this hour are at PER_HOUR; `wait` is the seconds
    until the oldest of them is an hour old."""

    def __init__(self, wait: float):
        super().__init__()
        self.wait = wait


class Over(Exception):
    """No code to trade: never made, traded already, expired, or the verifier
    is not the challenge's."""


class NoSession(Exception):
    """Supabase did not make the session."""


def _hash(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def challenge_of(verifier: str) -> str:
    """RFC 7636's S256: base64url(sha256(verifier)) with no padding."""
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()


async def _room(db: AsyncSession, table: type[App_Sign_In] | type[Web_View_Code], applicant_id: uuid.UUID,
                per_hour: int, now: datetime.datetime) -> None:
    """Deletes the table's rows over an hour old, then raises TooMany when the student's rows this hour are at
    `per_hour`."""
    await db.execute(delete(table).where(table.created_at < now - HOUR))
    recent = list(await db.scalars(select(table.created_at)
                                   .where(table.applicant_id == applicant_id)
                                   .order_by(table.created_at)))
    if len(recent) >= per_hour:
        raise TooMany((recent[-per_hour] + HOUR - now).total_seconds())


async def start(db: AsyncSession, applicant_id: uuid.UUID, challenge: str, now: datetime.datetime) -> str:
    """A one-time code for the app whose challenge this is. Commits."""
    await _room(db, App_Sign_In, applicant_id, PER_HOUR, now)
    code = secrets.token_urlsafe(32)
    db.add(App_Sign_In(code_hash=_hash(code), applicant_id=applicant_id, challenge=challenge, created_at=now))
    await db.commit()
    return code


async def trade(db: AsyncSession, code: str, verifier: str, now: datetime.datetime) -> dict:
    """A new session for the code's account: {access_token, refresh_token,
    expires_at}. The code goes at the first try, whatever its verifier, so it
    can't be tried again. Commits."""
    row = (await db.execute(
        update(App_Sign_In)
        .where(App_Sign_In.code_hash == _hash(code),
               App_Sign_In.traded_at.is_(None),
               App_Sign_In.created_at > now - CODE_TTL)
        .values(traded_at=now)
        .returning(App_Sign_In.applicant_id, App_Sign_In.challenge)
    )).first()
    await db.commit()
    if row is None or not hmac.compare_digest(challenge_of(verifier), row.challenge):
        raise Over
    return await _keep(db, row.applicant_id, await _new_session(row.applicant_id), APP, now)


async def start_web_view(db: AsyncSession, applicant_id: uuid.UUID, now: datetime.datetime) -> str:
    """A one-time code that signs the app's web view in to the website as this student. The route checks that the
    app asked with its own session (`kind`). Commits."""
    await _room(db, Web_View_Code, applicant_id, WEB_VIEW_PER_HOUR, now)
    code = secrets.token_urlsafe(32)
    db.add(Web_View_Code(code_hash=_hash(code), applicant_id=applicant_id, created_at=now))
    await db.commit()
    return code


async def trade_web_view(db: AsyncSession, code: str, now: datetime.datetime) -> dict:
    """A new session for the web view code's account, kept as a web view's: {access_token, refresh_token,
    expires_at}. The code goes at the first try. Commits."""
    row = (await db.execute(
        update(Web_View_Code)
        .where(Web_View_Code.code_hash == _hash(code),
               Web_View_Code.traded_at.is_(None),
               Web_View_Code.created_at > now - WEB_VIEW_CODE_TTL)
        .values(traded_at=now)
        .returning(Web_View_Code.applicant_id)
    )).first()
    await db.commit()
    if row is None:
        raise Over
    return await _keep(db, row.applicant_id, await _new_session(row.applicant_id), WEB_VIEW, now)


async def kind(db: AsyncSession, session_id: str, applicant_id: uuid.UUID) -> str | None:
    """Who holds this Supabase session of this account: APP, WEB_VIEW, or None for a session WorkIt never made here
    (the website's, in any browser), or one of another account."""
    try:
        session = uuid.UUID(session_id)
    except ValueError:
        return None
    return await db.scalar(select(App_Session.kind)
                           .where(App_Session.session_id == session, App_Session.applicant_id == applicant_id))


async def _keep(db: AsyncSession, applicant_id: uuid.UUID, session: dict, holder: str,
                now: datetime.datetime) -> dict:
    """Keeps the new session's id with who holds it, and answers the session. A session whose token names no
    session (never seen from Supabase) is NoSession: kept nowhere, it could not download the engine anyway, and
    the caller says so rather than hand out a session that half works. Commits."""
    try:
        # No signature check here: this token came straight from Auth's /verify, over TLS, on the service key's
        # call. Every request that later presents it is checked in full (get_current_account).
        claims = jwt.decode(session["access_token"], options={"verify_signature": False})
        session_id = uuid.UUID(claims["session_id"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        logger.warning("sign-in for %s: Supabase's token names no session", applicant_id)
        raise NoSession from None
    db.add(App_Session(session_id=session_id, applicant_id=applicant_id, kind=holder, created_at=now))
    await db.commit()
    return session


async def _new_session(applicant_id: uuid.UUID) -> dict:
    supabase = get_supabase()
    try:
        user = (await asyncio.to_thread(supabase.auth.admin.get_user_by_id, str(applicant_id))).user
        link = await asyncio.to_thread(supabase.auth.admin.generate_link, {"type": "magiclink", "email": user.email})
    except AuthError as e:
        logger.warning("app sign-in for %s: Supabase refused the link (%s)", applicant_id, e.code)
        raise NoSession from None
    session = await _verify(link.properties.hashed_token)
    if session is None:
        logger.warning("app sign-in for %s: Supabase refused the link's token", applicant_id)
        raise NoSession
    return {"access_token": session["access_token"], "refresh_token": session["refresh_token"],
            "expires_at": session.get("expires_at") or int(datetime.datetime.now(datetime.UTC).timestamp())
            + int(session["expires_in"])}


async def _verify(token_hash: str) -> dict | None:
    """Auth's /verify for a magic link's token: its session, or None. Not the
    shared client's verify_otp, which would keep the student's session on the
    service-role client every route uses. Logs no body: it holds the tokens."""
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            answer = await client.post(f"{settings.supabase_auth_url}/verify",
                                       json={"type": "magiclink", "token_hash": token_hash},
                                       headers={"apikey": settings.supabase_service_key or ""})
    except httpx.HTTPError as e:
        logger.warning("app sign-in: Auth's /verify did not answer (%s)", type(e).__name__)
        return None
    if answer.status_code != 200:
        logger.warning("app sign-in: Auth's /verify answered %s", answer.status_code)
        return None
    return answer.json()
