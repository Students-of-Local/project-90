---
name: bug-duplicate-link
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Incoming ticket + known-issues list to exact known-bug link JSON | `bug-duplicate-link` |
| Cancellation exit-survey text to strict churn-reason taxonomy | `churn-reason-classify` |
| 1-star App Store/Trustpilot reviews + reply timestamps to 24h response SLA log | `cx-1star-review-sla-tracker` |
| Locked-out 2FA account recovery ticket JSON to identity-proof checklist gate | `cx-2fa-recovery-evidence-qa` |
| Accessibility accommodation request queue to priority assistive-tech specialist | `cx-a11y-accommodation-sla-route` |
| Assistive-tech user ticket text to screen-reader, OS, ARIA state & repro JSON | `cx-a11y-bug-repro-aria-extract` |
| Duplicate user-account merge ticket to preserved licenses, orders & history map | `cx-account-merge-entitlement` |
| Support roster channel skills + chat/email/phone concurrency limits to shift slots | `cx-agent-channel-capacity-calc` |
| Resolved ticket transcript + weighted CX QA checklist to exact rubric scorecard | `cx-agent-qa-rubric-score` |
| Outbound agent draft reply to unauthorized refund promise & forbidden-phrase QA | `cx-agent-reply-policy-lint` |
| Hourly queue language/tier arrival vs agent skill-matrix roster to gap report | `cx-agent-skill-matrix-coverage` |
| Security-tagged tickets (hijacked login, MFA bypass, phish) to Tier-1 SOC triage | `cx-ato-security-queue-flag` |
| Helpdesk mail ingestion log to OOO auto-reply, mailer-daemon & ticket-loop filter | `cx-autoresponder-loop-filter` |
| Verified customer bug-bounty / beta feedback log to reward tier & payout ledger | `cx-beta-tester-bounty-ledger` |
| General contact-us inbox export to Billing, Bug-Report & Feature-Request router | `cx-billing-bug-feature-split` |
| CRM contract vs Stripe subscription vs usage meter JSON to billing dispute diff | `cx-billing-escalate-3way-tie` |
| Ticket create/reply UTC log + regional business-hour calendar to exact FRT minutes | `cx-bizhours-frt-sla-calc` |
| Carrier exception events (address hold, customs, RTS) to action-step reply JSON | `cx-carrier-exception-macro` |
| Workspace deactivated-user logs + CRM Executive Sponsor list to churn risk alert | `cx-champion-departure-alert` |
| Daily solved ticket batch + recent survey send log to 30-day CSAT cooldown list | `cx-csat-30d-cooldown-dedupe` |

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
Example Intake: Hourly queue language/tier arrival vs agent skill-matrix roster to gap report
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"cx-agent-skill-matrix-coverage","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Daily solved ticket batch + recent survey send log to 30-day CSAT cooldown list
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"cx-csat-30d-cooldown-dedupe","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Incoming ticket + known-issues list to exact known-bug link JSON
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"bug-duplicate-link","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
