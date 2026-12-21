"""Saved filter queries (KAN-1104): the database work behind
routers/saved_filters.py, and the default saved filter that Home's Top
Matches and the Fill engine's student read (queries/jobs/home.py,
queries/engine_student.py)."""

import datetime
import uuid

from sqlalchemy import Text, delete, func, insert, select, union_all, update
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import dto
from app.models.job_roles import Job_Role
from app.models.locations import Country, State
from app.models.profiles import Applicant_Profile
from app.models.saved_filters import Saved_Filter, Saved_Filter_Place, Saved_Filter_Role
from app.queries.jobs.filters import YEARLY, JobFilters
from app.queries.jobs.search import terms_in
from app.schemas.saved_filters import FilterValues, SavedFilter
from app.services.location_resolver import Place
from app.services.role_resolver import raw_words

# A saved place as its filter code (Place.code): the state's, else the country's.
_PLACE_CODE = func.coalesce(Saved_Filter_Place.state, Saved_Filter_Place.country)

# What a saved filter is named when nothing it picks names it.
FALLBACK_NAME = "My Filters"


class SavedFilterGone(Exception):
    """The saved filter isn't this student's, or no longer exists."""


def picked_array(column, where):
    """A saved filter's picks from one child table as a text[], '{}' when
    none: ARRAY(subquery), so one read brings the rows and both lists."""
    return func.array(
        select(column).where(where).order_by(column).scalar_subquery(), type_=ARRAY(Text)
    )


async def unknown_codes(session: AsyncSession, roles: list[str], places: list[str]) -> list[str]:
    """The role slugs and place codes the database lacks, in the order given.
    Checked before writing, so the answer is a 422 that names them rather than
    a 500 from a foreign key."""
    if not roles and not places:
        return []
    wanted = [Place.from_code(code) for code in places]
    found = set((await session.scalars(union_all(
        select(Job_Role.slug).where(Job_Role.slug.in_(roles)),
        select(Country.code).where(Country.code.in_({p.country for p in wanted})),
        select(State.code).where(State.code.in_({p.state for p in wanted if p.state})),
    ))).all())
    return [slug for slug in roles if slug not in found] + [
        p.code for p in wanted if p.country not in found or (p.state and p.state not in found)
    ]


def _select_saved():
    """Each saved filter with its roles and places, in one statement."""
    return select(
        Saved_Filter,
        picked_array(Saved_Filter_Role.role_slug, Saved_Filter_Role.saved_filter_id == Saved_Filter.id),
        picked_array(_PLACE_CODE, Saved_Filter_Place.saved_filter_id == Saved_Filter.id),
    )


def _as_saved(row: Saved_Filter, roles: list[str], places: list[str]) -> SavedFilter:
    return SavedFilter(
        id=row.id,
        name=row.name,
        is_default=row.is_default,
        updated_at=row.updated_at,
        filters=FilterValues(
            location=places,
            work_style=row.work_styles,
            role=roles,
            custom_role=row.custom_roles,
            experience=row.levels,
            job_type=row.job_types,
            min_pay=row.min_pay,
            max_pay=row.max_pay,
            pay_per=row.pay_per,
            start_term=row.start_terms,
            visa=row.visa,
        ),
    )


async def list_saved_filters(session: AsyncSession, applicant_id: uuid.UUID) -> list[SavedFilter]:
    """Every saved filter of this student, oldest first: the menu's order."""
    rows = (await session.execute(
        _select_saved()
        .where(Saved_Filter.applicant_id == applicant_id)
        .order_by(Saved_Filter.created_at, Saved_Filter.id)
    )).all()
    return [_as_saved(*row) for row in rows]


async def fetch_default(session: AsyncSession, applicant_id: uuid.UUID) -> SavedFilter | None:
    """The student's default saved filter, or None when they have none."""
    found = (await session.execute(
        _select_saved().where(
            Saved_Filter.applicant_id == applicant_id, Saved_Filter.is_default.is_(True)
        )
    )).one_or_none()
    return _as_saved(*found) if found else None


