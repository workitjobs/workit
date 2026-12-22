"""WorkIt Auto Apply's Model route shapes (KAN-723, routers/apply_app.py).

A call is one of Apply's `ask`s by its kind: the server builds the prompt and
the schema from the call's data (app/apply_prompts/, D5), so no request
carries a prompt or a schema. The free-form call that did, with its schema
checks, went once every kind was built on the server (2026-11-14)."""

import datetime
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints


class AskCall(BaseModel):
    """One of Apply's calls by its kind (app/apply_prompts/): the server
    builds its prompt and schema from `data`, which the kind's own model
    checks."""

    model_config = ConfigDict(extra="forbid")

    kind: str = Field(pattern=r"^[a-z][a-z0-9_]{0,39}(?:\.[a-z][a-z0-9_]{0,39})?$")
    version: int = Field(default=1, ge=1, le=1000)
    data: dict[str, Any]


class Usage(BaseModel):
    """The student's model use today (UTC), in tokens, against the cap."""

    used: int
    cap: int
    resets_at: datetime.datetime


class UsageNow(Usage):
    """GET /apply-app/usage: today's use, and the version of the student's
    Answer bank (W11; 0 while they have none), which WorkIt Auto Apply reads
    before each Application: it reads the bank again only when this differs
    from the version it holds."""

    bank_version: int


class AppVersion(BaseModel):
    newest: str
    minimum: str


class AppVersions(BaseModel):
    """GET /apply-app/versions: the newest and the minimum app version, for
    each system whose app checks them itself. Installed apps read these
    names, so they never change."""

    linux: AppVersion


class ModelAnswer(BaseModel):
    answer: dict[str, Any]
    # Tokens this call spent, every provider tried included.
    tokens: int
    usage: Usage


class BuiltPrompt(BaseModel):
    """A kind's prompt as POST /apply-app/ask builds it, for a developer's
    own `claude -p` (POST /apply-app/prompt): the size of model it runs on,
    and the system prompt, prompt and schema `/ask` would send."""

    size: Literal["large", "small"]
    system: str
    prompt: str
    # Sent as "schema": a field of that name would shadow BaseModel's own.
    answer_schema: dict[str, Any] = Field(serialization_alias="schema")


class SignInStart(BaseModel):
    """The website's /app-sign-in page, for the app: the app's PKCE challenge
    (RFC 7636's S256, base64url with no padding, 43 characters)."""

    model_config = ConfigDict(extra="forbid")

    challenge: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")


class SignInCode(BaseModel):
    """The one-time code the page gives to the app, and its seconds to live.
    `paste`: whether the page may show the code to copy. Only WorkIt's admins
    (WORKIT_ADMINS), whose Developer checkout macOS can't hand the app's
    link; a student's page opens the link and shows no code, so nobody can
    talk a student into sending one."""

    code: str
    expires_in: int
    paste: bool


class SessionTrade(BaseModel):
    """The app's code and the verifier its challenge was made from."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=100)
    verifier: str = Field(pattern=r"^[A-Za-z0-9._~-]{43,128}$")


class AppSession(BaseModel):
    """A Supabase session of the app's own, or of its web view's (D36): its holder refreshes it at Supabase Auth."""

    access_token: str
    refresh_token: str
    expires_at: int


class WebViewCode(BaseModel):
    """The one-time code that signs the app's web view in to the website (D36), and its seconds to live."""

    code: str
    expires_in: int


class WebViewTrade(BaseModel):
    """The website's /app-session route, on its server: the code the web view brought (secrets.token_urlsafe(32))."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")


class EngineDownload(BaseModel):
    """One download of the Fill engine (KAN-836, W7; app/services/engine_builds.py): the newest build that fits the
    app, encrypted with AES-GCM under a key made for this download alone. The app asks for that key with
    `key_id` and `expires_at` (POST /apply-app/engine-key), decrypts in memory, and checks `signature`, the
    Ed25519 signature of the plain bundle, with the public key compiled into it. Bytes are base64."""

    sha256: str
    signature: str
    key_id: str
    expires_at: int
    nonce: str
    ciphertext: str


class EngineKeyAsk(BaseModel):
    """The download whose key the app asks for, as GET /apply-app/engine answered it."""

    model_config = ConfigDict(extra="forbid")

    key_id: str = Field(pattern=r"^[A-Za-z0-9_-]{16,64}$")
    expires_at: int


class EngineKey(BaseModel):
    """The download's AES-256 key, base64."""

    key: str


