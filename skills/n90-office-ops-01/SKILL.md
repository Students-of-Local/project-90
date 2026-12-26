---
name: n90-office-ops-01
description: Route office, CSV, email, SPF, ICS, and PDF-audit memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N90 Office Ops 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | `fields` |
| --- | --- | --- |
| Mixed UTF-8 BOM/CP1252/Latin-1 mojibake CSV to clean NFC UTF-8 CSV | `ops-csv-encoding-mojibake-fix` | `encodings` |
| Meeting room bookings CSV + room seat caps to collision & capacity audit | `ops-conference-room-conflict` | `attendees, capacity` |
| Slide speaker notes + target WPM + slot minutes to slide pacing table | `ops-pptx-speaker-notes-timing` | `words, wpm, slot_min` |
| Multi-page PDF MediaBox/TrimBox dump to page-size & margin drift report | `ops-pdf-page-size-bleed-qa` | `page_sizes` |
| Broken mixed-delimiter & unescaped-quote CSV to valid RFC 4180 CSV | `ops-csv-delimiter-quote-repair` | `delims` |
| Team OKR hierarchy CSV to 100%-weight conservation & orphan KR audit | `ops-okr-cascade-weight-check` | `weights` |
| Task duration & predecessor CSV to forward/backward-pass critical path | `ops-project-gantt-critical-path` | `edges` |
| Baseline template clauses vs counterparty redline CSV to clause-delta map | `ops-contract-redline-clause-diff` | `base_clauses, new_clauses` |
| Contract PDF signature-dictionary dump to missing-sig & unsigned date | `ops-pdf-signature-field-audit` | `req_sigs, found_sigs` |
| CRM messy phone column CSV + country codes to strict E.164 & error CSV | `ops-csv-phone-e164-normalize` | `cc, digits` |
| Domain DNS SPF TXT record to 10-lookup cap, syntax & +all safety audit | `ops-email-spf-record-lint` | `record` |
| Broken email .ics invite (Windows TZ/missing VTIMEZONE) to RFC 5545 .ics | `ops-email-ics-timezone-repair` | `tz_name` |
| Collected iCalendar METHOD:REPLY messages to latest attendee PARTSTAT CSV | `ops-email-ics-rsvp-tally` | `statuses` |
| Email MIME attachment metadata to YYYY-MM-DD_sender_slug archive names | `ops-email-attachment-slug-rename` | `date_iso, sender` |
| BIMI DNS TXT record + brand SVG XML to SVG Tiny PS compliance audit | `ops-email-mime-bimi-svg-check` | `svg_profile, has_logo` |
| Workspace email alias & forwarding JSON to cycle & dead-target audit | `ops-email-alias-forwarding-dag` | `edges` |
| AP inbox message metadata + PDF attachment list to vendor filing manifest | `ops-email-invoice-pdf-route` | `vendor, files` |
| Support auto-reply templates + SLA hours JSON to stale-hours & link audit | `ops-email-support-auto-ack-qa` | `template_hrs, sla_hrs` |
| Merged MBOX/Maildir header index to duplicate Message-ID & orphan report | `ops-email-mbox-dedupe-msgid` | `msg_ids` |
| Outbound mailbox warmup schedule CSV to daily cap & bounce circuit-breaker | `ops-email-warmup-daily-cap` | `sent, cap, bounce_bps` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore the Subject title and lead-in text when choosing field keys. Extract only explicit bullet lines (key before `:`, value strictly after `: `).
3. Include ONLY keys that have an explicit `- key:` bullet in the memo. Omit every absent key completely (never write `""`, `null`, `0`, or `false` for an absent key). If zero bullets appear, output `"fields":{}`.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted bullet text (including pipe-separated numbers like `"10|20|30"`) -> copy characters strictly INSIDE the quotes as ONE JSON text value (preserve every `|` verbatim, one pair of quotes ONLY, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