async def fetch_saved_filter(
    session: AsyncSession, applicant_id: uuid.UUID, filter_id: uuid.UUID
) -> SavedFilter:
    """One of this student's saved filters; SavedFilterGone when it isn't theirs."""
    found = (await session.execute(
        _select_saved().where(
            Saved_Filter.id == filter_id, Saved_Filter.applicant_id == applicant_id
        )
    )).one_or_none()
    if found is None:
        raise SavedFilterGone
    return _as_saved(*found)


def _columns(values: FilterValues) -> dict:
    """A saved filter's own columns for these picks (roles and places are rows)."""
    return {
        "work_styles": [style.value for style in values.work_style],
        "levels": values.experience,
        "job_types": values.job_type,
        "start_terms": values.start_term,
        "custom_roles": values.custom_role,
        "min_pay": values.min_pay,
        "max_pay": values.max_pay,
        "pay_per": values.pay_per,
        "visa": values.visa,
    }


async def _write_picks(session: AsyncSession, filter_id: uuid.UUID, values: FilterValues) -> None:
    """Replace a saved filter's roles and places with these."""
    await session.execute(delete(Saved_Filter_Role).where(Saved_Filter_Role.saved_filter_id == filter_id))
    if values.role:
        await session.execute(insert(Saved_Filter_Role), [
            {"saved_filter_id": filter_id, "role_slug": slug} for slug in values.role
        ])
    await session.execute(delete(Saved_Filter_Place).where(Saved_Filter_Place.saved_filter_id == filter_id))
    if values.location:
        await session.execute(insert(Saved_Filter_Place), [
            {"saved_filter_id": filter_id, "country": p.country, "state": p.state}
            for p in map(Place.from_code, values.location)
        ])


async def lock_student(session: AsyncSession, applicant_id: uuid.UUID) -> None:
    """Hold the student's profile row until the commit, so two writes to
    their saved filters at once take turns: the count under the cap and the
    one default are read and written by one of them at a time."""
    await session.execute(
        select(Applicant_Profile.id).where(Applicant_Profile.id == applicant_id).with_for_update()
    )


async def count_saved(session: AsyncSession, applicant_id: uuid.UUID) -> int:
    return await session.scalar(
        select(func.count()).select_from(Saved_Filter).where(Saved_Filter.applicant_id == applicant_id)
    ) or 0


async def _unset_default(session: AsyncSession, applicant_id: uuid.UUID) -> None:
    # First, so the partial unique index never sees two defaults.
    await session.execute(
        update(Saved_Filter)
        .where(Saved_Filter.applicant_id == applicant_id, Saved_Filter.is_default.is_(True))
        .values(is_default=False)
    )


async def create_saved_filter(
    session: AsyncSession,
    applicant_id: uuid.UUID,
    name: str,
    values: FilterValues,
    *,
    make_default: bool,
) -> uuid.UUID:
    """Insert a saved filter with its picks; the default when asked or when
    it is the student's first. The caller has locked the student and checked
    the cap, and commits."""
    first = await count_saved(session, applicant_id) == 0
    if make_default and not first:
        await _unset_default(session, applicant_id)
    filter_id = await session.scalar(
        insert(Saved_Filter)
        .values(
            applicant_id=applicant_id,
            name=name,
            is_default=make_default or first,
            **_columns(values),
        )
        .returning(Saved_Filter.id)
    )
    await _write_picks(session, filter_id, values)
    return filter_id


async def change_saved_filter(
    session: AsyncSession,
    applicant_id: uuid.UUID,
    filter_id: uuid.UUID,
    *,
    name: str | None = None,
    values: FilterValues | None = None,
    make_default: bool = False,
) -> None:
    """Rename, replace the picks of, or make default one saved filter. The
    caller has locked the student, and commits. SavedFilterGone when it isn't
    theirs."""
    owned = (Saved_Filter.id == filter_id, Saved_Filter.applicant_id == applicant_id)
    if await session.scalar(select(Saved_Filter.id).where(*owned)) is None:
        raise SavedFilterGone
    if make_default:
        await _unset_default(session, applicant_id)
    changes: dict = {"updated_at": func.now()}
    if name is not None:
        changes["name"] = name
    if values is not None:
        changes |= _columns(values)
    if make_default:
        changes["is_default"] = True
    await session.execute(update(Saved_Filter).where(*owned).values(**changes))
    if values is not None:
        await _write_picks(session, filter_id, values)


