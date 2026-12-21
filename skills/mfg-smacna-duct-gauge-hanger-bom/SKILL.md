---
name: mfg-smacna-duct-gauge-hanger-bom
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Ductwork takeoff schedule + pressure class to SMACNA metal gauge & hanger BOM | `mfg-smacna-duct-gauge-hanger-bom` |
| Solar ground/carport array layout + winter solstice sun angle to pitch & piles | `mfg-solar-carport-row-pitch-bom` |
| Framing cavity area x target inches to open/closed-cell spray-foam board-ft | `mfg-sprayfoam-boardfoot-barrier` |
| Roof slope lengths + panel width (16/18 in) to standing-seam panels & clips | `mfg-standing-seam-metal-roof` |
| Steam main pressure, warm-up load & pipe run LF to drip-leg & trap sizing | `mfg-steam-condensate-drip-trap` |
| Roof/floor bay spans + K/LH-series joist schedule to joists, bridging & deck | `mfg-steel-joist-metal-deck-qty` |
| Steel shop-drawing piece marks vs erection sequence & delivery manifests | `mfg-steel-piece-erection-biject` |
| Steel framing piece list (W-shapes, shear studs, bolts) to mill weight tons | `mfg-structural-steel-wshape-bom` |
| Exterior stucco/EIFS net wall sqft to lath sheets, scratch/brown bags & finish | `mfg-stucco-eifs-3coat-takeoff` |
| Submittal register + fab lead weeks + schedule NOS date to late-release alerts | `mfg-submittal-leadtime-nos-audit` |
| Site rain-gauge log + SWPPP BMP inspection CSV to >0.5-in 24hr audit | `mfg-swppp-rain-event-log-audit` |
| Roof drain layout + 1/4-in/ft tapered slope to polyiso cricket & avg R-value | `mfg-tapered-polyiso-cricket-qty` |
| Terrazzo floor zones, pattern LF & chip sizes to divider strips & resin kits | `mfg-terrazzo-divider-epoxy-qty` |
| Wet-area tile specs (size, joint width, trowel notch) to thinset & grout bags | `mfg-tile-thinset-grout-schluter` |
| Tilt-up/precast wall panel geometry & openings to panel tons, slings & braces | `mfg-tiltup-panel-rigging-brace` |
| Daily Time-and-Materials tickets vs contract OH&P caps to force-account audit | `mfg-tm-force-account-markup-qa` |
| Low-slope commercial roof polygons + perimeter zones to TPO rolls & fasteners | `mfg-tpo-epdm-roof-membrane-qty` |
| Utility trench LF, pipe OD, depth & OSHA soil-type slope to bedding & backfill | `mfg-trench-bedding-backfill-tons` |
| Schematic scope takeoff to ASTM UniFormat II elemental assembly $/GSF table | `mfg-uniformat-assembly-gsf-calc` |
| DOT/civil bid schedule vs final field quantities to >15%/25% overrun audit | `mfg-unit-price-overrun-15pct` |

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
