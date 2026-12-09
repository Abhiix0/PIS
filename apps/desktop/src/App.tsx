import { Link, Navigate, Route, Routes } from "react-router-dom";
import { useCallback, useEffect, useState } from "react";
import { ConnectionProvider, useConnection } from "./connection";
import { AppShell, Badge, Button, Card, Loading, PageHeader } from "./components";
import { SessionProvider, useSession } from "./auth/session";
import type { Native } from "./auth/native";
import Assessment, { Findings } from "./screens/Assessment";
import Dashboard from "./screens/Dashboard";
import History from "./screens/History";
import Integrations from "./screens/Integrations";
import Overview from "./screens/Overview";
import Plan from "./screens/Plan";
import Privacy from "./screens/Privacy";
import Onboarding from "./screens/Onboarding";
import SkillDeclarations from "./screens/SkillDeclarations";
import SkillsEvidence from "./screens/SkillsEvidence";
import { getMe, type Me } from "./api/v1";
import { SettingsIcon, SystemGear, Telescope } from "./components/ObservatoryArt";
import { friendly } from "./api/friendly";

function Status() {
  const { status } = useConnection();
  const text = { checking: "… Checking API", online: "✓ API online", offline: "✕ API offline" }[status];
  return (
    <span className="row" aria-live="polite" aria-atomic="true">
      <Badge
        tone={{ checking: "neutral", online: "ok", offline: "danger" }[status] as "neutral" | "ok" | "danger"}
      >
        {text}
      </Badge>
    </span>
  );
}

function Settings() {
  const { signOut } = useSession();
  const { status, recheck } = useConnection();
  const [account, setAccount] = useState<string | null>(null);
  useEffect(() => {
    getMe().then(
      (me) => setAccount(me.profile?.display_name ?? null),
      () => setAccount(null),
    );
  }, []);
  return (
    <>
      <PageHeader
        title="System configuration"
        eyebrow="Settings"
        sub="Connections, privacy and account controls."
        artwork={<SystemGear />}
      />
      <div className="settings-list">
        <Link className="settings-row" to="/activity">
          <SettingsIcon name="integrations" />
          <span>
            <strong>Integrations</strong>
            <small>Connect GitHub and manage public repository collection.</small>
          </span>
          <span aria-hidden="true">&#8250;</span>
        </Link>
        <details className="settings-disclosure">
          <summary className="settings-row">
            <SettingsIcon name="privacy" />
            <span>
              <strong>Privacy &amp; data</strong>
              <small>Manage research consent, export and account deletion.</small>
            </span>
            <span aria-hidden="true">&#8250;</span>
          </summary>
          <Privacy />
        </details>
        <details className="settings-disclosure">
          <summary className="settings-row">
            <SettingsIcon name="account" />
            <span>
              <strong>Account</strong>
              <small>{account ?? "Signed-in account"} / Session controls</small>
            </span>
            <span aria-hidden="true">&#8250;</span>
          </summary>
          <div className="settings-body">
            <Button variant="ghost" onClick={() => void signOut()}>
              Sign out
            </Button>
          </div>
        </details>
        <details className="settings-disclosure">
          <summary className="settings-row">
            <SettingsIcon name="system" />
            <span>
              <strong>Application information</strong>
              <small>NexGauge Developer Observatory / Connection status</small>
            </span>
            <span aria-hidden="true">&#8250;</span>
          </summary>
          <div className="settings-body stack">
            <p aria-live="polite">
              {status === "online"
                ? "Connected to NexGauge API."
                : status === "checking"
                  ? "Checking the NexGauge API."
                  : "The NexGauge API is unavailable."}
            </p>
            {status !== "online" && (
              <Button variant="ghost" onClick={recheck}>
                Check connection again
              </Button>
            )}
          </div>
        </details>
      </div>
    </>
  );
}

