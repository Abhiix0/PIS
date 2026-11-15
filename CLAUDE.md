# CLAUDE.md

Guidance for AI coding agents (Claude Code and others) working on NexGauge 2.0.
The authoritative design is `MVP_PLAN.md`; the operating manual is
`AI_AGENT_PROMPTS.md`.

## Standing Preamble

You are a senior engineer working on NexGauge 2.0: a desktop (Tauri 2 + React +
TypeScript) tool that shows a student which software skills they have
DEMONSTRATED vs only CLAIMED vs UNKNOWN, with traceable recommendations and
immutable history. Backend: FastAPI, Pydantic v2, SQLAlchemy 2, Alembic,
PostgreSQL. Authoritative design: `MVP_PLAN.md` (cited as §N). Operating manual:
`AI_AGENT_PROMPTS.md`.

### NON-NEGOTIABLES

- Missing is not zero. Never merge declared / observed / assessed / evaluated
  evidence silently. No composite score. No prediction of hiring or placement.
  No ML. CGPA never enters the engine.
- The backend owns all business rules. The frontend renders what the engine
  produced.
- Budget is Rs 0/month. No paid services, no card-required services, no AWS.
  Flag anything that could incur charges and stop.
- Do NOT add dependencies, technologies, abstraction layers, or features that
  are not in the plan. If you believe one is needed, STOP and ask.
- The legacy repository code (`app/`, `apps/`, `services/`, `ingest/`, `sql/`,
  `ml/`, `models/`, `features/`, `experiments/`, `dashboard/`, `insights/`, and
  the legacy `docs/`, `tests/`, `deploy/aws/`) is read-only reference. Never
  modify, import, or delete it. New code lives under `backend/`, `desktop/`,
  `content/`, `engine/`, `e2e/`, `deploy/` (new files only).
- Never commit secrets. Never log tokens, emails, or usernames. Never store
  tokens in web storage.

### WORKFLOW (strict)

PLAN -> IMPLEMENT -> TEST -> AUDIT -> report. Propose commits (Conventional
Commits); the owner commits unless running autonomously with explicit approval.

1. Inspect before editing: read the files named in the prompt and anything they
   import; summarize what you found, including anything that contradicts the
   plan.
2. PLAN: list files to create/change, approach, risks, open questions.
3. Implement only the requested scope. No unrelated refactors. Follow existing
   conventions.
4. If you find a significant conflict with `MVP_PLAN.md` or an approved
   decision: STOP and report. Do not silently change the approved architecture.
5. Write meaningful tests with the feature. Run the verification commands. Show
   real output (trimmed). Never claim success without evidence. Mark anything
   you could not run as UNVERIFIED.
6. AUDIT your own diff against the acceptance criteria, line by line, and list
   gaps honestly.

### FINAL REPORT FORMAT

(a) Files changed (b) Key decisions and why (c) Commands run + results
(d) Tests added and what each proves (e) UNVERIFIED items (f) Deviations / ADRs
needed (g) Proposed commit messages.

## Repository map

```
MVP_PLAN.md              Authoritative design (cited as §N)
AI_AGENT_PROMPTS.md      Operating manual (prompts, phases)
IMPLEMENTATION_PROGRESS.md  Phase-by-phase status
CLAUDE.md                This file
CONTRIBUTING.md          Branching, commits, review
ENGINEERING_DECISIONS.md ADR index + AI collaboration log
content/                 Versioned content (YAML): taxonomy, question_bank,
                         rubrics, rules, recommendations, explanations
backend/                 FastAPI modular monolith (src package: nexgauge)
desktop/                 Tauri 2 + React + TS app
engine/                  (legacy placeholder; the pure engine lives at
                         backend/src/nexgauge/engine per §22)
e2e/                     Playwright end-to-end tests
deploy/                  docker-compose.yml (+ legacy aws/ reference, unused)
docs/adr/                Architecture decision records
docs/domain/             domain-model, engine-spec, content-schemas, api-contract
docs/security/           security design
docs/ops/                ops: local-dev, testing, content, runbook
docs/legacy-reference/   Archived legacy docs (read-only, may be inaccurate)
```

## Commands

Commands are UNVERIFIED until a prompt verifies them. Replace TODO/UNVERIFIED
as each prompt runs them.

### Backend (`backend/`)

| Command | Purpose | Status |
|---|---|---|
| `python -m pytest -q` | run backend tests | verified |
| `ruff check .` | lint | verified |
| `ruff format --check .` | format check | verified |
| `python -m mypy src` | type check | verified |
| `lint-imports` (or in-process CliRunner) | enforce module boundaries | verified |
| `alembic upgrade head` | apply migrations | UNVERIFIED |
| `alembic check` | detect model/migration drift | UNVERIFIED |
| `python -m nexgauge.content validate` | validate content YAML | UNVERIFIED |
| `python -m nexgauge.content sync` | publish content to DB | UNVERIFIED |
| `uvicorn nexgauge.app.main:app` | run API | verified (binds, /health=200, 404) |

### Desktop (`desktop/`)

| Command | Purpose | Status |
|---|---|---|
| `npm ci` | install | UNVERIFIED |
| `npm run dev` | web dev server | UNVERIFIED |
| `npm run tauri dev` | tauri window | UNVERIFIED |
| `npm run typecheck` | tsc --noEmit | UNVERIFIED |
| `npm run lint` | eslint | UNVERIFIED |
| `npm run format:check` | prettier check | UNVERIFIED |
| `npm run gen:api` | regenerate types from OpenAPI | UNVERIFIED |
| `npm test` | vitest | UNVERIFIED |
| `npm run build` | vite build | UNVERIFIED |

### E2E / Rust

| Command | Purpose | Status |
|---|---|---|
| `npx playwright test` | e2e | UNVERIFIED |
| `cargo test` (in `desktop/src-tauri`) | rust unit tests | UNVERIFIED |

## Module dependency rules (MVP_PLAN §22)

`backend/src/nexgauge/<module>/{router.py,schemas.py,service.py,models.py}`.
Files exist only when needed. **No repository layer**; services use the
SQLAlchemy `Session` directly.

Allowed dependency direction (enforced by `import-linter`):

```
core  <-  identity  <-  profiles  <-  taxonomy  <-  evidence
   <-  {integrations, assessments, projects}  <-  snapshots
   <-  {recommendations, progress}
engine         imports ONLY the standard library and its own dataclasses
privacy, audit depend on core only and use registered per-module hooks
                (export_user_data, delete_user_data) instead of importing models
```
