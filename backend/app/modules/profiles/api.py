from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.dependencies import CurrentUser
from app.modules.profiles import service
from app.modules.profiles.schemas import DivisionOut, ProfileOut, ProfileUpdate, SkillOut, SkillsUpdate

router = APIRouter(tags=["Profile"])
Database = Annotated[Session, Depends(get_db)]


@router.get("/profile/me", response_model=ProfileOut)
def get_my_profile(user: CurrentUser, db: Database):
    return service.get_profile(db, user)


@router.patch("/profile/me", response_model=ProfileOut)
def update_my_profile(data: ProfileUpdate, user: CurrentUser, db: Database):
    """Change name, area and (workers) bio. Fields left out are not changed."""
    return service.update_profile(db, user, data)


@router.put("/profile/me/skills", response_model=ProfileOut)
def replace_my_skills(data: SkillsUpdate, user: CurrentUser, db: Database):
    """Workers only: the full list of skills to keep."""
    return service.update_skills(db, user, data.skill_ids)


@router.get("/catalog/skills", response_model=list[SkillOut])
def list_skills(db: Database):
    return service.list_skills(db)


@router.get("/locations/divisions", response_model=list[DivisionOut])
def list_divisions(db: Database):
    return service.list_divisions(db)
