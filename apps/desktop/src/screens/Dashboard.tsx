import { Link } from "react-router-dom";
import { Resource, useResource } from "./Resource";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { friendly } from "../api/friendly";
import {
  getDeclarations,
  getDirections,
  getIntegrations,
  getMe,
  getProjects,
  getSkills,
  putProfile,
  type Direction,
  type Profile,
} from "../api/v1";
import { Badge, Button, Card, ErrorState, Input, Loading, PageHeader, Select } from "../components";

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
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);

  const load = useCallback(() => {
    getMe().then(
      (me) => setData({ profile: me.profile }),
      (e) => setError(friendly(e)),
    );
  }, []);
  useEffect(load, [load]);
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
        <ProfileRecord profile={profile} />
      )}
    </>
  );
}
function ProfileRecord({ profile }: { profile: Profile }) {
  const declarations = useResource(getDeclarations);
  const catalogue = useResource(getSkills);
  const projects = useResource(getProjects);
  const integrations = useResource(getIntegrations);
  return (
    <article className="profile-record">
      <header className="profile-identity">
        <span className="profile-monogram" aria-hidden="true">
          {profile.display_name
            .trim()
            .split(/\s+/)
            .slice(0, 2)
            .map((part) => Array.from(part)[0])
            .join("")}
        </span>
        <div>
          <span className="eyebrow">Developer dossier</span>
          <h2>{profile.display_name}</h2>
          <p>{profile.direction_key?.replaceAll("_", " ") ?? "Career direction not selected"}</p>
        </div>
      </header>
      <div className="profile-context">
        <section>
          <h3>Academic context</h3>
          <p>
            {[profile.degree_field ?? profile.branch, profile.institution].filter(Boolean).join(" · ") ||
              "Academic details not provided."}
          </p>
          <dl className="academic-data">
            <dt>Graduation</dt>
            <dd>{profile.graduation_year ?? "Not provided"}</dd>
            <dt>CGPA · self-reported</dt>
            <dd>{profile.cgpa ?? "Not provided"}</dd>
          </dl>
        </section>
        <section>
          <div className="row between">
            <h3>Core skills</h3>
            <Link className="inline-action" to="/profile/skills">
              Edit skills
            </Link>
          </div>
          <Resource source={declarations} label="declarations">
            {(entries) =>
              entries.length ? (
                <ul className="skill-tags">
                  {entries.map((entry) => {
                    const key = String(entry.payload.skill_key ?? entry.skill_keys[0] ?? "");
                    const name =
                      (catalogue.result.status === "ready" &&
                        catalogue.result.data.find((s) => s.key === key)?.label) ||
                      key.replaceAll("_", " ");
                    return (
                      <li key={entry.id}>
                        <strong>{name}</strong>{" "}
                        {typeof entry.payload.level === "string" && <Badge>{entry.payload.level}</Badge>}
                      </li>
                    );
                  })}
                </ul>
              ) : (
                <p>No skills declared yet.</p>
              )
            }
          </Resource>
          <Resource source={catalogue} label="skill catalogue">
            {() => null}
          </Resource>
        </section>
        <section>
          <h3>Public GitHub</h3>
          <Resource source={integrations} label="GitHub connection">
            {({ items }) => {
              const account = items.find(
                (item) => item.provider === "github" && item.status !== "disconnected",
              );
              return account ? (
                <>
                  <p>{account.external_username}</p>
                  <small>
                    {account.last_success_at
                      ? "Last collected " + new Date(account.last_success_at).toLocaleString()
                      : "Awaiting first collection"}
                  </small>
                </>
              ) : (
                <p>No public account connected.</p>
              );
            }}
          </Resource>
        </section>
        <section>
          <div className="row between">
            <h3>Project evidence</h3>
            <Link className="inline-action" to="/projects">
              Build log
            </Link>
          </div>
          <Resource source={projects} label="project context">
            {(items) => (
              <p>
                {items.length
                  ? items
                      .slice(0, 3)
                      .map((p) => p.title)
                      .join(" · ")
                  : "No projects submitted yet."}
              </p>
            )}
          </Resource>
        </section>
      </div>
    </article>
  );
}
