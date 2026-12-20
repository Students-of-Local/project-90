---
name: onet-10907-design-computer-simulations-model-physical
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Design computer simulations to model physical data so that it can be better understood | `onet-10907-design-computer-simulations-model-physical` |
| Develop or maintain hygiene programs | `onet-11066-develop-maintain-hygiene-programs-noise` |
| Develop or maintain medical monitoring programs for employees | `onet-11075-develop-maintain-medical-monitoring-programs` |
| Maintain all required environmental records and documentation | `onet-11082-maintain-required-environmental-records-documenta` |
| Prepare or review specifications or orders for the purchase of safety equipment | `onet-11088-prepare-review-specifications-orders-purchase` |
| Examine credentials, licenses, or permits to ensure compliance with licensing requirements | `onet-11091-examine-credentials-licenses-permits-compliance` |
| Prepare documents to be used in legal proceedings, testifying in such proceedings when necessary | `onet-11097-prepare-documents-used-legal-proceedings` |
| Prepare, manipulate, and manage extensive databases | `onet-12952-prepare-manipulate-manage-extensive-databases` |
| Perform descriptive and multivariate statistical analyses of data, using computer software | `onet-12955-perform-descriptive-multivariate-statistical-anal` |
| Verify the accuracy and validity of data entered in databases, correcting any errors | `onet-12956-verify-accuracy-validity-data-entered` |
| Prepare tables, graphs, fact sheets, and written reports summarizing research results | `onet-12957-prepare-tables-graphs-fact-sheets` |
| Edit and submit protocols and other required research documentation | `onet-12958-edit-submit-protocols-required-research` |
| Perform data entry and other clerical work as required for project completion | `onet-12962-perform-data-entry-clerical-required` |
| Design and create special programs for tasks such as statistical analysis and data entry and cleaning | `onet-12963-design-create-special-programs-tasks` |
| Code data in preparation for computer entry | `onet-12964-code-data-preparation-computer-entry` |
| Write technical reports or other documentation | `onet-1340-write-technical-reports-documentation-handbooks` |
| Analyze project requests, proposals, or engineering data to determine feasibility, productibility, cost | `onet-1341-analyze-project-requests-proposals-engineering` |
| Maintain records of performance reports for future reference | `onet-1346-maintain-records-performance-reports-future` |
| Prepare specifications for purchases of materials or equipment | `onet-1354-prepare-specifications-purchases-equipment` |
| Compile data and write reports regarding existing or potential electrical engineering studies or projects | `onet-1363-compile-data-write-reports-regarding` |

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
