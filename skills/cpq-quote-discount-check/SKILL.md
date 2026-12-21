---
name: cpq-quote-discount-check
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Sales quote line items + approval matrix to exact ACV & approver JSON | `cpq-quote-discount-check` |
| Target ABM account list + intent/fit features to Tier 1/2/3 rep quota caps | `cx-abm-tier-score-cap-check` |
| Recorded sales call transcripts to Price/Security/Timing/StatusQuo objection | `cx-call-objection-tagger` |
| Diarized sales call transcript JSON to rep talk %, longest monologue & question# | `cx-call-talk-listen-metrics` |
| CRM Campaign Member status logs to timestamp monotonicity & funnel rollup | `cx-campaign-status-ts-order` |
| Multi-year ramped-seat CPQ quote JSON to Year-1/2/3 billing, ARR & TCV tie | `cx-cpq-ramp-acv-tcv-math` |
| Quoted renewal price-cap clauses (<=5% CPI) to deal-desk policy guardrail QA | `cx-cpq-renewal-cap-term-check` |
| CPQ quote line-item SKUs + product dependency rules to missing-prereq blocker | `cx-cpq-sku-prereq-dep-check` |
| CPQ usage-based quote + rate-card floor rules to min-commit & overage check | `cx-cpq-usage-tier-min-commit` |
| CRM daily API calls & object row-count logs to 90-day quota exhaustion forecast | `cx-crm-api-storage-quota` |
| CRM Opportunity Amount/ARR field audit history to unapproved post-close edits | `cx-crm-arr-edit-audit-log` |
| CRM sandbox vs production validation-rule metadata XML/JSON to deployment diff | `cx-crm-validation-rule-diff` |
| Active CRM opportunities table to same-account & same-product collision audit | `cx-dup-open-opp-collision` |
| Weekly rep/manager Commit snapshots vs actual quarter-end closed ARR to MAPE | `cx-forecast-accuracy-mape-calc` |
| Start-of-quarter vs end-of-quarter CRM opp snapshots to pipeline waterfall | `cx-pipeline-waterfall-bridge` |
| Paid-pilot / opt-out order form terms to exact cancellation notice ISO date | `cx-poc-optout-deadline-calc` |
| Rep OTE, quota assignments & board bookings plan to 4x-6x ratio & buffer tie | `cx-quota-ote-overassign-tie` |
| Approved rep quota-relief & parental/medical leave exceptions to adjusted quota | `cx-quota-relief-exception-tie` |
| Global enterprise quote entity + billing address to selling-sub & VAT ID check | `cx-quote-vat-entity-check` |
| Prospect reference request + reference pool log to eligible customer match | `cx-ref-call-match-cooldown` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line directly to the single matching `workflow` slug above (jump straight to the matching row; never list non-matching rows). NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`; copy every character verbatim including trailing `=` or `?`.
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
- cfg_yaml: "k=:a|v=x; k=:b|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k=:a|v=x; k=:b|v=y?=","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
