"""Loan lifecycle state machine service."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session

from app.adapters.lender_mock import book_loan_with_mock_lender
from app.adapters.upi_disbursal_mock import disburse_via_mock_upi
from app.core.deps import AuthenticatedActor, enforce_tenant_access
from app.core.errors import AppError
from app.core.money import to_paise
from app.modules.audit.service import record_audit_event
from app.modules.ledger.schemas import AccountKind, EntryDirection, PostingLine
from app.modules.ledger.service import get_or_create_account, post_transaction
from app.modules.loans.models import Loan, OutboxEvent
from app.modules.loans.repository import LoanRepository
from app.modules.loans.schemas import LoanOut, LoanState
from app.modules.offers.service import COOLING_OFF_HOURS, get_offer_for_actor

ALLOWED_TRANSITIONS: dict[LoanState, frozenset[LoanState]] = {
    LoanState.OFFERED: frozenset({LoanState.ACCEPTED, LoanState.EXPIRED}),
    LoanState.ACCEPTED: frozenset({LoanState.COOLING_OFF}),
    LoanState.COOLING_OFF: frozenset({LoanState.DISBURSED, LoanState.CANCELLED}),
    LoanState.DISBURSED: frozenset({LoanState.REPAYING}),
    LoanState.REPAYING: frozenset({LoanState.PAUSED, LoanState.CLOSED, LoanState.DELINQUENT}),
    LoanState.PAUSED: frozenset({LoanState.REPAYING, LoanState.CLOSED, LoanState.DELINQUENT}),
    LoanState.DELINQUENT: frozenset({LoanState.REPAYING, LoanState.DEFAULTED, LoanState.CLOSED}),
    LoanState.EXPIRED: frozenset(),
    LoanState.CANCELLED: frozenset(),
    LoanState.CLOSED: frozenset(),
    LoanState.DEFAULTED: frozenset(),
}


def validate_and_transition(
    db: Session,
    *,
    loan: Loan,
    target_state: LoanState,
    actor_id: str,
    actor_role: str,
    topic: str,
    payload: dict[str, Any] | None = None,
) -> None:
    """Validate state transition and write audit + outbox in the caller's transaction."""
    current = LoanState(loan.state)
    allowed = ALLOWED_TRANSITIONS.get(current, frozenset())
    if target_state not in allowed:
        raise AppError(
            code="INVALID_STATE_TRANSITION",
            message=f"Cannot transition loan from {current.value} to {target_state.value}.",
            status_code=409,
        )
    loan.state = target_state.value
    repo = LoanRepository(db)
    repo.add_outbox(
        OutboxEvent(
            id=str(uuid4()),
            topic=topic,
            payload={"loan_id": loan.id, "from": current.value, "to": target_state.value}
            | (payload or {}),
        )
    )
    record_audit_event(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        action=f"LOAN_STATE_{target_state.value}",
        entity_type="loan",
        entity_id=loan.id,
        payload={"from": current.value, "to": target_state.value},
    )


def accept_offer_and_create_loan(
    db: Session,
    *,
    actor: AuthenticatedActor,
    offer_id: str,
    idempotency_key: str,
) -> LoanOut:
    """Accept an offer and create a loan in COOLING_OFF state (idempotent)."""
    offer = get_offer_for_actor(db, actor=actor, offer_id=offer_id)
    repo = LoanRepository(db)
    existing_loan = repo.get_by_offer_id(offer.id)
    if existing_loan is not None:
        return LoanOut.model_validate(existing_loan)

    if offer.status != "OFFERED":
        raise AppError(
            code="INVALID_STATE_TRANSITION",
            message=f"Offer is in status {offer.status} and cannot be accepted.",
            status_code=409,
        )

    expires_at = (
        offer.expires_at.replace(tzinfo=UTC)
        if offer.expires_at.tzinfo is None
        else offer.expires_at
    )
    if expires_at <= datetime.now(UTC):
        offer.status = "EXPIRED"
        db.commit()
        raise AppError(
            code="OFFER_EXPIRED",
            message="This offer has expired.",
            status_code=409,
        )

    approval = book_loan_with_mock_lender(
        merchant_id=offer.merchant_id, principal_paise=offer.principal_paise
    )
    offer.status = "ACCEPTED"

    loan = Loan(
        id=str(uuid4()),
        merchant_id=offer.merchant_id,
        offer_id=offer.id,
        lender_loan_ref=approval.lender_loan_ref,
        principal_paise=offer.principal_paise,
        outstanding_principal_paise=offer.principal_paise,
        accrued_interest_paise=0,
        apr_bps=offer.apr_bps,
        state=LoanState.ACCEPTED.value,
        repay_pct_bps=offer.repay_pct_bps,
        daily_cap_paise=offer.daily_cap_paise,
        pause_threshold_paise=offer.pause_threshold_paise,
        base_tenor_days=offer.base_tenor_days,
        max_tenor_days=offer.max_tenor_days,
        extension_days_used=0,
        callback_required=False,
        cooling_off_ends_at=datetime.now(UTC) + timedelta(hours=COOLING_OFF_HOURS),
    )
    repo.create(loan)
    validate_and_transition(
        db,
        loan=loan,
        target_state=LoanState.COOLING_OFF,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        topic="loans.loan.cooling_off_started",
        payload={"idempotency_key": idempotency_key, "lender_ref": approval.lender_loan_ref},
    )
    db.commit()
    return LoanOut.model_validate(loan)


