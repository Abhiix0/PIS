# Implementation Plan

## Task Dependency Graph

```mermaid
graph TD
  T1 --> T2
  T1 --> T3
  T2 --> T4
  T3 --> T4
  T4 --> T5
  T4 --> T6
  T5 --> T7
  T6 --> T7
  T4 --> T8
  T8 --> T9
  T8 --> T10
  T8 --> T11
  T9 --> T12
  T10 --> T12
  T11 --> T12
  T12 --> T13
  T13 --> T14
  T12 --> T14
  T14 --> T15
  T14 --> T16
  T15 --> T17
  T16 --> T17
  T17 --> T18
  T17 --> T19
  T18 --> T20
  T19 --> T20
  T20 --> T21
  T20 --> T22
  T21 --> T23
  T22 --> T23
  T23 --> T24
  T23 --> T25
  T24 --> T26
  T25 --> T26
```

- **Task 1: Monorepo Scaffold** — _required_ — depends on: None
- **Task 2: PostgreSQL Schema & Migrations** — _required_ — depends on: T1
- **Task 3: Backend Core Module** — _required_ — depends on: T1
- **Task 4: Engine Module Skeleton** — _required_ — depends on: T2, T3
- **Task 5: Content YAML Authoring** — _required_ — depends on: T4
- **Task 6: Content System CLI** — _required_ — depends on: T4
- **Task 7: Content Seeding Integration** — _required_ — depends on: T5, T6
- **Task 8: Import-Linter Configuration** — _required_ — depends on: T2, T3
- **Task 9: E1 – Backend Authentication** — _required_ — depends on: T2, T3
- **Task 10: E1 – Tauri Rust Shell & Keychain** — _required_ — depends on: T2, T3
- **Task 11: E1 – Frontend PKCE Auth Flow** — _required_ — depends on: T2, T3
- **Task 12: E2 – Profile & Direction** — _required_ — depends on: T9, T10, T11
- **Task 13: E3 – Self-Declaration** — _required_ — depends on: T12
- **Task 14: E4 – GitHub Signal Collection** — _required_ — depends on: T12
- **Task 15: E5 – Assessment Modules Backend** — _required_ — depends on: T13, T14
- **Task 16: E6 – Project Evidence Backend** — _required_ — depends on: T13, T14
- **Task 17: E7 – Capability Engine Rules** — _required_ — depends on: T15, T16
- **Task 18: E5 – Assessment Modules Frontend** — _required_ — depends on: T17
- **Task 19: E6 – Project Evidence Frontend** — _required_ — depends on: T17
- **Task 20: E8 – Snapshots** — _required_ — depends on: T18, T19
- **Task 21: E9 – Recommendations** — _required_ — depends on: T20
- **Task 22: E10 – Report & Dashboard Frontend** — _required_ — depends on: T20
- **Task 23: E11 – Data Export & Account Deletion** — _required_ — depends on: T21, T22
- **Task 24: E12 – Admin API & Observability** — _required_ — depends on: T23
- **Task 25: TypeScript Type Generation & API Client** — _required_ — depends on: T23
- **Task 26: CI Pipeline & Docker** — _required_ — depends on: T24, T25

---

## Tasks

---

### Task 1: Monorepo Scaffold

**Type**: required
**Depends on**: None
**Description**: Create the top-level repository structure: Tauri 2 desktop app under `apps/desktop/`, FastAPI backend under `backend/`, pure engine package under `engine/`, content YAML under `content/`, and shared tooling config. Establish `pyproject.toml`, `package.json`, `.gitignore`, and lock files so every subsequent task has a runnable base.

#### Subtasks
- [x] 1.1 Create top-level directory layout: `apps/desktop/`, `backend/src/nexgauge/`, `engine/`, `content/`, `deploy/`, `docs/ops/`
- [-] 1.2 Initialise Tauri 2 project inside `apps/desktop/` with Vite + React 18 + TypeScript template (`npm create tauri-app`)
- [~] 1.3 Enable `strict` and `noUncheckedIndexedAccess` in `apps/desktop/tsconfig.json`
- [~] 1.4 Add `apps/desktop/src/api/`, `apps/desktop/src/auth/`, `apps/desktop/src/features/`, `apps/desktop/src/ui/` stub directories with placeholder `index.ts` files
- [~] 1.5 Initialise Python project: `pyproject.toml` with `[project]` metadata, `uv` or `pip-tools` lockfile, development extras for pytest, hypothesis, mypy, ruff, import-linter, coverage
- [~] 1.6 Create `backend/src/nexgauge/__init__.py` and stub package directories: `core/`, `identity/`, `profiles/`, `taxonomy/`, `evidence/`, `integrations/`, `assessments/`, `projects/`, `snapshots/`, `recommendations/`, `progress/`, `privacy/`, `audit/`
- [~] 1.7 Create `engine/__init__.py` as a standalone package with no nexgauge imports
- [~] 1.8 Add root-level `Makefile` or `justfile` with targets: `install`, `dev`, `test`, `lint`, `typecheck`, `migrate`
- [~] 1.9 Configure ruff with `select = ["E","F","I","UP"]` and mypy with `strict = true` in `pyproject.toml`
- [~] 1.10 Add `.env.example` documenting all required env vars (`AUTH_ISSUER`, `AUTH_AUDIENCE`, `AUTH_JWKS_URL`, `DATABASE_URL`, `CORS_ORIGINS`, `GITHUB_TOKEN`, `APP_ENV`)

#### Verification
- [~] `npm run tauri dev` launches the Tauri shell with a blank React page (no errors in console)
- [~] `python -m pytest` runs with zero collected tests and zero errors
- [~] `ruff check .` exits 0 on the stub codebase
- [~] `mypy backend/src engine` exits 0 (no sources to type-check yet is acceptable)
- [~] Directory tree matches the layout in design.md `Backend Module Structure` section

---

### Task 2: PostgreSQL Schema & Migrations

**Type**: required
**Depends on**: Task 1
**Description**: Define all SQLAlchemy 2 ORM models and Alembic migrations for every table in design.md. Include PostgreSQL triggers for immutability and append-only constraints. Set up Alembic environment to run against `DATABASE_URL`.

#### Subtasks
- [~] 2.1 Install SQLAlchemy 2 (sync), psycopg 3, Alembic; configure `backend/alembic.ini` and `backend/alembic/env.py` to read `DATABASE_URL` from env
- [~] 2.2 Create `backend/src/nexgauge/core/db.py`: `engine`, `SessionLocal`, and `get_session` dependency
- [~] 2.3 Create ORM model `users` (id, auth_subject UNIQUE, email, status CHECK, sessions_valid_after, created_at)
- [~] 2.4 Create ORM model `profiles` (user_id PK/FK, display_name CHECK 1–80, branch CHECK 1–80, graduation_year CHECK 2000–2100, cgpa CHECK 0–10, direction_key FK, onboarding_completed_at, updated_at)
- [~] 2.5 Create ORM models `content_versions` (id, kind CHECK, version, checksum, published_at; UNIQUE kind+version), `skills` (key PK, dimension_key, dimension_label, label, description, introduced_in, retired_in, assessable, artifact_ceiling), `skill_mappings` (from_key, to_key, kind, in_version)
- [~] 2.6 Create ORM models `directions` (key PK, label, description, introduced_in, status CHECK) and `direction_targets` (direction_key FK, skill_key FK, target_level, criticality CHECK, profile_version; PK composite)
- [~] 2.7 Create ORM model `assessment_items` (id PK, bank_version, module_key, skill_key FK, level CHECK 1–2, kind CHECK, stem UNIQUE, options jsonb, answer_key jsonb NOT NULL, explanation, status CHECK, replaces_id self-FK)
- [~] 2.8 Create ORM models `assessment_attempts` (id, user_id FK, module_key, bank_version, status CHECK, repeated_items, started_at, submitted_at) with partial unique index `(user_id, module_key) WHERE status='in_progress'`
- [~] 2.9 Create ORM models `attempt_items` (attempt_id FK, item_id FK, position, response jsonb, is_correct, answered_at) and `attempt_results` (attempt_id FK, skill_key FK, l1_correct, l1_total, l2_correct, l2_total, level_reached; immutable trigger)
- [~] 2.10 Create ORM model `evidence_items` (all columns from design.md: id, user_id FK, strength_class CHECK, source_type CHECK, origin_id, sync_run_id FK, attempt_id FK, submission_id FK, summary, payload jsonb, evaluation_status CHECK, collected_at, last_verified_at, fresh_until, supersedes_id self-FK, created_at) and `evidence_skill_links` (evidence_id FK, skill_key FK, relation CHECK, level_hint; PK composite)
- [~] 2.11 Create ORM models `integration_connections` (id, user_id FK, provider CHECK='github', external_username, status CHECK, connected_at, disconnected_at) with partial unique on `(user_id, provider) WHERE status='connected'`
- [~] 2.12 Create ORM models `sync_runs` (id, connection_id FK, user_id FK, status CHECK, started_at, completed_at, repos_seen, observations_created, safe_error_code, retry_after, ingestion_version) with partial unique on `(connection_id) WHERE status='running'` and `source_observations` (id, user_id FK, sync_run_id FK, observation_type, source_object_id, payload jsonb, payload_version, observed_at, collected_at; UNIQUE sync_run_id+type+source)
- [~] 2.13 Create ORM models `project_submissions` (id, user_id FK, title, repo_full_name, pinned_sha, default_branch, owner_verified, status CHECK, rubric_version, submitted_at, evaluated_at; UNIQUE user_id+repo+sha) and `project_criteria_results` (submission_id FK, criterion_key, skill_key, level, method CHECK, claim_pointer, outcome CHECK, detail jsonb, checked_at; PK submission_id+criterion_key)
- [~] 2.14 Create ORM models `assessment_snapshots` (id, user_id FK, direction_key, taxonomy_version, ruleset_version, bank_version, engine_version, inputs_digest, generated_at; index user_id+generated_at DESC), `snapshot_skill_results` (all columns from design.md; PK snapshot_id+skill_key), `snapshot_evidence_refs` (snapshot_id FK, skill_key, evidence_id FK, role; PK composite) — all immutable triggers
- [~] 2.15 Create ORM models `recommendations` (id, snapshot_id FK, user_id FK, type CHECK, skill_key, priority, active, problem, evidence_refs jsonb, prioritization_reason, action, expected_outcome, completion_rule jsonb; UNIQUE snapshot_id+priority; immutable trigger; at most 5 active per snapshot)
- [~] 2.16 Create ORM model `recommendation_progress` (id, recommendation_id FK, user_id FK, event CHECK, note, created_at; append-only trigger with no bypass)
- [~] 2.17 Create ORM model `audit_events` (id, actor_user_id nullable, action, target_type, created_at; trigger rejects ALL UPDATE/DELETE with no bypass)
- [~] 2.18 Write Alembic migration `0001_initial_schema.py` covering all tables and indexes
- [~] 2.19 Write migration `0002_triggers.py` adding all PostgreSQL trigger functions: immutability (attempt_results, snapshot tables, recommendations), append-only (recommendation_progress, audit_events), allow_user_delete bypass pattern for immutable tables
- [~] 2.20 Write migration `0003_content_trigger.py` for `content_versions` UPDATE rejection trigger
- [~] 2.21 Add `backend/src/nexgauge/core/base.py` with `DeclarativeBase` and import all models so Alembic autogenerate discovers them

