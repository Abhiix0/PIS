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
| Gitleaks whole-worktree scan | CLASSIFIED | Eight matches were only in ignored local `.env` files, generated caches/build artifacts, and installed dependencies. No tracked exposure. The owner confirmed the GitHub-token-format value in the ignored local root `.env` is invalid or rotated. Its value was never displayed or changed; the file remains untracked. |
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

At the Phase 01 checkpoint, Phase 02 had not yet begun.


## Phase 02 ? Authentication and onboarding

**Status: IMPLEMENTED; automated verification complete. Live identity-provider sign-in remains unverified. Phase 03 readiness: BLOCKED pending provider configuration and a live desktop sign-in smoke test.**

### Implementation

- Added OIDC bearer-token verification (RS256, JWKS signature, issuer, audience, `exp`/`iat`) and idempotent provisioning keyed by issuer plus subject. Authentication failures fail closed; JWKS outages return service unavailable. Logout advances the account session revocation timestamp. The desktop retains the existing Authorization Code + PKCE flow and secure OS keyring persistence, now requiring refresh-token issuance.
- Added protected profile retrieval/update, career-direction list, onboarding completion and logout routes. Authenticated identity determines ownership; request bodies cannot select another user's account. Profile validation covers display name and optional institution, degree/field, graduation year, CGPA, career direction and onboarding state.
- Connected desktop launch to `/api/v1/me`: incomplete accounts enter server-backed onboarding, completed accounts continue to the main shell, and network/validation errors can be retried. Dashboard profile edits use persisted profile data.
- Added migration `b784c27da3f1` (head): issuer/subject unique identity, nullable email for provider compatibility, and optional institution/degree fields. A fresh PostgreSQL database migrated successfully and `alembic check` found no pending schema changes.
- The initial Phase 02 checkpoint used a generic OIDC configuration and had not validated a live provider. Phase 02.1 below selects the Google provider specified by `MVP_PLAN.md` and supersedes those provisional provider settings.

### API routes

| Method | Route | Access |
|---|---|---|
| GET | `/api/v1/directions` | Authenticated |
| GET | `/api/v1/me` | Authenticated |
| PUT | `/api/v1/me/profile` | Authenticated; caller's profile only |
| POST | `/api/v1/me/onboarding/complete` | Authenticated; caller's profile only |
| POST | `/auth/logout` | Authenticated |

### Verification results

| Check | Result | Evidence |
|---|---|---|
| Fresh PostgreSQL migration | PASS | New isolated database; revision `b784c27da3f1 (head)`, expected profile columns and issuer/subject uniqueness present. |
| Backend tests | PASS | `pytest`: 42 passed, including PostgreSQL integration and token/profile ownership cases; 2 environment/deprecation warnings. |
| Backend lint/type/import boundaries | PASS | Ruff check and format, mypy (34 source files), import-linter (3 contracts). |
| Frontend tests | PASS | Vitest: 11 files, 115 tests passed using `pool: threads`, `maxWorkers: 1`, `isolate: false` and explicit per-test cleanup. |
| Frontend lint/types/build | PASS | ESLint, Prettier, `tsc --noEmit`, and Vite production build. |
| Tauri desktop build | PASS | Windows x64 release build and NSIS installer completed. |
| Backend Docker image and startup | PASS | Compose image built; isolated container started against the migrated database. `/health` and `/health/ready` returned HTTP 200; unauthenticated `/api/v1/me` returned 401. |
| Secret scan | PASS | Gitleaks 8.24.2 Docker `protect --staged --redact`: 1 commit/change set scanned, no leaks found. Windows executable remains blocked by access denied. |
| Live provider login | UNVERIFIED | No live desktop login/token from the configured IdP was available. Automated JWT verification uses test signing keys and a mocked JWKS endpoint; this does not prove provider claim compatibility. |

### Remaining issues and prerequisites

- Before treating identity as production-ready or beginning dependent Phase 03 work, provide valid provider configuration and verify one real desktop Authorization Code + PKCE login, token audience/issuer, refresh persistence, return login and logout. No live authentication success is claimed.
- Google token claims and refresh behavior are supported in application code and covered by automated protocol tests; the owner-configured Google OAuth client still requires a real sign-in and refresh verification.
- The older Phase 01 MVP readiness matrix continues to describe the pre-Phase 02 baseline. Later MVP capabilities (assessments, evidence, recommendations, progress, and historical assessments) remain out of scope for this phase.


## Phase 02.1 ? Live authentication

**Status: APPLICATION IMPLEMENTATION COMPLETE; live sign-in BLOCKED pending owner Google OAuth client configuration.** No live login, real-user provisioning, profile flow, token renewal or logout is claimed. Phase 03 readiness remains BLOCKED.

### Provider decision and compatibility

`MVP_PLAN.md` selects direct Google OIDC. The current ignored local environment points at Clerk and its API audience does not match the desktop client ID; those owner-local files were not changed. Google Desktop OAuth supports system-browser Authorization Code + PKCE, a public client with no client secret, random-port `127.0.0.1` loopback callbacks, and offline refresh tokens. Google ID tokens are RS256 JWTs with Google issuer, desktop client ID audience and public JWKS. The API now accepts Google's two documented issuer spellings and canonicalizes both to `https://accounts.google.com` for identity mapping. This requires no paid Google API or service.

### Application changes

