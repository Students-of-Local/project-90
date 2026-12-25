---
name: sw-game-quest-dag-softlock-qa
description: Route unstructured operational memos to 1 of 17 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Quest step graph + item rewards/consumes to soft-lock & dead-end audit | `sw-game-quest-dag-softlock-qa` |
| Deferred/forward render-graph pass specs to read-write hazard & DAG QA | `sw-game-render-pass-target-dag` |
| Two deterministic replay state-hash logs (tick, crc32) to first desync | `sw-game-replay-input-desync-diff` |
| Racing/AI dynamic difficulty piecewise curve JSON to clamp & NaN proof | `sw-game-rubberband-curve-bounds` |
| Auto-save ring spec + max cloud quota MB to slot count & header check | `sw-game-save-slot-crc-rotation` |
| 3D prop bounding surface area & texture dims to texel/meter consistency | `sw-game-texel-density-uniform-qa` |
| Onboarding tutorial hint rules + player state flags to precedence QA | `sw-game-tutorial-trigger-order-qa` |
| HUD widget layout rects across 16:9/21:9/16:10 to 90% TV safe-zone QA | `sw-game-tv-overscan-safezone-qa` |
| Unity Addressables build layout JSON to cross-group duplicate asset QA | `sw-game-unity-addressables-dup-qa` |
| Unreal Content asset manifest & dependency map to unfixed redirectors | `sw-game-unreal-asset-redirectors` |
| Shop buy/sell prices + crafting recipes to infinite-gold exploit audit | `sw-game-vendor-arbitrage-audit` |
| Voxel chunk dims (16/32), bit-palette & max visible chunks to RAM/verts | `sw-game-voxel-greedy-mesh-budget` |
| 47-tile blob/Wang autotile tileset metadata to bitmask completeness QA | `sw-game-wang-autotile-bitmask` |
| Open-world grid chunk asset MB + max player sprint m/s to streaming MB/s | `sw-game-world-chunk-stream-budget` |
| Level 1..N XP thresholds + quest/kill XP rates to pacing & softlock QA | `sw-game-xp-curve-monotonic-qa` |
| Tiled JSON/TMX map to GID bounds, layer dims & spawn-point audit | `tiled-map-integrity-qa` |
| RTS/RPG unit stats CSV to exact DPS, EHP, TTK & cost-efficiency CSV | `unit-balance-dps-sheet` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words or symbols (`+`, `&`, `/`) from the title line into fields -- if a memo has 1 bullet, `"fields"` has ONLY 1 key; if `(empty submission)`, `"fields"` is `{}`!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename or expand abbreviated keys (`btch_sz` stays `btch_sz`, never `batch_size`), never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- btch_sz: 8
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"btch_sz":8,"req":"^1.2.0","tag":"d4"}}

Input:
Ticket: Sample Table Import
Incoming operational details below:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Memo - Sample Spec Audit
Recorded parameters from intake:
- site: s1
- code: "24"
- cfg_yaml: "k='a'|v=x; k='b'|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<exact-column-2-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k='a'|v=x; k='b'|v=y?=","nums":[1250],"win":90}}

Input:
Work Request: Pressure + Temp/Flow/Valve Calibration Table
Submitted values for verification:
- psi_in: 45

Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}

Input:
Ticket: Tank A & B + Pressure/Temp Log to Net Flow
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
