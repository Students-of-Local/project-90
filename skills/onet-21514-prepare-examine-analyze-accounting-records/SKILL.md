---
name: onet-21514-prepare-examine-analyze-accounting-records
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Prepare, examine, or analyze accounting records, financial statements | `onet-21514-prepare-examine-analyze-accounting-records` |
| Prepare adjusting journal entries | `onet-21515-prepare-adjusting-journal-entries` |
| Review accounts for discrepancies and reconcile differences | `onet-21516-review-accounts-discrepancies-reconcile-differenc` |
| Establish tables of accounts and assign entries to proper accounts | `onet-21517-establish-tables-accounts-assign-entries` |
| Examine inventory to verify journal and ledger entries | `onet-21518-examine-inventory-verify-journal-ledger` |
| Analyze business operations, trends, costs, revenues, financial commitments | `onet-21519-analyze-business-operations-trends-costs` |
| Report to management regarding the finances of establishment | `onet-21520-report-management-regarding-finances-establishmen` |
| Develop, implement, modify, and document recordkeeping and accounting systems | `onet-21521-develop-implement-modify-document-recordkeeping` |
| Evaluate taxpayer finances to determine tax liability | `onet-21522-evaluate-taxpayer-finances-tax-liability` |
| Audit payroll and personnel records to determine unemployment insurance premiums, workers' compensation coverage | `onet-21524-audit-payroll-personnel-records-unemployment` |
| Review taxpayer accounts, and conduct audits on-site, by correspondence, or by summoning taxpayer to office | `onet-21525-review-taxpayer-accounts-conduct-audits` |
| Compute taxes owed and prepare tax returns, ensuring compliance with payment, reporting, or other tax requirements | `onet-21526-compute-taxes-owed-prepare-tax` |
| Conduct pre-implementation audits to determine if systems and programs under development will work as planned | `onet-21530-conduct-pre-implementation-audits-programs` |
| Develop, maintain, or analyze budgets, preparing periodic reports that compare budgeted costs to actual costs | `onet-21531-develop-maintain-analyze-budgets-preparing` |
| Prepare, analyze, or verify annual reports, financial statements, and other records | `onet-21532-prepare-analyze-verify-annual-reports` |
| Process invoices for payment | `onet-21533-process-invoices-payment` |
| Review data about material assets, net worth, liabilities, capital stock, surplus, income, or expenditures | `onet-21534-review-data-about-material-assets` |
| Compute final estimation of property values, taking into account such factors as depreciation, replacement costs | `onet-21549-compute-final-estimation-property-values` |
| Calculate tax bills for properties by multiplying assessed values by jurisdiction tax rates | `onet-21575-calculate-tax-bills-properties-multiplying` |
| Determine taxability of properties | `onet-21578-taxability-properties-methods-field-inspection` |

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
