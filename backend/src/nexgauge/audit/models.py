"""ORM model for `audit_events` (append-only; no personal data in rows)."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, String, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from nexgauge.core.base import UUIDPrimaryKey
from nexgauge.core.db import Base


class AuditEvent(UUIDPrimaryKey, Base):
    __tablename__ = "audit_events"

    # No FK: audit rows survive account deletion and contain no personal data.
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    target_type: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )
