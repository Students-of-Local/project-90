---
name: onet-2583-charges-services-requested-collect-deposits
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Determine charges for services requested, collect deposits or payments, or arrange for billing | `onet-2583-charges-services-requested-collect-deposits` |
| Verify customers' credit, and establish how the customer will pay for the accommodation | `onet-2611-verify-customers-credit-establish-how` |
| Review accounts and charges with guests during the check out process | `onet-2616-review-accounts-charges-guests-during` |
| Post charges, such as those for rooms, food, liquor, or telephone calls, to ledgers, manually or by using computers | `onet-2617-post-charges-rooms-food-liquor` |
| Prepare invoices, shipping documents, and contracts | `onet-2669-prepare-invoices-shipping-documents-contracts` |
| Verify customer and order information for correctness | `onet-2672-verify-customer-order-correctness-checking` |
| Record data for each employee | `onet-2689-record-data-each-employee-addresses` |
| Examine employee files to answer inquiries and provide information for personnel actions | `onet-2692-examine-employee-files-answer-inquiries` |
| Compile and prepare reports and documents pertaining to personnel activities | `onet-2697-compile-prepare-reports-documents-pertaining` |
| Prepare invoices, reports, memos, letters, financial statements, and other documents | `onet-2771-prepare-invoices-reports-memos-letters` |
| Check preliminary and final proofs for errors and make necessary corrections | `onet-2815-check-preliminary-final-proofs-errors` |
| Prepare research results for publication in form of journals, books, manuals, and film | `onet-3372-prepare-research-results-publication-form` |
| Analyze monthly department budgeting and accounting reports to maintain expenditure controls | `onet-3394-analyze-monthly-department-budgeting-accounting` |
| Compile and analyze accounting records and other data to determine the financial resources required | `onet-3405-compile-analyze-accounting-records-data` |
| Prepare reports to send to customers whose accounts are delinquent | `onet-3426-prepare-reports-send-customers-accounts` |
| Collect taxes from individuals or businesses according to prescribed laws and regulations | `onet-5288-collect-taxes-individuals-businesses-according` |
| Maintain knowledge of tax code changes | `onet-5289-maintain-knowledge-tax-code-changes` |
| Maintain records for each case, including contacts, telephone numbers, and actions taken | `onet-5290-maintain-records-each-case-contacts` |
| Send notices to taxpayers when accounts are delinquent | `onet-5293-send-notices-taxpayers-accounts-delinquent` |
| Notify taxpayers of any overpayment or underpayment, and either issue a refund or request further payment | `onet-5294-notify-taxpayers-any-overpayment-underpayment` |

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
Example Intake: Check preliminary and final proofs for errors and make necessary corrections
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-2815-check-preliminary-final-proofs-errors","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Notify taxpayers of any overpayment or underpayment, and either issue a refund or request further payment
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-5294-notify-taxpayers-any-overpayment-underpayment","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Determine charges for services requested, collect deposits or payments, or arrange for billing
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-2583-charges-services-requested-collect-deposits","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
