"""
WorkIt Auto Apply's Model route (KAN-723, W1 of
docs/desktop_application_auto_apply.md; ADR 0005 in apply-agent/docs/adr/):
the desktop app makes every model call here, and WorkIt holds the provider
keys, builds the prompts (D5), counts each student's tokens and stops them
at the daily Usage cap. A developer (DESKTOP_APP_DEVELOPERS) has no cap
(KAN-1048): their tokens are counted all the same, so the team can see what
developers spend, but their app always reads 0 used.

POST /apply-app/ask  AskCall {kind, version?, data}
     One of Apply's `ask`s, built on the server: `kind` names it
     ("writing.check"), and `data` is what the app collected for it, checked
     against the kind's own model (app/apply_prompts/). The server builds
     the system prompt, the prompt and the schema, so a request carries no
     instructions and no schema. Each kind runs on the size of the API's
     model chain it names (app/services/models.py).
     The free-form POST /apply-app/model, which took the app's own prompt
     and schema, went once every kind was built here (2026-11-14).

The chain moves on at a 429, a 5xx, a request too large, a 400 or
422 (the provider refused this request or its schema) or an answer outside
the schema (workit_scout.llm.complete_schema). The student's email, phone
and own links, and any email or phone found by pattern, go to the model
as placeholders, whatever the app left out first, and come back in the
answer as their values (workit_scout.identity.Masked). Other links stay:
the calls read employers' links. The name is the
app's to replace (D8), by its exact value (the design doc's section 3.4):
the server's name removal also took ordinary words ("will" for a student
named Will) and broke the prompt. It answers
ModelAnswer {answer, tokens, usage}.
       403  not a student's account.
       422  a body outside AskCall, an unknown kind or version,
            or data outside the kind's model. Nothing counts.
       429  with Retry-After: the student's calls this minute are at
            APPLY_APP_CALLS_PER_MINUTE (a minute at most), or their tokens
            today are at APPLY_APP_DAILY_TOKENS (Retry-After runs to midnight,
            UTC; the app fills on without AI until then), never a developer's.
            Nothing goes to a model.
            The check is before the call, so the last call of a day may pass
            the cap by its own tokens; the answer is never cut short.
       413  too large for every model in the chain.
       502  no model's answer fit the schema, or every model refused the
            request: asking again the same way will not help.
       503  with Retry-After: every model is busy, out of quota or down, or
            the API's model settings are wrong (a key, a model name).
       499  the app hung up: the student stopped the form (KAN-988). No
            model is asked after that; the reply already out is waited for
            and counts. No one reads this answer.
     The tokens a failed call spent still count.
POST /apply-app/prompt  AskCall {kind, version?, data} -> BuiltPrompt {size,
     system, prompt, schema}: the prompt `/ask` would build from the same
     body, for a Developer checkout's own `claude -p` (`apply app
     --max-plan`), which has no backend beside it once Apply is its own repo
     (W0). No model is called and nothing counts.
       403  not a student's account, or one not on DESKTOP_APP_DEVELOPERS:
            a student never gets a prompt (D5).
       422  as `/ask`.
GET  /apply-app/usage  UsageNow {used, cap, resets_at, bank_version}: today's
     tokens (0 for a developer, as in ModelAnswer's usage), and the version of the student's Answer bank (W11, 0 with none),
     so the app, which asks before each Application, knows when its copy in
     memory is old, with no request of its own.
GET  /apply-app/versions  AppVersions {linux: {newest, minimum}} (KAN-1102):
     LINUX_APP_NEWEST_VERSION and LINUX_APP_MIN_VERSION. The app compares
     them with its own version, which it doesn't send: below the newest it
     says an update is ready, below the minimum it starts no application.
     The Mac app updates itself with Sparkle and never asks.
GET  /apply-app/types  The Question types Apply classifies questions and checks
     plans with: each type's front matter and the order to try them in
     (app/apply_prompts/guides.py, `served`), never a guide's body, which is
     prompt text. The same for every student; the app keeps the last copy.

The student's data (W11): the app keeps no profile, Story bank or voice file.
GET  /apply-app/profile  AppProfile {profile, policies, files, writing}: the
     Fill engine's profile and policies, built as the extension builds them,
     where each file it names is read, and `writing` {story_bank, voice}:
     the Story bank built from what WorkIt holds (services/story_bank.py) and
     the style card. Read at each Start. Its `cover_letter` policy is
     Settings' Optional Cover Letters (KAN-1075): "always" when on, else
     "only_when_required".
PATCH /apply-app/profile  AnsweredChange {answered, facts, remove_answered,
     remove_facts} -> 204: Needs you answers by question and facts by
     dotted key (never files.*), kept in fill_profile, and the questions
     and facts the website's Remove takes out. A fact one of the website's
     own fields holds (an Application answer, My Profile's phone or a
     link) is saved in that field instead, as the website saves it
     (services/workit_fields.py), unless the student answered it there. An Essay fact's answer never comes:
     the app keeps it for that one form's essay. A fill adds nothing
     to the Story bank on WorkIt: its prompts carry only the website's.
GET  /apply-app/answered  SavedAnswers {answered, facts}: what WorkIt fills
     from fill_profile and from no WorkIt field, for Application Info to
     show and edit (the student's own call, from the website): the Needs
     you answers, and each fact no WorkIt field holds. A fact a WorkIt
     field holds is left out: that field wins on every form, and it is
     edited where the website shows the field.
POST /apply-app/profile/upload  ProfileUpload {profile, story_bank, voice}
     -> UploadTaken: a Developer checkout's own files (`apply upload`), only
     what WorkIt lacks: the counts, and (2026-11-28) the facts it took and
     kept by dotted key, the answers it kept, and why it took no writing
     samples or style card, for `apply upload` to say.

The app's sign-in (W5, D12; app/services/app_sign_in.py has the flow):
POST /apply-app/sign-in  SignInStart {challenge} -> 201 SignInCode {code, expires_in, paste}
     The website's /app-sign-in page, signed in as the student: a one-time
     code bound to the app's PKCE challenge, for 5 minutes. `paste` is true
     only for WorkIt's admins, whose page may show the code to copy.
       403  not a student's account, or a token of the app's web view (a
            stolen web view session must not become an app session).
       429  with Retry-After: 10 sign-ins this hour already.
POST /apply-app/session  SessionTrade {code, verifier} -> AppSession
     The app, with no session yet: a new Supabase session for the code's
     account, once, kept as the app's (app_sessions). The code goes at the
     first try, whatever its verifier.
       400  no code to trade: traded already, expired, or the verifier is
            not the challenge's. The app starts again.
       503  Supabase did not make the session.

The app's web view (D36; docs/auth.md, "WorkIt Auto Apply's web view"):
POST /apply-app/web-view-code  -> 201 WebViewCode {code, expires_in}
     The app, with its own session: a one-time code, for 60 seconds, that
     signs its web view in to the website (/app-session#code=...).
       401  the token's session is not one WorkIt made for the app (a web
            view's, a browser's, or an app's from before app_sessions):
            the app asks the student to sign in again.
       403  not a student's account.
       429  with Retry-After: 30 this hour already.
POST /apply-app/web-view-session  WebViewTrade {code} -> AppSession
     The website's /app-session route, on its server: a new Supabase
     session for the code's account, once, kept as a web view's, which it
     writes into the web view's cookies. Never the app's own session.
       400  no code to trade: traded already, or past its 60 seconds.
       503  Supabase did not make the session.

The Fill engine's download (W7, D3, D27; app/services/engine_builds.py has
the storage and the key):
GET  /apply-app/engine?app_version=0.1.0 -> EngineDownload
     The newest published build that fits the app's version, encrypted with
     AES-GCM under a key made for this account, this Supabase session and
     this download, for KEY_TTL (2 minutes). The app checks the signature;
     the server never does. Only for a session WorkIt made for the app
     (D28): the web view's traffic is not pinned, so its session, and any
     browser's, gets nothing.
       401  the token's session is not the app's (as /web-view-code).
       403  not a student's account, or a token with no session.
       404  no build fits this version: the app asks the student to update.
       422  an app_version that is not a version.
       503  Storage did not answer, or has no builds.json yet.
POST /apply-app/engine-key  EngineKeyAsk {key_id, expires_at} -> EngineKey {key}
     That download's key, for the same account and session only: another
     session's token makes another key, which opens nothing. 401 and 403
     as /engine.
       410  past expires_at, or an expires_at further off than KEY_TTL.

Logs name the student, the call's kind and model size, and its tokens (a
prompt fetch, the developer and the kind); never a prompt or an answer.
"""

