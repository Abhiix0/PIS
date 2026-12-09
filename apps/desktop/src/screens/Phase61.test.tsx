import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { SkillFinding, Snapshot } from "../api/v1";
import { DEMO } from "../lib/assessment";
import { Findings } from "./Assessment";
import History from "./History";
import Overview from "./Overview";
import Plan from "./Plan";

afterEach(() => vi.unstubAllGlobals());
const json = (body: unknown, status = 200) => Response.json(body, { status });
const finding: SkillFinding = {
  skill_key: "BE.api_design",
  skill_label: "API design",
  category: "declared_unverified",
  capability: "declared_only",
  evidence_status: "insufficient",
  confidence: "low",
  gap_status: "unknown",
  gap_size: null,
  target_level: 2,
  criticality: "core",
  ceiling: 2,
  declaration_status: "declared",
  target_exceeds_ceiling: false,
  declared_level: 3,
  observed_signal_count: 0,
  stale_evidence_count: 0,
  assessment_repeated: false,
  explanation: "The student declared knowledge; this does not establish proficiency.",
  evidence_refs: [
    {
      id: "evidence-1",
      source: "self_report",
      evidence_type: "skill_declaration",
      strength_class: "declared",
      availability: "available",
      collected_at: new Date().toISOString(),
      freshness: "not_applicable",
      provenance: "user_self_assessment",
    },
  ],
  limitations: ["Self-reports are declarations, not verified proficiency."],
  rule_ids: ["R2", "G3"],
};
const snapshot = (id = "s1"): Snapshot => ({
  id,
  direction_key: "backend",
  assessment_status: "ready",
  taxonomy_version: "1.0",
  ruleset_version: "1.0",
  engine_version: "1.0.0",
  inputs_digest: "abcdef0123456789",
  generated_at: new Date().toISOString(),
  findings: [finding],
  limitations: ["No assessment attempts or verified artifact attestations exist yet."],
});
const serveLatest = (a: Snapshot) =>
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/assessment-modules")) return json([]);
      if (url.endsWith("/attempts")) return json({ items: [] });
      return json(a);
    }),
  );
const renderRoute = (ui: React.ReactElement) => render(<MemoryRouter>{ui}</MemoryRouter>);

