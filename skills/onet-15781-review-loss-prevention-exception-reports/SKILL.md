---
name: onet-15781-review-loss-prevention-exception-reports
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Review loss prevention exception reports and cash discrepancies to ensure adherence to guidelines | `onet-15781-review-loss-prevention-exception-reports` |
| Write reports to summarize testing activities | `onet-15947-write-reports-summarize-testing-descriptions` |
| Maintain and update organization information technology applications and network systems blueprints | `onet-15948-maintain-update-organization-technology-applicati` |
| Identify individual or transaction targets to direct intelligence collection | `onet-15950-identify-individual-transaction-targets-direct` |
| Develop disaster recovery plans for physical locations with critical assets, such as data centers | `onet-15962-develop-disaster-recovery-plans-physical` |
| Create or maintain plans or other documents related to sustainability projects | `onet-15975-create-maintain-plans-documents-sustainability` |
| Coordinate facility schedules to maximize usage and efficiency | `onet-17605-coordinate-facility-schedules-maximize-usage` |
| Maintain client databases | `onet-17617-maintain-client-databases` |
| Schedule guest appointments | `onet-17619-schedule-guest-appointments` |
| Monitor the revenue activity of the hotel or facility | `onet-18599-monitor-revenue-activity-hotel-facility` |
| Collect payments and record data pertaining to funds and expenditures | `onet-18600-collect-payments-record-data-pertaining` |
| Schedule or coordinate the details of grievance hearings or other meetings | `onet-18894-schedule-coordinate-details-grievance-hearings` |
| Create or update donor databases | `onet-18907-create-update-donor-databases` |
| Develop corporate fundraising programs, such as employer gift-matching | `onet-18909-develop-corporate-fundraising-programs-employer` |
| Develop or implement fundraising activities, such as annual giving campaigns or direct mail programs | `onet-18911-develop-implement-fundraising-annual-giving` |
| Prepare materials such as fundraising envelopes, bid sheets, or gift bags for charitable events | `onet-18929-prepare-fundraising-envelopes-bid-sheets` |
| Establish work procedures or schedules to organize the daily work of administrative staff | `onet-21264-establish-schedules-organize-daily-administrative` |
| Manage paper or electronic filing systems by recording information, updating paperwork, or maintaining documents | `onet-21266-manage-paper-electronic-filing-recording` |
| Prepare and review operational reports and schedules to ensure accuracy and efficiency | `onet-21281-prepare-review-operational-reports-schedules` |
| Write or review security-related documents | `onet-21310-write-review-security-documents-incident` |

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
Example Intake: Collect payments and record data pertaining to funds and expenditures
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-18600-collect-payments-record-data-pertaining","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Write or review security-related documents
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-21310-write-review-security-documents-incident","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Review loss prevention exception reports and cash discrepancies to ensure adherence to guidelines
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-15781-review-loss-prevention-exception-reports","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
