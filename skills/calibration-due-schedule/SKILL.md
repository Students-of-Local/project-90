---
name: calibration-due-schedule
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Gage/instrument inventory CSV to out-of-cal & 30-day due schedule | `calibration-due-schedule` |
| Tool diameter, flutes, SFM & chipload to verified RPM & feedrate JSON | `cnc-feeds-speeds-check` |
| Bolt size, grade & lubrication spec to clamp-load & torque table JSON | `fastener-torque-table` |
| Part dimension chain CSV to worst-case & RSS tolerance stack-up JSON | `gdt-tolerance-stackup` |
| Metric/UNC/UNF tapped-hole list to 75% thread tap-drill & clearance table | `iso-thread-tap-drill-table` |
| Anodize/etch/passivate tank titration CSV to acid g/L & amp-hr dose plan | `mfg-anodize-bath-titration-log` |
| AS568 O-ring dash size + static/dynamic groove dims to squeeze & gland-fill % | `mfg-as568-oring-gland-calc` |
| AS9102 First Article Form 3 characteristics vs drawing balloons to FAI QA | `mfg-as9102-fai-balloon-tieout` |
| Composite autoclave vacuum-bag & thermocouple CSV to cure-spec audit | `mfg-autoclave-composite-cure-qa` |
| BOM + Approved Manufacturer List CSV to single-source & lifecycle risk log | `mfg-avl-aml-single-source-qa` |
| Finished production completions vs floor-stock counts to backflush variance | `mfg-backflush-floor-stock-audit` |
| Radial/axial bearing loads, RPM & dynamic C to ISO 281 L10h fatigue hours | `mfg-bearing-l10h-fatigue-life` |
| Cooling-tower/boiler makeup vs blowdown chemistry CSV to CoC & Langelier LSI | `mfg-boiler-cooling-lsi-cycles` |
| PCB BOM CSV vs Pick-and-Place CPL CSV to DNP & designator bijection audit | `mfg-bom-cpl-dnp-bijection-qa` |
| Multi-level BOM + routing labor/overhead rates to rolled-up SKU unit cost | `mfg-bom-std-cost-absorption` |
| Incoming lot sizes + AQL specs to Squeglia C=0 zero-acceptance sample size | `mfg-c0-zero-accept-sampling` |
| Cable tester continuity & Hi-Pot leakage CSV to pass/fail & serial log | `mfg-cable-hipot-continuity-qa` |
| Casting geometry V/A modulus + shrinkage % to Chvorinov riser sizing math | `mfg-casting-chvorinov-riser-calc` |
| Plant chiller log CSV (tonnage, kW, evap/cond temps) to kW/ton & fouling trend | `mfg-chiller-kwton-approach-qa` |
| Shaft/bore diameters + axial thrust load to DIN 471/472 retaining-ring check | `mfg-circlip-groove-thrust-qa` |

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
- cfg_yaml: k='a'|v=x; k='b'|v=y?=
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