#### Verification
- [~] `alembic upgrade head` runs cleanly against a fresh PostgreSQL 16 database
- [~] `alembic check` reports "No new upgrade operations detected" (schema matches models)
- [~] Attempting `UPDATE attempt_results SET l1_correct=0 WHERE false` via raw SQL raises a PostgreSQL exception (trigger fires)
- [~] Attempting `UPDATE audit_events SET action='x' WHERE false` via raw SQL raises a PostgreSQL exception
- [~] `DELETE FROM recommendation_progress WHERE false` raises a PostgreSQL exception

---

### Task 3: Backend Core Module

**Type**: required
**Depends on**: Task 1
**Description**: Implement the shared `core/` module: application settings (Pydantic Settings), structured JSON logging, RFC 9457 error types, request ID middleware, in-process rate limiter, and the FastAPI app factory with CORS and body-size enforcement.

#### Subtasks
- [~] 3.1 Create `backend/src/nexgauge/core/settings.py`: Pydantic `Settings` class reading all env vars; fail at startup with a descriptive error (no secret values) if any required field is absent; expose `APP_ENV`, `DATABASE_URL`, `AUTH_ISSUER`, `AUTH_AUDIENCE`, `AUTH_JWKS_URL`, `CORS_ORIGINS`, `GITHUB_TOKEN`
- [~] 3.2 Create `backend/src/nexgauge/core/logging.py`: structlog or stdlib JSON formatter emitting `timestamp`, `level`, `request_id`, `user_id` (UUID only), `route`, `http_status`, `duration`; ensure no formatter touches `Authorization`, token strings, email, or GitHub username
- [~] 3.3 Create `backend/src/nexgauge/core/errors.py`: `ProblemDetail` Pydantic model (`type`, `title`, `status`, `code`, `request_id`, `errors[]`); `NexGaugeError` base exception; concrete exceptions `NotFoundError`, `ForbiddenError`, `ValidationError`, `ConflictError`, `RateLimitError` each carrying a stable `code` string
- [~] 3.4 Create `backend/src/nexgauge/core/middleware.py`: `RequestIDMiddleware` (accept `X-Request-ID` header or generate UUID4; attach to request state and echo in response header); `BodySizeLimitMiddleware` (apply cap to both fixed-length and chunked bodies)
- [~] 3.5 Create `backend/src/nexgauge/core/rate_limiter.py`: sliding-window in-process rate limiter keyed by IP; `check_rate_limit(ip, key, limit, window_seconds)` → raises `RateLimitError` with `retry_after` seconds when exceeded
- [~] 3.6 Create `backend/src/nexgauge/core/clock.py`: `utcnow()` wrapper (makes the time source injectable for tests)
- [~] 3.7 Create `backend/app/main.py`: FastAPI app factory; register `RequestIDMiddleware`, `BodySizeLimitMiddleware`; add CORS middleware restricted to configured origins; add global exception handlers mapping each `NexGaugeError` subclass to its HTTP status and `problem+json` body; refuse to start if `APP_ENV` is not local/dev and `CORS_ORIGINS` contains `*`
- [~] 3.8 Add `GET /health` (200 `{status:"ok"}`) and `GET /health/ready` (checks DB reachability and Alembic head vs current migration head; 200 or 503) in `backend/app/routers/health.py`
- [~] 3.9 Write unit tests for: settings fail-at-startup; request ID propagation; rate limiter (10th call ok, 11th raises); CORS wildcard rejection; problem+json error shape

#### Verification
- [~] `uvicorn backend.app.main:app --reload` starts without errors when all required env vars are set
- [~] `GET /health` returns `{"status":"ok"}` with 200
- [~] `GET /health/ready` returns 200 when DB is up and migrations are current, 503 when DB is unreachable
- [~] Setting `CORS_ORIGINS=*` with `APP_ENV=production` causes startup to fail with a logged error
- [~] All unit tests in `tests/core/` pass

---

### Task 4: Engine Module Skeleton

**Type**: required
**Depends on**: Task 2, Task 3
**Description**: Create the pure Python `engine/` package with all dataclasses (`EvidenceInput`, `SkillInput`, `EngineInput`, `CapabilityResult`, `GapResult`, `RecommendationResult`, `EngineOutput`, `RulesetThresholds`) and stubs for all public functions. No business logic yet — only type signatures and docstrings. Add the CGPA-exclusion test immediately.

#### Subtasks
- [~] 4.1 Create `engine/dataclasses.py` with all frozen dataclasses exactly as specified in design.md; confirm no field is named `cgpa`, `grade`, `gpa`, `grade_point`, or `cumulative_gpa`
- [~] 4.2 Create `engine/rules.py` with stubbed `compute_capability(skill: SkillInput, evidence: list[EvidenceInput], thresholds: RulesetThresholds) -> CapabilityResult` (raises `NotImplementedError`)
- [~] 4.3 Create `engine/gap.py` with stubbed `compute_gap(skill: SkillInput, capability: CapabilityResult) -> GapResult` (raises `NotImplementedError`)
- [~] 4.4 Create `engine/recommendations.py` with stubbed `compute_recommendations(gaps: list[GapResult], capabilities: list[CapabilityResult], skills: list[SkillInput]) -> list[RecommendationResult]` (raises `NotImplementedError`)
- [~] 4.5 Create `engine/__init__.py` exposing `run_engine(inputs: EngineInput) -> EngineOutput` stub; confirm it imports only `engine.*` and Python stdlib — zero nexgauge imports
- [~] 4.6 Write `tests/engine/test_cgpa_exclusion.py`: inspect `dataclasses.fields()` on every class in `engine/dataclasses.py` and assert none has a name in `{'cgpa','grade','gpa','grade_point','cumulative_gpa'}`
- [~] 4.7 Verify `engine/` has its own `pyproject.toml` or is configured as a separate package so import-linter can enforce the no-nexgauge-imports contract

#### Verification
- [~] `python -c "from engine import run_engine"` succeeds with no import errors
- [~] `python -c "import nexgauge" ` from within `engine/` raises `ImportError` (or engine has no nexgauge import at all)
- [~] `pytest tests/engine/test_cgpa_exclusion.py` passes
- [~] mypy reports no errors on `engine/`

---

### Task 5: Content YAML Authoring

**Type**: required
**Depends on**: Task 4
**Description**: Author all content YAML files for Taxonomy 1.0: `taxonomy-1.0.yaml` (12 skills, 4 dimensions), `bank-{pf,be,db,se}-1.0.yaml` (18 items each: 3 skills × 2 levels × 3 items), `rubric-1.0.yaml` (PRJ-* criteria), `ruleset-1.0.yaml` (thresholds and freshness windows), `directions-1.0.yaml` (backend/general_software directions with per-skill targets and criticalities), `explanations-1.0.yaml` (R1–R9 and G1–G4 templates), `recommendations-1.0.yaml` (completion rule templates per rec type).

#### Subtasks
- [~] 5.1 Write `content/taxonomy-1.0.yaml`: define 4 dimensions (PF, BE, DB, SE) and 12 skills with keys, labels, descriptions, assessable flag, and artifact_ceiling (2 for all except SE.version_control, SE.testing, SE.delivery which are 3)
- [~] 5.2 Write `content/bank-pf-1.0.yaml`: 18 items for PF dimension (3 skills × 2 levels × 3 items); each item has stable id, stem (unique), kind (at most 1 `single` per skill-level group), options (null for exact), answer_key, explanation
- [~] 5.3 Write `content/bank-be-1.0.yaml`: 18 items for BE dimension following same constraints
- [~] 5.4 Write `content/bank-db-1.0.yaml`: 18 items for DB dimension following same constraints
- [~] 5.5 Write `content/bank-se-1.0.yaml`: 18 items for SE dimension following same constraints
- [~] 5.6 Write `content/rubric-1.0.yaml`: define all PRJ-* criteria (PRJ-VC-2, PRJ-VC-3, PRJ-CI-2, PRJ-CI-3, PRJ-TEST-2, PRJ-TEST-3, PRJ-DB-2, PRJ-TXN-2, PRJ-API-2) with skill_key, level, method (D or H), and check description
- [~] 5.7 Write `content/ruleset-1.0.yaml`: define thresholds (l1 met ≥ 2/3, l2 met ≥ 2/3), freshness windows for assessed (365 days) and evaluated_artifact (365 days), sync cooldown (15 min), assessment cooldown (24 h)
- [~] 5.8 Write `content/directions-1.0.yaml`: at minimum `backend` and `general_software` directions, each listing per-skill target_level and criticality (`core` or `supporting`); include disclaimer text "Reference profile defined by the NexGauge author; not derived from hiring data"
- [~] 5.9 Write `content/explanations-1.0.yaml`: one template per rule ID (R1–R9) and gap rule (G1–G4); placeholders drawn only from approved whitelist (skill label, level names, dates, counts); no forbidden language (predict, likely to be hired, placement, score, chance, probability)
- [~] 5.10 Write `content/recommendations-1.0.yaml`: templates for all 5 rec types (assess_first, close_gap, resolve_conflict, reverify, corroborate); no forbidden words; completion_rule fields conform to structured schema; no close_gap template targets a level above the skill's ceiling

