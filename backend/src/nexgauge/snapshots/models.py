"""Immutable, owner-scoped assessment snapshots."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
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


class AssessmentSnapshot(UUIDPrimaryKey, Base):
    __tablename__ = "assessment_snapshots"
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    direction_key: Mapped[str | None] = mapped_column(String(64))
    assessment_status: Mapped[str] = mapped_column(String(32), nullable=False, default="ready")
    taxonomy_version: Mapped[str] = mapped_column(String(16), nullable=False)
    ruleset_version: Mapped[str] = mapped_column(String(16), nullable=False)
    engine_version: Mapped[str] = mapped_column(String(32), nullable=False)
    inputs_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    input_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    findings: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    limitations: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    __table_args__ = (
        Index("ix_snapshot_user_generated", "user_id", "generated_at", "id"),
        Index("ix_snapshot_user_digest", "user_id", "inputs_digest"),
    )


class Recommendation(UUIDPrimaryKey, Base):
    """Versioned immutable action generated from one immutable snapshot."""

    __tablename__ = "recommendations"
    snapshot_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("assessment_snapshots.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    skill_key: Mapped[str] = mapped_column(String(96), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False)
    problem: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_refs: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    prioritization_reason: Mapped[str] = mapped_column(Text, nullable=False)
    action: Mapped[str] = mapped_column(Text, nullable=False)
    expected_outcome: Mapped[str] = mapped_column(Text, nullable=False)
    completion_rule: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    template_version: Mapped[str] = mapped_column(String(16), nullable=False)
    __table_args__ = (
        CheckConstraint(
            "type IN ('assess_first', 'close_gap', 'reverify', 'resolve_conflict', 'corroborate')",
            name="ck_recommendation_type",
        ),
        CheckConstraint("priority > 0", name="ck_recommendation_priority_positive"),
        UniqueConstraint("snapshot_id", "priority", name="uq_recommendation_snapshot_priority"),
        Index("ix_recommendation_user_snapshot", "user_id", "snapshot_id", "active"),
    )


class RecommendationProgress(UUIDPrimaryKey, Base):
    """Append-only user and system events for an owned recommendation."""

    __tablename__ = "recommendation_progress"
    recommendation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("recommendations.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    event: Mapped[str] = mapped_column(String(24), nullable=False)
    note: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    __table_args__ = (
        CheckConstraint(
            "event IN ('started', 'marked_done', 'dismissed', 'reopened', 'auto_verified')",
            name="ck_recommendation_progress_event",
        ),
        Index("ix_recommendation_progress_created", "recommendation_id", "created_at", "id"),
    )
