import type { ReactNode } from "react";
import { NavLink, useLocation } from "react-router-dom";

export type ShellLink = { to: string; label: string; icon?: string };

export type AppShellProps = {
  title: string;
  nav: ShellLink[];
  tools?: ShellLink[];
  status?: ReactNode;
  children: ReactNode;
};

export const AppShell = ({ title, nav, tools = [], status, children }: AppShellProps) => {
  const location = useLocation();
  const current = nav.find((item) => location.pathname === item.to);

  return (
    <div className="shell">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      <aside className="shell-sidebar">
        <NavLink className="brand" to={nav[0]?.to ?? "/overview"} aria-label={`${title} home`}>
          <span className="brand-mark" aria-hidden="true">
            N
          </span>
          <span className="brand-copy">
            <strong>{title}</strong>
            <small>Developer career intelligence</small>
          </span>
        </NavLink>
        <nav aria-label="Primary" className="primary-nav">
          <p className="nav-caption">Observatory</p>
          {nav.map((item) => (
            <NavLink key={item.to} to={item.to} end className="nav-link">
              {item.icon && (
                <span className="nav-icon" aria-hidden="true">
                  {item.icon}
                </span>
              )}
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>
        {tools.length > 0 && (
          <details className="workspace-tools">
            <summary>Workspace tools</summary>
            <nav aria-label="Workspace tools">
              {tools.map((item) => (
                <NavLink key={item.to} to={item.to}>
                  {item.label}
                </NavLink>
              ))}
            </nav>
          </details>
        )}
        <div className="sidebar-note">
          <span className="note-rule" />
          <p>Observe. Analyze. Improve.</p>
          <small>Evidence before assumptions.</small>
        </div>
      </aside>
      <header className="utility-bar">
        <div className="breadcrumb" aria-label="Current location">
          <span>NEXGAUGE / DESK</span>
          <span aria-hidden="true">·</span>
          <strong>{current?.label ?? "Workspace tools"}</strong>
        </div>
        <div className="utility-status">{status}</div>
      </header>
      <main id="main-content" tabIndex={-1}>
        {children}
      </main>
    </div>
  );
};
