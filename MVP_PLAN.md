# NexGauge 2.0 — MVP Plan

**Status:** authoritative plan for the rebuild. **Date:** 2026-11-12.
**Basis:** direct inspection of `PIS-main.zip` (280 files). Where something was not run or not read, this document says so. "Verified" means I executed it; "read" means I inspected source only; "claimed" means a document says it and I did not confirm.

Conventions: **[V]** verified by running, **[R]** read in source, **[C]** claimed by docs only, **[D]** design decision made in this plan, **[O#]** open decision with a recommended default (see §12).

---

## 1. Executive summary

NexGauge 2.0 is a desktop-first tool that helps a technical student see **what they can demonstrate, what is only claimed, and what is unknown** for a small set of software-engineering skills, then gives traceable next steps and tracks whether those steps change the evidence.

The old repository is a well-tested backend and a clean desktop shell built around a **different product**: a "placement-readiness proxy" from GitHub/LeetCode/CGPA activity. Its latest layer (`rules-v1`) is honest about uncertainty, but it evaluates *activity*, not *skills*. It has no skill taxonomy, no structured assessment, no project evidence, no skill-level recommendations. The valuable parts are **concepts** (provenance, missing-vs-zero, immutable snapshots, versioned comparison, privacy controls, PKCE loopback auth). Very little code should be carried over unchanged.

**Recommended architecture:** modular monolith. FastAPI + SQLAlchemy 2 + Alembic + PostgreSQL; a **pure, deterministic engine** (no DB, no I/O) that turns stored evidence into per-skill capability states; React/TypeScript/Vite/TanStack Query inside Tauri 2; generated TypeScript types from the OpenAPI schema; Google OIDC (Authorization Code + PKCE, loopback redirect) with tokens in the OS keychain; ₹0 hosting on Render free + Neon free, with a one-command local Docker Compose run as the guaranteed fallback.

**MVP scope:** one complete journey (§6), taxonomy 1.0 = **4 dimensions / 12 skills**, **72 authored assessment items**, 2 career directions, GitHub public-signal evidence, project evidence with deterministic verification, immutable snapshots, deterministic recommendations, progress tracking, history comparison, export/delete. Taxonomy expands to 7 dimensions / 21 skills post-MVP without breaking history (§15.4). The expansion itself is a demonstration of the versioning design.

**What would make this fail:** (1) the question bank is real authoring work (72 reviewed items) and is the largest non-code task; (2) free-tier hosting terms are unverified here; (3) over-building. Cut scope before cutting evidence honesty.

---

## 2. Product vision

A student can open NexGauge at any time and answer, with receipts:

1. Which skills have I **demonstrated** (assessment or verified project artifact), as opposed to merely claimed or loosely hinted at by public repos?
2. Where are the **gaps** against a chosen career direction, and which are merely **unknown** because I haven't been assessed?
3. What should I do **next**, and why that first?
4. After I did it, did the **evidence** change? (Not: did I do more activity.)

Success is a student who returns every few weeks, adds new evidence, and sees an honest diff.

## 3. Problem statement

Students accumulate courses, repositories, and practice without a defensible picture of capability. Existing platforms deliver content; they don't separate *claimed* from *demonstrated*. Naive tools make it worse by converting activity (commits, solved-problem counts) into scores, which signal effort volume, not skill, and produce false precision.

NexGauge's problem is therefore **evidence quality**, not content delivery: collect evidence of different strengths, label it honestly, combine it by explicit rules, and show uncertainty.

## 4. Target users

Individual college students in CS/IT/related engineering programs, 2nd year to final year, preparing for software internships or first jobs. Desktop-first (Windows primary; see O3). Comfortable with GitHub. Not users: recruiters, institutions, hiring managers (no sharing, no cohort analytics in MVP).

## 5. User personas

| Persona | Situation | What they need | Failure mode to avoid |
|---|---|---|---|
| **Asha**, 3rd-year CS | Many tutorials, 3 repos, unsure if she is "backend-ready" | A per-skill map showing which backend skills are demonstrated vs unknown | Telling her she is "70% ready" |
| **Ravi**, 2nd-year IT | Declares "advanced" in databases from a course | To see declared vs demonstrated honestly, without being shamed | Silent downgrade without explanation |
| **Meera**, final-year | Strong projects, never tested formally | A way to turn project artifacts into verified evidence | Treating a high commit count as proof |

## 6. Primary user journey

1. Sign in with Google (PKCE, system browser). 2. Complete profile (name, branch, graduation year, optional CGPA). 3. Pick a career direction. 4. Optionally declare self-assessed levels per skill. 5. Connect public GitHub username; run a sync (observed signals). 6. Take assessment modules (any order; resumable). 7. Submit a project with claims + pointers; run verification. 8. Generate a snapshot. 9. Read the report: per-skill state, confidence, gap vs target, explanation, evidence list. 10. Read prioritized recommendations. 11. Track actions (start, mark done, dismiss). 12. Add new evidence, generate a second snapshot. 13. Compare snapshots.

Steps 4 and 5 are optional; the journey must be completable without GitHub.

## 7. Product principles

P1. **Four categories, never merged silently:** declared, observed, demonstrated, derived.
P2. **Missing is not zero.** "Not assessed" ≠ "assessed and not demonstrated".
P3. **No composite score, no prediction.** Categorical states with stated meanings.
P4. **Every conclusion has a rule id and evidence references** that the UI can display.
P5. **Uncertainty is a first-class output** (evidence status + confidence), including the ceiling a given evidence type can reach.
P6. **Snapshots are immutable.** Improvement is claimed only from new strong evidence under comparable rules.
P7. **Business rules live on the server;** the client renders what the engine produced.
P8. **Privacy by default:** public GitHub data only, user-controlled deletion, CGPA never enters the engine.
P9. **Smaller and complete beats larger and unfinished.**

---

## 8. Previous implementation audit

### 8.1 What was actually verified

Environment: Python 3.12.3, PostgreSQL 16 (installed locally in my sandbox; the repo's CI pins Python 3.11 and PostgreSQL 15, so this is not the same environment).

| Check | Result |
|---|---|
| Full backend suite, `pytest tests` (random ordering disabled) | **[V] 352 passed** against a real Postgres, using the repo's own throwaway-DB fixtures |
| DB-free subset (`PIS_TESTS_NO_DB=1`) | **[V] 144 passed** |
| `ruff check .` | **[V] clean** |
| Desktop `npm ci`, `vitest run`, `tsc --noEmit` | **[V] 99 passed, 1 skipped; no type errors** |
| `mypy`, coverage floor, `ruff format --check` | **Not run** |
| Docker build/compose, `tauri build`, installer, live IdP, live GitHub, Terraform, remote CI, Playwright | **Not run / not verified** |

Passing tests prove the old product behaves as its own tests describe. They say nothing about whether it is the right product.

### 8.2 Not inspected in depth
`docs/` (about 45 files; read the headline claims only), `ingest/validators.py`, `app/routers/admin.py` beyond its imports, `.github/workflows/release.yml`, most desktop screens, and the quality of individual test assertions.

### 8.3 Component audit

Classes: **1** implemented and functional · **2** implemented but incomplete · **3** architecturally unsuitable · **4** experimental/unverified · **5** documented not implemented · **6** unnecessary for the new MVP · **7** worth keeping as reference.

| Component (path) | Class | Evidence and notes |
|---|---|---|
| API routes `app/routers/v1.py` (467 lines) | 1, 3 | Works per tests. But SQL and business logic live in the router, e.g. `_build_evidence` (line 199) and `create_assessment` (lines 320–346). Docs claim 31 routes; I did not recount. |
| Auth `app/auth.py` | 1, 4, 7 | RS256 verify with required `exp/iat/sub`, issuer and audience checks, fail-closed when unconfigured, `sessions_valid_after` revocation. Tested with a mocked key seam; **never run against a live IdP**. `_load_user` does `INSERT … ON CONFLICT DO UPDATE` on **every authenticated request** (a write per request). Broad `except Exception` hides failure causes from logs. |
| Schema/migrations `sql/migrations/000–009`, `ingest/migrate.py` | 1, 3, 7 | Custom migration runner and raw SQL. Two files share the prefix `001_`. `students`, `coding_activity`, `github_activity` legacy tables remain. `profiles.origin` (`real/demo/legacy_seed`) **mixes demo and real rows in one table**, which violates the new "demo fully separate" rule. The CHECK constraints for provenance/value_state are good and worth re-deriving. |
| Immutability triggers (007, 008) | 1, 7 | `assessments` blocks UPDATE; `audit_events` blocks UPDATE/DELETE. Note `assessments` still permits DELETE (needed for account deletion). Good pattern. |
| Sync lifecycle `services/sync.py` | 1, 7 | Commits the `sync_runs` row before calling the provider; append-only observations; partial unique index allows one running sync. Background execution plus stale-run handling is more machinery than the MVP needs. |
| GitHub adapter `ingest/github_api.py` | 1, 7 | Timeouts, bounded retries, rate-limit mapping, username regex. Collects **activity** (repo count, commit counts via page-count trick, optional GraphQL calendar). Unauthenticated budget is 60 requests/hour **per server IP**, shared by all users. Calendar collection defaults off (`GITHUB_CALENDAR_ENABLED=false`), so by my reading D1 can never leave `no_evidence` in default config **[R]**. |
| LeetCode adapter `ingest/leetcode_api.py` | 1, 6 | Disabled by default; unofficial source. Out of scope per decision. |
| Assessment `services/assessment.py` (`rules-v1`) | 1, 7 | Pure function of snapshot and clock; states `no_evidence/stale/partial/sufficient/source_failed`; every threshold labelled "proposed, unvalidated". **Measures activity (GitHub consistency, repo footprint, LeetCode volume, CGPA context), not skills.** `STALE_DAYS = 7` is arbitrary. |
| Recommendations `services/recommendations.py` | 1, 2, 7 | Eight fixed rules. Actions are generic ("Solve a few practice problems"). No skill, no completion criteria, no progress. `compare_results` correctly refuses to difference values across differing versions. |
| ML `ml/`, `features/`, `models/`, `experiments/`, `ml/forecast/` | 6 | `ml/labels.py` generates labels from a weighted formula plus seeded Gaussian noise (σ=5) on about 8 seed students. The repo's own docs say it predicts nothing real. Decision 5 already forbids this. |
| Admin retrain `app/routers/admin.py` | 6 | Operator retrain/approve/activate for the ML bundles. |
| Seed data `sql/seed.sql` | 6 | Demo data in legacy tables. |
| Privacy `services/privacy.py` | 1, 7 | Export, per-provider source deletion, account deletion by explicit DELETE sequence, audit. I did not trace whether the `users` row survives deletion. |
| Desktop screens `apps/desktop/src/screens/*` | 1, 3 | 7 screens, 14 components. Renders **server** recommendations (`Plan.tsx`), so the in-repo roadmap's claim of client-side rules is stale. Built around the old product's dimensions. |
| Desktop auth `src/auth/oidc.ts`, `native.ts`, `src-tauri/src/main.rs` | 1, 4, 7 | PKCE (S256), `state` check, RFC 8414 issuer check, loopback listener on `127.0.0.1:0`, refresh token in the OS keychain, access token in memory only (`session.tsx`). I found no `localStorage`/`sessionStorage` use in non-test source. **Windows-only:** `keyring` is built with `windows-native`. Never run live. |
| Dev mock `src/api/mock.ts` (279 lines) | 3, 6 | Hand-written API mock that will drift from the server. Replace with generated types plus MSW. |
| CSP `tauri.conf.json`, `scripts/csp.mjs` | 4 | `connect-src` hardcodes `localhost:8000/8080`. Production API origin handling exists only as a script; unverified. |
| CI `.github/workflows/backend.yml`, `desktop.yml`, `release.yml` | 4 | Configured (ruff, mypy, pytest+coverage on PG15; docker job only builds). Remote runs never verified per the repo's own audit. |
| Docker `Dockerfile`, `docker-compose.yml`, `entrypoint.sh` | 4 | Not run. `entrypoint.sh` trains an ML model at boot (local). |
| AWS `deploy/aws/main.tf` (417 lines) | 5, 6 | Never applied. ALB, RDS, NAT, Secrets Manager are metered; conflicts with ₹0 and "no paid AWS". ADR 0004 itself says it is "under review". |
| `/health/detailed` `app/main.py` ~line 175 | 3 | Counts the legacy `students` table. |
| Docs accuracy | 3 | Stale in places: `CLAUDE.md` says the system scores "placement-readiness" with RandomForest and says SQLAlchemy is in `requirements.txt` (I found no SQLAlchemy or Alembic there); the FastAPI description string and `tauri.conf.json` still say "readiness proxy score"; `NexGauge_Roadmap_and_Claude_Code_Prompts.md` says `POST /assessments` is hard-coded to `insufficient_evidence`, which is no longer true. Docs lag code in both directions. Treat docs as leads, not facts. |
| ADRs 0001–0005, `docs/data/provenance.md`, `docs/research/github-calendar-spike.md` | 7 | Useful reasoning to mine; not authoritative. |

### 8.4 Problems that matter, and why

1. **Wrong unit of assessment.** Activity is not skill. This is the root issue; everything else is secondary.
2. **No real-user path to a meaningful result.** There is no skill taxonomy, no structured assessment, no project evidence. A real user's best outcome is a table of repo and commit counts.
3. **Business logic in routers; raw SQL; hand-rolled migrations.** Hard to test in isolation; boundaries are unenforced.
4. **Demo data shares tables with real data** (`profiles.origin`). One bad query leaks synthetic rows into real flows.
5. **Synthetic ML** coupled into schema (`assessment_type = 'ml_readiness_proxy'`) and boot sequence.
6. **Shared unauthenticated GitHub quota** makes sync unreliable for more than a few users.
7. **Windows-only keychain**, unverified CSP, unverified Docker/Tauri/CI. The previous "done" status rests on mocks.
8. **Write on every authenticated request** and swallowed exception detail.
9. **Documentation drift**, which would mislead a reviewer or an AI agent reading the repo.

## 9. What to preserve

Preserve **concepts**, re-implemented against the new domain. Preserving code requires independent justification (noted).

| Concept | Old home | New home | Code reuse? |
|---|---|---|---|
| Provenance + value state, with DB CHECKs | migration 005 | `source_observations`, `evidence_items` (§16, §24) | No; payload shapes differ |
| Missing ≠ zero | ADR 0002, `assessment.py` | Capability states `not_assessed` vs `not_yet_demonstrated` | No |
| Immutable snapshots + DB triggers | migration 007 | `assessment_snapshots` and children | Pattern only |
| Versioned comparison refuses to difference across versions | `compare_results` | §19 | Idea only |
| Pure-function evaluation with injected clock | `assessment.py` | `engine/` | Shape only |
| Sync run recorded before provider call; append-only observations | `sync.py` | `integrations/` | Idea only; simplified to inline sync |
| Owner-scoped SQL, per-user rate limit | `v1.py`, `auth.py` | Ownership dependency + tests (§26) | No |
| Export / delete / audit | `privacy.py` | `privacy/` | No |
| PKCE loopback, keychain refresh token, memory-only access token | `oidc.ts`, `main.rs` | `desktop/` auth (Prompt 3.2) | **Port with review** after changing keyring features to cross-platform |
| Generic OIDC verification (iss/aud/exp/iat/sub, fail closed) | `auth.py` | `identity/` | Port the logic; rewrite the surrounding code |
| Honesty vocabulary (limitations text, caveats per dimension) | `assessment.py` | Explanation templates (§17.7) | Wording only |
| Design tokens and components | `components/`, `styles/` | Phase 6 | Optional selective port after visual review |

## 10. What to discard

`ml/`, `features/`, `models/`, `experiments/`, `ml/forecast/`, `/admin` retrain routes, `sql/seed.sql`, legacy tables, `profiles.origin`, LeetCode adapter, `deploy/aws/`, `entrypoint.sh` boot training, `src/api/mock.ts`, custom migration runner, the old roadmap file. All remain in the **archived legacy repository** (tag `legacy-final`); nothing is deleted.

## 11. Finalized product decisions

Carried from the brief (treated as constraints): desktop-first with a cloud backend; individual students; GitHub via public username, no OAuth; LeetCode disabled; CGPA optional, self-reported, context only; no placement prediction, no hiring probability, no composite score, no synthetic-data ML; deterministic explainable logic; ₹0/month with no paid AWS.

Added in this plan **[D]**:

- F1. The unit of assessment is the **skill** (taxonomy 1.0: 12 skills).
- F2. Evidence has four **strength classes**: `declared`, `observed_signal`, `assessed`, `evaluated_artifact` (§16).
- F3. Capability is **categorical** and has two groups: *unestablished* (`not_assessed`, `declared_only`, `indicated`) and *established* (`not_yet_demonstrated`, `foundational`, `working`, `proficient`).
- F4. GitHub signals can raise a skill to `indicated` at most. They are shown as corroboration and never change an established capability or its confidence.
- F5. CGPA is stored on the profile and is **structurally excluded** from engine inputs (enforced by test).
- F6. No demo rows exist in the application database. Demo and screenshots use a separate throwaway database.
- F7. New repo; legacy repo archived, not deleted.
- F8. Sync is **inline and synchronous** with a hard deadline (no background workers).
- F9. Modular monolith; no repository abstraction layer; import boundaries enforced by `import-linter`.
- F10. Frontend types are generated from the backend OpenAPI schema; no hand-maintained duplicates.

## 12. Open architectural decisions

Each has a recommended default; Claude Code must not change a default without the owner's approval.

| # | Question | Default | Why / what would change it |
|---|---|---|---|
| O1 | Identity provider | **Google OIDC directly** (Desktop OAuth client, loopback redirect, PKCE). Backend verifier is generic (issuer, audience, JWKS URL) so swapping to Auth0 or Clerk is configuration. | Free, no tenant to host, RFC 8252-compliant loopback. Only Google accounts. Free-tier and consent-screen terms were **not verified in this session**; Prompt 3.2 verifies them first. |
| O2 | Hosting | Render free web service + Neon free Postgres, **plus** a documented `docker compose up` local path as the guaranteed demo path | Terms in the old `docs/ops/free-hosting.md` are third-party/unverified; Prompt 8.2 re-verifies from vendor pages. |
| O3 | Platforms | **Windows primary**; Linux and macOS built in CI but untested by the owner; installers unsigned | Code signing and notarization cost money (excluded). |
| O4 | Server GitHub token | Yes, one **server-side** token with no scopes, kept as a host secret, never sent to clients | Raises GitHub's limit from 60/h (shared IP) to 5,000/h. If refused, cap at 3 repos per sync. |
| O5 | Question bank authorship | AI-assisted drafting, **owner reviews every item and key** before it ships | Unreviewed keys would silently corrupt assessments. |
| O6 | Human review of projects | Not in MVP. `proficient` reachable only via **deterministic** criteria (§17.5) | Reviewer flow is post-MVP. |
| O7 | Repo visibility and license | Public repo, MIT | Free CI minutes and reviewer access. Owner may choose otherwise. |
| O8 | Account deletion | Immediate hard delete after typed confirmation | Alternative: 7-day grace period; adds a state machine. |
| O9 | Direction target profiles | Authored by owner, labelled **"reference profiles, unvalidated"** | No outcome data exists to validate them. |
| O10 | Directions in MVP | `backend` and `general_software` | `fullstack` arrives with FE skills in taxonomy 1.1. |
| O11 | Alignerr requirements | **Unknown to me.** Owner pastes the official listing requirements into Prompt 8.5 | I will not guess the program's rubric. |
| O12 | Content storage | Versioned YAML in `content/`, synced to DB at deploy | Keeps content reviewable in Git. |

## 13. MVP functional requirements

### 13.1 Feature classification

| ID | Feature | Class | User value | Depends on | Complexity | Main risk |
|---|---|---|---|---|---|---|
| E1 | Sign-in/out, session refresh | Essential | Own your data | O1 | M | IdP terms; keychain differences per OS |
| E2 | Profile + direction selection | Essential | Defines targets | E1, taxonomy | S | None |
| E3 | Self-declaration of levels | Essential | Surfaces claimed vs demonstrated | E2 | S | Declarations mistaken for proof (UI must label) |
| E4 | GitHub connect + sync (signals) | Essential | Corroboration without effort | E1 | M | Rate limit; overclaiming |
| E5 | Structured assessment modules | Essential | The main source of demonstrated evidence | taxonomy, bank | L | Bank quality, guessing, repeats |
| E6 | Project submission + deterministic verification | Essential | Artifact-backed evidence | E4 | L | Heuristic brittleness |
| E7 | Snapshot generation (engine) | Essential | The assessment | E3–E6 | L | Rule errors; must be golden-tested |
| E8 | Report with explanations and uncertainty | Essential | Trust | E7 | M | Information overload |
| E9 | Recommendations + progress | Essential | Action | E7 | M | Generic output |
| E10 | History comparison | Essential | Shows development | E7 | M | False "improvement" claims |
| E11 | Export, delete, disconnect+delete | Essential | Ownership | E1 | M | Missed tables in delete |
| E12 | Evidence explorer | Essential | Traceability | E3–E6 | S | None |
| P1 | `fullstack` direction + FE/DSA/PR skills | Post-MVP | Breadth | taxonomy 1.1 | M | Content authoring |
| P2 | Human reviewer flow for projects | Post-MVP | Unlocks `proficient` broadly | E6 | L | Needs reviewers |
| P3 | GitHub OAuth for private repos | Post-MVP | Better evidence | E4 | M | Scope/privacy |
| P4 | Item-difficulty calibration from real attempts | Post-MVP | Better bank | E5, data | M | Needs volume |
| P5 | PDF/CSV report export | Post-MVP | Sharing | E8 | S | None |
| X1 | Adaptive item selection | Experimental | Shorter modules | P4 | M | Needs calibration data |
| X2 | Threshold calibration from pilot cohort | Experimental | Evidence for cutoffs | pilot | M | Small sample |
| N1 | Excluded: ML/prediction, composite score, LeetCode, CGPA in engine, chatbots, job matching, leaderboards, social features, paid infrastructure, LLM-generated evaluations | Excluded | — | — | — | — |

### 13.2 Acceptance criteria per essential feature

- **E1:** A user can sign in via the system browser, close and reopen the app, and remain signed in without re-entering credentials; sign-out revokes server-side session validity (`sessions_valid_after`) and clears the keychain entry. No refresh token ever touches web storage. Tests: backend token-verification matrix (valid, expired, wrong `aud`, wrong `iss`, bad signature, missing claims, `iat` before revocation); desktop session unit tests; Rust unit tests for callback parsing.
- **E2:** Profile PUT validates ranges (graduation year, CGPA 0–10 or null); direction must exist in the current content version; cannot read or write another user's profile.
- **E3:** Declarations are stored as `declared` evidence; the report shows them next to demonstrated state and never uses them to raise capability.
- **E4:** Connecting validates the username regex; sync completes or fails within 25 seconds with a recorded `sync_runs` row; a failed sync never deletes earlier observations; rate-limit and not-found map to distinct safe error codes; disconnect with `delete_data=true` removes observations and derived evidence.
- **E5:** Answer keys never appear in any API response before submission; scoring is server-side; submitted attempts are immutable; retake respects the cooldown and prefers unseen items; per-skill results persist with counts.
- **E6:** Only claims whose pointer resolves at the **pinned commit SHA** can be `verified`; repo ownership must match the connected GitHub username (otherwise evidence is capped to `declared`-strength with an explicit note); every verification outcome stores method and detail.
- **E7:** Same inputs produce byte-identical results (digest equal); changing CGPA never changes the digest; missing evidence never becomes a lower level.
- **E8:** Every skill row shows capability, evidence status, confidence, target, gap status, rule ids and linked evidence, and states what evidence types could still raise it.
- **E9:** At most 5 active recommendations; each has target skill, problem, supporting evidence, prioritization reason, action, expected outcome and a machine-checkable completion rule.
- **E10:** Comparison labels a skill "improved" only under the rule in §19.3; otherwise reports "changed" or "not comparable" with the reason.
- **E11:** Export returns every row owned by the user in JSON; deletion removes all user-owned rows including snapshots (via a controlled path) and writes an audit event containing no personal data.
- **E12:** Evidence list filterable by skill, class, status; cursor-paginated.

## 14. Non-functional requirements

| Area | Requirement |
|---|---|
| Correctness | Engine is pure and golden-tested; engine line coverage ≥ 95%; backend overall ≥ 80% |
| Security | §26 checklist fully implemented before Phase 6 begins |
| Performance | P95 for read endpoints < 300 ms on local Postgres with 1,000 evidence rows for one user; snapshot generation < 1 s; sync ≤ 25 s hard deadline. **These are targets to be measured in Prompt 7.5, not claims.** |
| Reliability | Every external call has timeout and bounded retry; app handles free-host cold starts (up to about a minute) with an explicit "waking server" state |
| Privacy | §27 |
| Maintainability | Import boundaries enforced; one way to do each thing; ADRs for deviations |
| Accessibility | Keyboard navigable, visible focus, labelled inputs, no color-only meaning (audited in Prompt 6.8) |
| Cost | ₹0/month; any step that could incur charges is flagged and needs owner approval |
| Portability | Local `docker compose up` brings up DB + API from a clean clone |

---

## 15. Skill taxonomy

### 15.1 Design target (7 dimensions, 21 skills) and MVP slice (4 dimensions, 12 skills)

Skills are about **capabilities a student can demonstrate**, not technologies. Keys are stable and never reused.

| Dim | Skill key | What it covers | In taxonomy 1.0 |
|---|---|---|---|
| PF Programming fundamentals | `PF.core_constructs` | control flow, data types, functions, basic error handling | ✔ |
| | `PF.reading_debugging` | tracing code, predicting output, locating defects | ✔ |
| | `PF.modularity` | decomposing into functions/classes/modules, separation of concerns | ✔ |
| DSA Data structures & algorithms | `DSA.structures`, `DSA.algorithms`, `DSA.complexity` | | 1.1 |
| BE Backend engineering | `BE.api_design` | HTTP semantics, resources, status codes, validation at the boundary | ✔ |
| | `BE.auth_access` | authentication vs authorization, sessions/tokens, ownership checks | ✔ |
| | `BE.reliability` | timeouts, retries, idempotency, error handling, logging | ✔ |
| DB Database engineering | `DB.modeling` | tables, keys, relationships, normalization trade-offs | ✔ |
| | `DB.querying` | joins, aggregation, indexes, reading query plans | ✔ |
| | `DB.transactions_integrity` | transactions, isolation, constraints, concurrency hazards | ✔ |
| FE Frontend engineering | `FE.components_state`, `FE.web_fundamentals`, `FE.api_integration_ux` | | 1.1 |
| SE Software engineering practices | `SE.version_control` | commits, branches, PR workflow | ✔ |
| | `SE.testing` | unit/integration tests, fixtures, what to test | ✔ |
| | `SE.delivery` | CI, containers, configuration, deployment | ✔ |
| PR Technical project development | `PR.end_to_end_delivery`, `PR.documentation`, `PR.decision_making` | | 1.1 |

Why only 12 now: every shipped skill needs 6 reviewed assessment items (§17) and, where possible, a verifiable project criterion. Shipping skills without content would create permanent "not assessable" rows.

### 15.2 Capability levels (the only scale)

| Level | Name | Meaning (applies per skill) |
|---|---|---|
| 0 | `not_yet_demonstrated` | Assessed, and the foundational criteria were not met |
| 1 | `foundational` | Can apply the basic concepts correctly in structured questions |
| 2 | `working` | Can apply the concepts in realistic scenarios, including trade-offs and failure cases |
| 3 | `proficient` | `working` in assessment **and** verified project artifacts that satisfy deterministic criteria. Reachable only for skills in the §17.5 table |

Unestablished states (no level): `not_assessed`, `declared_only`, `indicated`. A gap is never computed from these.

### 15.3 Career directions (reference profiles, unvalidated, O9)

Targets use level numbers; criticality is `core` or `supporting`. MVP targets never exceed 2.

| Skill | `backend` | `general_software` |
|---|---|---|
| PF.core_constructs | 2 core | 2 core |
| PF.reading_debugging | 2 supporting | 2 core |
| PF.modularity | 2 supporting | 2 supporting |
| BE.api_design | 2 core | 1 supporting |
| BE.auth_access | 2 core | 1 supporting |
| BE.reliability | 2 core | 1 supporting |
| DB.modeling | 2 core | 1 supporting |
| DB.querying | 2 core | 2 core |
| DB.transactions_integrity | 2 core | 1 supporting |
| SE.version_control | 2 supporting | 2 core |
| SE.testing | 2 supporting | 1 supporting |
| SE.delivery | 1 supporting | 1 supporting |

These are opinions. The UI states "reference profile defined by the NexGauge author; not derived from hiring data."

### 15.4 Evolution without breaking history

1. `skills` rows are **append-only**: new skills get `introduced_in = '1.1'`; retired skills get `retired_in`; a key is never reassigned.
2. Content (taxonomy, bank, rubric, ruleset, recommendation templates) is versioned in `content_versions`. A published version is immutable; changes are a new version.
3. Every snapshot stores `taxonomy_version`, `ruleset_version`, `bank_version` and **denormalizes** each skill's label and target at generation time.
4. Splits/merges are recorded in `skill_mappings(from_key, to_key, kind)`. Comparison across a mapped change is marked "not directly comparable" unless the mapping is `rename`.
5. Adding skills in 1.1 means older snapshots simply lack those rows; the comparison reports "present in only one snapshot".

## 16. Evidence model

### 16.1 Strength classes

| Class | Source | What it establishes | Ceiling on capability |
|---|---|---|---|
| `declared` | Student self-report | A claim | `declared_only` |
| `observed_signal` | Public GitHub tree analysis | A repo contains a certain kind of artifact | `indicated` |
| `assessed` | Submitted assessment attempt, scored server-side | Performance on reviewed items | `working` |
| `evaluated_artifact` | Project criterion verified by deterministic check | A claimed artifact exists and meets a rule | `proficient` (only skills in §17.5) |

Derived information (capability, gap, confidence) is **never stored as evidence**; it lives in snapshots and carries the rule ids and evidence references that produced it.

### 16.2 Evidence item fields

`evidence_items`: `id`, `user_id`, `strength_class`, `source_type` (`self_report | github_signal | assessment_attempt | project_criterion`), `origin_id` (the row that produced it), `summary` (human sentence), `payload` (small JSON: repo, path, counts), `evaluation_status` (`pending | valid | insufficient | rejected | collection_failed`), `collected_at`, `last_verified_at`, `fresh_until` (computed from class window), `supersedes_id`, `created_at`. Links: `evidence_skill_links(evidence_id, skill_key, relation: supports | contradicts, level_hint)`.

Evidence is append-only. Re-collection creates a new item that supersedes the old; superseded items remain visible in history and are excluded from "current" evidence.

### 16.3 Freshness windows (proposed, unvalidated; single constants file)

| Class | Fresh for | Reason |
|---|---|---|
| `declared` | not applicable (age is displayed) | A claim does not become stale; it never counted as demonstrated |
| `observed_signal` | 30 days | Repos change; re-sync is cheap |
| `assessed` | 180 days | Knowledge decays slowly; cooldown prevents farming |
| `evaluated_artifact` | 90 days | CI status and repo contents change |

### 16.4 Per-skill evidence status

Computed per skill from non-superseded evidence:

| Status | Definition |
|---|---|
| `no_evidence` | No evidence of any class, including declarations |
| `insufficient` | Only declared and/or observed_signal evidence, or an assessment with fewer than the required items answered |
| `valid` | At least one fresh strong item (assessed or evaluated_artifact) and no conflict |
| `stale` | Strong evidence exists but all of it is past its window |
| `conflicting` | Fresh assessed and artifact evidence disagree by one or more levels (see §17.4) |
| `collection_failed` | The latest collection attempt for the only non-declared source feeding this skill failed and no valid evidence exists. Shown as a note on the source in all other cases |

Precedence when several apply: `conflicting` > `valid` > `stale` > `collection_failed` > `insufficient` > `no_evidence`.

## 17. Assessment methodology

### 17.1 Structured assessment modules

One module per dimension (PF, BE, DB, SE). Each module covers 3 skills × 2 levels (1 and 2) × 3 items = **18 items** (about 20 minutes), saved after each answer and resumable. **72 items total for taxonomy 1.0.**

Item kinds: `single` (4 options), `multi` (5 options, all-or-nothing), `exact` (predict the output, name the line, etc.; normalized string or regex match). The bank validator enforces: per skill-level group of 3 items, **at most one `single`**. Purpose: pass probability by pure guessing for a skill-level (2 of 3 correct) stays near 1%, versus about 16% with three 4-option items.

Scoring is server-side; answer keys and explanations are never sent before submission. After submission, explanations are shown (learning value) and the attempt becomes immutable.

### 17.2 Per-skill result of an attempt

For each skill in the module: `l1_correct/l1_total`, `l2_correct/l2_total`.
- **Level 1 met** when `l1_correct >= 2`.
- **Level 2 met** when level 1 is met and `l2_correct >= 2`.
- Result level: 0 if level 1 not met; 1 if only level 1; 2 if both.
- An attempt with fewer than 3 answered items in a level cannot establish that level (`insufficient`, result level undefined).

Thresholds are **proposed and unvalidated**; they live in `ruleset-1.0.yaml`.

### 17.3 Retakes and repeats

24-hour cooldown per module. New attempts draw unseen items first; if the pool for a skill-level is exhausted, repeats are allowed and flagged `repeated_items`. Comparison never counts an improvement driven by repeated items (§19.3). Unproctored self-administered assessment means **assessment-only confidence is capped at `medium`**.

### 17.4 Combining evidence into capability (ruleset 1.0)

Let **A** = result level of the latest valid attempt covering the skill (fresh window 180 days). Let **C** = highest artifact level attested by fresh verified criteria (2 or 3). Let **S** = fresh observed signals mapped to the skill. Let **D** = declared level.

| Rule | Condition | Capability | Evidence status |
|---|---|---|---|
| R1 | No evidence | `not_assessed` | `no_evidence` |
| R2 | Only D | `declared_only` | `insufficient` |
| R3 | S present, no A, no C | `indicated` | `insufficient` |
| R4 | A exists, no C | level A (0, 1 or 2) | `valid` if fresh, else `stale` |
| R5 | C exists, no A | `working` (even if C=3: proficient needs A) | `valid` if fresh |
| R6 | A = 2 and C = 3 | `proficient` | `valid` |
| R7 | A = 2 and C = 2 | `working` | `valid` |
| R8 | A ≤ 1 and C ≥ 2 (disagree by at least one level) | the **lower** (A) | `conflicting` |
| R9 | All strong evidence stale | last established level, marked | `stale` |

Declared evidence and signals are **always displayed alongside** but never used in R4–R9. If D exceeds the established level by at least one level, the report adds a calibration note ("declared higher than demonstrated"), neutrally worded.

**Confidence** (deterministic):

| Confidence | Condition |
|---|---|
| `high` | Established, status `valid`, **both** A and C fresh and consistent |
| `medium` | Established, status `valid`, exactly one of A or C fresh |
| `low` | Anything else that is established (stale, conflicting), and all unestablished states |

### 17.5 Project evidence: criteria and the proficient ceiling

Rubric `project-1.0`. Verification happens against the **commit SHA pinned at submission** (default-branch head). Repo owner must equal the user's connected GitHub username; otherwise every criterion result is `unverifiable_ownership` and nothing is counted. Methods: **D** = deterministic (API facts), **H** = heuristic (file pointer + pattern).

| Criterion | Skill | Level | Method | Check |
|---|---|---|---|---|
| PRJ-VC-2 | SE.version_control | 2 | D | ≥ 10 commits authored by owner on default branch |
| PRJ-VC-3 | SE.version_control | 3 | D | ≥ 1 merged PR whose head branch ≠ default branch |
| PRJ-CI-2 | SE.delivery | 2 | D | workflow file under `.github/workflows/` at SHA |
| PRJ-CI-3 | SE.delivery | 3 | D | latest completed default-branch run succeeded **and** a Dockerfile exists |
| PRJ-TEST-2 | SE.testing | 2 | H | pointer to a test file that exists and contains ≥ 3 test cases by language pattern |
| PRJ-TEST-3 | SE.testing | 3 | D | workflow runs a test command (pattern match in workflow YAML) **and** latest default-branch run succeeded |
| PRJ-DB-2 | DB.modeling | 2 | H | pointer to schema/migration/model file with ≥ 2 table definitions and a foreign-key construct |
| PRJ-TXN-2 | DB.transactions_integrity | 2 | H | pointer to file containing a transaction construct (`BEGIN`, `COMMIT`, `ROLLBACK`, `session.begin`, `@Transactional`, …) |
| PRJ-API-2 | BE.api_design | 2 | H | pointer to file defining ≥ 3 HTTP route handlers by framework pattern |

Rules: an artifact attests level 2 when at least one level-2 criterion for that skill is verified (D or H). It attests level 3 only through a verified **D** level-3 criterion. Hence **`proficient` is reachable only for `SE.version_control`, `SE.testing`, `SE.delivery`**; every other skill's ceiling in the MVP is `working`. The UI shows each skill's ceiling and the evidence that could raise it. Heuristic checks are labelled "heuristic: file shape, not code quality".

Skills with no artifact criterion (`PF.*`, `BE.auth_access`, `BE.reliability`, `DB.querying`) are assessment-only: ceiling `working`, confidence ceiling `medium`.

### 17.6 GitHub observed signals

From the git tree of up to **8** most recently pushed, non-fork, owned public repos (one request for the repo list plus one tree request per repo; the 10-per-repo `languages` call is dropped to protect quota). Signals: `repo_has_ci`, `repo_has_tests`, `repo_has_dockerfile`, `repo_has_migrations`, `repo_uses_language(<ext-derived>)`. Mapping (versioned): CI/Dockerfile → `SE.delivery`; tests → `SE.testing`; migrations → `DB.modeling`; language → `PF.core_constructs`. A signal is a fact about an artifact's presence, not authorship quality, and the UI says so. Commit counts, stars and streaks are deliberately **not** collected.

### 17.7 Explanations shown to users

Each skill result stores `rule_ids` and `evidence_refs`. The UI renders from versioned templates, for example:

> **DB.transactions_integrity — working (confidence: medium, evidence: valid).** You passed both levels of the Database module on 2026-11-02 (rule R4). No verified project artifact covers this skill yet, so confidence stays at medium. A project criterion could raise it. Your declared level (advanced) is higher than what has been demonstrated so far.

Templates live in `content/explanations/`, are keyed by rule id, and are tested for every rule.

### 17.8 Gap analysis

For a direction's target T and an established capability E:
- **G1 `met`**: E ≥ T (status `valid`).
- **G2 `gap`**: E < T, size = T − E.
- **G3 `unknown`**: capability unestablished. Displayed as "not assessed yet", **never** as a gap.
- **G4 `unreliable`**: E ≥ T or E < T but status is `stale` or `conflicting`; shown with a prompt to re-verify.

## 18. Recommendation methodology

Deterministic: templates keyed by situation, filled from the snapshot.

| Type | Trigger | Completion rule (machine-checkable) |
|---|---|---|
| `assess_first` | required skill with gap status `unknown` | A submitted attempt for the module establishes the skill |
| `close_gap` | G2, size ≥ 1 | Later snapshot shows skill ≥ target, backed by **new** evidence |
| `reverify` | G4 stale | New fresh strong evidence for the skill |
| `resolve_conflict` | G4 conflicting | New evidence in the weaker class, or a retake |
| `corroborate` | supporting skill `indicated` with signals but unassessed | Same as `assess_first`; lowest priority |

**Prioritization (fixed order):** (1) `assess_first` for `core` skills; (2) `close_gap` for `core` skills by larger gap; (3) `resolve_conflict`; (4) `reverify`; (5) `assess_first`/`close_gap` for `supporting` skills; (6) `corroborate`. Ties break by taxonomy order. At most **5 active**; the rest are shown as backlog. Each recommendation includes: target skill, identified problem, supporting evidence refs, a one-line "why this one first", suggested action, expected outcome, completion criteria. Action text is template-authored per (skill, from-level, to-level), for example for `DB.transactions_integrity` working→proficient is not offered (ceiling), whereas `SE.testing` working→proficient says: "Add a CI workflow that runs your test command, get a green run on the default branch, then submit the repo as project evidence (criterion PRJ-TEST-3)."

Rule: a recommendation is **never** worded as an outcome promise about hiring.

## 19. Historical progress model

### 19.1 Snapshots
A snapshot is an immutable record of the engine's output for one user at one moment: header (versions, direction, `inputs_digest`, engine version), one row per skill, evidence references, and the recommendations generated. Generating twice with identical inputs returns the existing snapshot (no spam).

### 19.2 Recommendation progress
`recommendation_progress` is an append-only event log: `started`, `marked_done` (self-reported), `dismissed`, `reopened`, `auto_verified` (written by the system when a later snapshot satisfies the completion rule). **Marked done is a claim; only `auto_verified` means the evidence moved.**

### 19.3 Comparison rules (snapshot A earlier, B later)

Per skill, B is labelled:
- **improved**: established level in B > A (or A unestablished and B established), the supporting strong evidence in B is **new** (not the same attempt/criterion rows as A), no `repeated_items` flag on the driving attempt, and `taxonomy_version`, `ruleset_version` and `bank_version` are equal or mapped as `rename`.
- **regressed**: established level decreased (shown with the reason: new attempt result, not "inactivity").
- **confidence changed / status changed** (stale→valid, conflict resolved).
- **new evidence only** (counts by class, no level change).
- **not comparable**: versions differ without mapping, or skill present in only one snapshot (reason shown).

GitHub signal changes are listed under "new evidence" and are **never** counted as improvement. The comparison also lists recommendations completed between the two dates, split into `marked_done` and `auto_verified`.

---

## 20. System architecture

```
 ┌───────────────────────── Tauri 2 desktop ─────────────────────────┐
 │ React + TS (Vite) ── TanStack Query ── generated API client        │
 │ Rust shell: loopback listener (PKCE) + OS keychain (refresh token) │
 └───────────────┬────────────────────────────────────────────────────┘
                 │ HTTPS, Bearer <id_token>  (access token in memory only)
 ┌───────────────▼──────────────── FastAPI modular monolith ──────────┐
 │ routers → services → SQLAlchemy models        engine/ (pure)       │
 │ identity · profiles · taxonomy · evidence · integrations ·         │
 │ assessments · projects · snapshots · recommendations · progress ·  │
 │ privacy · audit                                                    │
 └───────┬──────────────────────────┬─────────────────────────────────┘
         │ SQLAlchemy 2 / psycopg 3 │ httpx (timeouts)
   PostgreSQL                 GitHub REST API (public data)
         ▲ Google OIDC JWKS (verification only)
```

**Request path, generate a snapshot:** UI `POST /api/v1/snapshots` → router authenticates (token → `Principal`) → `snapshots.service.generate(user_id)` loads current evidence, attempt results, declarations, direction targets, content versions into plain dataclasses → `engine.evaluate(inputs, now)` (pure) → service persists snapshot, skill rows, evidence refs, recommendations in one transaction → response. The UI never computes capability.

**Content flow:** `content/*.yaml` → validator CLI (CI) → deploy-time `content sync` writes versioned rows. Content is data; the engine reads it through the loaded dataclasses.

## 21. Technology stack and justification

| Layer | Choice | Justification |
|---|---|---|
| Language | Python 3.12 | Matches brief; strong typing with Pydantic and mypy |
| API | FastAPI + Pydantic v2 | OpenAPI is generated and drives frontend types |
| ORM | **SQLAlchemy 2.0 (sync)** + **psycopg 3** | Sync handlers run in FastAPI's threadpool: simpler to reason about and test than async, adequate for this load. The old code did raw SQL in routers; the ORM gives typed models and testable services |
| Migrations | Alembic | Standard; forward-only, `alembic check` in CI to detect model/migration drift |
| DB | PostgreSQL 16 locally; Neon free (version per vendor) in hosting | Partial unique indexes, CHECKs, triggers, JSONB are used |
| HTTP client | `httpx` | Timeouts, easy mocking via `respx` |
| YAML | `pydantic` models + `ruamel`/`pyyaml` safe load | Content validation |
| Boundaries | `import-linter` | Enforces module layering in CI |
| Lint/type | Ruff (lint+format), mypy strict on `engine/` and `core/`, normal mypy elsewhere | Strictness where correctness is highest |
| Property tests | `hypothesis` (engine only) | Cheap, finds ordering/edge bugs |
| Frontend | React 18, TypeScript strict, Vite, React Router, TanStack Query | Per brief; router is needed for the flow |
| Types | `openapi-typescript` generated from the backend schema | Removes duplicate contracts |
| Frontend tests | Vitest, React Testing Library, MSW, Playwright | Per brief |
| Desktop | Tauri 2 (Rust only for auth/keychain) | Per brief; small footprint |
| Local dev | Docker Compose (Postgres + API) | One command |
| CI | GitHub Actions | Free for public repos (verify at setup) |
| **Not used** | Redis, queues, microservices, Kubernetes, vector DB, ML libraries, ORM repository layer, GraphQL, state libraries beyond TanStack Query + React state | No MVP requirement justifies them |

## 22. Backend module boundaries

Layout: `backend/src/nexgauge/<module>/{router.py, schemas.py, service.py, models.py}`; files exist only when needed. **No repository layer**; services use the SQLAlchemy `Session` directly.

Allowed dependency direction (enforced by import-linter contracts):

`core` ← `identity` ← `profiles` ← `taxonomy` ← `evidence` ← {`integrations`, `assessments`, `projects`} ← `snapshots` ← {`recommendations`, `progress`} ; `engine` imports **only** the standard library and its own dataclasses; `privacy` and `audit` depend on `core` and use registered per-module hooks (`export_user_data`, `delete_user_data`) instead of importing every model.

| Module | Owns | Does not own |
|---|---|---|
| `core` | settings, DB session, error types and handlers, logging, request id, rate limiter, clock | any domain rule |
| `identity` | JWT verification, user provisioning, `Principal`, session revocation | profile data |
| `profiles` | profile CRUD, direction selection | targets (taxonomy owns) |
| `taxonomy` | content loading, skills, directions, targets, versions | evidence |
| `evidence` | evidence items, links, freshness policy, declarations | how evidence is produced |
| `integrations` | GitHub connection, sync runs, observations, signal→evidence mapping | capability |
| `assessments` | item bank, attempts, scoring, per-skill results, emits `assessed` evidence | combining evidence |
| `projects` | submissions, criteria claims, verification, emits `evaluated_artifact` evidence | combining evidence |
| `engine` | **all** capability/status/confidence/gap/recommendation selection logic as pure functions | persistence, HTTP |
| `snapshots` | gathering inputs, calling engine, persisting immutable results, comparison endpoint | rules |
| `recommendations` | templates and read endpoints | prioritization (engine) |
| `progress` | recommendation progress events, auto-verification | — |
| `privacy` | export, deletion orchestration | table knowledge beyond hooks |
| `audit` | append-only audit events | — |

## 23. Frontend architecture

```
desktop/src/
  app/            router, providers, shell, error boundary
  api/            generated types + thin typed client (fetch, problem+json parsing, auth header)
  auth/           platform adapter interface; tauri impl (Rust commands); dev-web impl (mock-IdP redirect)
  features/       onboarding, evidence, assessments, projects, snapshots, recommendations, history, privacy
  ui/             tokens + small component set (Button, Card, Badge, EmptyState, ErrorState, Skeleton, Table, Tabs)
  test/           msw handlers generated from the same OpenAPI schema
desktop/src-tauri/  Rust: auth_listen/auth_wait, token_save/load/clear (keyring)
```

Rules: server state only through TanStack Query (query keys per feature); local component state otherwise; **no business rules**: the UI renders `capability`, `confidence`, `gap_status`, `explanation` as given. The only client-side derived values are formatting and sorting. The dev-web auth adapter exists so Playwright can run the full journey against a mock OIDC provider; production behavior of the Tauri adapter is covered by Rust unit tests and a manual checklist. Phase 6 includes a deliberate visual design pass (tokens, typography, density); the old `docs/design/` is reference material only.

## 24. Database schema and relationships

Conventions: primary keys `uuid` (`gen_random_uuid()`); all timestamps `timestamptz` in UTC with `created_at` (and `updated_at` only on mutable tables); enums as `text` + CHECK (easier to migrate than PG enums); every user-owned table has `user_id` with `ON DELETE CASCADE` from `users`; immutable tables are protected by triggers that reject UPDATE, and reject DELETE **unless** the transaction has set `nexgauge.allow_user_delete = 'on'` (set only by the deletion service). Migrations are Alembic, forward-only; each migration is tested from an empty database; `alembic check` runs in CI.

### 24.1 Tables (24; 6 are content/reference)

| Table | Responsibility | Key columns | Constraints / indexes | MVP? |
|---|---|---|---|---|
| `users` | Identity | `auth_subject` (unique), `email`, `status`, `sessions_valid_after` | unique(auth_subject) | ✔ |
| `profiles` | Student profile | `user_id` (PK, FK), `display_name`, `branch`, `graduation_year`, `cgpa` (nullable), `direction_key`, `onboarding_completed_at` | CHECK cgpa 0–10; CHECK graduation_year 2000–2100 | ✔ |
| `content_versions` | Registry of published content | `kind` (taxonomy/bank/rubric/ruleset/recs/explanations), `version`, `checksum`, `published_at` | unique(kind, version) | ✔ |
| `skills` | Taxonomy | `key` (PK), `dimension_key`, `dimension_label`, `label`, `description`, `introduced_in`, `retired_in`, `assessable` | key never reused | ✔ |
| `skill_mappings` | History across taxonomy changes | `from_key`, `to_key`, `kind` (rename/split/merge), `in_version` | PK(from,to,in_version) | ✔ (empty at 1.0) |
| `directions` | Career directions | `key`, `label`, `description`, `introduced_in` | | ✔ |
| `direction_targets` | Targets per direction | `direction_key`, `skill_key`, `target_level`, `criticality`, `profile_version` | PK(direction, skill, version); CHECK level 1–3 | ✔ |
| `assessment_items` | Item bank | `id`, `bank_version`, `skill_key`, `level` (1/2), `kind`, `stem`, `options` JSONB, `answer_key` JSONB, `explanation`, `status`, `replaces_id` | immutable once published; index(skill_key, level, status) | ✔ |
| `assessment_attempts` | One module attempt | `id`, `user_id`, `module_key`, `bank_version`, `status` (in_progress/submitted/abandoned), `started_at`, `submitted_at`, `repeated_items` bool | index(user_id, module_key, started_at DESC); partial unique: one in_progress per (user, module) | ✔ |
| `attempt_items` | Items served + responses | `attempt_id`, `item_id`, `position`, `response` JSONB, `is_correct`, `answered_at` | PK(attempt_id, item_id) | ✔ |
| `attempt_results` | Immutable per-skill result | `attempt_id`, `skill_key`, `l1_correct`, `l1_total`, `l2_correct`, `l2_total`, `level_reached` (nullable) | PK(attempt_id, skill_key); immutable trigger | ✔ |
| `integration_connections` | GitHub link | `user_id`, `provider`('github'), `external_username`, `status`, `connected_at`, `disconnected_at` | partial unique(user_id, provider) WHERE status<>'disconnected' | ✔ |
| `sync_runs` | Sync audit | `connection_id`, `status`, `started_at`, `completed_at`, `repos_seen`, `observations_created`, `safe_error_code`, `rate_limit_remaining`, `ingestion_version` | partial unique(connection_id) WHERE status='running'; index(connection_id, started_at DESC) | ✔ |
| `source_observations` | Raw typed facts from GitHub | `user_id`, `sync_run_id`, `observation_type`, `source_object_id`, `payload` JSONB, `payload_version`, `observed_at`, `collected_at` | CHECK sync_run_id NOT NULL; unique(sync_run_id, observation_type, source_object_id) | ✔ |
| `evidence_items` | Unified evidence | see §16.2 | index(user_id, strength_class, evaluation_status); index(user_id, superseded) | ✔ |
| `evidence_skill_links` | Evidence↔skill | `evidence_id`, `skill_key`, `relation`, `level_hint` | PK(evidence_id, skill_key); index(skill_key) | ✔ |
| `project_submissions` | Project evidence record | `user_id`, `title`, `repo_full_name`, `pinned_sha`, `default_branch`, `deployed_url`, `owner_verified`, `status`, `rubric_version`, `submitted_at`, `evaluated_at` | unique(user_id, repo_full_name, pinned_sha) | ✔ |
| `project_criteria_results` | Per-criterion outcome | `submission_id`, `criterion_key`, `skill_key`, `level`, `method` (D/H), `claim_pointer` (path, line range), `outcome` (verified/failed/unverifiable_ownership/unverifiable_error), `detail` JSONB, `checked_at` | PK(submission, criterion) | ✔ |
| `assessment_snapshots` | Immutable snapshot header | `user_id`, `direction_key`, `taxonomy_version`, `ruleset_version`, `bank_version`, `engine_version`, `inputs_digest`, `generated_at` | index(user_id, generated_at DESC); immutable | ✔ |
| `snapshot_skill_results` | One row per skill | `snapshot_id`, `skill_key`, `skill_label`, `capability`, `evidence_status`, `confidence`, `target_level`, `criticality`, `gap_status`, `gap_size`, `rule_ids` JSONB, `explanation` JSONB, `ceiling` | PK(snapshot, skill); CHECKs on enumerations; immutable | ✔ |
| `snapshot_evidence_refs` | Evidence used | `snapshot_id`, `skill_key`, `evidence_id`, `role` | PK(snapshot, skill, evidence); immutable | ✔ |
| `recommendations` | Generated per snapshot | `id`, `snapshot_id`, `user_id`, `type`, `skill_key`, `priority`, `active` bool, `problem`, `evidence_refs`, `prioritization_reason`, `action`, `expected_outcome`, `completion_rule` JSONB | unique(snapshot_id, priority); immutable | ✔ |
| `recommendation_progress` | Event log | `recommendation_id`, `user_id`, `event`, `note`, `created_at` | append-only; index(recommendation_id, created_at) | ✔ |
| `audit_events` | Security-relevant events | `actor_user_id`, `action`, `target_type`, `created_at` | append-only trigger; **no personal data in rows** | ✔ |

**Deliberately omitted:** `demo` flags, `data_requests` (export is synchronous and small; deletion is immediate, O8), ML/model tables, per-dimension numeric scores, a `declarations` table (declarations are `declared` evidence items).

### 24.2 Relationships (summary)
`users 1—1 profiles`; `users 1—* integration_connections 1—* sync_runs 1—* source_observations`; `users 1—* evidence_items *—* skills`; `users 1—* assessment_attempts 1—* attempt_items *—1 assessment_items`; `attempt_results` derive from attempts; `users 1—* project_submissions 1—* project_criteria_results`; `users 1—* assessment_snapshots 1—* snapshot_skill_results`; `snapshots 1—* recommendations 1—* recommendation_progress`.

### 24.3 Transactions
- Submitting an attempt: one transaction scoring items, writing `attempt_results`, emitting `assessed` evidence, marking the attempt submitted (idempotent on repeat submit).
- Snapshot generation: one transaction writing header, skills, refs, recommendations; serializable not required (inputs are read once and the digest captures them).
- Sync: the `sync_runs` row is committed first; observations and evidence are written in a second transaction; the run is finalised in a `finally` block.
- Deletion: single transaction with `SET LOCAL nexgauge.allow_user_delete='on'`.

## 25. API contract design

Prefix `/api/v1`. JSON. Auth: `Authorization: Bearer <token>` on everything except `/health*`. **Errors:** RFC 9457 `application/problem+json` with extension fields `code` (stable machine string) and `request_id`; validation errors include `errors[]` with field paths. Status usage: 400 malformed, 401 unauthenticated, 403 account not active, 404 not found **or not yours** (never reveal existence), 409 state conflict, 422 validation, 429 rate limited (with `Retry-After`), 502/504 upstream (GitHub) failures. **Pagination:** cursor-based keyset on `(created_at, id)`: `?limit=` (default 20, max 100, `cursor=` opaque) → `{items, next_cursor}`. Filtering is explicit per endpoint. OpenAPI is the contract; a CI test compares the generated schema to a committed snapshot and regenerates TypeScript types.

| Area | Method + path | Purpose / key behavior |
|---|---|---|
| Health | `GET /health`, `GET /health/ready` | Liveness; readiness checks DB and migration head (unauthenticated) |
| Me | `GET /me` | User + profile + onboarding state |
| | `PUT /me/profile` | Upsert profile; validates ranges; `direction_key` must exist |
| | `GET /me/export` | Full JSON export (rate-limited; implemented as `GET /api/v1/me/export`) |
| | `POST /me/data-requests/deletion?confirm=true` | Body `{ "confirmation": "DELETE" }`; immediate owned-data deletion with an identity tombstone (implemented under `/api/v1`) |
| | `POST /me/logout` | Sets `sessions_valid_after = now()` |
| Taxonomy | `GET /taxonomy` | Current skills + versions |
| | `GET /directions` | Directions with targets |
| Declarations | `GET /me/declarations`, `PUT /me/declarations` | Bulk upsert as `declared` evidence (levels: none/beginner/intermediate/advanced) |
| GitHub | `GET /integrations` | Connection state |
| | `PUT /integrations/github` | `{username}`; regex-validated; replaces prior connection as history |
| | `DELETE /integrations/github?delete_data=bool` | Disconnect; optional data removal |
| | `POST /integrations/github/sync` | Inline sync (≤ 25 s); returns the run. 409 if one is running; 429 inside cooldown (15 min) |
| | `GET /sync-runs`, `GET /sync-runs/{id}` | History |
| Evidence | `GET /evidence?skill=&strength_class=&status=&include_superseded=&cursor=&limit=` | Evidence explorer |
| | `GET /evidence/{id}` | Detail with provenance |
| Assessments | `GET /assessment-modules` | Modules, status, last result, cooldown end |
| | `POST /assessment-modules/{key}/attempts` | Create (or resume) attempt; returns items **without keys** |
| | `PUT /attempts/{id}/responses/{item_id}` | Autosave one response (only while in_progress) |
| | `POST /attempts/{id}/submit` | Score; returns per-skill results + explanations |
| | `GET /attempts`, `GET /attempts/{id}` | History; item explanations only after submit |
| Projects | `GET /rubrics/project` | Criteria list for the UI |
| | `POST /projects` | `{repo_url, title, deployed_url?}`; resolves and pins SHA; checks owner |
| | `PUT /projects/{id}/claims` | Criterion claims with pointers |
| | `POST /projects/{id}/evaluate` | Runs verification (≤ 25 s); stores results; emits evidence |
| | `GET /projects`, `GET /projects/{id}`, `DELETE /projects/{id}` | |
| Snapshots | `POST /snapshots` | 201 new, or 200 existing when digest is identical |
| | `GET /snapshots`, `GET /snapshots/{id}` | List/detail with skill rows |
| | `GET /snapshots/{id}/skills/{skill_key}` | Explanation + evidence refs |
| | `GET /snapshots/compare?from=&to=` | §19.3 comparison |
| Recommendations | `GET /recommendations?snapshot=&active=` | Defaults to the latest snapshot |
| | `POST /recommendations/{id}/progress` | `{event: started|marked_done|dismissed|reopened, note?}` |

All path-parameter resources are resolved through one `get_owned_or_404(model, id, principal)` helper. **Every endpoint above has an ownership test** (another user gets 404).

## 26. Authentication and security

### 26.1 Identity design (O1)
Evaluated for a Tauri app under ₹0: **Google OIDC direct** (recommended), Auth0 free tier, Clerk free tier, Supabase Auth, self-hosted Keycloak. Supabase's free projects pause when idle (bad for an auth dependency); Keycloak needs a host (violates ₹0); Auth0 and Clerk are viable but add a tenant and, for Auth0, need exact registered redirect URIs (a fixed loopback port). Google's Desktop client type supports the RFC 8252 loopback redirect on any port with PKCE. **Not verified here:** current consent-screen publishing rules, whether refresh tokens expire while the app is in "Testing", and whether Google still requires a client secret for Desktop clients. Prompt 3.2 verifies these against Google's documentation first; if any blocks the design, switch the configured issuer to Auth0 (the backend is issuer-agnostic).

### 26.2 Flow
1. UI asks Rust `auth_listen` → binds `127.0.0.1:<random>`. 2. UI builds auth URL with S256 challenge and `state`, opens the system browser. 3. Rust `auth_wait` returns the callback query; UI checks `state`, exchanges the code (public client). 4. Access/ID token held **in memory**; refresh token written to the **OS keychain** via Rust. 5. UI refreshes shortly before expiry; on invalid grant it signs out locally. 6. Sign-out calls `POST /me/logout`, revokes at the IdP if supported, clears the keychain.

Backend bearer: the **ID token** (JWT) for Google; verification via JWKS with RS256 pinned (`algorithms=["RS256"]`), required `exp, iat, sub, iss, aud`, `aud` equals the configured client id, `iss` equals the configured issuer, small leeway (≤ 60 s). JWKS fetched with a timeout and cached; verification failure details are logged server-side, not returned. User provisioning is get-or-create **without** a write on every request (insert only when missing; update `email` only if changed).

### 26.3 Security requirements checklist (design-time, tested)

| Area | Requirement |
|---|---|
| Authorization | Ownership enforced in services via `get_owned_or_404`; test matrix covers every endpoint |
| Tokens | No tokens or secrets in web storage; refresh token only in OS keychain; access token memory-only; never logged |
| Secrets | `.env` git-ignored, `.env.example` committed with placeholders, secret scanning in CI (e.g., gitleaks), GitHub token and DB URL only as host secrets |
| CORS | Explicit origins: `tauri://localhost`, `http://tauri.localhost`, dev origin; never `*`; startup fails if misconfigured outside local |
| Input validation | Pydantic everywhere; GitHub username regex; repo URL parser accepting only `https://github.com/<owner>/<repo>`; pointer paths normalized and bounded; request size cap enforced at the framework level (also for chunked bodies) |
| SSRF | Outbound calls only to fixed hosts (`api.github.com`; JWKS host). User-supplied URLs are parsed into owner/repo and never fetched directly. `deployed_url` is stored and displayed as text, **never fetched by the server** in MVP |
| Rate limiting | In-process limiter keyed by user (or IP pre-auth): sync, evaluate, export, snapshot generation, auth failures. Valid because production runs one instance; documented assumption |
| External calls | Timeouts (connect 3 s, read 10 s), bounded retries only for timeouts/5xx, overall sync deadline 25 s |
| Answer keys | Stored only in `assessment_items`; serializers for attempts exclude keys structurally (separate response models) |
| Headers/CSP | Tauri CSP restricting `connect-src` to the configured API origin (injected at build); API sets `X-Content-Type-Options`, `Cache-Control: no-store` for authenticated responses |
| Logging | Structured JSON; `request_id`, `user_id` (uuid) only; no email, tokens, usernames in logs |
| Dependencies | `pip-audit` and `npm audit` in CI (advisory first, blocking for high); Dependabot |
| Data export/delete | §27 |

## 27. Privacy and data retention

- **Collected:** profile fields, optional CGPA, declarations, public GitHub username and derived signals, assessment responses and results, project submissions, snapshots, recommendation progress.
- **Not collected:** private repos, source code content beyond the bytes needed to run a criterion check (pattern matched in memory; only booleans/counts/line numbers stored), emails of third parties, contacts, analytics/telemetry.
- **CGPA:** stored for the user's own display; never read by `engine/`, `snapshots/` or `recommendations/` (import-linter contract plus a digest-invariance test).
- **Retention:** user data kept until the user deletes it; `source_observations` older than 180 days are pruned by a manual maintenance command (evidence items remain).
- **Export:** `GET /api/v1/me/export` returns the authenticated user's stored records, excluding shared assessment answer keys and synthetic fixtures.
- **Deletion:** `POST /api/v1/me/data-requests/deletion?confirm=true` with `{ "confirmation": "DELETE" }` immediately removes owned product data including snapshots via the controlled trigger path and writes a non-personal audit event. The identity row remains as a deleted issuer/subject tombstone with its email erased to prevent automatic reprovisioning. Disconnecting GitHub with `delete_data=true` removes GitHub observations while retaining disconnected integration and sync-run metadata; previously generated assessment snapshots remain unchanged.
- **Residual:** hosting provider backups may retain data for a vendor-defined window (not verified); documented in the privacy page.

## 28. Integration design (GitHub)

- **Auth:** none from the user. Optional server token (O4) raises limits; **never** sent to the client.
- **Sync algorithm (inline):** (1) create `sync_runs(status='running')`, commit; (2) `GET /users/{u}/repos?type=owner&sort=pushed&per_page=100` → filter non-fork, take 8; (3) for each repo `GET /repos/{u}/{r}/git/trees/{default_branch}?recursive=1` (handle `truncated`); (4) derive signals (§17.6); (5) in one transaction write observations, supersede prior signal evidence for the same (repo, signal), create new evidence items; (6) finalize run as `succeeded | partial | failed` in `finally`. Deadline 25 s; partial results are kept and marked.
- **Failures:** 404 → `github_user_not_found`; rate limit → `github_rate_limited` with `retry_after`; 5xx/timeouts → `github_unavailable`; malformed → `github_malformed`. A failed sync never deletes earlier evidence; the report marks the source `collection_failed` where relevant.
- **Honesty limits shown in the UI:** public repos only; forks excluded; at most 8 repos; presence of an artifact is not proof of skill.
- **Project verification** reuses the same client: contents at the pinned SHA, commits count, PRs, workflow runs. Checks run in memory and store only outcomes.
- **LeetCode:** not implemented. The provider list contains only `github`.

---

## 29. Testing strategy

| Layer | Tooling | What it must prove |
|---|---|---|
| Engine unit tests | pytest + **golden fixtures** (JSON input → JSON expected output, one per rule R1–R9, G1–G4, each recommendation type, ordering/ties) | Rules behave exactly as §17–18 |
| Engine property tests | hypothesis | Determinism; missing evidence never lowers a level; adding signals/declarations never changes an established capability; CGPA/profile fields cannot affect output; output is stable under input ordering |
| Content validators | pytest | Every item has a key, ≤ 1 `single` per skill-level group, 3 items per group, every skill has items, every rule id has an explanation template |
| Service/integration | pytest + real PostgreSQL (CI service container), per-test transaction rollback or template DB | Services and constraints against the real DB, including partial unique indexes, CHECKs, immutability triggers, deletion bypass |
| API/contract | FastAPI `TestClient` + OpenAPI snapshot | Status codes, problem+json shape, pagination, **ownership matrix (all endpoints × second user → 404)**, no answer keys before submit |
| Auth | Test IdP (local JWKS keypair) | Token verification matrix; revocation; unprovisioned user creation |
| GitHub | `respx` fixtures recorded from real responses (committed, sanitized) | Rate limit, 404, 5xx, truncated tree, timeout, malformed JSON |
| Migrations | pytest | Empty DB → head; `alembic check` shows no drift |
| Frontend unit/integration | Vitest + RTL + MSW (handlers typed from OpenAPI) | Rendering of every state of capability/status/gap; loading/empty/error/cold-start |
| E2E | Playwright (web build + backend + mock OIDC provider, fresh DB) | The full journey (§6) steps 1–13 |
| Rust | `cargo test` | Callback parsing, state mismatch, timeout |
| Manual | Checklist in `docs/ops/manual-checks.md` | Real Google sign-in, keychain persistence, installer launch, real GitHub sync |

Coverage floors: engine ≥ 95%, backend overall ≥ 80%, frontend measured and reported (no arbitrary floor). A test is not accepted merely because it passes: reviewers (the owner) check that it can fail (e.g., by mutating the rule it covers).

## 30. CI/CD strategy

GitHub Actions on a public repo (free minutes: verify at setup).
- **backend**: Python 3.12, Postgres 16 service, `ruff check`, `ruff format --check`, `mypy`, `import-linter`, `alembic upgrade head` + `alembic check`, content validation, `pytest --cov`, OpenAPI snapshot check, `pip-audit`.
- **desktop**: Node LTS, `npm ci`, generate types and fail on diff, `tsc`, ESLint, Prettier check, Vitest, build.
- **e2e**: starts DB + API + mock OIDC + web build; runs Playwright; uploads traces on failure.
- **rust**: `cargo fmt --check`, `cargo clippy -D warnings`, `cargo test`.
- **security**: gitleaks, dependency audits (scheduled weekly as well).
- **release** (manual trigger on tag): builds Tauri installers on Windows (required) and Linux/macOS (best effort), computes SHA-256 sums, creates a draft GitHub Release. **No code signing** (cost). The README states this.
- **Backend deployment:** Render deploys from the repo on merge to `main` (free service); migrations run as a pre-deploy command; there is no CD to any paid service.

## 31. Infrastructure and ₹0/month deployment plan

| Component | Plan | Limitations to state, and what could cost money |
|---|---|---|
| Local dev | Docker Compose: `db` (postgres:16) + `api` | None; ₹0 |
| API hosting | Render **free web service** (O2) | Spins down after idle (cold starts of tens of seconds); monthly instance-hour quota; terms may change; **verify whether a card is required before signing up** (not verified here) |
| Database | Neon **free** project | Storage and compute-hour caps; scale-to-zero wake delay; stale pooled connections after suspend (use pre-ping); retention/backup window unverified; keep a `pg_dump` runbook |
| Identity | Google OIDC | No charge for basic OIDC sign-in as far as I know; **verify** |
| CI | GitHub Actions (public repo) | Minutes quota applies to private repos |
| Artifacts | GitHub Releases | Size limits per asset |
| Excluded (could incur charges) | AWS in any form, Cloud Run, any service requiring a card on file, paid IdP tiers, Sentry paid, custom domain | Owner approval required before any exception |
| Fallback | `docker compose up` locally + recorded demo video + the installer pointing at `localhost:8000` | Guaranteed ₹0; reviewers can run it themselves |

**Rule:** Prompt 8.2 re-reads each vendor's official pricing/limits page, records the date and URL in `docs/ops/free-tier-verification.md`, and stops for owner approval if anything requires a card or can auto-upgrade. Free-tier terms are never assumed to persist.

## 32. Error handling and observability

- One exception hierarchy in `core.errors` (`NotFound`, `Conflict`, `ValidationFailed`, `RateLimited`, `UpstreamUnavailable`, …) mapped to problem+json in one handler; unexpected errors become `internal_error` with a `request_id` and no internals.
- Every request gets `X-Request-ID` (accepted if well-formed, else generated) echoed in responses and logs.
- JSON logs with: timestamp, level, `request_id`, `user_id`, route, status, duration. Events worth logging by name: `sync_started/finished`, `attempt_submitted`, `snapshot_generated`, `criterion_checked`, `auth_rejected` (reason code only), `deletion_completed`.
- `/health/ready` verifies DB reachability and Alembic head. No metrics stack, tracing, or paid monitoring in the MVP; Render's log view is the observability surface. Sync and verification results are visible to the user (run history) rather than hidden.
- Frontend: a top-level error boundary, per-query error states mapping `code` → user-readable message with retry, and an explicit "waking the server" state when a request exceeds 8 seconds on first load.

## 33. Development conventions

- Repo layout in Prompt 0.1; trunk-based with short-lived branches `phase-N/prompt-N.M-slug`; each prompt = 1–3 focused commits using Conventional Commits (`feat(engine): …`).
- Python: type-annotated, Ruff default rules plus `B`, `UP`, `S`, `SIM`; `from __future__ import annotations` not required on 3.12; Pydantic models for every API boundary; no business logic in routers; no SQL strings.
- TypeScript: `strict`, `noUncheckedIndexedAccess`; no `any` without a comment; no hand-written API types.
- Content: YAML only via validated loaders; content files are reviewed like code.
- Comments explain *why*; constants with proposed-unvalidated thresholds live in one module with a docstring saying so.
- **`ENGINEERING_DECISIONS.md` strategy:** an ADR index at the root plus `docs/adr/NNNN-title.md` (Context, Decision, Alternatives, Consequences, Status). Add an ADR whenever a default in §12 changes, a plan assumption is found wrong, or Claude Code proposed something the owner rejected. Add a running **AI collaboration log** section: per prompt, record what Claude Code proposed, what you changed or rejected and why, bugs you found in review that tests missed, and failures you debugged. That log is the primary evidence of directing and reviewing an AI assistant (§39).

## 34. Implementation roadmap

43 prompts in 9 phases (`AI_AGENT_PROMPTS.md`). Sizes are relative (S ≈ one sitting, M ≈ a day, L ≈ several days of review-heavy work).

| Phase | Outcome | Prompts | Size |
|---|---|---|---|
| 0 Foundation | New repo, legacy archived, conventions, frozen contracts and content schemas | 0.1–0.3 | M |
| 1 Backend foundation | App skeleton, DB, migrations, errors, logging, test infra, CI | 1.1–1.3 | M |
| 2 Desktop foundation | Tauri+React shell, router, typed client, test infra | 2.1–2.3 | M |
| 3 Identity & profiles | Sign-in end-to-end, profile, export/delete | 3.1–3.3 | M |
| 4 Skills & evidence | Taxonomy, evidence, assessments, bank, GitHub, projects | 4.1–4.8 | **L** (largest; includes the 72-item bank) |
| 5 Intelligence | Engine, gaps, recommendations, snapshots, comparison, progress | 5.1–5.5 | L |
| 6 Product experience | All screens and states | 6.1–6.8 | L |
| 7 Quality | Integration, e2e, security, performance, docs audits | 7.1–7.5 | M |
| 8 Deploy & submit | Containers, ₹0 verification, release, final audit, submission | 8.1–8.5 | M |

## 35. Phase dependencies

```
0 → 1 → 3.1 ─┐
0 → 2 → 3.2 ─┴→ 3.3 → 4.1 → 4.2 → 4.3 → 4.4 → 4.5(bank drafting, owner-gated)
                         4.2 → 4.6 → 4.7 → 4.8
4.4, 4.7, 4.8 → 5.1 → 5.2 → 5.3 → 5.4 → 5.5 → 6.x → 7.x → 8.x
```
Hard rules: 3.1 needs 1.x; 3.2 needs 2.x; 5.1 needs the evidence classes from 4.2 (it may start with fixtures before 4.4/4.7/4.8 are done, but integration in 5.4 needs all of them); 6.3 needs 4.5 (bank content); 7.2 needs all of Phase 6. Prompts are executed **one at a time**.

## 36. Acceptance criteria

**Journey acceptance (all must pass in Playwright against fresh DB):**
- J1 First-time user signs in, completes profile and direction in < 10 inputs.
- J2 A user with no GitHub connection and no project can complete a module, generate a snapshot, see unknown vs established skills, and get `assess_first`/`close_gap` recommendations.
- J3 GitHub sync (recorded fixtures) produces signals visible in the explorer, raises affected skills to `indicated` only, and changes no established capability.
- J4 Submitting a module changes the corresponding skills to established levels; keys are never exposed before submit.
- J5 A project with a verified level-3 CI criterion plus an assessed level 2 yields `proficient` for `SE.delivery`; a failed ownership check yields no counted evidence.
- J6 Declaring "advanced" without evidence never changes capability and produces the calibration note after an assessment says otherwise.
- J7 Second snapshot after new evidence: comparison marks only genuinely new, non-repeated strong evidence as improvement; GitHub-only changes appear under new evidence.
- J8 Completed recommendation shows `marked_done`; `auto_verified` appears only after a snapshot proves it.
- J9 Export contains all of the user's rows; deletion leaves none (verified by DB query in test).
- J10 A second user can never read or modify the first user's data (matrix test).

Phase gates are defined as "definition of done" in `AI_AGENT_PROMPTS.md`.

## 37. Risks and mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Question bank quality/volume | High | High | Wave by module; validator; owner review gate (Prompt 4.5); label thresholds unvalidated; ship only reviewed modules |
| Overclaiming from heuristic checks | Medium | High | Label H criteria; cap `proficient` to D criteria; show ceilings |
| Free-tier changes or card requirements | Medium | Medium | Local-first fallback; verification prompt; no dependence on hosted demo for submission |
| Google OIDC constraints (testing mode, secrets) | Medium | Medium | Verify first (3.2); generic issuer config; Auth0 fallback |
| GitHub rate limit shared IP | High without token | Medium | Server token (O4), 8-repo cap, 15-min cooldown, caching of unchanged trees |
| Claude Code silently changes architecture | Medium | High | Plan-then-approve workflow; "stop and report" rule; ADRs; reviewing diffs |
| Scope creep | High | High | Excluded list (§13); smaller-and-complete rule; no new features without an ADR |
| Cold starts make demo look broken | High | Low | Explicit waking state; local fallback; demo video |
| Keychain behavior differs across OSes | Medium | Medium | Cross-platform keyring features; manual checklist; Windows primary |
| Leaking synthetic data | Low | High | No demo rows in app DB; separate demo database only for e2e/screens |
| Reviewer cannot run the project | Medium | High | One-command local run; `docs/RUNNING.md`; recorded walkthrough |

## 38. MVP completion definition

The MVP is complete when **all** hold: J1–J10 pass in CI; all 43 prompts' acceptance criteria are recorded as met in the tracking checklist; `docker compose up` yields a working API from a clean clone; the installer launches and completes a real Google sign-in and a real GitHub sync on the owner's machine (manual checklist, dated); at least modules PF, BE, DB and SE are fully authored and reviewed; the repo contains no secrets (gitleaks clean), no demo rows in app tables, no unverified claims in the README; `ENGINEERING_DECISIONS.md` and the AI collaboration log are up to date.

## 39. Alignerr submission readiness

**I do not know the exact requirements or rubric of Alignerr's "Software Engineer: Build Your Own Project with AI" program (O11).** Before Prompt 8.5, read the official listing and paste its requirements into that prompt. What follows is the evidence this project can produce regardless:

- Architecture reasoning: this plan, ADRs, import boundaries, pure engine.
- Database design: migrations, constraints, immutability triggers, tested.
- API design: OpenAPI contract, problem+json, ownership matrix.
- Security: §26 checklist with tests; threat model document (Prompt 7.3).
- Testing: golden and property tests, integration, e2e, Rust tests; reported coverage and what was *not* tested.
- Real integrations: GitHub sync against fixtures **and** a documented live run.
- AI-assisted engineering judgment: the AI collaboration log, rejected suggestions, review findings, failure-debug stories, commit history showing plan → implement → test → fix.
- Honesty: README "What this does not do" and `docs/LIMITATIONS.md`.
- Deliverables: public repo, README with quickstart, 3–5 minute demo video, release assets with checksums, design documents.

Do not pad with extra features or fabricated metrics; every number in the README must come from a command output recorded in the repo.

## 40. Known limitations

1. Thresholds, windows and target profiles are **proposed and unvalidated**; no outcome data exists to validate them.
2. Assessments are unproctored; MCQ-style items can be searched or shared. Confidence is capped accordingly.
3. Item bank is small (72 items); retakes may repeat items.
4. Heuristic project criteria check file shape, not code quality.
5. `proficient` reachable only for three skills; other skills cap at `working`.
6. GitHub evidence covers public, owned, non-fork repos only (max 8). Private and org work is invisible.
7. No human review; no proctoring; no peer comparison; no employer-facing outputs.
8. Hosting on free tiers means cold starts, quotas and no uptime guarantees.
9. Installers are unsigned; Windows SmartScreen warns; macOS Gatekeeper requires manual allow.
10. Taxonomy 1.0 omits DSA, frontend and project-practice skills; the `fullstack` direction ships post-MVP.
11. Everything in this plan about third-party free tiers, Google OIDC specifics and Alignerr is unverified until the named prompts verify it.
12. I did not run Docker, Tauri builds, Playwright, a live IdP, live GitHub or any hosting during the audit.
