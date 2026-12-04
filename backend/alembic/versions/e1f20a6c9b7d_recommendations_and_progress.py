"""Persist prioritized recommendations and append-only progress events.

Revision ID: e1f20a6c9b7d
Revises: c7b943e291fd
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e1f20a6c9b7d"
down_revision: str | Sequence[str] | None = "c7b943e291fd"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "recommendations",
        sa.Column("snapshot_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("type", sa.String(32), nullable=False),
        sa.Column("skill_key", sa.String(96), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("problem", sa.Text(), nullable=False),
        sa.Column("evidence_refs", sa.JSON(), nullable=False),
        sa.Column("prioritization_reason", sa.Text(), nullable=False),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("expected_outcome", sa.Text(), nullable=False),
        sa.Column("completion_rule", sa.JSON(), nullable=False),
        sa.Column("template_version", sa.String(16), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.CheckConstraint(
            "type IN ('assess_first', 'close_gap', 'reverify', 'resolve_conflict', 'corroborate')",
            name="ck_recommendation_type",
        ),
        sa.CheckConstraint("priority > 0", name="ck_recommendation_priority_positive"),
        sa.ForeignKeyConstraint(
            ["snapshot_id"], ["assessment_snapshots.id"], ondelete="CASCADE",
            name="fk_recommendations_snapshot_id_assessment_snapshots",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], ondelete="CASCADE", name="fk_recommendations_user_id_users"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_recommendations"),
        sa.UniqueConstraint("snapshot_id", "priority", name="uq_recommendation_snapshot_priority"),
    )
    op.create_index(
        "ix_recommendation_user_snapshot", "recommendations", ["user_id", "snapshot_id", "active"]
    )
    op.create_table(
        "recommendation_progress",
        sa.Column("recommendation_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("event", sa.String(24), nullable=False),
        sa.Column("note", sa.String(500)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.CheckConstraint(
            "event IN ('started', 'marked_done', 'dismissed', 'reopened', 'auto_verified')",
            name="ck_recommendation_progress_event",
        ),
        sa.ForeignKeyConstraint(
            ["recommendation_id"], ["recommendations.id"], ondelete="CASCADE",
            name="fk_recommendation_progress_recommendation_id_recommendations",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], ondelete="CASCADE",
            name="fk_recommendation_progress_user_id_users",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_recommendation_progress"),
    )
    op.create_index(
        "ix_recommendation_progress_created",
        "recommendation_progress",
        ["recommendation_id", "created_at", "id"],
    )
    op.execute(
        """
        CREATE FUNCTION nexgauge_immutable_recommendation() RETURNS trigger AS $$
        BEGIN
          IF TG_OP = 'DELETE' AND current_setting('nexgauge.allow_user_delete', true) = 'on' THEN
            RETURN OLD;
          END IF;
          RAISE EXCEPTION 'recommendation content is immutable' USING ERRCODE = '55000';
        END;
        $$ LANGUAGE plpgsql;
        CREATE TRIGGER recommendations_immutable BEFORE UPDATE OR DELETE ON recommendations
        FOR EACH ROW EXECUTE FUNCTION nexgauge_immutable_recommendation();
        CREATE FUNCTION nexgauge_append_only_progress() RETURNS trigger AS $$
        BEGIN
          IF TG_OP = 'DELETE' AND current_setting('nexgauge.allow_user_delete', true) = 'on' THEN
            RETURN OLD;
          END IF;
          RAISE EXCEPTION 'recommendation progress is append-only' USING ERRCODE = '55000';
        END;
        $$ LANGUAGE plpgsql;
        CREATE TRIGGER recommendation_progress_append_only
        BEFORE UPDATE OR DELETE ON recommendation_progress
        FOR EACH ROW EXECUTE FUNCTION nexgauge_append_only_progress();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS recommendation_progress_append_only ON recommendation_progress")
    op.execute("DROP FUNCTION IF EXISTS nexgauge_append_only_progress()")
    op.execute("DROP TRIGGER IF EXISTS recommendations_immutable ON recommendations")
    op.execute("DROP FUNCTION IF EXISTS nexgauge_immutable_recommendation()")
    op.drop_index("ix_recommendation_progress_created", table_name="recommendation_progress")
    op.drop_table("recommendation_progress")
    op.drop_index("ix_recommendation_user_snapshot", table_name="recommendations")
    op.drop_table("recommendations")
