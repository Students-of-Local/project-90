---
name: fin-ar-retro-volume-rebate-ar
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Quarterly customer purchases + retro volume tiers to credit-memo true-up | `fin-ar-retro-volume-rebate-ar` |
| Licensee reported sales vs audit POS unit table to underpaid royalty + int | `fin-ar-royalty-audit-underpay` |
| Daily active seat telemetry + contracted base + burst cap to overage invoice | `fin-ar-saas-burst-seat-overage` |
| Shared project invoice + co-payer percentage matrix to cent-exact split bills | `fin-ar-split-payer-invoice-gen` |
| Subscription pause/resume timestamps + billed end date to shifted rev sched | `fin-ar-sub-pause-end-date-shift` |
| Mineral/timber reserve cost basis, extracted units & gross rev to depletion | `fin-fa-mineral-depletion-calc` |
| Non-monetary equipment exchange (+/- commercial substance + boot) to JE | `fin-fa-nonmonetary-swap-845` |
| Monthly capex additions under mid-month, half-year & exact-day rules | `fin-fa-partial-year-conv-diff` |
| Refinery/vessel dry-dock turnaround costs under deferral vs direct-exp | `fin-fa-plant-turnaround-maint` |
| Aviation/industrial rotable spare parts vs consumables to FA vs inventory | `fin-fa-rotable-spare-parts-pool` |
| Qualified capex additions + Sec 179 phaseout + bonus % to Yr-1 tax dep | `fin-fa-sec179-bonus-cap-yr1` |
| Business vehicle cost, business-use % & GVWR >6000 lbs to Sec 280F cap | `fin-fa-sec280f-luxury-auto-cap` |
| Asset cost, salvage & useful life to SYD & DDB-with-optimal-SL-switch | `fin-fa-syd-and-ddb-switch-sl` |
| Repair/improvement invoices vs IRS Tangible Prop Regs ($2,500/BAR) test | `fin-fa-tangible-prop-2500-safe` |
| Machine cost, salvage, rated hours/miles & monthly usage log to UOP dep | `fin-fa-units-of-production-dep` |
| IT laptop/tablet fleet leases + unit new-value vs $5k cap to IFRS 16 | `fin-lease-ifrs16-low-value-it` |
| Lessee contract under IFRS 16 vs US GAAP ASC 842 operating lease bridge | `fin-lease-ifrs16-vs-asc842-diff` |
| Lessor direct-financing lease + deferred selling profit to net inv sched | `fin-lease-lessor-direct-fin` |
| Lessor operating lease escalations + IDC + asset dep to rental income | `fin-lease-lessor-operating-rev` |
| Lessor equipment lease + unguaranteed residual + carrying cost to profit | `fin-lease-lessor-sales-type` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title to the exact `workflow` slug above.
2. Extract every `- key: value` bullet into `"fields"` using exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including multiline CSV strings with `\n`), `[...]` arrays, and `{...}` objects are valid JSON values: copy their exact value.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop, rename, or compute fields. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Quarterly customer purchases + retro volume tiers to credit-memo true-up
Reference parameters:
- customer_id: P1
- purchase_cents: 250000
- threshold_cents: 200000
- low_rate_bps: 150
- high_rate_bps: 450
- provisional_credit_cents: 10000

Output:
{"workflow":"fin-ar-retro-volume-rebate-ar","fields":{"customer_id":"P1","purchase_cents":250000,"threshold_cents":200000,"low_rate_bps":150,"high_rate_bps":450,"provisional_credit_cents":10000}}

Input:
Example Intake: Lessor equipment lease + unguaranteed residual + carrying cost to profit
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true},{"code":"B2","note":""}]
- notes: "line1\nline2"

Output:
{"workflow":"fin-lease-lessor-sales-type","fields":{"items":[{"code":"A1","qty":2,"active":true},{"code":"B2","note":""}],"notes":"line1\nline2"}}

Input:
Example Intake: Quarterly customer purchases + retro volume tiers to credit-memo true-up
Reference parameters:
(empty submission)

Output:
{"workflow":"fin-ar-retro-volume-rebate-ar","fields":{}}
