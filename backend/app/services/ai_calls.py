"""
Every model call the API makes, saved for the admins' AI Usage page
(KAN-439). Scout's `LLM` tells `record` of each try
(`workit_scout.llm.Try`): the feature its caller named, the endpoint, how
it went (answered, refused by the provider's limit, or failed), its tokens
and the provider's rate-limit headers. `services/models.py` hands `record`
to every `LLM` it builds, so a feature is recorded with no change to its
route beyond naming itself (`feature=`).

**The account comes from `signed_in`**, which `deps.get_current_account`
sets: a model call sits deep under its route (`keywords.ensure`, then
`extract`, then `read`), and passing the account down every layer would
touch each of them. Each request runs in a task of its own (uvicorn's, and
the version middleware's `call_next` in `app/main.py`), so a value never
reaches another request. None when no one signed in: the feed import, a
script, a route that reads only the token.

**Its own session, unlike every other service**: a try comes in the
middle of a route's transaction, which the record must neither commit nor
be rolled back with. **It never fails or holds up the call**: a write that
fails, or takes past `WRITE_SECONDS`, is logged and dropped, so a call
made before the migration is applied still answers, uncounted.
"""

import asyncio
import logging
import uuid
from contextvars import ContextVar
from urllib.parse import urlsplit

from workit_scout.llm import Try

from app.db import get_sessionmaker
from app.queries.ai_calls import add_try

logger = logging.getLogger(__name__)

signed_in: ContextVar[uuid.UUID | None] = ContextVar("signed_in", default=None)

# Long enough for a write through Supabase's pooler, short enough that a
# stuck database never eats the upload reading's 20 seconds.
WRITE_SECONDS = 3.0

# The columns' sizes (models/ai_calls.py): a long name is clipped, never an error.
PROVIDER_LENGTH = 80
MODEL_LENGTH = 120


def provider_of(base_url: str) -> str:
    """The endpoint's host (`api.groq.com`), which names the provider:
    one model served by two providers is two rows, each with its own
    limits."""
    return (urlsplit(base_url).hostname or base_url)[:PROVIDER_LENGTH]


async def _write(tried: Try, account_id: uuid.UUID | None) -> None:
    async with get_sessionmaker()() as db:
        await add_try(
            db,
            provider=provider_of(tried.endpoint.base_url),
            model=tried.endpoint.model[:MODEL_LENGTH],
            feature=tried.feature,
            account_id=account_id,
            outcome=tried.outcome,
            input_tokens=tried.spent.input_tokens,
            output_tokens=tried.spent.output_tokens,
            limits=tried.limits,
        )
        await db.commit()


async def record(tried: Try) -> None:
    """Scout's `Report`: one try into the call log."""
    try:
        await asyncio.wait_for(_write(tried, signed_in.get()), WRITE_SECONDS)
    except Exception as exc:
        # The error's type only: enough to see a missing table or a timeout.
        logger.warning("Couldn't record a call to %s: %s", tried.endpoint.model, type(exc).__name__)