- Added Google OIDC endpoints and `openid email` scopes; uses `access_type=offline`, generates and validates a nonce on the authorization-code response, and sends the signed ID token to NexGauge APIs instead of Google's opaque access token. Refresh responses must contain a new ID token.
- Adjusted the Tauri listener to accept Google's loopback-root redirect while retaining `/callback` compatibility.
- Added a Tauri Rust HTTP command for Google token exchange, refresh and revoke. It targets only fixed Google endpoints, refuses client secrets and caps response size, avoiding WebView CORS for OAuth token/revocation requests.
- Added Google issuer and audience compatibility in backend JWT validation, canonical issuer mapping, updated environment examples and owner setup steps in `docs/security/nexgauge-oidc.md`.

### Owner configuration required (do not send IDs or secrets in chat)

1. In Google Cloud Console, complete Google Auth Platform branding/audience setup and create an OAuth client of type **Desktop app**. Use Testing for the first sign-in; add the account as a test user if prompted. Request only `openid email`. No client secret, billing setup, API enablement, JavaScript origin or fixed redirect URI is needed.
2. In `apps/desktop/.env.local`, set `VITE_API_BASE_URL=http://localhost:8000`, `VITE_AUTH_ISSUER=https://accounts.google.com`, and `VITE_AUTH_CLIENT_ID=<Desktop OAuth client ID>`.
3. In repository-root `.env` for Compose, set `AUTH_ISSUER=https://accounts.google.com`, `AUTH_AUDIENCE=<the same Desktop OAuth client ID>`, and `AUTH_JWKS_URL=https://www.googleapis.com/oauth2/v3/certs`. For direct backend execution, set the same `AUTH_*` values in `backend/.env`.
4. Do not copy the Google-generated client secret into any file. Restart the API and desktop app after setting values, then tell me configuration is ready; no private credential is needed in chat.

### Verification

| Check | Result | Evidence |
|---|---|---|
| Backend PostgreSQL tests | PASS | 43 passed on a newly created isolated PostgreSQL database; 2 existing environment/deprecation warnings. |
| Backend Ruff and mypy | PASS | `ruff check src tests`; mypy across 34 source files. |
| Frontend tests | PASS | Vitest 11 files / 116 tests using the committed single-thread worker configuration. |
| Frontend lint, format, typecheck, production build | PASS | ESLint, Prettier, `tsc --noEmit` and Vite build. |
| Rust loopback unit test | PASS | `cargo test`: root redirect, compatibility callback and stray-path cases. |
| Tauri Windows installer build | PASS | `npm run tauri:build` produced the Windows x64 NSIS installer using a non-secret placeholder public client ID. This verifies packaging only, not live sign-in. |
| Gitleaks | PASS | Gitleaks 8.24.2 Docker `protect --staged --redact`: final implementation diff scanned, no leaks found. |
| Live Google sign-in and account workflow | BLOCKED | The local environment has Clerk values and no Google Desktop OAuth client ID/audience pairing. Owner dashboard configuration is required. |

### Remaining blocker

After the owner configures the public Desktop client ID locally, run the real Tauri flow through first login, database provisioning, profile/career onboarding, restart/session restoration, returning-user routing, refresh, logout, protected access and two-account isolation. Until this completes, provider compatibility is established from Google's documentation and application tests only; live authentication is not verified.

## Phase 03 — Skills and evidence collection

**Status: COMPLETE. Phase 04 readiness: READY.** Live Google authentication remains a release blocker; this phase's automated routes use the existing signed-token test harness and did not add a production bypass.

### Implementation

- Added migration `6ad3b940e12f` for owned integration connections, sync runs, provenance-bearing evidence, skill links, project submissions and project-skill links.
- Added authenticated skill catalogue and declaration APIs. Self-reports are stored as `declared`; missing answers are omitted, not converted to a zero.
- Added public GitHub connect/update/disconnect and bounded sync APIs. Collection uses the public API only, paginates repository listings, filters forks, caps at eight owned repositories and 25 seconds, records profile/repository metadata and positive tree signals, and preserves prior observations after failed syncs. Signals indicate artifact presence only, not authorship or proficiency.
- Added a validated, versioned signal-to-skill map at `content/rules/signal-map-1.0.yaml`.
- Added project evidence CRUD. Project claims and associated skills remain user-described and explicitly unverified; updates supersede prior evidence. No submitted URL is fetched.
- Connected desktop integrations to GitHub APIs and added persisted self-assessment and project workflows with loading, empty, validation, success and error states. Removed the unsupported LeetCode card from the active integration UI.
- Updated [the API contract](docs/domain/api-contract.md) to distinguish mounted Phase 03 endpoints from planned endpoints.

### MVP readiness (Phase 03 scope)

| Capability | Status | Evidence |
|---|---|---|
| GitHub public connection and synchronization | WORKING | Authenticated API, repository pagination/tree collection, sync history and live unauthenticated API smoke completed. |
| Skill catalogue and self-assessment | WORKING | Taxonomy-backed API and persistent declared evidence; unanswered skills remain absent. |
| Project evidence collection | WORKING | Owned create/read/update/delete; each claim is `unverified` and represented as declared evidence. |
| Evidence provenance and freshness | WORKING | Source, type, provenance, collected timestamp, 30-day freshness, availability and skill links persisted. |
| Assessment scoring and skill-gap analysis | MISSING | Explicitly excluded from this phase. |
| Recommendations and progress intelligence | MISSING | Explicitly excluded from this phase. |

### Verification

