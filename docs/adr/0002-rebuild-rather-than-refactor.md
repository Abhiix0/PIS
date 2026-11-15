# ADR 0002: Rebuild rather than refactor the legacy system

Date: 2026-11-15
Status: Accepted

## Context

The legacy repository (this working tree's `app/`, `apps/`, `services/`,
`ingest/`, `sql/`, `ml/`, `models/`, `features/`, `experiments/`, `dashboard/`,
`insights/`, legacy `docs/` and `tests/`) implements a "placement-readiness
proxy" from GitHub/LeetCode/CGPA *activity*. `MVP_PLAN.md §8` audited it: tests
pass (352 backend, 99 desktop), but the unit of assessment is wrong (activity,
not skill); there is no skill taxonomy, no structured assessment, no project
evidence; business logic lives in routers; demo and real data share tables;
synthetic ML is coupled into the schema and boot sequence. Very little code is
worth carrying over unchanged (`MVP_PLAN.md §9`).

## Decision

Build NexGauge 2.0 as new code under `backend/`, `desktop/`, `content/`,
`engine/`, `e2e/`, and `deploy/` (new files). Reuse *concepts* (provenance,
missing-vs-zero, immutable snapshots, versioned comparison, privacy controls,
PKCE loopback auth) re-implemented against the new skill-based domain. Do not
import legacy code into the new product. Leave the legacy code in place as
read-only reference (do not delete it); copy only the five reference docs listed
in Prompt 0.1 into `docs/legacy-reference/`.

## Alternatives considered

- Refactor the legacy code in place: rejected — the root problem (wrong unit of
  assessment) pervades the schema and every service; refactoring would carry the
  activity-based design forward.
- Fork the legacy repo and prune: rejected — demo/real data sharing, ML coupling,
  and raw-SQL routers would still need to be ripped out; a clean rebuild is
  clearer and reviewable.

## Consequences

A clean, modular, skill-based system. Legacy concepts are preserved as
reference but re-implemented. The legacy code remains in the tree as
read-only reference, which keeps history but means reviewers must distinguish
new code from legacy code by path (new code is under the listed directories).