function SignIn() {
  const { state, notice, signIn, cancel, canSignIn, preview } = useSession();
  return (
    <main className="signin">
      <header className="entry-header">
        <strong className="brand">NexGauge</strong>
      </header>
      <div className="welcome-plate">
        <section className="welcome-copy">
          <span className="eyebrow">Developer career intelligence</span>
          <h1>Bring your development into focus.</h1>
          <p className="muted">
            Keep a private record of your projects, learning and evidence. See what your work demonstrates and
            decide what to build next.
          </p>
          {notice && (
            <p role="alert" className="err">
              ! {notice}
            </p>
          )}
          {state === "signing-in" ? (
            <>
              <Loading label="Waiting for you to finish signing in in your browser…" />
              <Button variant="ghost" onClick={cancel}>
                Cancel
              </Button>
            </>
          ) : canSignIn ? (
            <Button variant="accent" onClick={() => void signIn()}>
              {preview ? "Open preview" : "Sign in with Google"}
            </Button>
          ) : (
            <p>Open the NexGauge desktop app to sign in with Google.</p>
          )}
        </section>
        <div className="welcome-art">
          <Telescope />
          <span className="field-note" aria-hidden="true">
            A developer's
            <br />
            career, in focus.
          </span>
        </div>
      </div>
    </main>
  );
}

function AccountGate() {
  const { signOut } = useSession();
  const [me, setMe] = useState<Me | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const reload = useCallback(() => {
    setLoading(true);
    setError(null);
    getMe()
      .then(setMe, (e) => setError(friendly(e)))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    let active = true;
    getMe()
      .then(
        (account) => active && setMe(account),
        (e) => active && setError(friendly(e)),
      )
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, []);

  if (loading)
    return (
      <main className="signin">
        <Loading label="Loading your account…" />
      </main>
    );
  if (error)
    return (
      <main className="signin">
        <Card className="stack" role="alert">
          <h1>Could not load your account</h1>
          <p>{error}</p>
          <div className="row">
            <Button onClick={reload}>Retry</Button>
            <Button variant="ghost" onClick={() => void signOut()}>
              Sign out
            </Button>
          </div>
        </Card>
      </main>
    );
  if (!me)
    return (
      <main className="signin">
        <Loading />
      </main>
    );

  if (!me.onboarding_complete) return <Onboarding initial={me} onComplete={(updated) => setMe(updated)} />;

  const updateProfile = (profile: Me["profile"]) => setMe((current) => current && { ...current, profile });
  return (
    <AppShell title="NexGauge" nav={NAV} tools={TOOLS} status={<Status />} account={me.profile?.display_name}>
      <Routes>
        <Route path="/overview" element={<Overview profile={me.profile} />} />
        <Route path="/activity" element={<Integrations />} />
        <Route path="/projects" element={<SkillsEvidence />} />
        <Route path="/insights" element={<Findings />} />
        <Route path="/profile" element={<Dashboard onProfileSaved={updateProfile} />} />
        <Route path="/integrations" element={<Integrations />} />
        <Route path="/skills" element={<Navigate to="/profile/skills" replace />} />
        <Route path="/profile/skills" element={<SkillDeclarations />} />
        <Route path="/assessment" element={<Assessment />} />
        <Route path="/plan" element={<Plan />} />
        <Route path="/history" element={<History />} />
        <Route path="/dashboard" element={<Dashboard onProfileSaved={updateProfile} />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="/onboarding" element={<Navigate to="/overview" replace />} />
        <Route path="*" element={<Navigate to="/overview" replace />} />
      </Routes>
    </AppShell>
  );
}

const NAV = [
  { to: "/overview", label: "Overview", icon: "⌂" },
  { to: "/activity", label: "Activity", icon: "⌁" },
  { to: "/projects", label: "Projects", icon: "□" },
  { to: "/insights", label: "Insights", icon: "✧" },
  { to: "/profile", label: "Profile", icon: "○" },
  { to: "/settings", label: "Settings", icon: "⚙" },
];

const TOOLS = [
  { to: "/integrations", label: "GitHub integration" },
  { to: "/profile/skills", label: "Edit declared skills" },
  { to: "/assessment", label: "Assessment details" },
  { to: "/plan", label: "Development plan" },
  { to: "/history", label: "Snapshot history" },
  { to: "/dashboard", label: "Profile editor" },
];

function Shell() {
  const { state } = useSession();
  if (state === "loading")
    return (
      <main className="signin">
        <Loading label="Restoring your session…" />
      </main>
    );
  if (state !== "signed-in") return <SignIn />;
  return <AccountGate />;
}

export default function App({ native }: { native?: Native }) {
  return (
    <ConnectionProvider>
      <SessionProvider native={native}>
        <Shell />
      </SessionProvider>
    </ConnectionProvider>
  );
}