| Check | Result | Evidence |
|---|---|---|
| Fresh PostgreSQL migration | PASS | New isolated `nexgauge_phase03_test`; migrated from empty to `6ad3b940e12f (head)`. `alembic check`: no new operations. |
| Backend tests | PASS | `58 passed`, including PostgreSQL ownership, CRUD, sync failure/deduplication, disconnect/data retention, health/readiness and mocked GitHub pagination/rate-limit/partial cases; one existing Starlette/httpx deprecation warning. |
| Backend lint, format, type and import boundaries | PASS | Ruff check and format; mypy reports 39 source files clean; all 3 import-linter contracts kept. |
| Frontend tests | PASS | Vitest: 12 files, 117 tests passed. |
| Frontend lint, formatting, typecheck and production build | PASS | ESLint, Prettier, `tsc --noEmit`, and Vite production build. |
| Backend Docker image and startup | PASS | Final image built; temporary container started on the development network and `/health/ready` returned HTTP 200 against the migrated PostgreSQL database. |
| Liveness/readiness | PASS | Authenticated-test-harness integration check returned HTTP 200 for `/health` and `/health/ready` with the migrated PostgreSQL database. |
| Live GitHub API | PASS | Unauthenticated `octocat` public API smoke: profile present, six observations, no partial result; no credentials used. |
| Secret scan | PASS | Gitleaks 8.24.2 Docker `protect --staged --redact`: staged Phase 03 diff scanned, no leaks found. |

### Remaining blockers and Phase 04 prerequisites

- Live Google desktop sign-in remains unverified and is still a release blocker; owner configuration listed in Phase 02.1 is required for a real sign-in. Automated identity tests are not live authentication.
- GitHub unauthenticated quota is shared per server IP; syncs stay bounded and can return rate-limit responses. No OAuth or paid provider service is required.
- Phase 04 can proceed using the current verified test harness and declared/observed/project evidence contracts. Keep artifact verification/scoring out of this phase.

## Phase 04 — Career intelligence engine

**Status: COMPLETE. Phase 05 readiness: READY.** This phase implements deterministic, explainable capability and gap findings plus immutable assessment snapshots. Live Google desktop authentication remains a release blocker; automated API checks use the existing signed-token test harness and do not claim live provider sign-in.

### Baseline and implementation

- At the Phase 04 checkpoint, `engine/` and `snapshots/` contained only package initializers. NexGauge 2 had persisted declarations, GitHub observations, project claims, career directions and skill taxonomy, but no structured assessment-attempt or verified-artifact producer. Legacy PIS assessment code measures a different product and was not reused as NexGauge capability logic.
- Added a pure, standard-library engine isolated from database and web modules. It implements rules R1–R9 and G1–G4, categorical capability states, confidence, freshness, conflict handling, calibration notes, target ceilings, stable finding categories, explanations, evidence references and limitations.
- Added typed assessed-result and verified-artifact inputs for the approved rules. The current production data collection path still supplies only declarations, public contextual signals and unverified project claims; these remain `declared_only`, `indicated` or `not_assessed`. Missing evidence stays `unknown`, never a confirmed gap.
- Added `content/rules/ruleset-1.0.yaml` as the source for freshness windows and ruleset version. CGPA is not read into snapshot inputs. Synthetic evidence is filtered before mapping to engine inputs.
- Added migration `d513af40a2c1` for immutable, owner-scoped snapshot headers with canonical input snapshots, digest, ruleset/engine/taxonomy versions, findings and limitations. Generation is transactional and serialized by owner row lock; identical latest inputs return the existing snapshot.
- Connected Overview, Assessment and History to persisted snapshot APIs and added explicit loading, empty, incomplete-profile, error, evidence provenance, freshness and limitation states. Removed the production legacy score/recommendation presentation; recommendations and comparison remain later-phase scope.
- Made the NexGauge Compose database host port configurable with `NEXGAUGE_DB_PORT`; Phase 04 verification used isolated port 5435 because the existing development database already occupied 5434. No existing database or volume was reset.

### API and readiness

| Capability | Status | Evidence |
|---|---|---|
| Deterministic capability and gap rules | WORKING | Pure engine rules R1–R9/G1–G4 and unit coverage; synthetic/user identity data excluded. |
| Assessment generation and persistence | WORKING | Authenticated `POST /api/v1/snapshots`; immutable JSON snapshot, canonical digest, duplicate request reuse. |
| Latest, detail and history retrieval | WORKING | Authenticated `GET /api/v1/snapshots/latest`, `GET /api/v1/snapshots/{id}`, cursor-paginated `GET /api/v1/snapshots`, and per-skill `GET /api/v1/snapshots/{id}/skills/{skill_key}`; ownership is enforced. |
| Skill assessment evidence | PARTIAL | Engine accepts approved assessed-result input; no question-bank/attempt producer currently writes it. Current findings do not invent assessed levels. |
| Verified project-artifact evidence | PARTIAL | Engine accepts deterministic/heuristic attestation input; Phase 03 project claims remain unverified and no verifier currently writes attestations. |
| Desktop intelligence and history | WORKING | Screens call snapshot endpoints and render persisted findings, rule explanations, references and limitations. |
| Recommendations, comparison and progress | MISSING | Explicit later-phase scope; no recommendation or action-tracking logic was added. |

### Verification

