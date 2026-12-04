---
name: s0390
description: Read a drawing feature table plus an inspection report and decide accept, rework or scrap for every feature and for the lot, as one JSON object.
---

# Read a Drawing and Its Inspection Report (Project 90, <= 3B Tier)

The input is an engineering drawing (title block and feature table with nominal size and tolerance) plus a measurement report (CMM or inspection printout). You read both and decide what happens to each feature and to the lot.

## Output Format

Reply with ONE JSON object. No ``` fences, no extra words.

{"drawing_number": "...", "part_name": "...", "features": [{"feature_id": "...", "disposition": "accept"}], "lot_decision": "release", "nonconforming_count": 0}

- drawing_number: the drawing number copied character for character (for example `DWG-2207-C`).
- part_name: the part name copied character for character, same capitalization (for example `Gear Shaft Support`).
- features: ONE entry per feature, in the SAME ORDER as the drawing feature table. Never skip or reorder. feature_id is copied exactly (for example `H1`).
- disposition: exactly one of `accept`, `rework`, `scrap`.
- lot_decision: exactly one of `release`, `rework`, `scrap`.
- nonconforming_count: whole number, how many features are NOT `accept`.

## Steps

1. Find the title block: drawing number and part name. Copy them exactly.
2. For each feature in the table, read: id, kind, nominal size, plus tolerance, minus tolerance, and its measured value from the report. Match the measured value to the feature by id.
   - `+0.05/-0.02` means plus 0.05, minus 0.02.
   - `+-0.10` or a plus-minus sign means plus 0.10 and minus 0.10.
   - Write tolerances as positive amounts.
3. Compute limits: lower = nominal - minus tolerance; upper = nominal + plus tolerance.
4. Compare measured with the limits:
   - lower <= measured <= upper : within. A value EXACTLY on a limit is still within.
   - measured > upper : oversize.
   - measured < lower : undersize.
5. Decide the kind:
   - INTERNAL = material is removed: hole, bore, slot, pocket.
   - EXTERNAL = material is left: shaft, pin, boss, outside diameter (OD), overall length, width, tab.
6. Disposition (this is not everyday meaning, follow the table):
   - within (any kind) -> `accept`
   - INTERNAL oversize -> `scrap` (a hole cannot be made smaller)
   - INTERNAL undersize -> `rework` (it can be opened up)
   - EXTERNAL oversize -> `rework` (it can be machined down)
   - EXTERNAL undersize -> `scrap` (material cannot be added)
7. lot_decision: if any feature is `scrap` -> `scrap`. Else if any feature is `rework` -> `rework`. Else `release`.
8. nonconforming_count = number of features whose disposition is `rework` or `scrap`.
9. Before answering: features count equals table rows; order is the table order; all words come from the allowed lists.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change case of names or ids.
- Do not treat a reading on the limit as out of tolerance.
- Do not mix up internal and external: a too-big hole is scrap, a too-big shaft is rework.
- Do not add keys such as deviation or notes.
- Do not use a measured value from another feature id.

## Example

Input:
DRAWING NO: DWG-2207-C    PART: Gear Shaft Support    UNITS: mm
FEATURE TABLE
ID | DESCRIPTION | NOMINAL | TOL
H1 | bore | 20.00 | +0.03/-0.00
S1 | pin OD | 8.00 | +0.00/-0.02
L1 | overall length | 120.0 | +0.50/-0.50
CMM INSPECTION REPORT
H1 measured 20.05
S1 measured 8.01
L1 measured 120.4

Work:
- H1 internal, limits 20.00 to 20.03, 20.05 is above -> oversize internal -> scrap.
- S1 external, limits 7.98 to 8.00, 8.01 is above -> oversize external -> rework.
- L1 external, limits 119.5 to 120.5, 120.4 is inside -> accept.
- Any scrap -> lot scrap. Two features are not accept.

Output:
{"drawing_number": "DWG-2207-C", "part_name": "Gear Shaft Support", "features": [{"feature_id": "H1", "disposition": "scrap"}, {"feature_id": "S1", "disposition": "rework"}, {"feature_id": "L1", "disposition": "accept"}], "lot_decision": "scrap", "nonconforming_count": 2}
