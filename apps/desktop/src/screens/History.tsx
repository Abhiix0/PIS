import { useEffect, useState } from "react";
import { compareSnapshots, listSnapshots, type Snapshot, type SnapshotComparison } from "../api/v1";
import { Button, Card, EmptyState, ErrorState, Loading, PageHeader } from "../components";
import { friendly } from "../api/friendly";

export default function History() {
  const [items, setItems] = useState<Snapshot[] | null>(null);
  const [cursor, setCursor] = useState<string | null>(null);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const [comparison, setComparison] = useState<SnapshotComparison | null>(null);
  const [comparisonError, setComparisonError] = useState<string | null>(null);
  const [comparing, setComparing] = useState(false);
  useEffect(() => {
    let live = true;
    listSnapshots(20, cursor ?? undefined).then(
      (page) =>
        live &&
        (setItems((prior) => (cursor ? [...(prior ?? []), ...page.items] : page.items)),
        setNextCursor(page.next_cursor)),
      (e) => live && setError(friendly(e)),
    );
    return () => {
      live = false;
    };
  }, [cursor, reload]);
  if (error)
    return (
      <ErrorState
        message={error}
        onRetry={() => {
          setError(null);
          setItems(null);
          setCursor(null);
          setReload((v) => v + 1);
        }}
      />
    );
  if (!items) return <Loading />;
  if (!items.length)
    return (
      <>
        <PageHeader title="History" />
        <EmptyState title="No assessments yet" hint="Generated immutable assessment snapshots appear here." />
      </>
    );
  const compareLatest = async () => {
    const latest = items[0];
    const previous = items[1];
    if (!latest || !previous) return;
    setComparing(true);
    setComparisonError(null);
    try {
      setComparison(await compareSnapshots(previous.id, latest.id));
    } catch (e) {
      setComparisonError(friendly(e));
    } finally {
      setComparing(false);
    }
  };
  return (
    <>
      <PageHeader title="History" sub="Saved assessment snapshots, newest first." />
      {items.length > 1 && (
        <Card className="stack">
          <h2>Compare latest snapshots</h2>
          <p>
            Capability changes require new eligible evidence. Repository activity alone never establishes
            improvement.
          </p>
          <Button disabled={comparing} onClick={compareLatest}>
            {comparing ? "Comparing…" : "Compare latest with previous"}
          </Button>
          {comparisonError && <p role="alert">{comparisonError}</p>}
          {comparison && (
            <>
              <p>
                {comparison.comparable
                  ? "Snapshots are comparable."
                  : "Differences in assessment context limit comparison."}
              </p>
              <ul>
                {comparison.skills
                  .filter((skill) => skill.label !== "unchanged")
                  .map((skill) => (
                    <li key={skill.skill_key}>
                      {skill.skill_label}:{" "}
                      {skill.label === "improved"
                        ? "higher evidence-supported finding"
                        : skill.label === "regressed"
                          ? "lower assessed finding"
                          : skill.label.replaceAll("_", " ")}{" "}
                      — {skill.reason}
                    </li>
                  ))}
              </ul>
              {comparison.skills.every((skill) => skill.label === "unchanged") && (
                <p>No eligible changes were found between these snapshots.</p>
              )}
              {comparison.completed_recommendations.length > 0 && (
                <>
                  <h3>Completed actions</h3>
                  <ul>
                    {comparison.completed_recommendations.map((item) => (
                      <li key={`${item.recommendation_id}-${item.created_at}`}>
                        {item.skill_key}:{" "}
                        {item.completion === "auto_verified" ? "evidence verified" : "self-reported complete"}
                      </li>
                    ))}
                  </ul>
                </>
              )}
              <ul>
                {comparison.disclosures.map((disclosure) => (
                  <li key={disclosure}>{disclosure}</li>
                ))}
              </ul>
            </>
          )}
        </Card>
      )}
      {items.map((item) => (
        <Card key={item.id} className="stack history-record">
          <h2>
            <time dateTime={item.generated_at}>{new Date(item.generated_at).toLocaleString()}</time>
          </h2>
          <p>
            {item.direction_key?.replaceAll("_", " ") ?? "Direction not selected"} ·{" "}
            {item.assessment_status.replaceAll("_", " ")} · engine {item.engine_version} · ruleset{" "}
            {item.ruleset_version}
          </p>
          <p>
            {item.findings.length} skill findings · digest {item.inputs_digest.slice(0, 12)}
          </p>
          <ul>
            {item.findings
              .filter((finding) => finding.category !== "insufficient_evidence")
              .slice(0, 4)
              .map((finding) => (
                <li key={finding.skill_key}>
                  {finding.skill_label}: {finding.capability.replaceAll("_", " ")} (
                  {finding.category.replaceAll("_", " ")})
                </li>
              ))}
          </ul>
        </Card>
      ))}
      {nextCursor && <Button onClick={() => setCursor(nextCursor)}>Load older snapshots</Button>}
    </>
  );
}
