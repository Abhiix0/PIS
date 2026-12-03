"""Project claim and pinned-SHA criterion audit records."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from nexgauge.core.base import UUIDPrimaryKey
from nexgauge.core.db import Base


class ProjectVerificationRun(UUIDPrimaryKey, Base):
    __tablename__ = "project_verification_runs"
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    repository: Mapped[str] = mapped_column(String(256), nullable=False)
    pinned_sha: Mapped[str] = mapped_column(String(40), nullable=False)
    rubric_version: Mapped[str] = mapped_column(String(16), nullable=False)
    owner_verified: Mapped[bool] = mapped_column(Boolean, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    safe_error_code: Mapped[str | None] = mapped_column(String(48))
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    __table_args__ = (Index("ix_project_verification_project_at", "project_id", "evaluated_at"),)


class ProjectCriterionResult(UUIDPrimaryKey, Base):
    __tablename__ = "project_criterion_results"
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("project_verification_runs.id", ondelete="CASCADE"), nullable=False
    )
    criterion_key: Mapped[str] = mapped_column(String(32), nullable=False)
    skill_key: Mapped[str] = mapped_column(String(96), nullable=False)
    level: Mapped[int] = mapped_column(Integer, nullable=False)
    method: Mapped[str] = mapped_column(String(1), nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    detail: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    __table_args__ = (
        UniqueConstraint("run_id", "criterion_key", name="uq_project_criterion_result"),
        Index("ix_project_criterion_result_run", "run_id"),
    )
