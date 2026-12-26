---
name: cx-crm-retention-suite-a
description: Route unstructured CX/CRM memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# CX CRM Retention Suite A - Memo Router & Extractor

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Product review submissions + order history CSV to verified-buyer badge audit | `cx-verified-buyer-review-match` |
| Call-center ASR transcript + IVR DTMF path to verified wrap-up disposition CSV | `cx-voice-ivr-wrapup-code` |
| Call/chat timing CSV (talk, hold, after-call work) to AHT p50/p90 & outlier flag | `cx-aht-talk-hold-acw-audit` |
| Hourly forecasted vs actual inbound ticket arrivals CSV to WAPE & bias report | `cx-queue-arrival-forecast-diff` |
| NPS survey responses (0-10) + customer ARR CSV to logo vs ARR-weighted NPS JSON | `cx-nps-segment-weighted-calc` |
| Customer Effort Score (1-7) survey CSV by touchpoint to high-effort friction map | `cx-ces-friction-point-rollup` |
| Monthly closed tickets CSV to deterministic stratified QA audit sample batch | `cx-qa-stratified-sample-pick` |
| Dual-graded QA calibration ticket scores CSV to Cohen's kappa & rubric drift | `cx-qa-rater-kappa-variance` |
| Customer implementation milestones CSV to overdue kickoff/go-live lag report | `cx-onboard-milestone-lag-qa` |
| Customer onboarding data-migration CSV to type, FK-ref & encoding pre-import QA | `cx-onboard-csv-import-precheck` |
| Quarterly account usage, seat & ticket CSV to verified QBR executive stats JSON | `cx-qbr-adoption-deck-json` |
| Weekly active user & API call telemetry CSV to >40% WoW usage-cliff CSM queue | `cx-usage-drop-40pct-csm-flag` |
| Post-incident affected-tenant CSV + SLA formula to bulk Stripe credit-note batch | `cx-incident-credit-batch-tie` |
| Messy CRM account names & URLs to stripped legal-suffix root & domain CSV | `cx-crm-company-root-canon` |
| Prospect phone column CSV + country codes to E.164, area-code TZ & DNC check | `cx-phone-e164-tz-dnc-check` |
| Shared opportunity commission splits CSV to 100.00% credit conservation QA | `cx-split-comm-sum-100-check` |
| Open CPQ quotes CSV to expired-quote, quarter-cutoff & unapproved-draft audit | `cx-quote-expiry-close-audit` |
| Open quarter deals CSV to Closed/Commit/Best-Case/Pipeline category tie-out | `cx-forecast-category-rollup` |
| Opportunity stage-transition timestamps CSV to funnel conversion & median days | `cx-stage-conversion-days-calc` |
| Closed-won daily bookings CSV across Q1-Q4 to final-week hockey-stick % | `cx-quarter-end-skew-audit` |

## Extraction Rules

1. Match the full title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` / `Example Intake:` to one exact row above and copy that exact `workflow` slug. Never guess.
2. Ignore lead-in prose. Extract ONLY explicit `- key: value` bullets into `fields`:
   - Copy every bullet key character-for-character in order. Never invent keys, drop keys, or split title words into keys.
   - Unquoted integers become JSON numbers; unquoted `true`/`false`/`null` become JSON literals. Quoted values are JSON strings: copy inner text once, keep escapes verbatim (`\n` stays `\n`).
   - A quoted value containing `|` or `:` is ONE single JSON string verbatim: NEVER split it into a JSON array or object.
3. `(no details provided)` -> `fields` is `null`. `(empty submission)` -> `fields` is `{}`.
4. Output minified JSON only, starting `{` ending `}`. No prose, no markdown, no fences.

## Examples (synthetic; never copy keys)

```
Subject: Sample Widget Audit
- widget_id: "W-1"
- counts: "2|4|6"
- active: true
=> {"workflow":"<exact-slug>","fields":{"widget_id":"W-1","counts":"2|4|6","active":true}}

Ticket: Sample Missing Case
(no details provided)
=> {"workflow":"<exact-slug>","fields":null}
```
