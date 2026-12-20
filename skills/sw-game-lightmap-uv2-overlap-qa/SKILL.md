---
name: sw-game-lightmap-uv2-overlap-qa
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Perform administrative duties, such as hiring employees, ordering supplies, or keeping records | `onet-7856-perform-administrative-duties-hiring-employees` |
| Maintain patients' records | `onet-9387-maintain-patients-records` |
| Transcribe dictation for a variety of medical reports | `onet-9413-transcribe-dictation-variety-medical-reports` |
| Review and edit transcribed reports or dictated material for spelling, grammar, clarity, consistency | `onet-9414-review-edit-transcribed-reports-dictated` |
| Translate medical jargon and abbreviations into their expanded forms | `onet-9417-translate-medical-jargon-abbreviations-expanded` |
| Identify mistakes in reports and check with doctors to obtain the correct information | `onet-9419-identify-mistakes-reports-check-doctors` |
| Perform data entry and data retrieval services | `onet-9420-perform-data-entry-data-retrieval` |
| Produce medical reports, correspondence, records, patient-care information, statistics, medical research | `onet-9421-produce-medical-reports-correspondence-records` |
| Perform a variety of clerical and office tasks | `onet-9424-perform-variety-clerical-office-tasks` |
| Receive patients, schedule appointments, and maintain patient records | `onet-9426-receive-patients-schedule-appointments-maintain` |
| Reaction count + 10% overage + 1x reagent uL to exact master-mix table | `pcr-mastermix-recipe` |
| Biobank/lab freezer transfer log to verified chain-of-custody JSON | `sample-chain-custody` |
| Static mesh UV2 chart bounding boxes to [0..1] bounds & overlap audit | `sw-game-lightmap-uv2-overlap-qa` |
| Translated CJK/Cyrillic/Latin game strings to missing font glyph check | `sw-game-localization-font-glyphs` |
| Deterministic sim/rollback netcode AST to non-deterministic API scan | `sw-game-lockstep-determinism-lint` |
| 3D mesh LOD0..LOD3 stats JSON to >=50% reduction & material-slot parity | `sw-game-lod-triangle-ratio-qa` |
| Character animation frames atlas JSON to foot-pivot jitter & drift audit | `sw-game-sprite-pivot-consistency` |
| Game build UI font pt, input glyphs, Deck perf & cloud config to QA | `sw-game-steam-deck-verified-qa` |
| Game build folder tree + SteamPipe depot rules to validated .vdf pack | `sw-game-steam-store-depot-vdf` |
| Cutscene subtitle cues & durations JSON to 20-CPS reading-speed QA | `sw-game-subtitle-cps-timing-qa` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words from the title line into fields!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"req":"^1.2.0","tag":"d4"}}

Input:
Ticket: Sample Table Import
Incoming operational details below:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Memo - Sample Spec Audit
Recorded parameters from intake:
- site: s1
- code: "24"
- cfg_yaml: "k='a'|v=x; k='b'|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<exact-column-2-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k='a'|v=x; k='b'|v=y?=","nums":[1250],"win":90}}

Input:
Work Request: Pressure + Temp/Flow/Valve Calibration Table
Submitted values for verification:
- psi_in: 45

Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}
