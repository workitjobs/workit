"""SuccessFactors pages stored with no description are read again (KAN-1066)

Revision ID: 775d206d9d01
Revises: a4c9e2f7d1b6
Create Date: 2026-12-19 12:00:00.000000

Data only, no schema change. SuccessFactors' page reader looked for the
exact text `<span itemprop="description"`, and the career sites' newer
layout writes the language first (`<span xml:lang="en-US" lang="en-US"
itemprop="description" ...>`). So nine sites' pages (Cintas, Nestle, CHS,
Westinghouse, Zurich, Halliburton, ExxonMobil, Huntington Ingalls,
Capgemini) were read and stored with no description, stamped with the
current page version: 364 of 1,458 open SuccessFactors jobs had one on
2026-12-16. The reader now finds the attribute anywhere in the tag
(`scraper/workit_scraper/providers/systems/successfactors.py`), but phase 2
reads again only a page with no version or an older one. This marks those
pages unread (`description_version` NULL, `description_attempts` 0), so
the worker reads each once more, about 1,070 open jobs' pages, inside the
share every hiring system but Workday reads a cycle
(`MAX_DESCRIPTIONS_PER_CYCLE`). Raising PAGE_VERSION instead would have
read every hiring system's kept pages again, about 13,000, Workday's
among them, while Workday's own pages are the backlog.

Apply it after this merges, between two worker cycles (no cycle holds
`scraper_cycle_leases`). Run before the fixed reader is on main, a cycle
would read the same pages with the old reader and store them empty again.

The downgrade does nothing: a page read again replaces an empty one, and
nothing needs the empty one back.
"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = '775d206d9d01'
down_revision: Union[str, Sequence[str], None] = 'a4c9e2f7d1b6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Kept as a constant so tests/test_description_refresh.py runs the same SQL on
# real Postgres.
REREAD_EMPTY_PAGES = """
UPDATE job_sources AS js
SET description_version = NULL, description_attempts = 0
FROM scraper_schedules AS ss
WHERE ss.id = js.schedule_id
  AND ss.ats = 'successfactors'
  AND js.description_version IS NOT NULL
  AND jsonb_typeof(js.posting -> 'page') = 'object'
  AND COALESCE(js.posting -> 'page' ->> 'description', '') !~ '[^[:space:]]'
"""


def upgrade() -> None:
    """Mark every SuccessFactors page stored with no description unread."""
    op.execute(REREAD_EMPTY_PAGES)


def downgrade() -> None:
    """Nothing to undo: a page read again is no worse than an empty one."""
