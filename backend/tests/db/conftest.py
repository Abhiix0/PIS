"""Database test fixtures.

Set DATABASE_URL_TEST to a dedicated PostgreSQL database. Migrations run once
per session and each database session rolls back at test teardown.
"""

from __future__ import annotations

import os

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


def get_test_db_url() -> str:
    url = os.environ.get("DATABASE_URL_TEST")
    if not url:
        pytest.fail("Set DATABASE_URL_TEST to a dedicated PostgreSQL database.")
    return url


@pytest.fixture(scope="session")
def test_db_url() -> str:
    return get_test_db_url()


@pytest.fixture(scope="session", autouse=True)
def apply_migrations(test_db_url):
    """Run alembic upgrade head once per session against the test DB."""
    import pathlib

    from alembic import command as alembic_command
    from alembic.config import Config

    cfg = Config(str(pathlib.Path(__file__).resolve().parents[2] / "alembic.ini"))
    cfg.attributes["database_url"] = test_db_url
    scripts_dir = pathlib.Path(__file__).resolve().parents[2] / "alembic"
    cfg.set_main_option("script_location", str(scripts_dir))
    alembic_command.upgrade(cfg, "head")


@pytest.fixture()
def db_session(apply_migrations, test_db_url):
    """Per-test session that rolls back after each test for isolation."""
    engine = create_engine(test_db_url, pool_pre_ping=True, future=True)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    session = factory()
    # Wrap in a savepoint; rollback after the test.
    session.begin_nested()
    yield session
    session.rollback()
    session.close()
    engine.dispose()
