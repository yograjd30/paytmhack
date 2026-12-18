"""Ops and lender repository (DB access only)."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.decisioning.models import Decision, KillSwitch, ModelRecord
from app.modules.loans.models import Loan
from app.modules.merchants.models import Merchant


class OpsRepository:
    """Data-access layer for ops portfolio, decisions, kill switch, and models."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def count_merchants(self) -> int:
        """Count registered merchants."""
        return int(self.db.execute(select(func.count(Merchant.id))).scalar_one())

    def list_all_loans(self) -> list[Loan]:
        """List all loans."""
        return list(self.db.execute(select(Loan).order_by(Loan.created_at.desc())).scalars().all())

    def list_recent_decisions(self, limit: int = 50) -> list[Decision]:
        """List recent credit decisions."""
        stmt = select(Decision).order_by(Decision.created_at.desc()).limit(limit)
        return list(self.db.execute(stmt).scalars().all())

    def get_decision(self, decision_id: str) -> Decision | None:
        """Fetch a single decision."""
        return self.db.get(Decision, decision_id)

    def create_kill_switch_request(self, ks: KillSwitch) -> KillSwitch:
        """Persist a kill-switch change request."""
        self.db.add(ks)
        self.db.flush()
        return ks

    def get_kill_switch(self, ks_id: str) -> KillSwitch | None:
        """Fetch a kill-switch record by ID."""
        return self.db.get(KillSwitch, ks_id)

    def list_kill_switches(self) -> list[KillSwitch]:
        """List kill-switch records newest first."""
        stmt = select(KillSwitch).order_by(KillSwitch.updated_at.desc())
        return list(self.db.execute(stmt).scalars().all())

    def list_models(self) -> list[ModelRecord]:
        """List model inventory entries."""
        stmt = select(ModelRecord).order_by(ModelRecord.created_at.desc())
        return list(self.db.execute(stmt).scalars().all())
