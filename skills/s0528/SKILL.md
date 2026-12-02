---
name: s0528
description: Summarize a research results packet into a fact-sheet object with a count table and a short written summary.
---

# Research Results Summary (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose outside the JSON.

{"title": "<study title>", "table": [{"category": "responded", "count": N, "percent": P}, ...], "summary": "Response rate was computed from the packet counts."}

## Steps

1. Copy the study title exactly from the packet.
2. For each outcome category (responded, declined, unreachable) take its count from the packet.
3. Total = sum of all category counts.
4. percent = count / total * 100, rounded to 1 decimal place.
5. Put one table row per category, in the order responded, declined, unreachable.
6. Set summary to the fixed sentence shown above.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent categories or counts not in the packet.
- Do not write percent as a fraction; use 0-100.

## Examples

### Example 1
Input: Study "Pilot Housing Panel". responded 40, declined 10, unreachable 0.
Output:
{"title": "Pilot Housing Panel", "table": [{"category": "responded", "count": 40, "percent": 80.0}, {"category": "declined", "count": 10, "percent": 20.0}, {"category": "unreachable", "count": 0, "percent": 0.0}], "summary": "Response rate was computed from the packet counts."}
