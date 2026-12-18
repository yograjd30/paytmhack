"""Phase 1: identity, merchants, consents, audit_log, and Postgres RLS policies.

Revision ID: 0002_phase1_identity_consent_audit
Revises: 0001_initial_foundation
Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_phase1_identity_consent"
down_revision: str | None = "0001_initial_foundation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("role", sa.String(length=32), nullable=False, index=True),
        sa.Column("tenant_id", sa.String(length=36), nullable=False, index=True),
        sa.Column("email_hash", sa.String(length=64), nullable=False, unique=True, index=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("mfa_secret_enc", sa.String(length=512), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "refresh_tokens",
        sa.Column("jti", sa.String(length=36), primary_key=True),
        sa.Column(
            "user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("family_id", sa.String(length=36), nullable=False, index=True),
        sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replaced_by_jti", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "merchants",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("name_enc", sa.String(length=512), nullable=False),
        sa.Column("segment", sa.String(length=64), nullable=False),
        sa.Column("language", sa.String(length=8), nullable=False, server_default="en"),
        sa.Column("tenant_key", sa.String(length=64), nullable=False, index=True),
        sa.Column("erased_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "consents",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "merchant_id",
            sa.String(length=36),
            sa.ForeignKey("merchants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("purpose", sa.String(length=64), nullable=False, index=True),
        sa.Column("scope", sa.String(length=128), nullable=False),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "audit_log",
        sa.Column("seq", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("id", sa.String(length=36), nullable=False, unique=True, index=True),
        sa.Column("actor_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("actor_role", sa.String(length=32), nullable=False),
        sa.Column("action", sa.String(length=128), nullable=False, index=True),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("payload_hash", sa.String(length=64), nullable=False),
        sa.Column("prev_hash", sa.String(length=64), nullable=False),
        sa.Column("hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("created_at_iso", sa.String(length=40), nullable=False),
    )

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE merchants ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE merchants FORCE ROW LEVEL SECURITY")
        op.execute(
            """
            CREATE POLICY merchants_tenant_isolation ON merchants
            USING (
                current_setting('app.current_role', true)
                    IN ('ops', 'risk', 'auditor', 'admin', 'service')
                OR tenant_key = current_setting('app.current_tenant_id', true)
            )
            """
        )

        op.execute("ALTER TABLE consents ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE consents FORCE ROW LEVEL SECURITY")
        op.execute(
            """
            CREATE POLICY consents_tenant_isolation ON consents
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
        op.execute("DROP POLICY IF EXISTS consents_tenant_isolation ON consents")
        op.execute("DROP POLICY IF EXISTS merchants_tenant_isolation ON merchants")

    op.drop_table("audit_log")
    op.drop_table("consents")
    op.drop_table("merchants")
    op.drop_table("refresh_tokens")
    op.drop_table("users")
