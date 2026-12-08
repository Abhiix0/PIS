# NexGauge 2.0 — Domain model

Source of truth: `docs/PRODUCT_SPEC.md §16`, §24. This document makes the entities,
relationships and invariants precise and implementation-ready. Where this
document and the plan disagree, the plan wins; record the discrepancy in
`consistency-review.md`.

## Entities and responsibility (24 tables; 6 content/reference)

| Entity | Responsibility | Key fields | Constraints |
|---|---|---|---|
| `users` | Identity | `auth_subject` (unique), `email`, `status` (active\|suspended), `sessions_valid_after` | unique(auth_subject) |
| `profiles` | Student profile | `user_id` (PK, FK), `display_name`, `branch`, `graduation_year`, `cgpa` (nullable), `direction_key`, `onboarding_completed_at` | CHECK cgpa 0–10; CHECK graduation_year 2000–2100 |
| `content_versions` | Published content registry | `kind`, `version`, `checksum`, `published_at` | unique(kind, version) |
| `skills` | Taxonomy | `key` (PK), `dimension_key`, `dimension_label`, `label`, `description`, `introduced_in`, `retired_in`, `assessable` | key never reused |
| `skill_mappings` | History across taxonomy changes | `from_key`, `to_key`, `kind` (rename\|split\|merge), `in_version` | PK(from,to,in_version) |
| `directions` | Career directions | `key`, `label`, `description`, `introduced_in` | |
| `direction_targets` | Targets per direction | `direction_key`, `skill_key`, `target_level`, `criticality` (core\|supporting), `profile_version` | PK(direction,skill,version); CHECK level 1–3 |
| `assessment_items` | Item bank | `id`, `bank_version`, `skill_key`, `level`, `kind`, `stem`, `options` (jsonb), `answer_key` (jsonb), `explanation`, `status`, `replaces_id` | immutable once published |
| `assessment_attempts` | One module attempt | `id`, `user_id`, `module_key`, `bank_version`, `status`, `started_at`, `submitted_at`, `repeated_items` | partial unique: one in_progress per (user,module) |
| `attempt_items` | Served items + responses | `attempt_id`, `item_id`, `position`, `response` (jsonb), `is_correct`, `answered_at` | PK(attempt_id,item_id) |
| `attempt_results` | Immutable per-skill result | `attempt_id`, `skill_key`, `l1_correct`, `l1_total`, `l2_correct`, `l2_total`, `level_reached` (nullable) | PK(attempt,skill); immutable trigger |
| `integration_connections` | GitHub link | `user_id`, `provider` ('github'), `external_username`, `status`, `connected_at`, `disconnected_at` | partial unique(user,provider) WHERE status<>'disconnected' |
| `sync_runs` | Sync audit | `connection_id`, `status`, `started_at`, `completed_at`, `repos_seen`, `observations_created`, `safe_error_code`, `rate_limit_remaining`, `ingestion_version` | partial unique(connection_id) WHERE status='running' |
| `source_observations` | Raw typed GitHub facts | `user_id`, `sync_run_id`, `observation_type`, `source_object_id`, `payload` (jsonb), `payload_version`, `observed_at`, `collected_at` | unique(sync_run_id, observation_type, source_object_id) |
| `evidence_items` | Unified evidence | see §16.2 | index(user_id, strength_class, evaluation_status) |
| `evidence_skill_links` | Evidence↔skill | `evidence_id`, `skill_key`, `relation` (supports\|contradicts), `level_hint` | PK(evidence_id, skill_key) |
| `project_submissions` | Project record | `user_id`, `title`, `repo_full_name`, `pinned_sha`, `default_branch`, `deployed_url`, `owner_verified`, `status`, `rubric_version`, `submitted_at`, `evaluated_at` | unique(user_id, repo_full_name, pinned_sha) |
| `project_criteria_results` | Per-criterion outcome | `submission_id`, `criterion_key`, `skill_key`, `level`, `method` (D\|H), `claim_pointer`, `outcome`, `detail` (jsonb), `checked_at` | PK(submission, criterion) |
| `assessment_snapshots` | Immutable snapshot header | `user_id`, `direction_key`, `taxonomy_version`, `ruleset_version`, `bank_version`, `engine_version`, `inputs_digest`, `generated_at` | immutable |
| `snapshot_skill_results` | One row per skill | `snapshot_id`, `skill_key`, `skill_label`, `capability`, `evidence_status`, `confidence`, `target_level`, `criticality`, `gap_status`, `gap_size`, `rule_ids` (jsonb), `explanation` (jsonb), `ceiling` | PK(snapshot,skill); immutable |
| `snapshot_evidence_refs` | Evidence used | `snapshot_id`, `skill_key`, `evidence_id`, `role` | PK(snapshot,skill,evidence); immutable |
| `recommendations` | Generated per snapshot | `id`, `snapshot_id`, `user_id`, `type`, `skill_key`, `priority`, `active`, `problem`, `evidence_refs`, `prioritization_reason`, `action`, `expected_outcome`, `completion_rule` (jsonb) | unique(snapshot_id, priority); immutable |
| `recommendation_progress` | Event log | `recommendation_id`, `user_id`, `event`, `note`, `created_at` | append-only |
| `audit_events` | Security-relevant events | `actor_user_id`, `action`, `target_type`, `created_at` | append-only; no personal data |

