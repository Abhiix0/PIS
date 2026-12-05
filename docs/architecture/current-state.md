# NexGauge 2 current state

This page describes the implementation under `backend/` and
`apps/desktop/`. Historical PIS architecture and experiments remain in the
repository for reference but are not part of the NexGauge 2 runtime.

## Application

- Backend: FastAPI, SQLAlchemy 2, PostgreSQL and Alembic in `backend/`.
- Desktop: Tauri 2, React and TypeScript in `apps/desktop/`.
- Supported local services: `deploy/docker-compose.yml` starts PostgreSQL and
  the API. It does not start the legacy root PIS stack.
- Runtime persistence and endpoints are described in
  [`api-contract.md`](api-contract.md). Startup mounts health, identity/profile,
  evidence, structured assessment, project verification, snapshots,
  recommendations/progress and privacy routes.
- Production identity uses OIDC JWT verification against configured issuer,
  audience and JWKS. The desktop uses Authorization Code with PKCE and native
  secure refresh-token storage. Live Google desktop sign-in remains unverified
  until owner configuration and a real account test.
- PostgreSQL schema changes are Alembic migrations. Current revision and test
  evidence are recorded in [`../../IMPLEMENTATION_PROGRESS.md`](../../IMPLEMENTATION_PROGRESS.md).

## Evidence and assessment limits

The rules engine is deterministic and categorical. It distinguishes observed,
declared and verified evidence from unknown or unavailable data. It does not
produce a composite readiness score, hiring prediction or ML-generated
recommendation. CGPA is contextual profile data and is excluded from technical
capability assessment. GitHub activity and repository metadata are contextual
signals, not proof of skill.

## Local verification

Canonical commands are in the root `README.md`. Backend integration tests and
migrations need PostgreSQL. The recorded progress document distinguishes checks
that were executed from those blocked by local environment or owner-only
configuration.

## Historical material

The root legacy `app/`, `services/`, `ml/`, `sql/`, `dashboard/` and related
research content are preserved historical/reference work. They are not mounted
by the NexGauge 2 backend or included in its Docker image. Older pages such as
the dated baseline and draft domain model describe that prior implementation;
do not use them as NexGauge 2 API or schema contracts.
