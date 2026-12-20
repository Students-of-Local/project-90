---
name: onet-15669-monitor-financial-operational-performance-individ
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Monitor financial or operational performance of individual investments to ensure portfolios meet risk goals | `onet-15669-monitor-financial-operational-performance-individ` |
| Design or implement supply chains that support business strategies adapted to changing market conditions | `onet-15701-design-implement-supply-chains-support` |
| Update schedules, estimates, forecasts, or budgets for wind projects | `onet-15828-update-schedules-estimates-forecasts-budgets` |
| Create wind energy project plans | `onet-15838-create-wind-energy-project-plans` |
| Estimate costs for environmental cleanup and remediation of land redevelopment projects | `onet-15850-estimate-costs-environmental-cleanup-remediation` |
| Develop or maintain cost estimates, forecasts, or cost models | `onet-15872-develop-maintain-cost-estimates-forecasts` |
| Determine feasibility of designing new facilities or modifying existing facilities | `onet-15873-feasibility-designing-new-facilities-modifying` |
| Review procedures, such as distribution or inventory management, to ensure maximum efficiency or minimum cost | `onet-15892-review-distribution-inventory-management-maximum` |
| Develop or maintain models for logistics uses, such as cost estimating or demand forecasting | `onet-15900-develop-maintain-models-logistics-uses` |
| Analyze logistics data, using methods such as data mining, data modeling, or cost or benefit analysis | `onet-15905-analyze-logistics-data-methods-data` |
| Create business continuity and disaster recovery budgets | `onet-15953-create-business-continuity-disaster-recovery` |
| Prepare reports summarizing operational results, financial performance | `onet-15959-prepare-reports-summarizing-operational-results` |
| Conduct or oversee collection of corporate intelligence to avoid fraud, financial crime, cyber attack, terrorism | `onet-15966-conduct-oversee-collection-corporate-intelligence` |
| Assess or propose sustainability initiatives, considering factors such as cost effectiveness | `onet-15979-assess-propose-sustainability-initiatives-conside` |
| Prepare requirements documentation for use by software developers | `onet-15982-prepare-requirements-documentation-use-software` |
| Identify, track, or maintain metrics for trading system operations | `onet-15984-identify-track-maintain-metrics-trading` |
| Research new financial products or analytics to determine their usefulness | `onet-15986-research-new-financial-products-analytics` |
| Maintain or modify all financial analytic models in use | `onet-15987-maintain-modify-financial-analytic-models` |
| Produce written summary reports of financial research results | `onet-15988-produce-written-summary-reports-financial` |
| Interpret results of financial analysis procedures | `onet-15989-interpret-results-financial-analysis` |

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
Example Intake: Create business continuity and disaster recovery budgets
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-15953-create-business-continuity-disaster-recovery","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Interpret results of financial analysis procedures
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-15989-interpret-results-financial-analysis","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Monitor financial or operational performance of individual investments to ensure portfolios meet risk goals
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-15669-monitor-financial-operational-performance-individ","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
