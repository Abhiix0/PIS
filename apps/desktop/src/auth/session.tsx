import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { ApiError, setAuthHooks } from "../api/client";
import { isTauri } from "@tauri-apps/api/core";
import { logoutServer } from "../api/v1";
import {
  AuthError,
  buildAuthUrl,
  config,
  describeClaims,
  discover,
  exchangeCode,
  makePkce,
  parseCallback,
  refreshTokens,
  revoke,
  type Meta,
  type Tokens,
} from "./oidc";
import { native as realNative, type Native } from "./native";

export type SessionState = "loading" | "signed-out" | "signing-in" | "signed-in";
interface Ctx {
  state: SessionState;
  canSignIn: boolean;
  preview: boolean;
  notice: string | null; // why we are signed out (expired, cancelled, error); null otherwise
  signIn(): Promise<void>;
  signOut(): Promise<void>;
  cancel(): void; // abandons a pending sign-in
}
const SessionCtx = createContext<Ctx | null>(null);
export const useSession = () => useContext(SessionCtx)!;

const EXPIRED = "Your session expired. Please sign in again.";
const msg = (e: unknown) =>
  e instanceof AuthError || e instanceof ApiError
    ? e.message
    : "Desktop sign-in could not start. Restart NexGauge and retry; if this continues, check the local sign-in listener.";