Deliberately omitted: `demo` flags, `data_requests`, ML/model tables, per-dimension
numeric scores, a `declarations` table (declarations are `declared` evidence items).

## Relationships

- `users 1—1 profiles`
- `users 1—* integration_connections 1—* sync_runs 1—* source_observations`
- `users 1—* evidence_items *—* skills` (through `evidence_skill_links`)
- `users 1—* assessment_attempts 1—* attempt_items *—1 assessment_items`
- `attempt_results` derive from `assessment_attempts`
- `users 1—* project_submissions 1—* project_criteria_results`
- `users 1—* assessment_snapshots 1—* snapshot_skill_results`
- `assessment_snapshots 1—* snapshot_evidence_refs`
- `assessment_snapshots 1—* recommendations 1—* recommendation_progress`

## Evidence model (§16)

### Strength classes

| Class | Source | Establishes | Ceiling |
|---|---|---|---|
| `declared` | self-report | a claim | `declared_only` |
| `observed_signal` | public GitHub tree | a repo contains a kind of artifact | `indicated` |
| `assessed` | submitted, server-scored attempt | performance on reviewed items | `working` |
| `evaluated_artifact` | project criterion verified by deterministic check | a claimed artifact exists and meets a rule | `proficient` (only §17.5 skills) |

### `evidence_items` fields

`id`, `user_id`, `strength_class`, `source_type`
(`self_report | github_signal | assessment_attempt | project_criterion`),
`origin_id`, `summary`, `payload` (jsonb), `evaluation_status`
(`pending | valid | insufficient | rejected | collection_failed`),
`collected_at`, `last_verified_at`, `fresh_until`, `supersedes_id`,
`created_at`. Links via `evidence_skill_links(evidence_id, skill_key, relation,
level_hint)`.

### Freshness windows (proposed, unvalidated)

| Class | Fresh for |
|---|---|
| `declared` | n/a (age displayed) |
| `observed_signal` | 30 days |
| `assessed` | 180 days |
| `evaluated_artifact` | 90 days |

## Invariants

- Evidence is **append-only**. Re-collection creates a new item that supersedes
  the old; superseded items remain visible in history and are excluded from
  "current" evidence. Evidence is never mutated except `evaluation_status` and
  `last_verified_at` in explicitly named functions.
- Snapshot tables (`assessment_snapshots`, `snapshot_skill_results`,
  `snapshot_evidence_refs`, `recommendations`) and `attempt_results` are
  **immutable**: triggers reject UPDATE, and reject DELETE unless the
  transaction sets `nexgauge.allow_user_delete = 'on'` (deletion path only).
- `audit_events` and `recommendation_progress` are **append-only**: UPDATE and
  DELETE rejected with no bypass.
- Primary keys are `uuid` (`gen_random_uuid()`). Timestamps are `timestamptz`
  UTC. Enums are `text` + CHECK. Every user-owned table has `user_id` with
  `ON DELETE CASCADE` from `users`.
- **CGPA is never an engine input.** Enforced by import-linter contract (engine
  imports only stdlib) and a digest-invariance test (changing CGPA does not
  change a snapshot's `inputs_digest`).
- **Missing is not zero.** `not_assessed` (no evidence) is distinct from
  `not_yet_demonstrated` (assessed and failed the foundational criteria).
- A skill key is **never reused**; taxonomy evolution is append-only
  (`introduced_in`/`retired_in`); splits/merges recorded in `skill_mappings`.
- Declared evidence and observed signals are always displayed alongside
  established capability but never used to raise it.
- Answer keys live only in `assessment_items`; attempt response serializers
  structurally exclude `answer_key` and `explanation` before submission.
- Derived information (capability, gap, confidence) is **never stored as
  evidence**; it lives in snapshots and carries rule ids and evidence refs.
