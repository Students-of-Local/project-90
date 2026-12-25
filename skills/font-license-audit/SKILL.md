---
name: font-license-audit
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Start your reply with `{` and end with `}`. Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Blog/podcast RSS 2.0 & Atom feeds to RFC 4287 XML, pubDate & enclosure byte QA | `cx-rss-atom-feed-schema-lint` |
| XML sitemap & sitemap-index dump to 50k-URL limit, ISO lastmod & 200-URL lint | `cx-sitemap-xml-50k-lint` |
| Project font files & CSS @font-face to license & subset inventory JSON | `font-license-audit` |
| 3D printer G-code header/footer to temp, layer & filament safety audit | `gcode-header-audit` |
| Record operating data, such as the results of surveillance tests | `onet-8513-record-operating-data-results-surveillance` |
| Record operational data, personnel attendance, or meter and gauge readings on specified forms | `onet-929-record-operational-data-personnel-attendance` |
| Brand base hex + 10 lightness steps to OKLCH ramp & sRGB gamut-clip QA | `ops-maker-color-ramp-oklch-steps` |
| Stage lighting fixture list (DMX footprint) to collision-free patch map | `ops-maker-dmx-universe-channel` |
| Sensor CoC mm, focal length mm, f-stop & subject dist to DOF & hyperfocal | `ops-maker-dolly-focal-hyperfocal` |
| PCB hole XY coordinates + M2.5/M3 screw specs to standoff & clearance QA | `ops-maker-enclosure-standoff-xy` |
| Mold cavity dimensions + resin mix ratio (1:1/2:1) to Part-A & Part-B mL | `ops-maker-epoxy-resin-pour-vol` |
| Stained glass piece perimeters + lead/foil specs to foil ft & solder oz | `ops-maker-stained-glass-foil-len` |
| Stepper rated RMS amps, Rsense Ohm & TMC driver IC to Vref mV & IRUN | `ops-maker-stepper-vref-tmc-calc` |
| STL mesh triangle/vertex dump to closed-manifold edge & bounding-box QA | `ops-maker-stl-manifold-bounds` |
| STL bounding-box extents + expected build-plate to inch/mm scale QA | `ops-maker-stl-unit-scale-check` |
| Fabrication SVG file to hairline stroke-width & RGB cut/engrave QA | `ops-maker-svg-laser-color-layers` |
| HuggingFace TGI launch args to input/total token bounds lint | `sec-tgi-router-args-lint` |
| Raw reasoning-model traces JSONL to <think> overhead report | `sec-thinking-tag-strip-audit` |
| Messy SRT transcript to valid timed SRT captions | `srt-subtitle-clean` |
| SRT/WebVTT/ASS captions to converted file + reading-speed (CPS) audit | `subtitle-cps-vtt-convert` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from one word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys or sample values from below unless that exact `- key:` line is in the incoming memo.
   - NEVER drop a bullet, invent a bullet from the title line (`+`, `&`, `/`), rename/expand abbreviated keys (`btch_sz` stays `btch_sz`), or misspell any letter of a key name. Copy every key name character-for-character (including `fields`, `fields_n`, `workflow`, `__flag__`).
   - If the incoming memo has N bullets, `"fields"` has ONLY those exact N keys.
   - Unquoted integers/decimals become bare JSON numbers (`8` -> `8`, `-5` -> `-5`, `3.14` -> `3.14`) and unquoted `true`/`false`/`null` become bare JSON booleans/`null`, even if the key name sounds like text.
   - Already-quoted strings (including `""`, `"   "`, `" hi "`, `"true"`, `"false"`, `"null"`, `"07"`, `"a,1;b,2"`, long hex/repeated strings, colon-separated strings, CSV strings with `\n`, and strings containing `\t`) are ALREADY valid JSON string literals: copy ONE single pair of JSON quotes and exact character count.
     - NEVER unquote `"true"` to `true`, `"false"` to `false`, `"null"` to `null`, or `"07"` to `7`.
     - NEVER split a quoted `;` or `|` string (`"a,1;b,2"`) into a JSON array.
     - NEVER add a second pair of escaped quotes (double-quoting), NEVER double-escape `\n` to `\\n` or `\t` to `\\t`, NEVER trim leading/trailing spaces, and NEVER shorten long repeated/hex strings.
   - Do NOT auto-close unbalanced braces/brackets (`"Broken {brace"` stays `"Broken {brace"`), and do NOT fix typos or alter any inner punctuation (`'`, `"`, `^`, `~`, `=`, `?`, `,`, `/`, `|`, `;`).
   - `[...]` arrays (including arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: keep every object intact as ONE object (do NOT split keys into separate dicts) and never wrap an array in quotes.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Output ONLY compact single-line minified JSON starting with `{` and ending with `}`. No prose, no `<think>`, no markdown fences.

## Examples (format only, never copy these sample keys into real outputs)

Input:
Subject: Sample Quoted & Delimited Check
Please review and process the following request details:
- pad_line: " hi "
- flag_str: "true"
- code: "07"
- rows_str: "a,1;b,2"
- raw_title: "Broken {brace"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"pad_line":" hi ","flag_str":"true","code":"07","rows_str":"a,1;b,2","raw_title":"Broken {brace"}}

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