| Check | Result | Evidence |
|---|---|---|
| Clean PostgreSQL migration | PASS | New isolated `nexgauge_phase04_test`, migrated from empty to `d513af40a2c1 (head)`. |
| Schema drift | PASS | `alembic check`: no new upgrade operations. |
| Backend tests | PASS | 72 passed against PostgreSQL, including R1–R9/G1–G4, authenticated generation, cross-account isolation, digest idempotency, CGPA independence, synthetic exclusion, pagination and immutable history. One existing Starlette/httpx deprecation warning. |
| Backend lint, format, type and boundaries | PASS | Ruff check/format, mypy across 44 source files, all 3 import-linter contracts kept. |
| Frontend tests | PASS | Vitest: 12 files, 102 tests passed. |
| Frontend lint, formatting, typecheck and build | PASS | ESLint, Prettier, `tsc --noEmit`, Vite production build. |
| Backend Docker image | PASS | Final image built from the Phase 04 source. |
| Container startup and health | PASS | Temporary API container connected to isolated PostgreSQL; `/health` and `/health/ready` both returned HTTP 200. |
| Authenticated snapshot API | PASS | PostgreSQL integration tests exercised generate/latest/detail/history/skill routes with the existing signed-token test harness. Live Google authentication is not claimed. |
| Secret scan | PASS | Gitleaks 8.24.2 Docker `protect --staged --redact`: one staged change set scanned, no leaks found. |

### Remaining prerequisites and technical debt

- Live Google desktop sign-in remains unverified and blocks release, but not Phase 05 implementation.
- Structured question-bank attempts and deterministic project verification must be implemented before real-user assessments can establish `foundational`, `working` or `proficient` from those sources. Until then the engine accurately reports declaration, context or insufficient evidence.
- The existing Starlette/httpx test-client deprecation warning remains unrelated to this phase.

## Phase 05A â€” Structured assessments and project verification

**Status: COMPLETE. Phase 05B readiness: READY.** Live Google desktop sign-in and production question-bank approval remain release gates; neither is represented as verified by the automated checks below.

### Implementation

- Added immutable versioned question-bank items, attempts, saved responses and per-skill results in migration `a60b2d9e412f`, followed by stable version-scoped item identities in `b4a0c8f65d21`. Drafted four 18-item modules (72 items total) with review sheets; all are `draft`/`pending` and cannot be started until the owner reviews and activates a version. `python -m nexgauge.content validate` validates the full draft; `docs/ops/content.md` documents approval and activation.
- Added authenticated module, attempt, response, submit and abandon APIs. Server-only keys, deterministic scoring, unseen-first selection, resume, idempotent submit, ownership checks, 24-hour cooldown and assessed evidence persistence are covered by PostgreSQL tests.
- Added `project-1.0` with nine rubric criteria. Verification uses bounded public GitHub API requests, compares the public repository owner to the connected username, pins checks to the default-branch commit SHA, enforces safe repository-relative pointers and file/response size limits, and persists criterion outcomes without source contents. Only owner-matched verified criteria emit artifact evidence; updating a project's repository withdraws old attestations and clears old pointers.
- Updated snapshot input mapping to select the strongest fresh verified artifact (or retain a stale artifact as stale). Added an authenticated integration test that completes an assessment, verifies a project, and generates a snapshot containing the new evidence.
- Connected existing desktop assessment and project evidence screens to the new APIs. Assessment responses save as selected; review/submit is explicit, explanations appear only after server submission, unavailable draft banks are disclosed, and project screens expose pointer entry, verification outcomes, pinned SHA and limitations. Existing career snapshot findings remain available on the same screen.
- Updated the API contract and local implementation summary. Existing owner assets and finish-and-ship playbook were preserved and not staged.

### Verification

| Check | Result | Evidence |
|---|---|---|
| Fresh PostgreSQL migrations | PASS | Created isolated `nexgauge_phase05a_clean` without dropping or resetting any database. Alembic ran from empty schema through `c7b943e291fd (head)`; `alembic check` reported no drift. |
| Backend tests | PASS | 99 passed on the clean database; includes scoring, bank review gate, attempt persistence, ownership, pinned project results, pointer validation, evidence invalidation and snapshot integration. One existing Starlette/httpx deprecation warning. |
| Backend lint, format, type and import boundaries | PASS | Ruff check/format, mypy on 57 source files, and all 3 import-linter contracts passed. |
| Desktop tests | PASS | Vitest: 13 files, 104 tests passed, including assessment save/submit and project pointer/verification workflows. Existing React `act()` test warnings remain. |
| Desktop lint, formatting, typecheck and production build | PASS | ESLint, Prettier, `tsc --noEmit` and Vite production build passed. |
| Backend Docker image and startup | PASS | Built `nexgauge-api:phase05a`; temporary container started against the isolated PostgreSQL database. `/health` returned HTTP 200 (`ok`) and `/health/ready` returned HTTP 200 (`ready`). |
| Actual public GitHub verification | NOT RUN | Automated API integration tests use the deterministic verifier harness. No live repository verification is claimed in this checkpoint. |

### Remaining gates and 05B prerequisites

- Production question content needs owner technical review. The 72 draft items remain unavailable to production users, and no psychometric validation is claimed. Use the review sheets under `docs/content-review/`, approve a version, then run the documented sync command.
- Live Google desktop sign-in remains an owner-configured release blocker.
- Project verification uses conservative static checks; a matching public username is not proof of identity or authorship, and heuristic file shapes do not establish code quality.
- One existing Starlette/httpx deprecation warning and React test `act()` warnings remain; no test was disabled or weakened.

## Phase 05B — Recommendations and evidence-backed progression

