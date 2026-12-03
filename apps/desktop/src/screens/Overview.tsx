import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { createSnapshot, getIntegrations, getMe, type Integration } from "../api/v1";
import { Badge, Button, Card, EmptyState, ErrorState, Loading, PageHeader } from "../components";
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

export default function Overview() {
  const [latest, reload] = useLatest();
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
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
        <PageHeader title="Overview" />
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
        <PageHeader title="Overview" />
        <EmptyState title="Complete your profile" hint={a.limitations.join(" ")} />
      </>
    );
  const known = a.findings.filter((finding) => finding.gap_status !== "unknown").length;
  const declared = a.findings.filter((finding) => finding.category === "declared_unverified").length;
  const contextual = a.findings.filter((finding) => finding.category === "contextual_signal").length;
  return (
    <>
      <PageHeader
        title="Overview"
        sub={`Latest snapshot: ${new Date(a.generated_at).toLocaleString()}`}
        actions={
          <Button onClick={() => void generate()} disabled={busy}>
            {busy ? "Generating…" : "Generate new snapshot"}
          </Button>
        }
      />
      {failure && (
        <p role="alert" className="err">
          {failure}
        </p>
      )}
      <div className="grid">
        <Card>
          <strong>{known}</strong>
          <p>Findings that are not unknown</p>
        </Card>
        <Card>
          <strong>{declared}</strong>
          <p>Declared skills needing validation</p>
        </Card>
        <Card>
          <strong>{contextual}</strong>
          <p>Skills with contextual repository signals</p>
        </Card>
      </div>
      <Card className="stack">
        <h2>Assessment snapshot</h2>
        <p>
          Direction: {a.direction_key!.replaceAll("_", " ")} · engine {a.engine_version} · ruleset{" "}
          {a.ruleset_version}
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
