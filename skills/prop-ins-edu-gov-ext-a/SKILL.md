---
name: prop-ins-edu-gov-ext-a
description: Route unstructured property/insurance/education/government memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. The audited script computes and verifies from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Graded language-reader passage + CEFR lexicon CSV to A1-C2 level coverage | `gov-edu-cefr-ipa-passage-audit` |
| Sponsored-project journal cost-transfers CSV to >90-day & unallowable gate | `gov-edu-cost-transfer-90d-check` |
| University subaward ledger CSV to single-audit risk tier & FFATA >$30k report | `gov-edu-subrecipient-ffata-audit` |
| Active grant GL balance & encumbrances CSV to burn-rate & NCE carryforward | `gov-edu-grant-nce-burn-forecast` |
| Human-subjects study payment ledger CSV to $600 IRS 1099-NEC threshold rollup | `gov-edu-participant-comp-600-1099` |
| Graduate student milestone & funding-guarantee CSV to annual review status | `gov-edu-grad-annual-progress-chk` |
| Youth-program staff & volunteer roster CSV to FBI/criminal/reporter clearance | `gov-np-youth-clearance-reporter` |
| Monthly sustainer transaction CSV to active MRR, failed-card churn & cohort tie | `gov-np-recurring-donor-mrr-churn` |
| Restricted grant ledger + tagged expense CSV to ASC 958 net-asset release tie | `gov-np-restricted-net-asset-rel` |
| Honor/memorial donations CSV to family-notification dispatch & ack parity | `gov-np-tribute-memorial-card-log` |
| Church nursery/youth room volunteer shift CSV to Two-Adult Rule & clearance QA | `gov-np-two-adult-youth-rule-chk` |
| Choir/orchestra member SATB voice-part roster & sheet-music folder log to QA | `gov-np-choir-folder-part-roster` |
| Church/nonprofit 15-passenger van driver & vehicle inspection CSV to safety gate | `gov-np-church-van-driver-cdl-mvr` |
| Youth league registrations, fee-waiver proofs & jersey sizes CSV to order BOM | `gov-np-youth-rec-scholarship-kit` |
| Senior center congregate meal sign-in CSV + Title III-C grant rate to claim | `gov-np-title3c-senior-meal-bill` |
| Community tool/toy-library checkouts CSV to overdue fines & repair-hold QA | `gov-np-tool-library-loan-ledger` |
| Civic club/Rotary/association member dues CSV to renewal invoice & lapse roll | `gov-np-civic-club-dues-grace` |
| Civic/board ranked-choice ballot CSV to round-by-round IRV elimination tally | `gov-np-ranked-choice-irv-tally` |
| Volunteer trail-crew tool-checkout & milepost work-log CSV to RTP grant match | `gov-np-trail-crew-tool-grant-log` |
| Municipal/state lobbyist registration & quarterly spend CSV to threshold audit | `gov-pub-lobbyist-quarterly-audit` |

## Extraction Rules

1. Match the full title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` / `Example Intake:` to one exact row above and copy that exact `workflow` slug. Never guess from one word.
2. Ignore lead-in prose. Extract only explicit `- key: value` bullets into `fields`.
   - Copy EVERY `- key:` bullet in order, spelling keys character-for-character. Never invent, rename, or drop keys.
   - A quoted value containing `|` or `:` is ONE single JSON string verbatim: NEVER split it into a JSON array or object.
   - Unquoted integers become JSON numbers; unquoted `true`/`false`/`null` become JSON literals. Quoted values stay JSON strings; keep inner escapes like `\n` verbatim (never double-escape, never make real newlines).
   - Never copy example keys/values unless that exact bullet appears in the input.
3. Output minified JSON only, starting `{` and ending `}`. No prose, no thinking, no markdown fences.

## Examples (synthetic; never copy keys into real outputs)

```
Subject: Graded language-reader passage + CEFR lexicon CSV to A1-C2 level coverage
- passage_id: "PASS-DEMO"
- a1_hits: 10
- a2_hits: 5
- b1_hits: 3
- b2_hits: 2
- c1_hits: 1
- c2_hits: 0
- total_tokens: 21
=> {"workflow":"gov-edu-cefr-ipa-passage-audit","fields":{"passage_id":"PASS-DEMO","a1_hits":10,"a2_hits":5,"b1_hits":3,"b2_hits":2,"c1_hits":1,"c2_hits":0,"total_tokens":21}}

Memo - Civic/board ranked-choice ballot CSV to round-by-round IRV elimination tally
- election_id: "EL-1"
- ballots: "A>B|B>A|A>B"
- seat_count: 1
=> {"workflow":"gov-np-ranked-choice-irv-tally","fields":{"election_id":"EL-1","ballots":"A>B|B>A|A>B","seat_count":1}}
```
