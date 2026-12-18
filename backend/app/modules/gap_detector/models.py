"""Gap event ORM model."""

from datetime import UTC, date, datetime

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


class GapEvent(Base):
    """Detected cash-flow shortfall within a 14-day forecast window."""

    __tablename__ = "gap_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    forecast_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("forecasts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shortfall_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    window_start: Mapped[date] = mapped_column(Date, nullable=False)
    window_end: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
