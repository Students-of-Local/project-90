---
name: cx-plan-downgrade-credit-calc
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Annual-to-monthly or Pro-to-Starter plan switch to exact prorated credit ledger | `cx-plan-downgrade-credit-calc` |
| Payment inquiry alert JSON to pre-chargeback customer resolution message check | `cx-predispute-outreach-fill` |
| Price-match support claim + competitor offer JSON to exact eligibility & refund | `cx-price-match-policy-eval` |
| Canceled order line items + redeemed voucher JSON to prorated credit reinstate | `cx-promo-voucher-reinstate` |
| Reference-eligible customer directory + call log to 2-calls/qtr cooldown filter | `cx-ref-customer-cooldown-gate` |
| Referral reward support claims to shared device-ID/IP/card-BIN abuse ring graph | `cx-referral-abuse-ring-cluster` |
| Gateway refund object JSON to customer confirmation message with cent & last4 tie | `cx-refund-receipt-reply-tie` |
| Daily feature-tagged tickets + release deploy dates to post-launch spike ratio | `cx-release-support-spike-map` |
| Support channel cost-per-minute + ticket handle logs to repeat-contact cost ROI | `cx-repeat-caller-cost-rollup` |
| B2B2C ticket thread + partner registry to reseller-owned vs direct-support split | `cx-reseller-vs-enduser-split` |
| Paid customer invoices + validated tax-exemption effective date to tax refund | `cx-retro-tax-exempt-refund` |
| Warehouse return inspection (missing parts/scuffs) to net partial-refund cents | `cx-rma-damage-deduct-calc` |
| Enterprise implementation cutover checklist JSON to SSO, webhook & billing gate | `cx-sandbox-prod-cutover-gate` |
| Monthly uptime % telemetry + enterprise SLA tiers to exact invoice credit cents | `cx-sla-downtime-credit-calc` |
| Ordered helpdesk SLA policy rules JSON to shadowed rule & missing fallback audit | `cx-sla-policy-precedence-lint` |
| Open tickets + remaining SLA minute budgets to 75%/90% pre-breach alert queue | `cx-sla-prebreach-warn-queue` |
| Enterprise shared Slack-Connect thread export to vendor response-time SLA audit | `cx-slack-connect-sla-audit` |
| X/Instagram DM, Trustpilot & App-Store reviews to unified helpdesk ticket schema | `cx-social-review-ticket-norm` |
| Law-enforcement / subpoena request metadata to jurisdiction & date-range check | `cx-subpoena-intake-scope-qa` |
| Mutual customer success plan baseline metrics vs current telemetry to ROI delta | `cx-success-plan-kpi-tieout` |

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
Example Intake: Paid customer invoices + validated tax-exemption effective date to tax refund
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"cx-retro-tax-exempt-refund","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Mutual customer success plan baseline metrics vs current telemetry to ROI delta
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"cx-success-plan-kpi-tieout","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Annual-to-monthly or Pro-to-Starter plan switch to exact prorated credit ledger
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"cx-plan-downgrade-credit-calc","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
