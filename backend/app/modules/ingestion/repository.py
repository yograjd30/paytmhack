"""Ingestion repository (DB access only)."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.ingestion.models import Settlement


class IngestionRepository:
    """Data-access layer for daily settlements."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_for_merchant(self, merchant_id: str, limit: int = 365) -> list[Settlement]:
        """Return settlements for a merchant ordered by date ascending."""
        stmt = (
            select(Settlement)
            .where(Settlement.merchant_id == merchant_id)
            .order_by(Settlement.settlement_date.asc())
            .limit(limit)
        )
        return list(self.db.execute(stmt).scalars().all())

    def existing_dates(self, merchant_id: str) -> set[date]:
        """Return dates already ingested for a merchant."""
        stmt = select(Settlement.settlement_date).where(Settlement.merchant_id == merchant_id)
        return set(self.db.execute(stmt).scalars().all())

    def add_all(self, rows: list[Settlement]) -> None:
        """Persist new settlement rows."""
        self.db.add_all(rows)
        self.db.flush()
