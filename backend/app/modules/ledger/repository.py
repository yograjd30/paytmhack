"""Ledger repository (DB access only)."""

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.modules.ledger.models import LedgerAccount, LedgerEntry


class LedgerRepository:
    """Data-access layer for ledger accounts and entries."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_account(self, account_id: str) -> LedgerAccount | None:
        """Fetch a ledger account by ID."""
        return self.db.get(LedgerAccount, account_id)

    def get_account_by_owner(
        self, *, owner_type: str, owner_id: str, kind: str
    ) -> LedgerAccount | None:
        """Fetch a ledger account by natural key."""
        stmt = select(LedgerAccount).where(
            LedgerAccount.owner_type == owner_type,
            LedgerAccount.owner_id == owner_id,
            LedgerAccount.kind == kind,
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def create_account(self, account: LedgerAccount) -> LedgerAccount:
        """Persist a new ledger account."""
        self.db.add(account)
        self.db.flush()
        return account

    def get_entries_by_idempotency_key(self, idempotency_key: str) -> list[LedgerEntry]:
        """Fetch all entries for an idempotency key."""
        stmt = (
            select(LedgerEntry)
            .where(LedgerEntry.idempotency_key == idempotency_key)
            .order_by(LedgerEntry.created_at.asc(), LedgerEntry.id.asc())
        )
        return list(self.db.execute(stmt).scalars().all())

    def get_entries_by_txn_id(self, txn_id: str) -> list[LedgerEntry]:
        """Fetch all entries for a transaction ID."""
        stmt = (
            select(LedgerEntry)
            .where(LedgerEntry.txn_id == txn_id)
            .order_by(LedgerEntry.created_at.asc(), LedgerEntry.id.asc())
        )
        return list(self.db.execute(stmt).scalars().all())

    def get_account_balance_paise(self, account_id: str) -> int:
        """Return credit-normal balance (SUM(CREDIT) - SUM(DEBIT)) in integer paise."""
        signed = case(
            (LedgerEntry.direction == "CREDIT", LedgerEntry.amount_paise),
            else_=-LedgerEntry.amount_paise,
        )
        stmt = select(func.coalesce(func.sum(signed), 0)).where(
            LedgerEntry.account_id == account_id
        )
        result = self.db.execute(stmt).scalar_one()
        return int(result)

    def sum_credits_for_event_type(self, event_type: str) -> int:
        """Sum all CREDIT amounts for a given event_type."""
        stmt = select(func.coalesce(func.sum(LedgerEntry.amount_paise), 0)).where(
            LedgerEntry.event_type == event_type,
            LedgerEntry.direction == "CREDIT",
        )
        return int(self.db.execute(stmt).scalar_one())

    def add_entries(self, entries: list[LedgerEntry]) -> None:
        """Insert immutable ledger entries."""
        self.db.add_all(entries)
        self.db.flush()
