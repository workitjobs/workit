"""ai calls and ai model limits

Revision ID: cbc1516aedd3
Revises: a16dd9dcd8ee
Create Date: 2026-12-09 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'cbc1516aedd3'
down_revision: Union[str, Sequence[str], None] = 'a16dd9dcd8ee'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# KAN-439: every model call the API makes, by hour, feature, provider, model
# and account (ai_calls), and what each provider last said about a model's
# limits (ai_model_limits), for the admins' AI Usage page. NULLS NOT DISTINCT
# (Postgres 15+) makes the row with no account or no feature one row per hour
# too, so the upsert's ON CONFLICT finds it. Apply it before the deploy: every
# model call writes a row. A call whose write fails still answers (the writer
# swallows the error), but nothing is counted until the tables exist.


def upgrade() -> None:
    op.create_table(
        'ai_calls',
        sa.Column('id', sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column('hour', sa.DateTime(timezone=True), nullable=False),
        sa.Column('feature', sa.String(length=16), nullable=True),
        sa.Column('provider', sa.String(length=80), nullable=False),
        sa.Column('model', sa.String(length=120), nullable=False),
        sa.Column('account_id', sa.Uuid(), nullable=True),
        sa.Column('answered', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('refused', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('failed', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('input_tokens', sa.BigInteger(), server_default=sa.text('0'), nullable=False),
        sa.Column('output_tokens', sa.BigInteger(), server_default=sa.text('0'), nullable=False),
        sa.ForeignKeyConstraint(
            ['account_id'], ['auth.users.id'], ondelete='CASCADE'
        ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint(
            'hour', 'feature', 'provider', 'model', 'account_id',
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_table(
        'ai_model_limits',
        sa.Column('provider', sa.String(length=80), nullable=False),
        sa.Column('model', sa.String(length=120), nullable=False),
        sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            'headers', postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"), nullable=False,
        ),
        sa.Column('refused_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('provider', 'model'),
    )
    # Every new table: deny-all to the anon key (../CLAUDE.md).
    op.execute('ALTER TABLE public.ai_calls ENABLE ROW LEVEL SECURITY')
    op.execute('ALTER TABLE public.ai_model_limits ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    op.drop_table('ai_model_limits')
    op.drop_table('ai_calls')
