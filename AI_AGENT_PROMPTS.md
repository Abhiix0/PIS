# NexGauge 2.0 — AI Agent Prompts (Claude Code operating manual)

**Companion to** `MVP_PLAN.md` (cited below as "§N"). **43 prompts, 9 phases.** Every prompt is copy-paste-ready and self-contained once the repo contains `docs/MVP_PLAN.md` and `CLAUDE.md` (created by Prompts 0.1 and 0.2). Until `CLAUDE.md` exists, prepend the **Standing Preamble** (below) to each prompt.

---

## PART A — How to use this manual

### A.1 Rules for you (the owner)

1. **Execute prompts strictly in order.** Each prompt lists `Depends on`.
2. **Never run dependent prompts at the same time**, and never run two Claude Code sessions editing the same working tree.
3. **Start every prompt in plan mode.** Claude Code must output a PLAN and stop. Read it before you say `APPROVED`.
4. **Review the plan, not just the code.** Check it against `MVP_PLAN.md`. Ask: is anything added that isn't in scope? Any new dependency? Any silent deviation?
5. **Verify test results yourself.** Re-run the verification commands in your own terminal. Don't trust a pasted summary.
6. **Inspect the diff** (`git diff`, every file) before committing. Read the tests: could they fail if the code were wrong? (Try breaking the code on purpose once per phase.)
7. **Keep commits focused.** Claude Code proposes commit messages; **you** commit.
8. **Update docs when behavior changes**, in the same commit.
9. **Never accept code merely because tests pass.** Passing tests prove the code matches the tests.
10. **Record architectural decisions when they change** in `docs/adr/` and in the AI collaboration log (`ENGINEERING_DECISIONS.md`).

### A.2 When things go wrong

| Situation | Do this |
|---|---|
| Tests fail | Paste the failing output into the same session: "Diagnose the root cause before changing anything. State your hypothesis, then fix the code or the test, and say which and why." Never accept deleting or weakening a test without a written reason. |
| Claude Code says "architectural conflict" or proposes changing the plan | Stop. Decide yourself. If you agree, write an ADR first, update `MVP_PLAN.md`, then continue. If not, tell it to keep the plan. |
| Output is incomplete (stubs, TODOs, `pass`) | Reject. Say: "List every stub or TODO you left, then implement them or explain why each is out of scope." |
| It claims something works but no command output is shown | Say: "Run it and show the output." |
| It touches files outside scope | `git checkout -- <files>` and re-prompt with the exclusion stated. |
| It wants to add a library | Default answer is no. Ask for the specific requirement it solves. |
| Context gets long and quality drops | Commit, start a fresh session, re-paste the prompt and say "Phase N prompt M.K is done; start M.K+1." |

### A.3 Standing Preamble (paste above each prompt until `CLAUDE.md` exists; Prompt 0.2 turns it into `CLAUDE.md`)

```text
You are a senior engineer working on NexGauge 2.0: a desktop (Tauri 2 + React + TypeScript) tool that shows a student which software skills they have DEMONSTRATED vs only CLAIMED vs UNKNOWN, with traceable recommendations and immutable history. Backend: FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL. Authoritative design: docs/MVP_PLAN.md (cited as §N). Operating manual: docs/AI_AGENT_PROMPTS.md.

NON-NEGOTIABLES
- Missing is not zero. Never merge declared / observed / assessed / evaluated evidence silently. No composite score. No prediction of hiring or placement. No ML. CGPA never enters the engine.
- The backend owns all business rules. The frontend renders what the engine produced.
- Budget is Rs 0/month. No paid services, no card-required services, no AWS. Flag anything that could incur charges and stop.
- Do NOT add dependencies, technologies, abstraction layers, or features that are not in the plan. If you believe one is needed, STOP and ask.
- The legacy repository (../PIS-main or the archived legacy repo) is read-only reference. Never modify or delete it.
- Never commit secrets. Never log tokens, emails, or usernames. Never store tokens in web storage.

WORKFLOW (strict): PLAN -> wait for my "APPROVED" -> IMPLEMENT -> TEST -> AUDIT -> report. Do NOT run `git commit`; propose commits and wait.
1. Inspect before editing: read the files named in the prompt and anything they import; summarize what you found, including anything that contradicts the plan.
2. PLAN: list files to create/change, approach, risks, open questions. Then STOP.
3. Implement only the requested scope. No unrelated refactors. Follow existing conventions.
4. If you find a significant conflict with MVP_PLAN.md or an approved decision: STOP and report. Do not silently change the approved architecture.
5. Write meaningful tests with the feature. Run the verification commands. Show real output (trimmed). Never claim success without evidence. Mark anything you could not run as UNVERIFIED.
6. AUDIT your own diff against the acceptance criteria, line by line, and list gaps honestly.

FINAL REPORT FORMAT
(a) Files changed (b) Key decisions and why (c) Commands run + results (d) Tests added and what each proves (e) UNVERIFIED items (f) Deviations / ADRs needed (g) Proposed commit messages.
```

### A.4 Prompt execution tracking checklist

Copy into `docs/progress.md`. Tick only after you verified the acceptance criteria yourself.

```text
[ ] 0.1 [ ] 0.2 [ ] 0.3                                   Phase 0  DoD met [ ]
[ ] 1.1 [ ] 1.2 [ ] 1.3                                   Phase 1  DoD met [ ]
[ ] 2.1 [ ] 2.2 [ ] 2.3                                   Phase 2  DoD met [ ]
[ ] 3.1 [ ] 3.2 [ ] 3.3                                   Phase 3  DoD met [ ]
[ ] 4.1 [ ] 4.2 [ ] 4.3 [ ] 4.4 [ ] 4.5 [ ] 4.6 [ ] 4.7 [ ] 4.8   Phase 4  DoD met [ ]
[ ] 5.1 [ ] 5.2 [ ] 5.3 [ ] 5.4 [ ] 5.5                   Phase 5  DoD met [ ]
[ ] 6.1 [ ] 6.2 [ ] 6.3 [ ] 6.4 [ ] 6.5 [ ] 6.6 [ ] 6.7 [ ] 6.8   Phase 6  DoD met [ ]
[ ] 7.1 [ ] 7.2 [ ] 7.3 [ ] 7.4 [ ] 7.5                   Phase 7  DoD met [ ]
[ ] 8.1 [ ] 8.2 [ ] 8.3 [ ] 8.4 [ ] 8.5                   Phase 8  DoD met [ ]
```

Review journal entry (one per prompt, in `ENGINEERING_DECISIONS.md` → "AI collaboration log"):
`Prompt X.Y | date | what Claude proposed that I changed/rejected and why | bugs I found that tests missed | failures I debugged (cause, fix) | ADR links`.

### A.5 Definition of done per phase

| Phase | Done when |
|---|---|
| 0 | New repo exists; legacy archived and tagged; `CLAUDE.md`, ADR template, CI skeleton present; domain docs and content schemas committed and cross-checked against MVP_PLAN; no application code yet |
| 1 | `docker compose up` brings up DB+API; `GET /health/ready` works; first migration applies from empty; error/logging conventions tested; CI backend job green on a clean clone; import-linter contracts enforced |
| 2 | `npm run tauri dev` opens the app; routing + typed client + query provider work; types regenerate from OpenAPI with CI diff check; Vitest and Playwright run; CSP configured |
| 3 | A real Google sign-in persists across restarts; revocation works; profile CRUD and export/delete pass the ownership matrix; manual auth checklist executed and dated |
| 4 | Taxonomy, evidence, attempts, GitHub signals, and project criteria all work end to end against the real DB; **at least modules PF, BE, DB, SE reviewed by you**; answer keys never leak |
| 5 | Engine golden + property tests green; snapshots immutable (trigger test); comparison and progress rules implemented per §19; CGPA-invariance test passes |
| 6 | Every screen has loading/empty/error states; journey J1–J10 are *manually* walkable; accessibility pass done |
| 7 | Playwright runs the full journey in CI; security review document and fixes complete; performance targets measured and recorded; docs match behavior |
| 8 | Local-run path verified from a clean clone; ₹0 verification recorded with dates; installer built; final audit clean; submission materials ready |

---

## PART B — Prompts

Format of every prompt: **Objective · Context · Inspect first · Implement · Constraints · Exclusions · Tests · Acceptance · Verify · Docs · Git**, ending with the workflow line.

---

## PHASE 0 — Repository foundation

### Prompt 0.1 — Archive legacy and bootstrap the new repository
**Depends on:** nothing. **Owner pre-steps (manual):** in the *legacy* repo add a README banner commit "ARCHIVED: superseded by NexGauge 2.0" and `git tag legacy-final` (non-destructive); do not delete anything. Create an empty sibling directory `nexgauge/`, put `MVP_PLAN.md` and `AI_AGENT_PROMPTS.md` into `nexgauge/docs/`, run `git init`, and start Claude Code inside `nexgauge/`.

```text
[Standing Preamble]

OBJECTIVE
Establish the clean NexGauge 2.0 repository structure without touching the legacy repository.

CONTEXT
The legacy repo lives at ../PIS-main (read-only). docs/MVP_PLAN.md and docs/AI_AGENT_PROMPTS.md already exist here. See MVP_PLAN §8-§10 for what to keep or discard, §22-§23 for layout.

INSPECT FIRST
- This directory (confirm only docs/ exists).
- ../PIS-main/README.md, docs/README.md, docs/architecture/decisions/*.md, docs/data/provenance.md, docs/security/auth-architecture.md (read only, to pick reference docs).

IMPLEMENT
1. Layout: backend/, desktop/, content/{taxonomy,question_bank,rubrics,rules,recommendations,explanations}/, e2e/, deploy/, docs/{adr,domain,security,ops,legacy-reference}/, .github/workflows/ (empty placeholders with .gitkeep).
2. Root files: README.md (honest status: "pre-implementation"; what NexGauge is and is not, from MVP_PLAN §2, §7), LICENSE (MIT, owner name left as placeholder for me to fill), .gitignore (Python, Node, Rust/Tauri, .env, venvs, coverage), .editorconfig, .gitattributes (LF).
3. docs/legacy-reference/: copy ONLY these legacy docs verbatim with a header note "Historical reference; may be inaccurate": ADRs 0002 and 0003, docs/data/provenance.md, docs/security/auth-architecture.md, docs/research/github-calendar-spike.md. Add docs/legacy-reference/README.md explaining the legacy status and listing what was deliberately not copied (ML, AWS, seed data).
4. docs/progress.md with the tracking checklist from AI_AGENT_PROMPTS.md A.4.
5. Initial commit proposal(s).

CONSTRAINTS
- Do not copy any legacy source code, SQL, ML, Terraform, or data.
- Do not create application code or package manifests yet.

EXCLUSIONS
CI workflows, lint config, CLAUDE.md (next prompt), any dependencies.

TESTS
None (no code). Add a shell check you run once: no file under the new repo contains the strings "readiness_score", "ml_readiness", or "student placement" (except inside docs/legacy-reference).

ACCEPTANCE
- Directory tree matches the plan; legacy repo unmodified (`git -C ../PIS-main status` clean, report it).
- README makes no claims of implemented features.
- Only the five listed legacy docs were copied.

VERIFY
`tree -L 3 -I node_modules`; `git status`; the grep check above; `git -C ../PIS-main status --short` (expect empty).

DOCS
README.md and docs/legacy-reference/README.md as above.

GIT
Proposed commits: `chore: bootstrap repository layout`, `docs: add plan, prompts and legacy reference`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 0.2 — Engineering conventions, CLAUDE.md, ADRs, CI skeleton
**Depends on:** 0.1.

```text
OBJECTIVE
Install the engineering conventions and agent instructions so every later prompt inherits them.

CONTEXT
MVP_PLAN §21 (stack), §29-§30 (testing, CI), §33 (conventions, ENGINEERING_DECISIONS.md strategy). The Standing Preamble in docs/AI_AGENT_PROMPTS.md A.3 must become CLAUDE.md.

INSPECT FIRST
docs/MVP_PLAN.md §21, §22, §29, §30, §33; docs/AI_AGENT_PROMPTS.md A.1-A.3.

IMPLEMENT
1. CLAUDE.md at the repo root: the Standing Preamble verbatim, plus a "Repository map", "Commands" section (filled with TODO markers that later prompts replace; mark each command UNVERIFIED until a prompt verifies it), and the module dependency rules from §22.
2. CONTRIBUTING.md: branch naming `phase-N/prompt-N.M-slug`, Conventional Commits, review expectations.
3. ENGINEERING_DECISIONS.md: ADR index table, "AI collaboration log" section with the per-prompt entry template from AI_AGENT_PROMPTS.md A.4, and a short "how decisions are made here" section.
4. docs/adr/0000-template.md and docs/adr/0001-record-architecture-decisions.md; ADR 0002 "Rebuild rather than refactor the legacy system" summarizing MVP_PLAN §8-§10; ADR 0003 "Evidence classes and categorical capability (no composite score)" summarizing §15-§17.
5. .github/workflows/ci.yml skeleton: a single job that runs only a markdown link check on docs and a secret scan (gitleaks action). Later prompts add jobs.
6. Pre-commit config limited to: trailing whitespace, end-of-file fixer, gitleaks, check-yaml. Language-specific hooks come with their prompts.

CONSTRAINTS
Only free tooling. No language toolchains yet. Do not invent commands: mark unknown ones TODO.

EXCLUSIONS
Backend/frontend scaffolding, Dockerfiles, dependency manifests.

TESTS
Run the markdown link check and gitleaks locally if installable; otherwise mark UNVERIFIED and say how CI will verify.

ACCEPTANCE
- CLAUDE.md contains the preamble verbatim and no unverified command presented as verified.
- Two ADRs are accurate summaries (cite plan sections); ADR template present.
- CI file is valid YAML (verify by parsing) and contains no paid-service references.

VERIFY
`python -c "import yaml,sys;yaml.safe_load(open('.github/workflows/ci.yml'))"`; run gitleaks if available; `git diff --stat`.

