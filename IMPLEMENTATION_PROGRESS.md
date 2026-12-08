# NexGauge implementation status

The FastAPI backend and Tauri desktop implement Google OIDC integration, profiles, evidence, structured assessment, deterministic snapshots, recommendations, progress, and privacy workflows. Production question content remains gated pending owner review. See [release gates](docs/RELEASE.md) for external verification and distribution requirements.

F01 baseline on `main` was `0d57a0e` with 407 tracked files and 998,245 tracked source bytes. Source bytes count Python, TypeScript, TSX, Rust, CSS, SQL, JavaScript and shell files. The existing untracked assets and owner document were preserved.

F01 backend verification passed 108 tests against an isolated PostgreSQL 18.4 database, with all nine migrations applied and no schema drift. Health, readiness and CORS preflights passed against the local API. Compose configuration validated. Docker image and container checks require a running Docker engine. Only one reference image was present in the supplied assets directory.

Desktop verification passed 112 tests, the browser preview, the native callback test, and the Windows NSIS build. The JavaScript production audit found no remaining advisories after the React Router patch. The development audit still flags cross-spawn, undici, and the ESLint/minimatch dependency chains. The Python audit flagged the local pip 25.0.1 installer; use pip 26.2 or newer.
