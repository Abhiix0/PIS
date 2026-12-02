import { useEffect, useState, type FormEvent } from "react";
import {
  createProject,
  deleteProject,
  getDeclarations,
  getProjects,
  getSkills,
  putDeclarations,
  updateProject,
  type Evidence,
  type DeclarationLevel,
  type ProjectEvidence,
  type Skill,
} from "../api/v1";
import { Button, Card, ErrorState, Input, Loading, PageHeader } from "../components";
import { friendly } from "./Dashboard";

const LEVELS = ["none", "beginner", "intermediate", "advanced"] as const;
const declarationLevel = (value: unknown): DeclarationLevel | "" =>
  typeof value === "string" && LEVELS.includes(value as DeclarationLevel) ? (value as DeclarationLevel) : "";

export default function SkillsEvidence() {
  const [skills, setSkills] = useState<Skill[] | null>(null);
  const [declarations, setDeclarations] = useState<Evidence[]>([]);
  const [projects, setProjects] = useState<ProjectEvidence[]>([]);
  const [levels, setLevels] = useState<Record<string, DeclarationLevel | "">>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [reference, setReference] = useState("");
  const [contributions, setContributions] = useState("");
  const [projectSkills, setProjectSkills] = useState<string[]>([]);
  const [editingId, setEditingId] = useState<string | null>(null);

  async function reload() {
    setError(null);
    try {
      const [catalog, declared, submitted] = await Promise.all([
        getSkills(),
        getDeclarations(),
        getProjects(),
      ]);
      setSkills(catalog);
      setDeclarations(declared);
      setProjects(submitted);
      setLevels(
        Object.fromEntries(
          declared.map((item) => [String(item.payload.skill_key), declarationLevel(item.payload.level)]),
        ),
      );
    } catch (e) {
      setError(friendly(e));
    }
  }
  useEffect(() => {
    let active = true;
    Promise.all([getSkills(), getDeclarations(), getProjects()]).then(
      ([catalog, declared, submitted]) => {
        if (!active) return;
        setSkills(catalog);
        setDeclarations(declared);
        setProjects(submitted);
        setLevels(
          Object.fromEntries(
            declared.map((item) => [String(item.payload.skill_key), declarationLevel(item.payload.level)]),
          ),
        );
      },
      (e) => active && setError(friendly(e)),
    );
    return () => {
      active = false;
    };
  }, []);
  if (error && !skills) return <ErrorState message={error} onRetry={() => void reload()} />;
  if (!skills) return <Loading />;

  async function saveDeclarations() {
    setBusy(true);
    setError(null);
    try {
      const items = Object.entries(levels).flatMap(([skill_key, level]) =>
        level ? [{ skill_key, level }] : [],
      );
      await putDeclarations(items);
      await reload();
    } catch (e) {
      setError(friendly(e));
    } finally {
      setBusy(false);
    }
  }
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
      if (editingId) await updateProject(editingId, payload);
      else await createProject(payload);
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
      await reload();
    } catch (e) {
      setError(friendly(e));
    } finally {
      setBusy(false);
    }
  }
  function editProject(project: ProjectEvidence) {
    setEditingId(project.id);
    setTitle(project.title);
    setDescription(project.description);
    setReference(project.reference ?? "");
    setContributions(project.contributions);
    setProjectSkills(project.skill_keys);
  }

  return (
    <>
      <PageHeader
        title="Skills and projects"
        sub="Self-assessments are declarations, not verified proficiency. Project claims remain unverified."
      />
      {error && (
        <p role="alert" className="err">
          {error}
        </p>
      )}
      <Card className="stack">
        <h2>Self-assessment</h2>
        <p className="muted">Choose “none” when you have no familiarity; unanswered items remain unknown.</p>
        {skills.map((skill) => (
          <label className="row between" key={skill.key}>
            <span>
              <strong>{skill.label}</strong>
              <small className="muted">
                {skill.dimension_label} · {skill.description}
              </small>
            </span>
            <select
              aria-label={`${skill.label} self-assessment`}
              value={levels[skill.key] ?? ""}
              onChange={(e) =>
                setLevels((old) => ({ ...old, [skill.key]: declarationLevel(e.target.value) }))
              }
            >
              <option value="">Unanswered</option>
              {LEVELS.map((level) => (
                <option key={level} value={level}>
                  {level}
                </option>
              ))}
            </select>
          </label>
        ))}
        <Button disabled={busy} onClick={() => void saveDeclarations()}>
          Save self-assessment
        </Button>
        <p className="muted">
          {declarations.length} declared skills saved. These responses do not demonstrate capability.
        </p>
      </Card>
      <Card className="stack">
        <h2>Project evidence</h2>
        <form className="stack" onSubmit={(e) => void submitProject(e)}>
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
            {editingId && (
              <Button
                type="button"
                variant="ghost"
                onClick={() => {
                  setEditingId(null);
                  setTitle("");
                  setDescription("");
                  setReference("");
                  setContributions("");
                  setProjectSkills([]);
                }}
              >
                Cancel edit
              </Button>
            )}
          </div>
        </form>
        {!projects.length ? (
          <p>No project evidence submitted yet.</p>
        ) : (
          projects.map((project) => (
            <article className="stack" key={project.id}>
              <h3>
                {project.title} <span className="muted">· {project.verification_status}</span>
              </h3>
              <p>{project.description}</p>
              <p>{project.contributions}</p>
              {project.reference && (
                <a href={project.reference} target="_blank" rel="noreferrer">
                  Supporting reference
                </a>
              )}
              <p className="muted">Skills: {project.skill_keys.join(", ") || "none selected"}</p>
              <div className="row">
                <Button variant="ghost" disabled={busy} onClick={() => editProject(project)}>
                  Edit project
                </Button>
                <Button variant="ghost" disabled={busy} onClick={() => void removeProject(project.id)}>
                  Remove project
                </Button>
              </div>
            </article>
          ))
        )}
      </Card>
    </>
  );
}
