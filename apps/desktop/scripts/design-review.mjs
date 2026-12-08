// Isolated review of all six primary pages and onboarding. Run npm run dev:preview first.
// The mock is development-only; captures and profile fixtures remain in the OS temp directory.
import { chromium } from "playwright";
import { mkdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const base = process.env.DESIGN_REVIEW_URL ?? "http://127.0.0.1:1420/";
const out = process.env.DESIGN_REVIEW_DIR ?? join(tmpdir(), "nexgauge-phase06b-review");
mkdirSync(out, { recursive: true });
const errors = [];
const overflows = [];
const browser = await chromium.launch();
const pages = [
  ["overview", "/overview", "Overview"],
  ["activity", "/activity", "Activity notebook"],
  ["projects", "/projects", "Project dossiers"],
  ["insights", "/insights", "What the evidence says."],
  ["profile", "/profile", "Profile"],
  ["settings", "/settings", "System configuration"],
];
const viewports = [
  { name: "1440x900", width: 1440, height: 900 },
  { name: "1280x720", width: 1280, height: 720 },
  { name: "1920x1080", width: 1920, height: 1080 },
];

async function capture(name, url, heading, viewport, state = "populated") {
  const page = await browser.newPage({ viewport });
  page.on(
    "console",
    (message) => message.type() === "error" && errors.push(`${name}/${viewport.name}: ${message.text()}`),
  );
  page.on("pageerror", (error) => errors.push(`${name}/${viewport.name}: ${error.message}`));
  await page.goto(url);
  await page.getByText("Development preview · Sample data").waitFor();
  const path = new URL(url).pathname;
  const pageName = pages.find(([, route]) => route === path)?.[0];
  if (pageName && pageName !== "overview") {
    await page.getByRole("heading", { name: "Overview" }).waitFor({ timeout: 10_000 });
    const label = pageName[0].toUpperCase() + pageName.slice(1);
    await page.getByRole("navigation", { name: "Primary" }).getByRole("link", { name: label }).click();
  }
  await page.getByRole("heading", { name: heading }).waitFor({ timeout: 10_000 });
  await page.waitForTimeout(180);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  if (overflow) overflows.push(`${name}/${state}/${viewport.name}`);
  await page.screenshot({ path: join(out, `${name}-${state}-${viewport.name}.png`) });
  return page;
}

for (const viewport of viewports) {
  for (const [name, route, heading] of pages) {
    const page = await capture(name, new URL(route, base).href, heading, viewport);
    await page.close();
  }
}
for (const viewport of [viewports[0], { name: "800x560", width: 800, height: 560 }]) {
  await (await capture("onboarding", `${base}?mock=onboarding`, "Set up your profile", viewport)).close();
}
await capture("overview", `${base}?mock=empty`, "Overview", viewports[0], "empty");
await capture("account-error", `${base}?mock=error`, "Could not load your account", viewports[0], "failure");
const privacyPage = await capture(
  "settings-privacy",
  new URL("/settings", base).href,
  "System configuration",
  viewports[0],
);
await privacyPage.getByRole("heading", { name: "Privacy and your data" }).scrollIntoViewIfNeeded();
await privacyPage.getByRole("heading", { name: "Optional research preference" }).waitFor();
const deleteButton = privacyPage.getByRole("button", { name: "Delete my account" });
const deleteConfirmation = privacyPage.getByLabel("Type DELETE to permanently remove your NexGauge data");
if (!(await deleteButton.isDisabled())) throw new Error("Account deletion must start disabled.");
await deleteConfirmation.fill("delete");
if (!(await deleteButton.isDisabled()))
  throw new Error("Account deletion must require exact uppercase confirmation.");
await deleteConfirmation.fill("DELETE");
if (await deleteButton.isDisabled())
  throw new Error("Valid typed confirmation must enable account deletion.");
await privacyPage.screenshot({ path: join(out, "settings-privacy-state-1440x900.png") });
await privacyPage.close();

// Critical navigation and screen actions must remain reachable without a dead primary control.
const interaction = await browser.newPage({ viewport: viewports[0] });
await interaction.goto(base);
await interaction.getByRole("heading", { name: "Overview" }).waitFor();
await interaction
  .getByRole("navigation", { name: "Primary" })
  .getByRole("link", { name: "Projects" })
  .click();
await interaction.getByRole("heading", { name: "Project dossiers" }).waitFor();
await interaction.getByLabel("Find a project").fill("inventory");
await interaction.getByRole("heading", { name: "Inventory API" }).waitFor();
await interaction
  .getByRole("navigation", { name: "Primary" })
  .getByRole("link", { name: "Insights" })
  .click();
await interaction.getByRole("heading", { name: "What the evidence says." }).waitFor();
await interaction.getByRole("link", { name: "Development Plan" }).click();
await interaction.getByRole("heading", { name: "Development plan" }).waitFor();
await interaction.close();
await browser.close();
console.log(`Review captures: ${out}`);
console.log(`Horizontal overflow: ${overflows.length ? overflows.join(", ") : "none"}`);
console.log(`Browser errors: ${errors.length ? errors.join("\n") : "none"}`);
console.log("Critical route and project search interactions: passed");
if (overflows.length || errors.length) process.exit(1);
