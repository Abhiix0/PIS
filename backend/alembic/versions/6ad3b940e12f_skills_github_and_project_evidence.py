"""Skills, GitHub observations and user-submitted project evidence.

Revision ID: 6ad3b940e12f
Revises: b784c27da3f1
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "6ad3b940e12f"
down_revision: str | Sequence[str] | None = "b784c27da3f1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "integrations",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("external_username", sa.String(39), nullable=False),
        sa.Column("status", sa.String(24), server_default="connected", nullable=False),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True)),
        sa.Column("last_success_at", sa.DateTime(timezone=True)),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], ondelete="CASCADE", name="fk_integrations_user_id_users"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_integrations"),
        sa.UniqueConstraint("user_id", "provider", name="uq_integration_user_provider"),
    )
    op.create_index("ix_integrations_user_id", "integrations", ["user_id"])
    op.create_table(
        "projects",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("reference", sa.String(2048)),
        sa.Column("contributions", sa.Text(), nullable=False),
        sa.Column(
            "submitted_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], ondelete="CASCADE", name="fk_projects_user_id_users"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_projects"),
    )
    op.create_index("ix_projects_user_id", "projects", ["user_id"])
    op.create_table(
        "evidence_items",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("evidence_type", sa.String(64), nullable=False),
        sa.Column("source_key", sa.String(512)),
        sa.Column("strength_class", sa.String(32), nullable=False),
        sa.Column("provenance", sa.JSON(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("availability", sa.String(32), server_default="available", nullable=False),
        sa.Column(
            "collected_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("fresh_until", sa.DateTime(timezone=True)),
        sa.Column("supersedes_id", sa.Uuid()),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True)),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], ondelete="CASCADE", name="fk_evidence_items_user_id_users"
        ),
        sa.ForeignKeyConstraint(
            ["supersedes_id"],
            ["evidence_items.id"],
            name="fk_evidence_items_supersedes_id_evidence_items",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_evidence_items"),
        sa.UniqueConstraint("user_id", "source_key", name="uq_evidence_user_source_key"),
    )
    op.create_index("ix_evidence_items_user_id", "evidence_items", ["user_id"])
    op.create_index(
        "ix_evidence_user_type_collected",
        "evidence_items",
        ["user_id", "evidence_type", "collected_at"],
    )
    op.create_table(
        "project_skills",
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("skill_key", sa.String(96), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            ondelete="CASCADE",
            name="fk_project_skills_project_id_projects",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_project_skills"),
        sa.UniqueConstraint("project_id", "skill_key", name="uq_project_skill"),
    )
    op.create_table(
        "sync_runs",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("integration_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), server_default="running", nullable=False),
        sa.Column(
            "started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("records_created", sa.Integer()),
        sa.Column("records_rejected", sa.Integer()),
        sa.Column("safe_error_code", sa.String(48)),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["integration_id"],
            ["integrations.id"],
            ondelete="CASCADE",
            name="fk_sync_runs_integration_id_integrations",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], ondelete="CASCADE", name="fk_sync_runs_user_id_users"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_sync_runs"),
    )
    op.create_index("ix_sync_runs_user_id", "sync_runs", ["user_id"])
    op.create_index("ix_sync_user_started", "sync_runs", ["user_id", "started_at"])
    op.create_table(
        "evidence_skills",
        sa.Column("evidence_id", sa.Uuid(), nullable=False),
        sa.Column("skill_key", sa.String(96), nullable=False),
        sa.Column("relation", sa.String(16), server_default="supports", nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["evidence_id"],
            ["evidence_items.id"],
            ondelete="CASCADE",
            name="fk_evidence_skills_evidence_id_evidence_items",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_evidence_skills"),
        sa.UniqueConstraint("evidence_id", "skill_key", name="uq_evidence_skill"),
    )


def downgrade() -> None:
    op.drop_table("evidence_skills")
    op.drop_index("ix_sync_user_started", table_name="sync_runs")
    op.drop_index("ix_sync_runs_user_id", table_name="sync_runs")
    op.drop_table("sync_runs")
    op.drop_table("project_skills")
    op.drop_index("ix_evidence_user_type_collected", table_name="evidence_items")
    op.drop_index("ix_evidence_items_user_id", table_name="evidence_items")
    op.drop_table("evidence_items")
    op.drop_index("ix_projects_user_id", table_name="projects")
    op.drop_table("projects")
    op.drop_index("ix_integrations_user_id", table_name="integrations")
    op.drop_table("integrations")
