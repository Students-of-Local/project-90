---
name: mfg-horizontal-circular-curve
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| PI deflection angle Delta, radius R & design speed to horizontal curve & e | `mfg-horizontal-circular-curve` |
| Occupancy types & male/female occupant split to IBC Ch.29 minimum fixtures | `mfg-ibc-ch29-plumbing-fixtures` |
| Construction type (I..V), occupancy & perimeter frontage to IBC Ch.5 area | `mfg-ibc-ch5-allowable-height-area` |
| Floor occupant loads + stair/door widths to IBC egress capacity & separation | `mfg-ibc-egress-width-exit-sep` |
| BIM wall fire-ratings + hosted door/damper tags to IBC Table 716 opening QA | `mfg-ibc-fire-barrier-opening-qa` |
| Corridor graph & room-to-exit path lengths to IBC travel & dead-end audit | `mfg-ibc-travel-deadend-path-qa` |
| Building assembly areas & R/U-values to IECC / ASHRAE 90.1 UA_prop <= UA_ref | `mfg-iecc-ua-envelope-tradeoff` |
| Smart-inverter bus voltage trace + IEEE 1547 Category B curve to Q(V) & P(f) | `mfg-ieee1547-volt-var-q-curve` |
| PCC harmonic spectrum currents (h=1..50) + I_sc/I_L to IEEE 519 TDD & K-fac | `mfg-ieee519-harmonic-tdd-kfactor` |
| Substation soil resistivity, fault duration & grid L/W/rods to IEEE 80 GPR | `mfg-ieee80-substation-step-touch` |
| Feed TDS ions, temp C, membrane area & pressure to RO recovery % & flux GFD | `mfg-ro-membrane-recovery-osmotic` |
| Disturbed catchment R/K/LS/C/P inputs to RUSLE tons/acre/yr & sediment trap | `mfg-rusle-soil-loss-silt-fence` |
| Room volume + surface areas & octave NRC/alpha coefficients to Sabine RT60 | `mfg-sabine-rt60-acoustic-calc` |
| Population/EDU sewershed CSV to Harmon peaking factor, I&I & min-slope QA | `mfg-sanitary-sewer-harmon-peak` |
| Gas/liquid scrubber flow rates, packing Fp & Henry's K to % flood & tower height | `mfg-scrubber-packed-htl-flood` |
| Reinforced CMU wall height, axial load, wind PSF & bar spacing to TMS 402 QA | `mfg-tms402-masonry-wall-pm-qa` |
| Power transformer oil DGA ppm (H2/CH4/C2H2/C2H4/C2H6) to Duval Triangle fault | `mfg-transformer-dga-duval-rogers` |
| UAV/aircraft MTOW, wing area S, Cl_max, L/D, SFC & fuel/Wh to stall & range | `mfg-uav-breguet-stall-wing-load` |
| Data-center IT kW, PF, inverter eff & battery kW/cell tables to UPS runtime min | `mfg-ups-battery-peukert-runtime` |
| Sieve gradation (#4/#10/#40/#200) & Atterberg LL/PL lab CSV to USCS & AASHTO | `mfg-uscs-aashto-soil-classify` |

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
