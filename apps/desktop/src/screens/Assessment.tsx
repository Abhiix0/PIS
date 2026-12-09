import { Link } from "react-router-dom";
import { useEffect, useState, type ChangeEvent } from "react";
import {
  getAssessmentAttempt,
  getAssessmentAttempts,
  getAssessmentModules,
  createSnapshot,
  listSnapshots,
  type Snapshot,
  saveAssessmentResponse,
  startAssessmentAttempt,
  submitAssessmentAttempt,
  type AssessmentAttempt,
  type AssessmentModule,
  type SkillFinding,
} from "../api/v1";
import { Badge, Button, Card, EmptyState, ErrorState, Loading, PageHeader } from "../components";
import { friendly } from "../api/friendly";
import { useLatest } from "./useLatest";

const when = (value: string) => new Date(value).toLocaleString();

export default function Assessment() {
  const [modules, setModules] = useState<AssessmentModule[] | null>(null);
  const [attempts, setAttempts] = useState<AssessmentAttempt[]>([]);
  const [attempt, setAttempt] = useState<AssessmentAttempt | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [savingId, setSavingId] = useState<string | null>(null);

  async function reload() {
    setError(null);
    try {
      const [nextModules, nextAttempts] = await Promise.all([
        getAssessmentModules(),
        getAssessmentAttempts(),
      ]);
      setModules(nextModules);
      setAttempts(nextAttempts.items);
    } catch (cause) {
      setError(friendly(cause));
    }
  }

  useEffect(() => {
    let live = true;
    Promise.all([getAssessmentModules(), getAssessmentAttempts()]).then(
      ([nextModules, nextAttempts]) => {
        if (!live) return;
        setModules(nextModules);
        setAttempts(nextAttempts.items);
      },
      (cause) => live && setError(friendly(cause)),
    );
    return () => {
      live = false;
    };
  }, []);

  async function openModule(module: AssessmentModule) {
    setBusy(true);
    setError(null);
    try {
      const opened = await startAssessmentAttempt(module.key);
      setAttempt(opened);
      await reload();
    } catch (cause) {
      setError(friendly(cause));
    } finally {
      setBusy(false);
    }
  }

  async function openAttempt(id: string) {
    setBusy(true);
    setError(null);
    try {
      setAttempt(await getAssessmentAttempt(id));
    } catch (cause) {
      setError(friendly(cause));
    } finally {
      setBusy(false);
    }
  }

  async function save(itemId: string, response: string | string[]) {
    if (!attempt || attempt.status !== "in_progress") return;
    setSavingId(itemId);
    setError(null);
    try {
      setAttempt(await saveAssessmentResponse(attempt.id, itemId, response));
    } catch (cause) {
      setError(friendly(cause));
    } finally {
      setSavingId(null);
    }
  }

  async function submit() {
    if (!attempt || attempt.status !== "in_progress") return;
    const unanswered = attempt.items.filter((item) => item.response === null).length;
    const confirmation = unanswered
      ? `Submit with ${unanswered} unanswered item${unanswered === 1 ? "" : "s"}? Unanswered items are not counted as correct.`
      : "Submit this assessment? Answers can’t be changed after submission.";
    if (!window.confirm(confirmation)) return;
    setBusy(true);
    setError(null);
    try {
      setAttempt(await submitAssessmentAttempt(attempt.id));
      await reload();
    } catch (cause) {
      setError(friendly(cause));
    } finally {
      setBusy(false);
    }
  }

  if (!modules) {
    if (error) return <ErrorState message={error} onRetry={() => void reload()} />;
    return <Loading />;
  }

  return (
    <>
      <PageHeader
        title="Assessments"
        sub="Review available modules, continue an attempt or revisit your submitted answers."
        actions={
          attempt && (
            <Button variant="ghost" onClick={() => setAttempt(null)}>
              All modules
            </Button>
          )
        }
      />
      {error && <ErrorState message={error} onRetry={() => void reload()} />}
      {attempt ? (
        <AttemptView
          attempt={attempt}
          busy={busy}
          savingId={savingId}
          onChange={(itemId, response) => void save(itemId, response)}
          onSubmit={() => void submit()}
        />
      ) : (
        <>
          <div className="grid assessment-modules">
            {modules.map((module) => (
              <Card className="stack" key={module.key}>
                <div className="row">
                  <h2>{module.label}</h2>
                  <Badge tone={module.available ? "ok" : "neutral"}>
                    {module.available ? "Ready" : "Awaiting content review"}
                  </Badge>
                </div>
                <p>
                  {module.item_count} questions · module {module.key}
                </p>
                {module.in_progress_id ? (
                  <Button disabled={busy} onClick={() => void openModule(module)}>
                    Resume assessment
                  </Button>
                ) : module.available ? (
                  <Button disabled={busy} onClick={() => void openModule(module)}>
                    Start assessment
                  </Button>
                ) : (
                  <p className="muted">
                    This draft question bank remains disabled until its technical review is approved.
                  </p>
                )}
                {module.cooldown_until && (
                  <p className="muted">Next attempt after {when(module.cooldown_until)}.</p>
                )}
              </Card>
            ))}
          </div>
          <Card className="stack">
            <h2>Recent attempts</h2>
            {!attempts.length ? (
              <EmptyState title="No attempts yet" hint="Completed and in-progress assessments appear here." />
            ) : (
              attempts.slice(0, 10).map((item) => (
                <div className="row" key={item.id}>
                  <span>
                    {item.module_key} · {when(item.started_at)}
                  </span>
                  <Badge>{item.status.replaceAll("_", " ")}</Badge>
                  <Button variant="ghost" disabled={busy} onClick={() => void openAttempt(item.id)}>
                    {item.status === "in_progress" ? "Resume" : "Review"}
                  </Button>
                </div>
              ))
            )}
          </Card>
        </>
      )}
    </>
  );
}

