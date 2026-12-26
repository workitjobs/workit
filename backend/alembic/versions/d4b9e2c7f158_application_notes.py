"""job applications: notes, the student's own text about one application (KAN-1167)

Revision ID: d4b9e2c7f158
Revises: 0e7b3c9d5a21
Create Date: 2026-12-26 14:00:00.000000

What the student writes about one application on its page: a recruiter's
name, the pay they asked for, a question for the interview. One text for
each application, not a list, so it is a column and not a table. It goes
with its row. NULL while none is written, never an empty text; nothing
fills it.

Old code ignores the column, so apply it BEFORE the deploy that maps it.
That code reads notes with one application's own read, and asks for them
before it deletes a saved or a queued application: deployed first, those
three fail ("column job_applications.notes does not exist").
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd4b9e2c7f158'
down_revision: Union[str, Sequence[str], None] = '0e7b3c9d5a21'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('job_applications', sa.Column('notes', sa.Text(), nullable=True))


def downgrade() -> None:
    """Downgrade schema. Deletes every note students wrote."""
    op.drop_column('job_applications', 'notes')
