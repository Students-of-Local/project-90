---
name: onet-5202-scope-educational-program-offerings-prepare
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Determine the scope of educational program offerings and prepare drafts of program schedules and descriptions | `onet-5202-scope-educational-program-offerings-prepare` |
| Prepare and submit detailed and summary reports of post office activities to designated supervisors | `onet-5265-prepare-submit-detailed-summary-reports` |
| Issue and cash money orders | `onet-5268-issue-cash-money-orders` |
| Collect and analyze data on customer demographics, preferences, needs | `onet-5433-collect-analyze-data-customer-demographics` |
| Prepare reports of findings, illustrating data graphically and translating complex findings into written text | `onet-5434-prepare-reports-findings-illustrating-data` |
| Forecast and track marketing and sales trends, analyzing collected data | `onet-5436-forecast-track-marketing-sales-trends` |
| Measure the effectiveness of marketing, advertising, and communications programs and strategies | `onet-5438-measure-effectiveness-marketing-advertising-commun` |
| Monitor industry statistics and follow trends in trade literature | `onet-5442-monitor-industry-statistics-follow-trends` |
| Prepare activity reports to inform management of the status and implementation plans of programs, services | `onet-57-prepare-activity-reports-inform-management` |
| Review and analyze facility activities and data to aid planning and cash and risk management and | `onet-61-review-analyze-facility-data-aid` |
| Schedule client appointments | `onet-638-schedule-client-appointments` |
| Update and maintain customer information records, such as beauty services provided | `onet-640-update-maintain-customer-records-beauty` |
| Develop program plans for individuals or assist in plan development | `onet-6980-develop-program-plans-individuals-assist` |
| Process contract cancellations for students who are unable to follow residence hall policies and procedures | `onet-6988-process-contract-cancellations-students-unable` |
| Compile information such as residents' daily activities and the quantities of supplies used | `onet-6994-compile-residents-daily-quantities-supplies` |
| Monitor staffing levels to ensure that games and tables are adequately staffed for each shift | `onet-7191-monitor-staffing-levels-games-tables` |
| Prepare work schedules and station arrangements and keep attendance records | `onet-7193-prepare-schedules-station-arrangements-keep` |
| Establish policies on issues | `onet-7195-establish-policies-issues-type-gambling` |
| Track supplies of money to tables and perform any required paperwork | `onet-7196-track-supplies-money-tables-perform` |
| Monitor credit extended to players | `onet-7198-monitor-credit-extended-players` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, IDs starting with digits, and CSV strings with `\n`), `[...]` arrays, and `{...}` objects are valid JSON values: copy their exact JSON value unchanged.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys from the title line, never drop bullets, never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Schedule client appointments
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-638-schedule-client-appointments","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Monitor credit extended to players
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-7198-monitor-credit-extended-players","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Determine the scope of educational program offerings and prepare drafts of program schedules and descriptions
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-5202-scope-educational-program-offerings-prepare","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
