"""Offer ORM model."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, BigInteger, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Offer(Base):
    """Pre-approved micro-draw offer with Key Fact Statement (KFS)."""

    __tablename__ = "offers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    decision_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("decisions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    principal_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    apr_bps: Mapped[int] = mapped_column(Integer, nullable=False)
    total_cost_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    cost_per_day_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    base_tenor_days: Mapped[int] = mapped_column(Integer, nullable=False)
    max_tenor_days: Mapped[int] = mapped_column(Integer, nullable=False)
    repay_pct_bps: Mapped[int] = mapped_column(Integer, nullable=False)
    daily_cap_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    pause_threshold_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    kfs_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="OFFERED", nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
