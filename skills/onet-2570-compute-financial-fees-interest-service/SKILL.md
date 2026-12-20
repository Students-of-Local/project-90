---
name: onet-2570-compute-financial-fees-interest-service
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Compute financial fees, interest, and service charges | `onet-2570-compute-financial-fees-interest-service` |
| Perform patient services, such as answering the telephone or assisting patients with financial or medical questions | `onet-2636-perform-patient-services-answering-telephone` |
| Prepare reports to provide answers in response to specific problems | `onet-2637-prepare-reports-provide-answers-response` |
| Collect and analyze data, such as studying old records | `onet-2641-collect-analyze-data-studying-old` |
| Monitor and analyze sales promotion results to determine cost effectiveness of promotion campaigns | `onet-3233-monitor-analyze-sales-promotion-results` |
| Develop budgets or approve expenditures for supplies, materials, or human resources, ensuring that materials | `onet-33-develop-budgets-approve-expenditures-supplies` |
| Prepare and submit budget estimates, progress reports, or cost tracking reports | `onet-3326-prepare-submit-budget-estimates-progress` |
| Perform multifactor data and cost analyses that may be used | `onet-3362-perform-multifactor-data-cost-analyses` |
| Match appropriations for specific programs with appropriations for broader programs | `onet-3397-match-appropriations-programs-appropriations-broad` |
| Summarize budgets and submit recommendations for the approval or disapproval of funds requests | `onet-3399-summarize-budgets-submit-recommendations-approval` |
| Review processing schedules or production orders to make decisions concerning inventory requirements | `onet-34-review-processing-schedules-production-orders` |
| Review operating budgets to analyze trends affecting budget needs | `onet-3401-review-operating-budgets-analyze-trends` |
| Examine budget estimates for completeness, accuracy, and conformance with procedures and regulations | `onet-3402-examine-budget-estimates-completeness-accuracy` |
| Perform cost-benefit analyses to compare operating programs, review financial requests | `onet-3403-perform-cost-benefit-analyses-compare` |
| Interpret budget directives and establish policies for carrying out directives | `onet-3404-interpret-budget-directives-establish-policies` |
| Approve loans within specified limits, and refer loan applications outside those limits to management for approval | `onet-3407-approve-loans-specified-limits-refer` |
| Analyze applicants' financial status, credit, and property evaluations to determine feasibility of granting loans | `onet-3409-analyze-applicants-financial-status-credit` |
| Review and update credit and loan files | `onet-3412-review-update-credit-loan-files` |
| Review loan agreements to ensure that they are complete and accurate according to policy | `onet-3413-review-loan-agreements-they-complete` |
| Compute payment schedules | `onet-3414-compute-payment-schedules` |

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
