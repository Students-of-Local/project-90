---
name: mfg-cmu-masonry-mortar-grout-qty
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| CMU wall areas, lintels & rebar-cell spacing to block, mortar & grout CY | `mfg-cmu-masonry-mortar-grout-qty` |
| Landscape irrigation zone schedule to PVC pipe LF, valves, heads & 14AWG wire | `mfg-commercial-irrigation-takeoff` |
| Concrete wall height, pour rate (ft/hr) & temp to ACI 347 pressure & form ties | `mfg-concrete-formwork-tie-press` |
| Panel multi-wire branch circuit wiring table to handle-tie & neutral load QA | `mfg-mwbc-neutral-handle-tie-qa` |
| Conductor count, AWG & insulation (THHN/XHHW) to NEC Ch.9 <=40% conduit size | `mfg-nec-ch9-conduit-fill-size` |
| Commercial kitchen equipment / welder schedules to NEC 220.56 & 630 demand | `mfg-nec220-kitchen-welder-demand` |
| Service conductor size & feeder OCPD amps to NEC 250.66 GEC & 250.122 EGC | `mfg-nec250-gec-egc-ground-size` |
| Segmental retaining-wall profile LxH to block, geogrid layers & #57 gravel | `mfg-retaining-wall-geogrid-qty` |
| Roof tributary areas + 100-yr rainfall in/hr to IPC primary & scupper sizing | `mfg-roof-drain-scupper-ipc-calc` |
| Roof dimensions + ASCE edge zone width to Zone 1/2/3 fastener spacing BOM | `mfg-roof-uplift-zone-nail-calc` |
| Test new systems to ensure that they are in working order | `onet-11628-test-new-they-working-order` |
| Maintain records of equipment maintenance work or repairs | `onet-11631-maintain-records-equipment-maintenance-repairs` |
| Maintain parts inventories and order any additional parts needed for repairs | `onet-11633-maintain-parts-inventories-order-any` |
| Complete repair bills, shop records, time cards, or expense reports | `onet-11638-complete-repair-bills-shop-records` |
| Enter information into computers to copy programs from one electronic component to another or to draw, modify | `onet-11641-enter-computers-copy-programs-one` |
| Read specifications, such as blueprints, charts, or schematics, to determine machine settings or adjustments | `onet-11642-read-specifications-blueprints-charts-schematics` |
| Analyze equipment performance records to assess equipment functioning | `onet-11644-analyze-equipment-performance-records-assess` |
| Collect coins and bills from machines, prepare invoices, and settle accounts with concessionaires | `onet-13837-collect-coins-bills-machines-prepare` |
| Record transaction information on forms or logs, and notify designated personnel of discrepancies | `onet-13843-record-transaction-forms-logs-notify` |
| Maintain records of machine maintenance and repair | `onet-13845-maintain-records-machine-maintenance-repair` |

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
