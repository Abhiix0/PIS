"""Deterministic recommendation ordering and evidence-based completion rules."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime

import pytest

from nexgauge.engine.evaluate import evaluate
from nexgauge.engine.recommendations import (
    completion_satisfied,
    generate_recommendations,
    validate_templates,
)
from nexgauge.engine.types import SkillInput

NOW = datetime(2026, 12, 3, tzinfo=UTC)


def _templates(skills: set[str]) -> dict:
    types = {
        kind: {
            "problem": "{skill_label} needs review",
            "action": "Review {skill_action}",
            "expected_outcome": "Clarify {skill_label}",
            "completion_rule": rule,
        }
        for kind, rule in {
            "assess_first": "attempt_establishes_skill",
            "close_gap": "skill_level_at_least",
            "reverify": "new_fresh_strong_evidence",
            "resolve_conflict": "resolve_conflict_with_new_strong_evidence",
            "corroborate": "new_fresh_strong_evidence",
        }.items()
    }
    return {"version": "1.0", "types": types, "skill_actions": {k: "practice" for k in skills}}


def _finding(key: str, criticality: str = "core"):
    base = evaluate((SkillInput(key, key, 2, criticality, 3, None, ()),), NOW).findings[0]
    return base


def test_fixed_bucket_order_gap_size_taxonomy_tie_and_active_ceiling():
    ordered_keys = ("BE.unknown", "BE.large_gap", "BE.small_gap", "BE.conflict", "BE.stale")
    findings = (
        _finding("BE.small_gap"),
        _finding("BE.stale"),
        _finding("BE.conflict"),
        _finding("BE.large_gap"),
        _finding("BE.unknown"),
    )
    findings = tuple(
        replace(
            finding,
            evidence_status=(
                "conflicting"
                if finding.skill_key.endswith("conflict")
                else "stale"
                if finding.skill_key.endswith("stale")
                else "valid"
            ),
            capability="working"
            if finding.skill_key.endswith(("gap", "large_gap"))
            else finding.capability,
            gap_status=(
                "gap" if finding.skill_key.endswith(("gap", "large_gap")) else finding.gap_status
            ),
            gap_size=(2 if finding.skill_key.endswith("large_gap") else 1),
        )
        for finding in findings
    )
    templates = _templates(set(ordered_keys))
    generated = generate_recommendations(findings, ordered_keys, templates, template_version="1.0")
    assert [row["skill_key"] for row in generated] == list(ordered_keys)
    assert generated[0]["type"] == "assess_first"
    assert generated[1]["type"] == "close_gap" and generated[1]["skill_key"] == "BE.large_gap"
    assert all(row["active"] for row in generated)

    many = tuple(_finding(f"BE.skill_{index}") for index in range(7))
    capped = generate_recommendations(
        many,
        tuple(row.skill_key for row in many),
        _templates({row.skill_key for row in many}),
        template_version="1.0",
    )
    assert len(capped) == 7
    assert sum(row["active"] for row in capped) == 5


def test_templates_reject_unsupported_outcomes_and_wrong_taxonomy():
    templates = _templates({"BE.api_design"})
    assert validate_templates(templates, {"BE.api_design"}) == templates
    wrong = _templates({"BE.api_design", "SE.testing"})
    with pytest.raises(ValueError, match="match the supported skill taxonomy"):
        validate_templates(wrong, {"BE.api_design"})
    templates["types"]["assess_first"]["expected_outcome"] = "Improve hiring chance"
    with pytest.raises(ValueError, match="prohibited claim"):
        validate_templates(templates, {"BE.api_design"})


def test_completion_requires_new_strong_evidence_and_valid_finding():
    rule = {
        "type": "attempt_establishes_skill",
        "skill_key": "BE.api_design",
        "module_key": "BE",
        "baseline_evidence_ids": ["old"],
    }
    old_row = {
        "id": "old",
        "source": "assessment",
        "evidence_type": "assessment_result",
        "payload": {"skill_key": "BE.api_design", "level": 1},
    }
    new_row = {
        "id": "new",
        "source": "assessment",
        "evidence_type": "assessment_result",
        "payload": {"skill_key": "BE.api_design", "level": 1},
    }
    finding = {
        "evidence_status": "valid",
        "evidence_refs": [
            {
                "id": "old",
                "strength_class": "assessed",
                "freshness": "fresh",
                "availability": "available",
            },
            {
                "id": "new",
                "strength_class": "assessed",
                "freshness": "fresh",
                "availability": "available",
            },
        ],
    }
    assert completion_satisfied(rule, finding, [old_row, new_row])
    assert not completion_satisfied(rule, finding, [old_row])
    new_row["payload"]["repeated_items"] = True
    assert not completion_satisfied(rule, finding, [new_row])
    assert not completion_satisfied(rule, {**finding, "evidence_status": "conflicting"}, [new_row])
