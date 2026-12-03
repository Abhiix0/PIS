"""Assessment thresholds are proposed and unvalidated; the versioned ruleset is authoritative."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, cast

import yaml  # type: ignore[import-untyped]


@dataclass(frozen=True)
class AssessmentThresholds:
    version: str
    l1_pass_correct: int
    l2_pass_correct: int
    min_answered_per_level: int
    cooldown_hours: int
    assessed_freshness_days: int
    artifact_freshness_days: int


@lru_cache(maxsize=1)
def get_assessment_thresholds() -> AssessmentThresholds:
    module = Path(__file__).resolve()
    root = next(
        base
        for base in (module.parents[3], module.parents[4])
        if (base / "content/rules/ruleset-1.0.yaml").is_file()
    )
    document = yaml.safe_load((root / "content/rules/ruleset-1.0.yaml").read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise RuntimeError("The assessment ruleset is invalid.")
    assessment = cast(dict[str, Any], document.get("assessment", {}))
    freshness = cast(dict[str, Any], document.get("freshness_days", {}))
    values = (
        assessment.get("l1_pass_correct"),
        assessment.get("l2_pass_correct"),
        assessment.get("min_answered_per_level"),
        assessment.get("cooldown_hours"),
        freshness.get("assessed"),
        freshness.get("evaluated_artifact"),
    )
    if any(not isinstance(value, int) or isinstance(value, bool) or value < 1 for value in values):
        raise RuntimeError("The assessment ruleset contains invalid thresholds.")
    return AssessmentThresholds(
        version=str(document.get("version")),
        l1_pass_correct=cast(int, values[0]),
        l2_pass_correct=cast(int, values[1]),
        min_answered_per_level=cast(int, values[2]),
        cooldown_hours=cast(int, values[3]),
        assessed_freshness_days=cast(int, values[4]),
        artifact_freshness_days=cast(int, values[5]),
    )
