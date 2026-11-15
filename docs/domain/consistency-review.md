# NexGauge 2.0 — Consistency review

A numbered list of inconsistencies, ambiguities, and missing decisions found
while writing `domain-model.md`, `engine-spec.md`, `content-schemas.md`, and
`api-contract.md` against `MVP_PLAN.md`. Each has a recommended resolution.
Significant conflicts require an ADR and owner decision before code is written.

## Findings

1. **Freshness window for `assessed` — 180 vs 365 days.**
   `MVP_PLAN.md §16.3` says 180 days for `assessed`. The Kiro `tasks.md` subtask
   5.7 says "assessed (365 days)". Resolution: follow the authoritative
   `MVP_PLAN.md` (180 days). The Kiro task value is treated as a typo.
   Status: resolved (no ADR needed).

2. **`engine/` location — root `engine/` vs `backend/src/nexgauge/engine`.**
   `MVP_PLAN.md §22` puts the engine at `backend/src/nexgauge/engine` (a module
   inside the backend package, importing only stdlib + its own dataclasses).
   The repository currently has a top-level `engine/` placeholder, and the Kiro
   `tasks.md` (Task 4) describes a standalone `engine/` package. Resolution: the
   plan is authoritative — the pure engine lives at
   `backend/src/nexgauge/engine/`. The top-level `engine/` placeholder is left
   empty and unused. The import-linter contract enforces that
   `nexgauge.engine` imports only stdlib + its own dataclasses. (No code
   change; just clarifies where Phase 5 lands.)
   Status: resolved.

3. **`desktop/` vs legacy `apps/desktop/`.**
   `MVP_PLAN.md §23` and the prompts use `desktop/` for the new Tauri app. The
   legacy desktop app lives at `apps/desktop/`. Resolution: build the new app
   at `desktop/`; leave `apps/desktop/` as read-only legacy reference.
   Status: resolved.

4. **`deploy/` collision.**
   The legacy repo has `deploy/aws/`. The plan wants `deploy/docker-compose.yml`
   and a production container. Resolution: add new files under `deploy/`; leave
   `deploy/aws/` untouched (it is excluded by decision §10 and not used).
   Status: resolved.

5. **`engine-spec` example F3 precedence vs R9 wording.**
   R9 says "all strong evidence stale → last established level, stale". When
   exactly one strong source is fresh (A fresh, C stale), R4 applies and C is
   ignored for level/confidence (status `valid`, confidence `medium`). The spec
   clarifies this so R9 is only "all strong evidence stale". This matches the
   precedence `valid > stale`. No plan change needed; documented in engine-spec.
   Status: resolved.

6. **`R5` with C=3 and ceiling.**
   R5 yields `working` even when C=3 (proficient needs A). This is explicit in
   the plan table. Documented in engine-spec example C2/C3.
   Status: resolved.

7. **Heuristic level-3 attestation.**
   The plan says `proficient` needs a verified **D** level-3 criterion; an H
   criterion attests level 2 at most for the *proficient* purpose. The
   `artifact_ceiling` per skill encodes this (3 only for the three SE skills with
   D level-3 criteria). `content/taxonomy/1.0/skills.yaml` encodes ceiling per
   skill; the rubric encodes which criteria are D vs H.
   Status: resolved.

8. **Recommendation ordering for `corroborate`.**
   §18 fixed order places `corroborate` last (step 6). The 5-active cap may
   push `corroborate` into backlog before it is ever active. This is intended
   ("at most 5 active; the rest are backlog"). Documented in engine-spec R-ex2.
   Status: resolved.

9. **Comparison when A unestablished and B established.**
   §19.3 says "improved" when "A unestablished and B established", with new
   strong evidence. Example C-ex1 uses A=foundational→B=working. The
   A-unestablished→B-established case (e.g. `not_assessed`→`foundational` via a
   new attempt) is also `improved`. Both are covered by the rule.
   Status: resolved.

10. **`collection_failed` precedence and engine input.**
    §16.4 lists `collection_failed` in precedence. It primarily affects the
    *source* display, not capability, when a valid/stale strong result exists.
    The engine treats `collection_failed` as a per-source note that does not
    override `valid`/`stale`. Inputs include a `collection_failed` flag per
    non-declared source. Documented in engine-spec.
    Status: resolved.

## What was checked and found consistent

- Taxonomy 1.0 (12 skills / 4 dimensions) and targets (§15.1, §15.3) are
  internally consistent; every target references an existing skill and a level
  in {1,2}; MVP targets never exceed 2.
- Evidence strength classes and ceilings (§16.1) match the capability table
  (§15.2) and the proficient rule (§17.4 R6, §17.5).
- The API endpoint list (§25) covers every entity in §24 and every feature in
  §13.2.
- Immutability/deletion-bypass trigger design (§24) is consistent across
  `attempt_results`, snapshot tables, `recommendations`, `audit_events`, and
  `recommendation_progress`.

No finding requires changing a number, rule, or default in `MVP_PLAN.md`. The
two places where the Kiro `tasks.md` differs from the plan (180 vs 365 days;
`engine/` location) are resolved in favor of the authoritative plan and noted
above.
