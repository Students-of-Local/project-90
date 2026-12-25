---
name: mfg-firewise-defensible-space-qa
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Start your reply with `{` and end with `}`. Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| WUI parcel tree crown-spacing, slope % & ladder-fuel audit CSV to Firewise QA | `mfg-firewise-defensible-space-qa` |
| Flare/RTO gas composition, combustion temp & inlet/outlet THC to DRE & NHV | `mfg-flare-thermal-ox-dre-nhv` |
| Packaged food-waste depackager inbound loads & contamination % to billing tie | `mfg-foodwaste-depack-tipfee-tie` |
| Forest inventory DBH/species plots to Jenkins allometric biomass & tCO2e pool | `mfg-forest-carbon-allometric-tco2` |
| Irrigation water generic E. coli CFU/100mL CSV to FSMA GM <=126 & STV <=410 | `mfg-fsma-ag-water-ecoli-gm-stv` |
| Produce harvest lbs/hr, field temp, target temp & respiration to cooling tons | `mfg-hydrocooler-78-cooling-btu` |
| Target N-P-K-Ca-Mg-S ppm + water alkalinity to A/B stock-tank salt grams | `mfg-hydroponic-ab-stock-ec-ppm` |
| Invasive species treatment polygons, cut-stump mix % & daily tank log to audit | `mfg-invasive-herbicide-polygon-log` |
| Irrigation well GPM, TDH ft & electric kWh / diesel gal/hr to pump efficiency | `mfg-irrig-pump-wire-to-water-eff` |
| Irrigation water Ca/Mg/Na meq/L & ECw + crop ECe to SAR & leaching fraction | `mfg-irrigation-sar-leaching-frac` |
| Plume pore volume, PCE/TCE mass & soil oxidant demand to ISCO permanganate kg | `mfg-isco-oxidant-stoich-dose` |
| Water plant 6-jar coagulant mg/L vs settled NTU turbidity & UV254 CSV to opt | `mfg-jar-test-alum-coagulant-opt` |
| Environmental lab EDD CSV (sample/method-blank/MS/MSD/LCS) to EPA data flags | `mfg-lab-edv-ms-msd-rpd-holdtime` |
| Landfill cell scale tons, aerial LiDAR void CY & cover soil to density & life | `mfg-landfill-airspace-compaction` |
| Landfill wellhead CH4/O2/temp CSV + NMOC lab ppm to NSPS WWW/XXX flare audit | `mfg-landfill-gas-nmoc-tier2-qa` |
| Layer barn daily egg counts, grading packout & feed CSV to hen-day % & FCR | `mfg-layer-flock-henday-packout` |
| Refinery/plant Method 21 valve/flange PPM CSV to 5/15-day LDAR repair clock | `mfg-ldar-method21-leak-repair` |
| Livestock trailer deck sqft, head weight class & NWS heat-index to TQA/BQA QA | `mfg-livestock-trailer-tqa-density` |
| Timber skid-trail slope % + stream crossings CSV to state BMP water-bar spacing | `mfg-logging-bmp-waterbar-culvert` |
| Sugarbush maple DBH inventory + daily sap Brix CSV to legal taps & syrup gal | `mfg-maple-sugarbush-tap-brix86` |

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
