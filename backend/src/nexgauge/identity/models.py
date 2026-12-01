"""ORM model for `users` (identity)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, String, text
from sqlalchemy.orm import Mapped, mapped_column

from nexgauge.core.base import TimestampMixin, UUIDPrimaryKey
from nexgauge.core.db import Base


class User(UUIDPrimaryKey, TimestampMixin, Base):
    __tablename__ = "users"

    auth_subject: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    status: Mapped[str] = mapped_column(String(32), server_default=text("'active'"), nullable=False)
    sessions_valid_after: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )

    __table_args__ = (CheckConstraint("status IN ('active', 'suspended')", name="status_values"),)
