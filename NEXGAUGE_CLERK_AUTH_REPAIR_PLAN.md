# NexGauge Clerk Authentication Repair Plan

**Purpose:** Repair the real Clerk sign-in-to-API path, preserve security, and run the same checks that CI runs. This is an implementation plan for Claude Code, not permission to guess at token claims or weaken authentication.

**Repository:** `D:\Abhiix0\HEHEHE\PIS`  
**Desktop app:** `apps/desktop`  
**Identity provider:** the existing Clerk application selected by the user; do not create or switch applications.

## Current state and evidence

The latest source snapshot inspected during the audit showed the following. Confirm each item against the live working tree before changing it, because the working tree may be newer than the ZIP.

- Clerk authorization-server metadata is fetched from `/.well-known/oauth-authorization-server` at `https://content-chicken-7455.clerk.accounts.dev`.
- The desktop uses authorization code + PKCE S256, a system browser, a dynamic loopback callback, and native storage for the refresh token.
- After token exchange, development builds log `[auth-diagnostic] access token claims` with selected claims and without logging the token itself.
- `apps/desktop/src/api/client.ts` refreshes after a 401 for idempotent methods. If the replay also returns 401, it calls `onSessionLost()`.
- `apps/desktop/src/auth/session.tsx` implements `onSessionLost()` by clearing the in-memory access token and stored refresh token, then displaying `Your session expired. Please sign in again.`
- In the reviewed version, non-`invalid_grant` OAuth errors may be classified as `other`, and `refresh()` treats non-network `AuthError`s as a failed session. This can mistake configuration or provider errors for session expiry.
- `app/auth.py` requires `AUTH_ISSUER`, `AUTH_AUDIENCE`, and `AUTH_JWKS_URL`, verifies RS256 via JWKS, checks issuer/audience/required claims, provisions users by verified `sub`, checks account status and server-side revocation, and checks operator roles.
- `docker-compose.yml` obtains backend auth/CORS settings from the root `.env`; changing `.env` does not update an already-running container until it is recreated.
- `/health` and `/health/ready` previously responded successfully, but a successful health request does not prove the protected `/api/v1/me` request can authenticate.
- The initial browser-console error showed a CORS block for `http://localhost:1420` calling `http://localhost:8000/health`. The user then adjusted local CORS configuration, but the effective running-container values and successful CORS headers still need direct verification.
- The Tauri base config in the inspected snapshot included `http://localhost:8000` and stale Keycloak `http://localhost:8080`, but did not include the Clerk origin. The generated `scripts/csp.mjs` config can include the configured API/issuer origins, but the normal packaged build path must also be verified.
- A previous backend test run passed `352` tests with no failures/skips after test database isolation was fixed. Re-run current CI-equivalent checks after changes.

## Non-negotiable rules

1. Inspect `git status` first. Preserve every existing user modification, including uncommitted source changes and local environment configuration. Never reset, clean, checkout over, or revert user changes.
2. Do not commit or push. Do not change branches.
3. Do not create a new Clerk application or switch to a different Clerk instance.
4. Do not `cat`, `Get-Content`, print, dump, or otherwise expose `.env`, `.env.local`, private keys, secrets, tokens, authorization codes, refresh tokens, or PKCE verifiers. Never print all process environment variables. Only inspect allowlisted non-secret configuration keys by name.
5. Do not add secrets to `VITE_*` variables. Clerk issuer and OAuth client ID are public configuration; Clerk secret keys are never allowed in the desktop client.
6. Never weaken JWT signature verification, issuer validation, expiration/issued-at/subject checks, audience or equivalent client binding, account status, user isolation, revocation, or operator access checks to make a test pass.
7. Do not treat an unverified client-side JWT decode as authentication. The `[auth-diagnostic]` output is diagnostic evidence only. The backend must verify signature and claims before trusting them.
8. Do not invent an access-token claim contract. In particular, do not remove `aud` validation or replace it with `azp`/`client_id` unless the actual Clerk **access token** and current official documentation establish the safe binding to require.
9. Do not log bearer tokens, raw JWTs, refresh tokens, authorization codes, PKCE verifiers, full OAuth response bodies, or raw JWT/JWKS exception messages. Use request ID plus exception class/code only.
10. Do not insert demo users/students, enable demo seeding, wipe/reset/recreate the PostgreSQL volume, weaken foreign keys, or train/activate a legacy ML model just to get the application running.
11. Do not weaken/delete existing tests, relax CI gates, or fabricate success. If a real provider-dependent step cannot be verified without the user's interactive sign-in, complete all safe work and identify that precise remaining manual gate.
12. Use official Clerk documentation for provider-specific contracts. Distinguish confirmed source facts, verified runtime observations, and unconfirmed hypotheses.

