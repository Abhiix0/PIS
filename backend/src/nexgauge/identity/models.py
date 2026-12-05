"""ORM model for `users` (identity)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from nexgauge.core.base import TimestampMixin, UUIDPrimaryKey
from nexgauge.core.db import Base


class User(UUIDPrimaryKey, TimestampMixin, Base):
    __tablename__ = "users"

    auth_issuer: Mapped[str | None] = mapped_column(String(512), nullable=True)
    auth_subject: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    status: Mapped[str] = mapped_column(String(32), server_default=text("'active'"), nullable=False)
    sessions_valid_after: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )
    research_consent: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )

    __table_args__ = (
        CheckConstraint("status IN ('active', 'suspended', 'deleted')", name="status_values"),
        UniqueConstraint("auth_issuer", "auth_subject", name="uq_users_identity_issuer_subject"),
    )
