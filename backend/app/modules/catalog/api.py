from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.catalog.models import Category
from app.modules.catalog.schemas import CategoryCreate, CategoryRead
from app.modules.users.api import require_admin

router = APIRouter(prefix="/catalog", tags=["Catalog"])
Database = Annotated[Session, Depends(get_db)]


def _active_categories():
    return select(Category).where(Category.is_active.is_(True))


@router.get("/categories", response_model=list[CategoryRead])
def list_categories(db: Database):
    """List active job categories, including their parent IDs."""
    return db.scalars(
        _active_categories().order_by(Category.parent_id.asc().nulls_first(), Category.sort_order, Category.id)
    ).all()


@router.get("/categories/{category_id}", response_model=CategoryRead)
def get_category(category_id: Annotated[int, Path(gt=0, le=2_147_483_647)], db: Database):
    category = db.scalar(_active_categories().where(Category.id == category_id))
    if category is None:
        raise HTTPException(404, "Category not found")
    return category


@router.post("/categories", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_admin)])
def create_category(data: CategoryCreate, db: Database) -> CategoryRead:
    if data.parent_id is not None:
        parent = db.scalar(_active_categories().where(Category.id == data.parent_id))
        if parent is None:
            raise HTTPException(422, "Choose an active parent category")

    category = db.scalar(
        insert(Category)
        .values(**data.model_dump())
        .on_conflict_do_nothing(index_elements=[Category.slug])
        .returning(Category)
    )
    if category is None:
        raise HTTPException(409, "A category with that slug already exists")

    result = CategoryRead.model_validate(category)
    db.commit()
    return result
