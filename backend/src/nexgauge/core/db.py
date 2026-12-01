"""SQLAlchemy 2.0 core: declarative base, naming convention, engine, session.

Sync engine + psycopg 3, `pool_pre_ping=True` (important for free-tier DBs that
suspend pooled connections). No repository layer; services use the `Session`
directly via the `get_session` FastAPI dependency, which commits on success and
rolls back on error in one place.
"""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import MetaData, create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from nexgauge.core.settings import get_settings

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def configure_engine(database_url: str | None = None) -> None:
    """Create the engine and session factory from settings (lazy, once)."""
    global _engine, _session_factory
    url = database_url or get_settings().database_url
    if not url:
        raise RuntimeError("DATABASE_URL is not configured.")
    if _engine is not None:
        return
    _engine = create_engine(url, pool_pre_ping=True, future=True)
    _session_factory = sessionmaker(bind=_engine, future=True, expire_on_commit=False)


def get_engine() -> Engine:
    if _engine is None:
        configure_engine()
    if _engine is None:
        raise RuntimeError("Database engine could not be configured.")
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    if _session_factory is None:
        configure_engine()
    if _session_factory is None:
        raise RuntimeError("Database session factory could not be configured.")
    return _session_factory


def get_session() -> Generator[Session, None, None]:
    """FastAPI dependency: one session per request, commit/rollback in one place.

    Tests override this via `app.dependency_overrides[get_session]`.
    """
    factory = get_session_factory()
    db = factory()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def reset_engine_for_tests() -> None:
    """Drop the cached engine/factory so tests can reconfigure against a new DB."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None
