---
name: onet-21014-manage-schedules-set-dates-times
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Manage schedules and set dates, times, and locations for meetings and appointments | `onet-21014-manage-schedules-set-dates-times` |
| Evaluate information on applications to verify completeness and accuracy and | `onet-23267-evaluate-applications-verify-completeness-accurac` |
| Verify the authenticity of documents, such as foreign identification or immigration documents | `onet-23268-verify-authenticity-documents-foreign-identificat` |
| Record and edit the minutes of meetings and distribute to appropriate officials or staff members | `onet-23269-record-edit-minutes-meetings-distribute` |
| Record and maintain all vital and fiscal records and accounts | `onet-23272-record-maintain-vital-fiscal-records` |
| Code information on license applications for entry into computers | `onet-23277-code-license-applications-entry-computers` |
| Perform budgeting duties, such as assisting in budget preparation, expenditure review, or budget administration | `onet-23279-perform-budgeting-duties-assisting-budget` |
| Prepare documents recording the outcomes of court proceedings | `onet-23281-prepare-documents-recording-outcomes-court` |
| Examine legal documents submitted to courts for adherence to laws or court procedures | `onet-23282-examine-legal-documents-submitted-courts` |
| Issue various permits and licenses | `onet-23294-issue-various-permits-licenses-marriage` |
| Write code for statistical applications | `onet-24048-write-code-statistical-applications` |
| Prepare, maintain, and review purchasing files, reports and price lists | `onet-2537-prepare-maintain-review-purchasing-files` |
| Compare prices, specifications, and delivery dates to determine the best bid among potential suppliers | `onet-2538-compare-prices-specifications-delivery-dates` |
| Track materials removed from files to ensure that borrowed files are returned | `onet-2595-track-removed-files-borrowed-files` |
| Assign and record or stamp identification numbers or codes to index materials for filing | `onet-2601-assign-record-stamp-identification-numbers` |
| Perform periodic inspections of materials or files to ensure correct placement, legibility, or proper condition | `onet-2604-perform-periodic-inspections-files-correct` |
| Design forms related to filing systems | `onet-2608-design-forms-filing` |
| Compute bills, collect payments, and make change for guests | `onet-2613-compute-bills-collect-payments-make` |
| Enter, update, and retrieve information | `onet-2708-enter-update-retrieve-teletype-networks` |
| Maintain files of information relating to emergency calls | `onet-2714-maintain-files-relating-emergency-calls` |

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
