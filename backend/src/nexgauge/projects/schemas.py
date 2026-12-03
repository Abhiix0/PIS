"""Project rubric, criterion claims and verification responses."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ProjectCriterionClaimInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    criterion_key: str
    pointer_path: str | None = Field(default=None, max_length=512)
    start_line: int | None = Field(default=None, ge=1, le=1_000_000)
    end_line: int | None = Field(default=None, ge=1, le=1_000_000)


class ProjectClaimsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[ProjectCriterionClaimInput] = Field(default_factory=list, max_length=9)


class ProjectCriterionClaimRead(ProjectCriterionClaimInput):
    id: uuid.UUID


class ProjectCriterionResultRead(BaseModel):
    criterion_key: str
    skill_key: str
    level: int
    method: Literal["D", "H"]
    outcome: str
    detail: dict[str, Any]


class ProjectEvaluationRead(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    repository: str
    pinned_sha: str
    rubric_version: str
    owner_verified: bool
    status: str
    evaluated_at: datetime
    results: list[ProjectCriterionResultRead]
    limitations: list[str]
