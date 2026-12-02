---
name: s0170
description: Produce a structured summary report of operational and financial results against stated objectives, goals, or plans.
---

# Results Summary Report (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only, with keys in this order: period, items, overall.
No markdown fences. No prose before or after the JSON.

```
{"period": "...", "items": [{"name": "...", "category": "...", "target": 0, "actual": 0, "status": "..."}], "overall": "..."}
```

## Steps

1. Copy the reporting period label exactly as written in the record header.
2. For each objective, goal, or plan line, copy the name exactly, with its original capitalization.
3. Set category: operational, financial, or accomplishment. Use the cue words in the record.
4. Copy the target and actual as numbers. Remove thousands separators but keep every digit: 233,000 becomes 233000.
5. Set status by these exact rules:
   - met: the actual equals the target.
   - exceeded: the actual is above the target (this is strictly greater, not the everyday sense of "within").
   - missed: the actual is below the target.
6. Set overall: met if every item is met, exceeded if every item is exceeded, missed if every item is missed, otherwise mixed.
7. Output the JSON object. Do not add extra keys.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not change capitalization of names. A name that starts a sentence keeps its capital letter.
- Do not drop digits when removing commas: 1,250,000 is 1250000.
- Do not call an actual "met" when it is above or below the target.
- Do not add fields that are not in the output skeleton.

## Examples

### Example 1
Input record:
Period: Q1 2026
Harbor Supply Co cost reduction: target 50000, actual 47000 (missed)
Recovery drill completion: target 3, actual 3 (met)

Output:
{"period": "Q1 2026", "items": [{"name": "Harbor Supply Co cost reduction", "category": "financial", "target": 50000, "actual": 47000, "status": "missed"}, {"name": "Recovery drill completion", "category": "accomplishment", "target": 3, "actual": 3, "status": "met"}], "overall": "mixed"}

### Example 2
Input record:
Period: Q2 2026
Throughput on the Eastside line: target 233,000 units, actual 241500 units (exceeded)

Output:
{"period": "Q2 2026", "items": [{"name": "Throughput on the Eastside line", "category": "operational", "target": 233000, "actual": 241500, "status": "exceeded"}], "overall": "exceeded"}
