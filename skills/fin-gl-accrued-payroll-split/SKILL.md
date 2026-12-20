---
name: fin-gl-accrued-payroll-split
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Biweekly payroll straddling month-end to workday accrual & Day-1 reversal | `fin-gl-accrued-payroll-split` |
| Employee PTO hour balances + pay rates + cap/forfeiture rules to PTO JE | `fin-gl-accrued-pto-rollforward` |
| Adyen settlement detail CSV (IC++, scheme fees, markup) to fee-audit JE | `fin-gl-adyen-interchange-icpp` |
| Amazon Seller Central settlement flat file to FBA/ad/reserve/payout JE | `fin-gl-amazon-fba-settlement-je` |
| Apple App Store & Google Play monthly financial CSV to gross/store-fee JE | `fin-gl-appstore-play-payout-tie` |
| Braintree & Amex OptBlue batch files to gross/discount/net bank tie-out | `fin-gl-braintree-amex-optblue` |
| ISO 20022 camt.053 XML bank statement to OPBD/CLBD & Ntry ledger tie-out | `fin-gl-camt053-xml-recon` |
| Month-end close task list + durations + dependencies to critical path JSON | `fin-gl-close-checklist-dag-path` |
| Opening inventory + purchases + freight - physical count to COGS/shrink JE | `fin-gl-cogs-inventory-shrink-je` |
| Corporate card monthly statement vs approved T&E batches to personal/open | `fin-gl-corp-card-amex-stmt-tie` |
| On-chain UTXO/ERC-20 txns + exchange CSV to corporate custody & gas JE | `fin-gl-crypto-custody-gas-recon` |
| Book-vs-tax temporary basis diffs (FA/NOL/accruals) to ending DTA/DTL sched | `fin-gl-dta-dtl-basis-rollfwd` |
| Common stock, APIC, treasury, AOCI & RE events to Statement of Equity tie | `fin-gl-equity-statement-asc505` |
| Escrow bank statement + trust ledger + client trial balance to 3-way tie | `fin-gl-escrow-three-way-trust` |
| ESPP 15% discount + 6m/24m lookback inputs to ASC 718 comp expense sched | `fin-gl-espp-lookback-asc718` |
| Intercompany fixed-asset sale gain + dep delta to consolidated basis JE | `fin-gl-interco-fa-gain-elim` |
| Upstream/downstream IC inventory sales + ending unsold % to profit elim | `fin-gl-interco-inv-profit-elim` |
| Eng sprint logs (prelim/app-dev/post-impl) to ASC 350-40 capitalized SW | `fin-gl-internal-sw-cap-350-40` |
| SKU inventory cost vs selling price minus disposal cost to ASC 330 NRV JE | `fin-gl-lcm-nrv-writedown-330` |
| FIFO vs LIFO valuation layers to LIFO reserve delta & liquidation impact | `fin-gl-lifo-reserve-conformity` |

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
Example Intake: On-chain UTXO/ERC-20 txns + exchange CSV to corporate custody & gas JE
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"fin-gl-crypto-custody-gas-recon","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: FIFO vs LIFO valuation layers to LIFO reserve delta & liquidation impact
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"fin-gl-lifo-reserve-conformity","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Biweekly payroll straddling month-end to workday accrual & Day-1 reversal
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"fin-gl-accrued-payroll-split","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
