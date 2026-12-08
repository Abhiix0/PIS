import type { ReactNode } from "react";

export type StatProps = { label: string; value: string | number; hint?: ReactNode };

export const Stat = ({ label, value, hint }: StatProps) => (
  <dl className="stat">
    <dt>{label}</dt>
    <dd>{value}</dd>
    {hint && <dd className="hint">{hint}</dd>}
  </dl>
);