## Required execution order

Work through every phase in order. Do not stop after writing a plan: implement all safe and evidence-supported fixes, run tests, and report results. If an external/provider-dependent fact cannot be established, do not guess; keep that as a clearly identified gate while finishing all other phases.

### Phase 0: Baseline and source audit

1. Record `git status --short` and the current branch. Do not print `.env` contents.
2. Inspect the live working tree, not just this document or a ZIP. Review at minimum:
   - `apps/desktop/src/auth/oidc.ts`
   - `apps/desktop/src/auth/session.tsx`
   - `apps/desktop/src/auth/native.ts`
   - `apps/desktop/src/api/client.ts`
   - the UI component that renders the session-expired notice
   - Tauri Rust callback/keyring commands
   - `apps/desktop/scripts/csp.mjs`, `apps/desktop/src-tauri/tauri.conf.json`, any generated CSP override, and desktop workflow
   - `app/auth.py`, `app/logger.py`, `app/main.py`, `config.py`, auth-related tests
   - `docker-compose.yml`, `.env.example`, `apps/desktop/.env.example`, Makefile and all relevant GitHub workflows
3. Identify the exact call stack that renders `Your session expired. Please sign in again.` and determine whether the message happens during startup restore or after a protected API request. Do not assume which path occurred if runtime evidence is absent.
4. Identify the precise CI commands and runtime/tool versions used by `.github/workflows/backend.yml` and `.github/workflows/desktop.yml`. Also inspect release workflow/build configuration if CSP/build configuration changes affect it.
5. Before code changes, summarize findings internally and proceed with the minimal changes in the phases below.

### Phase 1: Verify live, non-secret runtime configuration

Use targeted checks. It is permitted to print only these non-secret values from the running API container: `AUTH_ISSUER`, `AUTH_AUDIENCE`, `AUTH_JWKS_URL`, `AUTH_ROLE_CLAIM`, `CORS_ALLOWED_ORIGINS`, and `APP_ENV`. Never print the rest of the environment.

For example, use a short Python command inside the container that iterates this explicit allowlist and prints only those keys. Do not use a blanket `printenv` or dump `docker compose config`, because those outputs can contain credentials.

Verify:

- The running API sees the intended issuer exactly: `https://content-chicken-7455.clerk.accounts.dev`.
- `AUTH_JWKS_URL` is the documented metadata JWKS URL: `https://content-chicken-7455.clerk.accounts.dev/.well-known/jwks.json`.
- `AUTH_AUDIENCE` is not guessed. Determine it only after reviewing the real access-token claims and provider contract.
- `CORS_ALLOWED_ORIGINS` includes the actual development origin `http://localhost:1420`, plus only the additional explicitly needed Tauri origins. Do not use `*`.
- The values currently running in the container match the intended local configuration. If `.env` was changed, verify whether the API container was recreated after that change.

Verify both simple request and preflight behavior with the exact origin:

- `GET http://localhost:8000/health` with `Origin: http://localhost:1420` must return the expected `Access-Control-Allow-Origin` header.
- An `OPTIONS` preflight for `GET /api/v1/me` with `Access-Control-Request-Headers: authorization` must return the expected allow-origin and authorization-header/method allowances.

Use `curl.exe` or a PowerShell equivalent and print only status and relevant CORS headers. Distinguish CORS from HTTP authentication failures. A successful status shown in DevTools alongside a missing CORS header still means the WebView cannot read the response.

If the source configuration is correct but the running container is stale, use the narrowest safe Compose operation to recreate only the API container. Preserve the database container and volume. Do not display `.env` while diagnosing it.

### Phase 2: Fix desktop session/error semantics

Implement focused changes to `client.ts` and `session.tsx` (and tests) so the user is not falsely told their Clerk session expired when the API rejects a token or the provider has a configuration/network issue.

Required behavior:

