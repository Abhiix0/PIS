"""initial schema: users, profiles, audit_events, immutability triggers

Revision ID: 93bebfed8a6e
Revises:
Create Date: 2026-11-15 21:56:34.002033

Tables created by this migration:
  - users (identity)
  - profiles (student profile; CASCADE from users)
  - audit_events (append-only security log; no personal data)

Trigger functions created:
  - nexgauge_reject_update()   – raises an exception on UPDATE; used by all
                                 "immutable" tables (attempt_results, snapshot
                                 tables, recommendations, etc., added in later
                                 migrations).
  - nexgauge_reject_all_dml()  – raises on UPDATE and DELETE with no bypass;
                                 used by audit_events.
  - nexgauge_allow_delete_with_setting() – raises on DELETE unless the
                                 transaction has SET nexgauge.allow_user_delete
                                 = 'on'; used by snapshot tables and
                                 attempt_results (added in later migrations).

The triggers themselves are created on audit_events here; the other tables'
triggers are added when those tables are created.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "93bebfed8a6e"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# ---------------------------------------------------------------------------
# Reusable PL/pgSQL trigger functions
# ---------------------------------------------------------------------------

_REJECT_UPDATE_SQL = """
CREATE OR REPLACE FUNCTION nexgauge_reject_update()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION
        'UPDATE on table % is not permitted; rows are immutable.',
        TG_TABLE_NAME
    USING ERRCODE = 'restricted_data_type_attribute_violation';
    RETURN NULL;
END;
$$;
"""

_REJECT_ALL_DML_SQL = """
CREATE OR REPLACE FUNCTION nexgauge_reject_all_dml()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION
        '% on table % is not permitted; rows are append-only.',
        TG_OP, TG_TABLE_NAME
    USING ERRCODE = 'restricted_data_type_attribute_violation';
    RETURN NULL;
END;
$$;
"""

_ALLOW_DELETE_WITH_SETTING_SQL = """
CREATE OR REPLACE FUNCTION nexgauge_allow_delete_with_setting()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF current_setting('nexgauge.allow_user_delete', true) = 'on' THEN
        RETURN OLD;
    END IF;
    RAISE EXCEPTION
        'DELETE on table % is not permitted unless nexgauge.allow_user_delete = ''on''.',
        TG_TABLE_NAME
    USING ERRCODE = 'restricted_data_type_attribute_violation';
    RETURN NULL;
END;
$$;
"""


def upgrade() -> None:
    # --- trigger functions (idempotent; CREATE OR REPLACE) ---
    op.execute(sa.text(_REJECT_UPDATE_SQL))
    op.execute(sa.text(_REJECT_ALL_DML_SQL))
    op.execute(sa.text(_ALLOW_DELETE_WITH_SETTING_SQL))

    # --- tables ---
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("auth_subject", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column(
            "status",
            sa.String(length=32),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
        sa.Column(
            "sessions_valid_after",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.CheckConstraint(
            "status IN ('active', 'suspended')", name=op.f("ck_users_status_values")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("auth_subject", name=op.f("uq_users_auth_subject")),
    )

    op.create_table(
        "profiles",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("display_name", sa.String(length=80), nullable=False),
        sa.Column("branch", sa.String(length=80), nullable=True),
        sa.Column("graduation_year", sa.Integer(), nullable=True),
        sa.Column("cgpa", sa.Numeric(precision=3, scale=2), nullable=True),
        sa.Column("direction_key", sa.String(length=64), nullable=True),
        sa.Column(
            "onboarding_completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.CheckConstraint(
            "branch IS NULL OR char_length(branch) <= 80",
            name=op.f("ck_profiles_branch_length"),
        ),
        sa.CheckConstraint(
            "cgpa IS NULL OR (cgpa >= 0 AND cgpa <= 10)",
            name=op.f("ck_profiles_cgpa_range"),
        ),
        sa.CheckConstraint(
            "char_length(display_name) BETWEEN 1 AND 80",
            name=op.f("ck_profiles_display_name_length"),
        ),
        sa.CheckConstraint(
            "graduation_year IS NULL OR graduation_year BETWEEN 2000 AND 2100",
            name=op.f("ck_profiles_graduation_year_range"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_profiles_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_profiles")),
    )

    op.create_table(
        "audit_events",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(length=128), nullable=False),
        sa.Column("target_type", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_events")),
    )

    # audit_events is append-only: reject UPDATE and DELETE with no bypass.
    op.execute(
        sa.text(
            """
            CREATE TRIGGER trg_audit_events_no_dml
            BEFORE UPDATE OR DELETE ON audit_events
            FOR EACH ROW EXECUTE FUNCTION nexgauge_reject_all_dml();
            """
        )
    )


def downgrade() -> None:
    op.drop_table("profiles")
    op.drop_table("audit_events")
    op.drop_table("users")
    op.execute(sa.text("DROP FUNCTION IF EXISTS nexgauge_reject_update CASCADE;"))
    op.execute(sa.text("DROP FUNCTION IF EXISTS nexgauge_reject_all_dml CASCADE;"))
    op.execute(sa.text("DROP FUNCTION IF EXISTS nexgauge_allow_delete_with_setting CASCADE;"))