#### Verification
- [~] All 10 YAML files exist under `content/` with correct filenames
- [~] Each bank YAML has exactly 18 items per module (manually countable)
- [~] No item stem appears twice across all bank files (grep for duplicates)
- [~] No explanation or recommendation template contains the words "predict", "placement", "score", "chance", "likely to be hired"
- [~] `python -c "import yaml; yaml.safe_load(open('content/taxonomy-1.0.yaml'))"` succeeds for all files

---

### Task 6: Content System CLI

**Type**: required
**Depends on**: Task 4
**Description**: Implement `python -m nexgauge.content validate` (Validator CLI) and `python -m nexgauge.content sync` (Content Sync CLI). The Validator parses all YAML against Pydantic schemas and reports all errors without touching the database. The Sync publishes validated files as immutable `content_versions` rows.

#### Subtasks
- [~] 6.1 Create `backend/src/nexgauge/content/schemas.py`: Pydantic models for each YAML kind (TaxonomySchema, SkillSchema, BankSchema, ItemSchema, RubricSchema, CriterionSchema, RulesetSchema, DirectionSchema, ExplanationSchema, RecommendationTemplateSchema)
- [~] 6.2 Implement bank validation rules in `schemas.py`: each skill-level group has exactly 3 items; at most 1 item per group has `kind='single'`; every skill has items for both levels 1 and 2; every item has stable id, stem, kind-appropriate answer_key, explanation; no two items share a stem
- [~] 6.3 Implement template validation rules: every rule ID R1–R9 and G1–G4 has a corresponding template; placeholder values come only from approved whitelist; no forbidden language (predict, likely to be hired, placement, score, chance, probability framing)
- [~] 6.4 Implement recommendation template validation: every referenced skill_key exists in the taxonomy; no close_gap template targets a level above the skill's ceiling; completion_rule fields conform to the allowed structured schema
- [~] 6.5 Create `backend/src/nexgauge/content/__main__.py`: entry point for `python -m nexgauge.content`; parse subcommand `validate` or `sync`
- [~] 6.6 Implement `validate` subcommand: load all YAML files from `content/`, validate each against its Pydantic schema, collect all errors with offending field paths, print them, exit non-zero if any errors found
- [~] 6.7 Implement `sync` subcommand: for each validated content file, compute SHA-256 checksum of canonical YAML, check `content_versions` for `(kind, version)`: if matching checksum exists → no-op; if same key with different checksum → error and abort; otherwise insert new `content_versions` row; run all in one transaction
- [~] 6.8 Write unit tests in `tests/content/test_validate.py`: valid bank passes; bank with 2 items in a group fails; bank with 2 singles in a group fails; template with forbidden word "placement" fails; template with unknown placeholder fails
- [~] 6.9 Write unit tests in `tests/content/test_sync.py`: first sync inserts rows; second sync with same checksum is no-op; sync with same version key but different checksum returns error

#### Verification
- [~] `python -m nexgauge.content validate` on the YAML files from Task 5 exits 0 with "All content valid" message
- [~] Introducing a duplicate item stem in a bank YAML causes `validate` to exit non-zero and name the offending field
- [~] `python -m nexgauge.content sync` inserts rows into `content_versions` and reports each file as published or no-op
- [~] Running `sync` twice on the same files produces no additional DB writes (all no-ops)
- [~] All unit tests in `tests/content/` pass

---

### Task 7: Content Seeding Integration

**Type**: required
**Depends on**: Task 5, Task 6
**Description**: Wire content sync into the application startup and `release.sh` deploy entrypoint. Ensure `GET /health/ready` confirms content is published. Seed `skills`, `directions`, `direction_targets`, and `assessment_items` from published `content_versions` rows into their respective tables on startup.

#### Subtasks
- [~] 7.1 Create `backend/src/nexgauge/taxonomy/loader.py`: read published `content_versions` rows and upsert `skills`, `skill_mappings`, `directions`, `direction_targets` into the database (idempotent; never overwrites published rows)
- [~] 7.2 Create `backend/src/nexgauge/assessments/loader.py`: read published bank `content_versions` and upsert `assessment_items` (new version creates new row with `replaces_id`; existing published rows are never updated)
- [~] 7.3 Extend `GET /health/ready` to verify at least one `content_versions` row exists per required kind; return 503 with reason if content is not published
- [~] 7.4 Create `deploy/release.sh`: runs `alembic upgrade head`, then `python -m nexgauge.content sync`, then `python -m nexgauge.taxonomy.loader`, then `python -m nexgauge.assessments.loader`; exits non-zero on any failure; refuses to continue if migration head is behind
- [~] 7.5 Extend `GET /health/ready` to verify applied Alembic migration head equals the current codebase head
- [~] 7.6 Write an integration test confirming that after running `release.sh` steps against a fresh DB, `GET /health/ready` returns 200 and `skills` table is populated

#### Verification
- [~] Running `release.sh` against a clean database populates `content_versions`, `skills`, `directions`, `assessment_items`
- [~] `GET /health/ready` returns 200 after full seeding
- [~] `GET /health/ready` returns 503 if content has not been synced
- [~] Rerunning `release.sh` produces no duplicate rows

---

### Task 8: Import-Linter Configuration

**Type**: required
**Depends on**: Task 2, Task 3
**Description**: Configure `import-linter` to enforce the module dependency order from design.md and confirm the engine package is isolated from nexgauge imports. The CI job must fail if any contract is violated.

#### Subtasks
- [~] 8.1 Add `import-linter` to dev dependencies in `pyproject.toml`
- [~] 8.2 Create `.importlinter` (or equivalent config section in `pyproject.toml`): define contracts for the layer chain `core ← identity ← profiles ← taxonomy ← evidence ← {integrations, assessments, projects} ← snapshots ← {recommendations, progress}`
- [~] 8.3 Add an independence contract asserting that `engine` does not import any module from `nexgauge`
- [~] 8.4 Add `privacy` and `audit` contracts: they depend only on `core` and must not import `identity`, `assessments`, etc. directly
- [~] 8.5 Run `lint-imports` and confirm it passes on the stub codebase
- [~] 8.6 Write a negative test: temporarily add an illegal `from nexgauge.snapshots import x` inside `engine/rules.py`, confirm `lint-imports` exits non-zero, then revert

#### Verification
- [~] `lint-imports` exits 0 on the clean codebase
- [~] Adding a cross-layer import violation causes `lint-imports` to exit non-zero and name the offending contract
- [~] The `engine/` package has zero imports from `nexgauge.*` (confirmed by `grep -r "from nexgauge" engine/`)

---

### Task 9: E1 – Backend Authentication

**Type**: required
**Depends on**: Task 2, Task 3
**Description**: Implement the full backend authentication pipeline: JWKS-based RS256 JWT verification, Principal extraction, `sessions_valid_after` revocation check, user upsert (insert-on-conflict-do-nothing), account status enforcement, rate limiting on auth failures, and logout endpoint.

#### Subtasks
- [~] 9.1 Create `backend/src/nexgauge/identity/jwks.py`: fetch and cache the JWKS from `AUTH_JWKS_URL`; expose `get_signing_key(kid: str) -> PublicKey`; fail closed (return error) if the endpoint is unreachable; never cache keys after a fetch failure
- [~] 9.2 Create `backend/src/nexgauge/identity/jwt_verify.py`: `verify_token(token: str) -> dict`: pin algorithm to RS256; verify `exp`, `iat`, `sub`, `iss`, `aud` claims; apply leeway of at most 60 seconds; return 401 on any failure; log the failure reason code without logging any token value or decoded claim payload
- [~] 9.3 Create `backend/src/nexgauge/identity/principal.py`: `Principal` dataclass holding `user_id` (UUID) and `auth_subject` (str); FastAPI dependency `get_principal(request)` → calls `verify_token`, then checks `sessions_valid_after`, then checks `status = 'active'`; returns 401/403 as appropriate
- [~] 9.4 Create `backend/src/nexgauge/identity/provisioning.py`: `get_or_create_user(session, auth_subject, email) -> User`: INSERT … ON CONFLICT (auth_subject) DO NOTHING, then SELECT; guarantees exactly one row regardless of concurrent requests
- [~] 9.5 Create `backend/src/nexgauge/core/rate_limiter.py` auth-specific usage: apply 10 auth failures per IP per 60 seconds; return 429 with `Retry-After` header on the 11th failure
- [~] 9.6 Create `backend/app/routers/v1/auth.py`: `POST /api/v1/me/logout` — requires `get_principal`; sets `sessions_valid_after = utcnow()` on the user row; attempts IdP token revocation at the revocation endpoint if configured; returns 200
- [~] 9.7 Write unit tests in `tests/identity/test_jwt_verify.py`: valid token → principal; expired exp → 401; wrong aud → 401; wrong iss → 401; bad signature → 401; missing sub → 401; iat before sessions_valid_after → 401; JWKS unreachable → 401; none of these log the token value
- [~] 9.8 Write integration test: first request with new sub creates one user row; second identical request does not create a second row; suspended user gets 403; deleted user's token creates a fresh empty user row

