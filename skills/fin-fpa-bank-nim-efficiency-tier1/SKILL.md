---
name: fin-fpa-bank-nim-efficiency-tier1
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Bank interest income/exp, earning assets, non-int OpEx & RWA to NIM/Eff | `fin-fpa-bank-nim-efficiency-tier1` |
| 2-year comparative BS/IS/SCF data to 8-variable Beneish M-Score flag | `fin-fpa-beneish-mscore-8ratio` |
| SKU contribution margins + bottleneck machine hours & demand caps to mix | `fin-fpa-bottleneck-cm-mix-opt` |
| Capex outlays + MACRS tax shield + salvage + cash flows to NPV/IRR/PI | `fin-fpa-capex-npv-irr-pi-payback` |
| Cardholder spend, interchange bps, revolve APR, rewards & loss % to ROA | `fin-fpa-card-portfolio-unit-econ` |
| Base currency FX quotes to cross-rate matrix & triangular arb spread | `fin-tres-fx-triangular-cross-mat` |
| Floating loan notional + cap strike + Black-76 vol to caplet schedule | `fin-tres-ir-cap-floor-black76` |
| Entry EBITDA multiple, TLA/TLB/mezz debt & fees to LBO Sources=Uses & IRR | `fin-tres-lbo-sources-uses-irr` |
| Monthly fund vs benchmark returns + Rf to Sharpe, Sortino & Max Drawdown | `fin-tres-sharpe-sortino-maxdd` |
| Daily NY Fed SOFR rates + lookback shift + margin bps to compounded int | `fin-tres-sofr-compounded-arrears` |
| T-bill face value, bank discount yield & maturity days (Act/360) to BEY | `fin-tres-tbill-discount-bey` |
| TIPS par, real coupon & daily CPI-U index ratio to inflation principal | `fin-tres-tips-cpi-index-ratio` |
| Risk-free rate, levered beta, ERP, debt yield & tax rate to WACC table | `fin-tres-wacc-capm-unlevered` |
| Par Treasury/swap yield curve to bootstrapped zero-coupon & fwd rates | `fin-tres-zero-curve-bootstrap` |
| Prepare and maintain records and reports, such as budgets, personnel records, or training manuals | `onet-1128-prepare-maintain-records-reports-budgets` |
| Verify and examine information and accuracy of loan application and closing documents | `onet-11291-verify-examine-accuracy-loan-application` |
| Calculate, review, and correct errors on interest, principal, payment, and closing costs | `onet-11299-calculate-review-correct-errors-interest` |
| Schedule and conduct closings of mortgage transactions | `onet-11303-schedule-conduct-closings-mortgage-transactions` |
| Submit loan applications with recommendation for underwriting approval | `onet-11305-submit-loan-applications-recommendation-underwrit` |
| Analyze price proposals, financial reports, and other data and information to determine reasonable prices | `onet-1145-analyze-price-proposals-financial-reports` |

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
Example Intake: T-bill face value, bank discount yield & maturity days (Act/360) to BEY
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"fin-tres-tbill-discount-bey","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Analyze price proposals, financial reports, and other data and information to determine reasonable prices
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-1145-analyze-price-proposals-financial-reports","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Bank interest income/exp, earning assets, non-int OpEx & RWA to NIM/Eff
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"fin-fpa-bank-nim-efficiency-tier1","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
