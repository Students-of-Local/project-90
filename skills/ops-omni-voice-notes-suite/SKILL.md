---
name: ops-omni-voice-notes-suite
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Publisher ONIX XML / catalog CSV to ISBN-13 checksum & BISAC audit | `ops-docs-book-isbn-onix-audit` |
| Video cutlist + stock footage license CSV to clip-cost & cap rollup | `ops-media-stock-broll-cue-budget` |
| Word-level ASR JSON to <=3-word punchy short-form SRT cue cards | `ops-media-social-video-captions` |
| Music cue sheet writer/publisher CSV to exact 100%/100% PRO split tie | `ops-media-music-cue-royalty-split` |
| Magazine issue ad-bookings CSV + PDF dimensions to size & bleed QA | `ops-media-magazine-ad-bleed-log` |
| Music & speech splice segments CSV to non-overlapping fade filter graph | `ops-media-audio-fade-ramp-plan` |
| Household battery stash CSV + smoke/sensor counts to expiry reorder CSV | `ops-home-battery-stock-rotation` |
| Travel entry/exit dates CSV to Schengen 90/180 rolling presence audit | `ops-home-passport-visa-days-calc` |
| Odometer log CSV vs auto-policy annual mileage bracket to drift alert | `ops-home-car-insurance-mileage` |
| Book wishlist CSV vs library catalog + store prices to zero-cost queue | `ops-home-library-hold-budget-sync` |
| Small-engine mower/saw hours CSV to oil, air-filter & spark-plug log | `ops-home-garage-tool-maintenance` |
| Childcare invoices CSV + provider EINs to $5,000 DCFSA claim ledger | `ops-home-daycare-fsa-claim-tieout` |
| Timestamped meeting ASR transcript + audio duration to YouTube chapters | `ops-omni-meeting-chapter-markers` |
| Voice memo ASR transcript + tag allowlist to Obsidian daily note & tasks | `ops-omni-voicememo-obsidian-task` |
| Multi-topic voice memo transcript to tagged independent note cards JSON | `ops-omni-voicememo-split-topics` |
| Team standup call ASR transcript to speaker-grounded blocker & task CSV | `ops-omni-standup-blocker-extract` |
| Spoken email dictation ASR + contacts CSV to structured draft JSON | `ops-omni-dictated-email-draft` |
| Voice shopping dictation + pantry CSV to net-new aisle grocery CSV | `ops-omni-dictated-shopping-aisles` |
| Voice note after home repair to contractor, cents, part # & warranty JSON | `ops-omni-spoken-home-maint-log` |
| Garden walk voice memo transcript to bed ID, plant species & action CSV | `ops-omni-spoken-garden-journal` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` / `Example Intake:` to one exact row and copy that `workflow` slug.
2. Ignore lead-in text. Extract only explicit `- key: value` bullets into `fields`.
3. Never invent keys. Never copy example keys. Copy every bullet key character-for-character.
4. Keep values typed as written: integers -> JSON numbers; `true`/`false` -> booleans; quoted strings stay strings; pipe/colon/comma-delimited values stay ONE single JSON string (never split into an array or object).
5. If a memo has `(no details provided)` or no bullets, return `{"workflow":"<slug>","fields":{}}` only when the slug is known.
6. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.

## Examples (synthetic)

```
Subject: Sample Ledger Intake
- label_tag: "north"
- rec_date: "2025-03-10"
- entries: "e1:11-22:45|e2:33-44:32"
- item_count: 2
=> {"workflow":"<exact-slug>","fields":{"label_tag":"north","rec_date":"2025-03-10","entries":"e1:11-22:45|e2:33-44:32","item_count":2}}

Subject: Sample Partial Intake
- id_tag: "T-1"
- count_num: 3
=> {"workflow":"<exact-slug>","fields":{"id_tag":"T-1","count_num":3}}

Subject: Sample Empty
(no details provided)
=> {"workflow":"<exact-slug>","fields":{}}
```
