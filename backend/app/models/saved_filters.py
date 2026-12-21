'''
a seeker's saved filters (KAN-1104): named sets of the Jobs page's filters, in
the vocabulary GET /jobs filters on, so the Jobs page hands a set straight
back to it. Up to five per student, one of them the default, which a fresh
visit to the Jobs page opens and Home's Top Matches follow. They replaced
the one set of Job Preferences (KAN-231, models/preferences.py).
models/CLAUDE.md, "Saved filters", has the design.
'''
import uuid
from decimal import Decimal

from sqlalchemy import (
    CHAR,
    Boolean,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, BaseModel


def _list_column() -> Mapped[list[str]]:
    # NOT NULL with an empty default: "no pick" is an empty list, never NULL,
    # so a reader never has to tell the two apart.
    return mapped_column(ARRAY(Text), nullable=False, server_default=text("'{}'"))


class Saved_Filter(BaseModel):
    '''
    one named set of filters. The roles live in saved_filter_roles and the
    places in saved_filter_places, for their foreign keys.

    Text with CHECKs rather than Postgres enums, as Job Preferences had: a
    CHECK changes in one migration, an enum's values in a coordinated deploy.
    The values are GET /jobs' query values, which routers/jobs.py validates
    the same way. Seasons are checked by shape in the API only.

    Date Posted and Auto Apply Supported are not saved (the user's call,
    2026-12-19): they stay filters of one visit.
    '''
    __tablename__ = "saved_filters"
    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    # no index of its own: saved_filters_applicant_name_key leads with it
    applicant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applicant_profiles.id", ondelete="CASCADE")
    )
    # As the student typed it, trimmed; once per student ignoring case.
    name: Mapped[str] = mapped_column(Text)
    # Exactly one per student while they have any: the partial unique index
    # holds "at most one", and the API sets another when the default goes.
    is_default: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    work_styles: Mapped[list[str]] = _list_column()     # ["remote", "hybrid"]
    levels: Mapped[list[str]] = _list_column()          # ["new_grad"]
    job_types: Mapped[list[str]] = _list_column()       # ["full_time", "internship"]
    start_terms: Mapped[list[str]] = _list_column()     # ["summer-2027"]
    # Roles the student typed that job_roles lacks ("UX Researcher").
    custom_roles: Mapped[list[str]] = _list_column()
    # A pay range in US dollars per pay_per, either end open; stored as
    # entered so the filter shows it back as typed.
    min_pay: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    max_pay: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    pay_per: Mapped[str] = mapped_column(Text, server_default=text("'year'"))
    visa: Mapped[str | None] = mapped_column(Text)      # "sponsors"

    __table_args__ = (
        # schemas/saved_filters.py's Name.
        CheckConstraint(
            "char_length(name) BETWEEN 1 AND 60 AND name = btrim(name)",
            name="saved_filters_name",
        ),
        CheckConstraint(
            "work_styles <@ ARRAY['remote','hybrid','onsite']::text[]",
            name="saved_filters_work_styles",
        ),
        CheckConstraint(
            "levels <@ ARRAY['student','new_grad','experienced']::text[]",
            name="saved_filters_levels",
        ),
        CheckConstraint(
            "job_types <@ ARRAY['full_time','part_time','contract','internship']::text[]",
            name="saved_filters_job_types",
        ),
        # The same caps GET /jobs puts on its query.
        CheckConstraint("cardinality(start_terms) <= 12", name="saved_filters_start_terms_cap"),
        # schemas/jobs.py's MAX_CUSTOM_ROLES.
        CheckConstraint("cardinality(custom_roles) <= 5", name="saved_filters_custom_roles_cap"),
        CheckConstraint("min_pay IS NULL OR min_pay > 0", name="saved_filters_min_pay"),
        CheckConstraint("max_pay IS NULL OR max_pay > 0", name="saved_filters_max_pay"),
        CheckConstraint("pay_per IN ('hour','year')", name="saved_filters_pay_per"),
        CheckConstraint("visa IS NULL OR visa = 'sponsors'", name="saved_filters_visa"),
        # A name once per student, ignoring case: two "Remote" sets in one
        # menu can't be told apart.
        Index(
            "saved_filters_applicant_name_key",
            "applicant_id",
            text("lower(name)"),
            unique=True,
        ),
        Index(
            "saved_filters_one_default",
            "applicant_id",
            unique=True,
            postgresql_where=text("is_default"),
        ),
    )


class Saved_Filter_Role(Base):
    '''a role a saved filter picks, from job_roles'''
    __tablename__ = "saved_filter_roles"
    saved_filter_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("saved_filters.id", ondelete="CASCADE"), primary_key=True
    )
    # RESTRICT, as job_role_tags: a role can't be deleted while a saved
    # filter picks it (models/CLAUDE.md, "Onboarding picks should take
    # RESTRICT too").
    role_slug: Mapped[str] = mapped_column(
        ForeignKey("job_roles.slug", ondelete="RESTRICT"), primary_key=True
    )

    __table_args__ = (
        Index("saved_filter_roles_role_idx", "role_slug"),
    )


class Saved_Filter_Place(Base):
    '''
    a place a saved filter picks, as job_locations holds a job's: a country,
    and the state when a state was picked ("US", "US-CA"). Its foreign keys
    refuse a code the location tables lack
    '''
    __tablename__ = "saved_filter_places"
    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    # no index of its own: saved_filter_places_filter_place_key leads with it
    saved_filter_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("saved_filters.id", ondelete="CASCADE")
    )
    country: Mapped[str] = mapped_column(
        CHAR(2), ForeignKey("countries.code", name="saved_filter_places_country_fkey")
    )
    state: Mapped[str | None] = mapped_column(String(6))

    __table_args__ = (
        # Postgres skips a composite FK when state is NULL; the country FK
        # above covers that row.
        ForeignKeyConstraint(
            ["state", "country"],
            ["states.code", "states.country_code"],
            name="saved_filter_places_state_country_fkey",
        ),
        # NULLS NOT DISTINCT: otherwise two (filter, US, NULL) rows don't collide
        UniqueConstraint(
            "saved_filter_id", "country", "state",
            name="saved_filter_places_filter_place_key",
            postgresql_nulls_not_distinct=True,
        ),
    )
