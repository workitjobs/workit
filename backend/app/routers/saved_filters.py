"""A seeker's saved filters (KAN-1104): named sets of the Jobs page's filters,
up to five, one of them the default.

    GET /applicants/{applicant_id}/saved-filters
        Every saved filter, oldest first: [{id, name, is_default, filters,
        updated_at}]. `filters` holds GET /jobs' query names
        (schemas/saved_filters.py FilterValues).

    POST /applicants/{applicant_id}/saved-filters
        Save as New: {name, filters, make_default?}. 201 with the new saved
        filter. The first one is the default. 409 at five, or when the name
        is taken (ignoring case).

    PATCH /applicants/{applicant_id}/saved-filters/{filter_id}
        Rename ({name}), Update ({filters}) or Make Default
        ({is_default: true}); fields left out keep their values. 200 with
        the saved filter. 404 when it isn't the student's, 409 when the name
        is taken.

    DELETE /applicants/{applicant_id}/saved-filters/{filter_id}
        204. When it was the default, the oldest one left becomes the
        default. 404 when it isn't the student's.

The older routes stay, for the callers that read one set (KAN-231):

    GET /applicants/{applicant_id}/preferences
        The default saved filter's picks (FilterValues), or empty ones when
        the student has none. The extension reads its visa pick
        (autofiller_extension/src/background/api.js), and WorkIt Auto Apply's
        Find Jobs opens with it (apply-agent/src/apply/app_window.py).

    PUT /applicants/{applicant_id}/preferences
        Onboarding's save: the body becomes the default saved filter's picks
        (made, named after its first role, when the student has none), and
        onboarding is marked complete. Saving is what finishing onboarding
        means.

Every write 422s on a role slug job_roles lacks or a place code the location
tables lack, naming them. Roles are rows in saved_filter_roles and places rows
in saved_filter_places, for their foreign keys.
"""

import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.deps import assert_applicant_owns, get_current_account
from app.queries.saved_filters import (
    SavedFilterGone,
    change_saved_filter,
    count_saved,
    create_saved_filter,
    delete_saved_filter,
    fetch_default,
    fetch_saved_filter,
    list_saved_filters,
    lock_student,
    save_default_values,
    unknown_codes,
)
from app.schemas.auth import AuthenticatedAccount
from app.schemas.saved_filters import (
    MAX_SAVED_FILTERS,
    FilterValues,
    NewSavedFilter,
    SavedFilter,
    SavedFilterChange,
)

logger = logging.getLogger(__name__)

router = APIRouter()

_LIST = "/applicants/{applicant_id}/saved-filters"
_ONE = "/applicants/{applicant_id}/saved-filters/{filter_id}"
_PREFERENCES = "/applicants/{applicant_id}/preferences"

_GONE = "That saved filter isn't there any more."


async def _check_codes(session: AsyncSession, values: FilterValues | None) -> None:
    if values is None:
        return
    unknown = await unknown_codes(session, values.role, values.location)
    if unknown:
        raise HTTPException(422, f"Unknown role or place: {', '.join(unknown)}")


def _name_taken(name: str) -> HTTPException:
    return HTTPException(409, f"You already have a saved filter named “{name}”.")


@router.get(_LIST, response_model=list[SavedFilter])
async def get_saved_filters(
    applicant_id: uuid.UUID,
    account: AuthenticatedAccount = Depends(get_current_account),
    session: AsyncSession = Depends(get_session),
) -> list[SavedFilter]:
    assert_applicant_owns(account, applicant_id)
    return await list_saved_filters(session, applicant_id)


