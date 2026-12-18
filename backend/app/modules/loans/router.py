"""Loans HTTP router."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import AuthenticatedActor, Permission, require_permission
from app.core.idempotency import require_idempotency_key
from app.modules.loans.schemas import LoanOut
from app.modules.loans.service import (
    cancel_loan_in_cooling_off,
    disburse_loan,
    get_loan_for_actor,
    list_merchant_loans,
)

router = APIRouter(prefix="/api/v1/loans", tags=["loans"])


@router.get("", response_model=list[LoanOut])
def get_loans(
    actor: AuthenticatedActor = Depends(require_permission(Permission.MERCHANT_READ_OWN)),
    db: Session = Depends(get_db),
) -> list[LoanOut]:
    """List loans for the authenticated merchant."""
    return list_merchant_loans(db, actor=actor)


@router.get("/{loan_id}", response_model=LoanOut)
def get_loan(
    loan_id: str,
    actor: AuthenticatedActor = Depends(require_permission(Permission.MERCHANT_READ_OWN)),
    db: Session = Depends(get_db),
) -> LoanOut:
    """Fetch a single loan (IDOR protected)."""
    return get_loan_for_actor(db, actor=actor, loan_id=loan_id)


@router.post("/{loan_id}/disburse", response_model=LoanOut)
def disburse_my_loan(
    loan_id: str,
    idempotency_key: str = Depends(require_idempotency_key),
    actor: AuthenticatedActor = Depends(require_permission(Permission.MERCHANT_READ_OWN)),
    db: Session = Depends(get_db),
) -> LoanOut:
    """Disburse a loan via mock UPI and start repayment."""
    return disburse_loan(db, actor=actor, loan_id=loan_id, idempotency_key=idempotency_key)


@router.post("/{loan_id}/cancel", response_model=LoanOut)
def cancel_my_loan(
    loan_id: str,
    idempotency_key: str = Depends(require_idempotency_key),
    actor: AuthenticatedActor = Depends(require_permission(Permission.MERCHANT_READ_OWN)),
    db: Session = Depends(get_db),
) -> LoanOut:
    """Cancel a loan during cooling-off."""
    return cancel_loan_in_cooling_off(
        db, actor=actor, loan_id=loan_id, idempotency_key=idempotency_key
    )