import asyncio
import base64
import dataclasses
import datetime
import json
import logging
import math
import re

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession
from workit_scout.llm import (
    LLM,
    InvalidReply,
    RequestTooLarge,
    ScoutUnavailable,
    Stopped,
)

from app.apply_prompts import KINDS, Built, Kind, guides, said
from app.config import get_settings
from app.db import get_session, get_supabase
from app.deps import get_current_account, is_admin, listed
from app.models.profiles import Applicant_Profile
from app.queries import answer_banks, model_usage, writing
from app.queries.autofill_answers import merge_answers
from app.queries.engine_student import engine_student
from app.schemas.apply_app import (
    FACT_KEY,
    AnsweredChange,
    AppProfile,
    AppSession,
    AppVersion,
    AppVersions,
    AskCall,
    BuiltPrompt,
    EngineDownload,
    EngineKey,
    EngineKeyAsk,
    ModelAnswer,
    ProfileUpload,
    SavedAnswer,
    SavedAnswers,
    SavedFact,
    SessionTrade,
    SignInCode,
    SignInStart,
    UploadTaken,
    Usage,
    UsageNow,
    WebViewCode,
    WebViewTrade,
)
from app.schemas.auth import AccountType, AuthenticatedAccount
from app.scripts import import_apply_writing
from app.security import decode_access_token
from app.services import app_sign_in, engine_builds
from app.services.engine_profile import engine_policies, engine_profile, workit_profile
from app.services.identity import load_identity
from app.services.models import get_large_llm, get_small_llm
from app.services.story_bank import story_bank
from app.services.workit_fields import workit_field

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/apply-app", tags=["apply-app"])


