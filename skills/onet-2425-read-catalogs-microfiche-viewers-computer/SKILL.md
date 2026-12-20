---
name: onet-2425-read-catalogs-microfiche-viewers-computer
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Read catalogs, microfiche viewers, or computer displays to determine replacement part stock numbers and prices | `onet-2425-read-catalogs-microfiche-viewers-computer` |
| Prepare sales slips or sales contracts | `onet-2429-prepare-sales-slips-sales-contracts` |
| Maintain assigned account bases while developing new accounts | `onet-4581-maintain-assigned-account-bases-while` |
| Process all correspondence and paperwork related to accounts | `onet-4582-process-correspondence-paperwork-accounts` |
| Prepare promotional plans, sales literature, media kits, and sales contracts, using computer | `onet-4592-prepare-promotional-plans-sales-literature` |
| Write sales outlines for use by staff | `onet-4598-write-sales-outlines-use-staff` |
| Record names, addresses, purchases, and reactions of prospects contacted | `onet-4622-record-names-addresses-purchases-reactions` |
| Adjust sales scripts to better target the needs and interests of specific individuals | `onet-4623-adjust-sales-scripts-better-target` |
| Maintain records of contacts, accounts, and orders | `onet-4627-maintain-records-contacts-accounts-orders` |
| Monitor sales activities to ensure that customers receive satisfactory service and quality goods | `onet-658-monitor-sales-customers-receive-satisfactory` |
| Estimate consumer demand and determine the types and amounts of goods to be sold | `onet-670-estimate-consumer-demand-types-amounts` |
| Review inventory and sales records to prepare reports for management and budget departments | `onet-673-review-inventory-sales-records-prepare` |
| Establish credit policies and operating procedures | `onet-676-establish-credit-policies-operating` |
| Prepare rental forms, obtaining customer signature and other information, such as required licenses | `onet-684-prepare-rental-forms-obtaining-customer` |
| Maintain knowledge of current sales and promotions, policies regarding payment and exchanges | `onet-696-maintain-knowledge-current-sales-promotions` |
| Compute sales prices, total purchases, and receive and process cash or credit payment | `onet-697-compute-sales-prices-total-purchases` |
| Maintain records related to sales | `onet-698-maintain-records-sales` |
| Reconcile daily summaries of transactions to balance books | `onet-7005-reconcile-daily-summaries-transactions-balance` |
| Estimate and quote trade-in allowances | `onet-714-estimate-quote-trade-allowances` |
| Collect payment for transportation and accommodations from customer | `onet-737-collect-payment-transportation-accommodations-custo` |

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
