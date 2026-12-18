"""Audit log HTTP router."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import AuthenticatedActor, Permission, require_permission
from app.modules.audit.schemas import AuditEntryOut, AuditVerifyOut
from app.modules.audit.service import list_recent_audit_entries, verify_audit_chain

router = APIRouter(prefix="/api/v1/audit", tags=["audit"])


@router.get("", response_model=list[AuditEntryOut])
def get_audit_entries(
    limit: int = Query(default=100, ge=1, le=500),
    _actor: AuthenticatedActor = Depends(require_permission(Permission.AUDIT_READ)),
    db: Session = Depends(get_db),
) -> list[AuditEntryOut]:
    """List recent audit log entries (ops, risk, auditor, admin)."""
    return list_recent_audit_entries(db, limit=limit)


@router.get("/verify", response_model=AuditVerifyOut)
def verify_audit(
    _actor: AuthenticatedActor = Depends(require_permission(Permission.AUDIT_VERIFY)),
    db: Session = Depends(get_db),
) -> AuditVerifyOut:
    """Verify hash-chain integrity across all audit entries (auditor, admin)."""
    return verify_audit_chain(db)
