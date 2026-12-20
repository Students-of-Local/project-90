---
name: onet-5339-design-electronic-components-software-products
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Design electronic components, software, products, or systems for commercial, industrial, medical, military | `onet-5339-design-electronic-components-software-products` |
| Prepare documentation containing information such as confidential descriptions or specifications of proprietary | `onet-5348-prepare-documentation-containing-confidential-desc` |
| Prepare engineering sketches or specifications for construction, relocation, or installation of equipment | `onet-5352-prepare-engineering-sketches-specifications-constr` |
| Prepare, review, or maintain maintenance schedules, design documentation, or operational reports or charts | `onet-5354-prepare-review-maintain-maintenance-schedules` |
| Examine accidents to obtain data for use in design of preventive measures | `onet-5379-examine-accidents-obtain-data-use` |
| Report any pertinent information to the proper authorities in cases of child endangerment, neglect, or abuse | `onet-5447-report-any-pertinent-proper-authorities` |
| Assess an individual child's needs, limitations, and potential | `onet-5448-assess-individual-child-needs-limitations` |
| Maintain student records, including special education reports, confidential records, records of services provided | `onet-5455-maintain-student-records-special-education` |
| Design classes and programs to meet the needs of special students | `onet-5458-design-classes-programs-meet-needs` |
| Collect and analyze data to evaluate the effectiveness of academic programs and other services | `onet-5461-collect-analyze-data-evaluate-effectiveness` |
| Prepare publications and reports containing research findings | `onet-5464-prepare-publications-reports-containing-research` |
| Analyze and interpret data to increase the understanding of human social behavior | `onet-5465-analyze-interpret-data-increase-understanding` |
| Collect data about the attitudes, values, and behaviors of people in groups | `onet-5467-collect-data-about-attitudes-values` |
| Develop, implement, and evaluate methods of data collection, such as questionnaires or interviews | `onet-5468-develop-implement-evaluate-methods-data` |
| Create and modify maps, graphs, or diagrams | `onet-5503-create-modify-maps-graphs-diagrams` |
| Write and present reports of research findings | `onet-5504-write-present-reports-research-findings` |
| Develop, operate, and maintain geographical information computer systems | `onet-5505-develop-operate-maintain-geographical-computer` |
| Develop and test theories | `onet-5518-develop-test-theories-interviews-newspapers` |
| Collect, analyze, and interpret data | `onet-5520-collect-analyze-interpret-data-election` |
| Evaluate programs and policies, and make related recommendations to institutions and organizations | `onet-5522-evaluate-programs-policies-make-recommendations` |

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