def _student(account: AuthenticatedAccount = Depends(get_current_account)) -> AuthenticatedAccount:
    if account.account_type is not AccountType.APPLICANT:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "WorkIt for Mac is for job seekers.")
    return account


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


def _usage(used: int, now: datetime.datetime, account: AuthenticatedAccount) -> Usage:
    """Today's use as the app reads it. A developer's reads 0: their tokens count in model_usage, but they have no
    Usage cap (KAN-1048), and their real count would make the app warn that WorkIt AI is off while it answers."""
    settings = get_settings()
    shown = 0 if listed(account, settings.developers) else used
    return Usage(used=shown, cap=settings.apply_app_daily_tokens, resets_at=model_usage.resets_at(now))


def _refused(code: int, message: str, wait: float) -> HTTPException:
    return HTTPException(code, message, headers={"Retry-After": str(max(1, math.ceil(wait)))})


@router.get("/usage")
async def usage(
    account: AuthenticatedAccount = Depends(_student),
    db: AsyncSession = Depends(get_session),
) -> UsageNow:
    now = _now()
    today = _usage(await model_usage.used_today(db, account.id, now), now, account)
    return UsageNow(**today.model_dump(), bank_version=await answer_banks.fetch_version(db, account.id) or 0)


# The Fill engine's cover_letter policy for Settings' Optional Cover Letters (KAN-1075), on and off.
OPTIONAL_LETTERS = {True: "always", False: "only_when_required"}
# How many Needs you answers a student keeps (fill_profile's answered_questions): far past any real student's.
ANSWERED_MAX = 2_000
UPLOAD_MAX = 200_000  # characters of an uploaded profile, as JSON: a real one is about 20,000


