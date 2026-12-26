---
name: n90-prop-gov-05
description: Route nonprofit, civic & municipal ops memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N90 Prop Gov 05

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Community garden plot assignments, waitlist, dues & volunteer hours CSV to QA | `gov-np-community-garden-plot-log` |
| Specialized volunteer (attorney/CPA/MD) timesheets CSV to FASB in-kind note | `gov-np-probono-inkind-gaap-val` |
| Youth camp roster CSV to physical exam, inhaler/EpiPen authorization & swim tier | `gov-np-summer-camp-med-swim-qa` |
| Charity thrift-store POS daily close & voucher CSV to donated-goods revenue | `gov-np-thrift-store-pos-batch` |
| Community Land Trust (CLT) ground-lease resale formula to max seller price | `gov-np-clt-resale-equity-cap` |
| Nonprofit shared-space desk bookings & printing logs to member billing tie-out | `gov-np-cowork-desk-member-tie` |
| Employer union payroll check-off CSV vs local union member roster to remittance | `gov-np-union-dues-checkoff-tie` |
| CBA grievance filing dates + Step 1/2/3 business-day rules to deadline .ics | `gov-np-union-grievance-step-ics` |
| Membership election ballots & proxy forms CSV to bylaw max-proxy & quorum | `gov-np-club-election-proxy-cap` |
| Chamber of Commerce member tiers + event/ad delivery CSV to benefit fulfillment | `gov-np-chamber-tier-perks-audit` |
| Community arts season-ticket exchanges & seat-map CSV to collision-free manifest | `gov-np-community-theater-seats` |
| Civic parade/street-fair vendor applications CSV to booth, fire-lane & amp map | `gov-np-street-festival-booth-map` |
| Civic scholarship committee reviewer scorecards CSV to Z-score rank & tie-break | `gov-np-scholarship-blind-zscore` |
| Youth scouting/4-H merit badges, campout nights & tenure CSV to rank eligibility | `gov-np-scouting-4h-advancement` |
| Affiliated 501(c)(3)/501(c)(4) shared staff timesheets & invoices to allocation | `gov-np-c3-c4-cost-share-alloc` |
| Community foundation donor-advised/agency fund balances to tiered bps admin fee | `gov-np-comm-foundation-admin-fee` |
| County voter registration CSV vs precinct street-range table to assignment audit | `gov-pub-voter-roll-precinct-chk` |
| Site-plan parcel dimensions + municipal zoning table to FAR, lot-cover & setback | `gov-pub-zoning-far-setback-audit` |
| Stale-dated municipal checks & utility deposit CSV to dormancy escheatment | `gov-pub-unclaimed-prop-escheat` |
| County clerk birth/death/marriage certificate orders CSV to state surcharge tie | `gov-pub-vital-records-fee-batch` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `""a:1|b:2""`, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
