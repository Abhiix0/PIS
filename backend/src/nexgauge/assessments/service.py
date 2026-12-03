"""Assessment bank selection, resumable attempts and transactional scoring."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from nexgauge.assessments.constants import get_assessment_thresholds
from nexgauge.assessments.models import (
    AssessmentAttempt,
    AssessmentItem,
    AttemptItem,
    AttemptResult,
)
from nexgauge.assessments.scoring import result_for_skill, score_item
from nexgauge.core.errors import ConflictError, NotFoundError, ValidationError
from nexgauge.evidence.catalog import get_skills
from nexgauge.evidence.models import EvidenceItem, EvidenceSkill
from nexgauge.identity.models import User

MODULE_KEYS = {"PF", "BE", "DB", "SE"}


def _version_key(value: str) -> tuple[int, ...]:
    try:
        return tuple(int(part) for part in value.split("."))
    except ValueError:
        return (0,)


def _attempt_for_owner(db: Session, user_id: uuid.UUID, attempt_id: uuid.UUID) -> AssessmentAttempt:
    row = db.scalar(
        select(AssessmentAttempt)
        .where(
            AssessmentAttempt.id == attempt_id,
            AssessmentAttempt.user_id == user_id,
        )
        .with_for_update()
    )
    if row is None:
        raise NotFoundError("Assessment attempt was not found.")
    return row


def items_for_attempt(
    db: Session, attempt_id: uuid.UUID
) -> list[tuple[AttemptItem, AssessmentItem]]:
    rows = db.execute(
        select(AttemptItem, AssessmentItem)
        .join(AssessmentItem, AttemptItem.item_id == AssessmentItem.id)
        .where(AttemptItem.attempt_id == attempt_id)
        .order_by(AttemptItem.position)
    ).all()
    return list(rows)


def get_attempt(db: Session, user_id: uuid.UUID, attempt_id: uuid.UUID) -> AssessmentAttempt:
    return _attempt_for_owner(db, user_id, attempt_id)


def list_attempts(db: Session, user_id: uuid.UUID, limit: int = 50) -> list[AssessmentAttempt]:
    return list(
        db.scalars(
            select(AssessmentAttempt)
            .where(AssessmentAttempt.user_id == user_id)
            .order_by(AssessmentAttempt.started_at.desc(), AssessmentAttempt.id.desc())
            .limit(limit)
        ).all()
    )


def module_status(db: Session, user_id: uuid.UUID) -> list[dict[str, Any]]:
    thresholds = get_assessment_thresholds()
    labels = {
        "PF": "Programming fundamentals",
        "BE": "Backend engineering",
        "DB": "Database engineering",
        "SE": "Software engineering practices",
    }
    rows: list[dict[str, Any]] = []
    for module in ("PF", "BE", "DB", "SE"):
        bank = db.scalars(
            select(AssessmentItem).where(
                AssessmentItem.module_key == module,
                AssessmentItem.status == "active",
                AssessmentItem.review == "reviewed",
            )
        ).all()
        latest_version = max((row.bank_version for row in bank), key=_version_key, default="")
        active = [row for row in bank if row.bank_version == latest_version]
        in_progress = db.scalar(
            select(AssessmentAttempt).where(
                AssessmentAttempt.user_id == user_id,
                AssessmentAttempt.module_key == module,
                AssessmentAttempt.status == "in_progress",
            )
        )
        latest = db.scalar(
            select(AssessmentAttempt)
            .where(
                AssessmentAttempt.user_id == user_id,
                AssessmentAttempt.module_key == module,
                AssessmentAttempt.status == "submitted",
            )
            .order_by(AssessmentAttempt.submitted_at.desc())
            .limit(1)
        )
        cooldown_until = (
            latest.submitted_at + timedelta(hours=thresholds.cooldown_hours)
            if latest and latest.submitted_at
            else None
        )
        rows.append(
            {
                "key": module,
                "label": labels[module],
                "item_count": len(active),
                "available": len(active) == 18,
                "in_progress_id": in_progress.id if in_progress else None,
                "last_submitted_at": latest.submitted_at if latest else None,
                "cooldown_until": cooldown_until,
            }
        )
    return rows


def create_or_resume(
    db: Session, user_id: uuid.UUID, module: str
) -> tuple[AssessmentAttempt, bool]:
    if module not in MODULE_KEYS:
        raise ValidationError("Assessment module is not supported.")
    # Serialize concurrent starts even for a user without any existing attempts.
    db.scalar(select(User).where(User.id == user_id).with_for_update())
    current = db.scalar(
        select(AssessmentAttempt).where(
            AssessmentAttempt.user_id == user_id,
            AssessmentAttempt.module_key == module,
            AssessmentAttempt.status == "in_progress",
        )
    )
    if current:
        return current, False
    now = datetime.now(UTC)
    thresholds = get_assessment_thresholds()
    previous = db.scalar(
        select(AssessmentAttempt)
        .where(
            AssessmentAttempt.user_id == user_id,
            AssessmentAttempt.module_key == module,
            AssessmentAttempt.status == "submitted",
        )
        .order_by(AssessmentAttempt.submitted_at.desc())
        .limit(1)
    )
    if previous and previous.submitted_at:
        available_at = previous.submitted_at + timedelta(hours=thresholds.cooldown_hours)
        if now < available_at:
            raise ConflictError(f"This module can be retaken after {available_at.isoformat()}.")

    all_items = db.scalars(
        select(AssessmentItem)
        .where(
            AssessmentItem.module_key == module,
            AssessmentItem.status == "active",
            AssessmentItem.review == "reviewed",
        )
        .order_by(AssessmentItem.item_key)
    ).all()
    if not all_items:
        raise ConflictError("Reviewed assessment content is not available for this module yet.")
    bank_version = max((row.bank_version for row in all_items), key=_version_key)
    bank = [item for item in all_items if item.bank_version == bank_version]
    groups: dict[tuple[str, int], list[AssessmentItem]] = defaultdict(list)
    for item in bank:
        groups[(item.skill_key, item.level)].append(item)
    module_skills = sorted(
        row["key"] for row in get_skills() if row["dimension_key"] == module and row["assessable"]
    )
    expected = {(key, level) for key in module_skills for level in (1, 2)}
    if set(groups) != expected or any(len(group) < 3 for group in groups.values()):
        raise ConflictError("Reviewed assessment content is incomplete for this module.")

    seen = set(
        db.scalars(
            select(AttemptItem.item_id)
            .join(AssessmentAttempt, AttemptItem.attempt_id == AssessmentAttempt.id)
            .where(
                AssessmentAttempt.user_id == user_id,
                AssessmentAttempt.module_key == module,
            )
        ).all()
    )
    selected: list[AssessmentItem] = []
    repeated = False
    for group_key in sorted(groups):
        candidates = sorted(groups[group_key], key=lambda row: row.item_key)
        unseen = [item for item in candidates if item.id not in seen]
        chosen = (unseen + [item for item in candidates if item.id in seen])[:3]
        repeated |= any(item.id in seen for item in chosen)
        selected.extend(chosen)
    if len(selected) != 18:
        raise ConflictError("Reviewed assessment content must contain exactly 18 items per module.")

    attempt = AssessmentAttempt(
        user_id=user_id,
        module_key=module,
        bank_version=bank_version,
        status="in_progress",
        repeated_items=repeated,
        started_at=now,
    )
    db.add(attempt)
    db.flush()
    for position, item in enumerate(selected):
        db.add(AttemptItem(attempt_id=attempt.id, item_id=item.id, position=position))
    db.flush()
    return attempt, True


def save_response(
    db: Session, user_id: uuid.UUID, attempt_id: uuid.UUID, item_id: uuid.UUID, response: Any
) -> AssessmentAttempt:
    attempt = _attempt_for_owner(db, user_id, attempt_id)
    if attempt.status != "in_progress":
        raise ConflictError("Only an in-progress attempt can be changed.")
    row = db.scalar(
        select(AttemptItem)
        .where(AttemptItem.attempt_id == attempt.id, AttemptItem.item_id == item_id)
        .with_for_update()
    )
    if row is None:
        raise NotFoundError("This item is not part of the assessment attempt.")
    item = db.get(AssessmentItem, item_id)
    if item is None:
        raise NotFoundError("Assessment item was not found.")
    from nexgauge.assessments.scoring import validate_response

    if not validate_response(item.kind, item.options, response):
        raise ValidationError("Response does not match the item answer format.")
    row.response = response
    db.flush()
    return attempt


def abandon(db: Session, user_id: uuid.UUID, attempt_id: uuid.UUID) -> AssessmentAttempt:
    attempt = _attempt_for_owner(db, user_id, attempt_id)
    if attempt.status != "in_progress":
        raise ConflictError("Only an in-progress attempt can be abandoned.")
    attempt.status = "abandoned"
    db.flush()
    return attempt


def submit(db: Session, user_id: uuid.UUID, attempt_id: uuid.UUID) -> AssessmentAttempt:
    attempt = _attempt_for_owner(db, user_id, attempt_id)
    if attempt.status == "submitted":
        return attempt
    if attempt.status != "in_progress":
        raise ConflictError("Only an in-progress attempt can be submitted.")
    rows = items_for_attempt(db, attempt.id)
    thresholds = get_assessment_thresholds()
    counts: dict[str, dict[int, dict[str, int]]] = defaultdict(
        lambda: {
            1: {"correct": 0, "answered": 0, "total": 0},
            2: {"correct": 0, "answered": 0, "total": 0},
        }
    )
    for response_row, item in rows:
        level_counts = counts[item.skill_key][item.level]
        level_counts["total"] += 1
        response_row.is_correct = (
            score_item(item.kind, item.answer_key, response_row.response)
            if response_row.response is not None
            else False
        )
        if response_row.response is not None:
            level_counts["answered"] += 1
            level_counts["correct"] += int(response_row.is_correct)
    now = datetime.now(UTC)
    for skill_key, level_groups in sorted(counts.items()):
        l1, l2 = level_groups[1], level_groups[2]
        level, result_status = result_for_skill(
            l1["correct"],
            l1["answered"],
            l2["correct"],
            l2["answered"],
            min_answered=thresholds.min_answered_per_level,
            l1_pass_correct=thresholds.l1_pass_correct,
            l2_pass_correct=thresholds.l2_pass_correct,
        )
        result = AttemptResult(
            attempt_id=attempt.id,
            skill_key=skill_key,
            l1_correct=l1["correct"],
            l1_total=l1["total"],
            l1_answered=l1["answered"],
            l2_correct=l2["correct"],
            l2_total=l2["total"],
            l2_answered=l2["answered"],
            level=level,
            result_status=result_status,
        )
        db.add(result)
        if level is None:
            continue
        latest = db.scalar(
            select(EvidenceItem)
            .join(EvidenceSkill, EvidenceSkill.evidence_id == EvidenceItem.id)
            .where(
                EvidenceItem.user_id == user_id,
                EvidenceItem.strength_class == "assessed",
                EvidenceItem.evidence_type == "assessment_result",
                EvidenceSkill.skill_key == skill_key,
            )
            .order_by(EvidenceItem.collected_at.desc())
            .limit(1)
        )
        evidence = EvidenceItem(
            user_id=user_id,
            source="assessment",
            evidence_type="assessment_result",
            source_key=f"assessment:{attempt.id}:{skill_key}",
            strength_class="assessed",
            provenance={
                "source": "server_scored_assessment",
                "bank_version": attempt.bank_version,
                "attempt_id": str(attempt.id),
                "scoring_rule": f"assessment-thresholds/{thresholds.version}",
            },
            payload={
                "skill_key": skill_key,
                "level": level,
                "result_status": result_status,
                "repeated_items": attempt.repeated_items,
                "answered": {"level_1": l1["answered"], "level_2": l2["answered"]},
            },
            availability="available",
            collected_at=now,
            fresh_until=now + timedelta(days=thresholds.assessed_freshness_days),
            supersedes_id=latest.id if latest else None,
        )
        db.add(evidence)
        db.flush()
        db.add(EvidenceSkill(evidence_id=evidence.id, skill_key=skill_key, relation="supports"))
    # Persist response correctness and results before the parent transition so the
    # trigger sees the attempt as in progress; both flushes remain one transaction.
    db.flush()
    attempt.status = "submitted"
    attempt.submitted_at = now
    db.flush()
    return attempt
