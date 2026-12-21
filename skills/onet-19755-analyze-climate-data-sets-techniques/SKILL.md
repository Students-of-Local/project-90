---
name: onet-19755-analyze-climate-data-sets-techniques
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Analyze climate data sets | `onet-19755-analyze-climate-data-sets-techniques` |
| Create visualizations to illustrate historical or future changes in the Earth's climate | `onet-19757-create-visualizations-illustrate-historical-futur` |
| Estimate or predict the effects of global warming over time for specific geographic regions | `onet-19758-estimate-predict-effects-global-warming` |
| Apply remote sensing data or techniques | `onet-19773-apply-remote-sensing-data-techniques` |
| Use remote sensing data for forest or carbon tracking activities to assess the impact of environmental change | `onet-19774-use-remote-sensing-data-forest` |
| Identify opportunities or develop plans for sustainability projects or programs to improve energy efficiency | `onet-19778-identify-opportunities-develop-plans-sustainabili` |
| Develop or implement site recycling or hazardous waste stream programs | `onet-19798-develop-implement-site-recycling-hazardous` |
| Collect data regarding potential hazards from new equipment or products linked to green practices | `onet-19813-collect-data-regarding-potential-hazards` |
| Collect data related to ecological or human health risks at brownfield sites | `onet-19814-collect-data-ecological-human-health` |
| Test or balance newly installed HVAC systems to determine whether indoor air quality standards are met | `onet-19817-test-balance-newly-installed-hvac` |
| Coordinate fuel cell engineering or test schedules with departments outside engineering, such as manufacturing | `onet-19947-coordinate-fuel-cell-engineering-test` |
| Evaluate the power output, system cost | `onet-19953-evaluate-power-output-cost-environmental` |
| Develop alternative energy investment scenarios to compare economic and environmental costs and benefits | `onet-19964-develop-alternative-energy-investment-scenarios` |
| Evaluate the effectiveness of industrial ecology programs, using statistical analysis and applications | `onet-19969-evaluate-effectiveness-industrial-ecology-program` |
| Develop programs or policy recommendations to achieve environmental goals in cost-effective ways | `onet-19984-develop-programs-policy-recommendations-achieve` |
| Assess the costs and benefits of various activities, policies | `onet-19985-assess-costs-benefits-various-policies` |
| Develop programs or policy recommendations to promote sustainability and sustainable development | `onet-19986-develop-programs-policy-recommendations-promote` |
| Prepare permit applications or review compliance with environmental permits | `onet-20033-prepare-permit-applications-review-compliance` |
| Conduct research on economic issues | `onet-20053-conduct-research-economic-issues-disseminate` |
| Conduct research to develop methodologies, instrumentation, and procedures for medical application | `onet-20200-conduct-research-develop-methodologies-instrument` |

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
