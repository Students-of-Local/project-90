---
name: s1305
description: Prepare an itemized carpentry cost estimate (materials, labor, markup, total) from a job description.
---

# Carpentry Cost Estimate (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys, in this order. No markdown fences, no prose:

{"client": "<client name>", "job": "<job name>", "materials_total": <number>, "labor_total": <number>, "subtotal": <number>, "markup_amount": <number>, "total": <number>}

## Steps

1. Copy the client name and job name exactly as written in the input, with the same capitalization and spelling.
2. For each material line, multiply quantity by unit cost. Add all line results to get materials_total.
3. labor_total = labor hours multiplied by labor rate.
4. subtotal = materials_total + labor_total.
5. markup_amount = subtotal multiplied by markup percent, divided by 100.
6. total = subtotal + markup_amount.
7. Round every number to 2 decimal places.
8. Remove thousands separators when reading numbers: `1,200` becomes `1200`. Keep every digit.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the client or job name (keep capitals and words such as `Co`, `Depot`).
- Do not write numbers as strings; numbers are JSON numbers without quotes.
- Do not apply markup to materials alone; markup applies to the subtotal (materials plus labor).
- Do not add keys that are not listed above.

## Examples

### Example 1
Input: Client Harbor Supply Co, job Deck Rebuild. Materials: Pressure treated 2x6, 40 at 12.5; Deck screws box, 3 at 27.0. Labor 36 hours at 55 per hour. Markup 15%.
Output:
{"client": "Harbor Supply Co", "job": "Deck Rebuild", "materials_total": 581.0, "labor_total": 1980.0, "subtotal": 2561.0, "markup_amount": 384.15, "total": 2945.15}

### Example 2
Input: Client Quillon Depot, job Shed Framing. Materials: Stud 2x4, 120 at 4.75. Labor 1,200 hours... (use stated hours) 10 hours at 60 per hour. Markup 20%.
Output:
{"client": "Quillon Depot", "job": "Shed Framing", "materials_total": 570.0, "labor_total": 600.0, "subtotal": 1170.0, "markup_amount": 234.0, "total": 1404.0}
