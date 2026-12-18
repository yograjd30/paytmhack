"""Flexible sales-linked repayment engine service."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.deps import AuthenticatedActor, enforce_tenant_access
from app.core.errors import AppError
from app.core.money import Paise, bps_of, to_paise
from app.modules.ledger.schemas import AccountKind, EntryDirection, PostingLine
from app.modules.ledger.service import get_or_create_account, post_transaction
from app.modules.loans.models import Loan
from app.modules.loans.repository import LoanRepository
from app.modules.loans.schemas import LoanState
from app.modules.loans.service import validate_and_transition
from app.modules.repayment.models import Repayment
from app.modules.repayment.repository import RepaymentRepository
from app.modules.repayment.schemas import RepaymentOut


def compute_daily_interest_paise(outstanding_principal_paise: int, apr_bps: int) -> int:
    """Compute one day's fixed-APR interest on outstanding principal in integer paise."""
    if outstanding_principal_paise <= 0 or apr_bps <= 0:
        return 0
    raw = Decimal(outstanding_principal_paise) * Decimal(apr_bps) / (Decimal(10_000) * Decimal(365))
    return int(raw.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def calculate_daily_due(
    *,
    settlement_paise: Paise,
    repay_pct_bps: int,
    daily_cap_paise: Paise,
    pause_threshold_paise: Paise,
    outstanding_total_paise: Paise,
    extension_days_used: int,
    max_extension_days: int,
) -> tuple[Paise, bool, bool]:
    """Compute (due_paise, is_paused, extension_exhausted) deterministically.

    Matches architecture.md section 7:
    - due = min(repay_pct * settlement, daily_cap, outstanding)
    - If settlement < pause_threshold and extension budget remains: due = 0 (PAUSED)
    """
    if outstanding_total_paise <= 0:
        return to_paise(0), False, False

    if pause_threshold_paise > 0 and settlement_paise < pause_threshold_paise:
        if extension_days_used < max_extension_days:
            return to_paise(0), True, False
        # Extension bound reached: fall back to capped collection and flag callback
        raw_due = bps_of(settlement_paise, repay_pct_bps) if repay_pct_bps > 0 else daily_cap_paise
        due = min(int(raw_due), int(daily_cap_paise), int(outstanding_total_paise))
        return to_paise(due), False, True

    raw_due = bps_of(settlement_paise, repay_pct_bps) if repay_pct_bps > 0 else daily_cap_paise
    due = min(int(raw_due), int(daily_cap_paise), int(outstanding_total_paise))
    return to_paise(due), False, False


def process_daily_repayment(
    db: Session,
    *,
    loan: Loan,
    repayment_date: date,
    settlement_paise: Paise,
    idempotency_key: str,
    actor_id: str,
    actor_role: str,
) -> RepaymentOut:
    """Process one settlement day for an active loan in a single atomic transaction."""
    rep_repo = RepaymentRepository(db)
    existing = rep_repo.get_by_loan_and_date(loan.id, repayment_date)
    if existing is not None:
        return RepaymentOut.model_validate(existing)

    current_state = LoanState(loan.state)
    if current_state not in (LoanState.REPAYING, LoanState.PAUSED):
        raise AppError(
            code="INVALID_STATE_TRANSITION",
            message=f"Loan in state {current_state.value} cannot process repayments.",
            status_code=409,
        )

    daily_interest = compute_daily_interest_paise(loan.outstanding_principal_paise, loan.apr_bps)
    loan.accrued_interest_paise += daily_interest
    total_outstanding = to_paise(loan.outstanding_principal_paise + loan.accrued_interest_paise)

    max_ext = max(0, loan.max_tenor_days - loan.base_tenor_days)
    due, is_paused, ext_exhausted = calculate_daily_due(
        settlement_paise=settlement_paise,
        repay_pct_bps=loan.repay_pct_bps,
        daily_cap_paise=to_paise(loan.daily_cap_paise),
        pause_threshold_paise=to_paise(loan.pause_threshold_paise),
        outstanding_total_paise=total_outstanding,
        extension_days_used=loan.extension_days_used,
        max_extension_days=max_ext,
    )

    if ext_exhausted:
        loan.callback_required = True

    ledger_txn_id: str | None = None
    collected = 0
    if is_paused:
        loan.extension_days_used += 1
        if current_state == LoanState.REPAYING:
            validate_and_transition(
                db,
                loan=loan,
                target_state=LoanState.PAUSED,
                actor_id=actor_id,
                actor_role=actor_role,
                topic="repayment.loan.paused",
                payload={
                    "date": repayment_date.isoformat(),
                    "settlement_paise": int(settlement_paise),
                },
            )
        status_str = "PAUSED"
    else:
        if current_state == LoanState.PAUSED:
            validate_and_transition(
                db,
                loan=loan,
                target_state=LoanState.REPAYING,
                actor_id=actor_id,
                actor_role=actor_role,
                topic="repayment.loan.resumed",
                payload={"date": repayment_date.isoformat()},
            )

        collected = int(due)
        if collected > 0:
            interest_paid = min(collected, loan.accrued_interest_paise)
            principal_paid = collected - interest_paid
            loan.accrued_interest_paise -= interest_paid
            loan.outstanding_principal_paise -= principal_paid

            merchant_acct = get_or_create_account(
                db, owner_type="merchant", owner_id=loan.merchant_id, kind=AccountKind.MERCHANT
            )
            lender_acct = get_or_create_account(
                db, owner_type="lender", owner_id="lender-mock-nbfc-01", kind=AccountKind.LENDER
            )
            fee_acct = get_or_create_account(
                db, owner_type="platform", owner_id="platform", kind=AccountKind.FEE
            )

            postings = [
                PostingLine(
                    account_id=merchant_acct.id,
                    direction=EntryDirection.DEBIT,
                    amount_paise=to_paise(collected),
                )
            ]
            if principal_paid > 0:
                postings.append(
                    PostingLine(
                        account_id=lender_acct.id,
                        direction=EntryDirection.CREDIT,
                        amount_paise=to_paise(principal_paid),
                    )
                )
            if interest_paid > 0:
                postings.append(
                    PostingLine(
                        account_id=fee_acct.id,
                        direction=EntryDirection.CREDIT,
                        amount_paise=to_paise(interest_paid),
                    )
                )

            txn = post_transaction(
                db,
                idempotency_key=f"repay:{loan.id}:{repayment_date.isoformat()}:{idempotency_key}",
                event_type="LOAN_REPAYMENT",
                reference_id=loan.id,
                postings=postings,
            )
            ledger_txn_id = txn.txn_id

        if loan.outstanding_principal_paise + loan.accrued_interest_paise == 0:
            validate_and_transition(
                db,
                loan=loan,
                target_state=LoanState.CLOSED,
                actor_id=actor_id,
                actor_role=actor_role,
                topic="loans.loan.closed",
            )
        status_str = "COLLECTED" if collected > 0 else "ZERO_DUE"

    repayment = Repayment(
        id=str(uuid4()),
        loan_id=loan.id,
        repayment_date=repayment_date,
        settlement_paise=int(settlement_paise),
        due_paise=int(due),
        collected_paise=collected,
        interest_accrued_paise=daily_interest,
        status=status_str,
        ledger_txn_id=ledger_txn_id,
    )
    rep_repo.create(repayment)
    db.commit()
    return RepaymentOut.model_validate(repayment)


def list_loan_repayments(
    db: Session,
    *,
    actor: AuthenticatedActor,
    loan_id: str,
) -> list[RepaymentOut]:
    """List repayments for a loan with IDOR check."""
    loan_repo = LoanRepository(db)
    loan = loan_repo.get_by_id(loan_id)
    if loan is None:
        raise AppError(code="NOT_FOUND", message="Loan not found.", status_code=404)
    enforce_tenant_access(actor, loan.merchant_id)

    rep_repo = RepaymentRepository(db)
    return [RepaymentOut.model_validate(r) for r in rep_repo.list_for_loan(loan_id)]
