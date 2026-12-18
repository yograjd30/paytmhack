"""Collections repository (DB access only)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.collections.models import RepaymentHoliday


class CollectionsRepository:
    """Data-access layer for repayment holidays."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_holiday(self, holiday: RepaymentHoliday) -> RepaymentHoliday:
        """Persist a repayment holiday."""
        self.db.add(holiday)
        self.db.flush()
        return holiday

    def get_active_or_offered_for_loan(self, loan_id: str) -> RepaymentHoliday | None:
        """Fetch latest offered or accepted holiday for a loan."""
        stmt = (
            select(RepaymentHoliday)
            .where(
                RepaymentHoliday.loan_id == loan_id,
                RepaymentHoliday.status.in_(["OFFERED", "ACCEPTED"]),
            )
            .order_by(RepaymentHoliday.created_at.desc())
            .limit(1)
        )
        return self.db.execute(stmt).scalar_one_or_none()
