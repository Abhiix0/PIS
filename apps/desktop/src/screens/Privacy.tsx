import { useEffect, useState } from "react";
import { deleteAccount, exportMyData, getPrivacy, putPrivacy } from "../api/v1";
import { useSession } from "../auth/session";
import { Button, Card, ErrorState } from "../components";

export default function Privacy() {
  return <PrivacyTools />;
}

function PrivacyTools() {
  const { signOut } = useSession();
  const [consent, setConsent] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [confirm, setConfirm] = useState("");

  useEffect(() => {
    getPrivacy().then(
      (r) => setConsent(r.research_consent),
      () => setErr("Could not load privacy settings."),
    );
  }, []);

  const act = async (fn: () => Promise<void>) => {
    setErr("");
    try {
      await fn();
    } catch {
      setErr("That did not work. Nothing was changed; try again.");
    }
  };

  const download = () =>
    act(async () => {
      const blob = new Blob([JSON.stringify(await exportMyData(), null, 2)], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "nexgauge-export.json";
      a.click();
      URL.revokeObjectURL(a.href);
      setMsg("Export downloaded.");
    });

  return (
    <section aria-labelledby="privacy-h" className="stack privacy-section">
      <h2 id="privacy-h">Privacy and your data</h2>
      {err && <ErrorState message={err} />}
      {msg && <p role="status">{msg}</p>}
      <Card>
        <h3>What is stored</h3>
        <ul>
          <li>
            Your profile (display name, education context, career direction and optional CGPA) - CGPA is
            contextual only.
          </li>
          <li>
            Your public GitHub username and bounded repository observations, plus skill declarations and
            submitted project claims.
          </li>
          <li>
            Structured assessment attempts, immutable snapshots, recommendations and progress events. No
            provider passwords or tokens are stored.
          </li>
        </ul>
        <p className="muted">
          Backup retention and the time for deleted data to expire from backups depend on the database
          operator and have not yet been verified. Contact the operator for the current schedule.
        </p>
      </Card>
      <Card className="stack">
        <h3>Optional research preference</h3>
        <label className="check">
          <input
            type="checkbox"
            checked={consent}
            onChange={(e) =>
              void act(async () => setConsent((await putPrivacy(e.target.checked)).research_consent))
            }
          />
          Allow future de-identified research use
        </label>
        <p className="muted">
          This preference is off by default and can be changed at any time. NexGauge 2 currently has no
          production research export, so changing this setting does not start data processing. Any future
          research use needs a separate reviewed policy and workflow. Your product assessment does not depend
          on this preference; account deletion turns it off.
        </p>
      </Card>
      <Card className="stack">
        <h3>Export</h3>
        <div>
          <Button variant="ghost" onClick={() => void download()}>
            Download my data (JSON)
          </Button>
        </div>
      </Card>
      <Card className="stack danger-zone">
        <h3>Delete account</h3>
        <p>
          Permanently erases your profile, connections, imported data and assessments, and signs you out
          everywhere.
        </p>
        <label className="field">
          Type DELETE to permanently remove your NexGauge data
          <input value={confirm} onChange={(e) => setConfirm(e.target.value)} autoComplete="off" />
        </label>
        <div>
          <Button
            variant="danger"
            disabled={confirm !== "DELETE"}
            onClick={() =>
              void act(async () => {
                await deleteAccount();
                await signOut();
              })
            }
          >
            Delete my account
          </Button>
        </div>
      </Card>
    </section>
  );
}
