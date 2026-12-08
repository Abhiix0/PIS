"""Alembic environment.

Reads the database URL from the application settings, imports all ORM models so
autogenerate and `alembic check` can compare the model metadata to the database,
and runs migrations online. Type comparison is on so `alembic check` detects
model/migration drift.
"""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from nexgauge.audit.models import AuditEvent  # noqa: F401
from nexgauge.core.db import Base
from nexgauge.core.settings import get_settings

# Import models so Base.metadata is populated.
from nexgauge.identity.models import User  # noqa: F401
from nexgauge.profiles.models import Profile  # noqa: F401
from nexgauge.evidence.models import (  # noqa: F401
    EvidenceItem,
    EvidenceSkill,
    Integration,
    Project,
    ProjectCriterionClaim,
    ProjectSkill,
    SyncRun,
)
from nexgauge.snapshots.models import (  # noqa: F401
    AssessmentSnapshot,
    Recommendation,
    RecommendationProgress,
)
from nexgauge.assessments.models import (  # noqa: F401
    AssessmentAttempt,
    AssessmentItem,
    AttemptItem,
    AttemptResult,
)
from nexgauge.projects.models import (  # noqa: F401
    ProjectCriterionResult,
    ProjectVerificationRun,
)

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = get_settings()
db_url = config.attributes.get("database_url") or settings.database_url
db_url = db_url or config.get_main_option("sqlalchemy.url") or ""
config.set_main_option("sqlalchemy.url", db_url.replace("%", "%%"))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=db_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
