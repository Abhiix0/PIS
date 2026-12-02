"""OIDC issuer-scoped identities and complete student profile fields.

Revision ID: b784c27da3f1
Revises: 93bebfed8a6e
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b784c27da3f1"
down_revision: str | Sequence[str] | None = "93bebfed8a6e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("uq_users_auth_subject", "users", type_="unique")
    op.add_column("users", sa.Column("auth_issuer", sa.String(length=512), nullable=True))
    op.alter_column("users", "email", existing_type=sa.String(length=320), nullable=True)
    op.create_unique_constraint(
        "uq_users_identity_issuer_subject", "users", ["auth_issuer", "auth_subject"]
    )

    op.add_column("profiles", sa.Column("institution", sa.String(length=160), nullable=True))
    op.add_column("profiles", sa.Column("degree_field", sa.String(length=120), nullable=True))
    op.create_check_constraint(
        "institution_length", "profiles", "institution IS NULL OR char_length(institution) <= 160"
    )
    op.create_check_constraint(
        "degree_field_length",
        "profiles",
        "degree_field IS NULL OR char_length(degree_field) <= 120",
    )


def downgrade() -> None:
    op.drop_constraint("degree_field_length", "profiles", type_="check")
    op.drop_constraint("institution_length", "profiles", type_="check")
    op.drop_column("profiles", "degree_field")
    op.drop_column("profiles", "institution")
    op.drop_constraint("uq_users_identity_issuer_subject", "users", type_="unique")
    op.create_unique_constraint("uq_users_auth_subject", "users", ["auth_subject"])
    op.drop_column("users", "auth_issuer")
    op.execute("UPDATE users SET email = '' WHERE email IS NULL")
    op.alter_column("users", "email", existing_type=sa.String(length=320), nullable=False)
