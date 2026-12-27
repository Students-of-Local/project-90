---
name: n94-mfg-qa-01
description: Route acoustic privacy, AGMA gear, AHU coil, API 520 PRV, Bowditch traverse, turbine heat rate, CHP, daylight, soil, ADA slope, survey, CMM, CMMS, CoA, DOE, GRR, and GD&T memos to 1 of 20 deterministic workflows.
---

# N94 Mfg QA 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Partition TL spectrum + masking sound octave dB to Articulation Index & PI% | `mfg-acoustic-privacy-ai-pi-calc` |
| Spur/helical gear power, RPM, teeth, face width & HB to AGMA bending/contact SF | `mfg-agma-gear-bending-pitting-sf` |
| AHU mixed-air state, leaving-coil target & CFM to sensible/latent tons & GPM | `mfg-ahu-coil-sensible-latent-gpm` |
| Vessel MAWP, fire wetted-area / blocked flow & MW/Z to API 520 PSV orifice | `mfg-api520-prv-orifice-sizing` |
| Closed survey traverse bearings & distances to Bowditch compass-rule adjust | `mfg-bowditch-traverse-closure` |
| Gas/steam turbine pressure ratio, TIT, ambient C & steam conditions to heat rate | `mfg-brayton-rankine-heatrate` |
| Campus hourly electric/thermal demand + CHP turbine specs to EU PES & ROI | `mfg-chp-cogeneration-pes-calc` |
| Sensor-grid annual daylight illuminance CSV to LEED sDA >=55% & ASE <=10% | `mfg-daylight-sda-ase-zone-audit` |
| Clay stratigraphy (e0, Cc, Cr, OCR, Cv, Hdr) + fill load to settlement & t90 | `mfg-soil-consolidation-settle` |
| Paving/sidewalk spot-grade XYZ points CSV to longitudinal & <=2% cross-slope QA | `mfg-tin-grade-ada-cross-slope` |
| Prepare progress or technical reports | `onet-16294-prepare-progress-technical-reports` |
| Maintain databases of geodetic and related information | `onet-16295-maintain-databases-geodetic-coordinate-descriptiv` |
| Compute, retrace, or adjust existing surveys of features such as highway alignments, property boundaries | `onet-16296-compute-retrace-adjust-existing-surveys` |
| Compute horizontal and vertical coordinates of control networks | `onet-16297-compute-horizontal-vertical-coordinates-control` |
| CMM CSV actual XYZ/IJK measurements vs nominal CAD to out-of-tol report | `mfg-cmm-deviation-report-audit` |
| CMMS work-order breakdown timestamps to asset MTBF, MTTR & availability % | `mfg-cmms-mtbf-mttr-avail` |
| Raw-material/resin Certificate of Analysis values vs ASTM limits to CoA pass | `mfg-coa-astm-spec-compliance` |
| 2^k full-factorial or Taguchi L9 experiment CSV to effects & ANOVA F-table | `mfg-doe-factorial-anova-calc` |
| Appraiser x Part x Trial measurement CSV to AIAG %GRR & ndc ANOVA scorecard | `mfg-gauge-rr-msa-anova-calc` |
| Drawing GD&T feature-control-frame table to datum DOF & modifier syntax QA | `mfg-gdt-datum-dof-frame-lint` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
