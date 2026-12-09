import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import SkillDeclarations from "./SkillDeclarations";
import SkillsEvidence from "./SkillsEvidence";

afterEach(() => vi.unstubAllGlobals());

const skill = {
  key: "SE.testing",
  dimension_key: "SE",
  dimension_label: "Software engineering practices",
  label: "Testing",
  description: "Unit and integration tests.",
};

it("loads declarations, saves them, and submits project claims as unverified", async () => {
  const requests: { url: string; init?: RequestInit }[] = [];
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    requests.push({ url, init });
    if (url.endsWith("/taxonomy/skills")) return Response.json([skill]);
    if (url.endsWith("/me/declarations")) return Response.json([]);
    if (url.endsWith("/projects") && init?.method === "POST")
      return Response.json({ id: "p1", title: "Project", verification_status: "unverified" });
    if (url.endsWith("/projects")) return Response.json([]);
    return Response.json([]);
  });
  vi.stubGlobal("fetch", fetchMock);
  const { unmount } = render(
    <MemoryRouter>
      <SkillDeclarations />
    </MemoryRouter>,
  );
  const selfAssessment = await screen.findByLabelText("Testing self-assessment");
  await userEvent.selectOptions(selfAssessment, "intermediate");
  await userEvent.click(screen.getByRole("button", { name: "Save skill declarations" }));
  await waitFor(() =>
    expect(requests.some((r) => r.url.endsWith("/me/declarations") && r.init?.method === "PUT")).toBe(true),
  );
  const declaration = requests.find((r) => r.url.endsWith("/me/declarations") && r.init?.method === "PUT");
  expect(JSON.parse(declaration?.init?.body as string)).toEqual({
    items: [{ skill_key: "SE.testing", level: "intermediate" }],
  });

  unmount();
  render(<SkillsEvidence />);
  await userEvent.click(await screen.findByText("Add project evidence"));
  await userEvent.type(screen.getByLabelText("Project title"), "Project");
  await userEvent.type(screen.getByLabelText("Description"), "A small project.");
  await userEvent.type(screen.getByLabelText("Your contributions"), "I wrote the tests.");
  await userEvent.click(screen.getByRole("button", { name: "Save project" }));
  const project = requests.find((r) => r.url.endsWith("/projects") && r.init?.method === "POST");
  expect(JSON.parse(project?.init?.body as string)).toMatchObject({
    title: "Project",
    description: "A small project.",
    contributions: "I wrote the tests.",
  });
});

it("saves bounded rubric pointers and displays the pinned verification result", async () => {
  const requests: { url: string; init?: RequestInit }[] = [];
  const project = {
    id: "p1",
    title: "Project",
    description: "A small project.",
    reference: "https://github.com/octocat/project",
    skill_keys: ["BE.api_design"],
    contributions: "I wrote the routes.",
    source: "user_submission",
    verification_status: "unverified",
    submitted_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
  const evaluation = {
    id: "run-1",
    project_id: "p1",
    repository: "octocat/project",
    pinned_sha: "a".repeat(40),
    rubric_version: "1.0",
    owner_verified: true,
    status: "succeeded",
    evaluated_at: "2026-01-01T00:00:00Z",
    results: [
      {
        criterion_key: "PRJ-API-2",
        skill_key: "BE.api_design",
        level: 2,
        method: "H",
        outcome: "verified",
        detail: { route_shapes: 3 },
      },
    ],
    limitations: ["This heuristic does not assess code quality."],
  };
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    requests.push({ url, init });
    if (url.endsWith("/taxonomy/skills")) return Response.json([skill]);
    if (url.endsWith("/me/declarations")) return Response.json([]);
    if (url.endsWith("/projects")) return Response.json([project]);
    if (url.endsWith("/rubrics/project"))
      return Response.json({
        version: "1.0",
        criteria: [
          {
            key: "PRJ-API-2",
            skill_key: "BE.api_design",
            level: 2,
            method: "H",
            needs_pointer: true,
            description: "API route shape",
            check: { type: "api_route_shape" },
          },
        ],
      });
    if (url.endsWith("/claims") && init?.method === "PUT") return Response.json([]);
    if (url.endsWith("/claims")) return Response.json([]);
    if (url.endsWith("/verification/latest"))
      return Response.json({ title: "Not found", status: 404 }, { status: 404 });
    if (url.endsWith("/evaluate")) return Response.json(evaluation);
    return Response.json([]);
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<SkillsEvidence />);

  await userEvent.click(await screen.findByRole("button", { name: "Open dossier" }));
  await userEvent.type(await screen.findByLabelText(/PRJ-API-2/), "src/routes.py");
  await userEvent.click(screen.getByRole("button", { name: "Save check pointers" }));
  await waitFor(() =>
    expect(
      requests.some((request) => request.url.endsWith("/claims") && request.init?.method === "PUT"),
    ).toBe(true),
  );
  await userEvent.click(screen.getByRole("button", { name: "Verify public repository" }));

  expect(await screen.findByText(/pinned aaaaaaaaaaaa/)).toBeInTheDocument();
  expect(screen.getByText(/heuristic shape check/)).toBeInTheDocument();
  expect(screen.getByText(/does not assess code quality/)).toBeInTheDocument();
});
