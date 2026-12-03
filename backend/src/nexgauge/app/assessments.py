"""Authenticated assessment modules, attempts, responses and submission."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from nexgauge.assessments.models import AssessmentAttempt, AttemptResult
from nexgauge.assessments.schemas import (
    AbandonedAttemptRead,
    AssessmentModuleRead,
    AttemptListRead,
    AttemptRead,
    AttemptResultRead,
    InProgressAttemptRead,
    InProgressItemRead,
    ResponseInput,
    SubmittedAttemptRead,
    SubmittedItemRead,
)
from nexgauge.assessments.service import (
    abandon,
    create_or_resume,
    get_attempt,
    items_for_attempt,
    list_attempts,
    module_status,
    save_response,
    submit,
)
from nexgauge.core.db import get_session
from nexgauge.identity.auth import Principal, current_principal

router = APIRouter(prefix="/api/v1", tags=["assessments"])


def _read_attempt(db: Session, attempt: AssessmentAttempt) -> dict[str, Any]:
    rows = items_for_attempt(db, attempt.id)
    if attempt.status == "submitted":
        items = [
            SubmittedItemRead(
                id=item.id,
                position=attempt_item.position,
                skill_key=item.skill_key,
                level=item.level,
                kind=item.kind,
                stem=item.stem,
                options=item.options,
                response=attempt_item.response,
                is_correct=bool(attempt_item.is_correct),
                explanation=item.explanation,
            )
            for attempt_item, item in rows
        ]
        results = db.scalars(
            select(AttemptResult)
            .where(AttemptResult.attempt_id == attempt.id)
            .order_by(AttemptResult.skill_key)
        ).all()
        return SubmittedAttemptRead(
            id=attempt.id,
            module_key=attempt.module_key,
            bank_version=attempt.bank_version,
            status="submitted",
            repeated_items=attempt.repeated_items,
            started_at=attempt.started_at,
            submitted_at=attempt.submitted_at,
            items=items,
            results=[
                AttemptResultRead.model_validate(row, from_attributes=True) for row in results
            ],
        ).model_dump(mode="json")
    if attempt.status == "abandoned":
        return AbandonedAttemptRead(
            id=attempt.id,
            module_key=attempt.module_key,
            bank_version=attempt.bank_version,
            status="abandoned",
            repeated_items=attempt.repeated_items,
            started_at=attempt.started_at,
            items=[
                InProgressItemRead(
                    id=item.id,
                    position=attempt_item.position,
                    skill_key=item.skill_key,
                    level=item.level,
                    kind=item.kind,
                    stem=item.stem,
                    options=item.options,
                    response=attempt_item.response,
                )
                for attempt_item, item in rows
            ],
        ).model_dump(mode="json")
    return InProgressAttemptRead(
        id=attempt.id,
        module_key=attempt.module_key,
        bank_version=attempt.bank_version,
        status="in_progress",
        repeated_items=attempt.repeated_items,
        started_at=attempt.started_at,
        items=[
            InProgressItemRead(
                id=item.id,
                position=attempt_item.position,
                skill_key=item.skill_key,
                level=item.level,
                kind=item.kind,
                stem=item.stem,
                options=item.options,
                response=attempt_item.response,
            )
            for attempt_item, item in rows
        ],
    ).model_dump(mode="json")


@router.get("/assessment-modules", response_model=list[AssessmentModuleRead])
def get_modules(
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> list[dict[str, Any]]:
    return module_status(db, principal.user_id)


@router.post("/assessment-modules/{module_key}/attempts", response_model=AttemptRead)
def start_attempt(
    module_key: str,
    response: Response,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> dict[str, Any]:
    attempt, created = create_or_resume(db, principal.user_id, module_key.upper())
    response.status_code = 201 if created else 200
    return _read_attempt(db, attempt)


@router.get("/attempts", response_model=AttemptListRead)
def get_attempts(
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> dict[str, Any]:
    return {"items": [_read_attempt(db, row) for row in list_attempts(db, principal.user_id)]}


@router.get("/attempts/{attempt_id}", response_model=AttemptRead)
def get_attempt_route(
    attempt_id: uuid.UUID,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> dict[str, Any]:
    return _read_attempt(db, get_attempt(db, principal.user_id, attempt_id))


@router.put("/attempts/{attempt_id}/responses/{item_id}", response_model=AttemptRead)
def put_response(
    attempt_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: ResponseInput,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> dict[str, Any]:
    attempt = save_response(db, principal.user_id, attempt_id, item_id, payload.response)
    return _read_attempt(db, attempt)


@router.post("/attempts/{attempt_id}/submit", response_model=AttemptRead)
def submit_attempt(
    attempt_id: uuid.UUID,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> dict[str, Any]:
    return _read_attempt(db, submit(db, principal.user_id, attempt_id))


@router.post("/attempts/{attempt_id}/abandon", response_model=AttemptRead)
def abandon_attempt(
    attempt_id: uuid.UUID,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> dict[str, Any]:
    attempt = abandon(db, principal.user_id, attempt_id)
    return {
        "id": attempt.id,
        "module_key": attempt.module_key,
        "bank_version": attempt.bank_version,
        "status": attempt.status,
        "repeated_items": attempt.repeated_items,
        "started_at": attempt.started_at,
        "items": [],
    }
