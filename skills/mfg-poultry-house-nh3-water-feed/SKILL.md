---
name: mfg-poultry-house-nh3-water-feed
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Broiler house daily mortality, water gal, feed lbs & NH3 ppm to flock QA | `mfg-poultry-house-nh3-water-feed` |
| Hourly fire-weather forecast (T, RH, wind, 10h fuel, mixing ht) to Rx burn QA | `mfg-prescribed-burn-rx-window-qa` |
| Industrial user effluent heavy-metal/pH/FOG lab CSV to 40 CFR 403/433 limit | `mfg-pretreatment-siu-categorical` |
| USFS/BLM grazing allotment turnout/gather counts & AUM rate to lease tie-out | `mfg-public-lands-grazing-aum-bill` |
| E-waste R2v3/e-Stewards inbound disassembly & smelter settlement to mass tie | `mfg-r2v3-ewaste-downstream-mass` |
| Radon SSD sub-slab vacuum, fan CFM & post-mitigation CRM hourly CSV to <4 pCi | `mfg-radon-ssd-mitigation-log-qa` |
| Recirculating aquaculture biomass & feed kg/day to TAN, biofilter m2 & O2 | `mfg-ras-aquaculture-tan-biofilter` |
| Planted stand seedling row-spacing & Year-1/3 plot survival CSV to replant QA | `mfg-reforestation-survival-replant` |
| Forest stand TPA & quadratic mean diameter Dq to Reineke SDI & thin target | `mfg-reineke-sdi-stand-thinning` |
| Remediation excavation grid polygons, depth lifts & soil density to haul manifest | `mfg-remediation-soil-grid-tonnage` |
| Bunker/drive-over pile dims, forage DM% & herd intake to density & face rate | `mfg-silage-bunker-density-feedout` |
| Watershed SNOTEL SWE % normal CSV + reservoir storage to irrigation allotment | `mfg-snotel-swe-basin-allocation` |
| Soil layer AWC in/ft, root depth, MAD % & daily ETc to irrigation trigger date | `mfg-soil-awc-mad-irrig-trigger` |
| Lab soil-test CSV (pH, buffer pH, CEC, Ca/Mg/K) to CCE-adjusted lime tons/ac | `mfg-soil-cec-lime-buffer-ph` |
| Utility solar/wind site MW, concrete pads, steel piles & Cu cable to bond est | `mfg-solar-wind-decomm-bond-calc` |
| Monthly stack/fuel/solvent logs to rolling 12-month NOx, VOC, PM & HAP PTE | `mfg-title-v-rolling-12mo-pte` |
| Upstream river 7Q10 flow/conc + outfall effluent to TMDL mixing-zone conc | `mfg-tmdl-mixing-zone-mass-bal` |
| Recreation trail station grades, tread width & boardwalk spans to FS/ADA QA | `mfg-trail-ada-grade-culvert-audit` |
| Electrical substation transformer oil PCB ppm logs to TSCA 40 CFR 761 audit | `mfg-tsca-pcb-transformer-40cfr761` |
| Turf/forage height measurements, growth rate & weather to mowing/rest schedule | `mfg-turf-gdd-mow-paddock-rest` |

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
