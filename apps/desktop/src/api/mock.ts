// Browser-only fixtures for Vite preview mode. Mutations live for one page session.
import type { Native } from "../auth/native";
import { API_BASE_URL } from "./client";
import type { DimensionValue, ProjectEvidence, Evidence, ProjectCriterionClaim } from "./v1";

const day = 864e5;
const ago = (d: number) => new Date(Date.now() - d * day).toISOString();
const flag = new URLSearchParams(location.search).get("mock");

const profile = {
  user_id: "review-user",
  display_name:
    flag === "long" ? "Alexandria Mariam Chandra-Williams Fernández de Oliveira van den Berg" : "Jordan Chen",
  institution: "Northstar Institute",
  degree_field: "Computer Science",
  branch: "Computer Science",
  graduation_year: 2027,
  cgpa: null,
  direction_key: "backend",
  onboarding_completed_at: "2026-12-01T00:00:00Z",
  created_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-12-01T00:00:00Z",
};
const integrations = [
  {
    id: "i1",
    provider: "github",
    external_username: "ada-codes",
    status: "connected",
    last_attempt_at: ago(2),
    last_success_at: ago(2),
  },
];
// Sample data only. Shapes and field names follow the server's rules-v1 contract (services/assessment.py).
type State = "no_evidence" | "stale" | "partial" | "sufficient" | "source_failed";
const val = (name: string, value: number | string | null, d: number, run: string): DimensionValue => ({
  name,
  value,
  provenance: "observed",
  value_state: value === null ? "not_collected" : value === 0 ? "measured_zero" : "present",
  event_at_precision: "repo_push",
  collected_at: ago(d),
  synced_at: ago(d),
  sync_run_id: run,
});
const dim = (
  dimension: string,
  title: string,
  evidence_state: State,
  values: DimensionValue[],
  rule_id: string,
  rule: string,
  coverage: string,
  caveats: string[],
  last_sync?: { status: string; error_code: string | null },
) => ({
  dimension,
  title,
  evidence_state,
  values,
  rule: { id: rule_id, text: rule },
  coverage,
  caveats,
  ...(last_sync ? { last_sync } : {}),
});
const result = (repos: number, kind: "full" | "failed" | "none") => {
  const none = kind === "none";
  const d1v = none
    ? []
    : [
        val("active_weeks_last_4", 3, 2, "11111111-aaaa"),
        val("active_weeks_prev_8", 5, 2, "11111111-aaaa"),
        val("trend_direction", kind === "full" ? "down" : null, 2, "11111111-aaaa"),
      ];
  const d2v = none
    ? []
    : [
        val("github_public_repo_count", repos, 2, "11111111-aaaa"),
        val("commits_in_sampled_repos", repos * 11, 2, "11111111-aaaa"),
        val("repos_sampled", Math.min(repos, 10), 2, "11111111-aaaa"),
      ];
  const d3v = none ? [] : [val("leetcode_solved_all", 0, 12, "22222222-bbbb")];
  const dimensions = [
    dim(
      "D1",
      "GitHub activity consistency",
      none ? "no_evidence" : kind === "failed" ? "source_failed" : "partial",
      d1v,
      "d1.activity_trend.v1",
      "Active weeks, last 4 versus previous 8.",
      "Public GitHub contribution calendar, last 12 weeks.",
      ["Counts contributions, not skill or effort.", "Says nothing about hiring or placement."],
      kind === "failed" ? { status: "failed", error_code: "rate_limited" } : undefined,
    ),
    dim(
      "D2",
      "GitHub project footprint",
      none ? "no_evidence" : "sufficient",
      d2v,
      "d2.project_footprint.v1",
      "Counts of public repositories and sampled commits.",
      "Public GitHub, newest 10 non-fork repositories.",
      ["Commit dates are repository push dates.", "Not a measure of project quality."],
    ),
    dim(
      "D3",
      "LeetCode practice volume",
      none ? "no_evidence" : "stale",
      d3v,
      "d3.leetcode_volume.v1",
      "Accepted problems by difficulty.",
      "LeetCode counts at fetch time (unofficial source).",
      ["Solve dates are unknown."],
    ),
    dim(
      "D4",
      "Academic context",
      "sufficient",
      [
        {
          ...val("cgpa", 8.4, 0, "x"),
          provenance: "user_entered",
          sync_run_id: null,
          synced_at: null,
          collected_at: null,
          event_at_precision: null,
          value_state: "present",
        },
      ],
      "d4.cgpa_context.v1",
      "Shows the entered CGPA as self-reported context.",
      "Self-reported CGPA from your profile.",
      ["Not verified; never counted as evidence."],
    ),
  ];
  const recommendations = none
    ? [
        {
          id: "rec-1-r1",
          rule_id: "r1.connect",
          priority: 1,
          dimension: "D1",
          action: "Connect your GitHub username and run a sync.",
          reason: "No provider is connected, so there is no evidence to review.",
          evidence_refs: [{ dimension: "D1", name: null, sync_run_id: null }],
          limitation: "Based only on the public activity summarised here.",
        },
      ]
    : [
        {
          id: "rec-1-r4",
          rule_id: "r4.stale",
          priority: 1,
          dimension: "D3",
          action: "Re-sync to refresh this data.",
          reason: "The last import for LeetCode practice volume is 7 or more days old.",
          evidence_refs: [{ dimension: "D3", name: null, sync_run_id: "22222222-bbbb" }],
          limitation: "Based only on the public activity summarised here.",
        },
      ];
  return {
    assessment_version: "rules-v1",
    evidence_version: "evidence-v2",
    generated_at: ago(0),
    stale_after_days: 7,
    dimensions,
    recommendations,
    limitations:
      "A preparation assessment summarises public activity evidence. It is not a score and does not estimate hiring or placement outcomes.",
  };
};
const A = (id: string, d: number, kind: "full" | "failed" | "none", repos: number) => ({
  id,
  assessment_type: kind === "none" ? "insufficient_evidence" : "rules_assessment",
  readiness_score: null,
  category: null,
  reason:
    kind === "none"
      ? "No synced provider data yet. Connect an account and run a sync."
      : "Per-dimension evidence states from fixed rules (rules-v1). There is no score.",
  model_version: null,
  result: result(repos, kind),
  created_at: ago(d),
});
const assessments = [A("a3", 1, "full", 14), A("a2", 9, "failed", 11), A("a1", 20, "none", 0)];
const run = {
  id: "r1",
  provider: "github",
  status: "succeeded",
  completed_at: ago(0),
  records_created: 14,
  records_rejected: 0,
  safe_error_code: null,
};
const skills = (
  [
    ["api_design", "API design", "Backend engineering"],
    ["error_handling", "Error handling", "Backend engineering"],
    ["data_modeling", "Data modeling", "Databases"],
    ["sql", "SQL", "Databases"],
    ["transactions", "Transactions", "Databases"],
    ["testing", "Testing", "Software engineering"],
    ["version_control", "Version control", "Software engineering"],
    ["debugging", "Debugging", "Software engineering"],
    ["security", "Security", "Software engineering"],
    ["observability", "Observability", "Backend engineering"],
    ["deployment", "Deployment", "Backend engineering"],
    ["documentation", "Documentation", "Software engineering"],
  ] as const
).map(([key, label, dimension_label]) => ({
  key,
  label,
  dimension_key: dimension_label.toLowerCase().replaceAll(" ", "_"),
  dimension_label,
  description: `Evidence for ${label.toLowerCase()} is reviewed with its source and limits.`,
}));
const projectEvidence: ProjectEvidence[] = [
  {
    id: "project-1",
    title: "Inventory API",
    description: "A small service for tracking inventory records.",
    reference: "https://github.com/ada-codes/inventory-api",
    skill_keys: ["api_design", "testing"],
    contributions: "Designed request handling and added integration tests.",
    source: "user_submission",
    verification_status: "unverified",
    repository: "ada-codes/inventory-api",
    pinned_sha: null,
    rubric_version: "project-1.0",
    owner_verified: false,
    evaluated_at: null,
    submitted_at: ago(4),
    updated_at: ago(4),
  },
];
const notebooks = [
  [
    "Schema Atlas",
    "schema-atlas",
    "A migration notebook that checks schema changes against a local test database.",
    "data_modeling",
    "sql",
    "SQL",
  ],
  [
    "Queue Lens",
    "queue-lens",
    "A queue inspector with structured retry logs and an operator view.",
    "observability",
    "error_handling",
    "TypeScript",
  ],
  [
    "Patch Notes",
    "patch-notes",
    "A release-note tool that groups repository changes into a searchable index.",
    "version_control",
    "documentation",
    "Go",
  ],
] as const;
for (const [index, [title, repo, description, first, second]] of notebooks.entries()) {
  projectEvidence.push({
    ...projectEvidence[0]!,
    id: "project-" + (index + 2),
    title,
    description,
    contributions: "Built the initial prototype and documented its test cases.",
    repository: "ada-codes/" + repo,
    reference: "https://github.com/ada-codes/" + repo,
    skill_keys: [first, second],
    updated_at: ago(index + 5),
  });
}
if (flag === "long") {
  projectEvidence[0]!.title = "Engineering observability instrumentation for distributed research workspaces";
  projectEvidence[0]!.description =
    "Collection adapters capture structured observations for later inspection. ".repeat(40);
  projectEvidence[0]!.repository = "ada-codes/" + "telemetry-instrumentation".repeat(4);
}
const runs = [
  run,
  {
    ...run,
    id: "r2",
    completed_at: ago(5),
    records_created: 8,
    status: "partial",
    records_rejected: 2,
    safe_error_code: "partial_result",
  },
  { ...run, id: "r3", completed_at: ago(9), records_created: 11 },
];
function declaration(skill_key: string, level: string): Evidence {
  return {
    id: "decl-" + skill_key,
    source: "user",
    evidence_type: "declared_skill_level",
    strength_class: "declared",
    provenance: {},
    payload: { skill_key, level },
    availability: "available",
    collected_at: ago(2),
    fresh_until: null,
    skill_keys: [skill_key],
  };
}
let declarationEvidence = [
  declaration("api_design", "intermediate"),
  declaration("testing", "beginner"),
  declaration("sql", "beginner"),
];
const claims = new Map<string, ProjectCriterionClaim[]>();
let research = false;
const finding = {
  skill_key: "api_design",
  skill_label: "API design",
  category: "evidence_supported",
  capability: "supported",
  evidence_status: "valid",
  confidence: "medium",
  gap_status: "met",
  gap_size: null,
  target_level: 2,
  criticality: "core",
  ceiling: 2,
  declaration_status: "declared",
  target_exceeds_ceiling: false,
  declared_level: 2,
  observed_signal_count: 1,
  stale_evidence_count: 0,
  assessment_repeated: false,
  explanation: "A submitted structured assessment supports this capability at the current ruleset level.",
  evidence_refs: [
    {
      id: "evidence-1",
      source: "assessment",
      evidence_type: "assessment_result",
      strength_class: "strong",
      availability: "available",
      collected_at: ago(4),
      freshness: "fresh",
      provenance: "Signed-in assessment attempt; server-scored.",
    },
  ],
  limitations: ["A structured assessment samples a limited set of questions."],
  rule_ids: ["R3"],
};
const latestSnapshot = {
  id: "snapshot-1",
  direction_key: "backend",
  assessment_status: "ready",
  taxonomy_version: "1.0",
  ruleset_version: "1.0",
  engine_version: "1.0",
  inputs_digest: "review-digest-0001",
  generated_at: ago(1),
  findings: [
    finding,
    ...skills.slice(1, 5).map((skill) => ({
      ...finding,
      skill_key: skill.key,
      skill_label: skill.label,
      category: "insufficient_evidence",
      capability: "unknown",
      evidence_status: "insufficient",
      confidence: "low",
      gap_status: "unknown",
      gap_size: null,
      declaration_status: "missing",
      declared_level: null,
      observed_signal_count: 0,
      stale_evidence_count: 0,
      explanation: `There is not enough ${skill.label.toLowerCase()} evidence to assess this area. This is not a confirmed skill gap.`,
      evidence_refs: [],
      rule_ids: ["R1"],
    })),
  ],
  limitations: ["Sample preview data. A real account uses its persisted evidence and current rules."],
};
const moduleList = ["backend", "database", "software_engineering", "foundations"].map((key) => ({
  key,
  label: key.replaceAll("_", " "),
  item_count: 18,
  available: false,
  in_progress_id: null,
  last_submitted_at: null,
  cooldown_until: null,
}));
const recommendationList = {
  snapshot_id: latestSnapshot.id,
  items: [
    {
      id: "recommendation-1",
      snapshot_id: latestSnapshot.id,
      type: "assess_first",
      skill_key: "sql",
      priority: 1,
      active: true,
      status: "pending",
      problem: "SQL evidence is not yet available",
      evidence_refs: [],
      prioritization_reason: "A core skill currently has insufficient evidence.",
      action: "Complete the SQL assessment module when its reviewed question bank is available.",
      expected_outcome: "A structured result will clarify what the sampled evidence supports.",
      completion_rule: {},
      template_version: "1.0",
      progress: [],
    },
  ],
};

