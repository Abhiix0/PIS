# NexGauge 2.0 — Engine specification

Source of truth: `docs/PRODUCT_SPEC.md §16.4`, §17.4, §17.8, §18, §19.3. This document is
the formal specification of the pure engine. The worked examples here become
golden fixtures in `backend/tests/engine/golden/`. The engine imports **only**
the standard library and its own dataclasses.

## Notation

Per skill, the engine receives:

- **D** — declared level: `null` (none) or an ordinal for comparison only
  (`beginner=1`, `intermediate=2`, `advanced=3`). Never used to raise
  capability.
- **S** — observed signals mapped to the skill, each with `collected_at`
  (freshness window 30 days). May be empty.
- **A** — latest valid assessment attempt covering the skill: `{level ∈
  {0,1,2}, submitted_at, repeated: bool}` or `null`. Fresh if within 180 days.
  An attempt with fewer than 3 answered items in a level cannot establish that
  level (result level undefined → A is treated as `null` for that skill).
- **C** — highest artifact attestation: `{level ∈ {2,3}, method ∈ {D,H},
  verified_at, heuristic: bool}` or `null`. Fresh if within 90 days.
- **now** — injected time.
- **ceiling** — the maximum capability the skill can reach (from rubric/taxonomy
  metadata). `proficient` only for skills with a verified deterministic (D)
  level-3 criterion; otherwise `working`.

Freshness windows (proposed, unvalidated): `observed_signal` 30d, `assessed`
180d, `evaluated_artifact` 90d. `declared` has no window.

## R1–R9: combining evidence into capability

