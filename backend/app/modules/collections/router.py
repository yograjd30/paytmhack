"""Collections HTTP router."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import AuthenticatedActor, Permission, require_permission
from app.core.idempotency import require_idempotency_key
from app.modules.collections.schemas import RepaymentHolidayOut
from app.modules.collections.service import accept_repayment_holiday

router = APIRouter(prefix="/api/v1/loans", tags=["collections"])


@router.post("/{loan_id}/holiday/accept", response_model=RepaymentHolidayOut)
def accept_loan_holiday(
    loan_id: str,
    _idempotency_key: str = Depends(require_idempotency_key),
    actor: AuthenticatedActor = Depends(require_permission(Permission.MERCHANT_READ_OWN)),
    db: Session = Depends(get_db),
) -> RepaymentHolidayOut:
    """Accept a proactive repayment holiday before delinquency."""
    return accept_repayment_holiday(db, actor=actor, loan_id=loan_id)
