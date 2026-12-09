from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class CategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    parent_id: int | None
    slug: str
    name_en: str
    name_bn: str
    icon_key: str | None


class CategoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slug: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60, pattern=r"^[a-z0-9-]+$")]
    name_en: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    name_bn: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    parent_id: Annotated[int, Field(gt=0, le=2_147_483_647)] | None = None
    icon_key: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)] | None = None
