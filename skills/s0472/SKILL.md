---
name: s0472
description: Produce a technical report summary and chart specification from a drafting data packet.
---

# Technical Report and Chart Data (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no fences, no prose:
{"report_title": ..., "sample_count": ..., "mean_value": ..., "max_value": ..., "min_value": ..., "unit": ..., "chart_type": ..., "chart_series_label": ...}

## Steps

1. Copy report_title and the series name exactly, original capitalization.
2. Read the unit word and map it to one of V, A, ohm, W.
3. Read every numeric reading. Remove thousands separators, keeping every digit.
4. sample_count is the number of readings. mean_value is their arithmetic mean. max_value and min_value are the largest and smallest readings.
5. chart_type is the chart named in the packet (bar, line, or pie).
6. chart_series_label is the series name copied exactly.

## Traps (Do Not Do These)

- Do not change capitalization of names.
- Do not drop digits when removing commas: 1,250 becomes 1250.
- Do not output a unit outside V, A, ohm, W.

## Examples

### Example 1
Input: Title: Relay Coil Resistance Study. Series: Coil Set B. Unit: ohm. Readings: 12.5, 13.0, 12.8, 14.1. Chart: bar chart.
Output:
{"report_title": "Relay Coil Resistance Study", "sample_count": 4, "mean_value": 13.1, "max_value": 14.1, "min_value": 12.5, "unit": "ohm", "chart_type": "bar", "chart_series_label": "Coil Set B"}