**Status: COMPLETE. Phase 06A readiness: READY.** This checkpoint implements the Phase 05B playbook scope. Live Google desktop authentication and owner approval of production question-bank content remain release gates.

### Implementation

- Added versioned recommendation templates and deterministic selection over immutable assessment findings. Priority order is core assess-first, core gap size, conflicts, stale evidence, supporting assessment/gap, then contextual corroboration; taxonomy order breaks ties and no more than five recommendations are active. Actions do not promise hiring outcomes.
- Persisted recommendation snapshots transactionally with assessments. Recommendation rows are immutable; progress is append-only and owner-scoped (`started`, `marked_done`, `dismissed`, `reopened`). Same-state retries are idempotent. Only later eligible fresh strong evidence may append system `auto_verified`; user input cannot submit that event.
- Added owned snapshot comparison with version compatibility, new-evidence-only labels, explicit comparison reasons/disclosures, no GitHub-based capability improvement, and separate manual/automatic completion results.
- Connected the desktop Development Plan and History pages to the persisted APIs, including progress controls, backlog/active status, comparison explanations, and loading/error/empty states. Updated the API contract.
- Added recommendation selection/template/completion tests and PostgreSQL API tests for active caps, ownership, idempotent progress, system-only verification, append-only content, and owned snapshot comparison.

### Verification

| Check | Result | Evidence |
|---|---|---|
| Fresh PostgreSQL migrations | PASS | Created isolated `nexgauge_phase05b_clean`; migrated from empty schema to `e1f20a6c9b7d (head)`. |
| Schema drift | PASS | `alembic check`: no new upgrade operations detected. |
| Backend tests | PASS | 103 passed against the isolated PostgreSQL database. One pre-existing Starlette/httpx deprecation warning. |
| Backend static checks | PASS | Ruff check/format, mypy on 62 source files, and all 3 import-linter contracts passed. |
| Desktop tests | PASS | Vitest: 13 files, 108 tests passed. Existing React `act()` warnings remain. |
| Desktop static checks and build | PASS | ESLint, Prettier, `tsc --noEmit`, and Vite production build passed. |
| Backend Docker image | PASS | Built `nexgauge-api:phase05b`; temporary container started on the isolated database network. |
| Container health/readiness | PASS | `/health` returned `{"status":"ok"}` and `/health/ready` returned `{"status":"ready"}`. |

### Remaining gates and prerequisites

- Live Google desktop sign-in remains an owner-configured release blocker.
- Owner review and activation of the 72 draft assessment items remain required before production question-based assessment; the engine and recommendations conservatively acknowledge this limit.
- GitHub/project verification remains a contextual, bounded public-repository check, not proof of identity or authorship.
- The existing Starlette/httpx deprecation warning and React `act()` test warnings remain non-blocking technical debt.

## Phase 06A — Developer Observatory design system

**Status: COMPLETE. Phase 06B readiness: READY.** All seven owner-approved reference boards in `assets/` were inspected visually; the files remain unmodified and untracked.

### Implementation

- Replaced the old light landing-page tokens with the graphite, paper, ink, amber and green Observatory palette. Uses bundled Inter for UI, system serif and mono stacks, CSS grid/ruled-paper texture, compact technical borders, responsive composition and reduced-motion handling. No UI dependency was added.
- Rebuilt the authenticated shell with persistent Overview, Activity, Projects, Insights, Profile and Settings navigation; active-route indication, live API connection status, utility header, keyboard skip link and expandable access to existing integrations, skills, assessment, plan, history and profile-editor routes. Existing deep-link paths remain mounted.
- Presented persisted first-time onboarding as a dossier setup view while retaining the real profile/direction API workflow. Added lightweight decorative telescope line art without external images or resources; native Tauri window controls remain unchanged.
- Updated the dev-only API fixture for current identity/direction responses and added a Playwright design-review command. Fixture code is dynamically imported only in development and stays out of the production bundle.
- Updated the WCAG contrast test to check actual graphite-on-dark, ink-on-paper and status-token pairings at the same 4.5:1 AA text threshold (3:1 large text). No threshold was lowered.

### Verification

| Check | Result | Evidence |
|---|---|---|
| Desktop tests | PASS | Vitest: 13 files, 108 tests passed, including the full nav set, selected route, legacy-tools disclosure, onboarding workflow and token contrast pairs. Existing React `act()` warnings remain. |
| Desktop static checks/build | PASS | Prettier, ESLint, `tsc --noEmit` and Vite production build passed. |
| Playwright design review | PASS | Shell and onboarding captured at 1280×720, 1440×900, 1920×1080 and 800×560. No horizontal overflow or browser console/page errors. Captures are in the system temp directory, not tracked. |
| Production fixture exclusion | PASS | Existing production-bundle test confirms demo mode disabled and sample profile/API names absent; current Vite production build completed successfully. |
| Staged secret review | PASS (alternative) | High-confidence credential-pattern scan of added staged lines found no matches. Gitleaks could not run in this environment: the Windows executable is access denied and Docker Engine is unavailable. |
| Tauri native/package checks | DEFERRED | This checkpoint changed only React/CSS and did not alter Rust or Tauri configuration. Windows installer/native validation is scheduled for Phase 06B per playbook. |

### Phase 06B prerequisites

- The shell and onboarding now establish the approved shared visual language; individual reference pages still need their real API-backed layouts and screenshot review.
- Owner profile details, free-text aspirations and other unsupported reference-only metrics remain intentionally omitted; Phase 06B must continue using only persisted product data.

## Phase 06B — Complete Developer Dossier experience

