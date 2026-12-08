import type { ReactNode } from "react";

export const PageHeader = ({
  title,
  sub,
  actions,
  eyebrow,
  annotation,
  artwork,
}: {
  title: string;
  sub?: ReactNode;
  actions?: ReactNode;
  eyebrow?: string;
  annotation?: string;
  artwork?: ReactNode;
}) => (
  <header className="page-head">
    <div>
      {eyebrow && <span className="eyebrow">{eyebrow}</span>}
      <h1>{title}</h1>
      {sub && <p>{sub}</p>}
    </div>
    {annotation && (
      <span className="field-note" aria-hidden="true">
        {annotation}
      </span>
    )}
    {artwork}
    {actions}
  </header>
);
