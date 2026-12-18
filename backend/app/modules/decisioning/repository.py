"""Decisioning repository (DB access only)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.decisioning.models import Decision, KillSwitch, ModelRecord


class DecisionRepository:
    """Data-access layer for decisions, models, and kill switch."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def is_kill_switch_active(self, *, segment: str) -> bool:
        """Return True if an approved global or segment kill switch is enabled."""
        stmt = (
            select(KillSwitch)
            .where(
                KillSwitch.scope.in_(["global", segment]),
                KillSwitch.enabled.is_(True),
                KillSwitch.approved_by.is_not(None),
            )
            .limit(1)
        )
        return self.db.execute(stmt).scalar_one_or_none() is not None

    def create_decision(self, decision: Decision) -> Decision:
        """Persist a credit decision."""
        self.db.add(decision)
        self.db.flush()
        return decision

    def get_decision(self, decision_id: str) -> Decision | None:
        """Fetch a decision by ID."""
        return self.db.get(Decision, decision_id)

    def list_models(self) -> list[ModelRecord]:
        """List all registered models."""
        stmt = select(ModelRecord).order_by(ModelRecord.created_at.desc())
        return list(self.db.execute(stmt).scalars().all())

    def upsert_model(self, model: ModelRecord) -> ModelRecord:
        """Register a model version if not already present."""
        stmt = select(ModelRecord).where(ModelRecord.version == model.version)
        existing = self.db.execute(stmt).scalar_one_or_none()
        if existing is not None:
            return existing
        self.db.add(model)
        self.db.flush()
        return model