1. Only an explicit OAuth `invalid_grant` response should be treated as definitive evidence that a refresh token/session is invalid. A missing refresh token is also a signed-out state.
2. Network errors, timeouts, 429/rate limiting, 5xx responses, and OAuth client/configuration errors such as `invalid_client` must not automatically delete a stored refresh token. Preserve the token and show a diagnostic, non-secret user message appropriate to network/provider/configuration failure.
3. Make OAuth error classification explicit and unit tested. Do not expose raw OAuth response bodies to the UI. Keep useful provider error identifiers internally only where safe.
4. If an API request returns 401 and token refresh fails with explicit `invalid_grant`, clear the invalid stored token and sign the user out.
5. If refresh succeeds but the replayed protected API request still returns 401, do **not** automatically clear the stored refresh token or claim the Clerk session expired. Surface a distinct API authentication/configuration error, and keep the token available for diagnosis/retry. Avoid an infinite retry loop.
6. For non-idempotent methods, never replay a request automatically. A 401 on a non-idempotent request must not by itself clear the user's refresh token; attempt/handle refresh separately if necessary, but do not repeat a possibly executed mutation.
7. Keep single-flight refresh behavior so simultaneous 401s do not rotate the same refresh token in parallel.
8. Continue to store access tokens only in memory and refresh tokens only through the current native secure-storage path. Do not introduce localStorage/sessionStorage persistence.
9. Preserve current sign-in cancellation, state validation, PKCE, secure storage, and logout behavior. Revoke the provider refresh token only according to Clerk's documented revocation contract, and keep the server-side logout/revocation behavior intact.
10. If session restoration fails because the provider cannot be reached or configuration is rejected, do not delete a potentially valid refresh token. Distinguish definitive `invalid_grant` from all other failures.
11. Add tests for: API 401 -> refresh success -> retry 401; explicit `invalid_grant`; refresh network failure; 429; 5xx; `invalid_client`; startup restore with non-invalid_grant failure; and non-idempotent request safety. Assert that stored tokens are only cleared on definitive invalidation or explicit sign-out.

Do not change server authentication rules to make this UI fix pass.

### Phase 3: Make backend rejection diagnosable without weakening security

1. Keep the external HTTP response generic; do not reveal verification internals to an unauthenticated client.
2. Add safe structured logging for auth rejection using the existing logging/request-ID conventions. Log the request ID and exception class/category only. Do not log exception messages if they could contain token/provider data, and never log credentials or claims beyond what is essential and approved.
3. Distinguish a missing/incomplete backend auth configuration from a bad user token. A missing required auth configuration must not be misreported as a user whose session expired. Use a safe server-error/configuration response (normally 503) and an internal safe log, while preserving generic 401 for invalid credentials. Check existing API error-envelope conventions and tests before choosing the exact status/code.
4. Keep RS256 verification using the configured, trusted JWKS URL; exact issuer validation; required `exp`, `iat`, and `sub`; account active-state checks; `sessions_valid_after`; and database user isolation.
5. Type-check the operator-role claim. A string must not be treated as a list (for example, substring membership must never grant `pis_operator`). Only a correctly typed trusted role claim should grant the existing role; do not grant roles by email or client-side data.
6. Add tests for missing auth config, wrong signature, wrong issuer, wrong audience or missing binding, expired token, missing required claims, JWKS lookup failure, inactive account, revoked session, and malformed/string role claims. Avoid asserting secrets or full tokens in logs.

### Phase 4: Resolve the Clerk access-token contract from evidence

Do not modify audience semantics based on an ID token or metadata's generic `claims_supported` list alone. The backend receives the **access token**.

1. Inspect the existing local-only `[auth-diagnostic] access token claims` implementation and tests. Keep it development-only, payload-only, clearly marked unverified, and never log or store the token itself.
2. If a real diagnostic captured from the configured Clerk OAuth app is already available in the working context, use only the selected claim names/values. Otherwise prepare the code and exact manual instruction needed to collect it after launching the app; do not fabricate a real token or pretend the contract is proven.
3. Check Clerk's current official docs for the actual OAuth **access-token** format and claims. Confirm the OAuth application's access-token format is JWT, not opaque.
4. If the real access token has `aud`, configure the backend to require the verified expected value and test acceptance/rejection.
5. If the real access token lacks `aud`, do not disable audience validation. Only use an alternative binding if both the actual token and authoritative provider contract demonstrate an appropriate claim that is securely bound to the registered public OAuth client. Require that claim to match the configured known client ID; validate the signed token first and never trust decoded-but-unverified client-side data.
6. If no safe audience/client-binding contract can be demonstrated, stop short of weakening backend verification and report that precise provider integration blocker. Finish all unrelated fixes and CI checks anyway.
7. Ensure first-login user provisioning uses only the verified `sub`; email remains optional and must never be used to merge identities.
8. Do not implement operator access based on email. If the existing `pis_roles` token claim is unavailable with Clerk, keep ordinary users non-operators and document the separate server-side operator allowlist design as a future/explicitly approved change. Do not introduce an unreviewed migration or authorization model change in this task.

### Phase 5: Fix CSP for development and packaged builds

The inspected base `tauri.conf.json` had a stale Keycloak origin and omitted the current Clerk origin. The generated `scripts/csp.mjs` output was used for the local dev command, but the desktop CI workflow invoked `npx tauri build` without that override.

