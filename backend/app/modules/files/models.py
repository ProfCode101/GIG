"""schema.sql §2: uploaded files (shared by avatars, portfolio, jobs, deliveries, chat, reports, disputes)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Index, LargeBinary, String, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.users.models import User


class File(Base):
    __tablename__ = "files"
    __table_args__ = (
        CheckConstraint(
            "purpose IN ('avatar','portfolio','job_attachment','delivery','chat','report','dispute_evidence')"
        ),
        CheckConstraint(
            "mime_type IN ("
            "'image/jpeg','image/png','image/webp','application/pdf',"
            "'application/vnd.openxmlformats-officedocument.wordprocessingml.document',"
            "'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',"
            "'application/zip','text/plain')"
        ),
        CheckConstraint("size_bytes > 0 AND size_bytes <= 26214400"),
        Index("files_by_owner", "owner_user_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    owner_user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    purpose: Mapped[str] = mapped_column(String(20))
    storage_key: Mapped[str] = mapped_column(String(512), unique=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[bytes | None] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    owner: Mapped[User] = relationship(foreign_keys=[owner_user_id])
