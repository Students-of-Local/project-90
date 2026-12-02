---
name: s1065
description: Detect and reconcile payroll discrepancies across time sheets, work charts and wage computations.
---

# Payroll Discrepancy Reconciliation (Project 90, <= 3B Tier)

## Output Format

Return one JSON object, no markdown fences, no prose:

{"employee": "<name copied exactly>", "period_start": "YYYY-MM-DD", "period_end": "YYYY-MM-DD", "discrepancies": [{"source": "time_sheet|work_chart|wage_computation", "kind": "hours_mismatch|rate_mismatch|missing_entry", "reported": <number>, "expected": <number>, "reconciled_amount": <number>}], "total_reconciled_amount": <number>}

## Steps

1. Copy the employee name character for character, keeping its capitalization.
2. Copy both dates exactly as written.
3. Compare time sheet hours with the work chart hours. If they differ, add a discrepancy with source time_sheet, kind hours_mismatch, reported = sheet hours, expected = chart hours.
4. Compare the wage computation hours with the time sheet hours. If they differ, add a discrepancy with source wage_computation, kind hours_mismatch.
5. Compare the wage computation rate with the contracted hourly rate. If they differ, add a discrepancy with kind rate_mismatch.
6. For each discrepancy, reconciled_amount = (expected - reported) * contracted rate for hours, and (expected - reported) * computed hours for rate.
7. total_reconciled_amount is the sum of all reconciled_amount values.
8. If there are no discrepancies, discrepancies is [] and total is 0.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of names.
- Do not drop thousands digits; 1,250 becomes 1250.
- Do not add a discrepancy when the two values are equal.

## Examples

### Example 1
Input: Employee Dana Whitfield, period 2026-03-01 to 2026-03-14, rate 22.5, sheet 80 hours, chart 78 hours, computed hours 80, computed rate 22.5.
Output: {"employee": "Dana Whitfield", "period_start": "2026-03-01", "period_end": "2026-03-14", "discrepancies": [{"source": "time_sheet", "kind": "hours_mismatch", "reported": 80, "expected": 78, "reconciled_amount": -45}], "total_reconciled_amount": -45}
