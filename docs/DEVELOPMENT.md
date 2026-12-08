# Development and verification

Use Python 3.12, Node.js 22 or newer, Rust stable, and the Tauri platform prerequisites. Run Compose from the repository root. It uses the shell and root `.env` for interpolation. The Compose API receives a container-specific database URL and runs Alembic before startup.

For a direct backend run, work in `backend/`. Install with `python -m pip install -e ".[dev]"` in a virtual environment. Copy the backend environment template to `.env`. Process environment values take precedence. Run `alembic upgrade head` and `uvicorn nexgauge.app.main:app`. Probe `/health` and `/health/ready`.

Set `DATABASE_URL_TEST` explicitly to a disposable PostgreSQL database before running `pytest`. Run `alembic check` with `DATABASE_URL` pointing to that migrated test database. Run `ruff check src tests`, `ruff format --check src tests`, `mypy src`, and `lint-imports` from the backend directory.

In `apps/desktop`, use `.env.local` for public Vite settings. Process variables override Vite dotenv values. Use `VITE_MOCK_API=1`, `VITE_AUTH_ISSUER=http://mock.idp`, and `VITE_AUTH_CLIENT_ID=nexgauge-preview` with the Vite development server and `npm run design-review` for browser preview checks. Run `npm test`, `npm run lint`, `npm run format`, `npm run typecheck`, `npm run build`, and `npm run tauri:build`. Run `cargo test --locked` from `src-tauri`. The Tauri build generates a CSP configuration from the configured API and OIDC origins.

Keep credentials in ignored local environment files. Vite variables are public application build inputs.
