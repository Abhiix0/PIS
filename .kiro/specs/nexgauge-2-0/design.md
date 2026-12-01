# Design Document

## Overview

NexGauge 2.0 is a desktop-first skill-evidence tracker that answers a focused question for a technical student: which software-engineering skills have I **demonstrated**, which have I only **claimed**, and which are still **unknown**? It then produces traceable next steps and tracks whether those steps change the evidence.

The system is a full rebuild. The shell is Tauri 2 (Rust), the frontend is React 18 / TypeScript / Vite running inside that shell, and the backend is a FastAPI modular monolith backed by PostgreSQL. A pure, deterministic Python module (`engine/`) converts gathered evidence into per-skill capability states, gap analysis, and recommendations without touching the database or making HTTP calls. All business rules execute on the server; the frontend renders engine output without recomputing it.

Evidence is split into four ordered strength classes — `declared`, `observed_signal`, `assessed`, `evaluated_artifact` — that are never silently merged. Missing evidence is never coerced to zero: "not assessed" means unknown, not "assessed and failed." Snapshots are immutable timestamped records of engine output; improvement is claimed only from new, strong evidence under comparable content versions. CGPA is stored on the user profile for display only and is structurally excluded from every engine input.

The ₹0/month hosting constraint is a hard requirement: no paid cloud service may be introduced. The guaranteed path is a single `docker compose up` that starts Postgres and the API locally.

---

## Architecture

### System Architecture Diagram

```mermaid
graph TD
    subgraph Tauri2["Tauri 2 Desktop Shell (Rust)"]
        RS[Rust: loopback listener\nPKCE callback + keychain\ntoken_save / token_load / token_clear]
        FE[React 18 + TypeScript\nVite · TanStack Query\nGenerated API client]
        RS <-->|Tauri commands| FE
    end

    FE -->|HTTPS Bearer access_token| API

    subgraph Backend["FastAPI Modular Monolith (Python 3.12)"]
        direction TB
        ROUTER[Routers]
        IDENTITY[identity]
        PROFILES[profiles]
        TAXONOMY[taxonomy]
        EVIDENCE[evidence]
        INTEGRATIONS[integrations]
        ASSESSMENTS[assessments]
        PROJECTS[projects]
        SNAPSHOTS[snapshots]
        RECS[recommendations]
        PROGRESS[progress]
        PRIVACY[privacy]
        AUDIT[audit]
        ENGINE[engine/\npure Python\nno I/O]

        ROUTER --> IDENTITY
        IDENTITY --> PROFILES --> TAXONOMY --> EVIDENCE
        EVIDENCE --> INTEGRATIONS
        EVIDENCE --> ASSESSMENTS
        EVIDENCE --> PROJECTS
        INTEGRATIONS --> SNAPSHOTS
        ASSESSMENTS --> SNAPSHOTS
        PROJECTS --> SNAPSHOTS
        SNAPSHOTS --> RECS --> PROGRESS
        SNAPSHOTS -.->|calls pure fn| ENGINE
    end

    Backend -->|SQLAlchemy 2 / psycopg 3| PG[(PostgreSQL 16)]
    Backend -->|httpx, server token| GH[GitHub REST API]
    Backend -->|JWKS fetch, RS256 verify| OIDC[Google OIDC]

    Browser[System Browser\nGoogle sign-in page] <-->|PKCE loopback redirect| RS
```

### Component Overview

| Component | Technology | Responsibility |
|---|---|---|
| **Tauri 2 Rust shell** | Rust, `tauri`, `keyring` | Loopback PKCE listener; OS keychain via `keyring` crate; Tauri commands exposed to JS |
| **React frontend** | React 18, TypeScript strict, Vite, TanStack Query, React Router v6 | UI rendering, server-state cache, navigation; never computes capability or recommendations |
| **Generated API client** | `openapi-typescript` + hand-thin typed `fetch` wrapper | Types generated from `backend/openapi.json`; RFC 9457 error parsing; `AbortController` timeout |
| **FastAPI backend** | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (sync), psycopg 3, Alembic | All business logic; JWT verification; module-boundary enforcement via import-linter |
| **Engine** | Pure Python, standard library only | R1–R9 capability rules; gap analysis; recommendation prioritization; deterministic, no I/O |
| **PostgreSQL 16** | PostgreSQL | Durable storage; triggers for immutability; partial unique indexes; keyset pagination |
| **Content YAML** | YAML + Pydantic validators | Taxonomy, item bank, rubric, ruleset, templates; versioned and published to DB at deploy |
| **GitHub REST API** | httpx, server-side token | Public repo tree fetching for signals; commit/PR checks for project verification |

---

## Data Models

### `users`

| Column | Type | Constraints |
|---|---|---|
| `id` | uuid | PK, `gen_random_uuid()` |
| `auth_subject` | text | NOT NULL, UNIQUE (Google `sub` claim) |
| `email` | text | NOT NULL |
| `status` | text | NOT NULL, CHECK IN ('active','suspended','deleted') |
| `sessions_valid_after` | timestamptz | NOT NULL, DEFAULT `epoch` |
| `created_at` | timestamptz | NOT NULL, DEFAULT now() |

Index: `users(auth_subject)` unique. Trigger: no UPDATE/DELETE except via `nexgauge.allow_user_delete` session variable.

### `profiles`

| Column | Type | Constraints |
|---|---|---|
| `user_id` | uuid | PK, FK → `users(id)` ON DELETE CASCADE |
| `display_name` | text | NOT NULL, CHECK length 1–80 |
| `branch` | text | NOT NULL, CHECK length 1–80 |
| `graduation_year` | integer | NOT NULL, CHECK 2000–2100 |
| `cgpa` | numeric(4,2) | NULLABLE, CHECK 0.00–10.00 |
| `direction_key` | text | NULLABLE, FK → `directions(key)` |
| `onboarding_completed_at` | timestamptz | NULLABLE |
| `updated_at` | timestamptz | NOT NULL |

**CGPA isolation**: `cgpa` is stored here and never passed to the engine. The Engine dataclasses contain no field named `cgpa`, `grade`, `gpa`, `grade_point`, or `cumulative_gpa`. A test asserts this by inspecting declared field names of all Engine dataclasses.

### `content_versions`

| Column | Type | Constraints |
|---|---|---|
| `id` | uuid | PK |
| `kind` | text | NOT NULL, CHECK IN ('taxonomy','bank','rubric','ruleset','recommendations','explanations') |
| `version` | text | NOT NULL |
| `checksum` | text | NOT NULL (SHA-256 of canonical YAML) |
| `published_at` | timestamptz | NOT NULL |

UNIQUE(`kind`, `version`). Trigger: reject ALL UPDATE. `Content_Sync` is a no-op when `(kind, version, checksum)` matches; errors when `(kind, version)` exists with a different checksum.

### `skills`

