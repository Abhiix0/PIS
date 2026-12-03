from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints


class SkillRead(BaseModel):
    key: str
    dimension_key: str
    dimension_label: str
    label: str
    description: str


class DeclarationInput(BaseModel):
    skill_key: str
    level: Literal["none", "beginner", "intermediate", "advanced"]


class DeclarationsInput(BaseModel):
    items: list[DeclarationInput] = Field(max_length=64)


class EvidenceRead(BaseModel):
    id: uuid.UUID
    source: str
    evidence_type: str
    strength_class: str
    provenance: dict[str, Any]
    payload: dict[str, Any]
    availability: str
    collected_at: datetime
    fresh_until: datetime | None
    skill_keys: list[str]


class ProjectInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
    ]
    reference: HttpUrl | None = Field(default=None, max_length=2048)
    skill_keys: list[str] = Field(default_factory=list, max_length=12)
    contributions: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
    ]


class ProjectRead(BaseModel):
    id: uuid.UUID
    title: str
    description: str
    reference: str | None
    skill_keys: list[str]
    contributions: str
    source: Literal["user_submission"] = "user_submission"
    verification_status: str = "unverified"
    repository: str | None = None
    pinned_sha: str | None = None
    rubric_version: str | None = None
    owner_verified: bool = False
    evaluated_at: datetime | None = None
    submitted_at: datetime
    updated_at: datetime


class ConnectGitHub(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=39,
            pattern=r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$",
        ),
    ]


class IntegrationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    provider: str
    external_username: str
    status: str
    last_attempt_at: datetime | None
    last_success_at: datetime | None


class SyncRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    provider: str
    status: str
    completed_at: datetime | None
    records_created: int | None
    records_rejected: int | None
    safe_error_code: str | None
