"""ORM model for `profiles` (student profile)."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from nexgauge.core.base import TimestampMixin
from nexgauge.core.db import Base


class Profile(TimestampMixin, Base):
    __tablename__ = "profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    display_name: Mapped[str] = mapped_column(String(80), nullable=False)
    institution: Mapped[str | None] = mapped_column(String(160), nullable=True)
    degree_field: Mapped[str | None] = mapped_column(String(120), nullable=True)
    branch: Mapped[str | None] = mapped_column(String(80), nullable=True)
    graduation_year: Mapped[int | None] = mapped_column(nullable=True)
    cgpa: Mapped[Decimal | None] = mapped_column(Numeric(3, 2), nullable=True)
    direction_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    onboarding_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        CheckConstraint("char_length(display_name) BETWEEN 1 AND 80", name="display_name_length"),
        CheckConstraint("branch IS NULL OR char_length(branch) <= 80", name="branch_length"),
        CheckConstraint(
            "institution IS NULL OR char_length(institution) <= 160", name="institution_length"
        ),
        CheckConstraint(
            "degree_field IS NULL OR char_length(degree_field) <= 120", name="degree_field_length"
        ),
        CheckConstraint(
            "graduation_year IS NULL OR graduation_year BETWEEN 2000 AND 2100",
            name="graduation_year_range",
        ),
        CheckConstraint("cgpa IS NULL OR (cgpa >= 0 AND cgpa <= 10)", name="cgpa_range"),
    )