| Column | Type | Constraints |
|---|---|---|
| `key` | text | PK (e.g. `PF.core_constructs`) — never reused |
| `dimension_key` | text | NOT NULL (e.g. `PF`) |
| `dimension_label` | text | NOT NULL |
| `label` | text | NOT NULL |
| `description` | text | NOT NULL |
| `introduced_in` | text | NOT NULL (taxonomy version) |
| `retired_in` | text | NULLABLE |
| `assessable` | boolean | NOT NULL |
| `artifact_ceiling` | integer | NOT NULL (2 or 3; 3 only for VC/testing/delivery) |

### `skill_mappings`

| Column | Type | Constraints |
|---|---|---|
| `from_key` | text | NOT NULL |
| `to_key` | text | NOT NULL |
| `kind` | text | NOT NULL, CHECK IN ('rename','split','merge') |
| `in_version` | text | NOT NULL |

PK(`from_key`, `to_key`, `in_version`).

### `directions` and `direction_targets`

**`directions`**: `key` (PK text), `label`, `description`, `introduced_in`, `status` (CHECK IN ('draft','published')).

**`direction_targets`**: `direction_key` (FK), `skill_key` (FK), `target_level` (integer 1–3), `criticality` (CHECK IN ('core','supporting')), `profile_version` (text). PK(`direction_key`, `skill_key`, `profile_version`).

### `assessment_items`

| Column | Type | Constraints |
|---|---|---|
| `id` | text | PK (stable content-defined ID) |
| `bank_version` | text | NOT NULL |
| `module_key` | text | NOT NULL (dimension key: PF/BE/DB/SE) |
| `skill_key` | text | NOT NULL, FK → `skills` |
| `level` | integer | NOT NULL, CHECK IN (1, 2) |
| `kind` | text | NOT NULL, CHECK IN ('single','multi','exact') |
| `stem` | text | NOT NULL, UNIQUE |
| `options` | jsonb | NULLABLE (null for `exact`) |
| `answer_key` | jsonb | NOT NULL |
| `explanation` | text | NOT NULL |
| `status` | text | NOT NULL, CHECK IN ('active','retired') |
| `replaces_id` | text | NULLABLE, FK → `assessment_items(id)` |

Index: (`skill_key`, `level`, `status`). Trigger: reject UPDATE once `bank_version` is published; a new version creates a new row with `replaces_id` pointing to the old one. Per skill-level group of 3 items, at most one `kind = 'single'`.

### `assessment_attempts`

| Column | Type | Constraints |
|---|---|---|
| `id` | uuid | PK |
| `user_id` | uuid | FK → `users` ON DELETE CASCADE |
| `module_key` | text | NOT NULL |
| `bank_version` | text | NOT NULL |
| `status` | text | NOT NULL, CHECK IN ('in_progress','submitted','abandoned') |
| `repeated_items` | boolean | NOT NULL, DEFAULT false |
| `started_at` | timestamptz | NOT NULL |
| `submitted_at` | timestamptz | NULLABLE |

Partial unique index: `(user_id, module_key)` WHERE `status = 'in_progress'` — enforces at most one active attempt per user per module.

### `attempt_items`

| Column | Type | Constraints |
|---|---|---|
| `attempt_id` | uuid | FK → `assessment_attempts` |
| `item_id` | text | FK → `assessment_items` |
| `position` | integer | NOT NULL |
| `response` | jsonb | NULLABLE |
| `is_correct` | boolean | NULLABLE (set on submit) |
| `answered_at` | timestamptz | NULLABLE |

PK(`attempt_id`, `item_id`).

### `attempt_results`

| Column | Type | Constraints |
|---|---|---|
| `attempt_id` | uuid | FK → `assessment_attempts` |
| `skill_key` | text | FK → `skills` |
| `l1_correct` | integer | NOT NULL |
| `l1_total` | integer | NOT NULL |
| `l2_correct` | integer | NOT NULL |
| `l2_total` | integer | NOT NULL |
| `level_reached` | integer | NULLABLE (0, 1, or 2; null if insufficient) |

PK(`attempt_id`, `skill_key`). Trigger: reject ALL UPDATE and DELETE (except via `nexgauge.allow_user_delete`).

### `evidence_items`

| Column | Type | Constraints |
|---|---|---|
| `id` | uuid | PK |
| `user_id` | uuid | FK → `users` ON DELETE CASCADE |
| `strength_class` | text | NOT NULL, CHECK IN ('declared','observed_signal','assessed','evaluated_artifact') |
| `source_type` | text | NOT NULL, CHECK IN ('self_report','github_signal','assessment_attempt','project_criterion') |
| `origin_id` | uuid | NULLABLE (FK to producing row) |
| `sync_run_id` | uuid | NULLABLE, FK → `sync_runs` |
| `attempt_id` | uuid | NULLABLE, FK → `assessment_attempts` |
| `submission_id` | uuid | NULLABLE, FK → `project_submissions` |
| `summary` | text | NOT NULL |
| `payload` | jsonb | NOT NULL |
| `evaluation_status` | text | NOT NULL, CHECK IN ('pending','valid','insufficient','rejected','collection_failed') |
| `collected_at` | timestamptz | NOT NULL |
| `last_verified_at` | timestamptz | NULLABLE |
| `fresh_until` | timestamptz | NULLABLE |
| `supersedes_id` | uuid | NULLABLE, FK → `evidence_items(id)` |
| `created_at` | timestamptz | NOT NULL |

Index: `(user_id, strength_class, evaluation_status)`, `(user_id, supersedes_id)`. Evidence is append-only; re-collection creates a new row linked via `supersedes_id`.

### `evidence_skill_links`

| Column | Type | Constraints |
|---|---|---|
| `evidence_id` | uuid | FK → `evidence_items` |
| `skill_key` | text | FK → `skills` |
| `relation` | text | NOT NULL, CHECK IN ('supports','contradicts') |
| `level_hint` | integer | NULLABLE |

PK(`evidence_id`, `skill_key`).

### `integration_connections`

| Column | Type | Constraints |
|---|---|---|
| `id` | uuid | PK |
| `user_id` | uuid | FK → `users` ON DELETE CASCADE |
| `provider` | text | NOT NULL, CHECK = 'github' |
| `external_username` | text | NOT NULL |
| `status` | text | NOT NULL, CHECK IN ('connected','disconnected') |
| `connected_at` | timestamptz | NOT NULL |
| `disconnected_at` | timestamptz | NULLABLE |

Partial unique index: `(user_id, provider)` WHERE `status = 'connected'`.

### `sync_runs`

| Column | Type | Constraints |
|---|---|---|
| `id` | uuid | PK |
| `connection_id` | uuid | FK → `integration_connections` |
| `user_id` | uuid | FK → `users` |
| `status` | text | NOT NULL, CHECK IN ('running','completed','failed','partial') |
| `started_at` | timestamptz | NOT NULL |
| `completed_at` | timestamptz | NULLABLE |
| `repos_seen` | integer | NULLABLE |
| `observations_created` | integer | NULLABLE |
| `safe_error_code` | text | NULLABLE |
| `retry_after` | integer | NULLABLE (seconds) |
| `ingestion_version` | text | NOT NULL |

Partial unique index: `(connection_id)` WHERE `status = 'running'` — prevents concurrent syncs for one user.

