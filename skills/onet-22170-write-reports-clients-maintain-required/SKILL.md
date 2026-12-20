---
name: onet-22170-write-reports-clients-maintain-required
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Write reports on clients and maintain required paperwork | `onet-22170-write-reports-clients-maintain-required` |
| Write or prepare detailed clinical neuropsychological reports | `onet-22224-write-prepare-detailed-clinical-neuropsychologica` |
| Prepare reports, using statistics, charts, and graphs, to illustrate planning studies in areas such as population | `onet-22226-prepare-reports-statistics-charts-graphs` |
| Record the exact locations and conditions of artifacts uncovered in diggings or surveys | `onet-22238-record-exact-locations-conditions-artifacts` |
| Create data records for use in describing and analyzing social patterns and processes | `onet-22246-create-data-records-use-describing` |
| Compile, log, or record testing or operational data for review and further analysis | `onet-22264-compile-log-record-testing-operational` |
| Prepare or review professional, technical, or other reports regarding sampling, testing | `onet-22267-prepare-review-professional-technical-reports` |
| Read and study reports in order to compile information and data for geological and geophysical prospecting | `onet-22269-read-study-reports-order-compile` |
| Assemble, maintain, or distribute information for library or record systems | `onet-22272-assemble-maintain-distribute-library-record` |
| Compile data used to address environmental issues, such as the suitability of potential landfill sites | `onet-22289-compile-data-used-address-environmental` |
| Evaluate and interpret seismic data with the aid of computers | `onet-22291-evaluate-interpret-seismic-data-aid` |
| Calculate equipment operating factors | `onet-22319-calculate-equipment-operating-factors-radiation` |
| Create, prepare, or requisition graphic or narrative reports on land use data | `onet-225-create-prepare-requisition-graphic-narrative` |
| Maintain project logbook records or computer program files | `onet-3641-maintain-project-logbook-records-computer` |
| Review technical documents to ensure completeness and conformance to requirements | `onet-3644-review-technical-documents-completeness-conformanc` |
| Review work plans to schedule activities | `onet-3646-review-plans-schedule` |
| Produce environmental assessment reports, tabulating data and preparing charts, graphs, or sketches | `onet-3654-produce-environmental-assessment-reports-tabulatin` |
| Develop work plans, including writing specifications or establishing material, manpower, or facilities needs | `onet-3658-develop-plans-writing-specifications-establishing` |
| Write drafts of legislative proposals, and prepare speeches, correspondence, and policy papers for governmental use | `onet-5523-write-drafts-legislative-proposals-prepare` |
| Forecast political, economic, and social trends | `onet-5524-forecast-political-economic-social-trends` |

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
