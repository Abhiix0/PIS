# Release notes

## NexGauge 1.0 target — NOT RELEASED

This is a release preparation record, not a claim that NexGauge 1.0 is ready or published.

### Implemented

- Google OIDC desktop authentication architecture with PKCE and operating-system refresh-token storage; live provider sign-in remains unverified.
- Persisted student profiles, career directions, skill declarations, public GitHub evidence and project submissions.
- Deterministic, explainable assessment snapshots and evidence-backed recommendations/progression.
- User-scoped export, optional research preference, and typed-confirmation account deletion.
- Windows desktop shell and local development setup using PostgreSQL, FastAPI, React and Tauri.

### Limitations and release gates

- No public release or production-configured installer exists. The available NSIS binary is a local development build.
- The production question bank is disabled pending owner review and approval.
- Live Google login, refresh, restart, logout and account isolation have not been verified in the installed app.
- No persistent hosted backend/database has been verified for the ₹0/month requirement.
- Installer signing and clean-machine install/upgrade/uninstall checks remain pending.
- Evidence coverage is incomplete by design: declarations and submitted claims are unverified, public GitHub activity is contextual, and insufficient evidence is not a proficiency deficit.
