---
name: n92-office-ops-03
description: Route office communications, outage tiering, SMS segment, QBR, CFP, donor, Slack retention, and spam triage memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N92 Office Ops 03 (Meeting Cost, SMS, Outage, QBR, CFP & Donor)

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | `fields` |
| --- | --- | --- |
| Calendar meeting attendees CSV + hourly band table to team hour-cost JSON | `ops-comms-meeting-cost-rollup` | `hourly_c, minutes` |
| Webinar join/leave session CSV to deduplicated participant minutes table | `ops-comms-zoom-attendee-join-sum` | `spans_min` |
| Impacted tenant IDs CSV + SLA tier CRM table to targeted outage notices | `ops-comms-outage-customer-tier` | `tenants, tier1` |
| Outbound SMS notification templates to GSM-7 vs UCS-2 segment & cost CSV | `ops-comms-sms-segment-gsm7-check` | `text, gsm7` |
| Journalist inbound inquiry CSV to deadline-sorted & spokesperson-routed log | `ops-comms-media-inquiry-log` | `hours_left, spokesperson` |
| Account QBR product usage CSV to exact QoQ/YoY deltas & KPI card JSON | `ops-comms-quarterly-biz-review` | `prev_val, curr_val` |
| Member/alumni list CSV + opt-out log to GDPR consent-verified send CSV | `ops-comms-alumni-directory-optout` | `members, optouts` |
| CFP talk abstracts CSV + reviewer COI list to conflict-free review grid | `ops-comms-conference-cfp-assign` | `authors, cois` |
| Queued X & LinkedIn posts CSV to spacing-gap, char-cap & UTM check | `ops-comms-social-queue-cadence` | `chars, platform` |
| Subprocessor incident notice + customer DPA hours to notify-deadline CSV | `ops-comms-vendor-incident-notify` | `elapsed_h, dpa_h` |
| New-hire cohort CSV + buddy volunteer CSV to TZ-compatible pair table | `ops-comms-onboarding-buddy-match` | `hire_tz, buddy_tz` |
| Hackathon registration CSV to team size bounds & orphan-hacker report | `ops-comms-hackathon-team-check` | `team_sizes` |
| Beta tester feedback CSV + feature taxonomy to deduplicated issue counts | `ops-comms-beta-feedback-dedupe` | `tags` |
| Campaign donor CSV + gift-tier rules to acknowledgment & tax-receipt queue | `ops-comms-donor-thankyou-tier` | `gift_c` |
| Episode ad-insertion CSV + CPM rate table to read-slot & payout ledger | `ops-comms-podcast-sponsor-reads` | `downloads, cpm_c` |
| Attendee badge print CSV to line-length overflow, pronoun & QR-ID QA | `ops-comms-event-badge-print-qa` | `name, max_len` |
| Channel sensitivity tags + workspace retention JSON to drift audit CSV | `ops-comms-slack-retention-policy` | `policy_d, actual_d` |
| Confirmed volunteer shift CSV to T-24h SMS reminder payloads & opt-in QA | `ops-comms-volunteer-shift-sms` | `volunteers, opted_in` |
| Monthly SaaS MRR/burn/cash CSV to investor-letter metric parity audit | `ops-comms-investor-update-metrics` | `cash_c, burn_c` |
| Community signup log CSV + disposable domain list to spam-burst triage | `ops-comms-forum-spam-domain-ban` | `domains, banned` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore the Subject title and lead-in text when choosing field keys. Extract only explicit bullet lines (key before `:`, value strictly after `: `).
3. Include ONLY keys that have an explicit `- key:` bullet in the memo. Omit every absent key completely (never write `""`, `null`, `0`, or `false` for an absent key). If zero bullets appear, output `"fields":{}`.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted bullet text (including pipe-separated numbers like `"10|20|30"`) -> copy characters strictly INSIDE the quotes as ONE JSON text value (preserve every `|` verbatim, one pair of quotes ONLY, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
