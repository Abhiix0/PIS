# NexGauge

NexGauge is a desktop-first personal career intelligence system. The repository
contains the NexGauge 2 foundation (`backend/` and `apps/desktop/`) alongside
the preserved PIS implementation at the repository root. The root implementation
is historical and is not part of the NexGauge development or deployment path.

## Current implementation

- `backend/`: Python 3.12, FastAPI, SQLAlchemy, Alembic, PostgreSQL. The API
  includes OIDC-protected profiles, evidence collection, structured assessment
  attempts, bounded public GitHub project verification, deterministic assessment
  snapshots, plus liveness and database readiness endpoints.
- `apps/desktop/`: Tauri 2, React, TypeScript, Vite. Persisted profile, evidence,
  assessment attempts, project verification and snapshot workflows use the
  NexGauge API. Production question banks remain disabled until owner review;
  live Google sign-in requires owner OAuth client configuration.
- `deploy/docker-compose.yml`: local PostgreSQL and backend only. It uses
  development-only credentials and does not require paid infrastructure.
- `MVP_PLAN.md`: product scope. `IMPLEMENTATION_PROGRESS.md`: source-checked
  implementation status and verification record.

## Evidence, privacy and release status

Self-reported skills and project contributions remain declared claims; a public
GitHub profile provides contextual observations, not proof of proficiency.
Missing evidence is kept distinct from measured zero, and assessment findings
show their sources and limitations. NexGauge does not predict hiring or
placement outcomes. Settings supports an owned-data export, an optional
research preference that defaults off, and account deletion. External backup
retention is not controlled by the app.

NexGauge 1.0 is **not ready for release**. The local installer is not configured
for a production API. Live Google desktop authentication, owner approval of the
production question bank, durable ₹0 hosting, and clean-machine installer checks
remain open. See `docs/ops/release/install-guide.md` and
`IMPLEMENTATION_PROGRESS.md` for the current gates.

The legacy root `app/`, `services/`, `ingest/`, `ml/`, `sql/`, root
`docker-compose.yml`, and root `Dockerfile` are retained as research/reference
material. Do not use the root compose file for NexGauge: it starts the legacy
pipeline, which can generate synthetic data and train models during startup.

## Local development

Requirements: Python 3.12, Node.js 22 or newer, Rust stable and the Tauri
platform prerequisites. Docker Desktop is required for the PostgreSQL compose
workflow. The frontend can be built without Docker. PostgreSQL's host port
defaults to `5434`; set `NEXGAUGE_DB_PORT` if another local service uses it.

Start the API and PostgreSQL from the repository root:

```powershell
docker compose -f deploy/docker-compose.yml up --build
```

The API is at `http://localhost:8000`; liveness is `/health` and readiness is
`/health/ready`. The compose service waits for PostgreSQL, applies Alembic
migrations, then starts the API. To apply migrations manually after a schema
change:

```powershell
docker compose -f deploy/docker-compose.yml exec api alembic upgrade head
```

Run the desktop in another terminal:

```powershell
cd apps/desktop
npm ci
npm run dev
```

For direct backend work, from `backend/` create an environment and install the
declared development dependencies with `python -m venv .venv`, then
`.venv\\Scripts\\python -m pip install -e ".[dev]"` on Windows (or
`source .venv/bin/activate && python -m pip install -e ".[dev]"` on macOS/Linux).
Copy `.env.example` to `.env` when running the backend or migrations outside
Compose; set `DATABASE_URL` to a local PostgreSQL database.
The backend check commands are `python -m pytest`, `ruff check src tests`,
`ruff format --check src tests`, `mypy src`, and `lint-imports`. Database tests
need a migrated PostgreSQL database; see `backend/tests/db/conftest.py`.

Frontend checks, from `apps/desktop/`:

```sh
npm run typecheck
npm run lint
npm run format
npm test
npm run build
npm run tauri:build
```

Set only public OIDC/API values in `apps/desktop/.env.local` (copy
`apps/desktop/.env.example`). Never place tokens or private keys in `VITE_*`
variables. Backend settings are listed in `backend/src/nexgauge/core/settings.py`;
local compose supplies a development database URL.

## Product and architecture notes

`MVP_PLAN.md` is the product specification; `docs/domain/` and `docs/adr/`
contain domain contracts and decisions. Historical PIS documentation is in
`docs/legacy-reference/`. AWS Terraform under `deploy/aws/` is experimental and
is not required for local development or deployment.
