---
name: onet-7393-test-verify-hardware-support-peripherals
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Test and verify hardware and support peripherals to ensure that they meet specifications and requirements | `onet-7393-test-verify-hardware-support-peripherals` |
| Monitor functioning of equipment and make necessary modifications to ensure system operates in conformance | `onet-7394-monitor-functioning-equipment-make-modifications` |
| Write detailed functional specifications that document the hardware development process and support hardware | `onet-7402-write-detailed-functional-specifications-document` |
| Evaluate factors such as reporting formats required, cost constraints | `onet-7406-evaluate-factors-reporting-formats-required` |
| Evaluate food processing and storage operations and assist in the development of quality assurance programs | `onet-7488-evaluate-food-processing-storage-operations` |
| Develop food standards and production specifications, safety and sanitary regulations | `onet-7492-develop-food-standards-production-specifications` |
| Analyze research data to determine its significance, using computers | `onet-7525-analyze-research-data-its-significance` |
| Develop instrumentation and software for astronomical observation and analysis | `onet-7531-develop-instrumentation-software-astronomical-obse` |
| Review, classify, and record survey data in preparation for computer analysis | `onet-7548-review-classify-record-survey-data` |
| Conduct surveys and collect data | `onet-7550-conduct-surveys-collect-data-methods` |
| Monitor and evaluate survey progress and performance | `onet-7553-monitor-evaluate-survey-progress-performance` |
| Produce documentation of the questionnaire development process, data collection methods, sampling designs | `onet-7554-produce-documentation-questionnaire-development-pr` |
| Determine and specify details of survey projects | `onet-7555-specify-details-survey-projects-sources` |
| Write training manuals to be used by survey interviewers | `onet-7559-write-training-manuals-used-survey` |
| Develop and implement employee selection or placement programs | `onet-7560-develop-implement-employee-selection-placement` |
| Write reports on research findings and implications to contribute to general knowledge or | `onet-7563-write-reports-research-findings-implications` |
| Analyze data, using statistical methods and applications | `onet-7572-analyze-data-statistical-methods-applications` |
| Record or compile test results or prepare graphs, charts, or reports | `onet-7579-record-compile-test-results-prepare` |
| Analyze new medical procedures to forecast likely outcomes | `onet-8980-analyze-new-medical-forecast-likely` |
| Analyze product failure data and laboratory test results to determine causes of problems and develop solutions | `onet-9001-analyze-product-failure-data-laboratory` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line directly to the single matching `workflow` slug above (jump straight to the matching row; never list non-matching rows). NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`; copy every character verbatim including trailing `=` or `?`.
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
- cfg_yaml: "k=:a|v=x; k=:b|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k=:a|v=x; k=:b|v=y?=","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
