---
name: s0470
description: Produce a photo-plot tape specification (per-layer mask file, aperture count, flash count) from a final PCB layout description.
---

# Photo-Plot Tape Generation (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys `board` and `layers`. No markdown fences, no prose.

```
{"board": "<board name>", "layers": [{"layer": "<layer name>", "mask_file": "<file name>", "aperture_count": <int>, "flash_count": <int>}]}
```

## Steps

1. Copy the board name exactly as written, keeping its capitalization.
2. For each layer listed in the input, in input order, copy the layer name and mask file name exactly as written.
3. aperture_count is the number of apertures defined for that layer. Copy it as an integer.
4. flash_count is the total number of flash operations on that layer. Remove thousands separators but keep every digit (`1,204` becomes `1204`).
5. Output one entry per layer. Do not drop, merge or reorder layers.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of names (keep `Top Copper`, not `top copper`).
- Do not drop digits when removing commas.
- Do not invent layers, file names or counts.

## Examples

### Example 1
Input:
Board: Harbor Logic Rev C
Layer Top Copper, file HLR_TOP.gbr, apertures 12, flashes 1,204
Layer Bottom Copper, file HLR_BOT.gbr, apertures 9, flashes 212

Output:
{"board": "Harbor Logic Rev C", "layers": [{"layer": "Top Copper", "mask_file": "HLR_TOP.gbr", "aperture_count": 12, "flash_count": 1204}, {"layer": "Bottom Copper", "mask_file": "HLR_BOT.gbr", "aperture_count": 9, "flash_count": 212}]}