def disburse_loan(
    db: Session,
    *,
    actor: AuthenticatedActor,
    loan_id: str,
    idempotency_key: str,
) -> LoanOut:
    """Disburse a loan via mock UPI, post balanced ledger entries, and enter REPAYING."""
    repo = LoanRepository(db)
    loan = repo.get_by_id(loan_id)
    if loan is None:
        raise AppError(code="NOT_FOUND", message="Loan not found.", status_code=404)
    enforce_tenant_access(actor, loan.merchant_id)

    if loan.disbursal_txn_id is not None and LoanState(loan.state) in (
        LoanState.DISBURSED,
        LoanState.REPAYING,
    ):
        return LoanOut.model_validate(loan)

    receipt = disburse_via_mock_upi(merchant_id=loan.merchant_id, amount_paise=loan.principal_paise)
    lender_acct = get_or_create_account(
        db, owner_type="lender", owner_id="lender-mock-nbfc-01", kind=AccountKind.LENDER
    )
    merchant_acct = get_or_create_account(
        db, owner_type="merchant", owner_id=loan.merchant_id, kind=AccountKind.MERCHANT
    )
    ledger_txn = post_transaction(
        db,
        idempotency_key=f"disbursal:{loan.id}:{idempotency_key}",
        event_type="LOAN_DISBURSAL",
        reference_id=loan.id,
        postings=[
            PostingLine(
                account_id=lender_acct.id,
                direction=EntryDirection.DEBIT,
                amount_paise=to_paise(loan.principal_paise),
            ),
            PostingLine(
                account_id=merchant_acct.id,
                direction=EntryDirection.CREDIT,
                amount_paise=to_paise(loan.principal_paise),
            ),
        ],
    )

    validate_and_transition(
        db,
        loan=loan,
        target_state=LoanState.DISBURSED,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        topic="loans.loan.disbursed",
        payload={"utr": receipt.utr, "txn_id": ledger_txn.txn_id},
    )
    loan.disbursal_utr = receipt.utr
    loan.disbursal_txn_id = ledger_txn.txn_id

    validate_and_transition(
        db,
        loan=loan,
        target_state=LoanState.REPAYING,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        topic="loans.loan.repaying_started",
    )
    db.commit()
    return LoanOut.model_validate(loan)


def cancel_loan_in_cooling_off(
    db: Session,
    *,
    actor: AuthenticatedActor,
    loan_id: str,
    idempotency_key: str,
) -> LoanOut:
    """Cancel a loan during its cooling-off period."""
    repo = LoanRepository(db)
    loan = repo.get_by_id(loan_id)
    if loan is None:
        raise AppError(code="NOT_FOUND", message="Loan not found.", status_code=404)
    enforce_tenant_access(actor, loan.merchant_id)

    if LoanState(loan.state) == LoanState.CANCELLED:
        return LoanOut.model_validate(loan)

    validate_and_transition(
        db,
        loan=loan,
        target_state=LoanState.CANCELLED,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        topic="loans.loan.cancelled",
        payload={"idempotency_key": idempotency_key},
    )
    db.commit()
    return LoanOut.model_validate(loan)


def list_merchant_loans(db: Session, *, actor: AuthenticatedActor) -> list[LoanOut]:
    """List loans for the authenticated merchant."""
    repo = LoanRepository(db)
    return [LoanOut.model_validate(ln) for ln in repo.list_for_merchant(actor.tenant_id)]


def get_loan_for_actor(db: Session, *, actor: AuthenticatedActor, loan_id: str) -> LoanOut:
    """Fetch a loan by ID with IDOR protection."""
    repo = LoanRepository(db)
    loan = repo.get_by_id(loan_id)
    if loan is None:
        raise AppError(code="NOT_FOUND", message="Loan not found.", status_code=404)
    enforce_tenant_access(actor, loan.merchant_id)
    return LoanOut.model_validate(loan)
