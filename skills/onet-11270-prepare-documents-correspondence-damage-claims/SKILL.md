---
name: onet-11270-prepare-documents-correspondence-damage-claims
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Prepare documents and correspondence | `onet-11270-prepare-documents-correspondence-damage-claims` |
| Record applications for loan and credit, loan information, and disbursements of funds, using computers | `onet-11296-record-applications-loan-credit-loan` |
| Prepare and type loan applications, closing documents, legal documents, letters, forms, government notices | `onet-11297-prepare-type-loan-applications-closing` |
| Check value of customer collateral to be held as loan security | `onet-11300-check-value-customer-collateral-held` |
| Read source documents such as canceled checks, sales reports, or bills | `onet-11401-read-source-documents-canceled-checks` |
| Review catalogs, industry periodicals, directories, trade journals | `onet-1152-review-catalogs-industry-periodicals-directories` |
| Review individual or commercial customer files to identify and select delinquent accounts for collection | `onet-1256-review-individual-commercial-customer-files` |
| Prepare periodic accounting statements for clients | `onet-12874-prepare-periodic-accounting-statements-clients` |
| Compute prices for services and receive payment, or provide supervisors with billing information | `onet-13291-compute-prices-services-receive-payment` |
| Create, manage, or automate orders or invoices, using order management or invoicing software | `onet-15710-create-manage-automate-orders-invoices` |
| Create or maintain database of customer accounts | `onet-15711-create-maintain-database-customer-accounts` |
| Select and purchase technical web services | `onet-15716-select-purchase-technical-web-services` |
| Calculate purchase subtotals, taxes, and shipping costs for submission to customers | `onet-15730-calculate-purchase-subtotals-taxes-shipping` |
| Calculate revenue, sales, and expenses, using financial accounting or spreadsheet software | `onet-15735-calculate-revenue-sales-expenses-financial` |
| Analyze financial data to detect irregularities in areas such as billing trends, financial relationships | `onet-16057-analyze-financial-data-detect-irregularities` |
| Prepare invoices or cost quotations for freight transportation | `onet-17696-prepare-invoices-cost-quotations-freight` |
| Prepare and process payroll information | `onet-18561-prepare-process-payroll` |
| Process paperwork for new employees and enter employee information into the payroll system | `onet-18562-process-paperwork-new-employees-enter` |
| Perform bookkeeping activities, such as balancing accounts and conducting nightly audits | `onet-18566-perform-bookkeeping-balancing-accounts-conducting` |
| Process, verify, and maintain personnel related documentation | `onet-18572-process-verify-maintain-personnel-documentation` |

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
Example Intake: Create or maintain database of customer accounts
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-15711-create-maintain-database-customer-accounts","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Process, verify, and maintain personnel related documentation
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-18572-process-verify-maintain-personnel-documentation","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Prepare documents and correspondence
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-11270-prepare-documents-correspondence-damage-claims","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
