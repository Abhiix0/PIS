"""Database test fixtures.

Requires a running PostgreSQL 16 instance. Set DATABASE_URL_TEST (or
DATABASE_URL) in the environment before running. Each test module gets a
fresh schema via alembic (applied once per session against a template DB) and
individual tests use a transaction that rolls back after the test.
"""

from __future__ import annotations

import os

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

TEST_DB_URL = os.environ.get(
    "DATABASE_URL_TEST",
    os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://nexgauge:nexgauge@127.0.0.1:5434/nexgauge_test",
    ),
)

# Mark all tests in this package as integration tests needing Postgres.
pytestmark = pytest.mark.integration


@pytest.fixture(scope="session", autouse=True)
def apply_migrations():
    """Run alembic upgrade head once per session against the test DB."""
    import pathlib

    from alembic import command as alembic_command
    from alembic.config import Config

    cfg = Config(str(pathlib.Path(__file__).resolve().parents[2] / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", TEST_DB_URL)
    scripts_dir = pathlib.Path(__file__).resolve().parents[2] / "alembic"
    cfg.set_main_option("script_location", str(scripts_dir))
    alembic_command.upgrade(cfg, "head")


@pytest.fixture()
def db_session(apply_migrations):
    """Per-test session that rolls back after each test for isolation."""
    engine = create_engine(TEST_DB_URL, pool_pre_ping=True, future=True)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    session = factory()
    # Wrap in a savepoint; rollback after the test.
    session.begin_nested()
    yield session
    session.rollback()
    session.close()
    engine.dispose()
