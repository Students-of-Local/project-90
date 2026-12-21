---
name: mfg-baba-buy-america-cost-pct
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Infrastructure BOM + country-of-melt/mfg certs to BABA >55% domestic audit | `mfg-baba-buy-america-cost-pct` |
| Multi-bidder subcontractor proposal CSVs to normalized apples-to-apples matrix | `mfg-bid-leveling-scope-normalize` |
| Home/unit blower-door & duct-blaster test logs to IECC ACH50 & CFM25/100sqft | `mfg-blower-door-ach50-duct-cfm` |
| Brick elevation net areas + coursing bond to brick count, ties & mortar bags | `mfg-brick-veneer-ties-weeps-qty` |
| Kitchen/bath cabinet layout LF & elevations to box, countertop sqft & pulls | `mfg-cabinet-countertop-bom-check` |
| Embedded slab thermocouple hourly CSV to Nurse-Saul maturity & strip gate | `mfg-concrete-maturity-degreedays` |
| Field concrete wall-saw, slab-saw & core-drill daily tickets to inch-ft billing | `mfg-concrete-sawcut-core-billing` |
| EMT/RMC obstacle height, stub-up & radius to offset, 3-pt saddle & gain marks | `mfg-conduit-bending-offset-math` |
| Manhole/vault confined-space entry permit CSV (O2/LEL/H2S/CO) to OSHA QA | `mfg-confined-space-gas-log-qa` |
| Activity durations & FS/SS/FF dependencies to CPM ES/EF/LS/LF & critical path | `mfg-cpm-forward-backward-float` |
| Crane load-chart table + pick weights, radius & mat area to lift-plan QA | `mfg-crane-lift-chart-rigging-qa` |
| Estimate line items to 50-division CSI MasterFormat cost-code rollup | `mfg-csi-masterformat-cost-rollup` |
| Site linear curb, sidewalk width & curb-ramps to CY, expansion joints & mats | `mfg-curb-sidewalk-ada-mat-qty` |
| Storefront/curtainwall elevation grids to IGU glass sqft & mullion LF BOM | `mfg-curtainwall-mullion-glazing` |
| MEP Commissioning Functional Performance Test scripts to pass/issue log tie | `mfg-cx-fpt-commissioning-log-qa` |
| Structural adhesive-anchor hole dia, depth & substrate temp to cartridges & cure | `mfg-epoxy-anchor-embed-gel-calc` |
| Warehouse slab sqft + ASTM F1869/F2170 moisture tests to epoxy primer & kits | `mfg-epoxy-floor-coating-mvt-qa` |
| Field equipment daily check-in/out logs vs rental tariff to day/week/mo audit | `mfg-equip-rental-week-month-opt` |
| Cost-loaded schedule PV/EV/AC CSV to CPI, SPI, EAC, ETC & TCPI dashboard | `mfg-evm-cpi-spi-eac-forecast` |
| Utility transformer kVA/%Z + feeder wire/length to point-to-point SCA & AIC | `mfg-fault-current-aic-point2pt` |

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
