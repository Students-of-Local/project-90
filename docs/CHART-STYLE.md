# Editorial chart style (chart-builder)

Rules for every chart the `chart-builder` skill renders, plus one golden SVG.

## Canvas and composition

- 1200 by 720 SVG with a white background and a 26px finding title at the top left.
- A 34px accent rule above the title. Subtitle 14px, muted, one line.
- Plot area spans x 92 to 1136, y 168 to 608. Source footnote at the bottom left.
- One accent color plus neutral greys. No rainbow palettes, no gradients, no 3D.

## Axes

- Left and bottom rules only. No top spine, no right spine, no vertical gridlines.
- Faint horizontal gridlines (`#E6EBE8`, 1px) from the value axis.
- Axis titles 12px semibold, muted. The y title carries the unit in parentheses.
- Tick labels 11.5 to 12px. Long x labels are compressed with `textLength`, never dropped.

## Data marks

- Bars start at zero; thousands separators on every value label and tick.
- Single series bars and histograms label every value. Line, area, and scatter use a direct
  end label of the form `Series value`.
- Multi-series bars use a chip row of direct series labels above the plot, with no legend box.
- Pie charts are donuts with the share on each slice and a right-hand row list of names and values.
- Histogram bins sit edge to edge with a thin white separation.
- Every point mark carries `data-series`, `data-x`, and `data-y`, and a `<title>` with its value.

## Type and color

- Body and labels 11 to 12px, title 26px. Nothing below 10px.
- Accent default `#0F6B5C`; a single request color may replace it. Neutral series greys:
  `#7C8A84`, `#9AA5A0`, `#B9C3BD`, `#CDD5D1`, `#DDE3E0`. Ink `#17211D`, muted `#5C6A63`.
- No label overlaps a mark or another label. Annotation captions sit above the plot with a
  white halo, clamped inside the canvas.

## Title, source, and honesty

- The title states the finding ("Q4 revenue reached $16.2M, 8% above plan"), never the variable.
- The source footnote carries the source and its date. If the card has no source, the footnote
  reads `Source: supplied request data`.
- Values are copied from the request card. Nothing is recomputed, rounded, sorted, or relabelled.

## Renderer output

- `scripts/render.py` prints one JSON envelope: `svg` (the SVG markup), `png` (null),
  `png_note` (why the raster is skipped), and `spec` (the card it drew).
- The P90 skill sandbox forbids file writes and blocks `cairosvg` and `matplotlib`, so the SVG
  is the shipped artifact and the PNG is skipped with that note. To make the 2x PNG outside the
  sandbox: `magick -density 192 chart.svg chart@2x.png` (or `cairosvg -s 2`).
- `scripts/check.py` parses the SVG, checks the 1200 by 720 frame, title, subtitle, axis titles
  and unit, source footnote, series labels, every x label, every point mark and value, the
  accent-plus-neutrals palette, horizontal-only gridlines, overlap headroom, and text sizes.

## Golden SVG

