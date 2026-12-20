---
name: onet-1151-maintain-review-computerized-manual-records
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Maintain and review computerized or manual records of purchased items, costs, deliveries, product performance | `onet-1151-maintain-review-computerized-manual-records` |
| Maintain records of event aspects, including financial details | `onet-1217-maintain-records-event-aspects-financial` |
| Analyze credit data and financial statements to determine the degree of risk involved | `onet-1250-analyze-credit-data-financial-statements` |
| Prepare reports that include the degree of risk involved in extending credit or lending money | `onet-1251-prepare-reports-include-degree-risk` |
| Evaluate customer records and recommend payment plans | `onet-1252-evaluate-customer-records-recommend-payment` |
| Complete loan applications | `onet-1254-complete-loan-applications-credit-analyses` |
| Generate financial ratios, using computer programs, to evaluate customers' financial status | `onet-1255-generate-financial-ratios-computer-programs` |
| Compare liquidity, profitability | `onet-1257-compare-liquidity-profitability-credit-histories` |
| Analyze financial data, such as income growth, quality of management | `onet-1259-analyze-financial-data-income-growth` |
| Manage business and financial affairs for clients | `onet-12871-manage-business-financial-affairs-clients` |
| Prepare correspondence, reports of inspections or investigations, or recommendations for action | `onet-12890-prepare-correspondence-reports-inspections-invest` |
| Examine records, reports, or other documents to establish facts or detect discrepancies | `onet-12891-examine-records-reports-documents-establish` |
| Analyze financial information obtained from clients to determine strategies | `onet-12904-analyze-financial-obtained-clients-strategies` |
| Implement financial planning recommendations | `onet-12909-implement-financial-planning-recommendations-refe` |
| Prepare or interpret for clients information | `onet-12913-prepare-interpret-clients-investment-performance` |
| Conduct seminars or workshops on financial planning topics | `onet-12919-conduct-seminars-workshops-financial-planning` |
| Create and maintain sustainability program documents, such as schedules and budgets | `onet-15370-create-maintain-sustainability-program-documents` |
| Write and distribute financial or environmental impact reports | `onet-15373-write-distribute-financial-environmental-impact` |
| Evaluate and approve proposals for sustainability projects, considering factors such as cost effectiveness | `onet-15377-evaluate-approve-proposals-sustainability-project` |
| Perform or evaluate research | `onet-15667-perform-evaluate-research-detailed-company` |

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
Example Intake: Prepare correspondence, reports of inspections or investigations, or recommendations for action
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-12890-prepare-correspondence-reports-inspections-invest","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Perform or evaluate research
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-15667-perform-evaluate-research-detailed-company","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Maintain and review computerized or manual records of purchased items, costs, deliveries, product performance
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-1151-maintain-review-computerized-manual-records","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
