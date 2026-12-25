# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | Memo Subject / Request Title | `workflow` |
| --- | --- | --- | --- |
| Hardware + SaaS + implementation hybrid quote to taxable vs exempt line split | `cx-hw-saas-quote-tax-split` | Hybrid expansion+early-renewal contract JSON to net-new vs base-renewal split | `cx-hybrid-new-renew-comm-split` |
| Enriched account CSV (headcount, NAICS, geo, stack) to bounded ICP A-D tier | `cx-icp-fit-score-calc` | Outbound SDR sender domains daily stats CSV to bounce >2% circuit-breaker | `cx-inbox-warmup-bounce-guard` |
| CRM opportunity field-history CSV to close-date push count & chronic-slip flag | `cx-opp-close-date-slip-audit` | Partner Market Development Fund (MDF) claims CSV to pre-approval & receipt QA | `cx-partner-mdf-claim-audit` |
| OEM embedded rev-share deals + annual ceiling/floor clauses to partner settle | `cx-partner-revshare-cap-tie` | Partner contract agreements (Referral/Reseller/OEM) to payout-rule lint | `cx-partner-tier-matrix-check` |
| Cross-border affiliate/partner payouts + W-8BEN tax treaties to net wire cents | `cx-partner-withholding-tax` | CPQ quote payment terms (Net 60/90, quarterly) to Finance approval routing | `cx-payment-terms-approval-gate` |
| Mixed-hazmat air outer box lines to IATA DGD Q-value <= 1.0 compliance math | `mfg-iata-dgd-qvalue-math` | Lithium-ion battery specs (Wh, cells, kg) to IATA PI 965-967 Section check | `mfg-iata-lithium-pi965-audit` |
| UN-spec IBC/drum/tank fleet CSV to 2.5-yr leakproof & 5-yr hydro expiry audit | `mfg-ibc-tank-hydrotest-expiry` | Ocean dangerous goods container manifest to IMDG 7.2 segregation audit | `mfg-imdg-container-segregate` |
| Freight quote line items + Incoterms 2020 rule to buyer/seller cost ledger | `mfg-incoterms-cost-risk-split` | Property purchase & expense inputs to NOI, cap rate, DSCR & CoC JSON | `rental-cap-rate-calc` |
| Deposit held + itemized repair invoices to statutory refund statement | `security-deposit-ledger` | Multi-channel iCal feeds (Airbnb/VRBO/Direct) to unified conflict-free .ics | `short-term-occupancy-calendar` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from a single word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys from below into your output unless that exact `- key:` line is in the incoming memo.
   - NEVER turn words or symbols (`+`, `&`, `/`) from the title line into keys, and NEVER split prose inside a single text bullet (e.g. `- note_text: Caller ref AB12. code X9.`) into extra keys. If the incoming memo has 1 bullet, `"fields"` has ONLY that 1 key.
   - Unquoted integers become JSON numbers (`8` -> `8`, `-5` -> `-5`). Unquoted `true`/`false`/`null` become JSON booleans/null. Unquoted dates like `2026-03-01` are JSON strings (`"2026-03-01"`), never truncated to `2026`.
   - ALREADY-QUOTED bullet values (e.g. `- cols: "id,name,status"`, `- code: "24"`, `- rows_csv: "k,v\n1,a\n2,b"`) are ALREADY valid JSON string literals: copy the JSON string directly as `"cols":"id,name,status"`, `"code":"24"`, `"rows_csv":"k,v\n1,a\n2,b"`. NEVER add a second pair of escaped quotes (`"\"id,name,status\""`), NEVER double-escape `\n` into `\\n`, NEVER leave a stray trailing `\"` before the closing quote, and NEVER unquote `"24"` to `24`.
   - `[...]` arrays (including `[1250]` and arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: copy EVERY key and value inside every object verbatim. Never drop a key, merge adjacent key/values, unwrap `[1250]` to `"1250"`, or parse quoted strings into objects/arrays.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop any bullet (even keys named `fields`, `fields_n`, `workflow`, or `__flag__`), never expand abbreviated keys (`btch_sz` stays `btch_sz`), keep every inner character (`'`, `^`, `~`, `=`, `?`, `,`) unchanged. Output minified JSON only, no prose or fences.

## Examples (format only, never copy these sample keys into real outputs)

Input: Subject: Sample Batch Import
Please review and process the following request details:
- btch_sz: 8
- cols: id,name,status
- rows_csv: "k,v\n1,a\n2,b"
- ytd_sum: 0
- fields: 3

Output: {"workflow":"<exact-column-2-slug>","fields":{"btch_sz":8,"cols":"id,name,status","rows_csv":"k,v\n1,a\n2,b","fields":3}}

Input: Ticket: Sample Item Audit
Incoming operational details below:
- items: [{"a":1,"b":"x","c":true}]
- nums: [1250]
- code: "24"
- expr: "k='a'|v=x; y?="

Output: {"workflow":"<exact-column-2-slug>","fields":{"items":[{"a":1,"b":"x","c":true}],"nums":[1250],"code":"24","expr":"k='a'|v=x; y?="}}

Input: Memo - Sample Freeform Intake
Recorded parameters from intake:
- note_text: Caller ref AB12. code X9. status ok.

Output: {"workflow":"<exact-column-2-slug>","fields":{"note_text":"Caller ref AB12. code X9. status ok."}}

Input: Work Request: Tank A & B + Pressure/Temp Log
Submitted values for verification:
- psi_in: 45

Output: {"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}

Input: Ticket: Tank A & B + Pressure/Temp Log
Incoming operational details below:
(empty submission)

Output: {"workflow":"<exact-column-2-slug>","fields":{}}
