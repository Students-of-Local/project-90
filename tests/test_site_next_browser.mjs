#!/usr/bin/env node
// Browser test for site/next/: serves site/ under /p90/ with a fixture hub (live, desk, WebSocket) and drives the page.
// --write-screenshots saves full-page shots to tests/screenshots/next/. --serve keeps the preview server up.
import assert from "node:assert/strict";
import crypto from "node:crypto";
import fs from "node:fs";
import http from "node:http";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const SITE = path.join(ROOT, "site");
const FIX = (name) => JSON.parse(fs.readFileSync(path.join(ROOT, "tests/fixtures/site_next", `${name}.json`), "utf8"));
const SHOTS = path.join(ROOT, "tests/screenshots/next");
const MIME = { ".html": "text/html; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png", ".json": "application/json" };

// A fixture hub: GET /p90/api/live and /p90/api/desk serve hub.feed; /p90/api/ws speaks the hub's {type:"state"} frames.
function startHub() {
  const hub = { feed: FIX("empty"), sockets: new Set(), wsEnabled: true, hits: [] };
  const server = http.createServer((req, res) => {
    const url = new URL(req.url, "http://x");
    hub.hits.push(url.pathname);
    const json = (body) => { res.writeHead(200, { "Content-Type": MIME[".json"], "Cache-Control": "no-store" }); res.end(JSON.stringify(body)); };
    if (url.pathname === "/p90/api/live") { const { _desk, ...feed } = hub.feed; return json(feed); }
    if (url.pathname === "/p90/api/desk") return json({ ok: true, units: hub.feed._desk || [] });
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
    const { _desk, ...state } = feed;
    const body = Buffer.from(JSON.stringify({ type: "state", state }));
    const head = body.length < 126 ? Buffer.from([0x81, body.length])
      : body.length < 65536 ? Buffer.from([0x81, 126, body.length >> 8, body.length & 255])
      : Buffer.concat([Buffer.from([0x81, 127]), (() => { const b = Buffer.alloc(8); b.writeBigUInt64BE(BigInt(body.length)); return b; })()]);
    for (const s of hub.sockets) s.write(Buffer.concat([head, body]));
  };
  return new Promise((resolve) => server.listen(Number(process.env.PORT || 0), "127.0.0.1", () => {
    hub.url = `http://127.0.0.1:${server.address().port}/p90/next/`;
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

async function main() {
  const hub = await startHub();
  const serve = process.argv.indexOf("--serve");
  if (serve >= 0) { hub.feed = FIX(process.argv[serve + 1] || "loaded"); console.log(`Preview at ${hub.url}`); return; }
  const writeShots = process.argv.includes("--write-screenshots");
  const browser = await launch();
  try {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    await ctx.grantPermissions(["clipboard-read", "clipboard-write"], { origin: new URL(hub.url).origin });
    const page = await ctx.newPage();
    const errors = [];
    page.on("pageerror", (e) => errors.push(String(e)));

    // Case 1: empty hub. All 1,500 ticks gray, center says the sample is not drawn, empty states read plainly.
    await page.goto(hub.url);
    await page.waitForFunction(() => document.getElementById("ro-line").textContent === "Sample not drawn yet");
    assert.equal(await tickCount(page, "t-un"), 1500);
    assert.equal(await tickCount(page, "t-ce"), 0);
    assert.equal(await text(page, "#ro-big"), "");
    assert.match(await text(page, "#results"), /Pending/);
    assert.match(await text(page, "#results"), /Blind trials\d[\d,]*0 failures/);
    assert.equal(await page.$eval("#census", (e) => e.hidden), true);
    assert.equal(await text(page, "#lanes"), "No credit report yet.");
    assert.equal(await text(page, "#names"), "No sponsors yet.");
    assert.equal(await text(page, "#sponsors .fine"), "Paid listing. Not tax-deductible.");
    assert.match(await text(page, "#units"), /No open units yet/);
    assert.equal(await page.$eval("#groups", (e) => e.hidden), true);
    assert.equal(await page.$$eval("input", (els) => els.length), 0, "the page collects no tokens or other input");
    assert.ok(hub.hits.includes("/p90/api/live"), "first paint comes from /p90/api/live");
    if (writeShots) await shoot(browser, hub, "empty");

    // Case 2: a WebSocket delta loads the hub-shaped sample. Ticks color in order, the census line appears.
    hub.push(FIX("loaded"));
    await page.waitForFunction(() => document.getElementById("ro-big").textContent === "5.3%");
    assert.equal(await tickCount(page, "t-ce"), 97);
    assert.equal(await tickCount(page, "t-ip"), 28);
    assert.equal(await tickCount(page, "t-fa"), 11);
    assert.equal(await tickCount(page, "t-un"), 1364);
    assert.ok(await page.$("#dial path.t-flash"), "changed ticks flash once");
    assert.equal(await text(page, "#ro-sub"), "108 of 1,500 tested");
    assert.equal(await text(page, "#census"), "Census: 14 of 10,977 in-frame tasks");
    assert.equal(await page.$$eval("#lanes li.lane", (els) => els.length), 7);
    assert.match(await text(page, "#lanes"), /Near cap, 83% used/);
    assert.match(await text(page, "#live-meta"), /ordered by state/);
    assert.equal(await page.$$eval("#dial .ag-dot", (els) => els.length), 0, "no agent markers without a task index");
    await page.waitForFunction(() => document.querySelectorAll("#units li").length === 8);
    assert.equal(await page.$$eval("#units button[data-unit]", (els) => els.length), 7, "the leased unit shows no lease button");
    assert.match(await text(page, "#units"), /u0003.*Leased until/);
    assert.match(await text(page, "#desk-count"), /Showing 8 of 40 units/);

    // Case 3: Lease for my agent copies a prompt with the unit id and the exact API call, token from the agent's env.
    await page.click('#units button[data-unit="u0000"]');
    await page.waitForFunction(() => /copied/.test(document.getElementById("lease-status").textContent));
    const copied = await page.evaluate(() => navigator.clipboard.readText());
    assert.match(copied, /Lease unit u0000/);
    assert.ok(copied.includes(`curl -sS -X POST ${new URL(hub.url).origin}/p90/api/desk/lease`));
    assert.match(copied, /\\"unit_id\\": \\"u0000\\", \\"github_token\\": \\"\$GITHUB_TOKEN\\"/);
    assert.equal(await text(page, "#prompt"), copied);

    // Case 4: per-group counts and agent task indexes, when the feed carries them.
    hub.push(FIX("grouped"));
    await page.waitForFunction(() => !document.getElementById("groups").hidden);
    assert.equal(await page.$$eval("#group-rows tr", (els) => els.length), 22);
    assert.equal(await page.$$eval("#dial .ag-dot", (els) => els.length), 3);
    assert.equal(await tickCount(page, "t-ce"), 97);
    if (writeShots) { await shoot(browser, hub, "loaded"); await shoot(browser, hub, "grouped"); }

    // Case 5: with the socket refused, the page still loads from the poll endpoint.
    hub.wsEnabled = false;
    hub.feed = FIX("loaded");
    const p2 = await ctx.newPage();
    await p2.goto(hub.url);
    await p2.waitForFunction(() => document.getElementById("ro-big").textContent === "5.3%");
    await p2.close();

    assert.deepEqual(errors, []);
    console.log("site/next browser test: 5 cases passed");
  } finally {
    await browser.close();
    hub.close();
  }
}

async function shoot(browser, hub, name) {
  const keep = hub.feed;
  hub.feed = FIX(name);
  fs.mkdirSync(SHOTS, { recursive: true });
  for (const width of [390, 1280]) {
    const page = await browser.newPage({ viewport: { width, height: width === 390 ? 844 : 800 }, deviceScaleFactor: 1 });
    await page.goto(hub.url);
    const want = name === "empty" ? "Sample not drawn yet" : "lower bound";
    await page.waitForFunction((w) => document.getElementById("ro-line").textContent.includes(w), want);
    await page.waitForTimeout(1000);
    await page.screenshot({ path: path.join(SHOTS, `${name}-${width}.png`), fullPage: true });
    await page.close();
  }
  hub.feed = keep;
}

main().catch((e) => { console.error(e); process.exit(1); });
