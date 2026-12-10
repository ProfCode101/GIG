"""schema.sql §7: identity verification (NID / passport documents, selfies, review)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.users.models import User


class IdentityFile(Base):
    __tablename__ = "identity_files"
    __table_args__ = (
        CheckConstraint("kind IN ('document_front','document_back','passport_page','selfie','liveness_frame')"),
        CheckConstraint("mime_type IN ('image/jpeg','image/png','image/webp')"),
        CheckConstraint("size_bytes > 0 AND size_bytes <= 5242880"),
        CheckConstraint("exif_stripped"),
        CheckConstraint("(purged_at IS NULL) = (storage_key_encrypted IS NOT NULL)", name="identity_files_check"),
        Index("identity_files_by_user", "user_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(16))
    storage_key_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    content_sha256: Mapped[bytes | None] = mapped_column(LargeBinary)
    mime_type: Mapped[str] = mapped_column(String(10))
    size_bytes: Mapped[int] = mapped_column(Integer)
    exif_stripped: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    purged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(foreign_keys=[user_id])


class IdentityVerification(Base):
    __tablename__ = "identity_verifications"
    __table_args__ = (
        CheckConstraint("document_type IN ('nid','passport')"),
        CheckConstraint("liveness_result IN ('not_run','passed','failed')"),
        CheckConstraint("face_match_status IN ('queued','done','error')"),
        CheckConstraint("face_match_score BETWEEN 0 AND 1"),
        CheckConstraint("face_match_threshold BETWEEN 0 AND 1"),
        CheckConstraint("face_match_result IN ('match','no_match','no_face')"),
        CheckConstraint("status IN ('pending','verified','rejected')"),
        CheckConstraint(
            "rejection_reason_code IN "
            "('blurry_document','face_mismatch','document_expired','name_mismatch','suspected_fraud','other')"
        ),
        CheckConstraint("(document_type = 'nid') = (back_file_id IS NOT NULL)", name="identity_verifications_check"),
        CheckConstraint("(status = 'pending') = (reviewed_at IS NULL AND reviewed_by IS NULL)", name="identity_verifications_check1"),
        CheckConstraint("(status = 'rejected') = (rejection_reason_code IS NOT NULL)", name="identity_verifications_check2"),
        CheckConstraint("rejection_reason_code IS DISTINCT FROM 'other' OR char_length(btrim(rejection_note)) > 0", name="identity_verifications_check3"),
        CheckConstraint("reviewed_by IS NULL OR reviewed_by <> user_id", name="identity_verifications_check4"),
        CheckConstraint("status = 'pending' OR retention_until IS NOT NULL", name="identity_verifications_check5"),
        Index("identity_one_pending", "user_id", unique=True, postgresql_where=text("status = 'pending'")),
        Index("identity_by_user", "user_id", "created_at"),
        Index("identity_doc_hmac", "document_number_hmac", postgresql_where=text("status = 'verified'")),
        Index(
            "identity_queue",
            text("(flag_no_face OR flag_duplicate_of_user_id IS NOT NULL) DESC"),
            "created_at",
            postgresql_where=text("status = 'pending'"),
        ),
        Index(
            "identity_purge_due",
            "retention_until",
            postgresql_where=text("files_purged_at IS NULL AND status <> 'pending'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    document_type: Mapped[str] = mapped_column(String(8))
    document_number_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    document_number_hmac: Mapped[bytes] = mapped_column(LargeBinary)
    front_file_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("identity_files.id"))
    back_file_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("identity_files.id"))
    selfie_file_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("identity_files.id"))
    liveness_result: Mapped[str] = mapped_column(String(8), server_default=text("'not_run'"))
    face_match_status: Mapped[str] = mapped_column(String(8), server_default=text("'queued'"))
    face_match_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    face_match_threshold: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    face_match_result: Mapped[str | None] = mapped_column(String(10))
    face_match_provider: Mapped[str | None] = mapped_column(String(40))
    document_face_found: Mapped[bool | None] = mapped_column(Boolean)
    selfie_face_found: Mapped[bool | None] = mapped_column(Boolean)
    flag_no_face: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    flag_duplicate_of_user_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(10), server_default=text("'pending'"))
    rejection_reason_code: Mapped[str | None] = mapped_column(String(20))
    rejection_note: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retention_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    files_purged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    user: Mapped[User] = relationship(foreign_keys=[user_id])
    front_file: Mapped[IdentityFile] = relationship(foreign_keys=[front_file_id])
    back_file: Mapped[IdentityFile | None] = relationship(foreign_keys=[back_file_id])
    selfie_file: Mapped[IdentityFile] = relationship(foreign_keys=[selfie_file_id])
    flag_duplicate_of_user: Mapped[User | None] = relationship(foreign_keys=[flag_duplicate_of_user_id])
    reviewer: Mapped[User | None] = relationship(foreign_keys=[reviewed_by])


class ConfirmedNid(Base):
    """Latest user-confirmed NID fields, encrypted together at rest."""

    __tablename__ = "confirmed_nids"

    user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    submission_id: Mapped[UUID] = mapped_column(Uuid)
    details_encrypted: Mapped[bytes] = mapped_column(LargeBinary)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
