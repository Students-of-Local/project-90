---
name: n94-general-ops-15
description: N94 General Ops 15
---

# N94 General Ops 15

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject + Keys to `workflow` Mapping

| Memo Subject / Request Title | Bullet Keys | `workflow` |
| --- | --- | --- |
| Bank CSV transactions to budget categories | `merchant, amt_usd` | `expense-categorize` |
| Monthly spend CSV (dining/grocery/travel/gas) + card table to net value | `spends, rate_pct` | `fin-pf-card-rewards-wallet-opt` |
| Historical ETF price CSV + lump sum vs 6/12-mo DCA schedule to XIRR | `lump_usd, months` | `fin-pf-dca-vs-lump-sum-backtest` |
| Multi-broker 1099-DIV CSV to Sched B ordinary/qualified & Form 1116 FTC | `ord_rows, qual_usd` | `fin-tax-1099div-qual-ftc-1116` |
| Rental property P&L + land/building split + 27.5yr MACRS to Sched E | `bldg_usd, rent_usd` | `fin-tax-sched-e-rental-macrs` |
| Home purchase, capital improvements, 2-of-5-yr days & depr to Sec 121 | `gain_usd, days_lived` | `fin-tax-sec121-home-sale-excl` |
| Regulated futures/SPX options 1099-B Sec 1256 P&L to Form 6781 60/40 | `pnl_usd, contracts` | `fin-tax-sec1256-60-40-6781` |
| Open tax lots + live market prices + wash rules to optimal TLH lot plan | `basis_usd, mkt_usd` | `fin-tax-specid-tlh-lot-select` |
| AGI + tax-exempt munis + 50% SSA-1099 to IRS 0%/50%/85% taxable SS | `agi_usd, ssa_usd` | `fin-tax-ssa1099-provisional-inc` |
| Offsetting equity/option/futures straddle legs to Sec 1092 deferred loss | `loss_usd, unr_gain` | `fin-tax-straddle-1092-loss-def` |
| W-2 Boxes 1, 3, 5, 12 (D/E/G/W/AA/DD) to pre-tax & FICA wage proof | `box1_usd, code_d_usd` | `fin-tax-w2-box12-wage-tieout` |
| Stock sales + call/put option trades inside 61-day window to wash audit | `gap_days, loss_usd` | `fin-tax-wash-sale-option-61d` |
| Trip notes to IRS-ready mileage CSV | `miles, purpose` | `mileage-log-normalize` |
| Paystub text to gross-to-net & YTD verified JSON | `gross_usd, ded_usd` | `paystub-deduction-verify` |
| Cash fare vs award points + taxes/fees to exact cents-per-point table | `cash_cents, pts` | `points-cpp-redemption-calc` |
| Current holdings CSV + target allocation % to exact buy/sell trade list | `asset, cur_tgt` | `portfolio-rebalance-trades` |
| Individual tax facts and jurisdiction rules to a complete filing and payment inventory | `filing, states` | `us-tax-individual-obligations` |
| Dated home, work, property and income records to a U.S. tax jurisdiction timeline | `res_days, work_days` | `us-tax-jurisdiction-timeline` |
| Independent recalculation of every tax line, payment, refund and outstanding balance | `tax_usd, paid_usd` | `us-tax-liability-line-replay` |
| Resident, part-year and nonresident returns reconciled across taxing authorities | `inc_usd, alloc_pct` | `us-tax-multijurisdiction-allocation` |

## Extraction Rules

1. Match BOTH the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` AND its bullet keys to one exact row above, then copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields`; output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes; `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"` or `"abc-xyz"`) -> plain JSON string with NO inner backslash quotes (never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