export function SessionProvider({ children, native = realNative }: { children: ReactNode; native?: Native }) {
  const [state, setState] = useState<SessionState>(() =>
    native === realNative && !isTauri() ? "signed-out" : "loading",
  );
  const [notice, setNotice] = useState<string | null>(null);
  const tokens = useRef<Tokens | null>(null); // access token: memory only
  const meta = useRef<Meta | null>(null);
  const inflight = useRef<Promise<boolean> | null>(null);
  const signingOut = useRef(false);
  const pendingSave = useRef<Promise<void> | null>(null);
  const attempt = useRef(0); // lets a newer sign-in/out supersede a pending one (cancellation)

  const getMeta = async () => (meta.current ??= await discover(config().issuer));

  const lost = useCallback(
    async (why: string | null) => {
      tokens.current = null;
      await native.clearRefresh().catch(() => {});
      setNotice(why);
      setState("signed-out");
    },
    [native],
  );

  // Single-flight so concurrent 401s share one refresh (refresh tokens may rotate).
  const refresh = useCallback(() => {
    if (signingOut.current) return Promise.resolve(false);
    const generation = attempt.current;
    inflight.current ??= (async () => {
      try {
        const rt = tokens.current?.refresh ?? (await native.loadRefresh());
        if (!rt) return false;
        const t = await refreshTokens(await getMeta(), rt);
        if (generation !== attempt.current) return false;
        if (t.refresh && t.refresh !== rt) await native.saveRefresh(t.refresh);
        if (generation !== attempt.current) return false;
        tokens.current = t;
        return true;
      } catch (e) {
        // Only a definitive invalid_grant ends the session; everything else keeps the stored token.
        if (e instanceof AuthError && e.kind === "invalid_grant") return false;
        throw new ApiError(
          "network",
          e instanceof AuthError && e.kind === "config"
            ? e.message
            : "Cannot reach the sign-in service. Check your connection and retry.",
        );
      } finally {
        inflight.current = null;
      }
    })();
    return inflight.current;
  }, [native]);

  const getToken = useCallback(async () => {
    const t = tokens.current;
    if (t && t.expiresAt - 30_000 > Date.now()) return t.access;
    if (!(await refresh())) return null;
    return tokens.current?.access ?? null;
  }, [refresh]);

  useEffect(() => {
    setAuthHooks({
      getToken,
      refresh,
      onSessionLost: () => void lost(EXPIRED),
    });
    return () => setAuthHooks(null);
  }, [getToken, refresh, lost]);

  // Restore on launch: a stored refresh token yields a session; an explicit rejection means expired.
  useEffect(() => {
    let live = true;
    if (native === realNative && !isTauri()) return;
    const generation = attempt.current;
    (async () => {
      const has = await native.loadRefresh().catch(() => null);
      if (!has) return live && setState("signed-out");
      try {
        const ok = await refresh();
        if (!live || generation !== attempt.current) return;
        if (ok) setState("signed-in");
        else await lost(EXPIRED);
      } catch (e) {
        // IdP unreachable or rejecting config: keep the stored token, let the user retry.
        if (live && generation === attempt.current) {
          setNotice(e instanceof ApiError ? e.message : "Cannot reach the sign-in service.");
          setState("signed-out");
        }
      }
    })();
    return () => {
      live = false;
    };
  }, [native, refresh, lost]);

  const signIn = useCallback(async () => {
    if (native === realNative && !isTauri()) {
      setNotice(
        "Google sign-in is available in the NexGauge desktop app. Use the development mock preview for browser review.",
      );
      setState("signed-out");
      return;
    }
    if (signingOut.current) return;
    const me = ++attempt.current;
    setNotice(null);
    setState("signing-in");
    try {
      const m = await getMeta();
      const pkce = await makePkce();
      const port = await native.listen(pkce.state);
      if (me !== attempt.current) return;
      // Google Desktop OAuth clients accept a dynamic loopback port at the root path.
      const redirect = `http://127.0.0.1:${port}`;
      await native.openBrowser(buildAuthUrl(m, redirect, pkce));
      const code = parseCallback(await native.waitCallback(), pkce.state);
      if (me !== attempt.current) return;
      const t = await exchangeCode(m, code, pkce.verifier, redirect, pkce.nonce);
      if (me !== attempt.current) return;
      if (t.refresh) {
        await pendingSave.current?.catch(() => {});
        if (me !== attempt.current) return;
        const save = native.saveRefresh(t.refresh);
        pendingSave.current = save;
        try {
          await save;
        } finally {
          pendingSave.current = null;
        }
      }
      if (me !== attempt.current) return;
      tokens.current = t;
      if (import.meta.env.DEV) {
        try {
          console.info("[auth-diagnostic] identity token claims", describeClaims(t.access));
        } catch {
          console.info("[auth-diagnostic] identity token claims are unavailable");
        }
      }
      setState("signed-in");
    } catch (e) {
      if (me !== attempt.current) return;
      setNotice(e instanceof AuthError && e.kind === "cancelled" ? "Sign-in cancelled." : msg(e));
      setState("signed-out");
    }
  }, [native]);

  const signOut = useCallback(async () => {
    if (signingOut.current) return;
    signingOut.current = true;
    attempt.current++;
    const t = tokens.current;
    // Best effort and in order: revoke server-side sessions while we still hold a token, then local state.
    try {
      await inflight.current?.catch(() => {});
      await pendingSave.current?.catch(() => {});
      const stored = await native.loadRefresh().catch(() => null);
      await logoutServer(t?.access ?? "").catch(() => {});
      if (meta.current && (stored || t?.refresh)) await revoke(meta.current, (stored || t?.refresh)!);
      tokens.current = null;
      setState("signed-out");
      setNotice(null);
      await native.clearRefresh().catch(() => {
        setNotice("Could not clear the saved session. Check Windows Credential Manager before restarting.");
      });
    } finally {
      signingOut.current = false;
    }
  }, [native]);

  const cancel = useCallback(() => {
    attempt.current++;
    setNotice("Sign-in cancelled.");
    setState("signed-out");
  }, []);

  const value = useMemo(
    () => ({
      state,
      notice,
      signIn,
      signOut,
      cancel,
      canSignIn: native !== realNative || isTauri(),
      preview: native !== realNative,
    }),
    [state, notice, signIn, signOut, cancel, native],
  );
  return <SessionCtx.Provider value={value}>{children}</SessionCtx.Provider>;
}
