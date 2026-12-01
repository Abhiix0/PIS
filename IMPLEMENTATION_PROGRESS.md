# NexGauge implementation progress

## Phase 01 — Audit and stabilization

**Status: COMPLETE. Phase 02 readiness: READY.** The previously blocked clean
database, integration, container, health, frontend worker, and secret-scan checks
have now been executed. No Phase 02 features were implemented.

### Baseline and implementation status

The repository has two product trees. NexGauge 2 is `backend/` plus
`apps/desktop/`; legacy PIS code remains at the root. The NexGauge API currently
mounts liveness and readiness routes only. The first migration creates users,
profiles, and audit events. The desktop has session handling and product screens,
but its product API routes are not yet implemented in the NexGauge backend.

The root compose and ML pipeline remain legacy. NexGauge development uses
`deploy/docker-compose.yml`; it starts PostgreSQL, applies Alembic migrations,
and starts the backend without ML training or synthetic-data generation.

### Fixes completed

- Corrected the backend Docker build order, compose readiness probe, and local
  migration startup path.
- Fixed Pydantic Settings handling of comma-separated `CORS_ORIGINS`; added an
  environment-source regression test.
- Fixed an infinite loop in `RedactingFilter` for overlapping/repeated header
  names; added regression coverage.
- Fixed database test transaction recovery by containing the expected rejected
  DELETE in a savepoint.
- Configured Vitest to use a single thread. The prior default fork pool launched
  11 workers whose startup timed out on this Windows environment.
- Kept the verification PostgreSQL volume isolated from all existing Docker
  projects and volumes. No database was reset or removed.

### MVP readiness

These ratings refer to NexGauge 2, not legacy PIS.

| Capability | Status | Evidence |
|---|---|---|
| Authentication and authorization | PARTIAL | Desktop session flow exists; the backend mounts no auth or protected routes. |
| Student profiles and onboarding | PARTIAL | Profile schema exists; no profile API route is mounted. |
| Career direction selection | PARTIAL | Profile field and taxonomy data exist; no selection API is mounted. |
| GitHub integration | PARTIAL | Desktop UI exists; no NexGauge integration route is mounted. |
| Skill assessments | BROKEN | Desktop calls an absent assessment route; no question-bank runtime exists. |
| Project evidence | MISSING | No project submission or verification implementation exists. |
| Evidence provenance | PARTIAL | Documented, but no evidence model or ingestion endpoint exists. |
| Assessment engine | MISSING | No engine implementation; only health routes are mounted. |
| Skill gap analysis | MISSING | No engine, endpoint, or skill-result persistence exists. |
| Recommendations | MISSING | UI exists; backend logic and route do not. |
| Progress tracking | MISSING | No backend model or endpoint exists. |
| Historical assessments | PARTIAL | UI exists; backend snapshot model and route do not. |
| Desktop workflows | PARTIAL | Screens and builds work; product APIs are absent. |
| Privacy and account management | PARTIAL | User/audit schema and UI exist; backend privacy endpoints do not. |

### Verification results

| Check | Result | Evidence |
|---|---|---|
| Docker engine | PASS | `docker info` reached Docker Desktop Linux engine. |
| NexGauge PostgreSQL | PASS | PostgreSQL 16 healthy under isolated Compose project `nexgauge-phase01-verify`; its fresh volume remains running. |
| Clean Alembic migration | PASS | Applied to fresh `nexgauge_migration_verify`; revision `93bebfed8a6e (head)`, tables `users`, `profiles`, `audit_events`, `alembic_version`, audit immutability trigger present. |
| Backend unit + DB integration tests | PASS | Full `pytest -vv`: 25 passed against separate fresh `nexgauge_test_phase01`. |
| Backend Ruff, mypy, import boundaries | PASS | Ruff check/format clean; mypy clean across 29 source files; 3 import contracts kept. |
| Backend Docker image | PASS | Built `nexgauge-phase01-verify-api` from `backend/Dockerfile`; container started and applied migration. |
| `/health` and `/health/ready` | PASS | Both returned HTTP 200 from inside the running container; compose health status is healthy. |
| Frontend tests | PASS | Plain `npm test`: 11 files, 111 tests passed with the configured single-thread pool. |
| Frontend typecheck and build | PASS | `npm run typecheck`; `npm run build` (61 modules). |
| Gitleaks Git history scan | PASS | 114 commits scanned; no leaks. |
| Gitleaks tracked working diff | PASS | One diff scanned; no leaks. |
| Gitleaks whole-worktree scan | CLASSIFIED | Eight matches were only in ignored local `.env` files, generated caches/build artifacts, and installed dependencies. No tracked exposure. A GitHub-token-shaped value remains in the ignored local root `.env`; its value was redacted, it was not changed, and it is not present in Git history or tracked diffs. |
| Preserved local changes | REVIEWED | Existing local configuration was left untouched. Changes relevant to the NexGauge foundation were tested; unrelated legacy configuration was not repaired or committed. |

The Gitleaks binary installed on Windows could not execute, so Gitleaks 8.24.2
was run in a temporary Docker container. The full-worktree matches were
classified; history and tracked-diff scans were clean.

### Remaining issues

- Product API routes and end-to-end MVP workflows remain future implementation
  work, as shown in the readiness matrix. They do not block Phase 02 foundation
  work.
- The ignored local `.env` still contains a GitHub-token-shaped value. It is not
  tracked or exposed in Git; it was preserved as user-local configuration.
- Pytest emitted a Starlette/httpx deprecation warning and a cache-directory
  access warning in the managed Windows environment; all tests passed.
- Compose uses development-only credentials and must remain local.

Phase 02 may begin. Phase 01 verification is complete; no Phase 02 work was
started here.
