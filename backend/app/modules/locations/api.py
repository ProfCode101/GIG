from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.locations.models import Area, District
from app.modules.locations.schemas import AreaCreate, AreaRead
from app.modules.users.api import require_admin

router = APIRouter(prefix="/locations", tags=["Locations"])
Database = Annotated[Session, Depends(get_db)]


def _active_areas():
    return (
        select(Area.id, Area.district_id, District.division_id, Area.slug, Area.name_en, Area.name_bn, Area.area_type)
        .join(District, District.id == Area.district_id)
        .where(Area.is_active.is_(True))
    )


@router.get("/areas", response_model=list[AreaRead])
def list_areas(db: Database, district_id: Annotated[int | None, Query(ge=1, le=32767)] = None):
    """List active areas, optionally filtered by district."""
    query = _active_areas().order_by(Area.name_en, Area.id)
    if district_id is not None:
        query = query.where(Area.district_id == district_id)
    return db.execute(query).mappings().all()


@router.get("/areas/{area_id}", response_model=AreaRead)
def get_area(area_id: Annotated[int, Path(gt=0, le=2_147_483_647)], db: Database):
    area = db.execute(_active_areas().where(Area.id == area_id)).mappings().one_or_none()
    if area is None:
        raise HTTPException(404, "Area not found")
    return area


@router.post("/areas", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_admin)])
def create_area(data: AreaCreate, db: Database) -> AreaRead:
    if db.get(District, data.district_id) is None:
        raise HTTPException(422, "Choose an existing district")

    area_id = db.scalar(
        insert(Area)
        .values(**data.model_dump())
        .on_conflict_do_nothing(index_elements=[Area.district_id, Area.slug])
        .returning(Area.id)
    )
    if area_id is None:
        raise HTTPException(409, "An area with that slug already exists in this district")

    area = db.execute(_active_areas().where(Area.id == area_id)).mappings().one()
    result = AreaRead.model_validate(area)
    db.commit()
    return result