### `source_observations`

| Column | Type | Constraints |
|---|---|---|
| `id` | uuid | PK |
| `user_id` | uuid | FK → `users` |
| `sync_run_id` | uuid | NOT NULL, FK → `sync_runs` |
| `observation_type` | text | NOT NULL (e.g. `repo_has_ci`) |
| `source_object_id` | text | NOT NULL (repo full_name) |
| `payload` | jsonb | NOT NULL |
| `payload_version` | text | NOT NULL |
| `observed_at` | timestamptz | NOT NULL |
| `collected_at` | timestamptz | NOT NULL |

UNIQUE(`sync_run_id`, `observation_type`, `source_object_id`).

### `project_submissions`

| Column | Type | Constraints |
|---|---|---|
| `id` | uuid | PK |
| `user_id` | uuid | FK → `users` ON DELETE CASCADE |
| `title` | text | NOT NULL |
| `repo_full_name` | text | NOT NULL |
| `pinned_sha` | text | NOT NULL |
| `default_branch` | text | NOT NULL |
| `owner_verified` | boolean | NOT NULL |
| `status` | text | NOT NULL, CHECK IN ('submitted','evaluated','error') |
| `rubric_version` | text | NOT NULL |
| `submitted_at` | timestamptz | NOT NULL |
| `evaluated_at` | timestamptz | NULLABLE |

UNIQUE(`user_id`, `repo_full_name`, `pinned_sha`).

### `project_criteria_results`

| Column | Type | Constraints |
|---|---|---|
| `submission_id` | uuid | FK → `project_submissions` |
| `criterion_key` | text | NOT NULL (e.g. `PRJ-VC-2`) |
| `skill_key` | text | NOT NULL |
| `level` | integer | NOT NULL (2 or 3) |
| `method` | text | NOT NULL, CHECK IN ('D','H') |
| `claim_pointer` | text | NULLABLE (normalized file path) |
| `outcome` | text | NOT NULL, CHECK IN ('verified','failed','unverifiable_ownership','unverifiable_error') |
| `detail` | jsonb | NOT NULL (counts, matched line numbers only — no source content) |
| `checked_at` | timestamptz | NOT NULL |

PK(`submission_id`, `criterion_key`).

### `assessment_snapshots`

| Column | Type | Constraints |
|---|---|---|
| `id` | uuid | PK |
| `user_id` | uuid | FK → `users` ON DELETE CASCADE |
| `direction_key` | text | NOT NULL |
| `taxonomy_version` | text | NOT NULL |
| `ruleset_version` | text | NOT NULL |
| `bank_version` | text | NOT NULL |
| `engine_version` | text | NOT NULL |
| `inputs_digest` | text | NOT NULL (SHA-256) |
| `generated_at` | timestamptz | NOT NULL |

Index: `(user_id, generated_at DESC)`. Trigger: reject ALL UPDATE and DELETE (except via `nexgauge.allow_user_delete`). Deduplication: if the latest snapshot for the user has the same `inputs_digest`, same content versions, and same engine version, `POST /api/v1/snapshots` returns the existing row with HTTP 200 and writes nothing.

### `snapshot_skill_results`

| Column | Type | Constraints |
|---|---|---|
| `snapshot_id` | uuid | FK → `assessment_snapshots` |
| `skill_key` | text | NOT NULL |
| `skill_label` | text | NOT NULL (denormalized) |
| `capability` | text | NOT NULL, CHECK IN ('not_assessed','declared_only','indicated','not_yet_demonstrated','foundational','working','proficient') |
| `evidence_status` | text | NOT NULL, CHECK IN ('no_evidence','insufficient','valid','stale','conflicting','collection_failed') |
| `confidence` | text | NOT NULL, CHECK IN ('high','medium','low') |
| `target_level` | integer | NULLABLE |
| `criticality` | text | NULLABLE, CHECK IN ('core','supporting') |
| `gap_status` | text | NULLABLE, CHECK IN ('met','gap','unknown','target_exceeds_ceiling','unreliable') |
| `gap_size` | integer | NULLABLE |
| `ceiling` | integer | NOT NULL |
| `rule_ids` | jsonb | NOT NULL |
| `explanation` | jsonb | NOT NULL |

PK(`snapshot_id`, `skill_key`). Trigger: immutable. Labels and targets are denormalized at generation time so the report is stable even after content updates.

### `snapshot_evidence_refs`

| Column | Type | Constraints |
|---|---|---|
| `snapshot_id` | uuid | FK → `assessment_snapshots` |
| `skill_key` | text | NOT NULL |
| `evidence_id` | uuid | FK → `evidence_items` |
| `role` | text | NOT NULL (e.g. `driving`, `corroborating`) |

PK(`snapshot_id`, `skill_key`, `evidence_id`). Trigger: immutable.

### `recommendations`

| Column | Type | Constraints |
|---|---|---|
| `id` | uuid | PK |
| `snapshot_id` | uuid | FK → `assessment_snapshots` |
| `user_id` | uuid | FK → `users` ON DELETE CASCADE |
| `type` | text | NOT NULL, CHECK IN ('assess_first','close_gap','resolve_conflict','reverify','corroborate') |
| `skill_key` | text | NOT NULL |
| `priority` | integer | NOT NULL (1–N) |
| `active` | boolean | NOT NULL |
| `problem` | text | NOT NULL |
| `evidence_refs` | jsonb | NOT NULL |
| `prioritization_reason` | text | NOT NULL |
| `action` | text | NOT NULL |
| `expected_outcome` | text | NOT NULL |
| `completion_rule` | jsonb | NOT NULL |

UNIQUE(`snapshot_id`, `priority`). Trigger: reject ALL UPDATE and DELETE (except via `nexgauge.allow_user_delete`). At most 5 rows per snapshot have `active = true`.

### `recommendation_progress`

| Column | Type | Constraints |
|---|---|---|
| `id` | uuid | PK |
| `recommendation_id` | uuid | FK → `recommendations` |
| `user_id` | uuid | FK → `users` ON DELETE CASCADE |
| `event` | text | NOT NULL, CHECK IN ('started','marked_done','dismissed','reopened','auto_verified') |
| `note` | text | NULLABLE |
| `created_at` | timestamptz | NOT NULL |

Index: `(recommendation_id, created_at)`. Trigger: reject ALL UPDATE and DELETE — this table is fully append-only with no bypass.

### `audit_events`

| Column | Type | Constraints |
|---|---|---|
| `id` | uuid | PK |
| `actor_user_id` | uuid | NULLABLE (null for system events) |
| `action` | text | NOT NULL (e.g. `user_deleted`, `session_revoked`) |
| `target_type` | text | NULLABLE |
| `created_at` | timestamptz | NOT NULL |

Trigger: reject ALL UPDATE and DELETE — no bypass mechanism exists. No personal data (email, username, CGPA) is stored in any row.

---

## API Design

