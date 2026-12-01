---
name: s0472
description: Turn stated electrical test counts into a chart-ready summary and report title.
---

# Electrical Test Chart Summary (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object, no fences, no prose:

{"report_title": "<title>", "total": <integer>, "chart": [{"category": "ok|fault|pending", "count": <integer>, "percent": <number>}]}

## Steps

1. Copy the report title exactly as stated.
2. Count each category's units from the input.
3. total = sum of all counts.
4. percent = count * 100 / total, rounded to 2 decimals.
5. List chart entries in the order ok, fault, pending. Omit a category only if its count is 0.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not use any category name outside ok, fault, pending.
- Do not invent counts.

## Examples

### Example 1
Input: Report "Relay Bench". 4 passed within tolerance, 1 failed, 1 awaiting test.
Output: {"report_title": "Relay Bench", "total": 6, "chart": [{"category": "ok", "count": 4, "percent": 66.67}, {"category": "fault", "count": 1, "percent": 16.67}, {"category": "pending", "count": 1, "percent": 16.67}]}