@router.get("/profile", response_model=AppProfile)
async def profile(
    account: AuthenticatedAccount = Depends(_student),
    db: AsyncSession = Depends(get_session),
) -> AppProfile:
    """The student's Fill engine profile and policies, built from what WorkIt holds as the extension builds them
    (W11: WorkIt Auto Apply keeps no profile file), read at each Start, with the Story bank and voice its essays
    read."""
    student = await engine_student(db, account.id, account.email, account.full_name or "")
    if student is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")
    profile = engine_profile(student, _now().date())
    samples = await writing.sample_texts(db, account.id)
    # The engine writes a letter where a form only offers one under "always" alone (planner.ts, offersCoverLetter),
    # so off means no optional letter: one used 60,112 of a form's 86,742 tokens (KAN-774). A required one is
    # always written. The switch goes over every other source, fill_policies included, which an import from Apply
    # can fill: it is the one place this is set. engine_student read the row, so this get is the session's copy.
    row = await db.get(Applicant_Profile, account.id)
    policies = engine_policies(student) | {"cover_letter": OPTIONAL_LETTERS[row.optional_cover_letters]}
    return AppProfile(profile=profile, policies=policies, files=student["files"],
                      writing={"story_bank": story_bank(student, samples),
                               "voice": await writing.fetch_style_card(db, account.id) or ""})


