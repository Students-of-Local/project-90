---
name: std-pcb-creepage-clearance-ipc2221b
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| IPC-2221B / IEC 60664-1 peak voltage to PCB clearance & creepage mm | `std-pcb-creepage-clearance-ipc2221b` |
| Plasma conc vs time series to trapezoidal AUC_0-inf & t1/2 math | `std-pharmacokinetic-auc-half-life` |
| Google Open Location Code (Plus Code) <-> WGS84 lat/lon bounds | `std-plus-code-olc-codec` |
| Query coordinates + GeoJSON Polygon with holes winding containment | `std-point-in-polygon-winding` |
| GeoJSON Polygon / MultiPolygon to planar & geodesic km^2 area | `std-polygon-shoelace-spherical-area` |
| Real kW, initial PF & target PF to capacitor bank kVAR & amp drop | `std-power-factor-capacitor-kvar` |
| Amino-acid sequence to monoisotopic MW, theoretical pI & A280 eps | `std-protein-mw-pi-extinction` |
| Ingredient gram weights + USDA nutrient table to per-serving %DV | `std-recipe-usda-nutrition-panel` |
| Earthquake seismic moment M0 <-> Mw magnitude & radiated energy J | `std-seismic-magnitude-energy-moment` |
| DNA/RNA FASTA sequences to GC%, CpG obs/exp ratio & k-mer entropy | `std-sequence-gc-cpg-kmer-profile` |
| NIST SP 811 unit converter across mass, pressure, energy & torque | `std-si-unit-conversion-exact` |
| Sample rate fs, FFT length N & window to bin Hz, Nyquist & ENBW | `std-signal-fft-bin-nyquist-calc` |
| SMILES chemical notation bracket/ring parity & formula counter | `std-smiles-formula-check` |
| Sieve % passing, Atterberg LL/PI & sand/silt/clay to USCS/USDA class | `std-soil-uscs-usda-texture-class` |
| UTC timestamps to Julian Day (JDN/MJD), lunar age & illumination % | `std-solar-lunar-ephemeris-phase` |
| Site lat, day-of-year & array tilt/azimuth to POA incidence angle | `std-solar-pv-azimuth-tilt-irrad` |
| Subgroup measurements + USL/LSL to Xbar-R control limits & Cp/Cpk | `std-spc-xbar-r-cpk-process-cap` |
| Helical compression spring wire, OD, coils & G to rate k & Wahl stress | `std-spring-helical-rate-stress` |
| Saturation water/steam table lookup & interpolation (T/P -> h, s, v) | `std-steam-iapws-saturation-table` |
| WGS84 Geodetic (lat, lon, h) <-> ECEF (X, Y, Z) meters codec | `std-sun-earth-ecef-lla-convert` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line directly to the single matching `workflow` slug above (jump straight to the matching row; never list non-matching rows). NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`; copy every character verbatim including trailing `=` or `?`.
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
- cfg_yaml: "k=:a|v=x; k=:b|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k=:a|v=x; k=:b|v=y?=","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
