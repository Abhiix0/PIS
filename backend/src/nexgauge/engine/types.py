"""Pure input and output contracts for the deterministic capability engine."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Evidence:
    id: str
    source: str
    evidence_type: str
    strength: str
    availability: str
    collected_at: datetime
    fresh_until: datetime | None
    provenance: str


@dataclass(frozen=True)
class SkillInput:
    key: str
    label: str
    target_level: int
    criticality: str
    ceiling: int
    declared_level: int | None
    evidence: tuple[Evidence, ...]
    assessment: AssessmentEvidence | None = None
    artifact: ArtifactAttestation | None = None


@dataclass(frozen=True)
class EvidenceReference:
    id: str
    source: str
    evidence_type: str
    strength_class: str
    availability: str
    collected_at: datetime
    freshness: str
    provenance: str


@dataclass(frozen=True)
class AssessmentEvidence:
    id: str
    level: int
    submitted_at: datetime
    repeated: bool = False


@dataclass(frozen=True)
class ArtifactAttestation:
    id: str
    level: int
    method: str
    verified_at: datetime
    heuristic: bool = False


@dataclass(frozen=True)
class Ruleset:
    version: str = "1.0"
    observed_signal_days: int = 30
    assessed_days: int = 180
    artifact_days: int = 90


@dataclass(frozen=True)
class Finding:
    skill_key: str
    skill_label: str
    category: str
    capability: str
    evidence_status: str
    confidence: str
    gap_status: str
    gap_size: int | None
    target_level: int
    criticality: str
    ceiling: int
    declaration_status: str
    target_exceeds_ceiling: bool
    declared_level: int | None
    observed_signal_count: int
    stale_evidence_count: int
    assessment_repeated: bool
    explanation: str
    evidence_refs: tuple[EvidenceReference, ...]
    limitations: tuple[str, ...]
    rule_ids: tuple[str, ...]


@dataclass(frozen=True)
class Assessment:
    engine_version: str
    ruleset_version: str
    findings: tuple[Finding, ...]
    limitations: tuple[str, ...]
