---
name: fin-ar-multi-rate-tax-refund
description: Route unstructured operational memos to 1 of 19 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Partial invoice refund + state/county/city tax components to exact tax credit | `fin-ar-multi-rate-tax-refund` |
| Warranty repair labor/parts log + OEM recovery rules to supplier AR claim | `fin-ar-oem-warranty-backcharge` |
| Aged customer credit balances (>30d) to verified AP refund disbursement CSV | `fin-ar-overpay-refund-batch` |
| Retail tenant monthly sales CSV vs natural/artificial breakpoint to % rent | `fin-ar-retail-pct-rent-overage` |
| Client upfront retainer balances + approved time/expense log to overage AR | `fin-ar-retainer-deplete-overage` |
| Stripe Connect destination-charge CSV to platform fee & transfer journal | `fin-gl-stripe-connect-dest-je` |
| Stripe dispute & balance-tx CSV to chargeback reserve & won-fee reversal JE | `fin-gl-stripe-dispute-reserve` |
| Head-lease ROU vs sublease PV receipts to intermediate-lessor schedule | `fin-gl-sublease-net-inv-asc842` |
| Acquired entity CoA trial balance + crosswalk map to parent GAAP TB rollup | `fin-gl-subsidiary-coa-mapping` |
| GL suspense & ask-my-accountant ledgers to non-zero & >30d stale flags | `fin-gl-suspense-clearing-audit` |
| Taxable vs exempt revenues + residual input VAT pool to pro-rata reclaim | `fin-tax-vat-partial-exemption` |
| 4 quarters of Form 941 vs annual W-2/W-3 Box 1/2/3/4/5/6 exact tie-out | `fin-tax-w2-w3-4q-941-recon` |
| Employee 2020+ W-4 Steps 2-4 + pre-tax deductions + pay freq to Pub 15-T | `fin-tax-w4-pub15t-withholding` |
| Washington employee payroll + verified ESD exemption letters to WA Cares | `fin-tax-wa-cares-ltc-exempt` |
| 1099 contractor engagement facts (control/tools/exclusivity) to ABC audit | `fin-tax-worker-abc-20factor` |
| Payroll run CSV to gross/employer-tax/net journal & tie-out | `payroll-register-verify` |
| State-by-state order CSV to economic-nexus threshold & tax rollup | `sales-tax-nexus-rollup` |
| Stripe/Square payout CSV to gross/fee/refund/net journal summary | `stripe-payout-reconcile` |
| GL account balances CSV to balanced Trial Balance & anomaly report | `trial-balance-check` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from a single word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys from below into your output unless that exact `- key:` line is in the incoming memo.
   - NEVER turn words or symbols (`+`, `&`, `/`) from the title line into keys, and NEVER split prose inside a single text bullet (e.g. `- note_text: Caller ref AB12. code X9.`) into extra keys. If the incoming memo has 1 bullet, `"fields"` has ONLY that 1 key.
   - Unquoted integers become JSON numbers (`8` -> `8`, `-5` -> `-5`). Unquoted `true`/`false`/`null` become JSON booleans/null.
   - ALREADY-QUOTED bullet values (e.g. `- cols: "id,name,status"`, `- code: "24"`, `- rows_csv: "k,v\n1,a\n2,b"`) are ALREADY valid JSON string literals: copy the JSON string directly as `"cols":"id,name,status"`, `"code":"24"`, `"rows_csv":"k,v\n1,a\n2,b"`. NEVER add a second pair of escaped quotes (`"\"id,name,status\""`), NEVER double-escape `\n` into `\\n`, NEVER leave a stray trailing `\"` before the closing quote, and NEVER unquote `"24"` to `24`.
   - `[...]` arrays (including `[1250]` and arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: copy EVERY key and value inside every object verbatim. Never drop a key, merge adjacent key/values, unwrap `[1250]` to `"1250"`, or parse quoted strings into objects/arrays.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop any bullet (even keys named `fields`, `fields_n`, `workflow`, or `__flag__`), never expand abbreviated keys (`btch_sz` stays `btch_sz`), keep every inner character (`'`, `^`, `~`, `=`, `?`, `,`) unchanged. Output minified JSON only, no prose or fences.

## Examples (format only, never copy these sample keys into real outputs)

Input:
Subject: Sample Batch Import
Please review and process the following request details:
- btch_sz: 8
- cols: id,name,status
- rows_csv: "k,v\n1,a\n2,b"
- fields: 3

Output:
{"workflow":"<exact-column-2-slug>","fields":{"btch_sz":8,"cols":"id,name,status","rows_csv":"k,v\n1,a\n2,b","fields":3}}

Input:
Ticket: Sample Item Audit
Incoming operational details below:
- items: [{"a":1,"b":"x","c":true}]
- nums: [1250]
- code: "24"
- expr: "k='a'|v=x; y?="

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"a":1,"b":"x","c":true}],"nums":[1250],"code":"24","expr":"k='a'|v=x; y?="}}

Input:
Memo - Sample Freeform Intake
Recorded parameters from intake:
- note_text: Caller ref AB12. code X9. status ok.

Output:
{"workflow":"<exact-column-2-slug>","fields":{"note_text":"Caller ref AB12. code X9. status ok."}}

Input:
Work Request: Tank A & B + Pressure/Temp Log
Submitted values for verification:
- psi_in: 45

Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}

Input:
Ticket: Tank A & B + Pressure/Temp Log
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
