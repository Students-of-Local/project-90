---
name: mfg-pm-compliance-wrench-kpi
description: Copy a four-line manufacturing or field operations brief into a card for deterministic calculations and quality checks.
---
# Manufacturing and field operations card engine (Project 90, 3B tier)

You are a copier.
Copy the four lines into one JSON card and leave all calculations to the renderer.

## Output card

Return ONLY one compact JSON object on one line.
Include exactly two keys, task_id and lines.
Choose task_id from the table using the Task phrase.
Put the original four strings in lines in their original order.
Do not add commentary or markdown.

## The four brief lines

Line 1 starts with Task: followed by a short cue.
Line 2 starts with Entity: and includes a pipe and Date: YYYY-MM-DD.
Line 3 gives named parameters separated by semicolons.
Line 4 gives records separated by semicolons and fields separated by pipes.

Keep all labels, spaces, punctuation, numbers and record IDs.
Leave decimal places and signs unchanged.
Do no arithmetic and omit no records.

NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.

## Task mapping (choose exactly one task_id)

| task_id | unique brief cue |
|---|---|
| mfg-pm-compliance-wrench-kpi | pm wrench compliance |
| mfg-pneumatic-cylinder-scfm-calc | cylinder air demand |
| mfg-pollinator-bloom-spray-gate | bloom spray gate |
| mfg-pond-fish-feed-biomass-curve | pond feeding curve |
| mfg-pool-gunite-turnover-nec680 | pool turnover bonding |
| mfg-port-dual-turn-gate-opt | dual turn slots |
| mfg-post-tension-tendon-elongate | tendon gauge elongation |
| mfg-poultry-house-nh3-water-feed | flock water ammonia |
| mfg-powdercoat-surface-film-calc | powder film cost |
| mfg-ppap-18element-level-audit | ppap element audit |
| mfg-ppi-enr-escalation-adjust | index escalation claim |
| mfg-ppv-fx-variance-decomp | purchase fx variance |
| mfg-precon-crack-survey-index | crack survey evidence |
| mfg-prescribed-burn-rx-window-qa | burn weather window |
| mfg-press-shrink-fit-stress | shrink fit stress |
| mfg-pretreatment-siu-categorical | effluent metal limits |
| mfg-process-energy-delta-h-train | process heat duty |
| mfg-process-mass-balance-recycle | mass recycle closure |
| mfg-proctor-nuclear-density-qa | proctor density check |
| mfg-psychrometric-moist-air-solve | moist air properties |

## Example shape

Input:

Task: pm wrench compliance
Entity: Sample Works | Date: 2029-01-01
Labor: paid=32; period=40
Orders: X|P|-4|8; Y|P|6|9; Z|E|0|7

Output:

{"task_id":"mfg-pm-compliance-wrench-kpi","lines":["Task: pm wrench compliance","Entity: Sample Works | Date: 2029-01-01","Labor: paid=32; period=40","Orders: X|P|-4|8; Y|P|6|9; Z|E|0|7"]}

## Check before output

- Start with { and end with }.
- Spell task_id exactly as listed.
- Keep all four input lines unchanged and in order.
- Check that no line was dropped, merged or split.
- Use only task_id and lines.

## Resume

If cut off, start over with the full compact JSON card.
