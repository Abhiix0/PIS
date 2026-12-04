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

## Implemented endpoints (through Phase 05B)

These routes are mounted and covered by tests. Privacy export and account
deletion remain later-phase work.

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
| Project verification | `GET /api/v1/rubrics/project`, `GET, PUT /api/v1/projects/{id}/claims`, `POST /api/v1/projects/{id}/evaluate`, `GET /api/v1/projects/{id}/verification/latest` | Versioned rubric, safe repository-relative pointers, bounded public GitHub checks at a pinned commit, and evidence only for verified criteria when the public repository owner matches the connected username |
| Structured assessment | `GET /api/v1/assessment-modules`, `POST /api/v1/assessment-modules/{key}/attempts`, `GET /api/v1/attempts`, `GET /api/v1/attempts/{id}`, `PUT /api/v1/attempts/{id}/responses/{item_id}`, `POST /api/v1/attempts/{id}/submit`, `POST /api/v1/attempts/{id}/abandon` | Versioned module banks, resumable attempts, private answer keys, server scoring, 24-hour cooldown and assessed evidence; production banks remain disabled pending owner review |
| Assessment snapshots | `POST /api/v1/snapshots` | Creates an immutable snapshot (201) or returns the latest identical-input snapshot (200); incomplete profiles receive an explicit insufficient-profile result |
| Assessment snapshots | `GET /api/v1/snapshots/latest`, `GET /api/v1/snapshots/{id}` | Latest or owner-scoped snapshot with findings, rule ids, explanations, evidence provenance and limitations |
| Assessment history | `GET /api/v1/snapshots?limit=&cursor=` | Owner-scoped keyset history; cursor is the prior page's snapshot id |
| Skill finding | `GET /api/v1/snapshots/{id}/skills/{skill_key}` | One finding from an owned snapshot |
| Snapshot comparison | `GET /api/v1/snapshots/compare?from=&to=` | Owned, version-aware comparison; improvement requires eligible new evidence, and manual completion remains distinguished from automatic verification |
| Recommendations | `GET /api/v1/recommendations?snapshot=&active=` | Immutable, prioritized actions for the requested or latest snapshot |
| Recommendation progress | `POST /api/v1/recommendations/{id}/progress` | Append-only progress events; automatic verification is system-generated only |

## Later-phase endpoints (not implemented)

| Area | Method + path | Purpose / key behavior |
|---|---|---|
| | `GET /me/export` | Full JSON export (rate-limited) |
| | `DELETE /me` | Body `{confirm: "DELETE"}`; hard delete |

## Authorization

Protected records are queried by authenticated owner at each route; caller
identifiers are not accepted as authorization inputs. PostgreSQL-backed tests
cover ownership and cross-account reads for profiles, attempts, projects,
verification runs, evidence and snapshots. A second user receives 404 for
another account's resource so its existence is not revealed.
