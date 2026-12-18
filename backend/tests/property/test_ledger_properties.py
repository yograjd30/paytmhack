"""Hypothesis property tests for double-entry ledger invariants."""

from collections.abc import Generator
from contextlib import contextmanager

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from sqlalchemy import create_engine, delete, text, update
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.db import Base
from app.core.errors import AppError
from app.core.money import Paise, to_paise
from app.modules.ledger.models import LedgerEntry
from app.modules.ledger.schemas import AccountKind, EntryDirection, PostingLine
from app.modules.ledger.service import (
    get_account_balance,
    get_or_create_account,
    post_transaction,
    reverse_transaction,
)


@contextmanager
def _ledger_db() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TRIGGER trg_ledger_entries_no_update
                BEFORE UPDATE ON ledger_entries
                BEGIN
                    SELECT RAISE(ABORT, 'ledger_entries are immutable');
                END;
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TRIGGER trg_ledger_entries_no_delete
                BEFORE DELETE ON ledger_entries
                BEGIN
                    SELECT RAISE(ABORT, 'ledger_entries are immutable');
                END;
                """
            )
        )

    session_local = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db = session_local()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@given(amounts=st.lists(st.integers(min_value=1, max_value=10_000_000), min_size=1, max_size=20))
@settings(max_examples=25, deadline=None)
def test_property_balanced_entries_and_zero_sum_across_ledger(amounts: list[int]) -> None:
    """Every sequence of disbursals and partial repayments keeps global debits == credits."""
    with _ledger_db() as db:
        lender = get_or_create_account(
            db, owner_type="lender", owner_id="lender-1", kind=AccountKind.LENDER
        )
        merchant = get_or_create_account(
            db, owner_type="merchant", owner_id="m-1", kind=AccountKind.MERCHANT
        )
        fee = get_or_create_account(
            db, owner_type="platform", owner_id="platform", kind=AccountKind.FEE
        )

        for idx, amt in enumerate(amounts):
            disb = post_transaction(
                db,
                idempotency_key=f"disb-{idx}",
                event_type="LOAN_DISBURSAL",
                reference_id=f"loan-{idx}",
                postings=[
                    PostingLine(
                        account_id=lender.id,
                        direction=EntryDirection.DEBIT,
                        amount_paise=to_paise(amt),
                    ),
                    PostingLine(
                        account_id=merchant.id,
                        direction=EntryDirection.CREDIT,
                        amount_paise=to_paise(amt),
                    ),
                ],
            )
            assert len(disb.entries) == 2

            # Repay half back (or 1 paise if amt == 1)
            repay_amt = max(1, amt // 2)
            fee_amt = 1 if amt >= 4 else 0
            principal_amt = repay_amt - fee_amt
            if principal_amt > 0:
                postings = [
                    PostingLine(
                        account_id=merchant.id,
                        direction=EntryDirection.DEBIT,
                        amount_paise=to_paise(repay_amt),
                    ),
                    PostingLine(
                        account_id=lender.id,
                        direction=EntryDirection.CREDIT,
                        amount_paise=to_paise(principal_amt),
                    ),
                ]
                if fee_amt > 0:
                    postings.append(
                        PostingLine(
                            account_id=fee.id,
                            direction=EntryDirection.CREDIT,
                            amount_paise=to_paise(fee_amt),
                        )
                    )
                post_transaction(
                    db,
                    idempotency_key=f"repay-{idx}",
                    event_type="LOAN_REPAYMENT",
                    reference_id=f"loan-{idx}",
                    postings=postings,
                )

        db.commit()
        lender_bal = get_account_balance(db, account_id=lender.id)
        merchant_bal = get_account_balance(db, account_id=merchant.id)
        fee_bal = get_account_balance(db, account_id=fee.id)

        assert merchant_bal >= Paise(0)
        assert fee_bal >= Paise(0)
        assert lender_bal + merchant_bal + fee_bal == Paise(0)


@given(amount=st.integers(min_value=100, max_value=5_000_000))
@settings(max_examples=20, deadline=None)
def test_property_idempotent_replay_and_reversal_restores_balance(amount: int) -> None:
    """Replaying the same idempotency_key returns the original txn; reversal nets to zero."""
    with _ledger_db() as db:
        lender = get_or_create_account(
            db, owner_type="lender", owner_id="lender-1", kind=AccountKind.LENDER
        )
        merchant = get_or_create_account(
            db, owner_type="merchant", owner_id="m-1", kind=AccountKind.MERCHANT
        )

        postings = [
            PostingLine(
                account_id=lender.id,
                direction=EntryDirection.DEBIT,
                amount_paise=to_paise(amount),
            ),
            PostingLine(
                account_id=merchant.id,
                direction=EntryDirection.CREDIT,
                amount_paise=to_paise(amount),
            ),
        ]
        first = post_transaction(
            db,
            idempotency_key="idem-fixed-1",
            event_type="LOAN_DISBURSAL",
            reference_id="loan-1",
            postings=postings,
        )
        replay = post_transaction(
            db,
            idempotency_key="idem-fixed-1",
            event_type="LOAN_DISBURSAL",
            reference_id="loan-1",
            postings=postings,
        )

        assert first.idempotent_replay is False
        assert replay.idempotent_replay is True
        assert replay.txn_id == first.txn_id
        assert get_account_balance(db, account_id=merchant.id) == to_paise(amount)

        # Reversing nets both accounts back to zero
        reverse_transaction(
            db,
            original_txn_id=first.txn_id,
            idempotency_key="idem-rev-1",
            reference_id="loan-1",
        )
        assert get_account_balance(db, account_id=merchant.id) == Paise(0)
        assert get_account_balance(db, account_id=lender.id) == Paise(0)


def test_ledger_entries_cannot_be_updated_or_deleted() -> None:
    """Database trigger rejects UPDATE and DELETE on ledger_entries."""
    with _ledger_db() as db:
        lender = get_or_create_account(
            db, owner_type="lender", owner_id="lender-1", kind=AccountKind.LENDER
        )
        merchant = get_or_create_account(
            db, owner_type="merchant", owner_id="m-1", kind=AccountKind.MERCHANT
        )
        txn = post_transaction(
            db,
            idempotency_key="idem-immutable-1",
            event_type="LOAN_DISBURSAL",
            reference_id="loan-1",
            postings=[
                PostingLine(
                    account_id=lender.id,
                    direction=EntryDirection.DEBIT,
                    amount_paise=to_paise(100_000),
                ),
                PostingLine(
                    account_id=merchant.id,
                    direction=EntryDirection.CREDIT,
                    amount_paise=to_paise(100_000),
                ),
            ],
        )
        db.commit()

        with pytest.raises((IntegrityError, OperationalError)):
            db.execute(
                update(LedgerEntry).where(LedgerEntry.txn_id == txn.txn_id).values(amount_paise=999)
            )
        db.rollback()

        with pytest.raises((IntegrityError, OperationalError)):
            db.execute(delete(LedgerEntry).where(LedgerEntry.txn_id == txn.txn_id))
        db.rollback()


def test_unbalanced_transaction_and_overdraft_are_rejected() -> None:
    """Unbalanced postings and negative non-lender balances fail closed."""
    with _ledger_db() as db:
        lender = get_or_create_account(
            db, owner_type="lender", owner_id="lender-1", kind=AccountKind.LENDER
        )
        merchant = get_or_create_account(
            db, owner_type="merchant", owner_id="m-1", kind=AccountKind.MERCHANT
        )

        with pytest.raises(AppError) as exc_unbalanced:
            post_transaction(
                db,
                idempotency_key="idem-bad-1",
                event_type="LOAN_DISBURSAL",
                reference_id="loan-1",
                postings=[
                    PostingLine(
                        account_id=lender.id,
                        direction=EntryDirection.DEBIT,
                        amount_paise=to_paise(1000),
                    ),
                    PostingLine(
                        account_id=merchant.id,
                        direction=EntryDirection.CREDIT,
                        amount_paise=to_paise(900),
                    ),
                ],
            )
        assert exc_unbalanced.value.code == "UNBALANCED_LEDGER_TXN"

        # Merchant cannot be debited below zero
        with pytest.raises(AppError) as exc_overdraft:
            post_transaction(
                db,
                idempotency_key="idem-overdraft-1",
                event_type="LOAN_REPAYMENT",
                reference_id="loan-1",
                postings=[
                    PostingLine(
                        account_id=merchant.id,
                        direction=EntryDirection.DEBIT,
                        amount_paise=to_paise(1000),
                    ),
                    PostingLine(
                        account_id=lender.id,
                        direction=EntryDirection.CREDIT,
                        amount_paise=to_paise(1000),
                    ),
                ],
            )
        assert exc_overdraft.value.code == "INSUFFICIENT_BALANCE"