All endpoints use prefix `/api/v1`. JSON request/response bodies. Auth: `Authorization: Bearer <access_token>` on all endpoints except `/health*`. Errors: RFC 9457 `application/problem+json` with `code` (stable machine-readable string) and `request_id` extension fields.

### Health

| Method | Path | Auth | Behavior |
|---|---|---|---|
| GET | `/health` | None | 200 `{status: "ok"}` |
| GET | `/health/ready` | None | 200 when DB reachable and Alembic head matches; 503 otherwise |

### Authentication

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| POST | `/api/v1/me/logout` | Required | `{}` | 200; sets `sessions_valid_after = now()`, attempts IdP token revocation |

No sign-in endpoint on the backend. The PKCE exchange happens entirely in the Tauri frontend with the system browser and IdP.

### Profile (E2)

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GET | `/api/v1/me` | Required | — | `{id, email, created_at, profile: Profile \| null}` including `onboarding_completed_at` |
| PUT | `/api/v1/me` | Required | `{display_name, branch, graduation_year, cgpa?, direction_key?}` | 200 updated profile; 422 with per-field errors on validation failure |

Profile isolation: 404 on any attempt to access another user's profile.

### Declarations (E3)

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GET | `/api/v1/me/declarations` | Required | — | Map of `skill_key → {level, created_at}` |
| PUT | `/api/v1/me/declarations` | Required | `{declarations: {skill_key: "none"\|"beginner"\|"intermediate"\|"advanced"}[]}` | 200 upserted; 422 for unknown `skill_key` |

Each declaration is stored as a `declared` Evidence_Item with `source_type = 'self_report'`. A new declaration supersedes the prior one for that skill.

### GitHub Integration (E4)

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GET | `/api/v1/integrations/github` | Required | — | `{status, username?, connected_at?, last_sync?}` |
| PUT | `/api/v1/integrations/github` | Required | `{username: string}` | 200; 422 if username fails regex `^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$` |
| DELETE | `/api/v1/integrations/github` | Required | Query: `?delete_data=true\|false` | 200; `delete_data=true` removes all source_observations, sync_runs, and observed_signal evidence in one transaction |
| POST | `/api/v1/integrations/github/sync` | Required | — | 200 `{run_id, status, repos_seen, observations_created}`; 409 if sync running; 429 within 15-min cooldown |
| GET | `/api/v1/integrations/github/sync-runs` | Required | — | Paginated list of sync run summaries |

Sync is inline and synchronous. The `sync_runs` row is committed with `status = 'running'` before any external call. All GitHub API calls go to `api.github.com` only; user-supplied URLs are never fetched.

### Assessment Modules (E5)

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GET | `/api/v1/assessment-modules` | Required | — | List of modules with `{key, dimension, skill_count, item_count, description}` |
| GET | `/api/v1/assessment-modules/{key}` | Required | — | Module metadata; no items or answer keys |
| POST | `/api/v1/assessment-modules/{key}/attempts` | Required | — | 200 existing in-progress attempt or 201 new attempt; 409 within 24-hour cooldown with `cooldown_ends_at` |
| GET | `/api/v1/attempts/{id}` | Required | — | Attempt with items (no `answer_key`/`explanation` for in-progress); full detail including explanations and correctness after submission |
| PUT | `/api/v1/attempts/{id}/responses/{item_id}` | Required | `{response: string \| string[]}` shaped per item kind | 200 persisted; 422 on shape mismatch; 409 if attempt already submitted |
| POST | `/api/v1/attempts/{id}/submit` | Required | — | 200 `{attempt_id, results: [{skill_key, level_reached, l1_correct, l1_total, l2_correct, l2_total}]}` |
| POST | `/api/v1/attempts/{id}/abandon` | Required | — | 200 |

The serializer for in-progress attempts structurally excludes `answer_key` and `explanation` fields at the type level. Answer keys never appear in any response body before submission. A test recursively traverses the serialized JSON for in-progress attempts and asserts neither field appears at any depth.

### Projects (E6)

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| POST | `/api/v1/projects` | Required | `{title, repo_url, claims: [{criterion_key, pointer_path}]}` | 201 `{id, pinned_sha, owner_verified}`; 422 on bad URL format or path traversal |
| GET | `/api/v1/projects` | Required | — | Paginated list of user's submissions |
| GET | `/api/v1/projects/{id}` | Required | — | Full submission with criteria results (if evaluated) |
| POST | `/api/v1/projects/{id}/evaluate` | Required | — | 200 `{outcomes: [{criterion_key, outcome, detail}]}`; runs all checks at `pinned_sha` within 25 s hard deadline |

Repo URL must match `https://github.com/<owner>/<repo>` (optional `.git`/trailing slash). Path pointers are normalized and rejected if they escape the repo root. Criterion results store only outcomes, counts, and matched line numbers — no source file content.

### Snapshots (E8)

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| POST | `/api/v1/snapshots` | Required | — | 200 existing snapshot (digest match) or 201 new snapshot; 409 `direction_required` if no direction set |
| GET | `/api/v1/snapshots` | Required | — | Paginated list of snapshot headers |
| GET | `/api/v1/snapshots/{id}` | Required | — | Full snapshot with header, all skill results, recommendations list |
| GET | `/api/v1/snapshots/{id}/skills/{skill_key}` | Required | — | Single skill result with rendered explanation, `rule_ids`, evidence references; 404 if snapshot or skill not found |
| GET | `/api/v1/snapshots/compare` | Required | Query: `?from=<id>&to=<id>` | Comparison object with per-skill labels, completed recommendations split by `marked_done` / `auto_verified`; 404 if either ID not owned; 422 if `from` does not precede `to` |

### Recommendations (E9)

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GET | `/api/v1/recommendations` | Required | Query: `?snapshot_id=`, `?active=true\|false` | Paginated list of recommendations |
| GET | `/api/v1/recommendations/{id}` | Required | — | Full recommendation with current progress events |
| POST | `/api/v1/recommendations/{id}/progress` | Required | `{event: "started"\|"marked_done"\|"dismissed"\|"reopened", note?: string}` | 200; 422 on invalid state transition; `auto_verified` is rejected from clients |

### Evidence Explorer (E12)

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GET | `/api/v1/evidence` | Required | Query: `?skill_key=`, `?strength_class=`, `?evaluation_status=`, `?include_superseded=false`, `?cursor=`, `?limit=20` | `{items, next_cursor}`; keyset pagination on `(created_at, id)` |
| GET | `/api/v1/evidence/{id}` | Required | — | Full evidence item with provenance fields and supersession chain; 404 if not owned by user |

### Export and Deletion (E11)

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GET | `/api/v1/me/export` | Required | — | JSON export of all user-owned rows grouped by table; excludes assessment answer keys; rate-limited (429 on excess) |
| DELETE | `/api/v1/me` | Required | Body: `{"confirm": "DELETE"}` | 204; 422 if confirm missing or wrong; runs in one transaction with `allow_user_delete` set |

### Admin (operator-only)

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GET | `/admin/content` | Admin token | — | List of content versions |
| POST | `/admin/content/sync` | Admin token | — | Triggers `Content_Sync` for pending content files |
| GET | `/admin/users` | Admin token | Query: `?status=` | Paginated list of user IDs and statuses (no email) |

