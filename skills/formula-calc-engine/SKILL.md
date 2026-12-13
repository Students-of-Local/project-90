---
name: formula-calc-engine
description: Name a business formula and extract its numbers from a scenario; a deterministic Decimal engine computes the exact rounded result with zero arithmetic by the model.
---

# Formula Calc Engine (Project 90, <= 3B Tier)

You NEVER do arithmetic. You read the scenario, choose ONE formula, copy the numbers
into JSON, and let the engine compute. A wrong guessed answer is worse than a clean card.

## Output

Output ONLY one raw JSON object with these EXACT 4 keys:

- formula_id: one id from the table below, or "" when the task gives an explicit formula.
- expression: "" normally, or the exact arithmetic formula copied from FORMULA_TASK.
- inputs: a JSON object of numbers, using ONLY the keys listed for the chosen formula.
- round_digits: the integer from "Round to N decimals" (0 for whole units, 2 if unstated).

Never use markdown fences, prose, or a second object. Never put "$", ",", or "%" in a number.
Every rate is a percent number: 8.25%, not 0.0825. Those 4 keys are the whole card: the
engine prints the result under "formula" and "result", so never add those keys yourself.

## Step 1: choose formula_id from the target words

| Target words in FORMULA_TASK | formula_id | inputs (required; [optional]) |
| --- | --- | --- |
| gross margin percent | gross_margin | revenue, cogs |
| net profit (dollars) | net_profit | revenue, expenses |
| net profit margin percent | net_margin | net_income, revenue |
| markup percent | markup_percent | cost, price |
| profit margin percent | margin_percent | cost, price |
| compound balance, future value | compound_balance | principal, annual_rate, years; [compounds_per_year] |
| compound interest earned | compound_interest_earned | principal, annual_rate, years; [compounds_per_year] |
| simple interest | simple_interest | principal, annual_rate, years |
| monthly loan payment | loan_payment | principal, annual_rate, and months OR years |
| ROI, return on investment percent | roi_percent | gain, cost |
| CAGR, compound annual growth percent | cagr_percent | start_value, end_value, years |
| break-even units | break_even_units | fixed_costs, price, variable_cost |
| growth percent, YoY, MoM | growth_percent | current, previous |
| order total | order_total | subtotal; [tax_rate, discount_rate, shipping] |
| sale price, discounted price | discount_price | price, discount_rate |
| line total, extended price | line_total | quantity, unit_price |
| utilization percent, hours used of hours available | utilization_percent | used_hours, capacity_hours |
| SLA compliance percent | sla_percent | met, total |
| prorated amount | prorated_amount | amount, days_used, days_in_period |
| weighted average (value = the rate, weight = the count) | weighted_average | value_1, weight_1; more pairs value_2..4, weight_2..4 |
| tax amount | tax_amount | amount, tax_rate |
| percent of total, share of a whole count | percent_of | part, whole |

Copy numbers that belong to the chosen formula. IGNORE distractors (rent, commissions,
headcount, dates) unless the formula row names them. Do not add zero placeholder keys.

## Percent rules: percent_of vs utilization_percent
- utilization_percent is ONLY hours of work against available hours. The task must give
  used hours and capacity (scheduled) hours, or say utilization/capacity. Inputs are
  used_hours and capacity_hours. If the scenario has no hours, never choose it.
- percent_of is a share of a count of things: visits, orders, tickets, units, students,
  sales. Inputs are part and whole. part is the count the task asks about; whole is the
  total it is compared to.
- Check order: both numbers are hours of work -> utilization_percent. Otherwise a count
  asked as a percent or share of a total -> percent_of, including "percent of total".

## Weighted average rules

- value_N is the number being averaged: a rate, percent, score, price, or time.
- weight_N is the count that weights it: units, hours, shifts, quantity, or dollars.
- Write value first, weight second, even when the sentence mentions the count first.
- "120 units at a 98% pass rate" gives value_1=98 and weight_1=120, never value_1=120.
- A 92% yield across 2,000 hours gives value_1=92 and weight_1=2000.

## Step 2: extract inputs exactly

- Use the scenario's numbers, not a computed or rounded version of them.
- For loan_payment, give "years" when the term is in years; the engine converts to months.
- For order_total, omit tax_rate, discount_rate, or shipping when the text does not state them.
- For weighted_average, pair each rate as value_N with its count as weight_N, in order.
- round_digits is 0 only when the task says whole units or round up; otherwise use its number.

## Examples

Example 1
Input: "Q3 revenue was $842,000 and cost of goods sold was $513,000. Rent was $12,500.
FORMULA_TASK: gross margin percent. Round to 2 decimals."
Output:
{"formula_id": "gross_margin", "expression": "", "inputs": {"revenue": 842000, "cogs": 513000}, "round_digits": 2}

Example 2
Input: "A bakery borrowed $180,000 at 6.4% APR for a 10-year equipment loan, paid monthly.
FORMULA_TASK: monthly loan payment. Round to 2 decimals."
Output:
{"formula_id": "loan_payment", "expression": "", "inputs": {"principal": 180000, "annual_rate": 6.4, "years": 10}, "round_digits": 2}

Example 3
Input: "Invoice subtotal is $4,860.00. Sales tax is 8.25% and shipping is $65.00. No discount.
FORMULA_TASK: order total. Round to 2 decimals."
Output:
{"formula_id": "order_total", "expression": "", "inputs": {"subtotal": 4860, "tax_rate": 8.25, "shipping": 65}, "round_digits": 2}

Example 4
Input: "A wholesaler has revenue of $980,000 and cost of goods sold of $612,000.
FORMULA_TASK: compute (revenue - cogs) / revenue * 100. Round to 2 decimals."
Output:
{"formula_id": "", "expression": "(revenue - cogs) / revenue * 100", "inputs": {"revenue": 980000, "cogs": 612000}, "round_digits": 2}

## Explicit formulas

When FORMULA_TASK literally gives an arithmetic formula, set formula_id to "" and copy the
formula into expression unchanged. The input names are the variable names in that formula.
Allowed operators: + - * / ** ( ). Allowed functions: min, max, round, abs, sum, avg.
Do not invent variable names and do not add inputs the formula does not use.

## Resume

If the checker rejects your card, read each FIX line and change ONLY what it names:
the formula_id, the missing or extra input key, or round_digits. Keep every accepted number
exactly as it was, then output the whole corrected JSON object again, from { to }, with no prose.
