import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { SessionProvider, useSession } from "./session";
import {
  parseCallback,
  makePkce,
  discover,
  buildAuthUrl,
  describeClaims,
  classifyTokenError,
  exchangeCode,
  refreshTokens,
} from "./oidc";
import { request, setAuthHooks } from "../api/client";
import type { Native } from "./native";
import { native as realNative } from "./native";
import { installMock, mockNative } from "../api/mock";

const META = {
  issuer: "https://idp",
  authorization_endpoint: "https://idp/auth",
  token_endpoint: "https://idp/token",
  revocation_endpoint: "https://idp/revoke",
};
let calls: string[];
function idp(token: (form: URLSearchParams) => Response | Promise<Response>) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push(url);
      if (url.endsWith("oauth-authorization-server")) return Response.json(META);
      if (url === META.token_endpoint) return token(init!.body as URLSearchParams);
      return new Response(null, { status: 204 }); // revoke + /auth/logout
    }),
  );
}
const ok = (rt = "rt2") => Response.json({ access_token: "at", refresh_token: rt, expires_in: 300 });
const bad = (error: string, status = 400) => Response.json({ error }, { status });

function fakeNative(
  stored: string | null,
  cb?: (state: string) => string,
): Native & { saved: string[]; store: { v: string | null } } {
  const store = { v: stored };
  const saved: string[] = [];
  let url = "";
  return {
    store,
    saved,
    loadRefresh: async () => store.v,
    saveRefresh: async (t: string) => void ((store.v = t), saved.push(t)),
    clearRefresh: async () => void (store.v = null),
    listen: async () => 4242,
    openBrowser: async (u: string) => void (url = u),
    waitCallback: async () => cb!(new URL(url).searchParams.get("state")!),
  } as never;
}

function Probe() {
  const s = useSession();
  return (
    <div>
      <span data-testid="s">{s.state}</span>
      <span data-testid="n">{s.notice}</span>
      <button onClick={() => void s.signIn()}>in</button>
      <button onClick={() => void s.signOut()}>out</button>
    </div>
  );
}
const mount = (n: Native) =>
  render(
    <SessionProvider native={n}>
      <Probe />
    </SessionProvider>,
  );

beforeEach(() => {
  calls = [];
  vi.stubEnv("VITE_AUTH_ISSUER", "https://idp");
  vi.stubEnv("VITE_AUTH_CLIENT_ID", "cid");
});
afterEach(() => {
  setAuthHooks(null);
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

it("signs in with PKCE and stores only the refresh token natively", async () => {
  let form!: URLSearchParams;
  idp((f) => ((form = f), ok()));
  const n = fakeNative(null, (state) => `code=abc&state=${state}`);
  mount(n);
  await waitFor(() => expect(screen.getByTestId("s")).toHaveTextContent("signed-out"));
  await userEvent.click(screen.getByText("in"));
  await waitFor(() => expect(screen.getByTestId("s")).toHaveTextContent("signed-in"));
  expect(form.get("grant_type")).toBe("authorization_code");
  expect(form.get("code_verifier")).toBeTruthy();
  expect(form.get("redirect_uri")).toBe("http://127.0.0.1:4242");
  expect(n.saved).toEqual(["rt2"]);
});

it("browser mock preview can sign in again after signing out without a backend", async () => {
  vi.stubEnv("VITE_AUTH_ISSUER", "http://mock.idp");
  vi.stubEnv("VITE_AUTH_CLIENT_ID", "mock-client");
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => Promise.reject(new TypeError("no network"))),
  );
  installMock();
  mount(mockNative);
  await waitFor(() => expect(screen.getByTestId("s")).toHaveTextContent("signed-in"));
  await userEvent.click(screen.getByText("out"));
  await waitFor(() => expect(screen.getByTestId("s")).toHaveTextContent("signed-out"));
  await userEvent.click(screen.getByText("in"));
  await waitFor(() => expect(screen.getByTestId("s")).toHaveTextContent("signed-in"));
});

it("browser production mode explains that Google sign-in requires the desktop app", async () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  mount(realNative);
  await waitFor(() => expect(screen.getByTestId("s")).toHaveTextContent("signed-out"));
  await userEvent.click(screen.getByText("in"));
  expect(screen.getByTestId("n")).toHaveTextContent("available in the NexGauge desktop app");
  expect(fetchMock).not.toHaveBeenCalled();
});

it("treats a denied sign-in as cancellation, not an error", async () => {
  idp(() => ok());
  mount(fakeNative(null, (state) => `error=access_denied&state=${state}`));
  await waitFor(() => expect(screen.getByTestId("s")).toHaveTextContent("signed-out"));
  await userEvent.click(screen.getByText("in"));
  await waitFor(() => expect(screen.getByTestId("n")).toHaveTextContent("Sign-in cancelled."));
});

