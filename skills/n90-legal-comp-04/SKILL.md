---
name: n90-legal-comp-04
description: Route regulatory, patent & corporate governance memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N90 Legal Comp 04

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | Required keys |
| --- | --- | --- |
| City council ordinance log CSV to 1st/2nd reading & effective-date audit | `leg-ordinance-reading-effective` | `eff_offset_days, readings` |
| Court calendar hearings CSV + certified interpreter roster to conflict map | `leg-court-interpreter-roster` | `hearings` |
| Municipal/state injury incident dates CSV to statutory ante-litem .ics | `leg-ante-litem-tort-notice-ics` | `incident_day, notice_days` |
| Insurer NAIC Risk-Based Capital components CSV to ACL RBC ratio & tier | `leg-naic-stat-rbc-ratio-calc` | `acl_rbc, total_adjusted_cap` |
| NEPA EIS / EA scoping comments & 45-day draft notice log to CEQ timing | `leg-nepa-eis-comment-window` | `close_day, pub_day` |
| Occupational radiation dosimetry badge CSV to 10 CFR 20 5-rem TEDE audit | `leg-nrc-dose-limit-10cfr20` | `badges` |
| Court clerk registry deposit & unclaimed funds CSV to 5yr Treasury sweep | `leg-court-trust-unclaimed-fund` | `deposits` |
| Regulated rep email/Slack/SMS user roster vs Smarsh/GlobalRelay capture | `leg-finra-comms-archive-gap` | `captured, roster` |
| Civil subpoena response export CSV to FRCP 45 third-party PII minimal | `leg-cyber-subpoena-pii-min` | `cols` |
| Patent claim dependency specs to 35 USC 112(e) & cycle tree audit | `leg-patent-multidep-tree-audit` | `claims` |
| Patent specification prose + drawing legend CSV to callout bijection | `leg-patent-spec-numeral-parity` | `legend_nums, spec_nums` |
| Licensed product sales CSV + tiered royalty schedule to quarterly report | `leg-patent-royalty-tier-tieout` | `sales` |
| Patent Asset Purchase Agreement Exhibit A vs USPTO assignment CSV | `leg-patent-purchase-schedule` | `exhibit_a, uspto` |
| Virtual patent-marking webpage HTML/JSON + active patent CSV to parity | `leg-patent-marking-35usc287` | `active, page` |
| Marketing/partner asset metadata JSON to TM/R symbol & brand-guideline QA | `leg-brand-usage-trademark-qa` | `assets` |
| Down-round priced financing terms + prior preferred classes to BBWA math | `leg-antidilution-bbwa-calc` | `new_price_cents, old_price_cents` |
| Option/RSA grant CSV (4yr, 1yr cliff) to monthly integer vest ledger | `leg-equity-4yr-vesting-sched` | `months_elapsed, total_shares` |
| Bylaws notice/quorum rules + board meeting attendance to validity JSON | `leg-board-notice-quorum-audit` | `notice_days, present, total_directors` |
| Stockholder ballot CSV + record-date share ledger to Inspector report | `leg-agm-proxy-inspector-tally` | `ballots` |
| Global subsidiary org chart to missing intercompany IP & services map | `leg-intercompany-agreements` | `subs` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> ONE JSON string verbatim with one pair of quotes ONLY (never double-quote, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
