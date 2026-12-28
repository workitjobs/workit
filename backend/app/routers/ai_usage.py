"""
AI use for admins (KAN-439): how much AI WorkIt used, on which models, and
what each model has left (queries/ai_usage.py), for the page at
/admin/ai-usage.

GET /admin/ai-usage  ?days=1..90 (default 14)
    The last `days` whole days (Eastern, queries/admin_days.py), today included. Kept in memory for 10
    minutes per `days`, as /admin/scrape-health, so `read_at` says when it
    was read. A call is one model asked once (services/ai_calls.py), so a
    refusal and the next model's answer are two.
    `upload`: Resume Upload's AI readings today (the students' UTC limit day,
    admin_days.limit_day) against their share of the
    daily pool, and a student's cap a day.
    `mac_cap`: the tokens a student may use a day in the Mac app.
    `days`: per Eastern day and feature with a call, the calls.
    `features`: per feature (null: a call that named none), its calls,
    tokens read and written, what they would cost at MODEL_PRICES (null
    when no model it used has a price) and the models it used.
    `models`: per provider and model, the features that used it, its calls,
    refusals and failures, tokens, cost, today's calls and refusals, when
    it last refused, and `limits`: per limit, its unit (requests or tokens),
    its window (day, minute, or null when the provider's is not known), the
    limit, what is left, when it is full again (null once it is), when the
    provider said so (`read_at`) and the source: `provider` (its headers)
    or `settings` (MODEL_LIMITS, for a provider that sends none).
    `accounts`: the 100 accounts that used the most tokens: the account id,
    whether it is a developer's (DESKTOP_APP_DEVELOPERS), its calls, tokens
    and the feature it called most.
    Counts and account ids only: no email or name leaves it.
    Admins only (WORKIT_ADMINS, 403 to anyone else), as /admin/fill-health.
"""

import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.deps import get_admin
from app.queries.ai_usage import ai_usage
from app.schemas.auth import AuthenticatedAccount

router = APIRouter(tags=["ai-usage"])


class Upload(BaseModel):
    today: int
    pool: int
    cap: int


class CallDay(BaseModel):
    day: str
    feature: str | None
    calls: int


class FeatureUse(BaseModel):
    feature: str | None
    calls: int
    input_tokens: int
    output_tokens: int
    cost: float | None
    models: list[str]


class Limit(BaseModel):
    unit: Literal["requests", "tokens"]
    per: str | None
    limit: int
    left: int
    full_at: datetime.datetime | None
    read_at: datetime.datetime | None
    source: Literal["provider", "settings"]


class ModelUse(BaseModel):
    provider: str
    model: str
    features: list[str | None]
    calls: int
    refused: int
    failed: int
    input_tokens: int
    output_tokens: int
    cost: float | None
    calls_today: int
    refused_today: int
    refused_at: datetime.datetime | None
    limits: list[Limit]


class AccountUse(BaseModel):
    account: str
    developer: bool
    calls: int
    input_tokens: int
    output_tokens: int
    top_feature: str | None


class AiUsage(BaseModel):
    read_at: datetime.datetime
    upload: Upload
    mac_cap: int
    days: list[CallDay]
    features: list[FeatureUse]
    models: list[ModelUse]
    accounts: list[AccountUse]


@router.get("/admin/ai-usage", response_model=AiUsage)
async def admin_ai_usage(
    days: int = Query(default=14, ge=1, le=90),
    _admin: AuthenticatedAccount = Depends(get_admin),
    db: AsyncSession = Depends(get_session),
) -> AiUsage:
    return AiUsage(**await ai_usage(db, days=days))
