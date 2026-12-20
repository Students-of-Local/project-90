---
name: onet-21332-conduct-site-audits-adherence-safety
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Conduct site audits to ensure adherence to safety and environmental regulations | `onet-21332-conduct-site-audits-adherence-safety` |
| Maintain metrics, reports, process documentation, customer service logs, or training or safety records | `onet-21360-maintain-metrics-reports-process-documentation` |
| Examine invoices and shipping manifests for conformity to tariff and customs regulations | `onet-21361-examine-invoices-shipping-manifests-conformity` |
| Evaluate contractors or business partners for operational efficiency or safety or environmental performance records | `onet-21363-evaluate-contractors-business-partners-operationa` |
| Review invoices, work orders, consumption reports | `onet-21369-review-invoices-orders-consumption-reports` |
| Collect and record growth, production, and environmental data | `onet-21370-collect-record-growth-production-environmental` |
| Develop or implement quality control programs | `onet-3327-develop-implement-quality-control-programs` |
| Prepare and maintain production reports or personnel records | `onet-38-prepare-maintain-production-reports-personnel` |
| Determine price schedules and discount rates | `onet-4-price-schedules-discount-rates` |
| Develop or implement production tracking or quality control systems, analyzing production, quality control | `onet-40-develop-implement-production-tracking-quality` |
| Maintain current knowledge of the quality control field | `onet-44-maintain-current-knowledge-quality-control` |
| Develop and maintain computerized record management systems to store and process data | `onet-49-develop-maintain-computerized-record-management` |
| Review operational records and reports to project sales and determine profitability | `onet-5-review-operational-records-reports-project` |
| Examine tickets or passes to verify authenticity, using criteria such as color or date issued | `onet-5097-examine-tickets-passes-verify-authenticity` |
| Maintain order and ensure adherence to safety rules | `onet-5099-maintain-order-adherence-safety-rules` |
| Record details of attendance, sales, receipts, reservations, or repair activities | `onet-5117-record-details-attendance-sales-receipts` |
| Schedule the use of recreation facilities | `onet-5133-schedule-use-recreation-facilities-golf` |
| Prepare and maintain attendance, activity, planning, accounting | `onet-5194-prepare-maintain-attendance-activity-planning` |
| Establish work schedules and assignments for staff, according to workload, space, and equipment availability | `onet-52-establish-schedules-assignments-staff-according` |
| Review and interpret government codes and develop procedures to meet codes and to ensure facility safety | `onet-5201-review-interpret-government-codes-develop` |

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
