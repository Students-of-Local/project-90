---
name: n92-office-ops-07
description: Route voice memo, woodshop, birding, astronomy, ham ADIF, Anki, incident, DOT, HVAC, fitness, and HAR tracker memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N92 Office Ops 07 (Voice, Woodshop, Ham, HVAC, Fitness & HAR)

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | `fields` |
| --- | --- | --- |
| Casual voice memo transcript to recipient-linked gift-idea ledger JSON | `ops-omni-spoken-gift-idea-log` | `recipient, idea` |
| Woodshop voice measurements to fractional-inch & decimal-mm cutlist CSV | `ops-omni-spoken-woodshop-cuts` | `inches_x16` |
| Field birding voice memo to species count, trail & ISO-time eBird CSV | `ops-omni-spoken-birding-ebird` | `species, counts` |
| Backyard telescope voice memo to Messier/NGC ID, eyepiece mm & log CSV | `ops-omni-spoken-astronomy-obs` | `target_id, eyepiece_mm` |
| Portable ham-radio QSO voice recap to valid ADIF tag-length log file | `ops-omni-spoken-ham-qso-adif` | `callsign, band` |
| Bilingual study voice memo transcript to 3-col Anki TSV flashcards | `ops-omni-spoken-vocab-anki` | `front, back` |
| Follow-up meeting transcript vs open action CSV to Done/Blocked diff | `ops-omni-spoken-action-status` | `open_ids, done_ids` |
| Incident war-room voice transcript to UTC timeline & owner decision JSON | `ops-omni-spoken-incident-bridge` | `owner, sev` |
| Shop/site voice near-miss report to zone ID, hazard enum & action JSON | `ops-omni-spoken-safety-nearmiss` | `zone, hazard` |
| Driver pre-trip walkaround voice log to DOT pass/defect checklist CSV | `ops-omni-spoken-vehicle-precheck` | `items, defects` |
| HVAC field tech voice wrap-up to superheat/subcool F, amps & parts JSON | `ops-omni-spoken-hvac-tech-log` | `suction_f, sat_f` |
| Recorded narration ASR vs script cues to skipped-line & retake CSV | `ops-omni-spoken-script-sync` | `script_n, read_n` |
| Commute brainstorm voice memo to structured thesis & claim-check list | `ops-omni-spoken-essay-outline` | `claims` |
| Second-by-second run pace/watt + HR CSV to Pa:Hr aerobic decoupling % | `ops-fit-running-hr-drift-decouple` | `ef1, ef2` |
| Submax weight & reps CSV (1..12 reps) to Epley/Brzycki 1RM & % grid | `ops-fit-1rm-epley-brzycki-table` | `weight_lb, reps` |
| Peak training block CSV + deload rules (-40% sets/-10% load) to deload CSV | `ops-fit-microcycle-deload-scale` | `sets, load_lb` |
| Climbing send log CSV (V-scale/YDS/Font) to tick pyramid & max-grade CSV | `ops-fit-climbing-grade-pyramid` | `grades` |
| Basketball box-score CSV (FGM/3PM/FTM/TOV) to eFG%, TS% & NetRtg audit | `ops-fit-basketball-ts-efg-per` | `fgm, tpm, fga` |
| Baseball batting CSV + linear weights JSON to BA, OBP, SLG, OPS & wOBA | `ops-fit-baseball-woba-ops-calc` | `hits, ab` |
| Browser HAR capture JSON to third-party cookies & pre-consent beacon QA | `ops-web-cookie-tracker-har-audit` | `hosts, first_party` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore the Subject title and lead-in text when choosing field keys. Extract only explicit bullet lines (key before `:`, value strictly after `: `).
3. Include ONLY keys that have an explicit `- key:` bullet in the memo. Omit every absent key completely (never write `""`, `null`, `0`, or `false` for an absent key). If zero bullets appear, output `"fields":{}`.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted bullet text (including pipe-separated numbers like `"10|20|30"`) -> copy characters strictly INSIDE the quotes as ONE JSON text value (preserve every `|` verbatim, one pair of quotes ONLY, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
