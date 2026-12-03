"""app_sessions and web_view_codes: the sessions WorkIt made, and the web view's hand-over codes (KAN-723, D36)

Revision ID: a16dd9dcd8ee
Revises: 4c07869c8bf9
Create Date: 2026-12-02 12:00:00.000000

`app_sessions` keeps the Supabase session id of each session WorkIt made,
with who holds it: WorkIt Auto Apply itself (`app`) or the app's web view
(`web_view`). The Fill engine's routes take only an `app` session (D28), so
the web view's session, and every browser's, downloads nothing.
`web_view_codes` holds the sha256 of each one-time code the app asks for to
sign its web view in to the website; rows live an hour
(app/services/app_sign_in.py, docs/auth.md).

Two new tables, so old code ignores them, but **apply it before the deploy**:
the new code reads `app_sessions` on every engine download and every app
sign-in, and without the table those routes answer 500. App sessions made
before it are on no row, so each app signs in again once (its engine
download answers 401).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a16dd9dcd8ee'
down_revision: Union[str, Sequence[str], None] = '4c07869c8bf9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'app_sessions',
        sa.Column('session_id', sa.Uuid(), nullable=False),
        sa.Column('applicant_id', sa.Uuid(), nullable=False),
        sa.Column('kind', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("kind IN ('app', 'web_view')", name='app_sessions_kind_check'),
        sa.ForeignKeyConstraint(['applicant_id'], ['applicant_profiles.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('session_id'),
    )
    op.create_index(op.f('ix_app_sessions_applicant_id'), 'app_sessions', ['applicant_id'], unique=False)
    op.execute('ALTER TABLE public.app_sessions ENABLE ROW LEVEL SECURITY')
    op.create_table(
        'web_view_codes',
        sa.Column('code_hash', sa.Text(), nullable=False),
        sa.Column('applicant_id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('traded_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['applicant_id'], ['applicant_profiles.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('code_hash'),
    )
    op.create_index(op.f('ix_web_view_codes_applicant_id'), 'web_view_codes', ['applicant_id'], unique=False)
    op.execute('ALTER TABLE public.web_view_codes ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_web_view_codes_applicant_id'), table_name='web_view_codes')
    op.drop_table('web_view_codes')
    op.drop_index(op.f('ix_app_sessions_applicant_id'), table_name='app_sessions')
    op.drop_table('app_sessions')
