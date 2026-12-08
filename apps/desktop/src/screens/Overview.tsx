import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  createSnapshot,
  getIntegrations,
  getMe,
  getProjects,
  getRecommendations,
  type CareerRecommendation,
  type Integration,
  type Me,
  type ProjectEvidence,
} from "../api/v1";
import { Badge, Button, Card, EmptyState, ErrorState, Loading } from "../components";
import { ObservatoryTerrain } from "../components/ObservatoryArt";
import { friendly } from "./Dashboard";
import { useLatest } from "./useLatest";

function GetStarted({ onGenerate, busy }: { onGenerate: () => void; busy: boolean }) {
  const [state, setState] = useState<{ profile: boolean; integrations: Integration[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  useEffect(() => {
    let active = true;
    Promise.all([getMe(), getIntegrations()]).then(
      ([me, integrations]) =>
        active &&
        setState({
          profile: Boolean(me.profile?.display_name && me.profile.direction_key),
          integrations: integrations.items,
        }),
      (reason) => active && setError(friendly(reason)),
    );
    return () => {
      active = false;
    };
  }, [reload]);
  if (error)
    return (
      <Card className="stack">
        <p role="alert" className="err">
          {error}
        </p>
        <Button
          variant="ghost"
          onClick={() => {
            setError(null);
            setReload((value) => value + 1);
          }}
        >
          Retry
        </Button>
      </Card>
    );
  if (!state) return <Loading />;
  const connected = state.integrations.some(
    (item) => item.provider === "github" && item.status === "connected",
  );
  const synced = state.integrations.some((item) => item.provider === "github" && item.last_success_at);
  return (
    <Card className="stack">
      <h2>Get started</h2>
      <p>
        Complete your profile, then optionally connect GitHub. Missing integrations remain unknown in the
        assessment.
      </p>
      <ol>
        <li>
          {state.profile ? (
            "Profile and career direction saved"
          ) : (
            <Link to="/dashboard">Create your profile and choose a career direction</Link>
          )}
        </li>
        <li>
          {connected ? (
            "Public GitHub account connected"
          ) : (
            <Link to="/integrations">Connect a public GitHub account (optional)</Link>
          )}
        </li>
        <li>
          {synced ? (
            "GitHub evidence collected"
          ) : (
            <Link to="/integrations">Collect GitHub evidence (optional)</Link>
          )}
        </li>
      </ol>
      <Button onClick={onGenerate} disabled={busy}>
        {busy ? "Generating…" : "Generate assessment"}
      </Button>
    </Card>
  );
}

function ObservatoryHero({
  profile,
  timestamp,
  projects,
  findings,
}: {
  profile?: Me["profile"];
  timestamp?: string;
  projects?: number;
  findings?: number;
}) {
  return (
    <section className="observatory-hero" aria-labelledby="overview-title">
      <div className="observatory-copy">
        <span className="eyebrow">// Career Observatory</span>
        <h1 id="overview-title" aria-label="Overview">
          {profile?.display_name ? (
            <>
              Welcome,
              <br />
              {profile.display_name}.
            </>
          ) : (
            "Your developer observatory."
          )}
        </h1>
        <p>
          {profile?.direction_key
            ? `Career direction · ${profile.direction_key.replaceAll("_", " ")}`
            : "Your workspace for project evidence and development findings."}
        </p>
        {timestamp && (
          <p className="eyebrow">
            Snapshot · <time dateTime={timestamp}>{new Date(timestamp).toLocaleString()}</time>
          </p>
        )}
      </div>
      <ObservatoryTerrain />
      <span className="field-note observatory-note" aria-hidden="true">
        Your current orbit.
        <br />
        Read the evidence.
        <br />
        Find the next step.
      </span>
      {timestamp && (
        <div className="terrain-label terrain-label--activity">
          <strong>Snapshot</strong>
          <small>Evidence collected</small>
        </div>
      )}
      {projects !== undefined && (
        <div className="terrain-label terrain-label--projects">
          <strong>Projects</strong>
          <small>{projects} submitted</small>
        </div>
      )}
      {findings !== undefined && (
        <div className="terrain-label terrain-label--skills">
          <strong>Skills</strong>
          <small>{findings} findings</small>
        </div>
      )}
    </section>
  );
}

export default function Overview({ profile }: { profile?: Me["profile"] } = {}) {
  const [latest, reload] = useLatest();
  const [portfolio, setPortfolio] = useState<{
    projects: ProjectEvidence[];
    actions: CareerRecommendation[];
    unavailable?: boolean;
  }>({ projects: [], actions: [] });
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const portfolioKey = latest.s === "ready" ? latest.a.id : latest.s;
  useEffect(() => {
    let live = true;
    Promise.all([getProjects(), getRecommendations()]).then(
      ([projects, recommendations]) =>
        live &&
        setPortfolio({
          projects: Array.isArray(projects) ? projects : [],
          actions: Array.isArray(recommendations?.items)
            ? recommendations.items.filter((item) => item.active)
            : [],
        }),
      () => live && setPortfolio({ projects: [], actions: [], unavailable: true }),
    );
    return () => {
      live = false;
    };
  }, [portfolioKey]);
  async function generate() {
    setBusy(true);
    setFailure(null);
    try {
      await createSnapshot();
      reload();
    } catch (error) {
      setFailure(friendly(error));
    } finally {
      setBusy(false);
    }
  }
  if (latest.s === "loading") return <Loading />;
  if (latest.s === "error") return <ErrorState message={latest.message} onRetry={reload} />;
  if (latest.s === "empty")
    return (
      <>
        <ObservatoryHero profile={profile} />
        <GetStarted onGenerate={() => void generate()} busy={busy} />
        <EmptyState
          title="No assessment snapshot yet"
          hint="The first snapshot will explain which areas are supported by evidence and which remain unknown."
        />
        {failure && (
          <p role="alert" className="err">
            {failure}
          </p>
        )}
      </>
    );
  const { a } = latest;
  if (a.assessment_status === "insufficient_profile")
    return (
      <>
        <ObservatoryHero profile={profile} />
        <EmptyState title="Complete your profile" hint={a.limitations.join(" ")} />
      </>
    );
  const signals = [
    [
      "ok",
      "Evidence-supported findings",
      a.findings.filter((finding) => finding.category === "evidence_supported").length,
    ],
    [
      "warn",
      "Declarations to validate",
      a.findings.filter((finding) => finding.category === "declared_unverified").length,
    ],
    [
      "info",
      "Contextual repository signals",
      a.findings.filter((finding) => finding.category === "contextual_signal").length,
    ],
    [
      "warn",
      "Capabilities with stale evidence",
      a.findings.filter((finding) => finding.stale_evidence_count > 0).length,
    ],
  ] as const;
  return (
    <>
      <ObservatoryHero
        profile={profile}
        timestamp={a.generated_at}
        projects={portfolio.unavailable ? undefined : portfolio.projects.length}
        findings={a.findings.length}
      />
      {failure && (
        <p role="alert" className="err">
          {failure}
        </p>
      )}
      <ul className="observatory-signals" aria-label="Latest evidence signals">
        <li className="takeaways-title">
          <strong>Key takeaways</strong>
        </li>
        {signals.map(([tone, label, count]) => (
          <li key={label}>
            <Badge tone={tone}>{count}</Badge> {label}
          </li>
        ))}
      </ul>
      {portfolio.unavailable ? (
        <Card>
          <p role="status">Project and action summaries are temporarily unavailable.</p>
        </Card>
      ) : (
        <div className="grid two overview-panels">
          <Card className="stack">
            <span className="eyebrow">PROJECT NOTEBOOK</span>
            <h2>
              {portfolio.projects.length} submitted project{portfolio.projects.length === 1 ? "" : "s"}
            </h2>
            {portfolio.projects.length ? (
              <p>
                {portfolio.projects
                  .slice(0, 3)
                  .map((project) => project.title)
                  .join(" · ")}
              </p>
            ) : (
              <p>No project claims have been submitted yet.</p>
            )}
            <Link className="button-link" to="/projects">
              Open project dossiers
            </Link>
          </Card>
          <Card className="stack">
            <span className="eyebrow">NEXT FIELD NOTES</span>
            <h2>{portfolio.actions.length ? portfolio.actions[0]!.problem : "No active actions"}</h2>
            {portfolio.actions.length ? (
              <p>{portfolio.actions[0]!.action}</p>
            ) : (
              <p>Generate a fresh assessment after collecting evidence to see prioritized next steps.</p>
            )}
            <Link className="button-link" to="/insights">
              Review insights and actions
            </Link>
          </Card>
        </div>
      )}
      <Card className="stack">
        <div className="row between">
          <h2>Assessment snapshot</h2>
          <Button onClick={() => void generate()} disabled={busy}>
            {busy ? "Generating…" : "Generate new snapshot"}
          </Button>
        </div>
        <p className="eyebrow">
          Engine {a.engine_version} / Ruleset {a.ruleset_version}
        </p>
        <p>Unknown findings indicate insufficient evidence; they are not confirmed skill deficiencies.</p>
        <p>
          <Badge>{a.findings.length} skill findings</Badge>
        </p>
        {a.limitations.map((item) => (
          <p className="muted" key={item}>
            {item}
          </p>
        ))}
      </Card>
    </>
  );
}
