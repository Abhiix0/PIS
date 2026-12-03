# NexGauge 2.0 — API contract

Source of truth: `MVP_PLAN.md §25`. Prefix `/api/v1`. JSON. Auth:
`Authorization: Bearer <token>` on everything except `/health*`.

## Errors

RFC 9457 `application/problem+json` with extension fields `code` (stable machine
string) and `request_id`; validation errors include `errors[]` with field paths.

Status usage: 400 malformed, 401 unauthenticated, 403 account not active, 404
not found **or not yours** (never reveal existence), 409 state conflict, 422
validation, 429 rate limited (with `Retry-After`), 502/504 upstream (GitHub)
failures.

## Pagination

Cursor-based keyset on `(created_at, id)`: `?limit=` (default 20, max 100,
`cursor=` opaque) → `{items, next_cursor}`. Filtering is explicit per endpoint.

OpenAPI is the contract; a CI test compares the generated schema to a committed
snapshot and regenerates TypeScript types.

## Implemented endpoints (through Phase 04)

These routes are mounted and covered by tests. The later-phase design entries
below remain planned contracts and are not implemented yet.

| Area | Method + path | Purpose / key behavior |
|---|---|---|
| Health | `GET /health`, `GET /health/ready` | Liveness and database/migration readiness |
| Taxonomy | `GET /api/v1/directions`, `GET /api/v1/taxonomy/skills` | Supported directions and versioned skill catalogue |
| Identity/profile | `GET /api/v1/me`, `PUT /api/v1/me/profile`, `POST /api/v1/me/onboarding/complete`, `POST /auth/logout` | Authenticated account, owned profile and onboarding |
| GitHub | `GET /api/v1/integrations`; `PUT, DELETE /api/v1/integrations/github`; `POST /api/v1/integrations/github/sync` | Public username connection and bounded sync |
| Sync runs | `GET /api/v1/sync-runs`, `GET /api/v1/sync-runs/{id}` | Caller-owned sync status/history |
| Declarations | `GET, PUT /api/v1/me/declarations` | Self-reports stored as `declared`; omitted skills remain unanswered |
| Evidence | `GET /api/v1/evidence`, `GET /api/v1/evidence/{id}` | Caller-owned provenance, freshness and skill associations |
| Projects | `GET, POST /api/v1/projects`; `GET, PUT, DELETE /api/v1/projects/{id}` | User-submitted project claims, explicitly unverified |
| Assessment snapshots | `POST /api/v1/snapshots` | Creates an immutable snapshot (201) or returns the latest identical-input snapshot (200); incomplete profiles receive an explicit insufficient-profile result |
| Assessment snapshots | `GET /api/v1/snapshots/latest`, `GET /api/v1/snapshots/{id}` | Latest or owner-scoped snapshot with findings, rule ids, explanations, evidence provenance and limitations |
| Assessment history | `GET /api/v1/snapshots?limit=&cursor=` | Owner-scoped keyset history; cursor is the prior page's snapshot id |
| Skill finding | `GET /api/v1/snapshots/{id}/skills/{skill_key}` | One finding from an owned snapshot |

## Later-phase endpoints (not implemented)

| Area | Method + path | Purpose / key behavior |
|---|---|---|
| | `GET /me/export` | Full JSON export (rate-limited) |
| | `DELETE /me` | Body `{confirm: "DELETE"}`; hard delete |
| Assessments | `GET /assessment-modules` | Modules, status, last result, cooldown end |
| | `POST /assessment-modules/{key}/attempts` | Create (or resume) attempt; returns items **without keys** |
| | `PUT /attempts/{id}/responses/{item_id}` | Autosave one response (only while in_progress) |
| | `POST /attempts/{id}/submit` | Score; returns per-skill results + explanations |
| | `GET /attempts`, `GET /attempts/{id}` | History; item explanations only after submit |
| Projects | `GET /rubrics/project` | Criteria list for the UI |
| | `POST /projects` | `{repo_url, title, deployed_url?}`; resolves and pins SHA; checks owner |
| | `PUT /projects/{id}/claims` | Criterion claims with pointers |
| | `POST /projects/{id}/evaluate` | Runs verification (≤ 25 s); stores results; emits evidence |
| | `GET /snapshots/compare?from=&to=` | §19.3 comparison |
| Recommendations | `GET /recommendations?snapshot=&active=` | Defaults to the latest snapshot |
| | `POST /recommendations/{id}/progress` | `{event: started\|marked_done\|dismissed\|reopened, note?}` |

## Authorization

All path-parameter resources are resolved through one
`get_owned_or_404(model, id, principal)` helper. **Every endpoint above has an
ownership test** (a second user gets 404, never a 200 that reveals another
user's data). 404 is used for both "not found" and "not yours" so existence is
never revealed.