---

## Components and Interfaces

### Engine Module (`engine/`)

The engine is a pure Python package. It imports only the Python standard library and its own submodules. It performs no I/O, makes no HTTP calls, and accesses no database. It has no logging of inputs.

#### Input Dataclasses

```python
@dataclass(frozen=True)
class EvidenceInput:
    evidence_id: str
    skill_key: str
    strength_class: str          # 'declared' | 'observed_signal' | 'assessed' | 'evaluated_artifact'
    level_hint: int | None       # integer 0-3
    is_fresh: bool               # pre-computed from freshness window vs engine clock
    is_superseded: bool
    collection_failed: bool
    repeated_items: bool         # True if from an attempt with repeated_items=True

@dataclass(frozen=True)
class SkillInput:
    skill_key: str
    ceiling: int                 # 2 or 3
    target_level: int | None     # from direction; None if not targeted
    criticality: str | None      # 'core' | 'supporting'

@dataclass(frozen=True)
class EngineInput:
    # NOTE: no field named cgpa, grade, gpa, grade_point, or cumulative_gpa
    user_id: str
    direction_key: str
    skills: list[SkillInput]
    evidence: list[EvidenceInput]
    ruleset_version: str
    thresholds: RulesetThresholds  # loaded from ruleset YAML, passed in
```

#### Output Dataclasses

```python
@dataclass(frozen=True)
class CapabilityResult:
    skill_key: str
    capability: str              # 'not_assessed' | 'declared_only' | 'indicated' | ...
    evidence_status: str         # 'no_evidence' | 'insufficient' | 'valid' | 'stale' | 'conflicting' | 'collection_failed'
    confidence: str              # 'high' | 'medium' | 'low'
    ceiling: int
    rule_ids: list[str]          # e.g. ['R4']
    evidence_ids: list[str]
    calibration_note: str | None
    repeated_items_note: str | None

@dataclass(frozen=True)
class GapResult:
    skill_key: str
    gap_status: str              # 'met' | 'gap' | 'unknown' | 'target_exceeds_ceiling'
    gap_size: int | None
    target_level: int | None
    ceiling: int

@dataclass(frozen=True)
class RecommendationResult:
    skill_key: str
    rec_type: str
    priority: int
    active: bool
    completion_rule: dict

@dataclass(frozen=True)
class EngineOutput:
    capabilities: list[CapabilityResult]
    gaps: list[GapResult]
    recommendations: list[RecommendationResult]
```

#### Rules R1–R9

For each skill, the engine computes `A` (assessed level, 0–2, from the latest fresh non-superseded assessed evidence item) and `C` (artifact level, 0–3, from the highest criterion level among fresh non-superseded evaluated_artifact evidence items). "Fresh" means `is_fresh = True`. Evidence list order does not affect output; the engine sorts evidence by `evidence_id` before processing to guarantee determinism.

| Rule | Condition | Capability | Evidence Status |
|---|---|---|---|
| R1 | No evidence of any class | `not_assessed` | `no_evidence` |
| R2 | Only declared evidence, no A, no C | `declared_only` | `insufficient` |
| R3 | Signal or declared present, A=0, C=0 | `indicated` | `insufficient` |
| R4 | A≥1, C=0 | `foundational` (A=1) or `working` (A=2) | `valid` |
| R5 | C≥1, A=0 | `working` | `valid` |
| R6 | A=2, C=3 | `proficient` | `valid` |
| R7 | A=2, C=2 | `working` | `valid` |
| R8 | A≤1, C≥2 | capability = A (lower), `foundational` if A=1 | `conflicting` |
| R9 | All strong evidence stale | last established level | `stale` |

Ceiling enforcement: if a skill's `ceiling = 2` and R6 would fire, the engine applies R7 instead and never outputs `proficient`. Gap analysis clamps the target to the ceiling before comparison. When the user's direction target exceeds the ceiling, `gap_status = 'target_exceeds_ceiling'` with both values reported.

#### Evidence Status Precedence

Highest to lowest: `conflicting` > `valid` > `stale` > `collection_failed` > `insufficient` > `no_evidence`. The engine selects the highest-precedence status that applies to the skill.

#### Confidence Logic

- `high`: established, `evidence_status = 'valid'`, A≥1 with fresh assessment, C≥1 with fresh artifact, |A−C|≤1.
- `medium`: established, `evidence_status = 'valid'`, exactly one of A-fresh or C-fresh is true.
- `low`: all other established capabilities; all unestablished capabilities.

Additionally: a Capability established solely from assessment evidence (no non-assessment item) is capped at `medium` because assessments are unproctored.

#### Recommendation Priority Order

1. `assess_first` for `core` skills with `unknown` gap status.
2. `close_gap` for `core` skills ordered by largest gap size.
3. `resolve_conflict` for conflicting skills.
4. `reverify` for stale skills.
5. `assess_first` and `close_gap` for `supporting` skills.
6. `corroborate` for indicated, unassessed supporting skills.

Ties within a priority tier break by taxonomy order. At most 5 recommendations are `active = True`; the rest are backlog.

#### Determinism Guarantee

The engine sorts all input evidence lists by `evidence_id` (a stable string) before applying any rule. A test runs the engine twice on the same inputs in two different list orderings and asserts that every field of every output dataclass is equal.

---

### Backend Module Structure

```
backend/src/nexgauge/
  core/           settings, DB session, error types, logging, rate limiter, clock
  identity/       JWT verify, user provisioning, Principal, session revocation
  profiles/       profile CRUD, direction selection, onboarding
  taxonomy/       content loading, skills, directions, targets, versions
  evidence/       evidence items, links, freshness policy
  integrations/   GitHub connection, sync runs, signal→evidence mapping
  assessments/    item bank, attempts, scoring, attempt_results, evidence emission
  projects/       submissions, criteria claims, verification checks, evidence emission
  snapshots/      input gathering, engine call, immutable persistence, comparison
  recommendations/ templates, read endpoints
  progress/       progress events, auto-verification
  privacy/        export, deletion orchestration, registered hooks
  audit/          append-only audit events
engine/           pure Python; no nexgauge imports
content/          YAML files: taxonomy, bank, rubric, ruleset, templates
backend/scripts/  export_openapi.py
```

Import-linter contracts enforce: `core` ← `identity` ← `profiles` ← `taxonomy` ← `evidence` ← {`integrations`, `assessments`, `projects`} ← `snapshots` ← {`recommendations`, `progress`}. `engine` imports only the standard library. `privacy` and `audit` depend only on `core` and use registered per-module hooks.

The `Ownership_Helper` function `get_owned_or_404(session, Model, id, principal)` is used by every route that accesses a user-owned resource and always returns 404 (not 403) when the resource belongs to another user.

---

### Frontend Architecture

