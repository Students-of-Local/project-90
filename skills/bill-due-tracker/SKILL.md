---
name: bill-due-tracker
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Utility/bill notices to due-date schedule JSON | `bill-due-tracker` |
| Planned vs actual monthly budget variance report | `budget-variance` |
| Dated future college/retirement outlays + Treasury quotes to bond ladder | `fin-pf-bond-ladder-tuition-match` |
| Credit card open-date log to rolling 24-month 5/24 count & drop-off date | `fin-pf-card-5-24-velocity-dates` |
| Cash sum + target 3m/6m/9m/12m/24m rungs & yields to weighted APY map | `fin-pf-cd-treasury-ladder-build` |
| Daily checking txns + pending holds + savings balance to overdraft buffer | `fin-pf-checking-overdraft-sweep` |
| Current invested assets, real return %, target age & spend to Coast FIRE | `fin-pf-coast-barista-fire-calc` |
| Concentrated stock basis + protective put + short call to collar P&L | `fin-pf-equity-collar-payoff-grid` |
| Vehicle price, $7.5k credit, loan APR, $/kWh vs $/gal & insurance to TCO | `fin-pf-ev-vs-ice-5yr-tco-sheet` |
| Vendor contracts, deposit due dates, guest count & service fee to calendar | `fin-pf-event-wedding-cash-sched` |
| Received 1098 mortgage/student-loan/tuition forms to box & cap sanity | `fin-tax-1098-1098e-1098t-audit` |
| Brokerage 1099-B trades + +/-30d cross-account buys to Form 8949 wash sale | `fin-tax-1099b-8949-wash-sale` |
| 1099-INT + 1099-OID + Treasury Box 3 + bond premium to fed/state int | `fin-tax-1099int-oid-treasury` |
| Form 1099-K gross payouts + personal-item basis & fees to Sched 1/C tie | `fin-tax-1099k-personal-vs-biz` |
| Multiple receipts to expense reimbursement manifest | `reimbursement-claim` |
| Home price, rate, tax, HOA & rent inputs to year-by-year breakeven table | `rent-vs-buy-breakeven` |
| YTD 401k/IRA/HSA contributions to remaining annual cap & per-paycheck plan | `retirement-cap-headroom` |
| Contribution amount + current/retirement marginal brackets to after-tax math | `roth-vs-trad-tax-compare` |
| Freelance income & expenses to Schedule C & SE tax worksheet | `schedule-c-se-calc` |
| Group dinner / trip receipt split JSON | `split-bill-calc` |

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

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