**Status: COMPLETE. Phase 07 readiness: READY.** Six reference page families now use the shared Observatory shell and persisted API workflows. Approved reference boards and the owner playbook remain untouched and untracked.

### Implementation

- Reworked Overview to summarize snapshot findings and limitations with persisted project evidence and the current active recommendation; the empty state retains profile/GitHub setup and snapshot generation actions.
- Recast Activity as the GitHub collection notebook, showing the live connection state, last attempt/success and recent sync runs with imported/rejected counts and safe provider failure explanations. No unsupported commit, hour, streak or trend metrics were added.
- Reordered Projects around owned project dossiers, added local title/description/skill search and a collapsed project-entry editor, and kept self-declarations explicitly separate from demonstrated assessment evidence. Existing project CRUD, public repository verification and skill persistence remain wired to the API.
- Profile now composes persisted identity, education, career direction, contextual-only CGPA, public GitHub connection, declarations and project references. Insights links to existing recommendation progress and snapshot history/comparison workflows while retaining structured assessments and evidence findings. Settings exposes the real account/logout flow, backend status and GitHub controls. Because the current API has no privacy consent/export/deletion endpoints, Settings now states those requests are unavailable until Phase 07 and sends no unsupported calls; the existing controls remain available behind an explicit API gate for that phase.
- Corrected obsolete privacy copy that referenced LeetCode and unsupported daily activity. Added isolated development fixtures for the API contracts needed by visual review; production continues to use the authenticated backend path.
- Expanded `npm run design-review` to capture all six screens at 1280×720, 1440×900 and 1920×1080, onboarding at 1440×900 and 800×560, plus populated, empty and account-failure states. It checks horizontal overflow, browser errors, primary navigation, project search and action-register routing.

### Verification

| Check | Result | Evidence |
|---|---|---|
| Desktop tests | PASS | Vitest: 15 files, 110 tests passed, including persisted sync-history rendering, privacy unavailable-state coverage and existing CRUD, assessment, session and navigation coverage. |
| Desktop static checks/build | PASS | Prettier, ESLint, `tsc --noEmit` and Vite production build passed. |
| Browser review | PASS | All six page families reviewed at three desktop sizes; onboarding, empty evidence, account-load failure and the privacy-API-unavailable state also captured. No horizontal overflow or console/page errors; navigation/search/action links exercised. Captures are under the OS temp directory. |
| Tauri Windows NSIS bundle | PASS | `npm run tauri:build` completed with npm Tauri 2.12.x aligned to the Rust 2.12.x crate. Built `src-tauri/target/release/bundle/nsis/NexGauge_0.1.0_x64-setup.exe` (3.66 MiB). This is a local build artifact, not a release installer configured against production. |
| Dependency audit | PASS | Lockfile-aligned `npm install --offline`: 242 packages, 0 reported npm vulnerabilities. No dependency or lockfile changes were needed. |
| Secret review | PASS (alternative) | High-confidence credential-pattern scan of added staged lines found no matches. Gitleaks could not run: Windows executable access is denied and Docker Engine is unavailable. |
| Rust unit tests | DEFERRED | No Rust source changed in 06B; the full release-profile Windows Tauri build compiled the native application successfully. |

### Phase 07 prerequisites

- Live Google desktop sign-in and second-account isolation remain owner-configured release checks; automated signed-token harnesses are not live-provider verification.
- The production assessment question bank remains disabled pending owner technical review/approval.
- The local NSIS artifact uses repository defaults and is not a production-configured release candidate; Phase 08 must bind a real API endpoint and verify installed-app behavior before any release claim.
- Gitleaks execution remains unavailable in this Windows environment; run it when Docker/Gitleaks is available, in addition to this staged-diff pattern review.

## Phase 07 — Privacy, hardening and repository cleanup

**Status: COMPLETE. Phase 08 readiness: BLOCKED by owner-only production gates.** Privacy endpoints and deletion are implemented and exercised end to end. The local app is verified; live Google sign-in, production question-bank approval, hosted infrastructure, and a production-configured installer remain unverified.

### Implementation and cleanup

- Added authenticated privacy preference retrieval/update, owned data export, and typed `DELETE` account erasure. Export omits shared answer keys and synthetic evidence and is marked `no-store`. Erasure removes owned product data and snapshots transactionally, revokes sessions, preserves a non-PII identity tombstone and audit event, and rejects the deleted account's old token. Provider backup retention remains outside this application's control and is explicitly documented as unknown.
- GitHub disconnect with data removal now deletes collected GitHub observations while retaining synchronization history. Added the consent/tombstone migration `f30a18e6c204`.
- Connected Settings to the real privacy APIs and typed confirmation. Corrected the current architecture, API, and retention documentation against mounted routes and actual models. Kept the legacy PIS tree and owner assets/playbook intact; no legacy runtime was deleted without proof it was obsolete. Added an ignore rule for the browser-generated GPU `debug.log` discovered during screenshot review.
- Capped FastAPI below 0.142 after runtime verification showed newer versions fail every response through an incompatible OpenTelemetry logging path. Added `httpx2` to the development extra to remove the Starlette TestClient deprecation in clean installs.
- Tracked inventory at the Phase 06B checkpoint was 402 files / 3,415,289 bytes; after Phase 07 it is 404 files / 3,430,258 bytes. No tracked legacy implementation or tests were removed; the two added files are the privacy route and migration.

### Verification

