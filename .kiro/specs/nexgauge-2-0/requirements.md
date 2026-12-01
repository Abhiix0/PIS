# Requirements Document

## Introduction

NexGauge 2.0 is a desktop-first application (Tauri 2 shell, React/TypeScript/Vite frontend, FastAPI/PostgreSQL backend) that lets a technical student see which software-engineering skills they have **demonstrated** versus only **claimed** versus **unknown**, then provides traceable next steps and tracks whether those steps change the evidence.

The system is a full rebuild of the legacy placement-readiness proxy. The legacy code is historical reference only. This document covers all twelve essential features (E1–E12) of the MVP as defined in `MVP_PLAN.md`.

**Fundamental constraints embedded in every requirement:**

- Missing evidence is never zero. "Not assessed" means unknown, not "not demonstrated."
- There is no composite score, no placement prediction, and no machine-learning inference.
- Four evidence categories — `declared`, `observed_signal`, `assessed`, `evaluated_artifact` — are never silently merged.
- Every conclusion carries the rule IDs and evidence references that produced it.
- CGPA is stored on the user profile for display only and is structurally excluded from all engine inputs.
- Snapshots are immutable; improvement is claimed only from new, strong evidence under comparable content versions.
- All business rules execute on the server; the frontend renders engine output without recomputing it.
- Hosting cost is ₹0/month; no paid cloud service may be introduced.

---

## Glossary

- **System**: The NexGauge 2.0 application as a whole (backend + desktop frontend).
- **Backend**: The FastAPI/PostgreSQL server process.
- **Engine**: The pure, deterministic Python module (`engine/`) that converts evidence inputs into capability states, gap analysis, confidence values, and recommendation lists. It performs no I/O and reads no database.
- **Frontend**: The React/TypeScript application running inside the Tauri 2 desktop shell.
- **Principal**: The authenticated user identity resolved from a verified OIDC JWT, used by every backend service for authorization.
- **Evidence_Item**: A single unit of evidence of one strength class, stored append-only in `evidence_items`.
- **Strength_Class**: One of four ordered tiers: `declared` < `observed_signal` < `assessed` < `evaluated_artifact`.
- **Capability**: A categorical per-skill output of the Engine. Unestablished states: `not_assessed`, `declared_only`, `indicated`. Established states: `not_yet_demonstrated`, `foundational`, `working`, `proficient`.
- **Snapshot**: An immutable, timestamped record of the Engine's output for one user at one moment, stored in `assessment_snapshots` and child tables.
- **Skill**: A unit of measurable student capability. Taxonomy 1.0 defines 12 skills across 4 dimensions (PF, BE, DB, SE).
- **Direction**: A career target profile (e.g., `backend`, `general_software`) defining per-skill target levels and criticalities.
- **Module**: One assessment unit covering one dimension (PF, BE, DB, SE), containing 18 items across 3 skills × 2 levels × 3 items.
- **Attempt**: One in-progress or completed run through a Module by a user.
- **Ruleset**: The versioned YAML file (`ruleset-1.0.yaml`) containing thresholds and freshness windows used by the Engine.
- **Content_Version**: An immutable, checksummed publication record for taxonomy, item bank, rubric, ruleset, recommendation templates, or explanation templates.
- **Inputs_Digest**: A SHA-256 hash of the canonical serialization of the Engine's input dataclasses for one user, used to detect duplicate snapshot requests.
- **PKCE**: Proof Key for Code Exchange, the OAuth 2.0 extension used for the desktop sign-in flow (RFC 7636 / RFC 8252).
- **Keychain**: The OS-native secret store (Windows Credential Manager, macOS Keychain, Linux Secret Service) used to hold the refresh token.
- **Gap**: A per-skill shortfall between an established capability and a direction target. Unknown capabilities never produce a gap.
- **Recommendation**: A deterministic, template-generated action item for one skill, with a machine-checkable completion rule.
- **Validator_CLI**: The command `python -m nexgauge.content validate`, which validates content YAML files without touching the database.
- **Content_Sync**: The command `python -m nexgauge.content sync`, which publishes validated content to the database as an immutable versioned record.
- **Import_Linter**: The `import-linter` tool that enforces the module dependency layering rules at CI time.
- **Ownership_Helper**: The `get_owned_or_404(session, Model, id, principal)` function used by every route that accesses a user-owned resource.

---

## Requirements

### Requirement 1: Authentication and Session Management (E1)

**User Story:** As a student, I want to sign in with my Google account using my system browser and remain signed in across app restarts, so that my data is securely owned by me without entering credentials every session.

#### Acceptance Criteria

1. WHEN a user initiates sign-in, THE Frontend SHALL open the system browser to the Google OIDC authorization URL constructed with an S256 PKCE challenge, a random `state` parameter, and the loopback redirect URI bound on `127.0.0.1` at a randomly selected port.

2. WHEN the OIDC provider redirects to the loopback callback, THE Backend Rust shell SHALL accept exactly one callback request, validate that the `state` parameter matches, ignore any further requests on that port, and close the listener after 180 seconds if no callback arrives.

3. WHEN the authorization code is received, THE Frontend SHALL exchange the code for tokens at the token endpoint using the PKCE verifier, then store the refresh token in the OS Keychain via a Rust command and hold the access token and ID token exclusively in process memory, never writing them to `localStorage`, `sessionStorage`, `IndexedDB`, or cookies.

4. WHEN the app is restarted, THE Frontend SHALL load the refresh token from the Keychain and perform a silent refresh to restore the signed-in session without user interaction.

5. WHEN an access token is within 60 seconds of its `exp` claim, THE Frontend SHALL proactively refresh it using the stored refresh token, so that in-flight requests are not interrupted.

6. WHEN a token refresh returns `invalid_grant`, THE Frontend SHALL clear the Keychain entry, discard all in-memory tokens, and present the user with a message indicating the session has expired and re-authentication is required, then return the user to the signed-out state.

