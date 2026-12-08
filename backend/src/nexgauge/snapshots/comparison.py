"""Conservative comparison of immutable career intelligence snapshots."""

from __future__ import annotations

from typing import Any

_LEVELS = {"not_yet_demonstrated": 0, "foundational": 1, "working": 2, "proficient": 3}
_STRONG = {"assessed", "evaluated_artifact"}


def _bank_versions(snapshot: Any) -> dict[str, tuple[str, ...]]:
    saved = snapshot.input_snapshot.get("bank_versions")
    if isinstance(saved, dict):
        return {
            str(key): tuple(sorted({str(item) for item in value}))
            if isinstance(value, list)
            else (str(value),)
            for key, value in saved.items()
        }
    result: dict[str, set[str]] = {}
    evidence = snapshot.input_snapshot.get("evidence", [])
    if isinstance(evidence, list):
        for row in evidence:
            if not isinstance(row, dict) or row.get("evidence_type") != "assessment_result":
                continue
            payload = row.get("payload", {})
            provenance = row.get("provenance", {})
            skill_key = payload.get("skill_key") if isinstance(payload, dict) else None
            version = provenance.get("bank_version") if isinstance(provenance, dict) else None
            if isinstance(skill_key, str) and isinstance(version, str):
                result.setdefault(skill_key.split(".", 1)[0], set()).add(version)
    return {module: tuple(sorted(versions)) for module, versions in result.items()}


def _refs(finding: dict[str, Any] | None) -> list[dict[str, Any]]:
    values = finding.get("evidence_refs", []) if finding else []
    return [row for row in values if isinstance(row, dict)]


def _strong_new(
    before: dict[str, Any] | None, after: dict[str, Any] | None
) -> list[dict[str, Any]]:
    before_ids = {row.get("id") for row in _refs(before)}
    return [
        row
        for row in _refs(after)
        if row.get("id") not in before_ids
        and row.get("strength_class") in _STRONG
        and row.get("availability") == "available"
        and row.get("freshness") == "fresh"
    ]


def _has_repeated_driver(snapshot: Any, refs: list[dict[str, Any]]) -> bool:
    if any(
        row.get("evidence_type") == "assessment_result" and row.get("assessment_repeated") is True
        for row in refs
    ):
        return True
    evidence = snapshot.input_snapshot.get("evidence", [])
    repeated_ids = (
        {
            str(row.get("id"))
            for row in evidence
            if isinstance(row, dict)
            and row.get("evidence_type") == "assessment_result"
            and isinstance(row.get("payload"), dict)
            and row["payload"].get("repeated_items") is True
        }
        if isinstance(evidence, list)
        else set()
    )
    return any(str(row.get("id")) in repeated_ids for row in refs)


def compare_snapshots(earlier: Any, later: Any, taxonomy_order: tuple[str, ...]) -> dict[str, Any]:
    before = {row["skill_key"]: row for row in earlier.findings}
    after = {row["skill_key"]: row for row in later.findings}
    before_banks = _bank_versions(earlier)
    after_banks = _bank_versions(later)
    taxonomy_compatible = earlier.taxonomy_version == later.taxonomy_version
    rules_compatible = earlier.ruleset_version == later.ruleset_version
    direction_compatible = earlier.direction_key == later.direction_key
    engine_compatible = earlier.engine_version == later.engine_version
    context_compatible = (
        taxonomy_compatible and rules_compatible and direction_compatible and engine_compatible
    )
    present = before.keys() | after.keys()
    order = [key for key in taxonomy_order if key in present]
    order.extend(sorted(present - set(taxonomy_order)))
    comparisons: list[dict[str, Any]] = []
    for key in order:
        old = before.get(key)
        new = after.get(key)
        module = key.split(".", 1)[0]
        bank_compatible = before_banks.get(module) == after_banks.get(module)
        reason = ""
        if old is None or new is None:
            label = "not_comparable"
            reason = "This skill is present in only one snapshot."
        elif not context_compatible or not bank_compatible:
            label = "not_comparable"
            reason = (
                "Career direction, engine, taxonomy, ruleset, or assessment content changed."
                " Review the evidence changes without comparing capability levels."
            )
        else:
            old_level = _LEVELS.get(str(old.get("capability")))
            new_level = _LEVELS.get(str(new.get("capability")))
            new_strong = _strong_new(old, new)
            if new_level is not None and (old_level is None or new_level > old_level):
                if (
                    new.get("evidence_status") == "valid"
                    and new_strong
                    and not _has_repeated_driver(later, new_strong)
                ):
                    label = "improved"
                    reason = "A higher established level is supported by new fresh strong evidence."
                else:
                    label = "new_evidence_only" if new_strong else "unchanged"
                    reason = (
                        "The higher state lacks eligible new strong evidence or was "
                        "driven by repeated items."
                        if new_strong
                        else "No new strong evidence establishes an improvement."
                    )
            elif old_level is not None and new_level is not None and new_level < old_level:
                lower_attempt = any(
                    row.get("evidence_type") == "assessment_result"
                    and not _has_repeated_driver(later, [row])
                    for row in new_strong
                )
                if lower_attempt and new.get("evidence_status") == "valid":
                    label = "regressed"
                    reason = (
                        "A new valid assessment result established a lower level; "
                        "inactivity is not regression."
                    )
                else:
                    label = (
                        "status_changed"
                        if old.get("evidence_status") != new.get("evidence_status")
                        else "new_evidence_only"
                    )
                    reason = (
                        "A lower level is not attributed to inactivity; no eligible "
                        "new lower assessment established it."
                    )
            elif old.get("evidence_status") != new.get("evidence_status"):
                label = "status_changed"
                reason = (
                    f"Evidence status changed from {old.get('evidence_status')} "
                    f"to {new.get('evidence_status')}."
                )
            elif old.get("confidence") != new.get("confidence"):
                label = "confidence_changed"
                reason = (
                    f"Confidence changed from {old.get('confidence')} to {new.get('confidence')}."
                )
            elif old.get("declared_level") != new.get("declared_level"):
                label = "status_changed"
                reason = "The self-reported familiarity changed."
            elif _refs(old) != _refs(new):
                label = "new_evidence_only"
                reason = "Evidence references changed without an established capability change."
            else:
                label = "unchanged"
                reason = "No eligible evidence or capability change was found."
        old_refs = _refs(old)
        new_refs = _refs(new)
        old_ids = {row.get("id") for row in old_refs}
        added_refs = [row for row in new_refs if row.get("id") not in old_ids]
        added_counts = {
            kind: sum(row.get("strength_class") == kind for row in added_refs)
            for kind in sorted(_STRONG | {"declared", "observed_signal"})
        }
        comparisons.append(
            {
                "skill_key": key,
                "skill_label": (new or old or {}).get("skill_label", key),
                "label": label,
                "from_capability": (old or {}).get("capability"),
                "to_capability": (new or {}).get("capability"),
                "from_status": (old or {}).get("evidence_status"),
                "to_status": (new or {}).get("evidence_status"),
                "new_evidence_by_class": added_counts,
                "reason": reason,
            }
        )
    return {
        "from_snapshot_id": earlier.id,
        "to_snapshot_id": later.id,
        "comparable": context_compatible and before_banks == after_banks,
        "disclosures": [
            "GitHub signals are contextual evidence and are never counted as capability "
            "improvement.",
            "Manual completion is self-reported; only auto_verified records indicate "
            "a completion rule was met.",
            "Changes describe the evidence and findings recorded at generation time.",
        ],
        "skills": comparisons,
    }
