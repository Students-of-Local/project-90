---
name: mfg-niosh-lifting-rwl-li-calc
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Shop-floor manual task geometry & weights to NIOSH RWL & Lifting Index JSON | `mfg-niosh-lifting-rwl-li-calc` |
| Skewed/unilateral measurement CSV to percentile ISO 22514 non-normal Ppk | `mfg-nonnormal-weibull-ppk-calc` |
| Gearbox/hydraulic oil-lab CSV (Fe/Cu/Cr ppm, cSt, Karl-Fischer) to alert log | `mfg-oil-analysis-wear-alarm` |
| Monochromatic optical-flat fringe-band CSV to flatness error (um/in) | `mfg-optical-flatness-fringe-qa` |
| OSHA 300 injury log + payroll hours CSV to TRIR, DART & LTIR incidence rates | `mfg-osha-300a-trir-dart-calc` |
| CMMS monthly PM vs reactive work-orders CSV to 10%-rule compliance & wrench % | `mfg-pm-compliance-wrench-kpi` |
| Automation bore/rod dia, stroke, PSI & cycles/min to force, buckling & SCFM | `mfg-pneumatic-cylinder-scfm-calc` |
| CAD surface area ft2, mil thickness & SG to powder-coat / paint lbs & cost | `mfg-powdercoat-surface-film-calc` |
| Supplier PPAP submission index + Level 1-5 rule to 18-element completeness QA | `mfg-ppap-18element-level-audit` |
| Hub/shaft diameters, E/nu & interference to Lamé contact pressure & temp | `mfg-press-shrink-fit-stress` |
| Centrifugal pump curve + RPM/impeller trim + sump suction to affinity & NPSH | `mfg-pump-affinity-npsh-margin` |
| System Reliability Block Diagram JSON + block availabilities to system A_sys | `mfg-rbd-series-parallel-avail` |
| Plant RCRA hazwaste drum log & manifests to 90/180-day storage & code audit | `mfg-rcra-hazwaste-90day-clock` |
| Reflow oven thermocouple CSV to ramp, soak, TAL & peak-temp J-STD-020 QA | `mfg-reflow-jstd020-profile-qa` |
| End-of-arm tooling + part mass/CoG offset to robot wrist torque & cycle QA | `mfg-robot-cell-payload-inertia` |
| 3D print STL bounding boxes + Z-stack rules to SLS/DMLS build-volume pack | `mfg-sls-dmls-build-tray-pack` |
| Press/mold changeover video-study CSV to SMED internal/external savings plan | `mfg-smed-changeover-split-calc` |
| SMT Pick-and-Place centroid CSV to board-bound, grid & rotation sanity lint | `mfg-smt-cpl-centroid-alignment` |
| Time-series measurement CSV to tabular CUSUM & EWMA small-shift detector | `mfg-spc-ewma-cusum-drift-qa` |
| Batch process single-reading CSV to Individual & Moving-Range (I-MR) chart | `mfg-spc-imr-individual-chart` |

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
