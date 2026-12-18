"""Double-entry ledger service enforcing balance, immutability, and idempotency invariants."""

from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.money import Paise, to_paise
from app.modules.ledger.models import LedgerAccount, LedgerEntry
from app.modules.ledger.repository import LedgerRepository
from app.modules.ledger.schemas import (
    AccountKind,
    EntryDirection,
    LedgerEntryOut,
    LedgerTransactionOut,
    PostingLine,
    ReconciliationReport,
)


def get_or_create_account(
    db: Session,
    *,
    owner_type: str,
    owner_id: str,
    kind: AccountKind,
) -> LedgerAccount:
    """Fetch or create a ledger account for an owner and kind."""
    repo = LedgerRepository(db)
    existing = repo.get_account_by_owner(owner_type=owner_type, owner_id=owner_id, kind=kind.value)
    if existing is not None:
        return existing
    account = LedgerAccount(
        id=str(uuid4()),
        owner_type=owner_type,
        owner_id=owner_id,
        kind=kind.value,
    )
    return repo.create_account(account)


def get_account_balance(db: Session, *, account_id: str) -> Paise:
    """Return current balance in integer paise (SUM(CREDIT) - SUM(DEBIT))."""
    repo = LedgerRepository(db)
    return to_paise(repo.get_account_balance_paise(account_id))


def post_transaction(
    db: Session,
    *,
    idempotency_key: str,
    event_type: str,
    reference_id: str,
    postings: list[PostingLine],
    reversal_of_txn_id: str | None = None,
) -> LedgerTransactionOut:
    """Post a balanced double-entry transaction atomically with idempotency protection."""
    if not idempotency_key.strip():
        raise AppError(
            code="VALIDATION_FAILED",
            message="Idempotency-Key is required for ledger transactions.",
            status_code=422,
        )
    if len(postings) < 2:
        raise AppError(
            code="UNBALANCED_LEDGER_TXN",
            message="A ledger transaction must have at least two postings.",
            status_code=422,
        )

    repo = LedgerRepository(db)

    # Idempotency check
    existing_entries = repo.get_entries_by_idempotency_key(idempotency_key)
    if existing_entries:
        existing_sig = sorted((e.account_id, e.direction, e.amount_paise) for e in existing_entries)
        new_sig = sorted((p.account_id, p.direction.value, int(p.amount_paise)) for p in postings)
        if existing_sig != new_sig:
            raise AppError(
                code="IDEMPOTENCY_CONFLICT",
                message="Idempotency-Key already used with different postings.",
                status_code=409,
            )
        return LedgerTransactionOut(
            txn_id=existing_entries[0].txn_id,
            idempotency_key=idempotency_key,
            entries=[LedgerEntryOut.model_validate(e) for e in existing_entries],
            idempotent_replay=True,
        )

    debit_sum = sum(int(p.amount_paise) for p in postings if p.direction == EntryDirection.DEBIT)
    credit_sum = sum(int(p.amount_paise) for p in postings if p.direction == EntryDirection.CREDIT)
    if debit_sum != credit_sum or debit_sum <= 0:
        raise AppError(
            code="UNBALANCED_LEDGER_TXN",
            message="Ledger transaction debits must equal credits.",
            status_code=422,
        )

    # Verify accounts exist and non-lender accounts do not go negative
    account_deltas: dict[str, int] = {}
    for p in postings:
        delta = (
            int(p.amount_paise) if p.direction == EntryDirection.CREDIT else -int(p.amount_paise)
        )
        account_deltas[p.account_id] = account_deltas.get(p.account_id, 0) + delta

    for account_id, delta in account_deltas.items():
        account = repo.get_account(account_id)
        if account is None:
            raise AppError(
                code="NOT_FOUND",
                message=f"Ledger account {account_id} not found.",
                status_code=404,
            )
        if account.kind != AccountKind.LENDER.value:
            current_balance = repo.get_account_balance_paise(account_id)
            if current_balance + delta < 0:
                raise AppError(
                    code="INSUFFICIENT_BALANCE",
                    message="Ledger account balance cannot become negative.",
                    status_code=422,
                )

    txn_id = str(uuid4())
    entries = [
        LedgerEntry(
            id=str(uuid4()),
            txn_id=txn_id,
            idempotency_key=idempotency_key,
            account_id=p.account_id,
            direction=p.direction.value,
            amount_paise=int(p.amount_paise),
            event_type=event_type,
            reference_id=reference_id,
            reversal_of_txn_id=reversal_of_txn_id,
        )
        for p in postings
    ]
    repo.add_entries(entries)

    return LedgerTransactionOut(
        txn_id=txn_id,
        idempotency_key=idempotency_key,
        entries=[LedgerEntryOut.model_validate(e) for e in entries],
        idempotent_replay=False,
    )


def reverse_transaction(
    db: Session,
    *,
    original_txn_id: str,
    idempotency_key: str,
    reference_id: str,
) -> LedgerTransactionOut:
    """Append reversing entries for an existing transaction (never mutate rows)."""
    repo = LedgerRepository(db)
    original_entries = repo.get_entries_by_txn_id(original_txn_id)
    if not original_entries:
        raise AppError(
            code="NOT_FOUND",
            message="Original ledger transaction not found.",
            status_code=404,
        )

    reversed_postings = [
        PostingLine(
            account_id=e.account_id,
            direction=(
                EntryDirection.CREDIT
                if e.direction == EntryDirection.DEBIT.value
                else EntryDirection.DEBIT
            ),
            amount_paise=to_paise(e.amount_paise),
        )
        for e in original_entries
    ]
    return post_transaction(
        db,
        idempotency_key=idempotency_key,
        event_type="LEDGER_REVERSAL",
        reference_id=reference_id,
        postings=reversed_postings,
        reversal_of_txn_id=original_txn_id,
    )


def reconcile_ledger_vs_expected(
    db: Session,
    *,
    expected_disbursed_paise: Paise,
    expected_repaid_paise: Paise,
) -> ReconciliationReport:
    """Compare ledger totals against external mock disbursal and repayment totals."""
    repo = LedgerRepository(db)
    ledger_disbursed = repo.sum_credits_for_event_type("LOAN_DISBURSAL")
    ledger_repaid = repo.sum_credits_for_event_type("LOAN_REPAYMENT")

    disbursal_diff = ledger_disbursed - int(expected_disbursed_paise)
    repayment_diff = ledger_repaid - int(expected_repaid_paise)
    return ReconciliationReport(
        matched=(disbursal_diff == 0 and repayment_diff == 0),
        ledger_disbursed_paise=ledger_disbursed,
        expected_disbursed_paise=int(expected_disbursed_paise),
        ledger_repaid_paise=ledger_repaid,
        expected_repaid_paise=int(expected_repaid_paise),
        disbursal_diff_paise=disbursal_diff,
        repayment_diff_paise=repayment_diff,
    )