@router.patch("/profile", status_code=status.HTTP_204_NO_CONTENT)
async def save_answered(
    body: AnsweredChange,
    account: AuthenticatedAccount = Depends(_student),
    db: AsyncSession = Depends(get_session),
) -> None:
    """What the student answered in Needs you, kept in the engine profile the student brought (fill_profile), under
    WorkIt's own fields, which the extension's fills read too: answers by question (`answered_questions`) and facts
    by dotted key."""
    row = await db.get(Applicant_Profile, account.id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")
    # shortcut: read, change, write the whole column; one student's answers come one at a time from one window.
    facts = json.loads(json.dumps(row.fill_profile or {}))  # a copy, so the column's change is seen
    answered = {**(facts.get("answered_questions") or {}), **body.answered}
    for question in body.remove_answered:
        answered.pop(question, None)
    # Counted after the removals: a profile imported over the cap can still take its Remove.
    if len(answered) > ANSWERED_MAX:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Too many answers kept: remove some first.")
    facts["answered_questions"] = answered
    # A fact one of the website's own fields holds goes into that field (services/workit_fields.py), saved as the
    # website saves it: Application answers through merge_answers, My Profile's phone and links set on the row.
    student = await engine_student(db, account.id, account.email, account.full_name or "") if body.facts else None
    today, to_answers = _now().date().isoformat(), {}
    for key, value in body.facts.items():
        found = workit_field(student, today, key, value)
        if found is None:
            _put(facts, tuple(key.split(".")), value, over=True)
            continue
        where, field, saved = found
        if where == "answers":
            to_answers[field] = saved
            student["answers"] = {**(student.get("answers") or {}), field: saved}
        else:
            setattr(row, field, saved)
            student[field] = saved
        _drop(facts, key.split("."))  # an older copy under the field, which the field wins over
    for key in body.remove_facts:
        _drop(facts, key.split("."))
    if to_answers:
        await merge_answers(db, account.id, to_answers, [])
    row.fill_profile = facts
    await db.commit()


# Never listed as a fact: a file's path is the Mac's, the Needs you answers are listed by question, and sample_data is
# the Test Person's mark. A key the PATCH can't take back (FACT_KEY) is left out too, so every fact shown can be edited.
NOT_FACTS = ("files", "answered_questions", "sample_data")


@router.get("/answered", response_model=SavedAnswers)
async def answered(
    account: AuthenticatedAccount = Depends(_student),
    db: AsyncSession = Depends(get_session),
) -> SavedAnswers:
    """What WorkIt fills from the student's own Fill engine profile and from no field of WorkIt's, for the website's
    Application Info to show and edit through PATCH /apply-app/profile: the Needs you answers, and each fact no WorkIt
    field holds. A fact a WorkIt field holds is left out: that field wins on every form (engine_profile.layered)."""
    student = await engine_student(db, account.id, account.email, account.full_name or "")
    if student is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")
    fill = (student.get("fill") or {}).get("profile") or {}
    held = workit_profile(student, _now().date().isoformat())
    asked = fill.get("answered_questions") if isinstance(fill.get("answered_questions"), dict) else {}
    # Sorted here: JSONB keeps no key order.
    return SavedAnswers(
        answered=[SavedAnswer(question=q, answer=a) for q, a in sorted(asked.items()) if _editable(a, facts=False)],
        facts=sorted((SavedFact(key=".".join(path), value=value) for path, value in _leaves(fill)
                      if path[0] not in NOT_FACTS and re.fullmatch(FACT_KEY, ".".join(path)) and _editable(value)
                      and _lacks(held, path)), key=lambda fact: fact.key),
    )


def _editable(value: object, facts: bool = True) -> bool:
    """Whether the PATCH takes `value` back as it is: text or a list of texts, and for a fact a yes or no or a
    number. An imported Apply profile can hold more (a list of schools), which no form here edits."""
    if isinstance(value, list):
        return all(isinstance(v, str) for v in value)
    return isinstance(value, str) or (facts and isinstance(value, bool | int | float))


def _drop(tree: dict, path: list[str]) -> None:
    """The value at `path` taken out, and each section that leaves empty."""
    head, *rest = path
    if not rest:
        tree.pop(head, None)
    elif isinstance(tree.get(head), dict):
        _drop(tree[head], rest)
        if not tree[head]:
            del tree[head]


@router.post("/profile/upload", response_model=UploadTaken)
async def upload_profile(
    body: ProfileUpload,
    account: AuthenticatedAccount = Depends(_student),
    db: AsyncSession = Depends(get_session),
) -> UploadTaken:
    """A Developer checkout's own files, sent by hand (`apply upload`): only what WorkIt lacks, never over what it
    holds, so a second upload changes nothing the student has since edited. A profile fact the student's Fill engine
    profile has no value for (never a file, which only the Mac has), a Needs you answer not kept yet, their own
    writing from the Story bank as writing samples when they have none (the import's rule), and
    voice.md as their style card when they have none."""
    if len(json.dumps(body.profile, default=str)) > UPLOAD_MAX:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "The profile is too large.")
    student = await engine_student(db, account.id, account.email, account.full_name or "")
    row = await db.get(Applicant_Profile, account.id)
    if student is None or row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")
    held = engine_profile(student, _now().date())
    facts = json.loads(json.dumps(row.fill_profile or {}))
    took: list[str] = []
    kept: list[str] = []  # a fact WorkIt holds a value for, never written over: named so the developer knows
    for path, value in _leaves(body.profile):
        if path[0] in ("files", "answered_questions", "sample_data"):
            continue
        (took if _lacks(held, path) and _put(facts, path, value) else kept).append(".".join(path))
    answered = facts.get("answered_questions") or {}
    asked = {str(q).strip(): a for q, a in (body.profile.get("answered_questions") or {}).items()
             if str(q).strip() and a not in (None, "", [])}
    brought = {q: a for q, a in asked.items() if q not in answered}
    if len(answered) + len(brought) > ANSWERED_MAX:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Too many answers kept: remove some first.")
    facts["answered_questions"] = answered | brought
    row.fill_profile = facts
    samples, samples_left_out = 0, None
    if await writing.sample_texts(db, account.id):
        if body.story_bank.strip():
            samples_left_out = "story-bank.md gave no writing samples: your account already has some."
    else:
        packed = import_apply_writing.pack(import_apply_writing.own_pieces(body.story_bank))
        for text in packed:
            try:
                await writing.add_sample(db, account.id, text, imported=True)
            except writing.TooMany:
                break
            samples += 1
        if not packed and body.story_bank.strip():
            samples_left_out = ("story-bank.md gave no writing samples: it has no \"## <name>'s own essays\" or "
                                "\"own answers\" section to take them from.")
    card = import_apply_writing.style_card(body.voice)
    why_no_card = None
    if body.voice.strip():
        why_no_card = "your account already has one" if await writing.fetch_style_card(db, account.id) is not None \
            else import_apply_writing.card_left_out(card, bool(await writing.sample_texts(db, account.id)))
        if why_no_card is None:
            await writing.save_style_card(db, account.id, card)
    await db.commit()
    return UploadTaken(facts=len(took), answered=len(brought), samples=samples,
                       style_card=bool(body.voice.strip()) and why_no_card is None, took=took, kept=kept,
                       kept_answers=len(asked) - len(brought), samples_left_out=samples_left_out,
                       style_card_left_out=why_no_card and f"voice.md made no style card: {why_no_card}.")


