import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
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
  render(<SkillsEvidence />);
  const selfAssessment = await screen.findByLabelText("Testing self-assessment");
  await userEvent.selectOptions(selfAssessment, "intermediate");
  await userEvent.click(screen.getByRole("button", { name: "Save self-assessment" }));
  await waitFor(() =>
    expect(requests.some((r) => r.url.endsWith("/me/declarations") && r.init?.method === "PUT")).toBe(true),
  );
  const declaration = requests.find((r) => r.url.endsWith("/me/declarations") && r.init?.method === "PUT");
  expect(JSON.parse(declaration?.init?.body as string)).toEqual({
    items: [{ skill_key: "SE.testing", level: "intermediate" }],
  });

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
