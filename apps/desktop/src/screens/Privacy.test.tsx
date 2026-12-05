import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { SessionProvider } from "../auth/session";
import type { Native } from "../auth/native";
import Privacy from "./Privacy";

const native = {
  loadRefresh: vi.fn().mockResolvedValue(null),
  clearRefresh: vi.fn().mockResolvedValue(undefined),
} as unknown as Native;
let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  vi.clearAllMocks();
  native.loadRefresh = vi.fn().mockResolvedValue(null);
  native.clearRefresh = vi.fn().mockResolvedValue(undefined);
  fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    if (url.endsWith("/api/v1/me/privacy")) return Response.json({ research_consent: false });
    return new Response(null, { status: 204 });
  });
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

it("loads the persisted preference and requires exact typed confirmation before deletion", async () => {
  render(
    <SessionProvider native={native}>
      <Privacy />
    </SessionProvider>,
  );

  expect(await screen.findByRole("heading", { name: "Privacy and your data" })).toBeInTheDocument();
  expect(fetchMock).toHaveBeenCalledWith(
    expect.stringContaining("/api/v1/me/privacy"),
    expect.objectContaining({ method: "GET" }),
  );
  const deleteButton = screen.getByRole("button", { name: "Delete my account" });
  expect(deleteButton).toBeDisabled();

  const confirmation = screen.getByLabelText("Type DELETE to permanently remove your NexGauge data");
  fireEvent.change(confirmation, { target: { value: "delete" } });
  expect(deleteButton).toBeDisabled();
  fireEvent.change(confirmation, { target: { value: "DELETE" } });
  expect(deleteButton).toBeEnabled();
  fireEvent.click(deleteButton);

  await waitFor(() =>
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/me/data-requests/deletion?confirm=true"),
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ confirmation: "DELETE" }),
      }),
    ),
  );
  expect(fetchMock).toHaveBeenCalledWith(
    expect.stringContaining("/auth/logout"),
    expect.objectContaining({ method: "POST" }),
  );
  await waitFor(() => expect(native.clearRefresh).toHaveBeenCalledOnce());
});
