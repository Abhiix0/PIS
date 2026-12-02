// OAuth 2.0 authorization code + PKCE, public client. Endpoints come from RFC 8414 metadata (Clerk serves
// /.well-known/oauth-authorization-server, not openid-configuration).
export class AuthError extends Error {
  constructor(
    public kind: "network" | "invalid_grant" | "cancelled" | "state" | "config" | "other",
    message: string,
  ) {
    super(message);
  }
}

export interface Tokens {
  access: string;
  expiresAt: number; // epoch ms
  refresh?: string;
}
export interface Meta {
  issuer: string;
  authorization_endpoint: string;
  token_endpoint: string;
  revocation_endpoint?: string;
}

export const config = () => ({
  issuer: (import.meta.env.VITE_AUTH_ISSUER ?? "").replace(/\/$/, ""),
  clientId: import.meta.env.VITE_AUTH_CLIENT_ID ?? "",
});

const b64url = (b: Uint8Array) =>
  btoa(String.fromCharCode(...b))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
const rand = () => b64url(crypto.getRandomValues(new Uint8Array(32)));

export async function makePkce() {
  const verifier = rand();
  const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier));
  return { verifier, challenge: b64url(new Uint8Array(hash)), state: rand() };
}

export async function discover(issuer: string): Promise<Meta> {
  if (!issuer || !config().clientId) throw new AuthError("config", "Sign-in is not configured.");
  let m: Meta;
  try {
    const res = await fetch(`${issuer}/.well-known/oauth-authorization-server`);
    if (!res.ok) throw new Error("status");
    m = await res.json();
  } catch {
    throw new AuthError("network", "Cannot reach the sign-in service.");
  }
  // RFC 8414 3.3: metadata must name the issuer it was fetched for, or it may be a substituted document.
  if (m.issuer !== issuer || !m.authorization_endpoint || !m.token_endpoint)
    throw new AuthError("config", "Sign-in service metadata is invalid.");
  return m;
}

export function buildAuthUrl(m: Meta, redirectUri: string, p: { challenge: string; state: string }) {
  const { clientId } = config();
  const q = new URLSearchParams({
    response_type: "code",
    client_id: clientId,
    redirect_uri: redirectUri,
    scope: "openid email offline_access",
    code_challenge: p.challenge,
    code_challenge_method: "S256",
    state: p.state,
  });
  return `${m.authorization_endpoint}?${q}`;
}

/** `query` is the raw query string of the loopback redirect. Returns the code or throws. */
export function parseCallback(query: string, state: string): string {
  const q = new URLSearchParams(query);
  if (q.get("state") !== state) throw new AuthError("state", "Sign-in response did not match this request.");
  if (q.get("error"))
    throw new AuthError(
      q.get("error") === "access_denied" ? "cancelled" : "other",
      "Sign-in was not completed.",
    );
  const code = q.get("code");
  if (!code) throw new AuthError("other", "Sign-in was not completed.");
  return code;
}

async function post(endpoint: string, form: Record<string, string>) {
  let res: Response;
  try {
    res = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ client_id: config().clientId, ...form }),
    });
  } catch {
    throw new AuthError("network", "Cannot reach the sign-in service.");
  }
  return res;
}

/** Maps a failed token response to an AuthError. Raw bodies never leave this function. */
export function classifyTokenError(status: number, error?: unknown): AuthError {
  if (error === "invalid_grant") return new AuthError("invalid_grant", "Your session has ended.");
  if (status === 429 || status >= 500)
    return new AuthError("network", "The sign-in service is unavailable. Try again shortly.");
  if (error === "invalid_client" || error === "unauthorized_client" || error === "invalid_request")
    return new AuthError("config", "Sign-in is misconfigured (the sign-in service rejected this app).");
  return new AuthError("other", "Sign-in service rejected the request.");
}

async function toTokens(res: Response, prevRefresh?: string): Promise<Tokens> {
  const j = await res.json().catch(() => null);
  if (!res.ok || !j?.access_token) {
    // Only an explicit invalid_grant means the session is really over; anything else may be transient.
    throw classifyTokenError(res.status, j?.error);
  }
  return {
    access: j.access_token,
    expiresAt: Date.now() + (j.expires_in ?? 300) * 1000,
    refresh: j.refresh_token ?? prevRefresh,
  };
}

export async function exchangeCode(m: Meta, code: string, verifier: string, redirectUri: string) {
  const tokens = await toTokens(
    await post(m.token_endpoint, {
      grant_type: "authorization_code",
      code,
      code_verifier: verifier,
      redirect_uri: redirectUri,
    }),
  );
  if (!tokens.refresh)
    throw new AuthError(
      "config",
      "The sign-in service did not issue a refresh token. Enable offline access for this desktop client.",
    );
  return tokens;
}
export async function refreshTokens(m: Meta, refresh: string) {
  return toTokens(
    await post(m.token_endpoint, { grant_type: "refresh_token", refresh_token: refresh }),
    refresh,
  );
}
export async function revoke(m: Meta, refresh: string) {
  if (m.revocation_endpoint)
    await post(m.revocation_endpoint, { token: refresh, token_type_hint: "refresh_token" }).catch(() => {});
}

/** Dev-only diagnostic: which claims did the IdP put in the access token? Decodes WITHOUT verifying; never returns the token. */
export function describeClaims(jwt: string) {
  const c = JSON.parse(atob((jwt.split(".")[1] ?? "").replace(/-/g, "+").replace(/_/g, "/")));
  const { iss, aud, azp, client_id, exp, iat } = c;
  return { claims: Object.keys(c), iss, aud, azp, client_id, hasSub: "sub" in c, exp, iat };
}
