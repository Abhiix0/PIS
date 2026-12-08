# NexGauge architecture

`backend/src/nexgauge/app/main.py` assembles the FastAPI application. API routers coordinate domain operations, enforce authenticated ownership, and use request-scoped SQLAlchemy sessions. PostgreSQL schema history lives in `backend/alembic`. The engine evaluates typed inputs without importing persistence or HTTP code.

Identity maps Google OIDC subjects to internal users. Profiles own career context. Taxonomy supplies versioned dimensions and skills. Integrations collect public GitHub observations, and evidence and projects track provenance and verification. Assessments score versioned question content. Snapshots persist capability findings with their inputs and versions. Recommendations and progress build on those snapshots. Privacy routes handle consent, owned-data export, and account deletion. The backend owns scoring and authorization. Import Linter enforces domain layering and engine isolation.

In `apps/desktop`, `src/App.tsx` and `components/AppShell.tsx` own navigation. Screens compose shared components and design tokens. The API client and session code handle transport and OIDC. Tauri owns native OAuth callback and secure refresh-token storage. Vite mock fixtures support development preview.

- [API behavior](architecture/api-v1.md)
- [Domain model](domain/domain-model.md)
- [Engine rules](domain/engine-spec.md)
- [Content schemas](domain/content-schemas.md)
- [Privacy and retention](data/privacy-and-retention.md)
- [Google OIDC](security/nexgauge-oidc.md)
