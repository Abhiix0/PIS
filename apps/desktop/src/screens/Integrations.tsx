import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  connectProvider,
  disconnectProvider,
  getGitHubEvidence,
  getIntegrations,
  getSyncRun,
  listSyncRuns,
  startSync,
  type Evidence,
  type Integration,
  type SyncRun,
} from "../api/v1";
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  Input,
  Loading,
  PageHeader,
  Select,
  StatusBadge,
} from "../components";
import { friendly } from "./Dashboard";

const PROVIDERS = [
  {
    id: "github",
    name: "GitHub",
    collects:
      "Public profile and metadata for up to eight recently pushed owned repositories, primary language, and detectable CI, test, Dockerfile, and migration artifacts. Presence is contextual evidence, not proof of proficiency. No token or private repositories.",
  },
] as const;

// Distinct, user-facing meaning for each safe error code the backend can return.
export const OUTCOME: Record<string, string> = {
  rate_limited: "The provider is rate-limiting requests. Try again later; your earlier data is kept.",
  forbidden:
    "The provider refused access (the profile may be private or blocked). Check the username and its visibility.",
  unavailable: "The provider is having an outage. Try again later; your earlier data is kept.",
  not_found: "That account was not found at the provider. Check the username.",
  github_user_not_found: "That public GitHub account was not found. Check the username.",
  github_rate_limited:
    "GitHub is rate-limiting requests. Try again after the indicated cooldown; existing data is kept.",
  github_connection_changed: "The GitHub connection changed before this sync finished.",
  github_unavailable: "GitHub could not be reached. Existing evidence is kept; try again later.",
  github_malformed: "GitHub returned data that NexGauge could not read. Existing evidence is kept.",
  malformed: "The provider returned data we could not read. Your earlier data is kept.",
  abandoned: "The previous sync was interrupted. Run it again.",
  all_rejected: "Every record failed validation, so nothing was imported.",
  partial_result: "Only part of the data could be fetched; the rest was skipped.",
  disabled: "This integration is turned off.",
};
const POLL_MS = 2000;
const POLL_MAX = 60; // bounded: stop polling after ~2 minutes and tell the user

export const describeRun = (r: SyncRun) =>
  r.status === "succeeded"
    ? `Sync finished: ${r.records_created ?? 0} records imported.`
    : r.status === "partial"
      ? `Sync partly succeeded: ${r.records_created ?? 0} observations saved. ${OUTCOME[r.safe_error_code ?? ""] ?? ""}`
      : `Sync failed. ${OUTCOME[r.safe_error_code ?? ""] ?? "Unexpected error; try again."}`;

const when = (t: string | null) => (t ? new Date(t).toLocaleString() : "never");

