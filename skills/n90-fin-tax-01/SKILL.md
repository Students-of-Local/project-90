---
name: n90-fin-tax-01
description: Route AP, GL clearing & treasury accounting memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N90 Fin Tax 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Vendor invoices + payment dates to 2/10 net 30 discount & net check CSV | `fin-ap-early-pay-2-10-net-30` |
| AP voucher history CSV to exact, prefix-trimmed & digit-transposed dup list | `fin-ap-dup-invoice-fuzzy-audit` |
| Goods receipt log + contract PO unit prices to ERS self-billed voucher CSV | `fin-ap-ers-self-billing-remit` |
| Vendor SKU invoice + freight/duty bills to weight/value landed-cost CSV | `fin-ap-freight-landed-cost-alloc` |
| YTD supplier spend CSV + retrospective rebate tiers to earned rebate JSON | `fin-ap-volume-rebate-tier-calc` |
| Vendor master CSV + W-9 flags to EIN/SSN format & missing-TIN compliance log | `fin-ap-w9-tin-format-audit` |
| Employee T&E claims CSV + policy rulebook to itemized violation & hold list | `fin-ap-tne-policy-exception-log` |
| Vendor master CSV (name/TIN/address/IBAN) to fuzzy duplicate merge clusters | `fin-ap-dup-vendor-master-audit` |
| Multi-employee T&E claim CSV to same-date/merchant/amount cross-claim dups | `fin-ap-cross-emp-dup-expense` |
| NACHA R01-R85 return & C01-C07 NOC addenda to GL reversal & master update | `fin-gl-nacha-return-noc-je` |
| PayPal activity export (holds, FX conversions, fees) to currency clearing | `fin-gl-paypal-multicurr-clear` |
| Shopify order & payout CSV (Shop Pay, taxes, refunds, fees) to clearing JE | `fin-gl-shopify-payments-clear` |
| OFX/QFX bank & credit-card download + GL cash ledger to FITID deduped tie | `fin-gl-ofx-qfx-fitid-recon` |
| Legacy Quicken QIF bank/register export to balanced double-entry JSON | `fin-gl-qif-split-double-entry` |
| Affirm/Klarna BNPL merchant payout CSV to MDR fee, refund clawback & GL JE | `fin-gl-bnpl-affirm-klarna-tie` |
| Gusto/ADP/Rippling bank impound debits vs payroll register to zero-clearing | `fin-gl-payroll-impound-clearing` |
| Business Venmo/Zelle/CashApp CSV to AR match, fee split & owner-draw filter | `fin-gl-p2p-venmo-zelle-biz-tie` |
| Processor 5%/10% rolling reserve holds & 90/180-day releases to asset JE | `fin-gl-merchant-rolling-reserve` |
| Prepaid insurance/SaaS/rent subledger to daily/monthly amort & tie-out | `fin-gl-prepaid-straight-line` |
| Multi-currency settled & open AP/AR lots + FX table to realized/unreal JEs | `fin-gl-realized-unrealized-fx` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> ONE JSON string verbatim with one pair of quotes ONLY (never double-quote, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
