"""Offer repository (DB access only)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.offers.models import Offer


class OfferRepository:
    """Data-access layer for offers."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, offer: Offer) -> Offer:
        """Persist a new offer."""
        self.db.add(offer)
        self.db.flush()
        return offer

    def get_by_id(self, offer_id: str) -> Offer | None:
        """Fetch an offer by ID."""
        return self.db.get(Offer, offer_id)

    def list_for_merchant(self, merchant_id: str) -> list[Offer]:
        """List offers for a merchant newest first."""
        stmt = (
            select(Offer).where(Offer.merchant_id == merchant_id).order_by(Offer.created_at.desc())
        )
        return list(self.db.execute(stmt).scalars().all())