#### Verification
- [~] `POST /api/v1/me/logout` with a valid token returns 200 and subsequent requests with that token return 401
- [ ] 11 rapid requests from the same IP with invalid tokens → 10 return 401, 11th returns 429 with `Retry-After`
- [~] All unit tests in `tests/identity/` pass
- [~] Log output for a failed token verification contains no Authorization header value and no token string

---

### Task 10: E1 – Tauri Rust Shell & Keychain

**Type**: required
**Depends on**: Task 2, Task 3
**Description**: Implement the Tauri Rust commands that power the PKCE loopback callback and the OS keychain integration. These are the security-critical Rust-side primitives that the frontend's auth adapter calls via `invoke()`.

#### Subtasks
- [~] 10.1 Add `keyring` crate to `apps/desktop/src-tauri/Cargo.toml`
- [~] 10.2 Implement `auth_listen` Tauri command in `apps/desktop/src-tauri/src/auth.rs`: bind a TCP listener on `127.0.0.1:0`; return the randomly assigned port to JS; store the listener handle in Tauri managed state
- [~] 10.3 Implement `auth_wait` Tauri command: block (async) until an HTTP GET arrives on the loopback port; extract `code` and `state` from query params; validate that the `state` matches the expected value passed in; ignore any subsequent requests on that port; close the listener after 180 seconds if no callback arrives; return `{code, state}` or error
- [~] 10.4 Implement `token_save` Tauri command: store the refresh token string in the OS keychain using `keyring` with service name `nexgauge` and account name `refresh_token`
- [~] 10.5 Implement `token_load` Tauri command: retrieve the refresh token from the OS keychain; return `null` if not found
- [~] 10.6 Implement `token_clear` Tauri command: delete the keychain entry; succeed silently if not found
- [~] 10.7 Register all four commands in `tauri::Builder` in `main.rs`
- [~] 10.8 Write Rust unit tests for `auth_wait` timeout (mock a listener that never receives a callback) and state mismatch (callback arrives with wrong state → error)

#### Verification
- [~] `cargo build` in `apps/desktop/src-tauri/` compiles without errors or warnings
- [~] `token_save("test-token")` followed by `token_load()` returns `"test-token"` in a Tauri integration test or manual smoke test
- [~] `token_clear()` after `token_save()` causes `token_load()` to return `null`
- [~] `auth_wait` returns an error after 180 seconds with no callback (can be tested with a short timeout in unit tests)
- [~] State mismatch in `auth_wait` returns an error without exposing the token

---

### Task 11: E1 – Frontend PKCE Auth Flow

**Type**: required
**Depends on**: Task 2, Task 3
**Description**: Implement the full frontend authentication lifecycle: PKCE challenge/verifier generation, sign-in trigger (open system browser), token exchange, silent refresh, proactive refresh, `invalid_grant` handling, and the `PlatformAuth` interface with its TauriAuthAdapter and DevWebAuthAdapter.

#### Subtasks
- [~] 11.1 Create `apps/desktop/src/auth/pkce.ts`: `generateCodeVerifier()`, `generateCodeChallenge(verifier)` (S256), `generateState()` — pure functions using `crypto.subtle`
- [~] 11.2 Create `apps/desktop/src/auth/PlatformAuth.ts`: define the `PlatformAuth` interface (`startSignIn`, `saveToken`, `loadToken`, `clearToken`)
- [~] 11.3 Create `apps/desktop/src/auth/TauriAuthAdapter.ts`: implement `PlatformAuth` using Tauri `invoke()` calls to `auth_listen`, `auth_wait`, `token_save`, `token_load`, `token_clear`
- [~] 11.4 Create `apps/desktop/src/auth/DevWebAuthAdapter.ts`: stub implementation for Playwright E2E tests using a mock OIDC provider; uses `sessionStorage` only in test context (explicitly not for production tokens)
- [~] 11.5 Create `apps/desktop/src/auth/AuthContext.tsx`: React context holding `{ isSignedIn, userId, signIn, signOut, getAccessToken }`; on mount, attempt silent refresh via `loadToken()` + token endpoint; if `invalid_grant`, clear keychain and show expired-session message; if other failure, retain keychain and show temporary-failure message
- [~] 11.6 Implement proactive token refresh in `AuthContext`: schedule a refresh when the access token's `exp` is within 60 seconds; use `setTimeout` keyed to the token's remaining lifetime
- [~] 11.7 Implement `signOut` in `AuthContext`: call `POST /api/v1/me/logout`; call IdP revocation if supported; call `token_clear()`; discard all in-memory tokens; transition to signed-out state
- [~] 11.8 Add CI grep check in `package.json` test script: `grep -r "localStorage\|sessionStorage\|IndexedDB\|document\.cookie" apps/desktop/src --include="*.ts" --include="*.tsx" --exclude-dir=test` exits non-zero if any match is found outside test files
- [~] 11.9 Write unit tests for `pkce.ts`: verifier length ≥ 43 chars; challenge is base64url(SHA-256(verifier)); state is unique across calls
- [~] 11.10 Write unit tests for `AuthContext`: silent refresh success restores signed-in state; `invalid_grant` clears keychain and sets signed-out; non-`invalid_grant` refresh failure retains keychain

#### Verification
- [~] `npm run build` in `apps/desktop/` compiles without TypeScript errors
- [~] `tsc --noEmit` exits 0
- [~] CI grep check exits 0 on the auth source files (no localStorage/sessionStorage/IndexedDB/cookie references for token storage)
- [~] Manual smoke test: sign-in flow opens system browser, exchanges code, stores refresh token in keychain, app shows signed-in state
- [~] App restart with valid keychain entry silently restores session without showing login UI

---

### Task 12: E2 – Profile & Direction

**Type**: required
**Depends on**: Task 9, Task 10, Task 11
**Description**: Implement profile upsert, direction listing, and onboarding completion tracking on the backend; build the 4-step onboarding wizard on the frontend.

#### Subtasks
- [~] 12.1 Create `backend/src/nexgauge/profiles/router.py`: `GET /api/v1/me` returns `{id, email, created_at, profile | null}` including `onboarding_completed_at`; uses `get_principal`
- [~] 12.2 Implement `PUT /api/v1/me`: accept `{display_name, branch, graduation_year, cgpa?, direction_key?}`; validate all ranges; return 422 with per-field errors on any failure; upsert `profiles` row; set `onboarding_completed_at` to `utcnow()` if currently null and both required fields are now present and direction is set
- [~] 12.3 Add `get_owned_or_404(session, Model, id, principal)` to `backend/src/nexgauge/core/ownership.py`; use it in every route that accesses user-owned resources; return 404 (not 403) when resource belongs to another user
- [~] 12.4 Create `backend/src/nexgauge/taxonomy/router.py`: `GET /api/v1/directions` returns list of published directions each with `{key, label, description, targets: [{skill_key, skill_label, target_level, criticality}]}`
- [~] 12.5 Write integration tests: profile upsert validates all ranges; `direction_key` must be published; second user cannot read or write first user's profile (returns 404); `onboarding_completed_at` is set after required steps and not overwritten on subsequent updates
- [~] 12.6 Create `apps/desktop/src/features/onboarding/OnboardingWizard.tsx`: 4-step wizard (ProfileStep, DirectionStep, DeclarationsStep optional, GitHubStep optional); shows step indicator; persists each step via API before advancing; redirects to dashboard on completion
- [~] 12.7 Create `apps/desktop/src/features/onboarding/ProfileStep.tsx`: form for display_name, branch, graduation_year, cgpa (optional); client-side validation mirrors backend constraints; calls `PUT /api/v1/me`
- [~] 12.8 Create `apps/desktop/src/features/onboarding/DirectionStep.tsx`: fetches `GET /api/v1/directions`; displays each direction's name and per-skill targets; renders disclaimer "Reference profile defined by the NexGauge author; not derived from hiring data" directly in the view without additional interaction; on selection calls `PUT /api/v1/me` with `direction_key`
- [~] 12.9 Create `apps/desktop/src/features/onboarding/DeclarationsStep.tsx` and `GitHubStep.tsx` as optional stub steps that can be skipped; wire skip buttons

#### Verification
- [~] `PUT /api/v1/me` with `graduation_year = 1999` returns 422 naming `graduation_year` and the constraint
- [~] `PUT /api/v1/me` with `direction_key = "nonexistent"` returns 422
- [~] `GET /api/v1/me` from user B for user A's profile returns 404
- [~] `onboarding_completed_at` is set after completing profile + direction steps and is not changed on a subsequent profile update
- [~] Direction selection view renders the disclaimer text without any additional click required
- [~] `tsc --noEmit` passes on all new frontend files

---

### Task 13: E3 – Self-Declaration

**Type**: required
**Depends on**: Task 12
**Description**: Implement the declarations endpoints and Evidence_Item storage on the backend, and the declaration form on the frontend.

#### Subtasks
- [~] 13.1 Create `backend/src/nexgauge/profiles/declarations.py`: `PUT /api/v1/me/declarations` accepts `{declarations: {skill_key: "none"|"beginner"|"intermediate"|"advanced"}}` map; validates each skill_key against published taxonomy; upserts one `declared` Evidence_Item per skill with `source_type='self_report'`; supersedes prior declaration by setting `supersedes_id` on the new item
- [~] 13.2 Create `GET /api/v1/me/declarations`: return map of `skill_key → {level, created_at}` for the latest (non-superseded) declared evidence item per skill
- [~] 13.3 Write integration tests: bulk upsert stores `declared` evidence items; unknown `skill_key` returns 422; re-declaration creates a new item and sets `supersedes_id` on the old one
- [~] 13.4 Create `apps/desktop/src/features/onboarding/DeclarationsStep.tsx` (full implementation): fetch skill list; render one select per skill (none/beginner/intermediate/advanced); submit all via `PUT /api/v1/me/declarations`
- [~] 13.5 Ensure the report view (stub for now) shows declarations alongside demonstrated state without merging them, with copy "Self-declared — this is a claim, not a demonstrated skill"