const findingLabels: Record<
  SkillFinding["category"],
  { label: string; tone: "ok" | "info" | "warn" | "neutral" }
> = {
  evidence_supported: { label: "Evidence supported", tone: "ok" },
  declared_unverified: { label: "Declared knowledge", tone: "info" },
  contextual_signal: { label: "Observed evidence", tone: "info" },
  insufficient_evidence: { label: "Insufficient evidence", tone: "neutral" },
  requires_validation: { label: "Requires validation", tone: "warn" },
  demonstrated_gap: { label: "Supported knowledge gap", tone: "warn" },
};

function Constellation({ findings }: { findings: SkillFinding[] }) {
  const nodes = findings.map((finding, index) => {
    const angle = (index * 2 * Math.PI) / findings.length - Math.PI / 2;
    return { finding, x: 115 + Math.cos(angle) * 81, y: 110 + Math.sin(angle) * 81 };
  });
  const colors = { ok: "var(--ok)", warn: "var(--accent)", info: "var(--info)", neutral: "var(--muted)" };
  return (
    <Card className="stack constellation-panel">
      <h2>Skill constellation</h2>
      <div className="constellation-layout">
        <svg viewBox="0 0 230 220" aria-hidden="true">
          <g fill="none" stroke="var(--border)">
            <circle cx="115" cy="110" r="99" strokeDasharray="2 6" />
            <circle cx="115" cy="110" r="81" />
            <circle cx="115" cy="110" r="34" />
            <path d="M10 110h210M115 5v210" />
          </g>
          {nodes.map(({ finding, x, y }, index) => (
            <g key={finding.skill_key}>
              <path
                d={"M115 110 L" + x + " " + y}
                stroke={colors[findingLabels[finding.category].tone]}
                opacity=".48"
              />
              <circle
                cx={x}
                cy={y}
                r="10"
                fill="var(--surface-dark)"
                stroke={colors[findingLabels[finding.category].tone]}
              />
              <text
                x={x}
                y={y}
                dominantBaseline="central"
                textAnchor="middle"
                fill="var(--text)"
                fontSize="13"
              >
                {index + 1}
              </text>
            </g>
          ))}
        </svg>
        <ol className="plain constellation-legend">
          {findings.map((finding, index) => (
            <li key={finding.skill_key}>
              <span className="node-index" style={{ color: colors[findingLabels[finding.category].tone] }}>
                {index + 1}
              </span>
              <div>
                <strong>{finding.skill_label}</strong>
                <small>{findingLabels[finding.category].label}</small>
              </div>
            </li>
          ))}
        </ol>
      </div>
      <p className="muted">Each node represents one skill. Labels indicate its current evidence category.</p>
    </Card>
  );
}

function SnapshotTimeline({ current }: { current: Snapshot }) {
  const [snapshots, setSnapshots] = useState<Snapshot[]>([]);
  useEffect(() => {
    let live = true;
    listSnapshots(4).then(
      (page) => {
        if (live && Array.isArray(page?.items)) setSnapshots(page.items);
      },
      () => {},
    );
    return () => {
      live = false;
    };
  }, [current.id]);
  const entries = [current, ...snapshots.filter((item) => item.id !== current.id)].slice(0, 4);
  return (
    <Card className="stack snapshot-timeline">
      <h2>Snapshot history</h2>
      <ol className="plain" role="list">
        {entries.map((item) => (
          <li key={item.id}>
            <time dateTime={item.generated_at}>{when(item.generated_at)}</time>
            <small>
              {item.findings.length} findings /{" "}
              {item.direction_key?.replaceAll("_", " ") ?? "Direction pending"}
            </small>
          </li>
        ))}
      </ol>
      <Link className="inline-action" to="/history">
        Open history and comparisons
      </Link>
    </Card>
  );
}

