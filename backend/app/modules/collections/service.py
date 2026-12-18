"""Collections early-warning, repayment holiday, and human callback escalation service."""

from datetime import date, timedelta
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.deps import AuthenticatedActor, enforce_tenant_access
from app.core.errors import AppError
from app.modules.audit.service import record_audit_event
from app.modules.collections.models import RepaymentHoliday
from app.modules.collections.repository import CollectionsRepository
from app.modules.collections.schemas import EarlyWarningResult, RepaymentHolidayOut
from app.modules.loans.repository import LoanRepository
from app.modules.loans.schemas import LoanState
from app.modules.loans.service import validate_and_transition

EARLY_WARNING_RATIO_THRESHOLD = 0.65


def evaluate_early_warning(
    db: Session,
    *,
    loan_id: str,
    actual_sales_paise: list[int],
    forecast_p50_paise: list[int],
    as_of_date: date,
    actor_id: str,
    actor_role: str,
    holiday_days: int = 3,
) -> EarlyWarningResult:
    """Offer a proactive repayment holiday when actual sales track well below forecast."""
    loan_repo = LoanRepository(db)
    loan = loan_repo.get_by_id(loan_id)
    if loan is None:
        raise AppError(code="NOT_FOUND", message="Loan not found.", status_code=404)

    if not actual_sales_paise or not forecast_p50_paise:
        return EarlyWarningResult(
            loan_id=loan_id,
            triggered=False,
            ratio_pct=100,
            reason="NO_COMPARISON_DATA",
        )

    total_actual = sum(actual_sales_paise)
    total_forecast = max(1, sum(forecast_p50_paise))
    ratio = total_actual / float(total_forecast)
    ratio_pct = round(ratio * 100)

    if ratio >= EARLY_WARNING_RATIO_THRESHOLD:
        return EarlyWarningResult(
            loan_id=loan_id,
            triggered=False,
            ratio_pct=ratio_pct,
            reason="SALES_WITHIN_FORECAST_BAND",
        )

    # Escalate to human callback if extension budget is nearly exhausted
    max_ext = max(0, loan.max_tenor_days - loan.base_tenor_days)
    if loan.extension_days_used >= max_ext:
        loan.callback_required = True
        record_audit_event(
            db,
            actor_id=actor_id,
            actor_role=actor_role,
            action="HUMAN_CALLBACK_ESCALATED",
            entity_type="loan",
            entity_id=loan.id,
            payload={"ratio_pct": ratio_pct, "extension_days_used": loan.extension_days_used},
        )
        db.commit()
        return EarlyWarningResult(
            loan_id=loan_id,
            triggered=True,
            ratio_pct=ratio_pct,
            callback_escalated=True,
            reason="EXTENSION_BUDGET_EXHAUSTED_CALLBACK_SCHEDULED",
        )

    col_repo = CollectionsRepository(db)
    existing = col_repo.get_active_or_offered_for_loan(loan_id)
    if existing is not None:
        return EarlyWarningResult(
            loan_id=loan_id,
            triggered=True,
            ratio_pct=ratio_pct,
            holiday_id=existing.id,
            reason=existing.reason,
        )

    holiday = RepaymentHoliday(
        id=str(uuid4()),
        loan_id=loan.id,
        merchant_id=loan.merchant_id,
        start_date=as_of_date + timedelta(days=1),
        end_date=as_of_date + timedelta(days=holiday_days),
        reason="SALES_TRACKING_BELOW_FORECAST",
        status="OFFERED",
    )
    col_repo.create_holiday(holiday)
    record_audit_event(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        action="REPAYMENT_HOLIDAY_OFFERED",
        entity_type="repayment_holiday",
        entity_id=holiday.id,
        payload={"loan_id": loan.id, "ratio_pct": ratio_pct},
    )
    db.commit()
    return EarlyWarningResult(
        loan_id=loan_id,
        triggered=True,
        ratio_pct=ratio_pct,
        holiday_id=holiday.id,
        reason="SALES_TRACKING_BELOW_FORECAST",
    )


def accept_repayment_holiday(
    db: Session,
    *,
    actor: AuthenticatedActor,
    loan_id: str,
) -> RepaymentHolidayOut:
    """Merchant accepts an offered repayment holiday, pausing the loan before delinquency."""
    loan_repo = LoanRepository(db)
    loan = loan_repo.get_by_id(loan_id)
    if loan is None:
        raise AppError(code="NOT_FOUND", message="Loan not found.", status_code=404)
    enforce_tenant_access(actor, loan.merchant_id)

    col_repo = CollectionsRepository(db)
    holiday = col_repo.get_active_or_offered_for_loan(loan_id)
    if holiday is None:
        raise AppError(
            code="NOT_FOUND",
            message="No offered repayment holiday found for this loan.",
            status_code=404,
        )

    if holiday.status != "ACCEPTED":
        holiday.status = "ACCEPTED"
        if LoanState(loan.state) == LoanState.REPAYING:
            validate_and_transition(
                db,
                loan=loan,
                target_state=LoanState.PAUSED,
                actor_id=actor.user_id,
                actor_role=actor.role.value,
                topic="collections.holiday.accepted",
                payload={"holiday_id": holiday.id},
            )
        record_audit_event(
            db,
            actor_id=actor.user_id,
            actor_role=actor.role.value,
            action="REPAYMENT_HOLIDAY_ACCEPTED",
            entity_type="repayment_holiday",
            entity_id=holiday.id,
            payload={"loan_id": loan.id},
        )
        db.commit()

    return RepaymentHolidayOut.model_validate(holiday)
