"""Loan and Outbox ORM models."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


class OutboxEvent(Base):
    """Transactional outbox event written atomically with domain state changes."""

    __tablename__ = "outbox"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    topic: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )


class Loan(Base):
    """Discrete micro-draw loan with fixed APR and bounded flexible schedule."""

    __tablename__ = "loans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    offer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("offers.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
    lender_loan_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    disbursal_utr: Mapped[str | None] = mapped_column(String(64), nullable=True)
    disbursal_txn_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    principal_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    outstanding_principal_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    accrued_interest_paise: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    apr_bps: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    repay_pct_bps: Mapped[int] = mapped_column(Integer, nullable=False)
    daily_cap_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    pause_threshold_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    base_tenor_days: Mapped[int] = mapped_column(Integer, nullable=False)
    max_tenor_days: Mapped[int] = mapped_column(Integer, nullable=False)
    extension_days_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    callback_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    cooling_off_ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
