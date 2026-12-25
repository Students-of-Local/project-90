---
name: onet-16329-develop-plans-new-water-resources
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Develop plans for new water resources or water efficiency programs | `onet-16329-develop-plans-new-water-resources` |
| Design or select equipment for use in wastewater processing to ensure compliance with government standards | `onet-16330-design-select-equipment-use-wastewater` |
| Perform hydrological analyses | `onet-16333-perform-hydrological-analyses-three-dimensional` |
| Write technical reports or proposals related to engineering projects | `onet-16398-write-technical-reports-proposals-engineering` |
| Design or implement fuel cell testing or development programs | `onet-16415-design-implement-fuel-cell-testing` |
| Analyze fuel cell or related test data, using statistical software | `onet-16419-analyze-fuel-cell-test-data` |
| Prepare or present technical or project status reports | `onet-16423-prepare-present-technical-project-status` |
| Write, review, or maintain engineering documentation | `onet-16425-write-review-maintain-engineering-documentation` |
| Develop engineering specifications or cost estimates for automotive design concepts | `onet-16431-develop-engineering-specifications-cost-estimates` |
| Create mechanical design documents for parts, assemblies, or finished products | `onet-16467-create-mechanical-design-documents-parts` |
| Maintain technical project files | `onet-16468-maintain-technical-project-files` |
| Create embedded software design programs | `onet-16476-create-embedded-software-design-programs` |
| Develop customer documentation, such as performance specifications, training manuals, or operating instructions | `onet-16488-develop-customer-documentation-performance-specif` |
| Review or approve designs, calculations, or cost estimates | `onet-16512-review-approve-designs-calculations-cost` |
| Document robotic application development, maintenance, or changes | `onet-16514-document-robotic-application-development-maintena` |
| Write algorithms or programming code for ad hoc robotic applications | `onet-16515-write-algorithms-programming-code-hoc` |
| Create back-ups of robot programs or parameters | `onet-16516-create-back-ups-robot-programs` |
| Process or interpret signals or sensor data | `onet-16517-process-interpret-signals-sensor-data` |
| Prepare reports on non-destructive testing results | `onet-16625-prepare-reports-destructive-testing-results` |
| Test new and updated bioinformatics tools and software | `onet-16780-test-new-updated-bioinformatics-tools` |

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
