---
name: onet-10600-write-specified-flight-records-flight
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Write specified information in flight records, such as flight times, altitudes flown, and fuel consumption | `onet-10600-write-specified-flight-records-flight` |
| Receive and post weather information and flight plan data, such as air routes or arrival and departure times | `onet-10624-receive-post-weather-flight-plan` |
| Maintain flight and event logs, air crew flying records | `onet-10625-maintain-flight-event-logs-air` |
| Check vehicles to ensure that mechanical, safety, and emergency equipment is in good working order | `onet-10636-check-vehicles-mechanical-safety-emergency` |
| Maintain logs of working hours or of vehicle service or repair status | `onet-10637-maintain-logs-working-hours-vehicle` |
| Read bills of lading to determine assignment details | `onet-10643-read-bills-lading-assignment-details` |
| Report vehicle defects, accidents, traffic violations, or damage to the vehicles | `onet-10644-report-vehicle-defects-accidents-traffic` |
| Prepare and maintain detailed repair, inspection, investigation, and certification records and reports | `onet-10732-prepare-maintain-detailed-repair-inspection` |
| Examine maintenance records and flight logs | `onet-10734-examine-maintenance-records-flight-logs` |
| Approve or deny issuance of certificates of airworthiness | `onet-10741-approve-deny-issuance-certificates-airworthiness` |
| Analyze training programs and conduct oral and written examinations to ensure the competency of persons operating | `onet-10742-analyze-training-programs-conduct-oral` |
| Prepare records for shipment by certified mail | `onet-11285-prepare-records-shipment-certified-mail` |
| Monitor shipments to ensure that goods come in on time, and resolve problems related to undelivered goods | `onet-1148-monitor-shipments-goods-come-time` |
| Evaluate and monitor contract performance to ensure compliance with contractual obligations and | `onet-1150-evaluate-monitor-contract-performance-compliance` |
| Study sales records and inventory levels of current stock | `onet-1153-study-sales-records-inventory-levels` |
| Write and review product specifications | `onet-1157-write-review-product-specifications-maintaining` |
| Monitor changes affecting supply and demand, tracking market conditions, price trends, or futures markets | `onet-1158-monitor-changes-affecting-supply-demand` |
| Analyze factors such as weather reports, fuel requirements, or maps to determine air routes | `onet-12746-analyze-factors-weather-reports-fuel` |
| Review records or reports for clarity and completeness and maintain records or reports | `onet-12748-review-records-reports-clarity-completeness` |
| Complete daily activity reports and keep records of messages from aircraft | `onet-12749-complete-daily-activity-reports-keep` |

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
