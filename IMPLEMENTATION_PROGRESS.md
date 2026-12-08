# NexGauge implementation status

The FastAPI backend and Tauri desktop implement Google OIDC integration, profiles, evidence, structured assessment, deterministic snapshots, recommendations, progress, and privacy workflows. Production question content remains gated pending owner review. See [release gates](docs/RELEASE.md) for external verification and distribution requirements.

F01 baseline on `main` was `0d57a0e` with 407 tracked files and 998,245 tracked source bytes. Source bytes count Python, TypeScript, TSX, Rust, CSS, SQL, JavaScript and shell files. The existing untracked assets and owner document were preserved. Before cleanup, the largest tracked directories were docs (1,392,042 bytes), apps (578,030), backend (410,937), .kiro (322,433), and root tests (128,306). The initial working tree had no tracked edits. The baseline frontend suite passed 112 tests. The initial backend attempt passed 70 tests and hit 31 database setup errors because the old default test endpoint was unavailable.

F01 backend verification passed 108 tests against an isolated PostgreSQL 18.4 database, with all nine migrations applied and no schema drift. Health, readiness and CORS preflights passed against the local API. Compose configuration and image build passed. The isolated Compose stack reached healthy status on PostgreSQL 16, returned healthy and ready responses, and passed the in-container schema drift check. Only one reference image was present in the supplied assets directory.

Desktop verification passed 112 tests, the browser preview, the native callback test, and the Windows NSIS build. The JavaScript production audit found no remaining advisories after the React Router patch. The development audit still flags cross-spawn, undici, and the ESLint/minimatch dependency chains. The Python audit flagged the local pip 25.0.1 installer; use pip 26.2 or newer.

The active dependency manifests are [backend pyproject](backend/pyproject.toml), [desktop package.json](apps/desktop/package.json), and [native Cargo.toml](apps/desktop/src-tauri/Cargo.toml). The supported runtime entry points are the FastAPI app, the React entry in `apps/desktop/src/main.tsx`, and the native Tauri entry in `apps/desktop/src-tauri/src/main.rs`.

RustSec reported four vulnerabilities and nine warnings. The patched minimums are cookie 0.18.3, serde_json 1.0.157, and url 2.5.9. RustSec also flagged rustix below 1.1.6, the older glib dependency, unmaintained crates, and two yanked versions. These lockfile findings and the missing six reference images remain open.
