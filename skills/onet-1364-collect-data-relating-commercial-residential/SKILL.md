---
name: onet-1364-collect-data-relating-commercial-residential
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Collect data relating to commercial or residential development, population | `onet-1364-collect-data-relating-commercial-residential` |
| Conduct field surveys or study maps, graphs, diagrams, or other data to identify and correct power system problems | `onet-1365-conduct-field-surveys-study-maps` |
| Prepare, review, or update environmental investigation or recommendation reports | `onet-1366-prepare-review-update-environmental-investigation` |
| Monitor progress of environmental improvement programs | `onet-1370-monitor-progress-environmental-improvement-program` |
| Develop proposed project objectives and targets and report to management on progress in attaining them | `onet-1373-develop-proposed-project-objectives-targets` |
| Prepare hazardous waste manifests or land disposal restriction notifications | `onet-1383-prepare-hazardous-waste-manifests-land` |
| Develop, implement, or manage plans or programs related to conservation or management of natural resources | `onet-1387-develop-implement-manage-plans-programs` |
| Develop manufacturing methods, labor utilization standards | `onet-1392-develop-manufacturing-methods-labor-utilization` |
| Review production schedules, engineering specifications, orders | `onet-1399-review-production-schedules-engineering-specificat` |
| Complete production reports, purchase orders, and material, tool, and equipment lists | `onet-1408-complete-production-reports-purchase-orders` |
| Schedule deliveries based on production forecasts, material substitutions, storage and handling facilities | `onet-1409-schedule-deliveries-production-forecasts-material` |
| Research and analyze customer design proposals, specifications, manuals | `onet-1413-research-analyze-customer-design-proposals` |
| Establish or coordinate the maintenance or safety procedures, service schedule | `onet-1427-establish-coordinate-maintenance-safety-service` |
| Calculate dimensions, square footage, profile and component specifications, and material quantities | `onet-1461-calculate-dimensions-square-footage-profile` |
| Analyze proposed site factors and design maps, graphs, tracings, and diagrams to illustrate findings | `onet-1463-analyze-proposed-site-factors-design` |
| Prepare reports and document project activities and data | `onet-1465-prepare-reports-document-project-data` |
| Develop plans and estimate costs for installation of systems, utilization of facilities | `onet-1469-develop-plans-estimate-costs-installation` |
| Compute load and grade requirements, water flow rates | `onet-147-compute-load-grade-requirements-water` |
| Prepare parts sketches and write work orders and purchase requests to be furnished by outside contractors | `onet-1474-prepare-parts-sketches-write-orders` |
| Review project instructions and specifications to identify, modify and plan requirements fabrication | `onet-1477-review-project-instructions-specifications-identif` |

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
