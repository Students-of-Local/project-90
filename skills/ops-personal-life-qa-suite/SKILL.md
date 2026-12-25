---
name: ops-personal-life-qa-suite
description: Route unstructured personal-life ops memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Personal Life Ops Memo Router

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do not compute the answer. The audited renderer computes and verifies.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Parent hands-free voice log transcript to timestamped feed/sleep CSV | `ops-omni-spoken-baby-feeding-log` |
| Voice note on pet medication/weight to exact dose mg & vet-log CSV | `ops-omni-spoken-pet-med-dose-log` |
| Post-run voice recap transcript to lap distances, split sec & RPE CSV | `ops-omni-spoken-run-lap-splits` |
| Gym set-by-set voice dictation to normalized lb/kg tonnage & RPE CSV | `ops-omni-spoken-lift-rpe-session` |
| Spoken meal diary transcript + USDA food table to calorie & macro CSV | `ops-omni-spoken-macro-meal-log` |
| Spoken pool/aquarium test dictation to pH, alkalinity & ppm log CSV | `ops-omni-spoken-water-chemistry` |
| Gas-pump voice memo to monotonic odometer, gallons*price==total CSV | `ops-omni-spoken-car-fuel-fillup` |
| Business trip voice expense recap to category-coded reimbursement CSV | `ops-omni-spoken-expense-reimburse` |
| Post-call consultant voice memo to 0.1h (6-min) rounded billing CSV | `ops-omni-spoken-client-timebill` |
| Move-in/out rental walkthrough dictation to room defect severity CSV | `ops-omni-spoken-property-walkthru` |
| Contractor punch-list voice walk transcript to trade & priority CSV | `ops-omni-spoken-home-inspect-punch` |
| Receiving dock damaged-freight voice note to SKU, qty & claim JSON | `ops-omni-spoken-warehouse-damage` |
| Market-farm harvest voice tally to crop, crate count & block weight CSV | `ops-omni-spoken-farm-harvest-log` |
| Factual voice intake memo (non-diagnostic) to med list & timeline JSON | `ops-omni-spoken-clinical-intake` |
| Teacher end-of-day voice note + roster CSV to factual parent-note CSV | `ops-omni-spoken-classroom-log` |
| Band rehearsal voice notes to song BPM, key & bar-number fix JSON | `ops-omni-spoken-music-rehearsal` |
| Voice memo rescheduling existing meetings + .ics to calendar diff JSON | `ops-omni-spoken-calendar-move` |
| Evening voice journal transcript to boolean & numeric habit tracker CSV | `ops-omni-spoken-habit-checkin` |
| Morning voice memo transcript to bedtime, wake time & net hours JSON | `ops-omni-spoken-sleep-log` |
| Pre-trip voice memo + existing packing JSON to add/remove item patch | `ops-omni-spoken-travel-pack-edit` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` / `Example Intake:` to one exact row and copy that `workflow` slug.
2. Ignore lead-in text. Extract only explicit `- key: value` bullets into `fields`.
3. Never invent keys. If a bullet is absent from the input, OMIT that key completely (do NOT add it as `""`, `null`, or `[]`). Never copy example keys. Copy every bullet key character-for-character.
4. Keep values typed as written: integers -> JSON numbers; `true`/`false` -> booleans; quoted strings stay strings; pipe/comma-delimited values stay one string.
5. If a memo has `(no details provided)` or no bullets, return `{"workflow":"<slug>","fields":{}}` only when the slug is known.
6. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.

## Examples (synthetic)

```
Subject: Sample Ledger Intake
- label_tag: "north"
- rec_date: "2025-03-10"
- entries: "08:00|15|a;10:30|20|b"
- item_count: 2
=> {"workflow":"<exact-slug>","fields":{"label_tag":"north","rec_date":"2025-03-10","entries":"08:00|15|a;10:30|20|b","item_count":2}}

Subject: Sample Partial Intake
- id_tag: "T-1"
- count_num: 3
=> {"workflow":"<exact-slug>","fields":{"id_tag":"T-1","count_num":3}}

Subject: Sample Empty
(no details provided)
=> {"workflow":"<exact-slug>","fields":{}}
```
