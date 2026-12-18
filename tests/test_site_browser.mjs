#!/usr/bin/env node
// Browser test for the live page (site/index.html at /p90/): serves site/ under /p90/ with a fixture hub (live, desk,
// WebSocket) and drives the page. Also checks the page with JavaScript off and the retired /p90/next/ redirect.
// Fixtures come from the hub's own buildPublicState (see tests/fixtures/site_next/README.md).
// --write-screenshots [dir] saves full-page shots outside the repo (default: $TMPDIR/p90-site-shots).
// --serve <fixture> keeps the preview server up.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import http from "node:http";
import { createRequire } from "node:module";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { report, roundTrips } from "./roundtrips.mjs";

const require = createRequire(import.meta.url);
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const SITE = path.join(ROOT, "site");
const MIME = { ".html": "text/html; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png", ".json": "application/json" };

// Fixtures carry fixed timestamps. Shift every *_utc value so the fixture's updated_utc reads as now,
// which keeps agent activity windows and "Just in" times as they were when the fixture was made.
function fresh(feed) {
  const delta = Date.now() - Date.parse(feed.updated_utc);
  const walk = (v, key) => {
    if (Array.isArray(v)) return v.map((x) => walk(x));
    if (v && typeof v === "object") return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, walk(x, k)]));
    if (typeof v === "string" && /_utc$/.test(key || "") && Number.isFinite(Date.parse(v))) return new Date(Date.parse(v) + delta).toISOString();
    return v;
  };
  return walk(feed);
}
// What p90 build-site baked into the page under test.
const BAKED = JSON.parse(fs.readFileSync(path.join(SITE, "index.html"), "utf8").match(/<script type="application\/json" id="p90-build">(.*?)<\/script>/s)[1]);
const FIX = (name) => fresh(JSON.parse(fs.readFileSync(path.join(ROOT, "tests/fixtures/site_next", `${name}.json`), "utf8")));
const feedOf = (f) => Object.fromEntries(Object.entries(f).filter(([k]) => !k.startsWith("_")));

