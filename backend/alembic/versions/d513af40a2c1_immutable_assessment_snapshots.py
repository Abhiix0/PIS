"""Immutable assessment snapshots.

Revision ID: d513af40a2c1
Revises: 6ad3b940e12f
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d513af40a2c1"
down_revision: str | Sequence[str] | None = "6ad3b940e12f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "assessment_snapshots",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("direction_key", sa.String(64)),
        sa.Column("assessment_status", sa.String(32), server_default="ready", nullable=False),
        sa.Column("taxonomy_version", sa.String(16), nullable=False),
        sa.Column("ruleset_version", sa.String(16), nullable=False),
        sa.Column("engine_version", sa.String(32), nullable=False),
        sa.Column("inputs_digest", sa.String(64), nullable=False),
        sa.Column("input_snapshot", sa.JSON(), nullable=False),
        sa.Column("findings", sa.JSON(), nullable=False),
        sa.Column("limitations", sa.JSON(), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE",
                               name="fk_assessment_snapshots_user_id_users"),
        sa.PrimaryKeyConstraint("id", name="pk_assessment_snapshots"),
    )
    op.create_index("ix_snapshot_user_generated", "assessment_snapshots",
                    ["user_id", "generated_at", "id"])
    op.create_index("ix_snapshot_user_digest", "assessment_snapshots", ["user_id", "inputs_digest"])
    op.execute("""
        CREATE FUNCTION reject_snapshot_mutation() RETURNS trigger AS $$
        BEGIN
          IF TG_OP = 'DELETE' AND current_setting('nexgauge.allow_user_delete', true) = 'on' THEN
            RETURN OLD;
          END IF;
          RAISE EXCEPTION 'assessment snapshots are immutable'
            USING ERRCODE = '55000';
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER assessment_snapshots_immutable
          BEFORE UPDATE OR DELETE ON assessment_snapshots
          FOR EACH ROW EXECUTE FUNCTION reject_snapshot_mutation()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS assessment_snapshots_immutable ON assessment_snapshots")
    op.execute("DROP FUNCTION IF EXISTS reject_snapshot_mutation()")
    op.drop_index("ix_snapshot_user_digest", table_name="assessment_snapshots")
    op.drop_index("ix_snapshot_user_generated", table_name="assessment_snapshots")
    op.drop_table("assessment_snapshots")
