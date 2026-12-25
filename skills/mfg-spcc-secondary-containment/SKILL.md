---
name: mfg-spcc-secondary-containment
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Aboveground oil-tank farm capacities + dike LxWxH & displacement to 40 CFR 112 | `mfg-spcc-secondary-containment` |
| Yield goal + legume history, manure N & irrigation NO3 ppm to net side-dress N | `mfg-split-nitrogen-credit-budget` |
| Boom sprayer speed MPH, nozzle spacing & catch-cup mL/min to actual GPA | `mfg-sprayer-nozzle-gpa-cal-check` |
| EPA Method 5/29 stack traverse pitot dP, nozzle & dry-gas meter to % isokinetic | `mfg-stack-method5-isokinetic-qa` |
| Stream restoration Wolman 100-pebble count & cross-section to D50/D84 & LWD | `mfg-stream-wolman-pebble-d50-lwd` |
| Used cooking oil tank receipts + lab MIU% & FFA% to net biodiesel feedstock $ | `mfg-uco-biodiesel-ffa-settlement` |
| Municipal arborist tree inventory CSV to canopy cover % & CTLA trunk value | `mfg-urban-tree-ctla-canopy-audit` |
| Wetland plot stratum % cover & WIS (OBL/FACW/FAC/UPL) to USACE 50/20 & PI QA | `mfg-usace-wetland-5020-dominance` |
| USDA CRP contract tracts, rental $/acre & MCM activities to compliance tie | `mfg-usda-crp-midcontract-audit` |
| Field input logs, prohibited-substance dates & buffer maps to USDA NOP QA | `mfg-usda-nop-organic-36mo-audit` |
| Gas-station/fleet UST daily stick-gauge, POS sales & deliveries to EPA SIR QA | `mfg-ust-sir-tank-reconcile-qa` |
| Animal ear-tag treatment logs + drug withdrawal days to safe market/milk gate | `mfg-vet-withdrawal-slaughter-qa` |
| Vineyard block Brix, pH, titratable acidity & berry weight CSV to harvest plan | `mfg-vineyard-brix-ta-potential` |
| Sub-slab soil-gas & indoor-air VOC ug/m3 CSV to EPA VISL attenuation screen | `mfg-visl-vapor-intrusion-rsl-qa` |
| Management-zone acreage & VRA fertilizer rates CSV to mass-balance blend | `mfg-vra-zone-prescription-balance` |
| Irrigation canal/well flowmeter totalizer CSV vs seasonal acre-ft permit | `mfg-water-right-acreft-meter-tie` |
| Potable storage tank hourly SCADA level & Cl2 residual CSV to water-age & min | `mfg-water-tank-turnover-cl2-qa` |
| Ag well static/pumping depth & GPM telemetry CSV to specific-capacity trend | `mfg-well-drawdown-specific-cap` |
| Whole Effluent Toxicity dilution survival/repro CSV to NOEC, LC50 & TUc | `mfg-wet-bioassay-lc50-tuc-audit` |
| Camera-trap / point-count transect survey CSV to CPUE, Shannon H' & richness | `mfg-wildlife-transect-cpue-index` |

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