| Rule | Condition | Capability | Evidence status |
|---|---|---|---|
| R1 | No evidence of any class (D null, S empty, A null, C null) | `not_assessed` | `no_evidence` |
| R2 | Only D present (S empty, A null, C null) | `declared_only` | `insufficient` |
| R3 | S present, A null, C null | `indicated` | `insufficient` |
| R4 | A exists, C null | level A (0,1,2) | `valid` if A fresh else `stale` |
| R5 | C exists, A null | `working` (even if C=3: proficient needs A) | `valid` if C fresh else `stale` |
| R6 | A=2 and C=3 | `proficient` | `valid` if both fresh else `stale` |
| R7 | A=2 and C=2 | `working` | `valid` if both fresh else `stale` |
| R8 | A≤1 and C≥2 (disagree by ≥1 level; includes A=0) | the lower (A's level) | `conflicting` |
| R9 | All strong evidence stale (A and C exist but all past window) | last established level, marked stale | `stale` |

Notes:
- Declared evidence (D) and signals (S) are **always displayed alongside** but
  never used in R4–R9.
- If D exceeds the established level by ≥1, add a calibration note
  `calibration_declared_above_demonstrated` (neutral wording).
- Precedence when several statuses apply (§16.4):
  `conflicting` > `valid` > `stale` > `collection_failed` > `insufficient` > `no_evidence`.
- `collection_failed`: shown as a note on the source; does not override a
  `valid`/`stale` strong result. Included for completeness; most inputs have no
  collection failure.
- `proficient` requires A=2 **and** a fresh verified **D** level-3 attestation
  (R6). A heuristic (H) level-3 attestation cannot produce `proficient`
  (ceiling `working`).
- R5 with C=3 still yields `working` because `proficient` requires A.

### Confidence

| Confidence | Condition |
|---|---|
| `high` | Established, status `valid`, **both** A and C fresh and consistent |
| `medium` | Established, status `valid`, exactly one of A or C fresh |
| `low` | Anything else established (stale, conflicting), and all unestablished states |

## Worked examples — capability (R1–R9)

`f` = fresh, `s` = stale, `-` = absent.

### Example set A: the four unestablished states

| # | D | S | A | C | Capability | Status | Confidence | Rule |
|---|---|---|---|---|---|---|---|---|
| A1 | null | – | – | – | not_assessed | no_evidence | low | R1 |
| A2 | advanced | – | – | – | declared_only | insufficient | low | R2 |
| A3 | null | {repo_has_tests:f} | – | – | indicated | insufficient | low | R3 |
| A4 | beginner | {repo_has_ci:f} | – | – | indicated | insufficient | low | R3 (D shown alongside) |

### Example set B: assessment only (R4)

| # | D | S | A | C | Capability | Status | Confidence | Rule |
|---|---|---|---|---|---|---|---|---|
| B1 | null | – | level 1, f | – | foundational | valid | medium | R4 |
| B2 | null | – | level 2, f | – | working | valid | medium | R4 |
| B3 | null | – | level 0, f | – | not_yet_demonstrated | valid | medium | R4 |
| B4 | advanced | – | level 1, f | – | foundational | valid | medium | R4; calibration note (advanced vs foundational) |

### Example set C: artifact only (R5)

| # | D | S | A | C | Capability | Status | Confidence | Rule |
|---|---|---|---|---|---|---|---|---|
| C1 | null | – | – | level 2, D, f | working | valid | medium | R5 |
| C2 | null | – | – | level 3, D, f | working | valid | medium | R5 (proficient needs A) |
| C3 | null | – | – | level 3, H, f | working | valid | medium | R5 (heuristic cannot reach proficient) |

### Example set D: assessment + artifact agreeing (R6, R7)

| # | D | S | A | C | Capability | Status | Confidence | Rule |
|---|---|---|---|---|---|---|---|---|
| D1 | null | – | level 2, f | level 3, D, f | proficient | valid | high | R6 |
| D2 | null | – | level 2, f | level 2, D, f | working | valid | high | R7 |
| D3 | null | {repo_has_ci:f} | level 2, f | level 2, H, f | working | valid | high | R7; signal shown alongside |

### Example set E: conflict (R8)

| # | D | S | A | C | Capability | Status | Confidence | Rule |
|---|---|---|---|---|---|---|---|---|
| E1 | null | – | level 1, f | level 2, D, f | foundational | conflicting | low | R8 (lower = A=1) |
| E2 | null | – | level 0, f | level 2, H, f | not_yet_demonstrated | conflicting | low | R8 (lower = A=0) |
| E3 | null | – | level 1, f | level 3, D, f | foundational | conflicting | low | R8 (disagree by 2; lower = A=1) |

### Example set F: staleness (R9)

| # | D | S | A | C | Capability | Status | Confidence | Rule |
|---|---|---|---|---|---|---|---|---|
| F1 | null | – | level 2, s | – | working | stale | low | R9 |
| F2 | null | – | level 2, s | level 3, D, s | proficient | stale | low | R9 (last established = proficient) |
| F3 | null | – | level 1, f | level 2, D, s | foundational | valid | medium | R4 dominates; C stale ignored for level (A fresh) |

> F3 detail: one fresh strong item (A) establishes `foundational`; the stale
> artifact does not conflict (it is not fresh) so status is `valid`, confidence
> `medium` (only A fresh). This is R4 with a stale ignored C, not R9.

## G1–G4: gap analysis against a direction target T

For an established capability E (level number; unestablished states have no
level):

| Rule | Condition | gap_status | gap_size |
|---|---|---|---|
| G1 | E ≥ T **and** status `valid` | `met` | 0 |
| G2 | E < T | `gap` | T − E |
| G3 | capability unestablished (`not_assessed`/`declared_only`/`indicated`) | `unknown` | null (never a gap) |
| G4 | E ≥ T or E < T **but** status `stale` or `conflicting` | `unreliable` | T − E (informational, shown with re-verify prompt) |

Additional: if `T > ceiling`, set `target_exceeds_ceiling` true (reported, not
clamped). Unknown is **never** rendered as a gap.

### Worked examples — gaps

Target `T`, capability `E`, status, criticality `crit` (core/supporting).

| # | T | E (capability) | status | crit | gap_status | gap_size | notes |
|---|---|---|---|---|---|---|---|
| G-ex1 | 2 | working (2) | valid | core | met | 0 | |
| G-ex2 | 2 | foundational (1) | valid | core | gap | 1 | |
| G-ex3 | 2 | indicated (unestablished) | insufficient | core | unknown | null | not a gap |
| G-ex4 | 2 | working (2) | stale | core | unreliable | 0 | re-verify prompt |
| G-ex5 | 1 | not_yet_demonstrated (0) | valid | supporting | gap | 1 | |
| G-ex6 | 3 | working (2) | valid | core | gap | 1 | target above ceiling if ceiling=2 → target_exceeds_ceiling |

## Recommendation types and prioritization (§18)

| Type | Trigger | Completion rule (machine-checkable) |
|---|---|---|
| `assess_first` | required skill with gap status `unknown` | a submitted attempt for the module establishes the skill |
| `close_gap` | G2, size ≥ 1 | a later snapshot shows skill ≥ target, backed by **new** evidence |
| `reverify` | G4 stale | new fresh strong evidence for the skill |
| `resolve_conflict` | G4 conflicting | new evidence in the weaker class, or a retake |
| `corroborate` | supporting skill `indicated` with signals but unassessed | same as `assess_first`; lowest priority |

Prioritization (fixed order):
1. `assess_first` for `core` skills
2. `close_gap` for `core` skills by larger gap
3. `resolve_conflict`
4. `reverify`
5. `assess_first`/`close_gap` for `supporting` skills
6. `corroborate`

Ties break by **taxonomy order** (dimension order then skill order). At most
**5 active** recommendations; the rest are `active=false` backlog. Each
recommendation includes: target skill, problem, supporting evidence refs,
"why this one first" (rendered from the order rule), action, expected outcome,
completion rule. A recommendation is never worded as a hiring/placement outcome
promise. A recommendation is never produced for a skill above its ceiling.

### Worked examples — recommendations

Direction `backend` (targets: BE.api_design=2 core, DB.querying=2 core,
PF.core_constructs=2 core, SE.testing=2 supporting, …).

| # | Skill state | Output (ordered, active) |
|---|---|---|
| R-ex1 | All skills `not_assessed`; BE.api_design core T=2 unknown | [1] assess_first BE.api_design (core, unknown), [2] assess_first DB.querying (core, unknown), [3] assess_first PF.core_constructs (core, unknown), … (cap 5 active; supporting assess_first fills remaining slots before corroborate) |
| R-ex2 | BE.api_design foundational (gap 1, valid, core); DB.querying working (met); SE.testing indicated (supporting, signals, unassessed) | [1] close_gap BE.api_design (core, gap 1), … then corroborate SE.testing in backlog/last |
| R-ex3 | DB.transactions_integrity working but `stale` (core, T=2) | [1] reverify DB.transactions_integrity |
| R-ex4 | SE.testing working but `conflicting` (core, T=2) | [1] resolve_conflict SE.testing |
| R-ex5 | All targets `met` and valid | active list empty; result `"no_gaps"` with an honest note about unknowns |

Ordering tie example: two core skills both `assess_first` and both unknown →
taxonomy order breaks the tie (dimension PF before BE before DB before SE; skill
order within dimension as listed in §15.1).

## Comparison labels (§19.3)

For snapshot A (earlier) and B (later), per skill, B is labelled:

| Label | Condition |
|---|---|
| `improved` | established level in B > A (or A unestablished and B established), the supporting strong evidence in B is **new** (not the same attempt/criterion rows as A), the driving attempt has no `repeated_items` flag, and `taxonomy_version`/`ruleset_version`/`bank_version` are equal or mapped as `rename` |
| `regressed` | established level decreased (reason shown: new attempt result, not "inactivity") |
| `confidence_changed` / `status_changed` | e.g. stale→valid, conflict resolved, with no level change |
| `new_evidence_only` | counts by class changed but no level change |
| `not_comparable` | versions differ without a mapping, or the skill is present in only one snapshot (reason shown) |

GitHub signal changes are listed under `new_evidence_only` and are **never**
counted as improvement. The comparison also lists recommendations completed
between the two dates, split into `marked_done` and `auto_verified`.

### Worked examples — comparison

| # | Snapshot A | Snapshot B | Label | Reason |
|---|---|---|---|---|
| C-ex1 | foundational (attempt #10, valid) | working (attempt #11, new, valid, not repeated) | improved | level 1→2 via new non-repeated assessed evidence |
| C-ex2 | working (attempt #10) | working (attempt #11, new) but level unchanged | new_evidence_only | new evidence, no level change |
| C-ex3 | foundational (attempt #10) | working (attempt #11, repeated_items=true) | new_evidence_only | improvement via repeated items is NOT labelled improved |
| C-ex4 | foundational (snapshot v1.0 taxonomy) | skill exists only in v1.1 taxonomy | not_comparable | present in only one snapshot (versions differ) |
| C-ex5 | working (attempt #10) | foundational (attempt #11, lower) | regressed | new attempt result lowered the level |
| C-ex6 | working (stale) | working (valid, re-verified) | status_changed | stale→valid, no level change |
| C-ex7 | indicated (signals only) | indicated (new signals only, no assessment) | new_evidence_only | GitHub-signal-only change is never improvement |

## Determinism and CGPA exclusion

- Outputs are sorted; no dict-order or clock dependence beyond the injected
  `now`.
- `now` is the only time input and is passed in.
- **CGPA is not a field of any engine dataclass.** Adding signals or
  declarations never changes an established capability. Removing all evidence
  yields `not_assessed`. Output never contains `None`/`NaN` for required fields.
- Adding GitHub signals or declarations to a user with an established
  capability leaves that capability, status and confidence unchanged
  (property-test invariant).
