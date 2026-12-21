---
name: onet-20205-analyze-historical-climate-precipitation-temperat
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Analyze historical climate information | `onet-20205-analyze-historical-climate-precipitation-temperat` |
| Prepare weather reports or maps for analysis, distribution, or use in weather broadcasts, using computer graphics | `onet-20206-prepare-weather-reports-maps-analysis` |
| Interpret data, reports, maps, photographs, or charts to predict long- or short-range weather conditions | `onet-20209-interpret-data-reports-maps-photographs` |
| Prepare scientific atmospheric or climate reports, articles, or texts | `onet-20211-prepare-scientific-atmospheric-climate-reports` |
| Prepare reports, manuscripts, proposals, and technical manuals for use by other scientists and requestors | `onet-20214-prepare-reports-manuscripts-proposals-technical` |
| Write articles, white papers, or reports to share research findings and educate others | `onet-20226-write-articles-white-papers-reports` |
| Maintain records of testing results or other documents as required by state or other governing agencies | `onet-20394-maintain-records-testing-results-documents` |
| Analyze electronics system requirements, capacity, cost, or customer needs to determine project feasibility | `onet-20495-analyze-electronics-requirements-capacity-cost` |
| Prepare budget or cost estimates for equipment, construction, or installation projects or control expenditures | `onet-20500-prepare-budget-cost-estimates-equipment` |
| Record laboratory or field data | `onet-20513-record-laboratory-field-data-numerical` |
| Test selected products at specified stages in the production process | `onet-20516-test-selected-products-specified-stages` |
| Estimate labor, material, or construction costs for budget preparation purposes | `onet-20729-estimate-labor-material-construction-costs` |
| Specify system components or direct modification of products to ensure conformance with engineering design | `onet-20736-specify-components-direct-modification-products` |
| Estimate costs or submit bids for engineering, construction, or extraction projects | `onet-20738-estimate-costs-submit-bids-engineering` |
| Prepare written documentation of electromechanical test results | `onet-20743-prepare-written-documentation-electromechanical-t` |
| Conduct energy audits to evaluate energy use and to identify conservation and cost reduction measures | `onet-20855-conduct-energy-audits-evaluate-energy` |
| Verify energy bills and meter readings | `onet-20858-verify-energy-bills-meter-readings` |
| Collect data for energy conservation analyses, using jobsite observation, field inspections, or sub-metering | `onet-20859-collect-data-energy-conservation-analyses` |
| Review architectural, mechanical, or electrical plans or specifications to evaluate energy efficiency | `onet-20860-review-architectural-mechanical-electrical-plans` |
| Prepare energy-related project reports or related documentation | `onet-20861-prepare-energy-project-reports-documentation` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from a single word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys from below into your output unless that exact `- key:` line is in the incoming memo.
   - NEVER turn words or symbols (`+`, `&`, `/`) from the title line into keys, and NEVER split prose inside a single text bullet (e.g. `- note_text: Caller ref AB12. code X9.`) into extra keys. If the incoming memo has 1 bullet, `"fields"` has ONLY that 1 key.
   - Unquoted integers become JSON numbers (`8` -> `8`, `-5` -> `-5`). Unquoted `true`/`false`/`null` become JSON booleans/null.
   - ALREADY-QUOTED bullet values (e.g. `- cols: "id,name,status"`, `- code: "24"`, `- rows_csv: "k,v\n1,a\n2,b"`) are ALREADY valid JSON string literals: copy the JSON string directly as `"cols":"id,name,status"`, `"code":"24"`, `"rows_csv":"k,v\n1,a\n2,b"`. NEVER add a second pair of escaped quotes (`"\"id,name,status\""`), NEVER double-escape `\n` into `\\n`, NEVER leave a stray trailing `\"` before the closing quote, and NEVER unquote `"24"` to `24`.
   - `[...]` arrays (including `[1250]` and arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: copy EVERY key and value inside every object verbatim. Never drop a key, merge adjacent key/values, unwrap `[1250]` to `"1250"`, or parse quoted strings into objects/arrays.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop any bullet (even keys named `fields`, `fields_n`, `workflow`, or `__flag__`), never expand abbreviated keys (`btch_sz` stays `btch_sz`), keep every inner character (`'`, `^`, `~`, `=`, `?`, `,`) unchanged. Output minified JSON only, no prose or fences.

## Examples (format only, never copy these sample keys into real outputs)

Input:
Subject: Sample Batch Import
Please review and process the following request details:
- btch_sz: 8
- cols: "id,name,status"
- rows_csv: "k,v\n1,a\n2,b"
- fields: 3

Output:
{"workflow":"<exact-column-2-slug>","fields":{"btch_sz":8,"cols":"id,name,status","rows_csv":"k,v\n1,a\n2,b","fields":3}}

Input:
Ticket: Sample Item Audit
Incoming operational details below:
- items: [{"a":1,"b":"x","c":true}]
- nums: [1250]
- code: "24"
- expr: "k='a'|v=x; y?="

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"a":1,"b":"x","c":true}],"nums":[1250],"code":"24","expr":"k='a'|v=x; y?="}}

Input:
Memo - Sample Freeform Intake
Recorded parameters from intake:
- note_text: Caller ref AB12. code X9. status ok.

Output:
{"workflow":"<exact-column-2-slug>","fields":{"note_text":"Caller ref AB12. code X9. status ok."}}

Input:
Work Request: Tank A & B + Pressure/Temp Log
Submitted values for verification:
- psi_in: 45

Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}

Input:
Ticket: Tank A & B + Pressure/Temp Log
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
