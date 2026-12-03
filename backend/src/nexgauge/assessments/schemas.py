"""Public assessment module and attempt contracts; answer keys are server-only."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class AssessmentModuleRead(BaseModel):
    key: str
    label: str
    item_count: int
    available: bool
    in_progress_id: uuid.UUID | None
    last_submitted_at: datetime | None
    cooldown_until: datetime | None


class InProgressItemRead(BaseModel):
    id: uuid.UUID
    position: int
    skill_key: str
    level: int
    kind: Literal["single", "multi", "exact"]
    stem: str
    options: list[dict[str, str]] | None
    response: Any | None


class SubmittedItemRead(InProgressItemRead):
    is_correct: bool
    explanation: str


class AttemptResultRead(BaseModel):
    skill_key: str
    l1_correct: int
    l1_total: int
    l1_answered: int
    l2_correct: int
    l2_total: int
    l2_answered: int
    level: int | None
    result_status: str


class InProgressAttemptRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    module_key: str
    bank_version: str
    status: Literal["in_progress"]
    repeated_items: bool
    started_at: datetime
    items: list[InProgressItemRead]


class SubmittedAttemptRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    module_key: str
    bank_version: str
    status: Literal["submitted"]
    repeated_items: bool
    started_at: datetime
    submitted_at: datetime
    items: list[SubmittedItemRead]
    results: list[AttemptResultRead]


class AbandonedAttemptRead(BaseModel):
    id: uuid.UUID
    module_key: str
    bank_version: str
    status: Literal["abandoned"]
    repeated_items: bool
    started_at: datetime
    items: list[InProgressItemRead]


AttemptRead = Annotated[
    InProgressAttemptRead | SubmittedAttemptRead | AbandonedAttemptRead,
    Field(discriminator="status"),
]


class ResponseInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    response: str | list[str]


class AttemptListRead(BaseModel):
    items: list[InProgressAttemptRead | SubmittedAttemptRead | AbandonedAttemptRead]
