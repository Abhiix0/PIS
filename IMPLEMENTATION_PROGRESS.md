# NexGauge implementation progress

Phase status is based on repository source and checks run in the current
workspace. A capability is not considered implemented because it appears in a
plan or desktop screen.

## Phase 01 — Audit and stabilization

**Status: BLOCKED.** Source fixes and all available non-database checks are
complete. Clean database migrations and database-backed tests remain blocked by
the unavailable Docker engine. Phase 02 must wait for those checks.

### Baseline findings

- The repository contains two products. `backend/` plus `apps/desktop/` are the
  NexGauge 2 foundation. Legacy PIS code remains at the root (`app/`, `services/`,
  `ingest/`, `ml/`, `sql/`, and root Docker files).
- The NexGauge API currently exposes only `GET /health` and `GET /health/ready`
  from `backend/src/nexgauge/app/health.py`, mounted by
  `backend/src/nexgauge/app/main.py`. Its initial Alembic migration creates
  users, profiles, and audit events. Domain package directories and desktop
  screens do not imply working endpoints.
- The desktop is Tauri 2 + React 19 + TypeScript + Vite. It has auth/session
  handling and calls `/api/v1` routes, but those product routes are not present
  in the NexGauge backend. Several screens cannot complete against this backend.
- The root compose/entrypoint is the old PIS path; it applies legacy SQL and can
  run feature generation and ML training. `deploy/docker-compose.yml` is the
  NexGauge local stack and has no training/data generation step. AWS Terraform
  is not required for development.
- `MVP_PLAN.md` and `docs/domain/` describe target requirements, not current
  capabilities. The previous progress log described a pre-code bootstrap as
  current product status. The previous root `Makefile` selected the legacy
  Docker and ML commands by default.
- Extensive uncommitted work was present before this audit across auth,
  configuration, health, desktop CSP, workflows, tests, and planning. Existing
  changes were preserved.

### Fixes and cleanup

- Rewrote `README.md` around the actual NexGauge tree and marked the legacy stack
  as reference-only, including its synthetic-data/training startup path.
- Replaced root `Makefile` commands with NexGauge compose, migration, backend,
  frontend, and Tauri targets. The default development path no longer starts the
  legacy ML pipeline.
- Added `backend/.env.example`, fixed Alembic URL fallback and warning settings,
  registered the integration test marker, corrected import-layer ordering,
  typed the session factory, and fixed backend Ruff findings.
- Fixed the backend image build order so package source is present before wheel
  installation. Local compose now applies migrations after PostgreSQL is healthy
  and probes readiness with Python's standard library (the slim image has no
  `curl`).
- Added backend lint/type/import and PostgreSQL test jobs to
  `.github/workflows/ci.yml`.
- Formatted three desktop CSS files that failed the configured Prettier check.
- Confirmed `.env` is ignored and untracked; root `.env.example` is tracked.
  Gitleaks exists locally but Windows denied executing it, so a full secret scan
  was not completed. `git diff --check` passed before the final review.
- No product code, experiments, datasets, or dependencies were deleted: the two
  implementations overlap and are useful historical/research source. The
  experimental ML and synthetic-data path is excluded from NexGauge README,
  Makefile, and deployment compose instructions.

### MVP readiness

These ratings describe NexGauge 2 (`backend/` and `apps/desktop/`), not the
historical PIS product. Evidence is from source inspection.

| Capability | Status | Evidence |
|---|---|---|
| Authentication and authorization | PARTIAL | Desktop OIDC/session flow exists in `apps/desktop/src/auth/`; backend `main.py` mounts no auth or protected router. |
| Student profiles and onboarding | PARTIAL | `backend/src/nexgauge/profiles/models.py` defines a profile table; no profile endpoint is mounted. Desktop `Dashboard.tsx` calls the absent `/api/v1/me` contract. |
| Career direction selection | PARTIAL | `Profile.direction_key` and `content/taxonomy/1.0/directions.yaml` exist; no directions endpoint or persisted-selection workflow is mounted. |
| GitHub integration | PARTIAL | Desktop `Integrations.tsx` and legacy provider code exist; no NexGauge integration routes are mounted. |
| Skill assessments | BROKEN | Desktop calls `/api/v1/assessments`; no such endpoint or question-bank runtime exists in the NexGauge backend. |
| Project evidence | MISSING | No project submission/verification route or implementation exists in `backend/src/nexgauge/`. |
| Evidence provenance | PARTIAL | Provenance is specified in `docs/data/provenance.md` and `MVP_PLAN.md`; there is no NexGauge evidence model or ingestion endpoint. |
| Assessment engine | MISSING | `backend/src/nexgauge/engine/` has no engine implementation; only health routes are mounted. |
| Skill gap analysis | MISSING | No engine, gap endpoint, or skill-result persistence exists. |
| Recommendations | MISSING | Desktop plan screen exists; backend has no recommendation endpoint or engine. |
| Progress tracking | MISSING | No backend action/progress model or endpoint exists. |
| Historical assessments | PARTIAL | Desktop `History.tsx` and database planning exist; backend has no assessment snapshot model or route. |
| Desktop workflows | PARTIAL | Screens, session handling, API client, production build, and Rust shell exist; workflow APIs are absent from the NexGauge backend. |
| Privacy and account management | PARTIAL | User model, audit table, and privacy UI/API calls exist; backend has no account/export/delete endpoints. |

