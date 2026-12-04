"""Authenticated recommendation reads and progress transitions."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from nexgauge.core.db import get_session
from nexgauge.core.errors import NotFoundError
from nexgauge.identity.auth import Principal, current_principal
from nexgauge.progress.service import current_state, list_events, record_user_event
from nexgauge.recommendations.schemas import (
    ProgressEventInput,
    ProgressEventRead,
    RecommendationListRead,
    RecommendationRead,
)
from nexgauge.snapshots.models import AssessmentSnapshot, Recommendation

router = APIRouter(prefix="/api/v1", tags=["recommendations"])


def _read(db: Session, item: Recommendation) -> RecommendationRead:
    events = list_events(db, item.id)
    return RecommendationRead(
        id=item.id,
        snapshot_id=item.snapshot_id,
        type=item.type,
        skill_key=item.skill_key,
        priority=item.priority,
        active=item.active,
        status=current_state(events),
        problem=item.problem,
        evidence_refs=item.evidence_refs,
        prioritization_reason=item.prioritization_reason,
        action=item.action,
        expected_outcome=item.expected_outcome,
        completion_rule=item.completion_rule,
        template_version=item.template_version,
        progress=[
            ProgressEventRead.model_validate(event, from_attributes=True) for event in events
        ],
    )


@router.get("/recommendations", response_model=RecommendationListRead)
def list_recommendations(
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
    snapshot_id: Annotated[uuid.UUID | None, Query(alias="snapshot")] = None,
    active: bool | None = None,
) -> RecommendationListRead:
    if snapshot_id is None:
        snapshot = db.scalar(
            select(AssessmentSnapshot)
            .where(AssessmentSnapshot.user_id == principal.user_id)
            .order_by(AssessmentSnapshot.generated_at.desc(), AssessmentSnapshot.id.desc())
            .limit(1)
        )
    else:
        snapshot = db.scalar(
            select(AssessmentSnapshot).where(
                AssessmentSnapshot.id == snapshot_id,
                AssessmentSnapshot.user_id == principal.user_id,
            )
        )
    if snapshot is None:
        raise NotFoundError("Assessment snapshot was not found.")
    statement = select(Recommendation).where(
        Recommendation.user_id == principal.user_id,
        Recommendation.snapshot_id == snapshot.id,
    )
    if active is not None:
        statement = statement.where(Recommendation.active.is_(active))
    rows = db.scalars(statement.order_by(Recommendation.priority)).all()
    return RecommendationListRead(
        snapshot_id=snapshot.id,
        items=[_read(db, item) for item in rows],
    )


@router.post("/recommendations/{recommendation_id}/progress", response_model=RecommendationRead)
def add_progress(
    recommendation_id: uuid.UUID,
    payload: ProgressEventInput,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> RecommendationRead:
    record_user_event(
        db,
        principal.user_id,
        recommendation_id,
        payload.event,
        payload.note,
    )
    item = db.scalar(
        select(Recommendation).where(
            Recommendation.id == recommendation_id,
            Recommendation.user_id == principal.user_id,
        )
    )
    if item is None:
        raise NotFoundError("Recommendation was not found.")
    return _read(db, item)