```
apps/desktop/src/
  app/            router (React Router v6), providers (TanStack Query), shell, error boundary
  api/            schema.d.ts (generated), typed fetch client, problem+json parser
  auth/           PlatformAuth interface; TauriAuthAdapter (calls Rust commands); DevWebAuthAdapter
  features/
    onboarding/   WelcomeStep, ProfileStep, DirectionStep, DeclarationsStep, GitHubStep
    dashboard/    SkillGrid, CapabilityBadge, GapBar, DirectionSelector
    assessments/  ModuleList, AttemptSession, ItemRenderer, SubmitButton, ResultsPanel
    projects/     SubmissionForm, CriteriaChecklist, EvaluationResults
    snapshots/    ReportView, SkillDetailPanel, ExplanationCard, LimitationsDisclosure
    history/      CompareView, SkillDiffRow, RecommendationCompleted
    recommendations/ RecommendationList, ProgressTracker, ProgressEventLog
    evidence/     EvidenceExplorer, EvidenceCard, ProvenanceLink, StrengthBadge
    privacy/      ExportButton, DeleteAccountFlow
  ui/             Button, Card, Badge, EmptyState, ErrorState, Skeleton, Table, Tabs, Tooltip
  test/           MSW handlers generated from openapi.json
apps/desktop/src-tauri/src/
  auth.rs         auth_listen, auth_wait (loopback callback), token_save, token_load, token_clear
```

**Rules**: all server state via TanStack Query; local component state via React state; no business rules in the frontend; no `localStorage`, `sessionStorage`, `IndexedDB`, or `document.cookie` for token storage. A CI grep check asserts this. The only client-side derived values are display formatting (e.g., date formatting, sort order for display).

**PlatformAuth interface** (abstracts Tauri vs dev-web):

```typescript
interface PlatformAuth {
  startSignIn(): Promise<{ code: string; state: string }>;
  saveToken(token: string): Promise<void>;
  loadToken(): Promise<string | null>;
  clearToken(): Promise<void>;
}
```

The TauriAuthAdapter calls Rust commands via `invoke()`. The DevWebAuthAdapter uses a mock OIDC provider for Playwright end-to-end tests.

---

### Tauri Rust Shell

**`auth_listen`**: opens a loopback listener on `127.0.0.1:0`, returns the randomly assigned port. The backend Rust code accepts exactly one callback request, validates the `state` parameter, ignores further requests, and closes the listener after 180 seconds if no callback arrives.

**`auth_wait`**: blocks until the callback arrives or the 180-second timeout fires. Returns `{code, state}` on success; returns an error on timeout or state mismatch.

**`token_save` / `token_load` / `token_clear`**: wrap the cross-platform `keyring` crate (Windows Credential Manager, macOS Keychain, Linux Secret Service). The refresh token is the only value stored; access tokens and ID tokens live exclusively in JS heap memory.

---

### Content System

```
content/
  taxonomy-1.0.yaml
  bank-pf-1.0.yaml
  bank-be-1.0.yaml
  bank-db-1.0.yaml
  bank-se-1.0.yaml
  rubric-1.0.yaml
  ruleset-1.0.yaml
  directions-1.0.yaml
  explanations-1.0.yaml
  recommendations-1.0.yaml
```

`python -m nexgauge.content validate`: parses all files against Pydantic schemas, checks all bank constraints (item counts per skill-level group, at most one `single`, stable IDs, no duplicate stems), validates template placeholders and forbidden language. Runs in CI on every PR.

`python -m nexgauge.content sync`: publishes each validated file as an immutable `content_versions` row. No-ops if `(kind, version, checksum)` matches; errors if `(kind, version)` exists with a different checksum. Runs as a pre-deploy step in `release.sh`.

---

## Implementation Considerations

### Zero-Hosting-Cost Constraint

The local path is `docker compose up` with a `db` service (PostgreSQL 16 with healthcheck) and an `api` service. The API service runs `alembic upgrade head` and `python -m nexgauge.content sync` before serving, and refuses to serve in `APP_ENV=production` when the migration head is behind.

Render free tier + Neon free PostgreSQL are the documented cloud path. `docs/ops/free-tier-verification.md` records for each service: official pricing URL, date read, paraphrased limits, whether a card is required, auto-upgrade risk, cold-start behavior, and storage quotas. No paid service may be introduced. AWS, Cloud Run, and any service requiring a payment card are excluded.

### Snapshot Deduplication via Inputs_Digest

Before writing a new snapshot, the service computes `inputs_digest = SHA-256(UTF-8(json.dumps(inputs, sort_keys=True, separators=(',', ':'))))` where `inputs` is the canonical serialization of all engine input dataclasses. If the latest snapshot for the user has the same digest, same content versions, and same engine version, the endpoint returns the existing snapshot with HTTP 200 and writes nothing. The `verify_snapshot.py` script re-runs this computation for a given snapshot ID and asserts byte-identical output.

Changing only `cgpa` or `display_name` on the user's profile leaves the digest unchanged because those fields are excluded from engine inputs.

### Immutability Strategy

Five tables are immutable after write: `attempt_results`, `assessment_snapshots`, `snapshot_skill_results`, `snapshot_evidence_refs`, `recommendations`. Two tables are fully append-only with no bypass: `recommendation_progress`, `audit_events`. PostgreSQL triggers implement these constraints. Account deletion is the sole permitted DELETE path; it uses `SET LOCAL nexgauge.allow_user_delete = 'on'` within the deletion transaction, and the triggers check this session variable before allowing the delete.

### Security Architecture

**Token handling**: the refresh token is stored only in the OS keychain via Rust commands. Access and ID tokens live exclusively in JS heap memory. No token value is ever written to `localStorage`, `sessionStorage`, `IndexedDB`, or cookies. CI grep checks the frontend source for any such reference outside of test files.

**JWT verification**: RS256 only, claims verified (`exp`, `iat`, `sub`, `iss`, `aud`), leeway at most 60 seconds. Fail-closed: if the JWKS endpoint is unreachable, all verifications return 401. The backend never logs Authorization header values, token strings, or decoded claim payloads.

**Rate limiting**: in-process sliding-window rate limiter, 10 auth failures per IP per 60 seconds with `Retry-After` header. Export endpoint has a separate rate limit.

**GitHub security**: the server-side GitHub token is kept as a host secret and never sent to any client. All GitHub API calls go to `api.github.com` only. User-supplied repo URLs are parsed to extract `owner/repo` but the URL itself is never used as a network destination. Usernames are never logged.

**CORS**: only `tauri://localhost`, `http://tauri.localhost`, and a configured development origin are allowed. The backend refuses to start in a non-local `APP_ENV` if origins contain `*`.

**Request body size**: a cap applies to both fixed-length and chunked request bodies.

**Dependency auditing**: `pip-audit` and `npm audit` run in CI security job, failing on high-severity advisories.

### Module Boundary Enforcement

`import-linter` is configured with contracts matching the allowed dependency order. The CI job runs `lint-imports` and fails on any violation. This is the only enforcement mechanism; there is no repository abstraction layer.

### Content Versioning and Immutability

