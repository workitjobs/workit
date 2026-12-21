"""applicant_profiles.optional_cover_letters: the Settings switch for WorkIt Auto Apply's optional letters (KAN-1075)

Revision ID: e8880abfc9d1
Revises: 44bba7e46be1
Create Date: 2026-12-15 12:23:26.457727

Off for every student, old and new: WorkIt Auto Apply writes a cover letter
where a form only offers one only once the student turns Optional Cover
Letters on in Settings (`GET /apply-app/profile` sends it as the Fill
engine's `cover_letter` policy). One optional letter used 60,112 of a
form's 86,742 tokens, past most of the 80,000 daily Usage cap (KAN-774).

**Apply it before the deploy.** The new code maps the column on
`Applicant_Profile`, so every read of a profile row selects it, and
without the column those reads (sign-in, Settings, the app's Start)
answer 500. The old code never reads it, so applying it early is safe.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e8880abfc9d1'
down_revision: Union[str, Sequence[str], None] = '44bba7e46be1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'applicant_profiles',
        sa.Column('optional_cover_letters', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    )


def downgrade() -> None:
    op.drop_column('applicant_profiles', 'optional_cover_letters')
