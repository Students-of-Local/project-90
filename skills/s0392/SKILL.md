---
name: s0392
description: Read a slab foundation plan plus its structural spec excerpt and output the slab dimensions, concrete order quantity and rebar takeoff as one JSON object.
---

# Slab Plan and Spec Takeoff (Project 90, <= 3B Tier)

Input: a drawing/spec packet for ONE rectangular concrete slab (title block, grid bay
dimensions, general notes, specification section). Output: ONE JSON object.
No ``` fences. No words before or after the JSON.

## Output Format (keys in this order)

{"project_name": "...", "long_side_ft": 0, "short_side_ft": 0, "area_sqft": 0,
 "thickness_in": 0, "strength_psi": 0, "waste_pct": 0, "concrete_cuyd": 0,
 "bar_size": "#4", "bar_spacing_in": 0, "bars_parallel_long": 0,
 "bars_parallel_short": 0, "rebar_lf": 0, "rebar_lb": 0}

All values except project_name and bar_size are plain numbers (no quotes, no commas, no units).

## Steps (do them in order)

1. project_name: copy the project name from the title block character for character,
   same capital letters, same spaces (example: `Harbor Pump Station`). Leave out sheet
   numbers, dates and words like "Sheet".
2. Sides. The plan gives bay dimensions (grid line to grid line) for TWO directions.
   Feet-inches such as 18'-0" means 18 (use the feet number).
   Add the bays of direction 1 = total 1. Add the bays of direction 2 = total 2.
   Use only the bays of the slab plan. Ignore dimensions of footings, pits, curbs, stairs.
   long_side_ft = the BIGGER total. short_side_ft = the SMALLER total. (If direction 2 is
   bigger, it is still the long side. If equal, both are the same number.)
3. area_sqft = long_side_ft x short_side_ft.
4. thickness_in = the slab thickness in inches from the specification (6 in -> 6).
5. strength_psi: the packet gives concrete strength twice (general notes and the
   specification section). Take the LARGER of the two. Write digits only:
   `4,000 psi` -> 4000. `3,500` -> 3500. Each comma hides 3 digits; keep all digits.
6. waste_pct = the concrete waste allowance, number only (`5%` -> 5, `7.5 percent` -> 7.5).
7. concrete_cuyd (cubic yards to order, whole number):
   n = area_sqft x thickness_in x (100 + waste_pct)
   concrete_cuyd = n / 32400, then ROUND UP to the next whole number whenever there is
   any remainder (30.33 -> 31; 40.0 -> 40). Never round down.
8. bar_size: the reinforcing bar size from the spec, written as `#3`, `#4`, `#5` or `#6`
   (`No. 5 bars` -> `#5`). bar_spacing_in = the bar spacing in inches (`at 16 in o.c.
   each way` -> 16). Use the slab mat bars, not footing or dowel bars.
9. Bars (the mat runs both ways at the same spacing). Divide, then drop the decimals
   (round DOWN), then add 1:
   bars_parallel_long  = (short_side_ft x 12 / bar_spacing_in, rounded down) + 1
   bars_parallel_short = (long_side_ft x 12 / bar_spacing_in, rounded down) + 1
10. rebar_lf = bars_parallel_long x long_side_ft + bars_parallel_short x short_side_ft.
11. rebar_lb = rebar_lf x weight, then ROUND UP to a whole number.
    Weight in lb per ft: #3 = 0.376, #4 = 0.668, #5 = 1.043, #6 = 1.502.
12. Re-check: area = long x short; long >= short; every number copied from the packet
    keeps all its digits. Then write the JSON.

If a FIX: line comes back, change only the field it names, using the number it gives.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanation.
- Do not use the footing, curb or pit numbers for the slab.
- Do not use the smaller strength. Do not write 4,000 or "4000 psi"; write 4000.
- Do not round concrete_cuyd or rebar_lb to nearest; always UP when a remainder exists.
- Do not round the bar counts to nearest; round DOWN, then add 1.
- Do not lowercase or change the project name.
- long_side_ft is the bigger total even if it was listed second.

## Example 1

Input:
SHEET S-101 FOUNDATION PLAN   Project: Harbor Pump Station   Rev C
Grid lines 1-4: 1-2 = 18'-0", 2-3 = 18'-0", 3-4 = 16'-0"
Grid lines A-C: A-B = 15'-0", B-C = 15'-0"
General note 1: Concrete f'c = 3000 psi unless noted.
Spec 03 30 00: Slab-on-grade 6 in thick. Reinforcing No. 4 bars at 16 in o.c. each way.
Concrete 4000 psi. Waste allowance 5%.
Footing F1: 24 in wide, #5 bars at 12 in.

Work: direction 1 = 18+18+16 = 52. Direction 2 = 15+15 = 30. long 52, short 30.
area = 52 x 30 = 1560. strength: larger of 3000 and 4000 = 4000.
n = 1560 x 6 x 105 = 982800; 982800 / 32400 = 30.33 -> 31.
bars_parallel_long = 30x12/16 = 22.5 -> 22, +1 = 23.
bars_parallel_short = 52x12/16 = 39 -> 39, +1 = 40.
rebar_lf = 23 x 52 + 40 x 30 = 1196 + 1200 = 2396.
rebar_lb = 2396 x 0.668 = 1600.5 -> 1601.

Output:
{"project_name": "Harbor Pump Station", "long_side_ft": 52, "short_side_ft": 30, "area_sqft": 1560, "thickness_in": 6, "strength_psi": 4000, "waste_pct": 5, "concrete_cuyd": 31, "bar_size": "#4", "bar_spacing_in": 16, "bars_parallel_long": 23, "bars_parallel_short": 40, "rebar_lf": 2396, "rebar_lb": 1601}

## Example 2 (direction 2 is the long one, commas in strengths)

Input:
CEDAR RIDGE LAB ANNEX - S-2 Slab Plan
Bays, lines A-C: A-B 12'-0", B-C 12'-0"
Bays, lines 1-4: 1-2 20'-0", 2-3 20'-0", 3-4 20'-0"
Notes: concrete 4,000 psi. Section 03 30 00: 8 in slab, #5 bars @ 18 in o.c. both ways,
concrete 3,500 psi, waste 10 percent.

Work: direction 1 = 24, direction 2 = 60. long 60, short 24. area = 1440.
strength = larger of 4000 and 3500 = 4000.
n = 1440 x 8 x 110 = 1267200; / 32400 = 39.11 -> 40.
bars_parallel_long = 24x12/18 = 16, +1 = 17. bars_parallel_short = 60x12/18 = 40, +1 = 41.
rebar_lf = 17 x 60 + 41 x 24 = 1020 + 984 = 2004. rebar_lb = 2004 x 1.043 = 2090.17 -> 2091.

Output:
{"project_name": "Cedar Ridge Lab Annex", "long_side_ft": 60, "short_side_ft": 24, "area_sqft": 1440, "thickness_in": 8, "strength_psi": 4000, "waste_pct": 10, "concrete_cuyd": 40, "bar_size": "#5", "bar_spacing_in": 18, "bars_parallel_long": 17, "bars_parallel_short": 41, "rebar_lf": 2004, "rebar_lb": 2091}
