"""Deterministic recommendation selection over existing engine findings."""

from __future__ import annotations

from string import Formatter
from typing import Any

from nexgauge.engine.types import Finding

_LEVELS = {"not_assessed": None, "foundational": 1, "working": 2, "proficient": 3}
_BANNED = ("placement", "hiring", "chance", "likely to be hired", "predict")
_ALLOWED_FIELDS = {"skill_label", "module_key", "target_level", "skill_action"}


def validate_templates(document: Any, skills: set[str]) -> dict[str, Any]:
    if not isinstance(document, dict) or document.get("version") not in ("1.0", "1.1"):
        raise ValueError("Recommendation template version is invalid.")
    types = document.get("types")
    actions = document.get("skill_actions")
    required = {
        "assess_first",
        "close_gap",
        "reverify",
        "resolve_conflict",
        "corroborate",
    }
    if not isinstance(types, dict) or set(types) != required:
        raise ValueError("Recommendation templates must define every supported type exactly once.")
    if not isinstance(actions, dict) or set(actions) != skills:
        raise ValueError("Recommendation actions must match the supported skill taxonomy.")
    for kind, template in types.items():
        if not isinstance(template, dict) or not all(
            isinstance(template.get(field), str) and template[field].strip()
            for field in ("problem", "action", "expected_outcome", "completion_rule")
        ):
            raise ValueError(f"Recommendation template {kind} is incomplete.")
        if template["completion_rule"] not in {
            "attempt_establishes_skill",
            "skill_level_at_least",
            "new_fresh_strong_evidence",
            "resolve_conflict_with_new_strong_evidence",
        }:
            raise ValueError(f"Recommendation template {kind} has an unsupported completion rule.")
        for field in ("problem", "action", "expected_outcome"):
            text = template[field]
            placeholders = {name for _, name, _, _ in Formatter().parse(text) if name}
            if placeholders - _ALLOWED_FIELDS:
                raise ValueError(f"Recommendation template {kind} has an unsupported placeholder.")
            if any(word in text.casefold() for word in _BANNED):
                raise ValueError(f"Recommendation template {kind} contains a prohibited claim.")
    if any(not isinstance(action, str) or not action.strip() for action in actions.values()):
        raise ValueError("Every skill requires a non-empty authored recommendation action.")
    return document


def _category(finding: Finding) -> str | None:
    if finding.evidence_status == "conflicting":
        return "resolve_conflict"
    if finding.evidence_status == "stale" or finding.gap_status == "unreliable":
        return "reverify"
    if finding.gap_status == "unknown":
        if finding.criticality == "supporting" and finding.capability == "indicated":
            return "corroborate"
        return "assess_first"
    if (
        finding.gap_status == "gap"
        and finding.gap_size is not None
        and finding.target_level <= finding.ceiling
    ):
        return "close_gap"
    return None


