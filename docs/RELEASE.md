# Release

Production requires an HTTPS API, explicit CORS origins, PostgreSQL, and complete Google OIDC issuer, audience, and JWKS configuration. Keep the existing Tauri bundle identifier for installation and storage continuity. The tagged release workflow builds an NSIS installer, optionally signs it, generates checksums, and prepares a draft release.

Open gates include live Google desktop login with owner OAuth configuration, approval of the production question bank, durable zero-cost hosting, and clean-machine installer verification. Public distribution also requires a decision on installer signing.

- [Installer guide](ops/release/install-guide.md)
- [Signing workflow](ops/release/signing-and-release.md)
- [Clean-machine matrix](ops/release/clean-machine-matrix.md)
- [Content review](ops/content.md)
