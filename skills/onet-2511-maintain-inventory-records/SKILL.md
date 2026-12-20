---
name: onet-2511-maintain-inventory-records
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Maintain inventory records | `onet-2511-maintain-inventory-records` |
| Prepare purchase orders and expense reports | `onet-2514-prepare-purchase-orders-expense-reports` |
| Process and issue employee paychecks and statements of earnings and deductions | `onet-2515-process-issue-employee-paychecks-statements` |
| Compute wages and deductions, and enter data into computers | `onet-2516-compute-wages-deductions-enter-data` |
| Compile employee time, production, and payroll data from time sheets and other records | `onet-2517-compile-employee-time-production-payroll` |
| Review time sheets, work charts, wage computation | `onet-2518-review-time-sheets-charts-wage` |
| Verify attendance, hours worked, and pay adjustments, and post information onto designated records | `onet-2519-verify-attendance-hours-worked-pay` |
| Record employee information | `onet-2520-record-employee-exemptions-transfers-resignations` |
| Issue and record adjustments to pay related to previous errors or retroactive increases | `onet-2521-issue-record-adjustments-pay-previous` |
| Complete, verify, and process forms and documentation for administration of benefits | `onet-2527-complete-verify-process-forms-documentation` |
| Prepare and balance period-end reports, and reconcile issued payrolls to bank statements | `onet-2528-prepare-balance-period-end-reports` |
| Compile statistical reports, statements, and summaries related to pay and benefits accounts | `onet-2529-compile-statistical-reports-statements-summaries` |
| Calculate costs of orders, and charge or forward invoices to appropriate accounts | `onet-2540-calculate-costs-orders-charge-forward` |
| Check shipments when they arrive | `onet-2541-check-shipments-they-arrive-orders` |
| Monitor in-house inventory movement and complete inventory transfer forms for bookkeeping purposes | `onet-2546-monitor-house-inventory-movement-complete` |
| Balance currency, coin, and checks in cash drawers at ends of shifts and calculate daily transactions | `onet-2549-balance-currency-coin-checks-cash` |
| Examine checks for endorsements and to verify other information | `onet-2552-examine-checks-endorsements-verify-dates` |
| Identify transaction mistakes when debits and credits do not balance | `onet-2555-identify-transaction-mistakes-debits-credits` |
| Sort and file deposit slips and checks | `onet-2565-sort-file-deposit-slips-checks` |
| Issue checks to bond owners in settlement of transactions | `onet-2573-issue-checks-bond-owners-settlement` |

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
Example Intake: Prepare and balance period-end reports, and reconcile issued payrolls to bank statements
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-2528-prepare-balance-period-end-reports","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Issue checks to bond owners in settlement of transactions
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-2573-issue-checks-bond-owners-settlement","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Maintain inventory records
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-2511-maintain-inventory-records","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