#### Verification
- [~] `PUT /api/v1/me/declarations` with `{"PF.unknown_skill": "beginner"}` returns 422
- [~] `PUT /api/v1/me/declarations` with valid skills returns 200 and `GET /api/v1/me/declarations` reflects the update
- [~] Re-submitting declarations creates new items; the previous items have `supersedes_id` set
- [~] `strength_class = 'declared'` on all stored items (verify via DB)
- [~] Integration tests pass

---

### Task 14: E4 – GitHub Signal Collection

**Type**: required
**Depends on**: Task 12
**Description**: Implement GitHub integration: username validation, connection management, the synchronous sync endpoint (signal derivation and Evidence_Item emission), error handling, and the disconnect/delete endpoints. Build the GitHub section of the frontend.

#### Subtasks
- [~] 14.1 Create `backend/src/nexgauge/integrations/github/router.py`: `GET /api/v1/integrations/github`, `PUT /api/v1/integrations/github` (validate username regex `^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$`; return 422 on mismatch), `DELETE /api/v1/integrations/github?delete_data=true|false`
- [~] 14.2 Create `backend/src/nexgauge/integrations/github/client.py`: thin httpx wrapper for `api.github.com`; all calls use `api.github.com` base URL; never issue HTTP to user-supplied URLs; never log the server-side GitHub token or usernames; handle 404 → `github_user_not_found`, 429 → `github_rate_limited`, timeout → `github_timeout`
- [~] 14.3 Implement `POST /api/v1/integrations/github/sync`: write `sync_runs` row with `status='running'` before any external call (committed immediately); fetch at most 8 most-recently-pushed, non-fork, owned public repos; for each repo, fetch recursive git tree; derive signals: `repo_has_ci`, `repo_has_tests`, `repo_has_dockerfile`, `repo_has_migrations`, `repo_uses_language`; write `source_observations`; emit `observed_signal` Evidence_Items per signal-to-skill map (CI/Dockerfile → SE.delivery; tests → SE.testing; migrations → DB.modeling; language → PF.core_constructs); finalize `sync_runs` row in `finally` block; total time ≤ 25 seconds hard deadline
- [~] 14.4 Signal-to-evidence mapping: for each signal present, create `evidence_items` with `strength_class='observed_signal'` linked via `evidence_skill_links` to the mapped skill with `relation='supports'`
- [~] 14.5 Implement concurrency and cooldown guards: return 409 when a sync is already running (check partial unique index); return 429 with `Retry-After` when request is within 15 minutes of previous sync
- [~] 14.6 Implement `delete_data=true` path: delete all `source_observations`, sync run records, and `observed_signal` Evidence_Items for the user in one transaction; mark connection disconnected
- [~] 14.7 Implement `delete_data=false` path: mark connection `status='disconnected'`; retain all evidence
- [~] 14.8 Write integration tests: username regex validation; sync commits `sync_runs` row before external call (use `respx` to verify timing); 409 on concurrent sync; 429 within 15-minute cooldown; `delete_data=true` removes all evidence atomically; partial sync keeps prior observations; 404 from GitHub is recorded as `github_user_not_found`
- [~] 14.9 Create `apps/desktop/src/features/onboarding/GitHubStep.tsx` (full implementation): username input with regex feedback; connect button calls `PUT /api/v1/integrations/github`; trigger sync via `POST /api/v1/integrations/github/sync`; display signals list with note "A signal shows that a public repo contains a type of artifact. It does not show that you wrote it well, or at all."; show sync status and any error codes
- [~] 14.10 Create `GET /api/v1/integrations/github/sync-runs`: return paginated list of sync run summaries for the user

#### Verification
- [~] `PUT /api/v1/integrations/github` with username `-invalid` returns 422
- [~] A sync run writes the `sync_runs` row with `status='running'` before any external call (integration test with mocked GitHub)
- [~] Second concurrent sync request returns 409
- [~] Sync within 15 minutes returns 429 with `Retry-After`
- [~] `delete_data=true` removes all synced evidence (verify DB counts before and after)
- [~] GitHub token value never appears in any log line (grep log output)
- [~] All integration tests pass

---

### Task 15: E5 – Assessment Modules Backend

**Type**: required
**Depends on**: Task 13, Task 14
**Description**: Implement the full assessment module backend: attempt creation (idempotent, item selection preferring unseen), response saving, submission with server-side scoring, immutable `attempt_results` emission, Evidence_Item emission, 24h cooldown, and the serializer that structurally excludes answer keys.

#### Subtasks
- [~] 15.1 Create `backend/src/nexgauge/assessments/router.py`: `GET /api/v1/assessment-modules`, `GET /api/v1/assessment-modules/{key}`
- [~] 15.2 Implement `POST /api/v1/assessment-modules/{key}/attempts`: check for existing in-progress attempt → return it (200) if found; check 24h cooldown → return 409 with `cooldown_ends_at` if within window; select 18 items (3 skills × 2 levels × 3); prefer items not seen in prior attempts for that module per skill-level group; fill from seen items if unseen pool < 3 and set `repeated_items=true`; write `assessment_attempts` and `attempt_items` rows; return 201 new attempt with items (no answer_key/explanation)
- [~] 15.3 Create response serializer for in-progress attempts: Pydantic response model for `AttemptItem` structurally excludes `answer_key` and `explanation` fields at the type level (not by filtering at runtime)
- [~] 15.4 Implement `PUT /api/v1/attempts/{id}/responses/{item_id}`: validate response body shape by item kind (single → one option id; multi → non-empty set of option ids; exact → non-empty string); reject non-conforming shapes with 422; upsert `attempt_items.response` idempotently; return 200; reject if attempt already submitted (409)
- [~] 15.5 Implement `POST /api/v1/attempts/{id}/submit`: score all served items server-side (single: exact match; multi: all-correct-and-no-incorrect; exact: normalized match — trim whitespace, fold case, collapse internal whitespace); unanswered items count as incorrect; compute per-skill level (l1 met ≥ 2/3; l2 met iff l1 met and l2 ≥ 2/3; result 0/1/2; insufficient if < 3 items answered per level); write `attempt_results` and emit `assessed` Evidence_Items — all in one atomic transaction; mark attempt `submitted`
- [~] 15.6 Emit `assessed` Evidence_Item per skill: insert new if none exists for that skill; supersede prior if one exists; link via `evidence_skill_links` with `level_hint = level_reached`
- [~] 15.7 Implement `GET /api/v1/attempts/{id}` for submitted attempts: include `explanation` and per-item correctness in response
- [~] 15.8 Implement `POST /api/v1/attempts/{id}/abandon`
- [~] 15.9 Write a test that recursively traverses the serialized JSON for an in-progress attempt and asserts neither `answer_key` nor `explanation` appears at any depth
- [~] 15.10 Write integration tests: existing in-progress attempt is returned on repeat POST; 409 within 24h cooldown; scoring correctness for all three item kinds; transaction rollback if any write fails; item deduplication prefers unseen items

#### Verification
- [~] `POST /api/v1/assessment-modules/PF/attempts` twice returns the same attempt ID on the second call
- [~] `GET /api/v1/attempts/{id}` while in-progress: recursive JSON scan finds no `answer_key` or `explanation` key at any depth
- [~] Submitting with all correct answers for a skill at both levels → `level_reached = 2` in `attempt_results`
- [~] Submitting with 1/3 correct at level 1 → `level_reached = 0`
- [~] `attempt_results` row cannot be updated via SQL (trigger fires)
- [ ] All integration tests pass

---

### Task 16: E6 – Project Evidence Backend

**Type**: required
**Depends on**: Task 13, Task 14
**Description**: Implement project submission (URL validation, SHA pinning, owner verification) and the evaluation endpoint that runs all PRJ-* criteria checks at the pinned SHA, emits `evaluated_artifact` Evidence_Items, and stores criterion results without persisting source file content.

#### Subtasks
- [~] 16.1 Create `backend/src/nexgauge/projects/router.py`: `POST /api/v1/projects`, `GET /api/v1/projects`, `GET /api/v1/projects/{id}`, `POST /api/v1/projects/{id}/evaluate`
- [~] 16.2 Implement `POST /api/v1/projects`: validate repo URL matches `https://github.com/<owner>/<repo>` (optional `.git`/trailing slash); return 422 for any other format; never fetch the user-supplied URL as a network destination; extract `owner/repo`; normalize claim pointer paths (resolve `.`/`..`, reject path traversal, reject paths exceeding length bound); resolve default branch and pin head commit SHA via GitHub API; set `owner_verified = (repo_owner.lower() == connected_github_username.lower())`
- [~] 16.3 Create `backend/src/nexgauge/projects/criteria/base.py`: abstract criterion checker interface; `run(repo: str, sha: str, claim_pointer: str | None, github_client) -> CriterionOutcome`
- [~] 16.4 Implement criterion checkers for each PRJ-* criterion: PRJ-VC-2 (≥10 commits by connected username on default branch); PRJ-VC-3 (≥1 merged PR from non-default branch); PRJ-CI-2 (workflow file under `.github/workflows/` at pinned SHA); PRJ-CI-3 (Dockerfile at pinned SHA AND latest completed run on default branch succeeded); PRJ-TEST-2 (claimed file exists at pinned SHA, ≥3 test cases by language-specific pattern); PRJ-TEST-3 (workflow YAML runs test command by pattern AND latest default-branch run succeeded); PRJ-DB-2 (claimed file has ≥2 table definitions and a foreign-key construct); PRJ-TXN-2 (claimed file has recognized transaction construct); PRJ-API-2 (claimed file defines ≥3 HTTP route handlers by framework-pattern match)
- [~] 16.5 Implement `POST /api/v1/projects/{id}/evaluate`: return `unverifiable_ownership` for all criteria if `owner_verified = false` (emit no evidence); otherwise run all checks within 25-second hard deadline; persist all outcomes in one transaction (outcome, counts, matched line numbers only — no source file content); emit `evaluated_artifact` Evidence_Items per verified skill (supersede prior artifact item for that skill); set `method`, `level_hint`, `last_verified_at`
- [~] 16.6 Write integration tests: URL validation rejects non-GitHub URLs; path traversal in pointer returns 422; `owner_verified=false` produces `unverifiable_ownership` on all criteria and emits no evidence; each criterion checker produces the correct outcome type with mocked GitHub responses; heuristic (H) criteria are labelled correctly in the response

