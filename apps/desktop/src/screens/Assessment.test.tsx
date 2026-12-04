import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import Assessment from "./Assessment";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const inProgress = (response: string | null = null) => ({
  id: "attempt-1",
  module_key: "PF",
  bank_version: "1.0",
  status: "in_progress" as const,
  repeated_items: false,
  started_at: "2026-01-01T00:00:00Z",
  items: [
    {
      id: "item-1",
      position: 1,
      skill_key: "PF.core_constructs",
      level: 1,
      kind: "single" as const,
      stem: "Which option is correct?",
      options: [
        { id: "a", text: "First option" },
        { id: "b", text: "Second option" },
        { id: "c", text: "Third option" },
        { id: "d", text: "Fourth option" },
      ],
      response,
    },
  ],
});

it("starts, saves, submits, and shows server-scored assessment feedback", async () => {
  let attempt = inProgress();
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.endsWith("/assessment-modules"))
      return Response.json([
        {
          key: "PF",
          label: "Programming fundamentals",
          item_count: 1,
          available: true,
          in_progress_id: null,
          last_submitted_at: null,
          cooldown_until: null,
        },
      ]);
    if (url.endsWith("/assessment-modules/PF/attempts")) return Response.json(attempt, { status: 201 });
    if (url.endsWith("/attempts")) return Response.json({ items: [] });
    if (url.includes("/responses/")) {
      const body = JSON.parse(String(init?.body)) as { response: string };
      attempt = inProgress(body.response);
      return Response.json(attempt);
    }
    if (url.endsWith("/submit"))
      return Response.json({
        ...attempt,
        status: "submitted",
        submitted_at: "2026-01-01T00:05:00Z",
        items: [
          {
            ...attempt.items[0],
            is_correct: true,
            explanation: "The submitted answer follows the rule.",
          },
        ],
        results: [
          {
            skill_key: "PF.core_constructs",
            l1_correct: 1,
            l1_total: 1,
            l1_answered: 1,
            l2_correct: 0,
            l2_total: 0,
            l2_answered: 0,
            level: 1,
            result_status: "valid",
          },
        ],
      });
    if (url.endsWith("/snapshots/latest"))
      return Response.json({ title: "Not found", status: 404 }, { status: 404 });
    return Response.json({ items: [] });
  });
  vi.stubGlobal("fetch", fetchMock);
  vi.spyOn(window, "confirm").mockReturnValue(true);

  render(
    <MemoryRouter>
      <Assessment />
    </MemoryRouter>,
  );
  await userEvent.click(await screen.findByRole("button", { name: "Start assessment" }));
  await userEvent.click(await screen.findByLabelText("Second option"));
  await waitFor(() =>
    expect(fetchMock.mock.calls.some(([url]) => String(url).includes("/responses/"))).toBe(true),
  );
  await userEvent.click(screen.getByRole("button", { name: "Review and submit" }));

  expect(await screen.findByText(/Correct\./)).toBeInTheDocument();
  expect(screen.getByText(/level 1 1\/1/)).toBeInTheDocument();
  expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith("/submit"))).toBe(true);
});