All content is authored as YAML files in `content/`. The `Content_Sync` command publishes them as immutable `content_versions` rows. Published content cannot be modified; a change requires a new version key. Every snapshot records the content versions (`taxonomy_version`, `ruleset_version`, `bank_version`) used at generation time, so historical comparisons can detect version differences and label skills `not_comparable` when the taxonomy or bank changed without a `rename` mapping.

### TypeScript Type Generation

`backend/scripts/export_openapi.py` writes `backend/openapi.json` with deterministic field ordering (keys sorted). The frontend generates `apps/desktop/src/api/schema.d.ts` via `npm run gen:api` using `openapi-typescript`. CI runs both scripts and fails if `git diff` shows any change, keeping generated types in sync with the backend schema. No hand-written TypeScript types duplicate the OpenAPI schema.

### Cold-Start UX

The frontend API client uses `AbortController` for a configurable request timeout. After 8 seconds without a response, the client emits a "slow request" signal (without failing), which triggers a "waking the server" state showing elapsed time and a cancel/retry option. A generic error is shown only when the overall timeout is reached. The frontend never retries a request that failed with a 4xx status.

---

## Testing Strategy

### Unit Tests

**Engine rules (pure, no I/O)**:
- One test per rule (R1–R9): provide minimal evidence inputs and assert exact `capability`, `evidence_status`, `confidence`, `rule_ids`.
- Ceiling tests: verify `proficient` is never output for skills with `ceiling = 2`.
- Gap analysis: test all four `gap_status` values (`met`, `gap`, `unknown`, `target_exceeds_ceiling`).
- Confidence matrix: test all conditions for `high`, `medium`, `low`, including the `medium` cap for assessment-only evidence.
- Recommendation priority: test that the fixed priority order is respected; test the 5-active-item limit; test taxonomy-order tiebreaking.
- Calibration notes: test that a declared level exceeding the established level by ≥1 produces a neutral note.
- Stale evidence: test R9 fires when all strong evidence is past the freshness window.
- Repeated items note: test that an attempt with `repeated_items = True` produces the note.

**Scoring (`assessments` module)**:
- `single` correctness: exact match to single correct option.
- `multi` correctness: all-or-nothing; partial selections are incorrect.
- `exact` correctness: normalized match (trim, fold case, collapse internal whitespace).
- Level computation: test boundaries (2/3 correct = met; 1/3 = not met; unanswered = insufficient).
- Idempotent response persistence: calling `PUT responses/{item_id}` twice with the same body returns 200 and writes once.

**JWT verification (`identity` module)**:
- Valid token → 200.
- Expired `exp` → 401.
- Wrong `aud` → 401.
- Wrong `iss` → 401.
- Bad signature → 401.
- Missing required claim → 401.
- `iat` before `sessions_valid_after` → 401 (session revoked).
- JWKS unreachable → 401 (fail closed).
- Each failure logs a reason code without logging the token value.

**Ownership helper**: assert that `get_owned_or_404` returns 404 when the resource belongs to a different user, and 200 when it matches the principal.

**CGPA exclusion**: assert that no Engine dataclass has a field named `cgpa`, `grade`, `gpa`, `grade_point`, or `cumulative_gpa`.

**Answer key exclusion**: recursively traverse the serialized JSON for an in-progress attempt and assert neither `answer_key` nor `explanation` appears at any depth.

### Integration Tests

Each test uses a real PostgreSQL database (throwaway, created per test session) with Alembic migrations applied. HTTP layer tested via HTTPX test client with mocked JWT verification seam and mocked `httpx` for GitHub calls via `respx`.

**E1 Authentication**: sign-in creates user row exactly once (insert-on-conflict-do-nothing); logout sets `sessions_valid_after`; suspended user gets 403; deleted user's token provisions a new empty user.

**E2 Profile**: profile upsert validates all ranges; `direction_key` must be published; second user cannot read or write first user's profile; `onboarding_completed_at` is set after required steps.

**E3 Declarations**: bulk upsert stores `declared` evidence items; unknown `skill_key` returns 422; re-declaration supersedes the prior item.

**E4 GitHub Integration**: username regex validation; sync commits `sync_runs` row before external call; 409 on concurrent sync; 429 within 15-minute cooldown; `delete_data=true` removes all evidence atomically; partial sync keeps prior observations.

**E5 Assessments**: new attempt returns existing in-progress attempt on repeat; answer keys absent from in-progress responses; submit scores correctly and writes `attempt_results` atomically; cooldown enforced at 24 hours; item deduplication prefers unseen items.

**E6 Projects**: URL validation; path traversal rejection; `owner_verified=false` produces `unverifiable_ownership` on all criteria; evaluation runs at pinned SHA; each criterion check produces the correct outcome type; heuristic criteria are labelled correctly.

**E7+E8 Snapshots**: same-digest inputs return existing snapshot with HTTP 200; differing inputs write new snapshot in one transaction (transaction failure rolls back all writes); `direction_required` 409 when no direction set; skill detail endpoint returns 404 for missing snapshot or skill; `cgpa` / `display_name` changes do not change the digest.

**E9 Recommendations**: at most 5 `active = true`; forbidden words absent from text; valid state transitions accepted; `auto_verified` from client rejected.

**E10 Comparison**: ownership check on both snapshots; version mismatch labels skill `not_comparable`; `improved` requires new strong evidence.

**E11 Export and Deletion**: export returns all user-owned rows; answer keys excluded; deletion is in one transaction and cascades to all tables; audit event written with no personal data; re-using the deleted user's token provisions a fresh empty user.

**E12 Evidence**: filtering by skill, strength class, evaluation status; keyset pagination is stable across pages with equal `created_at` values; non-owned item returns 404.

**Rate limiting**: 11th auth failure in 60 seconds returns 429 with `Retry-After`.

**CORS misconfiguration**: wildcard origin in non-local `APP_ENV` causes startup failure.

### Property-Based Tests

All property-based tests use `hypothesis`. They live in `tests/engine/test_properties.py` and target the pure engine module only.

**Monotonicity (R-mon)**: for all valid engine inputs, adding only signal (`observed_signal`) or declared evidence items to a skill that already has an established capability SHALL NOT change that capability's level, `evidence_status`, or `confidence`. Fuzz with arbitrary evidence lists plus an injected signal/declared item.

**Empty evidence (R-empty)**: for all valid engine inputs, removing all evidence items for a specific skill produces `capability = 'not_assessed'` for that skill. Fuzz with arbitrary full inputs; zero out one skill's evidence.

**No null outputs (R-null)**: for all valid engine inputs, the engine never produces a None, NaN, or absent value for any required output field (`skill_key`, `capability`, `evidence_status`, `confidence`). Fuzz with max-variety evidence combinations.

**Determinism (R-det)**: running the engine twice on the same evidence list in two different insertion orders produces byte-identical `EngineOutput`. Fuzz with shuffled evidence lists.

**CGPA isolation (R-cgpa)**: assert that the `EngineInput` and all related dataclasses contain no field with names from `{'cgpa', 'grade', 'gpa', 'grade_point', 'cumulative_gpa'}`. This is a static inspection test, not a fuzz test, but placed here because it verifies a structural correctness property.