7. WHEN a user signs out, THE Frontend SHALL call `POST /api/v1/me/logout` to set `sessions_valid_after = now()` on the server, attempt token revocation at the IdP if supported, and clear the Keychain entry and all in-memory tokens.

8. WHEN the Backend receives a request with a Bearer token, THE Backend SHALL verify the JWT using the JWKS endpoint configured in settings, pin the algorithm to RS256, verify `exp`, `iat`, `sub`, `iss`, and `aud` claims, apply a leeway of at most 60 seconds, log the failure reason code without logging any token value, and return a 401 problem+json with no claim details on any verification failure.

9. WHEN a valid token is received for a user not yet in the database, THE Backend SHALL create a new user row exactly once using an insert-on-conflict-do-nothing pattern, so that repeated requests from the same user produce no additional writes to the `users` table.

10. WHEN a valid token has an `iat` timestamp earlier than `sessions_valid_after` for that user, THE Backend SHALL return 401, treating the session as revoked.

11. WHEN a user account has `status != 'active'`, THE Backend SHALL return 403 for all authenticated requests.

12. IF the JWKS endpoint is unreachable, THEN THE Backend SHALL fail closed and return 401 for all token verifications, never granting access when the signing key cannot be verified.

13. THE Backend SHALL never log Authorization header values, token strings, or decoded claim payloads.

14. THE Backend SHALL enforce an in-process sliding-window rate limit of at most 10 authentication failures per IP address within any 60-second window, returning 429 with a `Retry-After` header specifying the number of seconds until the window resets for that IP.

15. IF the app is restarted and the silent refresh attempt fails for any reason other than `invalid_grant`, THEN THE Frontend SHALL retain the Keychain entry, discard all in-memory tokens, and return the user to the signed-out state with a message indicating a temporary sign-in failure, without clearing stored credentials.

---

### Requirement 2: Profile and Career Direction (E2)

**User Story:** As a student, I want to set up my profile and choose a career direction, so that the system knows what skill targets to compare my evidence against.

#### Acceptance Criteria

1. WHEN a user submits a profile upsert, THE Backend SHALL accept `display_name` (1–80 characters), `branch` (1–80 characters), `graduation_year` (integer 2000–2100), and `cgpa` (decimal 0.00–10.00 with at most 2 decimal places, or null).

2. IF a profile upsert contains any field that fails validation — including `display_name` or `branch` outside 1–80 characters, `graduation_year` outside 2000–2100, or `cgpa` outside 0.00–10.00 — THEN THE Backend SHALL return 422 with an error response that identifies each offending field by name and states the constraint it violated.

3. WHEN a user submits a `direction_key` in the profile, THE Backend SHALL validate that the key matches a direction record with status "published" and return 422 if no such record exists.

4. THE Backend SHALL store `cgpa` in the `profiles` table for the user's own display only. THE Engine SHALL never receive `cgpa` as an input field.

5. WHEN a user requests `GET /api/v1/me`, THE Backend SHALL return the user's account fields (`id`, `email`, `created_at`) and their profile record (or null if no profile exists yet), including `onboarding_completed_at`.

6. WHEN a second user attempts to read or write the first user's profile via any profile endpoint, THE Backend SHALL return 404.

7. WHERE the user has not yet completed onboarding, THE Frontend SHALL present a step-by-step onboarding wizard covering: profile form, direction selection, declarations (optional), and GitHub connection (optional).

8. WHEN the user completes all required onboarding steps (profile form and direction selection), THE Backend SHALL set `onboarding_completed_at` to the current UTC timestamp on the user's record if it is currently null.

9. WHEN the direction selection step is displayed, THE Frontend SHALL show each direction's name alongside a list of its skill targets, each displaying the skill name and its numeric target level, and a note stating "Reference profile defined by the NexGauge author; not derived from hiring data" rendered directly in the direction selection view without requiring additional user interaction.

---

### Requirement 3: Self-Declaration of Skill Levels (E3)

**User Story:** As a student, I want to declare my self-assessed skill levels, so that the system records what I claim while making clear that claims are not demonstrations.

#### Acceptance Criteria

1. WHEN a user submits `PUT /api/v1/me/declarations`, THE Backend SHALL accept a map of `skill_key` to level (`none`, `beginner`, `intermediate`, `advanced`) and upsert one `declared` Evidence_Item per skill, superseding the previous declaration for that skill.

2. IF a declaration references a `skill_key` not present in the current taxonomy, THEN THE Backend SHALL return 422.

3. THE Backend SHALL store declarations exclusively as Evidence_Items with `strength_class = 'declared'` and `source_type = 'self_report'`. THE Engine SHALL never use declared evidence to establish any Capability state above `declared_only`.

4. WHEN the report screen displays a skill with both a declared level and an established Capability, THE Frontend SHALL show the declaration alongside the demonstrated state without merging them, with copy that makes clear declarations are claims.

5. WHEN a declared level exceeds the established level by one or more levels, THE Engine SHALL include a calibration note in the skill result stating the discrepancy in neutral language, without implying the declaration is wrong.

---

### Requirement 4: GitHub Public Signal Collection (E4)

**User Story:** As a student, I want to connect my public GitHub username so the system can collect observable signals from my repos as corroborating evidence, while understanding exactly what those signals mean.

#### Acceptance Criteria

1. WHEN a user submits `PUT /api/v1/integrations/github`, THE Backend SHALL validate the username against the pattern `^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$` and return 422 if it does not match.

2. WHEN `POST /api/v1/integrations/github/sync` is called, THE Backend SHALL complete all GitHub API calls and evidence writes within a hard deadline of 25 seconds, writing the `sync_runs` row with `status = 'running'` before any external call and finalizing it in a `finally` block.

3. WHEN a sync runs, THE Backend SHALL request at most 8 most-recently-pushed, non-fork, owned public repositories from `api.github.com`, retrieve the recursive git tree for each, and derive exactly these signals: `repo_has_ci`, `repo_has_tests`, `repo_has_dockerfile`, `repo_has_migrations`, `repo_uses_language`.

