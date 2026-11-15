# NexGauge 2.0

> **Status: pre-implementation.** NexGauge 2.0 is being built phase by phase.
> No feature is claimed to work until it is implemented and tested. See
> `IMPLEMENTATION_PROGRESS.md` for the current state.

NexGauge is an **evidence-based Personal Career Intelligence System** for an
individual technical student. It shows, with receipts, which software skills a
student has **demonstrated**, which they have only **claimed**, and which are
**unknown** against a chosen career direction, then gives traceable next steps
and tracks whether the *evidence* (not the activity volume) changed.

It is a desktop-first tool (Tauri 2 + React + TypeScript) backed by a modular
FastAPI monolith (Python 3.12, SQLAlchemy 2, Alembic, PostgreSQL).

## What NexGauge is

- A per-**skill** map of capability using a small, honest taxonomy
  (taxonomy 1.0: 4 dimensions / 12 skills).
- Four evidence strength classes kept separate and never merged silently:
  `declared` (self-report), `observed_signal` (public GitHub tree), `assessed`
  (server-scored assessment), `evaluated_artifact` (deterministic project
  verification).
- Categorical capability states — `not_assessed`, `declared_only`,
  `indicated`, and established levels `not_yet_demonstrated`, `foundational`,
  `working`, `proficient` — each with a stated meaning.
- Immutable snapshots, deterministic recommendations, and history comparison
  that only labels improvement from genuinely new strong evidence.
- Traceability: every conclusion carries rule ids and links to the evidence
  behind it.

## What NexGauge is not

- **No placement or hiring predictions.**
- **No composite "readiness" score.** Capability is categorical, not a number.
- **No treating missing data as zero.** "Not assessed" is not "assessed and
  failed".
- **No GitHub activity as proof of skill.** Public signals can at most
  *indicate* a skill; they never establish capability.
- **No fabricated assessment results or fake AI/ML.** The engine is pure,
  deterministic, explainable logic.
- **No recommendations without supporting evidence.**
- **No mixing of synthetic demo data with real user data.** Demo data lives
  only in a separate throwaway database.

## Principles (summary)

1. Four evidence categories, never merged silently.
2. Missing is not zero.
3. No composite score, no prediction.
4. Every conclusion has a rule id and evidence references.
5. Uncertainty is a first-class output.
6. Snapshots are immutable.
7. Business rules live on the server; the client only renders.
8. Privacy by default (public GitHub data only, user-controlled deletion, CGPA
   never enters the engine).
9. Smaller and complete beats larger and unfinished.

The authoritative specification is `MVP_PLAN.md`; the build order is in
`AI_AGENT_PROMPTS.md`. Domain contracts are in `docs/domain/`. Architecture
decisions are in `docs/adr/`. The legacy product is documented (for reference
only) in `docs/legacy-reference/`.

## License

MIT. See `LICENSE`.