1. Ensure both development and packaged-build paths have a valid restrictive `connect-src` for the configured API origin and Clerk issuer/token/discovery origin.
2. Remove stale Keycloak `http://localhost:8080` references where they are no longer needed.
3. Do not broaden CSP to arbitrary `https:` or `*`. Preserve `script-src`, `object-src`, `frame-ancestors`, and other restrictive directives.
4. Make the generated CSP configuration path part of the real local and CI/package build commands, or use an equally safe config design. Do not leave the production bundle on a config that blocks Clerk.
5. Public issuer/client configuration is not secret. If CI needs values to compile/build, use safe non-secret workflow variables or a documented build configuration. Never add Clerk secret keys.
6. Add/update tests for CSP origin validation, Clerk/API `connect-src`, missing/invalid URLs, and absence of the obsolete Keycloak origin in the active config.
7. Keep Vite's `.env.local` loading behavior and standalone Node script behavior clear: `node scripts/csp.mjs` reads `process.env` and does not automatically load `.env.local`. Ensure developer instructions or a safe helper loads/validates the same public config for CSP generation without dumping `.env`.

### Phase 6: CORS, configuration and observable readiness

1. Re-verify the running container's allowlisted CORS/auth config after changes; never dump all environment variables.
2. Keep API reachability (`/health`) distinguishable from dependency/application readiness and auth configuration. Do not claim `API offline` for a 401; do not claim auth ready solely because `/health` returns 200.
3. If auth config is missing, expose this as a safe readiness/configuration failure or clear diagnostic, without exposing env values to unauthenticated clients. Preserve the requirement that a fresh empty database can start and that no ML model is needed merely for API startup.
4. Do not seed demo data. Keep `SEED_DEMO_DATA=false` for the user's local real-data environment and never alter the existing database/volume.
5. Update safe examples/documentation only where needed. Do not output actual `.env` contents.

### Phase 7: Full tests and CI-equivalent gates

Run the commands that match the repository's current workflows, not just targeted tests. Use the correct working directory for desktop commands.

**Backend workflow (`.github/workflows/backend.yml`):**

- Install/use the workflow's Python 3.11 dependency set.
- `ruff check .`
- `ruff format --check .`
- `mypy`
- `pytest --cov=app --cov=services --cov=ml --cov=ingest --cov-report=term-missing`
- `docker build -t pis-api:ci .`

Use an isolated disposable test database exactly as the updated fixtures require. Do not point `TEST_ADMIN_DATABASE_URL` at a database/host that is not safe to create and drop `pis_test_<hex>` databases on. Preserve the real `pis_db` and its volume.

**Desktop workflow (`.github/workflows/desktop.yml`):** from `apps/desktop`:

- `npm ci`
- `npm run typecheck`
- `npm run lint`
- `npm run format`
- `npm test`
- `npm run build`
- Configure the required public CSP/build variables safely and run the same Tauri production build command used by the workflow.

Also run CSP tests and relevant Rust checks where present. Review release-workflow changes if build commands/configuration were altered.

Do not loosen coverage floors, skip suites, or change workflow conditions merely to make CI appear green. When an environment-specific command cannot be executed locally, state the limitation precisely and keep the workflow itself valid.

### Phase 8: Final real-user verification and report

After the code and local checks pass, provide a concise runbook to verify:

1. Running API container receives the intended issuer/JWKS and correct CORS origin.
2. `GET /health` and `/health/ready` work with appropriate CORS headers.
3. The user completes real Clerk sign-in through the system browser and loopback callback.
4. The desktop logs only selected development claim diagnostics, no token.
5. `GET /api/v1/me` returns 200 for the authenticated user after backend verification is configured correctly.
6. Closing and reopening restores the session with the stored refresh token.
7. A transient network/provider error does not wipe the refresh token.
8. `invalid_grant` signs the user out; an API verification mismatch does not falsely destroy the Clerk session.
9. Sign-out revokes according to the verified provider contract and server-side session revocation rejects old tokens.
10. Ordinary users remain denied from all operator routes.

Final response must report:

- Exact files changed and rationale.
- Confirmed runtime configuration values from the safe allowlist only (never `.env` contents or secrets).
- Every command actually run and its exit result.
- Backend test count, failures/skips, coverage if available; desktop test count; lint/type/build results.
- Whether the real Clerk-to-FastAPI request was actually verified, or what specific user-interactive evidence is still needed.
- Any remaining issue and the smallest next action.

Do not claim the remote GitHub Actions run is green unless it was observed. Do not push or commit. Leave the working tree ready for the user to review.
