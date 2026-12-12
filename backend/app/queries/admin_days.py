"""
The admin pages' days (2026-12-11): every admin read counts its days in
Eastern Time, where the team works, so "today" on a page is the team's
today. `America/New_York` is EST in winter and EDT in summer; the pages
write it as "ET". Before, the pages counted UTC days, and a day ended at
7 PM in New York.

The students' daily limits are not moved: `services/usage.py` and
`services/daily_caps.py` still count UTC days, so a limit resets at
7 PM ET (8 PM in summer). A read that shows a limit's count keeps its UTC
day for that count alone.
"""

import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func

ZONE = "America/New_York"
_EASTERN = ZoneInfo(ZONE)


def day_of(column):
    """A `timestamptz` column's day in Eastern Time, in SQL. `timezone(zone,
    timestamptz)` gives the wall-clock time there; a column without a time
    zone would be read as Eastern instead, so use this on `timestamptz` only."""
    return func.date(func.timezone(ZONE, column))


def today(now: datetime.datetime) -> datetime.date:
    """`now`'s day in Eastern Time."""
    return now.astimezone(_EASTERN).date()


def period_start(days: int, now: datetime.datetime) -> datetime.datetime:
    """When the first of the last `days` Eastern days, today included, began,
    in UTC: midnight in New York, which is 05:00 or 04:00 UTC. The date is
    counted back first and made a time after, so a clock change inside the
    period moves no day's start."""
    first = today(now) - datetime.timedelta(days=days - 1)
    return datetime.datetime.combine(first, datetime.time.min, tzinfo=_EASTERN).astimezone(datetime.UTC)


def limit_day(now: datetime.datetime) -> datetime.date:
    """The day the students' daily limits count `now` in: a UTC day (the
    module docstring says why it stays one)."""
    return now.astimezone(datetime.UTC).date()
