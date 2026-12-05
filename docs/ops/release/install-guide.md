# NexGauge Windows installer

**Release status: NOT READY.** The only available `NexGauge_0.1.0_x64-setup.exe` is a local build from Phase 06B. It is not configured for a production API or verified with a live Google account. No public release is available.

## Intended install

The app is a per-user Windows x64 Tauri installer. Its configured NSIS bootstrapper downloads WebView2 when needed. The binary is unsigned, so Windows may display a SmartScreen warning. Verify its SHA-256 against the accompanying checksum before running it. Do not install an artifact without a checksum from its publisher.

The current local binary has not been verified on a clean Windows machine. Fresh install, update, sign-in, uninstall and reinstall behavior remain unverified. See `clean-machine-matrix.md` before treating a future build as a release.

## Account and data

The intended sign-in provider is Google OpenID Connect using a public desktop client and Authorization Code with PKCE. A production release requires an owner-configured OAuth client and a real sign-in check; test tokens do not satisfy this requirement. Configuration steps are in `docs/security/nexgauge-oidc.md`.

NexGauge stores a profile, career direction, skill declarations, submitted project claims, public GitHub observations, assessment snapshots and recommendation progress. Declarations and user-submitted project claims are not verified proficiency. Public GitHub activity is contextual evidence; missing information is not scored as zero, and the app does not predict hiring or placement outcomes. The structured question bank remains unavailable to real users until its owner review is complete.

Settings provides a user data export, optional research preference (off by default), and typed-confirmation account deletion. Deletion removes the account's owned application records; external provider backup retention is not controlled by NexGauge and is not verified.

## Local development

Use the canonical local workflow in the root `README.md`. It runs PostgreSQL and the API with the NexGauge compose file, then the desktop through `npm ci` and `npm run dev`. No paid service is required for local development.

## Known release blockers

- Live Google sign-in, refresh, restart, logout and second-account isolation have not been verified in the installed app.
- The production question bank is pending owner technical review and approval.
- No durable hosted API/PostgreSQL configuration has been verified within the ₹0/month constraint.
- The local installer still uses development defaults; clean-machine checks and production configuration are pending.