async def delete_saved_filter(
    session: AsyncSession, applicant_id: uuid.UUID, filter_id: uuid.UUID
) -> None:
    """Delete one saved filter; when it was the default, the oldest one left
    becomes the default, so a student with saved filters always has one.
    The caller has locked the student, and commits."""
    was_default = await session.scalar(
        delete(Saved_Filter)
        .where(Saved_Filter.id == filter_id, Saved_Filter.applicant_id == applicant_id)
        .returning(Saved_Filter.is_default)
    )
    if was_default is None:
        raise SavedFilterGone
    if was_default:
        oldest = (
            select(Saved_Filter.id)
            .where(Saved_Filter.applicant_id == applicant_id)
            .order_by(Saved_Filter.created_at, Saved_Filter.id)
            .limit(1)
            .scalar_subquery()
        )
        await session.execute(
            update(Saved_Filter).where(Saved_Filter.id == oldest).values(is_default=True)
        )


async def name_for(session: AsyncSession, values: FilterValues) -> str:
    """What onboarding's first saved filter is called: its first role's name,
    else its first typed role, else "My Filters"."""
    if values.role:
        named = await session.scalar(select(Job_Role.name).where(Job_Role.slug == values.role[0]))
        if named:
            return named[:60].strip()
    if values.custom_role:
        return values.custom_role[0][:60].strip()
    return FALLBACK_NAME


async def save_default_values(
    session: AsyncSession, applicant_id: uuid.UUID, values: FilterValues
) -> None:
    """Onboarding's save (PUT /applicants/{id}/preferences): these picks
    become the default saved filter's, which is made, named by name_for,
    when the student has none. Then onboarding is marked complete, in the
    same transaction: they land together or not at all."""
    await lock_student(session, applicant_id)
    found = await session.scalar(
        select(Saved_Filter.id).where(
            Saved_Filter.applicant_id == applicant_id, Saved_Filter.is_default.is_(True)
        )
    )
    if found is None:
        await create_saved_filter(
            session, applicant_id, await _free_name(session, applicant_id, await name_for(session, values)),
            values, make_default=True,
        )
    else:
        await change_saved_filter(session, applicant_id, found, values=values)
    # Stamped once: a later save keeps the first date.
    await session.execute(
        update(Applicant_Profile)
        .where(
            Applicant_Profile.id == applicant_id,
            Applicant_Profile.onboarding_completed_at.is_(None),
        )
        .values(onboarding_completed_at=datetime.datetime.now(datetime.UTC))
    )
    await session.commit()


async def _free_name(session: AsyncSession, applicant_id: uuid.UUID, name: str) -> str:
    """`name`, or "name 2", "name 3"... when the student already has it."""
    taken = {
        n.lower() for n in (await session.scalars(
            select(Saved_Filter.name).where(Saved_Filter.applicant_id == applicant_id)
        )).all()
    }
    candidate, n = name, 2
    while candidate.lower() in taken:
        suffix = f" {n}"
        candidate = name[: 60 - len(suffix)].rstrip() + suffix
        n += 1
    return candidate


async def job_filters(db: AsyncSession, values: FilterValues) -> JobFilters:
    """A saved filter as GET /jobs' filters, as routers/jobs.py read_filters
    reads the same picks from a query: Home's Top Matches narrow by the
    default one (queries/jobs/home.py)."""
    return JobFilters(
        places=values.location,
        work_styles=values.work_style,
        roles=values.role,
        custom_roles=tuple(tuple(raw_words(typed)) for typed in values.custom_role),
        levels=values.experience,
        job_types=values.job_type,
        min_yearly_pay=(
            float(values.min_pay) * YEARLY[dto.salary_period(values.pay_per)]
            if values.min_pay is not None
            else None
        ),
        max_yearly_pay=(
            float(values.max_pay) * YEARLY[dto.salary_period(values.pay_per)]
            if values.max_pay is not None
            else None
        ),
        start_terms=(await terms_in(db, values.start_term)) if values.start_term else None,
        visa=values.visa,
    )


def narrows(values: FilterValues) -> bool:
    """Whether a saved filter keeps fewer jobs than every job: any pick."""
    return any((
        values.location, values.work_style, values.role, values.custom_role,
        values.experience, values.job_type, values.min_pay is not None,
        values.max_pay is not None, values.start_term, values.visa,
    ))
