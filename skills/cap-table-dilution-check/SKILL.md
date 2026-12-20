---
name: cap-table-dilution-check
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Shareholder ledger + new round terms to post-money cap table JSON | `cap-table-dilution-check` |
| Vendor contract abstracts to opt-out deadline & renewal .ics pack | `contract-renewal-calendar` |
| Recruiting agency placement invoices + 90-day attrition log to rebate | `hr-biz-agency-fee-guarantee-calc` |
| Approved AOP hiring plan vs actual HRIS/ATS run-rate to quarterly walk | `hr-biz-board-headcount-variance` |
| HQ garage permit roster + hybrid attendance swipes to waitlist assign | `hr-biz-commuter-parking-lot-wait` |
| Trade-show booth hours + employee flight times to covered demo roster | `hr-biz-conference-booths-staffing` |
| Raw weekly metrics to WoW delta table | `kpi-weekly-table` |
| Key-result metrics JSON to weighted objective completion rollup | `okr-progress-rollup` |
| Prepare personnel forecast to project employment needs | `onet-1000-prepare-personnel-forecast-project-employment` |
| Develop or administer special projects in areas such as pay equity, savings bond programs, day care | `onet-1005-develop-administer-special-projects-areas` |
| Review company contracts to determine actions required to meet governmental equal opportunity provisions | `onet-10873-review-company-contracts-actions-required` |
| Evaluate the work of staff and volunteers | `onet-1130-evaluate-staff-volunteers-programs-quality` |
| Review event bills for accuracy and approve payment | `onet-1212-review-event-bills-accuracy-approve` |
| Collect fees, commissions, or other payments, according to contract terms | `onet-12865-collect-fees-commissions-payments-according` |
| Schedule promotional or performance engagements for clients | `onet-12868-schedule-promotional-performance-engagements-clie` |
| Assign work schedules, following work requirements, to ensure quality and timely delivery of service | `onet-13138-assign-schedules-following-requirements-quality` |
| Document testing procedures, methodologies, or criteria | `onet-15423-document-testing-methodologies-criteria` |
| Record, review, or maintain daily logs, reports, maintenance | `onet-15436-record-review-maintain-daily-logs` |
| Develop operating plans and schedules for geothermal operations | `onet-15444-develop-operating-plans-schedules-geothermal` |
| Review logs, datasheets, or reports to ensure adequate production levels or to identify abnormalities | `onet-15456-review-logs-datasheets-reports-adequate` |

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
