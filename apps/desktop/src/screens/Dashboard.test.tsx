import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import Dashboard, { validate } from "./Dashboard";

afterEach(() => vi.unstubAllGlobals());
const json = (b: unknown, status = 200) => Response.json(b, { status });
const err = (status: number, code: string, message: string) =>
  json({ error: { code, message, request_id: "r9" } }, status);

function serve(me: unknown, put?: () => Response) {
  const f = vi.fn(async (url: string, init?: RequestInit) => {
    if (init?.method === "PUT") return put!();
    if (url.endsWith("/directions"))
      return json([
        { key: "backend", label: "Backend engineering", description: "Server-side software." },
        { key: "general_software", label: "General software engineering", description: "Broad software." },
      ]);
    return url.endsWith("/me") ? json(me) : url.endsWith("/integrations") ? json({ items: [] }) : json([]);
  });
  vi.stubGlobal("fetch", f);
  return f;
}

it("validates against the server's limits", () => {
  expect(validate({ display_name: "", graduation_year: "1999", cgpa: "11" })).toEqual({
    display_name: expect.any(String),
    graduation_year: expect.any(String),
    cgpa: expect.any(String),
  });
  expect(validate({ display_name: "A", graduation_year: "", cgpa: "" })).toEqual({});
});

it("shows an empty state, saves a new profile, and shows it", async () => {
  const p = {
    user_id: "u",
    display_name: "Ada",
    institution: null,
    degree_field: null,
    branch: null,
    graduation_year: null,
    cgpa: 8.5,
    direction_key: null,
    onboarding_completed_at: null,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
  const f = serve({ user_id: "u", profile: null }, () => json(p, 201));
  render(
    <MemoryRouter>
      <Dashboard />
    </MemoryRouter>,
  );
  expect(await screen.findByText(/No profile yet/)).toBeInTheDocument();
  await userEvent.type(screen.getByLabelText("Name"), "Ada");
  await userEvent.type(screen.getByLabelText("CGPA"), "8.5");
  await userEvent.click(screen.getByText("Save profile"));
  expect(await screen.findByText("Ada")).toBeInTheDocument();
  const put = f.mock.calls.find((c) => c[1]?.method === "PUT")!;
  expect(JSON.parse(put[1]!.body as string)).toEqual({
    display_name: "Ada",
    institution: null,
    degree_field: null,
    graduation_year: null,
    cgpa: 8.5,
    direction_key: null,
  });
});

it("blocks invalid input client-side without calling the API", async () => {
  const f = serve({ user_id: "u", profile: null });
  render(
    <MemoryRouter>
      <Dashboard />
    </MemoryRouter>,
  );
  await userEvent.click(await screen.findByText("Save profile"));
  expect(screen.getByText(/Enter a name/)).toBeInTheDocument();
  expect(f.mock.calls.every((c) => c[1]?.method !== "PUT")).toBe(true);
});

it("keeps the input and shows the server's message on a failed save", async () => {
  serve({ user_id: "u", profile: null }, () => err(409, "conflict", "Profile changed elsewhere"));
  render(
    <MemoryRouter>
      <Dashboard />
    </MemoryRouter>,
  );
  await userEvent.type(await screen.findByLabelText("Name"), "Ada");
  await userEvent.click(screen.getByText("Save profile"));
  await waitFor(() =>
    expect(screen.getByRole("alert")).toHaveTextContent("Profile changed elsewhere (ref r9)"),
  );
  expect(screen.getByLabelText("Name")).toHaveValue("Ada");
});

it("offers retry when the backend is unreachable", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("down")));
  render(
    <MemoryRouter>
      <Dashboard />
    </MemoryRouter>,
  );
  expect(await screen.findByRole("alert")).toHaveTextContent(/cannot reach the server/i);
  expect(screen.getByText("Retry")).toBeInTheDocument();
});

it("keeps independent profile evidence visible and retries only the failed catalogue", async () => {
  let attempts = 0;
  const requests = vi.fn(async (url: string) => {
    if (url.endsWith("/me")) return json({ profile: { display_name: "Ada", direction_key: "backend" } });
    if (url.endsWith("/declarations"))
      return json([
        { id: "d1", payload: { skill_key: "api_design", level: "beginner" }, skill_keys: ["api_design"] },
      ]);
    if (url.endsWith("/taxonomy/skills"))
      return ++attempts === 1
        ? err(503, "unavailable", "Catalogue offline")
        : json([{ key: "api_design", label: "API design" }]);
    if (url.endsWith("/projects")) return err(503, "unavailable", "Project request failed");
    return json({ items: [{ provider: "github", status: "connected", external_username: "ada-records" }] });
  });
  vi.stubGlobal("fetch", requests);
  render(
    <MemoryRouter>
      <Dashboard />
    </MemoryRouter>,
  );
  expect(await screen.findByText("ada-records")).toBeVisible();
  expect(await screen.findByText("beginner")).toBeVisible();
  expect(screen.queryByText("No projects submitted yet.")).not.toBeInTheDocument();
  await userEvent.click(await screen.findByRole("button", { name: "Retry skill catalogue" }));
  expect(await screen.findByText("API design")).toBeVisible();
  expect(screen.getByRole("button", { name: "Retry project context" })).toBeVisible();
  expect(requests.mock.calls.filter(([url]) => url.endsWith("/projects"))).toHaveLength(1);
});
