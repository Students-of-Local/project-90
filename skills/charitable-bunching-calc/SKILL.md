---
name: charitable-bunching-calc
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Itemized deductions + multi-year giving plan to standard-vs-itemized delta | `charitable-bunching-calc` |
| Brokerage DRIP CSV to reinvested shares, average cost & qualified-div sum | `dividend-drip-reconcile` |
| Essential monthly expenses CSV + liquid savings to exact runway months | `emergency-fund-runway` |
| RSU vest / ESPP purchase schedule CSV to shares-withheld & cost-basis CSV | `espp-rsu-vest-tax-sheet` |
| High-APR card balances vs 0% BT card (3%/5% fee, 12-18m) to net savings | `fin-pf-0pct-bt-card-payoff-opt` |
| Rental gross rent, vacancy %, PITI, PM, CapEx & tax shield to CoC & IRR | `fin-pf-rental-prop-cash-on-cash` |
| Total rent, utilities & bedroom sqft/ensuite weights to roommate shares | `fin-pf-roommate-sqft-rent-split` |
| Early-retiree Trad IRA, taxable brokerage & Roth basis to 5-yr ladder | `fin-pf-roth-ladder-5yr-bridge-sim` |
| Second-earner gross salary, stacked joint tax, FICA & daycare to net $/hr | `fin-pf-second-earner-net-hourly` |
| Series I Bond issue date, fixed rate + CPI table to TreasuryDirect value | `fin-pf-series-i-bond-redempt-val` |
| Multiple student loan tranches (sub/unsub/private) + $2,500 tax cap opt | `fin-pf-student-loan-avalanche-tax` |
| 24-month bank/card recurring merchant charges to stealth price-hike log | `fin-pf-subscription-hike-audit` |
| Debts, income replacement yrs, mortgage, college & assets to DIME gap | `fin-pf-term-life-dime-gap-calc` |
| 12-month freelance/commission income + baseline bills to hill-valley buf | `fin-pf-variable-income-smooth` |
| Ordinary taxable income + LTCG tax lots + 0%/15% threshold to harvest | `fin-tax-0pct-gain-harvest-lots` |
| Annual gifts per donee + spouse split + 529 5-yr election to Form 709 | `fin-tax-709-gift-5yr-529-split` |
| S-Corp K-1 (1120-S) + direct shareholder loans to Form 7203 basis roll | `fin-tax-7203-scorp-stock-debt` |
| Early IRA balance + age + mid-term AFR to 72(t) SEPP payout verification | `fin-tax-72t-sepp-notice-2022-6` |
| Donated goods & appreciated stock log to Form 8283 Sec A/B & appraisal | `fin-tax-8283-noncash-charity` |
| Schedule E/K-1 passive losses + MAGI ($100k-$150k) to Form 8582 $25k cap | `fin-tax-8582-passive-loss-limit` |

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
Example Intake: Itemized deductions + multi-year giving plan to standard-vs-itemized delta
Reference parameters:
- filing_status: hoh
- annual_giving_cents: 1800000
- other_itemized_cents: 500000

Output:
{"workflow":"charitable-bunching-calc","fields":{"filing_status":"hoh","annual_giving_cents":1800000,"other_itemized_cents":500000}}

Input:
Example Intake: Schedule E/K-1 passive losses + MAGI ($100k-$150k) to Form 8582 $25k cap
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true},{"code":"B2","note":""}]
- notes: "line1\nline2"

Output:
{"workflow":"fin-tax-8582-passive-loss-limit","fields":{"items":[{"code":"A1","qty":2,"active":true},{"code":"B2","note":""}],"notes":"line1\nline2"}}

Input:
Example Intake: Itemized deductions + multi-year giving plan to standard-vs-itemized delta
Reference parameters:
(empty submission)

Output:
{"workflow":"charitable-bunching-calc","fields":{}}