class AppProfile(BaseModel):
    """GET /apply-app/profile: the Fill engine's profile and policies for the
    student, built from what WorkIt holds as the extension builds them
    (services/engine_profile.py), and where each file the profile names is
    read: `resume` with `uploaded_resume_id` or `built_resume_id`, and
    `transcript`, each with its `name`. `writing` is the Story bank
    (services/story_bank.py) and the voice (the style card), as Apply's
    essays read them."""

    profile: dict
    policies: dict
    files: dict
    writing: dict = {}


# A Needs you answer as WorkIt Auto Apply keeps it: the question as the form words it, and the answer ("" is a Skip).
AnsweredQuestion = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
AnsweredText = Annotated[str, StringConstraints(max_length=20000)]


# A fact's dotted key in the engine profile ("identity.pronouns"): never a file's path, which only the Mac knows.
def _not_reserved(key: str) -> str:
    if key.split(".")[0] in ("files", "answered_questions"):
        raise ValueError("files and answered_questions are not facts")
    return key


FACT_KEY = r"^[a-z0-9_]+(\.[a-z0-9_]+){0,4}$"
FactKey = Annotated[str, StringConstraints(pattern=FACT_KEY), AfterValidator(_not_reserved)]
FactValue = AnsweredText | list[AnsweredText] | bool | int | float


class AnsweredChange(BaseModel):
    """PATCH /apply-app/profile: what the student answered in WorkIt Auto
    Apply's Needs you, at most 100 of each: answers to questions no fact
    answered (the profile's `answered_questions`), and facts the Fill engine
    read from an answer (`remember`), by dotted key. The website's
    Application Info edits them the same way, and its Remove takes a
    question or a fact out (`remove_answered`, `remove_facts`), so the next
    form asks again."""

    model_config = ConfigDict(extra="forbid")

    answered: dict[AnsweredQuestion, AnsweredText | list[AnsweredText]] = Field(default={}, max_length=100)
    facts: dict[FactKey, FactValue] = Field(default={}, max_length=100)
    remove_answered: list[AnsweredQuestion] = Field(default=[], max_length=100)
    remove_facts: list[FactKey] = Field(default=[], max_length=100)


# Read back as stored, with no length cap: one over the PATCH's cap must not fail the whole read.
class SavedAnswer(BaseModel):
    question: str
    answer: str | list[str]  # "" is a Skip


class SavedFact(BaseModel):
    key: str  # dotted, as the PATCH takes it
    value: str | list[str] | bool | int | float


class SavedAnswers(BaseModel):
    """GET /apply-app/answered: what WorkIt fills from the student's own
    Fill engine profile (`fill_profile`) and from no field of WorkIt's, for
    Application Info to show and edit: their Needs you answers by question,
    and each fact no WorkIt field holds."""

    answered: list[SavedAnswer]
    facts: list[SavedFact]


class ProfileUpload(BaseModel):
    """POST /apply-app/profile/upload: a Developer checkout's own files
    (`apply upload`): its applicant-profile.yaml as data, and its
    story-bank.md and voice.md as text."""

    model_config = ConfigDict(extra="forbid")

    profile: dict = {}
    story_bank: str = Field(default="", max_length=200_000)
    voice: str = Field(default="", max_length=20_000)


class UploadTaken(BaseModel):
    """What an upload put in: only what WorkIt lacked. The names and reasons (2026-11-28) let `apply upload` say what
    it left and why: "took 0 profile facts" alone said nothing. An app from before reads the counts only."""

    facts: int
    answered: int
    samples: int
    style_card: bool
    took: list[str] = []  # the profile facts taken, by dotted key
    kept: list[str] = []  # the profile facts WorkIt already held a value for, never written over
    kept_answers: int = 0  # answers sent to questions WorkIt already held an answer to
    samples_left_out: str | None = None  # a sentence: why the Story bank sent gave no writing samples
    style_card_left_out: str | None = None  # a sentence: why the voice sent made no style card
