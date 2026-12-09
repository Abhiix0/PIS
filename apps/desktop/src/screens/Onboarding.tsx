import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { completeOnboarding, getDirections, putProfile, type Direction, type Me } from "../api/v1";
import { Button, Card, Input, Loading, Select } from "../components";
import { Telescope } from "../components/ObservatoryArt";
import { friendly } from "../api/friendly";
import { validate } from "./Dashboard";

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
  const submission = useRef(false);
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
    if (submission.current) return;
    setFailure(null);
    setFieldError(null);
    const year = graduationYear.trim() ? Number(graduationYear) : null;
    const grade = cgpa.trim() ? Number(cgpa) : null;
    const [error] = Object.values(
      validate({
        display_name: displayName,
        graduation_year: graduationYear,
        cgpa,
      }),
    );
    if (error || !directions?.some((direction) => direction.key === directionKey)) {
      setFieldError(error ?? "Choose a career direction to continue.");
      return;
    }
    submission.current = true;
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
      submission.current = false;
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
      <header className="entry-header">
        <strong className="brand">NexGauge</strong>
        <div className="onboarding-progress" aria-label="Onboarding progress">
          <span aria-current="step">01 Profile</span>
          <span>02 Observatory</span>
        </div>
      </header>
      <section className="onboarding-intro" aria-labelledby="onboarding-title">
        <p className="onboarding-kicker">01 / YOUR CAREER DOSSIER</p>
        <h1 id="onboarding-title">Let’s build your career dossier.</h1>
        <p>A few details help NexGauge organize evidence around the direction you choose.</p>
        <div className="onboarding-art">
          <Telescope />
          <span className="field-note" aria-hidden="true">
            Observe
            <br />
            Analyze
            <br />
            Build again
          </span>
        </div>
      </section>
      <Card className="signin-card onboarding-card">
        <h2>Set up your profile</h2>
        <p className="muted">You can update these details later and connect GitHub whenever you are ready.</p>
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
