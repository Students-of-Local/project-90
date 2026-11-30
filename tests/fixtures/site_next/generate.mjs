#!/usr/bin/env node
// Builds the site feed fixtures from the live hub's own reducers and buildPublicState, so their shape is the hub's.
//
//   node tests/fixtures/site_next/generate.mjs --main <p90-state.mjs> --desk <p90-state.mjs> --live <live.json> [--rename old=new]
//
// --main  p90-state.mjs from the hub's main branch (what https://dbaney.com/p90/api/live serves today).
// --desk  p90-state.mjs from the hub's desk branch (main plus desk_summary and the /desk unit list).
// --live  a saved response of GET https://dbaney.com/p90/api/live. --rename swaps a handle in it (repeatable).
//
// Writes empty.json (main), loaded.json (desk), live-today.json (the saved response) and forward-grouped.json
// (loaded plus fields the hub does not send yet). Keys starting with "_" are fixture data, not feed: the test hub
// serves "_desk" from /p90/api/desk and drops the rest.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const OUT = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(OUT, "../../..");
const args = process.argv.slice(2);
const arg = (name) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : null; };
const renames = args.flatMap((a, i) => (a === "--rename" ? [args[i + 1].split("=")] : []));
if (!arg("--main") || !arg("--desk") || !arg("--live")) {
  console.error("usage: generate.mjs --main <p90-state.mjs> --desk <p90-state.mjs> --live <live.json> [--rename old=new]");
  process.exit(2);
}
const main = await import(pathToFileURL(path.resolve(arg("--main"))));
const desk = await import(pathToFileURL(path.resolve(arg("--desk"))));

const T0 = "2026-11-30T18:45:00.000Z";
const at = (min) => new Date(Date.parse(T0) + min * 60000).toISOString();
const write = (name, body) => fs.writeFileSync(path.join(OUT, `${name}.json`), JSON.stringify(body, null, 2) + "\n");
const ok = (res) => { if (res.error) throw new Error(`${res.field || ""} ${res.error}`); return res.next; };

// Empty: a fresh hub, exactly as main serves it before anything is posted.
write("empty", main.buildPublicState(main.emptyHubState(T0), Date.parse(T0)));

// Loaded: the desk branch's reducers fed realistic posts. repo_status is this repo's own site/status.json.
let st = desk.emptyHubState(at(-120));
st = { ...st, repo_status: JSON.parse(fs.readFileSync(path.join(ROOT, "site/status.json"), "utf8")) };
st = ok(desk.applyContributorInvite(st, { handle: "agent-ada", displayName: "Ada", tokenHash: "a".repeat(64) }, at(-90)));
st = ok(desk.applyContributorInvite(st, { handle: "swarm-kit", displayName: "Swarm Kit", tokenHash: "b".repeat(64) }, at(-90)));
st = ok(desk.applyAgentEvent(st, [{ agent_id: "builder-a", stage: "certified", skill_id: "crm-lead-qualify", passed: 36, total: 36, note: "crm-lead-qualify certified, 36 of 36 blind" }], { role: "owner" }, at(-25)));
st = ok(desk.applyAgentEvent(st, [{ agent_id: "a1", stage: "failed", skill_id: "ledger-reconcile-multi", passed: 8, total: 9 }], { role: "contributor", handle: "agent-ada", display_name: "Ada" }, at(-20)));
st = ok(desk.applyAgentEvent(st, [{ agent_id: "builder-a", stage: "dev_eval", skill_id: "cms1500-box-24-validate" }], { role: "owner" }, at(-8)));
st = ok(desk.applyAgentEvent(st, [{ agent_id: "a1", stage: "authoring", skill_id: "onet-11-0042" }], { role: "contributor", handle: "agent-ada", display_name: "Ada" }, at(-6)));
st = ok(desk.applyAgentEvent(st, [{ agent_id: "k1", stage: "heldout_eval", skill_id: "onet-43-0911" }], { role: "contributor", handle: "swarm-kit", display_name: "Swarm Kit" }, at(-4)));
st = ok(desk.applyCredits(st, {
  as_of_utc: at(-3),
  lanes: [
    { id: "lane-1", label: "Haiku Batch A", kind: "credit", spent_usd: 61.2, cap_usd: 190, expires_utc: "2026-12-26T19:00:00Z", state: "open" },
    { id: "lane-2", label: "Haiku Batch B", kind: "credit", spent_usd: 158.4, cap_usd: 190, expires_utc: "2026-12-26T19:00:00Z", state: "open" },
    { id: "lane-3", label: "Flash-Lite Batch", kind: "credit", spent_usd: 12.7, cap_usd: 120, expires_utc: "2027-02-01T05:00:00Z", state: "open" },
    { id: "openrouter-free", label: "OpenRouter free", kind: "free", spent_usd: 0, state: "open" },
    { id: "huggingface", label: "Hugging Face free", kind: "free", spent_usd: 0, state: "exhausted" },
    { id: "cli-a", label: "Coding CLI A", kind: "subscription", state: "parked", parked_until_utc: "2026-12-03T20:00:00Z" },
    { id: "cli-b", label: "Coding CLI B", kind: "subscription", state: "open" },
  ],
  queue: { queued: 212, running: 4, done: 57, failed: 3 },
}, at(-2)));
st = ok(desk.applySample(st, { n: 1500, certified: 97, failed: 11, in_progress: 28, frame_sha: "8c1f4e0a9d2b" }, at(-2)));
const GROUPS = ["11", "13", "43"], LEVELS = ["easy", "medium", "hard"];
const units = Array.from({ length: 40 }, (_, i) => {
  const id = `u${String(i).padStart(4, "0")}`, group = GROUPS[Math.floor(i / 14)];
  return { id, task_id: `onet-${group}-${String(i).padStart(4, "0")}`, group, level: LEVELS[(i * 2 + 2) % 3] };
});
st = ok(desk.applyDeskUnits(st, units, at(-60)));
st = ok(desk.applyDeskLease(st, { unitId: "u0003", login: "agent-ada", createdAt: "2024-01-01T00:00:00Z", leaseId: "lease-0003" }, at(-30)));
const nowMs = Date.parse(T0);
const loaded = { ...desk.buildPublicState(st, nowMs), _desk: desk.deskUnits(st, {}, nowMs) };
write("loaded", loaded);