def _leaves(tree: dict, at: tuple = ()) -> list[tuple[tuple, object]]:
    """Each value in `tree` by its path of keys: a list is one value."""
    out = []
    for key, value in tree.items():
        if isinstance(value, dict):
            out += _leaves(value, (*at, str(key)))
        elif value not in (None, "", []):
            out.append(((*at, str(key)), value))
    return out


def _lacks(tree: dict, path: tuple) -> bool:
    for key in path:
        if tree in (None, "", [], {}):
            return True
        if not isinstance(tree, dict):
            return False  # a value sits where the path's section would: WorkIt holds something there
        tree = tree.get(key)
    return tree in (None, "", [], {})


def _put(tree: dict, path: tuple, value: object, over: bool = False) -> bool:
    """`value` at `path`; a value where a section belongs blocks it, unless `over` lets the section take its place."""
    for key in path[:-1]:
        if over and not isinstance(tree.get(key), dict):
            tree[key] = {}
        if not isinstance(tree.setdefault(key, {}), dict):
            return False
        tree = tree[key]
    tree[path[-1]] = value
    return True


_bearer = HTTPBearer(auto_error=False)


async def _token_session(credentials: HTTPAuthorizationCredentials | None) -> str | None:
    """The Supabase session the bearer token belongs to (its `session_id`), or None. get_current_account has
    already checked the token; this reads one more claim from it."""
    try:
        session = (await decode_access_token(credentials.credentials)).get("session_id") if credentials else None
    except jwt.InvalidTokenError:
        return None
    return session if isinstance(session, str) and session else None


async def _session_id(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> str:
    """The Supabase session the token belongs to, which an engine key is made for."""
    session = await _token_session(credentials)
    if session is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Sign in from the app.")
    return session


async def _app_session(
    account: AuthenticatedAccount = Depends(_student),
    session_id: str = Depends(_session_id),
    db: AsyncSession = Depends(get_session),
) -> str:
    """The token's session, when WorkIt made it for the app itself (D28, app_sessions). The web view's session and
    every browser's are refused: their traffic is not pinned. A 401, not a 403: the cure is a new sign-in from the
    app (an app signed in before app_sessions existed is on no row), and the app reads a 401 as a login to redo."""
    if await app_sign_in.kind(db, session_id, account.id) != app_sign_in.APP:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in again from the app.",
                            headers={"WWW-Authenticate": "Bearer"})
    return session_id


@router.post("/sign-in", status_code=status.HTTP_201_CREATED)
async def sign_in(
    body: SignInStart,
    account: AuthenticatedAccount = Depends(_student),
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: AsyncSession = Depends(get_session),
) -> SignInCode:
    # The web view never shows /app-sign-in (the app signs in in the default browser, D12), and a web view session
    # read off its unpinned traffic must not become an app session, which downloads the engine.
    session = await _token_session(credentials)
    if session is not None and await app_sign_in.kind(db, session, account.id) == app_sign_in.WEB_VIEW:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Connect the app from your web browser.")
    try:
        code = await app_sign_in.start(db, account.id, body.challenge, _now())
    except app_sign_in.TooMany as e:
        raise _refused(status.HTTP_429_TOO_MANY_REQUESTS, "Too many sign-ins this hour. Try again later.",
                       e.wait) from None
    return SignInCode(code=code, expires_in=int(app_sign_in.CODE_TTL.total_seconds()), paste=is_admin(account))


@router.post("/session")
async def app_session(body: SessionTrade, db: AsyncSession = Depends(get_session)) -> AppSession:
    try:
        return AppSession(**await app_sign_in.trade(db, body.code, body.verifier, _now()))
    except app_sign_in.Over:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "That sign-in is over. Sign in again from the app.") from None
    except app_sign_in.NoSession:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "WorkIt could not sign the app in. Try again.") from None


