import { render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import Integrations from "./Integrations";

afterEach(() => {
  vi.unstubAllGlobals();
});

it("shows persisted GitHub sync history with observation counts and limitations", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/integrations"))
        return Response.json({
          items: [
            {
              id: "integration-1",
              provider: "github",
              external_username: "octocat",
              status: "connected",
              last_attempt_at: "2026-01-01T00:00:00Z",
              last_success_at: "2026-01-01T00:00:00Z",
            },
          ],
        });
      if (url.includes("/sync-runs"))
        return Response.json({
          items: [
            {
              id: "run-1",
              provider: "github",
              status: "partial",
              completed_at: "2026-01-02T00:00:00Z",
              records_created: 6,
              records_rejected: 1,
              safe_error_code: "partial_result",
            },
          ],
        });
      return Response.json({ error: { code: "not_found", message: "Not found" } }, { status: 404 });
    }),
  );

  render(<Integrations />);

  expect(await screen.findByRole("heading", { name: "Your coding rhythm." })).toBeInTheDocument();
  expect(await screen.findByText("octocat")).toBeInTheDocument();
  expect(await screen.findByText(/6 observations · 1 skipped/)).toBeInTheDocument();
  expect(
    screen.getByText(/Repository activity is contextual evidence, not proof of skill/),
  ).toBeInTheDocument();
});
