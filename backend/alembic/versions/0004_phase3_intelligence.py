"""Phase 3: forecasts, gap_events, decisions, models, kill_switch, and RLS policies.

Revision ID: 0004_phase3_intelligence
Revises: 0003_phase2_settlements_and_ledger
Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004_phase3_intelligence"
down_revision: str | None = "0003_phase2_ledger"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "forecasts",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "merchant_id",
            sa.String(length=36),
            sa.ForeignKey("merchants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("horizon_days", sa.Integer(), nullable=False),
        sa.Column("series_json", sa.JSON(), nullable=False),
        sa.Column("model_version", sa.String(length=64), nullable=False),
    )

    op.create_table(
        "gap_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "merchant_id",
            sa.String(length=36),
            sa.ForeignKey("merchants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "forecast_id",
            sa.String(length=36),
            sa.ForeignKey("forecasts.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("shortfall_paise", sa.BigInteger(), nullable=False),
        sa.Column("window_start", sa.Date(), nullable=False),
        sa.Column("window_end", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "models",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("name", sa.String(length=64), nullable=False, index=True),
        sa.Column("version", sa.String(length=64), nullable=False, unique=True),
        sa.Column("tier", sa.String(length=32), nullable=False),
        sa.Column("metrics", sa.JSON(), nullable=False),
        sa.Column("approved_by", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "kill_switch",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("scope", sa.String(length=64), nullable=False, index=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("requested_by", sa.String(length=64), nullable=False),
        sa.Column("approved_by", sa.String(length=64), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "decisions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "merchant_id",
            sa.String(length=36),
            sa.ForeignKey("merchants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "gap_event_id",
            sa.String(length=36),
            sa.ForeignKey("gap_events.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("outcome", sa.String(length=32), nullable=False, index=True),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("reason_codes", sa.JSON(), nullable=False),
        sa.Column("model_version", sa.String(length=64), nullable=False),
        sa.Column("inputs_hash", sa.String(length=64), nullable=False),
        sa.Column("ai_mode", sa.String(length=32), nullable=False),
        sa.Column("risk_score_bps", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for table in ("forecasts", "gap_events", "decisions"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
            op.execute(
                f"""
                CREATE POLICY {table}_tenant_isolation ON {table}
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
        for table in ("decisions", "gap_events", "forecasts"):
            op.execute(f"DROP POLICY IF EXISTS {table}_tenant_isolation ON {table}")

    op.drop_table("decisions")
    op.drop_table("kill_switch")
    op.drop_table("models")
    op.drop_table("gap_events")
    op.drop_table("forecasts")
