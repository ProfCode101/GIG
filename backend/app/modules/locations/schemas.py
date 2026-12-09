from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class AreaRead(BaseModel):
    id: int
    district_id: int
    division_id: int
    slug: str
    name_en: str
    name_bn: str
    area_type: Literal["upazila", "thana"]


class AreaCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    district_id: Annotated[int, Field(gt=0, le=32767)]
    slug: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60, pattern=r"^[a-z0-9-]+$")]
    name_en: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    name_bn: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    area_type: Literal["upazila", "thana"]
