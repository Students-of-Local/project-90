---
name: s0392
description: Read structural drawing notes and a concrete element schedule, then output element areas, volumes, ordered concrete, stone base, mix strength and truck count as one JSON object.
---

# Blueprint and Spec Quantity Takeoff (Project 90, <= 3B Tier)

The input is a drawing/spec excerpt: a title block, spec notes, and a schedule of concrete elements (footings, slabs, pier pads). You determine each element's dimensions (area) and the material needed.

## Output Format

Output ONE JSON object. No ``` fences, no extra words. Keys in this order:

{"project_name":"...","sheet_no":"...","mix_psi":"4000","elements":[{"mark":"F1","kind":"footing","area_sf":0.0,"volume_cf":0.0}],"total_area_sf":0.0,"total_volume_cf":0.0,"order_cy":0.0,"base_stone_cy":0.0,"trucks":0}

- One object in `elements` per schedule row, in the same order as the schedule.
- `trucks` is a whole number. All other numbers have at most 2 decimals.
- Text values are copied character for character (keep capitals, hyphens, spaces).

## Fields: where each comes from

- `project_name`: the project name in the title block, copied exactly (example `Harbor View Annex`). Leave out the sheet number.
- `sheet_no`: the sheet number exactly as written (example `S-201`).
- `mix_psi`: the concrete strength in psi, digits only, one of `"3000"`, `"4000"`, `"5000"`. Drop the comma: `4,000 psi` becomes `"4000"`. Keep it in quotes.
- `mark`: the element mark exactly as written (`F1`, `S-2`, `P1`).
- `kind` (exact rules):
  - `"footing"`: spread footing, strip footing or continuous footing.
  - `"slab"`: slab on grade, floor slab or concrete slab.
  - `"pier"`: pier pad, column pad or pedestal pad.
  Note: only `"slab"` gets a stone base. A footing or pier never does, even if the notes mention stone.

## Steps

1. Find the title block: project name and sheet number.
2. Find the spec notes: concrete psi, waste percent (`5%` means 5), stone base thickness in inches, truck capacity in cubic yards.
3. List every schedule row in order. For each row read mark, kind, length (ft), width (ft), thickness (in), quantity.
4. For each row compute:
   - `area_sf` = length x width x quantity
   - `volume_cf` = length x width x thickness / 12 x quantity (divide thickness by 12 to get feet)
   Round to 2 decimals (0.005 and up rounds up).
5. `total_area_sf` = add all `area_sf`. `total_volume_cf` = add all `volume_cf`.
6. `order_cy` = total_volume_cf x (1 + waste/100) / 27, rounded to 2 decimals.
7. `base_stone_cy` = (sum of `area_sf` of the `"slab"` rows only) x base thickness / 12 / 27, rounded to 2 decimals. No slab rows means 0.
8. `trucks` = order_cy / truck capacity, then round UP to the next whole number (1.19 becomes 2; exactly 2.0 stays 2).
9. Ignore items that are not scheduled concrete elements (rebar, anchor bolts, steel members, excavation, notes about other sheets).
10. Re-check: the totals equal the sums, the row count equals the schedule count, no commas in numbers.

## Traps (Do Not Do These)

- Do not write thousands separators: `3,000 psi` is `"3000"`.
- Do not forget to divide thickness by 12.
- Do not divide by 27 for `volume_cf`; cubic yards only in `order_cy` and `base_stone_cy`.
- Do not add a stone base for footings or piers.
- Do not drop, add or reorder schedule rows.
- Do not change the case of marks or names.
- Do not round trucks to nearest; always up.

## Example

Input:
TITLE BLOCK: Harbor View Annex   SHEET S-201   FOUNDATION PLAN
GENERAL NOTES: 1. Concrete f'c = 4,000 psi at 28 days. 2. Allow 5% waste on all pours. 3. Place 4 in compacted stone base under slab on grade only. 4. Ready-mix trucks carry 9 cy. 5. Rebar per sheet S-501 (not part of this takeoff).
SCHEDULE (L ft x W ft x T in):
F1 | Spread footing | 4 x 4 x 12 | qty 6
S1 | Slab on grade | 20 x 15 x 6 | qty 1
P1 | Pier pad | 3 x 3 x 10 | qty 4

Work:
F1 area 4x4x6 = 96; volume 4x4x12/12x6 = 96
S1 area 20x15x1 = 300; volume 20x15x6/12 = 150
P1 area 3x3x4 = 36; volume 3x3x10/12x4 = 30
Totals: area 432, volume 276
order_cy = 276 x 1.05 / 27 = 10.7333, so 10.73
base = 300 x 4 / 12 / 27 = 3.7037, so 3.7
trucks = 10.73 / 9 = 1.19, rounded up 2

Output:
{"project_name":"Harbor View Annex","sheet_no":"S-201","mix_psi":"4000","elements":[{"mark":"F1","kind":"footing","area_sf":96.0,"volume_cf":96.0},{"mark":"S1","kind":"slab","area_sf":300.0,"volume_cf":150.0},{"mark":"P1","kind":"pier","area_sf":36.0,"volume_cf":30.0}],"total_area_sf":432.0,"total_volume_cf":276.0,"order_cy":10.73,"base_stone_cy":3.7,"trucks":2}
