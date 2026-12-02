---
name: s1065
description: Extract payroll facts from a packet; render.py computes the discrepancies and reconciled amounts.
---

# Payroll Discrepancy Reconciliation

You only copy facts. You do NOT compare or calculate anything: scripts/render.py does that and prints the final answer.

## Output Format

Return one JSON object, no markdown fences, no prose, exactly these keys:

{"employee": "<name>", "period_start": "YYYY-MM-DD", "period_end": "YYYY-MM-DD", "hourly_rate": <number>, "sheet_hours": <number>, "chart_hours": <number>, "computed_hours": <number>, "computed_rate": <number>}

## Steps

1. employee: copy the person's name character for character, keeping capitalization (for example `Greta Lindqvist`). Use the staffer's name, not the company name (in "Harbor Supply Co staffer Ibrahim Haddad" the employee is `Ibrahim Haddad`). Do not include words like "Employee:" or "Row:".
2. period_start and period_end: the two dates of the pay period, as YYYY-MM-DD, first (earlier) date then second date.
3. hourly_rate: the CONTRACT / contracted rate per hour ("contract $49/hr", "Rate per hour: $29", "Contracted hourly rate 32.00 dollars").
4. sheet_hours: the time sheet hours (written TS, "Time sheet shows ...").
5. chart_hours: the work chart hours (written WC, "Work chart ...").
6. computed_hours: the hours used in the wage computation ("computed 70 h at $49" gives 70; "Wage computation used 89 hours at rate 28.00" gives 89).
7. computed_rate: the rate used in the wage computation (the number after "at" / "rate" in the computation part; it can differ from the contract rate).
8. Numbers are plain JSON numbers with no $ sign, no units and no commas: `1,250` becomes `1250` (keep every digit; each comma stands for three more digits). Keep decimals such as 22.5.
9. Do not output discrepancies or totals. Do not add other keys. Always output all 8 keys, even when two values are equal.

## What render.py does (you do not do this)

It compares sheet vs chart hours, computation hours vs sheet hours, and computation rate vs contract rate, and lists each difference with its reconciled amount and the total.

## Worked example

Input: Row: Greta Lindqvist | 2026-03-01 - 2026-03-14 | contract $15/hr
TS 87 h; WC 84 h; computed 82 h at $15

Output: {"employee": "Greta Lindqvist", "period_start": "2026-03-01", "period_end": "2026-03-14", "hourly_rate": 15, "sheet_hours": 87, "chart_hours": 84, "computed_hours": 82, "computed_rate": 15}

Input: Payroll packet for Harbor Supply Co staffer Ibrahim Haddad, period 2026-03-11 to 2026-03-24. Contracted hourly rate 32.00 dollars. Time sheet shows 80 hours. Work chart shows 80 hours. Wage computation used 80 hours at rate 27.00.

Output: {"employee": "Ibrahim Haddad", "period_start": "2026-03-11", "period_end": "2026-03-24", "hourly_rate": 32, "sheet_hours": 80, "chart_hours": 80, "computed_hours": 80, "computed_rate": 27}

## Traps

- No ``` fences.
- Do not change capitalization of names.
- hourly_rate is the contract rate, computed_rate is the wage computation rate; do not mix them up.
- sheet_hours (TS) and chart_hours (WC) are different numbers; do not swap them.
- If render.py reports a FIX line, correct that field and answer again.
