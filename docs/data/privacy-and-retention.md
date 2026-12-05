# Privacy, export and deletion

## Data and retention

NexGauge 2 stores the identity-provider issuer/subject pair and optional email,
profile fields, public GitHub integration state and observations, skill
declarations, project submissions and verification outcomes, assessment
responses/results, immutable assessment snapshots, recommendations and
progress. It does not store an identity-provider password, GitHub token, private
repository contents or assessment answer keys in user exports. Public GitHub
observations are contextual evidence, not proof of capability.

Normal product data is retained until the user deletes the account. A deletion
removes owned profiles, integrations and sync history, evidence, projects,
assessment attempts and results, snapshots, recommendations and progress. The
identity row remains as a tombstone with its issuer/subject pair, a deleted
status and no email. This blocks automatic account recreation and rejects old
sessions. A non-personal audit event records that deletion occurred. Audit and
identity tombstones are retained; they contain no profile or email values.

Database backups and any provider-side retention window have not been verified
or configured by this repository. Deletion from the live database therefore
does not establish when copies expire from backups. The hosting operator must
publish and enforce the chosen provider's retention policy before a hosted
release. Restoring an old backup must include reapplying deletions made after
that backup; this repository does not automate that process.

## User controls

- `GET /api/v1/me/export` returns a synchronous JSON export of the authenticated
  user's stored records and is marked `Cache-Control: no-store`. Shared
  assessment question-bank rows and answer keys are excluded.
- `GET` and `PUT /api/v1/me/privacy` expose an optional research preference,
  defaulting to off. Changes create non-personal audit events. No production
  research export is configured in NexGauge 2; the preference does not cause
  data processing by itself. Any future research use requires a separately
  reviewed policy and workflow.
- Account deletion uses
  `POST /api/v1/me/data-requests/deletion?confirm=true` with
  `{ "confirmation": "DELETE" }`. It is immediate and irreversible. Lowercase
  or missing confirmation is rejected. The request removes owned data and
  invalidates sessions in the same transaction.
- Disconnecting GitHub with `delete_data=true` removes GitHub evidence while
  retaining the public-username integration row as disconnected and keeping
  sync-run metadata for troubleshooting.

Assessment snapshots are immutable and remain readable history when evidence
changes or GitHub data is disconnected. Account deletion is the sole controlled
path that removes those snapshots, using the transaction-local deletion
permission already enforced by database triggers.

## Audit limitations

Automated tests verify owner scoping and deletion behavior against PostgreSQL
when the database service is available. They do not establish a hosting
provider's backup behavior, legal compliance, or a live identity-provider
session revocation. The app rejects deleted-account tokens; the desktop clears
its local refresh token after deletion.
