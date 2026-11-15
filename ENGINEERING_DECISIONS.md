# Engineering Decisions

This file holds the ADR index and the AI collaboration log.

## ADR index

| ADR | Title | Status |
|---|---|---|
| [0001](docs/adr/0001-record-architecture-decisions.md) | Record architecture decisions | Accepted |
| [0002](docs/adr/0002-rebuild-rather-than-refactor.md) | Rebuild rather than refactor the legacy system | Accepted |
| [0003](docs/adr/0003-evidence-classes-and-categorical-capability.md) | Evidence classes and categorical capability (no composite score) | Accepted |

ADR files live in `docs/adr/`. Use the template in `docs/adr/0000-template.md`.

## How decisions are made here

- Defaults in `MVP_PLAN.md §12` are not changed without the owner's approval.
- Add an ADR whenever: a §12 default changes, a plan assumption is found wrong,
  or an AI proposal was rejected and the reasoning should persist.
- Each ADR: Context, Decision, Alternatives, Consequences, Status.

## AI collaboration log

One entry per prompt. Template:

```
Prompt X.Y | date | what the agent proposed that I changed/rejected and why |
bugs I found that tests missed | failures I debugged (cause, fix) | ADR links
```

| Prompt | Date | Notes |
|---|---|---|
| 0.1 | 2026-11-15 | Built in-place in the existing workspace rather than a new sibling repo (user instruction: planning docs are in this repo). Backed up colliding legacy root docs (README/CLAUDE/CONTRIBUTING) to docs/legacy-reference/ instead of deleting them. Copied the five plan-specified legacy reference docs verbatim with a header note. Legacy code left untouched as read-only reference. |
| 0.2 | 2026-11-15 | Wrote CLAUDE.md with the Standing Preamble verbatim. Commands marked UNVERIFIED pending the prompts that run them. |
| 0.3 | 2026-11-15 | Wrote domain-model, engine-spec (worked examples for R1-R9, G1-G4, recommendations, comparison), content-schemas, api-contract, consistency-review. Resolved two Kiro tasks.md vs MVP_PLAN conflicts in favor of the plan (assessed freshness 180d not 365d; engine lives at backend/src/nexgauge/engine not root engine/). Taxonomy 1.0 YAML validated: 12 skills, 4 dimensions, 2 directions, all targets reference existing skills with level in {1,2}. |
| 1.1 | 2026-11-15 | Built backend skeleton: settings (pip over uv, ADR 0004), errors (problem+json RFC 9457), JSON logging with Authorization redaction, injectable clock, pure-ASGI middleware (request-id, body-size cap for fixed+chunked, request logging), app factory with /health, import-linter contracts. Initially used BaseHTTPMiddleware which caused nondeterministic TestClient/anyio deadlocks; rewrote as pure-ASGI middleware to fix. import-linter `independence` contract option `unwanted_imports` invalid in v2.16; used `forbidden` contract for engine isolation. Proved the negative (violating import fails) once without committing. |