4. WHEN a sync completes, THE Backend SHALL emit `observed_signal` Evidence_Items and link them to skills according to the versioned signal-to-skill map: CI/Dockerfile → `SE.delivery`; tests → `SE.testing`; migrations → `DB.modeling`; language → `PF.core_constructs`.

5. THE Engine SHALL treat `observed_signal` evidence as raising a skill to `indicated` at most and SHALL never use signal evidence to change an already-established Capability or its confidence.

6. IF a sync encounters a 404 for the user, THEN THE Backend SHALL record the run as failed with `safe_error_code = 'github_user_not_found'` and return that code to the client.

7. IF a sync encounters rate limiting from GitHub, THEN THE Backend SHALL record the run as failed with `safe_error_code = 'github_rate_limited'` and include the `retry_after` value.

8. IF a sync fails after creating the `sync_runs` row, THEN THE Backend SHALL keep any partial observations written so far and mark the run `partial`, never deleting evidence from prior successful syncs.

9. WHEN a sync is already running for a user, THE Backend SHALL return 409 to any new sync request for that user.

10. WHEN a sync request is made within 15 minutes of the previous sync, THE Backend SHALL return 429 with a `Retry-After` header.

11. THE Backend SHALL never log GitHub usernames or the server-side GitHub token value.

12. THE Backend SHALL never send the server-side GitHub token to any client.

13. WHEN `DELETE /api/v1/integrations/github?delete_data=true` is called, THE Backend SHALL remove all `source_observations`, sync run records, and `observed_signal` Evidence_Items for that user in one transaction.

14. WHEN `DELETE /api/v1/integrations/github?delete_data=false` is called, THE Backend SHALL mark the connection disconnected while retaining all synced observations and evidence.

15. WHEN the sync UI displays signals, THE Frontend SHALL show a note stating: "A signal shows that a public repo contains a type of artifact. It does not show that you wrote it well, or at all."

---

### Requirement 5: Structured Assessment Modules (E5)

**User Story:** As a student, I want to take structured assessment modules covering specific skills, so that my demonstrated performance on reviewed items becomes the primary source of strong evidence.

#### Acceptance Criteria

1. THE Backend SHALL provide one assessment Module per dimension (PF, BE, DB, SE), each containing 18 items: 3 skills × 2 levels × 3 items per skill-level group.

2. THE Backend SHALL enforce that at most one item per skill-level group of three has `kind = 'single'`; the remaining items in that group must be `kind = 'multi'` or `kind = 'exact'`.

3. WHEN `POST /api/v1/assessment-modules/{key}/attempts` is called, THE Backend SHALL return items without `answer_key` or `explanation` fields, such that the serializer for in-progress attempts structurally excludes those fields and no response body for an in-progress attempt contains them.

4. IF an Attempt with status `in-progress` (created but neither submitted nor abandoned) exists for a user and module, THEN THE Backend SHALL return that existing Attempt on a new `POST /api/v1/assessment-modules/{key}/attempts` request rather than creating a new one.

5. WHEN a user submits `PUT /api/v1/attempts/{id}/responses/{item_id}`, THE Backend SHALL validate that the response body matches the shape required by the item's kind — a single selected option identifier for `kind = 'single'`, a non-empty set of selected option identifiers for `kind = 'multi'`, and a non-empty string for `kind = 'exact'` — reject non-conforming shapes with a 422 response, persist a conforming response idempotently, and return 200 without scoring.

6. WHEN `POST /api/v1/attempts/{id}/submit` is called, THE Backend SHALL score all served items server-side, applying these rules: `single` correctness is an exact match to the single correct option; `multi` correctness requires all correct options selected and no incorrect options; `exact` correctness is a normalized match (trim whitespace, fold case, collapse internal whitespace) against the answer key or regex. Items with no response count as incorrect for scoring and as unanswered for sufficiency.

7. WHEN scoring produces a per-skill result, THE Backend SHALL apply: level-1 met when `l1_correct >= 2` of 3; level-2 met when level-1 is met and `l2_correct >= 2` of 3; result level is 0 if level-1 not met, 1 if only level-1 met, 2 if both met. A level is `insufficient` when fewer than 3 items in that level were answered.

8. WHEN an Attempt is submitted, THE Backend SHALL write `attempt_results` rows as immutable records in the same transaction as scoring, emit one `assessed` Evidence_Item per skill (inserting a new record if no prior assessed Evidence_Item exists for that skill, or superseding the prior record if one exists), and mark the attempt `submitted`. All these writes SHALL occur in one atomic transaction; any failure SHALL roll back the entire transaction.

9. WHEN item selection runs for a new Attempt, THE Backend SHALL prefer items not seen in the user's prior attempts for that module. IF the unseen pool for a skill-level group contains fewer items than required (3), THEN THE Backend SHALL fill remaining slots with previously seen items from that group and set `repeated_items = true` on the attempt.

10. WHEN a submitted or abandoned Attempt is accessed, THE Backend SHALL include `explanation` and per-item correctness in the response.

11. WHEN `POST /api/v1/assessment-modules/{key}/attempts` is called and a submitted Attempt for that module and user exists with a submission timestamp within the preceding 24 hours, THE Backend SHALL return 409 with the cooldown end time expressed as an ISO 8601 UTC datetime string in the response body.

12. WHEN an UPDATE or DELETE is attempted on an `attempt_results` row outside of the designated administrative deletion procedure, THE Backend SHALL reject the operation and return an error indicating the row is immutable.

13. THE Engine SHALL cap the confidence of Capability states established solely from assessment evidence — where no non-assessment Evidence_Item contributes to that Capability — at `medium`, because assessments are unproctored.

---

### Requirement 6: Project Evidence with Deterministic Verification (E6)

**User Story:** As a student, I want to submit a project repository and claim that it meets specific criteria, so that verified artifacts become `evaluated_artifact` evidence supporting higher capability levels.

#### Acceptance Criteria

1. WHEN a user submits `POST /api/v1/projects`, THE Backend SHALL accept only repo URLs matching `https://github.com/<owner>/<repo>` (with optional `.git` suffix and trailing slash), return 422 for any other format, and never fetch a user-supplied URL as a network destination.

