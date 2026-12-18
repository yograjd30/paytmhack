"""Phase 4: offers, loans, outbox, repayments, and RLS policies.

Revision ID: 0005_phase4_offers_loans_repayment
Revises: 0004_phase3_intelligence
Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005_phase4_loans_repay"
down_revision: str | None = "0004_phase3_intelligence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "offers",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "merchant_id",
            sa.String(length=36),
            sa.ForeignKey("merchants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "decision_id",
            sa.String(length=36),
            sa.ForeignKey("decisions.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("principal_paise", sa.BigInteger(), nullable=False),
        sa.Column("apr_bps", sa.Integer(), nullable=False),
        sa.Column("total_cost_paise", sa.BigInteger(), nullable=False),
        sa.Column("cost_per_day_paise", sa.BigInteger(), nullable=False),
        sa.Column("base_tenor_days", sa.Integer(), nullable=False),
        sa.Column("max_tenor_days", sa.Integer(), nullable=False),
        sa.Column("repay_pct_bps", sa.Integer(), nullable=False),
        sa.Column("daily_cap_paise", sa.BigInteger(), nullable=False),
        sa.Column("pause_threshold_paise", sa.BigInteger(), nullable=False),
        sa.Column("kfs_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="OFFERED"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "outbox",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("topic", sa.String(length=128), nullable=False, index=True),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "loans",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "merchant_id",
            sa.String(length=36),
            sa.ForeignKey("merchants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "offer_id",
            sa.String(length=36),
            sa.ForeignKey("offers.id", ondelete="RESTRICT"),
            nullable=False,
            unique=True,
        ),
        sa.Column("lender_loan_ref", sa.String(length=64), nullable=False),
        sa.Column("disbursal_utr", sa.String(length=64), nullable=True),
        sa.Column("disbursal_txn_id", sa.String(length=36), nullable=True),
        sa.Column("principal_paise", sa.BigInteger(), nullable=False),
        sa.Column("outstanding_principal_paise", sa.BigInteger(), nullable=False),
        sa.Column("accrued_interest_paise", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("apr_bps", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(length=32), nullable=False, index=True),
        sa.Column("repay_pct_bps", sa.Integer(), nullable=False),
        sa.Column("daily_cap_paise", sa.BigInteger(), nullable=False),
        sa.Column("pause_threshold_paise", sa.BigInteger(), nullable=False),
        sa.Column("base_tenor_days", sa.Integer(), nullable=False),
        sa.Column("max_tenor_days", sa.Integer(), nullable=False),
        sa.Column("extension_days_used", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("callback_required", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("cooling_off_ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "repayments",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "loan_id",
            sa.String(length=36),
            sa.ForeignKey("loans.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("repayment_date", sa.Date(), nullable=False, index=True),
        sa.Column("settlement_paise", sa.BigInteger(), nullable=False),
        sa.Column("due_paise", sa.BigInteger(), nullable=False),
        sa.Column("collected_paise", sa.BigInteger(), nullable=False),
        sa.Column("interest_accrued_paise", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("ledger_txn_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("loan_id", "repayment_date", name="uq_repayment_loan_date"),
    )

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for table in ("offers", "loans"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
            op.execute(
                f"""
                CREATE POLICY {table}_tenant_isolation ON {table}
                USING (
                    current_setting('app.current_role', true)
                        IN ('ops', 'risk', 'lender', 'auditor', 'admin', 'service')
                    OR merchant_id = current_setting('app.current_tenant_id', true)
                )
                """
            )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for table in ("loans", "offers"):
            op.execute(f"DROP POLICY IF EXISTS {table}_tenant_isolation ON {table}")

    op.drop_table("repayments")
    op.drop_table("loans")
    op.drop_table("outbox")
    op.drop_table("offers")
