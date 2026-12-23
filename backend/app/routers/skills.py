"""
The skills catalog for the entry editor (KAN-894): the names a project's
Tools field offers as the student types. Read-only and the same for every
student; `data/skills.txt` read through `services/skill_catalog.py`. A tool
the student types that the catalog lacks is still saved as typed:
`bank_entries.tools` is never checked against it.

GET /skills/catalog -> {"skills": [name, ...]}
    Signed in (any account). Each catalog line's first name, in the file's
    order. Cacheable for a day in the browser (private: it needs a token);
    the list changes only with a deploy.
"""

from fastapi import APIRouter, Depends, Response

from app.deps import get_current_account
from app.schemas.auth import AuthenticatedAccount
from app.schemas.skills import SkillCatalog
from app.services import skill_catalog

router = APIRouter(tags=["skills"])

# A day: the file changes only with a deploy, and a stale list only offers
# one name fewer, since a typed tool is saved as typed anyway.
CACHE = "private, max-age=86400"


@router.get("/skills/catalog", response_model=SkillCatalog)
async def read_catalog(
    response: Response,
    _account: AuthenticatedAccount = Depends(get_current_account),
) -> SkillCatalog:
    """Every skill name the catalog holds."""
    response.headers["Cache-Control"] = CACHE
    return SkillCatalog(skills=list(skill_catalog.names()))
