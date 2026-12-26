---
name: n92-office-ops-02
description: Route email, deliverability, approval, calendar, townhall, crisis, standup & NPS survey memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N92 Office Ops 02

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Renewal/termination email notices to statutory notice deadline .ics pack | `ops-email-contract-notice-dates` |
| Seed-list inbox placement CSV to provider-by-provider deliverability card | `ops-email-deliverability-seed-qa` |
| Expense/PO approval email chains to SOX-ready approver & timestamp CSV | `ops-email-purchase-approval-trail` |
| Customer tax-exempt cert emails to state, cert ID & expiry tracking CSV | `ops-email-billing-tax-exempt-log` |
| Ops inbox threads to strict tag-prefix classification & SLA priority JSON | `ops-email-subject-prefix-route` |
| Daily spam quarantine header dump to VIP false-positive rescue queue JSON | `ops-email-spam-quarantine-digest` |
| Event invitee CSV + historical bounce list to clean deliverable send CSV | `ops-email-mailmerge-bounce-clean` |
| Next-day .ics events + doc-link rules to missing-agenda escalation list | `ops-email-meeting-agenda-reminder` |
| Historical vs current SaaS renewal email notices to % price-hike ledger | `ops-email-subscription-hike-diff` |
| Work + personal exported .ics feeds to overlapping busy-slot collision CSV | `ops-email-calendar-doublebook-qa` |
| Mailing-list held-queue metadata to non-member & size-cap triage table | `ops-email-listserv-moderation-log` |
| ESP DNS setup spec vs live TXT/CNAME records to missing-record audit JSON | `ops-email-dkim-cname-verify` |
| All-hands Q&A submission CSV to deduplicated topic clusters & upvote sum | `ops-comms-townhall-qa-dedupe` |
| Conference speaker submissions CSV to bio char-cap, headshot & URL audit | `ops-comms-speaker-bio-bounds` |
| Emergency notification log CSV to unacknowledged-recipient escalation | `ops-comms-crisis-tree-ack` |
| Multi-day team standup logs JSONL to repeating-blocker aging table CSV | `ops-comms-standup-blocker-aging` |
| Email/push A/B test counts CSV to binomial z-test & SRM balance audit | `ops-comms-newsletter-ab-winner` |
| Webinar unanswered Q&A CSV + SME topic map to follow-up owner assignment | `ops-comms-webinar-qna-route` |
| Customer advisory board invitees + dietary/hotel CSV to room & meal plan | `ops-comms-customer-advisory-rsvp` |
| Survey score export CSV (NPS 0-10 / CSAT 1-5) to exact % & NPS JSON | `ops-comms-survey-nps-csat-calc` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `""a:1|b:2""`, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
