"""Immutable, owner-scoped assessment snapshots."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, func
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
