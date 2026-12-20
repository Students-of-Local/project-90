---
name: onet-21874-review-employee-safety-programs-adequacy
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Review employee safety programs to determine their adequacy | `onet-21874-review-employee-safety-programs-adequacy` |
| Compile, analyze, and interpret statistical data related to occupational illnesses and accidents | `onet-21880-compile-analyze-interpret-statistical-data` |
| Write and revise safety regulations and codes | `onet-21881-write-revise-safety-regulations-codes` |
| Design complete hull and superstructure according to specifications and test data | `onet-21887-design-complete-hull-superstructure-according` |
| Prepare plans, estimates, design and construction schedules, and contract specifications | `onet-21893-prepare-plans-estimates-design-construction` |
| Maintain records of engineering department activities | `onet-21902-maintain-records-engineering-department-expense` |
| Maintain contact with, and formulate reports for | `onet-21907-maintain-contact-formulate-reports-contractors` |
| Review work requests and compare them with previous work completed on ships | `onet-21912-review-requests-compare-them-previous` |
| Analyze data to determine feasibility of product proposals | `onet-21913-analyze-data-feasibility-product-proposals` |
| Schedule machine overhauls and the servicing of electrical, heating, ventilation, refrigeration, water | `onet-21914-schedule-machine-overhauls-servicing-electrical` |
| Review electrical engineering plans to ensure adherence to design specifications and compliance | `onet-21981-review-electrical-engineering-plans-adherence` |
| Maintain system logs or manuals to document testing or operation of equipment | `onet-21984-maintain-logs-manuals-document-testing` |
| Calculate design specifications or cost, material, and resource estimates | `onet-21986-calculate-design-specifications-cost-material` |
| Analyze engineering designs of logic or digital circuitry, motor controls, instrumentation | `onet-22005-analyze-engineering-designs-logic-digital` |
| Develop or implement programs related to the environmental impact of engineering activities | `onet-22010-develop-implement-programs-environmental-impact` |
| Establish and maintain inventory, records, or documentation systems | `onet-22011-establish-maintain-inventory-records-documentatio` |
| Analyze, estimate, or report production costs | `onet-22023-analyze-estimate-report-production-costs` |
| Prepare production documents | `onet-22039-prepare-production-documents-standard-operating` |
| Monitor equipment during operation to ensure adherence to specifications for characteristics such as pressure | `onet-22051-monitor-equipment-during-operation-adherence` |
| Collect or compile nanotechnology research or engineering data | `onet-22052-collect-compile-nanotechnology-research-engineeri` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split quoted strings on `;`, `|`, or `=`.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even unusual or double-underscore keys like `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Sample Quota Check
Reference parameters:
- __flag__: 1
- max_units: 16
- tag: d4

Output:
{"workflow":"<matching-workflow-slug>","fields":{"__flag__":1,"max_units":16,"tag":"d4"}}

Input:
Example Intake: Sample Table Import
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<matching-workflow-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Sample Spec Audit
Reference parameters:
- site: s1
- code: "24"
- spec: "k=1;m=2|ok"
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","spec":"k=1;m=2|ok","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