#### Verification
- [~] `POST /api/v1/projects` with `repo_url = "https://evil.com/x"` returns 422
- [~] `POST /api/v1/projects` with claim pointer `../../etc/passwd` returns 422
- [~] `owner_verified = false` causes all criteria to produce `unverifiable_ownership` and no Evidence_Items are written
- [~] Evaluation with mocked GitHub returning 10 commits → PRJ-VC-2 outcome is `verified`
- [~] `project_criteria_results` rows contain no source file content (only outcomes, counts, line numbers)
- [ ] All integration tests pass

---

### Task 17: E7 – Capability Engine Rules

**Type**: required
**Depends on**: Task 15, Task 16
**Description**: Implement all engine logic: rules R1–R9, evidence_status precedence, confidence logic (including `medium` cap for assessment-only evidence), gap analysis (including ceiling enforcement and `target_exceeds_ceiling`), recommendation prioritization, and all property-based tests.

#### Subtasks
- [~] 17.1 Implement `engine/rules.py`: `compute_capability` for rules R1–R9 exactly as specified; sort evidence by `evidence_id` before processing; compute `A` (assessed level from latest fresh non-superseded assessed item) and `C` (artifact level = highest criterion level among fresh non-superseded evaluated_artifact items); apply ceiling: if `ceiling = 2` and R6 would fire, apply R7 instead; include `rule_ids`, `evidence_ids`
- [~] 17.2 Implement evidence_status precedence: select the highest-precedence applicable status from `conflicting > valid > stale > collection_failed > insufficient > no_evidence`; R8 → `conflicting`; R9 → `stale`; R1 → `no_evidence`; collection_failed from `evidence.collection_failed=True`; `insufficient` when evidence exists but no R4–R7 fires; `valid` otherwise
- [~] 17.3 Implement confidence logic: `high` = established + valid + A-fresh + C-fresh + |A−C|≤1; `medium` = established + valid + exactly one of A-fresh or C-fresh; cap `medium` for assessment-only evidence (no non-assessment items); `low` = all other established; `low` = all unestablished
- [~] 17.4 Implement calibration notes: when declared level exceeds established level by ≥1, include a neutral calibration note (not implying the declaration is wrong)
- [~] 17.5 Implement repeated_items note: when an attempt has `repeated_items = True`, include a note in the skill result
- [~] 17.6 Implement `engine/gap.py`: `compute_gap` per skill; established capability → compute gap size (target − current; levels: foundational=1, working=2, proficient=3); unestablished → `unknown`, omit gap_size; `met` when current ≥ target; `gap` when current < target; `target_exceeds_ceiling` when target > ceiling (report both target and ceiling); clamp target to ceiling before comparison
- [~] 17.7 Implement `engine/recommendations.py`: generate recommendations following the priority order (1 assess_first core unknown; 2 close_gap core by gap size; 3 resolve_conflict conflicting; 4 reverify stale; 5 assess_first/close_gap supporting; 6 corroborate indicated unassessed supporting); break ties by taxonomy order; cap at 5 active; never recommend above ceiling; never recommend for `met` or `unknown` with corroborate trigger beyond priority 6
- [~] 17.8 Implement `engine/__init__.py` `run_engine`: sort all evidence lists by `evidence_id`; run per-skill capabilities; run gaps; run recommendations; return `EngineOutput`
- [~] 17.9 Write unit tests for every rule R1–R9 (one test each), ceiling tests, gap status tests, confidence matrix tests, recommendation priority tests, calibration note tests, stale evidence R9 test
- [~] 17.10 Write property-based tests in `tests/engine/test_properties.py` using hypothesis:
  - R-mon: adding only signal/declared to established capability never changes level/status/confidence
  - R-empty: removing all evidence for a skill → `not_assessed`
  - R-null: engine never produces None/NaN/absent for skill_key, capability, evidence_status, confidence
  - R-det: engine output is identical for same evidence in two different list orders
  - R-cgpa: (static) no engine dataclass field has a forbidden name
  - R-digest: changing only display_name or cgpa produces identical inputs_digest (structural test)
  - R-roundtrip: parsing canonical JSON of EngineInput and re-serializing produces byte-identical JSON

#### Verification
- [~] `pytest tests/engine/` passes all unit tests
- [~] `pytest tests/engine/test_properties.py` passes all property-based tests (hypothesis default settings)
- [~] `coverage run -m pytest tests/engine/ && coverage report --fail-under=95` exits 0 (≥95% line coverage on `engine/`)
- [~] `run_engine` with identical inputs run twice in different evidence orders produces byte-identical output
- [~] `run_engine` with a skill with `ceiling=2` never returns `capability='proficient'` for that skill regardless of A and C values

---

### Task 18: E5 – Assessment Modules Frontend

**Type**: required
**Depends on**: Task 17
**Description**: Build the full assessment frontend: module list, attempt session UI (item display per kind, response saving with debounce), submission with confirmation, and results review panel showing explanations and per-item correctness.

#### Subtasks
- [~] 18.1 Create `apps/desktop/src/features/assessments/ModuleList.tsx`: fetch `GET /api/v1/assessment-modules`; display each module with dimension, skill count, and a "Start" or "Resume" button based on attempt status
- [~] 18.2 Create `apps/desktop/src/features/assessments/AttemptSession.tsx`: load attempt via `GET /api/v1/attempts/{id}`; render items one at a time or as a scrollable list; manage per-item response state; auto-save responses via `PUT /api/v1/attempts/{id}/responses/{item_id}` on change; show "Submit" button
- [~] 18.3 Create `apps/desktop/src/features/assessments/ItemRenderer.tsx`: render item by kind — single (radio group), multi (checkbox group), exact (text input); validate client-side that multi has at least one selection before saving
- [~] 18.4 Implement submit flow: show confirmation dialog; call `POST /api/v1/attempts/{id}/submit`; on success navigate to `ResultsPanel`; handle 409 cooldown response by showing cooldown end time
- [~] 18.5 Create `apps/desktop/src/features/assessments/ResultsPanel.tsx`: display per-skill results (level_reached, l1_correct/total, l2_correct/total); show per-item correctness and explanations; display `repeated_items` notice if applicable
- [~] 18.6 Handle 409 from `POST /api/v1/assessment-modules/{key}/attempts` (existing in-progress): load and resume the existing attempt seamlessly

#### Verification
- [~] `tsc --noEmit` passes on all assessment frontend files
- [~] Module list shows "Resume" for a module with an in-progress attempt
- [~] Submitting an attempt navigates to the results panel showing per-skill level_reached
- [~] The results panel shows explanations for each item
- [~] A `repeated_items = true` attempt shows the repeated-items notice

---

### Task 19: E6 – Project Evidence Frontend

**Type**: required
**Depends on**: Task 17
**Description**: Build the project submission form, criteria checklist UI with pointer path inputs, and the evaluation results display (with heuristic labelling and ownership warning).

#### Subtasks
- [~] 19.1 Create `apps/desktop/src/features/projects/SubmissionForm.tsx`: title input; repo URL input with client-side format validation (`https://github.com/<owner>/<repo>`); display connected GitHub username alongside a note about owner verification
- [~] 19.2 Create `apps/desktop/src/features/projects/CriteriaChecklist.tsx`: list all PRJ-* criteria loaded from the rubric (or hardcoded from spec); allow user to toggle which criteria to claim; show pointer path input for heuristic (H) criteria; validate pointer paths client-side (no leading `../`)
- [~] 19.3 Implement form submission: call `POST /api/v1/projects` with repo URL and claims; on success show pinned SHA and `owner_verified` status; if `owner_verified = false`, show warning that evaluation will mark all criteria as `unverifiable_ownership`
- [~] 19.4 Create `apps/desktop/src/features/projects/EvaluationResults.tsx`: trigger `POST /api/v1/projects/{id}/evaluate`; display per-criterion outcome (verified/failed/unverifiable_ownership/unverifiable_error); label H-method criteria with "heuristic: checks file shape, not code quality"; show counts and matched line numbers from `detail`
- [~] 19.5 Create `apps/desktop/src/features/projects/ProjectList.tsx`: fetch `GET /api/v1/projects`; list submissions with status and evaluated_at

#### Verification
- [~] `tsc --noEmit` passes
- [~] Submitting a non-GitHub URL shows a client-side validation error before any API call
- [~] `owner_verified = false` shows the ownership warning prominently
- [~] Heuristic criteria results are labelled with the "heuristic: checks file shape, not code quality" text
- [~] Verified criteria are distinguishable from failed ones in the UI

---

### Task 20: E8 – Snapshots