**Snapshot digest stability (R-digest)**: for all valid evidence inputs, changing only `display_name` or `cgpa` on the profile record (which is excluded from engine inputs) produces an identical `inputs_digest`. Fuzz with arbitrary evidence sets and two profile variants differing only in those fields.

**Round-trip serialization (R-roundtrip)**: parsing the canonical JSON representation of `EngineInput` and re-serializing it produces byte-identical JSON. Same test applied to JWT claim parsing and content YAML loading.

**Engine line coverage floor**: the CI coverage job enforces ≥ 95% line coverage on the `engine/` package.

---

## Correctness Properties

The following invariants hold for all valid inputs and must be maintained across code changes. Each is verified by the testing strategy above.

### Property 1: Evidence monotonicity

Adding only `observed_signal` or `declared` evidence to a skill with an established capability never changes that capability's level, `evidence_status`, or `confidence`. Signal and declared evidence cannot strengthen or weaken an already-established state. Tested with property-based tests via hypothesis (R-mon).

**Validates: Requirements 7.12**

### Property 2: Empty-evidence identity

Removing all evidence for a skill always produces `capability = 'not_assessed'`. There is no default non-zero capability. Tested with property-based tests via hypothesis (R-empty).

**Validates: Requirements 7.13**

### Property 3: Engine determinism

Identical inputs produce identical outputs regardless of the order in which evidence items appear in the input list. The engine sorts evidence by `evidence_id` before applying any rule. Tested by running the engine twice on the same evidence in two orderings and asserting all output field values match (R-det).

**Validates: Requirements 7.7**

### Property 4: CGPA structural exclusion

No Engine dataclass field is named `cgpa`, `grade`, `gpa`, `grade_point`, or `cumulative_gpa`. Enforced by a static inspection test that checks declared field names of all Engine dataclasses (R-cgpa).

**Validates: Requirements 7.8**

### Property 5: Snapshot digest stability

Changing only `display_name` or `cgpa` on a user's profile does not change the `inputs_digest` of a snapshot because those fields are excluded from engine inputs. Tested with property-based tests (R-digest).

**Validates: Requirements 8.12**

### Property 6: No null required fields

The engine never produces a None, NaN, or absent value for `skill_key`, `capability`, `evidence_status`, or `confidence` for any input combination. Tested with property-based tests via hypothesis (R-null).

**Validates: Requirements 7.14**

### Property 7: Ceiling enforcement

`proficient` is never output for a skill with `artifact_ceiling = 2`, regardless of A or C values. The gap analysis target for such a skill is clamped to `working` before comparison.

**Validates: Requirements 7.5, 6.17**

### Property 8: Answer-key absence

No API response body for an in-progress attempt contains `answer_key` or `explanation` at any JSON depth. The serializer enforces this structurally; a test verifies it by recursive traversal.

**Validates: Requirements 5.3, 15.3**

### Property 9: Immutability triggers

UPDATE on `attempt_results`, `assessment_snapshots`, `snapshot_skill_results`, `snapshot_evidence_refs`, or `recommendations` is rejected by the database trigger. UPDATE and DELETE on `recommendation_progress` and `audit_events` are rejected unconditionally.

**Validates: Requirements 5.12, 8.4, 9.11, 11.7**

### Property 10: Recommendation text safety

No recommendation or explanation template contains the words "predict", "likely to be hired", "placement", "score", "chance", or any probability framing. The `Validator_CLI` enforces this at content validation time.

**Validates: Requirements 9.6, 13.5, 13.6**

### Property 11: Comparison version safety

When `taxonomy_version`, `ruleset_version`, or `bank_version` differs between two snapshots without a `rename` mapping, the affected skill is labeled `not_comparable` and is never displayed as improved or regressed.

**Validates: Requirements 10.3**

### Property 12: Improvement requires new evidence

A skill is labeled `improved` in a comparison only when the strong evidence supporting the later snapshot includes at least one item not present in the earlier snapshot, the driving attempt (if any) has `repeated_items = false`, and all three content versions are equal or related by a `rename` mapping.

**Validates: Requirements 10.2**

---

## Error Handling

All error responses use RFC 9457 `application/problem+json` with `Content-Type: application/problem+json`. Every error body includes `code` (a stable machine-readable string), `request_id`, and `status` (the HTTP status code). No error response includes stack traces, SQL text, internal field names, token values, email addresses, or GitHub usernames.

### HTTP Status Code Conventions

| Status | Meaning in NexGauge |
|---|---|
| 200 | Success (including snapshot dedup return and idempotent response persistence) |
| 201 | New resource created |
| 204 | Successful deletion |
| 400 | Malformed request body (unparseable JSON, wrong Content-Type) |
| 401 | Unauthenticated: expired token, invalid signature, missing claim, session revoked, JWKS unreachable |
| 403 | Account `status != 'active'` (suspended) |
| 404 | Resource not found **or** resource belongs to another user — these are identical responses to avoid leaking existence |
| 409 | State conflict: snapshot dedup hit, in-progress attempt exists, sync already running, cooldown active, `direction_required` |
| 422 | Validation error: includes `errors[]` array with field paths and constraint messages |
| 429 | Rate limit exceeded: includes `Retry-After` header with seconds until reset |
| 500 | Unexpected server error: `code = 'internal_error'`; request ID echoed; no internal detail |
| 503 | Readiness check failed (DB unreachable or migration behind) |

### Validation Errors (422)

```json
{
  "type": "about:blank",
  "title": "Validation Error",
  "status": 422,
  "code": "validation_error",
  "request_id": "req_01HXZ...",
  "errors": [
    {"field": "graduation_year", "message": "Must be between 2000 and 2100"},
    {"field": "cgpa", "message": "Must be between 0.00 and 10.00 or null"}
  ]
}
```

### External Service Errors

GitHub API failures during sync or project evaluation are mapped to safe error codes (`github_user_not_found`, `github_rate_limited`, `github_timeout`, `github_error`) stored in `sync_runs.safe_error_code` and returned to the client. These codes contain no information about the server-side GitHub token. The raw GitHub response body is never forwarded to clients.

JWKS fetch failures cause the backend to fail closed: all token verifications return 401 until the JWKS endpoint is reachable again. No cached key material is used after a fetch failure.

### Request ID Propagation

Every request gets a `request_id` (UUID). If the client sends a well-formed `X-Request-ID` header, that value is used; otherwise the backend generates one. The `request_id` is attached to all log entries for that request and echoed in the `X-Request-ID` response header. The frontend's `ApiError` type carries `requestId` parsed from the problem+json body for display in developer-facing error UI.

### Frontend Error Handling

The API client parses problem+json bodies into a typed `ApiError` with fields `status`, `code`, `message`, `requestId`, and `fieldErrors`. 4xx errors are never retried — the client surfaces the error state immediately. 5xx errors display a generic "something went wrong" message with the `requestId` for support reference. Network errors (no response within the configured timeout) trigger the "waking the server" cold-start UI state at 8 seconds and a final error state at the overall timeout.
