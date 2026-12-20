---
name: onet-227-conduct-field-investigations-surveys-impact
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Conduct field investigations, surveys, impact studies, or other research to compile and analyze data on economic | `onet-227-conduct-field-investigations-surveys-impact` |
| Review and evaluate environmental impact reports pertaining to private or public planning projects or programs | `onet-232-review-evaluate-environmental-impact-reports` |
| Determine the feasibility, costs, or performance benefits of new mechatronic equipment | `onet-23948-feasibility-costs-performance-benefits-new` |
| Develop software to control electrical systems | `onet-23956-develop-software-control-electrical` |
| Review documents written by others | `onet-23988-review-documents-written-others` |
| Prepare estimate of production costs and production progress reports for management | `onet-3554-prepare-estimate-production-costs-production` |
| Prepare schedules, reports, and estimates of the costs involved in developing and operating mines | `onet-3565-prepare-schedules-reports-estimates-costs` |
| Monitor mine production rates to assess operational effectiveness | `onet-3566-monitor-mine-production-rates-assess` |
| Prepare technical reports for use by mining, engineering, and management personnel | `onet-3569-prepare-technical-reports-use-mining` |
| Evaluate data to develop new mining products, equipment, or processes | `onet-3576-evaluate-data-develop-new-mining` |
| Monitor production rates, and plan rework processes to improve production | `onet-3580-monitor-production-rates-plan-rework` |
| Analyze data to recommend placement of wells and supplementary processes to enhance production | `onet-3581-analyze-data-recommend-placement-wells` |
| Maintain records of drilling and production operations | `onet-3586-maintain-records-drilling-production-operations` |
| Write technical reports for engineering and management personnel | `onet-3588-write-technical-reports-engineering-management` |
| Test machinery and equipment to ensure that it is safe and conforms to performance specifications | `onet-3600-test-machinery-equipment-safe-conforms` |
| Analyze and interpret geological, geochemical, or geophysical information from sources | `onet-3702-analyze-interpret-geological-geochemical-geophysic` |
| Measure characteristics of the Earth | `onet-3713-measure-characteristics-earth-gravity-magnetic` |
| Develop applied software for the analysis and interpretation of geological data | `onet-3716-develop-applied-software-analysis-interpretation` |
| Organize data, and analyze and interpret its authenticity and relative significance | `onet-3717-organize-data-analyze-interpret-its` |
| Translate or request translation of reference materials | `onet-3731-translate-request-translation-reference` |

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
Example Intake: Monitor production rates, and plan rework processes to improve production
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-3580-monitor-production-rates-plan-rework","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Translate or request translation of reference materials
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-3731-translate-request-translation-reference","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Conduct field investigations, surveys, impact studies, or other research to compile and analyze data on economic
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-227-conduct-field-investigations-surveys-impact","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
