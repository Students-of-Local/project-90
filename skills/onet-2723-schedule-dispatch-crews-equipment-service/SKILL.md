---
name: onet-2723-schedule-dispatch-crews-equipment-service
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Schedule or dispatch workers, work crews, equipment, or service vehicles to appropriate locations | `onet-2723-schedule-dispatch-crews-equipment-service` |
| Prepare daily work and run schedules | `onet-2727-prepare-daily-run-schedules` |
| Monitor personnel or equipment locations and utilization to coordinate service and schedules | `onet-2730-monitor-personnel-equipment-locations-utilization` |
| Record and maintain files or records of customer requests, work or services performed, charges, expenses | `onet-2731-record-maintain-files-records-customer` |
| Determine types or amounts of equipment, vehicles, materials, or personnel required | `onet-2732-types-amounts-equipment-vehicles-personnel` |
| Monitor and analyze sales records, trends, or economic conditions to anticipate consumer buying patterns | `onet-66-monitor-analyze-sales-records-trends` |
| Receive payment and record receipts for services | `onet-745-receive-payment-record-receipts-services` |
| Receive and route messages or documents, such as laboratory results, to appropriate staff | `onet-778-receive-route-messages-documents-laboratory` |
| Perform various clerical or administrative functions, such as ordering and maintaining an inventory of supplies | `onet-784-perform-various-clerical-administrative-functions` |
| Verify ownership and transaction information and dividend distribution instructions to ensure conformance | `onet-8153-verify-ownership-transaction-dividend-distribution` |
| Maintain and update filing, inventory, mailing, and database systems, either manually or using a computer | `onet-832-maintain-update-filing-inventory-mailing` |
| Transmit and explain work orders to laborers | `onet-8564-transmit-explain-orders` |
| Check specifications of materials loaded or unloaded against information contained in work orders | `onet-8565-check-specifications-loaded-unloaded-against` |
| Prepare and maintain work records and reports of information such as employee time and wages, daily receipts | `onet-8570-prepare-maintain-records-reports-employee` |
| Schedule times of shipment and modes of transportation for materials | `onet-8577-schedule-times-shipment-modes-transportation` |
| Estimate material, time, and staffing requirements for a given project | `onet-8579-estimate-material-time-staffing-requirements` |
| Review orders, production schedules, blueprints | `onet-8589-review-orders-production-schedules-blueprints` |
| Maintain or verify records of time, materials, expenditures, or crew activities | `onet-8592-maintain-verify-records-time-expenditures` |
| Interpret transportation or tariff regulations, shipping orders, safety regulations | `onet-8593-interpret-transportation-tariff-regulations-shippi` |
| Prepare, compile, and submit reports on work activities, operations, production, or work-related accidents | `onet-8595-prepare-compile-submit-reports-operations` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split quoted strings on `;`, `|`, or `=`.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys from the title line, never drop bullets, never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Sample Quota Check
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"<matching-workflow-slug>","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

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
