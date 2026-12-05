---
name: s1372
description: Read a plating production schedule and give the setup for every job (line, pretreatment, rack or barrel, loads, minutes, line change) as one JSON object.
---

# Plating Schedule Setups (Project 90, <= 3B Tier)

You get a production schedule table, one row per job. For each row, decide the machine setup.
Reply with ONE JSON object. No ``` fences, no extra words.

## Output Format

{"schedule_no":"PS-0000","jobs":[{"job_no":"J-0000","line":"line_1","pretreatment":"acid_pickle","rack_type":"barrel","loads":1,"minutes_per_load":10,"setup_change":"initial_setup"}]}

- One entry per schedule row, in the SAME ORDER as the schedule. Never skip or reorder rows.
- `schedule_no` and `job_no`: copy character for character (keep the `PS-` and `J-` prefixes).
- Part name, customer and due date are NOT used. Ignore them.

## Step 1: read each row

Find: finish, base material, quantity, length (mm), thickness (um).
Quantity: remove commas, keep every digit (`1,200` becomes `1200`, `12,500` becomes `12500`).

## Step 2: line (from the finish)

| finish (words you may see) | line |
|---|---|
| zinc, Zn | line_1 |
| nickel, Ni | line_2 |
| chrome, Cr | line_2 |
| tin, Sn | line_3 |

## Step 3: pretreatment (from the base material)

| base material | pretreatment |
|---|---|
| steel, low-carbon steel | acid_pickle |
| brass | alkaline_clean |
| aluminum, Al | zincate |
| ABS, ABS plastic | etch_catalyze |

## Step 4: rack_type and load size

- If the base is ABS plastic: `rack`, 50 pieces per load.
- Else if length is 40 mm OR LESS (40 counts as 40 or less): `barrel`, 500 pieces per load.
- Else (length over 40): `rack`, 50 pieces per load.

## Step 5: loads

`loads` = quantity / pieces per load, ROUNDED UP to the next whole number (never down).
Examples: 1200 / 500 = 2.4 so 3. 500 / 500 = 1 so 1. 501 / 500 so 2. 90 / 50 = 1.8 so 2. 40 / 50 so 1.

## Step 6: minutes_per_load

`minutes_per_load` = thickness (um) x factor.

| finish | factor |
|---|---|
| zinc | 2 |
| nickel | 3 |
| chrome | 4 |
| tin | 2 |

## Step 7: setup_change (compare with the row ABOVE it)

- First row of the schedule: `initial_setup`.
- Same `line` as the previous row: `same_line`.
- Different `line` from the previous row: `line_change`.
(Nickel and chrome share line_2, so nickel then chrome is `same_line`. Compare the line, not the finish.)

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not round loads down. Do not forget to multiply by the factor.
- Do not use the customer or part name to choose a setup.
- Do not change the case of job numbers or the schedule number.
- Do not add keys. Use only the keys in the skeleton.
- Length is the part length, not the thickness.

## Example

Input:
PRODUCTION SCHEDULE PS-2231 - Plating Dept
Job | Part | Customer | Finish | Base | Qty | Len mm | Thick um | Due
J-4412 | Hinge bracket | Harbor Supply Co | Zn | steel | 1,200 | 35 | 8 | Tue 14 Oct
J-4413 | Door handle | Larkin Hardware | nickel | brass | 90 | 120 | 12 | Tue 14 Oct
J-4414 | Knob cap | Delmar Fixtures | Cr | ABS plastic | 40 | 30 | 2 | Wed 15 Oct

Work:
- J-4412: zinc so line_1. steel so acid_pickle. 35 <= 40 so barrel, 500 per load. 1200/500 = 2.4 so 3 loads. 8 x 2 = 16. First row so initial_setup.
- J-4413: nickel so line_2. brass so alkaline_clean. 120 > 40 so rack, 50 per load. 90/50 = 1.8 so 2 loads. 12 x 3 = 36. line_1 then line_2 so line_change.
- J-4414: chrome so line_2. ABS so etch_catalyze. ABS so rack. 40/50 so 1 load. 2 x 4 = 8. line_2 then line_2 so same_line.

Output:
{"schedule_no":"PS-2231","jobs":[{"job_no":"J-4412","line":"line_1","pretreatment":"acid_pickle","rack_type":"barrel","loads":3,"minutes_per_load":16,"setup_change":"initial_setup"},{"job_no":"J-4413","line":"line_2","pretreatment":"alkaline_clean","rack_type":"rack","loads":2,"minutes_per_load":36,"setup_change":"line_change"},{"job_no":"J-4414","line":"line_2","pretreatment":"etch_catalyze","rack_type":"rack","loads":1,"minutes_per_load":8,"setup_change":"same_line"}]}

## Before answering

Count the rows in the schedule and the entries in jobs: they must match. Check each loads value was rounded up.
