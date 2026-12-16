"""job_sources.posting: the JSON value null becomes SQL NULL (KAN-1066)

Revision ID: a4c9e2f7d1b6
Revises: e8880abfc9d1
Create Date: 2026-12-15 21:00:00.000000

Data only, no schema change. The worker's batch writes stored each listed
posting the shortlist does not keep with `posting` set to Python's None,
through a plain JSONB column, which writes the JSON value null, not SQL
NULL (`closures.bulk_update_sources`). Every reader asked `posting IS NOT
NULL`, which a JSON null passes, so phase 2 of the first real worker cycle
(2026-12-15) read one as a posting and crashed (`rows.republish`), and
about 292,000 rows held one after it. The column now writes None as SQL
NULL (`JSONB(none_as_null=True)` on `Job_Source.posting`) and every reader
asks `rows.KEPT` (`jsonb_typeof(js.posting) = 'object'`), so the code works
before and after this runs; this makes the rows say what they mean.
`scraper_schedules.site` gets the same rule, though no write gave it a
JSON null.

Safe before or after the deploy. Apply it between two worker cycles (no
cycle holds `scraper_cycle_leases`): it updates some 292,000 rows in one
transaction, and a cycle's writes to the same rows would wait for it.

The downgrade does nothing: SQL NULL and the JSON null
mean the same thing to every reader now, and nothing needs the null back.
"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'a4c9e2f7d1b6'
down_revision: Union[str, Sequence[str], None] = 'e8880abfc9d1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Kept as constants so tests/test_scrape_worker.py runs the same SQL on real
# Postgres.
CLEAR_POSTINGS = "UPDATE job_sources SET posting = NULL WHERE jsonb_typeof(posting) = 'null'"
CLEAR_SITES = "UPDATE scraper_schedules SET site = NULL WHERE jsonb_typeof(site) = 'null'"


def upgrade() -> None:
    """Write SQL NULL where a JSON null stands for no posting or no site."""
    op.execute(CLEAR_POSTINGS)
    op.execute(CLEAR_SITES)


def downgrade() -> None:
    """Nothing to undo: every reader takes SQL NULL as it took the JSON null."""
