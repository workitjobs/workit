import datetime
import uuid

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Identity,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class AI_Call(Base):
    """
    Every model call the API made in one hour (UTC), by feature, model and
    account (KAN-439): how each try went and the tokens it cost, for the
    admins' AI Usage page. One row per hour, feature, provider, model and
    account; app/services/ai_calls.py adds to it after each try. A NULL
    account is a call no one signed in made (the feed import's keywords); a
    NULL feature, a call its caller didn't name. By the hour, not the day,
    so a provider whose day starts at another time (Gemini's, at midnight
    Pacific) can be counted from it. Kept 90 days (services/retention.py).
    """

    __tablename__ = "ai_calls"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    hour: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True))
    feature: Mapped[str | None] = mapped_column(String(16))
    # The endpoint's host (api.groq.com), so one model on two providers is two rows.
    provider: Mapped[str] = mapped_column(String(80))
    model: Mapped[str] = mapped_column(String(120))
    account_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("auth.users.id", ondelete="CASCADE")
    )
    # A reply, a 429 (the provider's limit) and any other failure, per try.
    answered: Mapped[int] = mapped_column(server_default=text("0"))
    refused: Mapped[int] = mapped_column(server_default=text("0"))
    failed: Mapped[int] = mapped_column(server_default=text("0"))
    input_tokens: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    output_tokens: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))

    # NULLS NOT DISTINCT: a row with no account or no feature is one row per
    # hour too, so the upsert's ON CONFLICT finds it (as ai_usage_counters).
    __table_args__ = (
        UniqueConstraint(
            "hour", "feature", "provider", "model", "account_id",
            postgresql_nulls_not_distinct=True,
        ),
    )


class AI_Model_Limit(Base):
    """
    What one provider last said about one model's limits (KAN-439): the
    rate-limit headers of its latest answer or refusal, as sent (Groq's
    `x-ratelimit-*`, `retry-after`), and when it last refused a call (429).
    A provider that sends no headers (Gemini) has only `refused_at`; its
    limits come from MODEL_LIMITS. Names no account.
    """

    __tablename__ = "ai_model_limits"

    provider: Mapped[str] = mapped_column(String(80), primary_key=True)
    model: Mapped[str] = mapped_column(String(120), primary_key=True)
    # When `headers` were read; NULL until a response carried any.
    read_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True))
    headers: Mapped[dict[str, str]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    refused_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True))
