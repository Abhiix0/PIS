import { Navigate, Route, Routes } from "react-router-dom";
import { useCallback, useEffect, useState } from "react";
import { ConnectionProvider, useConnection } from "./connection";
import { AppShell, Badge, Button, Card, ErrorState, Loading, PageHeader } from "./components";
import { SessionProvider, useSession } from "./auth/session";
import type { Native } from "./auth/native";
import { DEMO } from "./lib/assessment";
import Assessment from "./screens/Assessment";
import Dashboard from "./screens/Dashboard";
import History from "./screens/History";
import Integrations from "./screens/Integrations";
import Overview from "./screens/Overview";
import Plan from "./screens/Plan";
import Privacy from "./screens/Privacy";
import Onboarding from "./screens/Onboarding";
import SkillsEvidence from "./screens/SkillsEvidence";
import { getMe, type Me } from "./api/v1";
import { friendly } from "./screens/Dashboard";

function Status() {
  const { status } = useConnection();
  const text = { checking: "… Checking API", online: "✓ API online", offline: "✕ API offline" }[status];
  return (
    <span className="row" aria-live="polite" aria-atomic="true">
      {DEMO && <Badge tone="info">Sample data</Badge>}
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
  return (
    <>
      <PageHeader
        title="Settings"
        actions={
          <Button variant="ghost" onClick={() => void signOut()}>
            Sign out
          </Button>
        }
      />
      {status === "offline" && <ErrorState message="Cannot reach the server." onRetry={recheck} />}
      <Privacy />
    </>
  );
}

function SignIn() {
  const { state, notice, signIn, cancel } = useSession();
  return (
    <main className="signin">
      <Card className="signin-card">
        <h1>NexGauge</h1>
        <p className="muted">
          An evidence summary and development plan built from your public coding and GitHub activity.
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
        ) : (
          <Button variant="accent" onClick={() => void signIn()}>
            Sign in
          </Button>
        )}
      </Card>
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

  return (
    <AppShell title="NexGauge" nav={NAV} tools={TOOLS} status={<Status />}>
      <Routes>
        <Route path="/overview" element={<Overview />} />
        <Route path="/activity" element={<Integrations />} />
        <Route path="/projects" element={<SkillsEvidence />} />
        <Route path="/insights" element={<Assessment />} />
        <Route path="/profile" element={<Dashboard />} />
        <Route path="/integrations" element={<Integrations />} />
        <Route path="/skills" element={<SkillsEvidence />} />
        <Route path="/assessment" element={<Assessment />} />
        <Route path="/plan" element={<Plan />} />
        <Route path="/history" element={<History />} />
        <Route path="/dashboard" element={<Dashboard />} />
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
  { to: "/skills", label: "Skills and project evidence" },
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
        <Loading />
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