export function Findings() {
  const [latest, reload] = useLatest();
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  async function generate() {
    setBusy(true);
    setFailure(null);
    try {
      await createSnapshot();
      reload();
    } catch (cause) {
      setFailure(friendly(cause));
    } finally {
      setBusy(false);
    }
  }
  if (latest.s === "loading") return <Loading />;
  if (latest.s === "error") return <ErrorState message={latest.message} onRetry={reload} />;
  if (latest.s === "empty")
    return (
      <section className="stack">
        <PageHeader title="What the evidence says." />
        <Card className="stack">
          <h2>Career intelligence snapshot</h2>
          <p>No snapshot exists yet. Generate one to review available evidence and gaps.</p>
          <Button disabled={busy} onClick={() => void generate()}>
            {busy ? "Generating…" : "Generate snapshot"}
          </Button>
        </Card>
      </section>
    );
  const { a } = latest;
  return (
    <section className="stack">
      <PageHeader
        title="What the evidence says."
        eyebrow="Career insights"
        annotation={"A clearer picture\nof your development."}
        sub={`${a.direction_key?.replaceAll("_", " ") ?? "Direction not selected"} · ${when(a.generated_at)} · engine ${a.engine_version}`}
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
      {a.assessment_status === "insufficient_profile" ? (
        <EmptyState title="Profile is incomplete" hint={a.limitations.join(" ")} />
      ) : (
        <>
          <div className="findings-pair">
            <Card className="stack strengths">
              <h2>Strengths</h2>
              {a.findings.some((finding) => finding.category === "evidence_supported") ? (
                <ul className="plain">
                  {a.findings
                    .filter((finding) => finding.category === "evidence_supported")
                    .map((finding) => (
                      <li key={finding.skill_key}>
                        <strong>{finding.skill_label}</strong>
                        <p className="muted">{finding.explanation}</p>
                      </li>
                    ))}
                </ul>
              ) : (
                <p className="muted">No evidence-supported strengths in this snapshot.</p>
              )}
            </Card>
            <Card className="stack growth-areas">
              <h2>Growth areas</h2>
              {a.findings.some(
                (finding) =>
                  finding.category === "demonstrated_gap" || finding.category === "requires_validation",
              ) ? (
                <ul className="plain">
                  {a.findings
                    .filter(
                      (finding) =>
                        finding.category === "demonstrated_gap" || finding.category === "requires_validation",
                    )
                    .map((finding) => (
                      <li key={finding.skill_key}>
                        <strong>{finding.skill_label}</strong>
                        <p className="muted">{findingLabels[finding.category].label}</p>
                      </li>
                    ))}
                </ul>
              ) : (
                <p className="muted">
                  No supported gaps in this snapshot. Insufficient evidence remains visible in the
                  constellation.
                </p>
              )}
              <Link className="inline-action" to="/plan">
                Review development actions
              </Link>
            </Card>
          </div>
          <div className="findings-visuals">
            <Constellation findings={a.findings} />
            <SnapshotTimeline current={a} />
          </div>
          <div className="row between">
            <h2>Evidence details</h2>
            <p className="muted">
              Ruleset {a.ruleset_version} / taxonomy {a.taxonomy_version} / digest{" "}
              {a.inputs_digest.slice(0, 12)}
            </p>
          </div>
          {a.findings.map((finding) => (
            <details className="finding-record" key={finding.skill_key}>
              <summary>
                <strong>{finding.skill_label}</strong>
                <Badge tone={findingLabels[finding.category].tone}>
                  {finding.category.replaceAll("_", " ")}
                </Badge>
              </summary>
              <div className="stack">
                <p>
                  <strong>Capability:</strong> {finding.capability.replaceAll("_", " ")} ·{" "}
                  <strong>Evidence:</strong> {finding.evidence_status.replaceAll("_", " ")} ·{" "}
                  <strong>Confidence:</strong> {finding.confidence}
                </p>
                <p>
                  <strong>Career target:</strong> level {finding.target_level} ({finding.criticality}); status{" "}
                  {finding.gap_status.replaceAll("_", " ")}
                  {finding.gap_size !== null ? `, difference ${finding.gap_size}` : ""}.
                </p>
                {finding.target_exceeds_ceiling && (
                  <p>The career reference target exceeds the supported evidence ceiling for this skill.</p>
                )}
                <p>{finding.explanation}</p>
                <p>
                  <strong>Rules:</strong> {finding.rule_ids.join(", ")}
                </p>
                {finding.assessment_repeated && (
                  <p>Repeated assessment items are disclosed; they cannot support an improvement claim.</p>
                )}
                <p>
                  <strong>Available information:</strong>{" "}
                  {finding.declared_level !== null
                    ? `declared level ${["", "beginner", "intermediate", "advanced"][finding.declared_level]}`
                    : "no self-declared level"}
                  {` · declaration ${finding.declaration_status}`}
                  {` · ${finding.observed_signal_count} current contextual signals · ${finding.stale_evidence_count} stale records`}
                </p>
                {finding.evidence_refs.length > 0 && (
                  <ul>
                    {finding.evidence_refs.map((reference) => (
                      <li key={reference.id}>
                        {reference.source} · {reference.evidence_type} · {reference.strength_class} ·{" "}
                        {reference.freshness} · collected {when(reference.collected_at)} ·{" "}
                        {reference.provenance} · ref {reference.id}
                      </li>
                    ))}
                  </ul>
                )}
                {finding.limitations.map((limitation) => (
                  <p className="muted" key={limitation}>
                    {limitation}
                  </p>
                ))}
              </div>
            </details>
          ))}
          <Card className="stack">
            <h3>Snapshot limitations</h3>
            <ul>
              {a.limitations.map((limitation) => (
                <li key={limitation}>{limitation}</li>
              ))}
            </ul>
          </Card>
        </>
      )}
    </section>
  );
}

