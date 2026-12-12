"""SQLAlchemy models — 7 tables per the audited schema (docs/DECISION_LOG.md #14).

Design notes:
- Natural keys from the kit (policy_no, garage_id, claim_id) — the API contract
  uses claim_id as identity.
- No CHECK constraints on claim_type / part_type: unknown hidden-claim values
  must not crash filing; the engine handles fallbacks gracefully.
- Money is integer rupees. Timestamps are IST, stored as given (no tz suffix).
"""
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Policy(Base):
    __tablename__ = "policies"

    policy_no: Mapped[str] = mapped_column(String, primary_key=True)
    holder_first_name: Mapped[str] = mapped_column(String, nullable=False)
    city: Mapped[str] = mapped_column(String, nullable=False)
    vehicle_make_model: Mapped[str] = mapped_column(String, nullable=False)
    vehicle_reg_no: Mapped[str] = mapped_column(String, nullable=False, index=True)
    first_registration_date: Mapped[date] = mapped_column(Date, nullable=False)
    idv_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    zero_dep_addon: Mapped[bool] = mapped_column(Boolean, nullable=False)
    ncb_percent: Mapped[int] = mapped_column(Integer, nullable=False)
    base_od_premium_inr: Mapped[int] = mapped_column(Integer, nullable=False)

    claims: Mapped[list["Claim"]] = relationship(back_populates="policy")


class Garage(Base):
    __tablename__ = "garages"

    garage_id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    city: Mapped[str] = mapped_column(String, nullable=False, index=True)
    network: Mapped[bool] = mapped_column(Boolean, nullable=False)


class Claim(Base):
    __tablename__ = "claims"

    claim_id: Mapped[str] = mapped_column(String, primary_key=True)
    policy_no: Mapped[str] = mapped_column(ForeignKey("policies.policy_no"), nullable=False, index=True)
    garage_id: Mapped[str] = mapped_column(ForeignKey("garages.garage_id"), nullable=False)
    claim_type: Mapped[str] = mapped_column(String, nullable=False, index=True)
    incident_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    reported_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    declarations_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")

    status: Mapped[str] = mapped_column(String, nullable=False, index=True)
    status_updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    reminders_sent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_reminder_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    flags_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    estimated_payable_inr: Mapped[int | None] = mapped_column(Integer, nullable=True)
    approved_amount_inr: Mapped[int | None] = mapped_column(Integer, nullable=True)
    engine_trace_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    policy: Mapped[Policy] = relationship(back_populates="claims")
    garage: Mapped[Garage] = relationship()
    documents: Mapped[list["ClaimDocument"]] = relationship(back_populates="claim", cascade="all, delete-orphan")
    estimate_lines: Mapped[list["ClaimEstimateLine"]] = relationship(back_populates="claim", cascade="all, delete-orphan")
    notifications: Mapped[list["Notification"]] = relationship(back_populates="claim", cascade="all, delete-orphan")
    status_history: Mapped[list["ClaimStatusHistory"]] = relationship(back_populates="claim", cascade="all, delete-orphan")


class ClaimDocument(Base):
    __tablename__ = "claim_documents"
    __table_args__ = (
        Index("ix_claim_documents_claim_id", "claim_id"),
        UniqueConstraint("claim_id", "doc_type", name="uq_claim_doc_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.claim_id"), nullable=False)
    doc_type: Mapped[str] = mapped_column(String, nullable=False)
    file_path: Mapped[str | None] = mapped_column(String, nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    claim: Mapped[Claim] = relationship(back_populates="documents")


class ClaimEstimateLine(Base):
    __tablename__ = "claim_estimate_lines"
    __table_args__ = (Index("ix_claim_estimate_lines_claim_id", "claim_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.claim_id"), nullable=False)
    item: Mapped[str] = mapped_column(String, nullable=False)
    part_type: Mapped[str] = mapped_column(String, nullable=False)
    amount_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    # Display-only per-line value for the ops UI. The payout is computed from
    # unrounded sums and rounded once at the end (decision 14).
    depreciated_inr: Mapped[int | None] = mapped_column(Integer, nullable=True)

    claim: Mapped[Claim] = relationship(back_populates="estimate_lines")


class Notification(Base):
    """The outbox (B4). Rows are appended, never updated."""
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_claim_id", "claim_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.claim_id"), nullable=False)
    recipient: Mapped[str] = mapped_column(String, nullable=False)  # customer | ops_lead
    template: Mapped[str] = mapped_column(String, nullable=False)
    payload_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    claim: Mapped[Claim] = relationship(back_populates="notifications")


class ClaimStatusHistory(Base):
    """Audit trail for engine decisions and ops actions."""
    __tablename__ = "claim_status_history"
    __table_args__ = (Index("ix_claim_status_history_claim_id", "claim_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.claim_id"), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String, nullable=True)
    to_status: Mapped[str] = mapped_column(String, nullable=False)
    actor: Mapped[str] = mapped_column(String, nullable=False)  # ENGINE | OPS | SYSTEM
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    claim: Mapped[Claim] = relationship(back_populates="status_history")