2. WHEN a project is submitted, THE Backend SHALL resolve the default branch and pin the head commit SHA via the GitHub API, storing `pinned_sha` on the submission.

3. WHEN a project is submitted, THE Backend SHALL compare the repo owner (case-insensitive) with the user's connected GitHub username. IF they do not match, THE Backend SHALL set `owner_verified = false` on the submission.

4. WHEN `POST /api/v1/projects/{id}/evaluate` is called with `owner_verified = false`, THE Backend SHALL record every criterion outcome as `unverifiable_ownership` and emit no evidence.

5. WHEN `POST /api/v1/projects/{id}/evaluate` is called with `owner_verified = true`, THE Backend SHALL run all checks at the pinned SHA within a hard deadline of 25 seconds and persist outcomes in one transaction.

6. WHEN evaluating criterion PRJ-VC-2 (`SE.version_control`, level 2, method D), THE Backend SHALL verify via the GitHub API that the repo has at least 10 commits authored by the connected GitHub username on the default branch.

7. WHEN evaluating criterion PRJ-VC-3 (`SE.version_control`, level 3, method D), THE Backend SHALL verify via the GitHub API that at least one merged pull request exists whose head branch is not the default branch.

8. WHEN evaluating criterion PRJ-CI-2 (`SE.delivery`, level 2, method D), THE Backend SHALL verify that at least one workflow file exists under `.github/workflows/` at the pinned SHA.

9. WHEN evaluating criterion PRJ-CI-3 (`SE.delivery`, level 3, method D), THE Backend SHALL verify that the latest completed run on the default branch succeeded AND that a Dockerfile exists at the pinned SHA.

10. WHEN evaluating criterion PRJ-TEST-2 (`SE.testing`, level 2, method H), THE Backend SHALL verify that the claimed pointer file exists at the pinned SHA and contains at least 3 test cases detectable by the language-specific pattern.

11. WHEN evaluating criterion PRJ-TEST-3 (`SE.testing`, level 3, method D), THE Backend SHALL verify that at least one workflow YAML runs a test command by pattern match AND that the latest default-branch run succeeded.

12. WHEN evaluating criterion PRJ-DB-2 (`DB.modeling`, level 2, method H), THE Backend SHALL verify that the claimed pointer file exists at the pinned SHA and contains at least 2 table definitions and a foreign-key construct.

13. WHEN evaluating criterion PRJ-TXN-2 (`DB.transactions_integrity`, level 2, method H), THE Backend SHALL verify that the claimed pointer file contains a recognized transaction construct.

14. WHEN evaluating criterion PRJ-API-2 (`BE.api_design`, level 2, method H), THE Backend SHALL verify that the claimed pointer file defines at least 3 HTTP route handlers by a framework-pattern match.

15. WHEN criterion pointer paths are submitted, THE Backend SHALL normalize them (resolve `.` and `..` segments) and reject any path that escapes the repository root or exceeds a configured length bound, returning 422.

16. WHEN evaluation produces a verified outcome for a skill, THE Backend SHALL emit one `evaluated_artifact` Evidence_Item per skill (superseding the prior artifact item for that skill), setting `method` to D or H, `level_hint` to the criterion level, and `last_verified_at` to the check time.

17. THE Engine SHALL allow `proficient` Capability only for `SE.version_control`, `SE.testing`, and `SE.delivery`, because these are the only skills with verified deterministic level-3 criteria. All other skills cap at `working`.

18. THE Engine SHALL require both `A >= 2` (fresh assessed result) and `C = 3` (fresh verified deterministic level-3 artifact) to produce `proficient` for a skill (rule R6).

19. WHEN storing criterion results, THE Backend SHALL persist only outcomes, counts, and matched line numbers. No source file content SHALL be persisted.

20. WHEN a heuristic (H) criterion is verified, THE Frontend SHALL label it "heuristic: checks file shape, not code quality" wherever results are displayed.

---

### Requirement 7: Deterministic Capability Engine (E7)

**User Story:** As a student, I want the system to combine my evidence into honest per-skill capability states that faithfully represent what I have demonstrated, so that the output is reproducible and I can understand why each conclusion was reached.

#### Acceptance Criteria

1. THE Engine SHALL be a pure Python module with no database access, no HTTP calls, no logging of inputs, and no randomness. It SHALL import only the Python standard library and its own dataclasses.

2. THE Engine SHALL implement rules R1–R9 exactly as defined, where A denotes the assessed evidence level (integer 0–2) and C denotes the artifact criterion level (integer 0–3, equal to the highest criterion level satisfied by any artifact evidence item): R1 no evidence → `not_assessed`; R2 declared evidence only, no assessed or artifact evidence → `declared_only`; R3 at least one signal or declared evidence item present, A=0 and C=0 → `indicated`; R4 A≥1 and C=0 → capability level equal to A mapped as (A=1 → `foundational`, A=2 → `working`); R5 C≥1 and A=0 → `working`; R6 A=2 and C=3 → `proficient`; R7 A=2 and C=2 → `working`; R8 A≤1 and C≥2 → the lower of A and C by numeric value, output as `foundational` when result is 1, with `conflicting` evidence_status; R9 all assessed and artifact evidence items have an age exceeding the staleness threshold → last established level with `stale` evidence_status. Strong evidence is defined as assessed evidence (A≥1) or artifact evidence (C≥1); signal and declared evidence are not strong evidence.

3. WHEN the Engine produces a Capability for a skill, THE Engine SHALL assign `evidence_status` by selecting the highest-precedence status that applies, using this precedence order (highest first): `conflicting` > `valid` > `stale` > `collection_failed` > `insufficient` > `no_evidence`. `conflicting` applies when R8 fires. `stale` applies when R9 fires. `collection_failed` applies when one or more evidence sources returned an error during collection. `insufficient` applies when evidence exists but no rule R4–R7 is satisfied. `no_evidence` applies when R1 fires. `valid` applies in all other cases.

