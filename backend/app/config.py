"""
Environment configuration, imported by other files and migration
"""

import json
from functools import lru_cache
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def to_asyncpg(url: str) -> str:
    """
    parse a supabase connection url into url with asyncpg,
    so it can connect to supabase
    """
    scheme, separator, rest = url.partition("://")

    if not separator:
        raise ValueError(f"Not a database URL: {url!r}")

    # A scheme that already names a driver ("postgresql+asyncpg") is left alone
    # so this can run over an already-correct value without doubling it.
    if "+" in scheme:
        return url

    return f"postgresql+asyncpg://{rest}"


def _entries(listed: str) -> list[str]:
    '''a comma-separated list setting (WORKIT_ADMINS, DESKTOP_APP_DEVELOPERS): each entry stripped and
    lower-cased, empty ones dropped, in order'''
    return [entry for entry in (e.strip().lower() for e in listed.split(",")) if entry]


# env from the root directory
ENV_FILE = Path(__file__).parents[2] / ".env"


def default_scraper_feed() -> Path:
    """
    scraper/feed.json when a local scraper run has written one, else the
    committed snapshot in backend/data/. A Vercel deploy only ships backend/,
    so it always gets the snapshot.
    """
    local = ENV_FILE.parent / "scraper" / "feed.json"
    if local.is_file():
        return local
    return Path(__file__).parents[1] / "data" / "feed.json"