it("restores a session from the stored refresh token", async () => {
  idp(() => ok("rotated"));
  const n = fakeNative("old");
  mount(n);
  await waitFor(() => expect(screen.getByTestId("s")).toHaveTextContent("signed-in"));
  expect(n.saved).toEqual(["rotated"]);
});

it("an invalid_grant on restore clears the store and says the session expired", async () => {
  idp(() => bad("invalid_grant"));
  const n = fakeNative("old");
  mount(n);
  await waitFor(() => expect(screen.getByTestId("n")).toHaveTextContent("expired"));
  expect(n.store.v).toBeNull();
});

it("an unreachable IdP on restore keeps the stored token so the user can retry", async () => {
  idp(() => bad("server_error", 503));
  const n = fakeNative("old");
  mount(n);
  await waitFor(() => expect(screen.getByTestId("n")).toHaveTextContent("Cannot reach"));
  expect(n.store.v).toBe("old");
});

it.each([
  ["429", 429, "rate_limited"],
  ["5xx", 502, "server_error"],
  ["invalid_client", 401, "invalid_client"],
])("restore with %s keeps the stored token and does not say expired", async (_n, status, error) => {
  idp(() => bad(error, status));
  const n = fakeNative("old");
  mount(n);
  await waitFor(() => expect(screen.getByTestId("s")).toHaveTextContent("signed-out"));
  expect(screen.getByTestId("n")).not.toHaveTextContent("expired");
  expect(n.store.v).toBe("old");
});

it("restore with the IdP unreachable (fetch rejects) keeps the stored token", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => Promise.reject(new TypeError("offline"))),
  );
  const n = fakeNative("old");
  mount(n);
  await waitFor(() => expect(screen.getByTestId("n")).toHaveTextContent("Cannot reach"));
  expect(n.store.v).toBe("old");
});

it("classifies token errors explicitly", () => {
  expect(classifyTokenError(400, "invalid_grant").kind).toBe("invalid_grant");
  expect(classifyTokenError(429).kind).toBe("network");
  expect(classifyTokenError(503).kind).toBe("network");
  expect(classifyTokenError(401, "invalid_client").kind).toBe("config");
  expect(classifyTokenError(400, "weird").kind).toBe("other");
});

it("requires a refresh token to persist a new desktop session", async () => {
  idp(() => Response.json({ access_token: "access-only", expires_in: 300 }));
  await expect(exchangeCode(META, "code", "verifier", "http://127.0.0.1:1/callback")).rejects.toMatchObject({
    kind: "config",
    message: expect.stringContaining("did not issue a refresh token"),
  });
});

it("sign out revokes server-side and at the IdP, then clears the credential", async () => {
  idp(() => ok());
  const n = fakeNative("old");
  mount(n);
  await waitFor(() => expect(screen.getByTestId("s")).toHaveTextContent("signed-in"));
  await act(() => userEvent.click(screen.getByText("out")));
  await waitFor(() => expect(screen.getByTestId("s")).toHaveTextContent("signed-out"));
  expect(calls.some((u) => u.endsWith("/auth/logout"))).toBe(true);
  expect(calls).toContain(META.revocation_endpoint);
  expect(n.store.v).toBeNull();
});

it("rejects a callback whose state does not match", async () => {
  expect(() => parseCallback("code=a&state=evil", "good")).toThrow();
  expect(() => parseCallback("code=a&state=good&state=evil", "good")).toThrow();
  const p = await makePkce();
  expect(p.challenge).not.toBe(p.verifier);
});

it("metadata is rejected when its issuer differs, a field is missing, or the fetch fails", async () => {
  const meta = (m: object, status = 200) =>
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => Response.json(m, { status })),
    );
  meta({ ...META, issuer: "https://evil" });
  await expect(discover("https://idp")).rejects.toMatchObject({ kind: "config" });
  meta({ issuer: "https://idp", token_endpoint: "t" });
  await expect(discover("https://idp")).rejects.toMatchObject({ kind: "config" });
  meta(META, 500);
  await expect(discover("https://idp")).rejects.toMatchObject({ kind: "network" });
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => Promise.reject(new TypeError("offline"))),
  );
  await expect(discover("https://idp")).rejects.toMatchObject({ kind: "network" });
  meta(META);
  await expect(discover("https://idp")).resolves.toMatchObject({ token_endpoint: META.token_endpoint });
});