```svg
<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="720" viewBox="0 0 1200 720" role="img" aria-label="Support tickets fell 22% after the new help center">
<rect data-role="background" x="0" y="0" width="1200" height="720" fill="#FFFFFF"/>
<rect x="64" y="34" width="34" height="3" fill="#0F6B5C"/>
<text x="64.0" y="66.0" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="26" fill="#17211D" text-anchor="start" font-weight="600" data-role="title">Support tickets fell 22% after the new help center</text>
<text x="64.0" y="94.0" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="14" fill="#5C6A63" text-anchor="start" data-role="subtitle">Weekly volume, all channels</text>
<text x="80.0" y="612.0" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="11.5" fill="#5C6A63" text-anchor="end" data-role="y-tick">0</text>
<line x1="92.0" y1="520.0" x2="1136.0" y2="520.0" stroke="#E6EBE8" stroke-width="1" stroke-linecap="round" data-role="gridline"/>
<text x="80.0" y="524.0" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="11.5" fill="#5C6A63" text-anchor="end" data-role="y-tick">250</text>
<line x1="92.0" y1="432.0" x2="1136.0" y2="432.0" stroke="#E6EBE8" stroke-width="1" stroke-linecap="round" data-role="gridline"/>
<text x="80.0" y="436.0" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="11.5" fill="#5C6A63" text-anchor="end" data-role="y-tick">500</text>
<line x1="92.0" y1="344.0" x2="1136.0" y2="344.0" stroke="#E6EBE8" stroke-width="1" stroke-linecap="round" data-role="gridline"/>
<text x="80.0" y="348.0" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="11.5" fill="#5C6A63" text-anchor="end" data-role="y-tick">750</text>
<line x1="92.0" y1="256.0" x2="1136.0" y2="256.0" stroke="#E6EBE8" stroke-width="1" stroke-linecap="round" data-role="gridline"/>
<text x="80.0" y="260.0" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="11.5" fill="#5C6A63" text-anchor="end" data-role="y-tick">1,000</text>
<line x1="92.0" y1="168.0" x2="1136.0" y2="168.0" stroke="#E6EBE8" stroke-width="1" stroke-linecap="round" data-role="gridline"/>
<text x="80.0" y="172.0" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="11.5" fill="#5C6A63" text-anchor="end" data-role="y-tick">1,250</text>
<line x1="92.0" y1="168.0" x2="92.0" y2="608.0" stroke="#C9D2CC" stroke-width="1" stroke-linecap="round" data-role="axis-y"/>
<line x1="92.0" y1="608.0" x2="1136.0" y2="608.0" stroke="#C9D2CC" stroke-width="1" stroke-linecap="round" data-role="axis-x"/>
<line x1="701.0" y1="168.0" x2="701.0" y2="608.0" stroke="#0F6B5C" stroke-width="1.2" stroke-linecap="round" data-role="annotation-rule" stroke-dasharray="4 5" opacity="0.45"/>
<rect x="126.8" y="171.5" width="104.4" height="436.5" rx="2" fill="#0F6B5C" data-series="Tickets" data-x="W1" data-y="1,240"><title>Tickets, W1: 1,240</title></rect>
<rect x="300.8" y="192.6" width="104.4" height="415.4" rx="2" fill="#0F6B5C" data-series="Tickets" data-x="W2" data-y="1,180"><title>Tickets, W2: 1,180</title></rect>
<rect x="474.8" y="222.6" width="104.4" height="385.4" rx="2" fill="#0F6B5C" data-series="Tickets" data-x="W3" data-y="1,095"><title>Tickets, W3: 1,095</title></rect>
<rect x="648.8" y="247.6" width="104.4" height="360.4" rx="2" fill="#0F6B5C" data-series="Tickets" data-x="W4" data-y="1,024"><title>Tickets, W4: 1,024</title></rect>
<rect x="822.8" y="260.6" width="104.4" height="347.4" rx="2" fill="#0F6B5C" data-series="Tickets" data-x="W5" data-y="987"><title>Tickets, W5: 987</title></rect>
<rect x="996.8" y="269.4" width="104.4" height="338.6" rx="2" fill="#0F6B5C" data-series="Tickets" data-x="W6" data-y="962"><title>Tickets, W6: 962</title></rect>
<text x="179.0" y="632.0" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="12" fill="#5C6A63" text-anchor="middle" data-role="x-tick">W1</text>
<text x="353.0" y="632.0" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="12" fill="#5C6A63" text-anchor="middle" data-role="x-tick">W2</text>
<text x="527.0" y="632.0" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="12" fill="#5C6A63" text-anchor="middle" data-role="x-tick">W3</text>
<text x="701.0" y="632.0" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="12" fill="#5C6A63" text-anchor="middle" data-role="x-tick">W4</text>
<text x="875.0" y="632.0" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="12" fill="#5C6A63" text-anchor="middle" data-role="x-tick">W5</text>
<text x="1049.0" y="632.0" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="12" fill="#5C6A63" text-anchor="middle" data-role="x-tick">W6</text>
<text x="179.0" y="187.5" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="12" fill="#FFFFFF" text-anchor="middle" data-role="value-label">1,240</text>
<text x="353.0" y="184.6" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="12" fill="#17211D" text-anchor="middle" data-role="value-label">1,180</text>
<text x="527.0" y="214.6" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="12" fill="#17211D" text-anchor="middle" data-role="value-label">1,095</text>
<text x="701.0" y="239.6" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="12" fill="#17211D" text-anchor="middle" data-role="value-label">1,024</text>
<text x="875.0" y="252.6" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="12" fill="#17211D" text-anchor="middle" data-role="value-label">987</text>
<text x="1049.0" y="261.4" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="12" fill="#17211D" text-anchor="middle" data-role="value-label">962</text>
<text x="614.0" y="664.0" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="12" fill="#5C6A63" text-anchor="middle" font-weight="600" data-role="x-axis-title">Week</text>
<text x="28" y="388.0" transform="rotate(-90 28 388.0)" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="12" fill="#5C6A63" font-weight="600" text-anchor="middle" data-role="y-axis-title">Tickets</text>
<text x="701.0" y="156.0" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="12" fill="#17211D" text-anchor="middle" stroke="#FFFFFF" stroke-width="3" paint-order="stroke" data-role="annotation">Help center live</text>
<text x="64" y="686" font-family="Inter, -apple-system, &apos;Segoe UI&apos;, &apos;Helvetica Neue&apos;, Arial, sans-serif" font-size="11" fill="#8A968F" data-role="source">Support ops, 9 Mar 2026</text>
</svg>
```
