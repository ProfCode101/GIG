"""schema.sql §4: divisions → districts → areas (reference data)."""

from __future__ import annotations

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Identity, Integer, SmallInteger, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Division(Base):
    __tablename__ = "divisions"

    # Plain SMALLINT key supplied by seed data: no identity/serial.
    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    slug: Mapped[str] = mapped_column(String(40), unique=True)
    name_en: Mapped[str] = mapped_column(String(60))
    name_bn: Mapped[str] = mapped_column(String(60))
    sort_order: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))


class District(Base):
    __tablename__ = "districts"
    __table_args__ = (
        UniqueConstraint("division_id", "slug"),
        UniqueConstraint("id", "division_id"),
    )

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    division_id: Mapped[int] = mapped_column(SmallInteger, ForeignKey("divisions.id"))
    slug: Mapped[str] = mapped_column(String(40))
    name_en: Mapped[str] = mapped_column(String(60))
    name_bn: Mapped[str] = mapped_column(String(60))

    division: Mapped[Division] = relationship(foreign_keys=[division_id])


class Area(Base):
    __tablename__ = "areas"
    __table_args__ = (
        CheckConstraint("area_type IN ('upazila','thana')"),
        UniqueConstraint("district_id", "slug"),
        UniqueConstraint("id", "district_id"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(always=True), primary_key=True)
    district_id: Mapped[int] = mapped_column(SmallInteger, ForeignKey("districts.id"))
    slug: Mapped[str] = mapped_column(String(60))
    name_en: Mapped[str] = mapped_column(String(80))
    name_bn: Mapped[str] = mapped_column(String(80))
    area_type: Mapped[str] = mapped_column(String(10))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))

    district: Mapped[District] = relationship(foreign_keys=[district_id])
