---
name: s0390
description: Read a text description of a part drawing (title block, nominal size with plus/minus tolerance, inspection reading) and output a JSON object with limits, band and accept/reject.
---

# Read a Drawing Callout (Project 90, <= 3B Tier)

You get text that describes a technical drawing: a title block and one dimension
with a tolerance, plus a measured value from inspection. Output ONE JSON object.

## Output Format

Exactly this, no markdown fences, no extra words:

{"drawing_number": "...", "unit": "mm", "material": "aluminum", "quantity": 0, "max_limit": 0.0, "min_limit": 0.0, "tolerance_band": 0.0, "status": "accept"}

Field rules:
- drawing_number: copy exactly as written (same letters, dashes, digits).
- unit: "mm" if the text says millimeters/mm, "in" if it says inches/in.
- material: one of "aluminum", "steel", "brass", "titanium" (lowercase).
  "6061-T6 aluminum" -> "aluminum". "carbon steel" -> "steel".
- quantity: whole number (no decimal point).
- max_limit, min_limit, tolerance_band: numbers rounded to 3 decimals.
- status: "accept" or "reject" (lowercase).

## Steps

1. Find the drawing number, unit, material and quantity in the title block.
2. Find the nominal value (the size on the dimension callout).
3. Find the plus tolerance P and the minus tolerance M. Use M as a positive
   number: "-0.020" means M = 0.020. A symmetric "+/- 0.05" means P = 0.05, M = 0.05.
4. Compute:
   - max_limit = nominal + P
   - min_limit = nominal - M
   - tolerance_band = P + M
5. Find the measured value from inspection (not the nominal).
6. status = "accept" if min_limit <= measured <= max_limit (equal to a limit is
   accept). Otherwise "reject".
7. Write the JSON object. Check: max_limit minus min_limit equals tolerance_band.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add explanation.
- Do not use the nominal as the measured value.
- Do not write the minus tolerance as a negative number in the arithmetic twice
  (nominal - (-0.02) is wrong). min_limit = nominal - 0.020.
- Do not use scale ratios, view names, revision letters or sheet numbers as
  dimensions.
- Do not write quantity as "4" in quotes. Write 4.
- Do not add keys that are not in the skeleton.

## Example 1

Input:
Title block: drawing number DWG-4471, rev C, scale 2:1. Material: 6061-T6 aluminum.
All dimensions in millimeters. Quantity required: 4. Callout: shaft diameter 25.400
with tolerance +0.050 / -0.020. Inspection measured diameter 25.462.

Work: max = 25.400 + 0.050 = 25.450. min = 25.400 - 0.020 = 25.380.
band = 0.050 + 0.020 = 0.070. measured 25.462 > 25.450 -> reject.

Output:
{"drawing_number": "DWG-4471", "unit": "mm", "material": "aluminum", "quantity": 4, "max_limit": 25.45, "min_limit": 25.38, "tolerance_band": 0.07, "status": "reject"}

## Example 2

Input:
Sheet 2 of 3. Drawing BRK-208-C. Material steel. Units: inches. Qty 12.
Bore diameter 1.250 in, tolerance +0.003 / -0.001. Inspector reads 1.249.

Work: max = 1.253. min = 1.249. band = 0.004. measured 1.249 equals min -> accept.

Output:
{"drawing_number": "BRK-208-C", "unit": "in", "material": "steel", "quantity": 12, "max_limit": 1.253, "min_limit": 1.249, "tolerance_band": 0.004, "status": "accept"}
