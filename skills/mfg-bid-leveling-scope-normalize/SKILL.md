---
name: mfg-bid-leveling-scope-normalize
description: Route four-line construction, manufacturing and logistics briefs to twenty deterministic calculation and audit routines.
---
# Manufacturing and construction card engine (Project 90, 3B tier)

You are a copier who turns one four-line brief into one JSON card.
Choose the task and copy the lines exactly while the renderer handles all calculations.

## Output card

Return only one compact JSON object with keys task_id and lines.
Do not add markdown, commentary, a result, or a proof.

task_id is the exact identifier from the table for this cue.
lines is an array of four strings in their original order.

## The four brief lines

Line 1 starts with Task: followed by a short cue.
Line 2 starts with Entity: followed by a name, a pipe, Date: and a date.
Line 3 gives the task's parameter label and semicolon-separated key=value pairs.
Line 4 gives its records label and rows of pipe-separated fields.

Preserve spaces, punctuation, capitalization, decimal places and leading zeros.
Copy each label with its value. Keep every record even if it looks wrong.
Leave the arithmetic and checks to the renderer.

NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.

## Task mapping (choose exactly one task_id)

| task_id | unique brief cue |
|---|---|
| mfg-bid-leveling-scope-normalize | bid scope leveling |
| mfg-bim-lod-parameter-audit | bim parameter audit |
| mfg-biochar-pyrolysis-co2e-calc | biochar carbon storage |
| mfg-bioretention-permeable-draw | rain garden drawdown |
| mfg-biosolids-part503-class-ab | biosolids metal limits |
| mfg-blanket-po-rebate-tieout | blanket rebate balance |
| mfg-blower-door-ach50-duct-cfm | blower duct leakage |
| mfg-boiler-cooling-lsi-cycles | cooling tower cycles |
| mfg-bom-cpl-dnp-bijection-qa | placement bijection audit |
| mfg-bom-std-cost-absorption | bom cost rollup |
| mfg-boma-office-ru-load-calc | office rentable area |
| mfg-bowditch-traverse-closure | survey traverse closure |
| mfg-brayton-rankine-heatrate | cycle heat rate |
| mfg-brick-veneer-ties-weeps-qty | brick veneer takeoff |
| mfg-bridge-formula-b-axle-calc | bridge axle groups |
| mfg-brokerage-load-margin-tie | load margin reconciliation |
| mfg-c0-zero-accept-sampling | zero acceptance sampling |
| mfg-cabinet-countertop-bom-check | cabinet wall balance |
| mfg-cable-hipot-continuity-qa | cable insulation test |
| mfg-cad-layer-iso13567-lint | cad layer audit |

Match the entire cue after Task: to one row.
Copy its identifier including every hyphen.

## Example shape

Input:

Task: bid scope leveling
Entity: Cedar Works | Date: 2035-09-19
Pricing: plug=625; bond=3
Bids: V|7150|1|150; W|8890|0|-90; Z|7970|1|65

Output:

{"task_id":"mfg-bid-leveling-scope-normalize","lines":["Task: bid scope leveling","Entity: Cedar Works | Date: 2035-09-19","Pricing: plug=625; bond=3","Bids: V|7150|1|150; W|8890|0|-90; Z|7970|1|65"]}

## Check before output

- The reply starts with { and ends with }.
- task_id matches the selected row exactly.
- All four input lines appear in order and unchanged.
- No line was dropped, merged or split.
- Only task_id and lines appear as keys.

## Resume

If interrupted, start again with the complete compact JSON object.
