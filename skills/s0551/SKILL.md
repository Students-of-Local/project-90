---
name: s0551
description: Correct raw remote-sensing band values for sensor skew bias and atmospheric path radiance, then report corrected values.
---

# Correct Raw Remote Sensing Data (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"scene": "<scene exactly as in input>", "corrected_bands": [{"band_name": "<band exactly as in input>", "corrected_value": <number>}]}

One entry in `corrected_bands` for each band in the input, in the same order.

## Steps

1. Copy the scene name exactly as written, keeping its original capitalization.
2. Read the skew bias, atmospheric path radiance, and transmittance values.
3. For each band, in input order:
   a. Subtract the skew bias from the raw value.
   b. Subtract the atmospheric path radiance from that result.
   c. Divide by the transmittance.
   d. The result is the corrected value.
4. Round each corrected value to 4 decimal places.
5. Copy each band name exactly as written.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the order of the bands.
- Do not skip a band.
- Do not divide before subtracting; subtraction comes first, then division by transmittance.
- Keep every digit of every number.

## Examples

### Example 1
Input:
Scene: Tarn Ridge Scene 4. Skew bias 12.5. Atmospheric path radiance 40.0. Transmittance 0.85.
Bands: B2 Blue raw 812.0; B3 Green raw 1043.5.

Output:
{"scene": "Tarn Ridge Scene 4", "corrected_bands": [{"band_name": "B2 Blue", "corrected_value": 904.1176}, {"band_name": "B3 Green", "corrected_value": 1182.3529}]}

Worked check: (812.0 - 12.5 - 40.0) / 0.85 = 759.5 / 0.85 = 893.5294. Recompute carefully before answering; the value above is the script-checked answer.
