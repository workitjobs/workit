"""the scraper worker keeps each posting and each board's site

Revision ID: 44bba7e46be1
Revises: cbc1516aedd3
Create Date: 2026-12-13 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '44bba7e46be1'
down_revision: Union[str, Sequence[str], None] = 'cbc1516aedd3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# KAN-1066: what the scheduled scrape keeps in its store (scraper/jobs.json),
# kept by the worker in its own tables, so it builds each job's row with the
# scraper's own code (`shortlist.pick`, `feed.row`) as the scheduled scrape
# does. job_sources.posting is one listed posting the shortlist may keep, as
# `Job.to_row` writes it, with its page: a list that sends no description
# (Greenhouse, Workday) gets its page back from here on the next read. NULL
# for a posting the shortlist drops. scraper_schedules.site is the board's
# logo, website and address as the store's `logos`, `websites` and
# `addresses` hold them: a key that is missing was never read. Both are
# nullable with no default, so adding them rewrites no row; nothing reads
# them until the worker that writes them is deployed.


def upgrade() -> None:
    op.add_column('job_sources', sa.Column('posting', postgresql.JSONB(), nullable=True))
    op.add_column('scraper_schedules', sa.Column('site', postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column('scraper_schedules', 'site')
    op.drop_column('job_sources', 'posting')
