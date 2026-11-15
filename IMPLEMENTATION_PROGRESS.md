# NexGauge 2.0 — Implementation progress

Phase-by-phase status log. Each entry records the phase, what was implemented,
key files, tests/verification actually run with results, and the commit.

## Phase 0 — Repository foundation — COMPLETE

### Prompt 0.1 — Bootstrap layout
- **Status:** done.
- **Implemented:** created directory layout `backend/src/nexgauge`,
  `desktop/`, `e2e/`, `content/{taxonomy,question_bank,rubrics,rules,recommendations,explanations}`,
  `deploy/`, `docs/{adr,domain,legacy-reference,security,ops}`. Backed up the
  colliding legacy root docs (`README.md`, `CLAUDE.md`, `CONTRIBUTING.md`) into
  `docs/legacy-reference/` (preserved, not deleted). Copied the five
  plan-specified legacy reference docs (ADR 0002, ADR 0003, provenance,
  auth-architecture, github-calendar-spike) verbatim with a "historical
  reference; may be inaccurate" header. Wrote honest pre-implementation
  `README.md`, `.editorconfig`, extended `.gitignore`, `docs/legacy-reference/README.md`,
  `docs/progress.md`.
- **Decision:** built in-place in this workspace (the planning docs live here)
  rather than a new sibling repo, per the user's instruction. Legacy code left
  untouched as read-only reference.
- **Verification:** shell check passed — no `readiness_score` /
  `ml_readiness` / `student placement` strings in any new file outside
  `docs/legacy-reference`. Legacy dirs (`app`, `apps`, `services`, `ingest`,
  `sql`, `ml`, `models`, `features`, `experiments`, `dashboard`, `insights`)
  preserved.

### Prompt 0.2 — Conventions, CLAUDE.md, ADRs, CI skeleton
- **Status:** done.
- **Implemented:** `CLAUDE.md` (Standing Preamble verbatim + repo map + commands
  table with UNVERIFIED markers + module dependency rules). `CONTRIBUTING.md`,
  `ENGINEERING_DECISIONS.md` (ADR index + AI collaboration log). ADRs:
  `0000-template.md`, `0001-record-architecture-decisions.md`,
  `0002-rebuild-rather-than-refactor.md`,
  `0003-evidence-classes-and-categorical-capability.md`. `.github/workflows/ci.yml`
  (docs link check via lychee + gitleaks). `.pre-commit-config.yaml`.
- **Verification:** `ci.yml` and `.pre-commit-config.yaml` parse as valid YAML.
  gitleaks installed locally; scan of new files found no secrets.

### Prompt 0.3 — Frozen domain model and content schemas
- **Status:** done.
- **Implemented:** `docs/domain/domain-model.md` (24 tables, relationships,
  invariants including CGPA-exclusion and immutability),
  `docs/domain/engine-spec.md` (R1–R9, confidence, evidence status, G1–G4,
  recommendation types + prioritization, comparison labels — each with worked
  examples that become golden fixtures), `docs/domain/content-schemas.md`
  (Pydantic sketches for taxonomy/bank/rubric/ruleset/recommendations/explanations),
  `docs/domain/api-contract.md` (endpoint table from §25),
  `docs/domain/consistency-review.md` (10 findings, all resolved in favor of
  `MVP_PLAN.md`). `content/taxonomy/1.0/skills.yaml` (12 skills, 4 dimensions)
  and `content/taxonomy/1.0/directions.yaml` (backend, general_software targets
  copied from §15.3, marked "reference profile, unvalidated").
- **Verification:** throwaway script parsed both YAML files and asserted
  12 skills, 4 dimensions (BE/DB/PF/SE), 2 directions, every target references
  an existing skill with level in {1,2} and valid criticality. Result: PASS.
- **Conflicts resolved:** (1) Kiro `tasks.md` said assessed freshness 365d; plan
  §16.3 says 180d → followed plan. (2) Kiro `tasks.md` described a standalone
  root `engine/`; plan §22 puts the pure engine at `backend/src/nexgauge/engine`
  → followed plan. Both recorded in `consistency-review.md`.

### Phase 0 tests/build/lint
- No application code yet (by design). CI skeleton YAML validated. No backend
  or frontend toolchain configured yet — that is Phase 1 and Phase 2.

### Commit
- (pending in this working tree; committed at end of Phase 0.)

## Phase 1 — Backend foundation

### Prompt 1.1 — FastAPI skeleton, errors, logging, module boundaries
- **Status:** done.
- **Implemented:** `backend/pyproject.toml` (hatchling, pip — ADR 0004) with
  ruff (E,F,I,B,UP,S,SIM), mypy (strict on core+engine), pytest, coverage and
  import-linter config. `nexgauge.core.settings` (env-driven; production rejects
  wildcard CORS; auth settings are optional placeholders until 3.1).
  `nexgauge.core.errors` (exception hierarchy + RFC 9457 problem+json handler
  with `code`/`request_id`; unexpected -> `internal_error` with no internals).
  `nexgauge.core.logging` (JSON formatter; contextvars for request_id/user_id;
  `RedactingFilter` strips Authorization/cookie headers). `nexgauge.core.clock`
  (injectable SystemClock/FixedClock). `nexgauge.core.middleware` — **pure ASGI**
  (not BaseHTTPMiddleware) `RequestIDMiddleware`, `BodySizeLimitMiddleware`
  (fixed-length + chunked), `RequestLoggingMiddleware`. `nexgauge.app.main`
  `create_app()` + `/health`; `nexgauge.app.health`.
- **Key decisions:** pip over uv (ADR 0004). Rewrote middleware as pure ASGI
  after BaseHTTPMiddleware caused nondeterministic TestClient/anyio deadlocks.
  Import-linter `forbidden` contract used for engine isolation (the `independence`
  `unwanted_imports` option is invalid in import-linter 2.16).
- **Tests added (17):** problem+json shape for 404/422/500-injected (no internals
  leaked); request-id generated/echoed/well-formed-accepted/malformed-replaced;
  body-size cap rejects large (fixed + chunked) and allows small; Authorization
  not logged; redacting filter + JSON formatter; settings wildcard-CORS
  rejection in production; import-linter passes (in-process CliRunner).
- **Verification (all run):**
  - `python -m pytest -q` -> 17 passed in 0.69s
  - `ruff check .` -> All checks passed
  - `ruff format --check .` -> 31 files unchanged (formatted)
  - `python -m mypy src` -> Success: no issues found in 23 source files
  - `lint-imports` -> 3 contracts kept (module layering, engine isolation,
    privacy/audit depend only on core); negative proof (engine importing core)
    fails as expected, then reverted.
  - `uvicorn nexgauge.app.main:app` -> `/health` returns `{"status":"ok"}`;
    missing route returns 404.
- **Commit:** (pending below.)

## Known issues and deferred work
- The legacy product code remains in the working tree as read-only reference;
  it is not imported by NexGauge 2.0 and must be excluded from new tooling
  (lint/type/test configs in Phase 1+ will scope to `backend/`, `desktop/`,
  `content/`, `engine/`, `e2e/`).
- Owner-gated content (question bank items, recommendation/explanation template
  review) is deferred to its prompts; nothing is marked `reviewed` without the
  owner.
