---
name: onet-2720-monitor-alarm-detect-emergencies-fires
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Monitor alarm systems to detect emergencies, such as fires and illegal entry into establishments | `onet-2720-monitor-alarm-detect-emergencies-fires` |
| Manage and maintain executives' schedules | `onet-2770-manage-maintain-executives-schedules` |
| Read and analyze incoming memos, submissions | `onet-2772-read-analyze-incoming-memos-submissions` |
| Conduct research, compile data, and prepare papers for consideration and presentation by executives, committees | `onet-2780-conduct-research-compile-data-prepare` |
| Complete forms in accordance with company procedures | `onet-2795-complete-forms-accordance-company` |
| Establish work procedures or schedules and keep track of the daily work of clerical staff | `onet-2809-establish-schedules-keep-track-daily` |
| Prepare sample layouts for approval, using computer software | `onet-2824-prepare-sample-layouts-approval-computer` |
| Convert various types of files for printing or for the Internet, using computer software | `onet-2827-convert-various-types-files-printing` |
| Verify accuracy of reports, such as authorization forms, transaction reconciliations, or exchange summary reports | `onet-4667-verify-accuracy-reports-authorization-forms` |
| Record casino exchange transactions, using cash registers | `onet-4674-record-casino-exchange-transactions-cash` |
| Prepare reports, including assignment of company funds or recording of department revenues | `onet-4676-prepare-reports-assignment-company-funds` |
| Establish new computer accounts | `onet-4677-establish-new-computer-accounts` |
| Compile information about new accounts, enter account information into computers | `onet-4723-compile-about-new-accounts-enter` |
| Schedule repairs for locks on safe-deposit boxes | `onet-4735-schedule-repairs-locks-safe-deposit` |
| Compare information or figures on one record against same data on other records, or with original copy | `onet-5161-compare-figures-one-record-against` |
| Read proof sheets aloud, calling out punctuation marks and spelling unusual words and proper names | `onet-5165-read-proof-sheets-aloud-calling` |
| Schedule appointments and maintain and update appointment calendars | `onet-751-schedule-appointments-maintain-update-appointment` |
| Schedule space or equipment for special programs and prepare lists of participants | `onet-759-schedule-space-equipment-special-programs` |
| Schedule and make appointments | `onet-766-schedule-make-appointments` |
| Organize and maintain law libraries, documents, and case files | `onet-768-organize-maintain-law-libraries-documents` |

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
Example Intake: Prepare reports, including assignment of company funds or recording of department revenues
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-4676-prepare-reports-assignment-company-funds","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Organize and maintain law libraries, documents, and case files
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-768-organize-maintain-law-libraries-documents","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Monitor alarm systems to detect emergencies, such as fires and illegal entry into establishments
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-2720-monitor-alarm-detect-emergencies-fires","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