// A fixture hub: GET /p90/api/live serves hub.feed; /p90/api/desk serves its _desk, or 404 like today's hub;
// /p90/api/ws speaks the hub's {type:"state"} frames. POST /p90/api/sponsor/checkout answers with hub.checkout
// (503 "Sponsorships open soon" by default, as the worker does with no Stripe key) and records each body.
// GET /p90/api/sponsors serves hub.wall as the full wall, or 404 (today's hub) while hub.wall is null.
function startHub() {
  const hub = { feed: FIX("empty"), deskUp: false, deskGate: null, extraUnits: [], sockets: new Set(), wsEnabled: true, hits: [],
    checkout: { status: 503, body: { error: "Sponsorships open soon" } }, checkouts: [], wall: null };
  const server = http.createServer((req, res) => {
    const url = new URL(req.url, "http://x");
    hub.hits.push(url.pathname);
    const json = (body, status = 200) => { res.writeHead(status, { "Content-Type": MIME[".json"], "Cache-Control": "no-store" }); res.end(JSON.stringify(body)); };
    if (url.pathname === "/p90/api/live") return json(feedOf(hub.feed));
    if (url.pathname === "/p90/api/sponsor/checkout" && req.method === "POST") {
      const chunks = [];
      req.on("data", (c) => { chunks.push(c); });
      // The form posts multipart: fields as strings, a file as "file:<name>:<bytes>".
      return req.on("end", async () => {
        const buf = Buffer.concat(chunks), type = req.headers["content-type"] || "";
        let body;
        if (/^multipart\/form-data/.test(type)) {
          body = {};
          for (const [k, v] of await new Response(buf, { headers: { "content-type": type } }).formData()) body[k] = typeof v === "string" ? v : `file:${v.name}:${v.size}`;
        } else body = JSON.parse(buf.toString());
        hub.checkouts.push(body); json(hub.checkout.body, hub.checkout.status);
      });
    }
    if (url.pathname === "/p90/api/sponsors") return hub.wall ? json({ ok: true, sponsors: hub.wall }) : json({ error: "Not found" }, 404);
    // While hub.deskGate holds a promise, /desk answers only once it resolves (a desk that renders late).
    if (url.pathname === "/p90/api/desk") return Promise.resolve(hub.deskGate).then(() => (hub.deskUp ? json({ ok: true, units: [...(hub.feed._desk || []), ...hub.extraUnits] }) : json({ error: "Not found" }, 404)));
    let rel = url.pathname.replace(/^\/p90\//, "");
    if (rel === "" || rel.endsWith("/")) rel += "index.html";
    const file = path.resolve(SITE, rel);
    if (!url.pathname.startsWith("/p90/") || !file.startsWith(SITE) || !fs.existsSync(file) || !fs.statSync(file).isFile()) {
      res.writeHead(404); return res.end("Not found");
    }
    res.writeHead(200, { "Content-Type": MIME[path.extname(file)] || "application/octet-stream" });
    fs.createReadStream(file).pipe(res);
  });
  server.on("upgrade", (req, socket) => {
    if (!hub.wsEnabled || new URL(req.url, "http://x").pathname !== "/p90/api/ws") return socket.destroy();
    const accept = crypto.createHash("sha1").update(req.headers["sec-websocket-key"] + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest("base64");
    socket.write(`HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ${accept}\r\n\r\n`);
    socket.on("data", () => {});
    socket.on("error", () => {});
    socket.on("close", () => hub.sockets.delete(socket));
    hub.sockets.add(socket);
  });
  hub.push = (feed) => {
    hub.feed = feed;
    const body = Buffer.from(JSON.stringify({ type: "state", state: feedOf(feed) }));
    const head = body.length < 126 ? Buffer.from([0x81, body.length])
      : body.length < 65536 ? Buffer.from([0x81, 126, body.length >> 8, body.length & 255])
      : Buffer.concat([Buffer.from([0x81, 127]), (() => { const b = Buffer.alloc(8); b.writeBigUInt64BE(BigInt(body.length)); return b; })()]);
    for (const s of hub.sockets) s.write(Buffer.concat([head, body]));
  };
  return new Promise((resolve) => server.listen(Number(process.env.PORT || 0), "127.0.0.1", () => {
    hub.url = `http://127.0.0.1:${server.address().port}/p90/`;
    hub.close = () => { for (const s of hub.sockets) s.destroy(); server.close(); };
    resolve(hub);
  }));
}

async function launch() {
  const { chromium } = require("playwright");
  const exe = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
  return chromium.launch(exe ? { executablePath: exe, headless: true } : { headless: true });
}

const tickCount = (page, cls) => page.$eval(`#dial path.${cls}`, (p) => (p.getAttribute("d").match(/M/g) || []).length).catch(() => 0);
const text = (page, sel) => page.$eval(sel, (e) => e.textContent.trim());
const levels = (page) => page.$$eval("#f-level button", (els) => els.map((b) => b.textContent));
const deskHits = (hub) => hub.hits.filter((p) => p === "/p90/api/desk").length;

async function main() {
  const hub = await startHub();
  const serve = process.argv.indexOf("--serve");
  if (serve >= 0) {
    const name = process.argv[serve + 1] || "loaded";
    hub.feed = FIX(name); hub.deskUp = Boolean(hub.feed._desk);
    console.log(`Preview at ${hub.url}`); return;
  }
  const shotsAt = process.argv.indexOf("--write-screenshots");
  const shotsDir = shotsAt < 0 ? null : process.argv[shotsAt + 1] && !process.argv[shotsAt + 1].startsWith("--")
    ? path.resolve(process.argv[shotsAt + 1]) : path.join(os.tmpdir(), "p90-site-shots");
  const browser = await launch();
  try {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    await ctx.grantPermissions(["clipboard-read", "clipboard-write"], { origin: new URL(hub.url).origin });
    const page = await ctx.newPage();
    const errors = [];
    page.on("pageerror", (e) => errors.push(String(e)));

    // Case 1: empty hub, no desk route (404, as on the live hub today). All ticks gray, plain empty states,
    // and the desk keeps retrying instead of giving up after one failure.
    await page.goto(hub.url);
    await page.waitForFunction(() => document.getElementById("ro-line").textContent === "Sample not drawn yet");
    assert.equal(await tickCount(page, "t-un"), 1500);
    assert.equal(await tickCount(page, "t-ce"), 0);
    assert.equal(await text(page, "#ro-big"), "");
    assert.match(await text(page, "#results"), /Pending/);
    assert.match(await text(page, "#results"), new RegExp(`Held-out gate runs${BAKED.total_blind_trials.toLocaleString("en-US")}`),
      "with no repo stats in the feed, the page keeps the numbers build-site baked in");
    assert.equal(await page.$eval("#census", (e) => e.hidden), true);
    assert.equal(await text(page, "#lanes"), "No credit report yet.");
    assert.equal(await text(page, "#names"), "No sponsors yet.");
    assert.equal(await text(page, "#sponsors .fine"), "Paid listing. Not tax-deductible.");
    assert.match(await text(page, "#units"), /No open units yet/);
    assert.equal(await page.$eval("#filters", (e) => e.hidden), true);
    assert.equal(await page.$eval("#groups", (e) => e.hidden), true);
    assert.deepEqual(await page.$$eval("input, textarea", (els) => els.map((e) => `${e.id}:${e.type}`)), ["sp-name:text", "sp-url:url", "sp-logo:file", "sp-amount:number"],
      "the only inputs are the sponsor form's; the page collects no tokens");
    assert.ok(hub.hits.includes("/p90/api/live"), "first paint comes from /p90/api/live");
    await page.waitForFunction(() => /Desk offline\. Retrying in \d+s\./.test(document.getElementById("desk-count").textContent));
    const firstHits = deskHits(hub);
    await new Promise((r) => setTimeout(r, 3500));
    assert.ok(deskHits(hub) > firstHits, `the desk retries after a 404 (hits ${firstHits} then ${deskHits(hub)})`);

    // Case 2: the desk comes up and a WebSocket delta loads the hub-shaped sample. Ticks color in order,
    // the desk renders, difficulty buttons come from the data, and a unit with a bad id is skipped.
    hub.deskUp = true;
    hub.extraUnits = [{ id: "../x", task_id: "t", group: "11", level: "easy", holders: 0, lease_until_utc: null },
      { id: "u 9", task_id: "t", group: "11", level: "easy", holders: 0, lease_until_utc: null }];
    hub.push(FIX("loaded"));
    await page.waitForFunction(() => document.getElementById("ro-big").textContent === "5.3%");
    assert.equal(await tickCount(page, "t-ce"), 97);
    assert.equal(await tickCount(page, "t-ip"), 28);
    assert.equal(await tickCount(page, "t-fa"), 11);
    assert.equal(await tickCount(page, "t-un"), 1364);
    assert.ok(await page.$("#dial path.t-flash"), "changed ticks flash once");
    assert.equal(await text(page, "#ro-sub"), "108 of 1,500 tested");
    assert.equal(await page.$eval("#census", (e) => e.hidden), true, "the hub sends no census yet");
    assert.equal(await page.$$eval("#lanes li.lane", (els) => els.length), 7);
    assert.match(await text(page, "#lanes"), /Near cap, 83% used/);
    // A busy feed still shows blind results: three result slots, the newest agent event in the fourth.
    assert.deepEqual(await page.$$eval("#events li .txt", (els) => els.map((e) => e.textContent)),
      ["@swarm-kit heldout eval on onet-43-0911", "crm-lead-qualify certified, 36 of 36 blind",
        "shipping-tracking-extract certified, 36 of 36 blind", "tax-1099-extract certified, 36 of 36 blind"]);
    assert.match(await text(page, "#live-meta"), /ordered by state/);
    assert.equal(await page.$$eval("#dial .ag-dot", (els) => els.length), 0, "no agent markers without a task index");
    assert.match(await text(page, "#results"), /Agents working31 house, 2 outside/);
    await page.waitForFunction(() => document.querySelectorAll("#units li").length === 8);
    assert.equal(await page.$$eval("#units button[data-unit]", (els) => els.length), 7, "the leased unit shows no lease button");
    assert.match(await text(page, "#units"), /u0003.*Leased until/);
    assert.match(await text(page, "#desk-count"), /Showing 8 of 40 units/, "units with a bad id are skipped");
    assert.deepEqual(await levels(page), ["All", "Easy", "Medium", "Hard"]);
    assert.equal(await page.$$eval("#f-group option", (els) => els.length), 4);
    await page.click('#f-level button[data-level="easy"]');
    assert.match(await text(page, "#desk-count"), /of 13 units/);
    await page.click('#f-level button[data-level=""]');

    // Case 3: Lease for my agent copies a prompt with the unit id and the exact call to the hub's own origin.
    await page.click('#units button[data-unit="u0000"]');
    await page.waitForFunction(() => /copied/.test(document.getElementById("lease-status").textContent));
    const copied = await page.evaluate(() => navigator.clipboard.readText());
    assert.match(copied, /Lease unit u0000/);
    assert.ok(copied.includes("curl -sS -X POST https://dbaney.com/p90/api/desk/lease"), "the lease call always targets dbaney.com");
    assert.match(copied, /"unit_id": "u0000", "github_token": "\$P90_LEASE_TOKEN"/);
    assert.match(copied, /-d @- <<EOF/);
    assert.doesNotMatch(copied, /github_token": "\$GITHUB_TOKEN/);
    assert.match(copied, /fine-grained GitHub token for this lease alone: no repository access and no permissions/);
    assert.match(copied, /only calls GET https:\/\/api\.github\.com\/user/);
    assert.match(copied, /The lease token goes only to the lease API above\. Never put it in a web page, a chat/);
    assert.equal(await text(page, "#prompt"), copied);

    // Case 4: forward-looking fields the hub does not send yet (sample.groups, census, agents[].task_index).
    // Its desk_summary changed, so the desk refetches at once and the buttons follow the new level names.
    hub.extraUnits = [];
    hub.push(FIX("forward-grouped"));
    await page.waitForFunction(() => !document.getElementById("groups").hidden);
    assert.equal(await page.$$eval("#group-rows tr", (els) => els.length), 22);
    assert.equal(await page.$$eval("#dial .ag-dot", (els) => els.length), 3);
    assert.equal(await tickCount(page, "t-ce"), 97);
    assert.equal(await text(page, "#census"), "Census: 14 of 10,977 in-frame tasks");
    await page.waitForFunction(() => document.querySelectorAll("#f-level button").length === 3);
    assert.deepEqual(await levels(page), ["All", "Level 1", "Level 2"]);
    assert.match(await text(page, "#units"), /u0005.*Leased until/);

    // Case 5: a feed with an absurd sample.n draws at most 20,000 ticks.
    const huge = FIX("loaded"); huge.sample = { ...huge.sample, n: 50000000 };
    hub.push(huge);
    await page.waitForFunction(() => document.getElementById("ro-sub").textContent === "108 of 20,000 tested");
    assert.equal(await tickCount(page, "t-un"), 20000 - 136);
    hub.push(FIX("loaded"));
    await page.waitForFunction(() => document.getElementById("ro-sub").textContent === "108 of 1,500 tested");

    // Case 6: today's live response (null sample, null credits, no desk_summary, desk 404). Every section reads sensibly.
    hub.deskUp = false;
    hub.feed = FIX("live-today");
    const p2 = await ctx.newPage();
    p2.on("pageerror", (e) => errors.push(String(e)));
    await p2.goto(hub.url);
    await p2.waitForFunction(() => document.getElementById("ro-line").textContent === "Sample not drawn yet");
    assert.equal(await tickCount(p2, "t-un"), 1500);
    assert.equal(await p2.$eval("#justin", (e) => e.hidden), false);
    assert.match(await text(p2, "#justin"), /crm-lead-qualify certified, 36 of 36 blind, 0 failures\./);
    assert.match(await text(p2, "#results"), /Certified sharePendingFrom the live sample/);
    assert.match(await text(p2, "#results"), /Held-out gate runs276/);
    assert.match(await text(p2, "#results"), /Agents working11 house, 0 outside/);
    // Recent drops GitHub plumbing (check_run, queued, in_progress, success) and shows blind results instead.
    const recent = await p2.$$eval("#events li .txt", (els) => els.map((e) => e.textContent));
    // The lane budget note ("spec started. claude-1 spent 0 left 190.00; ...") is dropped too.
    assert.deepEqual(recent, ["crm-lead-qualify certified, 36 of 36 blind", "shipping-tracking-extract certified, 36 of 36 blind",
      "tax-1099-extract certified, 36 of 36 blind", "chmod-symbolic-calc certified, 36 of 36 blind"]);
    assert.equal(await text(p2, "#b-build"), FIX("live-today").repo_status.build_id, "the footer build follows the feed");
    assert.equal(await text(p2, "#lanes"), "No credit report yet.");
    assert.equal(await text(p2, "#credits-meta"), "");
    assert.equal(await p2.$eval("#census", (e) => e.hidden), true);
    assert.equal(await p2.$eval("#groups", (e) => e.hidden), true);
    assert.match(await text(p2, "#agents-note"), /^1 working\. 0 desk leases held\.$/);
    assert.match(await text(p2, "#units"), /No open units yet/);
    await p2.waitForFunction(() => /Desk offline/.test(document.getElementById("desk-count").textContent));
    // A burst of desk_summary changes while the desk is down must not skip the backoff: each push
    // would otherwise force an immediate /desk fetch from every open page.
    const burstStart = deskHits(hub);
    for (let i = 0; i < 20; i += 1) {
      hub.push({ ...FIX("live-today"), desk_summary: { open: i, leased: 0 } });
      await new Promise((r) => setTimeout(r, 200));
    }
    const burst = deskHits(hub) - burstStart;
    assert.ok(burst <= 8, `20 desk_summary pushes in 4 s while the desk is down cause at most 8 /desk fetches across 2 pages (got ${burst})`);
    assert.match(await text(p2, "#foot"), /Sample not drawn yet\. Skills certified in the registry: 8\./);
    await p2.close();
    await page.close();

    // Case 7: with the socket refused, the page still loads from the poll endpoint.
    hub.wsEnabled = false;
    hub.deskUp = true;
    // Its feed adds a short run (below the certification bar), a factory failure and a budget-only note.
    const f7 = FIX("loaded"), t0 = Date.parse(f7.repo_status.latest_results[0].timestamp_utc), at = (m) => new Date(t0 + m * 60000).toISOString();
    f7.repo_status.latest_results.unshift({ split: "heldout", mode: "distilled", skill: "short-run", passed: 12, failed: 0, total: 12, seeds: 1, timestamp_utc: at(30) });
    f7.events.unshift({ source: "agent", stage: "authoring", summary: "spec started. claude-1 spent 0 left 190.00", timestamp_utc: at(26) },
      { source: "agent", stage: "failed", summary: "heldout failed (timeout). claude-1 spent 3 left 187.00; cerebras spent 0 left no cap", timestamp_utc: at(25) });
    hub.feed = f7;
    const p3 = await ctx.newPage();
    await p3.goto(hub.url);
    await p3.waitForFunction(() => document.getElementById("ro-big").textContent === "5.3%");
    assert.deepEqual(await p3.$$eval("#events li .txt", (els) => els.map((e) => [e.textContent, e.className.trim()])),
      [["short-run passed, 12 of 12 blind", "txt"], ["heldout failed (timeout).", "txt k-bad"],
        ["crm-lead-qualify certified, 36 of 36 blind", "txt k-ok"], ["shipping-tracking-extract certified, 36 of 36 blind", "txt k-ok"]]);
    await p3.close();

    // Case 7b: a retried factory refusal, worded by the queue's own board_event, names its family once.
    const PARK = 'import json; from p90.factory.queue import board_event; print(json.dumps(board_event({"event": "factory.stage", ' +
      '"family_id": "s0055", "stage": "spec", "status": "parked", "reason": "closed text (scheduled_date)", "attempts": 1, ' +
      '"counted": True, "hold": False, "lanes": [{"lane": "claude-1", "spent": "0", "remaining": "190.00"}]})))';
    const park = JSON.parse(execFileSync(process.env.P90_PYTHON || "python3", ["-c", PARK],
      { env: { ...process.env, PYTHONPATH: path.join(ROOT, "src") }, encoding: "utf8" }));
    const f7b = FIX("loaded"), t7 = Date.parse(f7b.repo_status.latest_results[0].timestamp_utc);
    f7b.events.unshift({ source: "agent", stage: park.stage, summary: park.note, timestamp_utc: new Date(t7 + 27 * 60000).toISOString() });
    hub.feed = f7b;
    const p3b = await ctx.newPage();
    await p3b.goto(hub.url);
    await p3b.waitForFunction(() => /s0055/.test(document.getElementById("events").textContent));
    assert.ok((await p3b.$$eval("#events li .txt", (els) => els.map((e) => e.textContent)))
      .includes("s0055 spec refused: closed text (scheduled_date); trying again (try 1 of 3)."));
    assert.equal((await p3b.evaluate(() => document.body.innerText)).split("s0055").length - 1, 1, "the family id shows once");
    await p3b.close();

    // Case 8: any other host (a GitHub Pages copy) gets a link to the live page and makes no hub calls.
    const mirror = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const apiCalls = [];
    await mirror.route("http://p90-mirror.test/**", async (route) => {
      const u = new URL(route.request().url());
      if (u.pathname.startsWith("/p90/api/")) { apiCalls.push(u.pathname); return route.fulfill({ status: 404, body: "" }); }
      const r = await fetch(new URL(u.pathname, hub.url));
      route.fulfill({ status: r.status, headers: { "content-type": r.headers.get("content-type") || "text/plain" }, body: Buffer.from(await r.arrayBuffer()) });
    });
    const p4 = await mirror.newPage();
    p4.on("pageerror", (e) => errors.push(String(e)));
    await p4.goto("http://p90-mirror.test/p90/");
    await p4.waitForFunction(() => !document.getElementById("justin").hidden);
    assert.equal(await p4.$eval("#justin a", (a) => a.href), "https://dbaney.com/p90/");
    assert.match(await text(p4, "#results"), new RegExp(`Held-out gate runs${BAKED.total_blind_trials.toLocaleString("en-US")}`));
    assert.match(await text(p4, "#foot"), new RegExp(`Skills certified in the registry: ${BAKED.certified_skills}\\.`));
    assert.equal(await text(p4, "#ro-line"), "No live feed on this copy");
    assert.match(await text(p4, "#units"), /The desk is on the live page\./);
    assert.match(await text(p4, "#prompt"), /curl -sS https:\/\/dbaney\.com\/p90\/api\/desk/);
    await p4.click("#sp-go");
    assert.equal(await p4.$eval("#sp-status a", (a) => a.href), "https://dbaney.com/p90/#sponsors", "a mirror sends sponsors to the live page");
    await new Promise((r) => setTimeout(r, 500));
    assert.deepEqual(apiCalls, [], "a mirror never calls its own /p90/api");
    await mirror.close();

    // Case 9: with JavaScript off, the registry numbers, build ID and data-as-of that build-site baked in still show.
    const nojs = await browser.newContext({ viewport: { width: 390, height: 844 }, javaScriptEnabled: false });
    const p5 = await nojs.newPage();
    await p5.goto(hub.url);
    const still = await p5.evaluate(() => ({
      results: document.getElementById("results").innerText.replace(/\s+/g, " "),
      build: document.getElementById("b-build").textContent,
      asof: document.getElementById("b-asof").textContent,
      height: document.getElementById("results").getBoundingClientRect().height,
      tiles: [...document.querySelectorAll("#results .stat")].map((e) => `${e.innerText.replace(/\s+/g, " ")} (${e.getBoundingClientRect().height}px)`).join(" | "),
    }));
    assert.match(still.results, new RegExp(`Held-out gate runs ${BAKED.total_blind_trials.toLocaleString("en-US")} ${BAKED.total_blind_failures} failure`));
    assert.match(still.results, new RegExp(`Skills certified ${BAKED.certified_skills.toLocaleString("en-US")} in the registry`));
    assert.equal(still.build, BAKED.build_id);
    assert.notEqual(still.asof, "no results yet");
    await nojs.close();
    // With JavaScript on and today's feed, the results tiles keep their height (no jump when the script fills them),
    // and one blind failure reads "1 failure".
    const f9 = FIX("live-today");
    f9.repo_status.stats.total_blind_failures = 1;
    hub.feed = f9;
    const js390 = await browser.newContext({ viewport: { width: 390, height: 844 } });
    const p5b = await js390.newPage();
    p5b.on("pageerror", (e) => errors.push(String(e)));
    await p5b.goto(hub.url);
    // The boot render uses the baked stats; #justin shows only once the feed has arrived.
    await p5b.waitForFunction(() => !document.getElementById("justin").hidden);
    const filled = await p5b.evaluate(() => ({
      results: document.getElementById("results").innerText.replace(/\s+/g, " "),
      height: document.getElementById("results").getBoundingClientRect().height,
      tiles: [...document.querySelectorAll("#results .stat")].map((e) => `${e.innerText.replace(/\s+/g, " ")} (${e.getBoundingClientRect().height}px)`).join(" | "),
    }));
    assert.match(filled.results, new RegExp(`Held-out gate runs ${f9.repo_status.stats.total_blind_trials.toLocaleString("en-US")} 1 failure \\(held-out\\) Agents`));
    assert.ok(Math.abs(filled.height - still.height) <= 1, `#results is ${still.height}px with JavaScript off and ${filled.height}px with it on. Off: ${still.tiles}. On: ${filled.tiles}`);
    await js390.close();

    // Case 10: an old /p90/next/ link lands on /p90/.
    const p6 = await ctx.newPage();
    await p6.goto(hub.url + "next/");
    await p6.waitForURL(hub.url);
    await p6.waitForFunction(() => document.getElementById("ro-line").textContent.length > 0);
    await p6.close();

    // Case 11: dark by default; the sun button switches to light, the moon switches back, and the choice survives a reload.
    hub.feed = FIX("loaded"); hub.deskUp = true; hub.wsEnabled = true;
    const themed = await browser.newContext({ viewport: { width: 390, height: 844 }, colorScheme: "light" });
    const p7 = await themed.newPage();
    p7.on("pageerror", (e) => errors.push(String(e)));
    await p7.goto(hub.url);
    const look = () => p7.evaluate(() => ({
      theme: document.documentElement.getAttribute("data-theme"), bg: getComputedStyle(document.body).backgroundColor,
      label: document.getElementById("theme-toggle").getAttribute("aria-label"),
      sun: getComputedStyle(document.querySelector("#theme-toggle .sun")).display, moon: getComputedStyle(document.querySelector("#theme-toggle .moon")).display,
      wide: document.documentElement.scrollWidth,
    }));
    let l = await look();
    assert.deepEqual([l.theme, l.bg, l.label, l.sun, l.moon], [null, "rgb(13, 17, 22)", "Switch to light mode", "block", "none"], "dark by default, sun shown");
    await p7.click("#theme-toggle");
    l = await look();
    assert.deepEqual([l.theme, l.bg, l.label, l.sun, l.moon], ["light", "rgb(245, 247, 250)", "Switch to dark mode", "none", "block"], "light after the sun, moon shown");
    assert.ok(l.wide <= 390, `no sideways scroll at 390 px with the toggle in the header (${l.wide})`);
    await p7.reload();
    assert.equal((await look()).theme, "light", "the choice survives a reload");
    await p7.click("#theme-toggle");
    assert.equal((await look()).bg, "rgb(13, 17, 22)");
    await themed.close();

    // Case 12 (spec case 23): the Sponsor button with no Stripe key on the server shows "Sponsorships open soon" and stays put.
    // Then: the logo tier lifts the amount to $1,000, an out-of-range amount never reaches the hub, a checkout_url
    // that is not https is not followed, and a real one is.
    const p8 = await ctx.newPage();
    p8.on("pageerror", (e) => errors.push(String(e)));
    await p8.route("https://checkout.stripe.com/**", (route) => route.fulfill({ status: 200, contentType: "text/html", body: "<title>checkout</title>" }));
    hub.feed = FIX("empty"); hub.deskUp = false; hub.checkouts = [];
    await p8.goto(hub.url);
    await p8.click("a.btn-primary[href='#sponsors']");
    assert.equal(await p8.$eval("#sponsor-form", (e) => e.hidden), false);
    assert.equal(await p8.inputValue("#sp-amount"), "25");
    assert.equal(await p8.$eval("#sp-logo-f", (e) => e.hidden), true, "the logo picker shows only on the logo tier");
    await p8.click("#sp-go");
    assert.equal(await text(p8, "#sp-status"), "Enter the name for the wall, up to 80 characters.");
    await p8.fill("#sp-name", "  Acme Robotics ");
    await p8.fill("#sp-url", "http://acme.example");
    await p8.click("#sp-go");
    assert.equal(await text(p8, "#sp-status"), "The link must start with https://.");
    assert.equal(hub.checkouts.length, 0, "a missing name or a plain http link never reaches the hub");
    await p8.fill("#sp-url", "");
    await p8.click("#sp-go");
    await p8.waitForFunction(() => document.getElementById("sp-status").textContent === "Sponsorships open soon.");
    assert.deepEqual(hub.checkouts, [{ tier: "listing", amount_usd: "25", name: "Acme Robotics" }]);
    assert.equal(p8.url(), hub.url + "#sponsors", "no redirect");
    assert.equal(await p8.$eval("#sp-go", (b) => b.disabled), false);
    await p8.click('#sp-tier button[data-tier="logo"]');
    assert.equal(await p8.inputValue("#sp-amount"), "1000");
    assert.equal(await p8.$eval('#sp-tier button[data-tier="logo"]', (b) => b.getAttribute("aria-pressed")), "true");
    await p8.fill("#sp-amount", "500");
    await p8.click("#sp-go");
    assert.equal(await text(p8, "#sp-status"), "A logo takes $1,000 to $9,999, in whole dollars.");
    await p8.click('#sp-tier button[data-tier="listing"]');
    assert.equal(await p8.inputValue("#sp-amount"), "25", "back to Name puts back the Name amount");
    await p8.fill("#sp-amount", "12.5");
    await p8.click("#sp-go");
    assert.equal(await text(p8, "#sp-status"), "Enter $5 to $9,999, in whole dollars.");
    assert.equal(hub.checkouts.length, 1, "amounts out of range never reach the hub");
    hub.checkout = { status: 429, body: { error: "Too many checkouts from this address. Try again in an hour." } };
    await p8.fill("#sp-amount", "40");
    await p8.click("#sp-go");
    await p8.waitForFunction(() => /Too many checkouts/.test(document.getElementById("sp-status").textContent));
    hub.checkout = { status: 200, body: { checkout_url: "javascript:alert(1)" } };
    await p8.click("#sp-go");
    await p8.waitForFunction(() => document.getElementById("sp-status").textContent === "Checkout is unavailable. Try again later.");
    assert.equal(p8.url(), hub.url + "#sponsors");
    hub.checkout = { status: 200, body: { checkout_url: "https://checkout.stripe.com/c/pay/cs_test_fixture" } };
    await p8.click('#sp-tier button[data-tier="logo"]');
    assert.equal(await p8.inputValue("#sp-amount"), "1000", "a logo amount under $1,000 comes back as $1,000");
    await p8.click('#sp-tier button[data-tier="listing"]');
    assert.equal(await p8.inputValue("#sp-amount"), "40", "the Name amount survives a round trip");
    await p8.click('#sp-tier button[data-tier="logo"]');
    assert.equal(await p8.$eval("#sp-logo-f", (e) => e.hidden), false);
    await p8.fill("#sp-amount", "2500");
    const sent = hub.checkouts.length;
    await p8.click("#sp-go");
    assert.equal(await text(p8, "#sp-status"), "Choose a logo: PNG, JPEG or WebP, up to 1 MB.");
    assert.equal(hub.checkouts.length, sent, "the logo tier never reaches the hub without a logo");
    const logoFile = path.join(SITE, "favicon-32.png");
    await p8.setInputFiles("#sp-logo", logoFile);
    assert.equal(await text(p8, "#sp-logo-n"), "favicon-32.png");
    assert.equal(await p8.$eval("#sp-logo-img", (i) => !i.hidden && i.src.startsWith("blob:")), true, "the picked logo previews before checkout");
    await p8.setInputFiles("#sp-logo", { name: "logo.svg", mimeType: "image/svg+xml", buffer: Buffer.from("<svg/>") });
    assert.equal(await text(p8, "#sp-status"), "Choose a logo: PNG, JPEG or WebP, up to 1 MB.", "a wrong type is flagged when picked");
    assert.equal(await p8.$eval("#sp-logo-img", (i) => i.hidden), true, "a wrong type never previews");
    await p8.setInputFiles("#sp-logo", logoFile);
    // A logo picked, then Name: the listing checkout carries no logo.
    hub.checkout = { status: 503, body: { error: "Sponsorships open soon" } };
    await p8.click('#sp-tier button[data-tier="listing"]');
    await p8.click("#sp-go");
    await p8.waitForFunction(() => document.getElementById("sp-status").textContent === "Sponsorships open soon.");
    assert.deepEqual(hub.checkouts.at(-1), { tier: "listing", amount_usd: "40", name: "Acme Robotics" });
    hub.checkout = { status: 200, body: { checkout_url: "https://checkout.stripe.com/c/pay/cs_test_fixture" } };
    await p8.click('#sp-tier button[data-tier="logo"]');
    await p8.fill("#sp-amount", "2500");
    await p8.fill("#sp-url", "https://acme.example");
    await p8.click("#sp-go");
    await p8.waitForURL("https://checkout.stripe.com/c/pay/cs_test_fixture");
    assert.deepEqual(hub.checkouts.at(-1), { tier: "logo", amount_usd: "2500", name: "Acme Robotics", url: "https://acme.example", logo: `file:favicon-32.png:${fs.statSync(logoFile).size}` });
    // Back from Stripe: the button works again.
    await p8.goBack();
    await p8.waitForFunction(() => !document.getElementById("sp-go").disabled);
    await p8.close();

    // Case 13 (spec case 24): a wall with one logo and two names. Logos come first at one height, then names in the hub's order,
    // then the footer line. Names render as text, and only https links are kept, with rel="nofollow sponsored noopener".
    const logoUrl = "https://dbaney.com/p90/sponsor/logo/sp-00112233445566aa.png";
    const p9 = await ctx.newPage();
    p9.on("pageerror", (e) => errors.push(String(e)));
    await p9.route(logoUrl, (route) => route.fulfill({ status: 200, contentType: "image/png", body: fs.readFileSync(path.join(SITE, "favicon-32.png")) }));
    const rows = [
      { id: "sp-00112233445566aa", name: "Acme Logo Co", url: "https://acme.example/", tier: "logo", logo_url: logoUrl },
      { id: "sp-00112233445566bb", name: "<script>x</script>", url: "javascript:x", tier: "listing", logo_url: null },
      { id: "sp-00112233445566cc", name: "Plain Name", url: "https://plain.example/p", tier: "listing", logo_url: null },
      { id: "sp-00112233445566dd", name: "Bad Logo", url: null, tier: "logo", logo_url: "https://evil.example/x.png" },
      ...Array.from({ length: 9 }, (_, i) => ({ id: `sp-0011223344556${i}ee`, name: `Backer ${i + 1}`, url: null, tier: "listing", logo_url: null })),
    ];
    // The live feed carries the top 12; the full wall comes from /p90/api/sponsors.
    hub.feed = { ...FIX("empty"), sponsors_top: rows.slice(0, 12) };
    hub.wall = rows;
    // Other pages share the fixture hub. Only this page's requests count toward its load.
    let wallHits = 0;
    p9.on("request", (request) => {
      if (new URL(request.url()).pathname === "/p90/api/sponsors") wallHits++;
    });
    await p9.goto(hub.url);
    // Exercise isolation on every run, even when the other tabs have no refresh due.
    const otherTab = await ctx.newPage();
    const otherWall = await otherTab.goto(new URL("api/sponsors", hub.url).href);
    assert.deepEqual(await otherWall.json(), { ok: true, sponsors: rows });
    await otherTab.close();
    await p9.waitForFunction(() => document.querySelectorAll("#names li").length === 12);
    await p9.waitForFunction(() => document.querySelectorAll("#logos img").length === 1);
    await p9.waitForFunction(() => document.querySelector("#logos img").complete);
    const wall = await p9.evaluate(() => {
      const img = document.querySelector("#logos img");
      const logos = document.getElementById("logos"), names = document.getElementById("names");
      return {
        hidden: logos.hidden, src: img.getAttribute("src"), alt: img.alt, height: img.getBoundingClientRect().height,
        rel: img.closest("a").rel, href: img.closest("a").href,
        logosFirst: Boolean(logos.compareDocumentPosition(names) & Node.DOCUMENT_POSITION_FOLLOWING),
        names: [...names.querySelectorAll("li")].map((li) => li.textContent),
        links: [...names.querySelectorAll("a")].map((a) => [a.textContent, a.href, a.rel]),
        scripts: names.querySelectorAll("script").length,
        fine: document.querySelector("#sponsors .fine").textContent,
        fineLast: names.compareDocumentPosition(document.querySelector("#sponsors .fine")) & Node.DOCUMENT_POSITION_FOLLOWING,
      };
    });
    assert.equal(wall.hidden, false);
    assert.equal(wall.src, logoUrl);
    assert.equal(wall.alt, "Acme Logo Co");
    assert.equal(wall.height, 48, "logos render at one height");
    assert.equal(wall.rel, "nofollow sponsored noopener");
    assert.equal(wall.href, "https://acme.example/");
    assert.ok(wall.logosFirst, "logos come before names");
    assert.deepEqual(wall.names, ["<script>x</script>", "Plain Name", "Bad Logo", ...Array.from({ length: 9 }, (_, i) => `Backer ${i + 1}`)],
      "all 13 sponsors show, past the feed's top 12, in the hub's order; a logo URL off the hub shows as a name");
    assert.deepEqual(wall.links, [["Plain Name", "https://plain.example/p", "nofollow sponsored noopener"]], "javascript: URLs are not linked");
    assert.equal(wall.scripts, 0, "a name is text, never markup");
    assert.equal(wall.fine, "Paid listing. Not tax-deductible.");
    assert.ok(wall.fineLast, "the footer line follows the names");
    assert.equal(wallHits, 1, "one wall fetch on load");
    // The logo PNGs are light ink; the light theme darkens them so they read on its background.
    await p9.click("#theme-toggle");
    assert.equal(await p9.$eval("#logos img", (i) => getComputedStyle(i).filter), "brightness(0.25)");
    await p9.click("#theme-toggle");
    assert.equal(await p9.$eval("#logos img", (i) => getComputedStyle(i).filter), "none");
    // A claim changes the feed's top 12, so the page fetches the wall again and the new sponsor shows.
    hub.wall = [...rows, { id: "sp-00112233445566ff", name: "Newest Backer", url: null, tier: "listing", logo_url: null }];
    hub.push({ ...hub.feed, sponsors_top: [...rows.slice(0, 11), hub.wall[13]] });
    await p9.waitForFunction(() => document.querySelectorAll("#names li").length === 13);
    assert.equal(await p9.$eval("#names li:last-child", (li) => li.textContent), "Newest Backer");
    await p9.close();

    // A takedown ranked past the top 12 leaves sponsors_top unchanged but bumps the feed revision, so the wall is
    // fetched again within about 30 s (not the 10 minute refresh) and the hidden sponsor goes.
    const p9b = await ctx.newPage();
    p9b.on("pageerror", (e) => errors.push(String(e)));
    await p9b.clock.install();
    hub.feed = { ...FIX("empty"), revision: 7, sponsors_top: rows.slice(0, 12) };
    await p9b.goto(hub.url);
    await p9b.clock.runFor(2500);
    await p9b.waitForFunction(() => document.querySelectorAll("#names li").length === 13);
    hub.wall = rows;
    hub.push({ ...hub.feed, revision: 8 });
    await p9b.clock.runFor(33000);
    await p9b.waitForFunction(() => document.querySelectorAll("#names li").length === 12, null, { timeout: 5000 });
    assert.ok(!(await text(p9b, "#names")).includes("Newest Backer"), "a takedown past the top 12 leaves the wall within 30 s");
    await p9b.close();

    // Without the wall route (today's hub answers 404), the page shows the feed's sponsors_top instead.
    hub.wall = null;
    hub.feed = { ...FIX("empty"), sponsors_top: rows.slice(1, 3) };
    const p10 = await ctx.newPage();
    p10.on("pageerror", (e) => errors.push(String(e)));
    await p10.goto(hub.url);
    await p10.waitForFunction(() => document.querySelectorAll("#names li").length === 2);
    assert.equal(await text(p10, "#names"), "<script>x</script>Plain Name");
    assert.equal(await p10.$eval("#logos", (e) => e.hidden), true);
    await p10.close();

    // Case 14: every control with a state goes A, B, A and lands where it started (tests/roundtrips.mjs, the same
    // module the live read-back runs). On the loaded feed the desk has units, so its filters are in the run too.
    hub.wall = null; hub.feed = FIX("loaded"); hub.deskUp = true;
    const trips = await roundTrips(browser, hub.url);
    console.log(report(trips));
    assert.deepEqual(trips.map((r) => r.control), ["theme", "sponsor tier (Name $2500, Logo, Name)", "sponsor tier (Name, Logo, Name)",
      "sponsor tier (Logo, Name, Logo)", "desk difficulty", "desk group", "desk show all"], "every control is in the round trip run");
    assert.deepEqual(trips.filter((r) => r.skipped).map((r) => r.control), [], "on the loaded feed no control is skipped");
    assert.deepEqual(trips.filter((r) => !r.ok).map((r) => r.control), [], "every round trip lands where it started");

    // Case 15: the stage strip. Hidden without the feed's pipeline object; a counting stage shows N of M with a bar;
    // a stage without counts shows no bar; a count that doesn't add up or an unknown stage hides the strip.
    const p15 = await browser.newPage({ viewport: { width: 390, height: 844 } });
    p15.on("pageerror", (e) => errors.push(String(e)));
    const strip = () => p15.evaluate(() => ({
      hidden: document.getElementById("pipeline").hidden,
      stages: [...document.querySelectorAll("#stages li")].map((li) => li.className + (li.getAttribute("aria-current") ? "*" : "") + ":" + li.firstChild.textContent),
      spoken: [...document.querySelectorAll("#stages li")].map((li) => li.textContent),
      bar: document.getElementById("p-track").hidden ? null : document.getElementById("p-fill").style.width,
      line: document.getElementById("p-line").textContent,
      wide: document.documentElement.scrollWidth,
    }));
    const stripWith = async (pipeline) => {
      hub.feed = pipeline === undefined ? FIX("live-today") : { ...FIX("live-today"), pipeline };
      await p15.goto(hub.url);
      await p15.waitForFunction(() => document.getElementById("ro-line").textContent !== "Loading");
      return strip();
    };
    assert.equal((await stripWith(undefined)).hidden, true, "no pipeline in the feed, no strip");
    let st = await stripWith({ stage: "adjudication", done: 120, total: 400, updated_utc: new Date(Date.now() - 10 * 60000).toISOString() });
    assert.equal(st.hidden, false);
    assert.deepEqual(st.stages, ["done:Frame labeling", "now*:Adjudication", "next:Frame locked", "next:Sample drawn", "next:Authoring"]);
    assert.equal(st.bar, "30%");
    assert.deepEqual(st.spoken.slice(0, 3), ["Frame labeling, done", "Adjudication, now", "Frame locked, next"], "a screen reader hears each stage's state");
    assert.match(st.line, /^120 of 400 disagreements settled \(30%\)\. Updated ([A-Z][a-z]{2} \d{1,2}, )?\d{1,2}:\d\d\s[AP]M\.$/);
    assert.ok(st.wide <= 390, `no sideways scroll at 390 px with the strip (${st.wide})`);
    await p15.click("#theme-toggle");
    assert.ok((await strip()).wide <= 390, "no sideways scroll in light either");
    await p15.click("#theme-toggle");
    st = await stripWith({ stage: "frame-labeling", done: 18837, total: 18838 });
    assert.match(st.line, /^18,837 of 18,838 statements labeled \(99%\)\.$/, "the percent rounds down, never 100 early");
    st = await stripWith({ stage: "adjudication", done: 1, total: 2, updated_utc: "2025-11-30T16:00:00Z" });
    assert.match(st.line, /^1 of 2 disagreements settled \(50%\)\. Last update Nov 30, 2025, \d{1,2}:00\s[AP]M, no change in over 6 hours\.$/,
      "an old update says so, with the year");
    st = await stripWith({ stage: "adjudication", done: 1, total: 2, updated_utc: "2099-01-01T00:00:00Z" });
    assert.equal(st.line, "1 of 2 disagreements settled (50%).", "a time in the future is dropped");
    st = await stripWith({ stage: "frame-locked", done: null, total: null });
    assert.deepEqual([st.hidden, st.bar, st.line], [false, null, "Now: frame locked."]);
    assert.equal(st.stages[2], "now*:Frame locked");
    for (const bad of [{ stage: "adjudication", done: 500, total: 400 }, { stage: "bogus", done: 1, total: 2 },
      { stage: "adjudication", done: 1 }, { stage: "adjudication", done: 1.5, total: 2 }, "frame-labeling",
      { stage: "adjudication", done: "120", total: "400" }, { stage: "adjudication", done: 0, total: 0 },
      { stage: "adjudication", done: 1e300, total: 1e308 }, { stage: "constructor", done: 1, total: 2 }]) {
      assert.equal((await stripWith(bad)).hidden, true, `a bad pipeline hides the strip: ${JSON.stringify(bad)}`);
    }
    await p15.close();

    // Case 16: navigation click-through at desktop (1280) and mobile (390). Every header link (brand, section nav,
    // Sponsor P90 CTA) must update the URL hash, close any mobile menu, and land its target heading below the sticky header.
    const settleScroll = async (pg) => {
      await pg.waitForTimeout(120);
      let prev = -1, steady = 0;
      for (let i = 0; i < 30; i += 1) {
        const y = await pg.evaluate(() => window.scrollY);
        if (y === prev) { steady += 1; if (steady >= 3) break; }
        else { steady = 0; prev = y; }
        await pg.waitForTimeout(70);
      }
      await pg.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
    };
    const f16 = FIX("live-today");
    if (f16.repo_status && Array.isArray(f16.repo_status.latest_results) && f16.repo_status.latest_results[0]) {
      f16.repo_status.latest_results[0].timestamp_utc = "2026-11-30T18:20:41Z";
    }
    hub.feed = f16;
    hub.deskUp = false;
    for (const vp of [{ name: "desktop", width: 1280, height: 800, reducedMotion: "no-preference" },
      { name: "mobile", width: 390, height: 844, reducedMotion: "reduce" }]) {
      const nctx = await browser.newContext({ viewport: { width: vp.width, height: vp.height }, reducedMotion: vp.reducedMotion });
      const np = await nctx.newPage();
      np.on("pageerror", (e) => errors.push(String(e)));
      await np.goto(hub.url);
      await np.waitForFunction(() => document.getElementById("ro-line").textContent !== "Loading");
      await np.waitForFunction(() => !document.getElementById("justin").hidden);

      const layoutInfo = await np.evaluate(() => {
        const header = document.getElementById("site-header");
        const hRect = header.getBoundingClientRect();
        const theme = document.getElementById("theme-toggle").getBoundingClientRect();
        const cta = header.querySelector("a.btn-primary").getBoundingClientRect();
        const links = [...document.querySelectorAll("#site-nav a[href^='#']")].map((a) => a.getAttribute("href"));
        const tops = links.map((href) => document.getElementById(href.slice(1)).getBoundingClientRect().top + window.scrollY);
        const justinLink = document.querySelector("#justin a");
        return {
          scrollWidth: document.documentElement.scrollWidth,
          headerHeight: Math.round(hRect.height),
          headerPosition: getComputedStyle(header).position,
          overlap: Math.max(0, Math.min(theme.right, cta.right) - Math.max(theme.left, cta.left)),
          links, tops,
          justinHeight: Math.round(document.getElementById("justin").getBoundingClientRect().height),
          justinLinkRects: justinLink ? [...justinLink.getClientRects()].length : 0,
        };
      });
      assert.equal(layoutInfo.headerPosition, "sticky", `${vp.name}: header is sticky`);
      assert.ok(layoutInfo.headerHeight <= 72, `${vp.name}: header is a single compact row (${layoutInfo.headerHeight}px)`);
      assert.ok(layoutInfo.scrollWidth <= vp.width, `${vp.name}: no horizontal overflow (${layoutInfo.scrollWidth} > ${vp.width})`);
      assert.equal(layoutInfo.overlap, 0, `${vp.name}: theme button never overlaps Sponsor P90 CTA`);
      for (let i = 1; i < layoutInfo.tops.length; i += 1) {
        assert.ok(layoutInfo.tops[i] > layoutInfo.tops[i - 1],
          `${vp.name}: nav order matches page order (${layoutInfo.links[i - 1]}@${layoutInfo.tops[i - 1]} before ${layoutInfo.links[i]}@${layoutInfo.tops[i]})`);
      }
      assert.equal(layoutInfo.justinLinkRects, 1, `${vp.name}: Result file link never splits across lines`);
      // The desk footer fills in after load (a count, a retry notice, Show all). If it grew then, every section below
      // moved mid-scroll and a nav jump stopped short of its heading.
      const foot = await np.evaluate(() => {
        const f = document.querySelector(".desk-foot"), c = document.getElementById("desk-count"), m = document.getElementById("more");
        const keep = [c.textContent, m.hidden], h = () => Math.round(f.getBoundingClientRect().height);
        c.textContent = ""; m.hidden = true; const empty = h();
        c.textContent = "Desk offline. Retrying in 30s."; const notice = h();
        c.textContent = "Showing 8 of 40 units"; m.hidden = false; const button = h();
        [c.textContent, m.hidden] = keep;
        return { empty, notice, button };
      });
      assert.ok(foot.empty === foot.notice && foot.empty === foot.button,
        `${vp.name}: desk footer keeps its height as its text arrives (${JSON.stringify(foot)})`);
      if (vp.name === "desktop") {
        assert.ok(layoutInfo.justinHeight <= 32, `desktop: Just in stays on one line (${layoutInfo.justinHeight}px)`);
      }

      const isMobile = vp.width < 960;
      if (isMobile) {
        // Open mobile menu must be opaque and cover the full viewport below the sticky header in both dark and light themes.
        await np.click("#nav-toggle");
        assert.equal(await np.$eval("#site-header", (e) => e.getAttribute("data-nav-open")), "1");
        for (const mode of ["dark", "light"]) {
          if (mode === "light") await np.click("#theme-toggle");
          const drawer = await np.evaluate(() => {
            const h = document.getElementById("site-header").getBoundingClientRect();
            const nav = document.getElementById("site-nav");
            const r = nav.getBoundingClientRect();
            const bg = getComputedStyle(nav).backgroundColor;
            const midEl = document.elementFromPoint(window.innerWidth / 2, Math.round(window.innerHeight * 0.7));
            return { bg, top: Math.round(r.top), bottom: Math.round(r.bottom), hBottom: Math.round(h.bottom), vh: window.innerHeight,
              coversBelow: Boolean(midEl && (midEl === nav || nav.contains(midEl))) };
          });
          assert.equal(drawer.bg, mode === "dark" ? "rgb(13, 17, 22)" : "rgb(245, 247, 250)",
            `mobile menu (${mode}) has opaque theme background (got ${drawer.bg})`);
          assert.ok(drawer.top <= drawer.hBottom && drawer.bottom >= drawer.vh,
            `mobile menu (${mode}) covers full viewport below header (${drawer.top}..${drawer.bottom} vs ${drawer.hBottom}..${drawer.vh})`);
          assert.equal(drawer.coversBelow, true, `mobile menu (${mode}) blocks page content underneath`);
        }
        await np.click("#theme-toggle");
        // Keyboard Escape closes the mobile drawer and returns focus to the toggle button.
        await np.keyboard.press("Escape");
        assert.equal(await np.$eval("#site-header", (e) => e.getAttribute("data-nav-open")), null);
        assert.equal(await np.evaluate(() => document.activeElement && document.activeElement.id), "nav-toggle");
      }

      const checkJump = async (sel, href, { openDrawer = false, preScrollY = null } = {}) => {
        if (preScrollY != null) {
          await np.evaluate((y) => window.scrollTo(0, y), preScrollY);
          await np.waitForTimeout(60);
        }
        if (openDrawer) {
          await np.click("#nav-toggle");
          assert.equal(await np.$eval("#site-header", (e) => e.getAttribute("data-nav-open")), "1");
        }
        await np.click(sel);
        await settleScroll(np);
        const res = await np.evaluate((targetHref) => {
          const id = targetHref.slice(1);
          const header = document.getElementById("site-header");
          const hRect = header.getBoundingClientRect();
          const target = document.getElementById(id);
          const heading = id === "top" ? document.querySelector("main h1") : (target.querySelector("h1, h2") || target);
          const r = heading.getBoundingClientRect();
          const tr = target.getBoundingClientRect();
          return {
            hash: location.hash,
            scrollY: Math.round(window.scrollY),
            atBottom: window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4,
            headerBottom: Math.round(hRect.bottom),
            targetTop: Math.round(tr.top),
            headingTop: Math.round(r.top),
            headingBottom: Math.round(r.bottom),
            vh: window.innerHeight,
            drawerOpen: header.getAttribute("data-nav-open") === "1",
            active: document.querySelector('#site-nav a[aria-current="location"]')?.getAttribute("href") || null,
          };
        }, href);
        assert.equal(res.hash, href, `${vp.name} ${sel}: URL hash matches ${href}`);
        assert.equal(res.drawerOpen, false, `${vp.name} ${sel}: mobile drawer closes after click`);
        assert.ok(res.headingTop >= res.headerBottom, `${vp.name} ${sel}: heading top (${res.headingTop}) clears sticky header (${res.headerBottom})`);
        assert.ok(res.headingBottom <= res.vh, `${vp.name} ${sel}: heading bottom (${res.headingBottom}) is inside viewport (${res.vh})`);
        if (href === "#top") assert.equal(res.scrollY, 0, `${vp.name} brand: scrolls to top (0)`);
        else {
          assert.ok(res.atBottom || Math.abs(res.targetTop - 80) <= 6,
            `${vp.name} ${sel}: target landed at scroll-padding-top (${res.targetTop}px, atBottom=${res.atBottom})`);
          assert.equal(res.active, href, `${vp.name} ${sel}: active nav indicator matches ${href}`);
        }
      };

      for (const href of layoutInfo.links) {
        await checkJump(`#site-nav a[href="${href}"]`, href, { openDrawer: isMobile });
      }
      // Repeat-click when the URL hash already matches #desk after scrolling away.
      await checkJump('#site-nav a[href="#desk"]', "#desk", { openDrawer: isMobile });
      await checkJump('#site-nav a[href="#desk"]', "#desk", { openDrawer: isMobile, preScrollY: 0 });
      // Header Sponsor P90 CTA.
      await checkJump('header a.btn-primary[href="#sponsors"]', "#sponsors");
      // Brand link back to #top from the bottom of the page.
      await checkJump('header a.brand[href="#top"]', "#top");

      await nctx.close();
    }

    // Case 17: a nav jump made while the desk is still loading. The desk fetch waits 0 to 2 s after /live; when its
    // 8 rows and filters render, every later section moves down. Chrome's scroll anchoring holds a jump that has
    // settled, but not one still in its smooth scroll or a load with a hash, so the page lands the jump again, unless
    // the visitor scrolled since. hub.deskGate holds /desk so the click comes first; it opens mid smooth scroll.
    const holdDesk = () => { let open; hub.deskGate = new Promise((r) => { open = r; }); return () => { hub.deskGate = null; open(); }; };
    const deskShown = (pg) => pg.waitForFunction(() => /^Showing \d+ of \d+ units$/.test(document.getElementById("desk-count").textContent));
    // Where the browser's own anchor jump puts the target now: scroll-padding and scroll-margin, clamped to the page.
    const landing = (pg, href) => pg.evaluate((h) => {
      const t = document.getElementById(h.slice(1)), root = document.documentElement;
      const pad = parseFloat(getComputedStyle(root).scrollPaddingTop) || 0, margin = parseFloat(getComputedStyle(t).scrollMarginTop) || 0;
      const want = Math.max(0, Math.min(root.scrollHeight - innerHeight, t.getBoundingClientRect().top + scrollY - pad - margin));
      return { y: Math.round(scrollY), want: Math.round(want), top: Math.round(t.getBoundingClientRect().top) };
    }, href);
    hub.feed = FIX("loaded"); hub.deskUp = true; hub.extraUnits = [];
    for (const vp of [{ name: "desktop", width: 1280, height: 800, reducedMotion: "no-preference" },
      { name: "mobile", width: 390, height: 844, reducedMotion: "no-preference" }]) {
      const lctx = await browser.newContext({ viewport: { width: vp.width, height: vp.height }, reducedMotion: vp.reducedMotion });
      // Opens the page and waits until it has asked for the desk, which the gate holds.
      const open = async (hash = "") => {
        const release = holdDesk(), asked = deskHits(hub), pg = await lctx.newPage();
        pg.on("pageerror", (e) => errors.push(String(e)));
        await pg.goto(hub.url + hash);
        await pg.waitForFunction(() => document.getElementById("ro-line").textContent !== "Loading");
        for (let i = 0; i < 60 && deskHits(hub) === asked; i += 1) await pg.waitForTimeout(50);
        assert.ok(deskHits(hub) > asked, `${vp.name}: the page asked for the desk`);
        return { pg, release };
      };
      const jump = async (pg, href) => {
        if (vp.width < 960) await pg.click("#nav-toggle");
        await pg.click(`#site-nav a[href="${href}"]`);
        assert.equal(await text(pg, "#desk-count"), "", `${vp.name} ${href}: the click lands before the desk renders`);
      };
      for (const href of ["#method", "#connect", "#sponsors"]) {
        const { pg, release } = await open();
        await jump(pg, href);
        release(); await deskShown(pg); await settleScroll(pg);
        const r = await landing(pg, href);
        assert.ok(Math.abs(r.y - r.want) <= 2, `${vp.name} ${href}: lands where an anchor jump puts it after the desk renders (scrollY ${r.y}, want ${r.want})`);
        await pg.close();
      }
      {
        const { pg, release } = await open("#connect");
        await settleScroll(pg);
        release(); await deskShown(pg); await settleScroll(pg);
        const r = await landing(pg, "#connect");
        assert.ok(Math.abs(r.y - r.want) <= 2, `${vp.name} load with #connect: lands where an anchor jump puts it (scrollY ${r.y}, want ${r.want})`);
        await pg.close();
      }
      {
        // The visitor wheels after the jump: what they look at stays put. Chrome's scroll anchoring may change
        // scrollY as the desk grows above, so the check is the section's place on screen, not scrollY.
        const { pg, release } = await open();
        await jump(pg, "#connect");
        await settleScroll(pg);
        await pg.mouse.move(vp.width / 2, vp.height / 2);
        await pg.mouse.wheel(0, 400);
        await settleScroll(pg);
        const before = await landing(pg, "#connect");
        release(); await deskShown(pg); await settleScroll(pg);
        const after = await landing(pg, "#connect");
        assert.ok(Math.abs(after.top - before.top) <= 2, `${vp.name}: a visitor who scrolled after the jump is not moved (#connect at ${before.top}px, then ${after.top}px)`);
        await pg.close();
      }
      {
        const { pg, release } = await open();
        release(); await deskShown(pg); await settleScroll(pg);
        assert.equal(await pg.evaluate(() => scrollY), 0, `${vp.name}: no hash, no scroll when the desk renders`);
        await pg.close();
      }
      await lctx.close();
    }

    // Case 18: the desk footer holds one 61px row at 390 and 320 in each real state: Show all with the count, the retry
    // notice alone (desk down from the start), and a failed refetch after more than 8 units loaded (button plus notice).
    for (const width of [390, 320]) {
      const fctx = await browser.newContext({ viewport: { width, height: 844 } });
      const footH = (pg) => pg.$eval(".desk-foot", (f) => Math.round(f.getBoundingClientRect().height));
      const notice = (pg) => pg.waitForFunction(() => /^Desk offline/.test(document.getElementById("desk-count").textContent));
      hub.feed = FIX("loaded"); hub.deskUp = false; hub.extraUnits = [];
      const down = await fctx.newPage();
      down.on("pageerror", (e) => errors.push(String(e)));
      await down.goto(hub.url); await notice(down);
      const noticeOnly = await footH(down);
      await down.close();
      hub.deskUp = true;
      const pg = await fctx.newPage();
      pg.on("pageerror", (e) => errors.push(String(e)));
      await pg.goto(hub.url); await deskShown(pg);
      assert.equal(await pg.$eval("#more", (m) => m.hidden), false, `${width}: Show all is up with 40 units`);
      const buttonOnly = await footH(pg);
      hub.deskUp = false;
      hub.push({ ...FIX("loaded"), desk_summary: { open: 38, leased: 2 } });
      await notice(pg);
      const both = await footH(pg);
      assert.equal(await pg.$eval("#more", (m) => m.hidden), false, `${width}: Show all stays usable while the retry notice shows`);
      await pg.close();
      await fctx.close();
      hub.deskUp = true;
      for (const [state, hgt] of Object.entries({ buttonOnly, noticeOnly, both })) {
        assert.ok(hgt <= 61, `${width}: desk footer stays one 61px row (${state} is ${hgt}px)`);
      }
    }

    assert.deepEqual(errors, []);
    if (shotsDir) {
      for (const name of ["empty", "loaded", "live-today", "forward-grouped"]) await shoot(browser, hub, name, shotsDir);
      console.log(`screenshots in ${shotsDir}`);
    }
    console.log("site browser test: 18 cases passed");
  } finally {
    await browser.close();
    hub.close();
  }
}

async function shoot(browser, hub, name, dir) {
  hub.feed = FIX(name);
  hub.deskUp = Boolean(hub.feed._desk);
  fs.mkdirSync(dir, { recursive: true });
  for (const width of [390, 1280]) {
    const page = await browser.newPage({ viewport: { width, height: width === 390 ? 844 : 800 }, deviceScaleFactor: 1 });
    await page.goto(hub.url);
    const want = hub.feed.sample ? "lower bound" : "Sample not drawn yet";
    await page.waitForFunction((w) => document.getElementById("ro-line").textContent.includes(w), want);
    await page.waitForTimeout(1000);
    await page.screenshot({ path: path.join(dir, `${name}-${width}.png`), fullPage: true });
    await page.close();
  }
}

main().catch((e) => { console.error(e); process.exit(1); });
