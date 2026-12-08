"""Pure deterministic capability and gap rules (R1-R9, G1-G4)."""

from __future__ import annotations

from datetime import datetime, timedelta

from nexgauge.engine.types import (
    Assessment,
    EvidenceReference,
    Finding,
    Ruleset,
    SkillInput,
)

ENGINE_VERSION = "1.0.1"
_LEVELS = {0: "not_yet_demonstrated", 1: "foundational", 2: "working", 3: "proficient"}


def _fresh(item: SkillInput, evidence_id: str, at: datetime, now: datetime, days: int) -> bool:
    reference = next((row for row in item.evidence if row.id == evidence_id), None)
    if reference is not None and reference.fresh_until is not None:
        return reference.fresh_until >= now
    return at >= now - timedelta(days=days)


def _evaluated(
    item: SkillInput, ruleset: Ruleset, now: datetime
) -> tuple[str, str, str, str, bool, bool]:
    """Return capability, status, rule, explanation, and strong-evidence freshness."""
    assessment = item.assessment
    artifact = item.artifact
    a_fresh = assessment is not None and _fresh(
        item, assessment.id, assessment.submitted_at, now, ruleset.assessed_days
    )
    c_fresh = artifact is not None and _fresh(
        item, artifact.id, artifact.verified_at, now, ruleset.artifact_days
    )
    # A heuristic level-3 artifact is bounded to working; only deterministic
    # verified attestations can support proficient.
    artifact_level = None
    if artifact is not None:
        artifact_level = (
            min(artifact.level, 2)
            if artifact.heuristic or artifact.method != "D"
            else artifact.level
        )

    if assessment is not None and artifact is not None and a_fresh and c_fresh:
        if artifact_level is not None and assessment.level <= 1 and artifact_level >= 2:
            level = assessment.level
            status, rule = "conflicting", "R8"
            capability = _LEVELS[level]
            explanation = (
                "Assessment and artifact evidence disagree; the lower assessed level "
                "is shown pending validation."
            )
        elif artifact_level == 3 and assessment.level == 2 and item.ceiling >= 3:
            capability, status, rule = "proficient", "valid", "R6"
            explanation = (
                "A fresh level-2 assessment and deterministic level-3 verified "
                "artifact support proficient capability."
            )
        elif artifact_level is not None and assessment.level == 2 and artifact_level >= 2:
            capability, status, rule = "working", "valid", "R7"
            explanation = (
                "Fresh assessment and artifact evidence consistently support working capability."
            )
        else:
            capability, status, rule = _LEVELS[assessment.level], "valid", "R4"
            explanation = "Fresh assessment evidence establishes this capability level."
    elif assessment is not None and a_fresh:
        capability, status, rule = _LEVELS[assessment.level], "valid", "R4"
        explanation = (
            "A fresh assessment establishes this capability level; no fresh artifact "
            "attestation is available."
        )
    elif artifact is not None and c_fresh:
        capability, status, rule = "working", "valid", "R5"
        explanation = (
            "A fresh verified artifact supports working capability; proficient "
            "requires assessment evidence."
        )
    elif assessment is not None or artifact is not None:
        if assessment is not None and artifact is not None and artifact_level is not None:
            if (
                assessment.level == 2
                and artifact_level == 3
                and artifact.method == "D"
                and not artifact.heuristic
                and item.ceiling >= 3
            ):
                capability = "proficient"
            else:
                level = min(assessment.level, artifact_level)
                capability = _LEVELS[level]
        elif assessment is not None:
            capability = _LEVELS[assessment.level]
        else:
            capability = "working"
        status, rule = "stale", "R9"
        explanation = (
            "Only stale strong evidence is available; the last established level "
            "is retained as stale."
        )
    else:
        capability, status, rule = "", "", ""
        explanation = ""
    return capability, status, rule, explanation, bool(a_fresh), bool(c_fresh)


