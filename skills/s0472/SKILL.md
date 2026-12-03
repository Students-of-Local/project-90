---
name: s0472
description: Write a short technical report and a chart specification that display the statistics of a drafting data extract.
---

# Technical Report and Statistics Chart (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object with exactly two keys, `report_summary` and `chart`. No markdown fences, no prose.

```
{"report_summary": "<department name>", "chart": {"kind": "<bar|line|histogram>", "title": "<measure name>", "x_label": "Sample", "y_label": "<unit>", "series": [{"label": "mean", "value": <number>}, {"label": "min", "value": <number>}, {"label": "max", "value": <number>}]}}
```

## Steps

1. Find the department name in the header. Copy it character for character, keeping the original capitalization (for example `Harbor Drafting Group`).
2. Find the measure name and copy it character for character. It becomes `chart.title`.
3. Find the unit symbol or word exactly. It becomes `chart.y_label`.
4. Find the chart type in the note: `bar chart` or `bars` means `bar`; `line chart` or `trend line` means `line`; `histogram` or `distribution plot` means `histogram`. Use that value for `chart.kind`.
5. Read the mean, min and max numbers from the summary line. Remove thousands separators but keep every digit (`1,250` becomes `1250`). Each comma stands for three digits.
6. Build `series` with exactly three entries in this order: mean, min, max. Each `value` is a JSON number, never a string.
7. Set `x_label` to the text `Sample`.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not put the number as a string: `12.5`, not `"12.5"`.
- Do not change the capitalization of the department or measure name.
- Do not add keys beyond the ones shown.
- Do not drop a digit when removing a thousands separator.

## Examples

### Example 1
Input:
Drafting group: Harbor Drafting Group. Measure: Coil Resistance (ohm). 4 samples; mean 12.5, min 11.0, max 14.0. Note: please show as a bar chart.
Output:
{"report_summary": "Harbor Drafting Group", "chart": {"kind": "bar", "title": "Coil Resistance", "x_label": "Sample", "y_label": "ohm", "series": [{"label": "mean", "value": 12.5}, {"label": "min", "value": 11.0}, {"label": "max", "value": 14.0}]}}

### Example 2
Input:
Drafting group: Quillon Drafting Office. Measure: Bus Voltage (mV). 120 samples; mean 1250, min 1100, max 1,400. Note: trend line requested.
Output:
{"report_summary": "Quillon Drafting Office", "chart": {"kind": "line", "title": "Bus Voltage", "x_label": "Sample", "y_label": "mV", "series": [{"label": "mean", "value": 1250}, {"label": "min", "value": 1100}, {"label": "max", "value": 1400}]}}
