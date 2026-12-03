"""Append-only evidence records and their skill associations."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from nexgauge.core.base import UUIDPrimaryKey
from nexgauge.core.db import Base


class EvidenceItem(UUIDPrimaryKey, Base):
    __tablename__ = "evidence_items"
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_key: Mapped[str | None] = mapped_column(String(512))
    strength_class: Mapped[str] = mapped_column(String(32), nullable=False)
    provenance: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    availability: Mapped[str] = mapped_column(String(32), nullable=False, default="available")
    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    fresh_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    supersedes_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("evidence_items.id"))
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        Index("ix_evidence_user_type_collected", "user_id", "evidence_type", "collected_at"),
        UniqueConstraint("user_id", "source_key", name="uq_evidence_user_source_key"),
    )


class EvidenceSkill(UUIDPrimaryKey, Base):
    __tablename__ = "evidence_skills"
    evidence_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("evidence_items.id", ondelete="CASCADE"), nullable=False
    )
    skill_key: Mapped[str] = mapped_column(String(96), nullable=False)
    relation: Mapped[str] = mapped_column(String(16), nullable=False, default="supports")
    __table_args__ = (UniqueConstraint("evidence_id", "skill_key", name="uq_evidence_skill"),)


class Integration(UUIDPrimaryKey, Base):
    __tablename__ = "integrations"
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    external_username: Mapped[str] = mapped_column(String(39), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="connected")
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint("user_id", "provider", name="uq_integration_user_provider"),)


class SyncRun(UUIDPrimaryKey, Base):
    __tablename__ = "sync_runs"
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    integration_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("integrations.id", ondelete="CASCADE"), nullable=False
    )
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="running")
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    records_created: Mapped[int | None] = mapped_column()
    records_rejected: Mapped[int | None] = mapped_column()
    safe_error_code: Mapped[str | None] = mapped_column(String(48))
    __table_args__ = (Index("ix_sync_user_started", "user_id", "started_at"),)


class Project(UUIDPrimaryKey, Base):
    __tablename__ = "projects"
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    reference: Mapped[str | None] = mapped_column(String(2048))
    contributions: Mapped[str] = mapped_column(Text, nullable=False)
    repository: Mapped[str | None] = mapped_column(String(256))
    pinned_sha: Mapped[str | None] = mapped_column(String(40))
    rubric_version: Mapped[str | None] = mapped_column(String(16))
    owner_verified: Mapped[bool] = mapped_column(default=False, nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="unverified", nullable=False
    )
    evaluated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class ProjectSkill(UUIDPrimaryKey, Base):
    __tablename__ = "project_skills"
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    skill_key: Mapped[str] = mapped_column(String(96), nullable=False)
    __table_args__ = (UniqueConstraint("project_id", "skill_key", name="uq_project_skill"),)


class ProjectCriterionClaim(UUIDPrimaryKey, Base):
    """User-selected repository pointers scoped to an existing project submission."""

    __tablename__ = "project_criterion_claims"
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    criterion_key: Mapped[str] = mapped_column(String(32), nullable=False)
    pointer_path: Mapped[str | None] = mapped_column(String(512))
    start_line: Mapped[int | None] = mapped_column(Integer)
    end_line: Mapped[int | None] = mapped_column(Integer)
    __table_args__ = (
        UniqueConstraint("project_id", "criterion_key", name="uq_project_criterion_claim"),
    )