describe("career intelligence report", () => {
  it("renders an explainable declaration and keeps the gap unknown", async () => {
    serveLatest(snapshot());
    renderRoute(<Findings />);
    const disclosure = (await screen.findByText("API design", { selector: "summary strong" })).closest(
      "summary",
    )!;
    await userEvent.click(disclosure);
    expect(disclosure.parentElement).toHaveAttribute("open");
    expect(screen.getByText(/declared only/)).toBeInTheDocument();
    expect(
      screen.getByText(
        (_, node) => node?.tagName === "P" && node.textContent?.includes("status unknown") === true,
      ),
    ).toBeInTheDocument();
    expect(screen.getByText(/R2, G3/)).toBeInTheDocument();
    expect(screen.getByText(/evidence-1/)).toBeInTheDocument();
    expect(screen.getByText(/not verified proficiency/)).toBeInTheDocument();
  });

  it("generates a persisted assessment and reloads the latest snapshot", async () => {
    let generated = false;
    const api = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (init?.method === "POST") {
        generated = true;
        return json(snapshot("s2"), 201);
      }
      if (url.endsWith("/assessment-modules")) return json([]);
      if (url.endsWith("/attempts")) return json({ items: [] });
      return json(snapshot(generated ? "s2" : "s1"));
    });
    vi.stubGlobal("fetch", api);
    renderRoute(<Findings />);
    await userEvent.click(await screen.findByRole("button", { name: "Generate snapshot" }));
    expect(api.mock.calls.some((call) => call[1]?.method === "POST")).toBe(true);
  });

  it("reports an incomplete profile without inventing findings", async () => {
    serveLatest({
      ...snapshot(),
      assessment_status: "insufficient_profile",
      direction_key: null,
      findings: [],
      limitations: ["Choose a career direction first."],
    });
    renderRoute(<Overview />);
    expect(await screen.findByText("Complete your profile")).toBeInTheDocument();
    expect(screen.getByText(/Choose a career direction first/)).toBeInTheDocument();
  });

  it("shows API failures with retry and does not display stale findings", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));
    renderRoute(<Findings />);
    expect(await screen.findByRole("alert")).toHaveTextContent(/cannot reach the server/i);
    expect(screen.queryByText("API design")).toBeNull();
  });

  it("shows stale signal freshness without calling it a demonstrated gap", async () => {
    serveLatest(
      snapshotWithFinding({
        category: "requires_validation",
        capability: "not_assessed",
        evidence_status: "stale",
        gap_status: "unreliable",
        gap_size: 2,
        observed_signal_count: 0,
        stale_evidence_count: 1,
        evidence_refs: [
          {
            ...finding.evidence_refs[0]!,
            source: "github",
            evidence_type: "repo_has_tests",
            strength_class: "observed_signal",
            freshness: "stale",
          },
        ],
      }),
    );
    renderRoute(<Findings />);
    expect(await screen.findByText(/status unreliable, difference 2/)).toBeInTheDocument();
    expect(screen.getByText(/1 stale records/)).toBeInTheDocument();
    expect(screen.getByText(/stale · collected/)).toBeInTheDocument();
  });

  it("keeps declared knowledge and contextual evidence separate from scores", async () => {
    serveLatest(snapshotWithFinding({ observed_signal_count: 1 }));
    renderRoute(<Findings />);
    expect(await screen.findByText(/declared level advanced/)).toBeInTheDocument();
    expect(screen.getByText(/1 current contextual signals/)).toBeInTheDocument();
    expect(
      screen.getByText(
        (_, node) => node?.tagName === "P" && node.textContent?.includes("status unknown") === true,
      ),
    ).toBeInTheDocument();
    expect(screen.queryByText(/score|percent/i)).toBeNull();
  });

  it("shows snapshot history and loads the next cursor page", async () => {
    const api = vi.fn(async (url: string) =>
      url.includes("cursor=")
        ? json({ items: [snapshot("s2")], next_cursor: null })
        : json({ items: [snapshot()], next_cursor: "cursor-1" }),
    );
    vi.stubGlobal("fetch", api);
    renderRoute(<History />);
    expect(await screen.findByText(/1 skill findings/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Load older snapshots" }));
    await waitFor(() =>
      expect(api.mock.calls.some((call) => String(call[0]).includes("cursor=cursor-1"))).toBe(true),
    );
    expect(screen.getAllByText(/1 skill findings/)).toHaveLength(2);
  });

  it("loads snapshot comparison and distinguishes evidence verification from manual completion", async () => {
    const api = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/snapshots/compare?"))
        return json({
          from_snapshot_id: "s1",
          to_snapshot_id: "s2",
          comparable: true,
          disclosures: ["GitHub activity is contextual."],
          skills: [
            {
              skill_key: "BE.api_design",
              skill_label: "API design",
              label: "new_evidence_only",
              from_capability: "declared_only",
              to_capability: "declared_only",
              from_status: "insufficient",
              to_status: "insufficient",
              new_evidence_by_class: { declared: 1 },
              reason: "A new declaration does not establish capability.",
            },
          ],
          completed_recommendations: [
            {
              recommendation_id: "r1",
              skill_key: "BE.api_design",
              type: "assess_first",
              completion: "auto_verified",
              created_at: new Date().toISOString(),
            },
          ],
        });
      return json({ items: [snapshot("s2"), snapshot("s1")], next_cursor: null });
    });
    vi.stubGlobal("fetch", api);
    renderRoute(<History />);
    await userEvent.click(await screen.findByRole("button", { name: "Compare latest with previous" }));
    expect(await screen.findByText(/Snapshots are comparable/)).toBeInTheDocument();
    expect(screen.getByText(/new evidence only/)).toBeInTheDocument();
    expect(screen.getByText(/evidence verified/)).toBeInTheDocument();
    expect(screen.getByText(/GitHub activity is contextual/)).toBeInTheDocument();
  });

  it("loads persisted recommendations and records progress", async () => {
    const item = {
      id: "rec-1",
      snapshot_id: "s1",
      type: "assess_first",
      skill_key: "BE.api_design",
      priority: 1,
      active: true,
      status: "pending",
      problem: "API design needs evidence",
      evidence_refs: [],
      prioritization_reason: "Core skills are assessed first.",
      action: "Complete an approved assessment.",
      expected_outcome: "Clarify current evidence.",
      completion_rule: { type: "attempt_establishes_skill" },
      template_version: "1.0",
      progress: [],
    };
    const api = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input).endsWith("/api/v1/recommendations"))
        return json({ snapshot_id: "s1", items: [item] });
      if (String(input).includes("/progress") && init?.method === "POST")
        return json({ ...item, status: "started" });
      return json({ snapshot_id: "s1", items: [] });
    });
    vi.stubGlobal("fetch", api);
    renderRoute(<Plan />);
    expect(await screen.findByText("API design needs evidence")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Start" }));
    await waitFor(() =>
      expect(
        api.mock.calls.some((call) => String(call[0]).includes("/progress") && call[1]?.method === "POST"),
      ).toBe(true),
    );
  });
});

const snapshotWithFinding = (override: Partial<SkillFinding> = {}) => ({
  ...snapshot(),
  findings: [{ ...finding, ...override }],
});

it("keeps demo mode disabled and production bundle free of sample data", () => {
  expect(DEMO).toBe(false);
  const bundles = Object.values(
    import.meta.glob("../../dist/assets/*.js", { query: "?raw", import: "default", eager: true }),
  ) as string[];
  if (bundles.length) {
    const js = bundles.join(" ");
    expect(js).not.toContain("ada-codes");
    expect(js).not.toContain("Sample data only");
    expect(js).not.toContain("mock.idp");
  }
});
