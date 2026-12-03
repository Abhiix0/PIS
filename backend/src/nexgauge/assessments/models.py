"""Versioned assessment banks, attempts and immutable scoring results."""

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


class AssessmentItem(UUIDPrimaryKey, Base):
    __tablename__ = "assessment_items"
    item_key: Mapped[str] = mapped_column(String(128), nullable=False)
    bank_version: Mapped[str] = mapped_column(String(32), nullable=False)
    module_key: Mapped[str] = mapped_column(String(2), nullable=False)
    skill_key: Mapped[str] = mapped_column(String(96), nullable=False)
    level: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    stem: Mapped[str] = mapped_column(Text, nullable=False)
    options: Mapped[list[dict[str, str]] | None] = mapped_column(JSON)
    answer_key: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    review: Mapped[str] = mapped_column(String(16), nullable=False)
    __table_args__ = (
        UniqueConstraint("bank_version", "item_key", name="uq_assessment_bank_item"),
        Index("ix_assessment_item_group", "bank_version", "module_key", "skill_key", "level"),
    )


class AssessmentAttempt(UUIDPrimaryKey, Base):
    __tablename__ = "assessment_attempts"
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    module_key: Mapped[str] = mapped_column(String(2), nullable=False)
    bank_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="in_progress")
    repeated_items: Mapped[bool] = mapped_column(default=False, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        Index(
            "uq_assessment_attempt_in_progress",
            "user_id",
            "module_key",
            unique=True,
            postgresql_where=(status == "in_progress"),
        ),
        Index("ix_assessment_attempt_user_started", "user_id", "started_at"),
    )


class AttemptItem(UUIDPrimaryKey, Base):
    __tablename__ = "attempt_items"
    attempt_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("assessment_attempts.id", ondelete="CASCADE"), nullable=False
    )
    item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("assessment_items.id", ondelete="RESTRICT"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    response: Mapped[Any | None] = mapped_column(JSON)
    is_correct: Mapped[bool | None] = mapped_column()
    __table_args__ = (
        UniqueConstraint("attempt_id", "item_id", name="uq_attempt_item"),
        UniqueConstraint("attempt_id", "position", name="uq_attempt_position"),
        Index("ix_attempt_items_item_id", "item_id"),
    )


class AttemptResult(UUIDPrimaryKey, Base):
    __tablename__ = "attempt_results"
    attempt_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("assessment_attempts.id", ondelete="CASCADE"), nullable=False
    )
    skill_key: Mapped[str] = mapped_column(String(96), nullable=False)
    l1_correct: Mapped[int] = mapped_column(Integer, nullable=False)
    l1_total: Mapped[int] = mapped_column(Integer, nullable=False)
    l1_answered: Mapped[int] = mapped_column(Integer, nullable=False)
    l2_correct: Mapped[int] = mapped_column(Integer, nullable=False)
    l2_total: Mapped[int] = mapped_column(Integer, nullable=False)
    l2_answered: Mapped[int] = mapped_column(Integer, nullable=False)
    level: Mapped[int | None] = mapped_column(Integer)
    result_status: Mapped[str] = mapped_column(String(24), nullable=False)
    __table_args__ = (UniqueConstraint("attempt_id", "skill_key", name="uq_attempt_result_skill"),)
