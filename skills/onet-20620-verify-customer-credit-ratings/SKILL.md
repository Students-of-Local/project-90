---
name: onet-20620-verify-customer-credit-ratings
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Verify customer credit ratings | `onet-20620-verify-customer-credit-ratings` |
| Record and maintain information on clients, vendors, and travel packages | `onet-20900-record-maintain-clients-vendors-travel` |
| Complete sales order tickets and submit for processing of client-requested transactions | `onet-23197-complete-sales-order-tickets-submit` |
| Report all positions or trading results | `onet-23198-report-positions-trading-results` |
| Develop financial plans, based on analysis of clients' financial status | `onet-23204-develop-financial-plans-analysis-clients` |
| Review all securities transactions to ensure accuracy of information and conformance | `onet-23205-review-securities-transactions-accuracy-conforman` |
| Track and analyze factors that affect price movement | `onet-23208-track-analyze-factors-affect-price` |
| Evaluate costs and revenue of agreements to determine continued profitability | `onet-23211-evaluate-costs-revenue-agreements-continued` |
| Calculate costs for billings or commissions | `onet-23213-calculate-costs-billings-commissions` |
| Prepare financial reports to monitor client or corporate finances | `onet-23214-prepare-financial-reports-monitor-client` |
| Prepare and send requests for price quotations to all companies in a particular market | `onet-23219-prepare-send-requests-price-quotations` |
| Compute and compare costs of services | `onet-23224-compute-compare-costs-services` |
| Create forms or agreements to complete sales | `onet-23227-create-forms-agreements-complete-sales` |
| Identify prospective customers using business directories, leads from clients | `onet-23231-identify-prospective-customers-business-directori` |
| Monitor market conditions, innovations, and competitors' services, prices, and sales | `onet-23234-monitor-market-conditions-innovations-competitors` |
| Establish or identify prices of goods, services, or admission, and tabulate bills | `onet-2405-establish-identify-prices-goods-services` |
| Calculate total payments received during a time period, and reconcile this with total sales | `onet-2411-calculate-total-payments-received-during` |
| Compute and record totals of transactions | `onet-2412-compute-record-totals-transactions` |
| Compile and maintain non-monetary reports and records | `onet-2421-compile-maintain-monetary-reports-records` |
| Post charges against guests' or patients' accounts | `onet-2423-post-charges-against-guests-patients` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split quoted strings on `;`, `|`, or `=`.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even unusual or double-underscore keys like `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Sample Quota Check
Reference parameters:
- __flag__: 1
- max_units: 16
- tag: d4

Output:
{"workflow":"<matching-workflow-slug>","fields":{"__flag__":1,"max_units":16,"tag":"d4"}}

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

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