4. THE Engine SHALL classify a Capability as established when its level is one of `foundational`, `working`, or `proficient`, and as unestablished when its level is `not_assessed`, `declared_only`, or `indicated`. THE Engine SHALL produce `confidence = high` only when the Capability is established, `evidence_status` is `valid`, A≥1 with that assessed evidence item having an age of 365 days or fewer, and C≥1 with that artifact evidence item having an age of 365 days or fewer, and A and C levels differ by no more than 1. THE Engine SHALL produce `confidence = medium` when the Capability is established, `evidence_status` is `valid`, and exactly one of the following is true: (a) assessed evidence is present and its age is 365 days or fewer, or (b) artifact evidence is present and its age is 365 days or fewer. THE Engine SHALL produce `confidence = low` for all established Capabilities not meeting the conditions for `high` or `medium`, and for all unestablished Capabilities.

5. IF a skill has no artifact criterion defined at level 3, THEN THE Engine SHALL apply a ceiling of `working` for that skill, such that `proficient` is never the output regardless of A or C values, and the gap analysis target for that skill is clamped to `working` before comparison.

6. WHEN assessed evidence was produced by an Attempt with `repeated_items = true`, THE Engine SHALL record a note in the skill result indicating the attempt used repeated items. IF a Snapshot comparison computes an improvement and the driving attempt had `repeated_items = true`, THEN THE Snapshot comparison SHALL record the improvement as `unconfirmed_improvement` rather than `improved`.

7. THE Engine SHALL produce output that is identical in all field values when the inputs are identical, regardless of the insertion order of evidence items within any evidence list. This determinism SHALL be verified by a test that runs the Engine twice with the same evidence in two different orders and asserts all output field values match.

8. IF the broader user data contains a field whose name is `cgpa`, `grade`, `gpa`, `grade_point`, or `cumulative_gpa`, THEN THE Engine dataclasses SHALL contain no field with any of those names. A test SHALL assert this by inspecting the declared field names of all Engine dataclasses and confirming none matches any name in that set.

9. WHEN the Engine computes gap analysis for a skill with an established Capability, THE Engine SHALL produce a `gap` status and a gap size equal to the numeric difference between the target level and the current capability level, where levels are ordered `foundational`=1, `working`=2, `proficient`=3. WHEN the Engine computes gap analysis for a skill with an unestablished Capability, THE Engine SHALL produce `unknown` gap status and SHALL omit the gap size field from the output.

10. WHEN the Engine computes gap analysis for a skill whose target level exceeds the skill's capability ceiling, THE Engine SHALL set the result status to `target_exceeds_ceiling` and SHALL report both the requested target and the ceiling value, rather than silently clamping or omitting the target.

11. THE Engine line coverage SHALL be at or above 95% as enforced by the CI coverage floor for the `engine/` package.

12. FOR ALL valid Engine inputs, where a valid input is defined as an evidence list containing zero or more evidence items each with a non-null skill identifier and a non-null evidence type drawn from `assessed`, `artifact`, `signal`, or `declared`, adding signal or declared evidence items SHALL never change an already-established Capability state. This property SHALL be tested with property-based tests using hypothesis.

13. FOR ALL valid Engine inputs, removing all evidence items for a skill SHALL produce `not_assessed` for that skill. This property SHALL be tested with property-based tests using hypothesis.

14. FOR ALL valid Engine inputs, THE Engine SHALL never produce a NaN, None, or absent value for any required output field, where required fields are: `skill_id`, `level`, `evidence_status`, and `confidence`. This property SHALL be tested with property-based tests using hypothesis.

---

### Requirement 8: Snapshot Report with Explanations and Uncertainty (E8)

**User Story:** As a student, I want to read a clear report of my per-skill capability states, with the evidence and rules behind each conclusion and an honest statement of uncertainty, so that I can trust the output.

#### Acceptance Criteria

1. WHEN `POST /api/v1/snapshots` is called, THE Backend SHALL gather the user's current evidence, attempt results, declarations, signal observations, and direction targets into Engine input dataclasses, compute the `inputs_digest` as a SHA-256 hash of the UTF-8 encoded JSON serialization of those inputs with object keys sorted alphabetically and no insignificant whitespace, and call the Engine to produce skill results, gap analysis, and recommendations.

2. WHEN `POST /api/v1/snapshots` is called and the latest snapshot for that user has the same `inputs_digest`, same content item versions referenced in the inputs, and same engine version as the current inputs, THE Backend SHALL return the existing snapshot with HTTP 200 and not write any new rows.

3. WHEN `POST /api/v1/snapshots` is called and the inputs differ from the latest snapshot, THE Backend SHALL persist the snapshot header, one `snapshot_skill_results` row per skill, `snapshot_evidence_refs` rows, and `recommendations` rows in one atomic transaction, returning HTTP 201. IF any database write within that transaction fails, THEN THE Backend SHALL roll back all writes from that transaction and return an error response indicating the failure.

4. WHEN snapshot tables are written, THE Backend trigger SHALL reject any UPDATE on those rows. The deletion path is the only permitted DELETE (via the `nexgauge.allow_user_delete` session setting).

5. WHEN `GET /api/v1/snapshots/{id}/skills/{skill_key}` is called and the snapshot `id` and `skill_key` both exist in the database, THE Backend SHALL return the rendered explanation text, the `rule_ids` list, and evidence references for that skill in that snapshot. IF the snapshot `id` does not exist or the `skill_key` is not present in that snapshot, THEN THE Backend SHALL return HTTP 404 with an error message indicating which resource was not found.

6. WHEN the report renders a skill, THE Frontend SHALL display: Capability badge (with text label), evidence status (one of: `no_evidence`, `insufficient`, `valid`, `stale`, `conflicting`, or `collection_failed`), confidence level (one of: `high`, `medium`, `low`), target level and gap status ("Not assessed yet" for `unknown` gaps), and ceiling note. THE Frontend SHALL never display a numeric score, percentage, or composite metric.

