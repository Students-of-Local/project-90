#!/usr/bin/env node
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import { createRequire } from "node:module";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT = path.resolve(__dirname, "..");
const WRITE_SCREENSHOTS = process.argv.includes("--write-screenshots");

const MIME_TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".css": "text/css; charset=utf-8",
};

function startStaticServer(serveDir) {
  const requestedUrls = [];
  const server = http.createServer((req, res) => {
    const reqUrl = req.url || "/";
    requestedUrls.push(reqUrl);
    const parsed = new URL(reqUrl, "http://127.0.0.1");
    const rel = parsed.pathname === "/" ? "index.html" : parsed.pathname.replace(/^\/+/, "");
    const target = path.resolve(serveDir, rel);
    if (!target.startsWith(path.resolve(serveDir))) {
      res.writeHead(403);
      res.end("Forbidden");
      return;
    }
    if (!fs.existsSync(target) || !fs.statSync(target).isFile()) {
      res.writeHead(404);
      res.end("Not found");
      return;
    }
    const ext = path.extname(target).toLowerCase();
    res.writeHead(200, {
      "Content-Type": MIME_TYPES[ext] || "application/octet-stream",
      "Cache-Control": "no-store",
    });
    fs.createReadStream(target).pipe(res);
  });

  return new Promise((resolve) => {
    server.listen(0, "127.0.0.1", () => {
      const { port } = server.address();
      resolve({
        server,
        url: `http://127.0.0.1:${port}/`,
        requestedUrls,
      });
    });
  });
}

async function launchChromium() {
  if (process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH) {
    return chromium.launch({
      executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
      headless: true,
    });
  }
  try {
    return await chromium.launch({ headless: true });
  } catch (err) {
    const candidates = [
      chromium.executablePath(),
      "/usr/bin/chromium",
      "/usr/bin/chromium-browser",
      "/usr/bin/google-chrome",
    ].filter(Boolean);
    for (const exe of candidates) {
      if (fs.existsSync(exe)) {
        return chromium.launch({ executablePath: exe, headless: true });
      }
    }
    throw err;
  }
}

function buildFixtures(tmpDir) {
  const serveDir = path.join(tmpDir, "serve");
  const v2Dir = path.join(tmpDir, "v2");
  const mutatedRepo = path.join(tmpDir, "mutated-repo");
  const v2Sha = "abcdef1234567890abcdef1234567890abcdef12";

  // 1. Build real v1 site from this repo via p90 build-site.
  execFileSync("python3", ["-m", "p90", "build-site", "--out-dir", serveDir], {
    cwd: ROOT,
    env: { ...process.env, PYTHONPATH: path.join(ROOT, "src") },
    stdio: "pipe",
  });

  // 2. Build mutated v2 site in a temp repo copy (1 failure added to conventional-commit).
  const pyScript = `
import json, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]) / "src"))
from p90.catalog import build_site

root = Path(sys.argv[1])
troot = Path(sys.argv[2])
v2_dir = Path(sys.argv[3])
v2_sha = sys.argv[4]

for sub in ("registry", "skills", "results", "site"):
    shutil.copytree(root / sub, troot / sub)

dist_path = troot / "results" / "conventional-commit" / "heldout_distilled.json"
dist = json.loads(dist_path.read_text(encoding="utf-8"))
dist["timestamp_utc"] = "2026-11-28T23:59:59Z"
dist["git_sha"] = v2_sha
dist["summary"]["passed"] = 29
dist["summary"]["failures"] = 1
dist["summary"]["pass_rate"] = 96.67
dist["summary"]["zero_failures"] = False
dist_path.write_text(json.dumps(dist, indent=2) + "\\n", encoding="utf-8")

build_site(troot, out_dir=v2_dir, git_sha=v2_sha)
`;
  execFileSync("python3", ["-c", pyScript, ROOT, mutatedRepo, v2Dir, v2Sha], {
    cwd: ROOT,
    stdio: "pipe",
  });

  const v1Status = JSON.parse(fs.readFileSync(path.join(serveDir, "status.json"), "utf-8"));
  const v2Status = JSON.parse(fs.readFileSync(path.join(v2Dir, "status.json"), "utf-8"));
  assert.notEqual(v1Status.build_id, v2Status.build_id, "Mutated rebuild must change build_id");

  return { serveDir, v2Dir, v1Status, v2Status, v2Sha };
}

