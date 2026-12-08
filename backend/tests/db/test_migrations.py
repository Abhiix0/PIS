"""Database migration and trigger tests (require real Postgres)."""

from __future__ import annotations

import pathlib

import pytest
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text

from tests.db.conftest import get_test_db_url

pytestmark = pytest.mark.integration


def _make_alembic_cfg() -> tuple[Config, ScriptDirectory]:
    cfg = Config(str(pathlib.Path(__file__).resolve().parents[2] / "alembic.ini"))
    cfg.attributes["database_url"] = get_test_db_url()
    scripts_dir = pathlib.Path(__file__).resolve().parents[2] / "alembic"
    cfg.set_main_option("script_location", str(scripts_dir))
    script = ScriptDirectory.from_config(cfg)
    return cfg, script


def test_alembic_at_head():
    """Applied migration head equals the codebase head."""
    cfg, script = _make_alembic_cfg()
    engine = create_engine(get_test_db_url(), future=True)
    with engine.connect() as conn:
        ctx = MigrationContext.configure(conn)
        current = set(ctx.get_current_heads())
    heads = set(script.get_heads())
    engine.dispose()
    assert current == heads, f"DB at {current}, code heads {heads}"


def test_audit_events_update_rejected(db_session):
    """UPDATE on audit_events is rejected by trigger."""
    db_session.execute(
        text("INSERT INTO audit_events(action, target_type) VALUES(:a, :t)"),
        {"a": "login", "t": "user"},
    )
    db_session.flush()
    with pytest.raises(Exception):
        db_session.execute(text("UPDATE audit_events SET action='x' WHERE true"))
        db_session.flush()


def test_audit_events_delete_rejected(db_session):
    """DELETE on audit_events is rejected by trigger."""
    db_session.execute(
        text("INSERT INTO audit_events(action, target_type) VALUES(:a, :t)"),
        {"a": "logout", "t": "user"},
    )
    db_session.flush()
    with pytest.raises(Exception):
        db_session.execute(text("DELETE FROM audit_events WHERE true"))
        db_session.flush()


def test_profiles_cgpa_check_rejects_11(db_session):
    """CHECK constraint rejects cgpa=11."""
    db_session.execute(
        text("INSERT INTO users(auth_subject, email) VALUES(:s, :e)"),
        {"s": "mig-test-cgpa", "e": "cgpa@test.com"},
    )
    db_session.flush()
    with pytest.raises(Exception):
        db_session.execute(
            text(
                "INSERT INTO profiles(user_id, display_name, cgpa) "
                "SELECT id, 'T', 11.0 FROM users WHERE auth_subject='mig-test-cgpa'"
            )
        )
        db_session.flush()


def test_profiles_graduation_year_check_rejects_1900(db_session):
    """CHECK constraint rejects graduation_year=1900."""
    db_session.execute(
        text("INSERT INTO users(auth_subject, email) VALUES(:s, :e)"),
        {"s": "mig-test-grad", "e": "grad@test.com"},
    )
    db_session.flush()
    with pytest.raises(Exception):
        db_session.execute(
            text(
                "INSERT INTO profiles(user_id, display_name, graduation_year) "
                "SELECT id, 'T', 1900 FROM users WHERE auth_subject='mig-test-grad'"
            )
        )
        db_session.flush()


def test_identity_uniqueness_uses_issuer_and_subject(db_session):
    """Two issuers may use the same subject without mapping to one account."""
    db_session.execute(
        text(
            "INSERT INTO users(auth_issuer, auth_subject, email) "
            "VALUES ('https://one.example', 'same-sub', NULL), "
            "('https://two.example', 'same-sub', NULL)"
        )
    )
    assert (
        db_session.execute(
            text("SELECT count(*) FROM users WHERE auth_subject='same-sub'")
        ).scalar_one()
        == 2
    )


def test_immutable_trigger_allows_delete_with_setting(db_session):
    """DELETE is allowed inside a transaction with nexgauge.allow_user_delete = 'on'."""
    # Create a test-only table for the deletion-bypass trigger.
    db_session.execute(
        text("""
            CREATE TEMP TABLE _bypass_test(id serial primary key)
            ON COMMIT PRESERVE ROWS
        """)
    )
    db_session.execute(
        text("""
            CREATE TRIGGER trg_bypass_test
            BEFORE DELETE ON _bypass_test
            FOR EACH ROW EXECUTE FUNCTION nexgauge_allow_delete_with_setting()
        """)
    )
    db_session.execute(text("INSERT INTO _bypass_test DEFAULT VALUES"))
    db_session.flush()

    # Without the setting: should raise.
    with pytest.raises(Exception), db_session.begin_nested():
        db_session.execute(text("DELETE FROM _bypass_test WHERE true"))
        db_session.flush()

    # Savepoint was rolled back; re-insert.
    db_session.execute(text("INSERT INTO _bypass_test DEFAULT VALUES"))
    db_session.flush()

    # With the setting: should succeed.
    db_session.execute(text("SET LOCAL nexgauge.allow_user_delete = 'on'"))
    db_session.execute(text("DELETE FROM _bypass_test WHERE true"))
    db_session.flush()
    count = db_session.execute(text("SELECT count(*) FROM _bypass_test")).scalar()
    assert count == 0
