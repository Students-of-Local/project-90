#!/usr/bin/env node
// Round trips for every control on /p90/ that has a state: each one goes A, then B, then back to A, and must land
// where it started. A first-state check misses a control that never comes back (the sponsor tier kept $1,000 after
// Logo, then Name). Each control runs in a fresh browser context so a saved theme or amount can't leak between them.
//
// test_site_browser.mjs runs this against the fixture hub in CI. After a deploy, run it against the live page:
//   NODE_PATH="$(npm root -g)" node tests/roundtrips.mjs https://dbaney.com/p90/
// It prints one line per control with every value it saw, and exits 1 when any control fails.
// It never submits the sponsor form, so the live run starts no checkout.
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);

async function fresh(browser, url) {
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await page.goto(url);
  await booted(page);
  return { ctx, page, errors };
}

// The page script reveals the sponsor form at boot (the HTML has it hidden), so this waits for the script to have run.
// A page whose script never runs times out here and its sponsor rows report the form as hidden.
const booted = (page) => page.waitForFunction(() => !document.getElementById("sponsor-form").hidden, null, { timeout: 10000 }).catch(() => {});

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const show = (v) => (typeof v === "string" ? v : JSON.stringify(v));

async function theme(browser, url) {
  const { ctx, page, errors } = await fresh(browser, url);
  const look = () => page.evaluate(() => (document.documentElement.getAttribute("data-theme") || "dark") + " " + getComputedStyle(document.body).backgroundColor);
  const seen = [await look()];
  await page.click("#theme-toggle"); seen.push(await look());
  await page.click("#theme-toggle"); seen.push(await look());
  await page.reload(); await booted(page);
  seen.push(await look());
  // The other direction: light must survive a reload too.
  await page.click("#theme-toggle"); await page.reload(); await booted(page);
  const lightAfterReload = await look();
  await ctx.close();
  const ok = seen[1] !== seen[0] && seen[2] === seen[0] && seen[3] === seen[0] && lightAfterReload === seen[1] && !errors.length;
  return [{ control: "theme", steps: "start, click, click, reload; then click, reload", seen: [...seen, lightAfterReload], ok, errors }];
}

async function sponsor(browser, url) {
  const { ctx, page, errors } = await fresh(browser, url);
  const amount = () => page.inputValue("#sp-amount");
  const tier = (t) => page.click(`#sp-tier button[data-tier="${t}"]`);
  if (await page.$eval("#sponsor-form", (f) => f.hidden)) {
    await ctx.close();
    return [{ control: "sponsor tier", steps: "form", seen: ["hidden"], ok: false, errors }];
  }
  await page.fill("#sp-amount", "40");
  const nameFirst = [await amount()];
  await tier("logo"); nameFirst.push(await amount());
  await tier("listing"); nameFirst.push(await amount());
  await tier("logo"); await page.fill("#sp-amount", "2500");
  const logoFirst = [await amount()];
  await tier("listing"); logoFirst.push(await amount());
  await tier("logo"); logoFirst.push(await amount());
  await ctx.close();
  // A Name amount already at or over $1,000 carries over to Logo unchanged.
  const second = await fresh(browser, url);
  await second.page.fill("#sp-amount", "2500");
  const carry = [await second.page.inputValue("#sp-amount")];
  await second.page.click('#sp-tier button[data-tier="logo"]'); carry.push(await second.page.inputValue("#sp-amount"));
  await second.page.click('#sp-tier button[data-tier="listing"]'); carry.push(await second.page.inputValue("#sp-amount"));
  await second.ctx.close();
  return [
    { control: "sponsor tier (Name $2500, Logo, Name)", steps: "Name $2500, Logo, Name", seen: carry, ok: same(carry, ["2500", "2500", "2500"]) && !second.errors.length, errors: second.errors },
    { control: "sponsor tier (Name, Logo, Name)", steps: "Name $40, Logo, Name", seen: nameFirst, ok: same(nameFirst, ["40", "1000", "40"]) && !errors.length, errors },
    { control: "sponsor tier (Logo, Name, Logo)", steps: "Logo $2500, Name, Logo", seen: logoFirst, ok: same(logoFirst, ["2500", "40", "2500"]) && !errors.length, errors },
  ];
}

