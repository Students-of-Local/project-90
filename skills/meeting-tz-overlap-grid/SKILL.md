---
name: meeting-tz-overlap-grid
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Participant IANA timezones + work-hours to fair overlapping slot JSON | `meeting-tz-overlap-grid` |
| Examine documents, materials, or products and monitor work processes to assess completeness, accuracy | `onet-11362-examine-documents-products-monitor-assess` |
| Record production data, including volume produced, consumption of raw materials, or quality control measures | `onet-11367-record-production-data-volume-produced` |
| Calculate figures, such as required amounts of labor or materials, manufacturing costs, or wages | `onet-11369-calculate-figures-required-amounts-labor` |
| Maintain files, such as maintenance records, bills of lading, or cost reports | `onet-11374-maintain-files-maintenance-records-bills` |
| Establish and prepare product construction directions and locations and information on required tools, materials | `onet-11376-establish-prepare-product-construction-directions` |
| Compile, sort, and verify the accuracy of data before it is entered | `onet-11402-compile-sort-verify-accuracy-data` |
| Compare data with source documents, or re-enter data in verification format to detect errors | `onet-11403-compare-data-source-documents-enter` |
| Maintain logs of activities and completed work | `onet-11406-maintain-logs-completed` |
| Update directory information | `onet-13257-update-directory` |
| Sort, assemble, and proof completed work | `onet-13292-sort-assemble-proof-completed` |
| Maintain stock of supplies, and requisition any needed items | `onet-13296-maintain-stock-supplies-requisition-any` |
| Complete records of production, including work volumes and outputs, materials used, and any backlogs | `onet-13300-complete-records-production-volumes-outputs` |
| Use computers for various applications, such as database management or word processing | `onet-20280-use-computers-various-applications-database` |
| Create, maintain, and enter information into databases | `onet-20281-create-maintain-enter-databases` |
| Perform various data entry or word processing tasks | `onet-20427-perform-various-data-entry-word` |
| Monitor emergency and code alarms, make emergency announcements | `onet-20430-monitor-emergency-code-alarms-make` |
| Input data, such as file numbers, new or updated information | `onet-20627-input-data-file-numbers-new` |
| Approve and pay bills | `onet-20786-approve-pay-bills` |
| Archive documents, conduct research, and read copy, using the internet and various computer programs | `onet-20908-archive-documents-conduct-research-read` |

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