def evaluate(
    skills: tuple[SkillInput, ...],
    now: datetime,
    ruleset: Ruleset | None = None,
) -> Assessment:
    """Evaluate supplied inputs at an injected time; sort skills and refs stably."""
    active_rules = ruleset or Ruleset()
    findings: list[Finding] = []
    for item in sorted(skills, key=lambda row: row.key):
        usable = [e for e in item.evidence if e.availability == "available"]
        declarations = [e for e in usable if e.strength == "declared"]
        signals = [
            e
            for e in usable
            if e.strength == "observed_signal" and (e.fresh_until is None or e.fresh_until >= now)
        ]
        strong = [e for e in usable if e.strength in {"assessed", "evaluated_artifact"}]
        stale = [e for e in strong if e.fresh_until is not None and e.fresh_until < now]
        stale_signals = [
            e
            for e in usable
            if e.strength == "observed_signal" and e.fresh_until is not None and e.fresh_until < now
        ]
        failed = any(e.availability == "failed" for e in item.evidence)
        unavailable = any(e.availability == "unavailable" for e in item.evidence)
        capability, status, rule, explanation, a_fresh, c_fresh = _evaluated(
            item, active_rules, now
        )

        if not status and strong:
            has_fresh_strong = any(e.fresh_until is None or e.fresh_until >= now for e in strong)
            capability = "insufficient_evidence"
            status = "insufficient" if has_fresh_strong else "stale"
            rule = "R4" if any(e.strength == "assessed" for e in strong) else "R5"
            explanation = (
                "Strong evidence is stored, but its validated capability level is unavailable."
                if has_fresh_strong
                else "Only stale strong evidence is available; its prior level is unavailable."
            )
        elif not status and stale_signals:
            capability, status, rule = "not_assessed", "stale", "R3"
            explanation = (
                "Only stale public signals are available; they do not establish capability."
            )
        elif not status and declarations:
            capability, status, rule = "declared_only", "insufficient", "R2"
            explanation = (
                "The student declared knowledge for this skill; the declaration "
                "is not verified proficiency."
            )
        elif not status and signals:
            capability, status, rule = "indicated", "insufficient", "R3"
            explanation = (
                "Public repository signals are associated with this skill, but "
                "do not establish proficiency."
            )
        elif not status:
            capability, status, rule = "not_assessed", "no_evidence", "R1"
            explanation = (
                "No applicable evidence is available; this does not indicate a skill deficiency."
            )
        if failed and status == "no_evidence":
            status = "collection_failed"
            explanation = "Evidence collection failed. The skill remains unassessed."

        established = capability in set(_LEVELS.values())
        level = next((number for number, name in _LEVELS.items() if name == capability), None)
        if not established:
            gap_status, gap_size, gap_rule = "unknown", None, "G3"
        elif status in {"stale", "conflicting"}:
            gap_status = "unreliable"
            gap_size = item.target_level - level if level is not None else None
            gap_rule = "G4"
        elif level is not None and level >= item.target_level:
            gap_status, gap_size, gap_rule = "met", 0, "G1"
        else:
            gap_status = "gap"
            gap_size = item.target_level - level if level is not None else None
            gap_rule = "G2"
        if item.target_level > item.ceiling:
            # Preserve the author target; report rather than silently clamp it.
            ceiling_note = "The reference target exceeds this skill's current evidence ceiling."
        else:
            ceiling_note = ""
        if (
            declarations
            and level is not None
            and item.declared_level is not None
            and item.declared_level >= level + 1
        ):
            calibration_note = "calibration_declared_above_demonstrated"
        else:
            calibration_note = ""

        category = (
            "demonstrated_gap"
            if gap_status == "gap"
            else "evidence_supported"
            if established and gap_status == "met"
            else "requires_validation"
            if status in {"stale", "conflicting", "collection_failed"}
            else "declared_unverified"
            if declarations and not signals
            else "contextual_signal"
            if signals
            else "insufficient_evidence"
        )
        refs = tuple(
            EvidenceReference(
                id=e.id,
                source=e.source,
                evidence_type=e.evidence_type,
                strength_class=e.strength,
                availability=e.availability,
                collected_at=e.collected_at,
                freshness=(
                    "stale"
                    if e.fresh_until is not None and e.fresh_until < now
                    else "fresh"
                    if e.fresh_until is not None
                    else "not_applicable"
                ),
                provenance=e.provenance,
            )
            for e in sorted(item.evidence, key=lambda row: row.id)
        )
        limitations: list[str] = []
        if item.assessment is not None:
            limitations.append("Assessment results apply only to the material tested.")
        if item.artifact is not None:
            limitations.append(
                "Verified artifacts support specific criteria within the inspected revision."
            )
        if declarations:
            limitations.append("Self-reports are declarations, not verified proficiency.")
        if signals:
            limitations.append("GitHub signals describe repository context, not technical mastery.")
        if any(e.evidence_type == "project_claim" for e in declarations):
            limitations.append("Submitted project claims remain unverified.")
        if stale or stale_signals:
            limitations.append("Stale evidence is retained with its original freshness status.")
        if failed:
            limitations.append(
                "A source collection failed; prior evidence was not treated as regression."
            )
        if unavailable:
            limitations.append("Unavailable observations do not contribute to current capability.")
        if ceiling_note:
            limitations.append(ceiling_note)
        if calibration_note:
            limitations.append(calibration_note)
        confidence = (
            "high"
            if established and status == "valid" and a_fresh and c_fresh
            else "medium"
            if established and status == "valid" and (a_fresh or c_fresh)
            else "low"
        )
        findings.append(
            Finding(
                skill_key=item.key,
                skill_label=item.label,
                category=category,
                capability=capability,
                evidence_status=status,
                confidence=confidence,
                gap_status=gap_status,
                gap_size=gap_size,
                target_level=item.target_level,
                criticality=item.criticality,
                ceiling=item.ceiling,
                declaration_status="declared" if declarations else "missing",
                target_exceeds_ceiling=item.target_level > item.ceiling,
                declared_level=item.declared_level,
                observed_signal_count=len(signals),
                stale_evidence_count=len(stale) + len(stale_signals),
                assessment_repeated=item.assessment.repeated if item.assessment else False,
                explanation=explanation,
                evidence_refs=refs,
                limitations=tuple(limitations),
                rule_ids=(rule, gap_rule) if rule else ("R1", gap_rule),
            )
        )
    return Assessment(
        engine_version=ENGINE_VERSION,
        ruleset_version=active_rules.version,
        findings=tuple(findings),
        limitations=(
            "Capability conclusions use only the evidence available at generation time.",
            "Career direction targets are author-defined reference profiles, not hiring criteria.",
            "Assessment evidence is unproctored; self-reports and GitHub context "
            "do not prove mastery.",
        ),
    )
