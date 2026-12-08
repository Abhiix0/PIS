import { invoke, isTauri } from "@tauri-apps/api/core";

// OAuth 2.0 authorization code + PKCE, public client. Google uses the standard
// OpenID discovery path; other configured issuers use RFC 8414 OAuth metadata.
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
const GOOGLE_ISSUER = "https://accounts.google.com";
const isGoogle = (issuer = config().issuer) => issuer === GOOGLE_ISSUER;

const b64url = (b: Uint8Array) =>
  btoa(String.fromCharCode(...b))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
const rand = () => b64url(crypto.getRandomValues(new Uint8Array(32)));

export async function makePkce() {
  const verifier = rand();
  const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier));
  return { verifier, challenge: b64url(new Uint8Array(hash)), state: rand(), nonce: rand() };
}

export async function discover(issuer: string): Promise<Meta> {
  if (
    !issuer ||
    !config().clientId ||
    (isTauri() && (!isGoogle(issuer) || !config().clientId.endsWith(".apps.googleusercontent.com")))
  )
    throw new AuthError(
      "config",
      "Google sign-in is not configured. Set VITE_AUTH_CLIENT_ID to a Google Desktop app client ID.",
    );
  if (isGoogle(issuer))
    return {
      issuer: GOOGLE_ISSUER,
      authorization_endpoint: "https://accounts.google.com/o/oauth2/v2/auth",
      token_endpoint: "https://oauth2.googleapis.com/token",
      revocation_endpoint: "https://oauth2.googleapis.com/revoke",
    };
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

export function buildAuthUrl(
  m: Meta,
  redirectUri: string,
  p: { challenge: string; state: string; nonce?: string },
) {
  const { clientId } = config();
  const google = isGoogle(m.issuer);
  const q = new URLSearchParams({
    response_type: "code",
    client_id: clientId,
    redirect_uri: redirectUri,
    scope: google ? "openid email" : "openid email offline_access",
    code_challenge: p.challenge,
    code_challenge_method: "S256",
    state: p.state,
  });
  if (p.nonce) q.set("nonce", p.nonce);
  if (google) {
    q.set("access_type", "offline");
    q.set("prompt", "consent");
  }
  return `${m.authorization_endpoint}?${q}`;
}

/** `query` is the raw query string of the loopback redirect. Returns the code or throws. */
export function parseCallback(query: string, state: string): string {
  const q = new URLSearchParams(query);
  if (q.getAll("state").length !== 1 || q.get("state") !== state)
    throw new AuthError("state", "Sign-in response did not match this request.");
  if (q.get("error") === "redirect_uri_mismatch" || q.get("error") === "invalid_request")
    throw new AuthError(
      "config",
      "Google rejected the callback. Use a Google OAuth client with application type Desktop app and the matching client ID.",
    );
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
    const values = { client_id: config().clientId, ...form };
    if (isTauri() && isGoogle()) {
      const operation =
        endpoint === "https://oauth2.googleapis.com/token"
          ? "token"
          : endpoint === "https://oauth2.googleapis.com/revoke"
            ? "revoke"
            : null;
      if (!operation) throw new Error("unsupported identity endpoint");
      const response = await invoke<{ status: number; body: string }>("google_oidc_post", {
        operation,
        form: values,
      });
      res = new Response(response.status === 204 ? null : response.body, { status: response.status });
    } else {
      res = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams(values),
      });
    }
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
    return new AuthError(
      "config",
      "Google rejected this OAuth client. Check that VITE_AUTH_CLIENT_ID is from a Google Desktop app client; do not use a Web application client.",
    );
  return new AuthError("other", "Sign-in service rejected the request.");
}

function hasExpectedNonce(token: string, expected: string): boolean {
  try {
    const payload = token.split(".")[1];
    if (!payload) return false;
    const base64 = payload.replace(/-/g, "+").replace(/_/g, "/");
    const claims = JSON.parse(atob(base64.padEnd(Math.ceil(base64.length / 4) * 4, "=")));
    return claims.nonce === expected;
  } catch {
    return false;
  }
}

async function toTokens(res: Response, prevRefresh?: string, expectedNonce?: string): Promise<Tokens> {
  const j = await res.json().catch(() => null);
  const identityToken = isGoogle() ? j?.id_token : j?.access_token;
  if (
    res.ok &&
    isGoogle() &&
    expectedNonce &&
    (!identityToken || !hasExpectedNonce(identityToken, expectedNonce))
  )
    throw new AuthError("state", "Sign-in response did not match this request.");
  if (!res.ok || !j?.access_token || !identityToken) {
    // Only an explicit invalid_grant means the session is really over; anything else may be transient.
    throw classifyTokenError(res.status, j?.error);
  }
  return {
    // Google access tokens are opaque OAuth grants. The API authenticates the
    // signed OIDC ID token whose audience is this desktop client's ID.
    access: identityToken,
    expiresAt: Date.now() + (j.expires_in ?? 300) * 1000,
    refresh: j.refresh_token ?? prevRefresh,
  };
}

export async function exchangeCode(
  m: Meta,
  code: string,
  verifier: string,
  redirectUri: string,
  expectedNonce?: string,
) {
  const tokens = await toTokens(
    await post(m.token_endpoint, {
      grant_type: "authorization_code",
      code,
      code_verifier: verifier,
      redirect_uri: redirectUri,
    }),
    undefined,
    expectedNonce,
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
