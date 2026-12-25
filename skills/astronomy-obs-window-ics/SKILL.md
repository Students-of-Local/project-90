---
name: astronomy-obs-window-ics
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Observer lat/lon + target RA/Dec list to night-visibility .ics schedule | `astronomy-obs-window-ics` |
| Cell specs (V/Ah/C-rate) + target V/Wh to valid Series/Parallel pack JSON | `battery-pack-config-calc` |
| Simply-supported/cantilever beam load & section to max bending stress & deflection | `beam-deflection-stress` |
| Unbalanced chemical equation + reactant grams to balanced & limiting-reagent JSON | `chem-stoichiometry-balance` |
| Oligo primer pair sequences (A/T/C/G) to GC%, Tm, length & 3'-clamp audit | `dna-primer-tm-gc-check` |
| Raw GeoJSON FeatureCollection to RFC 7946 winding, bbox & WGS84 audit | `geojson-rfc7946-lint` |
| GPS GPX/KML track XML to distance, elevation gain & pace summary JSON | `gpx-track-elevation-stats` |
| UN ID & shipping name to 49 CFR 172.101 Hazmat Table record | `hazmat-hmt-lookup` |
| ISO 6709 sexagesimal coordinate strings to decimal WGS84 & GeoJSON | `iso6709-coord-convert` |
| Tx dBm, antenna gains, frequency & distance to FSPL & RF fade-margin JSON | `link-budget-rf-calc` |
| Scientific dataset header dump to CF-Convention units & coordinate audit | `netcdf-hdf5-meta-audit` |
| Raw lab nutrient grams to FDA 21 CFR 101.9 Nutrition Facts rounding | `nutrition-label-rounding` |
| Record and interpret test data on parts, assemblies, and mechanisms | `onet-10882-record-interpret-test-data-parts` |
| Identify required data, data acquisition plans, and test parameters | `onet-10885-identify-required-data-data-acquisition` |
| Develop, test, or program new robots | `onet-10902-develop-test-program-new-robots` |
| Perform complex calculations as part of the analysis and evaluation of data, using computers | `onet-10903-perform-complex-calculations-part-analysis` |
| Analyze data from research conducted to detect and measure physical phenomena | `onet-10905-analyze-data-research-conducted-detect` |
| Report experimental results by writing papers for scientific journals or | `onet-10906-report-experimental-results-writing-papers` |
| Analyze environmental impact statements for transportation projects | `onet-16321-analyze-environmental-impact-statements-transport` |
| Write technical reports or publications related to water resources development or water use efficiency | `onet-16324-write-technical-reports-publications-water` |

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