async function desk(browser, url) {
  const { ctx, page, errors } = await fresh(browser, url);
  // The desk filters show only when the hub lists units. Give the feed a few seconds, then report what is there.
  const shown = await page.waitForFunction(() => !document.getElementById("filters").hidden, null, { timeout: 8000 }).then(() => true, () => false);
  if (!shown) {
    await ctx.close();
    return ["desk difficulty", "desk group", "desk show all"].map((control) => ({ control, steps: "none", seen: ["hidden: no open units"], ok: true, skipped: true, errors }));
  }
  const view = () => page.evaluate(() => ({
    level: (document.querySelector("#f-level button[aria-pressed=true]") || {}).textContent || "",
    group: document.getElementById("f-group").value,
    count: document.getElementById("desk-count").textContent,
    units: [...document.querySelectorAll("#units button[data-unit]")].map((b) => b.getAttribute("data-unit")).join(","),
  }));
  const rows = [];
  // A control the page hides (one difficulty level, one group, eight units or fewer) gets a SKIP row, never silence.
  const skip = (control, why) => rows.push({ control, steps: "none", seen: [why], ok: true, skipped: true, errors });
  const levels = await page.$$eval("#f-level button", (bs) => bs.map((b) => b.getAttribute("data-level")));
  if (await page.$eval("#f-level-field", (f) => f.hidden) || levels.length < 2) skip("desk difficulty", "hidden: one level");
  else {
    const start = await view();
    const startLevel = await page.$eval("#f-level button[aria-pressed=true]", (b) => b.getAttribute("data-level"));
    await page.click(`#f-level button[data-level="${levels.find((l) => l !== startLevel)}"]`);
    const mid = await view();
    await page.click(`#f-level button[data-level="${startLevel}"]`);
    const end = await view();
    rows.push({ control: "desk difficulty", steps: "start, other level, start level", seen: [start, mid, end], ok: same(start, end) && !same(start, mid), errors });
  }
  const groups = await page.$$eval("#f-group option", (os) => os.map((o) => o.value));
  if (groups.length < 2) skip("desk group", "one group");
  else {
    const start = await view();
    await page.selectOption("#f-group", groups.find((g) => g !== start.group));
    const mid = await view();
    await page.selectOption("#f-group", start.group);
    const end = await view();
    rows.push({ control: "desk group", steps: "start, other group, start group", seen: [start, mid, end], ok: same(start, end) && !same(start, mid), errors });
  }
  if (await page.$eval("#more", (b) => b.hidden)) skip("desk show all", "hidden: eight units or fewer");
  else {
    const start = await view();
    await page.click("#more"); const mid = await view();
    await page.click("#more"); const end = await view();
    rows.push({ control: "desk show all", steps: "start, Show all, Show fewer", seen: [start, mid, end], ok: same(start, end) && !same(start, mid), errors });
  }
  await ctx.close();
  return rows;
}

export async function roundTrips(browser, url) {
  return [...await theme(browser, url), ...await sponsor(browser, url), ...await desk(browser, url)];
}

export function report(rows) {
  return rows.map((r) => `${r.skipped ? "SKIP" : r.ok ? "PASS" : "FAIL"} ${r.control}: ${r.steps} -> ${r.seen.map(show).join(" -> ")}`
    + (r.errors.length ? ` (page errors: ${r.errors.join("; ")})` : "")).join("\n");
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const url = process.argv[2];
  if (!url) { console.error("usage: node tests/roundtrips.mjs <page url>"); process.exit(2); }
  const { chromium } = require("playwright");
  const exe = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
  const browser = await chromium.launch(exe ? { executablePath: exe, headless: true } : { headless: true });
  try {
    const rows = await roundTrips(browser, url);
    console.log(report(rows));
    process.exit(rows.every((r) => r.ok) ? 0 : 1);
  } finally { await browser.close(); }
}
