# NexGauge demo script (draft)

**Draft only.** Running this flow in the installed app requires the owner to configure a Google Desktop OAuth client and complete live sign-in verification. The signed-token test harness is for automated API tests; it does not authenticate the installed app. Do not present development fixtures as real user evidence.

1. Start PostgreSQL and the API with `docker compose -f deploy/docker-compose.yml up --build`.
2. Configure the public desktop OAuth client and local API values as described in `docs/security/nexgauge-oidc.md`, then start the desktop from `apps/desktop` with `npm ci` and `npm run dev`. If live sign-in is not verified, stop here and disclose that the interactive demo is blocked. Never enable a production authentication bypass.
3. Show the persisted profile and career direction, then distinguish a self-declared skill from evidence collected from a public GitHub account or a user-submitted project.
4. Generate an assessment snapshot. Explain each categorical finding using its evidence references, freshness and limitations. Call out insufficient evidence as “not established,” not as a low skill level.
5. Show an authored recommendation linked to its finding, progress events and the historical snapshot comparison. Manual completion is not verification of capability.
6. Open Settings to show the default-off research preference, owned-data export and typed-confirmation deletion flow. Do not delete the reusable demo account.

If owner-approved bank content is unavailable, do not demonstrate the structured question assessment as production-ready. Do not substitute the automated test harness for a live login demonstration.