| Check | Result | Evidence |
|---|---|---|
| Isolated PostgreSQL upgrade | PASS | Fresh database `nexgauge_phase07_verify_20261204` (isolated in the existing verification PostgreSQL service) upgraded to `f30a18e6c204 (head)`; `alembic check` reported no drift. No existing database was reset. |
| Backend tests | PASS | Clean-container full suite: 105 passed, including signed-token onboarding-to-deletion journey and account isolation. |
| Backend static checks | PASS | Ruff check/format and all 3 import-linter contracts passed; mypy reported no issues in 63 source files using the configured project environment. |
| Backend image and health | PASS | Built `nexgauge-api:phase07`; final compatible container returned HTTP 200 for `/health` and `/health/ready` with PostgreSQL running. |
| Desktop tests and build | PASS | Vitest: 15 files, 110 tests passed; `npm run format`, `npm run lint`, `npm run typecheck`, and `npm run build` passed. |
| Browser review | PASS | Privacy/settings flow and dossier routes reviewed at supported desktop sizes; no browser errors or horizontal overflow. A browser-generated `debug.log` is ignored and not tracked. |
| Secret scan | PASS (commit and full local tree) | Redacted Gitleaks scanned 122 commits and the 1.67 GB working tree; staged Phase 07 diff had no findings. All 10 broad-scan matches were classified: the ignored root `.env` `GITHUB_TOKEN` was owner-confirmed invalidated/rotated; two `VITE_AUTH_CLIENT_ID` matches are public OAuth client IDs; one JWT-rule match is a generated pytest node-ID cache; four generic-key matches are compiled `libmuda` Rust metadata; and two generic-key matches are in installed SQLAlchemy dependency source. Approved `assets/`, frontend `dist` and the local NSIS installer scans were clean. No active credential was found in tracked source or staged changes, and no secret values were printed. |
| Native installer | DEFERRED | Existing 06B NSIS binary is a local-default build only; there is no owner-provided production API/OIDC configuration to bind or validate. |

### Phase 08 release gates

- Owner must configure the Google desktop OAuth client and complete live first-login, refresh, restart, logout, and second-account isolation checks. Automated signed-token tests are not live-provider verification.
- Owner must review and approve the 72 draft assessment items before production assessment is enabled.
- No ₹0 hosted deployment with adequate persistence/backup terms is verified. Do not deploy or create provider resources without owner authorization; use local distribution and mark hosted release blocked.
- The desktop installer must be rebuilt against the intended API and public Google client configuration, then installed and exercised with real accounts. The existing installer is not a release candidate.

## Phase 08 — Distribution and release preparation

**Status: BLOCKED — NexGauge 1.0 is not release-ready.** No deployment, cloud resource, tag or public release was created.

### Preparation completed

- Corrected the desktop CI issuer fallback to Google. The tag-release workflow now requires an HTTPS API origin, `https://accounts.google.com`, and a configured public desktop client ID, using `NEXGAUGE_API_BASE_URL`, `NEXGAUGE_AUTH_ISSUER`, and `NEXGAUGE_AUTH_CLIENT_ID`. Updated the stale CI description and corrected the bundled product descriptions. Retained the historical `app.pis.desktop` identifier and matching credential-store name because changing it would orphan existing OS-stored refresh tokens; no publisher identity was invented.
- Updated the root README, installer guide, release notes and signing/release gate. Added a draft demo walkthrough and factual Alignerr submission summary. Each states the current authentication, assessment-bank, data-provenance and hosting limits.
- Reviewed current official free-tier terms. Render's free PostgreSQL expires after 30 days and has no backups; its free web service sleeps after 15 minutes. Supabase free projects may pause after seven days of low activity and require user-managed exports for backups. Cloud Run has usage-based billing beyond included quotas. No provider satisfies a verified, backed-up, guaranteed-₹0 deployment in the current review; no resources were provisioned.
- Preserved the existing local preview installer and wrote ignored sidecars under `apps/desktop/src-tauri/target/release/bundle/nsis/`. The artifact `NexGauge_0.1.0_x64-setup.exe` has SHA-256 `a5643b1e5592767752899e48d60730fd797ac2762efa9edfb2ab07bfe429b26a`. Its metadata labels it `local-preview-not-release-candidate`, built from Phase 06B defaults. It predates Phase 07 and is not the Phase 08 release build.

### Verification and remaining blockers

| Check | Result | Evidence |
|---|---|---|
| README, release docs and demo/submission summary | PASS | Corrected against current routes and source; no sample names or unsupported performance claims. |
| Desktop CI/release workflow review | PASS (static) | Default and release issuer values checked; release configuration fails closed on absent API/issuer/client ID. GitHub Actions itself was not run in this workspace. |
| Tauri metadata | PASS (static) | `tauri.conf.json` parses; current NSIS artifact checksum matches its sidecar. No Phase 08 rebuild was made from the local legacy-Clerk environment. |
| Hosting decision | BLOCKED | Official terms reviewed, but no authorized persistent, backed-up, guaranteed-₹0 backend/PostgreSQL provider was established. |
| Production installer/live desktop | BLOCKED | No production API URL or verified Google client is configured. Existing ignored local desktop env files still use the legacy issuer and were not modified. Installed live sign-in, refresh, restart, logout, isolation and clean-machine checks remain unverified. |
| Production assessment content | BLOCKED | Owner approval of the draft 72-item question bank remains outstanding. |
| Secret scan | PASS (triaged) | Gitleaks scanned 122 commits, the staged Phase 07 and Phase 08 diffs, and the complete 1.67 GB local tree. All 10 local pattern matches are classified in the Phase 07 scan record; no active credentials were found in tracked or staged files. No values were printed. |

