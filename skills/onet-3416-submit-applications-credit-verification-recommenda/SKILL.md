---
name: onet-3416-submit-applications-credit-verification-recommenda
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Submit applications to credit analysts for verification and recommendation | `onet-3416-submit-applications-credit-verification-recommenda` |
| Analyze potential loan markets and develop referral networks to locate prospects for loans | `onet-3425-analyze-potential-loan-markets-develop` |
| Review operational expenses, budget estimates, betting accounts, or collection reports for accuracy | `onet-7199-review-operational-expenses-budget-estimates` |
| Prepare and administer budgets, approve and review expenditures, and prepare financial reports | `onet-7217-prepare-administer-budgets-approve-review` |
| Maintain records of sales, rental or usage activity, special permits issued, maintenance and operating costs | `onet-7226-maintain-records-sales-rental-usage` |
| Prepare detailed budgets and financial reports for properties | `onet-7228-prepare-detailed-budgets-financial-reports` |
| Prepare reports, exhibits, and other supporting schedules that detail an institution's safety and soundness | `onet-7319-prepare-reports-exhibits-supporting-schedules` |
| Review applications for mergers, acquisitions, establishment of new institutions | `onet-7326-review-applications-mergers-acquisitions-establish` |
| Evaluate data processing applications for institutions under examination to develop recommendations | `onet-7328-evaluate-data-processing-applications-institutions` |
| Analyze blueprints and other documentation to prepare time, cost, materials, and labor estimates | `onet-80-analyze-blueprints-documentation-prepare-time` |
| Assess cost effectiveness of products, projects or services | `onet-81-assess-cost-effectiveness-products-projects` |
| Monitor daily stock prices and compute fluctuations to determine the need for additional collateral to secure loans | `onet-8150-monitor-daily-stock-prices-compute` |
| Prepare estimates used by management for purposes such as planning, organizing, and scheduling work | `onet-84-prepare-estimates-used-management-purposes` |
| Prepare estimates for use in selecting vendors or subcontractors | `onet-85-prepare-estimates-use-selecting-vendors` |
| Review material and labor requirements to decide whether it is more cost-effective | `onet-86-review-material-labor-requirements-decide` |
| Prepare cost and expenditure statements and other necessary documentation at regular intervals | `onet-87-prepare-cost-expenditure-statements-documentation` |
| Prepare and maintain a directory of suppliers, contractors and subcontractors | `onet-88-prepare-maintain-directory-suppliers-contractors` |
| Analyze operations to evaluate performance of a company or its staff in meeting objectives or | `onet-8825-analyze-operations-evaluate-performance-company` |
| Prepare or present reports concerning activities, expenses, budgets, government statutes or rulings | `onet-8834-prepare-present-reports-concerning-expenses` |
| Prepare and file annual tax returns or prepare financial information so that outside accountants can complete tax | `onet-8855-prepare-file-annual-tax-returns` |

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
Example Intake: Assess cost effectiveness of products, projects or services
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-81-assess-cost-effectiveness-products-projects","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Prepare and file annual tax returns or prepare financial information so that outside accountants can complete tax
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-8855-prepare-file-annual-tax-returns","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Submit applications to credit analysts for verification and recommendation
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-3416-submit-applications-credit-verification-recommenda","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
