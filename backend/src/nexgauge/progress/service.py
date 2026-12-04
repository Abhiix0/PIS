"""Owned append-only progress transitions and system evidence verification."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from nexgauge.core.errors import ConflictError, NotFoundError, ValidationError
from nexgauge.snapshots.models import Recommendation, RecommendationProgress

USER_EVENTS = {"started", "marked_done", "dismissed", "reopened"}


def list_events(db: Session, recommendation_id: uuid.UUID) -> list[RecommendationProgress]:
    return list(
        db.scalars(
            select(RecommendationProgress)
            .where(RecommendationProgress.recommendation_id == recommendation_id)
            .order_by(RecommendationProgress.created_at, RecommendationProgress.id)
        ).all()
    )


def current_state(events: list[RecommendationProgress]) -> str:
    if not events:
        return "pending"
    return {
        "started": "started",
        "marked_done": "marked_done",
        "dismissed": "dismissed",
        "reopened": "pending",
        "auto_verified": "auto_verified",
    }[events[-1].event]


def owned_recommendation(
    db: Session, user_id: uuid.UUID, recommendation_id: uuid.UUID, *, lock: bool = False
) -> Recommendation:
    query = select(Recommendation).where(
        Recommendation.id == recommendation_id,
        Recommendation.user_id == user_id,
    )
    if lock:
        query = query.with_for_update()
    recommendation = db.scalar(query)
    if recommendation is None:
        raise NotFoundError("Recommendation was not found.")
    return recommendation


def record_user_event(
    db: Session,
    user_id: uuid.UUID,
    recommendation_id: uuid.UUID,
    event: str,
    note: str | None,
) -> RecommendationProgress:
    if event not in USER_EVENTS:
        raise ValidationError("Progress event must be started, marked_done, dismissed or reopened.")
    recommendation = owned_recommendation(db, user_id, recommendation_id, lock=True)
    history = list_events(db, recommendation.id)
    state = current_state(history)
    if event == "started":
        allowed = state in {"pending", "started"}
        target = "started"
    elif event == "marked_done":
        allowed = state in {"pending", "started", "marked_done"}
        target = "marked_done"
    elif event == "dismissed":
        allowed = state in {"pending", "started", "dismissed"}
        target = "dismissed"
    else:
        allowed = state in {"marked_done", "dismissed", "pending"}
        target = "pending"
    if not allowed:
        raise ConflictError(f"Cannot apply {event} while recommendation status is {state}.")
    if event == "reopened" and state == "pending":
        raise ConflictError(
            "Only a dismissed or manually completed recommendation can be reopened."
        )
    if history and state == target:
        # Adjacent same-state retries are idempotent and do not append duplicates.
        return history[-1]
    row = RecommendationProgress(
        recommendation_id=recommendation.id,
        user_id=user_id,
        event=event,
        note=note.strip() if note and note.strip() else None,
        created_at=datetime.now(UTC),
    )
    db.add(row)
    db.flush()
    return row


def append_auto_verified(
    db: Session,
    recommendation: Recommendation,
    *,
    user_id: uuid.UUID,
    now: datetime | None = None,
) -> RecommendationProgress:
    history = list_events(db, recommendation.id)
    if history and history[-1].event == "auto_verified":
        return history[-1]
    row = RecommendationProgress(
        recommendation_id=recommendation.id,
        user_id=user_id,
        event="auto_verified",
        note=None,
        created_at=now or datetime.now(UTC),
    )
    db.add(row)
    db.flush()
    return row
