"""
The admin pages' days are Eastern ones (app/queries/admin_days.py): a day
starts at midnight in New York, on either side of a clock change, while the
students' limits keep their UTC day.
"""

import datetime

import pytest
from sqlalchemy import DateTime, cast, literal, select

from app.queries import admin_days

pytestmark = pytest.mark.anyio

UTC = datetime.UTC


def _at(*parts: int) -> datetime.datetime:
    return datetime.datetime(*parts, tzinfo=UTC)


def test_a_day_is_new_yorks_and_the_limit_day_stays_utc():
    # 10 PM in New York on Dec 10 is Dec 11 in UTC
    late = _at(2026, 12, 11, 3, 0)
    assert admin_days.today(late) == datetime.date(2026, 12, 10)
    assert admin_days.limit_day(late) == datetime.date(2026, 12, 11)
    # Midnight EST is 05:00 UTC
    assert admin_days.period_start(1, late) == _at(2026, 12, 10, 5, 0)
    assert admin_days.period_start(7, late) == _at(2026, 12, 4, 5, 0)


def test_a_period_across_a_clock_change_starts_at_that_days_midnight():
    # The clocks go back on Nov 1, 2026: the period's first day, Oct 31, is
    # on summer time, so it starts at 04:00 UTC, not 05:00
    assert admin_days.period_start(3, _at(2026, 11, 2, 15, 0)) == _at(2026, 10, 31, 4, 0)
    # And forward on Mar 8, 2026: Mar 9 starts at 04:00 UTC, Mar 7 at 05:00
    assert admin_days.period_start(1, _at(2026, 3, 9, 15, 0)) == _at(2026, 3, 9, 4, 0)
    assert admin_days.period_start(3, _at(2026, 3, 9, 15, 0)) == _at(2026, 3, 7, 5, 0)


@pytest.mark.parametrize(("moment", "day"), [
    (_at(2026, 12, 11, 4, 59), datetime.date(2026, 12, 10)),
    (_at(2026, 12, 11, 5, 0), datetime.date(2026, 12, 11)),
    (_at(2026, 7, 11, 3, 59), datetime.date(2026, 7, 10)),
    (_at(2026, 7, 11, 4, 0), datetime.date(2026, 7, 11)),
])
async def test_sql_puts_a_moment_on_its_new_york_day(database, moment, day):
    async with database() as s:
        found = await s.scalar(select(admin_days.day_of(cast(literal(moment), DateTime(timezone=True)))))
    assert found == day
