"""Strict validation and reviewed-only import for versioned assessment banks."""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, cast

import yaml  # type: ignore[import-untyped]
from sqlalchemy import select
from sqlalchemy.orm import Session

from nexgauge.assessments.models import AssessmentItem
from nexgauge.evidence.catalog import get_skills

BANK_ROOT = Path("content/question_bank/1.0")
MODULES = {"PF", "BE", "DB", "SE"}


def repository_root() -> Path:
    module = Path(__file__).resolve()
    return next(
        root for root in (module.parents[3], module.parents[4]) if (root / "content").is_dir()
    )


def validate_bank(document: object, *, require_reviewed: bool = False) -> dict[str, Any]:
    if not isinstance(document, dict):
        raise ValueError("Question bank root must be a mapping.")
    module = document.get("module_key")
    version = document.get("version")
    items = document.get("items")
    if module not in MODULES or not isinstance(version, str) or not isinstance(items, list):
        raise ValueError("Question bank requires a supported module, version and items list.")
    skills = {
        row["key"]: row
        for row in get_skills()
        if row["dimension_key"] == module and row["assessable"]
    }
    groups: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
    ids: set[str] = set()
    stems: set[str] = set()
    checked: list[dict[str, Any]] = []
    for raw in items:
        if not isinstance(raw, dict):
            raise ValueError("Each question bank item must be a mapping.")
        item = cast(dict[str, Any], raw)
        item_id, skill_key, level, kind = (
            item.get("id"),
            item.get("skill_key"),
            item.get("level"),
            item.get("kind"),
        )
        stem = item.get("stem")
        if not isinstance(item_id, str) or not item_id or item_id in ids:
            raise ValueError("Question item ids must be non-empty and unique.")
        if item.get("bank_version") != version or item.get("module_key") != module:
            raise ValueError(f"{item_id}: item module/version must match its bank header.")
        if (
            not isinstance(skill_key, str)
            or skill_key not in skills
            or not isinstance(level, int)
            or isinstance(level, bool)
            or level not in {1, 2}
        ):
            raise ValueError(f"{item_id}: skill or level is not valid for module {module}.")
        if kind not in {"single", "multi", "exact"}:
            raise ValueError(f"{item_id}: unsupported answer kind.")
        if not isinstance(stem, str) or len(stem.strip()) < 12:
            raise ValueError(f"{item_id}: a substantive stem is required.")
        if stem.strip().casefold() in stems:
            raise ValueError("Question stems must be unique within a module.")
        options = item.get("options")
        answer_key = item.get("answer_key")
        explanation = item.get("explanation")
        status, review = item.get("status"), item.get("review")
        if not isinstance(explanation, str) or len(explanation.strip()) < 12:
            raise ValueError(f"{item_id}: answer explanation is required.")
        if status not in {"draft", "active", "retired"} or review not in {"pending", "reviewed"}:
            raise ValueError(f"{item_id}: invalid publication or review state.")
        if require_reviewed and (status != "active" or review != "reviewed"):
            raise ValueError(f"{item_id}: only reviewed active items can be imported.")
        if kind in {"single", "multi"}:
            required_count = 4 if kind == "single" else 5
            if not isinstance(options, list) or len(options) != required_count:
                raise ValueError(f"{item_id}: {kind} items require {required_count} options.")
            option_ids = [
                row.get("id")
                for row in options
                if isinstance(row, dict) and isinstance(row.get("text"), str)
            ]
            if len(option_ids) != required_count or len(set(option_ids)) != required_count:
                raise ValueError(f"{item_id}: options require unique ids and text.")
            if not isinstance(answer_key, dict):
                raise ValueError(f"{item_id}: answer key is invalid.")
            correct = answer_key.get("correct")
            if kind == "single" and (not isinstance(correct, str) or correct not in option_ids):
                raise ValueError(f"{item_id}: single answer must identify one option.")
            if kind == "multi" and (
                not isinstance(correct, list)
                or not correct
                or len(correct) != len(set(correct))
                or any(value not in option_ids for value in correct)
            ):
                raise ValueError(f"{item_id}: multi answer must identify unique valid options.")
        elif (
            options is not None
            or not isinstance(answer_key, dict)
            or not isinstance(answer_key.get("accept"), list)
            or not answer_key["accept"]
            or any(
                not isinstance(value, str) or not value.strip() or len(value) > 500
                for value in answer_key["accept"]
            )
        ):
            raise ValueError(f"{item_id}: exact answers require non-empty accepted strings.")
        ids.add(item_id)
        stems.add(stem.strip().casefold())
        groups[(skill_key, level)].append(item)
        checked.append(item)
    expected = {(skill, level) for skill in skills for level in (1, 2)}
    if set(groups) != expected or any(len(group) != 3 for group in groups.values()):
        raise ValueError(
            "Every assessable module skill requires exactly three items at both levels."
        )
    if any(sum(item["kind"] == "single" for item in group) > 1 for group in groups.values()):
        raise ValueError("Each skill-level group may contain at most one single-choice item.")
    return {"module_key": module, "version": version, "items": checked}


def load_bank(path: Path, *, require_reviewed: bool = False) -> dict[str, Any]:
    try:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ValueError(f"Cannot read question bank {path.name}: {type(exc).__name__}.") from None
    return validate_bank(document, require_reviewed=require_reviewed)


def validate_all(root: Path | None = None) -> list[dict[str, Any]]:
    base = (root or repository_root()) / BANK_ROOT
    banks = [load_bank(base / f"{module.lower()}.yaml") for module in sorted(MODULES)]
    item_counts = Counter(item["id"] for bank in banks for item in bank["items"])
    if any(count != 1 for count in item_counts.values()) or len(item_counts) != 72:
        raise ValueError("The version 1.0 question bank must contain exactly 72 unique item ids.")
    return banks


def sync_bank(db: Session, module: str, root: Path | None = None) -> int:
    if module not in MODULES:
        raise ValueError("Module must be PF, BE, DB or SE.")
    path = (root or repository_root()) / BANK_ROOT / f"{module.lower()}.yaml"
    bank = load_bank(path, require_reviewed=True)
    for row in bank["items"]:
        existing = db.scalar(
            select(AssessmentItem).where(
                AssessmentItem.bank_version == bank["version"],
                AssessmentItem.item_key == row["id"],
            )
        )
        expected = {
            "module_key": module,
            "skill_key": row["skill_key"],
            "level": row["level"],
            "kind": row["kind"],
            "stem": row["stem"],
            "options": row.get("options"),
            "answer_key": row["answer_key"],
            "explanation": row["explanation"],
            "status": "active",
            "review": "reviewed",
        }
        if existing:
            if any(getattr(existing, key) != value for key, value in expected.items()):
                raise ValueError(
                    "An imported question bank version is immutable; create a new version."
                )
            continue
        db.add(AssessmentItem(item_key=row["id"], bank_version=bank["version"], **expected))
    db.flush()
    return len(bank["items"])
