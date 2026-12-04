import { useCallback, useEffect, useState, type FormEvent } from "react";
import { completeOnboarding, getDirections, putProfile, type Direction, type Me } from "../api/v1";
import { Button, Card, Input, Loading, Select } from "../components";
import { friendly } from "./Dashboard";

export default function Onboarding({ initial, onComplete }: { initial: Me; onComplete: (me: Me) => void }) {
  const [directions, setDirections] = useState<Direction[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const profile = initial.profile;
  const [displayName, setDisplayName] = useState(profile?.display_name ?? "");
  const [institution, setInstitution] = useState(profile?.institution ?? "");
  const [degreeField, setDegreeField] = useState(profile?.degree_field ?? profile?.branch ?? "");
  const [graduationYear, setGraduationYear] = useState(profile?.graduation_year?.toString() ?? "");
  const [cgpa, setCgpa] = useState(profile?.cgpa?.toString() ?? "");
  const [directionKey, setDirectionKey] = useState(profile?.direction_key ?? "");
  const [failure, setFailure] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [fieldError, setFieldError] = useState<string | null>(null);

  const loadDirections = useCallback(async () => {
    setLoadError(null);
    try {
      setDirections(await getDirections());
    } catch (error) {
      setLoadError(friendly(error));
    }
  }, []);
  useEffect(() => {
    let active = true;
    getDirections().then(
      (items) => active && setDirections(items),
      (error) => active && setLoadError(friendly(error)),
    );
    return () => {
      active = false;
    };
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setFailure(null);
    setFieldError(null);
    const year = graduationYear.trim() ? Number(graduationYear) : null;
    const grade = cgpa.trim() ? Number(cgpa) : null;
    if (!displayName.trim() || displayName.trim().length > 80) {
      setFieldError("Enter a name up to 80 characters.");
      return;
    }
    if (!directionKey) {
      setFieldError("Choose a career direction to continue.");
      return;
    }
    if (year !== null && (!Number.isInteger(year) || year < 2000 || year > 2100)) {
      setFieldError("Enter a graduation year between 2000 and 2100.");
      return;
    }
    if (
      grade !== null &&
      (!Number.isFinite(grade) || grade < 0 || grade > 10 || !/^\d+(\.\d{1,2})?$/.test(cgpa.trim()))
    ) {
      setFieldError("CGPA must be between 0 and 10, with up to two decimal places.");
      return;
    }
    setSaving(true);
    try {
      await putProfile({
        display_name: displayName.trim(),
        institution: institution.trim() || null,
        degree_field: degreeField.trim() || null,
        graduation_year: year,
        cgpa: grade,
        direction_key: directionKey,
      });
      const result = await completeOnboarding();
      onComplete({ ...initial, profile: result.profile, onboarding_complete: result.onboarding_complete });
    } catch (error) {
      setFailure(friendly(error));
    } finally {
      setSaving(false);
    }
  }

  if (loadError)
    return (
      <main className="signin">
        <Card className="stack" role="alert">
          <h1>Set up your profile</h1>
          <p>{loadError}</p>
          <Button onClick={() => void loadDirections()}>Retry</Button>
        </Card>
      </main>
    );
  if (!directions) return <Loading label="Loading career directions…" />;

  return (
    <main className="onboarding-layout">
      <section className="onboarding-intro" aria-labelledby="onboarding-title">
        <p className="onboarding-kicker">01 / YOUR CAREER DOSSIER</p>
        <h1 id="onboarding-title">Let’s build your developer dossier.</h1>
        <p>A few details help NexGauge organize evidence around the direction you choose.</p>
        <svg
          className="onboarding-telescope"
          viewBox="0 0 240 180"
          role="img"
          aria-label="Line drawing of a telescope pointed at a star"
        >
          <path d="m57 73 92-43 22 35-93 43zM147 30l34-12 21 36-31 11M67 109l-8 44m17-47 35 43m-4-53 32 48m-73-49-21-31m49 17 18-42" />
          <circle cx="194" cy="23" r="2" />
          <path d="m208 28 6-9m-8 13 10 1" />
        </svg>
        <p className="onboarding-note">Observe what you’ve built. Keep what is unknown clearly marked.</p>
      </section>
      <Card className="signin-card onboarding-card">
        <p className="onboarding-kicker">PROFILE / FOUNDATION</p>
        <h2>Set up your profile</h2>
        <p className="muted">You can update these details later. Optional information stays contextual.</p>
        <form className="stack" onSubmit={(event) => void submit(event)} noValidate>
          <Input
            label="Display name"
            value={displayName}
            maxLength={80}
            onChange={(e) => setDisplayName(e.target.value)}
          />
          <Input
            label="Educational institution (optional)"
            value={institution}
            maxLength={160}
            onChange={(e) => setInstitution(e.target.value)}
          />
          <Input
            label="Degree or field of study (optional)"
            value={degreeField}
            maxLength={120}
            onChange={(e) => setDegreeField(e.target.value)}
          />
          <Input
            label="Graduation year (optional)"
            inputMode="numeric"
            value={graduationYear}
            onChange={(e) => setGraduationYear(e.target.value)}
          />
          <Input
            label="CGPA (optional, context only)"
            inputMode="decimal"
            value={cgpa}
            onChange={(e) => setCgpa(e.target.value)}
          />
          <Select
            label="Career direction"
            value={directionKey}
            onChange={(e) => setDirectionKey(e.target.value)}
          >
            <option value="">Choose a direction</option>
            {directions.map((direction) => (
              <option key={direction.key} value={direction.key}>
                {direction.label}
              </option>
            ))}
          </Select>
          {fieldError && (
            <p role="alert" className="err">
              {fieldError}
            </p>
          )}
          {failure && (
            <p role="alert" className="err">
              {failure}
            </p>
          )}
          <div>
            <Button type="submit" variant="accent" disabled={saving}>
              {saving ? "Saving…" : "Complete setup"}
            </Button>
          </div>
        </form>
      </Card>
    </main>
  );
}
