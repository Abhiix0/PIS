"""Owner-scoped privacy export, consent and immediate account deletion."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel
from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from nexgauge.assessments.models import AssessmentAttempt, AttemptItem, AttemptResult
from nexgauge.audit.models import AuditEvent
from nexgauge.core.db import get_session
from nexgauge.evidence.models import (
    EvidenceItem,
    EvidenceSkill,
    Integration,
    Project,
    ProjectCriterionClaim,
    ProjectSkill,
    SyncRun,
)
from nexgauge.identity.auth import Principal, current_principal
from nexgauge.identity.models import User
from nexgauge.profiles.models import Profile
from nexgauge.projects.models import ProjectCriterionResult, ProjectVerificationRun
from nexgauge.snapshots.models import AssessmentSnapshot, Recommendation, RecommendationProgress

router = APIRouter(prefix="/api/v1/me", tags=["privacy"])


class ResearchConsent(BaseModel):
    research: bool


class ResearchConsentRead(BaseModel):
    research_consent: bool


class DeletionConfirmation(BaseModel):
    confirmation: Literal["DELETE"]


def _json(value: Any) -> Any:
    if isinstance(value, (datetime,)):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, dict):
        return {str(k): _json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json(v) for v in value]
    return value


def _rows(db: Session, model: Any, **filters: Any) -> list[dict[str, Any]]:
    rows: Sequence[Any] = db.scalars(select(model).filter_by(**filters)).all()
    return [
        {column.name: _json(getattr(row, column.name)) for column in model.__table__.columns}
        for row in rows
    ]


def _related(db: Session, model: Any, column: Any, ids: list[UUID]) -> list[dict[str, Any]]:
    if not ids:
        return []
    rows: Sequence[Any] = db.scalars(select(model).where(column.in_(ids))).all()
    return [{c.name: _json(getattr(row, c.name)) for c in model.__table__.columns} for row in rows]


@router.get("/privacy", response_model=ResearchConsentRead)
def get_privacy(
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> ResearchConsentRead:
    user = db.get(User, principal.user_id)
    return ResearchConsentRead(research_consent=bool(user and user.research_consent))


@router.put("/privacy", response_model=ResearchConsentRead)
def update_privacy(
    payload: ResearchConsent,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> ResearchConsentRead:
    user = db.scalar(select(User).where(User.id == principal.user_id).with_for_update())
    if user is None:
        raise HTTPException(status_code=404, detail="Account was not found.")
    if user.research_consent != payload.research:
        user.research_consent = payload.research
        db.add(
            AuditEvent(
                actor_user_id=user.id,
                action="consent.research_granted"
                if payload.research
                else "consent.research_revoked",
                target_type="research_consent",
            )
        )
    return ResearchConsentRead(research_consent=user.research_consent)


@router.get("/export")
def export_my_data(
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> JSONResponse:
    user = db.get(User, principal.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Account was not found.")
    profile = db.get(Profile, user.id)
    projects = db.scalars(select(Project).where(Project.user_id == user.id)).all()
    project_ids = [row.id for row in projects]
    attempt_ids = list(
        db.scalars(select(AssessmentAttempt.id).where(AssessmentAttempt.user_id == user.id)).all()
    )
    recommendation_ids = list(
        db.scalars(select(Recommendation.id).where(Recommendation.user_id == user.id)).all()
    )
    evidence = [
        {c.name: _json(getattr(row, c.name)) for c in EvidenceItem.__table__.columns}
        for row in db.scalars(select(EvidenceItem).where(EvidenceItem.user_id == user.id)).all()
        if row.source != "test_fixture" and not row.provenance.get("synthetic", False)
    ]
    evidence_ids = [UUID(row["id"]) for row in evidence]
    project_runs = _related(
        db, ProjectVerificationRun, ProjectVerificationRun.project_id, project_ids
    )
    verification_ids = [row["id"] for row in project_runs]
    body = {
        "schema_version": 1,
        "exported_at": datetime.now(UTC).isoformat(),
        "account": {
            "id": str(user.id),
            "email": user.email,
            "created_at": user.created_at.isoformat(),
            "research_consent": user.research_consent,
        },
        "profile": (
            {c.name: _json(getattr(profile, c.name)) for c in Profile.__table__.columns}
            if profile
            else None
        ),
        "integrations": _rows(db, Integration, user_id=user.id),
        "sync_runs": _rows(db, SyncRun, user_id=user.id),
        "evidence": evidence,
        "evidence_skills": _related(db, EvidenceSkill, EvidenceSkill.evidence_id, evidence_ids),
        "projects": [
            {c.name: _json(getattr(row, c.name)) for c in Project.__table__.columns}
            for row in projects
        ],
        "project_skills": _related(db, ProjectSkill, ProjectSkill.project_id, project_ids),
        "project_criterion_claims": _related(
            db, ProjectCriterionClaim, ProjectCriterionClaim.project_id, project_ids
        ),
        "project_verification_runs": project_runs,
        "project_criterion_results": _related(
            db, ProjectCriterionResult, ProjectCriterionResult.run_id, verification_ids
        ),
        "attempts": _rows(db, AssessmentAttempt, user_id=user.id),
        "attempt_items": _related(db, AttemptItem, AttemptItem.attempt_id, attempt_ids),
        "attempt_results": _related(db, AttemptResult, AttemptResult.attempt_id, attempt_ids),
        "assessment_snapshots": _rows(db, AssessmentSnapshot, user_id=user.id),
        "recommendations": _rows(db, Recommendation, user_id=user.id),
        "recommendation_progress": _related(
            db, RecommendationProgress, RecommendationProgress.recommendation_id, recommendation_ids
        ),
    }
    # Export responses but never shared question-bank answer keys.
    return JSONResponse(
        content=jsonable_encoder(body), headers={"Cache-Control": "no-store", "Pragma": "no-cache"}
    )


@router.post("/data-requests/deletion", status_code=204)
def delete_account(
    payload: DeletionConfirmation,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
    confirm: bool = Query(...),
) -> Response:
    if not confirm:
        raise HTTPException(status_code=422, detail="Explicit deletion confirmation is required.")
    user = db.scalar(select(User).where(User.id == principal.user_id).with_for_update())
    if user is None or user.status != "active":
        raise HTTPException(status_code=404, detail="Account was not found.")
    db.execute(text("SET LOCAL nexgauge.allow_user_delete = 'on'"))
    owner = user.id
    # Delete the owned roots while immutable-history triggers are in controlled mode.
    for model in (
        RecommendationProgress,
        Recommendation,
        AssessmentSnapshot,
        AssessmentAttempt,
        Integration,
        EvidenceItem,
        Project,
        Profile,
    ):
        db.execute(delete(model).where(model.user_id == owner))
    user.status = "deleted"
    user.email = None
    user.research_consent = False
    user.sessions_valid_after = datetime.now(UTC)
    db.add(AuditEvent(actor_user_id=owner, action="account.deleted", target_type="account"))
    return Response(status_code=204, headers={"Cache-Control": "no-store"})
