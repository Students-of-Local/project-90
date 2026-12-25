---
name: ops-fit-tennis-elo-match-stats
description: Route unstructured operational memos to 1 of 17 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Tennis match stats CSV to 1st-serve %, break-point % & surface Elo JSON | `ops-fit-tennis-elo-match-stats` |
| Trail ultra segment miles + vert gain ft to GAP pace & aid cutoffs CSV | `ops-fit-trail-ultra-vert-pace` |
| Triathlon Swim/T1/Bike/T2/Run split times to /100m, mph & /mi table | `ops-fit-triathlon-brick-splits` |
| Daily training TSS CSV to 42d CTL fitness, 7d ATL fatigue & TSB form | `ops-fit-tss-ctl-atl-tsb-load` |
| Verified 5K/10K/HM race result to Daniels VDOT E/M/T/I/R pace zone table | `ops-fit-vdot-pace-zone-matrix` |
| Step-test watts, HR & blood lactate mmol/L CSV to LT1 & LT2 thresholds | `ops-fit-vo2-lactate-curve-fit` |
| 12-min Cooper meters / 1-mi Rockport HR CSV to VO2max & percentile JSON | `ops-fit-vo2max-cooper-rockport` |
| Workout set-log CSV + exercise-muscle map to weekly hard-set volume CSV | `ops-fit-weekly-muscle-set-vol` |
| Powerlifter bodyweight kg + S/B/D lifts to IPF GL & DOTS score CSV | `ops-fit-wilks-dots-powerlift` |
| Game quarter/inning substitution CSV to minimum playing-time audit | `ops-fit-youth-playing-time-log` |
| Endurance duration + g/hr carb & mg/hr sodium targets to aid-station schedule | `race-fueling-carb-plan` |
| Target marathon/5K/10K finish time to even & negative-split pace band | `race-pace-splits-table` |
| O2 % mix + max PPO2 (1.4/1.6 bar) to exact MOD, EAD & best-mix table | `scuba-nitrox-mod-calc` |
| Athlete entry times CSV + lane count to circle-seeded heat sheet | `swim-track-heat-seeding` |
| Seeded team list to valid round-robin or single-elimination bracket JSON | `tournament-bracket-gen` |
| Daily scale weight & calorie CSV to 7-day moving average & weekly rate | `weight-trend-ewma-csv` |
| Game schedule CSV + family roster to fair snack & carpool rotation .ics | `youth-sports-rotation-ics` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from one word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys or sample values from below unless that exact `- key:` line is in the incoming memo.
   - NEVER drop a bullet, invent a bullet from the title line (`+`, `&`, `/`), rename/expand abbreviated keys (`btch_sz` stays `btch_sz`), or misspell any letter of a key name. Copy every key name character-for-character (including `fields`, `fields_n`, `workflow`, `__flag__`).
   - If the incoming memo has N bullets, `"fields"` has ONLY those exact N keys.
   - Unquoted integers/decimals become bare JSON numbers (`8` -> `8`, `-5` -> `-5`, `3.14` -> `3.14`) and unquoted `true`/`false`/`null` become bare JSON booleans/`null`, even if the key name sounds like text.
   - Already-quoted strings in the memo (including `""`, `"   "`, `" hi "`, `"07"`, long colon-separated strings, CSV strings with `\n`, and strings containing `\t`) are ALREADY valid JSON string literals: copy ONE single pair of JSON quotes (`" hi "`, `"07"`). NEVER add a second pair of escaped quotes (`"\" hi \""`), NEVER double-escape `\n` to `\\n` or `\t` to `\\t`, NEVER trim leading/trailing spaces, and NEVER unquote `"07"` to `7`.
   - Do NOT auto-close unbalanced braces/brackets (`"Broken {brace"` stays `"Broken {brace"`), and do NOT fix typos or alter any inner punctuation (`'`, `"`, `^`, `~`, `=`, `?`, `,`, `/`, `|`, `;`).
   - `[...]` arrays (including arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: keep every object intact as ONE object (do NOT split keys into separate dicts) and never wrap an array in quotes.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Output ONLY compact single-line minified JSON starting with `{` and ending with `}`. No prose, no `<think>`, no markdown fences.

## Examples (format only, never copy these sample keys into real outputs)

Input:
Subject: Sample Blank & Quote Check
Please review and process the following request details:
- pad_line: " hi "
- empty_line: ""
- code: "07"
- raw_title: "Broken {brace"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"pad_line":" hi ","empty_line":"","code":"07","raw_title":"Broken {brace"}}

Input:
Ticket: Sample Array & Escape Import
Incoming operational details below:
- rows_csv: "k,v\n1,a\n2,b"
- tsv_list: ["A\tB"]
- items: [{"a":1,"b":"x","c":true}]

Output:
{"workflow":"<exact-column-2-slug>","fields":{"rows_csv":"k,v\n1,a\n2,b","tsv_list":["A\tB"],"items":[{"a":1,"b":"x","c":true}]}}

Input:
Memo - Sample Typed Field Intake
Recorded parameters from intake:
- opt_a: null
- list_text: ["x","y"]
- num_text: 42
- dec_text: 3.14
- btch_sz: 8

Output:
{"workflow":"<exact-column-2-slug>","fields":{"opt_a":null,"list_text":["x","y"],"num_text":42,"dec_text":3.14,"btch_sz":8}}

Input:
Ticket: Tank A & B + Pressure/Temp Log
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
