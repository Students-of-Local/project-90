---
name: onet-18421-report-patterns-patients-health-conditions
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Report patterns of patients' health conditions, such as disease status and births, to public health agencies | `onet-18421-report-patterns-patients-health-conditions` |
| Document findings of physical examinations | `onet-18448-document-findings-physical-examinations` |
| Write information in medical records or provide narrative summaries to communicate patient information | `onet-18456-write-medical-records-provide-narrative` |
| Write reports and maintain proper documentation of information | `onet-18524-write-reports-maintain-proper-documentation` |
| Perform administrative or business management tasks | `onet-18534-perform-administrative-business-management-tasks` |
| Receive and store incoming supplies, verify quantities against invoices | `onet-18545-receive-store-incoming-supplies-verify` |
| Program and monitor cochlear implants to fit the needs of patients | `onet-18674-program-monitor-cochlear-implants-fit` |
| Conduct or direct research on hearing or balance topics and report findings to help | `onet-18676-conduct-direct-research-hearing-balance` |
| Monitor patients' progress and provide ongoing observation of hearing or balance status | `onet-18686-monitor-patients-progress-provide-ongoing` |
| Measure noise levels in workplaces and conduct hearing conservation programs in industry, military, schools | `onet-18687-measure-noise-levels-workplaces-conduct` |
| Maintain patient records at all stages, including initial and subsequent evaluation and treatment activities | `onet-18690-maintain-patient-records-stages-initial` |
| Complete physical checks and monitor patients to detect unusual or harmful behavior and report observations | `onet-18696-complete-physical-checks-monitor-patients` |
| Complete administrative tasks | `onet-18698-complete-administrative-tasks-entering-orders` |
| Receive, store, and inventory pharmaceutical supplies or medications, check for out-of-date medications | `onet-18704-receive-store-inventory-pharmaceutical-supplies` |
| Assess the risks and benefits of treatment termination for clients | `onet-19183-assess-risks-benefits-treatment-termination` |
| Calculate corrections for refractive errors | `onet-19263-calculate-corrections-refractive-errors` |
| Prepare and process medical insurance claim forms and records | `onet-1952-prepare-process-medical-insurance-claim` |
| Compute charges for medication or equipment dispensed to hospital patients and enter data in computer | `onet-1955-compute-charges-medication-equipment-dispensed` |
| Prepare government or organizational reports which include birth, death, and disease statistics | `onet-20121-prepare-government-organizational-reports-include` |
| Record patients' medical history, vital statistics, or information such as test results in medical records | `onet-2026-record-patients-medical-history-vital` |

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
