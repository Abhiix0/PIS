# NexGauge 2 identity

The desktop is a public OIDC client. It uses Authorization Code with PKCE
(S256), a system browser and a loopback callback. Access tokens stay in memory;
the rotating refresh token is stored by the Tauri shell in the operating
system credential store. The client never contains an IdP client secret.

The API verifies RS256 signatures with the configured JWKS URL and requires
`iss`, `aud`, `exp`, `iat` and `sub`. Issuer and audience must exactly match
`AUTH_ISSUER` and `AUTH_AUDIENCE`. Users are keyed by the verified issuer and
subject; email is optional and is never used to merge accounts. Protected
routes fail closed, and logout advances the user's `sessions_valid_after`
revocation timestamp.

Configure the desktop's public `VITE_AUTH_ISSUER` and
`VITE_AUTH_CLIENT_ID`, plus the API's `AUTH_ISSUER`, `AUTH_AUDIENCE` and
`AUTH_JWKS_URL`. The configured provider must issue an access token whose
audience equals `AUTH_AUDIENCE`. A real provider sign-in and API request are
still required to verify the provider's token contract and loopback redirect
registration; mocked tests do not establish that contract.
