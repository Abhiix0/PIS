import { useEffect, useRef, type ReactNode } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";

export type ShellLink = { to: string; label: string; icon?: string };

export type AppShellProps = {
  title: string;
  nav: ShellLink[];
  tools?: ShellLink[];
  status?: ReactNode;
  account?: string;
  children: ReactNode;
};

export const AppShell = ({ title, nav, tools = [], status, account, children }: AppShellProps) => {
  const location = useLocation();
  const disclosure = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    function closeOutside(event: PointerEvent) {
      const menu = disclosure.current;
      if (menu?.open && event.target instanceof Node && !menu.contains(event.target)) menu.open = false;
    }
    document.addEventListener("pointerdown", closeOutside);
    return () => document.removeEventListener("pointerdown", closeOutside);
  }, []);
  const aliases: Record<string, string> = {
    "/integrations": "/activity",
    "/skills": "/profile",
    "/profile/skills": "/profile",
    "/assessment": "/insights",
    "/plan": "/insights",
    "/history": "/insights",
    "/dashboard": "/profile",
  };
  const insightSections = [
    { to: "/insights", label: "Findings" },
    { to: "/assessment", label: "Assessments" },
    { to: "/plan", label: "Development Plan" },
    { to: "/history", label: "History" },
  ];
  const current = aliases[location.pathname] ?? location.pathname;

  return (
    <div className="shell">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      <header className="shell-header">
        <Link className="brand" to={nav[0]?.to ?? "/overview"} aria-label={`${title} home`}>
          {title}
        </Link>
        <nav aria-label="Primary" className="primary-nav">
          {nav.map((item) => (
            <Link
              key={item.to}
              to={item.to}
              className="nav-link"
              aria-current={current === item.to ? "page" : undefined}
            >
              {item.label}
            </Link>
          ))}
        </nav>
        <div className="shell-actions">
          {tools.length > 0 && (
            <details
              key={location.pathname}
              ref={disclosure}
              className="workspace-tools"
              onKeyDown={(event) => {
                if (event.key === "Escape" && event.currentTarget.open) {
                  event.currentTarget.open = false;
                  event.currentTarget.querySelector("summary")?.focus();
                }
              }}
            >
              <summary title="Workspace tools">
                <svg
                  aria-hidden="true"
                  width="16"
                  height="16"
                  viewBox="0 0 20 20"
                  fill="none"
                  stroke="currentColor"
                >
                  <path d="M2 5h16M2 10h16M2 15h16" />
                  <path d="M7 2v6m6-1v6m-6-1v6" strokeWidth="2.5" />
                </svg>
                <span>Workspace tools</span>
              </summary>
              <nav aria-label="Workspace tools">
                {status}
                {tools.map((item) => (
                  <NavLink key={item.to} to={item.to}>
                    {item.label}
                  </NavLink>
                ))}
              </nav>
            </details>
          )}
          {account && (
            <Link
              className="account-mark"
              title="Open account profile"
              aria-label="Open account profile"
              to="/profile"
            >
              {Array.from(account.trim())[0]}
            </Link>
          )}
        </div>
      </header>
      <main id="main-content" tabIndex={-1}>
        {current === "/insights" && (
          <nav className="insight-nav" aria-label="Insights sections">
            {insightSections.map(({ to, label }) => (
              <NavLink key={to} to={to} end className="nav-link">
                {label}
              </NavLink>
            ))}
          </nav>
        )}
        {children}
      </main>
    </div>
  );
};
