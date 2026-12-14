---
name: editorial-chart-spec
description: Turn an editorial data brief into one bounded JSON chart card that a deterministic renderer turns into a publication-grade editorial chart (line, bar, grouped bar, stacked bar, area, scatter, histogram, waterfall, heatmap).
---

# Editorial Chart Card (Project 90, <= 3B Tier)

The brief contains every label and every number. You copy them into ONE JSON card.
A deterministic script renders the finished chart from your card: title, axes, ticks,
gridlines, marks, series labels and source footnote are all out of your hands.

Your only job is a faithful copy. Never invent, round, translate, reorder, or summarize.

## Output Format

Output ONLY one raw JSON object. No markdown fences, no backticks, no prose, no notes.
Use exactly these 9 keys and no others:

- chart_type: the CHART line value, verbatim. One of: line, bar, grouped_bar, stacked_bar, scatter, area, histogram, waterfall, heatmap
- title: the HEADLINE line, copied exactly
- subtitle: the SUBTITLE line, copied exactly
- x_label: the X AXIS line, copied exactly
- y_label: the Y AXIS line, copied exactly
- source_note: the SOURCE line, copied exactly
- accent_color: the ACCENT hex code, copied exactly
- categories: the CATEGORIES labels as a JSON array of strings, same order
- data_lines: a JSON array of strings. One string per DATA row, copied whole.

A data_lines entry is the entire row, including its name and colon, inside one JSON
string. The renderer splits the name from the numbers for you.

Card skeleton with every key present:

{"chart_type": "...", "title": "...", "subtitle": "...", "x_label": "...", "y_label": "...", "source_note": "...", "accent_color": "#1F6F5C", "categories": ["A", "B"], "data_lines": ["Name: 1, 2"]}

## Copy Rules

1. Read the lines CHART, HEADLINE, SUBTITLE, X AXIS, Y AXIS, SOURCE, ACCENT, CATEGORIES, DATA.
2. Copy chart_type, title, subtitle, x_label, y_label, source_note and accent_color character for character. Do not shorten, reword, translate, or title-case them.
3. CATEGORIES: split on commas. Keep the labels exactly as written, in order, trimmed of spaces. This is the only array you split.
4. DATA: every line below DATA: is one entry in data_lines. Copy the whole line into one string, for example "Churn rate: 4.8, 3.1, 2.4, 1.2". Keep the name, the colon, the commas, and every number in the same order.
5. If DATA has three rows, data_lines has three strings. Never drop a row, never merge two rows, never add a row.
6. Every row must carry exactly one number per category. Copy every number. Never average, round, reorder, or replace a number with 0.
7. Numbers stay inside the string exactly as written: "1,200" keeps its comma, "12.4" keeps its decimal, "-6.5" keeps its minus sign. Do not add currency signs or percent signs.
8. Keep all 9 keys even when a group is small. categories holds 2 to 10 labels. data_lines holds 1 to 4 strings.
9. Never add a key such as unit, notes, colors, y_min, y_max, legend, series, or values. Never build nested objects. The renderer derives all of that.
10. The renderer draws the accents, gridlines, direct series labels and footnote. Never output SVG, HTML, or code.

## Chart Types (the brief names one; copy it)

- line: trend over time
- bar: one value per category
- grouped_bar: two to four series side by side per category
- stacked_bar: parts that add up to a total per category
- area: a trend with a filled body
- scatter: one point per category, numeric x labels
- histogram: counts per numeric bin
- waterfall: first value is the opening total, middle values are deltas, last value is the closing total
- heatmap: one row per series, one cell per category

## Palette

The ACCENT line always gives one of these hex codes. Copy it exactly.
#1F6F5C teal, #A3471F rust, #2F4B7C indigo, #3F6B3A forest,
#6B3F73 plum, #8A6D1F ochre, #2B6E8C ocean, #7A3E4A wine

## Example 1 (line, one row)

Brief:
CHART: line
HEADLINE: Revenue grew 31 percent across 2025
SUBTITLE: Quarterly revenue, fiscal 2025
X AXIS: Quarter
Y AXIS: Revenue (USD millions)
SOURCE: Source: Finance close, 2026-01-14
ACCENT: #1F6F5C
CATEGORIES: Q1, Q2, Q3, Q4
DATA:
Direct: 12.4, 13.1, 14.8, 16.2

Card:
{"chart_type": "line", "title": "Revenue grew 31 percent across 2025", "subtitle": "Quarterly revenue, fiscal 2025", "x_label": "Quarter", "y_label": "Revenue (USD millions)", "source_note": "Source: Finance close, 2026-01-14", "accent_color": "#1F6F5C", "categories": ["Q1", "Q2", "Q3", "Q4"], "data_lines": ["Direct: 12.4, 13.1, 14.8, 16.2"]}

## Example 2 (stacked bar, two rows)

Brief:
CHART: stacked_bar
HEADLINE: Chat overtook email in ticket volume
SUBTITLE: Tickets opened per week
X AXIS: Week
Y AXIS: Tickets opened (count)
SOURCE: Source: Desk export, 2026-04-02
ACCENT: #2F4B7C
CATEGORIES: W1, W2, W3
DATA:
Email: 420, 510, 760
Chat: 300, 315, 880

Card:
{"chart_type": "stacked_bar", "title": "Chat overtook email in ticket volume", "subtitle": "Tickets opened per week", "x_label": "Week", "y_label": "Tickets opened (count)", "source_note": "Source: Desk export, 2026-04-02", "accent_color": "#2F4B7C", "categories": ["W1", "W2", "W3"], "data_lines": ["Email: 420, 510, 760", "Chat: 300, 315, 880"]}

## Traps

- Do not wrap the JSON in fences or add a sentence before or after it.
- Do not rename a series or a category, even to fix spelling.
- Do not write a series key or a nested values array. data_lines replaces both.
- Do not compute totals, growth rates, or averages. Copy the numbers in the brief.
- Do not put the unit inside a number. The unit already sits in the Y AXIS text.
- Do not leave a trailing comma, a single quote, or a comment inside the JSON.

## Resume

If a FIX line comes back, keep every field it did not name, change only the named field,
and output the whole corrected JSON object again from the first brace to the last brace.
