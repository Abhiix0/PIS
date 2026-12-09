import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import { AppShell } from "../components";
import type { Snapshot } from "../api/v1";
import Dashboard from "./Dashboard";
import Integrations from "./Integrations";
import Overview from "./Overview";

afterEach(() => vi.unstubAllGlobals());

const tokens = Object.values(
  import.meta.glob("../styles/tokens.css", { query: "?raw", import: "default", eager: true }),
).join("") as string;

// WCAG 2.x relative luminance and contrast ratio, on the tokens as written in tokens.css.
const tok = Object.fromEntries(
  [...tokens.matchAll(/--([\w-]+):\s*(#[0-9a-f]{3,6})\s*;/gi)].map((m) => [m[1]!, m[2]!]),
);
const lum = (hex: string) => {
  const h = hex.length === 4 ? [...hex.slice(1)].map((c) => c + c).join("") : hex.slice(1);
  const [r, g, b] = [0, 2, 4].map((i) => {
    const c = parseInt(h.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  }) as [number, number, number];
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const ratio = (a: string, b: string) => {
  const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x) as [number, number];
  return (hi + 0.05) / (lo + 0.05);
};

// [foreground, background, minimum]: pairs actually used in components.css (large text needs 3:1).
const PAIRS: [string, string, number][] = [
  ["text", "bg", 4.5],
  ["muted", "bg", 4.5],
  ["text", "surface", 4.5],
  ["muted", "surface", 4.5],
  ["muted", "warn-bg", 4.5],
  ["accent-text", "surface", 4.5],
  ["primary-text", "primary", 4.5],
  ["ink", "accent", 4.5],
  ["text", "surface-dark", 4.5],
  ["accent", "surface-dark", 3],
  ["ok", "ok-bg", 4.5],
  ["warn", "warn-bg", 4.5],
  ["danger", "danger-bg", 4.5],
  ["danger", "surface", 4.5],
  ["info", "info-bg", 4.5],
  ["text", "info-bg", 4.5],
];
it.each(PAIRS)("contrast %s on %s is at least %s:1", (fg, bg, min) => {
  expect(ratio(tok[fg]!, tok[bg]!)).toBeGreaterThanOrEqual(min);
});

it("the app shell has navigation, header and main landmarks", () => {
  render(
    <MemoryRouter>
      <AppShell title="NexGauge" nav={[{ to: "/a", label: "A" }]}>
        <h1>Page</h1>
      </AppShell>
    </MemoryRouter>,
  );
  expect(screen.getByRole("navigation", { name: "Primary" })).toBeInTheDocument();
  expect(screen.getByRole("main")).toBeInTheDocument();
  expect(screen.getByRole("heading", { level: 1, name: "Page" })).toBeInTheDocument();
});

it("every profile and connect input has an accessible name", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) =>
      String(input).endsWith("/directions")
        ? Response.json([
            { key: "backend", label: "Backend engineering", description: "Server-side software." },
          ])
        : Response.json({ user_id: "u", profile: null, items: [] }),
    ),
  );
  const { unmount } = render(<Dashboard />);
  for (const name of [
    "Name",
    "Educational institution (optional)",
    "Degree or field of study (optional)",
    "Graduation year",
    "CGPA",
    "Career direction",
  ])
    expect(await screen.findByLabelText(name)).toBeInTheDocument();
  unmount();
  render(<Integrations />);
  await screen.findAllByLabelText("GitHub username");
  for (const box of screen.getAllByRole("textbox")) expect(box).toHaveAccessibleName();
  for (const b of screen.getAllByRole("button")) expect(b).toHaveAccessibleName();
});

const snapshot: Snapshot = {
  id: "a1",
  direction_key: "backend",
  assessment_status: "ready",
  taxonomy_version: "1.0",
  ruleset_version: "1.0",
  engine_version: "1.0.0",
  inputs_digest: "abc123",
  generated_at: new Date().toISOString(),
  findings: [],
  limitations: ["Unknown findings are not skill deficiencies."],
};

it("Overview states coverage and what the assessment cannot establish", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url) =>
      Response.json(
        String(url).endsWith("/projects")
          ? []
          : String(url).includes("/recommendations")
            ? { items: [] }
            : snapshot,
      ),
    ),
  );
  render(
    <MemoryRouter>
      <Overview />
    </MemoryRouter>,
  );
  expect(await screen.findByText(/Unknown findings are not skill deficiencies/)).toBeInTheDocument();
});

it("the run button is reachable by keyboard and activates with Enter", async () => {
  const f = vi.fn(async (_u: string, init?: RequestInit) =>
    init?.method === "POST"
      ? Response.json(snapshot, { status: 201 })
      : Response.json(
          String(_u).endsWith("/projects")
            ? []
            : String(_u).includes("/recommendations")
              ? { items: [] }
              : snapshot,
        ),
  );
  vi.stubGlobal("fetch", f);
  render(
    <MemoryRouter>
      <Overview />
    </MemoryRouter>,
  );
  const run = await screen.findByRole("button", { name: "Generate new snapshot" });
  await userEvent.tab();
  expect(screen.getByRole("link", { name: "Open project dossiers" })).toHaveFocus();
  await userEvent.tab();
  expect(screen.getByRole("link", { name: "Review insights and actions" })).toHaveFocus();
  await userEvent.tab();
  expect(run).toHaveFocus();
  await userEvent.keyboard("{Enter}");
  expect(f.mock.calls.some((c) => c[1]?.method === "POST")).toBe(true);
});

it("status and error messages are announced", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("down")));
  render(
    <MemoryRouter>
      <Overview />
    </MemoryRouter>,
  );
  expect(await screen.findByRole("alert")).toBeInTheDocument();
});

it("does not turn pending or failed projects into a zero count or discard the next action", async () => {
  let rejectProjects: (error: Error) => void = () => {};
  const pending = new Promise<Response>((_, reject) => {
    rejectProjects = reject;
  });
  let attempts = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (url.endsWith("/projects")) return ++attempts === 1 ? pending : Response.json([]);
      if (url.includes("/recommendations"))
        return Response.json({
          items: [{ active: true, problem: "Review query plans", action: "Record the execution plan." }],
        });
      return Response.json(snapshot);
    }),
  );
  render(
    <MemoryRouter>
      <Overview />
    </MemoryRouter>,
  );
  expect(await screen.findByText("Review query plans")).toBeVisible();
  expect(screen.getByText("Loading projects…")).toBeVisible();
  expect(screen.queryByText("0 submitted projects")).not.toBeInTheDocument();
  rejectProjects(new TypeError("offline"));
  await userEvent.click(await screen.findByRole("button", { name: "Retry projects" }));
  expect(await screen.findByRole("heading", { name: "0 submitted projects" })).toBeVisible();
  expect(screen.getByText("Review query plans")).toBeVisible();
});