@router.post(_LIST, response_model=SavedFilter, status_code=201)
async def post_saved_filter(
    applicant_id: uuid.UUID,
    body: NewSavedFilter,
    account: AuthenticatedAccount = Depends(get_current_account),
    session: AsyncSession = Depends(get_session),
) -> SavedFilter:
    assert_applicant_owns(account, applicant_id)
    await _check_codes(session, body.filters)
    try:
        await lock_student(session, applicant_id)
        if await count_saved(session, applicant_id) >= MAX_SAVED_FILTERS:
            await session.rollback()
            raise HTTPException(
                409,
                f"You can keep {MAX_SAVED_FILTERS} saved filters. Delete one to save another.",
            )
        filter_id = await create_saved_filter(
            session, applicant_id, body.name, body.filters, make_default=body.make_default
        )
        # Read while the student is locked: after the commit another tab can delete it.
        saved = await fetch_saved_filter(session, applicant_id, filter_id)
        await session.commit()
    except HTTPException:
        raise
    except IntegrityError:
        # The name index: the student has a filter by that name already.
        await session.rollback()
        raise _name_taken(body.name)
    except Exception:
        await session.rollback()
        logger.exception("Saving a filter failed", extra={"applicant_id": str(applicant_id)})
        raise HTTPException(500, "Failed to save the filter")
    return saved


@router.patch(_ONE, response_model=SavedFilter)
async def patch_saved_filter(
    applicant_id: uuid.UUID,
    filter_id: uuid.UUID,
    body: SavedFilterChange,
    account: AuthenticatedAccount = Depends(get_current_account),
    session: AsyncSession = Depends(get_session),
) -> SavedFilter:
    assert_applicant_owns(account, applicant_id)
    await _check_codes(session, body.filters)
    try:
        await lock_student(session, applicant_id)
        await change_saved_filter(
            session,
            applicant_id,
            filter_id,
            name=body.name,
            values=body.filters,
            make_default=bool(body.is_default),
        )
        # Before the commit, as in post_saved_filter.
        saved = await fetch_saved_filter(session, applicant_id, filter_id)
        await session.commit()
    except SavedFilterGone:
        await session.rollback()
        raise HTTPException(404, _GONE)
    except IntegrityError:
        await session.rollback()
        raise _name_taken(body.name or "")
    except Exception:
        await session.rollback()
        logger.exception("Changing a saved filter failed", extra={"applicant_id": str(applicant_id)})
        raise HTTPException(500, "Failed to change the filter")
    return saved


@router.delete(_ONE, status_code=204)
async def remove_saved_filter(
    applicant_id: uuid.UUID,
    filter_id: uuid.UUID,
    account: AuthenticatedAccount = Depends(get_current_account),
    session: AsyncSession = Depends(get_session),
) -> Response:
    assert_applicant_owns(account, applicant_id)
    try:
        await lock_student(session, applicant_id)
        await delete_saved_filter(session, applicant_id, filter_id)
        await session.commit()
    except SavedFilterGone:
        await session.rollback()
        raise HTTPException(404, _GONE)
    except Exception:
        await session.rollback()
        logger.exception("Deleting a saved filter failed", extra={"applicant_id": str(applicant_id)})
        raise HTTPException(500, "Failed to delete the filter")
    return Response(status_code=204)


@router.get(_PREFERENCES, response_model=FilterValues)
async def get_preferences(
    applicant_id: uuid.UUID,
    account: AuthenticatedAccount = Depends(get_current_account),
    session: AsyncSession = Depends(get_session),
) -> FilterValues:
    assert_applicant_owns(account, applicant_id)
    found = await fetch_default(session, applicant_id)
    return found.filters if found else FilterValues()


@router.put(_PREFERENCES, response_model=FilterValues)
async def put_preferences(
    applicant_id: uuid.UUID,
    body: FilterValues,
    account: AuthenticatedAccount = Depends(get_current_account),
    session: AsyncSession = Depends(get_session),
) -> FilterValues:
    assert_applicant_owns(account, applicant_id)
    await _check_codes(session, body)
    try:
        await save_default_values(session, applicant_id, body)
    except IntegrityError:
        # Two saves at once can collide on a key between the delete and the
        # insert; the later one is simply retried.
        await session.rollback()
        raise HTTPException(409, "Your filters changed while saving. Try again.")
    except Exception:
        await session.rollback()
        logger.exception("Saving onboarding's filters failed", extra={"applicant_id": str(applicant_id)})
        raise HTTPException(500, "Failed to save your filters")
    return body
