import { ApiError } from "./client";

export const friendly = (e: unknown) =>
  e instanceof ApiError
    ? e.kind === "network" || e.kind === "timeout"
      ? "Cannot reach the server. Check your connection and try again."
      : e.status === 403
        ? "You don't have permission to do that. Contact support if this is unexpected."
        : e.status === 429
          ? "Too many requests. Wait a moment and try again."
          : `${e.message}${e.requestId ? ` (ref ${e.requestId})` : ""}`
    : "Something went wrong.";
