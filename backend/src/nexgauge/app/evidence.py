"""Authenticated API for declared skills, public GitHub observations and project claims."""

from __future__ import annotations

import json
import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from nexgauge.core.db import get_session
from nexgauge.core.errors import (
    ConflictError,
    NotFoundError,
    RateLimitError,
    UpstreamUnavailableError,
)
from nexgauge.evidence.catalog import get_skills
from nexgauge.evidence.models import (
    EvidenceItem,
    EvidenceSkill,
    Integration,
    Project,
    ProjectCriterionClaim,
    ProjectSkill,
    SyncRun,
)
from nexgauge.evidence.schemas import (
    ConnectGitHub,
    DeclarationsInput,
    EvidenceRead,
    IntegrationRead,
    ProjectInput,
    ProjectRead,
    SkillRead,
    SyncRead,
)
from nexgauge.identity.auth import Principal, current_principal
from nexgauge.integrations.github import GitHubFailure, collect

router = APIRouter(prefix="/api/v1", tags=["evidence"])


def _skill_keys() -> set[str]:
    return {row["key"] for row in get_skills()}


def _evidence_read(db: Session, item: EvidenceItem) -> EvidenceRead:
    keys = list(
        db.scalars(select(EvidenceSkill.skill_key).where(EvidenceSkill.evidence_id == item.id))
    )
    return EvidenceRead(
        id=item.id,
        source=item.source,
        evidence_type=item.evidence_type,
        strength_class=item.strength_class,
        provenance=item.provenance,
        payload=item.payload,
        availability=item.availability,
        collected_at=item.collected_at,
        fresh_until=item.fresh_until,
        skill_keys=keys,
    )


def _project_read(db: Session, item: Project) -> ProjectRead:
    return ProjectRead(
        id=item.id,
        title=item.title,
        description=item.description,
        reference=item.reference,
        skill_keys=list(
            db.scalars(select(ProjectSkill.skill_key).where(ProjectSkill.project_id == item.id))
        ),
        contributions=item.contributions,
        verification_status=item.verification_status,
        repository=item.repository,
        pinned_sha=item.pinned_sha,
        rubric_version=item.rubric_version,
        owner_verified=item.owner_verified,
        evaluated_at=item.evaluated_at,
        submitted_at=item.submitted_at,
        updated_at=item.updated_at,
    )


@router.get("/taxonomy/skills", response_model=list[SkillRead])
def skills(_: Annotated[Principal, Depends(current_principal)]) -> list[SkillRead]:
    return [SkillRead(**{k: row[k] for k in SkillRead.model_fields}) for row in get_skills()]


