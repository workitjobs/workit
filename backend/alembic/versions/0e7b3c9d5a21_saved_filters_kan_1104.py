"""Saved filters: several named sets of the Jobs page's filters (KAN-1104)

Revision ID: 0e7b3c9d5a21
Revises: 775d206d9d01
Create Date: 2026-12-19 15:00:00.000000

A student keeps up to five named saved filters, one of them the default,
in place of the one set of Job Preferences (KAN-231). Three new tables,
built as the old three were: `saved_filters` (the row), `saved_filter_roles`
(roles, with their RESTRICT foreign key to job_roles) and
`saved_filter_places` (places, built like job_locations).

Each student's Job Preferences row is copied into their first saved filter,
marked default, with its roles and places. It is named after its roles'
first name in alphabetical order, else its first typed role, else "My
Filters".

EXPAND ONLY. The old tables (`applicant_preferences`,
`applicant_job_roles`, `applicant_locations`) stay, so the API running
before the deploy keeps answering. A change a student makes to Job
Preferences after this runs and before the deploy lands in the old tables
only, and is lost: apply this right before the deploy. A later migration
drops the old tables.

Written by hand: autogenerate never emits the RLS lines, and the CHECKs read
clearer spelled out.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '0e7b3c9d5a21'
down_revision: Union[str, Sequence[str], None] = '775d206d9d01'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Kept as constants so tests/test_saved_filters_db.py runs the same SQL on
# real Postgres.
COPY_FILTERS = """
INSERT INTO saved_filters (
    applicant_id, name, is_default, work_styles, levels, job_types,
    start_terms, custom_roles, min_pay, max_pay, pay_per, visa,
    created_at, updated_at
)
SELECT
    p.applicant_id,
    left(btrim(COALESCE(
        (SELECT r.name FROM applicant_job_roles AS ajr
         JOIN job_roles AS r ON r.slug = ajr.role_slug
         WHERE ajr.applicant_id = p.applicant_id
         ORDER BY r.name LIMIT 1),
        p.custom_roles[1],
        'My Filters'
    )), 60),
    true, p.work_styles, p.levels, p.job_types, p.start_terms,
    p.custom_roles, p.min_pay, p.max_pay, p.pay_per, p.visa,
    p.created_at, p.updated_at