def generate_recommendations(
    findings: tuple[Finding, ...],
    taxonomy_order: tuple[str, ...],
    templates: dict[str, Any],
    *,
    template_version: str,
) -> list[dict[str, Any]]:
    """Return authored actions with fixed ordering and a five-item active cap."""
    rank = {key: index for index, key in enumerate(taxonomy_order)}
    buckets: dict[int, list[tuple[Finding, str]]] = {index: [] for index in range(1, 7)}
    for finding in findings:
        kind = _category(finding)
        if kind is None:
            continue
        if kind == "assess_first" and finding.criticality == "core":
            bucket = 1
        elif kind == "close_gap" and finding.criticality == "core":
            bucket = 2
        elif kind == "resolve_conflict":
            bucket = 3
        elif kind == "reverify":
            bucket = 4
        elif kind in {"assess_first", "close_gap"}:
            bucket = 5
        else:
            bucket = 6
        buckets[bucket].append((finding, kind))

    ordered: list[tuple[Finding, str, int]] = []
    for bucket in range(1, 7):
        rows = buckets[bucket]
        if bucket == 2:
            rows.sort(key=lambda row: (-(row[0].gap_size or 0), rank.get(row[0].skill_key, 10_000)))
        else:
            rows.sort(key=lambda row: rank.get(row[0].skill_key, 10_000))
        ordered.extend((finding, kind, bucket) for finding, kind in rows)

    result: list[dict[str, Any]] = []
    for priority, (finding, kind, bucket) in enumerate(ordered, start=1):
        template = templates["types"][kind]
        module_key = finding.skill_key.split(".", 1)[0]
        values = {
            "skill_label": finding.skill_label,
            "module_key": module_key,
            "target_level": finding.target_level,
            "skill_action": templates["skill_actions"][finding.skill_key],
        }
        baseline_ids = sorted(
            reference.id
            for reference in finding.evidence_refs
            if reference.strength_class in {"assessed", "evaluated_artifact"}
        )
        completion_rule: dict[str, Any] = {
            "type": template["completion_rule"],
            "skill_key": finding.skill_key,
            "baseline_evidence_ids": baseline_ids,
        }
        if kind in {"assess_first", "corroborate"}:
            completion_rule["module_key"] = module_key
        if kind == "close_gap":
            completion_rule["level"] = finding.target_level
            completion_rule["requires_new_evidence"] = True
        refs = [
            {
                "id": reference.id,
                "source": reference.source,
                "evidence_type": reference.evidence_type,
                "strength_class": reference.strength_class,
                "availability": reference.availability,
                "freshness": reference.freshness,
            }
            for reference in finding.evidence_refs
        ]
        reason = {
            1: "Core skills with unknown capability are assessed before lower-priority actions.",
            2: "Core reference gaps are ordered by their categorical gap size.",
            3: "Conflicting strong evidence is resolved before stale or supporting items.",
            4: "Stale strong evidence is reverified before supporting-skill actions.",
            5: "Supporting-skill assessment and gap actions follow core priorities.",
            6: "Contextual signals do not establish skill; corroboration is lowest priority.",
        }[bucket]
        result.append(
            {
                "type": kind,
                "skill_key": finding.skill_key,
                "priority": priority,
                "active": priority <= 5,
                "problem": template["problem"].format_map(values),
                "evidence_refs": refs,
                "prioritization_reason": reason,
                "action": template["action"].format_map(values),
                "expected_outcome": template["expected_outcome"].format_map(values),
                "completion_rule": completion_rule,
                "template_version": template_version,
            }
        )
    return result


def completion_satisfied(
    completion_rule: dict[str, Any],
    finding: dict[str, Any] | None,
    input_evidence: list[dict[str, Any]],
) -> bool:
    """Check a stored completion rule against a later immutable snapshot only."""
    if not finding or finding.get("evidence_status") != "valid":
        return False
    skill_key = completion_rule.get("skill_key")
    baseline = set(completion_rule.get("baseline_evidence_ids", []))
    strong = [
        reference
        for reference in finding.get("evidence_refs", [])
        if reference.get("strength_class") in {"assessed", "evaluated_artifact"}
        and reference.get("freshness") == "fresh"
        and reference.get("availability") == "available"
        and reference.get("id") not in baseline
    ]
    evidence_by_id = {
        str(row.get("id")): row for row in input_evidence if isinstance(row, dict) and row.get("id")
    }
    new_rows: list[dict[str, Any]] = []
    for reference in strong:
        row = evidence_by_id.get(str(reference.get("id")))
        if row is not None:
            new_rows.append(row)
    if not new_rows:
        return False
    kind = completion_rule.get("type")
    if kind == "attempt_establishes_skill":
        module = completion_rule.get("module_key")
        return any(
            row.get("source") == "assessment"
            and row.get("evidence_type") == "assessment_result"
            and row.get("payload", {}).get("skill_key") == skill_key
            and row.get("payload", {}).get("level") is not None
            and row.get("payload", {}).get("repeated_items") is not True
            and str(skill_key).split(".", 1)[0] == module
            for row in new_rows
        )
    if kind == "skill_level_at_least":
        levels = {"foundational": 1, "working": 2, "proficient": 3}
        level = levels.get(str(finding.get("capability")))
        if level is None or level < int(completion_rule.get("level", 99)):
            return False
        # New assessed results marked repeated cannot support an improvement claim.
        return any(
            not (
                row.get("evidence_type") == "assessment_result"
                and row.get("payload", {}).get("repeated_items") is True
            )
            for row in new_rows
        )
    if kind == "new_fresh_strong_evidence":
        return bool(new_rows)
    if kind == "resolve_conflict_with_new_strong_evidence":
        return finding.get("evidence_status") != "conflicting" and bool(new_rows)
    return False
