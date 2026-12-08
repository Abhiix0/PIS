"""Authenticated assessment snapshot API."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, field_serializer
from sqlalchemy import select
from sqlalchemy.orm import Session

from nexgauge.core.db import get_session
from nexgauge.core.errors import NotFoundError, ValidationError
from nexgauge.evidence.catalog import get_skills
from nexgauge.identity.auth import Principal, current_principal
from nexgauge.snapshots.comparison import compare_snapshots
from nexgauge.snapshots.models import AssessmentSnapshot, Recommendation, RecommendationProgress
from nexgauge.snapshots.service import generate, get_owned

router = APIRouter(prefix="/api/v1/snapshots", tags=["assessments"])


class EvidenceReferenceRead(BaseModel):
    id: str
    source: str
    evidence_type: str
    strength_class: str
    availability: str
    collected_at: datetime
    freshness: str
    provenance: str


class SkillFindingRead(BaseModel):
    skill_key: str
    skill_label: str
    category: Literal[
        "evidence_supported",
        "demonstrated_gap",
        "declared_unverified",
        "contextual_signal",
        "insufficient_evidence",
        "requires_validation",
    ]
    capability: str
    evidence_status: str
    confidence: Literal["low", "medium", "high"]
    gap_status: Literal["met", "gap", "unknown", "unreliable"]
    gap_size: int | None
    target_level: int
    criticality: str
    ceiling: int
    declaration_status: Literal["declared", "missing"]
    target_exceeds_ceiling: bool
    declared_level: int | None
    observed_signal_count: int
    stale_evidence_count: int
    assessment_repeated: bool
    explanation: str
    evidence_refs: list[EvidenceReferenceRead]
    limitations: list[str]
    rule_ids: list[str]


class SnapshotRead(BaseModel):
    id: uuid.UUID
    direction_key: str | None
    assessment_status: Literal["ready", "insufficient_profile"]
    taxonomy_version: str
    ruleset_version: str
    engine_version: str
    inputs_digest: str
    generated_at: datetime
    findings: list[SkillFindingRead]
    limitations: list[str]

    @field_serializer("generated_at")
    def serialize_generated_at(self, value: datetime) -> datetime:
        return value.astimezone(UTC)


class SnapshotPage(BaseModel):
    items: list[SnapshotRead]
    next_cursor: str | None


class SnapshotComparisonRead(BaseModel):
    from_snapshot_id: uuid.UUID
    to_snapshot_id: uuid.UUID
    comparable: bool
    disclosures: list[str]
    skills: list[dict[str, object]]
    completed_recommendations: list[dict[str, object]]


def _read(row: AssessmentSnapshot) -> SnapshotRead:
    return SnapshotRead.model_validate(row, from_attributes=True)


@router.post("", response_model=SnapshotRead)
def create_snapshot(
    response: Response,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> SnapshotRead:
    row, created = generate(db, principal.user_id)
    response.status_code = 201 if created else 200
    return _read(row)


@router.get("/latest", response_model=SnapshotRead)
def latest_snapshot(
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> SnapshotRead:
    row = db.scalar(
        select(AssessmentSnapshot)
        .where(AssessmentSnapshot.user_id == principal.user_id)
        .order_by(AssessmentSnapshot.generated_at.desc(), AssessmentSnapshot.id.desc())
        .limit(1)
    )
    if row is None:
        raise NotFoundError("No assessment snapshot exists yet.")
    return _read(row)


@router.get("", response_model=SnapshotPage)
def list_snapshots(
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: uuid.UUID | None = None,
) -> SnapshotPage:
    statement = select(AssessmentSnapshot).where(AssessmentSnapshot.user_id == principal.user_id)
    if cursor:
        cursor_row = get_owned(db, principal.user_id, cursor)
        if cursor_row is None:
            raise NotFoundError("The history cursor was not found.")
        statement = statement.where(
            (AssessmentSnapshot.generated_at < cursor_row.generated_at)
            | (
                (AssessmentSnapshot.generated_at == cursor_row.generated_at)
                & (AssessmentSnapshot.id < cursor_row.id)
            )
        )
    rows = db.scalars(
        statement.order_by(
            AssessmentSnapshot.generated_at.desc(), AssessmentSnapshot.id.desc()
        ).limit(limit + 1)
    ).all()
    more = len(rows) > limit
    items = rows[:limit]
    return SnapshotPage(
        items=[_read(row) for row in items],
        next_cursor=str(items[-1].id) if more and items else None,
    )


@router.get("/compare", response_model=SnapshotComparisonRead)
def compare(
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
    from_id: Annotated[uuid.UUID, Query(alias="from")],
    to_id: Annotated[uuid.UUID, Query(alias="to")],
) -> SnapshotComparisonRead:
    earlier = get_owned(db, principal.user_id, from_id)
    later = get_owned(db, principal.user_id, to_id)
    if earlier is None or later is None:
        raise NotFoundError("Assessment snapshot was not found.")
    if (earlier.generated_at, earlier.id) >= (later.generated_at, later.id):
        raise ValidationError("The from snapshot must precede the to snapshot.")
    comparison = compare_snapshots(
        earlier,
        later,
        tuple(row["key"] for row in get_skills()),
    )
    progress_events = db.execute(
        select(Recommendation, RecommendationProgress)
        .join(RecommendationProgress, RecommendationProgress.recommendation_id == Recommendation.id)
        .where(
            Recommendation.user_id == principal.user_id,
            RecommendationProgress.user_id == principal.user_id,
            RecommendationProgress.created_at > earlier.generated_at,
            RecommendationProgress.created_at <= later.generated_at,
        )
        .order_by(RecommendationProgress.created_at, RecommendationProgress.id)
    ).all()
    latest_progress = {
        recommendation.id: (recommendation, event) for recommendation, event in progress_events
    }
    comparison["completed_recommendations"] = [
        {
            "recommendation_id": recommendation.id,
            "skill_key": recommendation.skill_key,
            "type": recommendation.type,
            "completion": event.event,
            "created_at": event.created_at,
        }
        for recommendation, event in latest_progress.values()
        if event.event in {"marked_done", "auto_verified"}
    ]
    return SnapshotComparisonRead.model_validate(comparison)


@router.get("/{snapshot_id}", response_model=SnapshotRead)
def snapshot_detail(
    snapshot_id: uuid.UUID,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> SnapshotRead:
    row = get_owned(db, principal.user_id, snapshot_id)
    if row is None:
        raise NotFoundError("Assessment snapshot was not found.")
    return _read(row)


@router.get("/{snapshot_id}/skills/{skill_key}", response_model=SkillFindingRead)
def snapshot_skill(
    snapshot_id: uuid.UUID,
    skill_key: str,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> SkillFindingRead:
    row = get_owned(db, principal.user_id, snapshot_id)
    if row is None:
        raise NotFoundError("Assessment snapshot was not found.")
    finding = next((item for item in row.findings if item["skill_key"] == skill_key), None)
    if finding is None:
        raise NotFoundError("Skill finding was not found in this snapshot.")
    return SkillFindingRead.model_validate(finding)