function AttemptView({
  attempt,
  busy,
  savingId,
  onChange,
  onSubmit,
}: {
  attempt: AssessmentAttempt;
  busy: boolean;
  savingId: string | null;
  onChange: (itemId: string, response: string | string[]) => void;
  onSubmit: () => void;
}) {
  const answered = attempt.items.filter((item) => item.response !== null).length;
  const submitted = attempt.status === "submitted";
  return (
    <section className="stack" aria-label={`${attempt.module_key} assessment`}>
      <Card className="stack">
        <div className="row">
          <h2>{attempt.module_key} assessment</h2>
          <Badge>{submitted ? "Submitted" : attempt.status.replaceAll("_", " ")}</Badge>
        </div>
        <p>
          {answered} of {attempt.items.length} answered · bank {attempt.bank_version}
          {attempt.repeated_items ? " · includes previously seen questions" : ""}
        </p>
        <progress value={answered} max={attempt.items.length} aria-label="Assessment progress" />
      </Card>
      {attempt.items.map((item) => (
        <Card className="stack assessment-question" key={item.id}>
          <div className="row">
            <h3>Question {item.position}</h3>
            <Badge>
              Level {item.level} · {item.kind}
            </Badge>
          </div>
          <p>{item.stem}</p>
          {item.kind === "exact" ? (
            <label className="field">
              Your answer
              <input
                aria-label={`Answer question ${item.position}`}
                value={typeof item.response === "string" ? item.response : ""}
                disabled={submitted || savingId === item.id}
                onChange={(event) => onChange(item.id, event.target.value)}
              />
            </label>
          ) : item.kind === "single" ? (
            <fieldset className="answer-options" disabled={submitted || savingId === item.id}>
              <legend>Choose one answer</legend>
              {item.options?.map((option) => (
                <label className="choice" key={option.id}>
                  <input
                    type="radio"
                    name={item.id}
                    checked={item.response === option.id}
                    onChange={() => onChange(item.id, option.id)}
                  />
                  {option.text}
                </label>
              ))}
            </fieldset>
          ) : (
            <fieldset className="answer-options" disabled={submitted || savingId === item.id}>
              <legend>Choose all that apply</legend>
              {item.options?.map((option) => {
                const chosen = Array.isArray(item.response) ? item.response : [];
                return (
                  <label className="choice" key={option.id}>
                    <input
                      type="checkbox"
                      checked={chosen.includes(option.id)}
                      onChange={(event: ChangeEvent<HTMLInputElement>) =>
                        onChange(
                          item.id,
                          event.target.checked
                            ? [...chosen, option.id].sort()
                            : chosen.filter((value) => value !== option.id),
                        )
                      }
                    />
                    {option.text}
                  </label>
                );
              })}
            </fieldset>
          )}
          {savingId === item.id && (
            <p className="muted" role="status">
              Saving answer…
            </p>
          )}
          {submitted && (
            <p>
              <strong>{item.is_correct ? "Correct" : "Not correct"}.</strong> {item.explanation}
            </p>
          )}
        </Card>
      ))}
      {submitted ? (
        <Card className="stack">
          <h2>Results</h2>
          {attempt.results?.map((result) => (
            <p key={result.skill_key}>
              <strong>{result.skill_key}</strong>: {result.result_status.replaceAll("_", " ")} · level{" "}
              {result.level ?? "not established"} · level 1 {result.l1_correct}/{result.l1_total} · level 2{" "}
              {result.l2_correct}/{result.l2_total}
            </p>
          ))}
        </Card>
      ) : (
        <Button disabled={busy || savingId !== null} onClick={onSubmit}>
          {busy ? "Submitting…" : "Review and submit"}
        </Button>
      )}
    </section>
  );
}
