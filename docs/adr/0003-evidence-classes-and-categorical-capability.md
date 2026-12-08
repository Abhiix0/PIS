# ADR 0003: Evidence classes and categorical capability (no composite score)

Date: 2026-11-15
Status: Accepted

## Context

`docs/PRODUCT_SPEC.md §15–§17` defines the core domain. The legacy product collapsed
heterogeneous signals into a numeric "readiness" derived from activity counts,
producing false precision. The plan mandates that evidence of different
strengths be kept separate and that capability be categorical with stated
meanings and explicit uncertainty.

## Decision

Four evidence strength classes, never merged silently (`docs/PRODUCT_SPEC.md §16.1`):
`declared` (self-report, ceiling `declared_only`), `observed_signal` (public
GitHub tree, ceiling `indicated`), `assessed` (server-scored attempt, ceiling
`working`), `evaluated_artifact` (deterministic project verification, ceiling
`proficient` only for the three skills with deterministic level-3 criteria).

Capability is categorical, in two groups (`docs/PRODUCT_SPEC.md §15.2`):
unestablished (`not_assessed`, `declared_only`, `indicated`) and established
(`not_yet_demonstrated`, `foundational`, `working`, `proficient`). There is no
composite numeric score and no prediction of hiring or placement. Every
conclusion carries rule ids and evidence references. Confidence is a
first-class output (`high`/`medium`/`low`). Missing is never zero: `not_assessed`
is distinct from `not_yet_demonstrated`. The engine is pure and deterministic.

## Alternatives considered

- A weighted composite score: rejected by the plan and the product principles
  — false precision, hides what is and is not demonstrated.
- Treating GitHub activity as proof: rejected — activity signals effort
  volume, not skill; capped to `indicated`.
- ML predictions: excluded (`docs/PRODUCT_SPEC.md §13.1 N1`).

## Consequences

The UI renders server-produced categorical states and never computes
capability. Comparisons can only label improvement from genuinely new strong
evidence. Thresholds and target profiles are proposed and unvalidated, and the
product says so. `proficient` is reachable for only three skills in the MVP;
every other skill's ceiling is `working`.
