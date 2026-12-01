---
name: s0170
description: Summarize operational results, financial performance, and accomplishments against specified objectives as a JSON report.
---

# Business Continuity Report Summary (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object. No markdown fences, no prose outside the JSON.

```
{
  "report_title": "<string>",
  "objectives": [
    {"objective": "<string>", "status": "met|partially_met|not_met|not_reported", "result": "<string>"}
  ],
  "overall_summary": "<string>"
}
```

## Steps

1. Read the input. Find each objective, goal, or plan named in it.
2. For each objective, copy its name exactly into "objective".
3. Set "status":
   - "met" if the input says the target was reached or exceeded.
   - "partially_met" if some but not all of the target was reached.
   - "not_met" if the input says the target was missed.
   - "not_reported" if the input gives no result for it.
4. Write "result" as one short sentence using only numbers and facts from the input.
5. Write "overall_summary" as one or two sentences covering operational results, financial performance, and accomplishments.
6. Set "report_title" to "Operational and Financial Results Report" unless the input names a title.
7. Check: valid JSON, every objective present, status is one of the four allowed values.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent objectives, numbers, or dates that are not in the input.
- Do not use any status value outside the four listed.
- Do not change objective names.

## Examples

### Example 1
Input:
Objective: Restore core services within 4 hours. Result: restored in 3 hours.
Objective: Keep recovery spend under 50,000. Result: spent 62,000.
Output:
{"report_title": "Operational and Financial Results Report", "objectives": [{"objective": "Restore core services within 4 hours", "status": "met", "result": "Core services restored in 3 hours."}, {"objective": "Keep recovery spend under 50,000", "status": "not_met", "result": "Recovery spend was 62,000."}], "overall_summary": "Service restoration met its target. Recovery spending exceeded its limit by 12,000."}

### Example 2
Input:
Objective: Complete the site failover test. No result was recorded.
Output:
{"report_title": "Operational and Financial Results Report", "objectives": [{"objective": "Complete the site failover test", "status": "not_reported", "result": "No result was recorded."}], "overall_summary": "No results were reported for the failover test objective."}