const json = (b: unknown, status = 200) => Response.json(b, { status });
function compareMock(x: string, y: string) {
  const [a, b] = [x, y].map((id) => assessments.find((i) => i.id === id)!);
  const dims = (a!.result.dimensions ?? []).map((d) => {
    const o = b!.result.dimensions.find((e) => e.dimension === d.dimension)!;
    return {
      dimension: d.dimension,
      from_state: d.evidence_state,
      to_state: o.evidence_state,
      deltas: d.values.map((v) => {
        const t = o.values.find((w) => w.name === v.name)?.value ?? null;
        const delta = typeof v.value === "number" && typeof t === "number" ? t - v.value : null;
        return { name: v.name, from: v.value, to: t, delta };
      }),
    };
  });
  return {
    from: { id: a!.id, created_at: a!.created_at },
    to: { id: b!.id, created_at: b!.created_at },
    comparable: true,
    disclosures: ["Sample data."],
    dimensions: dims,
  };
}

function route(path: string, method: string, body: Record<string, unknown>): Response | Promise<Response> {
  if (path === "/health") return json({ status: "ok", version: "mock" });
  if (flag === "error" && path.startsWith("/api/v1"))
    return json(
      {
        error: {
          code: "internal",
          message: "The mock server is failing on purpose.",
          request_id: "mock-0001",
        },
      },
      500,
    );
  if (flag === "partial" && ["/api/v1/taxonomy/skills", "/api/v1/recommendations"].includes(path))
    return json({ error: { code: "unavailable", message: "Sample response unavailable." } }, 503);
  const empty = flag === "empty";
  const onboarding = flag === "onboarding";
  if (path === "/api/v1/me")
    return json({
      user_id: "review-user",
      email: null,
      profile: onboarding ? null : profile,
      onboarding_complete: !onboarding,
    });
  if (path === "/api/v1/directions")
    return json([
      {
        key: "backend",
        label: "Backend engineering",
        description: "Server-side software engineering: APIs, data and reliability.",
      },
      {
        key: "general_software",
        label: "General software engineering",
        description: "Broad software engineering across fundamentals and practices.",
      },
    ]);
  if (path.startsWith("/api/v1/evidence?"))
    return json(
      empty
        ? []
        : projectEvidence.slice(0, 4).map((project, i) => ({
            id: "language-" + project.id,
            source: "github",
            evidence_type: "repo_uses_language",
            strength_class: "observed",
            provenance: {},
            payload: { repository: project.repository, language: i === 0 ? "Python" : notebooks[i - 1]?.[5] },
            availability: "available",
            collected_at: integrations[0]?.last_success_at,
            fresh_until: null,
            skill_keys: [],
          })),
    );
  if (path === "/api/v1/me/profile") return json(Object.assign(profile, body));
  if (path === "/api/v1/me/onboarding/complete") return json({ onboarding_complete: true, profile });
  if (path === "/api/v1/me/privacy") {
    if (method === "PUT") research = body.research === true;
    return json({ research_consent: research });
  }
  if (path === "/api/v1/me/export") return json({ profile, integrations });
  if (path.startsWith("/api/v1/me/data-requests/deletion") && method === "POST")
    return new Response(null, { status: 204 });
  if (path === "/auth/logout" && method === "POST") return new Response(null, { status: 204 });
  if (path === "/api/v1/integrations") return json({ items: empty ? [] : integrations });
  if (path === "/api/v1/integrations/github" && method === "PUT") {
    const item = {
      ...integrations[0]!,
      provider: "github",
      external_username: String(body.username),
      status: "connected",
    };
    integrations.splice(0, integrations.length, item);
    return json(item);
  }
  if (path.startsWith("/api/v1/integrations/github") && method === "DELETE") {
    integrations.splice(0);
    return new Response(null, { status: 204 });
  }
  if (path.startsWith("/api/v1/sync-runs/")) return json(run);
  if (path.startsWith("/api/v1/sync-runs?")) return json({ items: empty ? [] : runs });
  if (path === "/api/v1/taxonomy/skills") return json(skills);
  if (path === "/api/v1/me/declarations") {
    if (method === "PUT" && Array.isArray(body.items))
      declarationEvidence = body.items.map((item) => declaration(item.skill_key, item.level));
    return json(declarationEvidence);
  }
  if (path === "/api/v1/projects" && method === "GET") return json(projectEvidence);
  if (path === "/api/v1/projects" && method === "POST") {
    const item = {
      ...projectEvidence[0],
      ...body,
      id: crypto.randomUUID(),
      source: "user_submission",
      verification_status: "unverified",
      submitted_at: ago(0),
      updated_at: ago(0),
      repository: null,
    } as ProjectEvidence;
    projectEvidence.unshift(item);
    return json(item, 201);
  }
  if (path === "/api/v1/rubrics/project") return json({ version: "project-1.0", criteria: [] });
  if (path.endsWith("/claims")) {
    if (method === "PUT" && Array.isArray(body.items)) claims.set(path, body.items);
    return json(claims.get(path) ?? []);
  }
  if (/\/api\/v1\/projects\/[^/]+\/verification\/latest$/.test(path))
    return json(
      { error: { code: "not_found", message: "No verification exists yet.", request_id: "mock" } },
      404,
    );
  if (/^\/api\/v1\/projects\/[^/]+$/.test(path)) {
    const index = projectEvidence.findIndex((item) => item.id === path.split("/").at(-1));
    if (index >= 0 && method === "DELETE") {
      projectEvidence.splice(index, 1);
      return new Response(null, { status: 204 });
    }
    if (index >= 0 && method === "PUT")
      return json(Object.assign(projectEvidence[index]!, body, { updated_at: ago(0) }));
  }
  if (path === "/api/v1/assessment-modules") return json(moduleList);
  if (path === "/api/v1/attempts") return json({ items: [] });
  if (path.endsWith("/progress") && method === "POST") {
    const item = recommendationList.items[0]!;
    item.status = body.event === "reopened" ? "pending" : String(body.event);
    return json(item);
  }
  if (path.startsWith("/api/v1/recommendations")) return json(recommendationList);
  if (path === "/api/v1/snapshots/latest")
    return empty
      ? json({ error: { code: "not_found", message: "No snapshot yet.", request_id: "mock" } }, 404)
      : json(latestSnapshot);
  if (path === "/api/v1/snapshots" && method === "POST") return json(latestSnapshot, 201);
  if (path.startsWith("/api/v1/snapshots?") || path === "/api/v1/snapshots")
    return json({
      items: empty
        ? []
        : [latestSnapshot, { ...latestSnapshot, id: "snapshot-previous", generated_at: ago(8) }],
      next_cursor: null,
    });
  if (path.startsWith("/api/v1/snapshots/compare?"))
    return json({
      comparable: true,
      disclosures: ["The preview snapshots contain the same findings."],
      skills: [],
      completed_recommendations: [],
    });
  if (path.startsWith("/api/v1/snapshots/")) return json(latestSnapshot);
  if (path.endsWith("/sync")) return json({ id: "r1" }, 202);

  if (path.startsWith("/api/v1/assessments")) {
    if (method === "POST") return json(assessments[0]!, 201);
    const m = /assessments\/(\w+)\/compare\/(\w+)/.exec(path);
    if (m) return json(compareMock(m[1]!, m[2]!));
    return json({ items: empty ? [] : assessments });
  }
  return json({ error: { code: "not_found", message: "No mock for this route.", request_id: "mock" } }, 404);
}

