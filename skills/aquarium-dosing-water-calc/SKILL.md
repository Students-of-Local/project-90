---
name: aquarium-dosing-water-calc
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Tank LxWxH dims to exact gallons/liters, substrate lbs & fert mL doses | `aquarium-dosing-water-calc` |
| Raw chess PGN file to Seven Tag Roster, result-match & move-number audit | `chess-pgn-header-lint` |
| MIDI note numbers / pitch names + A4 reference Hz to exact Hz & cents | `music-midi-note-freq-map` |
| ABC music notation tune + target key to transposed ABC keeping meter | `ops-hobby-abc-notation-transpose` |
| Session night hours, subframe sec & LRGB/SHO ratios to sub count plan | `ops-hobby-astro-subframe-snr-plan` |
| Bonsai pot interior LxWxD cm + Akadema/pumice/lava ratios to component L | `ops-hobby-bonsai-soil-sieve-mix` |
| Page count + sheets-per-signature (4/8) to folded folio imposition | `ops-hobby-bookbinding-signature` |
| Broad-edge nib width mm + script ascender/x/descender ratio to sheet mm | `ops-hobby-calligraphy-nib-xheight` |
| Single cocktail recipe mL + guest servings + ice dilution % to batch mL | `ops-hobby-cocktail-batch-dilution` |
| RO/distilled water liters + mineral drops/g to SCA GH & KH ppm recipe | `ops-hobby-coffee-water-mineral` |
| Crochet round-by-round pattern text to stitch-count continuity QA | `ops-hobby-crochet-amigurumi-rnd` |
| Cross-stitch symbol counts + Aida fabric ct + strands to DMC skeins | `ops-hobby-crossstitch-floss-skein` |
| 15x15 crossword black-square grid to 180-deg symmetry & word-len >=3 QA | `ops-hobby-crossword-grid-sym-qa` |
| Base darkroom print seconds + f-stop dodge/burn fractions to timer table | `ops-hobby-darkroom-fstop-timing` |
| Drumming practice log BPM + target tempo goal to progressive BPM plan | `ops-hobby-drum-rudiment-tempo` |
| Espresso dose g, yield g, shot sec & TDS % to brew ratio & extraction % | `ops-hobby-espresso-dialin-ratio` |
| Produce + water total grams + target 2-3.5% salinity to exact salt g | `ops-hobby-ferment-brine-salt-pct` |
| Film stock reciprocity exponent + metered seconds to true exposure time | `ops-hobby-film-dev-reciproc-math` |
| Multi-pilot FPV 5.8GHz VTX heat roster to IMD-free channel assignment | `ops-hobby-fpv-vtx-channel-band` |
| Mystery cache clue text + A=1/digital-root rules to verified N/W coords | `ops-hobby-geocache-checksum-puzzle` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, IDs starting with digits, and CSV strings with `\n`), `[...]` arrays, and `{...}` objects are valid JSON values: copy their exact JSON value unchanged.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys from the title line, never drop bullets, never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Crochet round-by-round pattern text to stitch-count continuity QA
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"ops-hobby-crochet-amigurumi-rnd","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Mystery cache clue text + A=1/digital-root rules to verified N/W coords
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"ops-hobby-geocache-checksum-puzzle","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Tank LxWxH dims to exact gallons/liters, substrate lbs & fert mL doses
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"aquarium-dosing-water-calc","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