@router.post("/web-view-code", status_code=status.HTTP_201_CREATED)
async def web_view_code(
    account: AuthenticatedAccount = Depends(_student),
    _app: str = Depends(_app_session),
    db: AsyncSession = Depends(get_session),
) -> WebViewCode:
    try:
        code = await app_sign_in.start_web_view(db, account.id, _now())
    except app_sign_in.TooMany as e:
        raise _refused(status.HTTP_429_TOO_MANY_REQUESTS, "The app opened WorkIt too many times this hour. "
                       "Try again later.", e.wait) from None
    return WebViewCode(code=code, expires_in=int(app_sign_in.WEB_VIEW_CODE_TTL.total_seconds()))


@router.post("/web-view-session")
async def web_view_session(body: WebViewTrade, db: AsyncSession = Depends(get_session)) -> AppSession:
    try:
        return AppSession(**await app_sign_in.trade_web_view(db, body.code, _now()))
    except app_sign_in.Over:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "That link to WorkIt is over. Open WorkIt again from the app.") from None
    except app_sign_in.NoSession:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "WorkIt could not sign you in. Try again.") from None


def _engine_secret() -> str:
    """What every engine key is made from: the service key, which only the API holds."""
    secret = get_settings().supabase_service_key
    if not secret:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "WorkIt can't send the Fill engine right now.")
    return secret


@router.get("/engine")
async def engine(
    app_version: str = Query(pattern=engine_builds.VERSION.pattern),
    account: AuthenticatedAccount = Depends(_student),
    session_id: str = Depends(_app_session),
) -> EngineDownload:
    try:
        build = engine_builds.newest_fit(await engine_builds.builds(get_supabase), app_version)
        data = await engine_builds.bundle(get_supabase, build["sha256"])
    except engine_builds.NoBuild:
        raise HTTPException(status.HTTP_404_NOT_FOUND,
                            "No Fill engine fits this app's version. Update the app.") from None
    except Exception:
        logger.exception("Couldn't read the Fill engine's builds")
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            "WorkIt can't send the Fill engine right now. Try again soon.") from None
    download = engine_builds.encrypt(build, data, _engine_secret(), str(account.id), session_id, _now())
    return EngineDownload(**dataclasses.asdict(download))


@router.post("/engine-key")
async def engine_key(
    body: EngineKeyAsk,
    account: AuthenticatedAccount = Depends(_student),
    session_id: str = Depends(_app_session),
) -> EngineKey:
    now = _now().timestamp()
    if not now < body.expires_at <= now + engine_builds.KEY_TTL.total_seconds():
        raise HTTPException(status.HTTP_410_GONE, "That Fill engine download has expired. Download it again.")
    key = engine_builds.key(_engine_secret(), str(account.id), session_id, body.key_id, body.expires_at)
    return EngineKey(key=base64.b64encode(key).decode())


@router.get("/versions")
async def versions(account: AuthenticatedAccount = Depends(_student)) -> AppVersions:
    settings = get_settings()
    return AppVersions(linux=AppVersion(newest=settings.linux_app_newest_version,
                                        minimum=settings.linux_app_min_version))


@router.get("/types")
async def types(account: AuthenticatedAccount = Depends(_student)) -> Response:
    return Response(guides.served(), media_type="application/json")


@router.post("/ask")
async def ask(
    body: AskCall,
    request: Request,
    account: AuthenticatedAccount = Depends(_student),
    db: AsyncSession = Depends(get_session),
    large: LLM = Depends(get_large_llm),
    small: LLM = Depends(get_small_llm),
) -> ModelAnswer:
    kind, built = _built(body)
    messages = [{"role": "system", "content": built.system}, {"role": "user", "content": built.prompt}]
    return await _call(request, db, account, small if kind.size == "small" else large, messages, built.schema,
                       kind.name, kind.size)


async def _hung_up(request: Request, stopped: asyncio.Event) -> None:
    """Set `stopped` once the app hangs up. The body is read by now, so the server's next message is the hang-up,
    and none comes before the call ends and cancels this: no polling."""
    while (await request.receive())["type"] != "http.disconnect":
        pass
    stopped.set()


