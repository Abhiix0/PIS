import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { isTauri } from "@tauri-apps/api/core";
import { MemoryRouter } from "react-router-dom";
import App from "./App";
import "@fontsource-variable/inter";
import "@fontsource-variable/fraunces";
import "@fontsource-variable/caveat";
import "@fontsource/ibm-plex-mono/latin-400.css";
import "./styles/tokens.css";
import "./components";

// Dev-only: DEV is a build-time constant, so the mock module is dropped from production bundles.
const mock =
  import.meta.env.DEV && import.meta.env.MODE === "preview" && !isTauri() ? await import("./api/mock") : null;
mock?.installMock();

// MemoryRouter: the Tauri webview has no URL bar and deep links are not used yet.
createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <MemoryRouter>
      {mock && (
        <p role="status" className="preview-status">
          Development preview · Sample data
        </p>
      )}
      <App native={mock?.mockNative} />
    </MemoryRouter>
  </StrictMode>,
);
