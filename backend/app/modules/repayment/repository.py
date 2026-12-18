"""Repayment repository (DB access only)."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.repayment.models import Repayment


class RepaymentRepository:
    """Data-access layer for daily repayments."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_loan_and_date(self, loan_id: str, repayment_date: date) -> Repayment | None:
        """Fetch repayment record for a loan and date."""
        stmt = select(Repayment).where(
            Repayment.loan_id == loan_id,
            Repayment.repayment_date == repayment_date,
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def list_for_loan(self, loan_id: str) -> list[Repayment]:
        """List repayments for a loan in chronological order."""
        stmt = (
            select(Repayment)
            .where(Repayment.loan_id == loan_id)
            .order_by(Repayment.repayment_date.asc())
        )
        return list(self.db.execute(stmt).scalars().all())

    def create(self, repayment: Repayment) -> Repayment:
        """Persist a repayment record."""
        self.db.add(repayment)
        self.db.flush()
        return repayment