class Settings(BaseSettings):
    """Everything the API reads from the environment."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # the transaction pooler of Supabase, same as DATABASE_URL
    database_url: str | None = None

    # Connections the API keeps open; 0 opens one per request (NullPool).
    # The container sets 5 (Dockerfile): it lives for minutes, and opening a
    # connection there took ~1 s, the most of every request (2026-10-21).
    db_pool_size: int = Field(default=0, ge=0)

    # The session pooler for alembic to use for migrations
    direct_url: str | None = None

    # Supabase project URL and service-role key. Storage uploads and the Auth
    # admin API (signup) both use them, and the URL is where the JWKS that
    # verifies access tokens is published.
    supabase_url: str | None = None
    supabase_service_key: str | None = None

    # Cloudflare Turnstile secret key for bot protection on signup.
    # None = skip verification (local dev without Turnstile).
    turnstile_secret_key: str | None = None

    gemini_api_key: str | None = None
    # Only the team computer makes vectors (KAN-726,
    # docs/scraper_gh_action/plan.md, Decision 3): its bank job and its
    # scheduled import set "ollama". Everywhere else, the deployed API, job
    # alerts and laptops, the default "none" embeds nothing and calls
    # nothing, so no other machine can write another model's vectors into
    # the shared columns.
    embedding_provider: Literal["gemini", "ollama", "none"] = "none"
    ollama_embedding_url: str = "http://localhost:11434"
    ollama_embedding_model: str = Field(default="qwen3-embedding:4b", min_length=1)
    # Put before a bank's text, never a posting's: Qwen3 embeds the asking
    # side (the bank) better with a one-line task. Empty sends none.
    ollama_embedding_query_prefix: str = (
        "Instruct: Given a candidate's experience and skills, retrieve job postings that fit them\nQuery:"
    )
    embedding_timeout_seconds: float = Field(default=120, gt=0)

    # AI usage limits (app/services/usage.py). A use counts only when the
    # model call succeeds. Each feature has a cap per student per UTC day and
    # a share of the daily pool, the day's uses across all students.
    ai_daily_pool: int = 1000
    ai_scout_cap: int = 3
    ai_intake_cap: int = 15
    ai_tailor_cap: int = 2
    ai_parsing_cap: int = 1
    # The editor assistant (KAN-221): its share is on top of the spec's
    # four, which already sum to the pool, so a busy day can overshoot it by 10%.
    ai_assistant_cap: int = 10
    ai_tailor_share: float = 0.4
    ai_intake_share: float = 0.3
    ai_scout_share: float = 0.2
    ai_parsing_share: float = 0.1
    ai_assistant_share: float = 0.1

    # The connector (KAN-377, app/connector/): where this API and the webapp
    # are reached from outside. The API's is the OAuth issuer and the MCP
    # server's address Claude is given (<api>/mcp); the webapp's has the
    # consent page (<web>/connect/claude). Production sets both.
    connector_api_url: str = "http://localhost:8000"
    connector_web_url: str = "http://localhost:3000"
    # How many applications one chat writes before the connector asks the
    # student for a new chat (KAN-381): a long chat's later answers get less
    # of Claude's attention. Lower it if the blind read (KAN-386) finds a
    # chat's last answers worse than its first.
    connector_chat_cap: int = 5
    # Whether a client may register a loopback redirect (http://localhost or
    # 127.0.0.1, any port, /callback), as Claude Code does. Off in production:
    # any program on the student's computer can listen there. Claude's web,
    # desktop and mobile apps use https://claude.ai (or .com) callbacks only.
    connector_loopback_redirects: bool = False

    # WorkIt's admins (fix reports, KAN-369): emails or account ids, comma-separated. They read every
    # fill report and its fix brief (routers/fill_reports.py's /admin routes); no one else does. Unset,
    # no one is an admin. There is no admin role in the database: the team is a handful of developers.
    workit_admins: str = ""

    @property
    def admins(self) -> list[str]:
        '''WORKIT_ADMINS parsed once for every reader (deps.is_admin, services/fill_report_alerts.py).'''
        return _entries(self.workit_admins)

    # WorkIt Auto Apply's developers (D5): emails or account ids, comma-separated, whose Developer checkout
    # fetches each kind's prompt from POST /apply-app/prompt to run on their own `claude -p` (`apply app
    # --max-plan`), and who has no Usage cap on the Model route (KAN-1048): their tokens are counted all the
    # same, their app reads 0 used, and the retention purge keeps their counts past 90 days. Not
    # WORKIT_ADMINS: being on that list opens the admin pages, and since 2026-11-28 a developer joins it for
    # nothing else. Unset, no one gets a prompt and everyone has the cap.
    desktop_app_developers: str = ""

    @property
    def developers(self) -> list[str]:
        '''DESKTOP_APP_DEVELOPERS parsed (routers/apply_app.py's /prompt and Usage cap).'''
        return _entries(self.desktop_app_developers)

    # How many days a scraped posting stays after it closes before the retention purge deletes it
    # (services/retention.py's purge_closed_postings, KAN-1117). A posting any student's work still names
    # is never deleted, however old.
    job_posting_retention_days: int = Field(default=60, ge=1)

    # What a model's tokens cost on a paid plan (KAN-953), for the admins' Resume Reading page: JSON,
    # a model's name as the reading log holds it to [input, output] US dollars a million tokens, as
    # {"gemini-3.5-flash-lite": [0.10, 0.40]}. The page prints what the logged tokens would cost at
    # these prices; WorkIt's free tiers charge nothing. Unset, or a model not named: no cost shows.
    model_prices: str = ""

    @property
    def prices(self) -> dict[str, tuple[float, float]]:
        '''MODEL_PRICES parsed for its one reader (queries/resume_readings.py). A value that is not
        that JSON shape is no prices at all, never an error: the page is the admins' own.'''
        try:
            raw = json.loads(self.model_prices or "{}")
            return {str(model): (float(pair[0]), float(pair[1])) for model, pair in raw.items()}
        except (ValueError, TypeError, IndexError, KeyError, AttributeError):
            return {}

    # Whether this API writes its model calls into the AI call log (KAN-439, services/ai_calls.py). On
    # only in the deployed API (cloudflare/wrangler.jsonc's vars): a laptop's API uses the production
    # database too (docs/secrets.md), so with it on, a teammate's testing showed on the admins' AI Usage
    # page as students' use. Off, a laptop's calls are not counted, though Groq's own limits still
    # include the ones on the same key.
    record_ai_calls: bool = False

    # What a model allows a day where its provider sends no rate-limit headers (KAN-439), for the admins'
    # AI Usage page: JSON, a model's name as SCOUT_* names it to its requests a day and the time zone its
    # day starts in, as {"gemini-3.5-flash-lite": {"requests_per_day": 1000, "day_starts_in":
    # "America/Los_Angeles"}}. Gemini's OpenAI-compatible endpoint sends none, and its day starts at
    # midnight Pacific; the numbers are on AI Studio's rate-limit page. Groq sends its limits on every
    # answer, so it needs none here. Unset, or a model not named: the page shows its calls and no limit.
    model_limits: str = ""

    @property
    def daily_limits(self) -> dict[str, tuple[int, str]]:
        '''MODEL_LIMITS parsed for its one reader (queries/ai_usage.py): a model's name to its requests a
        day and its day's time zone. An entry that is not that shape, or names no real zone, is left out,
        never an error: the page is the admins' own.'''
        try:
            raw = json.loads(self.model_limits or "{}")
            entries = raw.items()
        except (ValueError, AttributeError):
            return {}
        kept: dict[str, tuple[int, str]] = {}
        for model, entry in entries:
            try:
                zone = str(entry.get("day_starts_in", "UTC"))
                ZoneInfo(zone)
                kept[str(model)] = (int(entry["requests_per_day"]), zone)
            except (ValueError, TypeError, KeyError, AttributeError):
                continue
        return kept

    # Per-account daily caps on the extension's writes (KAN-478, app/services/daily_caps.py): one
    # account in a loop can't fill the database. Past one, the route answers 429. Days are UTC.
    fill_report_daily_cap: int = 30
    # WorkIt Auto Apply's Send report (KAN-837): a report is up to 24 MB, mostly screenshots.
    apply_report_daily_cap: int = 10
    # What an application WorkIt Auto Apply filled sent (W11): one per Submit the student pressed. A student sends
    # far fewer a day; a loop can't add 300 new questions of 2,000 characters to form_questions without end.
    sent_application_daily_cap: int = 100
    job_system_request_daily_cap: int = 50
    # Fill events (KAN-476), one per fill: five batch tabs filling all day stay far below it.
    fill_event_daily_cap: int = 2000
    # Jobs a student added from a form WorkIt doesn't list (KAN-515): one per form they ask their Claude to write for.
    added_job_daily_cap: int = 50
    # The Fill engine's Rules table, one job system at a time (KAN-756, routers/extension_rules.py): a
    # site token per posting opened, and a fetch per token. A student opening 100 postings a day, five
    # batch tabs at a time, stays far below; a scraper pulling the table over and over doesn't.
    rules_token_daily_cap: int = 400
    rules_fetch_daily_cap: int = 400

    # WorkIt Auto Apply's Model route (KAN-723, routers/apply_app.py): each student's model use a
    # day (UTC) in tokens, the Usage cap the app shows, and calls a minute, which keep one student
    # from taking the free tiers' daily limits every student shares. 80,000 is about thirteen calls,
    # about three forms with essays. Either changes with no app update.
    apply_app_daily_tokens: int = Field(default=80_000, ge=0)
    apply_app_calls_per_minute: int = Field(default=20, ge=1)

    # How long a site token fetches its job system's rules (KAN-756): long enough for the extension's
    # prefetch on posting open, short enough that a copied one dies quickly.
    rules_token_minutes: int = 5

    # When the admins' anomaly report flags an account's Rules table fetches (KAN-772,
    # services/rules_anomalies.py, GET /admin/rules-anomalies). Each flag is a lead to read, never
    # a block: a student opening postings from a list crosses job systems quickly, and one who
    # turned Send fill numbers off shows no fills at all.
    # Many job systems in a short window: this many different ones within this many minutes.
    rules_anomaly_systems: int = Field(default=6, ge=2)
    rules_anomaly_systems_minutes: int = Field(default=30, ge=1)
    # Fetching without filling: at least this many fetches, and this many per fill (fill events,
    # counted per account a day in daily_counts) or more.
    rules_anomaly_min_fetches: int = Field(default=30, ge=1)
    rules_anomaly_fetches_per_fill: float = Field(default=5, gt=0)
    # Bot-like timing: at least this many gaps between fetches, and this share of them within
    # this fraction of the median gap (a person's gaps scatter; a timer's don't).
    rules_anomaly_min_gaps: int = Field(default=20, ge=2)
    rules_anomaly_regular_share: float = Field(default=0.8, gt=0, le=1)
    rules_anomaly_regular_tolerance: float = Field(default=0.1, ge=0)
    # Hitting the cap: RULES_TOKEN_DAILY_CAP or RULES_FETCH_DAILY_CAP reached on this many days.
    rules_anomaly_capped_days: int = Field(default=2, ge=1)
    # The Fill engine's bundled Rules table as JSON, which its build writes into its own dist/
    # (services/rules_table.py). The image copies it to the same place beside backend/.
    rules_table_path: Path = ENV_FILE.parent / "autofiller_extension" / "fill-engine" / "dist" / "rules-table.json"

    # The oldest extension version the API still serves (KAN-466): a request whose
    # X-WorkIt-Extension header names an older one gets 426, and the panel asks the
    # student to update. Raise it only when a change breaks older builds; the default
    # refuses none. Store updates take hours to days to reach every student.
    min_extension_version: str = "0.0.0"

    # WorkIt Auto Apply's versions on Linux (KAN-1102, GET /apply-app/versions),
    # where the package manager updates it. Below the newest, the app says an
    # update is ready; below the minimum, it starts no application. Raise the
    # newest once every package holds that version; the defaults ask for nothing.
    linux_app_newest_version: str = "0.0.0"
    linux_app_min_version: str = "0.0.0"

    # The scraper's output, which app/scripts/import_jobs.py loads into the
    # database by default. Data — nothing from scraper/ is imported, so it
    # stays out of this build.
    scraper_feed: Path = Field(default_factory=default_scraper_feed)

    # Development only: a folder on this computer whose files an uploaded
    # resume may name instead of a Storage path (`local:<applicant_id>/<file name>`,
    # app/services/local_files.py), so a student's resume brought from Apply
    # (scripts/import_apply_profile.py) attaches without going to the shared
    # bucket. Unset (production), such a resume has no file.
    local_files_dir: Path | None = None

    # KAN-298's daily job-alert email, sent through AWS SES
    # (app/services/email.py) — isolated there so swapping providers later
    # changes one file, never a caller. Credentials come from the sending
    # instance's IAM role, never an env var here; with no role attached
    # (local dev, GitHub Actions) send_email logs and returns False rather
    # than raising, same principle every other best-effort external call
    # in this app already follows.
    aws_region: str = "us-east-1"
    ses_from_email: str = "WorkIt <alerts@workitjobs.ai>"
    # Where a job-alert email's links point — the production app by
    # default, overridden in the scheduled workflow's own env for a
    # preview or local run.
    web_url: str = "https://workitjobs.ai"

    @property
    def app_url(self) -> str:
        if not self.database_url:
            raise RuntimeError(
                "DATABASE_URL is not set"
            )

        return to_asyncpg(self.database_url)

    @property
    def migration_url(self) -> str:
        if not self.direct_url:
            raise RuntimeError(
                "DIRECT_URL is not set."
            )

        return to_asyncpg(self.direct_url)

    @property
    def supabase_auth_url(self) -> str:
        """Base URL of the project's Auth service; also the tokens' `iss`."""
        if not self.supabase_url:
            raise RuntimeError(
                "SUPABASE_URL is not set."
            )

        return f"{self.supabase_url.rstrip('/')}/auth/v1"


@lru_cache
def get_settings() -> Settings:
    """Read the environment once per process."""
    return Settings()