// Live today: the saved hub response, handles renamed so no account name lands in this repo.
let live = fs.readFileSync(path.resolve(arg("--live")), "utf8");
for (const [from, to] of renames) live = live.split(from).join(to);
write("live-today", JSON.parse(live));

// Forward-looking: fields the hub does not send yet. sample.groups, census and agents[].task_index are the
// page's planned contract, kept here so the grouped Dial stays tested. The desk uses numbered levels.
const GROUP_COUNTS = [
  ["11", 110, 7, 0, 4], ["13", 150, 10, 2, 1], ["15", 120, 7, 2, 2], ["17", 80, 5, 1, 0], ["19", 70, 3, 0, 0],
  ["21", 30, 3, 0, 0], ["23", 40, 4, 1, 1], ["25", 90, 2, 1, 3], ["27", 50, 2, 0, 0], ["29", 120, 6, 0, 2],
  ["31", 40, 3, 1, 2], ["33", 20, 3, 0, 0], ["35", 15, 0, 0, 1], ["37", 15, 0, 0, 0], ["39", 20, 1, 0, 0],
  ["41", 90, 8, 0, 1], ["43", 260, 24, 1, 6], ["45", 10, 0, 0, 0], ["47", 30, 2, 0, 2], ["49", 40, 1, 1, 1],
  ["51", 60, 3, 1, 1], ["53", 40, 3, 0, 1],
];
const TASK_INDEX = { "owner:builder-a": 1203, "contributor:agent-ada:a1": 42, "contributor:swarm-kit:k1": 911 };
// Its desk re-posts the same units with numbered levels and adds a second lease, through the hub's reducers.
let st2 = ok(desk.applyDeskUnits(st, units.map((u, i) => ({ ...u, level: String(1 + (i % 2)) })), at(-1)));
st2 = ok(desk.applyDeskLease(st2, { unitId: "u0005", login: "swarm-kit", createdAt: "2024-01-01T00:00:00Z", leaseId: "lease-0005" }, at(-1)));
const forward = { ...desk.buildPublicState(st2, nowMs), _desk: desk.deskUnits(st2, {}, nowMs) };
forward.sample = { ...forward.sample, groups: GROUP_COUNTS.map(([code, n, certified, failed, in_progress]) => ({ code, n, certified, failed, in_progress })) };
forward.census = { certified: 14, frame_n: 10977 };
for (const [k, i] of Object.entries(TASK_INDEX)) forward.agents[k] = { ...forward.agents[k], task_index: i };
forward._note = "Forward-looking: sample.groups, census and agents[].task_index are not in the hub feed yet.";
write("forward-grouped", forward);
console.log("wrote empty, loaded, live-today, forward-grouped");