### Exact owner setup still required

Create a Google OAuth client of type **Desktop app**, keep scopes to `openid email`, and set the public ID in `apps/desktop/.env.local` as `VITE_AUTH_CLIENT_ID`. Set `VITE_AUTH_ISSUER=https://accounts.google.com` and `VITE_API_BASE_URL` to the approved HTTPS API. Configure the backend's root `.env` with `AUTH_ISSUER=https://accounts.google.com`, `AUTH_AUDIENCE` equal to the same client ID, and `AUTH_JWKS_URL=https://www.googleapis.com/oauth2/v3/certs`. Never add a client secret. Follow `docs/security/nexgauge-oidc.md`, then run the installed-app and two-account checks before release review.

Owner-only live OAuth and bank approval, absence of an approved durable zero-cost host, and the missing production-configured installer mean Phase 08 remains blocked. Phase 02 features were not expanded during release preparation.

## S01 — Runtime and authentication repair (2026-12-05)

**Status: APPLICATION-SIDE REPAIR VERIFIED; live Google sign-in remains an owner-configured release blocker.**

- Replaced the stale Phase 01 API container occupying port 8000 with the current `deploy-api` service. Its OpenAPI title is `NexGauge` and it exposes the current `/api/v1` routes. The associated PostgreSQL data volume was preserved. Local legacy verification databases reserve ports 5434 and 5435, so NexGauge Compose now defaults its database host mapping to 5436.
- The CORS failure came from the stale API container and an incomplete local-origin allowlist. Added explicit localhost and 127.0.0.1 Vite origins plus both Tauri WebView origins; methods and Authorization/Content-Type headers remain bounded. Added regression coverage and synchronized `backend/.env.example`.
- The active desktop source uses Google OIDC. Existing ignored desktop `.env` files still contain legacy Clerk issuer settings, while the current Compose API has no OIDC verifier values configured. Runtime smoke tests overrode local values explicitly. Added safe browser-only sign-in guidance, actionable Google client error messages, repeatable mock sign-in after logout, and the missing favicon. Development mock auth remains dynamically imported only when `import.meta.env.DEV` and `VITE_MOCK_API=1`; the production bundle contains neither the mock IdP marker nor preview fixture identity.
- Google OAuth requests use Authorization Code + PKCE, random state and nonce, a native `127.0.0.1:<ephemeral-port>` listener initialized before opening the system browser, and the same redirect URI for token exchange. Rust callback tests pass. The live authorization request was not made because no verified Google Desktop client ID is configured.

### S01 verification

| Check | Result | Evidence |
|---|---|---|
| Current API container and health | PASS | `deploy-api-1` (`deploy-api`) serves the NexGauge OpenAPI surface; `/health` and `/health/ready` return HTTP 200. |
| CORS | PASS | Live GET and authenticated PUT preflight return HTTP 200 with matching allow-origin for `localhost:1420`, `127.0.0.1:1420`, `tauri://localhost` and `http://tauri.localhost`; Authorization and Content-Type are allowed. |
| Backend automated checks | PASS | Fresh isolated PostgreSQL database `nexgauge_s01_verify_20261205`; pytest 108 passed; Ruff check/format, mypy (63 files), and three import-linter contracts passed. |
| Desktop automated checks | PASS | Vitest 15 files / 112 tests; ESLint, Prettier, TypeScript, and Vite production build passed. |
| Browser preview | PASS | Playwright opened sample mode, signed out, signed back in using mock OIDC without backend access, and confirmed no page errors; `/favicon.ico` returned HTTP 200. |
| Production mock isolation | PASS | Production JavaScript contains neither `mock.idp` nor the preview fixture name; `dist/favicon.ico` is packaged. |
| Tauri native startup | PASS | `npm run tauri:dev` compiled and launched `pis-desktop`; runtime configuration classification confirmed Google issuer with an explicit placeholder client ID. No live login was attempted. Rust tests: 1 passed. |
| Secret scan | PASS | Gitleaks 8.30.1 scanned the staged S01 diff in redacted mode. Existing full-tree findings remain classified in the Phase 07 record; no new S01 finding. |

### S01 local commands and owner configuration

Browser-only sample preview (no Google, API, or PostgreSQL required), from `apps/desktop`:

```powershell
$env:VITE_MOCK_API='1'
$env:VITE_AUTH_ISSUER='http://mock.idp'
$env:VITE_AUTH_CLIENT_ID='mock'
npm run dev -- --host localhost --port 1420 --strictPort
```

For live use, create a **Desktop app** OAuth client in Google Cloud Console → Google Auth Platform → Clients. Set `VITE_AUTH_ISSUER=https://accounts.google.com`, `VITE_AUTH_CLIENT_ID=<public Desktop client ID>`, and `VITE_API_BASE_URL=http://localhost:8000` in `apps/desktop/.env.local`. In the Compose interpolation file at repository root (`.env`), set `AUTH_ISSUER=https://accounts.google.com`, `AUTH_AUDIENCE=<the same Desktop client ID>`, and `AUTH_JWKS_URL=https://www.googleapis.com/oauth2/v3/certs`, then recreate the API service. Do not configure a client secret. Google Desktop clients support loopback IP callbacks; the app creates a random port at runtime. Live first login, refresh, restart, logout, and cross-account isolation still require owner verification.
