---
name: real-chartx-type-audit
description: Classify real chart images into visual families (bar, line, pie, radar, box, area) or refuse unreadable/blurred/glare-washed images.
---

# Real ChartX Type Audit

Inspect the attached chart image and output ONLY one compact JSON object:
`{"chart_family":"<family>"}`

## Allowed values

- `bar` — vertical or horizontal rectangular bars on Cartesian axes
- `line` — connected data points/lines over an ordered axis (no filled area under the curve)
- `pie` — circular chart divided into angular wedges/slices
- `radar` — closed polygonal web/spider plot radiating from a central hub
- `box` — rectangular quartile boxes with whisker lines showing spread/median
- `area` — line series with the region under each curve filled with solid or translucent color
- `unreadable` — image is heavily blurred, glare-washed, dark, or lacks legible axes, shapes, or structure

## Rules

1. Look closely at whether the region beneath a curve is shaded: shaded = `area`, unshaded line = `line`.
2. If you cannot clearly make out any distinct chart geometry or labels due to severe blur, overexposure, or darkness, output `{"chart_family":"unreadable"}`.
3. Output minified JSON only. No prose, no markdown fences.