FROM applicant_preferences AS p
"""

COPY_ROLES = """
INSERT INTO saved_filter_roles (saved_filter_id, role_slug)
SELECT f.id, ajr.role_slug
FROM applicant_job_roles AS ajr
JOIN saved_filters AS f ON f.applicant_id = ajr.applicant_id AND f.is_default
"""

COPY_PLACES = """
INSERT INTO saved_filter_places (saved_filter_id, country, state)
SELECT f.id, al.country, al.state
FROM applicant_locations AS al
JOIN saved_filters AS f ON f.applicant_id = al.applicant_id AND f.is_default
"""


def _list(name: str) -> sa.Column:
    return sa.Column(
        name, postgresql.ARRAY(sa.Text()), nullable=False, server_default=sa.text("'{}'")
    )


def upgrade() -> None:
    """Make the three tables and copy every student's Job Preferences in."""
    op.create_table(
        'saved_filters',
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('applicant_id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('is_default', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        _list('work_styles'),
        _list('levels'),
        _list('job_types'),
        _list('start_terms'),
        _list('custom_roles'),
        sa.Column('min_pay', sa.Numeric(12, 2), nullable=True),
        sa.Column('max_pay', sa.Numeric(12, 2), nullable=True),
        sa.Column('pay_per', sa.Text(), nullable=False, server_default=sa.text("'year'")),
        sa.Column('visa', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['applicant_id'], ['applicant_profiles.id'], ondelete='CASCADE'),
        sa.CheckConstraint("char_length(name) BETWEEN 1 AND 60 AND name = btrim(name)",
                           name='saved_filters_name'),
        sa.CheckConstraint("work_styles <@ ARRAY['remote','hybrid','onsite']::text[]",
                           name='saved_filters_work_styles'),
        sa.CheckConstraint("levels <@ ARRAY['student','new_grad','experienced']::text[]",
                           name='saved_filters_levels'),
        sa.CheckConstraint(
            "job_types <@ ARRAY['full_time','part_time','contract','internship']::text[]",
            name='saved_filters_job_types'),
        sa.CheckConstraint('cardinality(start_terms) <= 12',
                           name='saved_filters_start_terms_cap'),
        sa.CheckConstraint('cardinality(custom_roles) <= 5',
                           name='saved_filters_custom_roles_cap'),
        sa.CheckConstraint('min_pay IS NULL OR min_pay > 0', name='saved_filters_min_pay'),
        sa.CheckConstraint('max_pay IS NULL OR max_pay > 0', name='saved_filters_max_pay'),
        sa.CheckConstraint("pay_per IN ('hour','year')", name='saved_filters_pay_per'),
        sa.CheckConstraint("visa IS NULL OR visa = 'sponsors'", name='saved_filters_visa'),
    )
    # A name once per student, ignoring case; at most one default each.
    op.create_index('saved_filters_applicant_name_key', 'saved_filters',
                    ['applicant_id', sa.text('lower(name)')], unique=True)
    op.create_index('saved_filters_one_default', 'saved_filters', ['applicant_id'],
                    unique=True, postgresql_where=sa.text('is_default'))
    op.create_table(
        'saved_filter_roles',
        sa.Column('saved_filter_id', sa.Uuid(), nullable=False),
        sa.Column('role_slug', sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint('saved_filter_id', 'role_slug'),
        sa.ForeignKeyConstraint(['saved_filter_id'], ['saved_filters.id'], ondelete='CASCADE'),
        # RESTRICT, as job_role_tags: a picked role can't be deleted from under
        # anyone (models/CLAUDE.md).
        sa.ForeignKeyConstraint(['role_slug'], ['job_roles.slug'], ondelete='RESTRICT'),
    )
    op.create_index('saved_filter_roles_role_idx', 'saved_filter_roles', ['role_slug'])
    # Built like job_locations: a country, and the state when one was picked.
    op.create_table(
        'saved_filter_places',
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('saved_filter_id', sa.Uuid(), nullable=False),
        sa.Column('country', sa.CHAR(2), nullable=False),
        sa.Column('state', sa.String(6), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['saved_filter_id'], ['saved_filters.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['country'], ['countries.code'],
                                name='saved_filter_places_country_fkey'),
        # Postgres skips a composite FK when state is NULL; the country FK
        # above covers that row.
        sa.ForeignKeyConstraint(['state', 'country'], ['states.code', 'states.country_code'],
                                name='saved_filter_places_state_country_fkey'),
        sa.UniqueConstraint('saved_filter_id', 'country', 'state',
                            name='saved_filter_places_filter_place_key',
                            postgresql_nulls_not_distinct=True),
    )
    # Autogenerate never emits this (alembic/CLAUDE.md).
    op.execute('ALTER TABLE public.saved_filters ENABLE ROW LEVEL SECURITY')
    op.execute('ALTER TABLE public.saved_filter_roles ENABLE ROW LEVEL SECURITY')
    op.execute('ALTER TABLE public.saved_filter_places ENABLE ROW LEVEL SECURITY')

    op.execute(COPY_FILTERS)
    op.execute(COPY_ROLES)
    op.execute(COPY_PLACES)


def downgrade() -> None:
    """Drop the three tables. Job Preferences are still in the old tables,
    though without any change made through saved filters."""
    op.drop_table('saved_filter_places')
    op.drop_index('saved_filter_roles_role_idx', table_name='saved_filter_roles')
    op.drop_table('saved_filter_roles')
    op.drop_index('saved_filters_one_default', table_name='saved_filters')
    op.drop_index('saved_filters_applicant_name_key', table_name='saved_filters')
    op.drop_table('saved_filters')
