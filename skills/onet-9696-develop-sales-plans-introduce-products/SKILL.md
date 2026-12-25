---
name: onet-9696-develop-sales-plans-introduce-products
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Maintain databases, mailing lists, telephone networks | `onet-9222-maintain-databases-mailing-lists-telephone` |
| Develop, prepare, and coordinate grant applications and grant-related activities to obtain funding | `onet-9226-develop-prepare-coordinate-grant-applications` |
| Develop, conduct, or coordinate health needs assessments and other public health surveys | `onet-9229-develop-conduct-coordinate-health-needs` |
| Develop sales plans to introduce products in new markets | `onet-9696-develop-sales-plans-introduce-products` |
| Identify resale opportunities and support them to achieve sales plans | `onet-9697-identify-resale-opportunities-support-them` |
| Document account activities, generate reports | `onet-9698-document-account-generate-reports-keep` |
| Maintain sales forecasting reports | `onet-9700-maintain-sales-forecasting-reports` |
| Report to supervisors about prospective firms' credit ratings | `onet-9702-report-about-prospective-firms-credit` |
| Qualified opps, win rate, ACV & cycle days to exact sales velocity JSON | `sales-funnel-velocity-calc` |
| Signed order form PDF text to verified CRM closed-won field payload | `sales-order-to-crm-sync` |
| Outbound sequence steps + prospect timezones to business-hour send windows | `sales-sdr-cadence-tz-check` |
| Type K/J/T/E thermocouple mV + CJC temp to ITS-90 NIST Celsius | `std-thermocouple-its90-nist-poly` |
| TopoJSON delta-encoded quantized arcs decoded to RFC 7946 GeoJSON | `std-topojson-arc-quantize-decode` |
| Lat/lon + ISO date to NOAA sunrise, solar noon, sunset & twilight UTC | `std-tz-boundary-solar-noon-calc` |
| 5-char UN/LOCODE (USNYC/NLRTM) port & transport function decoder | `std-unlocode-port-airport-parse` |
| US 2-digit State & 5-digit County FIPS / ANSI codes normalizer | `std-us-fips-county-state-map` |
| UTM Zone Easting/Northing <-> WGS84 decimal lat/lon (<1mm Karney) | `std-utm-ups-to-wgs84-latlon` |
| Meteorological (u, v) wind vectors <-> speed & from-compass degrees | `std-wind-vector-u-v-speed-dir` |
| Invalid OGC polygons (unclosed/bowtie/winding) repaired cleanly | `std-wkt-topology-ring-repair` |
| IC power watts, T_j max & ambient C to required max heatsink R_th (C/W) | `thermal-heatsink-budget` |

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
Example Intake: Outbound sequence steps + prospect timezones to business-hour send windows
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"sales-sdr-cadence-tz-check","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: IC power watts, T_j max & ambient C to required max heatsink R_th (C/W)
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"thermal-heatsink-budget","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Maintain databases, mailing lists, telephone networks
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-9222-maintain-databases-mailing-lists-telephone","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
