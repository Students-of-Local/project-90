---
name: mfg-cryo-tank-boiloff-bor-calc
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Cryogenic LN2/LOX/LH2 tank geometry, MLI U-value & h_fg to %/day boil-off | `mfg-cryo-tank-boiloff-bor-calc` |
| Culvert barrel size, length, slope, Ke & tailwater to FHWA HW/D headwater | `mfg-culvert-inlet-outlet-hwd` |
| Gas dust stream ACFM, viscosity, particle SG & cyclone D to Lapple d50 & dP | `mfg-cyclone-lapple-d50-cutsize` |
| Pond stage-storage table + orifice/weir outlet + inflow to Modified Puls route | `mfg-detention-pond-pulsorouting` |
| Slope slice geometry (W, b, alpha, c', phi', u) to Ordinary/Bishop FS | `mfg-slope-stability-bishop-fs` |
| Site latitude, window height, azimuth & overhang depth to solstice shade % | `mfg-solar-overhang-shading-geom` |
| Column P/Mx/My + soil q_allow & footing LxBxT to bearing, shear & flexural QA | `mfg-spread-footing-bearing-shear` |
| High-rise stair shaft doors, crack leakage area & stack temp to fan CFM | `mfg-stairwell-pressurization-cfm` |
| Soil c', phi', gamma, water-table depth & footing B/L/Df to q_ult & q_allow | `mfg-terzaghi-meyerhof-bearing` |
| Wall/slab assembly clear-field R + slab-edge/balcony psi-values to U_eff | `mfg-thermal-bridge-psi-effective` |
| Wood-frame shear-wall line loads + aspect ratio to SDPWS unit shear & hold-down | `mfg-timber-shearwall-holdown` |
| Prepare information regarding design, structure specifications, materials, color, equipment, estimated costs | `onet-130-prepare-regarding-design-structure-specifications` |
| Prepare contract documents for building contractors | `onet-134-prepare-contract-documents-building-contractors` |
| Prepare operating and maintenance manuals, studies, or reports | `onet-140-prepare-operating-maintenance-manuals-studies` |
| Develop detailed design drawings and specifications for mechanical equipment, dies, tools, and controls | `onet-1447-develop-detailed-design-drawings-specifications` |
| Review and analyze specifications, sketches, drawings, ideas | `onet-1449-review-analyze-specifications-sketches-drawings` |
| Compute mathematical formulas to develop and design detailed specifications for components or machinery | `onet-1450-compute-mathematical-formulas-develop-design` |
| Design scale or full-size blueprints of specialty items | `onet-1453-design-scale-full-size-blueprints` |
| Distribute compiled geodetic data to government agencies or the general public | `onet-16290-distribute-compiled-geodetic-data-government` |
| Verify the mathematical correctness of newly collected survey data | `onet-16292-verify-mathematical-correctness-newly-collected` |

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
