import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError } from "../api/client";
import {
  createProject,
  deleteProject,
  evaluateProject,
  getProjectClaims,
  getProjectEvaluation,
  getProjects,
  getProjectRubric,
  getSkills,
  putProjectClaims,
  updateProject,
  type ProjectEvidence,
  type ProjectCriterion,
  type ProjectEvaluation,
  type Skill,
} from "../api/v1";
import { Badge, Button, Card, ErrorState, Input, Loading, PageHeader, Select } from "../components";
import { friendly } from "../api/friendly";

function publicReference(value: string | null) {
  try {
    const url = value ? new URL(value) : null;
    return url && ["https:", "http:"].includes(url.protocol) && !url.username && !url.password
      ? url.href
      : null;
  } catch {
    return null;
  }
}

export default function SkillsEvidence() {
  const [skills, setSkills] = useState<Skill[] | null>(null);
  const [projects, setProjects] = useState<ProjectEvidence[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [reference, setReference] = useState("");
  const [contributions, setContributions] = useState("");
  const [projectSkills, setProjectSkills] = useState<string[]>([]);
  const [adding, setAdding] = useState(false);
  const [confirmRemove, setConfirmRemove] = useState(false);
  const editor = useRef<HTMLElement>(null);
  useEffect(() => {
    if (adding) editor.current?.querySelector("input")?.focus();
  }, [adding]);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [selectedVerification, setSelectedVerification] = useState<string | null>(null);
  const [rubricVersion, setRubricVersion] = useState("");
  const [rubric, setRubric] = useState<ProjectCriterion[] | null>(null);
  const [pointers, setPointers] = useState<Record<string, string>>({});
  const [evaluation, setEvaluation] = useState<ProjectEvaluation | null>(null);
  const [claimsSaved, setClaimsSaved] = useState(true);
  const [projectQuery, setProjectQuery] = useState("");
  const [evidenceFilter, setEvidenceFilter] = useState("");

  async function reload() {
    setError(null);
    try {
      const [catalog, submitted] = await Promise.all([getSkills(), getProjects()]);
      setSkills(catalog);
      setProjects(submitted);
    } catch (e) {
      setError(friendly(e));
    }
  }
  useEffect(() => {
    let active = true;
    Promise.all([getSkills(), getProjects()]).then(
      ([catalog, submitted]) => {
        if (!active) return;
        setSkills(catalog);
        setProjects(submitted);
      },
      (e) => active && setError(friendly(e)),
    );
    return () => {
      active = false;
    };
  }, []);
  if (error && !skills) return <ErrorState message={error} onRetry={() => void reload()} />;
  if (!skills) return <Loading />;

  async function submitProject(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const payload = {
        title,
        description,
        reference: reference || null,
        skill_keys: projectSkills,
        contributions,
      };
      if (editingId) {
        await updateProject(editingId, payload);
        if (selectedVerification === editingId) {
          setSelectedVerification(null);
          setEvaluation(null);
          setRubric(null);
          setPointers({});
        }
      } else await createProject(payload);
      setAdding(false);
      setEditingId(null);
      setTitle("");
      setDescription("");
      setReference("");
      setContributions("");
      setProjectSkills([]);
      await reload();
    } catch (e) {
      setError(friendly(e));
    } finally {
      setBusy(false);
    }
  }
  async function removeProject(id: string) {
    setBusy(true);
    try {
      await deleteProject(id);
      setSelectedVerification(null);
      setConfirmRemove(false);
      await reload();
    } catch (e) {
      setError(friendly(e));
    } finally {
      setBusy(false);
    }
  }

  async function openVerification(project: ProjectEvidence) {
    setBusy(true);
    setError(null);
    setEvaluation(null);
    setSelectedVerification(project.id);
    setConfirmRemove(false);
    setRubric(null);
    setPointers({});
    try {
      const [definitions, claims] = await Promise.all([getProjectRubric(), getProjectClaims(project.id)]);
      setRubric(definitions.criteria);
      setRubricVersion(definitions.version);
      setPointers(Object.fromEntries(claims.map((claim) => [claim.criterion_key, claim.pointer_path ?? ""])));
      setClaimsSaved(true);
      try {
        setEvaluation(await getProjectEvaluation(project.id));
      } catch (cause) {
        // A new or changed project has no current verification run yet.
        if (!(cause instanceof ApiError) || cause.status !== 404) throw cause;
      }
    } catch (cause) {
      setError(friendly(cause));
    } finally {
      setBusy(false);
    }
  }

  async function saveProjectClaims(projectId: string) {
    if (!rubric) return;
    setBusy(true);
    setError(null);
    try {
      const items = rubric.flatMap((criterion) => {
        const pointer = pointers[criterion.key]?.trim();
        return criterion.needs_pointer && pointer
          ? [
              {
                criterion_key: criterion.key,
                pointer_path: pointer,
                start_line: null,
                end_line: null,
              },
            ]
          : [];
      });
      const saved = await putProjectClaims(projectId, items);
      setPointers(Object.fromEntries(saved.map((claim) => [claim.criterion_key, claim.pointer_path ?? ""])));
      setClaimsSaved(true);
    } catch (cause) {
      setError(friendly(cause));
    } finally {
      setBusy(false);
    }
  }

  async function verifyProject(projectId: string) {
    setBusy(true);
    setError(null);
    try {
      const result = await evaluateProject(projectId);
      setEvaluation(result);
      await reload();
    } catch (cause) {
      setError(friendly(cause));
    } finally {
      setBusy(false);
    }
  }
  function editProject(project: ProjectEvidence) {
    setAdding(true);
    setEditingId(project.id);
    setTitle(project.title);
    setDescription(project.description);
    setReference(project.reference ?? "");
    setContributions(project.contributions);
    setProjectSkills(project.skill_keys);
  }

  const visibleProjects = projects.filter(
    (project) =>
      (!evidenceFilter || project.verification_status === evidenceFilter) &&
      [project.title, project.description, project.repository, project.reference, ...project.skill_keys]
        .join(" ")
        .toLocaleLowerCase()
        .includes(projectQuery.trim().toLocaleLowerCase()),
  );

  return (
    <>
      <PageHeader
        title="Your build log."
        eyebrow="Projects"
        annotation={"Real work.\nReal skills.\nReal evidence."}
        sub="Projects, repositories and contributions that document your engineering work."
      />
      {error && (
        <p role="alert" className="err">
          {error}
        </p>
      )}
      <section className="stack build-log" aria-label="Project evidence">
        {adding ? (
          <section className="project-editor" ref={editor}>
            <h2>{editingId ? "Edit project evidence" : "Add project evidence"}</h2>
            <form className="stack project-form" onSubmit={(e) => void submitProject(e)}>
              <Input
                label="Project title"
                value={title}
                maxLength={120}
                onChange={(e) => setTitle(e.target.value)}
              />
              <label>
                Description
                <textarea
                  required
                  maxLength={4000}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                />
              </label>
              <Input
                label="Repository or artifact reference (optional)"
                value={reference}
                onChange={(e) => setReference(e.target.value)}
              />
              <label>
                Your contributions
                <textarea
                  required
                  maxLength={4000}
                  value={contributions}
                  onChange={(e) => setContributions(e.target.value)}
                />
              </label>
              <label>
                Associated skills
                <select
                  multiple
                  value={projectSkills}
                  onChange={(e) => setProjectSkills(Array.from(e.target.selectedOptions, (o) => o.value))}
                >
                  {skills.map((skill) => (
                    <option value={skill.key} key={skill.key}>
                      {skill.label}
                    </option>
                  ))}
                </select>
              </label>
              <div className="row">
                <Button
                  type="submit"
                  disabled={busy || !title.trim() || !description.trim() || !contributions.trim()}
                >
                  {editingId ? "Update project" : "Save project"}
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => {
                    setAdding(false);
                    setEditingId(null);
                    setTitle("");
                    setDescription("");
                    setReference("");
                    setContributions("");
                    setProjectSkills([]);
                  }}
                >
                  Cancel
                </Button>
              </div>
            </form>
          </section>
        ) : (
          !selectedVerification && (
            <div className="project-toolbar">
              <Input
                label="Find a project"
                value={projectQuery}
                onChange={(e) => setProjectQuery(e.target.value)}
              />
              <Select
                label="Evidence status"
                value={evidenceFilter}
                onChange={(event) => setEvidenceFilter(event.target.value)}
              >
                <option value="">All statuses</option>
                {[...new Set(projects.map((project) => project.verification_status))].sort().map((status) => (
                  <option key={status} value={status}>
                    {status.replaceAll("_", " ")}
                  </option>
                ))}
              </Select>
              <Button onClick={() => setAdding(true)}>Add project evidence</Button>
            </div>
          )
        )}
        {!adding &&
          (!projects.length ? (
            <p>No project evidence submitted yet.</p>
          ) : (
            (selectedVerification
              ? projects.filter((p) => p.id === selectedVerification)
              : visibleProjects
            ).map((project) => (
              <article
                className={selectedVerification ? "stack project-dossier" : "project-dossier project-summary"}
                key={project.id}
              >
                {selectedVerification && (
                  <Button variant="ghost" onClick={() => setSelectedVerification(null)}>
                    ← Back to build log
                  </Button>
                )}
                <div className="project-identity">
                  <svg
                    viewBox="0 0 28 28"
                    width="28"
                    height="28"
                    fill="none"
                    stroke="currentColor"
                    aria-hidden="true"
                  >
                    <path d="m14 2 11 6v12l-11 6-11-6V8zm0 12L3 8m11 6 11-6m-11 6v12" />
                  </svg>
                  <div>
                    <div className="row">
                      <h3>{project.title}</h3>
                      <Badge>{project.verification_status.replaceAll("_", " ")}</Badge>
                    </div>
                    <p className={selectedVerification ? undefined : "project-teaser"}>
                      {project.description}
                    </p>
                  </div>
                  <div className="project-date">
                    <span className="eyebrow">Updated</span>
                    <time dateTime={project.updated_at}>
                      {new Date(project.updated_at).toLocaleDateString()}
                    </time>
                  </div>
                </div>
                <div className="project-support">
                  <div className="row" aria-label="Associated skills">
                    {project.skill_keys.map((key) => (
                      <Badge key={key}>
                        {skills.find((skill) => skill.key === key)?.label ?? key.replaceAll("_", " ")}
                      </Badge>
                    ))}
                  </div>
                  <div className="project-meta">
                    {selectedVerification && (
                      <details open className="project-detail">
                        <summary>Declared contributions</summary>
                        <p>{project.contributions}</p>
                      </details>
                    )}
                    {selectedVerification && publicReference(project.reference) && (
                      <a
                        href={publicReference(project.reference)!}
                        target="_blank"
                        rel="noreferrer"
                        aria-label="Supporting reference (opens in new window)"
                      >
                        Supporting reference <span aria-hidden="true">&#8599;</span>
                      </a>
                    )}
                    {project.repository && <p className="muted">Repository: {project.repository}</p>}
                    {project.evaluated_at && (
                      <p className="muted">
                        Verified on{" "}
                        <time dateTime={project.evaluated_at}>
                          {new Date(project.evaluated_at).toLocaleString()}
                        </time>
                      </p>
                    )}
                  </div>
                </div>
                <div className="row project-controls">
                  <Button variant="ghost" disabled={busy} onClick={() => void openVerification(project)}>
                    {selectedVerification ? "Refresh verification details" : "Open dossier"}
                  </Button>
                  {selectedVerification && (
                    <details className="project-options">
                      <summary>Project actions</summary>
                      <div className="row">
                        <Button variant="ghost" disabled={busy} onClick={() => editProject(project)}>
                          Edit project
                        </Button>
                        {confirmRemove ? (
                          <>
                            <span>Remove this project?</span>
                            <Button
                              variant="danger"
                              disabled={busy}
                              onClick={() => void removeProject(project.id)}
                            >
                              Confirm removal
                            </Button>
                            <Button variant="ghost" onClick={() => setConfirmRemove(false)}>
                              Keep project
                            </Button>
                          </>
                        ) : (
                          <Button variant="ghost" disabled={busy} onClick={() => setConfirmRemove(true)}>
                            Remove project
                          </Button>
                        )}
                      </div>
                    </details>
                  )}
                </div>
                {selectedVerification === project.id && rubric && (
                  <Card className="stack">
                    <h4>Public repository checks · rubric {evaluation?.rubric_version ?? rubricVersion}</h4>
                    <p className="muted">
                      Checks read public files at a pinned commit. File-shape checks do not assess quality or
                      prove authorship.
                    </p>
                    {rubric
                      .filter((criterion) => criterion.needs_pointer)
                      .map((criterion) => (
                        <Input
                          key={criterion.key}
                          label={`${criterion.key} · ${criterion.description}`}
                          value={pointers[criterion.key] ?? ""}
                          maxLength={512}
                          onChange={(event) => {
                            setClaimsSaved(false);
                            setPointers((current) => ({ ...current, [criterion.key]: event.target.value }));
                          }}
                          placeholder="Repository-relative path, for example src/routes.py"
                        />
                      ))}
                    <div className="row">
                      <Button
                        variant="ghost"
                        disabled={busy}
                        onClick={() => void saveProjectClaims(project.id)}
                      >
                        Save check pointers
                      </Button>
                      <Button
                        disabled={busy || !project.reference || !claimsSaved}
                        onClick={() => void verifyProject(project.id)}
                      >
                        {busy ? "Checking…" : "Verify public repository"}
                      </Button>
                    </div>
                    {evaluation && (
                      <div className="stack" aria-label="Project verification result">
                        <p>
                          {evaluation.repository} · {evaluation.status} · pinned{" "}
                          {evaluation.pinned_sha.slice(0, 12)}
                        </p>
                        {evaluation.results.map((result) => (
                          <p key={result.criterion_key}>
                            <strong>{result.criterion_key}</strong> · {result.skill_key} · {result.outcome} ·{" "}
                            {result.method === "H"
                              ? "heuristic shape check"
                              : "deterministic public API fact"}
                          </p>
                        ))}
                        <ul>
                          {evaluation.limitations.map((limitation) => (
                            <li key={limitation}>{limitation}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </Card>
                )}
              </article>
            ))
          ))}
        {!adding && !selectedVerification && projects.length > 0 && visibleProjects.length === 0 && (
          <p>No projects match this search or filter.</p>
        )}
      </section>
    </>
  );
}
