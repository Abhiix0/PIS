# Alignerr submission summary (draft)

NexGauge is a desktop-first, evidence-based career development application for students. It stores a student profile and career direction, collects self-declared skills, public GitHub observations and submitted project evidence, then produces deterministic findings and recommendations with visible sources and limitations. Assessment history is snapshot-based; users can track action progress, compare snapshots, export their data and request account deletion.

The implementation uses FastAPI, PostgreSQL, Alembic, React, TypeScript and Tauri. The local test suites cover PostgreSQL-backed API workflows and the desktop UI. Live Google desktop sign-in has not been verified. Production question content remains disabled pending owner review. The current installer is a local development build, no hosted service is deployed, and clean-machine installation checks are incomplete.

NexGauge does not infer skill from GitHub activity, treat claims as verified, convert missing evidence to zero, or predict hiring/placement outcomes. This summary is a draft for owner review and must not be submitted as a released product claim while the listed gates remain open.
