---
name: n90-prop-gov-04
description: Route nonprofit, church, charity, and civic compliance memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N90 Prop Gov 04

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | `fields` |
| --- | --- | --- |
| Nonprofit advertising/rental income & direct costs to Form 990-T UBIT >$1k tax | `gov-np-ubit-990t-silo-calc` | `gross_cents, cost_cents` |
| Multi-state corporate registrations & registered-agent CSV to renewal deadline | `gov-np-sos-annual-report-log` | `due_days` |
| Charity raffle/bingo ticket sales & prize payout CSV to state permit report | `gov-np-charitable-raffle-gaming` | `ticket_rev_cents, prize_cents` |
| Endowment fund market-value 12-quarter CSV to UPMIFA spending draw & underwater | `gov-np-upmifa-endowment-spend` | `q_vals, corpus_cents` |
| Nonprofit revenue, state registration & federal grant CSV to CPA audit trigger | `gov-np-state-audit-750k-gate` | `rev_k, fed_grant_k` |
| Gala/dinner gift CSV (>=$75 threshold) to IRS Sec 6115 quid-pro-quo disclosures | `gov-np-quid-pro-quo-75-letter` | `gift_cents, meal_fmv_cents` |
| Donated shares ticker, transfer date, high/low quote & sale CSV to gift-value | `gov-np-stock-gift-mean-price` | `shares, high_cents, low_cents` |
| Charitable Gift Annuity (CGA) donor DOB(s) + principal to ACGA rate & deduction | `gov-np-cga-acga-payout-rate-chk` | `principal_cents, rate_bps` |
| Silent/live charity auction item FMV & winning-bid CSV to bidder checkout tie | `gov-np-charity-auction-fmv-tie` | `bids, fmvs` |
| Text-to-give & QR campaign logs vs merchant settlement CSV to attribution tie | `gov-np-texttogive-utm-deposit` | `logged_codes, settled_codes` |
| Church usher, lector, A/V & nursery availability CSV to conflict-free .ics | `gov-np-sunday-ministry-rotation` | `role_slots` |
| Pastor/clergy housing allowance designation + receipts + FRV to IRC 107 limit | `gov-np-clergy-housing-sec107-cap` | `designated_c, receipts_c, frv_c` |
| Ordained minister payroll register to dual-status W-2 Box 1/3/5 & SECA audit | `gov-np-clergy-seca-w2-box-check` | `w2_box3_c, w2_box5_c, ordained` |
| Children's ministry / CCD enrollment CSV + room capacities to teacher-ratio QA | `gov-np-sunday-school-fire-ratio` | `kids, teachers, room_cap` |
| Worship service song-usage logs CSV to CCLI / OneLicense streaming report | `gov-np-ccli-onelicense-song-log` | `ccli_ids` |
| Small-group signups + host living-room caps & childcare flags to placement CSV | `gov-np-smallgroup-host-placement` | `signups, host_caps` |
| Church/civic cemetery plot sales CSV to perpetual-care trust % & deed log | `gov-np-cemetery-plot-perpetual` | `plot_sales, trust_pct` |
| VBS / youth camp registrations CSV to allergy alerts, crew splits & shirt BOM | `gov-np-vbs-camper-allergy-tshirt` | `shirt_sizes` |
| Nightly shelter bed check-in, intake-ban & motel-voucher CSV to capacity tie | `gov-np-shelter-bed-census-tieout` | `checkins, bans, beds` |
| Food bank USDA TEFAP receiving, lot-code & cooler-temp CSV to recall & food QA | `gov-np-tefap-usda-lot-temp-log` | `lot_temps` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore the Subject title and lead-in text when choosing field keys. Extract only explicit bullet lines (key before `:`, value strictly after `: `).
3. Include ONLY keys that have an explicit `- key:` bullet in the memo. Omit every absent key completely (never write `""`, `null`, `0`, or `false` for an absent key). If zero bullets appear, output `"fields":{}`.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted bullet text (including pipe-separated numbers like `"10|20|30"`) -> copy characters strictly INSIDE the quotes as ONE JSON text value (preserve every `|` verbatim, one pair of quotes ONLY, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
