"""Repayment HTTP router."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import AuthenticatedActor, Permission, require_permission
from app.modules.repayment.schemas import RepaymentOut
from app.modules.repayment.service import list_loan_repayments

router = APIRouter(prefix="/api/v1/loans", tags=["repayments"])


@router.get("/{loan_id}/repayments", response_model=list[RepaymentOut])
def get_loan_repayments(
    loan_id: str,
    actor: AuthenticatedActor = Depends(require_permission(Permission.MERCHANT_READ_OWN)),
    db: Session = Depends(get_db),
) -> list[RepaymentOut]:
    """List daily repayments for a loan."""
    return list_loan_repayments(db, actor=actor, loan_id=loan_id)