function Provider({
  p,
  conn,
  reload,
}: {
  p: (typeof PROVIDERS)[number];
  conn?: Integration;
  reload: () => void;
}) {
  const [wipe, setWipe] = useState(false);
  const [username, setUsername] = useState("");
  const [consent, setConsent] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);

  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setMsg(null);
    try {
      await fn();
    } catch (e) {
      if (alive.current) setMsg(friendly(e));
    } finally {
      if (alive.current) setBusy(false);
    }
  }
  const connect = (ev: FormEvent) => {
    ev.preventDefault();
    if (username.trim() && consent)
      void run(async () => {
        await connectProvider(p.id, username.trim());
        reload();
      });
  };
  const sync = () =>
    run(async () => {
      const { id } = await startSync(p.id); // not replayed automatically: a failure is shown, the user decides
      setMsg("Sync running…");
      for (let i = 0; i < POLL_MAX && alive.current; i++) {
        await new Promise((r) => setTimeout(r, POLL_MS));
        const r = await getSyncRun(id);
        if (r.status !== "running") {
          setMsg(describeRun(r));
          return reload();
        }
      }
      if (alive.current) setMsg("Sync is taking longer than expected. Check again later.");
    });

  return (
    <Card className="stack" aria-labelledby={`h-${p.id}`}>
      <div className="row between">
        <h2 id={`h-${p.id}`}>{p.name}</h2>
        {conn && <StatusBadge status={conn.status} />}
      </div>
      <p>Collects: {p.collects}</p>
      {conn ? (
        <>
          <p>
            Account <strong>{conn.external_username}</strong>
          </p>
          <p>
            Last attempt: {when(conn.last_attempt_at)} · Last successful sync: {when(conn.last_success_at)}
          </p>
          <div className="row">
            <Button onClick={() => void sync()} disabled={busy}>
              Sync now
            </Button>
            <Button
              variant="ghost"
              disabled={busy}
              onClick={() =>
                void run(async () => {
                  await disconnectProvider(p.id, wipe);
                  reload();
                })
              }
            >
              Disconnect
            </Button>
          </div>
          <label className="check">
            <input type="checkbox" checked={wipe} onChange={(e) => setWipe(e.target.checked)} />
            Also delete data imported from {p.name}
          </label>
          <p className="muted">
            Disconnecting stops syncing; no {p.name} credentials are stored, so none need revoking. Imported
            data is kept unless you tick the box. Past assessments keep the snapshot they were built from
            either way.
          </p>
        </>
      ) : (
        <form onSubmit={connect} noValidate className="stack">
          <Input
            label={`${p.name} username`}
            value={username}
            onChange={(e) => setUsername(e.target.value)}
          />
          <label className="check">
            <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />I agree
            NexGauge may read the public data listed above for this account.
          </label>
          <div>
            <Button type="submit" disabled={busy || !consent || !username.trim()}>
              Connect
            </Button>
          </div>
        </form>
      )}
      {msg && <p role="status">{msg}</p>}
    </Card>
  );
}

function RepositoryLanguages({
  evidence,
  unavailable,
}: {
  evidence: Evidence[] | null;
  unavailable: boolean;
}) {
  const observations = new Map<string, { language: string; collected: string; availability: string }>();
  for (const item of evidence ?? []) {
    const { repository, language } = item.payload;
    if (
      item.evidence_type === "repo_uses_language" &&
      typeof repository === "string" &&
      typeof language === "string" &&
      !observations.has(repository)
    ) {
      observations.set(repository, {
        language,
        collected: item.collected_at,
        availability: item.availability,
      });
    }
  }
  return (
    <Card className="stack language-panel">
      <h2>Repository languages</h2>
      {unavailable ? (
        <p className="muted">Language observations are temporarily unavailable.</p>
      ) : evidence === null ? (
        <Loading label="Loading language observations" />
      ) : observations.size === 0 ? (
        <p className="muted">No language observations have been collected.</p>
      ) : (
        <ul className="plain language-observations">
          {[...observations].map(([repository, observation]) => (
            <li key={repository} className="row between">
              <span>
                <strong>{repository}</strong>
                <br />
                <small>{observation.language}</small>
              </span>
              <span className="muted">
                <time dateTime={observation.collected}>{when(observation.collected)}</time>
                {observation.availability === "available" ? "" : " / " + observation.availability}
              </span>
            </li>
          ))}
        </ul>
      )}
      <p className="muted">
        Latest recorded language per repository, within the 100 newest GitHub evidence records.
      </p>
    </Card>
  );
}

