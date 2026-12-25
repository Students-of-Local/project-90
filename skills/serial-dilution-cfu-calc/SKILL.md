---
name: serial-dilution-cfu-calc
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Prepare occupational classifications, job descriptions, and salary scales | `onet-3356-prepare-occupational-classifications-job-descripti` |
| Prepare reports, such as organization and flow charts and career path reports | `onet-3358-prepare-reports-organization-flow-charts` |
| Analyze organizational, occupational | `onet-3364-analyze-organizational-occupational-industrial-dat` |
| Determine salvage value on total-loss vehicle | `onet-7250-salvage-value-total-loss-vehicle` |
| Prepare insurance forms to indicate repair cost estimates and recommendations | `onet-7251-prepare-insurance-forms-indicate-repair` |
| Perform administrative tasks, such as maintaining records and handling policy renewals | `onet-728-perform-administrative-tasks-maintaining-records` |
| Monitor, evaluate, or record training activities or program effectiveness | `onet-98-monitor-evaluate-record-training-program` |
| WireGuard home server + mobile peers to /32 & keepalive lint | `sec-wireguard-roadwarrior` |
| WLED strip LED count, voltage & mA/LED to PSU Amp & injection | `sec-wled-led-amp-budget` |
| Host RAM GB + hypervisor workload to zfs_arc_max modprobe cap | `sec-zfs-arc-memory-cap` |
| Zigbee mesh link-quality JSON to weak LQI & SPOF router map | `sec-zigbee-lqi-route-audit` |
| Zigbee2MQTT configuration.yaml to channel, pan_id & key audit | `sec-zigbee2mqtt-config-lint` |
| Z-Wave JS node export JSON to dead node, S0-vs-S2 & error card | `sec-zwave-js-node-health` |
| Multi-service homelab Docker Compose to port-collision & volume map | `selfhost-compose-audit` |
| Agar plate colony counts (30-300 TNTC/TFTC) to exact CFU/mL table | `serial-dilution-cfu-calc` |
| Time-of-use tariff table + appliance loads to cheapest kWh run windows | `smart-energy-schedule` |
| Panel Voc/Vmp/temp-coeff + cold-temp C + inverter limits to valid string | `solar-panel-string-sizing` |
| System quote, 30% tax credit, kWh offset & rate to exact payback year | `solar-payback-net-meter` |
| NUT/apcupsd UPS event logs to outage duration & battery-health JSON | `ups-power-log-rollup` |
| BCA protein conc (ug/uL) + target ug/lane to sample/buffer/water uL table | `western-blot-gel-load` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from one word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys or sample values from below unless that exact `- key:` line is in the incoming memo.
   - NEVER drop a bullet, invent a bullet from the title line (`+`, `&`, `/`), rename/expand abbreviated keys (`btch_sz` stays `btch_sz`), or misspell any letter of a key name. Copy every key name character-for-character (including `fields`, `fields_n`, `workflow`, `__flag__`).
   - If the incoming memo has N bullets, `"fields"` has ONLY those exact N keys.
   - Unquoted integers/decimals become bare JSON numbers (`8` -> `8`, `-5` -> `-5`, `3.14` -> `3.14`) and unquoted `true`/`false`/`null` become bare JSON booleans/`null`, even if the key name sounds like text.
   - Already-quoted strings in the memo (including `""`, `"   "`, `" hi "`, `"07"`, long colon-separated strings, CSV strings with `\n`, and strings containing `\t`) are ALREADY valid JSON string literals: copy ONE single pair of JSON quotes (`" hi "`, `"07"`). NEVER add a second pair of escaped quotes (`"\" hi \""`), NEVER double-escape `\n` to `\\n` or `\t` to `\\t`, NEVER trim leading/trailing spaces, and NEVER unquote `"07"` to `7`.
   - Do NOT auto-close unbalanced braces/brackets (`"Broken {brace"` stays `"Broken {brace"`), and do NOT fix typos or alter any inner punctuation (`'`, `"`, `^`, `~`, `=`, `?`, `,`, `/`, `|`, `;`).
   - `[...]` arrays (including arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: keep every object intact as ONE object (do NOT split keys into separate dicts) and never wrap an array in quotes.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Output ONLY compact single-line minified JSON starting with `{` and ending with `}`. No prose, no `<think>`, no markdown fences.

## Examples (format only, never copy these sample keys into real outputs)

Input:
Subject: Sample Blank & Quote Check
Please review and process the following request details:
- pad_line: " hi "
- empty_line: ""
- code: "07"
- raw_title: "Broken {brace"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"pad_line":" hi ","empty_line":"","code":"07","raw_title":"Broken {brace"}}

Input:
Ticket: Sample Array & Escape Import
Incoming operational details below:
- rows_csv: "k,v\n1,a\n2,b"
- tsv_list: ["A\tB"]
- items: [{"a":1,"b":"x","c":true}]

Output:
{"workflow":"<exact-column-2-slug>","fields":{"rows_csv":"k,v\n1,a\n2,b","tsv_list":["A\tB"],"items":[{"a":1,"b":"x","c":true}]}}

Input:
Memo - Sample Typed Field Intake
Recorded parameters from intake:
- opt_a: null
- list_text: ["x","y"]
- num_text: 42
- dec_text: 3.14
- btch_sz: 8

Output:
{"workflow":"<exact-column-2-slug>","fields":{"opt_a":null,"list_text":["x","y"],"num_text":42,"dec_text":3.14,"btch_sz":8}}

Input:
Ticket: Tank A & B + Pressure/Temp Log
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
