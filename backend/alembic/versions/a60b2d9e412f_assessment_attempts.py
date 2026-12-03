"""Versioned assessment bank and attempt lifecycle.

Revision ID: a60b2d9e412f
Revises: d513af40a2c1
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a60b2d9e412f"
down_revision: str | Sequence[str] | None = "d513af40a2c1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "assessment_items",
        sa.Column("item_key", sa.String(128), nullable=False, unique=True),
        sa.Column("bank_version", sa.String(32), nullable=False),
        sa.Column("module_key", sa.String(2), nullable=False),
        sa.Column("skill_key", sa.String(96), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("stem", sa.Text(), nullable=False),
        sa.Column("options", sa.JSON()),
        sa.Column("answer_key", sa.JSON(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("review", sa.String(16), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_assessment_items"),
    )
    op.create_index(
        "ix_assessment_item_group",
        "assessment_items",
        ["bank_version", "module_key", "skill_key", "level"],
    )
    op.create_table(
        "assessment_attempts",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("module_key", sa.String(2), nullable=False),
        sa.Column("bank_version", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), server_default="in_progress", nullable=False),
        sa.Column("repeated_items", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True)),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], ondelete="CASCADE", name="fk_assessment_attempts_user_id_users"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_assessment_attempts"),
    )
    op.create_index(
        "uq_assessment_attempt_in_progress",
        "assessment_attempts",
        ["user_id", "module_key"],
        unique=True,
        postgresql_where=sa.text("status = 'in_progress'"),
    )
    op.create_index(
        "ix_assessment_attempt_user_started", "assessment_attempts", ["user_id", "started_at"]
    )
    op.create_table(
        "attempt_items",
        sa.Column("attempt_id", sa.Uuid(), nullable=False),
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("response", sa.JSON()),
        sa.Column("is_correct", sa.Boolean()),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["attempt_id"], ["assessment_attempts.id"], ondelete="CASCADE",
            name="fk_attempt_items_attempt_id_assessment_attempts",
        ),
        sa.ForeignKeyConstraint(
            ["item_id"], ["assessment_items.id"], ondelete="RESTRICT",
            name="fk_attempt_items_item_id_assessment_items",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_attempt_items"),
        sa.UniqueConstraint("attempt_id", "item_id", name="uq_attempt_item"),
        sa.UniqueConstraint("attempt_id", "position", name="uq_attempt_position"),
    )
    op.create_index("ix_attempt_items_item_id", "attempt_items", ["item_id"])
    op.create_table(
        "attempt_results",
        sa.Column("attempt_id", sa.Uuid(), nullable=False),
        sa.Column("skill_key", sa.String(96), nullable=False),
        sa.Column("l1_correct", sa.Integer(), nullable=False),
        sa.Column("l1_total", sa.Integer(), nullable=False),
        sa.Column("l1_answered", sa.Integer(), nullable=False),
        sa.Column("l2_correct", sa.Integer(), nullable=False),
        sa.Column("l2_total", sa.Integer(), nullable=False),
        sa.Column("l2_answered", sa.Integer(), nullable=False),
        sa.Column("level", sa.Integer()),
        sa.Column("result_status", sa.String(24), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["attempt_id"], ["assessment_attempts.id"], ondelete="CASCADE",
            name="fk_attempt_results_attempt_id_assessment_attempts",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_attempt_results"),
        sa.UniqueConstraint("attempt_id", "skill_key", name="uq_attempt_result_skill"),
    )
    op.execute("""
        CREATE FUNCTION reject_bank_item_mutation() RETURNS trigger AS $$
        BEGIN
          RAISE EXCEPTION 'assessment bank versions are immutable'
            USING ERRCODE = '55000';
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER assessment_items_immutable BEFORE UPDATE OR DELETE ON assessment_items
          FOR EACH ROW EXECUTE FUNCTION reject_bank_item_mutation()
    """)
    op.execute("""
        CREATE FUNCTION protect_assessment_attempt() RETURNS trigger AS $$
        BEGIN
          IF TG_OP = 'DELETE' AND current_setting('nexgauge.allow_user_delete', true) = 'on' THEN
            RETURN OLD;
          END IF;
          IF OLD.status = 'submitted' THEN
            RAISE EXCEPTION 'submitted attempts are immutable' USING ERRCODE = '55000';
          END IF;
          IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
          RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER assessment_attempts_immutable BEFORE UPDATE OR DELETE ON assessment_attempts
          FOR EACH ROW EXECUTE FUNCTION protect_assessment_attempt()
    """)
    op.execute("""
        CREATE FUNCTION protect_attempt_child() RETURNS trigger AS $$
        DECLARE parent_status text;
        BEGIN
          IF TG_OP = 'DELETE' AND current_setting('nexgauge.allow_user_delete', true) = 'on' THEN
            RETURN OLD;
          END IF;
          SELECT status INTO parent_status FROM assessment_attempts
            WHERE id = CASE WHEN TG_OP = 'DELETE' THEN OLD.attempt_id ELSE NEW.attempt_id END;
          IF parent_status = 'submitted' THEN
            RAISE EXCEPTION 'submitted attempt content is immutable' USING ERRCODE = '55000';
          END IF;
          IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
          RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    for table in ("attempt_items", "attempt_results"):
        op.execute(
            f"CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table} "
            "FOR EACH ROW EXECUTE FUNCTION protect_attempt_child()"
        )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS attempt_results_immutable ON attempt_results")
    op.execute("DROP TRIGGER IF EXISTS attempt_items_immutable ON attempt_items")
    op.execute("DROP FUNCTION IF EXISTS protect_attempt_child()")
    op.execute("DROP TRIGGER IF EXISTS assessment_attempts_immutable ON assessment_attempts")
    op.execute("DROP FUNCTION IF EXISTS protect_assessment_attempt()")
    op.execute("DROP TRIGGER IF EXISTS assessment_items_immutable ON assessment_items")
    op.execute("DROP FUNCTION IF EXISTS reject_bank_item_mutation()")
    op.drop_table("attempt_results")
    op.drop_index("ix_attempt_items_item_id", table_name="attempt_items")
    op.drop_table("attempt_items")
    op.drop_index("ix_assessment_attempt_user_started", table_name="assessment_attempts")
    op.drop_index("uq_assessment_attempt_in_progress", table_name="assessment_attempts")
    op.drop_table("assessment_attempts")
    op.drop_index("ix_assessment_item_group", table_name="assessment_items")
    op.drop_table("assessment_items")
