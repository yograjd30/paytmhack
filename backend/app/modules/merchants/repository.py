"""Merchant repository (DB access only)."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.merchants.models import Merchant


class MerchantRepository:
    """Data-access layer for merchants."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, merchant_id: str) -> Merchant | None:
        """Fetch merchant by ID."""
        return self.db.get(Merchant, merchant_id)

    def get_by_user_id(self, user_id: str) -> Merchant | None:
        """Fetch merchant by owning user ID."""
        stmt = select(Merchant).where(Merchant.user_id == user_id)
        return self.db.execute(stmt).scalar_one_or_none()

    def create(self, merchant: Merchant) -> Merchant:
        """Persist a new merchant."""
        self.db.add(merchant)
        self.db.flush()
        return merchant

    def mark_erased(self, merchant: Merchant, anonymized_name_enc: str) -> None:
        """Anonymize PII and set erasure timestamp."""
        merchant.name_enc = anonymized_name_enc
        merchant.erased_at = datetime.now(UTC)
        self.db.flush()
