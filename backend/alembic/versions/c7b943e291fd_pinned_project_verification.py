"""Pinned-SHA public project verification records.

Revision ID: c7b943e291fd
Revises: b4a0c8f65d21
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c7b943e291fd"
down_revision: str | Sequence[str] | None = "b4a0c8f65d21"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("projects", sa.Column("repository", sa.String(256)))
    op.add_column("projects", sa.Column("pinned_sha", sa.String(40)))
    op.add_column("projects", sa.Column("rubric_version", sa.String(16)))
    op.add_column(
        "projects",
        sa.Column("owner_verified", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column(
        "projects",
        sa.Column("verification_status", sa.String(32), server_default="unverified", nullable=False),
    )
    op.add_column("projects", sa.Column("evaluated_at", sa.DateTime(timezone=True)))
    op.create_table(
        "project_criterion_claims",
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("criterion_key", sa.String(32), nullable=False),
        sa.Column("pointer_path", sa.String(512)),
        sa.Column("start_line", sa.Integer()),
        sa.Column("end_line", sa.Integer()),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.id"], ondelete="CASCADE",
            name="fk_project_criterion_claims_project_id_projects",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_project_criterion_claims"),
        sa.UniqueConstraint("project_id", "criterion_key", name="uq_project_criterion_claim"),
    )
    op.create_table(
        "project_verification_runs",
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("repository", sa.String(256), nullable=False),
        sa.Column("pinned_sha", sa.String(40), nullable=False),
        sa.Column("rubric_version", sa.String(16), nullable=False),
        sa.Column("owner_verified", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("safe_error_code", sa.String(48)),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.id"], ondelete="CASCADE",
            name="fk_project_verification_runs_project_id_projects",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_project_verification_runs"),
    )
    op.create_index(
        "ix_project_verification_project_at",
        "project_verification_runs",
        ["project_id", "evaluated_at"],
    )
    op.create_table(
        "project_criterion_results",
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("criterion_key", sa.String(32), nullable=False),
        sa.Column("skill_key", sa.String(96), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("method", sa.String(1), nullable=False),
        sa.Column("outcome", sa.String(32), nullable=False),
        sa.Column("detail", sa.JSON(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["run_id"], ["project_verification_runs.id"], ondelete="CASCADE",
            name="fk_project_criterion_results_run_id_project_verification_runs",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_project_criterion_results"),
        sa.UniqueConstraint("run_id", "criterion_key", name="uq_project_criterion_result"),
    )
    op.create_index("ix_project_criterion_result_run", "project_criterion_results", ["run_id"])


def downgrade() -> None:
    op.drop_index("ix_project_criterion_result_run", table_name="project_criterion_results")
    op.drop_table("project_criterion_results")
    op.drop_index("ix_project_verification_project_at", table_name="project_verification_runs")
    op.drop_table("project_verification_runs")
    op.drop_table("project_criterion_claims")
    op.drop_column("projects", "evaluated_at")
    op.drop_column("projects", "verification_status")
    op.drop_column("projects", "owner_verified")
    op.drop_column("projects", "rubric_version")
    op.drop_column("projects", "pinned_sha")
    op.drop_column("projects", "repository")
