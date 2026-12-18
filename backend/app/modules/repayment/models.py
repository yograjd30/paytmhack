"""Repayment ORM model."""

from datetime import UTC, date, datetime

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Repayment(Base):
    """Daily repayment record for a micro-draw loan."""

    __tablename__ = "repayments"
    __table_args__ = (UniqueConstraint("loan_id", "repayment_date", name="uq_repayment_loan_date"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    loan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("loans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    repayment_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    settlement_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    due_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    collected_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    interest_accrued_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    ledger_txn_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
