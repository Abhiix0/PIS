"""Input assembly and atomic, idempotent snapshot generation."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, cast

import yaml  # type: ignore[import-untyped]
from sqlalchemy import select
from sqlalchemy.orm import Session

from nexgauge.engine.evaluate import ENGINE_VERSION, evaluate
from nexgauge.engine.recommendations import (
    completion_satisfied,
    generate_recommendations,
    validate_templates,
)
from nexgauge.engine.types import (
    ArtifactAttestation,
    AssessmentEvidence,
    Evidence,
    Ruleset,
    SkillInput,
)
from nexgauge.evidence.catalog import get_skills
from nexgauge.evidence.models import EvidenceItem, EvidenceSkill, SyncRun
from nexgauge.identity.models import User
from nexgauge.profiles.models import Profile
from nexgauge.snapshots.models import AssessmentSnapshot, Recommendation, RecommendationProgress
from nexgauge.taxonomy.directions import get_direction_catalog


def _ruleset() -> dict[str, Any]:
    from pathlib import Path

    module = Path(__file__).resolve()
    root = next(
        base
        for base in (module.parents[3], module.parents[4])
        if (base / "content/rules/ruleset-1.0.yaml").is_file()
    )
    document = yaml.safe_load((root / "content/rules/ruleset-1.0.yaml").read_text(encoding="utf-8"))
    return cast(dict[str, Any], document)


def _recommendation_templates() -> dict[str, Any]:
    from pathlib import Path

    module = Path(__file__).resolve()
    root = next(
        base
        for base in (module.parents[3], module.parents[4])
        if (base / "content/recommendations/1.0/templates.yaml").is_file()
    )
    document = yaml.safe_load(
        (root / "content/recommendations/1.0/templates.yaml").read_text(encoding="utf-8")
    )
    skills = get_skills()
    return validate_templates(document, {row["key"] for row in skills})


def generate(db: Session, user_id: uuid.UUID) -> tuple[AssessmentSnapshot, bool]:
    # The parent-row lock also serializes callers whose profile is not yet created.
    db.scalar(select(User).where(User.id == user_id).with_for_update())
    profile = db.scalar(select(Profile).where(Profile.user_id == user_id).with_for_update())
    directions = get_direction_catalog()
    direction = next(
        (row for row in directions if profile and row["key"] == profile.direction_key),
        None,
    )
    now = datetime.now(UTC)
    ruleset = _ruleset()
    ruleset_version = str(ruleset["version"])
    freshness = ruleset["freshness_days"]
    engine_rules = Ruleset(
        version=ruleset_version,
        observed_signal_days=int(freshness["observed_signal"]),
        assessed_days=int(freshness["assessed"]),
        artifact_days=int(freshness["evaluated_artifact"]),
    )
    if direction is None:
        # Return a persisted, explicit incomplete-profile result without inventing targets
        # or treating absent information as deficiency.
        input_snapshot: dict[str, Any] = {
            "direction_key": None,
            "assessment_status": "insufficient_profile",
            "taxonomy_version": "1.0",
            "ruleset_version": ruleset_version,
            "engine_version": ENGINE_VERSION,
            "evidence": [],
        }
        canonical = json.dumps(input_snapshot, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        latest = db.scalar(
            select(AssessmentSnapshot)
            .where(AssessmentSnapshot.user_id == user_id)
            .order_by(AssessmentSnapshot.generated_at.desc(), AssessmentSnapshot.id.desc())
            .limit(1)
        )
        if latest and latest.inputs_digest == digest and latest.engine_version == ENGINE_VERSION:
            return latest, False
        snapshot = AssessmentSnapshot(
            user_id=user_id,
            direction_key=None,
            assessment_status="insufficient_profile",
            taxonomy_version="1.0",
            ruleset_version=ruleset_version,
            engine_version=ENGINE_VERSION,
            inputs_digest=digest,
            input_snapshot=input_snapshot,
            findings=[],
            limitations=[
                "Complete your profile and choose a supported career direction "
                "to assess relevant skills.",
                "No skill deficiencies or career gaps can be inferred without "
                "a selected direction.",
            ],
            generated_at=now,
        )
        db.add(snapshot)
        db.flush()
        return snapshot, True

    evidence_rows = db.scalars(
        select(EvidenceItem)
        .where(EvidenceItem.user_id == user_id, EvidenceItem.withdrawn_at.is_(None))
        .order_by(EvidenceItem.id)
    ).all()
    latest_sync = db.scalar(
        select(SyncRun)
        .where(SyncRun.user_id == user_id, SyncRun.provider == "github")
        .order_by(SyncRun.started_at.desc())
        .limit(1)
    )
    failed_sync = (
        latest_sync
        if latest_sync
        and latest_sync.status == "failed"
        and latest_sync.safe_error_code != "github_connection_changed"
        else None
    )
    skill_links = db.scalars(
        select(EvidenceSkill)
        .join(EvidenceItem, EvidenceSkill.evidence_id == EvidenceItem.id)
        .where(EvidenceItem.user_id == user_id, EvidenceItem.withdrawn_at.is_(None))
    ).all()
    linked: dict[str, list[EvidenceItem]] = {}
    evidence_by_id = {item.id: item for item in evidence_rows}
    for link in skill_links:
        evidence_item = evidence_by_id.get(link.evidence_id)
        if (
            evidence_item is not None
            and evidence_item.source != "synthetic"
            and evidence_item.provenance.get("synthetic") is not True
        ):
            linked.setdefault(link.skill_key, []).append(evidence_item)
    # Project evidence is also declared and can appear in provenance via its evidence row.
    skills_by_key = {row["key"]: row for row in get_skills()}
    targets: dict[str, dict[str, Any]] = {row["skill_key"]: row for row in direction["targets"]}
    skill_inputs: list[SkillInput] = []
    input_evidence: list[dict[str, Any]] = []
    for key, skill in skills_by_key.items():
        mapped: list[Evidence] = []
        raw: list[dict[str, Any]] = []
        for row in linked.get(key, []):
            stale_days = freshness.get(row.strength_class)
            fresh_until = row.fresh_until or (
                row.collected_at + timedelta(days=int(stale_days)) if stale_days else None
            )
            provenance = json.dumps(row.provenance, sort_keys=True, separators=(",", ":"))
            mapped.append(
                Evidence(
                    id=str(row.id),
                    source=row.source,
                    evidence_type=row.evidence_type,
                    strength=row.strength_class,
                    availability=row.availability,
                    collected_at=row.collected_at,
                    fresh_until=fresh_until,
                    provenance=provenance,
                )
            )
            raw.append(
                {
                    "id": str(row.id),
                    "source": row.source,
                    "evidence_type": row.evidence_type,
                    "strength_class": row.strength_class,
                    "availability": row.availability,
                    "provenance": row.provenance,
                    "payload": row.payload,
                    "collected_at": row.collected_at.isoformat(),
                    "fresh_until": fresh_until.isoformat() if fresh_until else None,
                    "freshness": (
                        "not_applicable"
                        if fresh_until is None
                        else "fresh"
                        if fresh_until >= now
                        else "stale"
                    ),
                }
            )
        if failed_sync:
            mapped.append(
                Evidence(
                    id=str(failed_sync.id),
                    source="github",
                    evidence_type="github_sync",
                    strength="observed_signal",
                    availability="failed",
                    collected_at=failed_sync.started_at,
                    fresh_until=None,
                    provenance="{}",
                )
            )
        input_evidence.extend(raw)
        target = targets[key]
        declared_level = None
        declared = sorted(
            (
                row
                for row in linked.get(key, [])
                if row.strength_class == "declared"
                and row.evidence_type == "skill_declaration"
                and row.availability == "available"
            ),
            key=lambda row: (row.collected_at, row.id),
        )
        if declared:
            level = declared[-1].payload.get("level")
            if isinstance(level, str):
                declared_level = {"beginner": 1, "intermediate": 2, "advanced": 3}.get(level)
        assessment: AssessmentEvidence | None = None
        assessment_rows = sorted(
            (
                row
                for row in linked.get(key, [])
                if row.strength_class == "assessed" and row.availability == "available"
            ),
            key=lambda row: (row.collected_at, row.id),
        )
        for row in reversed(assessment_rows):
            level = row.payload.get("level")
            if isinstance(level, int) and not isinstance(level, bool) and level in {0, 1, 2}:
                assessment = AssessmentEvidence(
                    id=str(row.id),
                    level=level,
                    submitted_at=row.collected_at,
                    repeated=row.payload.get("repeated_items") is True,
                )
                break
        artifact: ArtifactAttestation | None = None
        artifact_rows = [
            row
            for row in linked.get(key, [])
            if row.availability == "available"
            and row.strength_class == "evaluated_artifact"
            and row.evidence_type == "project_criterion"
            and row.provenance.get("verification_status") == "verified"
            and isinstance(row.payload.get("level"), int)
            and not isinstance(row.payload.get("level"), bool)
            and row.payload.get("level") in {2, 3}
            and row.payload.get("method") in {"D", "H"}
        ]

        # Prefer the strongest fresh attestation. If every matching attestation
        # is stale, keep the strongest historical level so the engine can label
        # it stale rather than silently treating the evidence as absent.
        def artifact_is_fresh(row: EvidenceItem) -> bool:
            expires_at = row.fresh_until or (
                row.collected_at + timedelta(days=engine_rules.artifact_days)
            )
            return expires_at >= now

        artifact_rows.sort(
            key=lambda row: (
                artifact_is_fresh(row),
                int(row.payload["level"]),
                row.collected_at,
                row.id,
            ),
            reverse=True,
        )
        if artifact_rows:
            row = artifact_rows[0]
            level = row.payload.get("level")
            method = row.payload.get("method")
            if not isinstance(level, int) or isinstance(level, bool) or method not in {"D", "H"}:
                raise RuntimeError("Validated project evidence changed during snapshot assembly.")
            artifact = ArtifactAttestation(
                id=str(row.id),
                level=level,
                method=method,
                verified_at=row.collected_at,
                heuristic=row.payload.get("heuristic") is True,
            )
        skill_inputs.append(
            SkillInput(
                key=key,
                label=skill["label"],
                target_level=target["target_level"],
                criticality=target["criticality"],
                ceiling=skill["artifact_ceiling"],
                declared_level=declared_level,
                evidence=tuple(mapped),
                assessment=assessment,
                artifact=artifact,
            )
        )
    if failed_sync:
        # Snapshot source state independently; a failed sync is not a negative skill signal.
        input_evidence.append(
            {
                "source": "github",
                "availability": "failed",
                "sync_id": str(failed_sync.id),
                "collected_at": failed_sync.started_at.isoformat(),
            }
        )
    bank_versions: dict[str, list[str]] = {}
    for item in input_evidence:
        if item.get("evidence_type") != "assessment_result":
            continue
        payload = item.get("payload", {})
        provenance = item.get("provenance", {})
        skill_key = payload.get("skill_key") if isinstance(payload, dict) else None
        bank_version = provenance.get("bank_version") if isinstance(provenance, dict) else None
        if isinstance(skill_key, str) and isinstance(bank_version, str):
            module = skill_key.split(".", 1)[0]
            bank_versions.setdefault(module, []).append(bank_version)
    bank_versions = {module: sorted(set(versions)) for module, versions in bank_versions.items()}
    template_document = _recommendation_templates()
    input_snapshot = {
        "recommendation_template_version": template_document["version"],
        "direction_key": profile.direction_key if profile else None,
        "taxonomy_version": "1.0",
        "ruleset_version": ruleset_version,
        "engine_version": ENGINE_VERSION,
        "bank_versions": bank_versions,
        "evidence": sorted(
            input_evidence, key=lambda item: (item.get("id", ""), item.get("sync_id", ""))
        ),
        "failed_github_sync_id": str(failed_sync.id) if failed_sync else None,
        "partial_github_sync_id": (
            str(latest_sync.id) if latest_sync and latest_sync.status == "partial" else None
        ),
    }
    canonical = json.dumps(
        input_snapshot, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    latest = db.scalar(
        select(AssessmentSnapshot)
        .where(AssessmentSnapshot.user_id == user_id)
        .order_by(AssessmentSnapshot.generated_at.desc(), AssessmentSnapshot.id.desc())
        .limit(1)
    )
    if latest and latest.inputs_digest == digest and latest.engine_version == ENGINE_VERSION:
        return latest, False
    result = evaluate(tuple(skill_inputs), now, ruleset=engine_rules)
    snapshot = AssessmentSnapshot(
        user_id=user_id,
        direction_key=profile.direction_key if profile else None,
        assessment_status="ready",
        taxonomy_version="1.0",
        ruleset_version=result.ruleset_version,
        engine_version=result.engine_version,
        inputs_digest=digest,
        input_snapshot=input_snapshot,
        findings=[
            {
                "skill_key": f.skill_key,
                "skill_label": f.skill_label,
                "category": f.category,
                "capability": f.capability,
                "evidence_status": f.evidence_status,
                "confidence": f.confidence,
                "declared_level": f.declared_level,
                "observed_signal_count": f.observed_signal_count,
                "stale_evidence_count": f.stale_evidence_count,
                "assessment_repeated": f.assessment_repeated,
                "gap_status": f.gap_status,
                "gap_size": f.gap_size,
                "target_level": f.target_level,
                "criticality": f.criticality,
                "ceiling": f.ceiling,
                "declaration_status": f.declaration_status,
                "target_exceeds_ceiling": f.target_exceeds_ceiling,
                "explanation": f.explanation,
                "evidence_refs": [
                    {
                        "id": ref.id,
                        "source": ref.source,
                        "evidence_type": ref.evidence_type,
                        "strength_class": ref.strength_class,
                        "availability": ref.availability,
                        "collected_at": ref.collected_at.isoformat(),
                        "freshness": ref.freshness,
                        "provenance": ref.provenance,
                    }
                    for ref in f.evidence_refs
                ],
                "limitations": list(f.limitations),
                "rule_ids": list(f.rule_ids),
            }
            for f in result.findings
        ],
        limitations=[
            *result.limitations,
            *(
                ["The latest GitHub sync was partial. Some observations may be unavailable."]
                if input_snapshot["partial_github_sync_id"]
                else []
            ),
        ],
        generated_at=now,
    )
    db.add(snapshot)
    db.flush()
    recommendations = generate_recommendations(
        result.findings,
        tuple(row["key"] for row in skills_by_key.values()),
        template_document,
        template_version=str(template_document["version"]),
    )
    for item in recommendations:
        db.add(Recommendation(snapshot_id=snapshot.id, user_id=user_id, **item))
    db.flush()

    # Auto-verification is based only on a later, newly persisted snapshot and
    # appends an audit event; it never mutates the historical recommendation.
    latest_recommendations = db.scalars(
        select(Recommendation)
        .where(
            Recommendation.user_id == user_id,
            Recommendation.snapshot_id != snapshot.id,
        )
        .order_by(Recommendation.id)
        .with_for_update()
    ).all()
    findings_by_key = {item["skill_key"]: item for item in snapshot.findings}
    current_input_evidence = snapshot.input_snapshot.get("evidence", [])
    if isinstance(current_input_evidence, list):
        for previous in latest_recommendations:
            current = findings_by_key.get(previous.skill_key)
            if not completion_satisfied(previous.completion_rule, current, current_input_evidence):
                continue
            last_event = db.scalar(
                select(RecommendationProgress)
                .where(RecommendationProgress.recommendation_id == previous.id)
                .order_by(
                    RecommendationProgress.created_at.desc(), RecommendationProgress.id.desc()
                )
                .limit(1)
            )
            if last_event is None or last_event.event not in {"auto_verified", "dismissed"}:
                db.add(
                    RecommendationProgress(
                        recommendation_id=previous.id,
                        user_id=user_id,
                        event="auto_verified",
                        note=None,
                        created_at=now,
                    )
                )
    db.flush()
    return snapshot, True


def get_owned(db: Session, user_id: uuid.UUID, snapshot_id: uuid.UUID) -> AssessmentSnapshot | None:
    return db.scalar(
        select(AssessmentSnapshot).where(
            AssessmentSnapshot.user_id == user_id, AssessmentSnapshot.id == snapshot_id
        )
    )
