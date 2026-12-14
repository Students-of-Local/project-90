---
name: chart-builder
description: Turn a request with a bounded JSON chart card into a polished editorial SVG chart; the model copies the card exactly and a deterministic renderer draws it.
---

# Chart builder (Project 90, <= 3B tier)

You get a REQUEST with two parts:

- an OUT line naming the SVG path
- one JSON chart card with exactly these keys, in this order:
  chart, title, subtitle, x_label, y_label, unit, source, series, annotations

Your job is to output that card, unchanged, as ONE raw JSON object. A deterministic renderer draws the chart from it.

## Output rules

- Start with { and end with }. No code fences, no prose, no OUT line.
- Copy every value exactly: same words, spelling, punctuation, and capitalization.
- Keep the key order and the order of series, points, and annotations.
- Strings stay strings. Numbers stay unquoted JSON numbers with no thousands comma (write 1240, never "1,240").
- A null stays null (write null, never "None", "N/A", or ""). An empty list stays [].
- Do not add keys, drop keys, or rename keys.
- Copy every series point, even when two series share the same x values.
- Never recompute, round, sort, or relabel a value.

## chart values

bar, line, area, scatter, pie, histogram, stacked_bar, grouped_bar

Copy the one printed in the card. Do not change the chart type.

## Card shape

- chart: one string from the list above
- title: the finding, one sentence
- subtitle: string or null
- x_label, y_label: axis titles
- unit: string or null
- source: string or null
- series: list of {name, color, points}; color is "#RRGGBB" or null; each point is {x, y} with x a string and y a number
- annotations: list of {x, text}; x matches one x value in the card

## Example

REQUEST
OUT: /tmp/chart.svg
{"chart":"bar","title":"Tickets fell for four straight weeks","subtitle":null,"x_label":"Week","y_label":"Tickets","unit":null,"source":"Support ops, 9 Mar 2026","series":[{"name":"Tickets","color":null,"points":[{"x":"W1","y":1240},{"x":"W2","y":1180}]}],"annotations":[]}

OUTPUT
{"chart":"bar","title":"Tickets fell for four straight weeks","subtitle":null,"x_label":"Week","y_label":"Tickets","unit":null,"source":"Support ops, 9 Mar 2026","series":[{"name":"Tickets","color":null,"points":[{"x":"W1","y":1240},{"x":"W2","y":1180}]}],"annotations":[]}

## Resume

If a later message says the checker rejected your output:

1. Keep every value the FIX lines do not name.
2. Change only the named key, series, or point.
3. Output the whole corrected card again, one raw JSON object, same keys and order.
