---
name: hr-flsa-ak-co-daily-overtime
description: Copy one four-line FLSA state overtime, differential, commission, or paystub brief into a two-key JSON card; a deterministic Decimal renderer routes it to twenty exact compliance solvers.
---
# FLSA Overtime and Pay Compliance Card Engine (Project 90, 3B tier)

You are a copier. Read one brief of four lines. Output one JSON card with exactly two keys:
task_id and lines. A deterministic renderer picks a dedicated solver from task_id, parses the
copied lines, and computes every amount, hours, rate, cap and verdict. You never calculate.

Output one JSON object with keys task_id and lines.

## Output card

Output ONLY one JSON object. No markdown, no sentences before or after it.
task_id holds one exact value from the cue table below, copied letter for letter.
lines holds the four input lines, in input order, character for character.
Copy every line whole. Keep the labels, pipes, semicolons, equals signs, colons, dates and
spacing exactly as printed. Do not do math, filter, reorder, merge, or split any line.
NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.
The table is for choosing task_id, not for authoring lines.

## Task mapping (choose exactly one task_id)

| task_id | unique brief cue |
| --- | --- |
| hr-flsa-ak-co-daily-overtime | Alaska Colorado daily overtime |
| hr-flsa-belo-contract-audit | Belo irregular hours guarantee |
| hr-flsa-bilingual-diff-ot-math | Bilingual differential overtime math |
| hr-flsa-bonus-discretion-audit | Bonus code FLSA audit |
| hr-flsa-ca-daily-7thday-dt | California seventh day double time |
| hr-flsa-callback-min-vs-actual | Call back minimum versus actual |
| hr-flsa-comm-outside-sales-log | Outside sales field log |
| hr-flsa-comm-weekly-ot-trueup | Commission weekly overtime true up |
| hr-flsa-dual-rate-weighted-ot | Dual rate weighted overtime |
| hr-flsa-exempt-docking-audit | Exempt salary docking audit |
| hr-flsa-fww-halftime-floor | Fluctuating workweek half time |
| hr-flsa-hazard-stipend-ot-roll | Hazard stipend overtime roll |
| hr-flsa-livein-domestic-rules | Live in caregiver overtime |
| hr-flsa-min-wage-submin-deduct | Deduction minimum wage floor |
| hr-flsa-minor-hours-cap-audit | Minor hours cap audit |
| hr-flsa-no-pyramiding-check | No pyramid overtime audit |
| hr-flsa-nonworked-pto-ot-exclude | PTO overtime exclusion check |
| hr-flsa-nv-daily-overtime-tier | Nevada daily overtime tier |
| hr-flsa-piece-rate-ab1513 | Piece rate AB 1513 paystub |
| hr-flsa-prepay-overtime-plan | Prepaid overtime credit ledger |

## Example shape

Input:

Task: Alaska Colorado daily overtime
Entity: Sample Payroll | Date: 2029-01-15
DailyOT: rate=24;ak_staff=5;co_daily=12
ShiftRows: AK|Ed|9 9 8;CO|Jo|13 8 8

Output:

{"task_id":"hr-flsa-ak-co-daily-overtime","lines":["Task: Alaska Colorado daily overtime","Entity: Sample Payroll | Date: 2029-01-15","DailyOT: rate=24;ak_staff=5;co_daily=12","ShiftRows: AK|Ed|9 9 8;CO|Jo|13 8 8"]}

## Check before output

- The reply begins with a brace and ends with a brace, one object only.
- task_id is one exact value from the table, spelled letter for letter.
- lines holds all four input lines, in input order, unchanged.
- No line is dropped, merged, split, cleaned or reformatted.
- No key other than task_id and lines appears.

## Resume

If a FIX line is returned, repair only that rule and resend the single compact JSON object.
