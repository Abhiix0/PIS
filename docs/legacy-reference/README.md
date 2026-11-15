# Legacy reference

This directory holds documents copied **verbatim** from the archived legacy
repository (the original "placement-readiness proxy" / first-generation
NexGauge). They are **historical reference only and may be inaccurate** with
respect to NexGauge 2.0. Treat them as leads, not facts.

The authoritative design for NexGauge 2.0 lives in `MVP_PLAN.md` and
`AI_AGENT_PROMPTS.md` at the repository root.

## What was copied

- `legacy-readme.md` — the legacy repository README (superseded; kept for history).
- `legacy-claude.md` — the legacy `CLAUDE.md` (known to be stale; superseded by
  the root `CLAUDE.md`).
- `legacy-contributing.md` — the legacy contributing guide.
- `adr-0002-provenance-and-missingness.md` — legacy ADR on provenance and
  missing-vs-zero. The *concept* (missing is not zero) is reused in 2.0; the
  schema is not.
- `adr-0003-immutable-snapshots-and-versioned-schemas.md` — legacy ADR on
  immutable snapshots and versioned comparison. The *idea* is reused.
- `provenance.md` — legacy provenance design notes.
- `auth-architecture.md` — legacy auth design (loopback PKCE, keychain). The
  flow is reused; the code is rewritten.
- `github-calendar-spike.md` — legacy research note on the GitHub calendar.

## What was deliberately NOT copied

- ML / model / forecasting documentation and code (`ml/`, `features/`,
  `models/`, `experiments/`).
- AWS Terraform (`deploy/aws/`) and any paid-infrastructure docs.
- Legacy seed/demo data (`sql/seed.sql`) and the legacy schema migrations.
- The LeetCode adapter and any prediction/scoring documentation.

The legacy source remains in this working tree as read-only reference under
its original paths (`app/`, `apps/`, `services/`, `ingest/`, `sql/`, `ml/`,
etc.). It is **not** the NexGauge 2.0 product and must not be imported into the
new code.
