---
name: onet-7533-develop-modify-astronomy-programs-public
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Develop and modify astronomy-related programs for public presentation | `onet-7533-develop-modify-astronomy-programs-public` |
| Compile, analyze, and report data to explain economic phenomena and forecast market trends | `onet-7538-compile-analyze-report-data-explain` |
| Forecast production and consumption of renewable resources and supply, consumption | `onet-7543-forecast-production-consumption-renewable-resource` |
| Prepare and present summaries and analyses of survey data | `onet-7545-prepare-present-summaries-analyses-survey` |
| Analyze data from surveys, old records, or case studies, using statistical software | `onet-7547-analyze-data-surveys-old-records` |
| Analyze test results to classify products or compare results with standard tables | `onet-7581-analyze-test-results-classify-products` |
| Measure, test, or weigh bottles, cans, or other containers to ensure that hardness, strength | `onet-7585-measure-test-weigh-bottles-cans` |
| Enter data into computers to record characteristics of nuclear events or to locate coordinates of particles | `onet-7610-enter-data-computers-record-characteristics` |
| Prepare reports describing contamination tests, material or equipment decontaminated | `onet-7612-prepare-reports-describing-contamination-tests` |
| Develop models or computer simulations of human biobehavioral systems to obtain data | `onet-8973-develop-models-computer-simulations-human` |
| Identify or classify species of insects or allied forms, such as mites or spiders | `onet-9040-identify-classify-species-insects-allied` |
| Design or develop new equipment or methods for meteorological data collection, remote sensing | `onet-9083-design-develop-new-equipment-methods` |
| Test metals to determine conformance to specifications of mechanical strength, strength-weight ratio, ductility | `onet-9098-test-metals-conformance-specifications-mechanical` |
| Study and document quantities, distribution, disposition, and development of underground and surface waters | `onet-9100-study-document-quantities-distribution-disposition` |
| Measure and graph phenomena such as lake levels, stream flows, and changes in water volumes | `onet-9108-measure-graph-phenomena-lake-levels` |
| Surface temperature K & emissivity to Stefan-Boltzmann & Wien peak | `std-blackbody-planck-wien-calc` |
| Metric/SAE bolt grade, diameter & K-factor to clamp load & torque | `std-bolt-torque-preload-iso898` |
| Reagent % w/w, density & MW to exact stock mL dilution & osmolarity | `std-chemical-molarity-dilution` |
| sRGB / CIE XYZ / CIELAB L*a*b* converter & exact CIEDE2000 Delta-E | `std-cie-xyz-lab-deltae2000` |
| Column length, K-factor, I, A & Sy to slenderness KL/r & buckle load | `std-column-euler-johnson-buckle` |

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
