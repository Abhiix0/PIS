"""Scope stable assessment item keys to their immutable bank version.

Revision ID: b4a0c8f65d21
Revises: a60b2d9e412f
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "b4a0c8f65d21"
down_revision: str | Sequence[str] | None = "a60b2d9e412f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("uq_assessment_items_item_key", "assessment_items", type_="unique")
    op.create_unique_constraint(
        "uq_assessment_bank_item", "assessment_items", ["bank_version", "item_key"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_assessment_bank_item", "assessment_items", type_="unique")
    op.create_unique_constraint("uq_assessment_items_item_key", "assessment_items", ["item_key"])
