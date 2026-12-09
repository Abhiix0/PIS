# NexGauge implementation status

The FastAPI backend and Tauri desktop implement Google OIDC integration, profiles, evidence, structured assessment, deterministic snapshots, recommendations, progress, and privacy workflows. Production question content remains gated pending owner review. See [release gates](docs/RELEASE.md) for external verification and distribution requirements.

F01 baseline on `main` was `0d57a0e` with 407 tracked files and 998,245 tracked source bytes. Source bytes count Python, TypeScript, TSX, Rust, CSS, SQL, JavaScript and shell files. The existing untracked assets and owner document were preserved. Before cleanup, the largest tracked directories were docs (1,392,042 bytes), apps (578,030), backend (410,937), .kiro (322,433), and root tests (128,306). The initial working tree had no tracked edits. The baseline frontend suite passed 112 tests. The initial backend attempt passed 70 tests and hit 31 database setup errors because the old default test endpoint was unavailable.

F01 backend verification passed 108 tests against an isolated PostgreSQL 18.4 database, with all nine migrations applied and no schema drift. Health, readiness and CORS preflights passed against the local API. Compose configuration and image build passed. The isolated Compose stack reached healthy status on PostgreSQL 16, returned healthy and ready responses, and passed the in-container schema drift check. Only one reference image was present in the supplied assets directory.

Desktop verification passed 112 tests, the browser preview, the native callback test, and the Windows NSIS build. The JavaScript production audit found no remaining advisories after the React Router patch. The development audit still flags cross-spawn, undici, and the ESLint/minimatch dependency chains. The Python audit flagged the local pip 25.0.1 installer; use pip 26.2 or newer.

The active dependency manifests are [backend pyproject](backend/pyproject.toml), [desktop package.json](apps/desktop/package.json), and [native Cargo.toml](apps/desktop/src-tauri/Cargo.toml). The supported runtime entry points are the FastAPI app, the React entry in `apps/desktop/src/main.tsx`, and the native Tauri entry in `apps/desktop/src-tauri/src/main.rs`.

RustSec reported four vulnerabilities and nine warnings. The patched minimums are cookie 0.18.3, serde_json 1.0.157, and url 2.5.9. RustSec also flagged rustix below 1.1.6, the older glib dependency, unmaintained crates, and two yanked versions. These lockfile findings and the missing six reference images remain open.

## F02 runtime and authentication

The Windows [development guide](docs/DEVELOPMENT.md) now separates browser preview and Google-authenticated native development. Compose reads an explicit dotenv file, requires a local PostgreSQL password, and binds the API and database ports to loopback. The desktop CSP generator follows Vite's mode and environment precedence. On this workstation an older Compose project still owns ports 8000 and 5436 with wildcard bindings. Its containers and database were preserved; isolated F02 verification used 18089 and 15436.

The native callback accepts only the pending state and a bounded request line. Interactive Google authorization asks for consent to obtain a refresh token. Logout and cancellation supersede late refreshes and callbacks. The backend continues to verify signed Google ID tokens and enforce issuer, audience, expiry, revocation, and ownership. Live Google sign-in remains unverified because the existing local configuration does not resolve to a matching Google Desktop client and issuer. Follow the [owner setup](docs/security/nexgauge-oidc.md).

| Audit | Before | After |
| --- | --- | --- |
| npm | 11 development findings, 0 production | 0 in both. ESLint now resolves cross-spawn 7.1.2 and minimatch 11.0.11; typescript-eslint shares the patched minimatch, and jsdom resolves undici 7.30.5. These paths run in lint or test tooling. |
| RustSec | 4 vulnerabilities and 9 warnings | 0 vulnerabilities and 6 warnings. Patched cookie 0.18.3 through Tauri/Wry, serde_json 1.0.157 through Tauri runtime and build tooling, url 2.5.9 through Tauri/reqwest, and rustix 1.1.6. Replaced yanked async-executor and pin-project-lite versions. |
| Python | pip 25.0.1 had known advisories | Local pip 26.3; no known advisories among audited installed packages. The private editable NexGauge package has no PyPI advisory record. |

