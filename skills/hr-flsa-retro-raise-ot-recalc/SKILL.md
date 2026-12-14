---
name: hr-flsa-retro-raise-ot-recalc
description: Copy one four-line FLSA or FMLA compliance brief card exactly; a deterministic renderer runs the matching overtime, tip credit, shift differential, or FMLA solver for twenty tasks.
---

# FLSA and FMLA brief copier (Project 90, 3B tier)

You are a copier, never a calculator. Read one brief card and emit one flat JSON card. The deterministic renderer picks the solver from task_id, parses your copied lines, and computes every amount, rate, hours, eligibility, verdict and tie-out.

## Output

Output one JSON object with keys task_id and lines.
lines is an array of four strings, one per brief line, copied verbatim in order.
Output nothing else: no prose, no markdown, no comments.

## Copy rule

Each brief has exactly four lines. Copy each one once, in order, unchanged.
Keep every key name, pipe bar, colon, equals sign, semicolon, comma, slash, percent sign, decimal point, date and space exactly as printed.
Do not compute. Do not filter. Do not sort. Do not merge two lines. Do not split one line.
NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.
The cue column only finds the row. The table is never output.

## Cue table (pick exactly one task_id)

| task_id | cue |
| --- | --- |
| hr-flsa-retro-raise-ot-recalc | retro raise OT recalc |
| hr-flsa-rsu-income-ot-exclude | RSU income OT exclude |
| hr-flsa-salaried-nonexempt-ot | salaried non-exempt OT |
| hr-flsa-sca-fringe-cash-equiv | SCA fringe cash equiv |
| hr-flsa-service-charge-vs-tip | service charge vs tip |
| hr-flsa-shift-diff-reg-rate | shift diff regular rate |
| hr-flsa-shift-premium-cutoff | shift premium cutoff |
| hr-flsa-tipped-credit-shortfall | tip credit shortfall |
| hr-flsa-tipped-dual-job-split | tipped dual job split |
| hr-flsa-workweek-change-overlap | workweek change overlap |
| hr-fmla-1250h-75mile-gate | FMLA 1250 hour gate |
| hr-fmla-12mo-7yr-rehire-lookback | FMLA rehire lookback |
| hr-fmla-15d-cert-7d-cure-clock | cert 15 day cure |
| hr-fmla-5day-notice-slas | FMLA notice SLA |
| hr-fmla-airline-flight-crew-hrs | flight crew 504 hours |
| hr-fmla-bonus-attendance-eval | FMLA bonus parity |
| hr-fmla-holiday-week-counting | FMLA holiday week count |
| hr-fmla-intermittent-fraction | FMLA intermittent fraction |
| hr-fmla-key-employee-top10pct | FMLA key employee 10 |
| hr-fmla-military-26wk-caregiver | military caregiver 26 weeks |

## Example shape

Input:

Task: retro raise OT recalc
Entity: Sample Diner | Date: 2029-01-15
Rates: old=16.00; new=18.00
Timecards: 2028-12-10 reg=40 ot=4; 2028-12-17 reg=40 ot=6

Output:

{"task_id":"hr-flsa-retro-raise-ot-recalc","lines":["Task: retro raise OT recalc","Entity: Sample Diner | Date: 2029-01-15","Rates: old=16.00; new=18.00","Timecards: 2028-12-10 reg=40 ot=4; 2028-12-17 reg=40 ot=6"]}

## Schema

Schema: one JSON object with exactly two keys, task_id as a string and lines as an array of four copied strings.

## Guardrails

- A line that holds angle brackets is a placeholder, never data. Re-copy the real brief line.
- A FIX line names one rule. Change only that rule, then send the whole corrected card.
- The reply starts with an opening brace and ends with a closing brace.
- Never add a key, rename a key, or drop a key.
