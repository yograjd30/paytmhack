"""Loan and Outbox repository (DB access only)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.loans.models import Loan, OutboxEvent


class LoanRepository:
    """Data-access layer for loans and outbox events."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, loan: Loan) -> Loan:
        """Persist a loan."""
        self.db.add(loan)
        self.db.flush()
        return loan

    def get_by_id(self, loan_id: str) -> Loan | None:
        """Fetch loan by ID."""
        return self.db.get(Loan, loan_id)

    def get_by_offer_id(self, offer_id: str) -> Loan | None:
        """Fetch loan by offer ID."""
        stmt = select(Loan).where(Loan.offer_id == offer_id)
        return self.db.execute(stmt).scalar_one_or_none()

    def list_for_merchant(self, merchant_id: str) -> list[Loan]:
        """List loans for a merchant newest first."""
        stmt = select(Loan).where(Loan.merchant_id == merchant_id).order_by(Loan.created_at.desc())
        return list(self.db.execute(stmt).scalars().all())

    def add_outbox(self, event: OutboxEvent) -> OutboxEvent:
        """Persist an outbox event in the same DB transaction."""
        self.db.add(event)
        self.db.flush()
        return event
