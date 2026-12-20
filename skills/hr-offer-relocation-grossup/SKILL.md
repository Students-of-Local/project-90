---
name: hr-offer-relocation-grossup
description: Route unstructured operational memos to 1 of 15 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| 401(k) year-end account balances CSV to Key-Employee >60% top-heavy QA | `hr-ben-401k-top-heavy-60pct` |
| Active headcount snapshots + PEPM EAP/wellness vendor bill to variance QA | `hr-ben-eap-utilization-bill` |
| Active bonus-eligible roster + KPI attainment % to monthly GL accrual | `hr-biz-bonus-accrual-monthly-gl` |
| Fixed-fee contractor SOW deliverables + invoices to acceptance & spend | `hr-biz-contingent-sow-milestone` |
| Vested employee equity holdings + tender-offer % cap to sellable shares | `hr-biz-employee-equity-tender` |
| Payroll tax, WC, 401k match & health rates CSV to fully-burdened rate | `hr-biz-labor-burden-rate-build` |
| Engineering/science payroll W-2 Box 1 + Jira/project % to IRC §41 R&D | `hr-biz-rd-tax-credit-wage-split` |
| Co-sold enterprise deals CSV + split-credit rules to exact rep payout | `hr-comp-commission-split-cred` |
| Quarterly peer/manager spot-bonus nominations to budget & cap audit | `hr-comp-spot-award-budget-cap` |
| Proposed option grant date + 409A valuation log to strike-price audit | `hr-offer-409a-strike-validity` |
| Offer comp vs band midpoint + approval log CSV to CFO/VP sign-off gate | `hr-offer-approval-chain-gate` |
| Counteroffer request + internal peer comp CSV to compression & delta math | `hr-offer-counteroffer-roi-calc` |
| Cap table option pool balance + pending offers JSON to pool depletion QA | `hr-offer-equity-pool-headroom` |
| Relocation net benefit + marginal tax rates to tax-assisted gross-up JSON | `hr-offer-relocation-grossup` |
| Year-end employee PTO balance + wage CSV to ASC 710 balance-sheet tie | `hr-pto-asc710-accrual-liability` |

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
