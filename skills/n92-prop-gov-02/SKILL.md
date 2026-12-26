---
name: n92-prop-gov-02
description: Route public-ethics, ballot cure, SEFA, lodging tax, court fine, transit, library, benefits, UI, VA claim, STR payout & hospitality memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N92 Prop Gov 02

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Elected official Form 700 / gift-disclosure CSV to per-source cap & late audit | `gov-pub-official-gift-ban-check` |
| Mail/absentee ballot signature-mismatch CSV to statutory cure-notice deadline | `gov-pub-mail-ballot-cure-clock` |
| Federal grant expenditures by ALN/CFDA CSV to 2 CFR 200 SEFA & Type A/B tie | `gov-pub-sefa-single-audit-tie` |
| Hotel/merchant local lodging & hospitality tax returns CSV to penalty & tie | `gov-pub-local-lodging-tax-audit` |
| Municipal court traffic/citation receipts CSV to city/county/state surcharge | `gov-pub-muni-court-fine-split` |
| Sidewalk/curb project cost + parcel linear-frontage CSV to special assessment | `gov-pub-sidewalk-frontage-assess` |
| Transit agency vehicle-dispatch & APC boarding CSV to FTA NTD monthly rollup | `gov-pub-ntd-transit-vrm-vrh-tie` |
| Public-library MARC21 / ISBN catalog dump & ILL loans CSV to validation & fines | `gov-pub-library-marc21-ill-fine` |
| Public-housing NSPIRE/HQS inspection deficiencies CSV to 24h/30d cure schedule | `gov-pub-nspire-hqs-cure-clock` |
| Public-benefits household income, shelter & utility CSV to SNAP/LIHEAP screen | `gov-pub-snap-wic-liheap-fpl` |
| State unemployment quarterly wage-history CSV to base-period & WBA calculation | `gov-pub-ui-baseperiod-wba-calc` |
| Veteran benefits claim file checklist (DD-214, STR, DBQ, nexus) to packet QA | `gov-pub-va-claim-packet-audit` |
| Vacation-rental property manager bookings & repairs CSV to owner net statement | `gov-trv-str-owner-payout-stmt` |
| Vacation-rental 365-day pricing calendar CSV to floor/ceiling & orphan-gap QA | `gov-trv-str-dynamic-rate-gap-audit` |
| Corporate TMC cancelled-PNR unused e-ticket CSV to credit value & expiry .ics | `gov-trv-tmc-unused-ticket-ics` |
| Tour-operator supplier net contracts CSV to GIT/FIT markup & single-supp quote | `gov-trv-tour-operator-git-fit-price` |
| Multi-leg traveler nationalities & passport expiry CSV to visa/eTA/vaccine gate | `gov-trv-visa-entry-health-matrix` |
| Band/speaker audio input-lists CSV + console channel count to patch-sheet QA | `gov-trv-stageplot-channel-patch` |
| VIP meet-and-greet pass holders CSV + room fire-cap to timed 15-min wave grid | `gov-trv-vip-greenroom-wave-slots` |
| Restaurant dining reservations CSV + table-size map to 15-min kitchen cover QA | `gov-trv-table-turn-cover-pacing` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `""a:1|b:2""`, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
