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

## Endpoints

| Area | Method + path | Purpose / key behavior |
|---|---|---|
| Health | `GET /health` | Liveness |
| | `GET /health/ready` | Readiness: DB reachable + Alembic head (unauthenticated) |
| Me | `GET /me` | User + profile + onboarding state |
| | `PUT /me/profile` | Upsert profile; validates ranges; `direction_key` must exist |
| | `GET /me/export` | Full JSON export (rate-limited) |
| | `DELETE /me` | Body `{confirm: "DELETE"}`; hard delete |
| | `POST /me/logout` | Sets `sessions_valid_after = now()` |
| Taxonomy | `GET /taxonomy` | Current skills + versions |
| | `GET /directions` | Directions with targets |
| Declarations | `GET /me/declarations`, `PUT /me/declarations` | Bulk upsert as `declared` evidence (none/beginner/intermediate/advanced) |
| GitHub | `GET /integrations` | Connection state |
| | `PUT /integrations/github` | `{username}`; regex-validated; replaces prior connection as history |
| | `DELETE /integrations/github?delete_data=bool` | Disconnect; optional data removal |
| | `POST /integrations/github/sync` | Inline sync (≤ 25 s); returns the run. 409 if running; 429 inside cooldown (15 min) |
| | `GET /sync-runs`, `GET /sync-runs/{id}` | History |
| Evidence | `GET /evidence?skill=&strength_class=&status=&include_superseded=&cursor=&limit=` | Evidence explorer |
| | `GET /evidence/{id}` | Detail with provenance |
| Assessments | `GET /assessment-modules` | Modules, status, last result, cooldown end |
| | `POST /assessment-modules/{key}/attempts` | Create (or resume) attempt; returns items **without keys** |
| | `PUT /attempts/{id}/responses/{item_id}` | Autosave one response (only while in_progress) |
| | `POST /attempts/{id}/submit` | Score; returns per-skill results + explanations |
| | `GET /attempts`, `GET /attempts/{id}` | History; item explanations only after submit |
| Projects | `GET /rubrics/project` | Criteria list for the UI |
| | `POST /projects` | `{repo_url, title, deployed_url?}`; resolves and pins SHA; checks owner |
| | `PUT /projects/{id}/claims` | Criterion claims with pointers |
| | `POST /projects/{id}/evaluate` | Runs verification (≤ 25 s); stores results; emits evidence |
| | `GET /projects`, `GET /projects/{id}`, `DELETE /projects/{id}` | |
| Snapshots | `POST /snapshots` | 201 new, or 200 existing when digest is identical |
| | `GET /snapshots`, `GET /snapshots/{id}` | List/detail with skill rows |
| | `GET /snapshots/{id}/skills/{skill_key}` | Explanation + evidence refs |
| | `GET /snapshots/compare?from=&to=` | §19.3 comparison |
| Recommendations | `GET /recommendations?snapshot=&active=` | Defaults to the latest snapshot |
| | `POST /recommendations/{id}/progress` | `{event: started\|marked_done\|dismissed\|reopened, note?}` |

## Authorization

All path-parameter resources are resolved through one
`get_owned_or_404(model, id, principal)` helper. **Every endpoint above has an
ownership test** (a second user gets 404, never a 200 that reveals another
user's data). 404 is used for both "not found" and "not yours" so existence is
never revealed.
