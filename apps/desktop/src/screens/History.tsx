import { useEffect, useState } from "react";
import { listSnapshots, type Snapshot } from "../api/v1";
import { Button, Card, EmptyState, ErrorState, Loading, PageHeader } from "../components";
import { friendly } from "./Dashboard";

export default function History() {
  const [items, setItems] = useState<Snapshot[] | null>(null);
  const [cursor, setCursor] = useState<string | null>(null);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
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
  return (
    <>
      <PageHeader title="History" sub="Saved assessment snapshots, newest first." />
      {items.map((item) => (
        <Card key={item.id} className="stack">
          <h2>{new Date(item.generated_at).toLocaleString()}</h2>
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
