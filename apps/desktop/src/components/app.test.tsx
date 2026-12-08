import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import App from "../App";
import type { Native } from "../auth/native";
import { ConnectionProvider, useConnection } from "../connection";
import { ErrorState, Input } from ".";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

function Probe() {
  const { status } = useConnection();
  return <span>{status}</span>;
}

it("reports offline when the API is down, without crashing", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("down")));
  render(
    <ConnectionProvider>
      <Probe />
    </ConnectionProvider>,
  );
  expect(await screen.findByText("offline")).toBeInTheDocument();
});

it("reports online when health succeeds", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response('{"status":"ok","version":"1"}')));
  render(
    <ConnectionProvider>
      <Probe />
    </ConnectionProvider>,
  );
  expect(await screen.findByText("online")).toBeInTheDocument();
});

it("shows the sign-in screen, not app data, when there is no session", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("down")));
  render(
    <MemoryRouter>
      <App />
    </MemoryRouter>,
  );
  expect(
    await screen.findByText("Open the NexGauge desktop app to sign in with Google."),
  ).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /sign in/i })).not.toBeInTheDocument();
  expect(screen.queryByText("Dashboard")).toBeNull();
});

function authNative(): Native {
  let refresh: string | null = "stored-refresh";
  return {
    loadRefresh: async () => refresh,
    saveRefresh: async (token) => {
      refresh = token;
    },
    clearRefresh: async () => {
      refresh = null;
    },
    listen: async () => 4821,
    openBrowser: async () => {},
    waitCallback: async () => "",
  };
}

function appFetch({ complete = false }: { complete?: boolean } = {}) {
  const profile = {
    user_id: "user-1",
    display_name: "Ada Student",
    institution: null,
    degree_field: null,
    branch: null,
    graduation_year: null,
    cgpa: null,
    direction_key: "backend",
    onboarding_completed_at: complete ? "2026-01-01T00:00:00Z" : null,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
  const calls: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      calls.push(`${init?.method ?? "GET"} ${url}`);
      if (url.endsWith("/health")) return Response.json({ status: "ok" });
      if (url.endsWith("/.well-known/oauth-authorization-server"))
        return Response.json({
          issuer: "https://idp.test",
          authorization_endpoint: "https://idp.test/authorize",
          token_endpoint: "https://idp.test/token",
        });
      if (url === "https://idp.test/token")
        return Response.json({
          access_token: "test-access-token",
          refresh_token: "rotated-refresh",
          expires_in: 300,
        });
      if (url.endsWith("/api/v1/me"))
        return Response.json({
          user_id: "user-1",
          email: null,
          profile: complete ? profile : null,
          onboarding_complete: complete,
        });
      if (url.endsWith("/api/v1/directions"))
        return Response.json([
          { key: "backend", label: "Backend engineering", description: "Server-side software." },
          { key: "general_software", label: "General software engineering", description: "Broad software." },
        ]);
      if (url.endsWith("/api/v1/taxonomy/skills")) return Response.json([]);
      if (url.endsWith("/api/v1/me/declarations")) return Response.json([]);
      if (url.endsWith("/api/v1/projects")) return Response.json([]);
      if (url.endsWith("/api/v1/me/profile")) return Response.json(profile);
      if (url.endsWith("/api/v1/me/onboarding/complete"))
        return Response.json({
          onboarding_complete: true,
          profile: { ...profile, onboarding_completed_at: "2026-01-02T00:00:00Z" },
        });
      return Response.json({ error: { code: "not_found", message: "Not found" } }, { status: 404 });
    }),
  );
  return calls;
}

it("routes a signed-in first-time user through persisted onboarding before app screens", async () => {
  vi.stubEnv("VITE_AUTH_ISSUER", "https://idp.test");
  vi.stubEnv("VITE_AUTH_CLIENT_ID", "desktop-client");
  const calls = appFetch();
  render(
    <MemoryRouter initialEntries={["/overview"]}>
      <App native={authNative()} />
    </MemoryRouter>,
  );
  expect(await screen.findByRole("heading", { name: "Set up your profile" })).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Assessment" })).toBeNull();
  await userEvent.type(screen.getByLabelText("Display name"), "Ada Lovelace");
  await userEvent.selectOptions(screen.getByLabelText("Career direction"), "backend");
  await userEvent.click(screen.getByRole("button", { name: "Complete setup" }));
  expect(await screen.findByRole("link", { name: "Insights" })).toBeInTheDocument();
  await userEvent.click(screen.getByText("Workspace tools"));
  expect(screen.getByRole("link", { name: "Assessment details" })).toBeInTheDocument();
  expect(calls.some((entry) => entry.includes("PUT http://localhost:8000/api/v1/me/profile"))).toBe(true);
  expect(
    calls.some((entry) => entry.includes("POST http://localhost:8000/api/v1/me/onboarding/complete")),
  ).toBe(true);
});

it("returns a completed account to protected application navigation", async () => {
  vi.stubEnv("VITE_AUTH_ISSUER", "https://idp.test");
  vi.stubEnv("VITE_AUTH_CLIENT_ID", "desktop-client");
  appFetch({ complete: true });
  render(
    <MemoryRouter initialEntries={["/overview"]}>
      <App native={authNative()} />
    </MemoryRouter>,
  );
  expect(await screen.findByRole("link", { name: "Insights" })).toBeInTheDocument();
  const primary = screen.getByRole("navigation", { name: "Primary" });
  expect(primary.querySelectorAll("a")).toHaveLength(6);
  for (const label of ["Overview", "Activity", "Projects", "Insights", "Profile", "Settings"])
    expect(screen.getByRole("link", { name: label })).toBeInTheDocument();
  await userEvent.click(screen.getByRole("link", { name: "Projects" }));
  expect(screen.getByRole("link", { name: "Projects" })).toHaveAttribute("aria-current", "page");
  expect(await screen.findByRole("heading", { name: "Project dossiers" })).toBeInTheDocument();
  expect(screen.getAllByRole("link", { name: "Profile" })).toHaveLength(1);
  await userEvent.click(screen.getByText("Workspace tools"));
  expect(screen.getByRole("link", { name: "Assessment details" })).toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "Set up your profile" })).toBeNull();
});

it("labels fields and errors accessibly", () => {
  render(
    <>
      <Input label="Email" error="Required" />
      <ErrorState message="x" />
    </>,
  );
  expect(screen.getByLabelText("Email")).toHaveAccessibleDescription("Required");
});
