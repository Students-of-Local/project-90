---
name: mfg-dpp-recycled-mass-balance
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Multi-level BOM + supplier PCR/PIR % certs to Product Passport mass balance | `mfg-dpp-recycled-mass-balance` |
| Hole depth, drill point angle & thread pitch to breakthrough & G84 tap feed | `mfg-drill-peck-rigid-tap-calc` |
| 2D CAD DXF entity dump to open contour, zero-length & duplicate-line lint | `mfg-dxf-laser-contour-lint` |
| ECO redline BOM delta + serial cut-in ranges to effective assembly config | `mfg-eco-ecn-bom-effectivity` |
| Shop compressed-gas rack inventory coordinates to OSHA 20-ft oxygen-fuel QA | `mfg-gas-cylinder-20ft-segregate` |
| ASME Y14.5 true-position & MMC hole/pin measurements to bonus-tol pass/fail | `mfg-gdt-mmc-bonus-tolerance` |
| PCB Gerber RS-274X/X2 archive file list & headers to layer-stack completeness | `mfg-gerber-rs274x-layer-audit` |
| Subcontract plating/anodize POs + lot slips to OSP yield & billing tie-out | `mfg-outside-processing-osp-tie` |
| PCB layer dielectric Er/H, trace W/S & copper oz to target Z0/Zdiff check | `mfg-pcb-impedance-stackup-calc` |
| PCB panelization array dims + mouse-bite/V-score specs to SMT line DFM QA | `mfg-pcb-panel-vscore-fiducial` |
| Distributor PCN/PDN XML alerts + where-used BOM to impacted finished SKUs | `mfg-pcn-eol-affected-sku-map` |
| Finished-goods packaging BOM to inner-pack, master-case & label UOM check | `mfg-pkg-hierarchy-uom-audit` |
| 6-axis robot joint angles + DH link table to TCP pose & workspace reach QA | `mfg-robot-tcp-dh-kinematics` |
| Shaft torque, RPM & diameter to DIN 6885/ANSI B17.1 key shear & crush check | `mfg-shaft-keyway-din6885-calc` |
| Sheet-metal CAD feature list (thickness, holes, flanges) to DFM bend rules | `mfg-sheetmetal-dfm-feature-qa` |
| Job-shop queue (process time, due date) to EDD/SPT/CR dispatch & lateness | `mfg-shop-dispatch-edd-spt-seq` |
| Field failure & right-censored suspension hours to Weibull beta, eta & B10 | `mfg-weibull-b10-life-fit` |
| Weld pass logs (amps, volts, travel ipm, preheat) to kJ/in & AWS WPS audit | `mfg-weld-heat-input-wps-audit` |
| Shop-order operation move/scrap tickets to WIP yield & rework cost variance | `mfg-wip-yield-scrap-variance` |
| Wire-EDM die thickness, wire dia & skim passes to spark-gap offset & wire kg | `mfg-wire-edm-skim-offset-calc` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words from the title line into fields!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"req":"^1.2.0","tag":"d4"}}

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