7. WHEN a skill has `gap_status = 'unknown'`, THE Frontend SHALL display "Not assessed yet" and never display a gap size or treat the skill as deficient.

8. WHEN `GET /api/v1/snapshots/{id}` is called and the snapshot header is rendered, THE Frontend SHALL show the direction, generated date, content item versions, engine version, and a "Limitations" disclosure stating: assessments are unproctored; reference profiles are not derived from hiring data; signals show artifact presence, not authorship quality.

9. WHEN the Engine produces a calibration note for a skill, THE Frontend SHALL render it in neutral language alongside the capability state.

10. WHEN `POST /api/v1/snapshots` is called and the user's profile has no `direction_key` set, THE Backend SHALL return HTTP 409 with error code `direction_required`.

11. FOR ALL snapshots, re-running the Engine on the stored canonical inputs SHALL produce a byte-identical `inputs_digest` and identical skill results. THE Backend SHALL provide a `verify_snapshot.py` script that performs this check for a given snapshot ID.

12. FOR ALL snapshot rows, changing only `cgpa` or `display_name` on the user's profile SHALL leave the `inputs_digest` unchanged. This property SHALL be tested.

---

### Requirement 9: Recommendations and Progress Tracking (E9)

**User Story:** As a student, I want to receive a small, prioritized list of next steps with clear rationale and machine-checkable completion criteria, so that I know exactly what to do and can confirm when I've done it.

#### Acceptance Criteria

1. THE Engine SHALL generate at most 5 active recommendations per snapshot, placing remaining recommendations in a backlog with `active = false`.

2. THE Engine SHALL apply this fixed priority order: (1) `assess_first` for `core` skills with `unknown` gap status; (2) `close_gap` for `core` skills ordered by largest gap size; (3) `resolve_conflict` for conflicting skills; (4) `reverify` for stale skills; (5) `assess_first` and `close_gap` for `supporting` skills; (6) `corroborate` for indicated, unassessed supporting skills. Ties within a priority tier SHALL break by taxonomy order.

3. THE Engine SHALL never generate a recommendation for a skill whose gap status is `met` or `unknown` with a corroborate trigger, beyond the `corroborate` priority (6).

4. THE Engine SHALL never generate a recommendation to improve a skill above its ceiling.

5. WHEN a recommendation is generated, THE Backend SHALL persist it with: target skill, identified problem, supporting evidence references, one-line prioritization reason (from a template referencing the priority rule), suggested action, expected outcome, and a machine-readable completion rule.

6. WHEN recommendation text is authored in templates, THE Validator_CLI SHALL reject any template containing the words "predict", "likely to be hired", "placement", "score", "chance", or any probability framing. Recommendation text SHALL never be worded as an outcome promise.

7. WHEN a user submits `POST /api/v1/recommendations/{id}/progress`, THE Backend SHALL validate the state transition: `started` from open; `marked_done` from started; `dismissed` from open or started; `reopened` from dismissed; `auto_verified` from any state (system only). THE Backend SHALL reject `auto_verified` events submitted by clients.

8. WHEN a snapshot is generated, THE Backend SHALL evaluate every open, started, or marked-done recommendation's completion rule against the new snapshot. WHERE the rule is satisfied by evidence that did not exist at the time the recommendation was generated, THE Backend SHALL write an `auto_verified` progress event.

9. WHEN `marked_done` is recorded, THE Frontend SHALL show the action as self-reported and SHALL NOT change any skill Capability state.

10. WHEN `auto_verified` is recorded, THE Frontend SHALL display it distinctly with text such as "Evidence confirms this."

11. THE `recommendation_progress` table rows SHALL be append-only. THE Backend trigger SHALL reject any UPDATE or DELETE on those rows.

---

### Requirement 10: Historical Comparison (E10)

**User Story:** As a student, I want to compare two snapshots and see which skills genuinely improved based on new evidence, so that I am not misled about progress.

#### Acceptance Criteria

1. WHEN `GET /api/v1/snapshots/compare?from=&to=` is called, THE Backend SHALL verify that both snapshot IDs are owned by the requesting user and that `from` precedes `to` chronologically, returning 404 or 422 otherwise.

2. WHEN the Engine computes a comparison, THE Engine SHALL label a skill `improved` only when: the established level in `to` exceeds the level in `from` (or `from` was unestablished and `to` is established), the strong evidence supporting `to` includes at least one item not present in `from`, the driving attempt (if any) does not have `repeated_items = true`, and all three of `taxonomy_version`, `ruleset_version`, and `bank_version` are equal or related by a `rename` mapping.

3. WHEN any version differs between `from` and `to` without a `rename` mapping, THE Engine SHALL label that skill `not_comparable` with the version difference as the reason. THE Frontend SHALL never display such a skill as improved or regressed.

4. WHEN a skill's established level decreased between snapshots, THE Engine SHALL label it `regressed` and include the reason (e.g., new lower assessment result).

5. WHEN signal evidence changed between snapshots but the established Capability did not change, THE Engine SHALL label it `new_evidence` (listing evidence class counts) and never `improved`.

6. WHEN a skill is present in only one of the two snapshots, THE Engine SHALL label it `not_comparable` with reason "skill present in one snapshot only."

7. WHEN the comparison is displayed, THE Frontend SHALL show recommendations completed between the two snapshot dates, split into `marked_done` (self-reported) and `auto_verified` (evidence-confirmed).

---

### Requirement 11: Data Export, Account Deletion, and Disconnect (E11)

**User Story:** As a student, I want to export all my data or permanently delete my account, so that I maintain full ownership and control over everything stored about me.

#### Acceptance Criteria

1. WHEN a user calls `GET /api/v1/me/export`, THE Backend SHALL return a JSON document containing all user-owned rows grouped by table, excluding assessment item answer keys.

2. THE Backend SHALL enforce a rate limit on `GET /api/v1/me/export`, returning 429 when the limit is exceeded.

