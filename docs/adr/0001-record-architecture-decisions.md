# ADR 0001: Record architecture decisions

Date: 2026-11-15
Status: Accepted

## Context

NexGauge 2.0 is being built largely through AI-assisted prompts
(`AI_AGENT_PROMPTS.md`). Defaults can be silently changed unless decisions are
recorded. `docs/PRODUCT_SPEC.md §33` requires an ADR index plus `docs/adr/NNNN-title.md`
and a running AI collaboration log.

## Decision

Record every significant architecture decision as an ADR in `docs/adr/` using
the template `0000-template.md`. Keep an index in `ENGINEERING_DECISIONS.md`.
Add an ADR whenever a default in `docs/PRODUCT_SPEC.md §12` changes, a plan assumption
is found wrong, or an AI proposal was rejected and the reasoning should persist.

## Alternatives considered

- Keep decisions only in commit messages: rejected — too hard to find and
  review.
- Keep decisions only in `docs/PRODUCT_SPEC.md`: rejected — the plan is the source of
  truth and should not be rewritten to record deviations; deviations belong in
  ADRs and "Status notes" at the top of the plan.

## Consequences

Decisions are reviewable and durable. The AI collaboration log is the primary
evidence of directing and reviewing an AI assistant (`docs/PRODUCT_SPEC.md §39`).
