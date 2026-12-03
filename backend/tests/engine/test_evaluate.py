"""Conservative capability and gap findings from Phase 03 evidence classes."""

from __future__ import annotations

from dataclasses import fields
from datetime import UTC, datetime, timedelta

from nexgauge.engine.evaluate import evaluate
from nexgauge.engine.types import (
    ArtifactAttestation,
    AssessmentEvidence,
    Evidence,
    SkillInput,
)

NOW = datetime(2026, 12, 3, tzinfo=UTC)


def skill(*evidence: Evidence, declared_level: int | None = None) -> SkillInput:
    return SkillInput("SE.testing", "Testing", 2, "core", 3, declared_level, tuple(evidence))


def evidence(
    key: str, strength: str, *, age: int = 0, availability: str = "available", kind: str = "signal"
) -> Evidence:
    return Evidence(
        key,
        "github",
        kind,
        strength,
        availability,
        NOW - timedelta(days=age),
        NOW - timedelta(days=age - 30) if strength == "observed_signal" else None,
        "public",
    )


def test_empty_and_declared_evidence_are_unknown_not_gaps():
    empty = evaluate((skill(),), NOW).findings[0]
    declared = evaluate(
        (skill(evidence("d", "declared", kind="skill_declaration"), declared_level=3),), NOW
    ).findings[0]
    assert (empty.capability, empty.gap_status, empty.rule_ids) == (
        "not_assessed",
        "unknown",
        ("R1", "G3"),
    )
    assert declared.capability == "declared_only"
    assert declared.category == "declared_unverified"
    assert declared.gap_status == "unknown" and declared.gap_size is None
    assert "not verified proficiency" in declared.explanation


def test_github_is_context_and_failed_sync_does_not_create_regression():
    contextual = evaluate((skill(evidence("s", "observed_signal")),), NOW).findings[0]
    failed = evaluate(
        (skill(evidence("f", "observed_signal", availability="failed")),), NOW
    ).findings[0]
    assert contextual.capability == "indicated" and contextual.category == "contextual_signal"
    assert contextual.gap_status == "unknown"
    assert failed.evidence_status == "collection_failed"
    assert failed.gap_status == "unknown"


def test_stale_signal_is_not_used_and_order_is_deterministic():
    stale = evidence("old", "observed_signal", age=45)
    assert evaluate((skill(stale),), NOW) == evaluate((skill(stale),), NOW)
    assert evaluate((skill(stale),), NOW).findings[0].capability == "not_assessed"


def test_cgpa_is_not_in_engine_contract_and_measured_zero_is_not_a_skill_level():
    assert "cgpa" not in {field.name for field in fields(SkillInput)}
    zero = evidence("zero", "observed_signal", kind="measured_zero")
    finding = evaluate((skill(zero),), NOW).findings[0]
    assert finding.capability == "indicated"
    assert finding.gap_status == "unknown"


def test_project_claims_remain_unverified_and_rules_are_stable():
    claim = evidence("p", "declared", kind="project_claim")
    result = evaluate((skill(claim),), NOW).findings[0]
    assert "unverified" in " ".join(result.limitations)
    assert result.rule_ids == ("R2", "G3")


def test_r4_assessment_only_establishes_categorical_level_and_gap():
    result = evaluate(
        (
            SkillInput(
                "BE.api_design",
                "API design",
                2,
                "core",
                2,
                None,
                (),
                assessment=AssessmentEvidence("a", 1, NOW),
            ),
        ),
        NOW,
    ).findings[0]
    assert (result.capability, result.evidence_status, result.rule_ids) == (
        "foundational",
        "valid",
        ("R4", "G2"),
    )
    assert result.gap_status == "gap" and result.gap_size == 1
    assert result.confidence == "medium"


def test_r5_artifact_only_supports_working_and_heuristic_level_three_is_capped():
    deterministic = ArtifactAttestation("c", 3, "D", NOW)
    heuristic = ArtifactAttestation("h", 3, "H", NOW, heuristic=True)
    high_ceiling = SkillInput(
        "SE.testing", "Testing", 2, "core", 3, None, (), artifact=deterministic
    )
    capped = SkillInput("SE.testing", "Testing", 2, "core", 3, None, (), artifact=heuristic)
    assert evaluate((high_ceiling,), NOW).findings[0].capability == "working"
    assert evaluate((capped,), NOW).findings[0].capability == "working"


