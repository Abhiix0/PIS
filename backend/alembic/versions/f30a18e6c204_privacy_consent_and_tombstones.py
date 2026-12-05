"""Research consent and deleted-account identity tombstones.

Revision ID: f30a18e6c204
Revises: e1f20a6c9b7d
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f30a18e6c204"
down_revision: str | Sequence[str] | None = "e1f20a6c9b7d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users", sa.Column("research_consent", sa.Boolean(), server_default=sa.text("false"), nullable=False)
    )
    op.drop_constraint(op.f("ck_users_status_values"), "users", type_="check")
    op.create_check_constraint(
        "status_values", "users", "status IN ('active', 'suspended', 'deleted')"
    )


def downgrade() -> None:
    op.execute("UPDATE users SET status = 'suspended' WHERE status = 'deleted'")
    op.drop_constraint(op.f("ck_users_status_values"), "users", type_="check")
    op.create_check_constraint("status_values", "users", "status IN ('active', 'suspended')")
    op.drop_column("users", "research_consent")
