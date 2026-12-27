---
name: n94-general-ops-14
description: Route push payload, locale release notes, TestFlight, board COI, tithe tie-out, civic minutes/canvass, donor receipts, pantry, fund accounting, pledge, MPG, birthday ICS, moving box, reading, and roadtrip memos to 1 of 20 workflows.
---

# N94 General Ops 14

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| APNs/FCM notification JSON to 4096-byte UTF-8 & schema validator | `push-payload-size-lint` |
| Multilingual What's New text to 500-char Play / 4000-char iOS lint | `release-notes-locale-lint` |
| Rich push image/video attachments spec to APNs/FCM byte & dim limits | `sw-mob-push-rich-media-cap-audit` |
| Beta signup CSV vs TestFlight groups to deduped import & cap CSV | `testflight-tester-sync` |
| Annual board conflict-of-interest forms to Form 990 compliance register | `board-coi-disclosure-log` |
| Weekly offering count (cash bills/coins + checks) to deposit-slip tie-out | `church-tithe-batch-tieout` |
| Public meeting motions & roll-call votes to sunshine-act minutes JSON | `civic-agenda-minutes-pack` |
| Street address list to odd/even walk-order route sheets without skips | `civic-precinct-canvass-csv` |
| Annual donor gift CSV to IRS 501(c)(3) tax-acknowledgment JSON | `donor-501c3-receipt-batch` |
| Fundraiser sponsor & ticket CSV to gross/cost/net & perk fulfillment list | `event-sponsor-tier-ledger` |
| Pantry shelf inventory CSV to best-by FIFO priority & lb-distribution log | `food-pantry-fifo-audit` |
| Nonprofit ledger CSV to With-vs-Without Donor Restrictions statement | `fund-accounting-rollup` |
| Donor gifts by state CSV + state solicitation thresholds to renewal .ics pack | `gov-np-state-charity-reg-ics` |
| Capital-campaign pledges vs gifts CSV to balance & overdue schedule | `pledge-fulfillment-tracker` |
| Fill-up odometer, gallons & price CSV to exact MPG & $/mile ledger | `car-mpg-cost-per-mile` |
| Contacts CSV/vCard with BDAY fields to annual recurring .ics calendar | `contact-birthday-ics` |
| Packed box notes to numbered room-label & fragile manifest CSV | `moving-box-manifest` |
| Family yearly photo ratings CSV to 12-month balanced album page quota | `ops-home-photo-yearbook-select` |
| Goodreads/StoryGraph/notes export to deduplicated reading log CSV | `reading-tracker-normalize` |
| Shared gas, tolls, lodging & passenger-leg CSV to exact per-person split | `roadtrip-expense-split` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
