---
name: s0392
description: Read a structural concrete schedule and general notes, then output member dimensions in inches, member volumes, and concrete order quantities by mix as one JSON object.
---

# Blueprint Concrete Takeoff (Project 90, <= 3B Tier)

The input is a structural drawing excerpt: a title block, general notes, and a concrete schedule
with one row per member. You return ONE JSON object. No markdown fences, no extra words.

## Output Format

{"project":"<name>","members":[{"mark":"<mark>","element":"<footing|slab|wall|grade_beam>","quantity":<int>,"length_in":<int>,"width_in":<int>,"depth_in":<int>,"mix_psi":"<3000|3500|4000|4500>","volume_cf":<number>}],"total_volume_cf":<number>,"orders":[{"mix_psi":"3000","order_cy":<number>},{"mix_psi":"3500","order_cy":<number>},{"mix_psi":"4000","order_cy":<number>},{"mix_psi":"4500","order_cy":<number>}],"total_order_cy":<number>}

## Steps

1. `project`: copy the project name from the title block character for character, same capitals.
2. Find the waste allowance in the general notes (like 5% or 7.5 percent). Call it W.
3. Make one `members` entry per schedule row, in the same order as the schedule.
   - `mark`: copy exactly (F1, GB1, S2 ...).
   - `element`: footing = footing/FTG row. slab = slab row. wall = wall row. grade_beam = grade beam row.
   - `quantity`: the QTY number (whole number of identical members).
   - Dimensions are feet-inches like 12'-6" = 12 ft 6 in. Convert to TOTAL inches: feet x 12 + inches.
     12'-6" = 12x12+6 = 150. 0'-8" = 8. 4'-0" = 48.
   - `length_in` = length, `width_in` = width (for a wall: its thickness), `depth_in` = depth
     (slab thickness, footing depth, wall height). If depth is written in feet-inches, convert it too.
   - `mix_psi`: the strength written for that row, digits only: "4000" (a string).
   - `volume_cf` = quantity x length_in x width_in x depth_in / 1728. Round to 2 decimals
     (a third decimal of 5 or more rounds up). This is the volume of ALL identical members.
4. `total_volume_cf` = sum of the `volume_cf` values (use the rounded ones).
5. `orders`: always exactly four entries in the order 3000, 3500, 4000, 4500.
   For each mix: add the `volume_cf` of members with that mix, multiply by (1 + W/100),
   divide by 27, round to 2 decimals. A mix with no members is 0.0.
6. `total_order_cy` = sum of the four `order_cy` values.
7. Re-check: counts of members equal schedule rows; every number is a number, not text;
   `mix_psi` is text; no commas inside numbers.

## Traps (Do Not Do These)

- Do not use feet alone: always convert to inches first, and divide by 1728 (not 144, not 12).
- Do not skip the waste factor in `orders`; do not apply it to `volume_cf`.
- Do not drop or reorder schedule rows. Do not add rows from notes that are not in the schedule.
- Do not write `"3000 psi"`; write `"3000"`.
- Do not put ``` fences or commentary around the JSON.

## Example

Input (excerpt):
Project: Riverside Clinic Annex. Sheet S-101. General notes: allow 5% waste on all concrete.
Schedule: MARK / TYPE / QTY / L / W / D / FC
F1 footing 4, 4'-0" x 4'-0" x 12", 3000 psi
S1 slab 1, 20'-6" x 10'-0" x 5", 3500 psi
W1 wall 2, 10'-0" long x 0'-8" thick x 96" high, 4000 psi
F2 footing 2, 3'-6" x 3'-6" x 10", 3000 psi

Work: F1 = 4x48x48x12/1728 = 64.00. S1 = 246x120x5/1728 = 85.42.
W1 = 2x120x8x96/1728 = 106.67. F2 = 2x42x42x10/1728 = 20.42. Total = 276.51.
3000: (64.00+20.42) x 1.05 / 27 = 3.28. 3500: 85.42 x 1.05 / 27 = 3.32.
4000: 106.67 x 1.05 / 27 = 4.15. 4500: 0.0. Total order = 10.75.

Output:
{"project":"Riverside Clinic Annex","members":[{"mark":"F1","element":"footing","quantity":4,"length_in":48,"width_in":48,"depth_in":12,"mix_psi":"3000","volume_cf":64.0},{"mark":"S1","element":"slab","quantity":1,"length_in":246,"width_in":120,"depth_in":5,"mix_psi":"3500","volume_cf":85.42},{"mark":"W1","element":"wall","quantity":2,"length_in":120,"width_in":8,"depth_in":96,"mix_psi":"4000","volume_cf":106.67},{"mark":"F2","element":"footing","quantity":2,"length_in":42,"width_in":42,"depth_in":10,"mix_psi":"3000","volume_cf":20.42}],"total_volume_cf":276.51,"orders":[{"mix_psi":"3000","order_cy":3.28},{"mix_psi":"3500","order_cy":3.32},{"mix_psi":"4000","order_cy":4.15},{"mix_psi":"4500","order_cy":0.0}],"total_order_cy":10.75}
