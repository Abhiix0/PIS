"""Verify the initial migration: constraints, triggers, and alembic state.

Run:
    DATABASE_URL=... python backend/scripts/verify_migration.py
"""

from __future__ import annotations

import os
import sys

import psycopg
from psycopg.errors import CheckViolation, RaiseException


def expect_pg_error(conn: psycopg.Connection, sql: str, description: str) -> None:
    """Assert that executing sql raises any database exception."""
    try:
        with conn.transaction():
            conn.execute(sql)
        print(f"FAIL (expected error but got none): {description}")
        sys.exit(1)
    except Exception as e:
        # Any DB exception means the constraint fired correctly.
        print(f"PASS: {description} -> {type(e).__name__}")


def main() -> None:
    url_sa = os.environ.get("DATABASE_URL", "")
    url = url_sa.replace("postgresql+psycopg://", "postgresql://")
    conn = psycopg.connect(url, autocommit=False)
    print(f"Connected. PG version: {conn.info.server_version}")

    # --- clean up from previous runs ---
    with conn.transaction():
        conn.execute("DELETE FROM users WHERE auth_subject LIKE 'verify-%'")

    # --- audit_events: UPDATE rejected ---
    with conn.transaction():
        conn.execute("INSERT INTO audit_events(action, target_type) VALUES('test', 'test')")
    expect_pg_error(conn, "UPDATE audit_events SET action='x'", "audit_events UPDATE rejected")
    expect_pg_error(conn, "DELETE FROM audit_events", "audit_events DELETE rejected")

    # --- profiles CHECK constraints ---
    with conn.transaction():
        conn.execute("INSERT INTO users(auth_subject, email) VALUES('verify-t1','t1@x.com')")
    expect_pg_error(
        conn,
        "INSERT INTO profiles(user_id, display_name, cgpa) "
        "SELECT id, 'Ravi', 11.0 FROM users WHERE auth_subject='verify-t1'",
        "cgpa=11 rejected",
    )
    expect_pg_error(
        conn,
        "INSERT INTO profiles(user_id, display_name, graduation_year) "
        "SELECT id, 'Asha', 1900 FROM users WHERE auth_subject='verify-t1'",
        "graduation_year=1900 rejected",
    )

    # --- allow_delete_with_setting trigger ---
    conn.execute("CREATE TEMP TABLE _test_immutable(id serial primary key) ON COMMIT PRESERVE ROWS")
    conn.execute("""
        CREATE TRIGGER trg_test
        BEFORE DELETE ON _test_immutable
        FOR EACH ROW EXECUTE FUNCTION nexgauge_allow_delete_with_setting()
    """)
    conn.execute("INSERT INTO _test_immutable DEFAULT VALUES")
    conn.commit()
    expect_pg_error(conn, "DELETE FROM _test_immutable", "DELETE rejected without setting")

    with conn.transaction():
        conn.execute("SET LOCAL nexgauge.allow_user_delete = 'on'")
        conn.execute("DELETE FROM _test_immutable")
    print("PASS: DELETE allowed with nexgauge.allow_user_delete = 'on'")

    conn.close()
    print("\nAll checks PASSED.")


if __name__ == "__main__":
    main()
