"""The skills catalog's answer (routers/skills.py, KAN-894)."""

from pydantic import BaseModel


class SkillCatalog(BaseModel):
    skills: list[str]
