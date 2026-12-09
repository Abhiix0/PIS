import { useEffect, useState, type ReactNode } from "react";
import { friendly } from "../api/friendly";
import { Button } from "../components";

type Result<T> = { status: "loading" } | { status: "ready"; data: T } | { status: "error"; message: string };

export function useResource<T>(load: () => Promise<T>) {
  const [result, setResult] = useState<Result<T>>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let live = true;
    load().then(
      (data) => live && setResult({ status: "ready", data }),
      (e) => live && setResult({ status: "error", message: friendly(e) }),
    );
    return () => {
      live = false;
    };
  }, [load, attempt]);
  return {
    result,
    retry: () => {
      setResult({ status: "loading" });
      setAttempt((x) => x + 1);
    },
  };
}

export function Resource<T>({
  source,
  label,
  children,
}: {
  source: ReturnType<typeof useResource<T>>;
  label: string;
  children: (data: T) => ReactNode;
}) {
  const { result, retry } = source;
  if (result.status === "loading")
    return (
      <p role="status" className="muted">
        Loading {label}…
      </p>
    );
  if (result.status === "error")
    return (
      <div className="row">
        <p role="alert" className="muted">
          {label} unavailable. {result.message}
        </p>
        <Button variant="ghost" aria-label={`Retry ${label}`} onClick={retry}>
          Retry
        </Button>
      </div>
    );
  return children(result.data);
}
