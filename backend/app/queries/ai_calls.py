"""
The writes behind the AI call log (KAN-439): one model try added to its
hour's row in `ai_calls`, and what the provider said of its limits kept in
`ai_model_limits`. `services/ai_calls.py` calls `add_try` once per try, in
a session of its own.
"""

import datetime
import uuid
from collections.abc import Mapping

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_calls import AI_Call, AI_Model_Limit

# The hour a try falls in, in UTC whatever the session's zone (Postgres 14+).
_HOUR = func.date_trunc("hour", func.now(), "UTC")


async def add_try(
    db: AsyncSession,
    *,
    provider: str,
    model: str,
    feature: str | None,
    account_id: uuid.UUID | None,
    outcome: str,
    input_tokens: int,
    output_tokens: int,
    limits: Mapping[str, str],
) -> None:
    """One try into its hour's row, as one upsert, so two calls at once
    never lose a count; then the limits, when the provider sent any or
    refused. Flushes, never commits."""
    calls = AI_Call.__table__
    counts = {
        "answered": int(outcome == "answered"),
        "refused": int(outcome == "refused"),
        "failed": int(outcome == "failed"),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
    }
    await db.execute(
        insert(calls)
        .values(hour=_HOUR, feature=feature, provider=provider, model=model, account_id=account_id, **counts)
        .on_conflict_do_update(
            index_elements=["hour", "feature", "provider", "model", "account_id"],
            set_={name: calls.c[name] + value for name, value in counts.items()},
        )
    )

    refused = outcome == "refused"
    if limits or refused:
        table = AI_Model_Limit.__table__
        now = datetime.datetime.now(datetime.UTC)
        kept: dict[str, object] = {}
        if limits:
            # The latest headers replace the last ones whole: a header from
            # an older answer (a retry-after) would read as current.
            kept["headers"] = dict(limits)
            kept["read_at"] = now
        if refused:
            kept["refused_at"] = now
        await db.execute(
            insert(table)
            .values(provider=provider, model=model, **kept)
            .on_conflict_do_update(index_elements=["provider", "model"], set_=kept)
        )
    await db.flush()
