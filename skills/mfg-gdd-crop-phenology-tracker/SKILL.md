---
name: mfg-gdd-crop-phenology-tracker
description: Copy four lines into one JSON card for deterministic agricultural, fabrication, construction and environmental calculations.
---
# Crop and field engineering card engine (Project 90, 3B tier)

You are a copier. Match the cue and copy the four lines so the renderer can do the calculations.

## Output card

Output ONLY one compact JSON object on one line.
Use exactly two keys, task_id and lines.
Do not add an explanation or markdown.

task_id is the exact identifier from the matching table row.
lines is an array of four strings, one per input line.

## The four brief lines

Line 1 starts with Task: and gives the cue.
Line 2 starts with Entity: and includes a pipe and Date: followed by YYYY-MM-DD.
Line 3 gives a label and parameter assignments separated by semicolons.
Line 4 gives a label and records separated by semicolons with pipes between fields.

Keep every space, label, colon, equals sign, pipe and semicolon.
Keep leading zeros and decimal points. Do no arithmetic.
Match the entire cue even when two identifiers start alike.

NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.

## Task mapping (choose exactly one task_id)

| task_id | unique brief cue |
|---|---|
| mfg-gdd-crop-phenology-tracker | crop heat stages |
| mfg-gdt-datum-dof-frame-lint | datum frame lint |
| mfg-gdt-mmc-bonus-tolerance | bonus tolerance |
| mfg-gen-conditions-burn-tieout | conditions burn |
| mfg-geothermal-bore-glycol-calc | bore glycol mix |
| mfg-gerber-rs274x-layer-audit | gerber layer audit |
| mfg-glazing-condensation-crf-risk | glass condensation |
| mfg-grain-bin-cone-volume-shrink | grain bin shrink |
| mfg-grain-elevator-dockage-settle | elevator dockage |
| mfg-grassed-waterway-tractive-qa | waterway stress |
| mfg-greenhouse-dli-ppfd-hours | daily light integral |
| mfg-greenhouse-vpd-kpa-bounds | leaf vapor deficit |
| mfg-gs1-128-zpl-label-lint | barcode expiry lint |
| mfg-gs1-gtin-sscc-checkdigit | gs1 check digits |
| mfg-guardrail-handrail-ibc-ada | rail clearance |
| mfg-gusset-whitmore-block-shear | gusset block shear |
| mfg-gw-potentiometric-gradient | well gradient |
| mfg-gw-pump-treat-mass-removal | carbon mass removal |
| mfg-h2s-perimeter-windrose-audit | wind sector audit |
| mfg-hardy-cross-pipe-network | pipe network balance |

## Example shape

Input:

Task: crop heat stages
Entity: Clover Farm | Date: 2031-05-12
Crop: base=48; cap=84; start=118
Weather: J1|72|43; J2|88|54; J3|81|55

Output:

{"task_id":"mfg-gdd-crop-phenology-tracker","lines":["Task: crop heat stages","Entity: Clover Farm | Date: 2031-05-12","Crop: base=48; cap=84; start=118","Weather: J1|72|43; J2|88|54; J3|81|55"]}

## Check before output

- The object starts with { and ends with }.
- task_id matches one exact table identifier.
- All four input lines appear in order unchanged.
- No line was dropped, merged or split.
- Only task_id and lines are present.

## Resume

If interrupted, start again and return the entire compact object.
