---
name: onet-19572-analyze-pricing-risks-carbon-trading
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Analyze pricing or risks of carbon trading products | `onet-19572-analyze-pricing-risks-carbon-trading` |
| Develop tools to assess green technologies or green financial products | `onet-19576-develop-tools-assess-green-technologies` |
| Identify cost-reduction or process-improvement logistic opportunities | `onet-19997-identify-cost-reduction-process-improvement` |
| Design comprehensive supply chains that minimize environmental impacts or costs | `onet-20000-design-comprehensive-supply-chains-minimize` |
| Process loan applications | `onet-20141-process-loan-applications` |
| Monitor financial activities and details | `onet-20168-monitor-financial-details-cash-flow` |
| Prepare budgets, bids, or contracts | `onet-20172-prepare-budgets-bids-contracts` |
| Review, recommend, or approve contracts or cost estimates | `onet-20175-review-recommend-approve-contracts-cost` |
| Monitor financial market trends to ensure that client plans are responsive | `onet-20188-monitor-financial-market-trends-client` |
| Evaluate construction methods and determine cost-effectiveness of plans, using computer models | `onet-20338-evaluate-construction-methods-cost-effectiveness` |
| Monitor training costs and prepare budget reports to justify expenditures | `onet-20476-monitor-training-costs-prepare-budget` |
| Review financial statements, sales or activity reports | `onet-20699-review-financial-statements-sales-activity` |
| Prepare reports related to investigations of equal opportunity complaints | `onet-20719-prepare-reports-investigations-equal-opportunity` |
| Collect historical cost data to estimate costs for current or future products | `onet-20846-collect-historical-cost-data-estimate` |
| Forecast material costs or develop standard cost lists | `onet-20948-forecast-material-costs-develop-standard` |
| Develop cost reduction strategies and savings plans | `onet-21039-develop-cost-reduction-strategies-savings` |
| Develop fundraising activity plans that maximize participation or contributions and minimize costs | `onet-21251-develop-fundraising-activity-plans-maximize` |
| Review financial reports to ensure efficiency and quality of security operations | `onet-21306-review-financial-reports-efficiency-quality` |
| Prepare operational or risk reports for management analysis | `onet-21314-prepare-operational-risk-reports-management` |
| Evaluate data pertaining to costs to plan budgets | `onet-21315-evaluate-data-pertaining-costs-plan` |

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