export function installMock() {
  if (flag === "empty") {
    projectEvidence.length = 0;
    declarationEvidence = [];
  }
  const real = window.fetch.bind(window);
  window.fetch = async (input, init) => {
    const u = new URL(
      typeof input === "string" ? input : input instanceof URL ? input.href : input.url,
      location.href,
    );
    if (u.host === "mock.idp")
      // OIDC stand-in so the normal session code path runs unchanged
      return u.pathname.endsWith("oauth-authorization-server")
        ? json({
            issuer: "http://mock.idp",
            authorization_endpoint: "http://mock.idp/auth",
            token_endpoint: "http://mock.idp/token",
          })
        : json({ access_token: "mock", expires_in: 3600, refresh_token: "mock" });
    if (u.origin !== new URL(API_BASE_URL).origin) return real(input, init);
    if (flag === "slow") await new Promise((r) => setTimeout(r, 60_000));
    if (
      flag === "pending" &&
      [
        "/api/v1/projects",
        "/api/v1/taxonomy/skills",
        "/api/v1/me/declarations",
        "/api/v1/recommendations",
        "/api/v1/integrations",
      ].includes(u.pathname)
    )
      await new Promise((r) => setTimeout(r, 4500));
    return route(
      u.pathname + u.search,
      (init?.method ?? "GET").toUpperCase(),
      typeof init?.body === "string" ? JSON.parse(init.body) : {},
    );
  };
}

let callbackState: string | null = null;
export const mockNative: Native = {
  loadRefresh: async () => (location.hash === "#signed-out" ? null : "mock"),
  saveRefresh: async () => {},
  clearRefresh: async () => {},
  listen: async () => 0,
  waitCallback: async () => {
    if (!callbackState) throw new Error("mock sign-in was not started");
    return `code=mock-code&state=${encodeURIComponent(callbackState)}`;
  },
  openBrowser: async (url) => {
    callbackState = new URL(url).searchParams.get("state");
  },
};
