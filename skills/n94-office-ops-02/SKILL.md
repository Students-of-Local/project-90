---
name: n94-office-ops-02
description: Route PPC/SMS/SMTP/social/OG, action log, minutes, ADR, index, checkout, invoice gap, supply reorder, prepress, ZIP-FIPS, DOCX changes, org chart, ICS DST, and mail-merge memos to 1 of 20 workflows.
---

# N94 Office Ops 02

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Search campaign Impression Share & Lost IS (Budget/Rank) CSV to opportunity map | `cx-ppc-impr-share-loss-audit` |
| SMS/MMS campaign copy + subscriber TZ CSV to GSM-7 segment count & TCPA hours | `cx-sms-tcpa-gsm7-char-audit` |
| ESP SMTP bounce logs (550/421/554) to hard-suppress vs retryable-soft taxonomy | `cx-smtp-bounce-code-classify` |
| Organic social video/image batch + SRT captions to platform spec & timing QA | `cx-social-asset-spec-srt-qa` |
| New blog/landing launch URLs metadata dump to OG image bytes & canonical match | `cx-social-og-preview-cache-qa` |
| Conversion event JSON payloads to required value/currency/dedup-id lint | `meta-og-pixel-event-audit` |
| Team action-item tracker CSV to overdue, due-this-week & blocked rollup | `action-log-overdue-digest` |
| Multi-committee meeting minutes to unified cross-team action tracker CSV | `committee-minutes-actions` |
| Meeting/thread decision notes to numbered MADR/ADR Markdown record | `decision-log-adr-format` |
| Folder tree + file headers to auto-linked Markdown directory INDEX.md | `directory-readme-index-gen` |
| IT/AV gear check-out/check-in log CSV to overdue & custody-status JSON | `equipment-checkout-ledger` |
| Issued invoice CSV to sequential gap, duplicate-ID & void-check report | `invoice-numbering-gap-audit` |
| Monthly supply closet count + par levels to vendor-grouped cart CSV | `office-supply-reorder-csv` |
| Enter digitized data into electronic prepress system computer memory, using scanner, camera, keyboard, or mouse | `onet-2821-enter-digitized-data-electronic-prepress` |
| Enter data, such as coordinates of images and color specifications | `onet-2828-enter-data-coordinates-images-color` |
| Customer 5-digit ZIP CSV + HUD crosswalk to validated FIPS county rollup | `ops-csv-zip-fips-county-map` |
| Word document tracked-changes XML to author edit & unresolved comment CSV | `ops-docx-track-changes-ledger` |
| Employee manager-ID CSV to cycle-free org tree & span-of-control metrics | `ops-hr-orgchart-span-control` |
| Recurring .ics VEVENT + IANA TZID to DST-safe UTC occurrence CSV | `ops-ics-rrule-dst-expand` |
| Conditional mail-merge template + CSV to branch-coverage & leak audit | `ops-mail-merge-cond-branches` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