RustSec's six remaining warnings cover unmaintained transitive crates chrono, proc-macro-error, zbus_names, zvariant, and zvariant_derive, plus unsound glib 0.18.5 in the Linux GTK dependency tree. The Windows NSIS target does not use GTK or D-Bus. Review GTK and D-Bus separately before distributing Linux builds; the current GTK dependency family does not admit glib 0.20.

Verification passed 110 backend tests, 113 frontend tests, Rust callback tests, browser smoke, production mock-isolation, backend and desktop static checks, and health, readiness, authorization preflights, and schema drift on isolated services. PostgreSQL fixtures exercised authentication, provisioning, ownership, and revocation using signed test tokens.

The Windows NSIS build completed. The packaged app launched in WebView2 at `http://tauri.localhost`, reached the isolated API (health 200, anonymous protected request 401), and displayed the expected Google configuration error. Production CORS accepted the explicit Tauri origin and rejected the development and unauthorized origins.

## F03 product functionality

- **F03A:** Unified profile validation and career direction lookup. PostgreSQL tests verify onboarding, profile edits, and ownership. Taxonomy tests verify all 12 skill keys and both career mappings.
- **F03B:** GitHub account changes invalidate pending runs and mark prior observations unavailable. Failed syncs retain evidence. GitHub reads are bounded and reject redirects. The live public collector smoke returned six records for octocat.
- **F03C:** Reviewed all 72 draft items and corrected 11. Draft version 1.1 remains pending owner approval. Discovery and attempt creation use the same bank coverage checks. See the [content approval procedure](docs/ops/content.md).
- **F03D:** Freshness transitions invalidate snapshot reuse while preserving prior results. Findings explain assessment and artifact limitations. Template 1.1 adds a transaction rollback exercise. Engine behavior is versioned as 1.0.1.
- **F03E:** Historical comparisons distinguish changed evidence from changes in assessment context. The signed-token PostgreSQL journey includes fixture assessment submission, action completion, reassessment, reload, export, deletion, and account isolation. Full backend verification passed 116 tests, fresh migrations, schema drift, Ruff, mypy, and import contracts.

Final desktop verification passed 113 Vitest tests, one Rust test, Playwright preview, production mock isolation, and the NSIS build. The packaged WebView reached the isolated API and received a 401 on an anonymous protected request. Docker startup, readiness, CORS, and schema drift passed. npm and Python audits reported no known vulnerabilities. RustSec reported six existing warnings and no vulnerabilities. Redacted Git scans found no leaks.

External gates remain live Google login, production assessment approval, durable hosting, signing, and clean-machine release verification.

## F04 Developer Observatory

- F04A through F04D introduced the graphite design system and horizontal shell, illustrated sign-in and onboarding, a contour-based Overview, a sync notebook and project dossiers, and separate Findings, Assessments, Development Plan and History views. Profile and Settings use the same visual system.
- F04E reviewed populated, empty, loading and failure captures at the standard desktop sizes and 800x560 minimum where applicable. The review artifacts are under the ignored `.artifacts/f04-review/` directory. Empty editor remnants and bytecode-only legacy directories were removed. The approved reference and existing database were preserved.
- Desktop verification passed 113 frontend and one Rust test, ESLint, Prettier, TypeScript, a production Vite build and the browser visual smoke. Backend verification passed 116 tests against disposable PostgreSQL, migration drift, Ruff, mypy and all three import contracts.
- The fresh NSIS installer built, and its production executable opened the sign-in screen in an isolated native WebView2 profile. The production bundle passed mock-isolation checks.
- External release gates remain live Google login, production assessment approval, durable hosting, signing and clean-machine release verification.

## Observatory visual fidelity

The desktop now follows the approved board's compact horizontal shell, editorial typography, technical illustrations and screen-specific compositions. Activity reads the existing GitHub evidence endpoint for repository languages. Profile renders individually declared skills. The constellation and snapshot history use categorical and historical API output. See `.artifacts/observatory-final/` for the local reference crops and visual review.

The final desktop pass keeps the navigation visible, condenses the Observatory and collection log, and moves skill editing into Profile. Project and recommendation summaries and the four Profile context requests now expose independent loading and retry states. The rendered comparisons and responsive captures are under `.artifacts/ui-final/`.
