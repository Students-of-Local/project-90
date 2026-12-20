---
name: onet-2539-track-status-requisitions-contracts-orders
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Track the status of requisitions, contracts, and orders | `onet-2539-track-status-requisitions-contracts-orders` |
| Compare suppliers' bills with bids and purchase orders to verify accuracy | `onet-2542-compare-suppliers-bills-bids-purchase` |
| Enter customers' transactions into computers to record transactions and issue computer-generated receipts | `onet-2553-enter-customers-transactions-computers-record` |
| Process and maintain records of customer loans | `onet-2567-process-maintain-records-customer-loans` |
| Complete contract forms, prepare change of address records, or issue service discontinuance orders, using computers | `onet-2584-complete-contract-forms-prepare-change` |
| Sort or classify information according to guidelines | `onet-2597-sort-classify-according-guidelines-content` |
| Record guest comments or complaints, referring customers to managers as necessary | `onet-2622-record-guest-comments-complaints-referring` |
| Review orders for completeness according to reporting procedures and forward incomplete orders | `onet-2675-review-orders-completeness-according-reporting` |
| Notify departments when supplies of specific items are low, or when orders would deplete available supplies | `onet-2684-notify-departments-supplies-low-orders` |
| Calculate and compile order-related statistics, and prepare reports for management | `onet-2686-calculate-compile-order-statistics-prepare` |
| Schedule and confirm appointments for clients, customers, or supervisors | `onet-2801-schedule-confirm-appointments-clients-customers` |
| Complete forms for sales orders | `onet-4643-complete-forms-sales-orders` |
| Determine cash requirements for windows and order all necessary currency, coins, or chips | `onet-4666-cash-requirements-windows-order-currency` |
| Collect and record customer deposits and fees and issue receipts, using computers | `onet-4728-collect-record-customer-deposits-fees` |
| Analyze data to determine answers to questions from customers or members of the public | `onet-752-analyze-data-answers-questions-customers` |
| Schedule and coordinate transfer and delivery of security certificates between companies, departments | `onet-8147-schedule-coordinate-transfer-delivery-security` |
| Prepare forms, such as receipts, withdrawal orders, transmittal papers, or transfer confirmations | `onet-8148-prepare-forms-receipts-withdrawal-orders` |
| Compute total holdings, dividends, interest, transfer taxes, brokerage fees | `onet-8151-compute-total-holdings-dividends-interest` |
| Prepare reports summarizing daily transactions and earnings for individual customer accounts | `onet-8152-prepare-reports-summarizing-daily-transactions` |
| Design, implement, or evaluate staff training and development programs, customer service initiatives | `onet-9723-design-implement-evaluate-staff-training` |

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
Example Intake: Schedule and confirm appointments for clients, customers, or supervisors
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-2801-schedule-confirm-appointments-clients-customers","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Design, implement, or evaluate staff training and development programs, customer service initiatives
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-9723-design-implement-evaluate-staff-training","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Track the status of requisitions, contracts, and orders
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-2539-track-status-requisitions-contracts-orders","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
