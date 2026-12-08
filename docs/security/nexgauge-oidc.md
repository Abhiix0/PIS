# NexGauge 2 identity

The selected provider is Google OpenID Connect directly, as specified in
`docs/PRODUCT_SPEC.md`. The desktop is a public OAuth client: it uses Authorization
Code with PKCE (S256), a system browser and a random-port `127.0.0.1` loopback
callback. Google access tokens are not API credentials; NexGauge sends the
signed ID token as its bearer token. The ID token stays in memory and the
refresh token is stored by the Tauri shell in the operating-system credential
store. Token exchange, renewal and revocation are sent by the Rust desktop
shell to fixed Google endpoints, avoiding WebView CORS and preventing a
renderer-supplied endpoint from redirecting native network requests. No client
secret is used or bundled.

The API verifies RS256 signatures with the configured JWKS URL and requires
`iss`, `aud`, `exp`, `iat` and `sub`. The canonical issuer is
`https://accounts.google.com`; the API also accepts Google's documented
`accounts.google.com` issuer alias and stores both under the canonical issuer.
The ID-token audience must equal `AUTH_AUDIENCE`, which is the Desktop OAuth
client ID. Users are keyed by issuer and subject; email is optional and is
never used to merge accounts. Protected routes fail closed, and logout
advances the user's `sessions_valid_after` revocation timestamp.

Create a Google OAuth client with application type **Desktop app**. Request
only `openid email`; the app sets `access_type=offline` to receive a refresh
token. Use the public client ID in `VITE_AUTH_CLIENT_ID` and set
`AUTH_AUDIENCE` to that exact same ID. Google Desktop clients support dynamic
loopback ports, so no fixed port or client secret is needed.

Owner dashboard steps: in Google Cloud Console, select or create a project;
complete Google Auth Platform branding and audience setup; choose **External**
for general Google accounts, keep the app in **Testing** for this smoke test,
and add the sign-in account under **Audience ? Test users** for the smoke test. Under **Clients**, create
an OAuth client of type **Desktop app**. No API enablement, billing account,
client secret, JavaScript origin, or fixed redirect URI is required for this
OIDC-only flow. Keep scopes limited to `openid email`.

In `apps/desktop/.env.local`, set `VITE_AUTH_ISSUER=https://accounts.google.com`,
`VITE_AUTH_CLIENT_ID=<Desktop OAuth client ID>`, and
`VITE_API_BASE_URL=http://localhost:8000`. For Compose, set in `deploy/.env.local`: `AUTH_ISSUER=https://accounts.google.com`,
`AUTH_AUDIENCE=<same Desktop OAuth client ID>`, and
`AUTH_JWKS_URL=https://www.googleapis.com/oauth2/v3/certs`. For direct backend
development, put those three `AUTH_*` values in `backend/.env` and use the
database URL from `backend/.env.example`.

Google is a no-cost identity provider for this use; do not enable paid APIs or
add billing. Dashboard setup and a real desktop login are still owner actions.
Mocked tests do not establish that the actual OAuth client, loopback exchange,
refresh token and JWT claims work together.

Google?s seven-day refresh-token limit for External apps in Testing has an
exception when the request only uses basic identity scopes. NexGauge requests
`openid email`, which falls within that exception. Revocation, account changes,
and administrator policies can still end a session. NexGauge requests consent
during interactive sign-in to obtain a refresh token. Restoring a session uses
the stored token and does not reopen the browser.

After configuration, use the live mode commands in the
[development guide](../DEVELOPMENT.md). Sign in, complete onboarding, restart
to verify restoration, then log out and try a separate account. Do not paste
OAuth credentials or tokens into chat.

- [Google Desktop OAuth](https://developers.google.com/identity/protocols/oauth2/native-app)
- [Google OpenID Connect](https://developers.google.com/identity/openid-connect/openid-connect)
- [Google refresh-token expiration](https://developers.google.com/identity/protocols/oauth2#expiration)
