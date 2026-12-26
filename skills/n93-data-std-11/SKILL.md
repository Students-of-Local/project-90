---
name: n93-data-std-11
description: Route DEM, TCX/GPX, MusicXML, iCal freebusy, LDIF, mbox, QuadKey, RDP polyline, GeoJSON bbox, PRJ WKT, R-value, dB SPL, ACI 211, CRC, Q-format, biquad, battery SoC, FDA IU, SHA256SUMS, and OCFL memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N93 Data Std 11

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| ESRI ASCII Grid (.asc) DEM & .prj metadata to raster grid & min/max | `std-srtm-dem-header-extract` |
| Garmin TCX / GPX fitness activity XML to lap splits & HR/power summary | `std-fit-tcx-activity-extract` |
| MusicXML score-partwise XML to parts, measures & key/time sig JSON | `std-musicxml-score-part-extract` |
| Multiple .ics VEVENT/VFREEBUSY exports to mutual open meeting windows | `std-ical-freebusy-gap-extract` |
| RFC 2849 LDAP LDIF directory export (with :: base64) to clean CSV | `std-vcard-ldif-ldap-extract` |
| .mbox email archive to RFC 5322 JWZ conversation thread tree JSON | `std-rfc5322-mbox-thread-extract` |
| Bing Maps QuadKey string <-> XYZ (z, x, y) & parent/child hierarchy | `std-bing-quadkey-tile-conv` |
| GPS polyline simplified via Ramer-Douglas-Peucker within epsilon | `std-douglas-peucker-polyline-simp` |
| GeoJSON FeatureCollection bbox accuracy & antimeridian audit | `std-geojson-spatial-index-bbox` |
| ESRI .prj WKT1 projection strings parsed to datum & PROJ params | `std-esri-shapefile-prj-wkt-parse` |
| Multi-layer wall/pipe insulation specs to R-value, U-value & W/m^2 | `std-conduction-convection-rvalue` |
| Sound sources in dBA/dBC combined logarithmically & distance drop | `std-acoustic-db-spl-addition` |
| Target concrete f'c, slump & aggregate moisture to ACI 211 batch | `std-concrete-mix-aci-211-batch` |
| Hex byte buffers to CRC-8, CRC-16/MODBUS/CCITT, CRC-32 & CRC-32C | `std-crc-16-32-polynomial-verify` |
| Signed/unsigned Qm.n fixed-point integers <-> real values & error | `std-fixed-point-qformat-convert` |
| Audio/DSP biquad specs (LPF/HPF/BPF/Notch, fc, Q, fs) to [b0..a2] | `std-iir-biquad-bilinear-coeffs` |
| Discharge current log + Peukert exponent to effective Ah & SoC % | `std-battery-peukert-soc-coulomb` |
| Vitamin A/D/E legacy IU amounts converted to FDA 2020 mcg RAE / mg | `std-fda-dietary-supplement-iu-mcg` |
| SHA256SUMS / BLAKE3 manifest vs file inventory audit for mismatches | `std-sha256sum-manifest-verify` |
| OCFL 1.1 inventory.json validator (versions, fixity & path map) | `std-ocfl-object-inventory-lint` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a|b"`) -> JSON string `"a|b"` with NO inner backslash quotes (never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
