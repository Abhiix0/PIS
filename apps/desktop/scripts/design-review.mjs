// Isolated shell/onboarding captures for Phase 06A. Run the Vite server with
// VITE_MOCK_API=1 and VITE_AUTH_ISSUER=http://mock.idp; output stays in TEMP.
import { chromium } from "playwright";
import { mkdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const base = process.env.DESIGN_REVIEW_URL ?? "http://localhost:1420/";
const out = process.env.DESIGN_REVIEW_DIR ?? join(tmpdir(), "nexgauge-phase06a-review");
mkdirSync(out, { recursive: true });
const errors = [];
const overflows = [];
const browser = await chromium.launch();
const viewports = [
  { name: "1280x720", width: 1280, height: 720 },
  { name: "1440x900", width: 1440, height: 900 },
  { name: "1920x1080", width: 1920, height: 1080 },
  { name: "800x560", width: 800, height: 560 },
];

for (const viewport of viewports) {
  for (const screen of ["shell", "onboarding"]) {
    const page = await browser.newPage({ viewport });
    page.on(
      "console",
      (message) => message.type() === "error" && errors.push(`${screen}/${viewport.name}: ${message.text()}`),
    );
    page.on("pageerror", (error) => errors.push(`${screen}/${viewport.name}: ${error.message}`));
    await page.goto(`${base}${screen === "onboarding" ? "?mock=onboarding" : ""}`);
    const heading = screen === "onboarding" ? "Set up your profile" : "Overview";
    await page.getByRole("heading", { name: heading }).waitFor({ timeout: 10_000 });
    await page.waitForTimeout(250);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
    if (overflow) overflows.push(`${screen}/${viewport.name}`);
    await page.screenshot({ path: join(out, `${screen}-${viewport.name}.png`) });
    await page.close();
  }
}

await browser.close();
console.log(`Review captures: ${out}`);
console.log(`Horizontal overflow: ${overflows.length ? overflows.join(", ") : "none"}`);
console.log(`Browser errors: ${errors.length ? errors.join("\n") : "none"}`);
if (overflows.length || errors.length) process.exit(1);
