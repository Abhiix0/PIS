import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import Assessment from "./Assessment";
import Dashboard from "./Dashboard";
import History from "./History";
import Integrations from "./Integrations";
import Overview from "./Overview";
import Plan from "./Plan";

afterEach(() => vi.unstubAllGlobals());

// [screen, body of the empty response, empty-state text]
const SCREENS = [
  ["Overview", Overview, { items: [] }, /No assessment snapshot yet/],
  ["Assessment", Assessment, { items: [] }, /No attempts yet/],
  ["History", History, { items: [] }, /No assessments yet/],
  ["Plan", Plan, { snapshot_id: "s1", items: [] }, /No current actions/],
  ["Integrations", Integrations, { items: [] }, /Nothing connected yet/],
  ["Profile", Dashboard, { user_id: "u", profile: null }, /No profile yet/],
] as const;

describe.each(SCREENS)("%s states", (_n, Screen, empty, emptyText) => {
  it("shows a loading status while the request is pending", () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => new Promise(() => {})),
    );
    render(
      <MemoryRouter>
        <Screen />
      </MemoryRouter>,
    );
    expect(screen.getByRole("status")).toHaveTextContent("Loading");
  });
  it("shows an empty state", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/snapshots/latest"))
          return Response.json({ title: "Not found", status: 404 }, { status: 404 });
        if (url.includes("/snapshots?")) return Response.json({ items: [], next_cursor: null });
        if (url.endsWith("/assessment-modules")) return Response.json([]);
        if (url.endsWith("/attempts")) return Response.json({ items: [] });
        return url.endsWith("/directions")
          ? Response.json([
              { key: "backend", label: "Backend engineering", description: "Server-side software." },
            ])
          : Response.json(empty);
      }),
    );
    render(
      <MemoryRouter>
        <Screen />
      </MemoryRouter>,
    );
    expect(await screen.findByText(emptyText)).toBeInTheDocument();
  });
  it("shows an error with retry when the server fails", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        Response.json({ error: { code: "x", message: "Boom", request_id: "r1" } }, { status: 500 }),
      ),
    );
    render(
      <MemoryRouter>
        <Screen />
      </MemoryRouter>,
    );
    expect(await screen.findByRole("alert")).toHaveTextContent("Boom (ref r1)");
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });
});

it("marks status with text, not colour alone", async () => {
  const { StatusBadge } = await import("../components");
  render(<StatusBadge status="failed" />);
  expect(screen.getByText(/Failed/)).toBeInTheDocument();
});
