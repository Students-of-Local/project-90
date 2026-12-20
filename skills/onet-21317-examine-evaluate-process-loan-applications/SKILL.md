---
name: onet-21317-examine-evaluate-process-loan-applications
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Examine, evaluate, or process loan applications | `onet-21317-examine-evaluate-process-loan-applications` |
| Approve, reject, or coordinate the approval or rejection of lines of credit or commercial, real estate | `onet-21318-approve-reject-coordinate-approval-rejection` |
| Prepare financial or regulatory reports required by laws, regulations, or boards of directors | `onet-21320-prepare-financial-regulatory-reports-required` |
| Develop or analyze information to assess the current or future financial status of firms | `onet-21321-develop-analyze-assess-current-future` |
| Evaluate financial reporting systems, accounting or collection procedures | `onet-21323-evaluate-financial-reporting-accounting-collectio` |
| Review collection reports to determine the status of collections and the amounts of outstanding balances | `onet-21326-review-collection-reports-status-collections` |
| Establish procedures for custody or control of assets, records, loan collateral | `onet-21327-establish-custody-control-assets-records` |
| Review reports of securities transactions or price lists to analyze market conditions | `onet-21329-review-reports-securities-transactions-price` |
| Analyze all aspects of corporate logistics | `onet-21345-analyze-aspects-corporate-logistics-most` |
| Analyze the financial impact of proposed logistics changes | `onet-21349-analyze-financial-impact-proposed-logistics` |
| Analyze expenditures and other financial information to develop plans, policies | `onet-21357-analyze-expenditures-financial-develop-plans` |
| Maintain financial, operational, production, or employment records for farms or ranches | `onet-21380-maintain-financial-operational-production-employm` |
| Determine types or quantities of crops, plants, or livestock to be grown and raised | `onet-21392-types-quantities-crops-plants-livestock` |
| Write budgets to plan recreational activities or programs | `onet-21416-write-budgets-plan-recreational-programs` |
| Monitor costs incurred by project staff to identify budget issues | `onet-21469-monitor-costs-incurred-project-staff` |
| Report project status, such as budget, resources, technical issues, or customer satisfaction, to managers | `onet-21478-report-project-status-budget-resources` |
| Calculate amount of debt and funds available to plan methods of payoff and to estimate time for debt liquidation | `onet-21637-calculate-amount-debt-funds-available` |
| Establish payment priorities according to credit terms and interest rates to reduce clients' overall costs | `onet-21642-establish-payment-priorities-according-credit` |
| Match individuals' needs and eligibility with available financial aid programs to provide informed recommendations | `onet-21645-match-individuals-needs-eligibility-available` |
| Monitor bank vaults to ensure cash balances are correct | `onet-2563-monitor-bank-vaults-cash-balances` |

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
