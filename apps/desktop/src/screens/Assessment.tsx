import { useState } from "react";
import { createSnapshot } from "../api/v1";
import { Badge, Button, Card, EmptyState, ErrorState, Loading, PageHeader } from "../components";
import { friendly } from "./Dashboard";
import { useLatest } from "./useLatest";

const when = (t: string) => new Date(t).toLocaleString();

export default function Assessment() {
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
        <PageHeader title="Assessment" />
        <EmptyState
          title="No assessment yet"
          hint="Generate a snapshot from Overview when your profile has a career direction."
        />
      </>
    );
  const { a } = latest;
  if (a.assessment_status === "insufficient_profile")
    return (
      <>
        <PageHeader title="Assessment" sub={`Generated ${when(a.generated_at)}`} />
        <EmptyState title="Profile is incomplete" hint={a.limitations.join(" ")} />
      </>
    );
  return (
    <>
      <PageHeader
        title="Assessment"
        sub={`${a.direction_key!.replaceAll("_", " ")} · ${when(a.generated_at)} · engine ${a.engine_version}`}
        actions={
          <Button onClick={() => void generate()} disabled={busy}>
            {busy ? "Generating…" : "Generate snapshot"}
          </Button>
        }
      />
      {failure && (
        <p role="alert" className="err">
          {failure}
        </p>
      )}
      <Card>
        <h2>How to read this snapshot</h2>
        <p>
          Capability findings are categorical. Unknown evidence is not treated as a skill gap. Direction
          targets are author-defined reference points, not hiring criteria.
        </p>
        <p className="muted">
          Ruleset {a.ruleset_version} · taxonomy {a.taxonomy_version} · input digest{" "}
          {a.inputs_digest.slice(0, 12)}
        </p>
      </Card>
      {a.findings.map((f) => (
        <Card key={f.skill_key} className="stack">
          <div className="row">
            <h2>{f.skill_label}</h2>
            <Badge tone={f.gap_status === "gap" ? "warn" : "neutral"}>
              {f.category.replaceAll("_", " ")}
            </Badge>
          </div>
          <p>
            <strong>Capability:</strong> {f.capability.replaceAll("_", " ")} · <strong>Evidence:</strong>{" "}
            {f.evidence_status.replaceAll("_", " ")} · <strong>Confidence:</strong> {f.confidence}
          </p>
          <p>
            <strong>Career target:</strong> level {f.target_level} ({f.criticality}); status{" "}
            {f.gap_status.replaceAll("_", " ")}
            {f.gap_size !== null ? `, difference ${f.gap_size}` : ""}.
          </p>
          {f.target_exceeds_ceiling && (
            <p>The career reference target exceeds the supported evidence ceiling for this skill.</p>
          )}
          <p>{f.explanation}</p>
          <p>
            <strong>Rules:</strong> {f.rule_ids.join(", ")}
          </p>
          {f.assessment_repeated && (
            <p>Repeated assessment items are disclosed; they cannot support an improvement claim.</p>
          )}
          <p>
            <strong>Available information:</strong>{" "}
            {f.declared_level !== null
              ? `declared level ${["", "beginner", "intermediate", "advanced"][f.declared_level]}`
              : "no self-declared level"}
            {` · declaration ${f.declaration_status}`}
            {` · ${f.observed_signal_count} current contextual signals · ${f.stale_evidence_count} stale records`}
          </p>
          {f.evidence_refs.length > 0 && (
            <div>
              <strong>Evidence and provenance:</strong>
              <ul>
                {f.evidence_refs.map((ref) => (
                  <li key={ref.id}>
                    {ref.source} · {ref.evidence_type} · {ref.strength_class} · {ref.availability} ·{" "}
                    {ref.freshness} · collected {when(ref.collected_at)} · provenance {ref.provenance} · ref{" "}
                    {ref.id}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {f.limitations.length > 0 && (
            <ul>
              {f.limitations.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          )}
        </Card>
      ))}
      <Card>
        <h2>Limitations</h2>
        <ul>
          {a.limitations.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </Card>
    </>
  );
}
