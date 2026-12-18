"""Initial foundation migration.

Revision ID: 0001_initial_foundation
Revises:
Create Date: 2026-12-18
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001_initial_foundation"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Phase 0 baseline migration; domain tables are added in Phase 1+.
    op.get_bind()


def downgrade() -> None:
    op.get_bind()
