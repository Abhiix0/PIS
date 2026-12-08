# Development and verification

Use Python 3.12, Node.js 22 or newer, Rust stable, and the Tauri platform prerequisites.

## Browser preview

From `apps/desktop`, run `npm ci` then `npm run dev:preview` and open `http://127.0.0.1:1420`. Preview serves sample data without Google or PostgreSQL. Run `npm run design-review` in a second terminal for the browser smoke test.

## Live desktop on Windows

Create the ignored file `deploy/.env.local` with `POSTGRES_PASSWORD` and the three `AUTH_*` values in the [Google setup guide](security/nexgauge-oidc.md). For an existing Compose volume, use its existing PostgreSQL password. For a new volume, generate a unique local password. Compose uses the explicit env file and shell variables, with shell values taking precedence. The root dotenv file is independent of this command.

From the repository root, start the database and API.

```powershell
docker compose --env-file deploy/.env.local -f deploy/docker-compose.yml up --build -d --wait
docker compose --env-file deploy/.env.local -f deploy/docker-compose.yml ps
Invoke-RestMethod http://127.0.0.1:8000/health/ready
```

Ports 8000 and 5436 bind to IPv4 loopback. If occupied, inspect listeners with `docker ps` and `Get-NetTCPConnection -State Listen`. Set `NEXGAUGE_API_PORT` and `NEXGAUGE_DB_PORT` in the Compose env file to choose free ports. Match `VITE_API_BASE_URL` in `apps/desktop/.env.local` to the API port. The default Compose project uses the existing `deploy` volume. Use a distinct project name consistently across commands when you need an isolated database.

In `apps/desktop`, run `npm ci` and `npm run tauri:dev`. Use `npm run tauri:build` for a local Windows installer. Native development uses the loopback dev server. Release builds use the configured HTTPS API. The CSP generator follows the matching Vite dotenv mode and shell precedence.

To stop the services and retain their database, run:

```powershell
docker compose --env-file deploy/.env.local -f deploy/docker-compose.yml stop
```

## Direct backend and checks

For a direct backend run, work in `backend/`. Install with `python -m pip install -e ".[dev]"` in a virtual environment. Copy the backend environment template to `.env`. Process environment values take precedence. Run `alembic upgrade head` and `uvicorn nexgauge.app.main:app`. Probe `/health` and `/health/ready`.

Set `DATABASE_URL_TEST` explicitly to a disposable PostgreSQL database before running `pytest`. Run `alembic check` with `DATABASE_URL` pointing to that migrated test database. Run `ruff check src tests`, `ruff format --check src tests`, `mypy src`, and `lint-imports` from the backend directory.

In `apps/desktop`, use `.env.local` for public Vite settings. Process variables override Vite dotenv values. Run `npm test`, `npm run lint`, `npm run format`, `npm run typecheck`, `npm run build`, and `npm run tauri:build`. Run `cargo test --locked` from `src-tauri`. The Tauri build generates a CSP configuration from the configured API and OIDC origins.

Keep credentials in ignored local environment files. Vite variables are public application build inputs.
