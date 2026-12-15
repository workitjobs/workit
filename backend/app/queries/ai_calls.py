"""
The writes behind the AI call log (KAN-439): one model try added to its
hour's row in `ai_calls`, and what the provider said of its limits kept in
`ai_model_limits`. `services/ai_calls.py` calls `add_try` once per try, in
a session of its own, and `fold_account` before Delete Account deletes the
account.
"""

import datetime
import uuid
from collections.abc import Mapping

from sqlalchemy import Uuid, cast, delete, func, null, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_calls import AI_Call, AI_Model_Limit

# The hour a try falls in, in UTC whatever the session's zone (Postgres 14+).
_HOUR = func.date_trunc("hour", func.now(), "UTC")

# A row's key (the table's NULLS NOT DISTINCT unique constraint) and what it counts.
_KEY = ["hour", "feature", "provider", "model", "account_id"]
_COUNTS = ["answered", "refused", "failed", "input_tokens", "output_tokens"]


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
            index_elements=_KEY,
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


async def fold_account(db: AsyncSession, account_id: uuid.UUID) -> None:
    """Moves an account's calls onto the rows with no account, then deletes
    its own: an account deleted keeps its calls in the page's past totals,
    and its id goes. One upsert: each of its rows meets at most one row with
    no account (the same hour, feature, provider and model). Flushes, never
    commits."""
    calls = AI_Call.__table__
    its_rows = select(
        *(calls.c[name] for name in _KEY[:-1]), cast(null(), Uuid), *(calls.c[name] for name in _COUNTS)
    ).where(calls.c.account_id == account_id)
    moved = insert(calls).from_select(_KEY + _COUNTS, its_rows)
    await db.execute(moved.on_conflict_do_update(
        index_elements=_KEY, set_={name: calls.c[name] + moved.excluded[name] for name in _COUNTS}))
    await db.execute(delete(calls).where(calls.c.account_id == account_id))
    await db.flush()
