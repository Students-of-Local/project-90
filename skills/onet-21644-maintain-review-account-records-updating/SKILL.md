---
name: onet-21644-maintain-review-account-records-updating
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Maintain and review account records, updating and recategorizing them according to status changes | `onet-21644-maintain-review-account-records-updating` |
| Review accounts to determine write-offs for collection agencies | `onet-21646-review-accounts-write-offs-collection` |
| Review billing for accuracy | `onet-21647-review-billing-accuracy` |
| Post stop-payment notices to prevent payment of protested checks | `onet-23237-post-stop-payment-notices-prevent` |
| Verify accuracy of billing data and revise any errors | `onet-23238-verify-accuracy-billing-data-revise` |
| Prepare itemized statements, bills, or invoices and record amounts due for items purchased or services rendered | `onet-23240-prepare-itemized-statements-bills-invoices` |
| Perform bookkeeping work, including posting data or keeping other records concerning costs of goods or services or | `onet-23241-perform-bookkeeping-posting-data-keeping` |
| Review documents, such as purchase orders, sales tickets, charge slips, or hospital records | `onet-23245-review-documents-purchase-orders-sales` |
| Route statements for mailing or over-the-counter delivery to customers | `onet-23247-route-statements-mailing-over-counter` |
| Compare previously prepared bank statements with canceled checks and reconcile discrepancies | `onet-23251-compare-previously-prepared-bank-statements` |
| Track accumulated hours and dollar amounts charged to each client job to calculate client fees | `onet-23256-track-accumulated-hours-dollar-amounts` |
| Update manuals when rates, rules, or regulations are amended | `onet-23257-update-manuals-rates-rules-regulations` |
| Compute credit terms, discounts, shipment charges, or rates for goods or services to complete billing documents | `onet-23258-compute-credit-terms-discounts-shipment` |
| Review compiled data on operating costs and revenues to set rates | `onet-23260-review-compiled-data-operating-costs` |
| Compile reports of cost factors, such as labor, production, storage, and equipment | `onet-23263-compile-reports-cost-factors-labor` |
| Create billing documents, shipping labels, credit memorandums, or credit forms | `onet-23264-create-billing-documents-shipping-labels` |
| Perform record checks on past or current licensees, as required by investigations | `onet-23280-perform-record-checks-past-current` |
| Compile and analyze credit information gathered by investigation | `onet-23298-compile-analyze-credit-gathered-investigation` |
| Evaluate customers' computerized credit records and payment histories to decide whether to approve new credit | `onet-23301-evaluate-customers-computerized-credit-records` |
| Prepare credit cards or charge account plates | `onet-23307-prepare-credit-cards-charge-account` |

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
