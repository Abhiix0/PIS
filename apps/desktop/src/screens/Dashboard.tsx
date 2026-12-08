import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError } from "../api/client";
import {
  getDeclarations,
  getDirections,
  getIntegrations,
  getMe,
  getProjects,
  getSkills,
  type Skill,
  putProfile,
  type Direction,
  type Evidence,
  type Integration,
  type Profile,
  type ProjectEvidence,
} from "../api/v1";
import { Badge, Button, Card, ErrorState, Input, Loading, PageHeader, Select } from "../components";

export const friendly = (e: unknown) =>
  e instanceof ApiError
    ? e.kind === "network" || e.kind === "timeout"
      ? "Cannot reach the server. Check your connection and try again."
      : e.status === 403
        ? "You don't have permission to do that. Contact support if this is unexpected."
        : e.status === 429
          ? "Too many requests. Wait a moment and try again."
          : `${e.message}${e.requestId ? ` (ref ${e.requestId})` : ""}`
    : "Something went wrong.";

// Mirrors the server's limits; the server remains the authority.
export function validate(f: { display_name: string; graduation_year: string; cgpa: string }) {
  const err: Record<string, string> = {};
  if (!f.display_name.trim() || f.display_name.trim().length > 80)
    err.display_name = "Enter a name (1–80 characters).";
  const y = f.graduation_year.trim();
  if (y && !(/^\d{4}$/.test(y) && +y >= 2000 && +y <= 2100))
    err.graduation_year = "Enter a year between 2000 and 2100.";
  const c = f.cgpa.trim();
  if (c && !(/^\d+(\.\d{1,2})?$/.test(c) && +c >= 0 && +c <= 10))
    err.cgpa = "CGPA must be between 0 and 10, with up to two decimal places.";
  return err;
}

