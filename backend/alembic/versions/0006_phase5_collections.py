"""Phase 5: repayment_holidays table and Postgres RLS policy.

Revision ID: 0006_phase5_collections
Revises: 0005_phase4_offers_loans_repayment
Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006_phase5_collections"
down_revision: str | None = "0005_phase4_loans_repay"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "repayment_holidays",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "loan_id",
            sa.String(length=36),
            sa.ForeignKey("loans.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "merchant_id",
            sa.String(length=36),
            sa.ForeignKey("merchants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("reason", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="OFFERED"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE repayment_holidays ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE repayment_holidays FORCE ROW LEVEL SECURITY")
        op.execute(
            """
            CREATE POLICY repayment_holidays_tenant_isolation ON repayment_holidays
            USING (
                current_setting('app.current_role', true)
                    IN ('ops', 'risk', 'auditor', 'admin', 'service')
                OR merchant_id = current_setting('app.current_tenant_id', true)
            )
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(
            "DROP POLICY IF EXISTS repayment_holidays_tenant_isolation ON repayment_holidays"
        )
    op.drop_table("repayment_holidays")