DOCS
This prompt creates the docs listed. Update docs/progress.md.

GIT
`docs: add CLAUDE.md, contributing guide and ADR framework`, `ci: add docs and secret-scan workflow`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 0.3 — Freeze domain model, content schemas and contracts
**Depends on:** 0.2. This prompt writes **documents and schemas only**. It is where Claude Code is most likely to quietly redesign; read the plan carefully.

```text
OBJECTIVE
Turn MVP_PLAN §15-§19 and §24-§25 into precise, implementation-ready contract documents and content schemas, and surface every inconsistency before code exists.

CONTEXT
Authoritative: docs/MVP_PLAN.md. You are not allowed to change decisions; you may only (a) make them more precise, (b) list inconsistencies, (c) propose ADRs.

INSPECT FIRST
MVP_PLAN §11, §12, §15-§19, §24, §25; docs/legacy-reference/*.

IMPLEMENT
1. docs/domain/domain-model.md: entities, relationships, invariants (copy the table list from §24; add invariants such as "evidence is append-only", "snapshot tables are immutable", "CGPA is never an engine input").
2. docs/domain/engine-spec.md: formal specification of rules R1-R9, confidence, evidence status, gap rules G1-G4, recommendation types and prioritization, and comparison labels - as decision tables with at least 3 worked examples each (inputs -> expected output). These examples will become golden fixtures.
3. docs/domain/content-schemas.md plus machine-readable JSON Schemas or Pydantic-model sketches (documentation form only, no code yet) for: taxonomy (skills, directions, targets), question bank items (kinds single/multi/exact; options; answer_key; explanation; level; skill_key), project rubric criteria, ruleset constants (thresholds, windows), recommendation templates, explanation templates.
4. docs/domain/api-contract.md: the endpoint table from §25 with request/response field lists, error codes (stable strings), and authorization notes.
5. docs/domain/consistency-review.md: a numbered list of every inconsistency, ambiguity, or missing decision you found between sections of MVP_PLAN (with section references) and a recommended resolution for each. If you find none, say what you checked.
6. content/taxonomy/1.0/ skeleton YAML for the 12 skills and 2 directions exactly as in §15 (labels and descriptions drafted; targets copied from §15.3). Mark every target "reference profile, unvalidated".

CONSTRAINTS
- Do not change any number, rule, or default in MVP_PLAN. Anything you want to change goes to consistency-review.md, and you STOP for my decision.
- No application code, no migrations.

EXCLUSIONS
Item bank content (Prompt 4.5), recommendation text (Prompt 5.3), UI design.

TESTS
Write a throwaway script (not committed) that parses the YAML and asserts 12 skills, 4 dimensions, 2 directions, every target references an existing skill and level in {1,2}. Show its output.

ACCEPTANCE
- Every rule in §17.4 appears in engine-spec with worked examples; every endpoint in §25 appears in api-contract.
- consistency-review.md exists and is honest.
- The taxonomy YAML matches §15.1/§15.3 exactly.

VERIFY
The throwaway script; `git diff --stat`; spot-check three worked examples by hand and tell me the result.

DOCS
These are the docs. Update docs/progress.md and ENGINEERING_DECISIONS.md if any ADR is proposed.

GIT
`docs(domain): domain model, engine spec and api contract`, `feat(content): taxonomy 1.0 skeleton`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

---

## PHASE 1 — Backend foundation

### Prompt 1.1 — FastAPI skeleton, errors, logging, module boundaries
**Depends on:** 0.3.

```text
OBJECTIVE
Create the backend package skeleton with configuration, error handling, structured logging, request IDs, health endpoint, and enforced module boundaries.

CONTEXT
MVP_PLAN §20-§22 (architecture, stack, modules), §25 (error format), §32 (errors/observability), §33 (conventions). Python 3.12, FastAPI, Pydantic v2.

INSPECT FIRST
docs/MVP_PLAN.md §21, §22, §25, §32; CLAUDE.md; ../PIS-main/app/main.py and config.py for ideas ONLY (do not copy).

IMPLEMENT
1. backend/pyproject.toml (uv or pip; pick ONE and justify in the plan), package `nexgauge` under backend/src with the module directories from §22 (empty `__init__.py` except where used now).
2. core/settings.py: Pydantic Settings; env-driven; APP_ENV in {local, test, production}; refuse to start in production if CORS origins contain "*" or required auth settings are missing (auth settings are introduced as optional placeholders now).
3. core/errors.py: exception hierarchy and a single handler producing RFC 9457 problem+json with `code` and `request_id`; unexpected errors -> `internal_error` with no internals.
4. core/logging.py: JSON logging; request-id middleware (accept well-formed X-Request-ID, else generate; echo in response); never log Authorization headers.
5. core/clock.py: injectable clock used by later code.
6. app factory `create_app()`; routers mounted under /api/v1; `GET /health` (no DB yet).
7. Request body size cap implemented so it also covers chunked bodies.
8. import-linter configuration encoding the layering in §22 (contracts will start with core/engine rules and be extended as modules appear).
9. Ruff (rules: E,F,I,B,UP,S,SIM), mypy (strict for core and engine, standard elsewhere).

CONSTRAINTS
No DB, no auth, no domain code. No extra dependencies beyond FastAPI, Pydantic(+settings), uvicorn, httpx (dev), pytest, ruff, mypy, import-linter. Ask before adding anything else.

EXCLUSIONS
SQLAlchemy, Alembic, auth, CORS (added in 3.1 with auth), any domain module code.

TESTS
- problem+json shape for 404, 422, and an injected unexpected error.
- request-id: generated, echoed, malformed value replaced.
- logging does not contain the Authorization header or body content (test by capturing logs).
- settings: production refuses wildcard CORS / missing required values.
- import-linter passes and a deliberately violating import fails (prove it once, do not commit the violation).

ACCEPTANCE
All tests pass; ruff, mypy, import-linter clean; `uvicorn` starts and /health responds; error responses never leak stack traces.

VERIFY
cd backend && pytest -q && ruff check . && ruff format --check . && mypy && lint-imports; run the server and curl /health and a missing route.

DOCS
Update CLAUDE.md Commands (mark only commands you actually ran as verified). Short ADR if you chose uv vs pip.

GIT
`feat(core): app factory, settings, errors, logging`, `chore(backend): lint, type and import-boundary tooling`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 1.2 — PostgreSQL, SQLAlchemy 2, Alembic, Docker Compose, first migration
**Depends on:** 1.1.

```text
OBJECTIVE
Add database access, migrations, local Docker Compose, and the first migration (users, profiles, audit_events) with the conventions every later table will follow.

CONTEXT
MVP_PLAN §21, §24 (conventions, immutability triggers, deletion bypass), §27. PostgreSQL 16 locally.

INSPECT FIRST
docs/MVP_PLAN.md §24; backend/src/nexgauge/core/*; docs/domain/domain-model.md; ../PIS-main/sql/migrations/007_*.sql and 008_*.sql for the trigger idea only.

IMPLEMENT
1. core/db.py: SQLAlchemy 2.0 declarative base, naming convention for constraints, sync engine + session factory, FastAPI dependency `get_session` (commit/rollback handled in one place), psycopg 3, `pool_pre_ping=True`.
2. Base mixins: UUID PK (`gen_random_uuid()` server default), timestamptz created_at/updated_at (UTC).
3. Alembic configured (env.py reads settings; autogenerate compare types on); `alembic check` usable in CI.
4. Migration 0001: `users`, `profiles` (CHECKs on cgpa 0-10 and graduation_year), `audit_events` with an append-only trigger. Add the reusable SQL function for "immutable table" triggers that permit DELETE only when `current_setting('nexgauge.allow_user_delete', true) = 'on'` (used later by snapshot tables). Add a test-only table or fixture to prove the trigger.
5. deploy/docker-compose.yml: `db` (postgres:16, healthcheck) and `api` (built from backend/Dockerfile - multi-stage, non-root, no secrets baked in), env via .env (provide .env.example with placeholders only).
6. /health/ready: checks DB connectivity and that Alembic is at head.

CONSTRAINTS
Sync SQLAlchemy only (§21). No repository layer. No ORM models for tables not in migration 0001. Enums are text + CHECK.

EXCLUSIONS
Auth, content tables, anything beyond the three tables.

TESTS
- Migration applies to an empty DB and `alembic check` reports no drift.
- CHECK constraints reject cgpa=11 and graduation_year=1900.
- audit_events UPDATE and DELETE are rejected.
- Immutable-trigger function: UPDATE rejected; DELETE rejected by default; DELETE allowed inside a transaction with the setting on.
- /health/ready returns 200 when healthy and 503 when migrations are behind (simulate).

ACCEPTANCE
`docker compose up` yields healthy db+api; readiness correct; all tests pass against real Postgres.

VERIFY
docker compose -f deploy/docker-compose.yml up --build -d; curl localhost:8000/health/ready; cd backend && alembic upgrade head && alembic check && pytest -q. If Docker is unavailable to you, mark compose steps UNVERIFIED and give me the exact commands to run.

DOCS
CLAUDE.md commands; docs/ops/local-dev.md (how to start, reset DB, run migrations).

GIT
`feat(db): sqlalchemy session, alembic and initial schema`, `chore(deploy): docker compose for local development`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 1.3 — Backend test infrastructure and CI job
**Depends on:** 1.2.

```text
OBJECTIVE
Establish reliable backend test infrastructure and the backend CI job, so later prompts have fixtures to build on.

CONTEXT
MVP_PLAN §29-§30. Real PostgreSQL in tests; no mocking the database.

INSPECT FIRST
backend/tests (existing), core/db.py, deploy/docker-compose.yml, .github/workflows/ci.yml, ../PIS-main/tests/conftest.py (idea: throwaway DB per session).

IMPLEMENT
1. conftest: session-scoped test database created from a template (run Alembic once), per-test isolation by transaction rollback (or fast truncate - choose and justify), `client` fixture overriding get_session, injectable fixed clock.
2. Factories (plain functions, not a new framework) for users and profiles.
3. Marker `integration` for tests needing Postgres; `pytest` default runs all; document how to run DB-free subset.
4. Coverage config; floors set at 0 now (raised in later phases), but report enabled.
5. GitHub Actions job `backend`: Python 3.12, postgres:16 service, install, ruff check/format, mypy, lint-imports, alembic upgrade head + alembic check, pytest with coverage.
6. Optional pre-commit hooks for ruff.

CONSTRAINTS
No new test frameworks. No mocking of SQLAlchemy sessions.

EXCLUSIONS
Auth helpers (3.1), frontend CI.

TESTS
Meta-tests: isolation (data written in one test is absent in the next), the fixed clock, migration-from-empty test, and a test proving a failing test does not leak data.

ACCEPTANCE
CI job syntax valid; tests green locally against Postgres; run order randomized once (pytest-randomly, if you add it, ask first) to show no order dependence - or explain how you checked.

VERIFY
pytest -q -p no:cacheprovider; run twice with different seeds if randomizing; validate workflow YAML; UNVERIFIED: remote CI run (tell me to push and check).

DOCS
docs/ops/testing.md; CLAUDE.md commands.

GIT
`test(backend): database fixtures and isolation`, `ci(backend): add backend workflow`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

---

## PHASE 2 — Desktop foundation

### Prompt 2.1 — Scaffold Tauri 2 + React + TypeScript + Vite
**Depends on:** 0.2 (can follow Phase 1; do not interleave sessions).

```text
OBJECTIVE
Create the desktop app scaffold that runs both as a Tauri window and as a plain web build (needed for Playwright), with strict TypeScript and a restrictive CSP.

CONTEXT
MVP_PLAN §21, §23, §26. Rust is used only for auth/keychain later (3.2). Windows is the primary platform (O3).

INSPECT FIRST
docs/MVP_PLAN.md §23, §26; CLAUDE.md; ../PIS-main/apps/desktop/package.json, tsconfig.json, vite.config.ts, src-tauri/tauri.conf.json, scripts/csp.mjs (reference only; do not copy files).

IMPLEMENT
1. desktop/ via the official Tauri 2 + React + TS template, then reduce to what the plan needs. App identifier `app.nexgauge.desktop`, product name NexGauge, version 0.1.0.
2. tsconfig: `strict`, `noUncheckedIndexedAccess`; ESLint + Prettier; scripts: dev, build, typecheck, lint, format:check, test (placeholder until 2.3), tauri.
3. Environment handling: `VITE_API_BASE_URL` (+ auth vars later) read in one module; fail loudly if missing in production builds.
4. CSP in tauri.conf.json: default-src 'self'; connect-src limited to the configured API origin (inject at build via a small script; document it) plus ipc; no unsafe-eval; justify any unsafe-inline for styles.
5. Capabilities file minimal: core defaults only (opener permission is added in 3.2).
6. A placeholder "NexGauge" screen proving React renders.

CONSTRAINTS
Cross-platform Rust crates only; no Windows-specific code. Do not add UI frameworks or state libraries yet. Pin versions in lockfiles.

EXCLUSIONS
Routing, API client, auth, styling system, tests.

TESTS
`npm run typecheck`, `lint`, `format:check`, `build` must pass. Add a unit test for the env module if you create logic there.

ACCEPTANCE
`npm run dev` serves the web build; `npm run tauri dev` opens a window (mark UNVERIFIED if you cannot run a GUI; give me exact steps); CSP file reviewed with a note on every directive.

VERIFY
cd desktop && npm ci && npm run typecheck && npm run lint && npm run format:check && npm run build; `cargo check` in src-tauri.

DOCS
docs/ops/local-dev.md (desktop section); CLAUDE.md commands.

GIT
`feat(desktop): scaffold tauri 2 react typescript app`, `chore(desktop): strict ts, lint and csp`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 2.2 — Routing, generated API client, TanStack Query
**Depends on:** 2.1 and 1.1 (needs the OpenAPI schema).

```text
OBJECTIVE
Add routing, a typed API client generated from the backend OpenAPI schema, problem+json error parsing, and TanStack Query provider conventions.

