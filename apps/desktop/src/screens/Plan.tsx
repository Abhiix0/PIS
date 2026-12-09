import { useCallback, useEffect, useRef, useState } from "react";
import { getRecommendations, recordRecommendationProgress, type CareerRecommendation } from "../api/v1";
import { ApiError } from "../api/client";
import { Button, Card, EmptyState, ErrorState, Loading, PageHeader } from "../components";
import { friendly } from "../api/friendly";

export default function Plan() {
  const [items, setItems] = useState<CareerRecommendation[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const updating = useRef(false);
  const [reload, setReload] = useState(0);
  useEffect(() => {
    let live = true;
    getRecommendations().then(
      (result) => live && setItems(result.items),
      (cause) => {
        if (!live) return;
        if (cause instanceof ApiError && cause.status === 404) setItems([]);
        else setError(friendly(cause));
      },
    );
    return () => {
      live = false;
    };
  }, [reload]);
  const update = useCallback(
    async (item: CareerRecommendation, event: "started" | "marked_done" | "dismissed" | "reopened") => {
      if (updating.current) return;
      updating.current = true;
      setBusy(true);
      setError(null);
      try {
        const updated = await recordRecommendationProgress(item.id, event);
        setItems((current) => current?.map((row) => (row.id === item.id ? updated : row)) ?? null);
      } catch (cause) {
        setError(friendly(cause));
      } finally {
        updating.current = false;
        setBusy(false);
      }
    },
    [],
  );
  if (error && !items)
    return (
      <ErrorState
        message={error}
        onRetry={() => {
          setError(null);
          setReload((v) => v + 1);
        }}
      />
    );
  if (!items) return <Loading />;
  const active = items.filter((item) => item.active);
  const backlog = items.filter((item) => !item.active);
  return (
    <>
      <PageHeader title="Development plan" sub="Evidence-based actions for your selected career direction." />
      {error && <p role="alert">{error}</p>}
      {!items.length ? (
        <EmptyState
          title="No current actions"
          hint="Generate an assessment after collecting evidence to see prioritized next steps."
        />
      ) : (
        <>
          <section aria-label="Active recommendations" className="stack">
            <h2>Active actions</h2>
            {active.map((item) => (
              <RecommendationCard key={item.id} item={item} busy={busy} onUpdate={update} />
            ))}
          </section>
          {backlog.length > 0 && (
            <section aria-label="Recommendation backlog" className="stack">
              <h2>Backlog</h2>
              {backlog.map((item) => (
                <RecommendationCard key={item.id} item={item} busy={busy} onUpdate={update} />
              ))}
            </section>
          )}
        </>
      )}
    </>
  );
}

function RecommendationCard({
  item,
  busy,
  onUpdate,
}: {
  item: CareerRecommendation;
  busy: boolean;
  onUpdate: (item: CareerRecommendation, event: "started" | "marked_done" | "dismissed" | "reopened") => void;
}) {
  return (
    <Card className="stack plan-action">
      <p className="eyebrow">
        Priority {item.priority} · {item.type.replaceAll("_", " ")} · {item.skill_key}
      </p>
      <h3>{item.problem}</h3>
      <p>{item.action}</p>
      <p>
        <strong>Expected outcome:</strong> {item.expected_outcome}
      </p>
      <p>{item.prioritization_reason}</p>
      <p>Status: {item.status.replaceAll("_", " ")}</p>
      <p>
        {item.evidence_refs.length} supporting evidence reference(s); template {item.template_version}.
      </p>
      <div className="row">
        {item.status === "pending" && (
          <Button disabled={busy} onClick={() => onUpdate(item, "started")}>
            Start
          </Button>
        )}
        {(item.status === "pending" || item.status === "started") && (
          <Button disabled={busy} onClick={() => onUpdate(item, "marked_done")}>
            Mark complete
          </Button>
        )}
        {(item.status === "pending" || item.status === "started") && (
          <Button variant="ghost" disabled={busy} onClick={() => onUpdate(item, "dismissed")}>
            Dismiss
          </Button>
        )}
        {(item.status === "marked_done" || item.status === "dismissed") && (
          <Button disabled={busy} onClick={() => onUpdate(item, "reopened")}>
            Reopen
          </Button>
        )}
      </div>
      {item.status === "auto_verified" && <p>Verified by later assessment evidence.</p>}
    </Card>
  );
}
