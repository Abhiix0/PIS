"""Composition-layer routes joining identity, profile and taxonomy services."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from nexgauge.core.db import get_session
from nexgauge.identity.auth import Principal, current_principal
from nexgauge.identity.models import User
from nexgauge.profiles.models import Profile
from nexgauge.profiles.schemas import (
    DirectionRead,
    MeRead,
    OnboardingRead,
    ProfileInput,
    ProfileRead,
)
from nexgauge.taxonomy.directions import get_directions

router = APIRouter(prefix="/api/v1", tags=["profiles"])


def _owned_profile(db: Session, principal: Principal) -> Profile | None:
    return db.scalar(select(Profile).where(Profile.user_id == principal.user_id))


@router.get("/directions", response_model=list[DirectionRead])
def directions(_: Annotated[Principal, Depends(current_principal)]) -> list[DirectionRead]:
    return [DirectionRead(**item) for item in get_directions()]


@router.get("/me", response_model=MeRead)
def get_me(
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> MeRead:
    user = db.get(User, principal.user_id)
    profile = _owned_profile(db, principal)
    completed = bool(profile and profile.onboarding_completed_at)
    return MeRead(
        user_id=principal.user_id,
        email=user.email if user else None,
        profile=ProfileRead.model_validate(profile) if profile else None,
        onboarding_complete=completed,
    )


@router.put("/me/profile", response_model=ProfileRead)
def put_profile(
    payload: ProfileInput,
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> Profile:
    valid_directions = {item["key"] for item in get_directions()}
    if payload.direction_key is not None and payload.direction_key not in valid_directions:
        raise HTTPException(status_code=422, detail="Select a supported career direction.")

    profile = _owned_profile(db, principal)
    if profile is not None and profile.onboarding_completed_at and payload.direction_key is None:
        raise HTTPException(
            status_code=422, detail="A completed profile must keep a career direction."
        )
    if profile is None:
        profile = Profile(user_id=principal.user_id, display_name=payload.display_name)
        db.add(profile)
    profile.display_name = payload.display_name
    profile.institution = payload.institution or None
    profile.degree_field = payload.degree_field or None
    profile.graduation_year = payload.graduation_year
    profile.cgpa = payload.cgpa
    profile.direction_key = payload.direction_key
    db.flush()
    return profile


@router.post("/me/onboarding/complete", response_model=OnboardingRead)
def complete_onboarding(
    principal: Annotated[Principal, Depends(current_principal)],
    db: Annotated[Session, Depends(get_session)],
) -> OnboardingRead:
    profile = _owned_profile(db, principal)
    if profile is None or not profile.display_name.strip() or not profile.direction_key:
        raise HTTPException(
            status_code=409,
            detail="Save a display name and career direction before completing onboarding.",
        )
    valid_directions = {item["key"] for item in get_directions()}
    if profile.direction_key not in valid_directions:
        raise HTTPException(
            status_code=409, detail="Choose a currently supported career direction."
        )
    profile.onboarding_completed_at = profile.onboarding_completed_at or datetime.now(UTC)
    db.flush()
    return OnboardingRead(
        onboarding_complete=True,
        profile=ProfileRead.model_validate(profile),
    )
