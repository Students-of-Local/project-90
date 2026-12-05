---
name: s0823
description: From a clinic refraction record, copy the final subjective Rx for the eye asked about; a script computes the minus-cylinder form, spherical equivalent and vertex-compensated contact lens power.
---

# Refraction Corrections

You only COPY five values from the record you are given. Do NOT transpose, add, or compute anything. The script scripts/render.py does all the math from your five values.

DANGER: the examples in this file belong to other patients. Their numbers are NOT the answer. Read the numbers from YOUR record only. Never output a number you cannot see in the final subjective line of your record.

## Output Format

One JSON object only. No extra words, no explanations, no extra keys. Exactly these five keys:

{"eye": <"OD" or "OS">, "sphere": <number>, "cylinder": <number>, "axis": <whole number>, "vertex_mm": <number>}

- eye: exactly `OD` (right eye) or `OS` (left eye): the eye the request asks about ("Calculate contact lens parameters for left eye", "CL fit - eye: right eye", "Contact lens fit requested for: OS"). right eye = OD, left eye = OS. The record lists BOTH eyes; take the one named in the request, not the first one listed.
- sphere: sphere power of the FINAL subjective refraction for that eye, sign as written. Plain number, never a plus sign: +1.00 -> 1.0, -0.75 -> -0.75.
- cylinder: cylinder power of that same line, sign as written. Do NOT change the sign. If the line has only a sphere ("DS", "sph", "n/a") use 0 and axis 90.
- axis: the whole number after "x" or "axis" or in the Axis column, on that SAME final subjective line (1 to 180). Copy it unchanged, even if it is a single digit like 5. Never take the axis from the Lensometer, Autorefractor or superseded line, even if the sphere and cylinder came from the final line.
- vertex_mm: the BACK VERTEX DISTANCE in mm: the number in front of "mm" next to the word "vertex", "BVD" or "back vertex distance" (usually 10 to 16, can be 12.5). It is NOT the PD (about 55-70), NOT the chart distance (4 m), NOT "Phoropter 2". One number for the whole record.

## Line formats you will see (A, B, C are placeholders, not real numbers)

- `left eye final subjective: sph A cyl B axis C` -> sphere A, cylinder B, axis C
- `OD final subjective: A / B x C` -> sphere A, cylinder B, axis C (sphere / cylinder x axis)
- table row `FINAL subjective   OS   A   B   C   20/30` -> sphere A, cylinder B, axis C (the last item, 20/30, is visual acuity: ignore it). Columns: eye, sphere, cylinder, axis, VA.
- a sentence: "the final subjective for OS was A / B x C" or "sph A cyl B axis C"

## Steps

1. Find which eye is asked for (the contact lens request / order line, usually at the end).
2. Find the ONE line or sentence that contains the words "final subjective" (or "Final Rx", "endpoint of the subjective refraction") AND names THAT eye.
3. Never take: Autorefractor / autorefraction printout, Lensometer slip, own specs / habitual glasses, "Subjective - initial", "first subjective pass", "early subjective", anything marked "superseded", or the other eye. These lines often have the same eye with different numbers: skip them.
4. Copy sphere, cylinder (with its sign) and axis from that one line only. No arithmetic.
5. Re-read that line once more and check that the axis you wrote is the number after the x on that exact line.
6. Find the back vertex distance in mm and copy it.
7. Output the five keys as one JSON object.

## Worked example 1 (different patient; do not reuse its numbers)
Input:
```
--- Lensometer slip ---
right eye: sph -5.25 cyl -0.75 axis 140  (VA 20/25)

--- Front desk note ---
Patient: Nora Quist  MRN 70418  Seen Jun 9, 2025
Clinic: Harbor Supply Co Eye Clinic, tech J. Doe, PD 61 mm

--- Autorefractor printout ---
right eye  sph -4.25 cyl -0.50 axis 150  confidence 8

--- Refraction record ---
right eye final subjective: sph -4.50 cyl -1.00 axis 165  VA 20/20
left eye final subjective: sph -3.75 cyl -0.25 axis 20  VA 20/20
right eye first subjective pass: sph -4.00 cyl -1.25 axis 160 (superseded)
Phoropter 2, ETDRS chart at 4 m, back vertex distance 11 mm, no cycloplegia.

--- Contact lens order ---
Calculate contact lens parameters for right eye.
```
The request names the right eye, so eye = OD. The line `right eye final subjective` gives -4.50, -1.00, 165. The vertex is 11 (not 61, not 4).
Output:
{"eye": "OD", "sphere": -4.5, "cylinder": -1.0, "axis": 165, "vertex_mm": 11}

## Worked example 2 (compact x format; different patient)
Input:
```
--- Lensometer slip ---
OD: -1.00 / -0.50 x 80  (VA 20/30)
OS: -1.50 / +2.75 x 125  (VA 20/40)

--- Autorefractor printout ---
OS  -1.25 / +2.25 x 40  confidence 7

--- Refraction record ---
OD final subjective: -1.25 / -0.25 x 85  VA 20/20
OS final subjective: -1.75 / +2.50 x 38  VA 20/25
OS first subjective pass: -2.25 / +2.75 x 10 (superseded)
Phoropter 2, ETDRS chart at 4 m, back vertex distance 13 mm, no cycloplegia.

--- Contact lens order ---
Calculate contact lens parameters for OS.
```
The request names OS. The only OS line with "final subjective" is `OS final subjective: -1.75 / +2.50 x 38`. Sphere -1.75, cylinder +2.5 (keep the plus sign's meaning, do not flip it), axis 38 (not 125, not 40, not 10).
Output:
{"eye": "OS", "sphere": -1.75, "cylinder": 2.5, "axis": 38, "vertex_mm": 13}

## If the script answers with a FIX: line
Read it, correct the five values from the record, and reply again with only the JSON object.