CONTEXT
MVP_PLAN §23, §25, F10 (no hand-written API types). The backend currently exposes only /health and /health/ready; the pipeline must work now and keep working as endpoints appear.

INSPECT FIRST
docs/MVP_PLAN.md §23, §25; backend app factory; desktop/src; ../PIS-main/apps/desktop/src/api/client.ts (reference).

IMPLEMENT
1. Backend: script `backend/scripts/export_openapi.py` writing `backend/openapi.json` (deterministic ordering); a CI test that the committed file equals the generated one.
2. Frontend: `openapi-typescript` generating `desktop/src/api/schema.d.ts` from that file (script `npm run gen:api`); CI/dev check that regeneration produces no diff.
3. `api/client.ts`: thin typed fetch wrapper: base URL from env, auth header hook (token getter injected later), parses problem+json into an `ApiError {status, code, message, requestId, fieldErrors}`, request timeout with AbortController, and a "slow request" signal after 8 seconds (for the cold-start state).
4. App providers: React Router (routes for the screens in §6 as empty placeholders), QueryClientProvider with defaults (no retry on 4xx; limited retry on network errors), error boundary.
5. Query-key convention documented in code comments (one factory per feature).
6. A health-check query on the home placeholder proving the full pipeline.

CONSTRAINTS
No axios, no Redux/Zustand/Jotai. Do not write API types by hand. Do not add screens' real content.

EXCLUSIONS
Auth, real screens, MSW (2.3).

TESTS
Vitest not yet configured: write the client's tests so they run once 2.3 lands, OR set up the minimal Vitest config now and say so. At minimum test: problem+json parsing, timeout abort, slow-request signal, no-retry-on-4xx.

ACCEPTANCE
`npm run gen:api` is idempotent; typecheck/build pass; home placeholder shows backend readiness; ApiError carries `code` and `requestId`.

VERIFY
Backend export + frontend gen + `git diff --exit-code` after both; npm run typecheck && npm run build; run the backend and load the page.

DOCS
docs/ops/local-dev.md (type generation workflow); CLAUDE.md commands.

GIT
`feat(api): export openapi schema with drift test`, `feat(desktop): routing, generated client and query setup`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 2.3 — Frontend test infrastructure
**Depends on:** 2.2.

```text
OBJECTIVE
Set up Vitest, React Testing Library, MSW (typed from the OpenAPI schema) and Playwright skeleton, plus CI jobs for desktop and Rust.

CONTEXT
MVP_PLAN §29-§30. E2E will run against the web build with a mock OIDC provider (added in 3.2/7.2).

INSPECT FIRST
desktop/package.json, desktop/src/api/*, .github/workflows/*, e2e/.

IMPLEMENT
1. Vitest + jsdom + RTL + user-event; test setup file; `renderWithProviders` helper (router + query client with retries off).
2. MSW handlers for /health and /health/ready, typed against generated schema types; a helper to build typed problem+json responses.
3. Playwright in e2e/: config starting the web build; one smoke test (home shows readiness against a stubbed API).
4. GitHub Actions: `desktop` job (npm ci, gen:api no-diff, tsc, eslint, prettier check, vitest, build) and `rust` job (cargo fmt --check, clippy -D warnings, cargo test). Do not add an e2e job yet.

CONSTRAINTS
No snapshot-heavy tests. No network in unit tests. Do not add Cypress or other runners.

EXCLUSIONS
Feature tests (belong to their prompts).

TESTS
At least: renderWithProviders smoke; ApiError rendering test; MSW override example; the Playwright smoke test runs locally.

ACCEPTANCE
All frontend tests green; Playwright smoke passes locally; workflow YAML valid; a deliberately failing assertion makes the job fail (prove once, do not commit).

VERIFY
npm test; npx playwright test; cargo test; validate workflows. UNVERIFIED: remote runs.

DOCS
docs/ops/testing.md frontend section.

GIT
`test(desktop): vitest, rtl, msw and playwright setup`, `ci: desktop and rust workflows`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

---

## PHASE 3 — Identity and profiles

### Prompt 3.1 — Backend authentication and authorization
**Depends on:** 1.3.

```text
OBJECTIVE
Implement OIDC JWT verification, user provisioning, session revocation, ownership helpers, CORS and the rate limiter, with a test IdP.

CONTEXT
MVP_PLAN §26 (flow, verification, checklist), §25 (ownership returns 404), O1. The verifier must be issuer-agnostic (settings: ISSUER, AUDIENCE, JWKS_URL).

INSPECT FIRST
docs/MVP_PLAN.md §26; core/settings.py, core/errors.py; ../PIS-main/app/auth.py and tests/test_auth.py (read to learn the cases; do not copy code).

