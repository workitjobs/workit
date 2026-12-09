"""
AI use for admins (KAN-439): how much AI WorkIt used, from the two tables
that count it (queries/ai_usage.py), for the page at /admin/ai-usage.

GET /admin/ai-usage  ?days=1..90 (default 14)
    The last `days` whole days (UTC), today included. Kept in memory for 10
    minutes per `days`, as /admin/scrape-health, so `read_at` says when it
    was read.
    `daily_pool`: the day's uses for every student together (AI_DAILY_POOL).
    `features_kept`: the days the feature counts are kept (30); a longer
    period's `feature_days` and feature uses cover those days only.
    `features`: each AI feature (services/usage.py's Feature) with its cap
    for each student, its share of the pool, and its uses today.
    `feature_days`: per day and feature with a use, the uses (the pool row).
    `model_route`: WorkIt Auto Apply's Model route: the Usage cap in tokens
    a student a day, how many students (developers aside) reached it today,
    and per day with a call the students' tokens, the developers' tokens
    (DESKTOP_APP_DEVELOPERS, who have no cap) and the calls.
    `accounts`: the 100 heaviest accounts of the period, most Model route
    tokens first, then most feature uses: the account id, whether it is a
    developer's, the tokens read and written, the calls and the feature uses.
    Counts and account ids only: no email or name leaves it.
    Admins only (WORKIT_ADMINS, 403 to anyone else), as /admin/fill-health.
"""

import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.deps import get_admin
from app.queries.ai_usage import ai_usage
from app.schemas.auth import AuthenticatedAccount

router = APIRouter(tags=["ai-usage"])


class FeatureToday(BaseModel):
    feature: str
    cap: int
    pool: int
    today: int


class FeatureDay(BaseModel):
    day: str
    feature: str
    uses: int


class RouteDay(BaseModel):
    day: str
    student_tokens: int
    developer_tokens: int
    calls: int


class ModelRoute(BaseModel):
    cap: int
    at_cap_today: int
    days: list[RouteDay]


class AccountUse(BaseModel):
    account: str
    developer: bool
    input_tokens: int
    output_tokens: int
    calls: int
    feature_uses: int


class AiUsage(BaseModel):
    read_at: datetime.datetime
    daily_pool: int
    features_kept: int
    features: list[FeatureToday]
    feature_days: list[FeatureDay]
    model_route: ModelRoute
    accounts: list[AccountUse]


@router.get("/admin/ai-usage", response_model=AiUsage)
async def admin_ai_usage(
    days: int = Query(default=14, ge=1, le=90),
    _admin: AuthenticatedAccount = Depends(get_admin),
    db: AsyncSession = Depends(get_session),
) -> AiUsage:
    return AiUsage(**await ai_usage(db, days=days))
