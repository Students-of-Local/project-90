---
name: cx-sub-box-cutoff-bill-calc
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Subscription box skip/pause/swap events + cutoff window to next-cycle bill CSV | `cx-sub-box-cutoff-bill-calc` |
| Inbound PO promise-dates & warehouse receiving CSV to vendor OTIF % scorecard | `cx-supplier-otif-scorecard` |
| Parent-child apparel CSV to missing Size x Color matrix combinations & orphans | `cx-variant-matrix-gap-audit` |
| Wholesale purchase receipts + co-op MDF % terms to claimable ad-fund balance | `cx-vendor-coop-ad-accrual-tie` |
| Defective customer RMA log + wholesale PO cost to supplier credit-memo claim | `cx-vendor-defective-claim-tie` |
| Bond clean price + multi-call schedule to YTC, YTM & Yield-to-Worst | `fin-tres-callable-bond-ytc-ytw` |
| AR, Inventory, AP, Revenue & COGS balances to DSO, DIO, DPO & CCC days | `fin-tres-ccc-dso-dio-dpo-tieout` |
| CP tranches (par, discount bps, dealer bps & days) to effective cost | `fin-tres-commercial-paper-roll` |
| Quarterly EBITDA, capex, cash tax, debt & P&I to DSCR/FCCR covenant | `fin-tres-covenant-dscr-fccr-lev` |
| Multi-step CRR binomial lattice params to American option & exercise | `fin-tres-crr-binomial-american` |
| X12 271 AAA segment rejection & follow-up action-code parser | `med-x12-271-aaa-reject-parse` |
| X12 271 calendar-year total vs remaining deductible & OOP-max math | `med-x12-271-accumulator-net-calc` |
| Scheduled clinic patient batch 271 responses to delta change alert CSV | `med-x12-271-batch-roster-diff` |
| Dual-plan 271 responses to active effective-date overlap & gap audit | `med-x12-271-dual-coverage-overlap` |
| X12 271 EB segments to structured deductible, copay, coinsurance & OOP JSON | `med-x12-271-eb-benefit-extract` |
| Shopify/Woo/Stripe order webhook JSON to canonical order schema | `order-webhook-normalize` |
| Unstructured vendor copy to faceted attribute filter JSON | `product-attr-extract` |
| Plain-English discount campaign to test-verified promo rule JSON | `promo-rule-matrix` |
| Customer product reviews batch to aspect/defect taxonomy CSV | `review-aspect-tagger` |
| Return/RMA request + order date to policy-verified routing JSON | `rma-eligibility-route` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words from the title line into fields!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"req":"^1.2.0","tag":"d4"}}

Input:
Ticket: Sample Table Import
Incoming operational details below:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Memo - Sample Spec Audit
Recorded parameters from intake:
- site: s1
- code: "24"
- cfg_yaml: "k='a'|v=x; k='b'|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<exact-column-2-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k='a'|v=x; k='b'|v=y?=","nums":[1250],"win":90}}

Input:
Work Request: Pressure + Temp/Flow/Valve Calibration Table
Submitted values for verification:
- psi_in: 45

Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}