### Verification results

| Check | Result | Details |
|---|---|---|
| Backend unit tests | PASS | `tests/core` and `tests/test_import_linter.py`: 17 passed. |
| Full backend pytest | BLOCKED | 17 unit tests passed; six PostgreSQL integration tests timed out connecting to `127.0.0.1:5434`. Docker cannot connect to `npipe:////./pipe/docker_engine`. |
| Backend Ruff | PASS | `ruff check src tests`; `ruff format --check src tests`. Initial lint findings were fixed. |
| Backend mypy | PASS | `mypy src`: no issues in 29 source files. |
| Import boundary check | PASS | `lint-imports`: 3 contracts kept, 0 broken. Initial layer order was corrected. |
| Migration SQL generation | PASS | `alembic upgrade head --sql` generated PostgreSQL DDL. It does not verify execution against PostgreSQL. |
| Clean PostgreSQL migration | BLOCKED | No PostgreSQL service; integration test connections timed out. |
| Compose configuration | PASS | `docker compose -f deploy/docker-compose.yml config --quiet`; CI and compose YAML also parsed. |
| Docker image build | BLOCKED | Docker daemon is unavailable, so the Dockerfile changes could not be exercised in a build. |
| Backend startup and health | PASS / BLOCKED | Uvicorn started; `GET /health` returned `{"status":"ok"}`. `GET /health/ready` returned 503 because no database is available. |
| Frontend typecheck | PASS | `npm run typecheck`. |
| Frontend tests | PASS | Single-worker Vitest: 11 files, 111 tests passed. Default worker pool failed to start workers (11 errors, 0 tests). |
| Frontend lint | PASS | `npm run lint`. |
| Frontend format | PASS | `npm run format`; three failing CSS files were formatted. |
| Frontend production build | PASS | `npm run build`; 61 modules transformed. |
| Tauri build | PASS | `npm run tauri:build` produced the Windows x64 NSIS installer. |
| Backend-to-frontend workflow smoke | BLOCKED | Backend liveness works, but database readiness and product routes are unavailable, so authenticated UI workflows cannot complete. |
| Legacy root pytest | BLOCKED | Initial collection failed because active Python environment lacks PyJWT. Legacy tests were not installed or rerun. |
| CI YAML parse | PASS | `.github/workflows/ci.yml` parsed with PyYAML. |
| Gitleaks | BLOCKED | Executable launch returned Windows “Access is denied.” No full automated secret scan result is claimed. |
| Diff whitespace check | PASS | `git diff --check` passed before final review; it will be rerun before commit. |

### Remaining blockers and technical debt

- Enable Docker Desktop/PostgreSQL, migrate a clean development database, and
  rerun all backend integration tests.
- Run authenticated desktop workflows against a live API after its product
  routes are implemented.
- Run a supported secret scanner and inspect the commit history for exposed
  credentials.
- No MVP journey is end-to-end working yet; the desktop screens depend on API
  routes that the NexGauge backend does not expose.
- `deploy/docker-compose.yml` uses development-only credentials and must stay
  local. The retained root compose and ML scripts are legacy only.

### Phase 02 prerequisites

**Phase 02 readiness: BLOCKED.** First enable PostgreSQL, prove the migration on
a clean database, and rerun all backend integration tests. Then select the
first end-to-end slice from `MVP_PLAN.md` with matching backend and desktop
contracts. No Phase 02 product work was started in this phase.