it("auth URL carries PKCE S256 and scopes, and no audience parameter", () => {
  const q = new URL(buildAuthUrl(META, "http://127.0.0.1:1/callback", { challenge: "c", state: "s" }))
    .searchParams;
  expect(q.get("code_challenge_method")).toBe("S256");
  expect(q.get("scope")).toBe("openid email offline_access");
  expect(q.has("audience")).toBe(false);
});

it("uses Google's desktop OIDC metadata, offline refresh and signed ID token for API auth", async () => {
  vi.stubEnv("VITE_AUTH_ISSUER", "https://accounts.google.com");
  const googleMeta = {
    issuer: "https://accounts.google.com",
    authorization_endpoint: "https://accounts.google.com/o/oauth2/v2/auth",
    token_endpoint: "https://oauth2.googleapis.com/token",
    revocation_endpoint: "https://oauth2.googleapis.com/revoke",
  };
  let grant = 0;
  const requested: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      requested.push(url);
      if (url === "https://accounts.google.com/.well-known/openid-configuration")
        return Response.json(googleMeta);
      if (url === googleMeta.token_endpoint) {
        grant++;
        const body = init?.body as URLSearchParams;
        expect(body.get("client_secret")).toBeNull();
        const payload = btoa(JSON.stringify({ nonce: "oauth-nonce" }))
          .replace(/\+/g, "-")
          .replace(/\//g, "_")
          .replace(/=+$/, "");
        return Response.json({
          access_token: `opaque-${grant}`,
          id_token: `header.${payload}.signature`,
          refresh_token: grant === 1 ? "google-refresh" : undefined,
          expires_in: 3600,
        });
      }
      throw new Error("unexpected endpoint");
    }),
  );

  const discovered = await discover("https://accounts.google.com");
  const params = new URL(
    buildAuthUrl(discovered, "http://127.0.0.1:4242", {
      challenge: "challenge",
      state: "state",
      nonce: "oauth-nonce",
    }),
  ).searchParams;
  expect(params.get("scope")).toBe("openid email");
  expect(params.get("access_type")).toBe("offline");
  expect(params.get("prompt")).toBe("consent");
  expect(params.get("code_challenge_method")).toBe("S256");
  expect(params.get("nonce")).toBe("oauth-nonce");
  expect(params.get("redirect_uri")).toBe("http://127.0.0.1:4242");

  const first = await exchangeCode(discovered, "code", "verifier", "http://127.0.0.1:4242", "oauth-nonce");
  expect(first.access).toMatch(/^header\./);
  expect(first.refresh).toBe("google-refresh");
  await expect(
    exchangeCode(discovered, "code", "verifier", "http://127.0.0.1:4242", "wrong-nonce"),
  ).rejects.toMatchObject({ kind: "state" });
  const renewed = await refreshTokens(discovered, "google-refresh");
  expect(renewed.access).toMatch(/^header\./);
  expect(renewed.refresh).toBe("google-refresh");
  expect(requested).not.toContain("https://accounts.google.com/.well-known/openid-configuration");
});

it("claim diagnostic reports names and identifiers only", () => {
  const b = (o: object) => btoa(JSON.stringify(o)).replace(/=+$/, "");
  const d = describeClaims(`h.${b({ iss: "i", sub: "u", azp: "a", exp: 2, iat: 1 })}.SECRET`);
  expect(d).toEqual({
    claims: ["iss", "sub", "azp", "exp", "iat"],
    iss: "i",
    aud: undefined,
    azp: "a",
    client_id: undefined,
    hasSub: true,
    exp: 2,
    iat: 1,
  });
  expect(JSON.stringify(d)).not.toContain("SECRET");
});

it("does not save a rotated credential when sign-out supersedes refresh", async () => {
  let resolveRefresh!: (response: Response) => void;
  const pending = new Promise<Response>((resolve) => {
    resolveRefresh = resolve;
  });
  let count = 0;
  idp(() =>
    ++count === 1
      ? Response.json({ access_token: "old-id", refresh_token: "stored", expires_in: 0 })
      : pending,
  );
  const n = fakeNative("stored");
  mount(n);
  await waitFor(() => expect(screen.getByTestId("s")).toHaveTextContent("signed-in"));
  const apiCall = request("/api/v1/me");
  await waitFor(() => expect(count).toBe(2));
  await userEvent.click(screen.getByText("out"));
  resolveRefresh(ok("rotated-after-logout"));
  await apiCall;
  await waitFor(() => expect(screen.getByTestId("s")).toHaveTextContent("signed-out"));
  expect(n.saved).not.toContain("rotated-after-logout");
  expect(n.store.v).toBeNull();
});
