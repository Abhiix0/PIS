# API v1

The NexGauge 2 HTTP contract is maintained in
[`../domain/api-contract.md`](../domain/api-contract.md) and exposed at
`/openapi.json` when the backend is running. This page intentionally does not
duplicate route schemas or claim coverage beyond recorded test results.

All user routes use a verified OIDC bearer token. The API derives the owner from
the token and scopes each resource query to that user. `/health` and
`/health/ready` are unauthenticated. Errors use RFC 9457
`application/problem+json` with stable `code` and `request_id` fields.

The root PIS routes and historical forecast endpoints are separate legacy
implementation; they are not aliases for the NexGauge 2 API.
