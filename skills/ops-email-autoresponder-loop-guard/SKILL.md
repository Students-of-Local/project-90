---
name: ops-email-autoresponder-loop-guard
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Auto-reply rules + inbound headers to mail-loop prevention audit JSON | `ops-email-autoresponder-loop-guard` |
| Recurring cross-region team invite + attendee TZ list to pain-index score | `ops-email-calendar-attendee-tz` |
| iMIP METHOD:CANCEL & SEQUENCE updates to calendar reconciliation ledger | `ops-email-calendar-cancel-sync` |
| HTML email draft links to UTM tag completeness & malformed-query audit | `ops-email-campaign-utm-audit` |
| Raw RFC 2047 MIME encoded-word subjects & filenames to clean UTF-8 index | `ops-email-charset-rfc2047-decode` |
| Raw DKIM-Signature & DNS TXT key dump to RSA bit-length & tag audit | `ops-email-dkim-selector-check` |
| DMARC TXT policy + SPF/DKIM alignment inputs to RFC 7489 verdict JSON | `ops-email-dmarc-policy-eval` |
| Nested IMAP/Gmail label export JSON to flat taxonomy & empty-label plan | `ops-email-gmail-label-tree-norm` |
| MTA-STS policy text + TLS-RPT JSON reports to failed-TLS summary JSON | `ops-email-mta-sts-tlsrpt-audit` |
| Multi-issue email digests to deduplicated canonical URL & source citation | `ops-email-newsletter-dedupe-url` |
| Substack & industry newsletter emails to source-linked topic digest JSON | `ops-email-newsletter-topic-digest` |
| Inbound display-name & From/Reply-To headers to spoofing & homoglyph flags | `ops-email-phishing-lookalike-scan` |
| Nested reply-chain email text to deduplicated chronological turn JSON | `ops-email-quote-chain-strip` |
| Purchase confirmation email batch to merchant, SKU, cents & return-window | `ops-email-receipt-warranty-index` |
| User timezone digest preferences to conflict-free UTC batch send schedule | `ops-email-recurring-digest-cron` |
| Shared ops@ inbox thread log to balanced owner routing & stale queue | `ops-email-shared-inbox-assign` |
| Carrier shipment emails to order ID, carrier enum & checksum-checked code | `ops-email-shipping-tracking-parse` |
| RFC 5228 Sieve filter script + test headers to unreachable-rule trace | `ops-email-sieve-rule-conflict` |
| Email ticket timestamps + shift/holiday calendar to net SLA response mins | `ops-email-sla-business-clock` |
| Raw email Received header chain to hop-by-hop UTC delay & TLS audit JSON | `ops-email-smtp-relay-hop-trace` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from a single word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys from below into your output unless that exact `- key:` line is in the incoming memo.
   - NEVER turn words or symbols (`+`, `&`, `/`) from the title line into keys, and NEVER split prose inside a single text bullet (e.g. `- note_text: Caller ref AB12. code X9.`) into extra keys. If the incoming memo has 1 bullet, `"fields"` has ONLY that 1 key.
   - Unquoted integers become JSON numbers (`8` -> `8`, `-5` -> `-5`). Unquoted `true`/`false`/`null` become JSON booleans/null.
   - ALREADY-QUOTED bullet values (e.g. `- cols: "id,name,status"`, `- code: "24"`, `- rows_csv: "k,v\n1,a\n2,b"`) are ALREADY valid JSON string literals: copy the JSON string directly as `"cols":"id,name,status"`, `"code":"24"`, `"rows_csv":"k,v\n1,a\n2,b"`. NEVER add a second pair of escaped quotes (`"\"id,name,status\""`), NEVER double-escape `\n` into `\\n`, NEVER leave a stray trailing `\"` before the closing quote, and NEVER unquote `"24"` to `24`.
   - `[...]` arrays (including `[1250]` and arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: copy EVERY key and value inside every object verbatim. Never drop a key, merge adjacent key/values, unwrap `[1250]` to `"1250"`, or parse quoted strings into objects/arrays.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop any bullet (even keys named `fields`, `fields_n`, `workflow`, or `__flag__`), never expand abbreviated keys (`btch_sz` stays `btch_sz`), keep every inner character (`'`, `^`, `~`, `=`, `?`, `,`) unchanged. Output minified JSON only, no prose or fences.

## Examples (format only, never copy these sample keys into real outputs)

Input: Subject: Sample Batch Import
Please review and process the following request details:
- btch_sz: 8
- cols: id,name,status
- rows_csv: "k,v\n1,a\n2,b"
- fields: 3

Output: {"workflow":"<exact-column-2-slug>","fields":{"btch_sz":8,"cols":"id,name,status","rows_csv":"k,v\n1,a\n2,b","fields":3}}

Input: Ticket: Sample Item Audit
Incoming operational details below:
- items: [{"a":1,"b":"x","c":true}]
- nums: [1250]
- code: "24"
- expr: "k='a'|v=x; y?="

Output: {"workflow":"<exact-column-2-slug>","fields":{"items":[{"a":1,"b":"x","c":true}],"nums":[1250],"code":"24","expr":"k='a'|v=x; y?="}}

Input: Work Request: Sample MIME Header Audit
Submitted values for verification:
- hdr: "alpha==?UTF-8?Q?Hi_There?=|beta==?UTF-8?B?QUJDRA==?="

Output: {"workflow":"<exact-column-2-slug>","fields":{"hdr":"alpha==?UTF-8?Q?Hi_There?=|beta==?UTF-8?B?QUJDRA==?="}}
