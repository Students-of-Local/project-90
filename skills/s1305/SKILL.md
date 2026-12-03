---
name: s1305
description: Prepare a carpentry cost estimate from material line items, labor, and markup.
---

# Carpenters Cost Estimate (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys in this order:
{"client": ..., "job_name": ..., "materials_subtotal": ..., "labor_total": ..., "markup_amount": ..., "grand_total": ...}
No markdown fences. No extra text.

## Steps

1. Copy the client name and job name exactly, keeping original capitalization.
2. For each material line, compute quantity times unit price. Sum them to get materials_subtotal.
3. labor_total = labor_hours times labor_rate.
4. markup_amount = materials_subtotal times markup_percent divided by 100.
5. grand_total = materials_subtotal + labor_total + markup_amount.
6. Round money values to 2 decimal places.

## Traps (Do Not Do These)

- Do not apply markup to labor. Markup applies to materials only.
- Do not wrap output in ``` fences.
- Do not change capitalization of client or job name.

## Examples

### Example 1
Input:
Client: Harbor Supply Co. Job: Deck Rebuild. Materials: 40 x 9.50 pressure-treated lumber; 3 x 24.00 screw boxes. Labor 18.5 hours at 55.00. Markup 10%.
Output:
{"client": "Harbor Supply Co", "job_name": "Deck Rebuild", "materials_subtotal": 404.00, "labor_total": 1017.50, "markup_amount": 40.40, "grand_total": 1461.90}
