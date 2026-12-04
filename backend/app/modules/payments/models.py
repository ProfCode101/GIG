"""schema.sql §11: double-entry ledger, escrow, payments, refunds, payouts, receipts."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    LargeBinary,
    SmallInteger,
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
    from app.modules.disputes.models import Dispute
    from app.modules.jobs.models import Job
    from app.modules.profiles.models import ClientProfile, GigWorkerProfile
    from app.modules.users.models import User


class LedgerAccount(Base):
    __tablename__ = "ledger_accounts"
    __table_args__ = (
        CheckConstraint(
            "type IN ('aggregator_clearing','gateway_charges_absorbed','platform_revenue',"
            "'client_funds','client_refund_payable','job_escrow',"
            "'worker_pending','worker_payable','payout_in_transit')"
        ),
        CheckConstraint("allow_negative OR balance_poisha >= 0", name="ledger_accounts_check"),
        CheckConstraint("allow_negative = (type IN ('aggregator_clearing','gateway_charges_absorbed'))", name="ledger_accounts_check1"),
        CheckConstraint("type <> 'job_escrow' OR (job_id IS NOT NULL AND owner_user_id IS NULL)", name="ledger_accounts_check2"),
        CheckConstraint(
            "type NOT IN ('client_funds','client_refund_payable','worker_pending','worker_payable','payout_in_transit')"
            " OR (owner_user_id IS NOT NULL AND job_id IS NULL)", name="ledger_accounts_check3"
        ),
        CheckConstraint(
            "type NOT IN ('aggregator_clearing','gateway_charges_absorbed','platform_revenue')"
            " OR (owner_user_id IS NULL AND job_id IS NULL)", name="ledger_accounts_check4"
        ),
        Index(
            "ledger_accounts_system",
            "type",
            unique=True,
            postgresql_where=text("owner_user_id IS NULL AND job_id IS NULL"),
        ),
        Index(
            "ledger_accounts_user",
            "type",
            "owner_user_id",
            unique=True,
            postgresql_where=text("owner_user_id IS NOT NULL"),
        ),
        Index("ledger_accounts_job", "job_id", unique=True, postgresql_where=text("type = 'job_escrow'")),
        Index("ledger_accounts_by_owner", "owner_user_id", postgresql_where=text("owner_user_id IS NOT NULL")),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    type: Mapped[str] = mapped_column(String(28))
    owner_user_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    job_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("jobs.id"))
    balance_poisha: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    allow_negative: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    owner: Mapped[User | None] = relationship(foreign_keys=[owner_user_id])
    job: Mapped[Job | None] = relationship(foreign_keys=[job_id])


class Escrow(Base):
    __tablename__ = "escrows"
    __table_args__ = (
        CheckConstraint("status IN ('pending_funding','held','frozen','released','refunded','voided')"),
        CheckConstraint("budget_poisha > 0"),
        CheckConstraint("commission_rate_bps BETWEEN 0 AND 10000"),
        CheckConstraint("auto_release_after_seconds > 0"),
        CheckConstraint("payout_hold_seconds >= 0"),
        CheckConstraint("agreed_price_poisha > 0"),
        CheckConstraint("agreed_price_poisha IS NULL OR agreed_price_poisha <= budget_poisha", name="escrows_check"),
        CheckConstraint(
            "held_poisha = deposited_poisha - refunded_poisha - commission_poisha - released_to_worker_poisha", name="escrows_check1"
        ),
        CheckConstraint(
            "LEAST(held_poisha, deposited_poisha, refunded_poisha, commission_poisha, released_to_worker_poisha) >= 0", name="escrows_check2"
        ),
        CheckConstraint("deposited_poisha IN (0, budget_poisha)", name="escrows_check3"),
        CheckConstraint("status NOT IN ('pending_funding','voided') OR deposited_poisha = 0", name="escrows_check4"),
        CheckConstraint("status NOT IN ('held','frozen') OR held_poisha > 0", name="escrows_check5"),
        CheckConstraint(
            "status NOT IN ('released','refunded','voided') OR (held_poisha = 0 AND settled_at IS NOT NULL)", name="escrows_check6"
        ),
        CheckConstraint(
            "status <> 'refunded' OR (commission_poisha = 0 AND released_to_worker_poisha = 0"
            " AND refunded_poisha = deposited_poisha)", name="escrows_check7"
        ),
        CheckConstraint(
            "status <> 'released' OR (agreed_price_poisha IS NOT NULL"
            " AND commission_poisha + released_to_worker_poisha = agreed_price_poisha"
            " AND refunded_poisha = budget_poisha - agreed_price_poisha)", name="escrows_check8"
        ),
        CheckConstraint("(status = 'released') = (earnings_available_at IS NOT NULL)", name="escrows_check9"),
        CheckConstraint("earnings_cleared_at IS NULL OR status = 'released'", name="escrows_check10"),
        CheckConstraint("status <> 'frozen' OR frozen_at IS NOT NULL", name="escrows_check11"),
        Index(
            "escrows_clearing_due",
            "earnings_available_at",
            postgresql_where=text("status = 'released' AND earnings_cleared_at IS NULL"),
        ),
        Index("escrows_by_client", "client_user_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    job_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("jobs.id"), unique=True)
    client_user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("client_profiles.user_id"))
    ledger_account_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("ledger_accounts.id"), unique=True)
    status: Mapped[str] = mapped_column(String(16), server_default=text("'pending_funding'"))
    budget_poisha: Mapped[int] = mapped_column(BigInteger)
    commission_rate_bps: Mapped[int] = mapped_column(Integer)
    auto_release_after_seconds: Mapped[int] = mapped_column(Integer)
    payout_hold_seconds: Mapped[int] = mapped_column(Integer)
    agreed_price_poisha: Mapped[int | None] = mapped_column(BigInteger)
    deposited_poisha: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    refunded_poisha: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    commission_poisha: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    released_to_worker_poisha: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    held_poisha: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    funded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    frozen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    earnings_available_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    earnings_cleared_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    job: Mapped[Job] = relationship(foreign_keys=[job_id])
    client: Mapped[ClientProfile] = relationship(foreign_keys=[client_user_id])
    ledger_account: Mapped[LedgerAccount] = relationship(foreign_keys=[ledger_account_id])


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("escrow_amount_poisha > 0"),
        CheckConstraint("gateway_charge_poisha >= 0"),
        CheckConstraint("aggregator_reported_fee_poisha >= 0"),
        CheckConstraint("status IN ('pending','succeeded','failed','expired','cancelled')"),
        CheckConstraint("amount_poisha = escrow_amount_poisha + gateway_charge_poisha", name="payments_check"),
        CheckConstraint("(status = 'succeeded') = (succeeded_at IS NOT NULL)", name="payments_check1"),
        CheckConstraint("status <> 'succeeded' OR aggregator_txn_ref IS NOT NULL", name="payments_check2"),
        Index(
            "payments_one_success_per_escrow",
            "escrow_id",
            unique=True,
            postgresql_where=text("status = 'succeeded'"),
        ),
        Index(
            "payments_one_inflight_per_escrow",
            "escrow_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
        Index("payments_by_job", "job_id"),
        Index("payments_by_client", "client_user_id", text("created_at DESC")),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    idempotency_key: Mapped[str] = mapped_column(String(80), unique=True)
    client_user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    job_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("jobs.id"))
    escrow_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("escrows.id"))
    escrow_amount_poisha: Mapped[int] = mapped_column(BigInteger)
    gateway_charge_poisha: Mapped[int] = mapped_column(BigInteger)
    amount_poisha: Mapped[int] = mapped_column(BigInteger)
    aggregator_reported_fee_poisha: Mapped[int | None] = mapped_column(BigInteger)
    instrument: Mapped[str | None] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(10), server_default=text("'pending'"))
    aggregator_session_id: Mapped[str | None] = mapped_column(String(128), unique=True)
    aggregator_txn_ref: Mapped[str | None] = mapped_column(String(128), unique=True)
    instrument_txn_ref: Mapped[str | None] = mapped_column(String(128))
    payer_masked: Mapped[str | None] = mapped_column(String(32))
    failure_code: Mapped[str | None] = mapped_column(String(60))
    failure_message: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    succeeded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    client: Mapped[User] = relationship(foreign_keys=[client_user_id])
    job: Mapped[Job] = relationship(foreign_keys=[job_id])
    escrow: Mapped[Escrow] = relationship(foreign_keys=[escrow_id])


class PaymentEvent(Base):
    __tablename__ = "payment_events"
    __table_args__ = (
        Index("payment_events_by_payment", "payment_id", postgresql_where=text("payment_id IS NOT NULL")),
        Index("payment_events_by_refund", "refund_id", postgresql_where=text("refund_id  IS NOT NULL")),
        Index("payment_events_by_payout", "payout_id", postgresql_where=text("payout_id  IS NOT NULL")),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    aggregator_event_id: Mapped[str] = mapped_column(String(128), unique=True)
    payment_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("payments.id"))
    refund_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("refunds.id", name="payment_events_refund_fk", use_alter=True)
    )
    payout_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("payouts.id", name="payment_events_payout_fk", use_alter=True)
    )
    event_type: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    signature_valid: Mapped[bool] = mapped_column(Boolean)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    processing_error: Mapped[str | None] = mapped_column(Text)

    payment: Mapped[Payment | None] = relationship(foreign_keys=[payment_id])
    refund: Mapped[Refund | None] = relationship(foreign_keys=[refund_id])
    payout: Mapped[Payout | None] = relationship(foreign_keys=[payout_id])


class LedgerTransaction(Base):
    __tablename__ = "ledger_transactions"
    __table_args__ = (
        CheckConstraint(
            "type IN ('DEPOSIT','GATEWAY_CHARGE','HOLD','PARTIAL_REFUND','FULL_REFUND','UNALLOCATED_REFUND',"
            "'COMMISSION','WORKER_RELEASE','EARNINGS_CLEARED','REFUND_SENT',"
            "'PAYOUT_RESERVE','PAYOUT_SENT','PAYOUT_RETURNED','AGGREGATOR_FEE_ABSORBED','REVERSAL')"
        ),
        CheckConstraint("actor IN ('client','worker','admin','system')"),
        CheckConstraint("(type = 'REVERSAL') = (reverses_transaction_id IS NOT NULL)", name="ledger_transactions_check"),
        CheckConstraint("type <> 'REVERSAL' OR char_length(btrim(note)) > 0", name="ledger_transactions_check1"),
        Index("ledger_transactions_by_job", "job_id", "created_at"),
        Index("ledger_transactions_by_escrow", "escrow_id", postgresql_where=text("escrow_id  IS NOT NULL")),
        Index("ledger_transactions_by_payment", "payment_id", postgresql_where=text("payment_id IS NOT NULL")),
        Index("ledger_transactions_by_refund", "refund_id", postgresql_where=text("refund_id  IS NOT NULL")),
        Index("ledger_transactions_by_payout", "payout_id", postgresql_where=text("payout_id  IS NOT NULL")),
        Index("ledger_transactions_by_dispute", "dispute_id", postgresql_where=text("dispute_id IS NOT NULL")),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    type: Mapped[str] = mapped_column(String(28))
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True)
    job_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("jobs.id"))
    escrow_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("escrows.id"))
    payment_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("payments.id"))
    refund_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("refunds.id", name="ledger_tx_refund_fk", use_alter=True)
    )
    payout_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("payouts.id", name="ledger_tx_payout_fk", use_alter=True)
    )
    dispute_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("disputes.id", name="ledger_tx_dispute_fk", use_alter=True)
    )
    reverses_transaction_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("ledger_transactions.id"), unique=True
    )
    actor: Mapped[str] = mapped_column(String(8))
    actor_user_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    job: Mapped[Job | None] = relationship(foreign_keys=[job_id])
    escrow: Mapped[Escrow | None] = relationship(foreign_keys=[escrow_id])
    payment: Mapped[Payment | None] = relationship(foreign_keys=[payment_id])
    refund: Mapped[Refund | None] = relationship(foreign_keys=[refund_id])
    payout: Mapped[Payout | None] = relationship(foreign_keys=[payout_id])
    dispute: Mapped[Dispute | None] = relationship(foreign_keys=[dispute_id])
    reverses_transaction: Mapped[LedgerTransaction | None] = relationship(
        remote_side=[id], foreign_keys=[reverses_transaction_id]
    )
    actor_user: Mapped[User | None] = relationship(foreign_keys=[actor_user_id])


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"
    __table_args__ = (
        CheckConstraint("amount_poisha <> 0"),
        UniqueConstraint("transaction_id", "account_id"),
        Index("ledger_entries_by_account", "account_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    transaction_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("ledger_transactions.id"))
    account_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("ledger_accounts.id"))
    amount_poisha: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    transaction: Mapped[LedgerTransaction] = relationship(foreign_keys=[transaction_id])
    account: Mapped[LedgerAccount] = relationship(foreign_keys=[account_id])


class Refund(Base):
    __tablename__ = "refunds"
    __table_args__ = (
        CheckConstraint("amount_poisha > 0"),
        CheckConstraint(
            "reason IN ('client_cancelled','hire_window_expired','worker_no_show','dispute_resolved',"
            "'admin_cancelled','lower_bid_difference','unallocated_payment')"
        ),
        CheckConstraint(
            "status IN ('pending','processing','succeeded','failed_retryable','failed','manual_review')"
        ),
        CheckConstraint("gateway_charge_poisha >= 0"),
        CheckConstraint("(status = 'succeeded') = (settle_txn_id IS NOT NULL AND completed_at IS NOT NULL)", name="refunds_check"),
        Index("refunds_due", "next_retry_at", postgresql_where=text("status IN ('pending','failed_retryable')")),
        Index("refunds_by_job", "job_id"),
        Index("refunds_by_client", "client_user_id", text("created_at DESC")),
        Index("refunds_by_payment", "original_payment_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True)
    client_user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    job_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("jobs.id"))
    escrow_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("escrows.id"))
    original_payment_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("payments.id"))
    ledger_transaction_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("ledger_transactions.id"))
    amount_poisha: Mapped[int] = mapped_column(BigInteger)
    reason: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(16), server_default=text("'pending'"))
    aggregator_refund_ref: Mapped[str | None] = mapped_column(String(128), unique=True)
    gateway_charge_poisha: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    settle_txn_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("ledger_transactions.id"))
    attempt_count: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failure_code: Mapped[str | None] = mapped_column(String(60))
    failure_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    client: Mapped[User] = relationship(foreign_keys=[client_user_id])
    job: Mapped[Job | None] = relationship(foreign_keys=[job_id])
    escrow: Mapped[Escrow | None] = relationship(foreign_keys=[escrow_id])
    original_payment: Mapped[Payment] = relationship(foreign_keys=[original_payment_id])
    ledger_transaction: Mapped[LedgerTransaction] = relationship(foreign_keys=[ledger_transaction_id])
    # The settling transaction points back here (refund_id / payout_id). Flush it first, then set
    # settle_txn together with status in one UPDATE (a CHECK ties them), as schema.sql does.
    settle_txn: Mapped[LedgerTransaction | None] = relationship(foreign_keys=[settle_txn_id])


class PayoutAccount(Base):
    __tablename__ = "payout_accounts"
    __table_args__ = (
        CheckConstraint("destination_type IN ('bkash','nagad','rocket','bank_account')"),
        CheckConstraint("status IN ('active','disabled')"),
        CheckConstraint("(destination_type = 'bank_account') = (bank_routing_code IS NOT NULL)", name="payout_accounts_check"),
        Index(
            "payout_accounts_one_default",
            "worker_user_id",
            unique=True,
            postgresql_where=text("is_default AND status = 'active'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    worker_user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("gig_worker_profiles.user_id"))
    destination_type: Mapped[str] = mapped_column(String(16))
    destination_encrypted: Mapped[bytes] = mapped_column(LargeBinary)
    destination_masked: Mapped[str] = mapped_column(String(32))
    account_holder_name: Mapped[str] = mapped_column(String(100))
    bank_routing_code: Mapped[str | None] = mapped_column(String(20))
    is_default: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    status: Mapped[str] = mapped_column(String(10), server_default=text("'active'"))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    usable_after: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    worker: Mapped[GigWorkerProfile] = relationship(foreign_keys=[worker_user_id])


class Payout(Base):
    __tablename__ = "payouts"
    __table_args__ = (
        CheckConstraint("amount_poisha > 0"),
        CheckConstraint("gateway_charge_poisha >= 0"),
        CheckConstraint(
            "status IN ('requested','processing','succeeded','failed_retryable','failed','cancelled')"
        ),
        CheckConstraint("(status IN ('succeeded','failed','cancelled')) = (settle_txn_id IS NOT NULL)", name="payouts_check"),
        Index("payouts_by_worker", "worker_user_id", text("requested_at DESC")),
        Index("payouts_due", "next_retry_at", postgresql_where=text("status IN ('requested','failed_retryable')")),
        Index("payouts_by_account", "payout_account_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    idempotency_key: Mapped[str] = mapped_column(String(80), unique=True)
    worker_user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("gig_worker_profiles.user_id"))
    payout_account_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("payout_accounts.id"))
    destination_type: Mapped[str] = mapped_column(String(16))
    destination_masked: Mapped[str] = mapped_column(String(32))
    amount_poisha: Mapped[int] = mapped_column(BigInteger)
    gateway_charge_poisha: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    status: Mapped[str] = mapped_column(String(16), server_default=text("'requested'"))
    reserve_txn_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("ledger_transactions.id"))
    settle_txn_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("ledger_transactions.id"))
    aggregator_payout_ref: Mapped[str | None] = mapped_column(String(128), unique=True)
    attempt_count: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failure_code: Mapped[str | None] = mapped_column(String(60))
    failure_message: Mapped[str | None] = mapped_column(Text)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    worker: Mapped[GigWorkerProfile] = relationship(foreign_keys=[worker_user_id])
    payout_account: Mapped[PayoutAccount] = relationship(foreign_keys=[payout_account_id])
    reserve_txn: Mapped[LedgerTransaction] = relationship(foreign_keys=[reserve_txn_id])
    # The settling transaction points back here (refund_id / payout_id). Flush it first, then set
    # settle_txn together with status in one UPDATE (a CHECK ties them), as schema.sql does.
    settle_txn: Mapped[LedgerTransaction | None] = relationship(foreign_keys=[settle_txn_id])


class Receipt(Base):
    __tablename__ = "receipts"
    __table_args__ = (
        CheckConstraint("kind IN ('client_payment','worker_release','client_refund')"),
        CheckConstraint("gross_poisha >= 0"),
        CheckConstraint("commission_poisha >= 0"),
        CheckConstraint("gateway_charge_poisha >= 0"),
        CheckConstraint("net_poisha >= 0"),
        Index("receipts_by_user", "user_id", text("issued_at DESC")),
        Index("receipts_by_job", "job_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
    receipt_no: Mapped[int] = mapped_column(BigInteger, Identity(always=True), unique=True)
    kind: Mapped[str] = mapped_column(String(16))
    user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    job_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("jobs.id"))
    payment_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("payments.id"))
    refund_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("refunds.id"))
    ledger_transaction_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("ledger_transactions.id"))
    gross_poisha: Mapped[int] = mapped_column(BigInteger)
    commission_poisha: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    gateway_charge_poisha: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    net_poisha: Mapped[int] = mapped_column(BigInteger)
    commission_rate_bps: Mapped[int | None] = mapped_column(Integer)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    user: Mapped[User] = relationship(foreign_keys=[user_id])
    job: Mapped[Job | None] = relationship(foreign_keys=[job_id])
    payment: Mapped[Payment | None] = relationship(foreign_keys=[payment_id])
    refund: Mapped[Refund | None] = relationship(foreign_keys=[refund_id])
    ledger_transaction: Mapped[LedgerTransaction | None] = relationship(foreign_keys=[ledger_transaction_id])
