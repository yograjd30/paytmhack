"""Audit log repository (DB access only)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog


class AuditRepository:
    """Data-access layer for hash-chained audit entries."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_latest(self) -> AuditLog | None:
        """Fetch the most recent audit entry by sequence number."""
        stmt = select(AuditLog).order_by(AuditLog.seq.desc()).limit(1)
        return self.db.execute(stmt).scalar_one_or_none()

    def list_all_ordered(self) -> list[AuditLog]:
        """Return all audit entries in ascending sequence order."""
        stmt = select(AuditLog).order_by(AuditLog.seq.asc())
        return list(self.db.execute(stmt).scalars().all())

    def list_recent(self, limit: int = 100) -> list[AuditLog]:
        """Return recent audit entries in descending sequence order."""
        stmt = select(AuditLog).order_by(AuditLog.seq.desc()).limit(limit)
        return list(self.db.execute(stmt).scalars().all())

    def create(self, entry: AuditLog) -> AuditLog:
        """Insert a new audit entry and flush without committing."""
        self.db.add(entry)
        self.db.flush()
        return entry
