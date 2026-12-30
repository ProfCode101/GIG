"""schema.sql §12: per-job conversations, append-only messages, moderation hides, read markers.

    conversations       one per hired task: its client and its worker
    messages            every message; never updated or deleted (append-only)
    message_hides       an admin's decision to hide a message (the text stays, as evidence)
    conversation_reads  how far each person has read
    chat_tickets        one-time passes for opening the WebSocket (see service.ticket)
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.files.models import File
    from app.modules.jobs.models import Job
    from app.modules.users.models import User


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (
        UniqueConstraint("id", "job_id"),
        ForeignKeyConstraint(["job_id", "client_user_id"], ["jobs.id", "jobs.client_user_id"]),
        ForeignKeyConstraint(["job_id", "worker_user_id"], ["jobs.id", "jobs.hired_worker_user_id"]),
        CheckConstraint("client_user_id <> worker_user_id", name="conversations_check"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    job_id: Mapped[UUID] = mapped_column(Uuid, unique=True)
    client_user_id: Mapped[UUID] = mapped_column(Uuid)
    worker_user_id: Mapped[UUID] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    # Both composite FKs point at jobs and share job_id, so these are read-only; set the columns directly.
    job_via_client: Mapped[Job] = relationship(
        primaryjoin="and_(Conversation.job_id == Job.id, Conversation.client_user_id == Job.client_user_id)",
        foreign_keys="[Conversation.job_id, Conversation.client_user_id]",
        viewonly=True,
    )
    job_via_worker: Mapped[Job] = relationship(
        primaryjoin=(
            "and_(Conversation.job_id == Job.id, Conversation.worker_user_id == Job.hired_worker_user_id)"
        ),
        foreign_keys="[Conversation.job_id, Conversation.worker_user_id]",
        viewonly=True,
    )


class Message(Base):
    """One chat message: text from a person, a file, or a system event (no sender)."""

    __tablename__ = "messages"
    __table_args__ = (
        CheckConstraint("kind IN ('text','file','system')"),
        CheckConstraint("char_length(body) <= 5000"),
        ForeignKeyConstraint(["conversation_id", "job_id"], ["conversations.id", "conversations.job_id"]),
        CheckConstraint(
            "kind <> 'text'   OR (body IS NOT NULL AND char_length(btrim(body)) > 0"
            " AND file_id IS NULL AND sender_user_id IS NOT NULL)", name="messages_check"
        ),
        CheckConstraint("kind <> 'file'   OR (file_id IS NOT NULL AND sender_user_id IS NOT NULL)", name="messages_check1"),
        CheckConstraint(
            "kind <> 'system' OR (sender_user_id IS NULL AND system_event IS NOT NULL AND file_id IS NULL)", name="messages_check2"
        ),
        Index("messages_by_conversation", "conversation_id", "seq"),
        Index("messages_by_job", "job_id", "seq"),
        Index(
            "messages_by_sender",
            "sender_user_id",
            "created_at",
            postgresql_where=text("sender_user_id IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    # A number the database gives each message in order. The chat uses it to fetch "everything after N".
    seq: Mapped[int] = mapped_column(BigInteger, Identity(always=True), unique=True)
    conversation_id: Mapped[UUID] = mapped_column(Uuid)
    job_id: Mapped[UUID] = mapped_column(Uuid)
    kind: Mapped[str] = mapped_column(String(8))
    sender_user_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    body: Mapped[str | None] = mapped_column(Text)
    file_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("files.id"), unique=True)
    system_event: Mapped[str | None] = mapped_column(String(40))
    system_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    # Assigning a Conversation fills conversation_id and job_id.
    conversation: Mapped[Conversation] = relationship(foreign_keys="[Message.conversation_id, Message.job_id]")
    sender: Mapped[User | None] = relationship(foreign_keys=[sender_user_id])
    file: Mapped[File | None] = relationship(foreign_keys=[file_id])


class MessageHide(Base):
    """A hidden message: the members then see "[Message hidden]"."""

    __tablename__ = "message_hides"
    __table_args__ = (CheckConstraint("char_length(btrim(reason)) > 0"),)

    message_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("messages.id"), primary_key=True)
    hidden_by: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    reason: Mapped[str] = mapped_column(Text)
    hidden_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    message: Mapped[Message] = relationship(foreign_keys=[message_id])
    hider: Mapped[User] = relationship(foreign_keys=[hidden_by])


class ConversationRead(Base):
    __tablename__ = "conversation_reads"

    conversation_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("conversations.id"), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id"), primary_key=True)
    last_read_seq: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    last_read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    conversation: Mapped[Conversation] = relationship(foreign_keys=[conversation_id])
    user: Mapped[User] = relationship(foreign_keys=[user_id])


class ChatTicket(Base):
    """A one-time pass for the WebSocket. Only the hash is stored; it is deleted when used."""

    __tablename__ = 'chat_tickets'
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey('users.id'))
    job_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey('jobs.id'))
    issued_at: Mapped[int] = mapped_column(BigInteger)
    auth_expires_at: Mapped[int] = mapped_column(BigInteger)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
