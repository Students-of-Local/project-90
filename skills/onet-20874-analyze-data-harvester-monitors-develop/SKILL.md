---
name: onet-20874-analyze-data-harvester-monitors-develop
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Analyze data from harvester monitors to develop yield maps | `onet-20874-analyze-data-harvester-monitors-develop` |
| Analyze geospatial data to determine agricultural implications of factors such as soil quality, terrain | `onet-20875-analyze-geospatial-data-agricultural-implications` |
| Prepare reports in graphical or tabular form, summarizing field productivity or profitability | `onet-20876-prepare-reports-graphical-tabular-form` |
| Monitor and analyze data from processes and experiments | `onet-20955-monitor-analyze-data-experiments` |
| Prepare technical reports of findings or recommendations, based on synthesized analyses of test results | `onet-20956-prepare-technical-reports-findings-recommendation` |
| Interpret data from traffic modeling software, geographic information systems, or associated databases | `onet-20976-interpret-data-traffic-modeling-software` |
| Evaluate transportation project needs or costs | `onet-20978-evaluate-transportation-project-needs-costs` |
| Prepare necessary documents to obtain planned project approvals or permits | `onet-20979-prepare-documents-obtain-planned-project` |
| Write reports or proposals related to photonics research or development projects | `onet-21055-write-reports-proposals-photonics-research` |
| Document photonics system or component design processes, including objectives, issues, or outcomes | `onet-21056-document-photonics-component-design-objectives` |
| Develop computer programs to collect meteorological data or to present meteorological information | `onet-21104-develop-computer-programs-collect-meteorological` |
| Analyze incident data to identify trends in injuries, illnesses, accidents, or other hazards | `onet-21142-analyze-incident-data-identify-trends` |
| Review environmental, historical, or technical reports and publications for accuracy | `onet-21176-review-environmental-historical-technical-reports` |
| Design or conduct follow-up experimentation, based on generated data, to meet established process objectives | `onet-21846-design-conduct-follow-experimentation-generated` |
| Develop statistical models or simulations, using statistical or modeling software | `onet-21851-develop-statistical-models-simulations-statistica` |
| Maintain databases of experiment characteristics or results | `onet-21853-maintain-databases-experiment-characteristics-res` |
| Prepare project plans for equipment or facility improvements | `onet-21855-prepare-project-plans-equipment-facility` |
| Prepare technical reports, data summary documents, or research articles for scientific publication | `onet-21856-prepare-technical-reports-data-summary` |
| Report or review findings from accident investigations, facilities inspections, or environmental testing | `onet-21866-report-review-findings-accident-investigations` |
| Review plans and specifications for construction of new machinery or equipment | `onet-21870-review-plans-specifications-construction-new` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words or symbols (`+`, `&`, `/`) from the title line into fields — if a memo has 1 bullet, `"fields"` has ONLY 1 key; if `(empty submission)`, `"fields"` is `{}`!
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
