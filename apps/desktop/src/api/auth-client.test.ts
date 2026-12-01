import { afterEach, expect, it, vi } from "vitest";
import { ApiError, request, setAuthHooks } from "./client";

afterEach(() => {
  setAuthHooks(null);
  vi.unstubAllGlobals();
});
const res = (s: number) => new Response(s === 204 ? null : "{}", { status: s });
function hooks(over = {}) {
  const h = {
    getToken: vi.fn().mockResolvedValue("t"),
    refresh: vi.fn().mockResolvedValue(true),
    onSessionLost: vi.fn(),
    ...over,
  };
  setAuthHooks(h);
  return h;
}

it("attaches the token and skips auth for anonymous calls", async () => {
  const f = vi.fn().mockImplementation(() => Promise.resolve(res(200)));
  vi.stubGlobal("fetch", f);
  hooks();
  await request("/x");
  await request("/health", { anonymous: true });
  expect(f.mock.calls[0]![1].headers.Authorization).toBe("Bearer t");
  expect(f.mock.calls[1]![1].headers.Authorization).toBeUndefined();
});

it("on 401 refreshes once and replays an idempotent request", async () => {
  const f = vi.fn().mockResolvedValueOnce(res(401)).mockResolvedValueOnce(res(200));
  vi.stubGlobal("fetch", f);
  const h = hooks();
  await request("/x", { method: "PUT", body: {} });
  expect(f).toHaveBeenCalledTimes(2);
  expect(h.refresh).toHaveBeenCalledOnce();
  expect(h.onSessionLost).not.toHaveBeenCalled();
});

it("never replays a POST after 401 and does not declare the session lost", async () => {
  const f = vi.fn().mockResolvedValue(res(401));
  vi.stubGlobal("fetch", f);
  const h = hooks();
  await expect(request("/x", { method: "POST" })).rejects.toMatchObject({
    status: 401,
    code: "auth_rejected",
  });
  expect(f).toHaveBeenCalledTimes(1);
  expect(h.onSessionLost).not.toHaveBeenCalled();
});

it("401 -> refresh ok -> replay 401 surfaces a distinct error and keeps the session", async () => {
  const f = vi.fn().mockResolvedValue(res(401));
  vi.stubGlobal("fetch", f);
  const h = hooks();
  await expect(request("/x")).rejects.toMatchObject({
    status: 401,
    message: expect.stringContaining("not an expired session"),
  });
  expect(f).toHaveBeenCalledTimes(2);
  expect(h.refresh).toHaveBeenCalledOnce();
  expect(h.onSessionLost).not.toHaveBeenCalled();
});

it("declares the session lost only when refresh reports a definitive end", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(res(401)));
  const h = hooks({ refresh: vi.fn().mockResolvedValue(false) });
  await expect(request("/x")).rejects.toBeInstanceOf(ApiError);
  expect(h.onSessionLost).toHaveBeenCalledOnce();
});

it("a transient refresh failure propagates and keeps the session", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(res(401)));
  const h = hooks({ refresh: vi.fn().mockRejectedValue(new ApiError("network", "down")) });
  await expect(request("/x")).rejects.toMatchObject({ kind: "network" });
  expect(h.onSessionLost).not.toHaveBeenCalled();
});

it("ignores 403", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(res(403)));
  const h2 = hooks();
  await expect(request("/x")).rejects.toMatchObject({ status: 403 });
  expect(h2.onSessionLost).not.toHaveBeenCalled();
});