3. WHEN a user calls `DELETE /api/v1/me` with body `{"confirm": "DELETE"}`, THE Backend SHALL execute all deletions in one transaction with `SET LOCAL nexgauge.allow_user_delete = 'on'`, call every registered module's `delete_user_data` hook, delete the `users` row (cascading to all child rows), and write one `audit_events` row containing no personal data (no email, no username, no CGPA).

4. IF the `DELETE /api/v1/me` body is missing or `confirm` does not exactly equal `"DELETE"`, THEN THE Backend SHALL return 422.

5. WHEN account deletion completes, THE Backend trigger bypass path SHALL permit the deletion of snapshot, attempt result, and recommendation rows that are otherwise immutable, via the `nexgauge.allow_user_delete` session setting.

6. WHEN a deleted user's ID token is presented to a subsequent request, THE Backend SHALL provision a new, empty user row (get-or-create behavior). The new user SHALL have no access to any data belonging to the deleted user.

7. THE Backend `audit_events` table SHALL reject UPDATE and DELETE on all rows unconditionally, with no bypass mechanism.

8. WHEN a module registers `export_user_data` and `delete_user_data` hooks with the core hook registry, THE Backend privacy module SHALL call those hooks without importing the module's internal models directly.

---

### Requirement 12: Evidence Explorer (E12)

**User Story:** As a student, I want to browse all my evidence items with filter and pagination, so that I can trace exactly what data the system is using for each skill.

#### Acceptance Criteria

1. WHEN a user calls `GET /api/v1/evidence`, THE Backend SHALL return Evidence_Items owned by the requesting user, supporting filters for `skill_key`, `strength_class`, `evaluation_status`, and `include_superseded` (default false).

2. THE Backend SHALL paginate evidence results using keyset pagination on `(created_at, id)`, accepting `cursor` and `limit` (default 20, max 100) parameters, and returning `next_cursor` when further pages exist.

3. WHEN results are paginated with equal `created_at` values across pages, THE Backend SHALL produce stable ordering by including `id` as the secondary sort key.

4. WHEN a user calls `GET /api/v1/evidence/{id}`, THE Backend SHALL return the Evidence_Item with its provenance fields (`origin_id`, `sync_run_id` or attempt/project reference), linked skill keys, and supersession chain (if any), or 404 if the item does not belong to the requesting user.

5. THE Frontend SHALL display each evidence item with a badge indicating its Strength_Class and a one-line description of what that class means on hover or focus.

6. THE Frontend SHALL show `fresh_until` for `assessed` and `evaluated_artifact` items and `stale since` for items past their freshness window.

7. THE Frontend SHALL provide a provenance link from each evidence item to the producing sync run, attempt, or project submission.

---

### Requirement 13: Content System and Versioning

**User Story:** As a system operator, I want all taxonomy, item bank, rubric, ruleset, templates, and explanation content stored as versioned, immutable YAML files so that content can be audited, evolved, and published safely.

#### Acceptance Criteria

1. WHEN `python -m nexgauge.content validate` is run, THE Validator_CLI SHALL parse and validate all content YAML files against their schemas without touching the database, reporting all schema errors with the offending field paths.

2. WHEN `python -m nexgauge.content sync` is run, THE Content_Sync SHALL publish each validated content file as an immutable Content_Version row. WHEN the same version key with the same checksum already exists, THE Content_Sync SHALL treat the operation as a no-op. WHEN the same version key exists with a different checksum, THE Content_Sync SHALL return an error and not overwrite the existing version.

3. THE Backend SHALL never modify a published Content_Version row. THE Backend trigger SHALL reject any UPDATE on content tables.

4. WHEN item bank content is validated, THE Validator_CLI SHALL enforce: each skill-level group has exactly 3 items; at most 1 item in each group has `kind = 'single'`; every skill in the module has items for both levels; every item has a stable `id`, a `stem`, a kind-appropriate `answer_key`, and an `explanation`; no two items have the same stem.

5. WHEN explanation templates are validated, THE Validator_CLI SHALL enforce: every rule ID in R1–R9 and G1–G4 has a corresponding template; template placeholder values come only from an approved whitelist (skill label, level names, dates, counts); no template contains forbidden language (probability framing, hiring predictions, composite scores).

6. WHEN recommendation templates are validated, THE Validator_CLI SHALL enforce: every referenced `skill_key` exists in the current taxonomy; no `close_gap` template targets a level above the skill's ceiling; completion rule fields conform to the allowed structured schema.

7. THE CI pipeline SHALL run `python -m nexgauge.content validate` on every pull request and fail the job if any validation error is reported.

---

### Requirement 14: API Contract, Error Handling, and Observability

**User Story:** As a developer, I want consistent, machine-readable error responses with request IDs and structured logs, so that the system is debuggable and the frontend can display actionable error messages.

#### Acceptance Criteria

1. THE Backend SHALL produce all error responses in RFC 9457 `application/problem+json` format with extension fields `code` (a stable machine-readable string) and `request_id`.

2. WHEN a validation error occurs, THE Backend SHALL include an `errors` array with field paths and messages in the problem+json response body.

3. WHEN an unexpected server error occurs, THE Backend SHALL return HTTP 500 with `code = 'internal_error'` and the `request_id`. THE Backend SHALL never include stack traces, SQL, or internal field names in the error response body.

4. WHEN a request arrives, THE Backend SHALL accept a well-formed `X-Request-ID` header or generate one, attach it to all log entries for that request, and echo it in the `X-Request-ID` response header.

5. THE Backend SHALL produce structured JSON logs containing: timestamp, level, `request_id`, `user_id` (UUID only, never email), route, HTTP status, duration. THE Backend SHALL never log Authorization header values, token strings, email addresses, or GitHub usernames.

6. WHEN any resource endpoint receives an ID that does not belong to the authenticated user, THE Backend SHALL return 404 (not 403), never revealing the existence of another user's resource.

7. THE Backend SHALL enforce CORS allowing only explicitly configured origins (`tauri://localhost`, `http://tauri.localhost`, and a configured development origin). THE Backend SHALL refuse to start in a non-local `APP_ENV` if CORS origins contain `*`.

