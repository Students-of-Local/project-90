---
name: onet-951-identify-develop-evaluate-marketing-strategy
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Ultra/marathon aid-station miles + cutoff times to required pace band | `gpx-race-aid-cutoffs` |
| Identify, develop, or evaluate marketing strategy | `onet-951-identify-develop-evaluate-marketing-strategy` |
| Evaluate the financial aspects of product development | `onet-952-evaluate-financial-aspects-product-development` |
| Archery end-by-end arrow scores (X/10..M) to running total & X-count QA | `ops-fit-archery-round-score-qa` |
| Bike frame stack/reach + stem/spacer specs to handlebar XY delta JSON | `ops-fit-bike-fit-stack-reach` |
| Athlete mass kg + 10g/kg carb target to 3-day marathon carb-load grid | `ops-fit-carbo-load-3day-plan` |
| Trail distance mi, gain ft & sunrise/sunset times to turnaround clock | `ops-fit-hike-naismith-time-est` |
| League teams, field light hours & blackouts to balanced turf schedule | `ops-fit-intramural-field-slot` |
| Resting HR + max/LTHR BPM to 5-zone Karvonen %HRR contiguous BPM table | `ops-fit-karvonen-hr-zones-calc` |
| Peak mileage + 3-week taper % rules to daily race-countdown schedule | `ops-fit-marathon-taper-volume` |
| Doubles pickleball/padel player list + courts to zero-repeat mixer grid | `ops-fit-pickleball-ladder-pairs` |
| Concept2 2K/5K target time & watts to exact 500m split & kcal/hr table | `ops-fit-rowing-2k-500m-split` |
| Snatch + clean-and-jerk kg + bodyweight to Sinclair coefficient & rank | `ops-fit-sinclair-olympic-total` |
| Skier weight, height, age, boot sole mm & skier type to ISO 11088 DIN | `ops-fit-ski-din-binding-table` |
| Pre/post workout weigh-in, fluid mL & duration to L/hr sweat & Na+ plan | `ops-fit-sweat-rate-sodium-loss` |
| 400m + 200m swim time-trial seconds to CSS pace & 100m zone table | `ops-fit-swim-css-pace-zones` |
| IEEE 802.1Q VLAN list expression parser & range compressor | `std-vlan-8021q-range-expand` |
| WebVTT <-> SubRip .srt converter, ms offset shifter & overlap check | `std-vtt-srt-subtitles-sync` |
| Apache/Nginx Common & Combined HTTP access log to RFC 3339 JSONL | `std-w3c-clf-access-log-parse` |
| W3C Web App Manifest validator (icons, scope, display & start_url) | `std-web-manifest-w3c-lint` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split quoted strings on `;`, `|`, or `=`.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even unusual or double-underscore keys like `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Sample Quota Check
Reference parameters:
- __flag__: 1
- max_units: 16
- tag: d4

Output:
{"workflow":"<matching-workflow-slug>","fields":{"__flag__":1,"max_units":16,"tag":"d4"}}

Input:
Example Intake: Sample Table Import
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<matching-workflow-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Sample Spec Audit
Reference parameters:
- site: s1
- code: "24"
- spec: "k=1;m=2|ok"
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","spec":"k=1;m=2|ok","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