IMPLEMENT
1. identity/verifier: PyJWT with PyJWKClient; algorithms pinned to RS256; required claims exp, iat, sub, iss, aud; audience/issuer from settings; leeway <= 60 s; JWKS fetch timeout; failures logged with a reason code (never the token) and returned as a generic 401 problem.
2. identity/service: get-or-create user WITHOUT a write on every request (select first; insert only if missing; update email only if changed). `status != active` -> 403. `iat < sessions_valid_after` -> 401.
3. `Principal` dependency; `POST /api/v1/me/logout` sets sessions_valid_after.
4. `GET /api/v1/me` returning user + profile (profile may be null).
5. core/ownership.py: `get_owned_or_404(session, Model, id, principal)`; used by all future modules.
6. core/ratelimit.py: in-process sliding window dependency factory keyed by user id (IP before auth); auth-failure limiter; document the single-instance assumption in code and docs.
7. CORS: explicit origins from settings (tauri://localhost, http://tauri.localhost, dev origin); startup failure rules from 1.1.
8. A test IdP fixture: generates an RSA keypair, serves JWKS via a stubbed fetcher, and mints tokens with controllable claims.

CONSTRAINTS
No password auth. No role system. Do not log claims. Do not store tokens. No new auth library beyond PyJWT (+cryptography).

EXCLUSIONS
Profile writes (3.3), desktop auth (3.2), per-endpoint ownership tests for later modules.

TESTS
Matrix: valid; expired; wrong aud; wrong iss; bad signature; alg=none; HS256 with the public key as secret; missing exp/iat/sub; JWKS unreachable (fails closed); first-time user provisioning; repeated requests cause no user-row writes (assert updated_at/xmin unchanged); suspended user 403; revoked session 401; rate limit 429 with Retry-After; CORS preflight allowed/denied origins.

ACCEPTANCE
All matrix cases pass; `GET /me` works with a minted token and fails without; no secrets in logs (test); engine/other modules cannot import identity internals except via Principal (import-linter).

VERIFY
pytest -q (all); ruff; mypy; lint-imports; list the minted-token cases you executed.

DOCS
docs/security/auth-design.md (flow, claims, failure modes, what is NOT verified: live IdP); CLAUDE.md.

GIT
`feat(identity): oidc jwt verification and user provisioning`, `feat(core): ownership helper, rate limiter and cors`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 3.2 — Desktop authentication (PKCE loopback, keychain)
**Depends on:** 2.3, 3.1. **Owner step first:** create a Google Cloud OAuth client of type *Desktop app* (free). Do not paste secrets into the chat; put them in `desktop/.env.local` (git-ignored).

```text
OBJECTIVE
Implement Authorization Code + PKCE sign-in with a loopback redirect, refresh token in the OS keychain, memory-only access token, silent refresh and sign-out.

CONTEXT
MVP_PLAN §26.1-§26.2, O1, O3. Backend bearer is the ID token for Google. Old reference implementation: ../PIS-main/apps/desktop/src/auth/{oidc.ts,native.ts,session.tsx} and src-tauri/src/main.rs. Port ideas, but review every line.

INSPECT FIRST
Plan §26; the reference files above; desktop/src/api/client.ts; tauri.conf.json capabilities; Cargo.toml.

STEP 0 (verification before coding): using official Google documentation (fetch pages if you have web access; otherwise STOP and ask me to paste the relevant passages), establish and write down in docs/security/idp-verification.md: (a) Desktop client loopback redirect rules; (b) whether a client secret is required at the token endpoint for Desktop clients and how that is handled; (c) refresh token lifetime when the consent screen is in Testing vs In production; (d) what scopes need verification; (e) whether the ID token's `aud` is the client id; (f) JWKS URL and issuer value. If any finding blocks the design, STOP and report with the Auth0 fallback assessment. Mark anything you could not confirm as UNVERIFIED.

IMPLEMENT
1. Rust: commands auth_listen (bind 127.0.0.1:0), auth_wait (accept one /callback, ignore strays, 180 s timeout, respond with a small "you can close this tab" page, never log the query), token_save/load/clear using the `keyring` crate with CROSS-PLATFORM features (Windows, macOS, Linux secret service), not windows-only.
2. TypeScript: PKCE (S256, random verifier, state check), code exchange, refresh, revoke on sign-out where supported; discovery or static endpoints per Step 0; `auth/platform.ts` interface with `tauri` and `dev-web` implementations (dev-web uses a redirect to a mock OIDC provider and keeps tokens in memory only).
3. Session provider: states signed-out / signing-in / signed-in / refreshing / error; refresh ahead of expiry; on invalid_grant clear keychain and sign out; the API client's token getter reads from memory; on 401 attempt one refresh then sign out.
4. Sign-in/out UI (minimal) and an auth route guard.
5. Capabilities: opener permission limited to the IdP origin.

CONSTRAINTS
Refresh token only in the keychain; access/ID token only in memory; nothing in localStorage/sessionStorage/IndexedDB/cookies. No logging of tokens or auth codes. No embedded webviews for sign-in.

EXCLUSIONS
Profile UI, any server changes beyond reading the existing /me, token introspection endpoints.

TESTS
TS: PKCE challenge correctness against RFC 7636 test vector; state mismatch rejected; error/cancel paths; refresh single-flight (concurrent 401s trigger one refresh); sign-out clears memory and calls keychain clear; a grep-style test asserting no use of web storage APIs in src/auth. Rust: callback parser (valid, missing code, error param, wrong path, oversized request), timeout. Integration: dev-web adapter against a mock OIDC server used by Playwright later.

ACCEPTANCE
Unit tests green; Step 0 document complete; MANUAL CHECKLIST (docs/ops/manual-checks.md, to be executed by me and dated): real Google sign-in, app restart stays signed in, sign-out requires re-login, network offline during refresh handled, revoked session rejected by API.

VERIFY
npm test; cargo test; cargo clippy -D warnings; `grep -rn "localStorage\|sessionStorage\|indexedDB\|document.cookie" desktop/src` (expect nothing outside tests); UNVERIFIED: live Google flow and keychain on each OS until I run the checklist.

DOCS
docs/security/auth-design.md update (client side); docs/ops/manual-checks.md; CLAUDE.md.

GIT
`feat(desktop): pkce loopback sign-in and keychain session`, `docs(security): idp verification notes`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 3.3 — Profiles, data export and account deletion
**Depends on:** 3.1.

```text
OBJECTIVE
Implement profile upsert, full data export, and account deletion with the controlled immutable-table bypass, plus per-module export/delete hooks.

CONTEXT
MVP_PLAN §24.3, §25 (me endpoints), §27, O8. Direction validation depends on taxonomy (4.1), so for now `direction_key` is accepted as nullable and validated later.

INSPECT FIRST
docs/MVP_PLAN.md §25-§27; identity/, core/ownership.py; migration 0001; ../PIS-main/services/privacy.py (idea only).

IMPLEMENT
1. profiles: schemas (display_name 1-80 chars, branch <=80, graduation_year 2000-2100, cgpa 0-10 with <=2 decimals or null), `PUT /me/profile`, GET via /me.
2. core/hooks.py: registry where each module registers `export_user_data(session, user_id) -> dict` and `delete_user_data(session, user_id)`. profiles and audit register now.
3. privacy: `GET /me/export` (rate-limited; JSON grouped by module; excludes secrets), `DELETE /me` requiring body {"confirm":"DELETE"}; executes in one transaction with `SET LOCAL nexgauge.allow_user_delete='on'`, calls all delete hooks, deletes the user, writes an audit event containing no personal data.
4. Import-linter contract: engine/snapshots/recommendations must not import profiles' cgpa (module-level contract) - enforce what is enforceable now and document the rest.

CONSTRAINTS
No soft delete. No emails in audit events. Hooks are the only way privacy reaches other modules.

EXCLUSIONS
Content/evidence tables (their prompts register hooks), UI.

TESTS
Profile validation boundaries; upsert idempotence; second user cannot see/alter the first; export contains the user's rows and nothing from another user; deletion removes user+profile and records an audit event; deletion with wrong confirm -> 422; deleted user's token no longer provisions old data (a fresh empty user is created, assert none of the old rows return); hook registry test with a fake module.

ACCEPTANCE
Ownership matrix started (tests parameterized so later endpoints add rows); all tests green.

VERIFY
pytest -q; lint-imports; ruff; mypy.

DOCS
docs/domain/api-contract.md updates if you changed anything (list diffs); docs/security/privacy.md (what is collected, exported, deleted).

GIT
`feat(profiles): profile api`, `feat(privacy): export, deletion and module hooks`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

---

## PHASE 4 — Skills and evidence

### Prompt 4.1 — Content system and taxonomy
**Depends on:** 3.3.

```text
OBJECTIVE
Build the versioned content system (YAML -> validated models -> database) and expose the taxonomy and career directions.

CONTEXT
MVP_PLAN §15 (taxonomy, directions, evolution), §24 (content tables), O12. Content is data: immutable once published, versioned in content_versions.

INSPECT FIRST
docs/domain/content-schemas.md; content/taxonomy/1.0/*; docs/MVP_PLAN.md §15.4, §24; core/db.py.

IMPLEMENT
1. Migration 0002: content_versions, skills, skill_mappings, directions, direction_targets (as §24.1; skills.key never reused; CHECK level 1-3).
2. taxonomy/content_models.py: Pydantic models for the YAML; loader with strict validation (unknown keys rejected).
3. CLI `python -m nexgauge.content validate` (no DB) and `python -m nexgauge.content sync` (idempotent: publishing the same version with an identical checksum is a no-op; same version with a different checksum is an ERROR; new version appends).
4. taxonomy/service + router: `GET /api/v1/taxonomy`, `GET /api/v1/directions` (authenticated).
5. profiles: validate `direction_key` against the current directions; `PUT /me/profile` rejects unknown keys.
6. Register nothing for export/delete (content is not user-owned).

CONSTRAINTS
Never edit a published version in place. No admin UI. Labels may be updated only via a new content version.

EXCLUSIONS
Question bank, rubric, ruleset, templates (their prompts), evidence.

TESTS
Validator: duplicate skill keys, unknown dimension, target referencing missing skill, level out of range -> clear errors. Sync: first publish; idempotent re-run; checksum mismatch error; appending version 1.1 with an extra skill leaves 1.0 rows intact (this is the evolution test). Endpoints: auth required; shape matches schema; direction validation in profile PUT.

ACCEPTANCE
12 skills / 4 dimensions / 2 directions load; CI runs `content validate`; evolution test passes.

VERIFY
python -m nexgauge.content validate; sync against local DB twice; pytest -q; alembic check.

DOCS
docs/ops/content.md (how to author, validate, publish, and why published versions are immutable).

GIT
`feat(content): versioned content loader and taxonomy tables`, `feat(taxonomy): taxonomy and directions endpoints`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 4.2 — Evidence domain model and declarations
**Depends on:** 4.1.

```text
OBJECTIVE
Implement evidence_items, evidence_skill_links, freshness policy, the evidence read API, and self-declarations.

CONTEXT
MVP_PLAN §16 (classes, fields, windows, status), §25 (evidence and declarations endpoints), F2.

INSPECT FIRST
docs/MVP_PLAN.md §16, §25; docs/domain/domain-model.md; core/hooks.py; taxonomy/.

IMPLEMENT
1. Migration 0003: evidence_items, evidence_skill_links per §16.2/§24 (CHECKs on strength_class, source_type, evaluation_status, relation; indexes as listed; supersedes_id self-FK).
2. evidence/policy.py: freshness windows as named constants in ONE module whose docstring says "proposed, unvalidated"; function `fresh_until(strength_class, collected_at)`; `is_fresh(item, now)` using the injected clock.
3. evidence/service: `add_evidence(...)` (append-only; supersede by passing the previous id; never mutate except evaluation_status/last_verified_at in explicitly named functions), query helpers, per-skill current-evidence view excluding superseded.
4. Declarations: `GET/PUT /me/declarations` (bulk upsert of levels none/beginner/intermediate/advanced for known skills) stored as `declared` evidence; a new declaration supersedes the old one.
5. Evidence API: `GET /evidence` (filters skill, strength_class, status, include_superseded; cursor pagination) and `GET /evidence/{id}` (owned-or-404).
6. Register export/delete hooks.

CONSTRAINTS
Evidence rows are never deleted except via the deletion hook and the disconnect-with-delete path (4.7). No derived values stored as evidence. Declared evidence never carries a level beyond the declared enum.

EXCLUSIONS
Producing evidence from attempts/GitHub/projects (later prompts), capability computation (Phase 5).

TESTS
Freshness boundaries (exactly at the window edge); superseding keeps history and hides from current; declaration upsert supersedes; unknown skill key rejected; pagination stability with equal timestamps (keyset on created_at,id); ownership 404 matrix rows added; export includes evidence; deletion removes it.

ACCEPTANCE
All tests green; endpoints appear in the OpenAPI snapshot and generated TS types (update both); import-linter clean.

VERIFY
pytest -q; alembic check; export_openapi + gen:api no-diff after commit.

DOCS
docs/domain/api-contract.md and engine-spec "inputs" section updated if names changed.

GIT
`feat(evidence): evidence items, links and freshness policy`, `feat(evidence): declarations and evidence api`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 4.3 — Item bank import and attempt lifecycle
**Depends on:** 4.2.

```text
OBJECTIVE
Implement the assessment item bank (schema, validator, importer) and the attempt lifecycle (create/resume, autosave, abandon) WITHOUT scoring.

CONTEXT
MVP_PLAN §17.1-§17.3, §24 (assessment_items, assessment_attempts, attempt_items), §26.3 (answer keys never leave the server before submit). Modules = dimensions PF, BE, DB, SE.

INSPECT FIRST
docs/MVP_PLAN.md §17; docs/domain/content-schemas.md; content/question_bank/ (empty); taxonomy/; evidence/.

IMPLEMENT
1. Migration 0004: assessment_items, assessment_attempts, attempt_items (partial unique: one in_progress attempt per user+module).
2. Bank YAML schema and validator: kinds single/multi/exact; per skill-level group exactly 3 items with at most 1 `single`; every skill in a module has both levels; answer_key shape per kind; explanation required; duplicate stems rejected; item ids stable. `content sync` publishes banks as immutable versions.
3. Provide TWO sample items per kind in content/question_bank/dev-fixtures/ (clearly marked NOT for release) for tests; do not author the real bank here.
4. Item selection: for a new attempt, per skill-level pick 3 items, preferring items not seen in the user's previous attempts of this module; set `repeated_items` if any repeat is used; selection is deterministic given (user, module, attempt count) so tests are stable.
5. Endpoints: `GET /assessment-modules` (status, last submitted result summary, cooldown end), `POST /assessment-modules/{key}/attempts` (create or resume; 24 h cooldown after a submitted attempt -> 409 with cooldown end), `PUT /attempts/{id}/responses/{item_id}` (only in_progress; validates response shape against item kind), `GET /attempts/{id}` (items WITHOUT answer_key or explanation while in_progress), `GET /attempts`.
6. Serializers use separate response models that cannot contain answer keys (structural guarantee, plus a test).

CONSTRAINTS
No scoring in this prompt. Keys and explanations never appear in any in_progress response. Autosave is idempotent.

EXCLUSIONS
Submit endpoint (4.4), UI, the real question bank (4.5).

TESTS
Validator negative cases (each rule); selection determinism and repeat flagging; cooldown 409; resume returns same items; response shape validation per kind; PUT after submit/abandon -> 409; leak test: serialize attempt in every status and assert no `answer_key` or `explanation` key anywhere in the JSON (recursive); ownership 404 rows.

ACCEPTANCE
Tests green; fixtures bank validates; real-bank directory still empty; OpenAPI + TS types regenerated.

VERIFY
pytest -q; python -m nexgauge.content validate; gen:api no-diff.

DOCS
docs/ops/content.md (bank authoring rules and the guess-probability rationale from §17.1).

GIT
`feat(assessments): item bank schema, validator and importer`, `feat(assessments): attempt lifecycle api`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 4.4 — Scoring, per-skill results and assessed evidence
**Depends on:** 4.3.

```text
OBJECTIVE
Implement attempt submission: server-side scoring, immutable per-skill results, and emission of `assessed` evidence.

CONTEXT
MVP_PLAN §17.2 (thresholds: level 1 met when l1_correct >= 2 of 3; level 2 requires level 1 and l2_correct >= 2; fewer than 3 answered per level = insufficient for that level), §16, §24.3.

INSPECT FIRST
docs/MVP_PLAN.md §17.2, §24.3; docs/domain/engine-spec.md (assessed inputs); assessments/*; evidence/service.

IMPLEMENT
1. Migration 0005: attempt_results (+ immutable trigger).
2. Pure scoring functions (no DB): score_item(kind, answer_key, response) for single/multi(all-or-nothing)/exact(normalized: trim, case-fold, collapse whitespace; regex form per schema), and `result_for_skill(l1, l2)` implementing §17.2. Thresholds read from the ruleset constants module (create `assessments/constants.py` with the "proposed, unvalidated" docstring; the real ruleset file arrives in 5.1 - do not duplicate values later: 5.1 will move them).
3. `POST /attempts/{id}/submit`: one transaction: score all served items (unanswered = incorrect for scoring but counted as not answered for insufficiency), write attempt_results, mark submitted, emit one `assessed` evidence item per skill (superseding the previous assessed item for that skill) linked to the skill with level_hint = level_reached, `last_verified_at` = submit time; idempotent on repeat submit (returns the same result, no duplicate evidence).
4. Response: per-skill results plus per-item correctness and explanations (only after submit).
5. `GET /attempts/{id}` after submit includes explanations.

CONSTRAINTS
Scoring happens only on the server. Evidence emission only inside the submit transaction. attempt_results immutable.

EXCLUSIONS
Capability states (engine), UI.

TESTS
Table-driven scoring tests per kind (including whitespace/case and multi-select partial = wrong); boundary: exactly 2/3 passes, 1/3 fails; insufficient when <3 answered; level combinations 0/1/2; submit twice -> same evidence count; second attempt supersedes first assessed evidence for the skill and the first remains visible with include_superseded; leaks: explanations absent before submit; ownership rows; attempt_results UPDATE rejected.

ACCEPTANCE
All tests green; submit never partially commits (inject a failure mid-transaction and prove rollback).

VERIFY
pytest -q; mypy; lint-imports.

DOCS
docs/domain/engine-spec.md: confirm assessed-evidence fields; ADR if you deviated.

GIT
`feat(assessments): scoring, results and assessed evidence`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 4.5 — Draft the real question bank (owner-gated)
**Depends on:** 4.4. **This is content work. You must review every item and key.** Run one module per session.

```text
OBJECTIVE
Draft assessment items for ONE module (state which: PF, BE, DB, or SE) for owner review. Nothing ships until I mark each item reviewed.

CONTEXT
MVP_PLAN §15.1 (skills and descriptions), §17.1 (18 items per module: 3 skills x 2 levels x 3 items; <=1 `single` per group; kinds single/multi/exact). Level 1 = apply basic concepts correctly; level 2 = realistic scenarios incl. trade-offs and failure cases. Guessing resistance matters.

INSPECT FIRST
content/taxonomy/1.0; docs/domain/content-schemas.md; docs/ops/content.md; the dev-fixtures items (for format).

IMPLEMENT
1. content/question_bank/1.0/<module>.yaml with 18 items, each with: stable id, skill_key, level, kind, stem, options (where applicable), answer_key, explanation (why the answer is right AND why the best distractor is wrong), and `review: pending`.
2. A review sheet docs/content-review/<module>.md listing each item with: the stem, the key, and a one-line "what misconception does the best distractor test" - so I can review quickly.
3. Self-check pass: for each item, state in the review sheet whether the answer is unambiguous, whether it depends on a specific library/version, and whether it can be answered by pattern-matching without understanding. Flag weak items instead of hiding them.

CONSTRAINTS
- Language-neutral or Python/SQL/HTTP-centric content only where the skill requires it; state the assumed language per item.
- No trick questions, no trivia, no questions whose answer changed recently.
- Do not set `review: reviewed` yourself. Do not publish (`content sync`) these files.
- Do not copy questions from existing question banks, books or sites.

EXCLUSIONS
Other modules, any code changes (except fixing validator bugs you discover - report them instead).

TESTS
`python -m nexgauge.content validate` must pass on the module; show the output. Also run the validator's guess-probability check if it exists, otherwise report the per-group composition.

ACCEPTANCE
18 items; validator passes; review sheet complete with honest flags; zero items marked reviewed.

VERIFY
validate output; count items by kind/level/skill.

DOCS
docs/ops/content.md: record the review status table (module, items, reviewed count).

GIT
`feat(content): draft <module> question bank (pending review)`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

After each module run, **you** review the sheet, fix or delete weak items, change `review: pending` to `reviewed`, and only then allow the validator to publish it. Recommended order: DB, BE, PF, SE. The release gate is that PF, BE, DB and SE are all `reviewed` (§38).

### Prompt 4.6 — GitHub client, connection and inline sync
**Depends on:** 4.2.

```text
OBJECTIVE
Implement the GitHub adapter (public data), connection management, and the inline sync that records runs and typed observations.

CONTEXT
MVP_PLAN §28 (sync algorithm and failure codes), §26.3 (SSRF, timeouts), O4 (optional server token), §17.6 (8 repos, tree-based signals). Observations only here; evidence derivation is 4.7.

INSPECT FIRST
docs/MVP_PLAN.md §28; ../PIS-main/ingest/github_api.py and tests/test_github_api.py (learn the failure cases; do not copy code); evidence/, core/ratelimit.py.

IMPLEMENT
1. Migration 0006: integration_connections, sync_runs, source_observations (constraints per §24.1; partial unique indexes).
2. integrations/github_client.py using httpx: fixed base URL api.github.com; connect timeout 3 s, read 10 s; bounded retries (<=2) only for timeouts/5xx; optional token from settings via Authorization header; rate-limit detection (403/429 with remaining=0 or Retry-After) -> typed error; username regex `^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$`; list repos (type=owner, sort=pushed, non-fork, max 8) and fetch git trees (handle `truncated`, empty repos 409).
3. Typed observation payloads (Pydantic) with `payload_version`.
4. Endpoints: `GET /integrations`, `PUT /integrations/github`, `DELETE /integrations/github?delete_data=` (delete path completed in 4.7), `POST /integrations/github/sync` (inline, overall deadline 25 s, 409 if running, 429 within 15-minute cooldown), `GET /sync-runs`, `GET /sync-runs/{id}`.
5. Sync: commit the run row first; write observations in a second transaction; finalize in `finally`; partial results kept and run marked `partial`; a failed sync never deletes earlier observations; safe error codes `github_user_not_found|github_rate_limited|github_unavailable|github_malformed`.
6. Register export/delete hooks.

CONSTRAINTS
Never log usernames or tokens. Never send the server token to clients. No GraphQL, no commit-count scraping, no LeetCode. Do not fetch any user-supplied URL.

EXCLUSIONS
Signal -> evidence mapping (4.7), UI.

TESTS
respx fixtures (sanitized recorded-style JSON): happy path; 404; rate limited with Retry-After; 5xx then success (retry); timeout; malformed JSON; truncated tree; empty repo; fork filtering; max-8 cap; deadline exceeded -> partial. Concurrency: second sync while running -> 409 (use two sessions). Cooldown -> 429. Run row exists even when the process fails after committing it. Username regex fuzz cases. Ownership rows.

ACCEPTANCE
All tests green with no real network calls (assert respx blocks unmatched requests). One OPTIONAL manual live run documented as a command (I run it): a script `backend/scripts/live_github_check.py <username>` printing only counts.

VERIFY
pytest -q; ruff; mypy; lint-imports. UNVERIFIED: live GitHub behavior until I run the script.

DOCS
docs/domain/integration-github.md (algorithm, failure codes, rate-limit math: calls per sync <= 1 + 8; why the languages endpoint and commit counts were dropped).

GIT
`feat(integrations): github client and typed observations`, `feat(integrations): connection and inline sync api`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 4.7 — Signals to evidence, provenance, disconnect-and-delete
**Depends on:** 4.6.

```text
OBJECTIVE
Turn observations into `observed_signal` evidence with provenance and freshness, and complete the disconnect-with-delete path.

CONTEXT
MVP_PLAN §17.6 (signals and mapping), §16 (fields), §27 (disconnect delete). Signals: repo_has_ci, repo_has_tests, repo_has_dockerfile, repo_has_migrations, repo_uses_language. Mapping: CI/Dockerfile -> SE.delivery; tests -> SE.testing; migrations -> DB.modeling; language -> PF.core_constructs.

INSPECT FIRST
docs/MVP_PLAN.md §16, §17.6, §27; integrations/*; evidence/*; docs/domain/engine-spec.md (signal inputs).

IMPLEMENT
1. integrations/signals.py: PURE function tree-listing -> signals, with versioned detection rules: workflow files under `.github/workflows/*.yml|yaml`; test detection (directories `test|tests|__tests__|spec` or files `test_*.py`, `*_test.go`, `*.test.(ts|tsx|js)`, `*.spec.*`); `Dockerfile`/`*.Dockerfile`; migrations (`migrations/`, `alembic/`, `db/migrate/`, or `schema.sql`); language by file extension from a small fixed table.
2. The signal->skill map lives in a versioned content file (content/rules/signal-map-1.0.yaml) loaded and validated like other content.
3. After a successful/partial sync, in one transaction: for each (repo, signal) create an `observed_signal` evidence item (payload: repo full name, example path, rule version), link to skills, supersede the previous item for the same (repo, signal); signals no longer present are superseded by an "absent" marker only if the tree was fully read (otherwise leave as is and mark stale by time).
4. Provenance: each item records source_type github_signal, origin_id = observation id, sync_run id in payload, collected_at, last_verified_at.
5. `DELETE /integrations/github?delete_data=true`: remove observations, runs' observations and observed_signal evidence for the user (inside the allowed deletion path); `delete_data=false` keeps them and marks the connection disconnected.

CONSTRAINTS
Signals never create `declared` or `assessed` evidence. Never infer authorship or quality. The UI copy text for signals is part of the content (store in explanation templates in 5.x, not hard-coded).

EXCLUSIONS
Capability derivation, UI.

TESTS
Pure-function table tests for every detection rule including near-misses (a file named `contest.py`, a folder `latest/`); tree truncated -> no "absent" markers; re-sync supersedes; signal map validator; disconnect delete removes exactly the expected rows and no other user's; export includes signals.

ACCEPTANCE
Fixture sync -> expected evidence items appear in GET /evidence with correct links; tests green.

VERIFY
pytest -q; validate content; gen:api no-diff.

DOCS
docs/domain/integration-github.md: signals section with detection rules and known false positives/negatives.

GIT
`feat(integrations): signal detection and observed evidence`, `feat(integrations): disconnect with data removal`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 4.8 — Project submissions and deterministic criteria verification
**Depends on:** 4.7.

```text
OBJECTIVE
Implement project submission, criterion claims with pointers, and verification (deterministic D and heuristic H) producing `evaluated_artifact` evidence.

CONTEXT
MVP_PLAN §17.5 (the rubric table, pinned SHA, owner check, ceiling rule), §26.3 (SSRF), §28 (project verification). Rubric file: content/rubrics/project-1.0.yaml (create from §17.5).

INSPECT FIRST
docs/MVP_PLAN.md §17.5, §24, §25; integrations/github_client.py; evidence/service; docs/domain/content-schemas.md.

IMPLEMENT
1. Migration 0007: project_submissions, project_criteria_results.
2. Rubric content + validator (criterion key, skill, level, method D|H, check type and parameters).
3. Repo URL parser accepting only `https://github.com/<owner>/<repo>` (optional `.git`, trailing slash); everything else 422.
4. `POST /projects`: resolve default branch and pin the head SHA via API; compare repo owner (case-insensitive) with the connected GitHub username; `owner_verified` stored. No connection -> 409 with a clear code.
5. `GET /rubrics/project`; `PUT /projects/{id}/claims` (criterion claims with pointer path + optional line range; paths normalized, no `..`, length-bounded).
6. `POST /projects/{id}/evaluate` (<=25 s; rate-limited): for each claimed or auto-checkable criterion run the check at the pinned SHA and store `outcome` + `detail` (e.g., counts, matched line numbers). Checks: PRJ-VC-2 commit count by owner; PRJ-VC-3 merged PR from non-default head branch; PRJ-CI-2 workflow file exists; PRJ-CI-3 latest completed default-branch run succeeded AND Dockerfile exists; PRJ-TEST-2 pointer file exists + >=3 test cases by language pattern; PRJ-TEST-3 workflow runs a test command (pattern) AND latest run succeeded; PRJ-DB-2 pointer to schema/model file with >=2 table definitions and a foreign-key construct; PRJ-TXN-2 transaction construct pattern; PRJ-API-2 >=3 route handlers by framework pattern.
7. If `owner_verified` is false: every outcome is `unverifiable_ownership` and no evidence is emitted.
8. On verified outcomes emit `evaluated_artifact` evidence per skill (superseding older), with `method` D or H in the payload, `level_hint` = criterion level, `last_verified_at` = check time. Heuristic evidence is flagged `heuristic=true`.
9. `GET /projects`, `GET /projects/{id}`, `DELETE /projects/{id}` (removes its criteria results; evidence items from it are superseded/marked rejected, not silently deleted); register export/delete hooks.

CONSTRAINTS
File contents are processed in memory; persist only outcomes, counts and line numbers - never source text. The server never fetches `deployed_url`. Level-3 attestation only from D criteria. Do not run or clone repositories; API calls only.

EXCLUSIONS
Reviewer flow, LLM review, running user code, cloning, UI.

TESTS
Per-criterion table tests with respx fixtures (pass, fail, near-miss, API error, rate limit, truncated, binary file, huge file skipped with a size cap); owner mismatch path; pointer traversal attempts; pinned SHA is used (assert requests carry the SHA, not the branch); evidence emitted only for verified outcomes; D vs H flag; re-evaluate supersedes; ownership rows; no-source-persisted test (scan DB rows for a sentinel string present in a fixture file).

ACCEPTANCE
All tests green offline; `backend/scripts/live_project_check.py` documented for my manual live check; OpenAPI + types regenerated.

VERIFY
pytest -q; mypy; lint-imports; UNVERIFIED: live GitHub until I run the script.

DOCS
docs/domain/project-evidence.md (each check, its known false positives/negatives, why H never reaches proficient).

GIT
`feat(projects): submissions and rubric`, `feat(projects): deterministic and heuristic criterion verification`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

---

## PHASE 5 — Intelligence engine

### Prompt 5.1 — Engine core: capability, evidence status, confidence
**Depends on:** 4.4, 4.7, 4.8 (needs the evidence classes) and 0.3 (engine-spec).

```text
OBJECTIVE
Implement the pure engine that turns per-skill evidence inputs into capability, evidence status and confidence (rules R1-R9, §16.4, §17.4), including insufficient-evidence, stale and conflict handling.

CONTEXT
MVP_PLAN §15.2, §16.3-§16.4, §17.2-§17.4. docs/domain/engine-spec.md has worked examples that become golden fixtures. The engine imports ONLY the standard library and its own dataclasses (import-linter enforced). Time is passed in.

INSPECT FIRST
docs/MVP_PLAN.md §16.4, §17.4; docs/domain/engine-spec.md; assessments/constants.py and evidence/policy.py (constants will move into a ruleset module); the evidence and attempt_results models (to design the input dataclasses; the engine must not import them).

IMPLEMENT
1. backend/src/nexgauge/engine/: dataclasses `SkillInputs` (declared level, signals with collected_at, assessed result with level + submitted_at + repeated flag, artifact attestations with level/method/verified_at/heuristic), `EngineInputs` (skills, direction targets, now, versions), `SkillResult` (capability, evidence_status, confidence, ceiling, rule_ids, evidence_refs, notes such as `calibration_declared_above_demonstrated`).
2. content/rules/ruleset-1.0.yaml (thresholds: l1/l2 pass counts, min answered per level, freshness windows) loaded and validated; MOVE the constants out of assessments/constants.py and evidence/policy.py into one source of truth and update their users in the same change (small, mechanical, tested).
3. engine/evaluate.py: pure `evaluate_skill(inputs, ruleset, now)` implementing R1-R9 exactly as the table: precedence, staleness per class, conflict detection, `proficient` only when A=2 and a fresh verified D level-3 attestation exists, heuristic attestations never support level 3, confidence table, ceiling computed from the rubric/skill metadata (loaded as data, e.g., which skills have D level-3 criteria).
4. Calibration note when declared level exceeds the established level by >= 1 (declared mapping beginner=1, intermediate=2, advanced=3 for comparison only).
5. Determinism: sorted outputs; no dict-order or clock dependence.

CONSTRAINTS
No DB, no FastAPI, no logging of inputs, no randomness. CGPA is not a field of any engine dataclass (test asserts the dataclass field names).

EXCLUSIONS
Gap analysis (5.2), recommendations (5.3), persistence (5.4).

TESTS
Golden fixtures (JSON in backend/tests/engine/golden/) for every rule R1-R9 and every worked example in engine-spec, plus: stale boundary (exact window edge), conflict (A<=1 with C>=2 -> lower level, status conflicting, confidence low), repeated-items attempt flagged, signals-only -> `indicated`/`insufficient`, signals never change an established capability, declared-only never exceeds `declared_only`. Property tests (hypothesis): determinism, permutation-invariance of evidence lists, adding signals/declarations never changes established capability, removing all evidence yields not_assessed, output never contains NaN/None for required fields. Mutation sanity: temporarily change one threshold and show the right golden test fails (report, do not commit).

ACCEPTANCE
Engine line coverage >= 95% (set the floor in CI for the engine package); mypy strict clean on engine/; import-linter proves engine imports only stdlib.

VERIFY
pytest backend/tests/engine -q --cov=nexgauge.engine --cov-fail-under=95; mypy; lint-imports.

DOCS
engine-spec.md: mark each rule "implemented + golden-tested"; ADR for moving constants.

GIT
`refactor(content): single source for ruleset constants`, `feat(engine): capability, status and confidence evaluation`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 5.2 — Gap analysis against career directions
**Depends on:** 5.1.

```text
OBJECTIVE
Add pure gap analysis (G1-G4) and ceiling-aware explanations to the engine.

CONTEXT
MVP_PLAN §15.3, §17.7-§17.8. Gaps are computed only for established capabilities; unestablished => `unknown`, never a gap. Explanation templates are content (content/explanations/), keyed by rule id.

INSPECT FIRST
engine/*; docs/MVP_PLAN.md §17.7, §17.8; content/explanations/ (empty); engine-spec G-rules.

IMPLEMENT
1. engine/gaps.py: `analyze_gap(result, target, criticality)` -> gap_status (met|gap|unknown|unreliable), gap_size, `target_exceeds_ceiling` flag (target above the skill's ceiling is reported, not silently clamped).
2. Explanation templates content: one template per rule id R1-R9 and per gap status; placeholders only from a whitelist (skill label, level names, dates, counts); validator rejects unknown placeholders and any template missing for a rule id.
3. engine/explain.py: pure rendering of structured explanation (rule ids + parameters) into text; the structured form is what gets stored; rendered text is for display and for tests.
4. Wording rules (validator-checked where practical): no probability/hiring language; neutral phrasing for calibration notes; states what evidence could change the result and the ceiling.

CONSTRAINTS
No scores or percentages. Explanations never mention CGPA. Rendering is deterministic.

EXCLUSIONS
Recommendations, persistence, UI.

TESTS
Golden gap cases (each of G1-G4, target above ceiling, unknown never gap); template coverage test (every rule id has a template); placeholder whitelist negative test; banned-word test over all templates (e.g., "predict", "chance", "likely to be hired", "score"); property: gap_size >= 0 and only present when status == gap.

ACCEPTANCE
Tests green; the sample explanation in §17.7 can be reproduced by a golden test.

VERIFY
pytest backend/tests/engine -q; content validate.

DOCS
engine-spec.md G-rules and explanation section marked implemented.

GIT
`feat(engine): gap analysis`, `feat(content): explanation templates`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 5.3 — Recommendation selection and templates
**Depends on:** 5.2.

```text
OBJECTIVE
Implement deterministic recommendation selection and prioritization from skill results and gaps, with authored templates and machine-checkable completion rules.

CONTEXT
MVP_PLAN §18 (types, fixed priority order, max 5 active, required fields). Templates are content (content/recommendations/1.0/*.yaml). A recommendation is never worded as an outcome promise.

INSPECT FIRST
docs/MVP_PLAN.md §18; engine/*; docs/domain/engine-spec.md; content/explanations/.

IMPLEMENT
1. Template schema: key (skill_key, type, from_state, to_level), problem, action, expected_outcome, completion_rule (structured: e.g. {kind: attempt_establishes_skill, module, skill} | {kind: skill_level_at_least, skill, level, requires_new_evidence: true} | {kind: new_fresh_strong_evidence, skill}), plus `effort_hint` text. Validator: every referenced skill exists; every `close_gap` template targets a level the skill's ceiling allows; banned-word check.
2. Author templates for the 12 skills: assess_first (4 module-level texts), close_gap for 1->2 and 0->1 per skill, `SE.*` working->proficient where ceilings allow (use the §18 example wording for SE.testing as a model), reverify, resolve_conflict, corroborate. Mark each template `review: pending` for me to proofread; the validator allows publishing only reviewed ones.
3. engine/recommend.py: pure selection per §18 order: (1) assess_first core, (2) close_gap core by larger gap, (3) resolve_conflict, (4) reverify, (5) supporting assess_first/close_gap, (6) corroborate; tie-break by taxonomy order; cap 5 active, rest backlog (active=false); each output has target skill, problem, evidence refs, `prioritization_reason` (rendered from a template referencing the order rule), action, expected outcome, completion rule.

CONSTRAINTS
Deterministic, no randomness, no LLM. Do not recommend anything for skills with gap status met/unknown-and-supporting beyond the corroborate rule. Never recommend improving a skill above its ceiling.

EXCLUSIONS
Persistence, progress tracking (5.5), UI.

TESTS
Golden scenarios: new user (all unknown) -> assess_first for core skills first, max 5 active; mixed user; stale; conflict; all targets met -> empty active list with an explicit "no gaps" result; ordering ties; ceiling-respecting; every template renders with all placeholders; completion rules validate against a schema.

ACCEPTANCE
Tests green; for 3 scenarios I can read the output and agree with the order.

VERIFY
pytest backend/tests/engine -q; content validate.

DOCS
engine-spec.md recommendation section implemented; docs/ops/content.md template review status.

GIT
`feat(engine): recommendation selection`, `feat(content): recommendation templates (pending review)`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 5.4 — Immutable snapshots and snapshot API
**Depends on:** 5.3.

```text
OBJECTIVE
Orchestrate input gathering, call the engine, persist immutable snapshots, and expose the snapshot API.

CONTEXT
MVP_PLAN §19.1, §24 (snapshot tables, triggers, deletion bypass), §25 (snapshot endpoints), §20 (request path). Idempotency by inputs_digest.

INSPECT FIRST
docs/MVP_PLAN.md §19, §24, §25; engine/*; evidence/, assessments/, projects/, taxonomy/, profiles/ (only to confirm CGPA is NOT read); core/db.py; migration conventions.

IMPLEMENT
1. Migration 0008: assessment_snapshots, snapshot_skill_results, snapshot_evidence_refs, recommendations (immutable triggers on all four; deletion allowed only with the nexgauge.allow_user_delete setting).
2. snapshots/inputs.py: the ONLY place that reads DB state and maps it to EngineInputs. It must not import or read profiles.cgpa. Canonical JSON serialization of the inputs (sorted keys, ISO timestamps, stable ordering) -> SHA-256 `inputs_digest`.
3. snapshots/service.generate(user_id): requires profile with a direction; gathers inputs; evaluates; if the latest snapshot has the same digest AND same content versions AND same engine version -> return it (HTTP 200) else persist everything in one transaction (HTTP 201).
4. Endpoints: `POST /snapshots`, `GET /snapshots` (cursor), `GET /snapshots/{id}`, `GET /snapshots/{id}/skills/{skill_key}`, `GET /recommendations?snapshot=&active=` (defaults to latest). Denormalize skill labels and targets into rows.
5. Register export/delete hooks (export includes snapshots; delete uses the bypass).
6. `backend/scripts/verify_snapshot.py <id>`: recomputes the engine from the stored inputs (store the canonical inputs JSON on the header) and checks digest + outputs identical - a reproducibility proof.

CONSTRAINTS
Never UPDATE snapshot tables. No computation in routers. No partial snapshot (single transaction).

EXCLUSIONS
Comparison (5.5), progress (5.5), UI.

TESTS
Snapshot generation end-to-end from DB fixtures (assessment submitted, signals, project); idempotency (same inputs -> same row, 200); changing only CGPA or display_name leaves digest unchanged; adding evidence changes the digest; triggers reject UPDATE and DELETE; deletion hook removes snapshots for that user only; verify_snapshot reproduces; rollback on injected failure leaves no partial rows; unauthenticated/foreign access -> 401/404 matrix rows; direction missing -> 409 with code.

ACCEPTANCE
All tests green; reproducibility script output shown; OpenAPI + types regenerated.

VERIFY
pytest -q (full); lint-imports; alembic check; gen:api no-diff.

DOCS
docs/domain/snapshots.md (digest definition, immutability, reproducibility).

GIT
`feat(snapshots): immutable snapshot tables`, `feat(snapshots): generation, digest and api`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 5.5 — Historical comparison and recommendation progress
**Depends on:** 5.4.

```text
OBJECTIVE
Implement comparison of two snapshots (§19.3) and the recommendation progress event log with auto-verification.

CONTEXT
MVP_PLAN §19.2-§19.3, §18 (completion rules). Improvement is claimed only from NEW strong evidence under comparable versions; GitHub signals are never improvement.

INSPECT FIRST
docs/MVP_PLAN.md §18, §19; snapshots/*; engine-spec comparison section; recommendations table.

IMPLEMENT
1. Migration 0009: recommendation_progress (append-only trigger).
2. engine/compare.py (pure): inputs two stored snapshots' skill rows plus the evidence ids behind them and attempt `repeated_items` flags; outputs per-skill labels improved | regressed | status_changed | confidence_changed | new_evidence_only | not_comparable (with reason) plus counts of new evidence by class and a list of version differences.
3. `GET /snapshots/compare?from=&to=` (both owned; from must be earlier); response includes recommendations completed between the dates split into marked_done vs auto_verified.
4. progress: `POST /recommendations/{id}/progress` {event: started|marked_done|dismissed|reopened, note?}; state machine validation (e.g., cannot mark_done a dismissed one without reopen); events append-only.
5. Auto-verification: after each snapshot generation, for every open/in_progress/marked_done recommendation of the user, evaluate its completion_rule against the new snapshot (and its evidence ids) and write `auto_verified` events when satisfied by NEW evidence (not evidence that already existed at recommendation time).

CONSTRAINTS
No UPDATE of recommendations. `marked_done` never changes a skill state. `auto_verified` is written only by the system.

EXCLUSIONS
UI, notifications.

TESTS
Compare golden cases: improved with new assessed evidence; same level new evidence -> new_evidence_only; level up via repeated items -> not labelled improved; version mismatch -> not_comparable (no deltas); skill only in one snapshot; regression labelled with its cause; GitHub-signal-only change -> new_evidence_only. Progress: valid and invalid transitions; auto_verified only for new evidence; a user cannot post progress for another user's recommendation (404); API rejects `auto_verified` from clients.

ACCEPTANCE
All tests green; a scripted two-snapshot scenario (module retake + project verification) shows the expected labels; types regenerated.

VERIFY
pytest -q; mypy; lint-imports; gen:api no-diff.

DOCS
engine-spec.md comparison section; docs/domain/snapshots.md progress section.

GIT
`feat(engine): snapshot comparison`, `feat(progress): recommendation progress and auto-verification`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

---

## PHASE 6 — Product experience

General rule for all Phase 6 prompts: **the UI renders server output; it computes nothing authoritative.** Every screen needs loading, empty, error, and cold-start ("waking the server") states. Tests use MSW handlers typed from the generated schema. Visual design is a deliberate pass here: use tokens (color, type scale, spacing, radii), a consistent density, and meaning never carried by color alone. You may look at `../PIS-main/docs/design/` for ideas, but build a fresh component set.

### Prompt 6.1 — App shell, design tokens, onboarding
**Depends on:** 3.2, 3.3, 4.1, 4.2.

```text
OBJECTIVE
Build the authenticated app shell, the design token system and base components, and the onboarding flow (profile -> direction -> declarations -> optional GitHub connect).

CONTEXT
MVP_PLAN §6 (steps 1-5), §23. GitHub and declarations are optional; the flow must be completable without them. Onboarding state comes from GET /me (onboarding_completed_at).

INSPECT FIRST
desktop/src/{app,api,auth}; docs/MVP_PLAN.md §6, §23; generated schema types.

IMPLEMENT
1. ui/tokens.css (CSS variables: color roles, type scale, spacing, radius, elevation, focus ring) with light and dark schemes; base components: Button, Card, Badge (text + icon, not color alone), Input, Select, Tabs, Table, Skeleton, EmptyState, ErrorState (maps ApiError.code to friendly copy + retry + request id), Banner.
2. App shell: sidebar navigation (Overview, Evidence, Assessments, Projects, Report, Recommendations, History, Privacy), auth guard, global slow-request banner.
3. Onboarding wizard: profile form (validation mirrors server messages), direction picker showing each direction's target summary and the "reference profile, unvalidated" note, declarations step (levels per skill; clear copy that declarations are claims and do not raise results), GitHub connect step (public username, explains what is and isn't read), finish -> Overview.
4. Mutations via TanStack Query with proper invalidation; server field errors mapped onto form fields.

CONSTRAINTS
No UI library beyond what was approved (ask first; default: none). No client-side business rules. Keyboard accessible from the start.

EXCLUSIONS
Other screens, charts.

TESTS
Component tests for each base component; onboarding: validation errors from server mapped to fields; step navigation; skipping optional steps; error and retry states; sign-out. MSW only.

ACCEPTANCE
A new user can finish onboarding via the UI against the real local backend (record a short screen capture or step list as proof, or mark UNVERIFIED); tests green; typecheck/lint clean.

VERIFY
npm test; npm run typecheck && npm run lint; manual run against docker compose.

DOCS
docs/design/tokens.md (roles, not just values).

GIT
`feat(ui): tokens, base components and app shell`, `feat(onboarding): profile, direction, declarations and github connect`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 6.2 — Evidence explorer and GitHub sync experience
**Depends on:** 6.1, 4.7.

```text
OBJECTIVE
Build the evidence explorer and the GitHub sync UI with honest copy about what signals mean.

CONTEXT
MVP_PLAN §16, §17.6, §25 (evidence, sync endpoints). Evidence classes must be visually and verbally distinct (declared / observed signal / assessed / evaluated artifact).

INSPECT FIRST
desktop/src/features; generated types for /evidence and /integrations; docs/MVP_PLAN.md §16.

IMPLEMENT
1. Evidence list: filters (skill, class, status, include superseded), cursor "load more", badges per class with a one-line meaning on hover/focus, freshness shown as "fresh until"/"stale since", provenance link to the producing sync run/attempt/project.
2. Evidence detail drawer: provenance fields, linked skills, supersession chain.
3. GitHub panel: connection state, "Sync now" with disabled state during cooldown (from the 429 `retry_after`), progress state while the request is in flight (up to ~25 s), run history, safe error code -> friendly text, disconnect (with a clear choice: keep or delete synced data).
4. Copy: "A signal shows that a public repo contains a type of artifact. It does not show that you wrote it well, or at all." (reviewed by you).

CONSTRAINTS
Do not rank, score or aggregate evidence in the UI. No charts.

EXCLUSIONS
Report/skills views.

TESTS
Filter + pagination behavior; each class badge present with accessible name; cooldown handling; failure code mapping for all four sync error codes; disconnect dialog both paths; empty state for a user with no evidence.

ACCEPTANCE
Tests green; with the backend and a recorded-fixture sync I can watch signals appear (mark UNVERIFIED if live GitHub not used).

VERIFY
npm test; typecheck; lint.

DOCS
None beyond copy review notes in docs/design/copy.md.

GIT
`feat(evidence-ui): explorer and detail drawer`, `feat(integrations-ui): github sync panel`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 6.3 — Assessment-taking experience
**Depends on:** 6.1, 4.4, and the reviewed bank from 4.5 for at least one module.

```text
OBJECTIVE
Build the module list and the assessment-taking and results experience.

CONTEXT
MVP_PLAN §17.1-§17.3, §25. Autosave per answer; resume; cooldown messaging; explanations only after submit.

INSPECT FIRST
desktop/src/features; generated types for /assessment-modules and /attempts; docs/MVP_PLAN.md §17.

IMPLEMENT
1. Module list: for each module show skills covered, estimated time, last result summary (levels per skill), cooldown end, "modules not yet published" state.
2. Attempt screen: one question at a time with a progress indicator, kinds single/multi/exact rendered accessibly, autosave on answer (optimistic with error recovery), resume banner, confirm-before-submit showing unanswered count, abandon option.
3. Results: per-skill level reached with plain-language meaning, per-item review with explanations, a note that results feed the next snapshot (no capability claims here beyond the module result).
4. Repeated-items notice if the server flagged it.

CONSTRAINTS
No timers that pressure the user; record nothing client-side beyond UI state; never display or cache answer keys (they won't arrive before submit; assert in tests).

EXCLUSIONS
Report/snapshot views.

TESTS
Autosave failure recovery; resume mid-attempt; keyboard-only completion; multi-select semantics; submit with unanswered items; cooldown 409 message; results rendering for levels 0/1/2 and insufficient.

ACCEPTANCE
I can complete a real module end to end against the local backend using reviewed items; tests green.

VERIFY
npm test; typecheck; lint; manual run (record outcome).

DOCS
docs/design/copy.md additions.

GIT
`feat(assessments-ui): module list and attempt flow`, `feat(assessments-ui): results and explanations`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 6.4 — Project evidence submission experience
**Depends on:** 6.2, 4.8.

```text
OBJECTIVE
Build project submission, claim entry with pointers, evaluation, and results.

CONTEXT
MVP_PLAN §17.5, §25. Ownership check and ceilings must be explained; heuristic vs deterministic must be visible.

INSPECT FIRST
desktop/src/features; generated types for /projects and /rubrics/project; docs/MVP_PLAN.md §17.5.

IMPLEMENT
1. Submit form: GitHub repo URL (client-side format hint only; server validates), title, optional deployed URL (stored text, displayed as plain text; never auto-opened without a click).
2. Claims editor: criteria grouped by skill from GET /rubrics/project; pointer path and optional line range fields where the criterion needs them; D vs H labels with tooltips ("heuristic: checks file shape, not code quality").
3. Evaluate action with in-flight state (up to ~25 s) and per-criterion results: verified / failed / unverifiable (ownership or error) with the stored detail (counts, matched lines) in readable form.
4. Ceiling panel per skill: "Highest level this project can support: working/proficient" and what's missing.
5. Ownership mismatch banner explaining why nothing counted.

CONSTRAINTS
Do not open external URLs automatically. Do not embed repo content.

EXCLUSIONS
Reviewer workflow.

TESTS
Form validation; claims save; evaluate success/partial/failure; ownership mismatch state; D/H labelling; ceiling panel for SE.testing (can reach proficient) vs DB.modeling (cannot).

ACCEPTANCE
Tests green; with recorded fixtures the full submit->evaluate path works in the browser build.

VERIFY
npm test; typecheck; lint.

DOCS
docs/design/copy.md additions.

GIT
`feat(projects-ui): submission and claims`, `feat(projects-ui): evaluation results and ceilings`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 6.5 — Snapshot report: skills, gaps, explanations, uncertainty
**Depends on:** 5.4, 6.1.

```text
OBJECTIVE
Build the report screen that shows per-skill capability, evidence status, confidence, gap and explanation for a snapshot.

CONTEXT
MVP_PLAN §15.2, §17.4, §17.7-§17.8. Unknown must never look like a gap. The sample explanation in §17.7 is the target tone.

INSPECT FIRST
generated types for /snapshots; docs/MVP_PLAN.md §15-§17; docs/design/copy.md.

IMPLEMENT
1. "Generate snapshot" action (handles 200 existing vs 201 new with an explanatory toast), snapshot picker (latest by default).
2. Skill table grouped by dimension: capability badge (with level meaning), evidence status, confidence, target and gap status ("Not assessed yet" for unknown), ceiling note. No bars, gauges or numeric scores.
3. Skill detail panel: rendered explanation text, rule ids (in a "How was this decided?" disclosure), linked evidence with class badges (deep links to the explorer), "what could raise this" list from server data.
4. Header: direction, generated date, content versions, a plain "Limitations" disclosure (reference profile, unproctored assessments, signals are not proof).
5. Calibration note shown neutrally when present.

CONSTRAINTS
Render server fields only; do not recompute levels, gaps or confidence. Do not add colors that imply pass/fail severity without text equivalents.

EXCLUSIONS
Comparison UI, recommendations UI.

TESTS
Rendering tests for every capability value, evidence status and gap status; unknown-not-gap test; explanation disclosure; empty state (no snapshot yet); stale/conflicting presentation; 200-vs-201 toast; a test that fails if a numeric percentage/score string appears in the rendered report.

ACCEPTANCE
Tests green; with a seeded e2e DB the report reproduces the §17.7 example wording.

VERIFY
npm test; typecheck; lint.

DOCS
docs/design/copy.md; update README screenshots later (8.5).

GIT
`feat(report-ui): snapshot report and skill details`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 6.6 — Recommendations and progress tracking
**Depends on:** 6.5, 5.5.

```text
OBJECTIVE
Build the recommendations screen and progress tracking actions.

CONTEXT
MVP_PLAN §18, §19.2. `marked_done` is a claim; only `auto_verified` means evidence moved. At most 5 active; backlog visible.

INSPECT FIRST
generated types for /recommendations and progress; docs/MVP_PLAN.md §18-§19.

IMPLEMENT
1. Active list (ordered) with problem, supporting evidence links, "why this first", action, expected outcome and completion criteria rendered in plain language; backlog collapsed.
2. Actions: start, mark done, dismiss, reopen with optional note; status chips with text; `auto_verified` shown distinctly ("Evidence confirms this").
3. After marking done: prompt to add the evidence that would verify it (links to the relevant module/project screen) and to generate a new snapshot.
4. Empty state "no gaps found against your direction" with an honest note about unknowns.

CONSTRAINTS
No streaks, points, badges or gamification. No promised outcomes in copy.

EXCLUSIONS
Notifications, reminders.

TESTS
Action flows incl. invalid transitions surfaced from server errors; auto_verified display; backlog behavior; empty state; link targets.

ACCEPTANCE
Tests green; scripted run through "mark done -> new evidence -> new snapshot -> auto_verified" works in the browser build with fixtures.

VERIFY
npm test; typecheck; lint.

DOCS
docs/design/copy.md.

GIT
`feat(recommendations-ui): list, actions and progress`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 6.7 — Historical comparison interface
**Depends on:** 6.5, 5.5.

```text
OBJECTIVE
Build the history timeline and the snapshot comparison view.

CONTEXT
MVP_PLAN §19.3. Labels: improved, regressed, status/confidence changed, new evidence only, not comparable (with reason). GitHub changes appear only as "new evidence".

INSPECT FIRST
generated types for /snapshots/compare; docs/MVP_PLAN.md §19.

IMPLEMENT
1. Timeline of snapshots (date, direction, versions, count of established skills as plain counts - no composite).
2. Compare view: choose earlier/later; per-skill rows with before -> after states and the label + reason text; section for new evidence by class; section for recommendations completed (marked done vs verified); version differences disclosure.
3. "Not comparable" and "only in one snapshot" rendered clearly, never as zero or regressed.

CONSTRAINTS
No trend lines or percentage changes. Do not infer improvement client-side.

EXCLUSIONS
Export of comparisons.

TESTS
Each label rendered with its reason; version mismatch -> no deltas displayed; one-snapshot-only skills; earlier/later validation; empty history state.

ACCEPTANCE
Tests green; a two-snapshot e2e fixture displays the expected labels.

VERIFY
npm test; typecheck; lint.

DOCS
docs/design/copy.md.

GIT
`feat(history-ui): timeline and comparison`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 6.8 — Loading, empty, error, cold-start states and accessibility pass
**Depends on:** 6.1-6.7.

```text
OBJECTIVE
Audit and harden every screen for loading, empty, error, offline and cold-start states, and do an accessibility pass.

CONTEXT
MVP_PLAN §14 (accessibility), §32 (frontend errors), §31 (cold starts). 

INSPECT FIRST
All desktop/src/features/*; ui/*; the test files.

IMPLEMENT
1. A table of screens x states (loading, empty, error, offline, cold-start, unauthorized, forbidden, rate-limited) in docs/design/states.md with the actual component used; fix any gap.
2. Cold-start: when the first request exceeds 8 s show a "waking the server" state with elapsed time and a cancel/retry; do not show a generic error until the timeout.
3. 401 handling: one refresh attempt then sign-out with a clear message; 429 shows Retry-After.
4. Accessibility: focus order, visible focus, labels for all inputs, aria-live for async status, dialogs trap focus and restore it, color contrast check against tokens (document ratios), no information by color alone, reduced-motion respected.
5. Add automated a11y checks (axe via Vitest or Playwright) for each main screen; fix real findings.

CONSTRAINTS
Do not redesign flows. Add only dev-time a11y tooling.

EXCLUSIONS
New features.

TESTS
State matrix tests (at least one per screen per state through MSW overrides); axe assertions; keyboard-only walkthrough test for onboarding and an attempt.

ACCEPTANCE
Zero known axe violations on main screens (report the exact tool and rules used); every state in the matrix has a test or a justified exemption.

VERIFY
npm test; npx playwright test (a11y suite); typecheck; lint.

DOCS
docs/design/states.md; docs/design/accessibility.md (what was checked, what was not).

GIT
`fix(ui): complete state coverage and cold-start handling`, `test(ui): accessibility checks`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

---

## PHASE 7 — Engineering quality

### Prompt 7.1 — Backend integration, ownership and migration audit
**Depends on:** Phase 5 complete (can run in parallel with nothing).

```text
OBJECTIVE
Audit and strengthen backend integration testing: ownership matrix completeness, migration integrity, constraint behavior, and transaction safety.

CONTEXT
MVP_PLAN §24, §29, §36 (J9, J10). Goal is to FIND gaps, not to pad coverage.

INSPECT FIRST
backend/tests; every router; the OpenAPI schema; migrations; core/ownership.py; coverage report.

IMPLEMENT
1. Generate (from the OpenAPI schema) a list of every endpoint and verify there is an ownership test for each path that takes an id or returns user data; add missing ones; make the test fail if a NEW endpoint appears without an entry (schema-driven guard).
2. Migration tests: empty -> head; head schema equals models (alembic check); each immutable table rejects UPDATE; deletion bypass works only with the setting; run migrations twice (idempotent no-op).
3. Transaction safety: failure injection in attempt submit, sync finalization, snapshot generation, account deletion -> assert no partial state.
4. Concurrency: double submit, double sync, double snapshot generation with identical inputs (unique outcome), concurrent profile upsert.
5. Coverage review: list uncovered branches in services/ and engine/ and for each decide: test it, or document why not.
6. Mutation spot-check: for 5 important rules (ownership check, answer-key stripping, cooldown, digest, confidence), temporarily break the code and show a test fails (report only).

CONSTRAINTS
No production-code changes except bug fixes you find - each fix gets its own commit and a regression test, and is reported prominently.

EXCLUSIONS
New features.

TESTS
As above.

ACCEPTANCE
Schema-driven ownership guard in place; coverage: engine >= 95%, backend >= 80% (raise the CI floor to the measured value rounded down); list of bugs found (even if zero, state the method).

VERIFY
pytest -q --cov; alembic check; CI floors updated.

DOCS
docs/ops/testing.md "what is and isn't covered".

GIT
`test(backend): ownership guard, migration and failure-injection tests`, plus one `fix:` commit per bug.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 7.2 — End-to-end journey tests
**Depends on:** 6.8, 7.1.

```text
OBJECTIVE
Automate the full user journey (J1-J10) with Playwright against a fresh database, a mock OIDC provider and recorded GitHub fixtures.

CONTEXT
MVP_PLAN §29, §36. No auth-bypass flags may exist in production code: the test IdP is a real OIDC-compatible issuer (JWKS + token endpoint) run only by tests, and the backend is configured with ordinary issuer/audience settings.

INSPECT FIRST
e2e/; desktop auth dev-web adapter; backend settings; docs/MVP_PLAN.md §36; deploy/docker-compose.yml.

IMPLEMENT
1. e2e/mock-idp: a tiny standalone server (own directory, own deps, test-only) implementing authorization, token and JWKS endpoints with PKCE verification.
2. Compose profile `e2e` (separate database name from any real one; never used in production configs).
3. A GitHub fixture server or recorded responses injected via a settings base URL that is only overridable in APP_ENV=test (assert this in a settings test).
4. Test content: dev-fixtures bank published only in the e2e database.
5. Specs: J1-J10, each as its own test; screenshots and traces on failure; deterministic clock where needed (settings-level fixed `now` only in test env).
6. CI job `e2e` running the compose profile and Playwright; artifacts uploaded on failure.

CONSTRAINTS
No `if test: skip auth` anywhere in app code. Demo/fixture data lives only in the e2e database and test code. No real accounts or tokens.

EXCLUSIONS
Tauri-driver tests (manual checklist covers the native shell).

TESTS
The specs themselves. Also a "tamper" spec: the same journey with a wrong audience token fails at /me.

ACCEPTANCE
J1-J10 green locally and in CI (CI: UNVERIFIED until pushed - I will confirm); runtime recorded.

VERIFY
docker compose --profile e2e up -d; npx playwright test; cat the report summary.

DOCS
docs/ops/testing.md e2e section; docs/ops/manual-checks.md updated for native-only checks.

GIT
`test(e2e): mock idp and fixtures`, `test(e2e): full journey specs`, `ci: e2e workflow`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 7.3 — Security review
**Depends on:** 7.2.

```text
OBJECTIVE
Perform a structured security review against the §26.3 checklist, write a threat model, and fix what you find.

CONTEXT
MVP_PLAN §26, §27. Act as a skeptical reviewer, not as the author.

INSPECT FIRST
identity/, core/, every router, integrations/, projects/, snapshots/inputs.py, desktop/src/auth, src-tauri, tauri.conf.json, CI workflows, Dockerfile, settings.

IMPLEMENT
1. docs/security/threat-model.md: assets, actors, trust boundaries, abuse cases (token theft, IDOR, answer-key extraction, SSRF via repo URL, rate-limit exhaustion of the GitHub quota, malicious pointer paths, log leakage, supply chain), mitigations and residual risk.
2. A table mapping every §26.3 row to code + test (file paths) or "GAP".
3. Run and record: gitleaks on full history; pip-audit; npm audit; cargo audit (if installable); ruff `S` rules; a grep for secrets/tokens in logs; verification that no response includes answer keys before submit; CSP review; CORS behavior with disallowed origins; a try-to-break pass for IDOR on every id-taking endpoint using two users.
4. Fix real findings (one commit each with a regression test). List any accepted risk with rationale.

CONSTRAINTS
Do not downgrade checks to pass. Do not add new auth mechanisms. No paid scanners.

EXCLUSIONS
Penetration testing of third-party services.

TESTS
Regression tests for each fix.

ACCEPTANCE
Every checklist row is either implemented+tested or listed as an accepted risk; high-severity advisories resolved or documented with a plan; the document states what was NOT reviewed.

VERIFY
Show the exact commands and trimmed outputs of each scan.

DOCS
threat-model.md; docs/security/checklist-status.md.

GIT
`docs(security): threat model and checklist status`, plus `fix(security): ...` commits.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 7.4 — Performance and reliability review
**Depends on:** 7.2.

```text
OBJECTIVE
Measure (not guess) performance and verify reliability behaviors against the targets in §14.

CONTEXT
MVP_PLAN §14, §28, §31. Targets: P95 read endpoints < 300 ms with ~1,000 evidence rows for one user; snapshot generation < 1 s; sync deadline 25 s. These are targets to measure; report actual numbers and the environment.

INSPECT FIRST
Repositories of queries in services; indexes in migrations; snapshots/inputs.py; integrations client timeouts.

IMPLEMENT
1. A seeding script (test-only database) producing 1,000 evidence rows for one user plus realistic attempts/projects; a benchmark script hitting key endpoints N times and printing P50/P95/P99.
2. EXPLAIN (ANALYZE) for the heaviest queries (evidence list, snapshot input gathering, comparison); add or adjust indexes only with evidence; check for N+1 patterns (count queries per request in a test using SQLAlchemy events).
3. Reliability drills (as tests where possible): GitHub timeout/5xx/rate limit; DB connection drop and recovery (pre-ping); startup with missing settings in production mode; JWKS outage (fail closed, then recover); large request body rejected.
4. Cold-start behavior: measure API startup time and first-request latency locally; document that hosted cold-start numbers are UNMEASURED until 8.2.

CONSTRAINTS
No premature optimization: change code only where a measurement shows a target miss. No caching layer additions.

EXCLUSIONS
Load testing beyond a single user, paid tooling.

TESTS
Query-count budget tests for list endpoints; failure-drill tests.

ACCEPTANCE
docs/ops/performance.md with measured numbers, environment, and whether each target was met; no fabricated figures.

VERIFY
Run the benchmark twice; report variance.

DOCS
docs/ops/performance.md; docs/ops/reliability.md.

GIT
`perf(db): indexes backed by query plans` (only if needed), `test(backend): reliability drills`, `docs(ops): performance and reliability report`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 7.5 — Documentation audit
**Depends on:** 7.1-7.4.

```text
OBJECTIVE
Make every document match the code, and remove or label anything that does not.

CONTEXT
The legacy project's documentation drifted from its code in both directions; do not repeat that. MVP_PLAN §33, §39.

INSPECT FIRST
README.md, CLAUDE.md, docs/**, CONTRIBUTING.md, ENGINEERING_DECISIONS.md, docs/domain/*, OpenAPI file, package scripts.

IMPLEMENT
1. For each claim of the form "command X does Y" in any doc, run it from a clean clone (or mark UNVERIFIED) and fix or remove mismatches. Produce docs/doc-audit.md listing each doc, what you checked, what you fixed.
2. Verify every cross-reference link and every referenced file path exists.
3. Reconcile docs/domain/* with the final schema, API, engine rules (list differences and which side was wrong).
4. Update MVP_PLAN.md only through "Status notes" at the top: what changed from the plan, linking to ADRs. Do not rewrite history in the plan.
5. Write docs/RUNNING.md (clean-clone quickstart: prerequisites, compose up, content sync, run desktop dev, run tests) and docs/LIMITATIONS.md (from §40, updated with measured facts).
6. Ensure ENGINEERING_DECISIONS.md has an entry for every ADR and the AI collaboration log has an entry for each completed prompt (flag missing ones to ME; do not invent entries - I write what I changed or rejected).

CONSTRAINTS
No new claims without evidence. Do not fabricate log entries.

EXCLUSIONS
New features.

TESTS
Link/path checker run in CI (extend the docs workflow).

ACCEPTANCE
Clean-clone quickstart executed step by step with output recorded; doc-audit.md complete.

VERIFY
The quickstart commands; link checker.

DOCS
As listed.

GIT
`docs: audit and reconcile documentation`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

---

## PHASE 8 — Deployment and submission

### Prompt 8.1 — Containerization and production configuration
**Depends on:** 7.5.

```text
OBJECTIVE
Produce production-grade container and configuration for the API, with migrations and content sync as explicit pre-start steps.

CONTEXT
MVP_PLAN §30, §31, §26.3. Target hosts are free-tier containers (O2) but nothing here may require a paid service.

INSPECT FIRST
backend/Dockerfile, deploy/docker-compose.yml, core/settings.py, content CLI, alembic config.

IMPLEMENT
1. Multi-stage Dockerfile: non-root user, no dev dependencies, no .env copied (verify .dockerignore), healthcheck, deterministic dependency install (lockfile).
2. `deploy/entrypoint.sh` or equivalent: do NOT run migrations implicitly on every start in production; provide `release.sh` (alembic upgrade head && content sync) as a pre-deploy command; the app refuses to start if migrations are behind.
3. Production settings validation: required AUTH_ISSUER, AUTH_AUDIENCE, AUTH_JWKS_URL, DATABASE_URL, CORS origins (explicit), optional GITHUB_TOKEN; startup failure messages without secret values.
4. `deploy/render.yaml` (or equivalent) draft - committed only if it contains no secrets and no paid plan; otherwise document manual setup.
5. `docs/ops/runbook.md`: deploy, rollback (forward-only migrations: how to roll back the app safely), backup via pg_dump from the owner machine, rotating secrets, what to do when the free host sleeps or quotas run out.

CONSTRAINTS
No AWS, no paid features, no secrets in images, no root user, no debug mode.

EXCLUSIONS
Actual deployment (8.2).

TESTS
Build the image and run it against compose Postgres: readiness 200; run as non-root (assert `id`); startup fails without required env (assert message has no secret values); image contains no `.env` or test files (list files).

ACCEPTANCE
`docker build` + `docker run` verified (or UNVERIFIED with exact commands for me); image size reported.

VERIFY
docker build; docker run ...; docker image ls; docker run --rm <img> id.

DOCS
runbook.md; update RUNNING.md.

GIT
`feat(deploy): production container and release script`, `docs(ops): runbook`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 8.2 — Verify the ₹0 constraint and deploy (owner-assisted)
**Depends on:** 8.1. **Owner steps:** you create the accounts; Claude Code must not.

```text
OBJECTIVE
Verify, from official vendor pages, that the chosen hosting stays at Rs 0/month with stated limits, then deploy the API and database.

CONTEXT
MVP_PLAN §31, O2, O4. The old docs/ops notes are third-party-sourced and may be outdated; treat them as leads only. Any step requiring a payment card, trial credit, or an automatic upgrade is a STOP.

INSPECT FIRST
docs/ops/runbook.md; docs/legacy-reference/ (none relevant to hosting); deploy/*.

IMPLEMENT
1. If you have web access: read each vendor's official pricing/limits/terms page (Render free web service, Neon free plan, Google OAuth consent screen/publishing, GitHub Actions free minutes for public repos, GitHub Releases limits). If you do not, STOP and ask me to paste the relevant sections.
2. Write docs/ops/free-tier-verification.md: per item: URL, date read, quoted limits paraphrased (not copied), whether a card is required, auto-upgrade risk, sleep/cold-start behavior, storage and quota limits, region/data-residency, what happens at quota exhaustion. Mark each UNVERIFIED if not read from the official source.
3. STOP and ask for my approval if anything requires a card, can auto-bill, or conflicts with Rs 0/month.
4. After my approval and my account setup: give me the exact click-by-click or CLI steps; I run them. Then run read-only checks: readiness endpoint, a token-authenticated /me with my real Google sign-in, one real GitHub sync via the live script, measure cold-start first-request latency three times.
5. Record results in docs/ops/hosted-verification.md with timestamps and what failed.

CONSTRAINTS
Never ask me to paste secrets into the chat. Never create accounts or enter payment details. Never enable any paid add-on, backups, or custom domain.

EXCLUSIONS
Scaling, monitoring services, custom domains.

TESTS
The verification checks above (manual by me, scripted where possible).

ACCEPTANCE
Verification document complete with dates; hosted API verified or the fallback path (local compose + demo video) is explicitly adopted and documented; no charges incurred (I confirm in vendor dashboards and record the date).

VERIFY
Commands and outputs recorded in the document.

DOCS
free-tier-verification.md, hosted-verification.md, README status line.

GIT
`docs(ops): free tier verification and hosted verification`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 8.3 — Desktop release pipeline
**Depends on:** 8.1, 3.2.

```text
OBJECTIVE
Create a manual-trigger release workflow that builds Tauri installers and publishes a draft GitHub Release with checksums, with honest unsigned-installer documentation.

CONTEXT
MVP_PLAN §30, §31, O3. No code signing or notarization (cost). Windows required; Linux and macOS best effort.

INSPECT FIRST
desktop/src-tauri/*, scripts for CSP/API-origin injection, .github/workflows/*.

IMPLEMENT
1. `release.yml` (workflow_dispatch + tag): build matrix (windows-latest required, ubuntu and macos best-effort with continue-on-error documented), inject the production API origin into CSP and env at build time from a repository variable (not secret), generate SHA256SUMS, create a DRAFT release with artifacts.
2. docs/ops/install.md: download, verify checksum, SmartScreen/Gatekeeper warnings and how to proceed, how to point the app at localhost for the local-compose path.
3. Version bump procedure documented.

CONSTRAINTS
No signing certificates, no secrets in workflows beyond the default GITHUB_TOKEN, no auto-publish.

EXCLUSIONS
Auto-update, store distribution.

TESTS
Workflow YAML validation; a dry-run of the build locally on my OS (UNVERIFIED if you cannot run it - give me commands); verify the CSP in the built config contains only the intended origin.

ACCEPTANCE
I trigger the workflow once; a draft release appears with installers + checksums; I install on my machine, launch, sign in, and tick the manual checklist (dated).

VERIFY
Local `npm run tauri build` output; checksum command.

DOCS
install.md; manual-checks.md updated.

GIT
`ci(release): tauri build and draft release`, `docs(ops): install guide`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 8.4 — Final repository audit
**Depends on:** 8.1-8.3.

```text
OBJECTIVE
Perform an independent final audit of the repository against MVP_PLAN §36-§38 and report honestly. Do not fix in this prompt; report.

CONTEXT
Treat yourself as a reviewer who has not seen the code. Every finding must cite a file/command.

INSPECT FIRST
Everything.

IMPLEMENT
1. Checklist run: for each J1-J10 and each §38 condition mark PASS / FAIL / UNVERIFIED with evidence (command + trimmed output, or file path).
2. Repo hygiene: gitleaks on history; no demo rows in migrations/seeds; no unreferenced files or dead modules (list); no TODO/FIXME without issue links (list); license present; no legacy code copied.
3. Claims check: grep README and docs for numbers, percentages and capability claims; verify each against a recorded command output or remove.
4. Compare plan vs reality: every deviation with ADR link or "undocumented" (flag).
5. Honesty review: read the UI copy for any language implying prediction, scoring, or certainty.
6. Produce docs/final-audit.md with a prioritized fix list (blockers / should fix / nice to have).

CONSTRAINTS
Report only; no code changes. No softening of findings.

EXCLUSIONS
Fixes (a follow-up session handles blockers via normal prompts).

TESTS
Re-run the full suites: backend, desktop, rust, e2e; record results.

ACCEPTANCE
final-audit.md complete; each blocker has an owner-actionable description.

VERIFY
All commands listed in the audit.

DOCS
final-audit.md.

GIT
`docs: final audit report`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

### Prompt 8.5 — Prepare the Alignerr submission materials
**Depends on:** 8.4 blockers resolved. **Owner step first:** read the official Alignerr listing for "Software Engineer: Build Your Own Project with AI" and paste its requirements and any submission rubric where indicated. I could not verify them.

```text
OBJECTIVE
Prepare submission materials that present the project accurately against the program's actual requirements.

CONTEXT
MVP_PLAN §39. PROGRAM REQUIREMENTS (owner pastes here, verbatim): <<<PASTE OFFICIAL REQUIREMENTS HERE>>>. If this block is empty, STOP and ask me for it; do not guess requirements.

INSPECT FIRST
README, docs/final-audit.md, ENGINEERING_DECISIONS.md (including the AI collaboration log), docs/LIMITATIONS.md, test reports, CI status.

IMPLEMENT
1. A requirements-to-evidence table: each stated requirement -> where in the repo it is demonstrated (paths, commands, CI links) or "NOT MET / PARTIAL" with an honest note.
2. README polish: what it is/isn't, architecture diagram (from §20), quickstart verified in 8.4, screenshots generated from the e2e database (clearly labelled as fixture data), measured test/coverage numbers copied from recorded output with date.
3. A 3-5 minute demo script (shot list + exact steps + what to say) covering: the evidence-class idea, a module attempt, project verification, snapshot report with uncertainty, recommendations, comparison, and one place where the engine says "unknown" instead of guessing.
4. A one-page "engineering decisions and AI collaboration" summary built ONLY from entries I actually wrote in the log (quote them); list placeholders where I still need to write entries.
5. Submission checklist: repo visibility, license, release assets, links, demo video link placeholder.

CONSTRAINTS
No invented metrics, no embellishment, no claims of production use or users. Everything cited must exist in the repo.

EXCLUSIONS
Marketing copy, new features.

TESTS
A script that extracts every number in README/summary and lists where it came from; any number without a source is removed.

ACCEPTANCE
Requirements table has no unexplained blanks; I can follow the demo script cold; every claim traceable.

VERIFY
The number-source script output.

DOCS
README.md, docs/submission/{requirements-map.md,demo-script.md,engineering-summary.md,checklist.md}.

GIT
`docs(submission): requirements map, demo script and summary`.

Workflow: PLAN -> wait for APPROVED -> IMPLEMENT -> TEST -> AUDIT -> report (no git commit).
```

---

## PART C — Fast reference

**Order:** 0.1 → 0.2 → 0.3 → 1.1 → 1.2 → 1.3 → 2.1 → 2.2 → 2.3 → 3.1 → 3.2 → 3.3 → 4.1 → 4.2 → 4.3 → 4.4 → 4.5 (once per module, review gate) → 4.6 → 4.7 → 4.8 → 5.1 → 5.2 → 5.3 → 5.4 → 5.5 → 6.1 → 6.2 → 6.3 → 6.4 → 6.5 → 6.6 → 6.7 → 6.8 → 7.1 → 7.2 → 7.3 → 7.4 → 7.5 → 8.1 → 8.2 → 8.3 → 8.4 → 8.5.

**If you must cut scope** (in this order): drop 6.7's richer layouts (keep a simple list compare), drop `general_software` direction, ship three modules instead of four (still keep honest "not assessed"), skip macOS/Linux builds. **Never cut:** ownership tests, answer-key leak tests, immutability triggers, CGPA-invariance test, the "unknown is not a gap" behavior, or honest limitations.
