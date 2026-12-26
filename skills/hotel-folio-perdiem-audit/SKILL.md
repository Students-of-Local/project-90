---
name: hotel-folio-perdiem-audit
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Hotel folio text + GSA per-diem caps to reimbursable vs personal split | `hotel-folio-perdiem-audit` |
| SEC Form 13F-HR XML infotable to CUSIP check, shares & $1000 value tie | `ops-web-sec-13f-holdings-tieout` |
| Domain security.txt file to RFC 9116 Expires, Contact & PGP lint | `ops-web-security-txt-rfc9116-qa` |
| Domain RDAP/WHOIS JSON records to DNSSEC, lock & T-30d expiry .ics | `ops-web-whois-rdap-expiry-ics` |
| MediaWiki Infobox wikitext dump to typed JSON with citation URL parity | `ops-web-wikipedia-infobox-json` |
| arXiv abstract to structured claim/method card | `paper-abstract-card` |
| Passport entry/exit date log to exact Schengen 90/180-day stay counter | `schengen-90-180-calc` |
| Flight arrival times + shuttle seat capacity to minimal-wait dispatch table | `shuttle-bus-dispatch-plan` |
| External <script>/<link> CDN tags to missing integrity & crossorigin audit | `sw-ui-third-party-script-sri-audit` |
| Tooltip trigger markup + CSS to keyboard focus & Esc-dismiss audit | `sw-ui-tooltip-hover-focus-a11y` |
| HTML <meta name=viewport> tags to pinch-zoom accessibility audit | `sw-ui-viewport-zoom-blocker` |
| Vue 3 <script setup> / Svelte components to prop-destructured reactivity bug | `sw-ui-vue-svelte-reactivity-lint` |
| Interactive control bounding-box JSON to WCAG 2.5.8 24px/44px audit | `sw-ui-wcag-target-size-check` |
| PWA manifest.webmanifest shortcuts & screenshots to W3C spec audit | `sw-ui-web-manifest-extended-qa` |
| Browser localStorage/sessionStorage AST calls to token & quota lint | `sw-ui-web-storage-safety-audit` |
| Web Component class AST + shadow template to tag, slot & ::part audit | `sw-ui-webcomponent-slot-part-lint` |
| Browser WebSocket/EventSource client code to reconnect jitter & close audit | `sw-ui-ws-reconnect-backoff-lint` |
| Tailwind v3 config & classes to v4 CSS @theme & utility diff | `tailwind-v3-to-v4-migrate` |
| Hotel Banquet Event Order (BEO) text to service-charge, tax & F&B min tie | `venue-banquet-beo-audit` |
| CSS @font-face declarations to minimal critical WOFF2 preload tags | `web-font-preload-plan` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the exact row in column 1 and copy the EXACT slug from column 2. Never guess from one word; never kebab-case the title.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY explicit `- key: value` bullets into `"fields"`:
   - NEVER copy sample keys from below unless that exact `- key:` line exists in the memo. Never invent keys from title words/symbols. If the memo has 1 bullet, `"fields"` has ONLY that 1 key. Never split prose inside a bullet (e.g. `- note_text: Caller ref AB12. code X9.`) into extra keys.
   - Unquoted integers -> JSON numbers (`8`->`8`, `-5`->`-5`); unquoted `true`/`false`/`null` -> JSON booleans/null.
   - Quoted bullet: the outer `"` ARE the JSON string delimiters, not part of the value. Use ONE pair of quotes: `- spec: "a;b|c{1}"` -> `"spec":"a;b|c{1}"`; NEVER `"\"a;b|c{1}\""`. Copy `\n`/`\t` escapes once (never `\\n`). Keep `"24"` quoted, never unquote.
   - `[...]` arrays and `{...}` objects are valid JSON: copy every inner key/value verbatim; never drop, merge, unwrap `[1250]` to `"1250"`, or parse strings into arrays/objects.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop any bullet (even keys named `fields`, `fields_n`, `workflow`, or `__flag__`), never expand abbreviated keys, keep every inner character (`'`, `^`, `~`, `=`, `?`, `,`) unchanged. Output minified JSON only, no prose or fences.

## Examples (format only, never copy these keys unless they appear in the memo)
Input: Subject: Sample Batch Import
Please review and process the following request details:
- btch_sz: 8
- cols: "id,name,status"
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
Input: Memo - Sample Freeform Intake
Recorded parameters from intake:
- note_text: Caller ref AB12. code X9. status ok.
Output: {"workflow":"<exact-column-2-slug>","fields":{"note_text":"Caller ref AB12. code X9. status ok."}}
Input: Work Request: Tank A & B + Pressure/Temp Log
Submitted values for verification:
- psi_in: 45
Output: {"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}
Input: Ticket: Tank A & B + Pressure/Temp Log
Incoming operational details below:
(empty submission)
Output: {"workflow":"<exact-column-2-slug>","fields":{}}