def _developer(account: AuthenticatedAccount = Depends(_student)) -> AuthenticatedAccount:
    if not listed(account, get_settings().developers):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only WorkIt's developers can fetch a prompt.")
    return account


@router.post("/prompt")
async def prompt(body: AskCall, account: AuthenticatedAccount = Depends(_developer)) -> BuiltPrompt:
    kind, built = _built(body)
    logger.info("Prompt route: developer %s fetched %s", account.id, kind.name)
    return BuiltPrompt(size=kind.size, system=built.system, prompt=built.prompt, answer_schema=built.schema)


def _built(body: AskCall) -> tuple[Kind, Built]:
    """`body`'s kind and its prompt, built from its data: the one build `/ask` and `/prompt` share, so a
    developer's `claude -p` runs what a student's call sends."""
    kind = KINDS.get((body.kind, body.version))
    if kind is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"No kind {body.kind!r} at version {body.version}.")
    try:
        data = kind.data.model_validate(body.data)
    except ValidationError as e:
        raise RequestValidationError([{**error, "loc": ("body", "data", *error["loc"])}
                                      for error in e.errors(include_url=False, include_context=False, include_input=False)]) from None
    return kind, (said(kind.build(data), data) if kind.applicant else kind.build(data))


async def _call(request: Request, db: AsyncSession, account: AuthenticatedAccount, llm: LLM,
                messages: list[dict[str, str]], schema: dict, kind: str, model: str) -> ModelAnswer:
    """The limits, the cap, one call down the chain and its count."""
    settings = get_settings()
    now = _now()
    used = await model_usage.take_call(db, account.id, settings.apply_app_calls_per_minute, now)
    if used is None:
        next_minute = now.replace(second=0, microsecond=0) + datetime.timedelta(minutes=1)
        raise _refused(status.HTTP_429_TOO_MANY_REQUESTS, "Too many model calls this minute.",
                       (next_minute - now).total_seconds())
    if used >= settings.apply_app_daily_tokens and not listed(account, settings.developers):  # a developer has no cap
        resets = model_usage.resets_at(now)
        raise _refused(status.HTTP_429_TOO_MANY_REQUESTS, "Today's model use is reached; it resets at midnight UTC.",
                       (resets - now).total_seconds())
    # No name: the app replaces it by its exact value (D8, the design doc's 3.4), and removing it here also took
    # ordinary words that are a part of it, such as "will" or "mark".
    identity = dataclasses.replace(await load_identity(db, account), name=None)
    # Hold no connection while the model writes, which can take a minute.
    await db.commit()

    # The app hangs up when the student stops the form (KAN-988): no model is asked after that, and the reply
    # that was out still counts, since the provider charged for it.
    stopped = asyncio.Event()
    hung_up = asyncio.create_task(_hung_up(request, stopped))
    failure: ScoutUnavailable | None = None
    try:
        answer, spent = await llm.complete_schema(
            messages, schema, identity=identity, feature="mac", stopped=stopped
        )
    except ScoutUnavailable as e:
        failure, spent = e, e.spent
    finally:
        hung_up.cancel()

    used = await model_usage.add_spent(db, account.id, spent, now)
    await db.commit()
    logger.info("Model route: student %s, %s on %s, %d tokens in, %d out%s", account.id, kind, model,
                spent.input_tokens, spent.output_tokens, f", failed: {type(failure).__name__}" if failure else "")
    if isinstance(failure, Stopped):
        raise HTTPException(499, "The app hung up.")  # no one reads it; not a 503, which says WorkIt failed
    if isinstance(failure, RequestTooLarge):
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, str(failure))
    if isinstance(failure, InvalidReply):
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(failure))
    if failure is not None:
        # Not Scout's message, which names Scout and can say "tomorrow".
        raise _refused(status.HTTP_503_SERVICE_UNAVAILABLE, "No model can answer right now. Try again in a minute.", 60)
    return ModelAnswer(answer=answer, tokens=spent.total, usage=_usage(used, now, account))
