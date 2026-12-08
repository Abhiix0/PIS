"""Public request and response contracts for student profiles and directions."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_serializer


class DirectionRead(BaseModel):
    key: str
    label: str
    description: str


class ProfileInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
    ]
    institution: Annotated[str | None, StringConstraints(strip_whitespace=True, max_length=160)] = (
        None
    )
    degree_field: Annotated[
        str | None, StringConstraints(strip_whitespace=True, max_length=120)
    ] = None
    graduation_year: int | None = Field(default=None, ge=2000, le=2100)
    cgpa: Decimal | None = Field(default=None, ge=0, le=10, decimal_places=2)
    direction_key: Annotated[str | None, StringConstraints(min_length=1, max_length=64)] = None


class ProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    display_name: str
    institution: str | None
    degree_field: str | None
    branch: str | None
    graduation_year: int | None
    cgpa: Decimal | None
    direction_key: str | None
    onboarding_completed_at: datetime | None
    created_at: datetime
    updated_at: datetime | None

    @field_serializer("onboarding_completed_at", "created_at", "updated_at")
    def serialize_timestamp(self, value: datetime | None) -> datetime | None:
        return value.astimezone(UTC) if value is not None else None


class MeRead(BaseModel):
    user_id: uuid.UUID
    email: str | None
    profile: ProfileRead | None
    onboarding_complete: bool


class OnboardingRead(BaseModel):
    onboarding_complete: bool
    profile: ProfileRead
