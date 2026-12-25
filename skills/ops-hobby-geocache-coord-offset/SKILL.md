---
name: ops-hobby-geocache-coord-offset
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Base WGS84 lat/lon + true bearing deg + meters to projected waypoint | `ops-hobby-geocache-coord-offset` |
| Concert-key ChordPro sheet + capo fret (1..9) to open-chord shape chart | `ops-hobby-guitar-capo-voicing` |
| Scale length in, string gauges & tuning Hz to per-string lbs tension | `ops-hobby-guitar-string-tension` |
| Maidenhead 4/6-char grid locator pairs to great-circle km & azimuth deg | `ops-hobby-ham-wspr-grid-dist` |
| Metal type body pt, leading pt & line count to pica depth & furniture | `ops-hobby-letterpress-leading-pt` |
| Mead batch liters, OG & yeast N-demand to TOSNA 2.0 Fermaid-O gram log | `ops-hobby-mead-staggered-nutrient` |
| MIDI event dump JSON (ticks/PPQ/SetTempo) to exact bar & second map | `ops-hobby-midi-tempo-track-map` |
| Prototype structure dims + HO/N/O/Z ratio to model mm & curve clearance | `ops-hobby-model-railroad-scale` |
| CW character WPM + effective Farnsworth WPM to exact dit/space ms table | `ops-hobby-morse-cw-farnsworth` |
| MusicXML score XML to measure beat-sum & missing-barline audit JSON | `ops-hobby-musicxml-measure-beats` |
| Key signature + chord progression to Nashville Number System chart | `ops-hobby-nashville-number-chart` |
| Origami crease grid divisions + desired final cm to starting square cm | `ops-hobby-origami-paper-grid-fit` |
| Chord symbol + inversion (root/1st/2nd/3rd) to sorted MIDI pitch list | `ops-hobby-piano-chord-inversion` |
| Piano key MIDI/freq + inharmonicity B coeffs to stretch-tuning cents | `ops-hobby-piano-tuning-inharmonic` |
| Pizza ball count, weight g, hydration % & salt % to baker's weight g | `ops-hobby-pizza-dough-ball-scale` |
| Polyrhythm ratio (3:4/5:4/7:8) + BPM to LCM beat grid & ms offsets JSON | `ops-hobby-polyrhythm-subdivide` |
| RC brushless KV, battery S-count & prop inches to RPM & pitch speed | `ops-hobby-rc-prop-pitch-speed` |
| Dinner serve clock + roast lbs/min-per-lb + side dishes to prep timeline | `ops-hobby-roast-chicken-oven-time` |
| Model rocket dry mass g + Estes/Aerotech motor curve to TWR & rod exit | `ops-hobby-rocket-thrust-to-weight` |
| Root pitch + mode/scale name to enharmonic spelled notes & triads JSON | `ops-hobby-scale-mode-intervals` |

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
