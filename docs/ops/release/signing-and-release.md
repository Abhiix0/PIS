# Packaging and release gate

**Current status: no release has been created.** The local NSIS installer was built with development defaults and has not passed the installed-app or clean-machine checks. Never push a tag or publish an artifact as part of local verification.

## Release workflow

`.github/workflows/release.yml` runs only for a `v*` tag, checks that the tag and desktop package versions match, requires an HTTPS API URL, the canonical Google issuer and a public desktop client ID, builds the Windows NSIS installer, optionally signs it, generates a SHA-256 checksum and metadata, then creates a **draft** GitHub release. It does not publish the draft automatically.

Configure these repository **variables** before an authorized release:

- `NEXGAUGE_API_BASE_URL`: production HTTPS API origin.
- `NEXGAUGE_AUTH_ISSUER`: `https://accounts.google.com`.
- `NEXGAUGE_AUTH_CLIENT_ID`: the public Google Desktop OAuth client ID.

The client ID is public configuration, not a secret. Never put a client secret in the desktop bundle or any `VITE_*` variable. The API must separately use the matching audience and Google JWKS settings as documented in `docs/security/nexgauge-oidc.md`.

The workflow's optional Windows signing secrets are `PIS_SIGN_PFX_B64` and `PIS_SIGN_PFX_PASSWORD`. Without a configured certificate, the installer is unsigned and Windows SmartScreen may warn. No code-signing certificate is currently verified.

## Verification required before tagging

- Complete live Google first-login, refresh, restart, logout and two-account isolation tests in the installed desktop app.
- Approve and enable the production question bank.
- Verify the API and PostgreSQL deployment, migrations, readiness, persistence and backup/restore under the zero-cost constraint.
- Run the clean-machine matrix in `clean-machine-matrix.md`, inspect the installer and confirm that no local endpoint or fixture data is bundled.
- Run backend and desktop checks, migration verification and secret scanning on the exact release commit.

Local install artifacts and checksums belong outside source Git. Do not deploy, create external resources, tag or publish without owner authorization.

## Zero-cost hosting review (2026-12-05)

No provider was selected or provisioned. Render documents that free web services sleep after 15 minutes idle and free PostgreSQL expires after 30 days without backups ([Render free-instance limits](https://render.com/docs/free)). Supabase's free projects may pause after seven days of low database activity, and automatic backups are not included on its Free plan; it recommends user-managed exports ([pausing](https://supabase.com/docs/guides/platform/free-project-pausing), [database backups](https://supabase.com/docs/guides/platform/backups)). Cloud Run has usage-based charges beyond free quotas, and related networking or image storage may incur separate charges ([Cloud Run pricing](https://cloud.google.com/run/pricing)).

These terms do not establish a durable, backed-up, guaranteed-₹0 production API and database for NexGauge. A local deployment remains the reproducible option until the owner approves a provider and its current persistence, backup, billing and restore behavior is verified.
