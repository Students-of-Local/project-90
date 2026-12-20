---
name: std-geojson-to-wkb-ewkb-hex
description: Route unstructured operational memos to 1 of 19 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| GeoJSON geometries <-> ISO/OGC Well-Known Binary (WKB/EWKB) hex | `std-geojson-to-wkb-ewkb-hex` |
| GPX 1.1 Track/Route/Waypoint XML to RFC 7946 GeoJSON Features | `std-gpx-to-geojson-linestring` |
| Hamming (7,4), (15,11) & SECDED (72,64) syndrome & 1-bit ECC repair | `std-hamming-secded-ecc-check` |
| Genotype counts (AA, Aa, aa) to allele freq (p, q) & HWE chi-square | `std-hardy-weinberg-chi-square` |
| Airflow CFM & friction limit to ASHRAE equivalent duct size & loss | `std-hvac-duct-friction-ashrae` |
| 24-bit ICAO Mode-S ADS-B transponder hex country block decoder | `std-icao-aircraft-hex-decode` |
| Gas P, T, M & critical props to Ideal Gas vs Peng-Robinson Z-factor | `std-ideal-real-gas-compressibility` |
| Hex IEEE 754 binary16/32/64 bitfields decoded to sign, exp & mantissa | `std-ieee754-float-bit-decode` |
| Altitude (0-86 km) to 1976 US Standard Atmosphere T, P, rho & Mach 1 | `std-isa-standard-atmosphere-calc` |
| Google Earth KML XML (Placemark/Polygon/gx:Track) to RFC 7946 GeoJSON | `std-kml-gxtrack-to-geojson` |
| True vs magnetic compass bearings with declination & secular drift | `std-magnetic-declination-grid` |
| Amateur radio Maidenhead locator (FN31pr) <-> WGS84 cell & azimuth | `std-maidenhead-grid-locator` |
| Military Grid Reference System (MGRS) <-> UTM & WGS84 bbox codec | `std-mgrs-grid-ref-convert` |
| Substrate [S] vs velocity v0 table to Km, Vmax & R^2 kinetics JSON | `std-michaelis-menten-kinetics` |
| ITU-R M.585 9-digit MMSI maritime ID MID country & class decoder | `std-mmsi-maritime-decode` |
| Eurostat NUTS 0/1/2/3 hierarchical regional codes validator | `std-nuts-lau-eu-region-parse` |
| Conductor AWG/kcmil, temp & length to NEC 310.16 ampacity & % Vdrop | `std-ohm-nec-ampacity-voltage-drop` |
| Refractive indices, angle & focal length to Snell, TIR & Fresnel R | `std-optics-snell-fresnel-thinlens` |
| Orifice/Venturi differential pressure & beta ratio to mass flow rate | `std-orifice-plate-flow-iso5167` |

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
