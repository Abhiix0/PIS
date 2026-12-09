import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getSkills, getDeclarations, putDeclarations, type Skill, type DeclarationLevel } from "../api/v1";
import { Button, Card, PageHeader, ErrorState, Loading } from "../components";
import { friendly } from "../api/friendly";
const LEVELS = ["none", "beginner", "intermediate", "advanced"] as const;
const declarationLevel = (value: unknown): DeclarationLevel | "" =>
  typeof value === "string" && LEVELS.includes(value as DeclarationLevel) ? (value as DeclarationLevel) : "";

export default function SkillDeclarations() {
  const [skills, setSkills] = useState<Skill[] | null>(null);
  const [levels, setLevels] = useState<Record<string, DeclarationLevel | "">>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let live = true;
    Promise.all([getSkills(), getDeclarations()]).then(
      ([catalog, entries]) => {
        if (!live) return;
        setSkills(catalog);
        setLevels(
          Object.fromEntries(
            entries.map((e) => [String(e.payload.skill_key), declarationLevel(e.payload.level)]),
          ),
        );
      },
      (e) => live && setError(friendly(e)),
    );
    return () => {
      live = false;
    };
  }, [attempt]);
  if (!skills)
    return error ? (
      <ErrorState
        message={error}
        onRetry={() => {
          setError(null);
          setAttempt((n) => n + 1);
        }}
      />
    ) : (
      <Loading />
    );
  async function saveDeclarations() {
    setBusy(true);
    setError(null);
    try {
      const items = Object.entries(levels).flatMap(([skill_key, level]) =>
        level ? [{ skill_key, level }] : [],
      );
      const entries = await putDeclarations(items);
      setLevels(
        Object.fromEntries(
          entries.map((e) => [String(e.payload.skill_key), declarationLevel(e.payload.level)]),
        ),
      );
      setSaved(true);
    } catch (e) {
      setError(friendly(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <PageHeader
        title="Declared skills."
        eyebrow="Profile dossier"
        actions={
          <Link className="inline-action" to="/profile">
            Return to profile
          </Link>
        }
      />
      {error && <p role="alert">{error}</p>}
      {saved && <p role="status">Declarations saved.</p>}
      <Card className="stack">
        <div className="section-heading">
          <span className="eyebrow">DECLARED KNOWLEDGE</span>
          <h2>Skill self-assessment</h2>
        </div>
        <p className="muted">
          Declarations describe your current familiarity. They are not assessed or verified capability. Leave
          a skill unanswered when you do not want to make a declaration.
        </p>
        {skills.map((skill) => (
          <label className="row between skill-row" key={skill.key}>
            <span>
              <strong>{skill.label}</strong>
              <small className="muted">
                {skill.dimension_label} · {skill.description}
              </small>
            </span>
            <select
              aria-label={`${skill.label} self-assessment`}
              value={levels[skill.key] ?? ""}
              disabled={busy}
              onChange={(event) => {
                const level = declarationLevel(event.target.value);
                setSaved(false);
                setLevels((old) => ({ ...old, [skill.key]: level }));
              }}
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
          Save skill declarations
        </Button>
      </Card>
    </>
  );
}
