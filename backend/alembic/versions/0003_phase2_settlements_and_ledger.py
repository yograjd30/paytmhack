"""Phase 2: settlements (with RLS) and double-entry ledger (with immutability triggers).

Revision ID: 0003_phase2_settlements_and_ledger
Revises: 0002_phase1_identity_consent_audit
Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_phase2_ledger"
down_revision: str | None = "0002_phase1_identity_consent"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "settlements",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "merchant_id",
            sa.String(length=36),
            sa.ForeignKey("merchants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("settlement_date", sa.Date(), nullable=False, index=True),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column(
            "source",
            sa.String(length=64),
            nullable=False,
            server_default="synthetic_paytm_mock",
        ),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("merchant_id", "settlement_date", name="uq_settlement_merchant_date"),
    )

    op.create_table(
        "ledger_accounts",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("owner_type", sa.String(length=32), nullable=False, index=True),
        sa.Column("owner_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("kind", sa.String(length=32), nullable=False, index=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("owner_type", "owner_id", "kind", name="uq_ledger_account_owner_kind"),
    )

    op.create_table(
        "ledger_entries",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("txn_id", sa.String(length=36), nullable=False, index=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False, index=True),
        sa.Column(
            "account_id",
            sa.String(length=36),
            sa.ForeignKey("ledger_accounts.id", ondelete="RESTRICT"),
            nullable=False,
            index=True,
        ),
        sa.Column("direction", sa.String(length=6), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False, index=True),
        sa.Column("reference_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("reversal_of_txn_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("amount_paise > 0", name="ck_ledger_entry_positive_amount"),
        sa.CheckConstraint("direction IN ('DEBIT', 'CREDIT')", name="ck_ledger_entry_direction"),
    )

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE settlements ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE settlements FORCE ROW LEVEL SECURITY")
        op.execute(
            """
            CREATE POLICY settlements_tenant_isolation ON settlements
            USING (
                current_setting('app.current_role', true)
                    IN ('ops', 'risk', 'auditor', 'admin', 'service')
                OR merchant_id = current_setting('app.current_tenant_id', true)
            )
            """
        )

        op.execute(
            """
            CREATE OR REPLACE FUNCTION prevent_ledger_entry_mutation()
            RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION 'ledger_entries are immutable; append a reversal entry instead';
            END;
            $$ LANGUAGE plpgsql;
            """
        )
        op.execute(
            """
            CREATE TRIGGER trg_ledger_entries_immutable
            BEFORE UPDATE OR DELETE ON ledger_entries
            FOR EACH ROW
            EXECUTE FUNCTION prevent_ledger_entry_mutation();
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_ledger_entries_immutable ON ledger_entries")
        op.execute("DROP FUNCTION IF EXISTS prevent_ledger_entry_mutation()")
        op.execute("DROP POLICY IF EXISTS settlements_tenant_isolation ON settlements")

    op.drop_table("ledger_entries")
    op.drop_table("ledger_accounts")
    op.drop_table("settlements")
