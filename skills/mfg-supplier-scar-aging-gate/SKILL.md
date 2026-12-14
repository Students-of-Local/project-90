---
name: mfg-supplier-scar-aging-gate
description: Copy a four-line manufacturing or field operations brief into a two-key JSON card for one of twenty deterministic calculators.
---
# Manufacturing and field operations card engine (Project 90, 3B tier)

You are a copier. Choose one task_id and copy the four brief lines exactly.
The renderer calculates every quantity, date, score and decision.

## Output card


Output ONLY one JSON object. No markdown, no sentences before or after it.

task_id holds one exact value from the cue table below, copied letter for letter.
lines holds the four input lines, in input order, character for character.

## The four brief lines

Line 1 starts with Task: and then a short cue phrase.
Line 2 starts with Entity: then the name, a pipe, Date: and a YYYY-MM-DD date.
Line 3 is a params line whose label is unique to the task, then key equals value pairs split by semicolons.
Line 4 is a records line whose label is unique to the task, then rows split by semicolons, with fields split by pipes.

Copy every line whole. Keep the labels, pipes, semicolons, equals signs, colons, dates and
spacing exactly as printed. Do not do math. Do not filter. Do not reorder. Do not merge two
lines. Do not split one line.

NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.
The table is for choosing task_id, not for authoring lines.

## Task mapping (choose exactly one task_id)

| task_id | unique brief cue |
|---|---|
| mfg-supplier-scar-aging-gate | supplier response aging |
| mfg-surface-roughness-ra-rz | surface finish parity |
| mfg-swine-phase-lysine-vent-cfm | swine phase ventilation |
| mfg-swppp-rain-event-log-audit | storm inspection audit |
| mfg-takt-line-balance-yamazumi | takt station balance |
| mfg-tapered-polyiso-cricket-qty | roof cricket panels |
| mfg-telematics-driver-safety | driver safety score |
| mfg-terrazzo-divider-epoxy-qty | terrazzo material takeoff |
| mfg-terzaghi-meyerhof-bearing | footing bearing capacity |
| mfg-thermal-bridge-psi-effective | thermal bridge losses |
| mfg-thermal-shipper-packout | shipper pack duration |
| mfg-thermoform-draw-ratio-calc | thermoform corner thickness |
| mfg-thermography-neta-mts-qa | infrared panel priority |
| mfg-tile-nitrate-leach-load-bal | nitrate drainage loss |
| mfg-tile-thinset-grout-schluter | tile setting quantities |
| mfg-tiltup-panel-rigging-brace | panel lift checks |
| mfg-timber-cruise-prism-bf-calc | timber cruise volumes |
| mfg-timber-shearwall-holdown | shear wall anchors |
| mfg-tin-grade-ada-cross-slope | sidewalk slope audit |
| mfg-tire-crumb-steel-recovery | tire recovery balance |

## Example shape

Input:

Task: supplier response aging
Entity: Beacon Metals | Date: 2032-11-12
Response: contain=12; cause=28; verify=44
Scars: X|critical|19|7|0|0; Y|normal|33|6|23|0; Z|critical|41|5|22|39

Output:

{"task_id":"mfg-supplier-scar-aging-gate","lines":["Task: supplier response aging","Entity: Beacon Metals | Date: 2032-11-12","Response: contain=12; cause=28; verify=44","Scars: X|critical|19|7|0|0; Y|normal|33|6|23|0; Z|critical|41|5|22|39"]}

## Check before output

- The reply starts with { and ends with }, one object only.
- task_id is one exact value, spelled letter for letter.
- lines holds all four input lines, in input order, unchanged.
- No line is dropped, merged, split, cleaned or reformatted.
- No key other than task_id and lines appears.

## Resume

If output was cut off, reply with the single compact JSON object again from the start.