export default function Integrations() {
  const [items, setItems] = useState<Integration[] | null>(null);
  const [evidence, setEvidence] = useState<Evidence[] | null>(null);
  const [evidenceUnavailable, setEvidenceUnavailable] = useState(false);
  const [runStatus, setRunStatus] = useState("");
  const [runs, setRuns] = useState<SyncRun[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [n, setN] = useState(0);
  useEffect(() => {
    let live = true;
    getGitHubEvidence().then(
      (observations) => {
        if (!live) return;
        setEvidence(Array.isArray(observations) ? observations : []);
        setEvidenceUnavailable(false);
      },
      () => live && setEvidenceUnavailable(true),
    );
    Promise.all([getIntegrations(), listSyncRuns("github")]).then(
      ([integrations, syncs]) => {
        if (!live) return;
        setItems(integrations.items);
        setRuns(syncs.items);
      },
      (e) => live && setError(friendly(e)),
    );
    return () => {
      live = false;
    };
  }, [n]);
  const reload = () => setN((x) => x + 1);
  if (error)
    return (
      <ErrorState
        message={error}
        onRetry={() => {
          setError(null);
          reload();
        }}
      />
    );
  if (!items) return <Loading />;
  const visibleRuns = runs.filter((run) => !runStatus || run.status === runStatus);
  const maxObservations = Math.max(1, ...runs.map((run) => run.records_created ?? 0));
  return (
    <>
      <PageHeader
        title="Your coding rhythm."
        eyebrow="Development activity"
        annotation={"Consistency\ncompounds."}
        sub="A record of public GitHub observations and collection runs. Repository activity is contextual evidence, not proof of skill."
      />
      {items.length === 0 && (
        <EmptyState
          title="Nothing connected yet"
          hint="Connect an account to give the assessment evidence."
        />
      )}
      <div className="activity-layout">
        <section className="card stack notebook-section activity-plot" aria-labelledby="activity-log-title">
          <div className="section-heading">
            <span className="eyebrow">COLLECTION LOG</span>
            <h2 id="activity-log-title">Recent sync runs</h2>
            {runs.length > 0 && (
              <Select
                label="Sync status"
                value={runStatus}
                onChange={(event) => setRunStatus(event.target.value)}
              >
                <option value="">All runs</option>
                {[...new Set(runs.map((run) => run.status))].map((status) => (
                  <option key={status} value={status}>
                    {status}
                  </option>
                ))}
              </Select>
            )}
          </div>
          {!runs.length ? (
            <EmptyState
              title="No sync runs yet"
              hint="Connect a public GitHub account, then start a sync to record observations here."
            />
          ) : (
            <div className="timeline-list">
              {visibleRuns.map((run) => (
                <Card className="timeline-entry" key={run.id}>
                  <span className="timeline-mark" aria-hidden="true" />
                  <div className="stack tight">
                    <div className="row between">
                      <strong>{run.provider} collection</strong>
                      <StatusBadge status={run.status} />
                    </div>
                    <p className="muted">
                      {run.completed_at ? when(run.completed_at) : "Run in progress"} ·{" "}
                      {run.records_created ?? 0} observations · {run.records_rejected ?? 0} skipped
                    </p>
                    {run.records_created !== null && run.records_created <= 40 && (
                      <div className="observation-tiles" aria-hidden="true">
                        {Array.from({ length: run.records_created }, (_, index) => (
                          <span key={index} />
                        ))}
                      </div>
                    )}
                    {run.records_created !== null && (
                      <meter
                        className="observation-meter"
                        min={0}
                        max={maxObservations}
                        value={run.records_created}
                        aria-label={`${run.records_created} observations imported during this run`}
                      />
                    )}
                    {run.safe_error_code && (
                      <p className="muted">
                        {OUTCOME[run.safe_error_code] ?? "Some records were unavailable."}
                      </p>
                    )}
                  </div>
                </Card>
              ))}
            </div>
          )}
          <p className="muted">
            Each square is one imported observation. Bars show totals relative to the largest recorded
            collection. Daily contribution history and coding time are unavailable.
          </p>
        </section>
        <div className="activity-side">
          <Card>
            <span className="eyebrow">Collection runs</span>
            <strong>{runs.length}</strong>
            <p className="muted">Runs in the current log</p>
          </Card>
          <Card>
            <span className="eyebrow">Latest successful sync</span>
            <strong>{when(items.find((item) => item.provider === "github")?.last_success_at ?? null)}</strong>
          </Card>
        </div>
        <RepositoryLanguages evidence={evidence} unavailable={evidenceUnavailable} />
        <div className="activity-source">
          {PROVIDERS.map((p) => (
            <Provider
              key={p.id}
              p={p}
              conn={items.find((i) => i.provider === p.id && i.status !== "disconnected")}
              reload={reload}
            />
          ))}
        </div>
      </div>
    </>
  );
}