**Type**: required
**Depends on**: Task 18, Task 19
**Description**: Implement snapshot creation (inputs_digest deduplication, engine invocation, immutable storage), retrieval, skill detail endpoint, snapshot comparison, and the report view frontend.

#### Subtasks
- [~] 20.1 Create `backend/src/nexgauge/snapshots/router.py`: `POST /api/v1/snapshots`, `GET /api/v1/snapshots`, `GET /api/v1/snapshots/{id}`, `GET /api/v1/snapshots/{id}/skills/{skill_key}`, `GET /api/v1/snapshots/compare`
- [~] 20.2 Implement `POST /api/v1/snapshots`: return 409 `direction_required` if no direction_key on profile; gather evidence, attempt results, declarations, signal observations, and direction targets into `EngineInput`; compute `inputs_digest = SHA-256(UTF-8(json.dumps(inputs, sort_keys=True, separators=(',',':', ))))` where inputs is the canonical serialization; check if latest snapshot for user has same digest + same content versions + same engine version → return existing with 200; otherwise call `run_engine`; persist snapshot header, `snapshot_skill_results`, `snapshot_evidence_refs`, `recommendations` in one atomic transaction; return 201; roll back and return error on any write failure
- [~] 20.3 Implement rendered explanation: for each skill result, look up the explanation template for the fired rule_ids and render with the skill's label, level, and evidence dates; store rendered explanation in `snapshot_skill_results.explanation`
- [~] 20.4 Implement `GET /api/v1/snapshots/{id}/skills/{skill_key}`: return rendered explanation text, rule_ids, and evidence references; 404 if snapshot or skill_key not found
- [~] 20.5 Implement `GET /api/v1/snapshots/compare?from=&to=`: verify both IDs owned by user and from precedes to chronologically (404/422 otherwise); run Engine comparison logic: `improved` requires established level increase + new strong evidence item not in `from` + `repeated_items=false` + matching versions; `regressed` for decreased level; `new_evidence` for signal-only change; `not_comparable` for version mismatch or skill in one snapshot only; include completed recommendations between the two dates split by `marked_done`/`auto_verified`
- [~] 20.6 Add `verify_snapshot.py` script: given a snapshot ID, re-run the canonical serialization and assert byte-identical `inputs_digest`
- [~] 20.7 Write integration tests: same-digest inputs return existing snapshot with HTTP 200 and no new rows; differing inputs write new snapshot; transaction failure rolls back all writes; `direction_required` 409; skill detail 404 for missing snapshot; skill detail 404 for missing skill_key; `cgpa`/`display_name` changes do not change digest
- [~] 20.8 Create `apps/desktop/src/features/snapshots/ReportView.tsx`: for each skill show Capability badge, evidence_status, confidence, target level, gap status ("Not assessed yet" for unknown), ceiling note; never show numeric score, percentage, or composite metric
- [~] 20.9 Create `apps/desktop/src/features/snapshots/SkillDetailPanel.tsx`: rendered explanation text, rule_ids list, evidence references; show calibration note if present; show declaration alongside demonstrated state with "claim not demonstration" copy
- [~] 20.10 Create `apps/desktop/src/features/snapshots/LimitationsDisclosure.tsx`: display on snapshot header — assessments are unproctored; reference profiles not derived from hiring data; signals show artifact presence, not authorship quality
- [~] 20.11 Create `apps/desktop/src/features/history/CompareView.tsx`: fetch comparison; show per-skill diff labels; show completed recommendations split by marked_done/auto_verified; never show `not_comparable` skills as improved or regressed

#### Verification
- [~] `POST /api/v1/snapshots` with no direction set returns 409 with code `direction_required`
- [~] Calling `POST /api/v1/snapshots` twice with no evidence change returns the same snapshot ID and HTTP 200 on the second call
- [~] `GET /api/v1/snapshots/{id}/skills/nonexistent` returns 404
- [~] Updating only `cgpa` on the profile then calling `POST /api/v1/snapshots` returns the same existing snapshot (digest unchanged)
- [~] `python verify_snapshot.py <id>` exits 0 for a correctly stored snapshot
- [~] Report view never renders a number labeled "score" or "percentage"
- [ ] All integration tests pass

---

### Task 21: E9 – Recommendations

**Type**: required
**Depends on**: Task 20
**Description**: Implement recommendation listing endpoints, progress tracking (append-only events, state machine validation), and auto-verification. Build the recommendation list and progress tracker frontend.

#### Subtasks
- [~] 21.1 Create `backend/src/nexgauge/recommendations/router.py`: `GET /api/v1/recommendations` (paginated, filter by `snapshot_id` and `active`), `GET /api/v1/recommendations/{id}`
- [~] 21.2 Create `backend/src/nexgauge/progress/router.py`: `POST /api/v1/recommendations/{id}/progress` — validate state machine transitions (started from open; marked_done from started; dismissed from open or started; reopened from dismissed); reject `auto_verified` from clients; write append-only `recommendation_progress` row
- [~] 21.3 Implement auto-verification in snapshot creation (`POST /api/v1/snapshots`): after storing the new snapshot, evaluate every open/started/marked_done recommendation's `completion_rule` against the new snapshot's evidence; write `auto_verified` progress event where the rule is satisfied by evidence not present at the recommendation's generation time
- [~] 21.4 Write integration tests: at most 5 `active=true` per snapshot; forbidden words absent from text; valid state transitions accepted; invalid transitions return 422; `auto_verified` from client returns 422; auto-verification fires when completion rule is satisfied by new evidence
- [~] 21.5 Create `apps/desktop/src/features/recommendations/RecommendationList.tsx`: show active recommendations with priority, skill, action text, expected outcome; show backlog count
- [~] 21.6 Create `apps/desktop/src/features/recommendations/ProgressTracker.tsx`: buttons for started/marked_done/dismissed/reopened; show current state; disable invalid transitions
- [~] 21.7 Create `apps/desktop/src/features/recommendations/ProgressEventLog.tsx`: list progress events; display `auto_verified` events distinctly with "Evidence confirms this." text; display `marked_done` as self-reported (does not change capability state)

#### Verification
- [~] A newly created snapshot has at most 5 recommendations with `active=true`
- [~] `POST /api/v1/recommendations/{id}/progress` with `event="auto_verified"` from a client returns 422
- [~] `POST /api/v1/recommendations/{id}/progress` with `event="marked_done"` from open state returns 422 (must go through started first)
- [~] After auto-verification, the progress event appears with `event='auto_verified'` and the frontend renders "Evidence confirms this."
- [~] `recommendation_progress` rows cannot be updated or deleted via SQL (trigger fires)
- [ ] Integration tests pass

---

### Task 22: E10 – Report & Dashboard Frontend

**Type**: required
**Depends on**: Task 20
**Description**: Build the main dashboard (skill grid with capability states, gap indicators, evidence badges) and the evidence explorer. Wire up the full snapshot-driven data flow from the backend.