8. WHEN a rate-limited endpoint returns 429, THE Backend SHALL include a `Retry-After` header with the number of seconds until the limit resets.

9. THE Backend `GET /api/v1/health/ready` endpoint SHALL check database reachability and confirm that the applied migration head equals the current Alembic head, returning HTTP 200 when healthy and HTTP 503 otherwise.

10. WHEN the Frontend makes a request and no response is received within 8 seconds, THE Frontend SHALL display an explicit "waking the server" state showing elapsed time and offering a cancel or retry action, and SHALL NOT show a generic error until the overall timeout is reached.

11. THE Frontend ApiError type SHALL carry `status`, `code`, `message`, `requestId`, and `fieldErrors` fields parsed from the problem+json body. THE Frontend SHALL never retry a request that failed with a 4xx status code.

---

### Requirement 15: Module Boundaries and Security Architecture

**User Story:** As a developer, I want enforced module boundaries and a comprehensive security architecture, so that engine logic cannot be bypassed, answer keys cannot leak, and attack surfaces are minimized.

#### Acceptance Criteria

1. THE Import_Linter SHALL enforce this dependency order: `core` ← `identity` ← `profiles` ← `taxonomy` ← `evidence` ← {`integrations`, `assessments`, `projects`} ← `snapshots` ← {`recommendations`, `progress`}. THE Engine module SHALL import only the Python standard library and its own submodules.

2. THE Backend CI job SHALL run `lint-imports` and fail if any contract is violated.

3. WHEN assessment attempt responses are serialized while `status = 'in_progress'`, THE Backend serializer SHALL structurally exclude `answer_key` and `explanation` fields from all items. A test SHALL recursively traverse the serialized JSON and assert that neither `answer_key` nor `explanation` appears as a key at any depth.

4. THE Backend SHALL validate all outbound GitHub API calls against a fixed base URL (`api.github.com`). THE Backend SHALL never issue HTTP requests to user-supplied URLs.

5. THE Backend SHALL enforce a request body size cap that applies to both fixed-length and chunked request bodies.

6. THE Frontend source code SHALL contain no use of `localStorage`, `sessionStorage`, `IndexedDB`, or `document.cookie` for storing tokens. A CI check SHALL grep the source and fail if any such reference is found outside of test files.

7. THE Backend Dockerfile and deploy configuration SHALL run the application as a non-root OS user and SHALL not embed any `.env` file or secret value in the image.

8. THE Backend SHALL run `pip-audit` and `npm audit` as part of the CI security job, failing the job on high-severity advisories.

9. WHEN CORS is misconfigured (wildcard origin in a non-local environment), THE Backend SHALL refuse to start and SHALL log the specific misconfiguration without revealing secret values.

10. FOR ALL parser and serializer code paths, a round-trip property SHALL be tested: parsing a canonical representation and re-serializing it SHALL produce an equivalent representation. This applies to: JWT claim parsing, content YAML loading, OpenAPI schema export, and Engine inputs/outputs canonical serialization.

---

### Requirement 16: Infrastructure and ₹0/month Deployment

**User Story:** As a developer, I want the system to run on free-tier hosting with a local Docker Compose fallback, so that the total infrastructure cost is ₹0/month.

#### Acceptance Criteria

1. THE Backend `deploy/docker-compose.yml` SHALL define a `db` service (PostgreSQL 16 with a healthcheck) and an `api` service, bringing up a fully functional local backend from a clean clone with a single `docker compose up` command.

2. WHEN the Docker Compose environment starts, THE Backend SHALL run Alembic migrations to head and validate that the applied schema matches the ORM models before serving requests.

3. THE Backend SHALL provide a separate release entrypoint (`release.sh`) that runs `alembic upgrade head` and `python -m nexgauge.content sync` as a pre-deploy step. THE Backend SHALL refuse to serve requests in a production `APP_ENV` when the migration head is behind.

4. THE Backend Dockerfile SHALL use a multi-stage build, install only production dependencies in the final image, run as a non-root user, include no development tools or test files, and produce a deterministic build from a lockfile.

5. THE Backend production settings SHALL require `AUTH_ISSUER`, `AUTH_AUDIENCE`, `AUTH_JWKS_URL`, `DATABASE_URL`, and explicit CORS origins to be set. THE Backend SHALL fail at startup with a descriptive error (containing no secret values) if any required setting is absent.

6. THE System SHALL not use, depend on, or reference AWS services, Cloud Run, any service requiring a payment card, any paid monitoring tier, or any infrastructure that could incur charges without an explicit ₹0 verification step.

7. WHEN free-tier hosting terms are verified in `docs/ops/free-tier-verification.md`, THE document SHALL record for each service: the official pricing page URL, the date it was read, the paraphrased limits, whether a card is required, auto-upgrade risk, cold-start behavior, and storage quotas.

---

### Requirement 17: Frontend Type Safety and API Client

**User Story:** As a frontend developer, I want TypeScript types generated directly from the backend OpenAPI schema, so that the frontend never duplicates API contracts and type errors surface at build time.

#### Acceptance Criteria

1. THE Backend SHALL provide a script `backend/scripts/export_openapi.py` that writes `backend/openapi.json` with deterministic field ordering.

2. THE Frontend SHALL generate `desktop/src/api/schema.d.ts` from `backend/openapi.json` using `openapi-typescript`, via the script `npm run gen:api`.

3. WHEN `npm run gen:api` is run twice on the same schema, it SHALL produce byte-identical output (idempotence). THE CI pipeline SHALL run `export_openapi.py` and `gen:api` and fail if `git diff` shows any change.

4. THE Backend SHALL never be shipped with hand-written TypeScript type definitions duplicating the OpenAPI schema.

5. WHEN the Frontend API client makes a request, THE client SHALL apply a configurable request timeout using `AbortController` and SHALL emit a "slow request" signal (without failing) after 8 seconds to trigger the cold-start UI state.

6. THE Frontend `tsconfig.json` SHALL enable `strict` and `noUncheckedIndexedAccess`. THE CI pipeline SHALL run `tsc --noEmit` and fail on any type error.