function ProfileForm({ initial, onSaved }: { initial: Profile | null; onSaved: (p: Profile) => void }) {
  const [directions, setDirections] = useState<Direction[]>([]);
  const [f, setF] = useState({
    display_name: initial?.display_name ?? "",
    institution: initial?.institution ?? "",
    degree_field: initial?.degree_field ?? initial?.branch ?? "",
    graduation_year: initial?.graduation_year?.toString() ?? "",
    cgpa: initial?.cgpa?.toString() ?? "",
    direction_key: initial?.direction_key ?? "",
  });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [failure, setFailure] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const submission = useRef(false);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) =>
    setF({ ...f, [k]: e.target.value });

  useEffect(() => {
    getDirections().then(setDirections, (e) => setFailure(friendly(e)));
  }, []);

  async function submit(ev: FormEvent) {
    ev.preventDefault();
    if (submission.current) return;
    const v = validate(f);
    setErrors(v);
    if (Object.keys(v).length) return;
    submission.current = true;
    setSaving(true);
    setFailure(null);
    try {
      onSaved(
        await putProfile({
          display_name: f.display_name.trim(),
          institution: f.institution.trim() || null,
          degree_field: f.degree_field.trim() || null,
          graduation_year: f.graduation_year.trim() ? +f.graduation_year : null,
          cgpa: f.cgpa.trim() ? +f.cgpa : null,
          direction_key: f.direction_key || null,
        }),
      );
    } catch (e) {
      setFailure(friendly(e)); // the form keeps the user's input so they can retry
    } finally {
      submission.current = false;
      setSaving(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="stack">
      <Input label="Name" value={f.display_name} onChange={set("display_name")} error={errors.display_name} />
      <Input label="Educational institution (optional)" value={f.institution} onChange={set("institution")} />
      <Input
        label="Degree or field of study (optional)"
        value={f.degree_field}
        onChange={set("degree_field")}
      />
      <Input
        label="Graduation year"
        inputMode="numeric"
        value={f.graduation_year}
        onChange={set("graduation_year")}
        error={errors.graduation_year}
      />
      <Input label="CGPA" inputMode="decimal" value={f.cgpa} onChange={set("cgpa")} error={errors.cgpa} />
      <Select label="Career direction" value={f.direction_key} onChange={set("direction_key")}>
        <option value="">Choose a direction</option>
        {directions.map((direction) => (
          <option key={direction.key} value={direction.key}>
            {direction.label}
          </option>
        ))}
      </Select>
      {failure && (
        <p role="alert" className="err">
          ! {failure}
        </p>
      )}
      <div>
        <Button type="submit" disabled={saving}>
          {saving ? "Saving…" : "Save profile"}
        </Button>
      </div>
    </form>
  );
}

export default function Dashboard({ onProfileSaved }: { onProfileSaved?: (profile: Profile) => void } = {}) {
  const [data, setData] = useState<{ profile: Profile | null } | null>(null);
  const [context, setContext] = useState<{
    declarations: Evidence[];
    projects: ProjectEvidence[];
    integrations: Integration[];
  } | null>(null);
  const [catalogue, setCatalogue] = useState<Skill[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);

  const load = useCallback(() => {
    getMe().then(
      (me) => setData({ profile: me.profile }),
      (e) => setError(friendly(e)),
    );
  }, []);
  useEffect(load, [load]);
  useEffect(() => {
    let live = true;
    getSkills().then(
      (skills) => {
        if (live && Array.isArray(skills)) setCatalogue(skills);
      },
      () => {},
    );
    Promise.all([getDeclarations(), getProjects(), getIntegrations()]).then(
      ([declarations, projects, integrations]) =>
        live && setContext({ declarations, projects, integrations: integrations.items }),
      () => live && setContext({ declarations: [], projects: [], integrations: [] }),
    );
    return () => {
      live = false;
    };
  }, []);

  if (error)
    return (
      <ErrorState
        message={error}
        onRetry={() => {
          setError(null);
          load();
        }}
      />
    );
  if (!data) return <Loading />;
  const { profile } = data;
  return (
    <>
      <PageHeader
        title="Your developer profile."
        eyebrow="Profile dossier"
        annotation={"A living record\nof your journey."}
        sub="Self-reported details. CGPA is user-entered and not verified."
        actions={
          profile && !editing ? (
            <Button variant="ghost" onClick={() => setEditing(true)}>
              Edit profile
            </Button>
          ) : undefined
        }
      />
      {!profile || editing ? (
        <Card className="stack" aria-labelledby="h-profile">
          <h2 id="h-profile">{profile ? "Edit profile" : "Create your profile"}</h2>
          {!profile && <p>No profile yet. Add your details to get started.</p>}
          <ProfileForm
            initial={profile}
            onSaved={(p) => {
              setData({ ...data, profile: p });
              onProfileSaved?.(p);
              setEditing(false);
            }}
          />
        </Card>
      ) : (
        <div className="profile-layout">
          <Card className="profile-dossier stack">
            <div className="profile-identity">
              <span className="profile-monogram" aria-hidden="true">
                {profile.display_name
                  .trim()
                  .split(/\s+/)
                  .slice(0, 2)
                  .map((part) => Array.from(part)[0])
                  .join("")}
              </span>
              <div className="stack tight">
                <span className="eyebrow">STUDENT DOSSIER · SELF-REPORTED</span>
                <h2>{profile.display_name}</h2>
                <p>
                  {profile.degree_field ?? profile.branch ?? "Field of study not provided"}
                  {profile.institution ? ` · ${profile.institution}` : ""}
                </p>
              </div>
            </div>
          </Card>
          <Card className="stack profile-education">
            <h2>Education</h2>
            <div className="profile-detail-grid">
              <div>
                <span className="eyebrow">CAREER DIRECTION</span>
                <strong>{profile.direction_key?.replaceAll("_", " ") ?? "Not selected"}</strong>
              </div>
              <div>
                <span className="eyebrow">GRADUATION YEAR</span>
                <strong>{profile.graduation_year ?? "Not provided"}</strong>
              </div>
              <div>
                <span className="eyebrow">CGPA · CONTEXT ONLY</span>
                <strong>{profile.cgpa ?? "Not provided"}</strong>
              </div>
            </div>
            <p className="muted">
              Education and CGPA are contextual profile details. They do not establish technical capability.
            </p>
          </Card>
          <Card className="stack declared-profile">
            <h2>Core skills</h2>
            {context?.declarations.length ? (
              <ul className="plain">
                {context.declarations.map((entry) => {
                  const key =
                    typeof entry.payload.skill_key === "string"
                      ? entry.payload.skill_key
                      : entry.skill_keys[0];
                  const label =
                    catalogue.find((skill) => skill.key === key)?.label ?? key?.replaceAll("_", " ");
                  return (
                    label && (
                      <li key={entry.id} className="row between">
                        <strong>{label}</strong>
                        {typeof entry.payload.level === "string" && <Badge>{entry.payload.level}</Badge>}
                      </li>
                    )
                  );
                })}
              </ul>
            ) : (
              <p className="muted">No skills declared yet.</p>
            )}
          </Card>
          <Card className="stack">
            <span className="eyebrow">CONNECTED SOURCE</span>
            <h2>Public GitHub</h2>
            <p>
              {context?.integrations.find((i) => i.provider === "github" && i.status !== "disconnected")
                ?.external_username ?? "No public account connected"}
            </p>
            <p className="muted">
              {context?.integrations.find((i) => i.provider === "github" && i.status !== "disconnected")
                ?.last_success_at
                ? `Last successful sync ${new Date(context.integrations.find((i) => i.provider === "github")!.last_success_at!).toLocaleString()}`
                : "Connect an account to add public repository context."}
            </p>
          </Card>
          <Card className="stack">
            <span className="eyebrow">PROJECT EVIDENCE</span>
            <h2>
              {context?.projects.length ?? "—"} submitted{" "}
              {context?.projects.length === 1 ? "project" : "projects"}
            </h2>
            <p>Claims stay unverified unless a defined public-repository check supports them.</p>
          </Card>
        </div>
      )}
    </>
  );
}