@router.get("/me/declarations", response_model=list[EvidenceRead])
def declarations(
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> list[EvidenceRead]:
    rows = db.scalars(
        select(EvidenceItem)
        .where(
            EvidenceItem.user_id == principal.user_id,
            EvidenceItem.source == "self_report",
            EvidenceItem.withdrawn_at.is_(None),
        )
        .order_by(EvidenceItem.collected_at.desc())
    ).all()
    latest: dict[str, EvidenceItem] = {}
    for row in rows:
        key = row.payload.get("skill_key")
        if isinstance(key, str) and key not in latest:
            latest[key] = row
    return [_evidence_read(db, row) for row in latest.values()]


@router.put("/me/declarations", response_model=list[EvidenceRead])
def put_declarations(
    payload: DeclarationsInput,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> list[EvidenceRead]:
    allowed = _skill_keys()
    if len({row.skill_key for row in payload.items}) != len(payload.items) or any(
        row.skill_key not in allowed for row in payload.items
    ):
        raise HTTPException(
            status_code=422, detail="Declarations must contain unique supported skill keys."
        )
    now = datetime.now(UTC)
    result = []
    existing = db.scalars(
        select(EvidenceItem).where(
            EvidenceItem.user_id == principal.user_id,
            EvidenceItem.source == "self_report",
            EvidenceItem.withdrawn_at.is_(None),
        )
    ).all()
    latest: dict[str, EvidenceItem] = {}
    for row in existing:
        key = row.payload.get("skill_key")
        if isinstance(key, str) and key not in latest:
            latest[key] = row
    submitted = {item.skill_key for item in payload.items}
    for skill_key, row in latest.items():
        if skill_key not in submitted:
            row.withdrawn_at = now
    for item in payload.items:
        prior = latest.get(item.skill_key)
        ev = EvidenceItem(
            user_id=principal.user_id,
            source="self_report",
            evidence_type="skill_declaration",
            strength_class="declared",
            source_key=f"declaration:{item.skill_key}:{uuid.uuid4()}",
            provenance={"source": "user_self_assessment", "method": "structured_self_report"},
            payload={"skill_key": item.skill_key, "level": item.level},
            availability="available",
            collected_at=now,
            supersedes_id=prior.id if prior else None,
        )
        if prior:
            prior.withdrawn_at = now
        db.add(ev)
        db.flush()
        db.add(EvidenceSkill(evidence_id=ev.id, skill_key=item.skill_key, relation="declares"))
        result.append(ev)
    db.flush()
    return [_evidence_read(db, row) for row in result]


@router.get("/integrations", response_model=dict[str, list[IntegrationRead]])
def integrations(
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> dict[str, list[IntegrationRead]]:
    rows = db.scalars(select(Integration).where(Integration.user_id == principal.user_id)).all()
    return {"items": [IntegrationRead.model_validate(row) for row in rows]}


def _invalidate_github(db: Session, integration: Integration) -> None:
    db.execute(
        update(SyncRun)
        .where(SyncRun.integration_id == integration.id, SyncRun.status == "running")
        .values(
            status="failed",
            safe_error_code="github_connection_changed",
            completed_at=datetime.now(UTC),
        )
    )
    db.execute(
        update(EvidenceItem)
        .where(EvidenceItem.user_id == integration.user_id, EvidenceItem.source == "github")
        .values(availability="unavailable")
    )


@router.put("/integrations/github", response_model=IntegrationRead)
def connect_github(
    payload: ConnectGitHub,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> Integration:
    try:
        with httpx.Client(
            timeout=httpx.Timeout(connect=3, read=10, write=3, pool=3),
            headers={"Accept": "application/vnd.github+json", "User-Agent": "NexGauge/2.0"},
            follow_redirects=False,
        ) as client:
            deadline = time.monotonic() + 12
            with client.stream(
                "GET", f"https://api.github.com/users/{payload.username}"
            ) as response:
                raw = bytearray()
                if response.is_success:
                    for chunk in response.iter_bytes(chunk_size=8192):
                        if time.monotonic() >= deadline or len(raw) + len(chunk) > 262144:
                            raise UpstreamUnavailableError(
                                "GitHub profile response exceeded its limits."
                            )
                        raw.extend(chunk)
        if response.status_code == 404:
            raise HTTPException(status_code=422, detail="GitHub account was not found.")
        if (
            response.status_code == 429
            or response.status_code == 403
            and response.headers.get("X-RateLimit-Remaining") == "0"
        ):
            retry_after = response.headers.get("Retry-After")
            raise RateLimitError(
                "GitHub rate limit reached.",
                retry_after=int(retry_after) if retry_after and retry_after.isdigit() else None,
            )
        if not response.is_success:
            raise UpstreamUnavailableError("GitHub profile could not be checked.")
        try:
            github_profile = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            raise UpstreamUnavailableError("GitHub returned an invalid profile.") from None
        if not isinstance(github_profile, dict):
            raise UpstreamUnavailableError("GitHub returned an invalid profile.")
        canonical_username = github_profile.get("login")
        if not isinstance(canonical_username, str):
            raise UpstreamUnavailableError("GitHub returned an invalid profile.")
    except (httpx.TimeoutException, httpx.RequestError):
        raise UpstreamUnavailableError("GitHub profile could not be reached.") from None
    row = db.scalar(
        select(Integration)
        .where(Integration.user_id == principal.user_id, Integration.provider == "github")
        .with_for_update()
    )
    if row is None:
        row = Integration(
            user_id=principal.user_id,
            provider="github",
            external_username=canonical_username,
            status="connected",
        )
        db.add(row)
    else:
        if row.external_username.casefold() != canonical_username.casefold():
            _invalidate_github(db, row)
            row.last_attempt_at = row.last_success_at = None
        row.external_username, row.status = canonical_username, "connected"
    db.flush()
    return row


@router.delete("/integrations/github", status_code=204)
def disconnect_github(
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
    delete_data: bool = Query(False),
) -> Response:
    row = db.scalar(
        select(Integration).where(
            Integration.user_id == principal.user_id, Integration.provider == "github"
        )
    )
    if row is None:
        return Response(status_code=204)
    _invalidate_github(db, row)
    row.status = "disconnected"
    if delete_data:
        db.query(EvidenceItem).filter(
            EvidenceItem.user_id == principal.user_id, EvidenceItem.source == "github"
        ).delete(synchronize_session=False)
    return Response(status_code=204)


@router.post("/integrations/github/sync", response_model=SyncRead)
def sync_github(
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> SyncRun:
    integration = db.scalar(
        select(Integration)
        .where(
            Integration.user_id == principal.user_id,
            Integration.provider == "github",
            Integration.status == "connected",
        )
        .with_for_update()
    )
    if integration is None:
        raise NotFoundError("Connect a GitHub account first.")
    running = db.scalar(
        select(SyncRun).where(SyncRun.integration_id == integration.id, SyncRun.status == "running")
    )
    now = datetime.now(UTC)
    if running:
        if now - running.started_at < timedelta(minutes=15):
            raise ConflictError("A GitHub synchronization is already running.")
        running.status = "failed"
        running.safe_error_code = "abandoned"
        running.completed_at = now
    if integration.last_attempt_at and now - integration.last_attempt_at < timedelta(minutes=15):
        raise RateLimitError(
            "A synchronization was attempted recently. Try again after the cooldown.",
            retry_after=max(1, 900 - int((now - integration.last_attempt_at).total_seconds())),
        )
    run = SyncRun(
        user_id=principal.user_id,
        integration_id=integration.id,
        provider="github",
        status="running",
    )
    integration.last_attempt_at = now
    db.add(run)
    db.flush()
    integration_id, run_id, username = integration.id, run.id, integration.external_username
    db.commit()  # persist lock/run state before making bounded upstream requests

    def finalize() -> tuple[Integration, SyncRun]:
        current_integration = db.get(Integration, integration_id, with_for_update=True)
        current_run = db.get(SyncRun, run_id, populate_existing=True)
        if (
            current_integration is None
            or current_run is None
            or current_run.status != "running"
            or current_integration.status != "connected"
        ):
            raise ConflictError("The GitHub connection changed while synchronization was running.")
        return current_integration, current_run

    try:
        profile, records, partial = collect(username)
    except GitHubFailure as exc:
        _, run = finalize()
        run.status, run.safe_error_code, run.completed_at = "failed", exc.code, datetime.now(UTC)
        db.commit()
        if exc.code == "github_rate_limited":
            raise RateLimitError(
                "GitHub rate limit reached.", retry_after=exc.retry_after
            ) from None
        if exc.code == "github_user_not_found":
            raise NotFoundError("The connected GitHub account was not found.") from None
        raise UpstreamUnavailableError(
            "GitHub synchronization failed; existing evidence was retained."
        ) from None
    except Exception:
        _, run = finalize()
        run.status, run.safe_error_code, run.completed_at = (
            "failed",
            "github_unavailable",
            datetime.now(UTC),
        )
        db.commit()
        raise
    integration, run = finalize()
    records = list(records)
    stamp = datetime.now(UTC)
    records.insert(
        0,
        {
            "type": "github_profile",
            "key": "profile",
            "payload": {
                k: profile.get(k)
                for k in (
                    "login",
                    "name",
                    "bio",
                    "company",
                    "location",
                    "public_repos",
                    "followers",
                    "following",
                    "created_at",
                    "updated_at",
                )
            },
            "skills": [],
        },
    )
    provenance = {"provider": "github_public_api", "sync_run_id": str(run.id), "username": username}
    for item in records:
        prior = db.scalar(
            select(EvidenceItem).where(
                EvidenceItem.user_id == principal.user_id,
                EvidenceItem.source_key == f"github:{item['key']}",
            )
        )
        if prior:
            prior.availability = "available"
            prior.payload, prior.provenance, prior.collected_at, prior.fresh_until = (
                item["payload"],
                provenance,
                stamp,
                stamp + timedelta(days=30),
            )
            ev = prior
        else:
            ev = EvidenceItem(
                user_id=principal.user_id,
                source="github",
                source_key=f"github:{item['key']}",
                evidence_type=item["type"],
                strength_class="observed_signal",
                provenance={
                    "provider": "github_public_api",
                    "sync_run_id": str(run.id),
                    "username": username,
                },
                payload=item["payload"],
                availability="available",
                collected_at=stamp,
                fresh_until=stamp + timedelta(days=30),
            )
            db.add(ev)
            db.flush()
            for skill_key in item["skills"]:
                db.add(EvidenceSkill(evidence_id=ev.id, skill_key=skill_key, relation="supports"))
    run.status = "partial" if partial else "succeeded"
    run.records_created = len(records)
    run.records_rejected = 0
    run.safe_error_code = "partial_result" if partial else None
    run.completed_at = stamp
    if not partial:
        integration.last_success_at = stamp
    integration.status = "connected"
    db.commit()
    db.refresh(run)
    return run


@router.get("/sync-runs", response_model=dict[str, list[SyncRead]])
def sync_runs(
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
    provider: str = "github",
    limit: int = Query(20, ge=1, le=100),
) -> dict[str, list[SyncRead]]:
    rows = db.scalars(
        select(SyncRun)
        .where(SyncRun.user_id == principal.user_id, SyncRun.provider == provider)
        .order_by(SyncRun.started_at.desc(), SyncRun.id.desc())
        .limit(limit)
    ).all()
    return {"items": [SyncRead.model_validate(row) for row in rows]}


@router.get("/sync-runs/{run_id}", response_model=SyncRead)
def get_sync_run(
    run_id: uuid.UUID,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> SyncRun:
    row = db.scalar(
        select(SyncRun).where(SyncRun.id == run_id, SyncRun.user_id == principal.user_id)
    )
    if row is None:
        raise NotFoundError("Sync run not found.")
    return row


@router.get("/evidence", response_model=list[EvidenceRead])
def list_evidence(
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
    source: str | None = None,
    limit: int = Query(100, ge=1, le=500),
) -> list[EvidenceRead]:
    query = select(EvidenceItem).where(
        EvidenceItem.user_id == principal.user_id, EvidenceItem.withdrawn_at.is_(None)
    )
    if source:
        query = query.where(EvidenceItem.source == source)
    rows = db.scalars(query.order_by(EvidenceItem.collected_at.desc()).limit(limit)).all()
    return [_evidence_read(db, item) for item in rows]


@router.get("/evidence/{evidence_id}", response_model=EvidenceRead)
def get_evidence(
    evidence_id: uuid.UUID,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> EvidenceRead:
    item = db.scalar(
        select(EvidenceItem).where(
            EvidenceItem.id == evidence_id,
            EvidenceItem.user_id == principal.user_id,
            EvidenceItem.withdrawn_at.is_(None),
        )
    )
    if item is None:
        raise NotFoundError("Evidence item not found.")
    return _evidence_read(db, item)


@router.get("/projects", response_model=list[ProjectRead])
def projects(
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> list[ProjectRead]:
    return [
        _project_read(db, item)
        for item in db.scalars(
            select(Project)
            .where(Project.user_id == principal.user_id)
            .order_by(Project.submitted_at.desc())
        ).all()
    ]


@router.post("/projects", response_model=ProjectRead, status_code=201)
def create_project(
    payload: ProjectInput,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> ProjectRead:
    if (
        len(set(payload.skill_keys)) != len(payload.skill_keys)
        or not set(payload.skill_keys) <= _skill_keys()
    ):
        raise HTTPException(
            status_code=422, detail="Project skills must be unique supported skill keys."
        )
    row = Project(
        user_id=principal.user_id,
        title=payload.title,
        description=payload.description,
        reference=str(payload.reference) if payload.reference else None,
        contributions=payload.contributions,
    )
    db.add(row)
    db.flush()
    db.add_all(ProjectSkill(project_id=row.id, skill_key=key) for key in payload.skill_keys)
    db.flush()
    evidence = EvidenceItem(
        user_id=principal.user_id,
        source="user_submission",
        source_key=f"project:{row.id}:{uuid.uuid4()}",
        evidence_type="project_claim",
        strength_class="declared",
        provenance={"method": "user_submitted", "verification_status": "unverified"},
        payload={
            "project_id": str(row.id),
            "title": row.title,
            "description": row.description,
            "reference": row.reference,
            "contributions": row.contributions,
        },
        availability="available",
        collected_at=row.submitted_at,
    )
    db.add(evidence)
    db.flush()
    db.add_all(
        EvidenceSkill(evidence_id=evidence.id, skill_key=key, relation="declares")
        for key in payload.skill_keys
    )
    db.flush()
    return _project_read(db, row)


@router.get("/projects/{project_id}", response_model=ProjectRead)
def get_project(
    project_id: uuid.UUID,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> ProjectRead:
    row = db.scalar(
        select(Project).where(Project.id == project_id, Project.user_id == principal.user_id)
    )
    if row is None:
        raise NotFoundError("Project evidence not found.")
    return _project_read(db, row)


@router.put("/projects/{project_id}", response_model=ProjectRead)
def update_project(
    project_id: uuid.UUID,
    payload: ProjectInput,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> ProjectRead:
    if (
        len(set(payload.skill_keys)) != len(payload.skill_keys)
        or not set(payload.skill_keys) <= _skill_keys()
    ):
        raise HTTPException(
            status_code=422, detail="Project skills must be unique supported skill keys."
        )
    row = db.scalar(
        select(Project)
        .where(Project.id == project_id, Project.user_id == principal.user_id)
        .with_for_update()
    )
    if row is None:
        raise NotFoundError("Project evidence not found.")
    reference_changed = row.reference != (str(payload.reference) if payload.reference else None)
    row.title, row.description, row.reference, row.contributions = (
        payload.title,
        payload.description,
        str(payload.reference) if payload.reference else None,
        payload.contributions,
    )
    if reference_changed:
        row.repository = None
        row.pinned_sha = None
        row.rubric_version = None
        row.owner_verified = False
        row.verification_status = "unverified"
        row.evaluated_at = None
        db.query(ProjectCriterionClaim).filter(ProjectCriterionClaim.project_id == row.id).delete(
            synchronize_session=False
        )
        now = datetime.now(UTC)
        prior_artifacts = db.scalars(
            select(EvidenceItem).where(
                EvidenceItem.user_id == principal.user_id,
                EvidenceItem.source == "project_verification",
                EvidenceItem.evidence_type == "project_criterion",
                EvidenceItem.withdrawn_at.is_(None),
                EvidenceItem.payload["project_id"].as_string() == str(row.id),
            )
        ).all()
        for artifact in prior_artifacts:
            artifact.withdrawn_at = now
    db.query(ProjectSkill).filter(ProjectSkill.project_id == row.id).delete(
        synchronize_session=False
    )
    db.add_all(ProjectSkill(project_id=row.id, skill_key=key) for key in payload.skill_keys)
    prior = db.scalar(
        select(EvidenceItem)
        .where(
            EvidenceItem.user_id == principal.user_id,
            EvidenceItem.evidence_type == "project_claim",
            EvidenceItem.withdrawn_at.is_(None),
            EvidenceItem.payload["project_id"].as_string() == str(row.id),
        )
        .order_by(EvidenceItem.collected_at.desc())
    )
    if prior:
        now = datetime.now(UTC)
        prior.withdrawn_at = now
        evidence = EvidenceItem(
            user_id=principal.user_id,
            source="user_submission",
            source_key=f"project:{row.id}:{uuid.uuid4()}",
            evidence_type="project_claim",
            strength_class="declared",
            provenance={"method": "user_submitted", "verification_status": "unverified"},
            payload={
                "project_id": str(row.id),
                "title": row.title,
                "description": row.description,
                "reference": row.reference,
                "contributions": row.contributions,
            },
            availability="available",
            collected_at=now,
            supersedes_id=prior.id,
        )
        db.add(evidence)
        db.flush()
        db.add_all(
            EvidenceSkill(evidence_id=evidence.id, skill_key=key, relation="declares")
            for key in payload.skill_keys
        )
    db.flush()
    return _project_read(db, row)


@router.delete("/projects/{project_id}", status_code=204)
def delete_project(
    project_id: uuid.UUID,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> Response:
    row = db.scalar(
        select(Project).where(Project.id == project_id, Project.user_id == principal.user_id)
    )
    if row is None:
        raise NotFoundError("Project evidence not found.")
    evidence = db.scalar(
        select(EvidenceItem)
        .where(
            EvidenceItem.user_id == principal.user_id,
            EvidenceItem.evidence_type == "project_claim",
            EvidenceItem.withdrawn_at.is_(None),
            EvidenceItem.payload["project_id"].as_string() == str(row.id),
        )
        .order_by(EvidenceItem.collected_at.desc())
    )
    if evidence:
        evidence.withdrawn_at = datetime.now(UTC)
    artifacts = db.scalars(
        select(EvidenceItem).where(
            EvidenceItem.user_id == principal.user_id,
            EvidenceItem.source == "project_verification",
            EvidenceItem.evidence_type == "project_criterion",
            EvidenceItem.withdrawn_at.is_(None),
            EvidenceItem.payload["project_id"].as_string() == str(row.id),
        )
    ).all()
    now = datetime.now(UTC)
    for artifact in artifacts:
        artifact.withdrawn_at = now
    db.delete(row)
    return Response(status_code=204)
