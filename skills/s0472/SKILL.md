---
name: s0472
description: Write a short technical report and the chart data that displays statistics from measurement records.
---

# Technical Report and Chart Data (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys report_title, sample_count, mean, and chart.
chart has chart_type ("bar" or "line"), labels (array of strings), values (array of numbers).
No markdown fences, no extra prose.

## Steps

1. Copy the report title exactly, keeping its original capitalization.
2. Count the measurement rows: sample_count is the number of series entries.
3. Compute mean as the sum of values divided by sample_count.
4. Build chart labels and values in the same order as the source rows.
5. Set chart_type to "bar".

## Traps (Do Not Do These)

- Do not change the capitalization of labels or the title.
- Do not round the mean beyond what the arithmetic gives.
- Do not reorder the series.

## Examples

### Example 1
Input: Title "Relay Panel Calibration Summary"; rows Bench A 10.0, Bench B 12.0, Bench C 14.0.
Output:
{"report_title": "Relay Panel Calibration Summary", "sample_count": 3, "mean": 12.0, "chart": {"chart_type": "bar", "labels": ["Bench A", "Bench B", "Bench C"], "values": [10.0, 12.0, 14.0]}}
