// Isolated review of all six primary pages and onboarding. Run npm run dev:preview first.
// DESIGN_REVIEW_DIR selects the ignored screenshot directory. Each scenario starts in a fresh browser context.
import { chromium } from "playwright";
import { mkdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const base = process.env.DESIGN_REVIEW_URL ?? "http://127.0.0.1:1420/";
const out = process.env.DESIGN_REVIEW_DIR ?? join(tmpdir(), "nexgauge-f04-review");
mkdirSync(out, { recursive: true });
const errors = [];
const overflows = [];
const browser = await chromium.launch();
const pages = [
  ["overview", "/overview", "Overview"],
  ["activity", "/activity", "Your coding rhythm."],
  ["projects", "/projects", "Your build log."],
  ["insights", "/insights", "What the evidence says."],
  ["profile", "/profile", "Your developer profile."],
  ["settings", "/settings", "System configuration"],
];
const viewports = [
  { name: "1440x900", width: 1440, height: 900 },
  { name: "1280x720", width: 1280, height: 720 },
  { name: "1920x1080", width: 1920, height: 1080 },
  { name: "1366x768", width: 1366, height: 768 },
  { name: "800x560", width: 800, height: 560 },
];

async function inspectLayout(page, label) {
  const issues = await page.evaluate(() => {
    const problems = [];
    if (document.documentElement.scrollWidth > innerWidth) problems.push("document overflow");
    for (const el of document.querySelectorAll(
      "main .card, main article, main section, .page-head, .primary-nav, .project-toolbar, .profile-context, .terrain-plate",
    )) {
      if (el.checkVisibility() && el.clientWidth && el.scrollWidth > el.clientWidth + 2)
        problems.push(el.className + " overflows by " + (el.scrollWidth - el.clientWidth));
    }
    // Detect intersecting actionable siblings while allowing intentionally nested controls.
    for (const row of document.querySelectorAll(".row,.primary-nav,.project-toolbar,.shell-actions")) {
      const boxes = [...row.children]
        .filter((el) => el.checkVisibility() && el.getBoundingClientRect().height > 0)
        .map((el) => el.getBoundingClientRect());
      for (let i = 0; i < boxes.length; i++)
        for (let j = i + 1; j < boxes.length; j++) {
          const a = boxes[i],
            b = boxes[j];
          if (
            Math.min(a.right, b.right) - Math.max(a.left, b.left) > 2 &&
            Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 2
          )
            problems.push("intersecting children in " + row.className);
        }
    }
    return problems;
  });
  overflows.push(...issues.map((issue) => label + ": " + issue));
}
async function capture(name, url, heading, viewport, state = "populated") {
  const page = await browser.newPage({ viewport });
  page.on(
    "console",
    (message) => message.type() === "error" && errors.push(`${name}/${viewport.name}: ${message.text()}`),
  );
  page.on("pageerror", (error) => errors.push(`${name}/${viewport.name}: ${error.message}`));
  const target = new URL(url);
  await page.goto(new URL(`${target.search}${target.hash}`, base).href, { waitUntil: "domcontentloaded" });
  await page.getByText("Development preview · Sample data").waitFor();
  const path = new URL(url).pathname;
  const pageName = pages.find(([, route]) => route === path)?.[0];
  if (pageName && pageName !== "overview") {
    await page.getByRole("heading", { name: "Overview" }).waitFor({ timeout: 10_000 });
    const label = pageName[0].toUpperCase() + pageName.slice(1);
    await page.getByRole("navigation", { name: "Primary" }).getByRole("link", { name: label }).click();
  }
  await page.getByRole("heading", { name: heading }).waitFor({ timeout: 10_000 });
  await page.evaluate(() => document.fonts.ready.then(() => undefined));
  await inspectLayout(page, name + "/" + state + "/" + viewport.name);
  await page.screenshot({ path: join(out, `${name}-${state}-${viewport.name}.png`) });
  if (viewport.name === "1440x900" && ["activity", "projects", "insights"].includes(name)) {
    await page.screenshot({ path: join(out, name + "-full.png"), fullPage: true });
  }
  return page;
}

for (const viewport of viewports) {
  for (const [name, route, heading] of pages) {
    const page = await capture(name, new URL(route, base).href, heading, viewport);
    await page.close();
  }
}
for (const viewport of viewports) {
  await (await capture("onboarding", `${base}?mock=onboarding`, "Set up your profile", viewport)).close();
}
const primary = viewports[0];
await (await capture("sign-in", `${base}#signed-out`, "Bring your development into focus.", primary)).close();
const projectPage = await capture(
  "projects-detail",
  new URL("/projects", base).href,
  "Your build log.",
  primary,
);
await projectPage.getByRole("button", { name: "Open dossier" }).first().click();
await projectPage.getByRole("heading", { name: /Public repository checks/ }).waitFor();
await projectPage.screenshot({ path: join(out, "project-dossier-1440x900.png") });
await projectPage.close();

for (const [name, label, heading] of [
  ["assessments", "Assessments", "Assessments"],
  ["development-plan", "Development Plan", "Development plan"],
  ["history", "History", "History"],
]) {
  const page = await capture(name, new URL("/insights", base).href, "What the evidence says.", primary);
  await page
    .getByRole("navigation", { name: "Insights sections" })
    .getByRole("link", { name: label, exact: true })
    .click();
  await page.getByRole("heading", { name: heading, exact: true }).waitFor();
  await page.screenshot({ path: join(out, `${name}-1440x900.png`) });
  await page.close();
}
await capture("overview", `${base}?mock=empty`, "Overview", viewports[0], "empty");
await capture("account-error", `${base}?mock=error`, "Could not load your account", viewports[0], "failure");
const privacyPage = await capture(
  "settings-privacy",
  new URL("/settings", base).href,
  "System configuration",
  viewports[0],
);
await privacyPage.getByText("Privacy & data", { exact: true }).click();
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
await interaction.keyboard.press("Tab");
if (!(await interaction.getByText("Skip to content").evaluate((link) => document.activeElement === link))) {
  throw new Error("Skip link must be the first keyboard stop.");
}
await interaction.keyboard.press("Enter");
if (!(await interaction.locator("#main-content").evaluate((main) => document.activeElement === main))) {
  throw new Error("Skip link must focus the main content landmark.");
}
await interaction.getByRole("heading", { name: "Overview" }).waitFor();
await interaction
  .getByRole("navigation", { name: "Primary" })
  .getByRole("link", { name: "Projects" })
  .click();
await interaction.getByRole("heading", { name: "Your build log." }).waitFor();
await interaction.getByLabel("Find a project").fill("no-match-test");
await interaction.getByText("No projects match this search or filter.").waitFor();
await interaction.getByLabel("Find a project").fill("inventory");
await interaction.getByLabel("Evidence status").selectOption("unverified");
await interaction.getByRole("heading", { name: "Inventory API" }).waitFor();
await interaction
  .getByRole("navigation", { name: "Primary" })
  .getByRole("link", { name: "Insights" })
  .click();
await interaction.getByRole("heading", { name: "What the evidence says." }).waitFor();
await interaction.getByRole("link", { name: "Development Plan" }).click();
await interaction.getByRole("heading", { name: "Development plan" }).waitFor();
await interaction.close();
const openRoute = async (page, label) =>
  page.getByRole("navigation", { name: "Primary" }).getByRole("link", { name: label, exact: true }).click();
const ensure = (ok, message) => {
  if (!ok) throw Error(message);
};

for (const state of ["pending", "partial", "long", "empty"]) {
  const page = await browser.newPage({
    viewport: state === "long" ? viewports[4] : primary,
    reducedMotion: "reduce",
  });
  await page.goto(base + "?mock=" + state);
  await page.getByRole("heading", { name: "Overview", exact: true }).waitFor();
  if (state === "pending") {
    await page.getByText("Loading projects…").waitFor();
    ensure(
      !(await page.getByText("No active actions", { exact: true }).count()),
      "Pending recommendations misreported as empty",
    );
    ensure(
      !(await page.locator(".terrain-label").filter({ hasText: "Projects" }).count()),
      "Pending project count displayed",
    );
  }
  if (state === "partial") {
    await page.getByRole("button", { name: "Retry recommendations" }).waitFor();
    await page.getByRole("heading", { name: "4 submitted projects" }).waitFor();
  }
  if (state === "long") {
    const text = await page.locator(".observatory-copy").boundingBox();
    const plot = await page.locator(".terrain-plate").boundingBox();
    ensure(text.y + text.height <= plot.y + 1, "Long name overlaps terrain callouts");
  }
  await inspectLayout(page, "overview-" + state);
  await page.screenshot({ path: join(out, "overview-" + state + ".png") });
  if (state === "long") {
    await openRoute(page, "Projects");
    await page.getByRole("button", { name: "Open dossier" }).first().click();
    await page.getByRole("heading", { name: /Public repository checks/ }).waitFor();
    await inspectLayout(page, "long dossier");
    await page.screenshot({ path: join(out, "long-dossier-800x560.png"), fullPage: true });
  }
  await openRoute(page, "Profile");
  await page.getByRole("heading", { name: "Your developer profile." }).waitFor();
  if (state === "pending") {
    await page.getByText("Loading declarations…").waitFor();
    ensure(
      !(await page.getByText("No skills declared yet.").count()),
      "Pending declarations displayed as empty",
    );
  }
  if (state === "partial") {
    await page.getByRole("button", { name: "Retry skill catalogue" }).click();
    await page.getByText("skill catalogue unavailable.", { exact: false }).waitFor();
    await page.getByText("ada-codes", { exact: true }).waitFor();
  }
  await inspectLayout(page, "profile-" + state);
  await page.screenshot({ path: join(out, "profile-" + state + ".png") });
  await page.close();
}

const flow = await browser.newPage({ viewport: primary });
await flow.goto(base);
await flow.getByRole("heading", { name: "Overview" }).waitFor();
const action = flow.getByRole("link", { name: "Review insights and actions" });
ensure(
  (await action.boundingBox()).y + (await action.boundingBox()).height <= primary.height,
  "Next action below initial viewport",
);
await action.click();
await flow.getByRole("button", { name: "Start", exact: true }).click();
await flow.getByText("Status: started").waitFor();
await openRoute(flow, "Projects");
const add = flow.getByRole("button", { name: "Add project evidence" });
await add.click();
await flow.getByLabel("Project title").fill("Disposable notebook");
await flow.getByLabel("Description", { exact: true }).fill("Collection audit");
await flow.getByLabel("Your contributions").fill("Prepared a test record.");
await flow.getByRole("button", { name: "Save project" }).click();
let record = flow
  .locator("article")
  .filter({ has: flow.getByRole("heading", { name: "Disposable notebook" }) });
await record.getByRole("button", { name: "Open dossier" }).click();
await flow.getByText("Project actions", { exact: true }).click();
await flow.getByRole("button", { name: "Edit project" }).click();
await flow.getByLabel("Project title").fill("Revised notebook");
await flow.getByRole("button", { name: "Update project" }).click();
record = flow.locator("article").filter({ has: flow.getByRole("heading", { name: "Revised notebook" }) });
await record.getByRole("button", { name: "Open dossier" }).click();
await flow.getByText("Project actions", { exact: true }).click();
await flow.getByRole("button", { name: "Remove project" }).click();
await flow.getByRole("button", { name: "Confirm removal" }).click();
await add.waitFor();
ensure(
  (await flow.getByRole("button", { name: "Open dossier" }).count()) === 4,
  "Disposable project deletion did not restore collection",
);
await openRoute(flow, "Profile");
await flow.getByRole("link", { name: "Edit skills" }).click();
await flow.getByLabel("SQL self-assessment").selectOption("advanced");
await flow.getByRole("button", { name: "Save skill declarations" }).click();
await flow.getByText("Declarations saved.").waitFor();
await flow.getByRole("link", { name: "Return to profile" }).click();
await flow
  .locator(".skill-tags li")
  .filter({ hasText: "SQL" })
  .getByText("advanced", { exact: true })
  .waitFor();
await flow.getByRole("button", { name: "Edit profile" }).click();
await flow.getByLabel("Name", { exact: true }).fill("Casey Rowan");
await flow.getByRole("button", { name: "Save profile" }).click();
await flow.getByRole("heading", { name: "Casey Rowan" }).waitFor();
await openRoute(flow, "Activity");
await flow.getByLabel("Sync status").selectOption("partial");
ensure((await flow.locator(".timeline-entry").count()) === 1, "Partial sync filter");
await flow.getByText("Integration configuration", { exact: true }).click();
await flow.getByRole("button", { name: "Disconnect", exact: true }).waitFor();
await flow.getByRole("button", { name: "Sync now" }).click();
await flow.getByText(/Sync finished:/).waitFor();
await openRoute(flow, "Insights");
await flow.getByRole("link", { name: "History", exact: true }).click();
await flow.getByRole("button", { name: "Compare latest with previous" }).click();
await flow.getByText("Snapshots are comparable.").waitFor();
await openRoute(flow, "Settings");
await flow.locator(".workspace-tools summary").focus();
await flow.keyboard.press("Enter");
await flow.keyboard.press("Escape");
ensure(
  !(await flow.locator(".workspace-tools").evaluate((el) => el.open)),
  "Tools disclosure remains open after Escape",
);
await flow.close();

const scaled = await browser.newPage({
  viewport: { width: 1093, height: 614 },
  deviceScaleFactor: 1.25,
  reducedMotion: "reduce",
});
await scaled.goto(base);
await scaled.getByRole("heading", { name: "Overview" }).waitFor();
await scaled.addStyleTag({ content: "body {font-size: 125%} h1,h2,.nav-link,.btn {font-size-adjust:0.62}" });
for (const label of ["Overview", "Projects", "Insights", "Profile", "Settings"]) {
  await openRoute(scaled, label);
  await scaled.locator("main h1").waitFor();
  await inspectLayout(scaled, "scaled " + label);
}
await scaled.screenshot({ path: join(out, "settings-scale125.png") });
await scaled.close();
await browser.close();
console.log(`Review captures: ${out}`);
console.log(`Horizontal overflow: ${overflows.length ? overflows.join(", ") : "none"}`);
console.log(`Browser errors: ${errors.length ? errors.join("\n") : "none"}`);
console.log(
  "Navigation, search, keyboard, project CRUD, declaration/profile saves, action progress, partial/loading states and scaled layout checks passed",
);
if (overflows.length || errors.length) process.exit(1);
