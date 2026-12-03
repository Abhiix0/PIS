"""Authenticated, bounded public GitHub project verification API."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from nexgauge.assessments.constants import get_assessment_thresholds
from nexgauge.core.db import get_session
from nexgauge.core.errors import (
    ConflictError,
    NotFoundError,
    UpstreamUnavailableError,
    ValidationError,
)
from nexgauge.evidence.models import (
    EvidenceItem,
    EvidenceSkill,
    Integration,
    Project,
    ProjectCriterionClaim,
)
from nexgauge.identity.auth import Principal, current_principal
from nexgauge.projects.github_verifier import (
    ProjectCheckFailure,
    PublicGitHubVerifier,
    parse_github_reference,
)
from nexgauge.projects.models import (
    ProjectCriterionResult,
    ProjectVerificationRun,
)
from nexgauge.projects.rubric import criterion_map, load_rubric, normalize_pointer
from nexgauge.projects.schemas import (
    ProjectClaimsInput,
    ProjectCriterionClaimRead,
    ProjectCriterionResultRead,
    ProjectEvaluationRead,
)

router = APIRouter(prefix="/api/v1", tags=["projects"])


def _owned_project(db: Session, user_id: uuid.UUID, project_id: uuid.UUID) -> Project:
    row = db.scalar(
        select(Project)
        .where(Project.id == project_id, Project.user_id == user_id)
        .with_for_update()
    )
    if row is None:
        raise NotFoundError("Project evidence was not found.")
    return row


def _evaluation_read(db: Session, run: ProjectVerificationRun) -> ProjectEvaluationRead:
    results = db.scalars(
        select(ProjectCriterionResult)
        .where(ProjectCriterionResult.run_id == run.id)
        .order_by(ProjectCriterionResult.criterion_key)
    ).all()
    limitations = [
        "Public GitHub facts establish repository structure, not the student's authorship "
        "or technical mastery.",
        "Heuristic file-shape checks do not assess code quality and cannot establish "
        "proficient capability.",
        "Project claims and repository username matching do not prove identity or "
        "exclusive control of the account.",
    ]
    if not run.owner_verified:
        limitations.append(
            "The repository owner did not match the connected public GitHub username; "
            "no evidence was emitted."
        )
    if run.status == "partial":
        limitations.append(
            "Some bounded GitHub checks were unavailable; prior evidence was retained."
        )
    return ProjectEvaluationRead(
        id=run.id,
        project_id=run.project_id,
        repository=run.repository,
        pinned_sha=run.pinned_sha,
        rubric_version=run.rubric_version,
        owner_verified=run.owner_verified,
        status=run.status,
        evaluated_at=run.evaluated_at,
        results=[
            ProjectCriterionResultRead.model_validate(row, from_attributes=True) for row in results
        ],
        limitations=limitations,
    )


@router.get("/rubrics/project")
def project_rubric(
    _: Annotated[Principal, Depends(current_principal)],
) -> dict[str, Any]:
    return load_rubric()


@router.put("/projects/{project_id}/claims", response_model=list[ProjectCriterionClaimRead])
def put_claims(
    project_id: uuid.UUID,
    payload: ProjectClaimsInput,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> list[ProjectCriterionClaimRead]:
    project = _owned_project(db, principal.user_id, project_id)
    supported = criterion_map()
    keys = [item.criterion_key for item in payload.items]
    if len(keys) != len(set(keys)) or any(key not in supported for key in keys):
        raise ValidationError("Project criterion claims must use unique supported rubric keys.")
    rows: list[ProjectCriterionClaim] = []
    for item in payload.items:
        criterion = supported[item.criterion_key]
        try:
            path = normalize_pointer(item.pointer_path)
        except ValueError as exc:
            raise ValidationError(str(exc)) from None
        if criterion["needs_pointer"] and path is None:
            raise ValidationError(
                f"{item.criterion_key} requires a repository-relative file pointer."
            )
        if (item.start_line is None) != (item.end_line is None):
            raise ValidationError("A line range requires both start_line and end_line.")
        if (
            item.start_line is not None
            and item.end_line is not None
            and (item.end_line < item.start_line or item.end_line - item.start_line > 10_000)
        ):
            raise ValidationError("Project pointer line range is invalid or too large.")
        rows.append(
            ProjectCriterionClaim(
                project_id=project.id,
                criterion_key=item.criterion_key,
                pointer_path=path,
                start_line=item.start_line,
                end_line=item.end_line,
            )
        )
    db.query(ProjectCriterionClaim).filter(ProjectCriterionClaim.project_id == project.id).delete(
        synchronize_session=False
    )
    db.add_all(rows)
    db.flush()
    return [ProjectCriterionClaimRead.model_validate(row, from_attributes=True) for row in rows]


@router.get("/projects/{project_id}/claims", response_model=list[ProjectCriterionClaimRead])
def get_claims(
    project_id: uuid.UUID,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> list[ProjectCriterionClaimRead]:
    project = db.scalar(
        select(Project).where(Project.id == project_id, Project.user_id == principal.user_id)
    )
    if project is None:
        raise NotFoundError("Project evidence was not found.")
    rows = db.scalars(
        select(ProjectCriterionClaim)
        .where(ProjectCriterionClaim.project_id == project.id)
        .order_by(ProjectCriterionClaim.criterion_key)
    ).all()
    return [ProjectCriterionClaimRead.model_validate(row, from_attributes=True) for row in rows]


@router.post("/projects/{project_id}/evaluate", response_model=ProjectEvaluationRead)
def evaluate_project(
    project_id: uuid.UUID,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> ProjectEvaluationRead:
    project = _owned_project(db, principal.user_id, project_id)
    try:
        owner, repo = parse_github_reference(project.reference)
    except ValueError as exc:
        raise ValidationError(str(exc)) from None
    integration = db.scalar(
        select(Integration).where(
            Integration.user_id == principal.user_id,
            Integration.provider == "github",
            Integration.status == "connected",
        )
    )
    if integration is None:
        raise ConflictError("Connect a public GitHub username before verifying a project.")
    claims = {
        row.criterion_key: {
            "pointer_path": row.pointer_path,
            "start_line": row.start_line,
            "end_line": row.end_line,
        }
        for row in db.scalars(
            select(ProjectCriterionClaim).where(ProjectCriterionClaim.project_id == project.id)
        ).all()
    }
    verifier = PublicGitHubVerifier()
    try:
        result = verifier.verify(owner, repo, integration.external_username, claims)
    except ProjectCheckFailure:
        raise UpstreamUnavailableError(
            "Public GitHub project verification is unavailable."
        ) from None
    finally:
        verifier.close()

    now = datetime.now(UTC)
    run = ProjectVerificationRun(
        project_id=project.id,
        repository=result["repository"],
        pinned_sha=result["pinned_sha"],
        rubric_version=load_rubric()["version"],
        owner_verified=result["owner_verified"],
        status=result["status"],
        safe_error_code=result["safe_error_code"],
        evaluated_at=now,
    )
    db.add(run)
    db.flush()
    results_by_skill: dict[str, list[dict[str, Any]]] = {}
    for item in result["results"]:
        criterion_result = ProjectCriterionResult(run_id=run.id, **item)
        db.add(criterion_result)
        if item["outcome"] == "verified" and result["owner_verified"]:
            results_by_skill.setdefault(item["skill_key"], []).append(item)
    db.flush()
    thresholds = get_assessment_thresholds()
    for skill_key, verified in results_by_skill.items():
        level = max(item["level"] for item in verified)
        strongest = [item for item in verified if item["level"] == level]
        method = "D" if any(item["method"] == "D" for item in strongest) else "H"
        prior = db.scalar(
            select(EvidenceItem)
            .join(EvidenceSkill, EvidenceSkill.evidence_id == EvidenceItem.id)
            .where(
                EvidenceItem.user_id == principal.user_id,
                EvidenceItem.evidence_type == "project_criterion",
                EvidenceItem.strength_class == "evaluated_artifact",
                EvidenceItem.withdrawn_at.is_(None),
                EvidenceSkill.skill_key == skill_key,
            )
            .order_by(EvidenceItem.collected_at.desc())
            .limit(1)
        )
        evidence = EvidenceItem(
            user_id=principal.user_id,
            source="project_verification",
            evidence_type="project_criterion",
            source_key=f"project-verification:{run.id}:{skill_key}",
            strength_class="evaluated_artifact",
            provenance={
                "method": method,
                "rubric_version": run.rubric_version,
                "verification_status": "verified",
                "run_id": str(run.id),
                "pinned_sha": run.pinned_sha,
            },
            payload={
                "project_id": str(project.id),
                "skill_key": skill_key,
                "level": level,
                "method": method,
                "heuristic": method == "H",
                "criterion_keys": sorted(item["criterion_key"] for item in strongest),
            },
            availability="available",
            collected_at=now,
            fresh_until=now + timedelta(days=thresholds.artifact_freshness_days),
            supersedes_id=prior.id if prior else None,
        )
        db.add(evidence)
        db.flush()
        db.add(EvidenceSkill(evidence_id=evidence.id, skill_key=skill_key, relation="supports"))
    project.repository = run.repository
    project.pinned_sha = run.pinned_sha
    project.rubric_version = run.rubric_version
    project.owner_verified = run.owner_verified
    project.verification_status = run.status
    project.evaluated_at = now
    db.flush()
    return _evaluation_read(db, run)


@router.get("/projects/{project_id}/verification/latest", response_model=ProjectEvaluationRead)
def latest_project_evaluation(
    project_id: uuid.UUID,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> ProjectEvaluationRead:
    project = db.scalar(
        select(Project).where(Project.id == project_id, Project.user_id == principal.user_id)
    )
    if project is None:
        raise NotFoundError("Project evidence was not found.")
    if project.repository is None or project.pinned_sha is None:
        raise NotFoundError("This project has not been verified against a pinned commit.")
    run = db.scalar(
        select(ProjectVerificationRun)
        .where(ProjectVerificationRun.project_id == project.id)
        .order_by(ProjectVerificationRun.evaluated_at.desc(), ProjectVerificationRun.id.desc())
        .limit(1)
    )
    if run is None or run.pinned_sha != project.pinned_sha:
        raise NotFoundError("This project has no current verification result.")
    return _evaluation_read(db, run)