#### Subtasks
- [~] 22.1 Create `apps/desktop/src/features/dashboard/SkillGrid.tsx`: display all 12 skills grouped by dimension; for each skill show `CapabilityBadge`, gap indicator, and evidence badge; clicking a skill opens `SkillDetailPanel`
- [~] 22.2 Create `apps/desktop/src/features/dashboard/CapabilityBadge.tsx`: render the capability level as a labeled badge (not_assessed / declared_only / indicated / foundational / working / proficient) with accessible color coding; never show a numeric score
- [~] 22.3 Create `apps/desktop/src/features/dashboard/GapBar.tsx`: visual gap indicator showing current level vs. target level; label `unknown` gaps as "Not assessed yet"; only render for skills with an established capability and a known gap
- [~] 22.4 Create `apps/desktop/src/features/dashboard/DirectionSelector.tsx`: allow changing direction_key post-onboarding via `PUT /api/v1/me`; re-trigger snapshot generation on change
- [~] 22.5 Create `apps/desktop/src/features/evidence/EvidenceExplorer.tsx`: fetch `GET /api/v1/evidence` with filters (skill_key, strength_class, evaluation_status, include_superseded); paginate using cursor parameter
- [~] 22.6 Create `apps/desktop/src/features/evidence/EvidenceCard.tsx`: show each evidence item with `StrengthBadge` (declared / observed_signal / assessed / evaluated_artifact with one-line description on hover/focus); show `fresh_until` for assessed/evaluated_artifact items; show "stale since" for items past freshness window
- [~] 22.7 Create `apps/desktop/src/features/evidence/ProvenanceLink.tsx`: link each evidence item to its producing sync run, attempt, or project submission
- [~] 22.8 Ensure the dashboard triggers `POST /api/v1/snapshots` on load (with deduplication, so it's cheap); displays the latest snapshot; shows limitations disclosure

#### Verification
- [~] `tsc --noEmit` passes on all dashboard and evidence files
- [~] Dashboard renders all 12 skills with correct capability badges based on the latest snapshot
- [~] Skills with `gap_status='unknown'` show "Not assessed yet" and no gap size
- [~] Evidence explorer filters by strength_class and returns correct items
- [~] Hovering/focusing a strength badge shows the one-line class description
- [~] No numeric score, percentage, or composite metric appears anywhere on the dashboard

---

### Task 23: E11 – Data Export & Account Deletion

**Type**: required
**Depends on**: Task 21, Task 22
**Description**: Implement the data export endpoint, account deletion (single-transaction cascade with per-module hooks), and the privacy UI. Implement the hook registry pattern so each module registers its own delete/export hook.

#### Subtasks
- [~] 23.1 Create `backend/src/nexgauge/privacy/hooks.py`: `HookRegistry` allowing modules to register `export_user_data(user_id, session) -> dict` and `delete_user_data(user_id, session)` hooks by module name, without importing each module's internal models
- [~] 23.2 Register hooks from each module that owns user data: `evidence`, `assessments`, `projects`, `snapshots`, `recommendations`, `progress`, `integrations`, `profiles`
- [~] 23.3 Implement `GET /api/v1/me/export`: call every registered `export_user_data` hook; merge results keyed by table name; exclude assessment answer keys; apply rate limiting (429 on excess); return JSON
- [~] 23.4 Implement `DELETE /api/v1/me`: validate body `{"confirm":"DELETE"}` exactly (422 otherwise); execute all deletions in one transaction with `SET LOCAL nexgauge.allow_user_delete = 'on'`; call every `delete_user_data` hook; delete `users` row (cascade); write `audit_events` row containing no personal data (no email, no username, no CGPA); return 204
- [~] 23.5 Write integration tests: export returns all user-owned rows; answer keys excluded; deletion is in one transaction; audit event written with no personal data; re-using deleted user's token provisions a fresh empty user; `audit_events` rows cannot be updated or deleted; `DELETE /api/v1/me` without exact confirm string returns 422
- [~] 23.6 Create `apps/desktop/src/features/privacy/ExportButton.tsx`: call `GET /api/v1/me/export`; trigger browser download of the JSON file; handle 429 with a "try again in X seconds" message
- [~] 23.7 Create `apps/desktop/src/features/privacy/DeleteAccountFlow.tsx`: multi-step confirmation (type "DELETE" to confirm); call `DELETE /api/v1/me`; on success clear keychain and return to signed-out state

#### Verification
- [~] `GET /api/v1/me/export` response contains no `answer_key` fields (grep the JSON)
- [~] `DELETE /api/v1/me` with body `{"confirm":"delete"}` (lowercase) returns 422
- [~] After deletion, the user's `users` row and all child rows are gone
- [~] Audit event row has no email, username, or CGPA fields
- [~] Re-authenticating after deletion creates a new empty user (no access to prior data)
- [~] Attempting `DELETE FROM audit_events` via SQL raises a trigger exception
- [ ] All integration tests pass

---

### Task 24: E12 – Admin API & Observability

**Type**: required
**Depends on**: Task 23
**Description**: Implement the operator-only admin API (content versions, user status listing), evidence explorer backend (keyset pagination), and finalize structured logging and health endpoint.

#### Subtasks
- [~] 24.1 Create `backend/app/routers/admin.py`: `GET /admin/content` (list content versions); `POST /admin/content/sync` (trigger `Content_Sync`); `GET /admin/users` (paginated list of user IDs and statuses — no email); protect all admin routes with an `admin_token` check (Bearer token from env, not a user JWT)
- [~] 24.2 Implement `GET /api/v1/evidence`: keyset pagination on `(created_at, id)`; filters for `skill_key`, `strength_class`, `evaluation_status`, `include_superseded` (default false); return `{items, next_cursor}`; stable ordering when `created_at` values are equal (secondary sort by `id`)
- [~] 24.3 Implement `GET /api/v1/evidence/{id}`: return evidence item with provenance fields (`origin_id`, `sync_run_id`, attempt/project reference), linked skill keys, and supersession chain; 404 if not owned by user
- [~] 24.4 Verify structured logging emits all required fields (`timestamp`, `level`, `request_id`, `user_id` UUID only, `route`, `http_status`, `duration`) and never emits Authorization headers, token strings, email addresses, or GitHub usernames; write a log-output test using caplog/captured log records
- [~] 24.5 Add `request_id` to all log entries via `structlog` context variable set in `RequestIDMiddleware`
- [~] 24.6 Write integration tests: evidence pagination is stable across pages with equal `created_at` values; non-owned evidence item returns 404; admin routes reject non-admin tokens

#### Verification
- [~] `GET /api/v1/evidence?cursor=<cursor>` returns the next page starting from the correct item
- [~] Two calls with the same cursor return the same page (stable pagination)
- [~] `GET /api/v1/evidence/{id}` for another user's evidence returns 404
- [~] Log output for a request contains `request_id` and `user_id` (UUID) but no email
- [~] `GET /admin/users` with a non-admin token returns 401
- [ ] All integration tests pass

---

### Task 25: TypeScript Type Generation & API Client

**Type**: required
**Depends on**: Task 23
**Description**: Wire up the full TypeScript type generation pipeline (`export_openapi.py` → `openapi.json` → `openapi-typescript` → `schema.d.ts`), implement the typed fetch wrapper with `AbortController` timeout and cold-start UX, and implement the `ApiError` type with problem+json parsing.

#### Subtasks
- [~] 25.1 Create `backend/scripts/export_openapi.py`: import the FastAPI app; call `app.openapi()`; write `backend/openapi.json` with deterministic field ordering (all dicts sorted by key, using `json.dumps(schema, sort_keys=True, indent=2)`)
- [~] 25.2 Add `gen:api` script to `apps/desktop/package.json`: `openapi-typescript backend/openapi.json -o apps/desktop/src/api/schema.d.ts`
- [~] 25.3 Create `apps/desktop/src/api/client.ts`: typed fetch wrapper using the generated `schema.d.ts` types; apply `AbortController` with a configurable timeout; emit a "slow request" signal (without failing) after 8 seconds to trigger cold-start UI state; never retry 4xx responses
- [~] 25.4 Create `apps/desktop/src/api/errors.ts`: `ApiError` class with fields `status`, `code`, `message`, `requestId`, `fieldErrors`; parse from `application/problem+json` response bodies
- [~] 25.5 Create `apps/desktop/src/ui/SlowRequestIndicator.tsx`: shown when the "slow request" signal fires; displays elapsed time and a cancel or retry action; disappears when the response arrives
- [~] 25.6 Verify `gen:api` idempotence: run twice on the same schema and assert byte-identical output
- [~] 25.7 Confirm no hand-written TypeScript type definitions duplicate the OpenAPI schema (grep `apps/desktop/src` for type definitions that mirror backend models)
- [~] 25.8 Write unit tests for `ApiError` parsing: valid problem+json with `errors[]` → `fieldErrors` populated; missing `code` → default code; non-JSON body → generic error

#### Verification
- [~] `python backend/scripts/export_openapi.py` produces `backend/openapi.json` with deterministic output
- [~] `npm run gen:api` produces `apps/desktop/src/api/schema.d.ts` with no errors
- [~] Running `gen:api` twice produces byte-identical `schema.d.ts`
- [~] `tsc --noEmit` passes after type generation
- [~] A request that takes >8 seconds triggers the `SlowRequestIndicator` (verify with a mocked slow handler in tests)
- [~] A 4xx response is never retried (assert the fetch wrapper makes exactly one call for 4xx responses)

---

### Task 26: CI Pipeline & Docker

**Type**: required
**Depends on**: Task 24, Task 25
**Description**: Finalise the GitHub Actions CI workflows for backend (lint, mypy, pytest, coverage ≥95% for engine/), frontend (tsc, eslint, token-storage grep check), and security (pip-audit, npm audit). Build the multi-stage production Dockerfile and `docker-compose.yml` for local dev. Document the ₹0/month free-tier verification.

#### Subtasks
- [~] 26.1 Create `.github/workflows/backend.yml`: jobs — `lint` (ruff check), `typecheck` (mypy), `import-lint` (lint-imports), `test` (pytest with real PostgreSQL service container; `--cov=engine --cov-fail-under=95`), `content-validate` (`python -m nexgauge.content validate`), `openapi-sync` (`export_openapi.py` + `gen:api` + `git diff --exit-code`)
- [~] 26.2 Create `.github/workflows/desktop.yml`: jobs — `typecheck` (`tsc --noEmit`), `lint` (eslint), `token-storage-check` (grep for localStorage/sessionStorage/IndexedDB/document.cookie outside test files; exit non-zero on match), `gen-api-idempotence` (run `gen:api` twice, assert no diff)
- [~] 26.3 Create `.github/workflows/security.yml` (or add to backend.yml): `pip-audit` and `npm audit`; fail on high-severity advisories
- [~] 26.4 Create `deploy/Dockerfile`: multi-stage build (builder stage installs all deps from lockfile; final stage copies only production deps and app code; run as non-root user; no dev tools, test files, or `.env` files; deterministic from lockfile)
- [~] 26.5 Create `deploy/docker-compose.yml`: `db` service (PostgreSQL 16 with healthcheck); `api` service (depends on db healthy; runs `release.sh` before `uvicorn`; mounts `.env` file); `docker compose up` from a clean clone brings up a fully functional local backend
- [~] 26.6 Verify Dockerfile runs as non-root: `docker inspect <image> --format '{{.Config.User}}'` returns a non-root user
- [~] 26.7 Verify no `.env` file or secret value is embedded in the Docker image: `docker history <image>` and `docker run <image> env` show no secret values
- [~] 26.8 Verify backend `APP_ENV=production` with `CORS_ORIGINS=*` causes the container to exit at startup with a logged error
- [~] 26.9 Create `docs/ops/free-tier-verification.md`: for each service (Render free tier, Neon PostgreSQL free tier), record: official pricing page URL, date read, paraphrased limits (≤30 words), whether a card is required, auto-upgrade risk, cold-start behavior, storage quotas; explicitly confirm ₹0/month under normal usage
- [~] 26.10 Confirm the CI `openapi-sync` job fails if `backend/openapi.json` is out of date with the current FastAPI routes (test by temporarily adding a route and not regenerating the schema)

#### Verification
- [~] `docker compose up` from a clean clone starts both services; `GET /health/ready` returns 200
- [~] `docker compose up` is idempotent: running it twice does not create duplicate rows
- [~] All backend CI jobs pass on the main branch
- [~] All desktop CI jobs pass on the main branch
- [~] `pip-audit` and `npm audit` exit 0 (no high-severity advisories)
- [~] The Docker image runs as a non-root user (confirmed with `docker inspect`)
- [~] `docs/ops/free-tier-verification.md` exists and documents all required fields for each service
