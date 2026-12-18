"""Consent repository (DB access only)."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.consent.models import Consent


class ConsentRepository:
    """Data-access layer for consent records."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_for_merchant(self, merchant_id: str) -> list[Consent]:
        """List all consent records (active and historical) for a merchant."""
        stmt = (
            select(Consent)
            .where(Consent.merchant_id == merchant_id)
            .order_by(Consent.granted_at.desc())
        )
        return list(self.db.execute(stmt).scalars().all())

    def get_by_id(self, consent_id: str) -> Consent | None:
        """Fetch a consent record by ID."""
        return self.db.get(Consent, consent_id)

    def find_active(self, *, merchant_id: str, purpose: str, scope: str) -> Consent | None:
        """Find an active, non-expired, non-revoked consent for purpose and scope."""
        now = datetime.now(UTC)
        stmt = (
            select(Consent)
            .where(
                Consent.merchant_id == merchant_id,
                Consent.purpose == purpose,
                Consent.scope == scope,
                Consent.revoked_at.is_(None),
                Consent.expires_at > now,
            )
            .order_by(Consent.granted_at.desc())
            .limit(1)
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def create(self, consent: Consent) -> Consent:
        """Persist a new consent record."""
        self.db.add(consent)
        self.db.flush()
        return consent
