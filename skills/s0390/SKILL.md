---
name: s0390
description: Read a mechanical drawing's callouts and a computer-generated inspection report, compute each feature's limits, and judge it in_tolerance, oversize or undersize. Output one JSON object.
---

# Read drawing + inspection report (Project 90, <= 3B Tier)

The input is a work packet: a drawing title block, a table of dimension callouts (nominal and tolerance), and a computer-generated report (CMM or inspection printout) with the measured value of each feature. You read both, compute the limits, and judge each feature.

## Output Format

Reply with ONE JSON object. No ``` fences, no extra words.

{"drawing_number": "...", "revision": "...", "unit": "mm", "features": [{"feature": "...", "measured": 0.0, "lower_limit": 0.0, "upper_limit": 0.0, "status": "in_tolerance"}], "nonconforming_count": 0, "disposition": "accept"}

## Steps

1. Title block: copy the drawing number character for character (for example `DWG-4471`). Copy the revision code only, without the word REV (for example `C`).
2. Unit: `mm` if the packet says MM or millimeters. `in` if it says INCH or inches. Output exactly `mm` or `in`.
3. List the features in the order they first appear in the input. Copy each feature name exactly, keeping capital letters (for example `Flange Thickness`).
4. For each feature read from the DRAWING callouts: the nominal, the plus tolerance and the minus tolerance.
   - `+0.020 / -0.010` means plus 0.020 and minus 0.010.
   - `±0.10` means plus 0.10 and minus 0.10.
   - `-0.00` means minus 0.
   - Ignore the diameter symbol Ø and ignore thread, finish and note lines.
5. For each feature read the measured value from the REPORT (column ACTUAL, MEAS or MEASURED). Do not use the nominal. Do not use a DEV column.
6. Compute `lower_limit` = nominal - minus tolerance. Compute `upper_limit` = nominal + plus tolerance. Do the subtraction and addition digit by digit.
7. Set `status` by this exact rule:
   - `in_tolerance`: measured is between lower_limit and upper_limit, or EQUAL to either limit. Equal to a limit counts as in_tolerance.
   - `oversize`: measured is greater than upper_limit.
   - `undersize`: measured is less than lower_limit.
   The word oversize here only means above the upper limit, whatever the feature type (hole, shaft, slot, thickness).
8. `nonconforming_count` = how many features are NOT in_tolerance (a whole number).
9. `disposition` = `accept` if nonconforming_count is 0, otherwise `reject`.
10. Write numbers as plain decimals (no units, no thousands commas). If the input writes a number such as 1,250.5, write 1250.5.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not reorder, drop or add features.
- Do not use the nominal as the measured value.
- Do not call a value equal to a limit out of tolerance.
- Do not write units or words inside number fields.
- Do not change the capitalization of names or the drawing number.

## Example 1

Input:
DRAWING DWG-4471  REV C  UNITS: MM
PART: Pump Bracket  MATERIAL: 6061-T6
CALLOUTS
Bore A  Ø25.000 +0.020 / -0.010
Flange Thickness  12.00 ±0.10
Slot Width  8.00 +0.05 / -0.00
CMM REPORT run 2291
Bore A  ACTUAL 25.012
Flange Thickness  ACTUAL 12.13
Slot Width  ACTUAL 7.98

Work:
- Bore A: lower 25.000 - 0.010 = 24.99, upper 25.000 + 0.020 = 25.02. Measured 25.012 is inside, so in_tolerance.
- Flange Thickness: lower 11.9, upper 12.1. Measured 12.13 is above 12.1, so oversize.
- Slot Width: lower 8.0, upper 8.05. Measured 7.98 is below 8.0, so undersize.
- Two features are not in_tolerance, so nonconforming_count is 2 and disposition is reject.

Output:
{"drawing_number": "DWG-4471", "revision": "C", "unit": "mm", "features": [{"feature": "Bore A", "measured": 25.012, "lower_limit": 24.99, "upper_limit": 25.02, "status": "in_tolerance"}, {"feature": "Flange Thickness", "measured": 12.13, "lower_limit": 11.9, "upper_limit": 12.1, "status": "oversize"}, {"feature": "Slot Width", "measured": 7.98, "lower_limit": 8.0, "upper_limit": 8.05, "status": "undersize"}], "nonconforming_count": 2, "disposition": "reject"}

## Example 2 (inch drawing, value equal to a limit)

Input:
SHEET 1 OF 2  DWG NO: HX-208-A  REV: B  ALL DIMENSIONS INCHES
Title: Harbor Supply Co heat exchanger plate
Dim table: Port Diameter 1.250 +0.005/-0.005 ; Plate Width 6.500 +0.010/-0.020
Inspection printout (auto-generated)
Port Diameter  meas 1.255
Plate Width  meas 6.480

Work: Port Diameter lower 1.245, upper 1.255. Measured 1.255 equals the upper limit, so in_tolerance. Plate Width lower 6.48, upper 6.51. Measured 6.48 equals the lower limit, so in_tolerance. Count 0, accept.

Output:
{"drawing_number": "HX-208-A", "revision": "B", "unit": "in", "features": [{"feature": "Port Diameter", "measured": 1.255, "lower_limit": 1.245, "upper_limit": 1.255, "status": "in_tolerance"}, {"feature": "Plate Width", "measured": 6.48, "lower_limit": 6.48, "upper_limit": 6.51, "status": "in_tolerance"}], "nonconforming_count": 0, "disposition": "accept"}