def test_r6_and_r7_require_fresh_consistent_strong_evidence():
    assessed = AssessmentEvidence("a", 2, NOW)
    d3 = ArtifactAttestation("c3", 3, "D", NOW)
    d2 = ArtifactAttestation("c2", 2, "D", NOW)
    inputs = (
        SkillInput("SE.testing", "Testing", 2, "core", 3, None, (), assessed, d3),
        SkillInput("SE.version_control", "Version control", 2, "core", 3, None, (), assessed, d2),
    )
    results = {item.skill_key: item for item in evaluate(inputs, NOW).findings}
    assert (results["SE.testing"].capability, results["SE.testing"].rule_ids) == (
        "proficient",
        ("R6", "G1"),
    )
    assert results["SE.testing"].confidence == "high"
    assert (results["SE.version_control"].capability, results["SE.version_control"].rule_ids) == (
        "working",
        ("R7", "G1"),
    )


def test_r8_conflict_and_r9_stale_results_are_not_presented_as_gaps():
    conflict = SkillInput(
        "BE.api_design",
        "API design",
        2,
        "core",
        2,
        None,
        (),
        AssessmentEvidence("a", 1, NOW),
        ArtifactAttestation("c", 2, "D", NOW),
    )
    stale = SkillInput(
        "BE.api_design",
        "API design",
        2,
        "core",
        2,
        None,
        (),
        AssessmentEvidence("a-old", 2, NOW - timedelta(days=181)),
    )
    a, b = evaluate((conflict, stale), NOW).findings
    assert (a.capability, a.evidence_status, a.gap_status, a.gap_size, a.rule_ids) == (
        "foundational",
        "conflicting",
        "unreliable",
        1,
        ("R8", "G4"),
    )
    assert (b.capability, b.evidence_status, b.gap_status, b.rule_ids) == (
        "working",
        "stale",
        "unreliable",
        ("R9", "G4"),
    )


def test_freshness_boundary_repeated_flag_ceiling_and_cgpa_exclusion():
    exact_edge = AssessmentEvidence("edge", 2, NOW - timedelta(days=180))
    repeated = AssessmentEvidence("repeat", 2, NOW, repeated=True)
    input_edge = SkillInput("BE.api_design", "API design", 2, "core", 2, None, (), exact_edge)
    input_repeated = SkillInput("BE.api_design", "API design", 4, "core", 2, None, (), repeated)
    edge, capped = evaluate((input_edge, input_repeated), NOW).findings
    assert edge.evidence_status == "valid"
    assert capped.assessment_repeated is True
    assert capped.gap_size == 2 and capped.target_exceeds_ceiling
    assert "cgpa" not in {field.name for field in fields(SkillInput)}


def test_identical_inputs_are_deterministic_and_signal_additions_do_not_raise_established_state():
    base = SkillInput(
        "BE.api_design",
        "API design",
        2,
        "core",
        2,
        None,
        (),
        assessment=AssessmentEvidence("a", 1, NOW),
    )
    signal = evidence("ctx", "observed_signal")
    augmented = SkillInput(
        base.key,
        base.label,
        base.target_level,
        base.criticality,
        base.ceiling,
        base.declared_level,
        (signal,),
        base.assessment,
    )
    plain = evaluate((base,), NOW)
    enriched = evaluate((augmented,), NOW)
    assert plain == evaluate((base,), NOW)
    assert plain.findings[0].capability == enriched.findings[0].capability
    assert plain.findings[0].evidence_status == enriched.findings[0].evidence_status


def test_career_targets_change_gap_classification_without_changing_capability():
    evidence = AssessmentEvidence("a", 1, NOW)
    backend = SkillInput("BE.api_design", "API design", 2, "core", 2, None, (), evidence)
    general = SkillInput("BE.api_design", "API design", 1, "supporting", 2, None, (), evidence)
    backend_finding, general_finding = evaluate((backend, general), NOW).findings
    assert backend_finding.capability == general_finding.capability == "foundational"
    assert (backend_finding.gap_status, backend_finding.gap_size) == ("gap", 1)
    assert (general_finding.gap_status, general_finding.gap_size) == ("met", 0)
