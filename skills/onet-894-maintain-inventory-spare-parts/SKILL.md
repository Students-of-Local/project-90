---
name: onet-894-maintain-inventory-spare-parts
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Maintain inventory of spare parts | `onet-894-maintain-inventory-spare-parts` |
| Determine feasibility of using standardized equipment or develop specifications for equipment required | `onet-898-feasibility-standardized-equipment-develop-specific` |
| Enter information into computer to copy program or to draw, modify, or store schematics | `onet-899-enter-computer-copy-program-draw` |
| Develop or modify industrial electronic devices, circuits, or equipment, according to available specifications | `onet-901-develop-modify-industrial-electronic-devices` |
| Examine passenger documentation to determine destinations and to assign boarding passes | `onet-9758-examine-passenger-documentation-destinations-assig` |
| Song lyric stanzas + target meter template to syllable-count & rhyme QA | `ops-hobby-songwriting-syllable-sc` |
| 9x9 Sudoku clue & candidate solution strings to Latin-box & clue QA | `ops-hobby-sudoku-puzzle-valid` |
| MIDI SysEx patch hex dump to F0..F7 framing, byte count & checksum QA | `ops-hobby-synth-patch-sysex-len` |
| Enclosure base cm + drainage/charcoal/ABG layer depths to liter bags | `ops-hobby-terrarium-substrate-vol` |
| Party levels + monster CR/XP list to encounter multiplier & loot split | `ops-hobby-ttrpg-xp-encounter-cr` |
| Weaving width/length, EPI/PPI, shrinkage & loom waste to warp & weft yd | `ops-hobby-weaving-warp-reed-calc` |
| Billing cycle dates + cancel date to exact prorated refund JSON | `prorated-refund-calc` |
| LiPo pack specs (mAh, S-count, C-rating) to 1C charge amps & storage V | `rc-lipo-charge-safety` |
| Incident telemetry card to structured status-page update | `status-page-composer` |
| Support ticket export to zero-PII training/analytics dataset | `support-pii-scrub` |
| Hourly ticket volume, AHT & target SLA % to Erlang-C agent staffing table | `support-staffing-erlang-c` |
| Telescope aperture/focal-length + eyepiece list to mag, exit-pupil & TFOV | `telescope-eyepiece-table` |
| Dice expression (e.g. 4d6kh3, 2d20adv+5) to exact mean, min, max & PMF | `ttrpg-dice-odds-table` |
| Technical tutorial Markdown to extracted CLI tools, versions & env vars | `tutorial-prereq-checklist` |
| Cabinet part dimensions + blade kerf to 4x8 sheet cut-plan & board-feet | `woodwork-plywood-cutlist` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split quoted strings on `;`, `|`, or `=`.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even unusual or double-underscore keys like `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Sample Quota Check
Reference parameters:
- __flag__: 1
- max_units: 16
- tag: d4

Output:
{"workflow":"<matching-workflow-slug>","fields":{"__flag__":1,"max_units":16,"tag":"d4"}}

Input:
Example Intake: Sample Table Import
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<matching-workflow-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Sample Spec Audit
Reference parameters:
- site: s1
- code: "24"
- spec: "k=1;m=2|ok"
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","spec":"k=1;m=2|ok","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
