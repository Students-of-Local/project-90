---
name: onet-21439-report-overpayments-underpayments-irregularities
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Report overpayments, underpayments, and other irregularities | `onet-21439-report-overpayments-underpayments-irregularities` |
| Prepare reports to be submitted to company's data processing department | `onet-21441-prepare-reports-submitted-company-data` |
| Calculate the value of property based on comparisons to recent sales, estimated cost to reproduce | `onet-21535-calculate-value-property-comparisons-recent` |
| Create and maintain a database of completed appraisals | `onet-21536-create-maintain-database-completed-appraisals` |
| Determine the appropriate type of valuation to make | `onet-21537-type-valuation-make-fair-market` |
| Document physical characteristics of property such as measurements, quality, and design | `onet-21538-document-physical-characteristics-property-measur` |
| Forecast the value of property | `onet-21539-forecast-value-property` |
| Write and submit appraisal reports for property, such as jewelry, art, antiques, collectibles, and equipment | `onet-21547-write-submit-appraisal-reports-property` |
| Prepare written reports that estimate property values, outline methods by which the estimations were made | `onet-21550-prepare-written-reports-estimate-property` |
| Collect and analyze relevant data to identify real estate market trends | `onet-21552-collect-analyze-relevant-data-identify` |
| Prepare and maintain current data on each parcel assessed | `onet-21553-prepare-maintain-current-data-each` |
| Review information about transfers of property to ensure its accuracy, checking basic information on buyers | `onet-21558-review-about-transfers-property-its` |
| Examine income records and operating costs of income properties | `onet-21562-examine-income-records-operating-costs` |
| Check building codes and zoning bylaws to determine any effects on the properties being appraised | `onet-21566-check-building-codes-zoning-bylaws` |
| Verify legal descriptions of properties by comparing them to county records | `onet-21567-verify-legal-descriptions-properties-comparing` |
| Estimate building replacement costs, using building valuation manuals and professional cost estimators | `onet-21572-estimate-building-replacement-costs-building` |
| Analyze trends in sales prices, construction costs, and rents | `onet-21577-analyze-trends-sales-prices-construction` |
| Prepare insurance claim forms or related documents, and review them for completeness | `onet-23313-prepare-insurance-claim-forms-documents` |
| Calculate amount of claim | `onet-23314-calculate-amount-claim` |
| Post or attach information to claim file | `onet-23315-post-attach-claim-file` |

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
