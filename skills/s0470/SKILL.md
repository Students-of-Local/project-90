---
name: s0470
description: Summarize a final PCB layout into a photo-plot tape summary (layers, polarity, apertures, features, coordinate span) for layered photo masks.
---

# Photo-Plot Tape Summary (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object, no fences, no prose:

{"board_name": "<board name>", "units": "mm" or "mil", "layers": [{"layer_name": "<layer name>", "polarity": "positive" or "negative", "aperture_count": <int>, "feature_count": <int>, "coordinate_span": <number>}]}

## Steps

1. Copy the board name exactly as written, character for character, with original capitalization.
2. Set units to `mm` or `mil` as the layout states.
3. For each layer, in input order, copy the layer name exactly.
4. Polarity is `positive` for "positive" or "dark on clear"; `negative` for "negative" or "clear on dark".
5. Copy aperture_count and feature_count as integers. Remove thousands separators but keep every digit.
6. coordinate_span = x_max minus x_min, as a plain number (keep the decimals the input gives).
7. Output layers in the same order as the input.

## Traps

- Do not wrap output in ``` fences.
- Do not drop digits when removing thousands separators: `1,382` becomes `1382`.
- Keep layer and board names with their original capitalization (`Top Copper`, `Relay Driver`).
- coordinate_span is x_max - x_min, not x_max alone.

## Example

Input: Board "Relay Driver" in mm. Layer "Top Copper", positive, 14 apertures, 1,382 features, X from 1.5 to 98.2.
Output: {"board_name": "Relay Driver", "units": "mm", "layers": [{"layer_name": "Top Copper", "polarity": "positive", "aperture_count": 14, "feature_count": 1382, "coordinate_span": 96.7}]}
