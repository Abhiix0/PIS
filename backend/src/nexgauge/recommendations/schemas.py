"""Public read and progress-event request schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ProgressEventInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event: Literal["started", "marked_done", "dismissed", "reopened"]
    note: str | None = Field(default=None, max_length=500)


class ProgressEventRead(BaseModel):
    id: uuid.UUID
    event: str
    note: str | None
    created_at: datetime


class RecommendationRead(BaseModel):
    id: uuid.UUID
    snapshot_id: uuid.UUID
    type: str
    skill_key: str
    priority: int
    active: bool
    status: str
    problem: str
    evidence_refs: list[dict[str, object]]
    prioritization_reason: str
    action: str
    expected_outcome: str
    completion_rule: dict[str, object]
    template_version: str
    progress: list[ProgressEventRead]


class RecommendationListRead(BaseModel):
    snapshot_id: uuid.UUID
    items: list[RecommendationRead]
