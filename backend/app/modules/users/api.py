from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.users import service
from app.modules.users.schemas import UserCreate, UserRead, UserUpdate

router = APIRouter(prefix="/users", tags=["Users"])
Database = Annotated[Session, Depends(get_db)]


testvar= "test"

@router.post("", status_code=status.HTTP_201_CREATED)
def create_user(data: UserCreate, db: Database) -> UserRead:
    return service.create_user(db, data)


@router.get("", response_model=list[UserRead])
def list_users(
    db: Database,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return service.list_users(db, limit=limit, offset=offset)


@router.get("/{user_id}", response_model=UserRead)
def get_user(user_id: UUID, db: Database):
    return service.get_user(db, user_id)


@router.patch("/{user_id}")
def update_user(user_id: UUID, data: UserUpdate, db: Database) -> UserRead:
    return service.update_user(db, user_id, data)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: UUID, db: Database) -> Response:
    service.delete_user(db, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def handle_user_error(_request: Request, exc: Exception) -> JSONResponse:
    codes = {
        service.UserNotFound: status.HTTP_404_NOT_FOUND,
        service.UserConflict: status.HTTP_409_CONFLICT,
        service.InvalidPassword: status.HTTP_422_UNPROCESSABLE_CONTENT,
    }
    return JSONResponse(status_code=codes[type(exc)], content={"detail": str(exc)})
