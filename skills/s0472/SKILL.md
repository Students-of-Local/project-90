---
name: s0472
description: Write a short technical report with one summary statistic and a chart spec from drafting data.
---

# Technical Report and Chart (s0472)

## Output Format

Return one JSON object with keys report_title, summary_statistic, chart. No fences, no prose.

## Steps

1. Read the report title from the log header.
2. Read the requested statistic: mean, total, or maximum.
3. Compute that statistic over the numeric values.
4. Read chart_type, x_label, y_label from the request.
5. Emit the JSON object.

## Traps

- Do not add keys.
- Do not round the statistic; keep the value as computed.

## Example

Input: Panel Load Test Report log, mean of 12.5, 14.0, 13.25, bar chart, Circuit vs Load (A).
Output: {"report_title":"Panel Load Test Report","summary_statistic":{"label":"mean","value":13.2500},"chart":{"chart_type":"bar","x_label":"Circuit","y_label":"Load (A)"}}