async function main() {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "p90-live-e2e-"));
  const { serveDir, v2Dir, v1Status, v2Status, v2Sha } = buildFixtures(tmpDir);
  const { server, url, requestedUrls } = await startStaticServer(serveDir);
  const browser = await launchChromium();

  try {
    const context = await browser.newContext({
      viewport: { width: 1120, height: 860 },
      deviceScaleFactor: 2,
    });
    const page = await context.newPage();
    const consoleErrors = [];
    page.on("pageerror", (err) => consoleErrors.push(String(err)));

    await page.goto(url, { waitUntil: "networkidle" });
    await page.waitForSelector("#live-updated a", { timeout: 10000 });

    // Assert header logo is the new asset (<img>, stamped with build_id, no inline SVG).
    const logoInfo = await page.evaluate(() => {
      const img = document.querySelector("header .brand img");
      const svg = document.querySelector("header .brand svg");
      const rect = img ? img.getBoundingClientRect() : null;
      return {
        hasImg: Boolean(img),
        hasSvg: Boolean(svg),
        srcAttr: img ? img.getAttribute("src") : null,
        altAttr: img ? img.getAttribute("alt") : null,
        complete: img ? img.complete : false,
        naturalWidth: img ? img.naturalWidth : 0,
        width: rect ? rect.width : 0,
        height: rect ? rect.height : 0,
      };
    });
    assert.equal(logoInfo.hasImg, true, "Header must render <img> for new logo");
    assert.equal(logoInfo.hasSvg, false, "Header must not retain old inline <svg>");
    assert.equal(logoInfo.srcAttr, `./logo.svg?v=${v1Status.build_id}`);
    assert.equal(logoInfo.altAttr, "");
    assert.equal(logoInfo.complete, true);
    assert.ok(logoInfo.naturalWidth > 0, "Header logo image must load");
    assert.equal(Math.round(logoInfo.width), 32);
    assert.equal(Math.round(logoInfo.height), 32);

    // Assert favicon & apple-touch-icon links carry the build_id stamp.
    const iconHrefs = await page.evaluate(() => ({
      svg: document.querySelector('link[rel="icon"][type="image/svg+xml"]')?.getAttribute("href"),
      png32: document.querySelector('link[rel="icon"][sizes="32x32"]')?.getAttribute("href"),
      apple: document.querySelector('link[rel="apple-touch-icon"]')?.getAttribute("href"),
    }));
    assert.equal(iconHrefs.svg, `./favicon.svg?v=${v1Status.build_id}`);
    assert.equal(iconHrefs.png32, `./favicon-32.png?v=${v1Status.build_id}`);
    assert.equal(iconHrefs.apple, `./apple-touch-icon.png?v=${v1Status.build_id}`);

    // Assert theme toggle uses switch-to sun/moon SVG icons with accessible labels and no text.
    const readThemeToggle = () =>
      page.evaluate(() => {
        const btn = document.getElementById("theme-toggle");
        const sun = btn?.querySelector(".theme-icon-sun");
        const moon = btn?.querySelector(".theme-icon-moon");
        const btnRect = btn ? btn.getBoundingClientRect() : null;
        const sunRect = sun ? sun.getBoundingClientRect() : null;
        const moonRect = moon ? moon.getBoundingClientRect() : null;
        const sunDisplay = sun ? getComputedStyle(sun).display : null;
        const moonDisplay = moon ? getComputedStyle(moon).display : null;
        return {
          text: btn?.textContent?.trim() ?? null,
          ariaLabel: btn?.getAttribute("aria-label") ?? null,
          title: btn?.getAttribute("title") ?? null,
          ariaPressed: btn?.getAttribute("aria-pressed") ?? null,
          dataTheme: document.documentElement.getAttribute("data-theme"),
          storedTheme: localStorage.getItem("p90-theme"),
          width: btnRect ? btnRect.width : 0,
          height: btnRect ? btnRect.height : 0,
          sunHiddenAttr: sun ? sun.hasAttribute("hidden") : null,
          moonHiddenAttr: moon ? moon.hasAttribute("hidden") : null,
          sunVisible: Boolean(
            sun && !sun.hasAttribute("hidden") && sunDisplay !== "none" && sunRect && sunRect.width > 0 && sunRect.height > 0,
          ),
          moonVisible: Boolean(
            moon && !moon.hasAttribute("hidden") && moonDisplay !== "none" && moonRect && moonRect.width > 0 && moonRect.height > 0,
          ),
        };
      });

    const toggleLight = await readThemeToggle();
    assert.equal(toggleLight.text, "", "Theme toggle must not render visible text");
    assert.ok(toggleLight.width >= 44, "Theme toggle width must stay at least 44px");
    assert.ok(toggleLight.height >= 44, "Theme toggle height must stay at least 44px");
    assert.equal(toggleLight.ariaPressed, "false");
    assert.equal(toggleLight.ariaLabel, "Switch to dark mode");
    assert.equal(toggleLight.title, "Switch to dark mode");
    assert.equal(toggleLight.moonHiddenAttr, false);
    assert.equal(toggleLight.sunHiddenAttr, true);
    assert.equal(toggleLight.moonVisible, true, "Light mode must show moon icon (switch-to dark)");
    assert.equal(toggleLight.sunVisible, false, "Light mode must hide sun icon");

    await page.click("#theme-toggle");
    const toggleDark = await readThemeToggle();
    assert.equal(toggleDark.text, "");
    assert.equal(toggleDark.dataTheme, "dark");
    assert.equal(toggleDark.storedTheme, "dark");
    assert.equal(toggleDark.ariaPressed, "true");
    assert.equal(toggleDark.ariaLabel, "Switch to light mode");
    assert.equal(toggleDark.title, "Switch to light mode");
    assert.equal(toggleDark.sunHiddenAttr, false);
    assert.equal(toggleDark.moonHiddenAttr, true);
    assert.equal(toggleDark.sunVisible, true, "Dark mode must show sun icon (switch-to light)");
    assert.equal(toggleDark.moonVisible, false, "Dark mode must hide moon icon");

    await page.focus("#theme-toggle");
    await page.keyboard.press("Enter");
    const toggleBackLight = await readThemeToggle();
    assert.equal(toggleBackLight.dataTheme, "light");
    assert.equal(toggleBackLight.storedTheme, "light");
    assert.equal(toggleBackLight.ariaPressed, "false");
    assert.equal(toggleBackLight.ariaLabel, "Switch to dark mode");
    assert.equal(toggleBackLight.title, "Switch to dark mode");
    assert.equal(toggleBackLight.moonHiddenAttr, false);
    assert.equal(toggleBackLight.sunHiddenAttr, true);
    assert.equal(toggleBackLight.moonVisible, true);
    assert.equal(toggleBackLight.sunVisible, false);

    await page.evaluate(() => {
      localStorage.removeItem("p90-theme");
      document.documentElement.removeAttribute("data-theme");
      document.getElementById("theme-toggle")?.blur();
    });

    // Assert initial headline, hypothesis, live indicator, and Updated SHA link.
    const v1Dom = await page.evaluate(() => {
      const liveBadge = document.getElementById("live-indicator");
      const liveDot = document.querySelector("#live-indicator .live-dot");
      const updated = document.getElementById("live-updated");
      const shaLink = updated?.querySelector("a");
      return {
        hypothesisLabel: document.querySelector(".hypothesis-label")?.textContent?.trim(),
        hypothesis: document.querySelector(".hypothesis")?.textContent?.trim(),
        primary: document.getElementById("st-primary")?.textContent?.trim(),
        secondary: document.getElementById("st-secondary")?.textContent?.trim(),
        trials: document.getElementById("st-trials")?.textContent?.trim(),
        registry: document.getElementById("st-registry")?.textContent?.trim(),
        liveVisible: Boolean(liveBadge && liveBadge.getBoundingClientRect().width > 0),
        dotVisible: Boolean(liveDot && liveDot.getBoundingClientRect().width >= 6),
        updatedText: updated?.textContent?.trim(),
        shaHref: shaLink?.getAttribute("href"),
        shaText: shaLink?.textContent?.trim(),
      };
    });
    const v1S = v1Status.stats;
    assert.ok(v1S.certified_skills >= 2, "Expected >=2 certified skills at baseline");
    assert.ok(v1S.total_tasks >= 1000, "Expected >=1,000 total tasks");
    assert.equal(v1Dom.hypothesisLabel, "Hypothesis");
    assert.equal(
      v1Dom.hypothesis,
      "It is hypothesized that 90% of repetitive tasks can be done by small models like LFM3 1.7B.",
    );
    assert.equal(
      v1Dom.primary,
      `P90 Certified: ${v1S.tasks_fulfilled.toLocaleString("en-US")} ${v1S.tasks_fulfilled === 1 ? "task" : "tasks"}`,
    );
    assert.equal(
      v1Dom.secondary,
      `${v1S.certified_skills.toLocaleString("en-US")} ${v1S.certified_skills === 1 ? "skill" : "skills"} · LFM3-1.7B · ${v1S.total_blind_failures} failures on sealed held-out`,
    );
    assert.equal(
      v1Dom.trials,
      `${v1S.total_blind_trials.toLocaleString("en-US")} blind trials · ${v1S.total_blind_failures} failures`,
    );
    assert.equal(
      v1Dom.registry,
      `Task registry: ${v1S.total_tasks.toLocaleString("en-US")} candidates, ${v1S.tasks_planned.toLocaleString("en-US")} awaiting tests`,
    );
    assert.equal(v1Dom.liveVisible, true);
    assert.equal(v1Dom.dotVisible, true);
    assert.match(v1Dom.updatedText, /^Updated .+ · [0-9a-f]{7}$/);
    assert.equal(
      v1Dom.shaHref,
      `https://github.com/Students-of-Local/project-90/commit/${v1Status.git_sha}`,
    );
    assert.equal(v1Dom.shaText, v1Status.git_sha.slice(0, 7));

    assert.ok(
      requestedUrls.some((u) => u.startsWith("/status.json?t=")),
      "Initial load must fetch ./status.json?t=<minute-bucket>",
    );
    assert.ok(
      requestedUrls.some((u) => u === `/catalog.json?v=${v1Status.build_id}`),
      "Initial load must fetch ./catalog.json?v=<build_id>",
    );

    // Optionally capture the two reviewer screenshots from the real repo build.
    if (WRITE_SCREENSHOTS) {
      const shotsDir = path.join(ROOT, "tests", "screenshots");
      fs.mkdirSync(shotsDir, { recursive: true });

      const headerBox = await page.locator("header").boundingBox();
      assert.ok(headerBox, "header bounding box must exist");
      await page.screenshot({
        path: path.join(shotsDir, "header-logo.png"),
        clip: {
          x: Math.max(0, headerBox.x - 16),
          y: Math.max(0, headerBox.y - 12),
          width: Math.min(1120 - Math.max(0, headerBox.x - 16), headerBox.width + 32),
          height: headerBox.height + 24,
        },
      });

      const meterBox = await page.locator(".meter-block").boundingBox();
      assert.ok(meterBox, ".meter-block bounding box must exist");
      await page.screenshot({
        path: path.join(shotsDir, "live-indicator.png"),
        clip: {
          x: Math.max(0, meterBox.x - 16),
          y: Math.max(0, meterBox.y - 12),
          width: Math.min(1120 - Math.max(0, meterBox.x - 16), meterBox.width + 32),
          height: meterBox.height + 24,
        },
      });
    }

    // Record exact layout coordinates before live update to prove zero layout jump.
    const boxesBefore = await page.evaluate(() => {
      const rect = (sel) => {
        const r = document.querySelector(sel).getBoundingClientRect();
        return { x: r.x, y: r.y, width: r.width, height: r.height };
      };
      return {
        primary: rect("#st-primary"),
        secondary: rect("#st-secondary"),
        track: rect(".meter-track"),
        liveRow: rect(".meter-live-row"),
        registry: rect("#st-registry"),
        gate: rect(".gate-note"),
      };
    });

    // Inject hidden guarded PR #1 KPI placeholders to prove composability without affecting layout.
    await page.evaluate(() => {
      const box = document.createElement("div");
      box.style.cssText = "position:fixed;top:-9999px;left:-9999px;visibility:hidden;";
      box.innerHTML =
        '<span id="kpi-fulfilled"></span>' +
        '<span id="kpi-skills"></span>' +
        '<span id="kpi-trials"></span>' +
        '<span id="kpi-failures"></span>';
      document.body.appendChild(box);
    });

    // Swap in rebuilt v2 status.json and catalog.json and trigger refresh hook.
    fs.copyFileSync(path.join(v2Dir, "status.json"), path.join(serveDir, "status.json"));
    fs.copyFileSync(path.join(v2Dir, "catalog.json"), path.join(serveDir, "catalog.json"));

    const reqIndexBeforeSwap = requestedUrls.length;
    const refreshResult = await page.evaluate(() => window.__p90RefreshStatus());
    assert.equal(refreshResult.updated, true, "Refresh must detect changed build_id");
    assert.equal(refreshResult.buildId, v2Status.build_id);

    const reqsAfterSwap = requestedUrls.slice(reqIndexBeforeSwap);
    assert.ok(
      reqsAfterSwap.some((u) => u.startsWith("/status.json?t=")),
      "Refresh must poll ./status.json?t=<minute-bucket>",
    );
    assert.ok(
      reqsAfterSwap.some((u) => u === `/catalog.json?v=${v2Status.build_id}`),
      "Refresh must refetch ./catalog.json?v=<new-build-id> when build_id changes",
    );

    const v2Dom = await page.evaluate(() => {
      const shaLink = document.querySelector("#live-updated a");
      return {
        primary: document.getElementById("st-primary")?.textContent?.trim(),
        secondary: document.getElementById("st-secondary")?.textContent?.trim(),
        trials: document.getElementById("st-trials")?.textContent?.trim(),
        registry: document.getElementById("st-registry")?.textContent?.trim(),
        shaHref: shaLink?.getAttribute("href"),
        shaText: shaLink?.textContent?.trim(),
        kpiFulfilled: document.getElementById("kpi-fulfilled")?.textContent?.trim(),
        kpiSkills: document.getElementById("kpi-skills")?.textContent?.trim(),
        kpiTrials: document.getElementById("kpi-trials")?.textContent?.trim(),
        kpiFailures: document.getElementById("kpi-failures")?.textContent?.trim(),
      };
    });
    const v2S = v2Status.stats;
    assert.equal(v2S.certified_skills, v1S.certified_skills - 1);
    assert.equal(v2S.tasks_fulfilled, v1S.tasks_fulfilled - 1);
    assert.equal(v2S.tasks_planned, v1S.tasks_planned + 1);
    assert.equal(v2S.total_blind_trials, v1S.total_blind_trials - 30);
    assert.equal(
      v2Dom.primary,
      `P90 Certified: ${v2S.tasks_fulfilled.toLocaleString("en-US")} ${v2S.tasks_fulfilled === 1 ? "task" : "tasks"}`,
    );
    assert.equal(
      v2Dom.secondary,
      `${v2S.certified_skills.toLocaleString("en-US")} ${v2S.certified_skills === 1 ? "skill" : "skills"} · LFM3-1.7B · ${v2S.total_blind_failures} failures on sealed held-out`,
    );
    assert.equal(
      v2Dom.trials,
      `${v2S.total_blind_trials.toLocaleString("en-US")} blind trials · ${v2S.total_blind_failures} failures`,
    );
    assert.equal(
      v2Dom.registry,
      `Task registry: ${v2S.total_tasks.toLocaleString("en-US")} candidates, ${v2S.tasks_planned.toLocaleString("en-US")} awaiting tests`,
    );
    assert.equal(
      v2Dom.shaHref,
      `https://github.com/Students-of-Local/project-90/commit/${v2Sha}`,
    );
    assert.equal(v2Dom.shaText, v2Sha.slice(0, 7));
    assert.equal(
      v2Dom.kpiFulfilled,
      `${v2S.tasks_fulfilled.toLocaleString("en-US")} / ${v2S.total_tasks.toLocaleString("en-US")}`,
    );
    assert.equal(
      v2Dom.kpiSkills,
      `${v2S.certified_skills.toLocaleString("en-US")} ${v2S.certified_skills === 1 ? "skill" : "skills"}`,
    );
    assert.equal(
      v2Dom.kpiTrials,
      `${v2S.total_blind_trials.toLocaleString("en-US")} / ${v2S.total_blind_trials.toLocaleString("en-US")}`,
    );
    assert.equal(v2Dom.kpiFailures, String(v2S.total_blind_failures));

    // Verify zero layout jump on live update.
    const boxesAfter = await page.evaluate(() => {
      const rect = (sel) => {
        const r = document.querySelector(sel).getBoundingClientRect();
        return { x: r.x, y: r.y, width: r.width, height: r.height };
      };
      return {
        primary: rect("#st-primary"),
        secondary: rect("#st-secondary"),
        track: rect(".meter-track"),
        liveRow: rect(".meter-live-row"),
        registry: rect("#st-registry"),
        gate: rect(".gate-note"),
      };
    });
    assert.ok(Math.abs(boxesAfter.primary.y - boxesBefore.primary.y) <= 1, "Primary Y jumped");
    assert.ok(Math.abs(boxesAfter.primary.x - boxesBefore.primary.x) <= 1, "Primary X jumped");
    assert.ok(Math.abs(boxesAfter.secondary.y - boxesBefore.secondary.y) <= 1, "Secondary Y jumped");
    assert.ok(Math.abs(boxesAfter.track.y - boxesBefore.track.y) <= 1, "Meter track Y jumped");
    assert.ok(Math.abs(boxesAfter.liveRow.y - boxesBefore.liveRow.y) <= 1, "Live row Y jumped");
    assert.ok(Math.abs(boxesAfter.registry.y - boxesBefore.registry.y) <= 1, "Registry Y jumped");
    assert.ok(Math.abs(boxesAfter.gate.y - boxesBefore.gate.y) <= 1, "Gate note Y jumped");

    // Trigger an idle poll (unchanged build_id): status.json polled, catalog.json NOT refetched.
    const reqIndexIdle = requestedUrls.length;
    const idleResult = await page.evaluate(() => window.__p90RefreshStatus());
    assert.equal(idleResult.updated, false);
    const reqsIdle = requestedUrls.slice(reqIndexIdle);
    assert.ok(reqsIdle.some((u) => u.startsWith("/status.json?t=")));
    assert.equal(
      reqsIdle.some((u) => u.startsWith("/catalog.json")),
      false,
      "Unchanged build_id must NOT refetch catalog.json",
    );

    assert.deepEqual(consoleErrors, [], `Unexpected page errors: ${consoleErrors.join("; ")}`);
    console.log(
      `PASS: Playwright live-status & logo E2E verified (v1=${v1Status.build_id} -> v2=${v2Status.build_id}, zero layout shift).`,
    );
  } finally {
    await browser.close();
    server.close();
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
