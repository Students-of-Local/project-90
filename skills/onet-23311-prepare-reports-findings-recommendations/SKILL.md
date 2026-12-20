---
name: onet-23311-prepare-reports-findings-recommendations
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Prepare reports of findings and recommendations | `onet-23311-prepare-reports-findings-recommendations` |
| Prepare and file payroll tax returns | `onet-23954-prepare-file-payroll-tax-returns` |
| Trace delinquent customers to new addresses by inquiring at post offices, telephone companies, credit bureaus | `onet-2483-trace-delinquent-customers-new-addresses` |
| Check figures, postings, and documents for correct entry, mathematical accuracy, and proper codes | `onet-2486-check-figures-postings-documents-correct` |
| Classify, record, and summarize numerical and financial data to compile and keep financial records | `onet-2490-classify-record-summarize-numerical-financial` |
| Calculate, prepare, and issue bills, invoices, account statements | `onet-2491-calculate-prepare-issue-bills-invoices` |
| Compile statistical, financial, accounting | `onet-2492-compile-statistical-financial-accounting-auditing` |
| Code documents according to company procedures | `onet-2493-code-documents-according-company` |
| Reconcile or note and report discrepancies found in records | `onet-2496-reconcile-note-report-discrepancies-found` |
| Perform financial calculations, such as amounts due, interest charges, balances, discounts, equity, and principal | `onet-2497-perform-financial-calculations-amounts-due` |
| Prepare bank deposits by compiling data from cashiers, verifying and balancing receipts, and sending cash, checks | `onet-2499-prepare-bank-deposits-compiling-data` |
| Receive, record, and bank cash, checks, and vouchers | `onet-2500-receive-record-bank-cash-checks` |
| Calculate and prepare checks for utilities, taxes, and other payments | `onet-2501-calculate-prepare-checks-utilities-taxes` |
| Reconcile records of bank transactions | `onet-2503-reconcile-records-bank-transactions` |
| Prepare trial balances of books | `onet-2504-prepare-trial-balances-books` |
| Monitor status of loans and accounts to ensure that payments are up to date | `onet-2505-monitor-status-loans-accounts-payments` |
| Compile budget data and documents, based on estimated revenues and expenses and previous budgets | `onet-2507-compile-budget-data-documents-estimated` |
| Calculate costs of materials, overhead, and other expenses, based on estimates, quotations and price lists | `onet-2508-calculate-costs-overhead-expenses-estimates` |
| Match order forms with invoices, and record the necessary information | `onet-2509-match-order-forms-invoices-record` |
| Complete and submit tax forms and returns, workers' compensation forms, pension contribution forms | `onet-2510-complete-submit-tax-forms-returns` |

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
Example Intake: Prepare bank deposits by compiling data from cashiers, verifying and balancing receipts, and sending cash, checks
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-2499-prepare-bank-deposits-compiling-data","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Complete and submit tax forms and returns, workers' compensation forms, pension contribution forms
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-2510-complete-submit-tax-forms-returns","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Prepare reports of findings and recommendations
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-23311-prepare-reports-findings-recommendations","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
