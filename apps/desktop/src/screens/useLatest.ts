import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../api/client";
import { getLatestSnapshot, type Snapshot } from "../api/v1";
import { friendly } from "../api/friendly";

export type Latest =
  { s: "loading" } | { s: "error"; message: string } | { s: "empty" } | { s: "ready"; a: Snapshot };

// One fetch per mount (and per reload); a response from a superseded load is ignored.
export function useLatest(): [Latest, () => void] {
  const [state, setState] = useState<Latest>({ s: "loading" });
  const [n, setN] = useState(0);
  useEffect(() => {
    let live = true;
    getLatestSnapshot()
      .then((snapshot): Latest => ({ s: "ready", a: snapshot }))
      .catch((e): Latest =>
        e instanceof ApiError && e.status === 404 ? { s: "empty" } : { s: "error", message: friendly(e) },
      )
      .then((r) => {
        if (live) setState(r);
      });
    return () => {
      live = false;
    };
  }, [n]);
  const reload = useCallback(() => {
    setState({ s: "loading" });
    setN((x) => x + 1);
  }, []);
  return [state, reload];
}
